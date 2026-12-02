# Stale-while-revalidate và phục vụ dữ liệu cũ có kiểm soát trong Redis

## 1. Bài toán: dữ liệu cache hết hạn đúng lúc lượng truy cập tăng

Redis thường đóng vai trò bộ nhớ đệm tốc độ cao trước PostgreSQL, một dịch vụ HTTP hoặc một hệ thống xử lý dữ liệu tốn kém. Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, chúng ta đã biết Redis lưu `String`, `Hash`, `Set`, `Sorted Set`, `Streams`, hỗ trợ TTL và các cơ chế lưu bền. Khi **thiết kế bộ nhớ đệm**, chỉ chọn kiểu dữ liệu và đặt TTL chưa đủ: cần quyết định người dùng sẽ nhận kết quả nào trong thời gian cache hết hạn, dữ liệu nguồn chậm hoặc tạm thời không truy cập được.

Giả sử API đọc thông tin sản phẩm có 1.000 request/giây cho một mã hàng được quan tâm:

- Khi cache còn hiệu lực, Redis trả dữ liệu trong vài mili giây.
- Đến đúng thời điểm TTL hết hạn, nhiều request cùng thấy cache miss và lập tức gọi database.
- Database tăng tải đột ngột; thời gian đáp ứng và lỗi tăng mặc dù **giá trị vừa hết TTL có thể vẫn đủ tốt để hiển thị thêm một thời gian ngắn**.

**Stale-while-revalidate (SWR)** giải quyết trường hợp nghiệp vụ cho phép một độ trễ cập nhật có giới hạn: khi dữ liệu đã hết thời gian *fresh* nhưng chưa vượt thời gian *stale* tối đa, ứng dụng **trả bản cache cũ ngay** và **kích hoạt làm mới bất đồng bộ**. Khi refresh thành công, các lượt đọc tiếp theo nhận bản mới.

Mục tiêu bài học:

1. Phân biệt `fresh`, `stale` và `expired`; tính đúng cửa sổ phục vụ dữ liệu cũ.
2. Thiết kế SWR bằng Redis TTL, metadata trong value, refresh nền và kiểm soát đồng thời.
3. Bảo đảm không trả dữ liệu quá cũ, không làm tăng tải nguồn dữ liệu và không ghi đè phiên bản mới bằng phiên bản cũ.
4. Tích hợp logic đọc trong ứng dụng Java, xây dựng kiểm thử, metrics và quy trình xử lý lỗi.

SWR **không phù hợp cho mọi dữ liệu**. Một số màn hình báo cáo chấp nhận kết quả cũ vài phút; quyền truy cập bị thu hồi, giá khớp lệnh hay số dư dùng để quyết định giao dịch có thể không chấp nhận kết quả cũ dù chỉ một khoảng rất ngắn.

## 2. Mô hình ba trạng thái của một giá trị cache

Thay vì chỉ có “hit” và “miss”, ứng dụng phân biệt ba trạng thái:

| Trạng thái | Điều kiện tại thời điểm đọc | Phản hồi | Tác vụ với nguồn gốc |
|---|---|---|---|
| **Fresh hit** | `now < freshUntil` | Trả giá trị cache ngay | Không refresh vì chỉ mới đọc |
| **Stale hit** | `freshUntil ≤ now < staleUntil` | Trả giá trị cache cũ theo chính sách | Lên lịch refresh nền nếu chưa có refresh phù hợp đang chạy |
| **Hard expired / miss** | Không có khóa hoặc `now ≥ staleUntil` | Không được trả bản stale từ cache đó | Tải nguồn có timeout và giới hạn đồng thời; nếu không thể tải thì dùng fallback hoặc báo lỗi theo nghiệp vụ |

Trong đó:

- **Fresh TTL** là khoảng ứng dụng tin dữ liệu còn đủ mới để sử dụng trực tiếp.
- **Stale window** là khoảng *sau fresh TTL* mà nghiệp vụ vẫn cho phép dùng giá trị cũ.
- **Hard TTL / hard expiry** là thời điểm chặn trả bản dữ liệu cũ theo chính sách.

Ví dụ: một bản ghi được tải lúc **10:00:00**, fresh TTL = **60 giây** và stale window = **5 phút**.

~~~text
10:00:00                 10:01:00                           10:06:00
   |------------------------|----------------------------------|
       FRESH: 60 giây           STALE: tối đa 5 phút
       trả cache ngay           trả cũ, làm mới ở nền
                                                            ^
                                             HARD EXPIRE: từ đây không trả bản cũ
~~~

Đến 10:02:00, request có thể nhận bản 10:00:00 ngay và kích hoạt refresh. Nếu refresh hoàn tất lúc 10:02:01, giá trị mới có cửa sổ fresh/stale mới được tính từ **thời điểm dữ liệu mới được ghi** (hoặc theo thời điểm cập nhật nguồn khi chính sách yêu cầu). Nếu nguồn lỗi liên tục, bản cũ chỉ được phục vụ đến trước 10:06:00; **không tự kéo dài vô hạn** vì mỗi lần đọc hay mỗi lần refresh thất bại.

Điều cần phân biệt là **tuổi dữ liệu** (đã bao lâu từ lúc lấy/cập nhật nguồn) với **tuổi từ lần ghi Redis**. Một kết quả đọc từ replica dữ liệu nguồn đang trễ có thể đã cũ ngay khi vừa đưa vào Redis. Nếu nghiệp vụ yêu cầu tính mới chặt chẽ, hãy dùng `sourceUpdatedAt` hoặc revision của nguồn để kiểm tra thay vì chỉ nhìn thời gian ghi cache.

### 2.1. Vì sao một TTL Redis thông thường chưa đủ?

Redis chỉ biết “khóa còn tồn tại hay đã hết hạn” theo TTL vật lý. Khi dùng:

~~~redis
SET product:42 "{...}" EX 60
~~~

Redis có thể xóa/không trả khóa sau 60 giây; từ đó ứng dụng **không còn bản cũ** để phục vụ trong 5 phút tiếp theo. Vì vậy SWR cần hai mốc:

1. **Hạn mềm (soft expiry):** đặt bên trong payload hoặc metadata đi kèm, ví dụ `freshUntilEpochMs`.
2. **Hạn cứng (hard expiry):** đặt TTL vật lý của khóa Redis bằng tổng fresh TTL và stale window, đồng thời nên ghi `staleUntilEpochMs` trong metadata để kiểm tra ở lớp ứng dụng.

Ví dụ một envelope JSON:

~~~json
{
  "schemaVersion": 2,
  "value": {
    "productId": "42",
    "name": "Đèn bàn",
    "displayPrice": 219000
  },
  "fetchedAtEpochMs": 1793500000000,
  "freshUntilEpochMs": 1793500060000,
  "staleUntilEpochMs": 1793500360000,
  "sourceRevision": 812
}
~~~

Các mốc thời gian và revision trong JSON chỉ là dữ liệu minh họa. Redis sẽ lưu JSON như một chuỗi `String` (hoặc cấu trúc tương đương do ứng dụng tự chọn). Nếu giá trị là `Hash`, `Set` hoặc `Sorted Set` có nhiều phần cần đồng bộ, có thể sử dụng một envelope `String` hoặc một giao thức snapshot/version riêng, miễn là việc đọc giá trị và metadata không tạo ra tổ hợp hai phiên bản khác nhau.

Khi ghi envelope, TTL Redis được đặt bằng **360 giây** (= 60 giây fresh + 300 giây stale). Với TTL kiểu Redis, nên dùng `SET ... PX 360000` hoặc API Java tương đương để xác định thời gian tồn tại từ lúc ghi. Ứng dụng vẫn kiểm tra `staleUntilEpochMs`; TTL Redis giúp dọn bộ nhớ và hạn chế lưu quá lâu, còn metadata là rào chắn logic khi thời gian hệ thống, độ trễ thao tác hoặc cơ chế copy làm mốc tồn tại khác dự kiến.

**Không dùng `GETEX` để gia hạn TTL mỗi lần đọc stale** nếu chính sách có hard expiry tuyệt đối: làm vậy có thể giữ dữ liệu cũ mãi khi nguồn đang lỗi.

## 3. Luồng đọc và refresh nền

~~~mermaid
flowchart TD
    A["Request GET /products/42"] --> B["Đọc cache Redis"]
    B --> C{"Có envelope hợp lệ?"}
    C -- "Không" --> M["Miss: load nguồn với giới hạn đồng thời"]
    C -- "Có" --> D{"now < freshUntil?"}
    D -- "Có" --> F["Trả giá trị fresh"]
    D -- "Không" --> E{"now < staleUntil?"}
    E -- "Không" --> M
    E -- "Có" --> S["Trả giá trị stale ngay"]
    S --> Q["Thử lên lịch refresh nền"]
    Q --> L{"Đã có refresh / lock?"}
    L -- "Có" --> X["Không tạo tác vụ trùng"]
    L -- "Chưa" --> R["Gọi nguồn có timeout"]
    R --> H{"Refresh thành công và phiên bản hợp lệ?"}
    H -- "Có" --> W["Ghi value + mốc mới + hard TTL"]
    H -- "Không" --> Z["Giữ bản cũ đến hard expiry, ghi metrics"]
    M --> N{"Nguồn trả về hợp lệ?"}
    N -- "Có" --> W
    N -- "Không" --> Y["Fallback / lỗi theo chính sách nghiệp vụ"]
~~~

Sơ đồ tách **đường trả lời request** khỏi **đường refresh** khi gặp stale:

- Request stale không đợi database; nó trả ngay sau khi đọc Redis và kích hoạt refresh.
- Một refresh thất bại không biến stale thành fresh; mốc hết hạn cũ vẫn giữ nguyên.
- Khi hard expired, ứng dụng không được lấy lại bản cũ rồi âm thầm tiếp tục trả như chưa có giới hạn. Có thể áp dụng `stale-if-error` như một **chính sách khác**, có ngưỡng và loại dữ liệu riêng, nhưng không tự mở rộng stale window của SWR.
- Đường miss có thể cần chờ một loader trong thời gian ngắn; nếu quá hạn phải dùng fallback đã thống nhất hoặc trả lỗi có kiểm soát.

### 3.1. Phân biệt SWR, cache-aside và stale-if-error

| Chiến lược | Khi cache hết hạn | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Cache-aside thông thường** | Request đồng bộ tải nguồn rồi cập nhật cache | Đơn giản, dễ hiểu | Có thể tăng độ trễ và cache stampede tại thời điểm hết TTL |
| **SWR** | Trong stale window, trả cache cũ và refresh nền | Giữ latency thấp, giảm bùng tải nguồn | Có khoảng chấp nhận dữ liệu cũ; cần kiểm soát refresh và hard expiry |
| **Stale-if-error** | Chỉ dùng dữ liệu cũ khi nguồn lỗi và còn trong ngưỡng được phép | Cải thiện khả năng phục vụ khi nguồn lỗi | Phải đặt trần tuổi dữ liệu và phân biệt lỗi tạm thời với dữ liệu đã bị thu hồi |
| **Refresh-ahead** | Chủ động làm mới trước khi hết fresh TTL | Có thể giữ nhiều yêu cầu luôn fresh | Tốn tài nguyên cho khóa ít truy cập, cần lịch và dự đoán nhu cầu |

SWR có thể kết hợp refresh-ahead cho một số khóa nóng. Không nên bật SWR cho mọi namespace chỉ vì “đọc nhanh hơn”; chính sách cache phải đi từ hậu quả của **trả dữ liệu cũ**.

## 4. Chọn fresh TTL và stale window từ yêu cầu nghiệp vụ

### 4.1. Câu hỏi cần thống nhất

Trước khi chọn thông số, ghi rõ:

- **Nguồn chân lý:** PostgreSQL, service định giá, search index, Redis giữ dữ liệu gốc hay nơi khác?
- **Độ trễ cập nhật tối đa:** người dùng được phép thấy dữ liệu cũ bao lâu kể từ lúc nguồn thay đổi?
- **Hậu quả của stale:** chỉ sai nhãn hiển thị, hay có thể mở quyền đã thu hồi, bán vượt tồn kho, tính sai tiền?
- **Chi phí refresh:** DB query, gọi API bị rate limit, tính toán báo cáo hay đọc hệ thống từ xa?
- **Mẫu truy cập:** vài khóa rất nóng hay hàng triệu khóa ít đọc? Tải tăng theo giờ hay đột biến?
- **Lỗi nguồn:** timeout, `5xx`, mất kết nối, dữ liệu không hợp lệ, trả `404`; loại nào được phép giữ dữ liệu cũ?
- **Cập nhật chủ động:** hệ thống có sự kiện thay đổi để vô hiệu hóa khóa ngay khi dữ liệu nguồn thay đổi không?

Ví dụ định hướng cho từng loại dữ liệu:

| Dữ liệu trong Redis | Có thể dùng SWR? | Điều kiện/thận trọng |
|---|---|---|
| Danh mục, mô tả, ảnh, nhãn sản phẩm | Thường có thể | Chấp nhận nội dung chưa cập nhật trong cửa sổ rõ ràng; có invalidation khi sửa quan trọng |
| Bảng xếp hạng `Sorted Set`, tổng hợp số lượt xem | Có thể nếu mang tính hiển thị | Thông báo thời điểm cập nhật, không lấy bản tổng hợp cũ làm số liệu tài chính quyết toán |
| Feature flags không nhạy cảm | Phụ thuộc yêu cầu rollout | Phải xét thay đổi khẩn cấp và khả năng thu hồi tính năng |
| Giá hiển thị tham khảo | Có điều kiện | Giá thanh toán phải xác nhận lại ở nguồn có thẩm quyền khi checkout |
| Tồn kho | Rất thận trọng | Chỉ xem stale để hiển thị tham khảo; quyết định trừ tồn kho phải kiểm tra nguồn chính |
| Session, quyền truy cập, token thu hồi | Thường **không nên** | Trả giá trị stale có thể mở lại quyền đã hết hiệu lực hoặc bỏ qua thu hồi |
| Khóa phân tán, idempotency thanh toán | **Không dùng** như bản đọc stale | Yêu cầu đúng thời điểm, chống thực thi lặp; cần cơ chế nhất quán/nguồn dữ liệu bền vững |

**TTL không phải giới hạn độ cũ được bảo đảm nếu nguồn đã stale.** Ví dụ giá trị được tính lúc 09:00 nhưng API nguồn trả về bản sao từ 08:55, rồi Redis gắn fresh TTL 60 giây: dữ liệu khách hàng xem lúc 09:00 thực tế đã cũ 5 phút. Nếu SLA nói “tối đa cũ 2 phút kể từ thay đổi tại nguồn”, ứng dụng cần timestamp/version của nguồn hoặc xác nhận cập nhật bằng sự kiện.

### 4.2. Công thức ngân sách độ cũ

Nếu nguồn trả dữ liệu mới tại lúc fetch và việc ghi cache xảy ra ngay, tuổi dữ liệu tối đa trong trường hợp không refresh thành công xấp xỉ:

`maxCacheAge ≈ freshTTL + staleWindow`

Ví dụ fresh 60 giây + stale 300 giây => có thể hiển thị bản fetch **gần 360 giây** tuổi. Đặt `staleWindow=300s` **không có nghĩa** dữ liệu tổng cộng chỉ cũ tối đa 300 giây.

Nếu nguồn trả dữ liệu có độ trễ sẵn là `sourceLag`, ngân sách độ cũ tối đa gần bằng:

`maxObservedDataAge ≈ sourceLag + freshTTL + staleWindow`

Đây là mô hình giản lược để thiết kế; cần đo với `sourceUpdatedAt` thật, tính thêm clock skew giữa các máy và chính sách invalidation. Cần phân biệt mục tiêu **sự kiện cập nhật tới người dùng trong X giây** với mục tiêu **giữ độ trễ API dưới Y mili giây**.

### 4.3. TTL jitter và giới hạn RAM

Nếu một triệu khóa được tạo cùng lúc với fresh TTL 60 giây, tất cả có thể stale gần đồng thời. Thêm jitter nhỏ cho **fresh TTL**, chẳng hạn:

`freshTTL = baseTTL × U(0,9; 1,1)`

với `U` là mẫu ngẫu nhiên đều trong khoảng 0,9–1,1, giúp rải tải refresh. Phải tính lại `staleUntil` và TTL vật lý theo fresh TTL thực tế của **mỗi khóa**; không chọn hard TTL ngắn hơn cửa sổ stale đã công bố. Jitter chỉ giải quyết sự đồng bộ hết hạn giữa **các khóa**; nó không chống hàng nghìn request đồng thời refresh **cùng một khóa**.

Giữ key thêm vài phút tăng số khóa còn lưu và chi phí RAM. Dùng `MEMORY USAGE`, `INFO memory`, `used_memory`, eviction counters, hot-key distribution và thử tải để kiểm soát. Redis có thể loại key sớm theo `maxmemory-policy` trước hard TTL; khi đó ứng dụng thấy miss và phải tải nguồn an toàn. Không tính rằng tất cả stale luôn còn sẵn đến hard expiry.

## 5. Chống cache stampede và refresh trùng lặp

### 5.1. Hai lớp giới hạn đồng thời

SWR cần ít nhất hai cơ chế:

1. **Đồng bộ trong một tiến trình Java:** mỗi key chỉ có tối đa một tác vụ refresh đang chờ/chạy trong cùng instance; executor có thread/queue hữu hạn, có timeout và theo dõi số việc bị từ chối.
2. **Đồng bộ giữa nhiều instance:** dùng Redis lease/lock ngắn bằng lệnh nguyên tử `SET lockKey token NX PX leaseMs` để một instance được quyền chạy refresh cho khóa đó trong cửa sổ nhất định.

Ví dụ với lệnh Redis (minh họa; thay token bằng UUID tạo riêng cho từng lần khóa):

~~~redis
SET cache:refresh-lock:product:42 "uuid-unique-per-attempt" NX PX 30000
~~~

Nếu lệnh trả `OK`, request đang nắm lease 30 giây. Nếu trả nil, một tiến trình khác đã giữ khóa, nên request hiện tại **không tạo thêm refresh** và tiếp tục trả stale (nếu còn trong ngưỡng). Chọn lease dài hơn deadline gọi nguồn và ghi kết quả có biên dự phòng; với refresh kéo dài cần thiết kế gia hạn lease an toàn. Không ghép `SETNX` rồi `PEXPIRE` thành hai lệnh rời rạc vì nếu tiến trình chết giữa chúng có thể bỏ lại khóa không hết hạn.

### 5.2. Nhả lock đúng chủ sở hữu

Không gọi `DEL lockKey` mù quáng sau khi làm mới. Lease cũ có thể đã hết hạn và tiến trình khác đã lấy khóa mới; xóa trực tiếp sẽ xóa nhầm khóa của người mới. Dùng Lua kiểm tra token và xóa nguyên tử:

~~~lua
-- KEYS[1] = refresh lock
-- ARGV[1] = token mà tiến trình tạo khi SET NX PX
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0
~~~

Trong Redis Cluster, Lua chạy trên node sở hữu key, vì vậy một script chỉ nên thao tác các key cùng hash slot khi cần truy cập nhiều key. Luồng trên chỉ chạm **một lock key**, không vướng giao dịch chéo slot. Nếu phiên bản Redis hỗ trợ cơ chế compare-and-delete tích hợp, có thể dùng cơ chế tương đương đã được kiểm thử.

Lock **giảm refresh trùng**, nhưng chưa đủ chống ghi đè kết quả: nếu tiến trình A giữ lease, gọi nguồn quá lâu, lease hết, B refresh và ghi kết quả mới trước, A có thể hoàn thành muộn rồi ghi bản cũ lên trên. Cần cơ chế kiểm soát phiên bản như phần sau.

### 5.3. Hard miss và bounded waiting

Khi key đã biến mất, không còn stale để trả. Nếu mọi request đồng loạt đi thẳng DB, vẫn xảy ra stampede. Chiến lược:

1. Một request chiếm single-flight/lease và gọi nguồn.
2. Các request khác **đợi tối đa một khoảng ngắn** (ví dụ 50–200 ms, tùy SLO) rồi đọc lại Redis.
3. Nếu chưa có kết quả, dùng fallback có giới hạn: trả `503 Retry-After`, nội dung dự phòng được phép, hoặc truy vấn nguồn qua bộ giới hạn đồng thời theo quota. Không đợi lock vô hạn.
4. Sau load thành công, cache kết quả với TTL; sau lỗi, giải phóng lock đúng token và ghi metrics.

Nếu nguồn trả “không tồn tại”, cân nhắc **negative caching** với TTL rất ngắn để giảm hot miss; phân biệt `404` hợp lệ với timeout/`500`. Nếu nguồn lỗi, không cache một lỗi bất kỳ trong thời gian dài như thể đó là dữ liệu hợp lệ.

### 5.4. Backoff sau refresh thất bại

Một khóa stale nóng có thể sinh request liên tục. Nếu refresh lỗi nhanh và lock được nhả, request tiếp theo lập tức khởi động refresh mới. Cần cooldown theo key hoặc exponential backoff có jitter, kết hợp circuit breaker khi nguồn đang lỗi. Cooldown khác với việc kéo dài stale TTL: **lịch thử lại có thể lùi**, nhưng hard expiry của dữ liệu cũ vẫn không thay đổi.

Đặt timeout tổng cho tải nguồn và cập nhật cache; nếu refresh gần hard expiry, nên chuyển request tiếp theo sang miss/hard expiry theo chính sách thay vì tự cho rằng refresh đã thành công.

## 6. Race condition giữa refresh, invalidation và write

### 6.1. Kịch bản dữ liệu mới bị ghi đè

~~~text
T0  Giá sản phẩm revision=50 có trong cache
T1  Refresh A đọc nguồn revision=50 nhưng xử lý chậm
T2  Người quản trị đổi giá; nguồn commit revision=51
T3  Cập nhật/invalidation B ghi hoặc xóa cache cho revision=51
T4  Refresh A trả về, SET cache revision=50
T5  Request sau nhìn thấy giá cũ dù nguồn đã cập nhật
~~~

**Xóa cache ngay sau write không đủ** để loại toàn bộ race này: một refresh đã bắt đầu trước khi xóa có thể ghi lại giá trị cũ sau đó. Nếu nội dung quan trọng, cần protocol chống ghi đè:

- Nguồn trả **revision tăng đơn điệu** (ví dụ version của bản ghi hoặc offset sự kiện) cùng dữ liệu.
- Writer ghi cache bằng điều kiện: chỉ chấp nhận revision **không thấp hơn** revision đã biết của key; dùng transaction/CAS hoặc Lua atomic trên cùng shard.
- Khi invalidation xảy ra, lưu **version watermark** hoặc dùng **versioned cache key** để refresh trước cập nhật không thể “hồi sinh” bản cũ vào key đang được đọc. Nếu chỉ `DEL`, revision đã biết cũng biến mất; bước kiểm tra revision đơn thuần trên key trống **không đủ**.
- Tác vụ refresh phải xác nhận token/fencing generation phù hợp; nếu không có nguồn version thì có thể dùng generation do hệ thống thống nhất, nhưng cần xác định nơi lưu generation bền vững và cách xử lý khi nhiều node cùng cập nhật.

Ví dụ tổ chức khóa theo thế hệ:

~~~text
catalog:product:42:current-version -> 51
catalog:product:42:v50             -> envelope cho revision 50
catalog:product:42:v51             -> envelope cho revision 51
~~~

Ứng dụng luôn xác định version hiện hành trước khi đọc cache; refresh bị trễ của v50 chỉ có thể ghi vào key v50, không thay thế v51. Cách này tăng số lần đọc Redis và cần dọn key phiên bản cũ; nếu version hiện hành đến từ chính Redis thì vẫn phải bảo đảm cập nhật version và nguồn dữ liệu có thứ tự đúng. Với Redis Cluster, các khóa cần thao tác nguyên tử phải sử dụng hash tag để nằm cùng slot hoặc thiết kế tránh thao tác chéo slot.

**Độ nhất quán cần theo nghiệp vụ:** bảng thông tin sản phẩm dùng để hiển thị có thể chỉ cần SWR + invalidation tốt; giá checkout và thanh toán phải xác nhận lại với nguồn authoritative, không thể lấy revision của cache làm căn cứ cuối cùng.

### 6.2. Cache key phải chứa đầy đủ ngữ cảnh

Một key như `product:42` chỉ an toàn khi nội dung giống nhau với mọi người đọc. Nếu dữ liệu phụ thuộc tenant, locale, currency, quyền truy cập hay phiên bản API, đưa các chiều đó vào key:

~~~text
cache:product:v3:{tenantA}:en-US:USD:42
cache:product:v3:{tenantB}:vi-VN:VND:42
~~~

`{tenantA}` trong ví dụ được dùng làm Redis Cluster hash tag: các key cùng thẻ có thể vào cùng hash slot. Không tự động sử dụng một hash tag quá chung cho mọi dữ liệu tenant lớn nếu gây phân bố tải lệch; chỉ cần hash tag khi giao dịch/Lua nhiều key thực sự đòi hỏi cùng slot. Nếu dữ liệu mang tính phân quyền hoặc cá nhân hóa, nên đánh giá việc **không cache shared**, hoặc dùng key có scope thật sự tách biệt, mã hóa dữ liệu và chính sách invalidation thích hợp.

## 7. Hiện thực hóa trong ứng dụng Java dùng Redis

### 7.1. Mô hình dữ liệu và luồng chính

Một ứng dụng Java/Spring dùng `StringRedisTemplate` hoặc Lettuce có thể lưu envelope JSON. Phần dưới là **mã giả theo cú pháp Java**, làm rõ nơi đặt chính sách; các helper `cache.read`, `refreshCoordinator`, `loadWithSingleFlight` và `cache.writeIfVersionValid` phải được hiện thực và kiểm thử theo Redis client/topology thực tế.

~~~java
record CacheEntry<T>(
    T value,
    long fetchedAtEpochMs,
    long freshUntilEpochMs,
    long staleUntilEpochMs,
    long sourceRevision
) {}

Product getProduct(String tenant, String productId) {
    String key = "cache:product:v3:" + tenant + ":" + productId;
    long now = clock.millis();
    CacheEntry<Product> entry = cache.read(key, Product.class);

    if (entry != null && now < entry.freshUntilEpochMs()) {
        metrics.increment("cache_hit_fresh");
        return entry.value();
    }

    if (entry != null && now < entry.staleUntilEpochMs()) {
        metrics.increment("cache_hit_stale");
        metrics.observe("cache_stale_age_ms", now - entry.fetchedAtEpochMs());

        // Tối đa một job đang chờ/chạy trên cùng JVM; queue có giới hạn.
        refreshCoordinator.trySubmitUnique(
            key,
            () -> refreshWithRedisLease(key, tenant, productId)
        );

        // Response hiện tại không đợi database.
        return entry.value();
    }

    metrics.increment("cache_hard_miss");
    // Chặn stampede, chờ hữu hạn, áp dụng timeout và fallback đã định nghĩa.
    return loadWithSingleFlight(key, tenant, productId);
}
~~~

Trong `refreshWithRedisLease` cần thực hiện tuần tự:

1. `SET refreshLockKey randomToken NX PX leaseMs`; nếu không chiếm được lock thì thoát.
2. Gọi nguồn authoritative với timeout, deadline và retry có giới hạn; nhận cả `sourceRevision` nếu có.
3. Xác nhận revision/generation và ghi envelope mới **nguyên tử theo quy tắc version**, đồng thời đặt Redis TTL vật lý đến hard expiry tương ứng.
4. Ghi duration, success/failure, version và lý do lỗi; hoàn tất bằng nhả lock theo token trong `finally`.
5. Nếu executor từ chối job hoặc nguồn trả lỗi, giữ nguyên bản stale cho tới hard expiry; không cập nhật `freshUntil` và không gia hạn hard TTL.

Không nên tạo `CompletableFuture.runAsync(...)` với executor mặc định/unbounded cho mỗi stale request. Khi key nóng và nguồn chậm, số job xếp hàng có thể tăng mất kiểm soát trước cả khi chúng cố tranh Redis lock.

### 7.2. Ghi envelope với hard TTL

Ví dụ Java với Spring Data Redis thể hiện thao tác ghi cơ bản; `sourceRevision` và kiểm tra version cần bổ sung theo chính sách mục 6:

~~~java
// Minh họa trong một lớp đã được inject StringRedisTemplate, ObjectMapper, Clock.
void storeEnvelope(
    String key,
    Product value,
    long sourceRevision,
    Duration freshTtl,
    Duration staleWindow
) throws JsonProcessingException {
    long now = clock.millis();
    long freshUntilMs = Math.addExact(now, freshTtl.toMillis());
    long staleUntilMs = Math.addExact(freshUntilMs, staleWindow.toMillis());

    CacheEntry<Product> entry = new CacheEntry<>(
        value, now, freshUntilMs, staleUntilMs, sourceRevision
    );

    // Giá trị và TTL đặt trong cùng lệnh SET của Redis.
    redis.opsForValue().set(
        key,
        objectMapper.writeValueAsString(entry),
        freshTtl.plus(staleWindow)
    );
}
~~~

Phương thức này dùng để minh họa **cách lưu value + TTL** và không có chống ghi đè revision. Trong hệ thống có invalidation và refresh đồng thời, writer production cần CAS/Lua hoặc key thế hệ để bảo đảm tính đúng đắn. `Duration` phải dương, có giới hạn; nếu source fetch quá chậm, tính mốc theo thời gian nào cần tuân thủ cam kết tuổi dữ liệu thực của nghiệp vụ.

Với TTL:

~~~bash
# Quan sát thời gian tồn tại vật lý của một key.
redis-cli -h redis.internal -p 6379 PTTL cache:product:v3:tenantA:42

# Kiểm tra trạng thái tồn tại và nội dung ở môi trường thử nghiệm.
redis-cli -h redis.internal -p 6379 GET cache:product:v3:tenantA:42

# Kiểm tra giới hạn memory/eviction trong Redis.
redis-cli -h redis.internal -p 6379 INFO memory
redis-cli -h redis.internal -p 6379 INFO stats
~~~

`PTTL` trả về mili giây còn lại; `-2` nghĩa key không tồn tại, `-1` nghĩa key tồn tại mà không có thời hạn. Nếu một key SWR dự kiến có hard TTL nhưng trả `-1`, đó là dấu hiệu thiết kế/ghi cache cần sửa. Lưu ý nếu cache key dùng Redis Cluster, lệnh đọc phải gửi đến đúng slot hoặc client có hỗ trợ chuyển hướng.

### 7.3. Ví dụ tích hợp luồng HTTP

Giả sử Spring controller phục vụ `GET /api/products/{id}`. Ứng dụng có thể công bố độ tuổi dữ liệu theo chính sách, ví dụ metadata nội bộ:

~~~json
{
  "productId": "42",
  "name": "Đèn bàn",
  "dataUpdatedAt": "2026-11-29T02:00:00Z",
  "cacheState": "STALE",
  "stalenessSeconds": 74
}
~~~

Chỉ xuất `cacheState`/`stalenessSeconds` nếu API contract cần và thông tin đó không làm lộ chi tiết hạ tầng không mong muốn. UI có thể hiển thị “Cập nhật cách đây 74 giây” với dữ liệu báo cáo, nhưng không nên làm người dùng hiểu đây là kết quả xác nhận thời gian thực nếu giao dịch thực sự yêu cầu dữ liệu mới nhất.

**SWR tại Redis và SWR trong HTTP là hai lớp khác nhau.** Chỉ thị HTTP:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=300
~~~

điều khiển hành vi của cache HTTP (trình duyệt/CDN/proxy hỗ trợ chỉ thị đó) chứ **không tự triển khai** refresh nền trong Redis. Nếu API cá nhân hóa hoặc cần phân quyền, `public` có thể hoàn toàn sai; phải dùng chính sách `private`/`no-store` hoặc cấu hình phù hợp. Khi vừa có CDN vừa có Redis, phải tính ngân sách độ cũ **qua cả hai lớp**; không được lặng lẽ cộng hai khoảng stale vượt SLA nghiệp vụ.

## 8. Xử lý lỗi: khi nào được tiếp tục phục vụ stale?

Quy định rõ cách ứng dụng ứng xử khi refresh gặp từng loại lỗi:

| Tình huống | Khi vẫn trong stale window | Khi hard expired |
|---|---|---|
| Nguồn timeout hoặc `5xx` | Có thể trả stale ngay, refresh lại có backoff | Chờ nguồn có timeout; nếu lỗi thì fallback/`503` theo policy |
| Redis tạm mất kết nối | Không thể lấy stale từ Redis lúc đó; fallback theo thiết kế | Fallback hoặc tải nguồn có giới hạn; tránh tăng tải bất thường |
| Nguồn trả `404` hợp lệ vì đối tượng bị xóa | Xác minh tính đúng đắn rồi **vô hiệu hóa bản cũ** theo yêu cầu nghiệp vụ | Không phục vụ bản cũ; cân nhắc negative cache ngắn |
| Nguồn trả revision thấp hơn bản đang có | Bỏ kết quả refresh; ghi metrics về lag/đọc replica trễ | Tải lại từ nguồn đáng tin cậy hoặc báo lỗi dữ liệu |
| Thay đổi quyền truy cập, thu hồi token, xóa dữ liệu nhạy cảm | Ưu tiên thu hồi/invalidation ngay, không giữ stale nếu gây lộ thông tin | Từ chối theo chính sách quyền |
| Redis eviction xóa key trước hard TTL | Xem như miss; SWR không có bản cũ để trả | Load có giới hạn và fallback |
| Refresh quá thời hạn lease | Không cho worker cũ xóa lock của worker mới; kiểm tra version trước ghi | Không giả định refresh cũ còn sở hữu quyền ghi |

SWR không thay thế **circuit breaker**, **bulkhead**, retry có giới hạn, timeout và rate limit đến nguồn gốc. Nó chỉ cho phép làm chậm thời điểm phải đợi nguồn trong phạm vi tuổi dữ liệu mà nghiệp vụ đồng ý. Khi hard expiry và nguồn thật sự không hoạt động, chọn giữa trả lỗi hoặc một chính sách stale-if-error mở rộng **được phê duyệt rõ**, có giới hạn thời gian và không áp dụng cho dữ liệu nhạy cảm.

## 9. Thiết kế metrics và cảnh báo

Một hệ thống SWR tốt cần thấy rõ **tốc độ**, **độ cũ** và **sức khỏe refresh**. Tách metrics theo nhóm dữ liệu/namespace, tránh label bằng product ID, session ID hoặc tenant ID có cardinality rất cao.

| Metric | Ý nghĩa | Khi nào cần chú ý |
|---|---|---|
| `cache_hit_fresh_total`, `cache_hit_stale_total` | Tỷ lệ fresh/stale trên tổng yêu cầu | Stale tăng liên tục cho thấy refresh hoặc nguồn đang chậm |
| `cache_hard_miss_total` | Yêu cầu phải chờ tải nguồn | Tăng đột biến có nguy cơ stampede |
| `cache_refresh_started_total`, `cache_refresh_success_total`, `cache_refresh_failed_total` | Khả năng cập nhật dữ liệu | Success thấp hoặc failure tăng |
| `cache_refresh_duration_seconds` | Độ trễ gọi nguồn và ghi cache | p95/p99 tiến gần hoặc vượt lease/timeout |
| `cache_stale_age_seconds` | Tuổi của bản được trả khi stale | Vượt ngân sách đã cam kết; cần so với `sourceUpdatedAt` nếu có |
| `cache_refresh_lock_contended_total` | Nhiều instance cùng định refresh key | Có thể bình thường với hot key nhưng cần theo dõi |
| `cache_refresh_queue_depth`, `refresh_jobs_rejected_total` | Khả năng thực thi refresh nền | Hàng đợi đầy khiến bản stale kéo dài tới hard expiry |
| `cache_origin_requests_total`, `origin_error_rate` | Tải lên database/API gốc | Cache stampede, quá tải, thắt nút cổ chai |
| `cache_rejected_old_revision_total` | Kết quả refresh bị loại do thấp version | Race/invalidation hoặc replica nguồn trễ |
| `redis_evicted_keys`, `used_memory` | Redis có đủ bộ nhớ giữ các giá trị stale? | Eviction sớm khiến hard miss tăng |

Ví dụ mục tiêu đo lường **được định nghĩa theo từng workload**, không mặc định chung cho Redis:

- 99% request tra cứu mô tả sản phẩm trả phản hồi trong 100 ms khi Redis sẵn sàng.
- Không có phản hồi mô tả sản phẩm lấy từ cache cũ hơn 360 giây nếu nguồn trả dữ liệu tức thời, hoặc một ngưỡng nhỏ hơn theo `sourceUpdatedAt`.
- 99% refresh nền thành công trong 2 giây khi nguồn khỏe; lỗi retry được giới hạn theo key.
- Không quá 1 refresh đồng thời cho một cache key theo cơ chế đã định trong các instance phối hợp; trường hợp lease hết hạn được ghi nhận và không cho ghi đè version mới.

Để đo độ cũ, cần đồng hồ có sai lệch được kiểm soát. Không dùng `TTL` Redis thay cho `fetchedAt` hoặc `sourceUpdatedAt`; TTL chỉ đo khoảng thời gian key còn tồn tại.

## 10. Kịch bản thiết kế đầy đủ: API danh mục sản phẩm

### 10.1. Yêu cầu

Hệ thống Java/Spring truy vấn PostgreSQL qua một repository để dựng chi tiết sản phẩm. Có 200 request/giây trung bình và đỉnh 1.000 request/giây, tập trung vào một số mã sản phẩm. Màn hình danh mục cho phép **hiển thị thông tin cũ tối đa 6 phút tính từ lúc nguồn trả dữ liệu hợp lệ**. Giá dùng để thanh toán phải lấy lại từ PostgreSQL hoặc dịch vụ giá tại bước checkout.

Thiết kế mẫu:

| Thành phần | Quyết định |
|---|---|
| Redis value | Envelope JSON `String` có `value`, `fetchedAt`, `freshUntil`, `staleUntil`, `sourceRevision` |
| Cache key | `cache:product:v3:{tenant}:locale:currency:productId` (điều chỉnh hash tag khi cần) |
| Fresh TTL | 60 giây, có jitter 10% |
| Stale window | 300 giây |
| Hard TTL Redis | Fresh TTL thực tế + 300 giây |
| Refresh nền | Executor hữu hạn, in-process single-flight, Redis `SET NX PX` lease |
| Deadline nguồn | Chọn theo p99 của repository và SLO; nhỏ hơn lease với biên dự phòng |
| Lỗi refresh | Giữ nguyên bản stale đến hard expiry, cooldown/backoff theo key |
| Hard miss | Single-flight, bounded waiting; fallback/`503` nếu không thể lấy nguồn |
| Cập nhật sản phẩm | Invalidation/version có thứ tự; checkout xác nhận giá với nguồn |
| Quan sát | Fresh/stale/miss ratio, source QPS, refresh p95/p99, stale age, lock contention, Redis eviction |

### 10.2. Diễn tiến

Tại 10:00:00, ứng dụng tải sản phẩm revision 812 và lưu envelope. Từ 10:00 đến trước 10:01:00 các request trả fresh. Lúc 10:01:20 có 300 request đến gần nhau, bản cũ còn trong stale window:

1. Tất cả request có thể nhận bản revision 812 ngay, với độ trễ chủ yếu là đọc Redis.
2. Instance Java A được phép tạo một refresh job; lock Redis ngăn các instance B/C cùng refresh.
3. Repository trả revision 813 sau 600 ms; A ghi envelope mới khi version hợp lệ. Những request sau đó nhận revision 813 fresh.
4. Nếu repository lỗi, không thay đổi mốc 10:06:00 của bản cũ. Refresh sau có thể chạy lại theo cooldown; khi hết hard TTL, request chuyển sang hard miss.

Nếu cập nhật quyền, sản phẩm bị gỡ vì vi phạm hoặc có sự kiện cần thu hồi ngay, quy trình invalidation phải có ưu tiên cao hơn SWR. Bất biến an toàn cần được ghi thành quy tắc nghiệp vụ: “Không tiếp tục xuất bản sản phẩm đã bị cấm”, bất kể TTL còn bao nhiêu.

### 10.3. Đo hiệu quả sau triển khai

Chạy thử với cùng một bộ dữ liệu và lưu lượng có đỉnh:

| Chỉ số | Cache-aside TTL 60s | SWR 60s + 300s | Cách đánh giá |
|---|---|---|---|
| p95/p99 latency tại thời điểm hết hạn | Dễ tăng khi nhiều request cùng miss | Có thể giữ thấp cho request đang trong stale window | Đo thực tế từ k6/JMeter hoặc công cụ tải tương đương |
| QPS đến PostgreSQL khi key nóng hết hạn | Có nguy cơ bùng nổ | Giới hạn nếu single-flight/lease hoạt động | Theo dõi query count tại nguồn |
| Tỷ lệ dữ liệu cũ | Thấp hơn khi chỉ trả fresh | Có chủ đích khác 0 | Phải nằm trong ngưỡng freshness và hiển thị phù hợp |
| Số refresh nền đồng thời | Không có luồng refresh riêng | Bị giới hạn theo key và hệ thống | Quan sát lock contention, executor depth |
| Chi phí RAM Redis | Ít thời gian giữ key hơn | Cao hơn vì giữ key đến hard TTL | Kiểm tra memory/eviction và chiến lược eviction |

Đây là kỳ vọng kiến trúc, **không phải số đo thực nghiệm**. SWR không luôn giảm QPS nguồn nếu tự kích hoạt refresh cho mọi lượt stale, thiếu dedupe hoặc refresh nhiều khóa ít truy cập. Thực nghiệm phải kiểm tra cả hiệu năng lẫn **tính đúng đắn của dữ liệu**.

## 11. Kiểm thử bắt buộc trước khi dùng production

| Ca kiểm thử | Dữ kiện đầu vào | Kết quả cần đạt |
|---|---|---|
| Fresh hit | `now` trước `freshUntil` | Trả cache, không tạo refresh |
| Stale hit | `now` sau soft expiry nhưng trước hard expiry | Trả cache ngay, lên lịch tối đa một refresh hợp lệ |
| Hard expired | `now ≥ staleUntil` hoặc Redis key mất | Không trả bản stale; kích hoạt load/fallback |
| 1.000 request cùng stale một khóa | Nhiều JVM cùng đọc | Refresh không nhân lên tương ứng với số request; nguồn không bị đánh quá tải |
| 1.000 request cùng hard miss | Lock holder chưa tải xong | Bounded waiting, không chờ vô hạn, có fallback/timeout |
| Refresh trả `500` | Bản stale còn hợp lệ | Trả stale đến hard expiry, ghi lỗi và backoff; không gia hạn TTL |
| Refresh mất lease trước khi hoàn tất | Worker A chậm, B đã nhận lease | A không xóa lock B, và version cũ không ghi đè mới |
| Update nguồn + invalidation trong lúc refresh | Revision 813 đến sau 812 | Không hồi sinh revision 812 ở key đang phục vụ |
| Redis eviction sớm | Key biến mất trước hard TTL | Ứng dụng xử lý miss; không giả định stale còn tồn tại |
| Xóa sản phẩm / thu hồi quyền | Nguồn commit trạng thái cấm | Không dùng stale làm lộ hoặc xuất bản dữ liệu đã bị thu hồi |
| Clock skew | Hai JVM lệch đồng hồ | Kiểm tra policy dùng timestamp/version đáng tin cậy, tránh vượt tuổi dữ liệu |
| Hai tầng CDN và Redis | CDN có `stale-while-revalidate` riêng | Tổng độ cũ thực tế không vượt SLA |

Đối với kiểm thử thời gian, dùng đồng hồ giả lập trong unit test và kiểm thử Redis thật ở integration test. Cần bao gồm tình huống replica Redis, Redis Cluster và mất kết nối nguồn nếu hệ thống triển khai các chế độ này; cách phân bố key/slot, read replica lag và kết nối Java client ảnh hưởng khả năng nhận bản mới sau refresh.

### 11.1. Những lỗi triển khai hay gặp

- **Dùng TTL Redis đúng bằng fresh TTL:** khi stale window bắt đầu, value đã không còn trong Redis.
- **Reset TTL mỗi lần trả stale hoặc refresh lỗi:** biến giới hạn cũ thành vô hạn.
- **Không có single-flight/lease:** tất cả request stale cùng gọi nguồn, SWR mất tác dụng bảo vệ database.
- **Chỉ dùng lock mà không có version control:** refresh chậm có thể ghi đè dữ liệu vừa được invalidated/cập nhật.
- **Bỏ qua stale age của nguồn:** một kết quả mới fetch từ nguồn đã lag vẫn là dữ liệu cũ.
- **Đưa dữ liệu nhạy cảm vào shared cache:** key thiếu tenant/user/permission scope có thể gây rò rỉ giữa người dùng.
- **Refresh với hàng đợi không giới hạn:** tăng RAM, quá tải thread pool và delay tới lúc key đã hard expired.
- **Tin rằng AOF/RDB/replication đảm bảo freshness:** persistence phục vụ khôi phục Redis, không xác nhận một sản phẩm trong nguồn đã được refresh.
- **Cho thanh toán dựa vào giá, tồn kho stale:** quyết định giao dịch phải có bước xác nhận tại nguồn dữ liệu authoritative.

## 12. Bài tập thực hành

Hệ thống đặt hàng dùng Java, PostgreSQL và Redis. API hiển thị sản phẩm đang đặt fresh TTL = 90 giây, stale window = 4 phút. Lần cập nhật cache thành công lúc **14:00:00**. Tại **14:02:15**, 200 request đồng thời truy cập cùng một key; nguồn chậm 2 giây. Tới **14:05:10**, có một request khác và nguồn vẫn đang lỗi. Đúng **14:05:20**, Redis có eviction khiến key biến mất.

Hãy giải quyết các câu hỏi:

1. Bản cache fresh đến mốc nào và **hard expired** lúc nào? Yêu cầu 14:02:15 nên trả dữ liệu nào?
2. Tại 14:05:10 ứng dụng có được trả bản cache ban đầu không? Nếu refresh vẫn thất bại, hành vi sau hard expiry là gì?
3. Tại 14:05:20 nếu key đã bị eviction, hệ thống xử lý ra sao dù hard expiry lẽ ra còn ở tương lai?
4. Dùng `SET NX PX` và executor hữu hạn như thế nào để 200 request không tạo 200 truy vấn PostgreSQL?
5. Một worker refresh lấy revision 101 trước khi sản phẩm được sửa thành revision 102; worker hoàn thành muộn sau một invalidation. Làm sao bảo đảm revision 101 không ghi đè phiên bản 102?
6. Có nên dùng bản giá stale này để trừ tiền và chốt đơn không? Vì sao?

**Gợi ý đáp án:** fresh đến 14:01:30; stale được phép từ 14:01:30 đến **trước 14:05:30** (90 giây + 240 giây = 330 giây). Vì thế 14:02:15 và 14:05:10 vẫn trong cửa sổ stale, có thể trả bản cũ và thử refresh theo chính sách. Đến 14:05:20, nếu Redis đã eviction, không còn bản cũ để trả dù thời hạn logic chưa đến; xử lý như hard miss. Sau 14:05:30, không được phục vụ bản 14:00:00 nữa theo SWR đã định. Dùng single-flight cục bộ + lock Redis và giới hạn executor, version watermark/key thế hệ để tránh race. Giá thanh toán phải được xác nhận tại nguồn.

## 13. Ghi nhớ và áp dụng

- **SWR = trả stale có giới hạn + refresh nền**. Giới hạn độ cũ là một phần hợp đồng dữ liệu, không phải tác dụng phụ của Redis TTL.
- Thiết kế **soft expiry** trong metadata và **hard expiry** bằng TTL Redis cùng kiểm tra thời gian ở ứng dụng. `freshTTL + staleWindow` quyết định tuổi tối đa của bản fetch trong mô hình đơn giản.
- Chống stampede phải xử lý cả stale hit lẫn hard miss, bằng single-flight, Redis lease, bounded waiting, timeout và backoff.
- Lock chỉ điều phối refresh; **revision/generation và invalidation đúng** bảo vệ khỏi ghi đè bản mới bằng bản cũ.
- Chọn dữ liệu được phép stale từ tác động nghiệp vụ; không dùng stale để bỏ qua quyền truy cập, thu hồi, idempotency hoặc xác nhận giao dịch.
- Đánh giá triển khai bằng latency, origin QPS, tỉ lệ fresh/stale/miss, tuổi dữ liệu, lỗi refresh, bộ nhớ Redis và bài kiểm thử race/khôi phục.
