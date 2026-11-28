# API rate limit

API có thể bị lạm dụng ngay cả khi từng request đều hợp lệ về cú pháp và vượt qua xác thực. Một client có thể gửi quá nhiều yêu cầu đăng nhập, tìm kiếm, xuất báo cáo hoặc tạo giao dịch; một tích hợp bị lỗi có thể retry liên tục; một người dùng có thể làm cạn tài nguyên bằng các truy vấn tốn chi phí. **API rate limit** giới hạn tốc độ hoặc số lượng request trong một khoảng thời gian để bảo vệ tính sẵn sàng, kiểm soát mức sử dụng và giảm tác động của hành vi lạm dụng.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, rate limit là một kiểm soát quan trọng của API attack surface. Việc thiết kế cần gắn giới hạn với danh tính, tenant, chức năng, chi phí xử lý và mức độ quan trọng của tài nguyên. Một chính sách tốt vừa hạn chế được lưu lượng bất thường, vừa cho phép client hợp lệ hoạt động ổn định, có cách phản hồi rõ ràng và có dữ liệu để điều chỉnh khi mô hình sử dụng thay đổi.

Rate limit không phải cơ chế xác thực hoặc phân quyền. Nó không chứng minh caller có quyền truy cập dữ liệu và cũng không ngăn mọi hình thức DoS. Cần kết hợp với authentication, authorization, quota, giới hạn concurrency, timeout, kiểm soát kích thước request, bảo vệ hạ tầng và giám sát.

## 1. Rate limit là gì?

Rate limit là chính sách giới hạn số request hoặc lượng công việc mà một client hay nhóm client có thể thực hiện trong một khoảng thời gian. Ví dụ, API có thể cho phép tối đa 60 request đọc mỗi phút trên mỗi người dùng, 10 lần gửi mã xác minh trong một giờ trên mỗi tài khoản, hoặc 5 tác vụ xuất báo cáo đang chạy đồng thời trên mỗi tenant.

Một chính sách rate limit cần xác định:

- **Đối tượng bị giới hạn:** người dùng, API key, tenant, ứng dụng, workload, IP, endpoint hoặc toàn hệ thống.
- **Đơn vị đo:** request, operation, byte, record, token, tác vụ, chi phí tính toán hoặc số kết nối đồng thời.
- **Khoảng thời gian:** giây, phút, giờ, ngày hoặc một cửa sổ trượt.
- **Ngưỡng:** số lượng hoặc mức sử dụng tối đa.
- **Burst:** lượng request tăng đột biến ngắn hạn được chấp nhận.
- **Hành động khi vượt ngưỡng:** từ chối, trì hoãn, xếp hàng, yêu cầu xác minh hoặc áp dụng giới hạn chặt hơn.
- **Phản hồi:** status code, header và thời gian client có thể thử lại.
- **Phạm vi chia sẻ:** giới hạn áp dụng trên một instance, một region hay toàn bộ dịch vụ.
- **Ngoại lệ:** client hoặc quy trình đặc biệt được phê duyệt, có owner và thời hạn.

Ví dụ, giới hạn 100 request mỗi phút không có ý nghĩa đầy đủ nếu không biết giới hạn đó áp dụng theo IP, người dùng hay tenant; được tính riêng cho từng API node hay toàn hệ thống; và có cho phép burst hay không.

## 2. Phân biệt rate limit, quota và concurrency limit

Ba khái niệm này thường được dùng cùng nhau nhưng giải quyết các vấn đề khác nhau.

| Kiểm soát | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| Rate limit | Tốc độ request hoặc operation trong khoảng thời gian | 60 request mỗi phút trên mỗi user |
| Quota | Tổng mức sử dụng trong chu kỳ dài hơn hoặc theo gói dịch vụ | 100.000 API call mỗi tháng trên mỗi tenant |
| Concurrency limit | Số công việc hoặc request đang xử lý cùng lúc | Tối đa 3 tác vụ export đang chạy trên mỗi tenant |
| Payload/resource limit | Kích thước hoặc độ phức tạp của một request | Tối đa 2 MB body hoặc 100 phần tử trong một batch |
| Connection limit | Số kết nối đang mở | Tối đa 20 kết nối đồng thời từ một client đã xác thực |

Rate limit ngăn một client gửi request quá nhanh. Quota kiểm soát tổng mức sử dụng để quản lý chi phí hoặc phân bổ dịch vụ. Concurrency limit bảo vệ worker, database connection pool và các tài nguyên có thời gian xử lý dài. Giới hạn payload giúp tránh một request đơn lẻ tiêu tốn tài nguyên quá mức.

Một API xuất báo cáo có thể cần cả bốn: giới hạn 5 lần yêu cầu mỗi giờ, tối đa 20 báo cáo mỗi tháng, tối đa 2 báo cáo đang chạy đồng thời và tối đa 10.000 dòng trong mỗi báo cáo. Chỉ giới hạn số request mỗi phút sẽ không bảo vệ đủ cho tác vụ này.

## 3. Vì sao API cần rate limit?

Rate limit giúp giảm nhiều loại rủi ro:

- **Brute force và credential stuffing:** giới hạn số lần thử đăng nhập hoặc xác minh mã.
- **Enumeration:** giảm tốc độ dò tài khoản, mã đơn hàng, mã tài nguyên hoặc trạng thái.
- **Scraping:** hạn chế thu thập dữ liệu hàng loạt vượt mục đích sử dụng.
- **Abuse nghiệp vụ:** hạn chế tạo đơn, gửi lời mời, hoàn tiền, gửi email hoặc yêu cầu OTP quá mức.
- **Resource exhaustion:** bảo vệ CPU, bộ nhớ, database, worker và dịch vụ phụ thuộc trước lưu lượng quá lớn.
- **Chi phí tăng bất thường:** kiểm soát các API gọi mô hình, tìm kiếm, phân tích, export hoặc dịch vụ tính phí theo request.
- **Retry storm:** hạn chế vòng lặp retry từ client hoặc dịch vụ tích hợp đang gặp lỗi.
- **Noisy neighbor:** ngăn một tenant sử dụng quá nhiều năng lực dùng chung và ảnh hưởng tenant khác.

Rate limit cũng có thể cung cấp tín hiệu phát hiện. Việc một tài khoản, token hoặc tenant liên tục chạm ngưỡng có thể cho thấy lỗi tích hợp, hành vi tự động hóa bất thường hoặc một chiến dịch lạm dụng cần điều tra.

## 4. Xác định đơn vị và khóa giới hạn

Chọn khóa (key) là quyết định quan trọng. Khóa quá rộng có thể chặn nhầm nhiều người dùng; khóa quá hẹp có thể cho phép một client chia lưu lượng qua nhiều định danh và làm giảm hiệu quả kiểm soát.

### 4.1. Các loại khóa thường dùng

| Khóa | Khi phù hợp | Hạn chế |
|---|---|---|
| IP address | Request chưa xác thực hoặc bảo vệ lớp biên | Nhiều người dùng có thể dùng chung NAT; IP có thể thay đổi |
| User/account ID | Hành động gắn với một tài khoản đã xác thực | Cần thêm kiểm soát theo IP hoặc thiết bị cho một số luồng rủi ro |
| API key/client ID | Tích hợp máy-máy hoặc ứng dụng đối tác | Khóa bị lộ hoặc dùng chung có thể làm sai đơn vị giới hạn |
| Tenant/organization ID | SaaS đa tenant và phân bổ năng lực theo tổ chức | Một tenant có nhiều người dùng; cần giới hạn theo user và toàn tenant |
| Workload/service identity | Giao tiếp giữa dịch vụ | Danh tính dùng chung cho nhiều workload làm giảm độ chính xác |
| Endpoint/operation | Bảo vệ chức năng có chi phí hoặc rủi ro khác nhau | Cần tránh tạo quá nhiều bộ đếm khó quản lý |
| Global service key | Bảo vệ năng lực toàn hệ thống | Không đủ để bảo đảm công bằng giữa client |

Không nên chỉ dựa vào IP cho mọi endpoint. Nếu một văn phòng, trường học hoặc mạng di động có hàng nghìn người dùng chung một IP công khai, giới hạn thấp theo IP có thể chặn nhầm người dùng hợp lệ. Ngược lại, chỉ giới hạn theo user ID sẽ không bảo vệ được endpoint đăng nhập trước khi xác thực.

### 4.2. Kết hợp nhiều chiều

Một thiết kế thực tế thường kết hợp nhiều bộ đếm:

- IP hoặc mạng nguồn cho request chưa xác thực.
- Tài khoản cho đăng nhập, reset mật khẩu và hành động nhạy cảm.
- API key hoặc client ID cho tích hợp.
- User ID và tenant ID cho API nghiệp vụ.
- Operation-specific key cho tìm kiếm, export, upload hoặc tác vụ tốn tài nguyên.
- Global limit để bảo vệ tổng năng lực của dịch vụ.

Ví dụ, một request tạo báo cáo có thể cần vượt qua giới hạn toàn hệ thống, giới hạn tenant và giới hạn người dùng. Nếu bất kỳ bộ đếm bắt buộc nào đã vượt ngưỡng, server áp dụng chính sách từ chối hoặc trì hoãn tương ứng.

### 4.3. Tin cậy thông tin nguồn

Không tin một header do client tự đặt như X-Forwarded-For nếu request có thể đi thẳng tới ứng dụng hoặc proxy chưa được cấu hình tin cậy. Chỉ sử dụng địa chỉ client được trích xuất từ proxy/load balancer đã được chỉ định; chặn hoặc hạn chế đường truy cập trực tiếp để tránh giả mạo nguồn.

Với API key và token, chỉ tạo khóa giới hạn sau khi xác thực thành công và xác minh trạng thái credential. Không cho phép caller tự khai báo user ID hoặc tenant ID để chọn bộ đếm. Server phải lấy định danh từ danh tính đã xác thực và kiểm tra quyền của nó.

## 5. Chọn thuật toán rate limit

Các thuật toán phổ biến có cách xử lý burst, bộ nhớ và độ chính xác khác nhau. Không có một thuật toán tốt nhất cho mọi API.

### 5.1. Fixed window counter

Fixed window chia thời gian thành các cửa sổ cố định, ví dụ từng phút. Bộ đếm được tăng mỗi khi request đến và reset khi cửa sổ mới bắt đầu. Khi số lượng vượt ngưỡng, request bị từ chối cho tới cửa sổ tiếp theo.

Ví dụ, giới hạn 60 request mỗi phút:

~~~~text
09:00:00 - 09:00:59  tối đa 60 request
09:01:00 - 09:01:59  bộ đếm bắt đầu lại
~~~~

Ưu điểm là đơn giản, ít trạng thái và dễ triển khai. Nhược điểm là có thể xuất hiện burst ở ranh giới hai cửa sổ: client gửi 60 request ngay trước khi phút kết thúc và thêm 60 request ngay sau khi phút mới bắt đầu. Trong một khoảng thời gian rất ngắn, dịch vụ có thể nhận gần gấp đôi ngưỡng danh nghĩa.

Fixed window phù hợp với quota đơn giản hoặc endpoint có rủi ro thấp khi burst ở ranh giới được chấp nhận.

### 5.2. Sliding log

Sliding log lưu thời điểm của từng request trong cửa sổ gần nhất. Khi request mới đến, hệ thống loại các timestamp đã ra khỏi cửa sổ, đếm số request còn lại và chỉ chấp nhận nếu chưa vượt ngưỡng.

Ưu điểm là giới hạn chính xác trong cửa sổ trượt. Nhược điểm là cần lưu nhiều timestamp, dùng bộ nhớ và thao tác đồng bộ nhiều hơn khi lưu lượng lớn.

Sliding log phù hợp với các luồng nhạy cảm có ngưỡng thấp, chẳng hạn số lần gửi mã xác minh hoặc số lần thử một hành động có rủi ro, nếu quy mô triển khai cho phép.

### 5.3. Sliding window counter

Sliding window counter kết hợp bộ đếm của cửa sổ hiện tại và cửa sổ trước, dùng tỷ lệ thời gian đã trôi qua để ước lượng lượng request trong cửa sổ trượt. Phương pháp này giảm nhu cầu lưu từng timestamp nhưng vẫn làm mượt ranh giới so với fixed window.

Ưu điểm là cân bằng giữa độ chính xác và chi phí lưu trạng thái. Nhược điểm là kết quả là ước lượng và phụ thuộc cách tính trọng số. Cần hiểu giới hạn sai số trước khi dùng cho luồng có hậu quả cao.

### 5.4. Token bucket

Token bucket có một số token tối đa (capacity). Token được bổ sung theo tốc độ xác định (refill rate). Mỗi request tiêu thụ một hoặc nhiều token; request được chấp nhận nếu đủ token.

~~~~text
Capacity: 20 token
Refill: 1 token mỗi giây
Cost: 1 token cho request thông thường
~~~~

Thuật toán cho phép burst tối đa bằng capacity khi bucket đã đầy, đồng thời giới hạn tốc độ trung bình theo refill rate. Request tốn nhiều tài nguyên có thể tiêu thụ nhiều token hơn request đơn giản.

Token bucket phù hợp với API cần cho phép burst hợp lý, ví dụ client gửi một nhóm request sau khi kết nối lại, nhưng vẫn cần giới hạn tốc độ trung bình.

### 5.5. Leaky bucket

Leaky bucket xử lý request hoặc công việc theo tốc độ thoát tương đối ổn định. Request đến nhanh có thể được xếp hàng; khi hàng đợi đầy, request mới bị từ chối.

Thuật toán giúp làm phẳng burst và bảo vệ dịch vụ phụ thuộc. Tuy nhiên, hàng đợi làm tăng độ trễ và cần giới hạn kích thước, thời gian chờ và chính sách hủy. Với API đồng bộ, việc chờ quá lâu có thể làm cạn connection; có thể phù hợp hơn khi chuyển công việc sang xử lý bất đồng bộ.

### So sánh thuật toán

| Thuật toán | Burst | Độ chính xác theo cửa sổ | Chi phí trạng thái | Trường hợp thường dùng |
|---|---|---|---|---|
| Fixed window | Có thể lớn ở ranh giới | Thấp hơn tại ranh giới | Thấp | Quota đơn giản, giới hạn cơ bản |
| Sliding log | Bị giới hạn sát ngưỡng | Cao | Cao | Luồng nhạy cảm, lưu lượng vừa phải |
| Sliding window counter | Mượt hơn fixed window | Ước lượng | Trung bình | API cần cân bằng chi phí và độ chính xác |
| Token bucket | Cho phép burst có giới hạn | Kiểm soát tốc độ trung bình | Thấp đến trung bình | API tương tác cần burst ngắn |
| Leaky bucket | Làm phẳng hoặc xếp hàng burst | Theo tốc độ xử lý | Trung bình | Tác vụ nền và dịch vụ cần tải ổn định |

## 6. Đặt ngưỡng theo hành vi và chi phí

Không nên chọn ngưỡng chỉ bằng cách lấy một con số phổ biến rồi áp dụng cho toàn bộ API. Ngưỡng cần dựa trên dữ liệu sử dụng hợp lệ, năng lực hệ thống, chi phí xử lý và mức tác động nếu bị lạm dụng.

### Các yếu tố cần xem xét

- Lưu lượng bình thường theo giờ, ngày, mùa vụ và tenant.
- Burst hợp lệ khi client đồng bộ hoặc tải lại dữ liệu.
- Độ trễ và tài nguyên trung bình của từng endpoint.
- Mức tiêu thụ CPU, bộ nhớ, database, worker và dịch vụ bên ngoài.
- Số lượng người dùng và ứng dụng dùng chung một danh tính.
- Tác động nghiệp vụ của việc từ chối một request.
- Khả năng retry của client và nguy cơ retry storm.
- Mục tiêu SLO, capacity headroom và yêu cầu công bằng giữa tenant.

Endpoint GET đơn giản có thể có ngưỡng cao hơn API tạo báo cáo, tìm kiếm toàn văn hoặc gửi OTP. Một API gọi dịch vụ tính phí hoặc mô hình AI nên tính giới hạn theo chi phí hoặc token xử lý, không chỉ theo số request.

### Phân loại endpoint theo rủi ro

| Nhóm endpoint | Rủi ro chính | Kiểu giới hạn nên cân nhắc |
|---|---|---|
| Login và token | Brute force, credential stuffing | Theo tài khoản, IP/mạng nguồn và tín hiệu rủi ro |
| Password reset và OTP | Spam, dò mã, chiếm dụng kênh gửi | Theo tài khoản, đích nhận, IP và khoảng thời gian |
| Read/list/search | Scraping, enumeration, tải database | Theo user/tenant, page size, query complexity và tốc độ |
| Create/update/delete | Lạm dụng nghiệp vụ, request lặp | Theo danh tính, tenant, operation và idempotency |
| Export/report | CPU, database và lưu trữ | Quota, concurrency, kích thước và hàng đợi |
| Upload/media | Băng thông, dung lượng và xử lý file | Byte, số file, kích thước, concurrency và tốc độ |
| Webhook | Retry storm hoặc nguồn gửi lỗi | Theo partner identity, queue capacity và retry policy |
| AI/search/analytics | Chi phí tính toán hoặc phí nhà cung cấp | Theo token, đơn vị công việc, ngân sách và tenant |
| Admin/control plane | Thao tác đặc quyền và tác động lớn | Ngưỡng thấp, MFA/step-up, audit và phê duyệt phù hợp |

### Dùng chi phí có trọng số

Một request không phải lúc nào cũng tiêu tốn như nhau. Có thể gán cost unit cho từng operation:

~~~~text
GET resource đơn giản:       1 unit
Tìm kiếm nhiều điều kiện:    5 units
Xuất báo cáo lớn:           20 units
Gọi dịch vụ tính phí:       theo token hoặc chi phí thực tế
~~~~

Khi đó, giới hạn tổng cost unit trong một cửa sổ giúp phản ánh tải tốt hơn đếm request thuần túy. Các giá trị cần được hiệu chỉnh từ telemetry và capacity test, không dùng như con số mặc định.

## 7. Phản hồi khi vượt giới hạn

Với HTTP API, response phổ biến khi vượt rate limit là **429 Too Many Requests**. Response có thể cung cấp thông tin để client hiểu khi nào nên thử lại.

Các header có thể gặp:

- **Retry-After:** thời gian hoặc thời điểm mà client nên chờ trước khi thử lại.
- **RateLimit-Limit:** giới hạn áp dụng cho cửa sổ hoặc chính sách.
- **RateLimit-Remaining:** số lượng hoặc đơn vị còn lại.
- **RateLimit-Reset:** thời điểm hoặc thời lượng tới lúc giới hạn được làm mới.

Tên và định dạng header phụ thuộc chuẩn hoặc hợp đồng API mà dịch vụ áp dụng. Cần dùng nhất quán và ghi rõ trong tài liệu. Không nên tiết lộ thông tin nội bộ như khóa bộ đếm, cấu trúc cache hoặc chính sách của tenant khác.

Ví dụ response:

~~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30

{
  "error": "rate_limit_exceeded",
  "message": "Vượt giới hạn yêu cầu. Vui lòng thử lại sau.",
  "retryAfterSeconds": 30
}
~~~~

Response trên chỉ là ví dụ hợp đồng. Dịch vụ nên tránh trả quá nhiều chi tiết có thể giúp caller suy luận bộ đếm nội bộ.

### Hành vi client khi nhận 429

- Tôn trọng Retry-After nếu có.
- Dùng exponential backoff và jitter khi retry theo chính sách.
- Không retry liên tục hoặc đồng loạt ngay khi hết thời gian chờ.
- Không tự động retry request không idempotent nếu không có cơ chế chống lặp.
- Hiển thị thông báo phù hợp cho người dùng khi cần.
- Theo dõi 429 để phân biệt giới hạn dự kiến với cấu hình quá chặt hoặc lỗi tích hợp.

Không nên dùng 503 cho mọi trường hợp vượt rate limit. 429 mô tả rõ request bị từ chối do caller gửi quá nhiều; 503 phù hợp hơn với tình trạng dịch vụ tạm thời không thể xử lý do quá tải hoặc bảo trì. Hợp đồng API cần giữ ngữ nghĩa status code nhất quán.

## 8. Triển khai rate limit ở nhiều lớp

Rate limit có thể được áp dụng ở CDN, WAF, API gateway, ứng dụng hoặc dịch vụ phụ trợ. Mỗi lớp có góc nhìn và khả năng khác nhau.

| Lớp | Vai trò | Giới hạn |
|---|---|---|
| CDN/WAF | Chặn burst hoặc mẫu request bất thường ở biên | Có thể chủ yếu dựa vào IP, path và tín hiệu request |
| API gateway | Áp dụng policy theo route, API key, client hoặc tenant | Cần đồng bộ cấu hình và trạng thái giữa gateway node |
| Application | Hiểu user, tenant, role và chi phí nghiệp vụ | Có thể tốn tài nguyên nếu request đã đi sâu vào ứng dụng |
| Service/worker | Bảo vệ database, queue và dịch vụ phụ thuộc | Cần phối hợp với queue, concurrency và timeout |
| Global control | Bảo vệ tổng năng lực toàn hệ thống hoặc nhà cung cấp | Cần trạng thái dùng chung và xử lý lỗi phân tán |

Một thiết kế nhiều lớp có thể dùng WAF để hạn chế lưu lượng bất thường theo IP, gateway để giới hạn API key và route, ứng dụng để giới hạn theo user/tenant và worker để giới hạn concurrency. Các lớp cần phối hợp để tránh mỗi lớp áp dụng một ngưỡng độc lập khiến tổng mức cho phép cao hơn dự kiến.

### Rate limit phân tán

Khi API chạy trên nhiều instance hoặc nhiều region, bộ đếm cục bộ có thể cho phép mỗi instance cấp toàn bộ ngưỡng. Nếu giới hạn là 100 request mỗi phút nhưng có 5 instance độc lập, client có thể được chấp nhận gần 500 request nếu không có cơ chế chia sẻ.

Các lựa chọn triển khai:

- Dùng kho trạng thái dùng chung với thao tác tăng và kiểm tra nguyên tử.
- Dùng API gateway hoặc dịch vụ rate limit tập trung.
- Chia ngân sách rõ ràng cho từng instance nếu chấp nhận sai số và có cơ chế điều chỉnh.
- Dùng giới hạn local để bảo vệ khẩn cấp, kết hợp giới hạn global để kiểm soát tổng thể.

Trạng thái bộ đếm cần có TTL phù hợp để tự hết hạn. Cập nhật phải an toàn khi nhiều request đồng thời. Nếu dùng cache phân tán, cần hiểu độ trễ đồng bộ, race condition và hành vi khi node mất kết nối.

### Hành vi khi hệ thống rate limit gặp lỗi

Khi kho trạng thái hoặc dịch vụ rate limit không khả dụng, cần xác định chính sách:

- **Fail-open:** cho request đi qua để ưu tiên tính sẵn sàng; có thể làm mất kiểm soát lưu lượng.
- **Fail-closed:** từ chối hoặc giới hạn nghiêm ngặt khi không thể xác minh ngân sách; có thể làm gián đoạn client hợp lệ.
- **Degraded mode:** áp dụng giới hạn local bảo thủ hoặc chế độ dự phòng có phạm vi rõ.

Không có lựa chọn chung cho mọi endpoint. Luồng đăng nhập, thanh toán, admin và endpoint đọc công khai có mức tác động khác nhau. Quyết định phải dựa trên threat model, yêu cầu sẵn sàng, khả năng chịu lỗi và quy trình vận hành. Cần cảnh báo khi rate limit store mất kết nối hoặc chuyển sang chế độ dự phòng.

## 9. Công bằng giữa người dùng và tenant

Trong hệ thống đa tenant, một tenant có lưu lượng lớn không nên chiếm toàn bộ năng lực dùng chung. Rate limit nên kết hợp giới hạn theo tenant và theo từng user hoặc client trong tenant.

Các nguyên tắc:

- Mỗi tenant có ngân sách cơ bản phù hợp với gói dịch vụ hoặc thỏa thuận.
- Một user không được tiêu thụ toàn bộ ngân sách của tenant nếu nghiệp vụ cần công bằng nội bộ.
- Endpoint quản trị hoặc tích hợp có thể có ngân sách riêng, có owner và lý do.
- Tác vụ nặng nên có queue và concurrency limit để tránh chiếm worker.
- Có cơ chế nâng giới hạn được phê duyệt và theo dõi thời hạn.
- Không để một tenant suy ra thông tin sử dụng hoặc giới hạn của tenant khác.

Nếu có gói dịch vụ khác nhau, công bố rõ quota và rate limit trong hợp đồng API. Không thay đổi ngưỡng đột ngột mà không thông báo nếu điều đó ảnh hưởng client hợp lệ.

## 10. Rate limit cho các luồng nhạy cảm

### Đăng nhập và xác minh danh tính

Giới hạn số lần thử cần tính đến cả tài khoản và nguồn truy cập. Nếu chỉ khóa theo IP, kẻ tấn công có thể phân tán nguồn; nếu chỉ khóa theo tài khoản, kẻ tấn công có thể cố ý làm nạn nhân bị khóa tài khoản (account lockout abuse).

Cần kết hợp giới hạn mềm, tăng thời gian chờ, phát hiện rủi ro, MFA hoặc step-up authentication và cảnh báo. Không tiết lộ qua response rằng một địa chỉ email có tồn tại hay không. Quy tắc phải cân bằng giữa chống brute force và tránh khóa nhầm người dùng hợp lệ.

### OTP, email và SMS

Giới hạn theo tài khoản, số điện thoại/email đích, IP và khoảng thời gian. Có cooldown giữa các lần gửi, giới hạn tổng trong ngày và theo dõi chi phí nhà cung cấp. Cần chống việc gửi lại mã cũ hoặc dùng nhiều luồng để vượt giới hạn tổng.

### Tìm kiếm và export

Giới hạn page size, số filter, độ phức tạp truy vấn, số export và concurrency. Với export lớn, trả job ID và xử lý bất đồng bộ; endpoint lấy kết quả cần xác thực và phân quyền theo người tạo hoặc tenant.

### Webhook và tích hợp

Phân biệt retry hợp lệ do lỗi mạng với lưu lượng bất thường. Dùng queue, backoff, idempotency và giới hạn theo partner identity. Khi đối tác gửi quá nhanh, phản hồi theo hợp đồng để họ retry đúng cách thay vì tạo vòng lặp retry liên tục.

### API tính phí hoặc tốn tài nguyên

Đo theo đơn vị thực tế như token, giây CPU, số record, dung lượng hoặc chi phí dịch vụ ngoài. Đặt ngân sách theo tenant và giới hạn đồng thời. Có cảnh báo khi chi phí hoặc mức sử dụng tăng đột biến.

## 11. Quan sát, cảnh báo và điều chỉnh

Rate limit chỉ hiệu quả khi nhóm vận hành biết chính sách đang hoạt động thế nào. Nên thu thập các tín hiệu:

- Số request được chấp nhận và bị từ chối theo endpoint, method, tenant và client.
- Tỷ lệ 429 và phân bố theo thời gian.
- Số lần chạm ngưỡng và số lần retry.
- Độ trễ của kho trạng thái và dịch vụ rate limit.
- Số request bị xếp hàng, thời gian chờ và số tác vụ đang chạy.
- Tỷ lệ lỗi của dịch vụ phụ thuộc.
- Mức sử dụng CPU, memory, database connection, worker và chi phí.
- Số ngoại lệ, chủ sở hữu và thời hạn của từng ngoại lệ.

Log nên có request ID, policy ID, loại khóa và quyết định allow/deny ở mức cần thiết. Tránh ghi toàn bộ token, API key, password hoặc dữ liệu cá nhân. Nếu cần phân tích theo danh tính, dùng ID nội bộ hoặc giá trị đã được bảo vệ.

### Chỉ số vận hành

| Chỉ số | Cách diễn giải |
|---|---|
| 429 rate | Tỷ lệ request bị từ chối do vượt giới hạn |
| Limit hit count | Số lần một policy đạt ngưỡng |
| False positive | Request hợp lệ bị chặn do ngưỡng hoặc khóa chưa phù hợp |
| Retry amplification | Lượng request phát sinh từ retry sau lỗi hoặc 429 |
| Queue saturation | Mức đầy hàng đợi của tác vụ nền |
| Limit store latency/error | Độ trễ và lỗi của nơi lưu trạng thái |
| Resource cost per request | Chi phí xử lý trung bình hoặc phân vị theo operation |
| Tenant fairness | Mức sử dụng và từ chối giữa các tenant |

Không tối ưu chỉ để giảm tỷ lệ 429. Tỷ lệ cao có thể cho thấy tấn công, nhưng cũng có thể do ngưỡng quá thấp hoặc client không tôn trọng Retry-After. Cần đối chiếu với hành vi người dùng, lỗi ứng dụng và tài nguyên hệ thống.

## 12. Rà soát và kiểm thử rate limit có kiểm soát

Kiểm thử phải được thực hiện trên endpoint, môi trường, danh tính và mức tải đã được phê duyệt. Không tạo lưu lượng lớn trên production hoặc dịch vụ của bên thứ ba nếu không có phạm vi và kế hoạch vận hành rõ ràng.

Các bước kiểm tra:

1. Đọc policy hiện tại và xác định khóa, ngưỡng, cửa sổ, burst và hành động khi vượt.
2. Xác định endpoint cần bảo vệ và đơn vị chi phí phù hợp.
3. Dùng môi trường staging hoặc test với tài khoản, tenant và dữ liệu giả lập.
4. Gửi request ở mức thấp có kiểm soát để xác minh bộ đếm tăng đúng.
5. Kiểm tra phản hồi khi vượt ngưỡng, bao gồm status code và Retry-After.
6. Xác minh các client hoặc tenant khác có bộ đếm độc lập đúng như thiết kế.
7. Kiểm tra request đồng thời, nhiều instance và trạng thái bộ đếm dùng chung.
8. Kiểm tra client retry có backoff và không tạo vòng lặp.
9. Kiểm tra hành vi khi kho rate limit tạm thời không khả dụng theo kịch bản được phê duyệt.
10. Ghi lại cấu hình, thời điểm, số lượng thử, kết quả và giới hạn của phép thử.

Không cần dùng tải cực lớn để xác minh một policy. Có thể dùng số request nhỏ trong staging để kiểm tra logic ngưỡng, sau đó dùng kiểm thử tải riêng được phê duyệt để đo năng lực và độ trễ.

### Tiêu chí hoàn tất

- Policy áp dụng đúng endpoint, method và danh tính.
- Khóa được tạo từ nguồn đáng tin cậy.
- Bộ đếm hoạt động nhất quán giữa các instance theo thiết kế.
- Request vượt ngưỡng nhận response đúng hợp đồng.
- Client có thể retry đúng cách.
- Các tenant và người dùng không ảnh hưởng lẫn nhau ngoài chính sách.
- Hệ thống có log, metric và cảnh báo đủ để vận hành.
- Ngoại lệ có owner, lý do và thời hạn.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
|---|---|---|
| Chỉ giới hạn theo IP | Chặn nhầm NAT hoặc không kiểm soát được user cụ thể | Kết hợp user, tenant, client và IP theo ngữ cảnh |
| Tin X-Forwarded-For từ client | Có thể giả mạo khóa IP | Chỉ tin proxy đã cấu hình và chặn đường truy cập trực tiếp |
| Bộ đếm local trên từng instance | Tổng ngưỡng tăng theo số instance | Dùng trạng thái chia sẻ hoặc phân bổ ngân sách rõ ràng |
| Fixed window không xét burst | Có thể nhận burst lớn tại ranh giới cửa sổ | Token bucket hoặc sliding window phù hợp |
| Cùng ngưỡng cho mọi endpoint | Endpoint nặng hoặc nhạy cảm không được bảo vệ đủ | Phân loại theo chi phí và tác động |
| Chỉ đếm request | Request nặng có thể tiêu tốn tài nguyên vượt dự kiến | Dùng weighted cost, payload và concurrency limit |
| Không có Retry-After hoặc tài liệu retry | Client retry liên tục và tạo retry storm | Trả hướng dẫn rõ, dùng backoff và jitter |
| Khóa tài khoản ngay sau vài lần sai | Kẻ tấn công có thể gây từ chối dịch vụ cho nạn nhân | Kết hợp cooldown, risk signal, MFA và giới hạn nhiều chiều |
| Fail-open không giám sát | Mất kiểm soát khi rate limit store lỗi | Dùng degraded mode và cảnh báo |
| Ngoại lệ không hết hạn | Giới hạn bị vô hiệu hóa lâu dài | Owner, phê duyệt, thời hạn và rà soát |
| Không đo false positive | Người dùng hợp lệ bị chặn kéo dài | Theo dõi phản hồi hỗ trợ và hiệu chỉnh dựa trên dữ liệu |

## 14. Ví dụ áp dụng: API đặt hàng đa tenant

Một nền tảng thương mại điện tử cung cấp API cho nhiều cửa hàng. Các endpoint có mức chi phí khác nhau: đọc đơn hàng khá nhẹ, tìm kiếm nhiều điều kiện tiêu tốn database, tạo đơn có tác động nghiệp vụ và export báo cáo sử dụng worker lâu dài.

Nhóm thiết kế chính sách minh họa:

| Endpoint/operation | Khóa chính | Kiểm soát bổ sung |
|---|---|---|
| GET danh sách đơn | User ID và tenant ID | Page size tối đa và giới hạn filter |
| POST tạo đơn | User ID, tenant ID | Idempotency key và kiểm tra tồn kho |
| Tìm kiếm nâng cao | Tenant ID và user ID | Cost unit theo độ phức tạp truy vấn |
| Export báo cáo | Tenant ID | Quota theo ngày, concurrency và hàng đợi |
| Đăng nhập | Tài khoản và IP/mạng nguồn | Cooldown, phát hiện rủi ro và MFA |
| Gửi OTP | Tài khoản và địa chỉ nhận | Cooldown, giới hạn ngày và theo dõi chi phí |

Nhóm dùng token bucket cho API đọc để chấp nhận burst ngắn khi ứng dụng tải dữ liệu, đồng thời dùng quota và concurrency limit cho export. Tạo đơn dùng idempotency key để retry không tạo đơn trùng. Đăng nhập và OTP có giới hạn theo nhiều chiều để giảm brute force và spam mà không khóa toàn bộ người dùng chung IP.

Gateway áp dụng giới hạn theo client và route; ứng dụng áp dụng giới hạn theo user/tenant; worker giới hạn số export đang chạy. Bộ đếm được chia sẻ giữa các instance để tổng mức sử dụng không tăng theo số node. Khi vượt ngưỡng, API trả 429 cùng Retry-After theo hợp đồng; client dùng backoff và jitter.

Sau khi triển khai, nhóm theo dõi tỷ lệ 429, độ trễ database, hàng đợi export, retry amplification và phản hồi của khách hàng. Họ điều chỉnh ngưỡng dựa trên tải hợp lệ và năng lực thực tế, đồng thời lưu lại owner và lý do cho các ngoại lệ.

## 15. Quản lý vòng đời chính sách

Rate limit thay đổi theo lưu lượng, tính năng, số lượng tenant, năng lực hạ tầng và mô hình chi phí. Mỗi policy cần có vòng đời rõ ràng:

| Giai đoạn | Việc cần làm |
|---|---|
| Thiết kế | Xác định mục tiêu, endpoint, khóa, thuật toán, ngưỡng và hành vi lỗi |
| Review | Đánh giá ảnh hưởng tới client, tenant, SLO và dịch vụ phụ thuộc |
| Triển khai | Gắn policy ID, owner, phiên bản cấu hình và metric |
| Vận hành | Theo dõi 429, retry, tải và false positive |
| Điều chỉnh | Thay đổi ngưỡng dựa trên dữ liệu và phê duyệt |
| Ngoại lệ | Ghi client, phạm vi, lý do, người duyệt và ngày hết hạn |
| Thu hồi | Gỡ policy cũ hoặc ngoại lệ sau khi xác minh không còn phụ thuộc |

Thay đổi giới hạn cần được quản lý như thay đổi cấu hình bảo mật. Nếu hạ ngưỡng, đánh giá nguy cơ chặn client hợp lệ; nếu tăng ngưỡng, đánh giá lại capacity và khả năng lạm dụng. Với thay đổi ảnh hưởng hợp đồng API, cần thông báo và có thời gian chuyển tiếp phù hợp.

## 16. Danh sách tự kiểm tra

Trước khi coi API rate limit đã được quản lý, hãy kiểm tra:

1. Endpoint và hành động có được phân loại theo chi phí, mức nhạy cảm và tác động không?
2. Đã phân biệt rate limit, quota, concurrency, payload và connection limit chưa?
3. Khóa giới hạn có dựa trên danh tính đáng tin cậy và phù hợp với mô hình tenant không?
4. Có kết hợp nhiều chiều cho luồng chưa xác thực và luồng nhạy cảm không?
5. Thuật toán có xử lý burst theo yêu cầu và có giới hạn sai số chấp nhận được không?
6. Bộ đếm có nhất quán giữa nhiều instance và region theo thiết kế không?
7. Chính sách fail-open, fail-closed hoặc degraded mode đã được xác định chưa?
8. Response 429 và Retry-After có đúng hợp đồng, client có backoff không?
9. Có bảo vệ riêng cho login, OTP, search, export, webhook và API tính phí không?
10. Có metric cho 429, retry, false positive, resource cost và tenant fairness không?
11. Kiểm thử đã được giới hạn đúng môi trường, danh tính và mức tải chưa?
12. Policy và ngoại lệ có owner, lý do, bằng chứng, ngày rà soát và thời hạn không?

Nếu chưa thể trả lời, hãy ghi rõ endpoint, loại giới hạn, nguồn dữ liệu và người chịu trách nhiệm. Một chính sách rate limit hữu ích phải bảo vệ năng lực hệ thống, phân bổ tài nguyên công bằng, hướng dẫn client xử lý khi vượt ngưỡng và cung cấp bằng chứng để điều chỉnh theo thay đổi thực tế.
