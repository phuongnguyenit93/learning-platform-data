# Công bố giới hạn dịch vụ và hành vi mà phía gọi cần chuẩn bị

Một API có thể có tài liệu request/response rất chính xác nhưng vẫn khó tích hợp nếu không cho biết **mỗi client được gọi bao nhiêu lần**, **khi nào bị giới hạn**, **phải chờ bao lâu**, **được retry lúc nào**, **một yêu cầu đã timeout có thể vẫn đang được xử lý hay không**, và **dịch vụ sẽ hoạt động ra sao khi quá tải hoặc một thành phần phụ thuộc bị sự cố**. Bên gọi không thể thiết kế hệ thống đáng tin cậy chỉ dựa trên việc “HTTP 200 là thành công”.

Giả sử một nhà bán hàng đồng bộ đơn hàng từ API mỗi phút. Vào giờ cao điểm, ứng dụng gửi đồng thời hàng trăm request, gặp nhiều phản hồi **429 Too Many Requests**, rồi retry tất cả ngay lập tức. Hành vi đó có thể làm áp lực hệ thống tăng hơn nữa. Nếu API không công bố giới hạn, tín hiệu chờ và quy tắc xử lý, cả phía cung cấp lẫn phía gọi đều dễ tạo ra một **vòng lặp quá tải**.

Bài học thuộc chương **Độ tin cậy và hành vi khi có sự cố** của module **INTEGRATION_API_FUNDAMENTALS**, nơi API được xem như một **hợp đồng giao tiếp giữa các hệ thống**. Mục tiêu là biết cách công bố giới hạn thực tế, phân biệt các loại cam kết, diễn đạt tình huống lỗi bằng HTTP và metadata phù hợp, đồng thời xây dựng phía gọi có khả năng tự điều chỉnh và phục hồi khi điều kiện vận hành không lý tưởng.

## 1. Giới hạn dịch vụ là một phần của hợp đồng API

**Service limit** là ràng buộc mà phía cung cấp áp dụng để bảo vệ tài nguyên, công bằng giữa các client, duy trì hiệu năng và kiểm soát chi phí. Một giới hạn có thể liên quan đến **số request**, **số tác vụ đồng thời**, **dung lượng dữ liệu**, **khoảng thời gian xử lý**, **phạm vi truy vấn** hoặc **lượng tài nguyên còn có thể lưu trữ**.

Hợp đồng tốt không chỉ cho một con số tối đa; nó trả lời **giới hạn áp dụng cho ai, trên phạm vi nào, đo bằng cách nào và điều gì xảy ra nếu vượt giới hạn**.

### 1.1. Phân biệt các loại giới hạn

| Loại giới hạn | Ví dụ minh họa | Điều phía gọi cần biết |
| --- | --- | --- |
| **Rate limit** | 120 request/phút | Áp dụng theo client, tenant, user, API hay tổ hợp nào? Cửa sổ và burst ra sao? |
| **Quota theo kỳ** | 100.000 request/ngày | Kỳ bắt đầu/kết thúc lúc nào? Hết quota có được xử lý bằng cách chờ không? |
| **Concurrency limit** | Tối đa 8 tác vụ đang xử lý cùng lúc | Request nào chiếm slot, bao giờ slot được giải phóng? |
| **Request body limit** | Tối đa 2 MiB cho JSON | Tính theo byte nào? Upload file đi theo luồng khác không? |
| **Header/URI limit** | Giới hạn tổng header hoặc độ dài URI | Có nguy cơ bị từ chối trước khi ứng dụng xử lý không? |
| **Pagination limit** | Tối đa 100 phần tử/trang | Server từ chối hay tự giảm limit? Có cursor không? |
| **Truy vấn đắt tiền** | Chỉ cho phép ngày tìm kiếm trong phạm vi 90 ngày | Bộ lọc nào cần tác vụ báo cáo bất đồng bộ? |
| **Deadline/timeout** | Đồng bộ tối đa 15 giây | Đây là giới hạn ứng dụng, gateway hay client? Sau timeout tác vụ còn chạy không? |
| **Kích thước hoặc lưu lượng kết quả** | Tối đa N record/file hoặc N job xuất cùng lúc | Tác vụ lớn xử lý qua phân trang, chunking hay export? |
| **Lưu trữ và vòng đời** | Kết quả job được giữ 7 ngày | Sau thời hạn đó có còn tra cứu được trạng thái hoặc tải kết quả không? |
| **Kết nối và webhook** | Giới hạn số subscription hoặc thời hạn retry callback | Phía nhận cần đáp ứng nhanh tới mức nào và chống trùng ra sao? |

**Các con số trong bảng chỉ để minh họa**, không phải giá trị mặc định hoặc giới hạn chung của HTTP. Một API có thể không áp dụng mọi loại giới hạn, nhưng loại nào có ảnh hưởng tới khả năng tích hợp thì cần được công bố.

### 1.2. Giới hạn kỹ thuật, năng lực hệ thống và cam kết chất lượng khác nhau

| Thuật ngữ | Ý nghĩa chính | Ví dụ |
| --- | --- | --- |
| **Limit/quota** | Ngưỡng được áp đặt cho phía gọi hoặc thao tác | Tối đa 120 request/phút/client |
| **Capacity** | Năng lực hệ thống trong điều kiện vận hành xác định | Xử lý được một mức tải đã kiểm thử |
| **SLO (Service Level Objective)** | Mục tiêu đo lường chất lượng dịch vụ | 99,9% request hợp lệ dưới một ngưỡng độ trễ, theo phép đo được định nghĩa |
| **SLA (Service Level Agreement)** | Thỏa thuận dịch vụ có phạm vi, điều kiện và hậu quả khi không đạt | Cam kết availability theo điều khoản đã thỏa thuận |
| **Error budget** | Phần sai lệch còn chấp nhận được so với SLO trong kỳ đo | Một tỷ lệ request được phép không đạt mục tiêu |
| **Operational behavior** | Cách API phản hồi khi bị giới hạn hoặc gặp sự cố | Trả 429 với hướng chờ, 503 khi quá tải tạm thời |

Không nên gọi một mục tiêu SLO nội bộ là **SLA có hiệu lực ràng buộc** khi chưa có thỏa thuận tương ứng. Cũng không nên mô tả “hệ thống có thể chịu 1.000 RPS trong benchmark” như một quota hoặc cam kết đối với mọi client. Năng lực phụ thuộc endpoint, kích thước payload, số bộ lọc, vùng triển khai, trạng thái cache và các thành phần phụ thuộc.

## 2. Mỗi giới hạn phải có phạm vi và phép đo rõ ràng

Một câu như “API hỗ trợ 100 request/phút” là chưa đủ:

- **100 request cho mỗi access token**, cho cả client application hay cho cả tenant?
- Một tenant có nhiều token thì tổng request có bị cộng dồn không?
- Các endpoint GET và POST cùng chia một ngân sách hay có giới hạn riêng?
- Mỗi request tính một đơn vị, hay một batch 1.000 item tiêu tốn nhiều đơn vị?
- Dùng **fixed window**, **sliding window**, **token bucket** hay chính sách khác?
- Có cho phép **burst** ngắn vượt tốc độ trung bình không?
- Nếu request thất bại với 4xx/5xx, nó có được tính vào quota hay không?
- Giới hạn là cố định theo gói dịch vụ, hay được điều chỉnh theo chính sách công bố?

### 2.1. Ví dụ bảng chính sách công bố cho một API

Giả sử API quản lý đơn hàng có **một gói tích hợp minh họa**:

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| Danh tính bị giới hạn | **client_id** đã xác thực trong **tenant** |
| Rate limit danh sách | Bình quân **120 GET/phút**, cho phép burst theo bộ đếm của nhà cung cấp |
| Đồng thời tác vụ xuất | Tối đa **3 export jobs** đang chạy cho mỗi tenant |
| Trang danh sách | **limit** từ 1 tới 100; mặc định 25 |
| Body JSON | Tối đa **2 MiB** ở giao diện nhận HTTP sau các biến đổi được công bố |
| Query thời gian | Tối đa 90 ngày cho tra cứu đồng bộ; phạm vi lớn dùng export |
| Deadline endpoint đồng bộ | Mục tiêu hoàn thành hoặc trả kết quả lỗi/nhận tác vụ trong 15 giây tại API gateway |
| Tuổi kết quả export | Kết quả được giữ 7 ngày sau khi hoàn tất |
| Hết hạn quota | Phản hồi theo lỗi đã công bố; không tạo tác vụ vượt giới hạn |

Giá trị **120/phút** là một quy ước năng lực có thể triển khai theo nhiều thuật toán. Nếu dùng token bucket thì số token sẵn có, tốc độ nạp và burst capacity phải được mô tả phù hợp; **không tự suy ra luôn cứ đúng đầu phút là bộ đếm được đặt lại**. Nếu quota tính theo cửa sổ ngày, cần công bố mốc UTC hay múi giờ áp dụng.

### 2.2. Hard limit và soft limit

- **Hard limit:** bị từ chối hoặc cắt giảm theo hợp đồng nếu vượt ngưỡng. Ví dụ body lớn quá mức cho phép có thể nhận **413 Content Too Large**.
- **Soft limit hoặc advisory limit:** phía cung cấp dùng để khuyến nghị tốc độ hoặc cảnh báo trước khi có thể bị giới hạn; không phải bảo đảm sẽ luôn có đủ năng lực tới ngưỡng đó.
- **Dynamic/adaptive limit:** ngưỡng có thể thay đổi khi hệ thống bảo vệ tài nguyên hoặc tùy gói dịch vụ. Cần nêu nguyên tắc, tín hiệu client được nhận và độ ổn định của giới hạn.

Nếu gói dịch vụ được nâng cấp, API có thể thay đổi ngân sách áp dụng. Nhưng **một client không nên phải đọc số giới hạn từ mã nguồn hoặc đoán bằng cách gửi quá tải**. Tài liệu, trang cấu hình hoặc metadata của giao thức phải có nguồn thông tin rõ ràng.

### 2.3. Không nhầm giới hạn với ranh giới quyền

Rate limit theo tenant là **chính sách sử dụng**, không phải cơ chế xác thực. Client vẫn phải xác thực và phân quyền cho mỗi thao tác. Header tự khai như **X-Tenant-Id** không đủ để xác định ai sở hữu quota nếu không được kiểm tra qua ngữ cảnh tin cậy.

Đối với môi trường nhiều tenant, chính sách giới hạn cũng phải tránh để một tenant chiếm hết tài nguyên của tenant khác; có thể dùng hạn mức theo tenant/client, giới hạn đồng thời và cơ chế phân vùng tài nguyên (*bulkhead*) phù hợp.

## 3. Hành vi khi vượt giới hạn phải được mô tả bằng response

Phía gọi cần phân biệt **throttling do tốc độ**, **hết ngân sách sử dụng**, **quá tải tạm thời** và **yêu cầu không phù hợp giới hạn cấu trúc**. Cùng một thông báo “đã vượt giới hạn” không đủ để quyết định retry.

### 3.1. HTTP 429 và Retry-After

**429 Too Many Requests** thường báo phía gọi đã gửi quá nhiều request trong một khoảng thời gian hoặc phạm vi giới hạn. Phản hồi minh họa:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Giảm tốc độ gửi request theo giới hạn áp dụng.",
  "limit_scope": "tenant_client"
}
~~~

**Retry-After** là header HTTP có giá trị **số giây chờ** hoặc **HTTP-date**; trong ví dụ này, **12** nghĩa là chờ khoảng 12 giây trước khi thử lại theo hướng dẫn server. HTTP không buộc mọi phản hồi 429 phải có Retry-After. Nếu không có, client cần áp dụng chính sách backoff, giới hạn số lần thử và deadline của chính mình.

Trường **code** và **limit_scope** trong body là phần mở rộng của API ví dụ, không phải trường chuẩn trong Problem Details (RFC 9457). Nếu body chứa thông tin quota/tenant, server phải bảo đảm không tiết lộ ngân sách hoặc dữ liệu của tổ chức khác.

**Retry-After không phải cam kết request tiếp theo chắc chắn thành công.** Đến thời điểm đó, quota có thể tiếp tục bị tiêu thụ bởi request khác, hoặc hệ thống vẫn đang quá tải. Client nên xử lý tín hiệu này cùng giới hạn retry cục bộ.

### 3.2. Phân biệt các mã liên quan

| HTTP status | Ý nghĩa thường liên quan tới giới hạn | Cách phía gọi nên hiểu |
| --- | --- | --- |
| **400 Bad Request** | Tham số vượt phạm vi hợp lệ, ví dụ limit=10000 khi max=100 | Sửa tham số theo contract, không retry nguyên dạng |
| **408 Request Timeout** | Server không nhận được request hoàn chỉnh trong thời gian chờ | Không đồng nhất với timeout mạng của client |
| **413 Content Too Large** | Nội dung request vượt mức server sẵn sàng/cho phép nhận | Giảm payload, chia lô hoặc dùng upload được hỗ trợ |
| **414 URI Too Long** | URI vượt khả năng hoặc giới hạn xử lý | Rút ngắn query, chuyển sang cách truy vấn khác nếu contract hỗ trợ |
| **429 Too Many Requests** | Vượt tốc độ hoặc hạn mức yêu cầu được áp dụng | Giảm nhịp; tôn trọng Retry-After nếu có |
| **431 Request Header Fields Too Large** | Trường header hoặc tổng kích thước header quá lớn | Giảm header/token/cookie không cần thiết theo contract |
| **503 Service Unavailable** | Server tạm thời không đáp ứng được, ví dụ quá tải hoặc bảo trì | Backoff có giới hạn, có thể dùng Retry-After nếu có |
| **504 Gateway Timeout** | Gateway/proxy không nhận phản hồi kịp từ upstream | Kết quả upstream có thể không xác định; đừng suy ra rollback |
| **507 Insufficient Storage** | Không đủ khả năng lưu trạng thái/representation theo ngữ cảnh được hỗ trợ | Không tự coi là lỗi quota request; xem chi tiết hợp đồng |

Mã HTTP chỉ là một phần hợp đồng. Cần phân biệt **hết quota cứng của gói dịch vụ** với **quá tốc độ tạm thời**: nếu ngân sách ngày đã hết và không được cấp thêm tới kỳ tiếp theo, client cần dừng hoặc thay đổi lịch xử lý, thay vì retry liên tục từng giây. Đừng tự động gán HTTP 429 cho mọi giới hạn bộ nhớ, CPU hoặc dung lượng lưu trữ.

### 3.3. 503 và bảo trì có thể kèm Retry-After

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: Fri, 27 Nov 2026 12:30:00 GMT

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "TEMPORARILY_UNAVAILABLE"
}
~~~

Ví dụ cho thấy **dạng HTTP-date** của Retry-After. Ngày là thời điểm minh họa, không phải lịch bảo trì thực tế. Với 503, Retry-After có thể chỉ khoảng thời gian dự kiến dịch vụ tạm ngưng; client vẫn phải có deadline và xử lý thất bại nếu trạng thái kéo dài.

### 3.4. Thêm metadata giới hạn một cách nhất quán

Một API có thể cung cấp các header như **X-RateLimit-Limit**, **X-RateLimit-Remaining** hoặc **X-RateLimit-Reset** nếu đã định nghĩa rõ ngữ nghĩa. Đây là tên **theo quy ước riêng**, không được mặc định mọi API đều dùng hoặc cùng diễn giải. Nếu sử dụng trường **RateLimit** theo một đặc tả cụ thể, cần xác nhận đúng phiên bản đặc tả đang áp dụng và mô tả cách tính cho client.

Ví dụ minh họa cho một hợp đồng riêng:

~~~http
HTTP/1.1 200 OK
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 31
X-RateLimit-Reset: 1795766460
Content-Type: application/json

{"data":[]}
~~~

Trong ví dụ này, **X-RateLimit-Reset** được giả định là Unix timestamp theo giây; trong những API khác, một trường tên tương tự có thể biểu diễn **số giây còn lại**. Vì vậy **không viết client suy đoán ngữ nghĩa chỉ từ tên header**.

Metadata còn lại mang tính tức thời: nhiều request hoặc nhiều worker của cùng tenant có thể làm quota thay đổi giữa lúc response được gửi và request kế tiếp đến. Đừng dùng **Remaining: 1** để kết luận một request sau đó chắc chắn được chấp nhận.

## 4. Giới hạn kích thước, phân trang và công việc đắt

Không phải lỗi giới hạn nào cũng nên được xử lý bằng retry. Nếu request vượt **hard limit cấu trúc**, client phải **thay đổi cách gửi dữ liệu**, không chờ vài giây rồi gửi lại body y hệt.

### 4.1. Body, header và URL

Ví dụ endpoint nhận JSON tối đa 2 MiB, nhưng client gửi JSON 12 MiB. Server có thể trả **413 Content Too Large** và hướng dẫn:

- Gửi nhiều batch nhỏ nếu endpoint hỗ trợ.
- Dùng endpoint import bất đồng bộ với định dạng và dung lượng cho phép.
- Với file, sử dụng giao thức upload phù hợp thay vì đưa toàn bộ vào một JSON field.
- Không gửi dư field hoặc metadata không cần thiết.

Khi công bố giới hạn byte, phải xác định rõ tính trên **body sau giải nén** hay **body nhận theo wire**, vì payload nén có thể nhỏ khi truyền nhưng rất lớn sau giải nén. Hệ thống cũng nên bảo vệ khỏi payload gây tiêu tốn tài nguyên khi giải nén, parse hoặc xác minh schema.

Ví dụ query chứa hàng nghìn ID có thể vượt giới hạn URI hoặc header. Nếu API hỗ trợ batch POST cho tìm kiếm, có thể dùng nó với ràng buộc input khác; **không tùy tiện chuyển GET sang POST** nếu server không công bố endpoint đó.

### 4.2. Phân trang không chỉ là giới hạn hiệu năng

~~~http
GET /v1/orders?status=paid&limit=50&cursor=opaque_cursor HTTP/1.1
~~~

Nếu API công bố tối đa **limit=100**, client không được tự yêu cầu 10.000 để “tiết kiệm HTTP call”. Server có thể:

1. Trả **400** khi limit vượt giá trị hợp lệ; hoặc
2. Tự **clamp** về max và cho biết giá trị thực tế đã áp dụng.

Cả hai đều có thể là thiết kế có chủ đích. Hợp đồng phải ghi rõ để phía gọi không nhầm số yêu cầu với số phần tử sẽ nhận. Đối với phân trang bằng cursor, client nên dựa vào **next_cursor/has_more** thay vì tổng số ước lượng, và phải dự phòng cursor hết hạn hoặc truy vấn bị thay đổi.

### 4.3. Phân loại truy vấn đồng bộ và bất đồng bộ

Một endpoint lọc dữ liệu 90 ngày có thể đáp ứng nhanh; cùng truy vấn trên 5 năm dữ liệu và nhiều điều kiện join có thể vượt deadline, tạo tải lớn. Cách công bố tốt hơn là:

| Loại nhu cầu | Giao diện phù hợp |
| --- | --- |
| Danh sách ngắn, đọc theo trang | GET với limit, cursor và thời gian chờ rõ |
| Thống kê nhỏ trong phạm vi được hỗ trợ | Endpoint query/aggregate với giới hạn filter |
| Xuất dữ liệu lớn | Tạo job bất đồng bộ, nhận operation ID, tải kết quả khi xong |
| Báo cáo nặng theo tenant | Quota riêng, giới hạn concurrency, trạng thái và thời hạn lưu |

Một **202 Accepted** với operation resource giúp phía gọi không giữ kết nối HTTP chờ tác vụ nhiều phút. Nhưng 202 chỉ xác nhận đã được chấp nhận để xử lý theo hợp đồng, **không chứng minh báo cáo đã được tạo xong**.

## 5. Timeout, deadline và trạng thái chưa xác định

**Timeout** là khoảng thời gian một thành phần chờ trước khi kết luận rằng nó không muốn hoặc không thể chờ lâu hơn. **Deadline** là thời điểm cuối cho toàn bộ thao tác. Chúng có thể nằm ở nhiều lớp:

~~~mermaid
flowchart LR
    C[Client] -->|Timeout của client| G[Gateway]
    G -->|Timeout upstream| A[API Service]
    A -->|Timeout truy vấn| D[(Database)]
    A -->|Timeout dependency| P[Payment Provider]
~~~

| Lớp | Ví dụ | Điều cần nhớ |
| --- | --- | --- |
| **Client HTTP timeout** | Ngừng chờ response sau 10 giây | Client hết chờ **không đồng nghĩa server đã dừng** |
| **Gateway timeout** | Gateway chờ upstream 12 giây | Có thể trả 504 khi upstream chưa phản hồi kịp |
| **Application deadline** | API cố hoàn thành hoặc trả trạng thái trong 8 giây | Cần truyền và tuân thủ ngân sách thời gian ở các lời gọi phụ thuộc |
| **Database query timeout** | Hủy truy vấn quá tốn thời gian | Không tự biết transaction khác đã commit hay chưa |
| **Job timeout** | Tác vụ được đánh dấu quá hạn sau 15 phút | Cần chính sách hủy, retry, điều tra và trạng thái cuối |

Ví dụ client chờ **10 giây** nhưng API có thể đã commit giao dịch ở giây thứ 9 và response mất trên mạng ở giây thứ 10. Client nhận exception, song tài nguyên **vẫn tồn tại**. Hệ thống cần thiết kế rõ trạng thái này, đặc biệt với POST thanh toán, tạo đơn hoặc gửi tiền.

### 5.1. Một timeout có thể có nhiều ý nghĩa

| Tình huống | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Client không kết nối được | Client chưa nhận xác nhận từ server | Server có nhận request ở một lần thử khác hay không |
| Client hết thời gian chờ | Client không có kết quả trong deadline | Nghiệp vụ chắc chắn chưa thực hiện |
| Gateway trả 504 | Gateway không nhận upstream response kịp | Upstream chắc chắn đã rollback |
| Server trả 408 | Server không nhận request hoàn chỉnh đúng thời hạn của nó | Mọi hệ thống trung gian đều chưa thấy dữ liệu |
| Client nhận 202 + operation ID | Server đã tiếp nhận theo contract | Operation cuối cùng thành công |
| Client nhận 201 sau commit được cam kết | Tài nguyên đã được tạo trong phạm vi đã công bố | Search index hoặc báo cáo cập nhật ngay tức thì |

**Lỗi truyền tải có thể khiến kết quả trở nên bất định đối với phía gọi.** Vì vậy hợp đồng cần hướng dẫn **tra cứu trạng thái bằng request ID/operation ID**, hoặc retry cùng **Idempotency-Key** cho cùng ý định khi API hỗ trợ.

### 5.2. Thiết kế deadline xuyên nhiều lớp

Một lỗi phổ biến là client có deadline 5 giây nhưng server gọi ba dịch vụ phụ thuộc, **mỗi dịch vụ timeout 5 giây**, cộng thêm retry riêng. Yêu cầu có thể kéo dài rất lâu sau khi client đã bỏ cuộc.

Giả sử một request cần xử lý tối đa 8 giây tại API:

~~~text
Ngân sách ví dụ: 8.000 ms
  Kiểm tra xác thực và dữ liệu đầu vào: 300 ms
  Truy vấn thông tin tài nguyên: 1.000 ms
  Gọi dịch vụ phụ thuộc: 4.000 ms
  Lưu kết quả và tạo response: 1.000 ms
  Dự phòng dao động: 1.700 ms
~~~

Các số chỉ minh họa, **không phải cấu hình được khuyến nghị cho mọi API**. Ý tưởng là dành ngân sách cho toàn bộ luồng và **không khởi động thao tác có thể vượt deadline còn lại**. Trong kiến trúc phù hợp, cancellation và deadline được truyền tới downstream; tuy nhiên **gửi tín hiệu hủy không bảo đảm một side effect đã xảy ra được rollback**.

Khi công bố timeout, cần phân biệt **thời gian chờ của endpoint đồng bộ**, **thời gian xử lý tối đa của job** và **mục tiêu latency**. Một SLO p95 2 giây không đồng nghĩa mọi request sẽ bị dừng ở giây thứ 2.

### 5.3. Phía gọi cần cơ chế tra cứu kết quả sau timeout

Ví dụ tạo tác vụ bằng khóa chống trùng:

~~~http
POST /v1/exports HTTP/1.1
Idempotency-Key: export-client42-20261127-01
Content-Type: application/json

{"from":"2026-11-01","to":"2026-11-27"}
~~~

Nếu response bị mất, client **không nên gửi POST mới với khóa hoàn toàn khác** ngay lập tức. Client có thể thử lại **cùng key và cùng ý định** nếu API cam kết idempotency, hoặc tra cứu bằng operation reference đã lưu. Hợp đồng phải nêu key được lưu bao lâu, payload có thể thay đổi không và cách xử lý request đang chạy.

## 6. Retry phải có điều kiện, ngân sách và trách nhiệm rõ

Retry có ích trước các lỗi tạm thời nhưng cũng có thể **khuếch đại sự cố**. Nếu 100 client đều gửi 3 lần sau khi server chậm, hệ thống có thể phải xử lý nhiều lời gọi hơn đúng lúc không còn năng lực đáp ứng.

### 6.1. Không phải mọi lỗi đều có thể retry nguyên dạng

| Phản hồi hoặc tình huống | Retry tự động? | Ghi chú |
| --- | --- | --- |
| **429** vì vượt rate limit | Có điều kiện | Tôn trọng Retry-After; chỉ retry khi còn deadline và phù hợp quota |
| **503** vì quá tải tạm thời | Có điều kiện | Backoff, jitter, giới hạn lần thử; không dồn lại cùng lúc |
| **502/504** ở gateway | Có điều kiện | Với thao tác ghi phải xét idempotency và trạng thái không xác định |
| **408** từ server | Có điều kiện | Xem method, phạm vi request đã xử lý và contract |
| **400/422** vì tham số không hợp lệ | Thường **không** | Phải sửa request |
| **401** token thiếu/hết hạn | Không retry mù | Đi theo luồng lấy credential mới nếu được phép |
| **403** thiếu quyền | Thường **không** | Cần cấp quyền/sửa policy, không tăng tốc retry |
| **409/412** do xung đột | Không retry y nguyên vô điều kiện | Đọc trạng thái, điều chỉnh theo version hoặc quy tắc nghiệp vụ |
| **413/414/431** | **Không** với cùng payload | Giảm kích thước hoặc đổi cách gọi được hỗ trợ |
| **Timeout không có HTTP response** | Tùy method và idempotency | Không biết server đã thực hiện tác dụng phụ hay chưa |

**GET** thường có ngữ nghĩa an toàn (không được thiết kế để tạo side effect nghiệp vụ), nên retry đọc với giới hạn có thể phù hợp. **PUT** và **DELETE** có tính lũy đẳng theo ngữ nghĩa HTTP dự kiến, nhưng vẫn cần kiểm tra tác dụng phụ thực tế và điều kiện đồng thời. **POST** tạo tài nguyên, thanh toán hoặc gửi thông báo không được retry tùy ý nếu không có bảo đảm chống trùng.

### 6.2. Backoff, jitter và deadline

Một chính sách client có thể dùng:

~~~text
base_delay = 500 ms
max_delay = 8.000 ms
max_attempts = 4 (bao gồm lần đầu)
total_deadline = 20.000 ms

delay_cap(attempt) = min(max_delay, base_delay * 2^(attempt-1))
delay = random_uniform(0, delay_cap(attempt))  # full jitter minh họa
~~~

Đây là chính sách **minh họa**, không phải ngưỡng mặc định cho mọi API. **Jitter** làm các client không đồng loạt gửi lại đúng cùng thời điểm. Với Retry-After, client cần xem khoảng chờ do server yêu cầu như một tín hiệu phải tôn trọng theo hợp đồng; nếu chờ hết thời gian đó làm vượt deadline thì nên **dừng và báo trạng thái chưa hoàn tất**, không cố retry sớm.

Trước khi retry cần trả lời đủ ba câu hỏi:

1. **Retry có thể tạo thêm tác dụng phụ không?** Với POST thanh toán, cần ID/idempotency và tra cứu trạng thái.
2. **Có còn ngân sách thời gian và số lần thử không?** Retry không được kéo dài vô hạn.
3. **Server có đang yêu cầu giảm tải không?** Tôn trọng 429/503/Retry-After và giảm concurrency.

### 6.3. Ví dụ TypeScript cho một GET có giới hạn retry

Ví dụ này chỉ dành cho **GET đọc dữ liệu**, không áp dụng nguyên xi cho POST có side effect:

~~~typescript
function retryAfterMilliseconds(
  header: string | null,
  nowMs: number
): number | null {
  if (header === null) return null;
  const value = header.trim();
  if (/^[0-9]+$/.test(value)) {
    const seconds = Number(value);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }
  const atMs = Date.parse(value);
  return Number.isFinite(atMs) ? Math.max(0, atMs - nowMs) : null;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function getWithRetry(
  url: string,
  initialDeadlineMs = 15000
): Promise<Response> {
  const deadlineAt = Date.now() + initialDeadlineMs;
  const maxAttempts = 4;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const remaining = deadlineAt - Date.now();
    if (remaining <= 0) throw new Error("GET_DEADLINE_EXCEEDED");

    let response: Response | undefined;
    let transientError: unknown;
    try {
      // Ví dụ dùng môi trường có hỗ trợ AbortSignal.timeout.
      response = await fetch(url, {
        method: "GET",
        signal: AbortSignal.timeout(Math.min(4000, remaining))
      });
    } catch (error) {
      transientError = error;
    }

    if (response?.ok) return response;

    const retryableStatus =
      response?.status === 429 || response?.status === 503 ||
      response?.status === 502 || response?.status === 504;
    const retryable = transientError !== undefined || retryableStatus;
    if (!retryable || attempt === maxAttempts) {
      throw new Error(
        response ? "GET_HTTP_" + response.status : "GET_NETWORK_FAILURE"
      );
    }

    const retryAfter = retryAfterMilliseconds(
      response?.headers.get("Retry-After") ?? null,
      Date.now()
    );
    const cap = Math.min(8000, 500 * 2 ** (attempt - 1));
    const jitterDelay = Math.floor(Math.random() * cap);
    const delay = retryAfter === null
      ? jitterDelay
      : Math.max(retryAfter, jitterDelay);
    if (delay >= deadlineAt - Date.now()) {
      throw new Error("GET_RETRY_BUDGET_EXCEEDED");
    }
    await sleep(delay);
  }
  throw new Error("GET_ATTEMPTS_EXHAUSTED");
}
~~~

Mã TypeScript minh họa **giới hạn số lần thử, deadline tổng, Retry-After và jitter**. Trong sản phẩm thực tế còn cần truyền cancellation từ caller, phân biệt timeout với lỗi mạng không thể retry, kiểm tra URL đích không bị chuyển hướng tới host ngoài tin cậy, đảm bảo phản hồi được xử lý/đóng tài nguyên đúng cách và thêm telemetry theo chính sách. Client không được dùng Retry-After làm **quyền gửi vượt rate limit**; nó chỉ định một khoảng chờ.

### 6.4. Retry nhiều tầng làm nhân lưu lượng

Nếu client retry 3 lần, gateway retry 3 lần và một service phía sau retry 3 lần, **một ý định ban đầu có thể tạo tối đa hàng chục lời gọi downstream**, tùy nơi failure xảy ra. Không nên mặc định mỗi tầng tự retry không phối hợp.

Đối với chuỗi tích hợp, cần chọn **tầng chịu trách nhiệm retry chính**, chia sẻ deadline, giới hạn tổng số attempt và không retry thao tác ghi ở tầng không hiểu idempotency. Một **retry budget** tổng giúp ngăn amplification khi hệ thống bắt đầu chậm.

## 7. Quá tải, backpressure và bảo vệ tài nguyên

Khi hệ thống không đủ capacity, xử lý tiếp tất cả request vào hàng đợi không giới hạn có thể làm độ trễ tăng, hết bộ nhớ và khiến các request vốn có thể thành công cũng thất bại. **Backpressure** là cơ chế thông báo hoặc áp đặt để phía gửi giảm tốc, giảm concurrency, chờ hoặc chuyển sang luồng xử lý khác.

### 7.1. Các cơ chế bảo vệ thường gặp

| Cơ chế | Mục tiêu | Hành vi phía gọi cần chuẩn bị |
| --- | --- | --- |
| **Rate limiting** | Giới hạn lượng yêu cầu theo đơn vị thời gian | Giảm nhịp, giữ ngân sách quota, xử lý 429 |
| **Concurrency limit** | Giới hạn công việc đang xử lý cùng lúc | Giữ pool/queue có giới hạn, chờ slot hoặc xử lý từ chối |
| **Load shedding** | Bỏ bớt công việc khi quá tải | Chấp nhận 503/429, backoff, giảm nhu cầu thứ yếu |
| **Bounded queue** | Tránh tích tụ yêu cầu vô hạn | Không giả định mọi request đã được xếp hàng |
| **Circuit breaker** | Ngừng gọi tạm thời dependency đang lỗi | Có fallback hoặc thông báo tạm thời; không spam kiểm tra |
| **Bulkhead** | Cô lập tài nguyên theo loại workload hoặc tenant | Không để job nặng làm nghẽn mọi endpoint |
| **Caching và request coalescing** | Giảm truy vấn lặp hợp lệ | Hiểu độ mới và quyền dữ liệu; không dùng cache sai tenant |
| **Async job** | Dời công việc dài khỏi request tương tác | Theo dõi operation ID và trạng thái cuối |

Các cơ chế này không thay thế nhau. **Circuit breaker** của client không phải giấy phép bỏ qua lỗi; nó là cách ngừng tạo thêm tải trong một khoảng thời gian và thử phục hồi có kiểm soát. Phía cung cấp cũng cần có chính sách **load shedding** phù hợp thay vì xếp hàng đến khi toàn bộ dịch vụ sụp đổ.

### 7.2. Hạn chế cạnh tranh giữa nhiều loại request

Một API có thể phục vụ cả:

- GET đơn hàng cho màn hình người dùng, yêu cầu latency thấp.
- POST tạo đơn với yêu cầu tính toàn vẹn cao.
- GET báo cáo tổng hợp đắt tiền.
- Export hàng triệu dòng qua worker.

Nếu tất cả dùng chung worker pool không giới hạn và chỉ áp một rate limit tổng, các job báo cáo có thể gây nghẽn thao tác giao dịch. Có thể dùng **pool riêng, concurrency limit theo workload, quota theo tenant hoặc ưu tiên có kiểm soát**. Nhưng hợp đồng vẫn phải xác định khi nào request bị từ chối hoặc đưa vào hàng đợi.

**Ưu tiên nghiệp vụ** cần minh bạch ở mức thích hợp; không nên hứa “mọi request đều được xử lý ngay” chỉ vì API đã nhận kết nối HTTP.

### 7.3. Client cần có local rate limiter và queue hữu hạn

Nếu client có 20 worker cùng dùng một credential, mỗi worker tự gửi tối đa 120 request/phút sẽ khiến tổng tải vượt giới hạn 120 request/phút cho credential đó. **Giới hạn server tính theo phạm vi nào thì client phải điều tiết trên cùng phạm vi đó**, ví dụ dùng một bộ đếm hoặc hàng đợi chung cho client/tenant.

Một chiến lược:

1. Lập lịch request theo ngân sách chung của danh tính tích hợp.
2. Giới hạn số request đang chạy và số lượng đang chờ trong queue.
3. Khi nhận 429, ngừng lấy công việc mới trong thời gian phù hợp và giảm tốc.
4. Khi 503, xử lý backoff/circuit breaker theo ranh giới dependency.
5. Khi backlog quá lớn, ưu tiên công việc quan trọng, giảm tải hoặc công bố trạng thái chậm thay vì tích lũy vô hạn.
6. Lưu checkpoint bền vững cho công việc đồng bộ lớn để có thể tiếp tục sau sự cố.

Queue hữu hạn phải có hành vi khi đầy: từ chối nhận thêm, ghi vào hàng đợi bền vững, hoặc yêu cầu hệ thống nguồn chậm lại. **Không lặng lẽ bỏ mất công việc** rồi báo “đã nhận” nếu chưa có hợp đồng về mất dữ liệu.

## 8. Suy giảm chức năng có kiểm soát khi phụ thuộc gặp sự cố

Một API có thể phụ thuộc vào dịch vụ vận chuyển, tìm kiếm, gợi ý sản phẩm hoặc thanh toán. Khi dependency hỏng, không phải mọi endpoint đều phải ngừng hoạt động; nhưng cũng không phải thao tác nào được phép trả dữ liệu giả hoặc báo thành công một phần.

### 8.1. Phân biệt graceful degradation và sai lệch dữ liệu

| Tình huống | Degradation có thể chấp nhận | Degradation không chấp nhận |
| --- | --- | --- |
| Dịch vụ gợi ý sản phẩm lỗi | Không hiện phần gợi ý; vẫn trả thông tin sản phẩm chính | Tự bịa giá hoặc tồn kho để lấp kết quả |
| Search index cập nhật trễ | Công bố tính nhất quán cuối, cho phép GET theo ID từ nguồn chính | Khẳng định kết quả tìm kiếm là toàn bộ dữ liệu mới nhất |
| Dịch vụ ảnh thumbnail lỗi | Trả ảnh dự phòng đã được cho phép | Trả link nhầm file của tenant khác |
| Dịch vụ thanh toán không rõ trạng thái | Trả trạng thái pending/unknown và cơ chế đối soát | Báo paid hoặc failed khi chưa có bằng chứng |
| Dịch vụ gửi email lỗi | Đưa thông báo vào outbox để retry nếu được hỗ trợ | Bỏ qua hoàn toàn nhưng báo email đã gửi |
| Báo cáo tổng hợp lỗi | Dùng số liệu cache có nhãn **as_of** nếu nghiệp vụ cho phép | Đưa số liệu cũ thành số real-time chính xác |

**Graceful degradation phải giữ các bất biến bảo mật và nghiệp vụ.** Không bao giờ bỏ qua xác thực, ranh giới tenant hoặc điều kiện ghi chỉ vì hệ thống đang quá tải. Một luồng thanh toán có yêu cầu đối soát chính xác thường phải **fail closed hoặc chuyển sang trạng thái chưa xác định** thay vì tự tạo dữ liệu thay thế.

### 8.2. API công bố dữ liệu bị suy giảm như thế nào?

Ví dụ phản hồi trả dữ liệu đơn hàng chính nhưng thiếu phần gợi ý, với extension theo hợp đồng:

~~~json
{
  "data": {
    "id": "ord_901",
    "status": "confirmed"
  },
  "meta": {
    "degraded": true,
    "unavailable_features": ["delivery_estimate"],
    "data_as_of": "2026-11-27T08:00:00Z"
  }
}
~~~

Trong trường hợp này, **data_as_of** phải được định nghĩa rõ: nó chỉ áp dụng cho dữ liệu nào, thời điểm nguồn dữ liệu tương ứng và mức sai lệch có thể có. Nếu endpoint không cam kết hỗ trợ partial data, việc trả 200 với trường bị thiếu có thể khiến client hiểu sai; khi đó nên trả lỗi tạm thời thay vì âm thầm thay đổi schema.

Client phải biết phần dữ liệu nào **bắt buộc** để đưa ra quyết định, phần nào **có thể thiếu**. Chẳng hạn không thể hoàn tất vận chuyển chỉ dựa vào ước lượng tồn kho cũ nếu chính sách yêu cầu giữ hàng thành công trước.

## 9. Nhất quán dữ liệu, độ mới và vòng đời kết quả

Giới hạn dịch vụ không chỉ nói về lưu lượng; phía gọi còn cần hiểu **dữ liệu vừa ghi được quan sát như thế nào**, bản sao có thể trễ bao lâu và kết quả được giữ bao lâu.

### 9.1. Các hành vi đọc sau ghi

Giả sử POST tạo đơn trả 201, rồi client gọi GET danh sách ngay lập tức. Nếu danh sách dùng search index cập nhật bất đồng bộ, có thể chưa thấy đơn mới.

| Nhu cầu client | Cần hợp đồng công bố |
| --- | --- |
| **GET theo ID ngay sau 201** | Có bảo đảm read-your-writes hay không, từ nguồn nào? |
| **Tìm kiếm và danh sách** | Có dùng replica/index bất đồng bộ, độ mới và mức trễ kỳ vọng? |
| **Count/aggregate** | Số đếm exact tại snapshot, ước lượng hay dữ liệu cache? |
| **Webhook/event** | Có thể đến trùng, sai thứ tự hoặc chậm? Cách dedup và xử lý version? |
| **Export** | Dữ liệu gắn với thời điểm chốt hay truy vấn động suốt quá trình xuất? |

**Một thao tác ghi hoàn tất không tự chứng minh mọi cách đọc đều thấy thay đổi ngay**. Trong hệ thống dùng replica hay materialized view, API phải chỉ ra nguồn sự thật, mức độ trễ và cách client quan sát tiến độ nếu nghiệp vụ cần.

### 9.2. Retention và thời hạn sử dụng token/operation

Cần công bố thời hạn của:

- **Cursor**: còn dùng được bao lâu, có gắn với tenant/filter/snapshot không?
- **Operation status**: có thể tra cứu trong bao lâu sau khi job hoàn tất?
- **Export file**: URL tải còn hiệu lực bao lâu và file được giữ tới khi nào?
- **Idempotency-Key**: trong khoảng nào request cùng key được nhận diện là cùng ý định?
- **Webhook event history**: có cho replay lịch sử hoặc đối soát theo mốc không?
- **Client secret/access token**: hết hạn và thu hồi theo hợp đồng định danh nào?

Không dùng các thời hạn này thay thế lẫn nhau. Một signed download URL hết hạn sau 15 phút không có nghĩa file bị xóa sau 15 phút. Một idempotency record hết hạn không có nghĩa giao dịch tài chính trước đó được phép tạo trùng; còn cần điều kiện nghiệp vụ và đối soát.

## 10. Công bố SLI, SLO và SLA đủ cụ thể để đo được

Khi một đối tác hỏi “API có ổn định không?”, con số **99,9%** không tự có ý nghĩa nếu chưa biết **đo chỉ tiêu nào, trên tập request nào và trong khoảng thời gian nào**.

- **SLI (Service Level Indicator):** đại lượng đo thực tế, như tỷ lệ request hợp lệ thành công hoặc latency.
- **SLO (Service Level Objective):** mục tiêu mong muốn cho một SLI trong khoảng đo xác định.
- **SLA (Service Level Agreement):** thỏa thuận dịch vụ, có thể gồm chỉ tiêu, phạm vi, loại trừ và biện pháp khắc phục khi vi phạm theo điều khoản đã được chấp thuận.

### 10.1. Ví dụ SLO được định nghĩa đầy đủ

Một tuyên bố minh họa:

> Trong cửa sổ 30 ngày, mục tiêu là **99,9%** yêu cầu **GET /v1/orders/{id}** hợp lệ của các client production được xử lý thành công, đo tại API gateway đã xác thực. Phản hồi do client gây ra như 400 do input sai, 401 do token thiếu hoặc 403 do không đủ quyền không được tính là lỗi availability của dịch vụ theo công thức này. Cách xử lý 429 do quota và 5xx do phụ thuộc được mô tả trong định nghĩa đo.

Tuyên bố chỉ có giá trị thực tế khi công bố rõ:

1. **Tập request**: production, loại endpoint, tenant, vùng triển khai và phiên bản nào?
2. **Mẫu số**: tất cả request hay request đủ điều kiện sau khi loại trừ lỗi client?
3. **Tử số**: trường hợp được coi là đạt, ví dụ 2xx/3xx được kỳ vọng; có loại những 5xx nào?
4. **Thời gian**: cửa sổ rolling 30 ngày hay tháng lịch, múi giờ và cách tổng hợp?
5. **Phương pháp đo**: client-side, load balancer hay gateway, và thời điểm kết thúc request?
6. **Trường hợp loại trừ**: bảo trì có loại khỏi SLO hay SLA không, và dựa trên điều khoản nào?
7. **Cách công bố tình trạng**: status page, dashboard, báo cáo định kỳ, thông báo incident?

**Không mặc định rằng mọi 429 đều là lỗi dịch vụ.** Nếu client cố tình vượt quota đã công bố, 429 có thể là chính sách hoạt động bình thường. Nhưng nếu một thay đổi limit không thông báo khiến các request hợp lệ bị giới hạn bất ngờ, đó là vấn đề trải nghiệm tích hợp đáng điều tra. Cần tách **request bị từ chối đúng chính sách** khỏi **không thể đáp ứng mức dịch vụ đã cam kết**.

### 10.2. Tỷ lệ availability khác latency

Một API có thể trả 200 cho gần như mọi request nhưng mỗi request mất 30 giây. Vì vậy cần SLI riêng cho **độ trễ**, chẳng hạn tỷ lệ request hợp lệ hoàn thành dưới 1 giây hoặc phân vị **p95/p99** được đo theo định nghĩa.

| Chỉ tiêu | Nhu cầu được phản ánh | Điều cần chú ý |
| --- | --- | --- |
| **Availability / success ratio** | Có trả kết quả hợp lệ trong phạm vi kỳ vọng không? | Quy tắc phân loại status và timeout phải rõ |
| **Latency p50/p95/p99** | Trải nghiệm phần lớn và phần đuôi của phân phối độ trễ | Không nhầm latency trung bình với p99 |
| **Error rate theo endpoint** | Những thao tác nào lỗi nhiều? | Tách 4xx do client khỏi 5xx do server theo ngữ cảnh |
| **Throttling rate** | Khách hàng bị giới hạn thường xuyên đến đâu? | Phân biệt vượt quota đúng chính sách và cấu hình bất thường |
| **Queue wait / job age** | Tác vụ nền mất bao lâu mới bắt đầu và hoàn tất? | 202 không có nghĩa job xử lý ngay |
| **Data freshness lag** | Dữ liệu trên replica/search trễ bao lâu so với nguồn? | Phải chỉ ra nguồn và mốc đo |
| **Recovery time** | Mất bao lâu phục hồi sau sự cố? | Mục tiêu vận hành khác cam kết giao thức từng request |

### 10.3. RTO/RPO khi có yêu cầu khôi phục thảm họa

Nếu hợp đồng bao gồm khả năng phục hồi sau sự cố lớn, có thể cần:

- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục dịch vụ sau gián đoạn nghiêm trọng.
- **RPO (Recovery Point Objective):** mục tiêu độ lùi dữ liệu có thể chấp nhận khi phục hồi, thường hiểu là thời điểm dữ liệu được phục hồi so với mốc sự cố.

Ví dụ RPO 5 phút **không có nghĩa mọi request vừa gửi đều được xử lý trong 5 phút**. Nó nói về mục tiêu mất dữ liệu trong kịch bản khôi phục được xác định. Nếu có SLA bao gồm RTO/RPO, cần nêu sự kiện kích hoạt, phạm vi và phương pháp đo. Đừng lấy cấu hình backup mỗi 5 phút để khẳng định tự động có RPO 5 phút khi chưa kiểm thử phục hồi thực tế.

### 10.4. Error budget không phải giấy phép làm hỏng API

Giả sử SLO success ratio là 99,9% trong 30 ngày, phần còn lại là **0,1%** yêu cầu không đạt mục tiêu theo phép đo. Đây có thể được gọi là error budget. Nó hữu ích để cân bằng tốc độ thay đổi với độ tin cậy, nhưng không cho phép cố tình bỏ qua bảo mật, làm mất tiền hoặc vi phạm bất biến dữ liệu. Một lỗi integrity nghiêm trọng có thể không chấp nhận được dù tỷ lệ request lỗi rất nhỏ.

## 11. Thông báo bảo trì, sự cố và thay đổi giới hạn

Giới hạn hoặc hành vi vận hành không nên chỉ tồn tại trong tài liệu tĩnh. Khi thay đổi rate limit, thời gian ngừng dịch vụ hoặc endpoint được chuyển sang async, đối tác cần biết **khi nào có hiệu lực, ảnh hưởng tới client nào và phải sửa điều gì**.

### 11.1. Các loại thông báo nên phân biệt

| Loại | Thông tin tối thiểu bên gọi cần |
| --- | --- |
| **Bảo trì có kế hoạch** | Thời gian bắt đầu/kết thúc dự kiến, múi giờ, vùng/endpoint bị ảnh hưởng, có còn nhận write không |
| **Incident chưa xác định thời gian phục hồi** | Phạm vi ảnh hưởng, triệu chứng, cách theo dõi, hành động tạm thời |
| **Giảm năng lực tạm thời** | Limit/concurrency đang giảm và cách điều chỉnh tốc độ |
| **Thay đổi quota lâu dài** | Ngưỡng cũ/mới, phạm vi áp dụng, ngày hiệu lực và lộ trình migration |
| **Thay đổi timeout hoặc phân trang** | Endpoint nào đổi, client phải đặt lại deadline/limit hay chuyển sang async |
| **Thay đổi độ mới dữ liệu** | Source/index nào bị trễ và có thể dựa vào nguồn nào để đối soát |
| **Ngừng hỗ trợ phiên bản** | Mốc deprecated/sunset, quyền sử dụng giai đoạn chuyển tiếp, endpoint thay thế |

Một **status page** có thể giúp đối tác quan sát sự cố, nhưng không thay thế response HTTP cho từng request. Tương tự, lời hứa “sẽ luôn thông báo trước 30 ngày” chỉ nên được công bố khi phía cung cấp thực sự có khả năng thực hiện và có ngoại lệ khẩn cấp được định nghĩa.

### 11.2. Tránh thay đổi giới hạn theo cách phá vỡ client

Một API trước đây cho **1000 item/trang** chuyển về **100 item/trang** có thể khiến client giả định 1 request là đủ bị thiếu dữ liệu. Hướng an toàn là:

1. Công bố giới hạn mới và ngày áp dụng.
2. Chỉ ra client phải đọc **next_cursor/has_more** thay vì dựa vào page size cũ.
3. Cung cấp thời gian chuyển đổi phù hợp nếu có thể.
4. Theo dõi request sử dụng limit cũ và cách từ chối khi chính sách thay đổi.
5. Không âm thầm thay đổi kiểu, tên trường hoặc nghĩa của metadata hiện hữu.

Nếu giảm timeout đồng bộ, cần cung cấp cơ chế job/operation cho tác vụ dài thay vì chỉ bắt client tăng thời gian chờ. Nếu thay đổi cơ chế phân trang, phải tính tới bookmark/cursor cũ và quy tắc hết hạn.

### 11.3. Phân công trách nhiệm giữa hai phía

| Phía cung cấp API | Phía gọi API |
| --- | --- |
| Công bố giới hạn, phạm vi, status và cách chờ | Cấu hình scheduler, concurrency và local rate limit |
| Trả HTTP lỗi đúng loại, metadata nhất quán | Phân biệt lỗi tạm thời với lỗi không thể retry nguyên dạng |
| Bảo vệ tài nguyên bằng quota, bounded queue, load shedding | Có backoff/jitter, deadline, retry budget và queue hữu hạn |
| Hỗ trợ idempotency hoặc tra cứu kết quả cho thao tác nhạy cảm | Tái sử dụng key cho cùng ý định, không tự tạo side effect trùng |
| Công bố độ mới, retention và trạng thái job | Xử lý eventual consistency, cursor hết hạn, job đang xử lý |
| Theo dõi và thông báo sự cố/thay đổi lớn | Theo dõi status, lưu checkpoint, vận hành cảnh báo và khôi phục |
| Bảo vệ tenant, credential, audit | Không chia sẻ token và không lộ dữ liệu qua log/caching |

Khả năng phục hồi là **trách nhiệm của cả hai bên**. Server không nên bắt client suy đoán khi nào retry, nhưng client cũng không nên mặc định mọi lỗi đều do server và cứ gửi lại vô hạn.

## 12. Viết một trang “Service limits & failure behavior” cho API

Một tài liệu tích hợp có thể tập hợp các thông tin sau tại một nơi dễ tìm:

### 12.1. Mẫu hợp đồng minh họa

| Mục cần công bố | Ví dụ nội dung |
| --- | --- |
| **Phạm vi dịch vụ** | Order API production, region/vùng hoạt động được hỗ trợ |
| **Định danh quota** | Mỗi cặp tenant + client_id đã xác thực |
| **Rate / burst** | 120 GET/phút, burst tối đa theo cơ chế được ghi rõ |
| **Concurrency** | Tối đa 3 export jobs/tenant |
| **Max request size** | 2 MiB JSON sau xử lý encoding theo quy tắc công bố |
| **Pagination** | limit mặc định 25, tối đa 100; cursor opaque, có thời hạn |
| **Timeout** | Endpoint đồng bộ có deadline và quy tắc timeout cụ thể |
| **Error handling** | 429: giảm tốc; 503: tạm không khả dụng; 413: sửa payload |
| **Retry guidance** | GET có thể retry có giới hạn; POST cần idempotency/tra cứu trạng thái |
| **Retry-After** | Có thể trả delta-seconds hoặc HTTP-date; không bảo đảm request tiếp theo thành công |
| **Async workflow** | POST tạo operation, GET theo dõi, trạng thái processing/succeeded/failed |
| **Data consistency** | Read-after-write cho endpoint nào; index/reporting có thể trễ bao lâu |
| **Retention** | Tuổi operation, export file, cursor và idempotency record |
| **Service objectives** | SLI/SLO và nguồn đo; SLA nếu có văn bản thỏa thuận |
| **Incidents & changes** | Status page, thông báo bảo trì, lịch đổi quota, cách hỗ trợ |

Chỉ đưa vào các giá trị **đã được triển khai, đo lường hoặc cam kết chính thức**. Không chép các con số minh họa trên thành cấu hình thật nếu chưa kiểm tra khả năng hệ thống.

### 12.2. Ví dụ tài liệu lỗi để client có thể viết code

API nên cho client một bảng quyết định cụ thể, không chỉ danh sách mã HTTP:

| Tín hiệu | Ý nghĩa hợp đồng | Client action | Có cần tra cứu kết quả trước khi retry? |
| --- | --- | --- | --- |
| **429 + Retry-After** | Vượt giới hạn tốc độ ở phạm vi đã xác định | Tạm ngừng gửi theo phạm vi quota, rồi giảm nhịp | Có, nếu request ghi có khả năng đã được xử lý một phần theo contract |
| **503** | Dịch vụ tạm không sẵn sàng | Backoff/jitter; có thể dừng và đưa việc vào hàng chờ | Với POST có side effect: có |
| **413** | Payload lớn quá giới hạn | Chia lô/đổi giao thức upload | Không ích khi retry payload cũ |
| **504** | Gateway timeout upstream | Đánh dấu chưa rõ kết quả; tra cứu trạng thái | **Có** với thao tác ghi nhạy cảm |
| **202 + Location** | Operation được tiếp nhận | Theo dõi operation, không tạo job trùng | Không nên tạo operation mới để “kiểm tra” |
| **409/412** | Xung đột/ngữ nghĩa precondition | Đọc trạng thái mới, quyết định lại | Thường có, đặc biệt với xung đột ghi |
| **5xx không body** | Lỗi tạm thời không cung cấp chi tiết | Dựa vào status, retry budget và idempotency | Có nếu trạng thái nghiệp vụ có thể chưa xác định |

Với mọi body lỗi, nên dùng một schema có cấu trúc ổn định (ví dụ Problem Details khi phù hợp), có **error code**, mô tả an toàn và **request_id** không chứa secret. **Gateway có thể trả HTML hoặc body rỗng**, nên client phải có fallback xử lý HTTP status mà không phụ thuộc hoàn toàn vào việc parse JSON.

## 13. Kiểm thử hợp đồng dưới giới hạn và sự cố

Một tài liệu giới hạn chỉ đáng tin khi hệ thống có thể đáp ứng đúng hành vi công bố. Kiểm thử cần mô phỏng không chỉ lỗi của ứng dụng mà cả **quá tải, mất kết nối, failover, queue đầy và nhiều client đồng thời**.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| 120 request/phút trong phạm vi đã công bố | Hành vi cho phép/từ chối theo thuật toán và burst đã mô tả |
| Vượt tốc độ bởi nhiều worker cùng credential | Giới hạn được tính chung đúng phạm vi, không mỗi worker có quota riêng |
| Hai tenant cùng thời điểm tăng tải | Không lẫn quota, không rò dữ liệu; có khả năng cô lập phù hợp |
| 429 có Retry-After | Header đúng một trong các định dạng hợp lệ, client có thể parse và chờ |
| 429 không có Retry-After | Client dùng backoff có giới hạn, không retry vô hạn |
| Retry-After xa hơn deadline | Client dừng retry hoặc hoãn công việc có kiểm soát |
| Gửi body vượt kích thước | Bị từ chối theo contract; không xử lý một phần ngoài ý muốn |
| Header/URI vượt ngưỡng | Trả lỗi tương ứng; không crash hoặc tiêu tốn tài nguyên bất thường |
| limit vượt tối đa | Server trả 400 hoặc clamp theo hành vi đã công bố |
| Truy vấn nặng quá phạm vi đồng bộ | Trả lỗi giới hạn hoặc chuyển async theo contract; không giữ request vô hạn |
| Client timeout sau server commit | Có thể tra cứu hoặc retry cùng idempotency key; không tạo giao dịch trùng |
| Gateway trả 504 sau khi upstream xử lý | Không mặc định coi kết quả chưa thực hiện |
| 202 được trả rồi worker crash | Operation bền vững, có cơ chế phục hồi và trạng thái quan sát được |
| Queue đầy khi hệ thống quá tải | Không nhận việc rồi bỏ mất; phản hồi đúng chính sách |
| Client/gateway/downstream đều tự retry | Tổng tải không khuếch đại ngoài ngân sách đã thiết kế |
| Một dependency không sẵn sàng | API degrade hoặc fail closed theo từng chức năng đúng hợp đồng |
| Search index trễ sau ghi | API phản ánh tính nhất quán đã công bố |
| Cursor, operation hoặc export hết hạn | Response và hướng phục hồi đúng hợp đồng |
| Sự cố kéo dài qua kỳ quota | Không reset/nhân bản tác vụ trái ý định, có checkpoint phục hồi |
| SLO được công bố | Có thể tính lại bằng dữ liệu quan sát với định nghĩa tử/mẫu số đúng |
| Log khi 429/503 hoặc timeout | Không lộ token/body nhạy cảm; request ID hỗ trợ điều tra |

### 13.1. Test tải phải phản ánh nhiều loại công việc

Chỉ đo GET nhẹ trên một tài khoản thử nghiệm có thể bỏ sót việc POST ghi, filter phức tạp hoặc export gây nghẽn tài nguyên. Kịch bản nên bao gồm tỷ lệ đọc/ghi, kích thước payload, số tenant, phân phối burst, cold cache, chậm từ downstream và đồng thời nhiều client trên cùng quota.

Theo dõi **p50/p95/p99 latency**, error/throttling rate, CPU/I/O, số kết nối, độ sâu hàng đợi, độ trễ job và tỷ lệ timeout. Số liệu benchmark không nên được trình bày như cam kết cho production nếu workload và điều kiện đo khác nhau.

### 13.2. Tiêm lỗi vào các ranh giới

Với một POST tạo đơn, thử ngắt kết nối ở những thời điểm:

~~~text
T0: Client gửi request
T1: Gateway nhận và chuyển request
T2: API kiểm tra quyền và quota
T3: DB commit hoặc ghi operation
T4: API tạo HTTP response
T5: Client nhận response
~~~

Khi lỗi ở **T3–T5**, phía gọi có thể không có câu trả lời nhưng tài nguyên đã được tạo. Hợp đồng idempotency hoặc tra cứu trạng thái phải cho phép phục hồi mà không tạo trùng. Khi lỗi trước **T3**, server vẫn cần tránh tạo side effect ngoài hợp đồng; nếu có nhiều service hoặc job, mỗi ranh giới phải được kiểm tra riêng.

### 13.3. Đo mức an toàn của chính sách retry

Không chỉ đếm số attempt thành công. Kiểm tra:

- Retry có làm tăng tỷ lệ lỗi hoặc làm queue tắc nghẽn hơn không?
- Có giữ đúng **total deadline** và tối đa số attempt không?
- Retry có vô tình tạo đơn, thanh toán hay email trùng không?
- Sau 429, các worker có giảm tốc thực sự trên cùng **quota scope** không?
- Khi 503 kéo dài, client có ngừng tải thứ yếu và giữ được checkpoint không?
- Khi circuit breaker mở, ứng dụng có thông báo trạng thái đúng thay vì lặng lẽ báo thành công không?

Một client hoạt động tốt trong điều kiện bình thường nhưng mất kiểm soát khi có sự cố sẽ gây rủi ro đáng kể cho cả hai phía.

## 14. Tình huống vận dụng: đồng bộ đơn hàng trước và trong giờ cao điểm

Một nền tảng thương mại điện tử cung cấp API cho hệ thống kế toán của đối tác. Giả sử hợp đồng minh họa gồm:

- **120 GET/phút cho mỗi client_id + tenant**, có chính sách burst được công bố.
- **limit tối đa 100 đơn/trang**, cursor có thời hạn.
- **3 export job đang chạy/tenant**, các job có operation ID.
- **429** có thể kèm Retry-After; khi quá tải tạm thời API có thể trả **503**.
- **POST tạo export** hỗ trợ Idempotency-Key có thời hạn công bố.
- Kết quả export được giữ **7 ngày** sau khi hoàn tất.
- Danh sách đơn có thể đọc từ search index chậm hơn nguồn ghi theo chính sách eventual consistency.

Ứng dụng kế toán dùng **10 worker**, mỗi worker tự gửi 50 GET/phút, không có local rate limiter chung. Khi nhận 429, worker nào cũng retry sau đúng một giây. Đồng thời, một tác vụ export 12 tháng dữ liệu timeout, khiến scheduler tạo thêm 5 job mới với **Idempotency-Key khác nhau**. Hệ thống kế toán thấy thiếu đơn vừa tạo trong danh sách và cho rằng đơn đã bị mất.

**Câu hỏi:**

1. Tổng lưu lượng 10 worker đang cố tạo ra là bao nhiêu? Tại sao cần điều tiết theo **phạm vi quota chung**?
2. Vì sao retry đồng loạt sau một giây có thể làm tình hình xấu hơn? Nên sử dụng Retry-After, jitter, deadline và retry budget như thế nào?
3. Ở yêu cầu export timeout, kết quả thực tế có thể là những trạng thái nào? Vì sao không nên tạo job mới bằng key mới?
4. Nếu server trả 202 kèm operation ID, client nên theo dõi những trạng thái nào trước khi tải file?
5. Việc danh sách chưa hiện đơn mới có chứng minh database đã làm mất đơn không? Client có thể đọc nguồn nào để xác minh?
6. Nếu API giảm limit trang từ 100 xuống 50, cần thay đổi hợp đồng và cách client phân trang ra sao?
7. Nếu hệ thống cần SLO 99,9%, những chi tiết nào bắt buộc phải xác định trước khi có thể đo tỷ lệ đó?

**Hướng giải tham khảo:** 10 worker × 50 request/phút = **500 GET/phút**, vượt mức ví dụ **120 GET/phút** cho cùng client và tenant. Client cần scheduler/quota chung, giảm concurrency và áp dụng backoff có jitter; Retry-After không đảm bảo request sau sẽ thành công. Export timeout là trạng thái **chưa biết kết quả**, có thể job đã được nhận hoặc đã hoàn thành; nên giữ cùng idempotency key hoặc tra operation ID. 202 không phải đã xuất xong. Danh sách có thể trễ do index, vì vậy cần kiểm tra trạng thái operation hoặc đọc tài nguyên từ nguồn có bảo đảm phù hợp. Việc đổi max page size phải công bố và client dựa vào next_cursor, không suy số trang từ limit cũ. SLO chỉ đo được khi xác định phạm vi endpoint, tập request đủ điều kiện, cách phân loại lỗi và cửa sổ đo.

## 15. Tổng kết: bên cung cấp phải nói rõ, bên gọi phải xử lý đúng

Một hợp đồng API đủ tin cậy cần vượt ra ngoài endpoint và JSON schema:

1. **Công bố giới hạn theo phạm vi xác định**: rate, quota, concurrency, payload, truy vấn, phân trang, deadline và vòng đời dữ liệu.
2. **Dùng HTTP status và metadata rõ ràng**: 429, 503, 413, 504, Retry-After, mã lỗi có cấu trúc và cách phục hồi tương ứng.
3. **Không đồng nhất timeout với rollback**: với thao tác ghi, cung cấp idempotency và cách tra cứu kết quả khi response bị mất.
4. **Giới hạn retry và tải đồng thời**: backoff, jitter, retry budget, deadline, queue hữu hạn và backpressure.
5. **Công bố suy giảm và tính nhất quán**: phần dữ liệu có thể thiếu, độ mới, trạng thái pending và thời hạn tra cứu.
6. **Phân biệt mục tiêu và thỏa thuận dịch vụ**: SLI, SLO, SLA, điều kiện đo, thông báo sự cố và thay đổi lớn.
7. **Kiểm thử đúng các hành vi đã công bố**, đặc biệt dưới tải, failover, request trùng, deadline và lỗi dependency.

**Nguyên tắc cốt lõi:** Một API đáng tin không hứa rằng không bao giờ lỗi; nó **công bố giới hạn có thể thực hiện**, cung cấp tín hiệu rõ khi điều kiện thay đổi và cho bên gọi cách **giảm tải, retry an toàn, tra cứu trạng thái hoặc dừng có kiểm soát** mà không làm mất tính toàn vẹn của hệ thống tích hợp.
