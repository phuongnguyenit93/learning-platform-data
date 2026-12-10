# Rate limit, quota và hành vi khi bị từ chối

Trong hệ thống phân tán, một dịch vụ có thể vẫn hoạt động nhưng từ chối một phần request vì caller gửi quá nhanh, vượt hạn mức theo tenant, dùng hết quota theo ngày hoặc chiếm quá nhiều tác vụ đồng thời. Rate limit và quota bảo vệ tài nguyên hữu hạn, giữ công bằng giữa các caller và ngăn một dependency bị quá tải. Tuy nhiên, nếu consumer xử lý phản hồi từ chối sai cách, hệ thống có thể tạo retry storm, làm queue phình to, gây lỗi dây chuyền hoặc khiến người dùng hợp lệ bị chặn kéo dài.

Kiểm thử độ tin cậy cần xác minh cả hai phía của hợp đồng: provider áp dụng giới hạn đúng và consumer phản ứng đúng khi bị giới hạn. Bài học này tập trung vào cách phân biệt rate limit với quota, các thuật toán giới hạn phổ biến, cách biểu diễn phản hồi từ chối, chiến lược retry và phục hồi, cùng các kịch bản fault injection và số liệu SLI/SLO. Nội dung nằm trong module kiểm thử độ tin cậy, gắn với lỗi dependency, quá tải, khả năng phục hồi và bằng chứng RTO/RPO.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt rate limit, quota, concurrency limit và capacity limit.
- Giải thích token bucket, leaky bucket, fixed window, sliding window và giới hạn đồng thời.
- Xác định phạm vi áp dụng giới hạn theo API key, user, tenant, IP, operation hoặc tài nguyên.
- Thiết kế và kiểm thử phản hồi từ chối như HTTP 429, 503, `Retry-After` và mã lỗi nghiệp vụ.
- Xây dựng retry có backoff, jitter, retry budget và idempotency để tránh khuếch đại tải.
- Kiểm tra fairness, giới hạn phân tán, burst, quota reset và sai lệch bộ đếm.
- Đánh giá hành vi khi provider hết quota, rate limiter lỗi hoặc cấu hình giới hạn thay đổi.
- Đo SLI/SLO, backlog, thời gian phục hồi và bằng chứng nhất quán dữ liệu sau khi giới hạn được gỡ.

## 1. Phân biệt rate limit, quota và các giới hạn tài nguyên

Các khái niệm thường bị dùng thay thế nhau, nhưng chúng bảo vệ các loại tài nguyên và khoảng thời gian khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Rate limit | Giới hạn tốc độ request hoặc operation trong một khoảng thời gian | Tối đa 100 request/giây cho một API key |
| Quota | Hạn mức tổng được cấp trong một chu kỳ hoặc theo một loại tài nguyên | 1 triệu lượt gọi mỗi tháng cho một tenant |
| Concurrency limit | Giới hạn số thao tác đang chạy cùng lúc | Tối đa 20 export job đồng thời |
| Capacity limit | Giới hạn vật lý hoặc vận hành của hệ thống | Tối đa 500 connection database |
| Burst limit | Cho phép một lượng request tăng đột biến trong thời gian ngắn | Có thể dùng 50 token ngay, sau đó refill theo tốc độ quy định |
| Fair-use policy | Phân bổ tài nguyên theo chính sách giữa nhiều caller | Mỗi tenant có phần năng lực tối thiểu và giới hạn tối đa |

Rate limit thường được đánh giá theo tốc độ trong cửa sổ ngắn; quota thường đo tổng lượng sử dụng trong chu kỳ dài hơn. Một API có thể đồng thời áp dụng nhiều giới hạn: 10 request/giây, 1.000 request/giờ và 100.000 request/tháng. Request phải thỏa tất cả điều kiện mới được chấp nhận.

Concurrency limit khác rate limit: một caller có thể gửi ít request nhưng mỗi request chạy rất lâu và chiếm tài nguyên. Ngược lại, request rất ngắn có thể tạo throughput cao mà không làm số tác vụ đang chạy tăng nhiều. Kiểm thử cần chọn đúng loại giới hạn cho tài nguyên muốn bảo vệ.

### 1.1. Xác định đơn vị đo

Trước khi cấu hình giới hạn, xác định chính xác một đơn vị sử dụng là gì. Có hệ thống tính một HTTP request; hệ thống khác tính số record, token, giây CPU, dung lượng lưu trữ hoặc một operation nghiệp vụ. Một endpoint có thể tiêu tốn nhiều tài nguyên hơn endpoint khác, vì vậy giới hạn chỉ theo số request có thể không phản ánh công bằng.

Ví dụ, một lần gọi API tìm kiếm nhẹ có thể tính một unit, trong khi export lớn tiêu tốn hàng phút CPU và I/O. Hệ thống có thể dùng weighted quota, trong đó mỗi operation trừ số unit tương ứng với chi phí dự kiến hoặc thực tế. Cách tính phải minh bạch, có thể đối soát và nhất quán giữa các phiên bản API.

### 1.2. Phạm vi áp dụng

Rate limit có thể được áp dụng theo:

- Toàn hệ thống hoặc một vùng triển khai.
- API key, tài khoản, người dùng hoặc tenant.
- Địa chỉ IP, client application hoặc nhóm đối tác.
- Endpoint, operation, loại tài nguyên hoặc độ nặng của request.
- Kết hợp nhiều chiều, ví dụ tenant + operation + region.

Không nên chỉ giới hạn theo IP nếu nhiều người dùng hợp lệ có thể chia sẻ NAT. Cũng không nên chỉ giới hạn theo API key nếu một tenant có thể tạo nhiều key để vượt hạn mức. Xác định danh tính chịu trách nhiệm về tiêu thụ và cách nhóm các key/credential thuộc cùng một khách hàng.

## 2. Các thuật toán rate limiting phổ biến

Không có một thuật toán phù hợp cho mọi loại traffic. Mỗi thuật toán tạo ra hành vi burst, độ chính xác và chi phí lưu trạng thái khác nhau.

### 2.1. Fixed window counter

Fixed window đếm số request trong một cửa sổ cố định, ví dụ mỗi phút. Khi cửa sổ mới bắt đầu, bộ đếm được reset.

Ưu điểm là đơn giản, dễ triển khai và ít trạng thái. Nhược điểm là hiện tượng dồn request ở ranh giới cửa sổ. Nếu giới hạn là 100 request/phút, caller có thể gửi gần 100 request ở cuối phút và thêm gần 100 request ngay đầu phút tiếp theo, tạo burst lớn trong một khoảng rất ngắn.

Kiểm thử cần gửi request sát ranh giới cửa sổ để xác minh hệ thống có chấp nhận burst như thiết kế hay cần thuật toán khác.

### 2.2. Sliding window

Sliding window đánh giá số request trong khoảng thời gian trượt tính từ thời điểm hiện tại. Có thể lưu timestamp từng request hoặc dùng các bucket nhỏ để xấp xỉ.

Phương pháp chính xác hơn fixed window ở ranh giới thời gian nhưng có thể cần nhiều trạng thái hoặc phép tính hơn. Với sliding window dựa trên bucket, độ chính xác phụ thuộc kích thước bucket và cách nội suy.

Kiểm thử nên so sánh số request được chấp nhận ở nhiều thời điểm trong cửa sổ, đặc biệt khi traffic tăng rồi giảm nhanh.

### 2.3. Token bucket

Token bucket duy trì một lượng token tối đa. Token được bổ sung theo tốc độ xác định; mỗi request tiêu thụ một hoặc nhiều token. Khi bucket còn token, caller có thể tạo burst; khi hết token, request bị trì hoãn hoặc từ chối.

Hai tham số quan trọng:

- **Capacity:** số token tối đa, quyết định burst được phép.
- **Refill rate:** tốc độ token được bổ sung, quyết định mức sử dụng bền vững.

Ví dụ, bucket có capacity 60 token và refill 10 token/giây cho phép burst tối đa 60 token nếu bucket đầy, sau đó tốc độ dài hạn xấp xỉ 10 token/giây. Nếu operation nặng tiêu thụ 5 token, nó làm giảm bucket nhanh hơn request nhẹ.

Kiểm thử cần xác minh token không được tạo vượt capacity, refill không vượt tốc độ cấu hình và nhiều instance không cấp trùng token vượt tổng giới hạn.

### 2.4. Leaky bucket

Leaky bucket xử lý request theo tốc độ đầu ra ổn định. Request có thể được xếp vào queue và rời queue theo nhịp cố định. Cách này làm phẳng burst nhưng có thể tăng latency và cần chính sách khi queue đầy.

Nếu hệ thống không thể trì hoãn request, leaky bucket có thể từ chối ngay khi queue không còn chỗ. Kiểm thử cần đo queue age, thời gian chờ và hành vi khi queue đầy; không chỉ đếm số request bị từ chối.

### 2.5. Concurrency limiter

Concurrency limiter chỉ cho phép một số lượng tác vụ đang chạy đồng thời. Khi đạt giới hạn, hệ thống có thể chờ slot trong thời hạn, xếp hàng hoặc từ chối. Loại giới hạn này hữu ích khi mỗi operation giữ connection, thread hoặc tài nguyên đắt tiền trong thời gian dài.

Kiểm thử cần xác minh slot được giải phóng khi task thành công, thất bại, timeout hoặc bị hủy. Nếu task bị treo và không trả slot, concurrency limiter có thể làm dịch vụ ngừng nhận request dù dependency đã phục hồi.

### 2.6. Chọn thuật toán theo mục tiêu

| Mục tiêu | Thuật toán có thể phù hợp | Điểm cần kiểm thử |
|---|---|---|
| Đếm đơn giản theo chu kỳ | Fixed window | Burst tại ranh giới cửa sổ |
| Giới hạn chính xác trong thời gian trượt | Sliding window | Độ chính xác, bộ nhớ và chi phí cập nhật |
| Cho phép burst nhưng giữ tốc độ dài hạn | Token bucket | Capacity, refill và chia sẻ token giữa instance |
| Làm phẳng tốc độ xử lý | Leaky bucket | Queue delay, queue full và fairness |
| Bảo vệ tài nguyên tác vụ dài | Concurrency limiter | Slot leak, timeout và cancellation |

## 3. Quota và vòng đời hạn mức

Quota thường được cấp theo chu kỳ hoặc hợp đồng. Cần mô tả rõ khi nào quota được cấp, tiêu thụ, hoàn lại, reset và đối soát.

### 3.1. Chu kỳ và thời điểm reset

Quota có thể reset theo ngày, tháng, kỳ thanh toán hoặc chu kỳ rolling. Thời điểm reset cần xác định timezone, xử lý năm nhuận và quy tắc khi tenant đổi múi giờ hoặc gói dịch vụ.

Kiểm thử nên bao gồm request ngay trước và sau thời điểm reset, sự kiện reset bị chạy lặp, job reset bị trễ và nhiều instance cùng thực hiện reset. Quota không được reset hai lần hoặc bỏ sót chu kỳ.

### 3.2. Tiêu thụ quota và hoàn lại

Một request có thể tiêu thụ quota khi được nhận, khi bắt đầu xử lý hoặc sau khi hoàn tất. Mỗi cách có trade-off:

- Trừ khi nhận: đơn giản và ngăn oversubscription, nhưng cần hoàn lại nếu request bị từ chối sau bước reserve.
- Trừ khi bắt đầu: phản ánh công việc thực sự hơn, nhưng cần tránh nhiều worker cùng vượt quota trước khi ghi nhận.
- Trừ sau khi hoàn tất: phù hợp usage metering, nhưng không tự bảo vệ tài nguyên trước khi xử lý.

Với operation nhiều bước, có thể cần reserve rồi commit usage khi thành công hoặc release reservation khi thất bại. Reservation phải có ID ổn định, thời hạn và cơ chế thu hồi reservation bị bỏ dở.

### 3.3. Quota phân cấp

Một request có thể bị kiểm tra qua nhiều tầng: quota toàn tài khoản, quota tenant, quota API và quota operation. Hệ thống cần xác định thứ tự kiểm tra và hành vi khi một tầng từ chối.

Nếu trừ quota ở tầng đầu rồi tầng sau từ chối, cần hoàn lại phần đã reserve theo cách idempotent. Nếu quota nhiều tầng được lưu ở các hệ thống khác nhau, thiết kế cần xử lý kết quả một phần và lỗi mạng giữa các lần cập nhật.

### 3.4. Quota phân tán

Khi nhiều instance cùng phục vụ một tenant, bộ đếm cục bộ trên mỗi instance có thể cho phép tổng traffic vượt giới hạn. Ví dụ, ba instance mỗi instance cho phép 100 request/phút có thể chấp nhận tổng cộng gần 300 request/phút.

Các lựa chọn gồm:

- Bộ đếm tập trung với thao tác atomic.
- Phân bổ trước một phần quota cho từng instance.
- Thuật toán xấp xỉ có sai số được định nghĩa.
- Đồng bộ trạng thái qua một store phân tán có consistency phù hợp.

Mỗi cách có trade-off về latency, availability và độ chính xác. Kiểm thử phải đo mức overshoot tối đa khi nhiều instance đồng thời nhận traffic, khi network partition xảy ra và khi instance khởi động lại.

## 4. Hành vi khi bị từ chối

Từ chối request là một kết quả có chủ đích, không nhất thiết là lỗi hệ thống. Consumer cần phân biệt từ chối do rate limit, hết quota, concurrency limit, lỗi xác thực, lỗi nghiệp vụ và provider outage.

### 4.1. HTTP 429 và 503

HTTP 429 Too Many Requests thường biểu thị caller gửi quá nhiều request trong một khoảng thời gian hoặc vượt chính sách rate limit. HTTP 503 Service Unavailable thường biểu thị service tạm thời không thể xử lý request, ví dụ đang quá tải hoặc bảo trì. Một số hệ thống dùng 503 cho admission control hoặc quota nội bộ; nếu vậy cần mô tả rõ hợp đồng và mã lỗi chi tiết.

Không nên chỉ dựa vào status code nếu provider trả thêm error code có ý nghĩa. Ví dụ, hai phản hồi 429 có thể tương ứng `rate_limit_exceeded` và `monthly_quota_exhausted`; trường hợp đầu có thể thử lại sau một khoảng ngắn, trường hợp thứ hai cần đợi chu kỳ reset hoặc thay đổi gói hạn mức.

### 4.2. Retry-After

`Retry-After` có thể biểu diễn khoảng thời gian chờ bằng giây hoặc một HTTP-date. Consumer cần parse đúng định dạng, xử lý giá trị không hợp lệ và kết hợp với deadline/retry budget của request.

Nếu provider yêu cầu chờ 30 giây nhưng request đồng bộ chỉ còn 200 ms, consumer không nên giữ request mở để đợi. Có thể trả lỗi có thể thử lại cho caller hoặc chuyển công việc vào durable queue nếu nghiệp vụ cho phép.

Không được bỏ qua `Retry-After` rồi retry ngay lập tức. Cũng không nên xem đây là cam kết chắc chắn provider sẽ chấp nhận request sau thời gian đó; quota hoặc outage có thể vẫn còn.

### 4.3. Phản hồi từ chối nên có thông tin gì?

Một phản hồi tốt có thể bao gồm:

- Mã lỗi ổn định, phân biệt rate limit, quota và concurrency limit.
- Thông tin phạm vi giới hạn nếu có thể công khai an toàn.
- Thời gian thử lại hoặc thời điểm quota reset nếu được xác định.
- Correlation/request ID để tra cứu.
- Thông tin usage hoặc remaining quota nếu hợp đồng cho phép.
- Hướng xử lý cho caller, ví dụ giảm tốc độ, chờ chu kỳ hoặc liên hệ quản trị viên.

Không trả chi tiết nội bộ như cấu hình limiter, key bí mật hoặc usage của tenant khác. Header về quota cũng cần có semantics nhất quán và không tiết lộ thông tin nhạy cảm.

### 4.4. Phân loại lỗi để quyết định hành vi

| Kết quả | Ý nghĩa | Hành vi consumer phù hợp |
|---|---|---|
| 429 rate limit | Tốc độ hiện tại vượt giới hạn | Tôn trọng Retry-After, giảm tốc và retry có giới hạn nếu còn budget |
| 429 quota exhausted | Hết hạn mức chu kỳ | Không retry liên tục; chờ reset hoặc yêu cầu tăng quota |
| 503 overload | Provider tạm thời không đủ capacity | Backoff, circuit breaker, queue hoặc fallback |
| 401/403 | Xác thực hoặc quyền không hợp lệ | Không retry mù; sửa credential hoặc quyền theo quy trình |
| 400/422 | Request không hợp lệ hoặc vi phạm quy tắc nghiệp vụ | Không retry nếu payload không đổi |
| Timeout/connection reset | Kết quả có thể chưa rõ | Kiểm tra idempotency/trạng thái trước khi gửi lại thao tác ghi |

## 5. Retry an toàn khi bị rate limit

Retry sai cách có thể làm tình trạng tệ hơn. Khi nhiều caller cùng bị từ chối rồi retry đồng loạt, provider nhận một burst mới đúng lúc đang phục hồi. Đây là retry storm.

### 5.1. Exponential backoff và jitter

Exponential backoff tăng thời gian chờ giữa các lần thử. Jitter thêm biến thiên ngẫu nhiên để các caller không đồng bộ retry.

Ví dụ công thức backoff có giới hạn:

\[
T_n = \min(T_{max}, T_{base} \times 2^n) + J
\]

Trong đó `J` là jitter trong khoảng được chọn theo chính sách. Khi provider trả `Retry-After`, consumer nên tôn trọng giá trị đó và có thể thêm jitter dương phù hợp để phân tán tải, không retry sớm hơn thời điểm được yêu cầu.

### 5.2. Retry budget

Giới hạn số lần thử theo từng request là chưa đủ nếu hệ thống có rất nhiều request đồng thời. Retry budget giới hạn tổng lượng traffic phát sinh do retry trong một khoảng thời gian hoặc theo tỷ lệ so với request gốc.

Ví dụ, service có thể giới hạn retry traffic ở một tỷ lệ nhỏ so với traffic gốc trong cửa sổ đo. Khi budget cạn, request mới không được retry và phải trả lỗi hoặc chuyển sang xử lý khác. Ngưỡng cụ thể cần dựa trên khả năng provider và SLO.

### 5.3. Idempotency và thao tác ghi

Một response 429 thường cho biết request bị từ chối trước khi xử lý, nhưng không phải mọi provider đều bảo đảm điều đó trong mọi trường hợp. Với timeout, connection reset hoặc lỗi sau khi provider đã nhận request, kết quả có thể không rõ.

Thao tác ghi cần idempotency key hoặc operation ID ổn định để gửi lại mà không tạo side effect trùng. Kiểm thử nên bao gồm tình huống provider commit thao tác nhưng response bị mất, sau đó caller retry cùng key. Kết quả phải chỉ có một tác động nghiệp vụ.

### 5.4. Không retry quota hết theo chu kỳ dài

Nếu quota tháng đã cạn, retry mỗi giây không giúp request thành công và chỉ tạo tải. Consumer cần phân biệt quota dài hạn với rate limit ngắn hạn. Có thể lưu trạng thái quota exhausted đến thời điểm reset được xác nhận, đồng thời cho phép refresh trạng thái nếu nhà cung cấp thay đổi quota.

Không giả định `Retry-After` luôn tồn tại. Khi thiếu thông tin reset, dùng chính sách fallback có giới hạn, ví dụ không retry tự động và yêu cầu caller thử lại sau hoặc hiển thị trạng thái quota.

## 6. Fairness, tenant isolation và ưu tiên

Rate limiting không chỉ bảo vệ tổng capacity mà còn phân bổ năng lực giữa caller. Nếu chỉ có một giới hạn toàn cục, một tenant có traffic lớn có thể chiếm hết capacity khiến tenant khác bị từ chối.

### 6.1. Giới hạn theo tenant và nhóm người dùng

Có thể kết hợp:

- Giới hạn toàn hệ thống để bảo vệ provider.
- Giới hạn theo tenant để một khách hàng không chiếm hết capacity.
- Giới hạn theo operation để endpoint nặng không ảnh hưởng endpoint nhẹ.
- Giới hạn theo tier dịch vụ nếu hợp đồng có mức ưu tiên khác nhau.
- Giới hạn burst và concurrency để xử lý workload có đặc tính khác nhau.

Kiểm thử fairness nên tạo traffic đồng thời từ nhiều tenant với phân bố khác nhau. Đo tỷ lệ chấp nhận, latency và tỷ lệ từ chối của từng tenant. Một tenant vượt hạn mức không nên làm tenant khác bị từ chối ngoài chính sách toàn cục.

### 6.2. Ưu tiên và reserved capacity

Một số hệ thống giữ phần capacity cho thao tác quan trọng như health check, hoàn tất giao dịch đang chạy hoặc luồng phục hồi. Reserved capacity phải có phạm vi rõ, tránh bị lạm dụng để đi vòng rate limit.

Không dùng health check để tiêu thụ cùng quota với request nghiệp vụ nếu điều đó khiến hệ thống không thể kiểm tra trạng thái khi gần hết hạn mức. Ngược lại, health check cũng không được vượt quá khả năng provider hoặc che giấu outage.

### 6.3. Noisy neighbor

Noisy neighbor xảy ra khi một caller tiêu thụ phần lớn tài nguyên dùng chung. Test cần mô phỏng tenant gửi burst hoặc tác vụ nặng kéo dài, sau đó xác minh giới hạn riêng, fairness và khả năng bảo vệ capacity cho caller khác.

Nếu hệ thống dùng quota phân cấp, kiểm tra cả tenant có nhiều API key, nhiều user hoặc nhiều instance để bảo đảm các danh tính con không cộng dồn thành đường vượt quota.

## 7. Rate limiter và quota store bị lỗi

Rate limiter thường dựa vào Redis, database, API gateway hoặc một dịch vụ quản lý usage. Chính thành phần giới hạn cũng có thể trở thành dependency lỗi.

### 7.1. Fail-open và fail-closed

Khi không truy cập được limiter store, hệ thống phải chọn hành vi:

- **Fail-open:** tạm cho request qua khi không kiểm tra được giới hạn. Tăng availability nhưng có nguy cơ provider bị quá tải hoặc tenant vượt quota.
- **Fail-closed:** từ chối request khi không xác minh được giới hạn. Bảo vệ tài nguyên nhưng có thể làm chức năng không khả dụng.
- **Degraded/local limit:** dùng bộ đếm cục bộ hoặc giới hạn dự phòng chặt hơn. Tăng khả năng phục vụ nhưng có sai số tổng khi nhiều instance.

Lựa chọn phụ thuộc loại operation và hậu quả khi vượt hạn mức. Một API đọc công khai có thể chấp nhận degraded local limit; thao tác tính phí hoặc tiêu thụ quota có thể cần fail-closed hoặc cơ chế reservation bền vững.

Không có lựa chọn chung cho mọi hệ thống. Quyết định phải được ghi trong hợp đồng, có chủ sở hữu và được kiểm thử trong điều kiện limiter store lỗi.

### 7.2. Bộ đếm không nhất quán

Trong hệ thống phân tán, update counter có thể bị mất, nhân đôi hoặc áp dụng sai thứ tự do retry và network partition. Nếu counter không atomic, hai request đồng thời có thể cùng đọc giá trị còn dưới ngưỡng rồi cả hai đều được chấp nhận.

Kiểm thử cần tạo concurrency cao sát ngưỡng và đối chiếu usage thực tế với counter. Xác định mức overshoot được chấp nhận, nếu có, và kiểm tra thao tác increment/reserve có atomicity hoặc idempotency.

### 7.3. Đồng hồ và reset window

Limiter theo cửa sổ thời gian có thể bị ảnh hưởng bởi clock skew giữa instance hoặc store. Nếu một node nghĩ chu kỳ đã reset trong khi node khác chưa reset, quota có thể được cấp sai.

Ưu tiên dùng nguồn thời gian nhất quán hoặc thuật toán không phụ thuộc wall clock ở nhiều node. Kiểm thử clock skew, delayed reset job, retry reset và restart limiter để xác minh counter không bị reset sớm hoặc nhiều lần.

### 7.4. Cấu hình giới hạn thay đổi

Khi quota hoặc rate limit thay đổi, instance có thể nhận config revision khác nhau. Một số node từ chối theo ngưỡng cũ trong khi node khác dùng ngưỡng mới. Cần version hóa cấu hình, theo dõi revision đang hiệu lực và xác minh rollout hội tụ.

Nếu giảm quota trong khi usage đã vượt mức mới, xác định chính sách: từ chối tất cả request mới cho đến khi usage giảm, cho phép hoàn tất operation đang chạy hay áp dụng grace period. Hành vi này cần rõ để tránh bất ngờ cho caller và vận hành.

## 8. Thiết kế kiểm thử rate limit và quota

Kiểm thử cần dùng environment hoặc tenant thử nghiệm với giới hạn xác định. Không tạo burst hoặc cố ý làm cạn quota trên tài khoản production có tác động tới khách hàng.

### 8.1. Kiểm thử ranh giới

Với giới hạn N request trong cửa sổ, kiểm tra:

1. N request đầu tiên được xử lý theo chính sách.
2. Request vượt ngưỡng bị từ chối hoặc xếp hàng đúng cách.
3. Request sau thời gian refill/reset được chấp nhận trở lại.
4. Burst tại ranh giới cửa sổ tuân theo thuật toán đã công bố.
5. Nhiều request đồng thời sát ngưỡng không làm overshoot vượt giới hạn cho phép.

### 8.2. Ma trận fault injection

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh |
|---|---|---|
| Vượt rate limit | Gửi traffic vượt tốc độ cấu hình trong tenant thử nghiệm | Phản hồi từ chối đúng mã; provider vẫn ổn định |
| Burst hợp lệ | Tạo burst trong capacity token bucket | Burst được chấp nhận trong giới hạn; refill đúng tốc độ |
| Ranh giới fixed window | Gửi request sát cuối và đầu cửa sổ | Hiện tượng burst đúng với semantics đã công bố |
| Hết quota chu kỳ | Dùng hết quota của tenant test | Không retry vô ích; trạng thái reset/usage hiển thị đúng |
| Retry-After | Provider trả thời gian chờ | Consumer không retry sớm và xử lý header sai định dạng an toàn |
| Retry storm | Nhiều caller cùng nhận 429 rồi thử lại | Backoff, jitter và retry budget phân tán tải |
| Thao tác ghi response bị mất | Provider commit rồi cắt kết nối | Retry cùng idempotency key không tạo side effect trùng |
| Limiter store outage | Làm store không truy cập được | Fail-open/closed/degraded đúng chính sách và có cảnh báo |
| Counter race | Gửi nhiều request đồng thời sát quota | Atomicity và mức overshoot đáp ứng tiêu chí |
| Nhiều instance | Phân traffic qua nhiều node | Tổng giới hạn không bị nhân lên ngoài mức cho phép |
| Tenant noisy neighbor | Một tenant tạo burst lớn, tenant khác gửi traffic bình thường | Fairness và isolation bảo vệ tenant còn lại |
| Config drift | Cấp revision giới hạn khác nhau cho các instance | Drift được phát hiện; rollout dừng hoặc hội tụ |
| Reset bị lặp | Chạy lại job reset trong môi trường thử | Usage không bị xóa hoặc cộng sai nhiều lần |
| Concurrency slot leak | Task bị treo sau khi chiếm slot | Timeout/cancel giải phóng slot; caller khác phục hồi |
| Provider phục hồi | Gỡ lỗi sau thời gian từ chối | Traffic trở lại có kiểm soát; không có burst dồn backlog |

### 8.3. Ví dụ: provider trả 429 cho dịch vụ gửi thông báo

Giả sử Notification Service gọi nhà cung cấp email với giới hạn 50 request/giây. Khi traffic tăng, provider trả 429 và một số response có `Retry-After`.

1. Ghi baseline throughput, latency, queue age, tỷ lệ gửi thành công và usage theo tenant.
2. Dùng tenant/sandbox thử nghiệm để tăng traffic vượt ngưỡng theo từng mức.
3. Xác minh Notification Service phân biệt rate limit với lỗi xác thực và lỗi payload.
4. Kiểm tra parser `Retry-After` với giá trị giây, HTTP-date, thiếu header và giá trị không hợp lệ.
5. Xác minh retry có backoff/jitter, nằm trong retry budget và không giữ HTTP request mở quá lâu.
6. Cho provider commit gửi email nhưng làm mất response; retry phải dùng idempotency hoặc deduplication để không gửi trùng ngoài hợp đồng.
7. Làm limiter store không khả dụng; xác minh chế độ fail-open/closed/degraded theo chính sách.
8. Gỡ fault và cho queue xử lý lại với tốc độ giới hạn; theo dõi queue drain và tỷ lệ thành công.
9. Đối soát message accepted, sent, rejected, expired và duplicate; ghi RTO/RPO nếu sự cố ảnh hưởng đến tiến trình gửi.

Tiêu chí đạt: provider không bị quá tải thêm bởi retry; caller nhận được trạng thái từ chối có thể hành động; quota không bị trừ sai; message không mất hoặc gửi trùng ngoài chính sách; và backlog được xử lý trở lại trong thời gian mục tiêu.

## 9. SLI/SLO cho rate limit và quota

Không nên tối ưu bằng cách giảm tỷ lệ 429 về 0. Từ chối đúng lúc là một cơ chế bảo vệ. Cần đo xem giới hạn có bảo vệ provider và phân bổ tài nguyên đúng không, đồng thời caller hợp lệ có được phục vụ theo hợp đồng hay không.

Các SLI hữu ích:

- Tỷ lệ request được chấp nhận và bị từ chối theo tenant, operation và reason.
- Số lần vượt rate limit và quota theo cửa sổ.
- Mức overshoot so với giới hạn khi có concurrency hoặc nhiều instance.
- Tỷ lệ retry sau 429/503, số lần thử và retry traffic so với traffic gốc.
- Tỷ lệ request retry thành công sau `Retry-After`.
- Queue depth, oldest message age và thời gian drain sau khi provider phục hồi.
- Usage counter so với số operation thực tế được xác nhận.
- Thời gian limiter store không khả dụng và số request xử lý theo fail-open/closed.
- Tỷ lệ từ chối nhầm caller còn quota hoặc tenant bị ảnh hưởng bởi noisy neighbor.
- Số side effect trùng, quota reservation treo và reconciliation mismatch.

SLO nên phản ánh hợp đồng sản phẩm. Ví dụ, limiter phải giữ overshoot dưới ngưỡng đã định trong tải đồng thời; caller trong hạn mức phải đạt tỷ lệ thành công theo SLO dịch vụ; usage/quota phải đối soát trong một thời hạn; backlog sau sự cố phải drain trong mục tiêu. Không đặt mục tiêu “429 bằng 0” vì điều đó có thể khiến hệ thống chấp nhận quá tải.

Metric cần có chiều tenant tier, operation, provider và reason ở mức cardinality phù hợp. Không ghi API key, token hoặc danh tính nhạy cảm vào label. Dùng ID đã băm hoặc nhóm phân loại nếu cần truy vấn theo caller.

## 10. RTO, RPO và bằng chứng phục hồi

Rate limit và quota có thể ảnh hưởng đến khả năng phục hồi. Khi provider hết quota hoặc limiter store lỗi, service có thể cần chuyển sang provider dự phòng, xếp hàng công việc hoặc chờ quota reset.

**RTO** là thời gian từ khi kích hoạt quy trình phục hồi đến khi chức năng trở lại mức hoạt động đã định nghĩa. Đo thời gian phát hiện giới hạn, chọn provider/fallback, khôi phục limiter store, cập nhật quota/config và drain backlog có kiểm soát.

**RPO** liên quan đến usage record, quota reservation và công việc đã được nhận nhưng chưa hoàn tất. Sau restart hoặc network partition, xác định operation nào đã tiêu thụ quota, operation nào đã được reserve nhưng chưa commit, message nào đã được xử lý và message nào cần retry. Không xóa usage để “làm sạch quota” nếu chưa đối soát.

Bằng chứng cần lưu:

- Cấu hình thuật toán, limit, quota cycle và revision đang áp dụng.
- Log quyết định accept/reject, reason code, request/operation ID và thời điểm.
- Counter trước/trong/sau sự cố cùng nguồn dữ liệu authoritative.
- `Retry-After`, backoff, số lần retry và lượng retry traffic.
- Trạng thái reservation, commit, release và deduplication.
- Queue age, dead-letter, expired message và kết quả xử lý lại.
- Thời điểm provider/limiter phục hồi, backlog drain và SLI ổn định.
- RTO/RPO thực tế, sai lệch so với mục tiêu và ngoại lệ được phê duyệt.

Một bài kiểm thử đạt khi limiter bảo vệ được capacity, caller bị từ chối nhận thông tin đúng, caller hợp lệ không bị ảnh hưởng ngoài chính sách, usage và operation đối soát được, và hệ thống phục hồi trong RTO/RPO đã xác định.

## 11. Lỗi thiết kế và kiểm thử thường gặp

- **Coi mọi 429 là tạm thời:** quota tháng đã cạn không thể được khắc phục bằng retry liên tục.
- **Bỏ qua `Retry-After`:** consumer retry ngay và tạo thêm áp lực cho provider.
- **Retry đồng loạt:** không có jitter hoặc retry budget dẫn đến retry storm.
- **Chỉ giới hạn theo IP:** nhiều caller hợp lệ dùng chung NAT bị ảnh hưởng.
- **Bộ đếm cục bộ nhân theo số instance:** tổng traffic vượt quota toàn cục.
- **Không atomic ở ranh giới quota:** request đồng thời cùng được chấp nhận vượt ngưỡng.
- **Không hoàn lại reservation:** quota bị rò rỉ sau lỗi giữa các bước.
- **Reset counter sai thời điểm:** clock skew hoặc job lặp làm quota tăng bất thường.
- **Fail-open không kiểm soát:** provider tiếp tục nhận tải khi limiter store lỗi.
- **Fail-closed không có fallback:** toàn bộ chức năng bị gián đoạn dù còn capacity an toàn.
- **Chỉ đo số 429:** bỏ qua fairness, queue age, retry traffic và mức sử dụng thực tế.
- **Không kiểm thử phục hồi backlog:** provider hồi phục nhưng queue tạo burst mới vượt quota.

## 12. Quy trình thực hành tổng hợp

Trước kiểm thử:

1. Xác định tài nguyên cần bảo vệ và phân biệt rate limit, quota, concurrency limit.
2. Ghi thuật toán, đơn vị đo, phạm vi caller, chu kỳ reset và semantics của phản hồi từ chối.
3. Xác định cách xử lý reservation, usage commit/release và idempotency.
4. Đặt baseline, SLI/SLO, mức overshoot chấp nhận được và điều kiện dừng.
5. Chuẩn bị tenant/sandbox, giới hạn thử nghiệm và kế hoạch phục hồi.

Trong kiểm thử:

1. Tạo traffic đều, burst, concurrency cao và traffic nhiều tenant.
2. Kiểm tra ranh giới cửa sổ, refill, reset và bộ đếm phân tán.
3. Tiêm 429, 503, `Retry-After`, limiter store outage và config drift.
4. Xác minh backoff, jitter, retry budget, cancellation và idempotency.
5. Đo accept/reject, usage, overshoot, fairness, queue age và side effect.

Sau kiểm thử:

1. Gỡ fault và xác minh provider/limiter hoạt động ổn định.
2. Drain backlog theo tốc độ cho phép; không phát lại toàn bộ message cùng lúc.
3. Đối soát quota, reservation, message và operation đã commit.
4. So sánh SLI/SLO, RTO/RPO thực tế với mục tiêu.
5. Lưu config revision, log, trace, experiment ID và cập nhật runbook.

Rate limit và quota đáng tin cậy khi giới hạn được áp dụng nhất quán, caller hiểu vì sao bị từ chối và biết khi nào có thể thử lại, retry không làm quá tải thêm dependency, còn usage và side effect có thể đối soát sau sự cố. Kiểm thử cần chứng minh cả khả năng từ chối đúng lẫn khả năng phục hồi có kiểm soát khi giới hạn được gỡ hoặc provider hoạt động trở lại.
