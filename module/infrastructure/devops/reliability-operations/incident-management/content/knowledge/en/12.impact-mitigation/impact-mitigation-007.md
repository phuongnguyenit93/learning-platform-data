# Sử dụng rate limit, load shedding và backpressure khi phù hợp

Khi số yêu cầu gửi đến vượt khả năng xử lý của một dịch vụ hoặc phụ thuộc, hệ thống có thể chậm dần, tích tụ hàng đợi, tăng timeout rồi rơi vào vòng lặp retry làm tải còn lớn hơn. Một trong những quyết định quan trọng trong ứng cứu sự cố là **chọn cách kiểm soát lượng công việc đi vào hệ thống** để giữ được chức năng thiết yếu và ngăn lỗi lan rộng.

Ba công cụ thường được nhắc đến là **rate limiting** (giới hạn tốc độ), **load shedding** (chủ động từ chối bớt tải) và **backpressure** (truyền tín hiệu giảm nhịp về phía nguồn tạo tải). Chúng liên quan chặt chẽ nhưng không thay thế nhau: rate limit đặt ngân sách nhận yêu cầu, load shedding bảo vệ hệ thống khi năng lực thực tế không đủ, còn backpressure khiến phía gửi điều chỉnh tốc độ theo khả năng tiêu thụ.

Bài học thuộc chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`. Mục tiêu quản lý sự cố là phát hiện và phân cấp ảnh hưởng, phối hợp Incident Command, chọn biện pháp an toàn, kiểm chứng khôi phục và truyền thông chính xác. Sau đó, postmortem không đổ lỗi, runbook và diễn tập giúp biến quyết định khẩn cấp thành năng lực vận hành có thể lặp lại.

**Sau bài học, người học có thể:**

1. Phân biệt mục đích, tín hiệu kích hoạt, điểm áp dụng và hạn chế của rate limit, load shedding, backpressure.
2. Chọn giới hạn phù hợp với tải, phụ thuộc, lớp ưu tiên và đặc tính dữ liệu thay vì dùng một ngưỡng cho mọi luồng.
3. Kiểm soát retry, timeout, concurrency và hàng đợi để không gây *retry storm* hay mất/nhân đôi công việc.
4. Áp dụng cơ chế từ chối hoặc trì hoãn có thông báo rõ, đo đúng tỷ lệ thành công nghiệp vụ và tác động khách hàng.
5. Điều phối thay đổi bằng Incident Command, đặt tiêu chí dừng/hoàn tác và khôi phục năng lực theo từng bước.

## 1. Vì sao càng quá tải, hệ thống có thể càng xử lý ít?

Giả sử API có khả năng phục vụ ổn định khoảng 900 yêu cầu mỗi giây với tải đại diện đã đo, nhưng lưu lượng đến tăng lên 1.200 yêu cầu mỗi giây. Nếu mọi request được nhận vào một hàng đợi mà năng lực xử lý không đổi, backlog lý thuyết tăng khoảng:

\[
\Delta Q \approx (\lambda-\mu)\times t
\]

Trong đó:

- \(\lambda\): số yêu cầu mới đến trong một giây;
- \(\mu\): số yêu cầu hoàn tất trong một giây;
- \(t\): thời gian tính bằng giây;
- \(\Delta Q\): số yêu cầu tích thêm, giả sử không bị loại bỏ và tốc độ gần như không đổi.

Với ví dụ \(\lambda=1.200\), \(\mu=900\), sau hai phút backlog tăng xấp xỉ \((1.200-900)\times120=36.000\) yêu cầu. Đây là **mô hình minh họa**: hệ thống thật có tải biến thiên, lỗi, retry, giới hạn queue và chi phí xử lý khác nhau.

Hàng đợi càng dài khiến độ trễ tăng. Client timeout và thử lại; bản thân retry có thể đến khi yêu cầu gốc **vẫn đang chạy**. Khi CPU, thread pool, connection pool hoặc database bão hòa, thông lượng có thể còn **giảm xuống**, kéo backlog lớn hơn nữa.

```mermaid
flowchart LR
    A["Lưu lượng đến tăng"] --> B["Queue / in-flight tăng"]
    B --> C["Độ trễ và timeout tăng"]
    C --> D["Client retry"]
    D --> A
    B --> E["Tài nguyên/DB bão hòa"]
    E --> F["Thông lượng xử lý giảm"]
    F --> B
    R["Rate limit"] -. "Giới hạn tốc độ vào" .-> A
    S["Load shedding"] -. "Từ chối sớm khi quá tải" .-> B
    P["Backpressure"] -. "Giảm tốc độ producer" .-> A
```

**Mục tiêu không phải nhận nhiều request nhất trong một giây**, mà là hoàn tất được nhiều giao dịch có giá trị một cách chính xác, trong thời gian chấp nhận được, với rủi ro dữ liệu được kiểm soát. Chủ động từ chối một phần lưu lượng có thể tăng **thông lượng hữu ích** và giảm tổn hại tổng thể.

## 2. Phân biệt ba cơ chế

| Cơ chế | Câu hỏi chính | Vị trí thường áp dụng | Khi nào kích hoạt | Hệ quả có chủ đích |
|---|---|---|---|---|
| **Rate limiting** | “Ai được gửi tối đa bao nhiêu công việc trong một khoảng thời gian?” | API gateway, ingress, edge, service, quota theo tenant/user/API | Chính sách cố định hoặc điều chỉnh khi sự cố | Một phần request bị chậm/từ chối khi vượt ngân sách |
| **Load shedding** | “Khi hệ thống quá tải, loại bớt phần nào để phần ưu tiên sống sót?” | Ingress, admission controller, service, worker pool | Tài nguyên bão hòa, độ trễ/queue tăng, mất headroom | Từ chối sớm hoặc bỏ tải ưu tiên thấp để bảo vệ luồng chính |
| **Backpressure** | “Bên tiêu thụ có thể yêu cầu bên tạo tải chậm lại thế nào?” | Producer–consumer, message broker, stream, queue, service RPC | Consumer xử lý chậm hơn producer, queue gần giới hạn | Nguồn gửi giảm tốc, chờ có giới hạn hoặc ngừng gửi tạm thời |

### Rate limit là ngân sách, không nhất thiết là phản ứng tức thời

Ví dụ gateway chỉ cho một tenant tối đa 100 request/giây theo một policy. Khi lưu lượng đến đạt 150 request/giây, phần vượt sẽ được từ chối hoặc trì hoãn theo thuật toán và hợp đồng API. Giới hạn này có thể luôn tồn tại, kể cả lúc hệ thống còn khỏe.

### Load shedding dựa trên năng lực còn lại

Ví dụ API vẫn còn dưới giới hạn số request ở gateway nhưng database đột nhiên chậm: queue đang tăng và nhóm checkout có nguy cơ timeout. Dịch vụ cần **từ chối sớm các công việc ít ưu tiên** hoặc giới hạn số request đồng thời để giữ tài nguyên cho checkout. Rate limit tĩnh ở gateway có thể không biết năng lực database vừa giảm.

### Backpressure nối tốc độ producer với consumer

Ví dụ worker xử lý 500 sự kiện/giây nhưng producer phát 900 sự kiện/giây. Nếu broker và producer hỗ trợ tín hiệu “không nhận thêm”, producer có thể giảm nhịp hoặc ngừng đọc nguồn mới, tránh queue tăng vô hạn. **Backpressure chỉ phát huy tác dụng nếu phía phát có khả năng và nghĩa vụ tuân theo tín hiệu.** Với traffic Internet không kiểm soát được client, vẫn cần admission control/rate limiting hoặc load shedding tại ranh giới vào.

Ba cơ chế thường phải dùng **cùng nhau**: policy rate limit bảo vệ trước tải bất thường; load shedding bảo vệ khi năng lực thực sự suy giảm; backpressure giúp các tầng bên trong tự điều chỉnh thay vì đẩy ùn tắc sang nhau.

## 3. Rate limiting: đặt ngân sách cho lưu lượng

Rate limit có thể áp dụng theo **request/giây, byte/giây, chi phí xử lý, số tác vụ đồng thời** hoặc hạn ngạch theo khoảng thời gian. Một request tải báo cáo nặng có thể tiêu thụ hàng trăm lần chi phí một request kiểm tra trạng thái, vì vậy giới hạn số request đơn thuần có thể chưa đủ để bảo vệ bottleneck.

### Các thuật toán phổ biến

| Thuật toán | Nguyên lý | Điểm mạnh | Lưu ý vận hành |
|---|---|---|---|
| **Fixed window** | Đếm request trong từng khoảng cố định | Đơn giản, chi phí thấp | Có thể cho phép bùng nổ ở ranh giới hai cửa sổ |
| **Sliding window** | Đếm/ước lượng số request trong cửa sổ trượt | Làm mượt giới hạn ở ranh giới | Cần lưu/truy vấn trạng thái; sai số tùy cách triển khai |
| **Token bucket** | Token được cấp lại theo tốc độ \(r\); request dùng token, bucket chứa tối đa \(B\) | Cho phép burst ngắn trong ngân sách đã định | Burst có thể vượt năng lực phụ thuộc nếu \(B\) quá lớn |
| **Leaky bucket / pacing** | Đẩy việc ra theo tốc độ tương đối đều | Giảm tải dồn vào downstream | Có thể làm tăng độ trễ hoặc yêu cầu có hàng đợi giới hạn |
| **Concurrency limiter** | Giới hạn số request/job **đang xử lý đồng thời** | Bảo vệ thread/connection/CPU ở điểm nghẽn | Cần tính timeout, thời gian giữ slot và loại workload |

Với token bucket, nếu tốc độ bổ sung là \(r\) token/giây và sức chứa là \(B\), hệ thống có thể cho phép một burst ban đầu tối đa \(B\) token khi bucket đầy, sau đó trung bình lâu dài xấp xỉ \(r\) token/giây, tùy chính sách và số token mỗi request. **Sức chứa burst và tốc độ nạp cần được kiểm thử với downstream**, không chọn theo tiện lợi của giao diện cấu hình.

### Mã giả token bucket dành cho một tiến trình

Đoạn Python sau minh họa nguyên tắc; không phải limiter phân tán hay mã an toàn cho đa luồng trong production. Thời gian sử dụng đồng hồ đơn điệu để tránh thay đổi đồng hồ hệ thống.

```python
class TokenBucket:
    def __init__(self, rate_per_second, capacity, now):
        self.rate = rate_per_second
        self.capacity = capacity
        self.tokens = capacity
        self.updated_at = now

    def allow(self, cost, now):
        elapsed = max(0.0, now - self.updated_at)
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.rate,
        )
        self.updated_at = now

        if cost > self.tokens:
            return False
        self.tokens -= cost
        return True
```

Trong hệ thống nhiều instance, nếu mỗi instance có bucket riêng chứa cùng quota, tổng lưu lượng được nhận có thể vượt giới hạn mong muốn. Cần quyết định sử dụng **quota phân bổ theo instance, bộ đếm tập trung hoặc thuật toán phân tán**; mỗi cách có đánh đổi về độ trễ, tính sẵn sàng và mức sai lệch nhất thời. Hành vi khi nơi lưu trạng thái limiter bị lỗi cũng phải được thiết kế riêng cho từng tuyến nghiệp vụ.

### Chọn khóa giới hạn có ý nghĩa

Có thể áp dụng rate limit theo **tenant, tài khoản, API key, phiên đăng nhập, endpoint, lớp công việc, vùng** hoặc kết hợp chúng. Giới hạn chỉ theo IP có thể làm nhiều người dùng hợp lệ dùng chung NAT bị ảnh hưởng; chỉ theo user có thể không ngăn được một tenant tạo hàng nghìn user. Dùng định danh được xác thực ở phía máy chủ để tránh khách hàng tự thay khóa quota.

Trong sự cố, ưu tiên bảo vệ chức năng chính nhưng tránh bất công: một tenant ồn ào không được chiếm toàn bộ connection pool; đồng thời quota quá thấp với tenant lớn có thể làm gián đoạn giao dịch hợp lệ. Chính sách ưu tiên nên có **ngân sách tối thiểu hoặc cơ chế công bằng** phù hợp cam kết dịch vụ.

## 4. Load shedding: từ chối sớm để giảm thiệt hại lớn hơn

Load shedding cần được thiết kế như **cơ chế tiếp nhận công việc có giới hạn** (*admission control*). Khi tín hiệu quá tải xuất hiện, dịch vụ tránh nhận thêm việc không thể hoàn tất đúng hạn. Từ chối ngay thường tiết kiệm CPU, memory và connection hơn việc chờ đến timeout sau nhiều giây.

### Các tín hiệu quá tải nên cân nhắc

- Số request đang xử lý, mức sử dụng thread/connection pool hoặc số slot concurrency gần giới hạn an toàn.
- Độ trễ tail (p95/p99) tăng, số request timeout và hàng đợi chờ tăng.
- CPU, bộ nhớ, I/O, quota downstream hoặc độ bão hòa database tăng trên nhiều cửa sổ.
- Tỷ lệ retry hoặc lượng request vô ích tăng nhanh, trong khi số giao dịch thành công giảm.
- Tuổi công việc trong queue tiến gần hạn thực hiện, khiến xử lý muộn không còn giá trị.

Chỉ số “CPU cao” đơn lẻ có thể gây hiểu sai: CPU 90% ở dịch vụ xử lý tính toán ổn định chưa chắc là sự cố, còn một dịch vụ chờ database có thể ngừng hoạt động khi CPU chỉ 20%. **Đặt ngưỡng theo điểm nghẽn và SLO đã đo**, tránh ngưỡng tùy tiện áp dụng mọi hệ thống.

### Lựa chọn đối tượng được ưu tiên

| Lớp công việc minh họa | Hành vi khi suy giảm | Điều kiện bảo vệ |
|---|---|---|
| **An toàn và tính đúng đắn**: xác thực, phân quyền, ghi giao dịch hợp lệ | Không bỏ qua kiểm tra; có thể tạm từ chối giao dịch mới nếu không thể thực hiện an toàn | Không xác nhận thành công giả, không tạo giao dịch trùng hoặc thiếu |
| **Luồng chính**: checkout, tạo đơn, truy vấn trạng thái thiết yếu | Giữ một phần năng lực xử lý, giới hạn tốc độ công bằng | Đo tỷ lệ hoàn tất đầu cuối và độ trễ thực |
| **Trải nghiệm bổ sung**: gợi ý, nội dung tùy chọn, analytics không thiết yếu | Tắt nhánh gọi, phục vụ fallback đã thử nghiệm hoặc từ chối nhẹ | Không để nhánh OFF tiếp tục chiếm tải backend |
| **Tác vụ nền không gấp**: báo cáo định kỳ, email marketing | Giảm concurrency hoặc hoãn vào queue bền vững | Giữ sự kiện nguồn, giới hạn backlog/TTL, xử lý lại an toàn |

**Ưu tiên không đồng nghĩa bỏ hẳn người dùng ít quan trọng.** Hệ thống có thể dùng quota riêng, weighted fair queueing hoặc giới hạn tối thiểu theo tenant để bảo vệ công bằng, nhất là dịch vụ có cam kết đa khách hàng.

### Tránh “shed” rồi tăng tải hơn trước

Nếu một API trả lỗi cho client nhưng client lập tức retry không giới hạn, tổng request đến có thể tăng. Với các hệ thống nội bộ, kết hợp **retry budget, exponential backoff có jitter, deadline, circuit breaker** và số lần thử tối đa. Với client bên ngoài, dùng phản hồi/thông điệp phù hợp và thiết kế máy chủ chịu được việc có client không tuân thủ Retry-After.

Tránh mở và đóng chế độ shedding liên tục theo từng giây. Có thể dùng ngưỡng vào/ra khác nhau (*hysteresis*) và thời gian quan sát ổn định; song khi phát hiện ghi sai dữ liệu, cần ngăn nguồn gây hại tức thời, không trì hoãn chỉ vì cơ chế chống dao động.

## 5. Backpressure: buộc tốc độ tạo công việc phù hợp sức tiêu thụ

Trong hệ thống bất đồng bộ, backlog tăng có thể là **tín hiệu producer phát nhanh hơn consumer xử lý**. Nếu cứ nhận vô hạn, queue sẽ đầy, hết thời hạn lưu giữ hoặc tốn tài nguyên đến mức làm hỏng cả luồng chính.

Các cơ chế backpressure thường gặp:

1. **Bounded queue:** giới hạn số phần tử/byte chờ; khi đầy, producer phải chờ có giới hạn hoặc nhận tín hiệu từ chối.
2. **Credit/window:** consumer cấp số “suất” công việc còn có thể nhận; producer chỉ gửi trong ngân sách.
3. **Pause/resume:** producer hoặc consumer tạm ngừng đọc/gửi khi downstream chạm ngưỡng, tiếp tục khi có đủ headroom.
4. **Concurrency điều chỉnh:** giảm số việc xử lý song song khi downstream chậm, tránh tăng số request đang chờ.
5. **Tín hiệu tốc độ:** trả thông tin về khả năng xử lý để upstream giảm nhịp, kèm backoff khi thích hợp.

Điều quan trọng là **nghĩa của việc đã nhận công việc**. Nếu một API trả `202 Accepted`, yêu cầu cần được lưu bền vững và có cách truy vết trạng thái theo hợp đồng; nó **không đồng nghĩa** công việc nghiệp vụ đã hoàn tất. Nếu queue đầy hoặc không có khả năng lưu tin cậy, trả lời từ chối rõ ràng an toàn hơn nhận việc rồi làm mất.

### Mẫu vòng đời công việc khi có backpressure

```mermaid
flowchart TD
    A["Producer tạo công việc"] --> B{"Queue còn chỗ và có thể lưu bền vững?"}
    B -->|Có| C["Ghi công việc + định danh theo dõi"]
    B -->|Không| D["Giảm tốc/tạm dừng hoặc phản hồi từ chối"]
    D --> E["Backoff và thử lại có giới hạn nếu an toàn"]
    E --> B
    C --> F["Consumer nhận trong giới hạn concurrency"]
    F --> G{"Kết quả nghiệp vụ chắc chắn?"}
    G -->|Thành công| H["Ghi trạng thái hoàn tất và ACK đúng lúc"]
    G -->|Lỗi tạm thời| I["Retry có giới hạn hoặc đưa vào DLQ"]
    G -->|Không rõ| J["Tra cứu/đối soát trước khi retry tác dụng phụ"]
```

Với delivery *at least once*, cùng message có thể được xử lý nhiều lần. Cần **idempotency key, ranh giới transaction, cơ chế deduplication hoặc xử lý bù phù hợp**. Không xóa queue hoặc chuyển hàng loạt sang DLQ chỉ để đồ thị backlog giảm; phải đối soát lượng công việc hợp lệ, tuổi message và khả năng replay.

### Nếu producer không thể chậm lại

Một số luồng như webhook bên ngoài hoặc telemetry tốc độ cao có thể không kiểm soát được producer. Khi đó hệ thống cần **giới hạn tiếp nhận ngay ở biên**, đưa vào hàng đợi có quota và chính sách từ chối/giảm mẫu minh bạch theo đặc tính dữ liệu. Không dùng cơ chế mất mẫu cho giao dịch tài chính hoặc sự kiện nghiệp vụ bắt buộc khi hợp đồng không cho phép.

## 6. Phối hợp với timeout, retry và circuit breaker

Rate limit, shedding và backpressure có thể thất bại nếu các thành phần xung quanh giữ retry không giới hạn hoặc request chờ vô thời hạn.

| Cơ chế phụ trợ | Tác dụng | Nguy cơ nếu cấu hình sai |
|---|---|---|
| **Deadline end-to-end** | Giới hạn tổng thời gian một giao dịch còn giá trị | Deadline quá ngắn tạo thất bại giả; phía server có thể đã hoàn tất ghi |
| **Timeout từng hop** | Không giữ thread/connection vô hạn khi phụ thuộc chậm | Timeout của client không bảo đảm tác vụ server đã hủy |
| **Retry budget** | Giới hạn tổng lần thử lại trong một đơn vị thời gian hoặc theo request | Retry nhiều tầng có thể nhân số request lên rất lớn |
| **Exponential backoff + jitter** | Tránh mọi client thử lại cùng lúc | Nếu không giới hạn lần thử, vẫn có thể tạo tải lớn |
| **Circuit breaker** | Ngừng gọi phụ thuộc liên tục thất bại, trả fallback/từ chối sớm | Mở/đóng dao động hoặc fallback không an toàn |
| **Bulkhead** | Giới hạn tài nguyên một luồng/tenant dùng | Pool riêng không giúp nếu mọi luồng vẫn chung DB bị bão hòa |

Một request đến hệ thống nhiều tầng có thể bị retry ở SDK, API gateway, service và database driver. Ví dụ mỗi trong ba tầng thử tối đa ba lần có thể dẫn đến **tối đa 27 lời gọi ở tầng cuối** trong tình huống xấu, tùy cách triển khai. Đội ứng trực cần tìm **nơi retry thật sự đang xảy ra** và đặt ngân sách toàn tuyến để ngăn bùng nổ.

Riêng thao tác có tác dụng phụ, **timeout không chứng minh thất bại nghiệp vụ**. Gọi lại lệnh thu tiền, tạo đơn hoặc xóa dữ liệu mà không kiểm tra trạng thái có thể gây kết quả trùng. Đừng dùng retry để “giải phóng backlog” nếu chưa có cơ chế idempotency và đối soát.

## 7. Phản hồi API khi hạn chế hoặc từ chối tải

Trả phản hồi **đúng ngữ nghĩa và có thể hành động được** giúp client xử lý hợp lý, người dùng biết trạng thái và đội trực đo được mức độ suy giảm.

| Phản hồi | Khi thường phù hợp | Lưu ý |
|---|---|---|
| **429 Too Many Requests** | Client hoặc tenant vượt giới hạn tốc độ/chính sách quota | Cân nhắc `Retry-After` nếu có thể chỉ ra thời gian thử lại phù hợp; tránh tiết lộ quota nhạy cảm |
| **503 Service Unavailable** | Dịch vụ tạm không có năng lực tiếp nhận hoặc đang bảo vệ quá tải | Có thể dùng `Retry-After` khi có cơ sở; cần phân biệt với lỗi 503 do hạ tầng khác |
| **202 Accepted** | Công việc đã được tiếp nhận bền vững và sẽ xử lý bất đồng bộ theo hợp đồng | Cần định danh/trạng thái theo dõi; không báo đã hoàn tất nghiệp vụ |
| **200/2xx với fallback** | Chức năng cốt lõi thật sự đã hoàn tất và phần tùy chọn được suy giảm đúng hợp đồng | Không dùng kết quả thành công giả cho thanh toán, dữ liệu sai hoặc quyền truy cập |

`Retry-After` có thể mang số giây hoặc ngày HTTP theo chuẩn. Không đưa một giá trị ước đoán quá lạc quan khiến hàng loạt client thức dậy cùng lúc; client nên có backoff và jitter. Khi từ chối request, ghi rõ trong API contract liệu **request đã được thực hiện hay chưa**; với lỗi ở đường ghi, có thể cần status lookup theo idempotency key thay vì retry mù quáng.

Ví dụ phản hồi minh họa khi quota bị vượt:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 5

{"error":"rate_limited","message":"Hãy thử lại sau."}
```

Chọn `429` hay `503` theo **nguyên nhân và hợp đồng thực tế**, không dùng mã trạng thái làm cách “làm xanh” dashboard. SLI cần theo dõi cả tỷ lệ request bị từ chối có chủ đích, không loại toàn bộ khỏi mẫu rồi tuyên bố người dùng đã phục hồi.

## 8. Chọn cơ chế nào trong từng dạng sự cố?

| Dấu hiệu chính | Hướng ưu tiên cân nhắc | Cần xác nhận trước | Nếu làm sai có thể |
|---|---|---|---|
| Một tenant phát nhiều request vượt cam kết | Rate limit theo tenant, quota/concurrency riêng | Định danh đáng tin, công bằng, headroom của dịch vụ | Chặn nhầm khách hàng hợp lệ, quota chia theo IP thiếu chính xác |
| Traffic đột biến, hệ thống bắt đầu timeout | Admission control và load shedding theo ưu tiên | Lớp giao dịch phải giữ, SLI đầu cuối, retry từ client | Retry storm hoặc từ chối cả luồng cốt lõi |
| DB chậm, pool gần cạn dù RPS không tăng | Giới hạn concurrency, circuit breaker, shedding ở điểm gọi DB | Timeout, in-flight, điểm chia sẻ connection | Chuyển lỗi sang tầng khác, tăng queue/timeout |
| Producer phát nhanh hơn consumer, backlog tăng | Backpressure, giảm tốc producer/consumer, queue giới hạn | TTL, lưu bền vững, khả năng producer tuân theo | Mất message, hết hạn job, tăng backlog vô hạn |
| Một loại job nền chiếm tài nguyên của checkout | Quota/bulkhead; giảm concurrency hoặc tạm hoãn job | Sự kiện nguồn đã lưu, thời hạn nghiệp vụ, cách replay | Mất quyền lợi khách hàng hoặc làm dữ liệu không nhất quán |
| Dịch vụ phụ tùy chọn lỗi và bị retry dồn dập | Circuit breaker, tắt feature flag, retry budget | Nhánh fallback độc lập và an toàn | Luồng chính vẫn gọi phụ thuộc lỗi hoặc trả dữ liệu sai |
| Có dấu hiệu ghi trùng hoặc sai dữ liệu | Chặn nguồn ghi/rate limit nghiêm ngặt, điều tra và đối soát | Tính đúng đắn, idempotency, trạng thái giao dịch, quyền quyết định | Tiếp tục thực hiện lệnh không thể đảo ngược |

**Một loại sự cố có thể cần nhiều cơ chế theo thứ tự:** tạm giảm request đến, rồi giới hạn số request đồng thời và làm producer giảm tốc để hệ thống đủ thời gian tiêu backlog. Sau khi ổn định mới tăng dần quota về mức bình thường.

## 9. Quy trình Incident Command khi hệ thống quá tải

```mermaid
flowchart TD
    A["Phát hiện tải/lỗi và phân cấp tác động"] --> B["Đo điểm nghẽn, retry, queue và luồng nghiệp vụ"]
    B --> C["Chọn rate limit, shedding, backpressure hoặc phối hợp"]
    C --> D{"Hành động có an toàn cho giao dịch và dữ liệu?"}
    D -->|Không rõ| E["Tham vấn nghiệp vụ/dữ liệu, cô lập an toàn hơn"]
    E --> C
    D -->|Có| F["IC chốt phạm vi, owner, ngưỡng dừng và rollback"]
    F --> G["Triển khai có kiểm soát, ghi nhật ký"]
    G --> H["Đo tải thực, từ chối, thông lượng hữu ích và tính đúng đắn"]
    H --> I{"Luồng chính phục hồi, hậu quả còn trong giới hạn?"}
    I -->|Chưa| J["Dừng, điều chỉnh hoặc chuyển phương án an toàn"]
    J --> C
    I -->|Có| K["Truyền thông mức suy giảm, theo dõi backlog"]
    K --> L["Sửa nguyên nhân, mở tải từng bước và cập nhật runbook"]
```

### Bước 1 — Xác minh tác động và điểm nghẽn

IC xác nhận người dùng, tenant, vùng, endpoint, chức năng nghiệp vụ nào bị ảnh hưởng, mức nghiêm trọng theo thang SEV của tổ chức và xu hướng lan rộng. *Technical lead* kiểm tra biểu đồ **RPS đến, RPS hoàn tất, error rate, p95/p99, in-flight, queue depth/age, retry rate, pool saturation**, theo từng nhóm có ý nghĩa.

Không suy từ “CPU cao” rằng phải tăng replica; bottleneck thực có thể là database, quota API bên thứ ba hoặc worker giữ khóa. Nếu tăng số replica vô điều kiện, có thể khiến số connection đến DB càng vượt giới hạn.

### Bước 2 — Đặt mục tiêu và chọn chính sách

Mục tiêu ví dụ: “Ngăn checkout timeout và đảm bảo không phát sinh giao dịch trùng; có thể hoãn báo cáo nội bộ và giảm gợi ý.” Đặt câu hỏi:

- Lớp request nào **bắt buộc** và lớp nào có thể trì hoãn, từ chối hoặc suy giảm?
- Điểm đặt giới hạn nào cắt được tải **trước khi** chiếm tài nguyên khan hiếm?
- Nếu từ chối/tạm hoãn, khách hàng có được phản hồi đúng và công việc có được giữ bền vững không?
- Chính sách theo tenant/nhóm có tạo bất công hoặc gây rủi ro bảo mật không?
- Có thể đo hiệu quả trên kết quả nghiệp vụ, không chỉ trên lỗi HTTP hay CPU không?

Tài liệu runbook nên có **giới hạn khởi điểm đã được thử nghiệm**, không lấy một con số ngẫu nhiên trong sự cố. Nếu cần thay đổi vượt phạm vi đã thử, IC phải ghi giả định và mốc kiểm chứng.

### Bước 3 — Phân vai và bảo đảm khả năng hoàn tác

- **Incident Commander:** chốt ưu tiên, chế độ giảm tải, phạm vi, mốc cập nhật và quyết định nếu biện pháp không hiệu quả.
- **Technical lead/on-call:** kiểm tra vị trí đặt limiter, downstream, giới hạn queue, triển khai và đo trước/sau.
- **Communications lead:** thông báo mức từ chối/trì hoãn cho hỗ trợ và bên liên quan; công bố phần chức năng chưa khả dụng.
- **Chuyên gia dữ liệu/nghiệp vụ/bảo mật:** tham gia khi liên quan thanh toán, quyền truy cập, dữ liệu hoặc xử lý bù.

Ghi các giá trị **trước thay đổi**: quota, burst, concurrency, deadline, retry policy, ưu tiên và quy tắc queue. Xác định thao tác hoàn tác có làm traffic dồn trở lại không. Không để nhiều người cùng chỉnh quota ở gateway, service và broker mà thiếu điều phối.

### Bước 4 — Áp dụng và theo dõi theo bước

Khi dữ liệu an toàn, có thể áp dụng giới hạn tại phạm vi vừa đủ, quan sát phản ứng rồi điều chỉnh. Trong tình huống ghi sai dữ liệu đang diễn ra, cần **ngăn nguồn gây hại ngay** thay vì giữ một phần traffic nguy hiểm để canary.

Ở mỗi mốc đo:

1. Xác minh policy thực sự có hiệu lực: số request được nhận, bị từ chối, bị trì hoãn theo endpoint/tenant.
2. Đo thông lượng **hoàn tất nghiệp vụ**, độ trễ và số request đang chạy; phát hiện retry tăng.
3. Kiểm tra tài nguyên downstream, queue depth/age, DLQ và thời hạn lưu giữ công việc.
4. Đối soát giao dịch chưa rõ, bản ghi trùng/thiếu và tác dụng phụ của việc thay đổi.
5. So sánh với tiêu chí dừng; giữ, nới hoặc siết tiếp khi có bằng chứng.

Nếu quota siết quá mạnh khiến đơn hợp lệ bị từ chối hàng loạt mà bottleneck không cải thiện, đó là **thất bại của phương án**, không nên tiếp tục chỉ vì tài nguyên hiển thị đẹp hơn.

### Bước 5 — Truyền thông và xác nhận phục hồi

Trạng thái có thể là “đã giảm tải, checkout hoạt động ổn định nhưng báo cáo và chức năng phụ còn hạn chế”. Không nói “dịch vụ hoàn toàn bình thường” khi một phần người dùng nhận 429/503 hoặc công việc tồn chưa được xử lý.

Để xác nhận phục hồi cần kiểm tra **SLI luồng người dùng chính, tính đúng đắn dữ liệu, phạm vi request bị từ chối, tuổi backlog và độ ổn định qua cửa sổ đủ đại diện**. Khi nguyên nhân được khắc phục, nới quota và tăng concurrency **từng bước**, tránh làn sóng request/retry được giải phóng cùng lúc.

## 10. Tình huống xuyên suốt: checkout quá tải vì job phân tích

**Bối cảnh giả định:** Hệ thống bán hàng dùng chung database cho checkout và một số job báo cáo. Khi chương trình khuyến mãi bắt đầu, lưu lượng mua hàng tăng. Đồng thời các worker phân tích khởi chạy nhiều truy vấn nặng và SDK có retry sau timeout. DB connection pool gần đầy, độ trễ checkout tăng mạnh.

Các số liệu sau **chỉ là ví dụ học tập**, không phải ngưỡng SLO/SEV chuẩn:

| Mốc giả định | Quan sát | Quyết định và kỳ vọng |
|---|---|---|
| 20:01 | Checkout 5xx tăng từ dưới 0,5% lên 8%, p95 từ 500 ms lên 5 giây | Mở sự cố, xác minh tác động giao dịch |
| 20:04 | DB connection chạm giới hạn; report worker có nhiều query chờ và retry | Giả thuyết tranh chấp tài nguyên, kiểm tra trace/job |
| 20:07 | Giảm concurrency job báo cáo từ mức hiện tại về quota an toàn đã thử nghiệm | **Backpressure/giới hạn concurrency:** giảm tốc consumer gây tải DB |
| 20:09 | Hạn chế tạo job báo cáo mới, đưa yêu cầu vào queue bền vững có giới hạn | **Rate limit/admission control:** tránh tiếp nhận việc không thể hoàn tất |
| 20:12 | Nếu DB vẫn sát trần, ưu tiên từ chối sớm request báo cáo và gợi ý ít quan trọng | **Load shedding:** bảo vệ ngân sách cho checkout |
| 20:18 | Checkout 5xx giảm về gần mức nền, p95 giảm; DB pool ổn định; job báo cáo tồn chờ | Chỉ kết luận **luồng chính đang phục hồi**, báo rõ báo cáo bị chậm |
| Sau ổn định | Đối soát đơn, đo backlog và thời gian xử lý bù, sửa retry và tách ngân sách DB | Hoàn tất giảm thiểu, chuẩn bị khôi phục đầy đủ |
| Trước mở lại | Tăng concurrency từng mức, theo dõi kết nối/queue tuổi lớn và giao dịch | Tránh đợt tải mới làm sập lại DB |

### Tại sao không chỉ tăng connection pool?

Nếu giới hạn kết nối của database đã gần mức tối đa, tăng pool ở mỗi instance có thể làm database cạn tài nguyên nhanh hơn. Hạn chế job phân tích tại nơi phát sinh tải giúp bảo vệ bottleneck trực tiếp hơn. **Tuy nhiên** nếu các giao dịch checkout cũng gây khóa dài hoặc truy vấn bất thường, vẫn cần điều tra đường checkout; việc giảm tải báo cáo chỉ là biện pháp tình thế.

### Lưu ý về việc hoãn báo cáo

Không tự động xác nhận “báo cáo đã hoàn tất” khi mới nhận công việc. Nếu báo cáo có nghĩa vụ thời hạn cụ thể, đội ứng trực phải kiểm tra **tuổi backlog**, dự báo khả năng tiêu hết trong thời hạn và phối hợp với nhóm nghiệp vụ về cách thông báo chậm. Không xóa job hoặc làm mất yêu cầu để biểu đồ queue giảm.

## 11. Tình huống khác: API công khai bị retry storm

Một nhà cung cấp bên ngoài chậm, ứng dụng di động timeout rồi retry lập tức. Gateway giới hạn theo IP nhưng hàng nghìn người dùng qua mạng di động dùng IP chia sẻ, khiến người dùng hợp lệ bị chặn trong khi traffic độc hại vẫn lọt qua các IP khác.

Các bước cân nhắc:

1. Kiểm tra nơi tạo retry: SDK, gateway, service hay chính upstream; phân biệt retry từ client với yêu cầu mới.
2. Dùng định danh khách hàng/tenant được xác thực và lớp endpoint để áp quota công bằng; không chỉ dựa trên IP nếu đã có bằng chứng gây chặn nhầm.
3. Giới hạn concurrency tại điểm gọi phụ thuộc, có timeout và circuit breaker để cắt yêu cầu khi downstream thất bại.
4. Trả 429/503 và thông tin thử lại phù hợp; kiểm tra client thực tế có tuân thủ backoff/jitter không.
5. Đo **tỷ lệ hành động hoàn thành** trên từng nhóm client, không chỉ tỷ lệ lỗi ở gateway; nếu vẫn không có năng lực, cân nhắc suy giảm tính năng phụ.

Nếu API xử lý **thao tác ghi**, client không được retry không giới hạn khi chưa biết request trước đã hoàn tất hay chưa. Nên dùng idempotency key và tra cứu trạng thái theo hợp đồng đã thiết kế. Kết quả cần đối soát, nhất là khi thanh toán hoặc tạo đơn.

## 12. Mẫu runbook điều phối giảm tải

Đây là **mẫu nhật ký quyết định để học tập**, không phải cấu hình tự áp dụng trên một nền tảng. Mỗi giới hạn, thuật toán và khóa quota phải được kiểm thử trên workload thực trước khi sử dụng trong production.

```yaml
incident_id: "INC-EXAMPLE-507"
service: "checkout-and-reporting"
phase: "impact_mitigation"
incident_commander: "IC ca trực"
technical_owner: "On-call backend"
communications_owner: "Communications lead"
impact:
  observed: "Checkout 5xx/p95 tăng, database connection gần giới hạn"
  affected_journeys: "Tạo đơn và thanh toán; báo cáo chạy chậm"
  data_integrity: "Đang kiểm tra giao dịch trạng thái chưa rõ"
hypothesis: "Report worker tranh DB connection, retry gây tăng tải"
priority:
  preserve: "Checkout hợp lệ, xác thực và dữ liệu giao dịch"
  reduce: "Report job và chức năng phân tích không khẩn cấp"
changes:
  - action: "limit_report_job_concurrency"
    scope: "Report workers production"
    before: "Ghi quota/concurrency hiện tại"
    after: "Giới hạn an toàn đã kiểm thử cho DB"
  - action: "limit_report_admission"
    scope: "Report API; phân biệt theo tenant/độ ưu tiên"
    behavior: "Nhận vào queue bền vững có giới hạn hoặc từ chối rõ"
  - action: "shed_optional_load_if_needed"
    scope: "Chức năng tùy chọn, theo ngưỡng overload thực tế"
    behavior: "Từ chối sớm hoặc fallback đã kiểm thử"
preconditions:
  - "Sự kiện/job được lưu bền vững và có định danh"
  - "Biết TTL/backlog và cách xử lý lại an toàn"
  - "Không bỏ qua kiểm tra giao dịch và phân quyền"
expected_effect:
  - "Số connection/in-flight và retry vào DB giảm"
  - "Checkout hoàn tất đúng, 5xx/p95 giảm"
verification:
  - "Request đến/được nhận/bị từ chối theo API và tenant"
  - "Checkout success rate, p95, 5xx, DB pool và retry rate"
  - "Backlog depth/age, DLQ, số job hoàn tất/thiếu/trùng"
  - "Đối soát các giao dịch trạng thái chưa xác định"
stop_conditions:
  - "Checkout tiếp tục xấu đi hoặc xuất hiện sai lệch dữ liệu"
  - "Backlog gần vượt giới hạn lưu giữ/thời hạn cam kết"
  - "Rate limit làm mất khả năng tiếp cận của nhóm khách hàng hợp lệ"
failure_response: "Dừng điều chỉnh; đánh giá quota, thứ tự ưu tiên hoặc cô lập sâu hơn"
remaining_impact:
  - "Báo cáo có thể chậm hoặc bị từ chối có chủ đích"
  - "Cần kiểm tra lượng công việc tồn trước khi nới quota"
review: "Theo mốc IC và tại bàn giao ca"
restoration: "Nới giới hạn từng bước khi có headroom, xử lý backlog an toàn"
follow_up:
  - "Sửa cơ chế retry/timeout, thêm bulkhead/quota riêng"
  - "Kiểm thử overload, cảnh báo backlog và SLI nghiệp vụ"
  - "Cập nhật runbook, postmortem không đổ lỗi và diễn tập"
```

Trong runbook thực tế nên bổ sung **đường dẫn hệ thống điều khiển, dashboard, người có quyền thay đổi, cách kiểm tra limiter phân tán, quy trình hoàn tác và thời gian cấu hình lan truyền**. Không lưu khóa truy cập, token hoặc dữ liệu cá nhân trong tài liệu.

## 13. Kiểm chứng hiệu quả: đo thông lượng hữu ích, không chỉ số bị từ chối

Điều cần biết sau thay đổi là **có nhiều giao dịch chính hoàn tất đúng hơn không**, chứ không phải “queue trống” hoặc “CPU giảm”.

| Nhóm bằng chứng | Cần quan sát | Dấu hiệu phương án chưa đạt |
|---|---|---|
| **Nhu cầu đến** | Request đến từ khách hàng thật, retry tách riêng, lưu lượng theo tenant/API | Traffic giảm vì client không kết nối được hoặc đang timeout |
| **Tiếp nhận và từ chối** | Accepted rate, 429/503, tỷ lệ load shed và lớp ưu tiên | Hầu hết khách hàng bị chặn dù bottleneck chưa bớt |
| **Hoàn tất nghiệp vụ** | Checkout success, đơn đúng trạng thái, p95/p99 đầu cuối | HTTP 200 tăng nhưng giao dịch thực chưa hoàn tất |
| **Điểm nghẽn** | Concurrency, DB pool, CPU, memory, I/O, downstream quota | Tài nguyên hạ nguồn vẫn sát giới hạn hoặc retry tiếp tục tăng |
| **Công việc tồn** | Queue depth, tuổi message, TTL, DLQ, tốc độ xử lý bù | Backlog tăng vô hạn, message hết hạn hoặc biến mất |
| **Tính đúng đắn** | Giao dịch trùng/thiếu, đối soát, idempotency, thao tác retry | Sai dữ liệu hoặc công việc bị xác nhận thành công giả |
| **Độ công bằng** | Tỷ lệ bị từ chối của các nhóm khách hàng, tác động SLA | Một tenant/nhóm bị khóa ngoài do quota hoặc khóa limit sai |

Nên phân tách **lỗi chủ động từ chối** và **lỗi ngoài ý muốn** để điều tra nguyên nhân, nhưng vẫn tính cả hai khi đánh giá trải nghiệm và tác động thực tế. Tránh chỉ tính thành công trên tập request đã lọt qua limiter; làm vậy có thể che tỷ lệ người dùng không đạt mục tiêu.

### Những giới hạn đo lường cần ghi rõ

- Chỉ số của gateway có thể không bao gồm request không tới được edge.
- Queue length giảm có thể do xóa/drop/DLQ, không chứng minh đã xử lý xong.
- Tốc độ request thành công có thể cao nhưng nhiều giao dịch bị nhân đôi tác dụng phụ.
- Mốc 5 phút ổn định chưa đủ với lỗi tích tụ kết nối, backlog hoặc đỉnh tải theo giờ.
- Một nhóm người dùng có thể bị giới hạn quá mức dù metric toàn hệ thống cải thiện.

Khi thiếu dữ kiện, ghi “đang xác minh” và bổ sung tín hiệu phù hợp thay vì tuyên bố sự cố đã hết.

## 14. Nới giới hạn và xử lý backlog sau sự cố

Khôi phục năng lực thường có rủi ro **tái tạo một đợt quá tải**: khi mở lại quota, khách hàng retry và các job chờ có thể chạy đồng loạt. Do đó, không tự động tăng mọi giới hạn lên mức cũ chỉ vì biểu đồ CPU trở lại bình thường.

Quy trình gợi ý:

1. **Xác minh nguyên nhân được kiểm soát:** phụ thuộc đã phục hồi, query/timeout/retry được sửa hoặc tài nguyên có headroom đã kiểm chứng.
2. **Ước lượng công việc tồn:** backlog, tuổi job, hạn lưu giữ, nhóm ưu tiên và nhu cầu mới tiếp tục đến.
3. **Chọn tốc độ giải phóng an toàn:** tăng concurrency/consumer từng bước theo năng lực database, network và dịch vụ downstream.
4. **Giữ ngưỡng dừng:** nếu p95/5xx, tài nguyên hoặc lỗi giao dịch xấu đi, giảm tốc hoặc quay lại chế độ bảo vệ.
5. **Đối soát:** xác nhận công việc đã được xử lý đúng, không thiếu/trùng, người dùng nhận trạng thái chính xác.
6. **Truyền thông và đóng vòng lặp:** công bố phần chức năng còn suy giảm, thời điểm khôi phục thực tế, giao action item để cập nhật thiết kế và diễn tập.

Một action item tốt sau postmortem có tiêu chí nghiệm thu cụ thể: “Kiểm thử tải khi reporting worker sinh 3 lần lưu lượng bình thường; xác nhận quota checkout được giữ, queue không quá giới hạn lưu giữ, retry hữu hạn và không có duplicate effect.” Các giá trị thử nghiệm cần lựa chọn theo năng lực/cam kết thật.

## 15. Sai lầm thường gặp

| Nhận định sai | Vì sao nguy hiểm | Cách phù hợp |
|---|---|---|
| “Giảm RPS là đã hết sự cố.” | Người dùng có thể bị từ chối hàng loạt; giao dịch vẫn lỗi | Đo thông lượng hoàn tất nghiệp vụ, tỷ lệ từ chối và SLI đầu cuối |
| “Rate limit theo IP luôn công bằng.” | NAT, proxy và mạng di động làm nhiều user chung IP | Ưu tiên khóa xác thực phù hợp, kiểm tra tác động theo tenant |
| “Càng tăng giới hạn queue càng an toàn.” | Độ trễ, RAM và tuổi message tích tụ, hết TTL | Queue có giới hạn, backpressure và chính sách từ chối rõ |
| “Retry giúp phục hồi nhanh.” | Retry nhiều tầng tăng tải và trùng tác dụng phụ | Retry budget, backoff/jitter, deadline và idempotency |
| “Load shedding nghĩa là drop bất kỳ request nào.” | Có thể từ chối công việc quan trọng hơn, mất dữ liệu | Ưu tiên nghiệp vụ, từ chối trước khi nhận, quan sát tác động |
| “Thêm pod là khỏi cần giới hạn concurrency.” | Nhiều pod có thể làm DB hay API ngoài quá tải | Đo điểm nghẽn, budget downstream, quota theo luồng |
| “Tạm dừng consumer là xong.” | Producer vẫn đẩy, backlog hết thời hạn lưu giữ | Giám sát queue depth/age, backpressure tận nguồn |
| “HTTP 202 nghĩa là tác vụ đã hoàn tất.” | Hứa thành công khi chưa xử lý hoặc chưa lưu bền vững | Có trạng thái pending/complete minh bạch và mã định danh theo dõi |
| “Nới quota ngay khi thấy xanh.” | Burst và backlog làm quá tải tái phát | Tăng dần với tiêu chí dừng, theo dõi dài đủ đại diện |

## 16. Bài tập tình huống

**Tình huống A — Giới hạn tại đâu?** API có 1.000 RPS nhưng cơ sở dữ liệu chỉ đủ sức chịu khoảng 80 truy vấn đồng thời. Các request nặng có thời gian truy vấn rất khác nhau; gateway đang đặt ngưỡng 1.500 RPS.

*Gợi ý:* Giới hạn RPS tổng có thể chưa bảo vệ pool. Cần cân nhắc giới hạn concurrency/admission tại nơi gọi DB, phân lớp request theo chi phí, timeout và đo headroom thực; kết hợp rate limit ở ingress để tránh burst lớn.

**Tình huống B — Chặn nhầm do NAT.** Nhiều khách hàng dùng chung IP, nhận 429 trong khi một số tenant khác vẫn chiếm nhiều tài nguyên. Một thành viên đề nghị tăng quota cho toàn bộ IP.

*Gợi ý:* Cần xem chính sách định danh và công bằng; tăng quota IP toàn cục có thể làm tăng quá tải. Ưu tiên rate limit theo tenant/account đã xác thực hoặc phân lớp giao dịch, giữ giới hạn tổng theo năng lực hạ nguồn.

**Tình huống C — Queue tăng nhưng CPU giảm.** Đội tạm dừng consumer để tránh quá tải DB. Một giờ sau CPU worker giảm, queue tăng liên tục và nhiều message sắp hết TTL.

*Gợi ý:* Đây chưa phải phục hồi. Cần tính tốc độ enqueue/dequeue, tuổi backlog, khả năng producer giảm tốc, xử lý ưu tiên hoặc mở consumer trong giới hạn an toàn. Không xóa queue để làm biểu đồ đẹp; đánh giá nguy cơ vi phạm thời hạn và thông báo.

**Tình huống D — Thanh toán bị timeout.** Gateway thanh toán chậm, client timeout và retry. Mỗi retry có thể tạo lệnh thu tiền mới nếu không có idempotency.

*Gợi ý:* Không chỉ tăng retry hoặc trả 200 khi chưa rõ kết quả. Phải giảm nhịp, kiểm tra trạng thái phía nhà cung cấp, dùng idempotency key/đối soát, giới hạn concurrency và bảo vệ người dùng khỏi thu tiền trùng. Nếu không thể bảo đảm, tạm từ chối giao dịch mới với thông báo đúng.

**Tình huống E — Nới quota khi hồi phục.** Sau khi giảm tải, p95 checkout ổn định nhưng còn 200.000 job báo cáo tồn. Một kỹ sư muốn bật toàn bộ worker và bỏ rate limit để xử lý hết trong vài phút.

*Gợi ý:* Cần tăng concurrency theo bậc, theo dõi DB headroom, queue age, retry và tỷ lệ giao dịch chính; giữ ngưỡng dừng. Nếu có thể, ưu tiên job sắp hết hạn và có kế hoạch đối soát kết quả.

## 17. Checklist thực hành trong ca trực

**Trước khi bật giới hạn hoặc shed tải:**

- [ ] Xác định tác động người dùng, luồng chính, chức năng có thể giảm và rủi ro dữ liệu.
- [ ] Đo request đến, request hoàn tất, retry, in-flight, queue depth/age và bottleneck.
- [ ] Chọn rate limit, load shedding, backpressure phù hợp; xác định khóa quota, phạm vi và cách phản hồi.
- [ ] Kiểm tra đường từ chối/hoãn không làm mất, sai hoặc trùng tác dụng nghiệp vụ.
- [ ] Ghi giá trị ban đầu, quyền thao tác, owner, ngưỡng dừng và đường khôi phục.

**Sau khi thay đổi:**

- [ ] Xác minh policy thực sự có hiệu lực ở gateway, service, worker và downstream liên quan.
- [ ] Đo cả request bị từ chối lẫn tỷ lệ hoàn tất giao dịch, không chỉ 5xx hoặc CPU.
- [ ] Kiểm tra retry storm, DB/connection pool, quota bên ngoài và tải lan sang vùng khác.
- [ ] Theo dõi queue depth/age, DLQ, trạng thái giao dịch chưa rõ và khả năng xử lý bù.
- [ ] Truyền thông mức suy giảm cùng mốc cập nhật, ghi nhật ký quyết định và owner.
- [ ] Khi ổn định, tăng năng lực dần, kiểm tra backlog/dữ liệu rồi đóng việc cải tiến runbook.

## Ghi nhớ

- **Rate limiting** đặt ngân sách cho tốc độ/yêu cầu hoặc chi phí được tiếp nhận.
- **Load shedding** chủ động từ chối phần việc khi năng lực thực tế không đủ, nhằm bảo vệ phần quan trọng.
- **Backpressure** truyền tín hiệu để producer giảm nhịp theo sức tiêu thụ và giới hạn backlog.
- **Từ chối sớm có kiểm soát** thường tốt hơn nhận quá nhiều rồi để tất cả timeout, nhưng phải trung thực về phần người dùng bị từ chối.
- **Tính đúng đắn, idempotency, dữ liệu bền vững, giới hạn retry và khả năng quan sát** là điều kiện an toàn, đặc biệt với giao dịch ghi và hệ thống hàng đợi.

Trong Incident Command, lựa chọn đúng dựa trên **tác động nghiệp vụ, điểm nghẽn thực và năng lực còn lại**, không dựa riêng vào một đồ thị RPS. Sau khi giảm tác động, cần xác minh luồng chính phục hồi, xử lý công việc còn tồn, nới giới hạn theo từng bước và chuyển những bài học về quota, retry, queue, runbook và diễn tập vào postmortem không đổ lỗi.
