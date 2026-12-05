# Quy định việc phục vụ dữ liệu cũ sau thời điểm hết hạn

> **Học phần:** DATA_CACHING · **Chương:** TTL và hết hạn

Một entry cache vừa hết TTL không có nghĩa dữ liệu bên trong lập tức sai về mặt nghiệp vụ. Mô tả sản phẩm có thể vẫn dùng được thêm vài chục giây; ngược lại, quyền truy cập vừa bị thu hồi phải được áp dụng ngay. Kỹ thuật **phục vụ dữ liệu cũ có kiểm soát** (*serve stale*) cho phép một số đường đọc tiếp tục sử dụng giá trị đã qua thời hạn tươi (*freshness lifetime*) trong khi làm mới hoặc khi nguồn dữ liệu tạm thời gặp lỗi. Đây là lựa chọn đánh đổi có chủ đích giữa độ trễ, khả năng phục vụ và độ mới, không phải chế độ trả dữ liệu cũ vô điều kiện.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này giải thích các cửa sổ *stale-while-revalidate* (SWR), *stale-if-error* (SIE), thời điểm hết hạn cứng, cách xử lý invalidation và đồng thời, rồi liên hệ với Redis, Caffeine, Spring Cache và HTTP caching.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt fresh TTL, soft expiration, hard expiration và thời gian giữ vật lý của cache.
2. Thiết lập khoảng SWR/SIE và giới hạn độ cũ tối đa cho một loại dữ liệu.
3. Quyết định trường hợp nào được phục vụ stale, khi nào phải đọc nguồn và khi nào buộc trả lỗi.
4. Giải thích vì sao `expire-after-write`, TTL Redis hoặc `@Cacheable` chưa đủ để bảo đảm chính sách stale có điều kiện.
5. Ngăn refresh đồng loạt, refresh quá hạn, ghi đè ngược và phục vụ stale sau sự kiện invalidation.
6. Thiết kế metric và ca kiểm thử để chứng minh cải thiện độ trễ mà vẫn giữ tính đúng đắn.

## 2. Hết hạn tươi không đồng nghĩa được phép trả cũ mãi

Cache-aside đơn giản thường có hai đường: cache hit trả dữ liệu; cache miss hoặc key hết TTL sẽ đọc nguồn chuẩn. Nếu muốn serve stale, cần **giữ payload lâu hơn thời gian fresh** và có logic quyết định nó còn được dùng trong điều kiện nào.

| Khái niệm | Ý nghĩa | Hành vi |
| --- | --- | --- |
| **Fresh** | Entry vẫn nằm trong tuổi dữ liệu lý tưởng | Trả ngay nếu key và quyền hợp lệ |
| **Soft expiration** | Tuổi fresh đã hết nhưng payload vẫn tồn tại | Bắt đầu xét chính sách phục vụ stale/refresh |
| **SWR** | Cửa sổ cho phép trả cũ trong khi làm mới | Trả cũ và phối hợp refresh nền |
| **SIE** | Cửa sổ cho phép trả cũ **nếu nguồn có lỗi phù hợp** | Thử nguồn; khi lỗi tạm thời mới fallback |
| **Hard cutoff** | Tuổi dữ liệu đã vượt ngưỡng được phép | Không trả cũ dù nguồn đang lỗi |
| **Physical expiration** | Redis/Caffeine loại entry theo TTL | Payload không còn để trả stale |
| **Eviction** | Provider loại entry vì giới hạn dung lượng | Có thể mất payload trước hard cutoff |
| **Invalidation** | Có bằng chứng dữ liệu không còn hợp lệ | Phải loại/chặn entry ngay theo hợp đồng |

TTL thể hiện chính sách thời gian; nó **không tự chứng minh** rằng dữ liệu còn hợp lệ về quyền truy cập, schema, nội dung hay thứ tự cập nhật.

### 2.1. Vì sao chỉ giảm TTL có thể gây hại?

Giả sử API danh mục công khai có 500 request/giây, dữ liệu thay đổi vài lần mỗi ngày. TTL 10 giây khiến các key nóng hết hạn thường xuyên và nhiều request cùng truy vấn lại database, kéo p99 lên cao. SWR ngắn có thể giúp giữ độ trễ ổn định và chỉ cho một loader cập nhật. Nhưng nếu API đang quyết định người dùng có quyền thực hiện giao dịch, chính sách serve stale dù chỉ 10 giây có thể không chấp nhận được. **Chọn theo loại dữ liệu và tác hại của độ cũ**, không chọn TTL chung cho cả endpoint.

## 3. Mô hình ba mốc thời gian

Một mô hình dễ kiểm chứng là đóng gói value cùng deadline logic và version nguồn:

~~~json
{
  "schemaVersion": 3,
  "sourceVersion": 781,
  "loadedAt": "2026-01-12T09:00:00Z",
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "sieUntil": "2026-01-12T09:03:00Z",
  "value": {
    "courseId": 735,
    "title": "Thiết kế cache",
    "category": "Backend"
  }
}
~~~

Với các mốc trên, chính sách ví dụ là:

| Thời điểm đọc | Trạng thái | Được trả dữ liệu cũ khi nào? |
| --- | --- | --- |
| Trước 09:01 | Fresh | Được trả ngay nếu chưa bị invalidation |
| Từ 09:01 đến trước 09:01:30 | SWR | Được trả cũ, đồng thời kích hoạt refresh có giới hạn |
| Từ 09:01:30 đến trước 09:03 | SIE-only | **Chỉ** trả cũ khi lần đọc nguồn gặp lỗi tạm thời đủ điều kiện |
| Từ 09:03 trở đi | Hard expired | **Không** được trả cũ, dù nguồn lỗi |

~~~text
09:00                  09:01      09:01:30              09:03
  |----------------------|-----------|----------------------|
        FRESH               SWR              SIE-only             HARD
     trả trực tiếp       stale +        chỉ stale nếu nguồn     từ chối stale
                         refresh          lỗi phù hợp
~~~

**Deadline phải được cố định theo lần xác minh/nạp thành công từ nguồn**. Nếu refresh thất bại, không đặt lại `loadedAt` hoặc `sieUntil`. Nếu không, sự cố kéo dài có thể khiến dữ liệu cũ được gia hạn vô hạn.

### 3.1. Độ cũ tính từ lúc nào?

Với ứng dụng đơn giản, `loadedAt` là thời điểm nạp dữ liệu thành công. Nếu nguồn có timestamp/version của bản ghi, cần phân biệt **tuổi của bản sao cache** với **tuổi của chính dữ liệu nguồn**. Ví dụ response được nạp lúc 09:00 từ replica đang chậm 5 phút không đương nhiên mới như dữ liệu primary lúc 09:00. Với yêu cầu freshness chặt, phải xác nhận độ trễ replica, sourceVersion và thời điểm dữ liệu nguồn cập nhật.

Các instance nên đồng bộ đồng hồ và định nghĩa sai số cho phép khi so sánh deadline UTC. Đồng hồ đơn điệu hữu ích để đo khoảng thời gian trong cùng process; với Redis shared cache, timestamp tuyệt đối cần được diễn giải nhất quán giữa máy. Không kéo dài deadline sau cache hit.

### 3.2. TTL giữ vật lý khác soft TTL

Nếu Redis đặt `EX 60` và không có bản sao khác, key biến mất sau khoảng 60 giây, nên lúc 09:01 không thể đọc payload cũ để thực hiện SWR. Muốn phục vụ tới 09:03, cache phải giữ payload đủ lâu, ví dụ TTL vật lý 180 giây tính từ nạp (hoặc dài hơn nếu có lý do và vẫn kiểm tra hard cutoff). Ngược lại, key còn tồn tại tới 09:03 **không có nghĩa** được trả liên tục tới mốc đó: từ 09:01:30 phải phân loại lỗi nguồn trước khi fallback.

Eviction do `maxmemory` hoặc `maximumSize` có thể làm mất entry trước hạn; serve stale do vậy chỉ là khả năng khi còn payload, trừ khi kiến trúc có giải pháp giữ bản sao riêng được thiết kế rõ.

## 4. Stale-while-revalidate: trả cũ trong lúc làm mới

SWR phù hợp khi:

- Có tập khóa nóng bị truy cập lặp lại, làm mới từ nguồn có độ trễ đáng kể.
- Dữ liệu cũ được nghiệp vụ cho phép trong một cửa sổ ngắn đã định nghĩa.
- Có thể phối hợp refresh để không biến mỗi stale hit thành một lần truy vấn nguồn.
- Mọi sự kiện invalidation và kiểm tra quyền vẫn có hiệu lực.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant Cache
    participant DB as Nguồn chuẩn
    C->>API: GET danh mục
    API->>Cache: Lookup theo key
    Cache-->>API: Entry stale trong SWR window
    API->>API: Kiểm tra schema, quyền, invalidation
    API->>API: Thử nhận quyền refresh per-key
    API-->>C: Trả value cũ được phép
    API->>DB: Refresh bất đồng bộ (một loader)
    DB-->>API: Dữ liệu mới
    API->>Cache: Ghi envelope mới nếu version hợp lệ
~~~

Ở lần đọc stale đầu tiên, một loader có thể được khởi động; các request khác trong cửa sổ SWR vẫn dùng value cũ mà không cùng tải nguồn. Nếu loader bị treo, cần timeout và cơ chế hết hạn quyền refresh. Việc **không nhận quyền refresh** không đồng nghĩa phải trả lỗi, miễn là entry vẫn đáp ứng các điều kiện phục vụ stale.

### 4.1. Phân biệt refresh-ahead và SWR

*Refresh-ahead* cố làm mới key trước hoặc gần thời điểm hết fresh, theo truy cập/lịch. SWR là **quy tắc cho phép trả cũ** trong lúc revalidation diễn ra. Hai cơ chế có thể kết hợp nhưng không đồng nhất. Một cache có refresh-ahead vẫn cần giới hạn số loader và hard cutoff; một cache có SWR không nhất thiết chạy refresh nền đúng giờ nếu không có request hoặc scheduler.

## 5. Stale-if-error: chỉ fallback nếu nguồn thật sự lỗi

Trong cửa sổ SIE-only, API **thử nguồn**; nếu nguồn trả giá trị mới thì phục vụ mới. Nếu nguồn xác nhận không có bản ghi, xử lý not-found. Chỉ khi nguồn lỗi tạm thời **được chính sách cho phép** mới được dùng payload stale vẫn còn trong deadline.

~~~text
GET entry age = 100s (sau SWR, trước hard cutoff)
    |
    +-- Source FOUND(v12)             -> trả v12, ghi envelope mới
    +-- Source CONFIRMED_NOT_FOUND    -> invalidate cũ, xử lý not found
    +-- Source TIMEOUT/503            -> có thể trả stale v11
    +-- Source AUTH_DENIED            -> từ chối, không dùng stale
    +-- Entry vượt hard cutoff       -> không trả stale
~~~

| Tình huống nguồn | Có thể dùng SIE? | Giải thích |
| --- | --- | --- |
| Mất kết nối, timeout, `503` tạm thời | Có điều kiện | Nguồn không trả được câu trả lời; phải nằm trong ngân sách stale |
| `500`, `502`, `504` | Có điều kiện | Phải có chính sách lỗi rõ ràng và ghi metric |
| Trả dữ liệu mới thành công | Không | Có dữ liệu mới, không cần fallback |
| Trả 404 xác nhận từ nguồn có thẩm quyền | Không | Không còn là lỗi tạm thời; phải xử lý invalidation |
| Từ chối quyền, khóa tài khoản | Không | Không được dùng cache để vượt quyết định bảo mật |
| Client gửi đầu vào sai | Không | Lỗi validation không phải outage |
| `429` rate limit | Tùy hợp đồng | Không tự coi mọi `429` là lỗi cho phép stale |
| Payload cache decode hỏng | Không với payload đó | Không thể tin giá trị cũ |

**Không kéo dài tuổi dữ liệu trong lúc fallback.** Mẫu sau là sai:

~~~text
if sourceFailed:
    cache.set(staleValue, ttl=300s)   # biến một entry cũ thành fresh giả
    return staleValue
~~~

Giữ nguyên `loadedAt`/`sieUntil`, chỉ nạp envelope mới khi có xác minh nguồn hợp lệ. Khi tới hard cutoff, phải dừng phục vụ stale kể cả khi muốn giữ availability.

## 6. Luồng quyết định tổng hợp

~~~mermaid
flowchart TD
    A["Request đọc"] --> B["Xác thực, kiểm tra quyền, tạo key"]
    B --> C["Tra cache và kiểm tra schema/version/invalidation"]
    C --> D{"Entry hợp lệ?"}
    D -->|"Không"| E["Đọc nguồn chuẩn"]
    D -->|"Có"| F{"now trước freshUntil?"}
    F -->|"Có"| G["Trả fresh"]
    F -->|"Không"| H{"now trước swrUntil?"}
    H -->|"Có"| I["Trả stale + điều phối refresh"]
    H -->|"Không"| E
    E --> J{"Kết quả nguồn?"}
    J -->|"FOUND"| K["Ghi value mới có version check, trả mới"]
    J -->|"CONFIRMED_NOT_FOUND"| L["Invalidate cũ, xử lý not found"]
    J -->|"Transient failure"| M{"Entry cũ còn hạn SIE và được phép stale?"}
    M -->|"Có"| N["Trả stale, ghi metric source-error"]
    M -->|"Không"| O["Trả lỗi phù hợp"]
~~~

### 6.1. Pseudocode điều phối

~~~text
read(req):
    principal = authenticate(req)
    authorize(principal, req)
    key = canonicalKey(req)
    e = cache.getBestEffort(key)

    if e exists and (!schemaCompatible(e) or invalidated(e, req)):
        e = NONE

    now = currentTime()
    if e exists and now < e.freshUntil:
        metric("fresh_hit")
        return e.value

    if e exists and now < e.swrUntil:
        scheduleAtMostOneRefresh(key, req, e.sourceVersion)
        metric("stale_swr", age(e))
        return e.value

    try:
        result = source.read(req)
        if result is CONFIRMED_NOT_FOUND:
            invalidateRelevantEntries(key)
            return NOT_FOUND

        next = newEnvelope(result, deadlinesFromSuccessfulLoad())
        putOnlyIfNotSuperseded(key, next)
        return result.value

    catch TransientSourceFailure err:
        if e exists
           and now < e.sieUntil
           and policy.allowsStaleIfError(req, err)
           and stillNotInvalidated(e, req):
            metric("stale_sie", age(e))
            return e.value
        throw err
~~~

Đây là **mã giả**, không phải một triển khai an toàn hoàn chỉnh. `putOnlyIfNotSuperseded` cần so sánh version/generation nguyên tử; việc kiểm tra `invalidated` phải đủ tin cậy cho mức nhất quán nghiệp vụ. Lỗi cache, lỗi nguồn ngoài nhóm transient, deadline của request và đường cập nhật cần được xử lý theo kiến trúc thực tế.

### 6.2. Cache hỏng không tự tạo stale

Nếu Redis mất kết nối và không có entry L1, hệ thống không có payload nào để trả stale. Có thể bypass cache và đọc DB nếu chính sách cho phép, nhưng khi Redis outage toàn bộ lưu lượng đổ vào DB, nguy cơ quá tải tăng mạnh. Cần timeout cache ngắn, giới hạn đồng thời, circuit breaker, backpressure và theo dõi query/s nguồn.

## 7. Invalidation luôn có ưu tiên cao hơn stale

SWR/SIE cho phép dùng một bản sao **còn hợp lệ về ngữ nghĩa nhưng đã vượt mức fresh**. Chúng không cho phép trả dữ liệu đã biết sai hoặc bị thu hồi quyền.

### 7.1. Ví dụ xóa sản phẩm giữa SWR

~~~text
09:00    Cache ProductView v7, fresh 60s, SWR thêm 30s
09:01    Entry bước vào SWR
09:01:10 Admin xóa sản phẩm, transaction commit
09:01:11 Sự kiện invalidation v7 được xử lý
09:01:12 Request đọc: KHÔNG trả v7 dù chưa hết SWR
~~~

Nếu yêu cầu nghiệp vụ bắt buộc xóa hoặc thu hồi quyền có hiệu lực **ngay lập tức**, một event invalidation bất đồng bộ đến muộn là không đủ bảo đảm. Cần một đường xác minh nhất quán mạnh hơn hoặc cấm phục vụ stale trong trường hợp đó.

### 7.2. Race giữa refresh và writer

~~~text
R1 đọc stale v7, bắt đầu refresh v7.
Writer commit v8, invalidate cache v7.
R2 đọc nguồn và ghi v8 vào cache.
R1 hoàn tất muộn, thử ghi v7 trở lại.
~~~

Nếu chỉ dùng `SET key value`, worker cũ có thể ghi lùi. Có thể dùng:

- **Source version** tăng đơn điệu hoặc **generation** gắn với key/nhóm.
- So sánh version nguyên tử khi ghi, ví dụ CAS hoặc Lua script phù hợp với Redis.
- Fencing token khi refresh lease có thể hết hạn giữa chừng.
- Kiểm tra rằng value mới vẫn thuộc generation chưa bị invalidation.

Lock có TTL tự nó **không bảo đảm** an toàn: worker mất lease vẫn có thể tiếp tục chạy và ghi sau worker mới. Version fencing ở điểm ghi bảo vệ kết quả cuối.

### 7.3. Caffeine L1 và Redis L2

~~~text
Request -> Caffeine L1 -> Redis L2 -> Database
~~~

Nếu Redis đã evict entry vì sản phẩm bị xóa nhưng L1 trên instance khác vẫn chứa envelope v7, instance đó có thể tiếp tục trả stale v7. Phải có invalidation fan-out, shared generation check, TTL L1 phù hợp hoặc không dùng stale L1 cho dữ liệu yêu cầu đồng bộ chặt. Không mặc định Redis eviction xóa dữ liệu Caffeine local.

## 8. Chọn dữ liệu được phép stale

| Loại dữ liệu | SWR | SIE | Hướng quyết định |
| --- | --- | --- | --- |
| Mô tả khóa học/danh mục công khai | Có thể | Có thể | Cho phép stale ngắn; invalidation khi sửa |
| Danh sách bài viết phổ biến | Có thể | Có thể | Chú ý thứ tự và membership |
| Ảnh/asset có content hash/version | Phù hợp | Phù hợp | Dữ liệu immutable dễ giữ bản sao |
| Kết quả tìm kiếm nhiều filter | Tùy workload | Tùy nghiệp vụ | Cardinality cao, TTL dài có thể tốn bộ nhớ |
| Giá có giờ áp dụng bắt buộc | Hạn chế | Rất hạn chế | Không trả giá sai sau thời điểm hiệu lực |
| Tồn kho quyết định checkout | Thường không | Không | Cần kiểm tra/tạo reservation tại nguồn phù hợp |
| Số dư, hạn mức, quyền thanh toán | Không | Không | Yêu cầu nhất quán/độ đúng cao |
| Quyền xem tài liệu, khóa tài khoản | Không | Không | Không để stale làm chậm thu hồi quyền |
| Negative cache “ID chưa tồn tại” | Không mặc định | Không mặc định | Có thể che khuất ID mới được tạo |

Quyết định phải xuất phát từ mức sai lệch được sản phẩm chấp thuận, quy tắc cập nhật, quyền chia sẻ value và tác hại nếu dữ liệu cũ. Một endpoint có thể phải **tách projection**: metadata công khai được SWR, còn quyền truy cập và giá cá nhân hóa đọc qua cơ chế khác.

### 8.1. Negative cache không giống positive stale

Sentinel `NOT_FOUND` có thể được cache với TTL ngắn khi nguồn xác nhận đối tượng thực sự không tồn tại. Khi một đối tượng vừa được tạo, sentinel trở thành sai. Không phục vụ sentinel đã hết hạn chỉ vì nguồn lỗi; timeout mang nghĩa **chưa biết**, không phải “vẫn chưa tồn tại”. Khi create commit, phải invalidate sentinel liên quan hoặc dùng version/generation theo yêu cầu đọc sau ghi.

## 9. Redis: giữ payload đủ lâu và tự kiểm tra deadline logic

Ví dụ dùng Redis lưu serialized envelope:

~~~text
SET catalog:course-public:v3:t17:id735 "<serialized-envelope>" EX 180
~~~

Đây là ý tưởng; chuỗi `"<serialized-envelope>"` phải được thay bằng value đã serialize thật. TTL vật lý 180 giây cho phép entry còn tồn tại tới hard cutoff theo ví dụ (trừ khi bị eviction/xóa sớm). **Application phải đọc các deadline logic**:

~~~text
0 - 60s:       Fresh hit -> trả ngay
60 - 90s:      SWR hit -> trả cũ, điều phối refresh
90 - 180s:     Thử nguồn; nếu lỗi hợp lệ mới trả cũ
>= 180s:       Không được trả cũ
~~~

Đặt `EX 60` sẽ làm mất payload ngay lúc cần SWR. Đặt `EX 180` nhưng trả thẳng mọi key còn tồn tại cũng sai vì bỏ qua điều kiện SIE và invalidation. TTL giữ vật lý có thể dài hơn cutoff để phục vụ vận hành; phải chặn về mặt logic tuyệt đối.

### 9.1. Phối hợp refresh giữa instance

Một hệ thống nhiều instance có thể dùng lease/lock theo key để tránh nhiều loader cùng cập nhật. Thiết kế cần:

1. Lease ngắn, có token chủ sở hữu và timeout.
2. Worker mất lease không được vô điều kiện ghi kết quả đến muộn.
3. Version/generation check tại thao tác ghi cuối.
4. Giới hạn tải refresh toàn hệ thống và retry có backoff.
5. Cơ chế khôi phục nếu worker giữ quyền refresh rồi chết.

Đối với một key rất nóng, jitter TTL giữa **nhiều key** không tự ngăn hàng trăm request cùng miss đúng key đó. Cân nhắc single-flight, refresh-ahead và coordination xuyên instance nếu đo đạc cho thấy DB bị quá tải.

### 9.2. Ngân sách dung lượng

Giữ entry đến 180 giây thay vì 60 giây có thể làm tăng working set. Nếu trung bình 100.000 key có value 2 KiB được giữ đồng thời, dữ liệu thô xấp xỉ 195 MiB, chưa tính key, serializer, metadata, allocator, fragmentation, replica và buffer. Eviction có thể làm entry biến mất dù chưa tới `sieUntil`; điều đó thường dẫn tới miss, không được tự giả tạo dữ liệu cũ. Theo dõi memory, expired/evicted keys, stale served và tải nguồn.

## 10. Caffeine: refresh và expire là hai cơ chế khác nhau

Ví dụ Caffeine `LoadingCache`:

~~~java
LoadingCache<String, CourseView> cache = Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofSeconds(180))
    .maximumSize(10_000)
    .build(key -> repository.loadCourse(key));
~~~

Diễn giải:

- `refreshAfterWrite(60s)` cho phép entry được làm mới khi có truy cập sau 60 giây. Nó **không tự có nghĩa** một job refresh chắc chắn chạy đúng thời điểm 60 giây.
- Khi refresh đang diễn ra, giá trị cũ có thể tiếp tục được trả theo hành vi của `LoadingCache`. Lỗi refresh cần được đo và xử lý theo API/provider.
- `expireAfterWrite(180s)` kiểm soát tuổi entry theo lần ghi/cập nhật thành công; có thể bị eviction vì `maximumSize` sớm hơn.

**Cấu hình này chưa tự hiện thực chính xác chính sách ở phần 3**: SWR đến 90s, sau đó chỉ SIE tới 180s khi nguồn lỗi hợp lệ. Để làm đúng cần một lớp điều phối/envelope kiểm tra deadline và phân loại lỗi. Không đồng nhất `refreshAfterWrite` với stale-if-error có hard cutoff.

## 11. Spring Cache không tự cung cấp SWR/SIE đầy đủ

Một phương thức được gắn `@Cacheable`:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId"
)
public CoursePublicView getCourse(long tenantId, long courseId) {
    return repository.loadCourse(tenantId, courseId);
}
~~~

Trong cấu hình Spring Cache thông thường, annotation giải quyết cache lookup/load theo cache manager, nhưng **không tự quyết định** khi nào có thể trả stale sau fresh TTL, loại lỗi nào cho phép stale-if-error, hay cách giới hạn nhiều refresh đồng thời. Nếu cần các chính sách này, phải dùng một cache decorator/service có logic envelope, loader, version và invalidation phù hợp. TTL được cấu hình tại Caffeine/Redis provider; không tự suy ra từ `@Cacheable`.

Một lớp phục vụ có thể trả:

~~~text
ReadResult:
  value
  freshness = FRESH | STALE_SWR | STALE_SIE
  loadedAt
  sourceVersion
~~~

Nếu API muốn thông báo về độ mới, cần cân nhắc hợp đồng response, headers và nhu cầu người dùng thay vì âm thầm coi stale như fresh.

## 12. HTTP Cache-Control khi dùng browser/CDN/proxy

Đối với **response công khai** được phép cache trên HTTP layer, có thể dùng:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=120
~~~

Về ngữ nghĩa:

- `max-age=60`: tuổi tươi được phép tới 60 giây theo quy tắc tính tuổi HTTP.
- `stale-while-revalidate=30`: cache hỗ trợ chỉ thị có thể trả response cũ thêm 30 giây trong lúc revalidate.
- `stale-if-error=120`: cache hỗ trợ chỉ thị có thể dùng response cũ khi có lỗi phù hợp, trong cửa sổ tối đa 120 giây sau thời hạn fresh.

Theo đó, mốc thời gian ví dụ tương ứng fresh đến 60s, SWR tới 90s và SIE có thể tới 180s tính theo **tuổi HTTP của response**. Tuổi HTTP còn có `Age`, `Date` và các quy tắc của cache; không mặc định reset tuổi khi response được phục vụ lại từ một cache trung gian.

Việc CDN/browser/proxy có hỗ trợ và áp dụng các extension directives thế nào phụ thuộc hệ thống thực tế. Cần kiểm thử revalidation, lỗi mạng và trường hợp hết hạn tại đúng tầng cache sử dụng.

### 12.1. Header bảo mật

Không gửi `public` cho response chứa token, dữ liệu người dùng, quyền riêng hoặc giá cá nhân hóa mà không có cơ chế chia sẻ an toàn. Dùng `private` hoặc `no-store` khi hợp đồng yêu cầu, cùng `Vary` và key variants nếu có nhiều bản biểu diễn. Một số chỉ thị như `must-revalidate` ràng buộc khả năng phục vụ stale theo quy tắc cache HTTP; tránh kết hợp các chỉ thị có ngữ nghĩa mâu thuẫn. Header HTTP không khiến Redis hay Caffeine tự động tuân theo SWR/SIE.

## 13. Đo đúng cả hiệu năng lẫn độ cũ

Nếu 30% lượt đọc cache là stale hit, chỉ báo cáo hit rate 95% có thể gây hiểu lầm. Nên phân loại:

| Metric logic | Nhãn/giá trị | Mục đích |
| --- | --- | --- |
| `cache_reads_total` | `fresh_hit`, `stale_swr`, `stale_sie`, `miss` | Hiểu tỉ lệ phục vụ theo độ mới |
| `stale_age_seconds` histogram | p50/p95/p99/max | Kiểm soát tuổi dữ liệu thực sự đã trả |
| `refresh_total` | started, success, failure, skipped_lock | Phát hiện refresh storm/kẹt |
| `refresh_duration_seconds` | p95/p99 | Nguồn làm mới mất bao lâu |
| `hard_expired_rejected_total` | Count | Xác nhận hard cutoff được thực thi |
| `invalidation_stale_blocked_total` | Count | Bảo vệ correctness khi nguồn đổi |
| `cache_evictions_total`, memory | Count/bytes | Xem khả năng giữ payload sau soft TTL |
| DB query/s, connection wait | Số lượt truy vấn, độ trễ | Đo tải nguồn và hiệu quả điều phối |
| API p95/p99, error rate | Theo endpoint | Cải thiện latency và availability thực tế |

Các tên là **minh họa**, có thể ánh xạ vào Micrometer/OpenTelemetry/Prometheus. Không ghi user ID, token hoặc full key vào metric label vì cardinality và nguy cơ lộ dữ liệu.

### 13.1. SLO minh họa

Với metadata công khai:

- p95 API ≤ 180 ms tại 300 request/giây.
- Fresh = 60s; SWR kết thúc ở age 90s; SIE cắt tuyệt đối ở age 180s.
- Không response nào được trả stale sau `sieUntil` hoặc sau invalidation đã áp dụng.
- Mỗi key có số loader refresh được kiểm soát, DB không bị burst khi TTL hàng loạt.
- Nếu nguồn lỗi 5 phút, khi vượt hard cutoff API trả lỗi thích hợp thay vì tiếp tục trả bản cũ.

Những con số trên chỉ là **giả định để thực hành**, không phải ngưỡng áp dụng chung.

### 13.2. Độ trễ tốt hơn chưa đủ

~~~text
Trước serve-stale: p95 = 310 ms, DB reads = 520/s
Sau serve-stale:   p95 = 120 ms, DB reads = 140/s, stale = 10%
~~~

Nếu 10% response stale đều trong ngân sách 30 giây của dữ liệu công khai, cải thiện có thể đáng giá. Nếu 10% đó chứa quyết định quyền hoặc số dư, kết quả là không đạt dù p95 tốt hơn. Luôn đánh giá đồng thời **latency, tải nguồn, freshness, tính đúng đắn và bộ nhớ**.

## 14. Bộ ca kiểm thử thiết yếu

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Fresh | Entry age 20s, fresh TTL 60s | Trả ngay |
| Vừa qua soft TTL | Age 61s | Trả stale trong SWR, refresh có kiểm soát |
| Cuối SWR | Age 89s, source chậm | Có thể trả stale SWR |
| Sau SWR, source khỏe | Age 95s, source trả mới | Đọc nguồn, trả mới |
| Sau SWR, source lỗi | Age 95s, SIE được phép | Có thể trả stale và ghi metric |
| Sau hard cutoff | Age ≥ 180s, source timeout | Không trả stale |
| Nguồn xác nhận 404 | Entry stale còn giữ | Không trả giá trị đã bị xóa |
| Thu hồi quyền | Invalidation/authorization đổi | Không dùng stale để vượt quyền |
| Refresh cũ đến muộn | v7 về sau v8 | Không ghi v7 đè v8 |
| Refresh lease hết hạn | Hai loader đồng thời | Version/fencing bảo vệ kết quả |
| Redis eviction sớm | Payload bị loại trước hard cutoff | Miss, không tự tạo stale |
| Caffeine stale, Redis invalidated | L1 còn v7, L2 đã xóa | Không vi phạm freshness cam kết |
| Cache lạnh, nguồn lỗi | Chưa có entry | Không có stale để trả |
| Lệch đồng hồ instance | Hai node có clock skew | Không vượt tuổi cho phép |
| Negative sentinel đã hết hạn | ID có thể vừa được tạo | Không trả 404 từ sentinel cũ |
| Refresh lỗi liên tục | Nguồn lỗi qua nhiều cửa sổ | Không reset `loadedAt`/`sieUntil` |

Đối với race đồng thời, kiểm thử tích hợp với provider thật khi cần xác minh CAS, khóa theo key và hành vi expiration; mock không đủ để tái hiện mọi thứ tự GET/SET/invalidation.

## 15. Bài tập tình huống

Một hệ thống bán tour có bốn luồng:

1. **Mô tả điểm đến**: cập nhật ít, cho phép cũ tối đa 3 phút.
2. **Giá tour**: sau khi chỉnh giá, mọi người phải thấy giá mới theo thời điểm có hiệu lực.
3. **Ghế trống lúc checkout**: mỗi đơn phải được kiểm tra với nguồn và giới hạn đặt chỗ.
4. **Top 10 điểm đến**: cập nhật mỗi giờ, cho phép stale tối đa 5 phút khi nguồn tạm lỗi.

Ứng dụng chạy 8 instance Spring Boot, dùng Caffeine L1 và Redis L2. Redis đang đặt TTL 180s, còn code API hiện trả ngay mọi payload mà Redis `GET` tìm thấy.

**Yêu cầu:** (1) Luồng nào nên cân nhắc SWR/SIE? (2) Thiết kế fresh/SWR/SIE cho mô tả điểm đến trong giới hạn 3 phút. (3) Vì sao Redis TTL 180s chưa đủ? (4) Nếu quản trị viên xóa điểm đến trong cửa sổ SWR, cần làm gì? (5) Khi Caffeine còn bản cũ nhưng Redis đã invalidate, chuyện gì có thể xảy ra? (6) Khi 8 instance cùng thấy stale, làm sao giảm refresh trùng? (7) Các metric và kiểm thử quan trọng nhất là gì?

### 15.1. Gợi ý lời giải

**1.** Metadata công khai và top 10 có thể dùng serve stale trong giới hạn nghiệp vụ, nếu được xử lý invalidation. Giá có giờ hiệu lực và số ghế lúc checkout không phù hợp stale ở đường quyết định giao dịch.

**2.** Ví dụ: fresh 60s, SWR tới 90s, SIE tới 180s tính từ lần nạp/xác minh thành công. Không gia hạn cửa sổ nếu refresh lỗi.

**3.** TTL vật lý chỉ nói key có tồn tại. Từ 90s đến 180s, value chỉ được trả khi nguồn lỗi; nếu bị invalidation thì dù key còn cũng không được trả.

**4.** Vô hiệu bản cũ ở mọi tầng, ngăn refresh đang chạy ghi lại version cũ. Nếu phải có hiệu lực ngay và event có độ trễ, cần cách xác minh mạnh hơn.

**5.** Caffeine local có thể tiếp tục trả dữ liệu sai, nên phải kiểm soát invalidation propagation, generation và tuổi tại L1.

**6.** Single-flight theo key trong từng instance, coordination/lease giữa các instance khi cần, giới hạn concurrent loads và version fencing.

**7.** Đo fresh/SWR/SIE/miss riêng, stale age, refresh failures, DB query/s, p95/p99, RAM/eviction; thử nguồn lỗi, hard cutoff, invalidation giữa SWR, hai loader, L1/L2 lệch và clock skew.

## 16. Checklist thiết kế và review

~~~text
Endpoint/projection có được phép trả stale không?
Trường nào bị cấm stale: quyền, thanh toán, giá có hiệu lực, tồn kho?
FreshUntil, swrUntil, sieUntil được tính từ thời điểm nào?
Có reset deadline khi refresh lỗi không? (Không)
Provider có giữ payload đủ lâu tới hard cutoff không?
Những loại lỗi nguồn nào cho phép stale-if-error?
Nếu nguồn xác nhận NOT_FOUND thì có xóa stale không?
Nếu giờ hiện tại đã vượt hard cutoff, API trả gì?
Key có đủ tenant, locale, quyền và schema version?
Invalidate sau commit và fan-out tới L1/L2 như thế nào?
Refresh có per-key coordination và timeout không?
Fencing/sourceVersion có ngăn ghi đè ngược không?
Negative cache có chính sách TTL riêng không?
Mức tăng RAM khi giữ entry sau soft TTL có chấp nhận được?
Có kiểm thử cold start, cache outage, clock skew và race refresh?
Metrics có phân biệt fresh, SWR, SIE, miss và hard-expired không?
Đã đo p95/p99, stale age, nguồn, memory, lỗi và SLO freshness?
~~~

**Ghi nhớ:** Soft expiration là thời điểm nên làm mới; quyền **trả dữ liệu cũ** sau mốc đó phải được định nghĩa bằng hợp đồng độ mới, loại dữ liệu, trạng thái nguồn và invalidation. SWR cho phép phục vụ stale trong một cửa sổ ngắn khi refresh; SIE chỉ dùng stale khi nguồn có lỗi phù hợp; hard cutoff luôn giới hạn tuổi tối đa. Redis, Caffeine và Spring Cache cung cấp công cụ lưu trữ, còn tính đúng đắn của quyết định serve stale phải được thiết kế và kiểm chứng rõ ràng.
