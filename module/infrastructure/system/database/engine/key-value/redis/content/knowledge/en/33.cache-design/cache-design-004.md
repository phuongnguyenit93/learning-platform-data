# TTL tuyệt đối, thời hạn trượt và làm mới trước hạn trong Redis

Trong thiết kế bộ nhớ đệm (cache), chọn thời điểm hết hạn quan trọng không kém chọn dữ liệu để lưu. Một khóa Redis có thể hết hạn sau một khoảng thời gian cố định, được gia hạn mỗi khi có truy cập hợp lệ, hoặc được làm mới chủ động trước khi hết hạn. Ba cách này có ảnh hưởng khác nhau đến độ mới dữ liệu, độ trễ, tải hệ thống nguồn và lượng bộ nhớ sử dụng.

Bài học tập trung vào Redis trong hệ thống dùng cache cho dữ liệu ứng dụng, phiên đăng nhập, cấu hình và dữ liệu được truy cập nhiều. Các ví dụ dùng khóa String để minh họa, nhưng các nguyên tắc tuổi thọ khóa cũng áp dụng cho Hash, Set, Sorted Set và những cấu trúc Redis khác. Mục tiêu là chọn được chính sách phù hợp và triển khai mà không vô tình giữ dữ liệu cũ hoặc tạo nhiều truy vấn đồng thời về hệ thống nguồn.

## 1. Phân biệt thời gian tồn tại và thời gian dữ liệu còn đáng tin

**TTL (time to live)** là khoảng thời gian còn lại trước khi Redis coi một khóa là hết hạn. TTL trả lời câu hỏi *khóa còn tồn tại bao lâu?*, trong khi chính sách làm mới trả lời câu hỏi *giá trị hiện tại còn đủ mới để sử dụng không?* Hai câu hỏi có thể có đáp án khác nhau.

Ví dụ, một giá sản phẩm trong cache có TTL 5 phút. Sau 4 phút, khóa vẫn tồn tại nhưng giá tại nguồn có thể đã thay đổi. Ngược lại, một dữ liệu có thể còn chính xác sau 20 phút nhưng bị xóa khỏi Redis vì bộ nhớ thiếu và chính sách eviction cho phép loại bỏ khóa.

| Chính sách | Thời điểm hết hạn hoặc làm mới | Hành vi khi đọc | Phù hợp với |
|---|---|---|---|
| **TTL cố định / hết hạn tuyệt đối** | Có hạn chót xác định khi ghi; không dời theo lượt đọc | Đọc bình thường, không gia hạn | Danh mục sản phẩm, kết quả tính toán, mã ưu đãi có giờ kết thúc |
| **TTL trượt (sliding expiration)** | Hết hạn sau một khoảng *không hoạt động* | Truy cập hợp lệ gia hạn thời gian còn lại | Phiên hoạt động, trạng thái tạm gắn với người dùng |
| **Làm mới trước hạn (refresh-ahead)** | Chủ động lấy dữ liệu mới khi khóa sắp hết hạn | Thường trả bản cache hiện tại và làm mới bất đồng bộ | Dữ liệu đọc nhiều, chi phí tải từ nguồn cao, cần tránh tăng đột biến độ trễ |

**Hai nghĩa thường gặp của “TTL tuyệt đối” cần được phân biệt:**

- *TTL cố định tính từ lúc ghi*: ghi khóa với `EX 300`, nghĩa là khóa hết hạn sau 300 giây kể từ lần ghi đó. Các lượt `GET` không thay đổi mốc này.
- *Thời điểm hết hạn tuyệt đối*: ghi với `EXAT <epoch-seconds>` hoặc `PXAT <epoch-milliseconds>`, nghĩa là khóa hết hạn tại một mốc thời gian lịch cụ thể. Cách này thích hợp khi mọi bản sao phải tuân thủ cùng một hạn chót, ví dụ thời điểm chương trình khuyến mãi kết thúc.

TTL cố định cũng tạo ra một hạn chót sau khi ghi. Điểm khác biệt là `EX` nhận **thời lượng**, còn `EXAT` nhận **thời điểm**. Không nên dùng `EX` để mô tả một hạn chót cố định nếu các máy có thể ghi cache vào các thời điểm khác nhau.

## 2. TTL cố định và thời điểm hết hạn tuyệt đối

### 2.1. Tạo khóa với TTL cố định

```redis
SET cache:product:42 '{"id":42,"price":199000}' EX 300
TTL cache:product:42
GET cache:product:42
TTL cache:product:42
```

`SET ... EX 300` thiết lập TTL 300 giây ngay khi ghi. `GET` chỉ đọc dữ liệu; không tự gia hạn TTL. Giả sử ghi lúc 12:00:00 thì khóa có hạn chót khoảng 12:05:00. Dù có 1 hay 10.000 lần đọc trong thời gian đó, mốc hết hạn vẫn giữ nguyên nếu không có lệnh khác thay đổi khóa hoặc TTL.

Với hạn chót dùng chung, ví dụ mốc `1893456000` tương ứng ngày 01/01/2030 lúc 00:00:00 UTC, có thể viết:

```redis
SET campaign:new-year-2030 '{"enabled":true}' EXAT 1893456000
```

Trong Redis, các tùy chọn thường dùng là:

| Lệnh hoặc tùy chọn | Ý nghĩa |
|---|---|
| `SET key value EX n` | Hết hạn sau `n` giây kể từ lúc ghi |
| `SET key value PX n` | Hết hạn sau `n` mili giây kể từ lúc ghi |
| `SET key value EXAT t` | Hết hạn tại Unix timestamp `t`, đơn vị giây |
| `SET key value PXAT t` | Hết hạn tại Unix timestamp `t`, đơn vị mili giây |
| `EXPIRE key n` / `PEXPIRE key n` | Đổi thời gian sống của khóa đang có theo khoảng thời gian |
| `EXPIREAT key t` / `PEXPIREAT key t` | Đặt lại thời điểm hết hạn của khóa đang có |
| `TTL key` / `PTTL key` | Đọc thời gian còn lại theo giây / mili giây |
| `PERSIST key` | Bỏ thời hạn hết hạn của khóa; chỉ dùng khi thật sự muốn khóa không có TTL |

`EXAT` và `PXAT` dùng Unix timestamp nên cần nhất quán về đồng hồ hệ thống và cách chuyển đổi múi giờ. Nếu hạn chót đã qua, khóa được coi là hết hạn ngay. Với các dữ liệu có hạn pháp lý hoặc nghiệp vụ tuyệt đối, hệ thống nên kiểm tra hạn đó ở tầng nghiệp vụ, thay vì chỉ dựa vào việc khóa còn xuất hiện trong cache.

### 2.2. Đặc tính vận hành cần nắm

- `TTL` trả về `-2` khi khóa không tồn tại, `-1` khi khóa tồn tại nhưng không có hạn hết hiệu lực, và số giây còn lại trong các trường hợp khác. `PTTL` dùng cùng quy ước với đơn vị mili giây. Một giá trị `-1` bất ngờ có thể báo hiệu lỗi ghi cache không kèm TTL.
- Redis hết hạn khóa theo cả cơ chế kiểm tra khi truy cập và dọn dẹp nền. Việc thu hồi bộ nhớ vật lý có thể trễ một chút, nhưng thao tác đọc sẽ không trả về khóa đã quá hạn theo đồng hồ Redis.
- `SET key value` thông thường **thay thế giá trị và xóa TTL cũ** nếu không chỉ định thời hạn mới hoặc `KEEPTTL`. Vì vậy mỗi lần cập nhật cache bằng `SET` cần chủ động quyết định lại TTL.
- TTL không đảm bảo khóa tồn tại đến hết thời hạn. Redis vẫn có thể loại bỏ cache sớm theo chính sách eviction khi chạm giới hạn bộ nhớ.
- Xóa hoặc sửa dữ liệu nguồn thường cần **vô hiệu hóa cache chủ động** (`DEL` hay cơ chế phiên bản). Chỉ chờ TTL có thể khiến người dùng tiếp tục thấy dữ liệu đã cũ trong phần còn lại của thời hạn.

### 2.3. Khi nào chọn TTL cố định?

Chọn chính sách này khi việc truy cập nhiều không làm dữ liệu đáng tin hơn. Giá sản phẩm, quyền truy cập được cache, cấu hình có thể thay đổi, hay câu trả lời API từ hệ thống ngoài đều thường thuộc nhóm này. TTL nên dựa vào tốc độ thay đổi dữ liệu và mức độ chấp nhận sai lệch, không dựa thuần túy vào số lượt đọc.

Ví dụ, thông tin sản phẩm cho phép trễ 5 phút có thể dùng TTL 300 giây kết hợp xóa cache khi có sự kiện cập nhật giá. Riêng giá hiển thị có thể cache ngắn, nhưng số tiền thực sự phải tính lại hoặc xác nhận trong quy trình đặt hàng.

## 3. TTL trượt: hết hạn sau một khoảng không hoạt động

Với TTL trượt, mỗi lần truy cập *được tính là hoạt động* sẽ đưa hạn chót về `thời điểm truy cập + khoảng thời gian chờ`. Nếu thời gian chờ là 30 phút, một phiên hoạt động đều đặn có thể duy trì nhiều giờ; sau 30 phút không có hoạt động đủ điều kiện, phiên sẽ hết hạn.

Ví dụ tiến trình thời gian:

```text
12:00  Tạo phiên, TTL = 30 phút   -> hạn chót 12:30
12:20  Có hoạt động hợp lệ         -> hạn chót 12:50
12:45  Có hoạt động hợp lệ         -> hạn chót 13:15
13:15  Không có hoạt động mới      -> phiên hết hạn
```

### 3.1. Đọc và gia hạn nguyên tử bằng GETEX

Đối với khóa String trên Redis 6.2 trở lên, `GETEX` vừa trả giá trị vừa thay đổi thời hạn hết hạn trong **một lệnh nguyên tử**:

```redis
SET session:user:42 '{"userId":42,"role":"viewer"}' EX 1800
GETEX session:user:42 EX 1800
TTL session:user:42
```

Mỗi lần `GETEX ... EX 1800` thành công sẽ tạo một khoảng chờ mới 30 phút. Nếu khóa đã hết hạn, lệnh trả về nil và không tự tạo lại phiên. Vì `GETEX` vừa đọc vừa ghi metadata TTL, đây là thao tác có tác dụng phụ; chỉ gọi ở các request thực sự được phép gia hạn thời gian hoạt động.

Không nên ghép `GET key` rồi `EXPIRE key 1800` một cách tùy tiện. Hai lệnh riêng biệt có khoảng hở: khóa có thể bị xóa, thay thế hoặc tái tạo bởi request khác giữa hai thao tác. Khi cần đọc dữ liệu kiểu Hash hoặc cấu trúc khác, `GETEX` không áp dụng; có thể dùng Lua script thực thi thao tác đọc phù hợp và `EXPIRE` trong cùng một lần chạy, với điều kiện cân nhắc chi phí của thao tác đọc.

### 3.2. TTL trượt và thời hạn tối đa của phiên là hai yêu cầu khác nhau

Trong quản lý phiên, thường phải đồng thời thỏa mãn:

1. **Idle timeout**: hết hạn sau 30 phút không hoạt động.
2. **Absolute timeout**: dù hoạt động liên tục, phiên vẫn hết hạn tối đa 8 giờ sau khi đăng nhập.

Nếu chỉ gọi `GETEX session EX 1800`, người dùng có thể kéo dài phiên vô hạn bằng các request định kỳ. Có thể tính hạn chót mới như sau:

```text
idleTimeout = 30 phút
absoluteDeadline = loginTime + 8 giờ
nextDeadline = min(thời điểm hiện tại + idleTimeout, absoluteDeadline)
GETEX session:<id> EXAT <nextDeadline_unix_seconds>
```

Giá trị `absoluteDeadline` phải được xác thực hoặc bảo vệ khỏi chỉnh sửa và giữ nhất quán giữa các request. Cần tính đến độ lệch đồng hồ giữa máy ứng dụng và Redis. Ở hệ thống xác thực quan trọng, tầng xác thực vẫn phải kiểm tra hạn phiên tối đa và việc thu hồi phiên; TTL Redis chỉ là một phần cơ chế thực thi.

**Hoạt động nào nên gia hạn phiên?** Một request trang được người dùng chủ động gửi có thể được tính, nhưng các tác vụ tự động như polling nền, telemetry hoặc health check không nhất thiết được tính. Nếu mọi lần đọc đều gia hạn, một tab không sử dụng vẫn có thể giữ phiên sống mãi. Đây là quyết định nghiệp vụ, cần định nghĩa trước khi chọn lệnh Redis.

### 3.3. Hạn chế của TTL trượt

TTL trượt giữ các khóa được truy cập thường xuyên lâu hơn dự kiến. Nếu dữ liệu nguồn thay đổi mà không có invalidation, những khóa "nóng" có thể giữ dữ liệu sai rất lâu. Không áp dụng TTL trượt đơn thuần cho giá, tồn kho, quyền hạn hoặc dữ liệu bắt buộc có giới hạn độ cũ rõ ràng. Ngoài ra, mọi lượt truy cập cần gia hạn đều khiến Redis thực hiện thêm thay đổi trạng thái, có tác động đến tải ghi và cơ chế sao chép.

## 4. Làm mới trước hạn (refresh-ahead)

Refresh-ahead là kỹ thuật **chủ động nạp phiên bản mới khi bản cache hiện tại vẫn còn dùng được**, thường gần thời điểm hết hạn. Mục tiêu là giảm tình huống request đầu tiên sau khi TTL hết hạn phải chờ truy vấn database hoặc API chậm.

Giả sử khóa có TTL 300 giây và việc lấy dữ liệu nguồn mất 200 mili giây. Khi thời gian còn lại giảm xuống 60 giây, một request có thể kích hoạt làm mới ở nền và vẫn nhận dữ liệu đang có. Sau khi nạp thành công, worker thay giá trị cache và đặt TTL mới. Khi thất bại, bản cũ tiếp tục sống đến hạn chót hiện tại; sau đó request sẽ xử lý theo luồng cache miss.

```mermaid
flowchart TD
    A[Request đọc cache] --> B{Chính sách TTL}
    B -->|Cố định| C[GET: trả giá trị hoặc miss]
    B -->|Trượt| D[GETEX: đọc và gia hạn]
    B -->|Refresh-ahead| E[GET và quan sát PTTL]
    E --> F{Khóa còn và gần hết hạn?}
    F -->|Không| G[Trả kết quả đọc]
    F -->|Có| H[Trả dữ liệu hiện tại]
    H --> I[Đưa công việc làm mới vào nền]
    I --> J{Giành quyền làm mới khóa?}
    J -->|Không| K[Worker khác xử lý]
    J -->|Có| L[Đọc dữ liệu từ nguồn]
    L --> M{Nạp thành công và còn quyền?}
    M -->|Có| N[Ghi dữ liệu mới với TTL mới]
    M -->|Không| O[Ghi nhận lỗi, giữ chính sách fallback]
```

### 4.1. Kích hoạt sớm bao nhiêu là đủ?

Một ngưỡng đơn giản là bắt đầu refresh khi `PTTL <= 60_000` mili giây đối với TTL 300 giây. Ngưỡng nên dựa vào thời gian phản hồi của nguồn, thời gian xếp hàng của worker và sự biến động tải. Refresh quá sớm làm tăng số lần truy vấn nguồn; quá muộn khiến khóa hết hạn trước khi bản mới sẵn sàng.

Không phải mọi khóa sắp hết hạn đều cần refresh. Với khóa ít được dùng, chấp nhận một cache miss thường tiết kiệm hơn. Thực tế có thể dùng điều kiện tổng hợp: `còn ít TTL` **và** `đang có request hoặc thuộc nhóm khóa nóng`. Nếu nhiều khóa có cùng TTL và được ghi cùng lúc, chúng có thể hết hạn cùng lúc. Thêm **jitter** (độ lệch ngẫu nhiên nhỏ) cho TTL lúc ghi hoặc ngưỡng refresh giúp phân tán tải, nhưng không được làm TTL vượt quá hạn chót nghiệp vụ tuyệt đối.

Để kiểm tra trạng thái của một String cache:

```redis
SET cache:catalog:sku:42 '{"stock":10,"price":199000}' EX 300
GET cache:catalog:sku:42
PTTL cache:catalog:sku:42
```

`GET` rồi `PTTL` là hai lệnh độc lập. Chúng đủ dùng như một tín hiệu *gợi ý* để kích hoạt refresh, nhưng kết quả TTL có thể đã thay đổi trước khi worker bắt đầu. Không xây dựng điều kiện ghi đè cache có yêu cầu nguyên tử chỉ dựa vào cặp lệnh này.

### 4.2. Chống cache stampede bằng single-flight và khóa có thời hạn

Nếu 1.000 request cùng thấy khóa gần hết hạn, chúng không được tạo 1.000 truy vấn nặng đến nguồn. Với một Redis dùng chung, mỗi khóa cache có thể có một khóa điều phối ngắn hạn:

```redis
SET lock:cache:catalog:sku:42 worker-token-123 NX PX 15000
```

`NX` nghĩa là chỉ tạo khi khóa lock chưa tồn tại; `PX 15000` giới hạn tuổi thọ lock 15 giây để một worker chết không làm chặn mãi những lần refresh sau. Chỉ worker nhận được `OK` mới được bắt đầu tải dữ liệu. Các request khác tiếp tục dùng cache hiện có trong thời gian nó còn hợp lệ.

**Không được `DEL` lock một cách vô điều kiện.** Nếu worker A bị treo quá thời gian thuê lock, worker B có thể lấy lock mới. Khi A quay lại, `DEL` trần sẽ xóa nhầm lock của B. Cần một token ngẫu nhiên riêng cho mỗi lượt lock và thao tác kiểm tra rồi xóa nguyên tử.

Tương tự, để tránh worker A đã hết quyền nhưng vẫn ghi đè kết quả của B, có thể kết hợp kiểm tra quyền, cập nhật cache và xóa lock trong một Lua script:

```lua
-- KEYS[1]: lock:cache:catalog:sku:42
-- KEYS[2]: cache:catalog:sku:42
-- ARGV[1]: token của worker hiện tại
-- ARGV[2]: giá trị JSON mới
-- ARGV[3]: TTL mới (giây nguyên dương)
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0 -- lock đã mất hoặc do worker khác giữ
end

redis.call('SET', KEYS[2], ARGV[2], 'EX', tonumber(ARGV[3]))
redis.call('DEL', KEYS[1])
return 1
```

Đây là ví dụ về thao tác **ghi cache có điều kiện sở hữu lock**, không phải toàn bộ hệ thống refresh. Chương trình phải tạo token khó trùng, kiểm tra kết quả khi lấy lock và khi chạy script, xử lý lỗi truy vấn nguồn, giới hạn số job nền, và giải phóng lock có kiểm tra token nếu job lỗi. Thời gian thuê lock phải phù hợp với thời gian xử lý thực tế; job chạy lâu hơn lease cần cơ chế gia hạn có kiểm tra quyền hoặc chấp nhận kết quả bị từ chối khi lock hết hạn.

Nếu Redis Cluster được dùng, các key trong cùng Lua script phải thuộc **cùng hash slot**. Có thể thiết kế cache key và lock key dùng cùng hash tag, chẳng hạn `cache:{catalog:sku:42}` và `lock:{catalog:sku:42}`.

Một điều quan trọng khác: lock chỉ giúp điều phối các worker cùng tuân thủ cơ chế đó. Giả sử một job đọc phiên bản 5, sau đó hệ thống nguồn chuyển sang phiên bản 6 và xóa cache, rồi job cũ ghi phiên bản 5 trở lại. Nếu luồng cập nhật và luồng refresh không cùng tuân thủ quy tắc phiên bản, dữ liệu cũ vẫn có thể xuất hiện. Với trường hợp nhạy cảm, dùng version/generation tăng đơn điệu và so sánh trước khi ghi, hoặc phối hợp invalidation với quyền ghi cache.

### 4.3. Refresh-ahead khác stale-while-revalidate

**Refresh-ahead** cố nạp dữ liệu mới *trước khi TTL vật lý hết*. Nếu refresh lỗi và cache đã hết hạn, request kế tiếp thường phải nạp lại hoặc nhận fallback.

**Stale-while-revalidate** có thể cho phép dùng dữ liệu *đã quá thời gian tươi (soft TTL)* trong một khoảng ân hạn, đồng thời làm mới ở nền. Khi áp dụng, cần phân biệt:

- `freshUntil`: sau thời điểm này, dữ liệu được coi là cũ và nên kích hoạt refresh.
- `hardUntil`: sau thời điểm này, tuyệt đối không phục vụ bản cũ.
- TTL vật lý trong Redis: phải đủ dài để chứa phần ân hạn đến `hardUntil`, nhưng việc dữ liệu còn trong Redis **không đồng nghĩa được phép trả cho người dùng**.

Ví dụ, dữ liệu thời tiết có soft TTL 300 giây, grace 60 giây và hard TTL 360 giây. Trong khoảng giây 300–360 có thể trả dữ liệu cũ kèm tác vụ refresh theo quy tắc ứng dụng. Với quyền truy cập, giá thanh toán hoặc thông tin dễ gây hậu quả khi sai, thường phải tránh phục vụ bản quá hạn mềm nếu không có yêu cầu nghiệp vụ rõ ràng.

## 5. Luồng xử lý gợi ý cho ứng dụng Java

Các hệ thống Java có thể hiện thực hóa bằng Lettuce, Jedis hoặc client Redis tương đương. Mẫu dưới đây là **mã giả** mô tả luồng, không gắn với API cụ thể của một thư viện:

```text
readWithRefreshAhead(key):
    value = redis.GET(key)

    if value exists:
        remainingMs = redis.PTTL(key)  // chỉ là tín hiệu cho refresh
        if 0 < remainingMs <= refreshThresholdMs:
            enqueueRefreshIfNeeded(key) // deduplicate, không chờ worker
        return value

    // Cache miss: dùng single-flight hoặc cơ chế giới hạn tải
    return loadWithMissProtection(key)

backgroundRefresh(key):
    token = randomUniqueToken()
    if redis.SET(lockKey(key), token, NX, PX, leaseMs) != OK:
        return

    try:
        newValue = querySourceOfTruth(key)
        if newValue is valid:
            atomicPublishIfLockOwner(lockKey(key), key, token,
                                     newValue, ttlSeconds)
    finally:
        unlockOnlyIfTokenStillMatches(lockKey(key), token)
```

Trong triển khai thực tế, `enqueueRefreshIfNeeded` phải tránh đưa vô hạn job trùng khóa vào hàng đợi. Cơ chế nạp khi miss cần giới hạn số request đồng thời về nguồn và xử lý trường hợp không lấy được lock bằng chờ có giới hạn, trả lỗi phù hợp hoặc fallback được cho phép. `SET ... NX PX` ở worker và script ghi có điều kiện giúp tránh việc worker cũ ghi sau khi mất quyền.

Không nên chạy Lua có truy vấn mạng đến database; Redis Lua chỉ thực thi logic Redis ngắn và nguyên tử. Việc gọi database luôn xảy ra ngoài Redis. Nếu dùng Redis Cluster, giữ các khóa cần thao tác nguyên tử trong cùng slot như đã nêu.

## 6. Chọn chiến lược cho từng loại dữ liệu

| Tình huống | Chiến lược đề xuất | Lý do và điều kiện |
|---|---|---|
| Danh mục hàng hóa ít thay đổi | TTL cố định 5–30 phút, invalidation khi cập nhật | Lượt xem nhiều không làm thông tin trở nên mới hơn |
| Giá và tồn kho hiển thị | TTL cố định ngắn, invalidation theo sự kiện | Bổ sung xác nhận từ nguồn lúc giao dịch; không xem cache là căn cứ duy nhất |
| Phiên đăng nhập | TTL trượt theo hoạt động hợp lệ, có absolute timeout | Giới hạn cả thời gian không hoạt động lẫn tuổi thọ tối đa |
| Cấu hình có thời điểm áp dụng cố định | `EXAT`/`PXAT` theo hạn chót, đồng thời theo dõi sự kiện thay đổi | Các lần ghi khác nhau vẫn dùng cùng mốc hết hạn |
| Hồ sơ công khai hoặc bảng xếp hạng đọc rất nhiều | TTL cố định kết hợp refresh-ahead, single-flight và jitter | Giảm cache miss hàng loạt và hạn chế độ trễ |
| Dữ liệu từ dịch vụ nguồn hay chậm | Refresh-ahead; cân nhắc soft/hard TTL nếu được phép trả stale | Giảm độ trễ khi đọc, nhưng phải định nghĩa giới hạn độ cũ |
| Quyền truy cập, token bị thu hồi | Hạn ngắn, vô hiệu hóa chủ động và kiểm tra nguồn tin cậy khi cần | Tránh kéo dài hiệu lực thông tin nhạy cảm bằng sliding TTL |

Các con số trong bảng là **điểm khởi đầu để thử nghiệm**, không phải chuẩn cố định. TTL 5 phút có thể phù hợp với tên sản phẩm nhưng quá dài cho hàng tồn kho biến động theo giây.

## 7. Những lỗi thiết kế thường gặp

### 7.1. Nhầm TTL trượt với làm mới dữ liệu

`GETEX` chỉ gia hạn thời gian sống của **giá trị hiện tại**; nó không tự gọi database để lấy giá trị mới. Nếu cache chứa giá sản phẩm cũ, mỗi lần `GETEX` tiếp tục kéo dài thời gian giá cũ được lưu. Dùng refresh-ahead hoặc invalidation nếu mục tiêu là giữ dữ liệu cập nhật.

### 7.2. Dùng SET làm mất TTL ngoài ý muốn

```redis
SET cache:product:42 '{"price":199000}' EX 300
SET cache:product:42 '{"price":189000}'
TTL cache:product:42
```

Lệnh `SET` thứ hai bỏ TTL, nên `TTL` trả `-1`. Nếu cần bảo toàn thời hạn cũ, có thể dùng `SET ... KEEPTTL`; nếu coi đây là một bản dữ liệu mới, thiết lập lại TTL một cách có chủ đích. Cần thống nhất việc ghi dữ liệu mới có được kéo dài thời gian tồn tại hay vẫn phải tôn trọng hạn cũ.

### 7.3. Quá nhiều khóa hết hạn cùng lúc

Hàng chục nghìn khóa được nạp từ một batch rồi cùng có `EX 300` có thể dẫn tới nhiều miss hoặc refresh cùng lúc sau 5 phút. Phân tán TTL bằng jitter trong một giới hạn nghiệp vụ, kết hợp single-flight, giới hạn đồng thời truy vấn nguồn và ưu tiên làm mới các khóa thực sự nóng.

### 7.4. Coi lock Redis là đảm bảo dữ liệu luôn mới

Lock giúp giảm công việc trùng và kiểm soát quyền ghi của worker refresh. Nó không tự giải quyết cập nhật ở hệ thống nguồn, dữ liệu về không theo thứ tự, hoặc luồng invalidation chạy đồng thời. Khi yêu cầu nhất quán cao, thêm so sánh phiên bản hoặc generation, và xác định rõ nguồn dữ liệu có thẩm quyền.

### 7.5. Không phân biệt hết hạn với eviction

Khóa có TTL 300 giây vẫn có thể biến mất sớm nếu Redis cần bộ nhớ. Cache miss phải là tình huống bình thường, có đường nạp lại và điều tiết tải. Nếu giá trị quan trọng không được phép mất, phải lưu tại nguồn bền vững; Redis cache là tầng tăng tốc.

## 8. Quan sát, kiểm thử và điều chỉnh

Để biết chính sách có đạt mục tiêu, theo dõi cả Redis lẫn dịch vụ nguồn:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Cache hit rate / miss rate | Cache có giảm được số lần truy cập nguồn không? |
| Độ trễ p95/p99 khi đọc | Request có bị kéo dài lúc cache miss hoặc gần hạn không? |
| Tỉ lệ refresh thành công / thất bại | Bản mới có sẵn trước khi khóa hết hạn không? |
| Refresh trùng khóa, lock contention | Single-flight có ngăn các job lặp lại không? |
| Tải và độ trễ của database/API nguồn | Refresh-ahead có tạo tải nền quá lớn hoặc đột biến không? |
| Độ tuổi dữ liệu được phục vụ | Có trả dữ liệu vượt quá giới hạn cho phép không? |
| `expired_keys`, `evicted_keys`, memory usage | Khóa mất do hết hạn hay bị loại sớm vì bộ nhớ? |

Khi thử nghiệm, nên bao phủ ít nhất các tình huống sau:

1. **TTL cố định**: ghi `EX 300`, đọc nhiều lần, xác nhận TTL tiếp tục giảm; cập nhật bằng `SET` phải được gắn TTL theo đúng chủ đích.
2. **TTL trượt**: `GETEX` gia hạn khóa còn sống; khóa đã hết hạn trả nil; request nền không tự động gia hạn phiên nếu nghiệp vụ không cho phép.
3. **Giới hạn tuyệt đối**: hoạt động liên tục không làm phiên vượt quá thời điểm `absoluteDeadline`.
4. **Refresh thành công**: khi khóa gần hết hạn, request vẫn trả dữ liệu hiện tại; worker nạp bản mới và đặt TTL mới.
5. **Refresh thất bại hoặc worker bị treo**: request không tạo bão truy vấn, lock tự hết hạn; worker đã mất lock không được ghi đè bản mới.
6. **Thay đổi tại nguồn trong lúc refresh**: kết quả cũ không được tái xuất bản khi quy tắc phiên bản yêu cầu giữ bản mới hơn.
7. **Redis eviction / cache miss đồng thời**: hệ thống vẫn hoạt động có giới hạn tải và fallback xác định.

Có thể dùng `TTL`, `PTTL`, `GET`, `GETEX` và log ứng dụng để kiểm tra hành vi thời hạn tại môi trường thử nghiệm. Không cần chờ đủ nhiều phút trong test tự động: cấu hình TTL ngắn riêng cho test hoặc dùng môi trường có đồng hồ kiểm soát được. Khi đo tải, thử cả trường hợp nhiều request đến cùng một key trước và sau thời điểm hết hạn.

## 9. Quy tắc ra quyết định

Hãy bắt đầu từ yêu cầu về **độ cũ tối đa được chấp nhận** và **ý nghĩa của hoạt động truy cập**:

- Nếu mỗi lượt đọc không làm thay đổi yêu cầu về độ mới, dùng TTL cố định hoặc hạn hết hiệu lực tuyệt đối. Kết hợp invalidation nếu dữ liệu đổi trước hạn.
- Nếu mục tiêu là xóa trạng thái sau một khoảng không hoạt động, dùng TTL trượt; với phiên người dùng, kết hợp giới hạn tuổi thọ tuyệt đối.
- Nếu dữ liệu có lưu lượng đọc lớn và việc lấy lại từ nguồn gây độ trễ, dùng TTL cố định cùng refresh-ahead và điều phối một worker cho mỗi khóa.
- Nếu cần phục vụ dữ liệu cũ trong lúc nguồn gặp lỗi, thiết kế rõ soft TTL, hard TTL và loại dữ liệu được phép trả stale. Việc giữ khóa trong Redis lâu hơn không tự tạo ra chính sách phục vụ dữ liệu cũ an toàn.

Một thiết kế cache tốt định nghĩa được cả **khi nào hết hạn**, **ai được gia hạn hoặc làm mới**, **cách tránh làm mới trùng**, và **điều gì xảy ra khi nguồn dữ liệu hoặc Redis gặp lỗi**. Đó mới là cơ sở để Redis giảm độ trễ mà không đánh đổi quá mức tính đúng đắn của dữ liệu.
