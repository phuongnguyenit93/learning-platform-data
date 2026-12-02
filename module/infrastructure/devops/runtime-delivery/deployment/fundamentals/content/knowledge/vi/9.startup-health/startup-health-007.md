# Phụ thuộc chưa sẵn sàng và cách chờ hoặc thử lại có giới hạn

Một ứng dụng có thể được khởi động đúng lệnh nhưng vẫn chưa thể phục vụ yêu cầu. API vừa chạy lên có thể cần kết nối database, chờ message broker, tải cấu hình từ secret manager hoặc xác minh một dịch vụ nội bộ. Nếu các phụ thuộc chưa sẵn sàng, ứng dụng có thể khởi động thất bại, trả lỗi cho người dùng hoặc liên tục bị nền tảng khởi động lại.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cần thiết kế rõ cách ứng dụng xử lý các phụ thuộc ở thời điểm khởi động và trong khi đang chạy. Ứng dụng nên phân biệt lỗi tạm thời với lỗi cấu hình, chờ trong một khoảng thời gian có giới hạn, thử lại theo nhịp tăng dần và chỉ nhận lưu lượng khi đủ điều kiện phục vụ. Chính sách này giúp rollout ổn định khi database, DNS hoặc dịch vụ phụ trợ khởi động chậm, đồng thời tránh tạo thêm tải trong lúc hệ thống đang gặp sự cố.

## 1. Tiến trình đã chạy chưa có nghĩa là ứng dụng đã sẵn sàng

Khi container hoặc tiến trình xuất hiện, nền tảng chỉ biết chương trình đã bắt đầu thực thi. Ứng dụng có thể vẫn đang:

- Đọc và kiểm tra cấu hình.
- Lấy chứng thư hoặc bí mật từ secret manager.
- Phân giải DNS và thiết lập kết nối mạng.
- Mở connection pool đến database.
- Xác thực với message broker hoặc dịch vụ bên ngoài.
- Nạp cache, mô hình hoặc dữ liệu khởi tạo.
- Chạy migration hoặc kiểm tra schema tương thích.
- Đăng ký với service discovery hoặc hệ thống điều phối.

Nếu load balancer gửi yêu cầu ngay khi socket đã mở, người dùng có thể gặp lỗi trong khoảng thời gian ứng dụng chưa hoàn tất khởi tạo. Ngược lại, nếu ứng dụng chờ một phụ thuộc không thiết yếu, toàn bộ dịch vụ có thể bị trì hoãn dù phần chức năng cốt lõi vẫn hoạt động.

Vì vậy, cần phân biệt:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Process started | Tiến trình đã được tạo và đang thực thi | Container ở trạng thái running |
| Startup completed | Các bước khởi tạo bắt buộc đã hoàn tất | Cấu hình hợp lệ, listener và thành phần nội bộ đã khởi tạo |
| Ready | Instance có thể nhận loại lưu lượng được định tuyến đến nó | Kết nối database thiết yếu đã hoạt động |
| Healthy | Tiến trình còn hoạt động theo tiêu chí kiểm tra sức khỏe | Event loop không bị treo, tiến trình phản hồi probe |

Tên trạng thái có thể khác nhau giữa các nền tảng. Điều quan trọng là không dùng trạng thái process started thay cho readiness của ứng dụng.

## 2. Lập danh sách và phân loại phụ thuộc

Trước khi quyết định chờ hay thử lại, nhóm cần xác định ứng dụng phụ thuộc vào thành phần nào và phụ thuộc đó quan trọng đến đâu.

**Phụ thuộc bắt buộc (critical dependency)** là thành phần mà ứng dụng không thể thực hiện chức năng được cam kết nếu thiếu nó. Ví dụ, dịch vụ đặt hàng cần database để lưu đơn; một API xác thực cần hệ thống xác minh danh tính.

**Phụ thuộc tùy chọn (optional dependency)** là thành phần có thể tạm thời không sẵn sàng mà ứng dụng vẫn cung cấp được phần chức năng chính. Ví dụ, dịch vụ đề xuất sản phẩm có thể tạm tắt trong khi người dùng vẫn xem và đặt hàng; một hệ thống có thể ghi log cục bộ khi dịch vụ phân tích chưa sẵn sàng, nếu thiết kế cho phép.

Một bảng phụ thuộc nên ghi:

| Thành phần | Mức độ | Điều kiện sẵn sàng | Hành vi khi chưa sẵn sàng |
|---|---|---|---|
| Database đơn hàng | Bắt buộc | Kết nối và truy vấn kiểm tra thành công | Chưa nhận traffic; thử kết nối có giới hạn |
| Message broker | Bắt buộc với worker | Xác thực và mở channel thành công | Worker chưa nhận job; tiếp tục chờ theo deadline |
| Dịch vụ đề xuất | Tùy chọn | Endpoint phản hồi trong giới hạn | Tắt chức năng đề xuất hoặc dùng fallback |
| Telemetry collector | Thường có thể suy giảm | Có thể gửi dữ liệu quan sát | Buffer hoặc bỏ telemetry theo chính sách, không chặn nghiệp vụ nếu không cần |

Phân loại phải dựa trên hợp đồng dịch vụ. Nếu một dependency được coi là tùy chọn nhưng ứng dụng thực tế không thể hoàn thành giao dịch khi thiếu nó, readiness và hành vi fallback đang được thiết kế sai.

## 3. Hiểu các trạng thái “chưa sẵn sàng”

Một kết nối thất bại không phải lúc nào cũng có cùng nguyên nhân. Nhóm cần phân loại lỗi để chọn hành động phù hợp.

- **Thành phần chưa khởi động:** database hoặc broker đang khởi động, cổng chưa lắng nghe.
- **Mạng tạm thời không thông:** route, DNS resolver hoặc kết nối đang gián đoạn.
- **Quá tải:** dịch vụ có phản hồi nhưng từ chối hoặc xử lý quá chậm.
- **Giới hạn tài nguyên:** hết connection, quota, worker hoặc file descriptor.
- **Cấu hình sai:** hostname, port, tên database hoặc secret reference không đúng.
- **Quyền không hợp lệ:** credential hết hạn, thiếu quyền hoặc bị thu hồi.
- **Không tương thích:** phiên bản giao thức, schema hoặc API không tương thích.
- **Lỗi vĩnh viễn:** chứng thư không hợp lệ, tham số không hợp lệ hoặc tài nguyên đích không tồn tại.

Một số lỗi có thể là tạm thời trong một hệ thống nhưng là dấu hiệu cấu hình sai trong hệ thống khác. Ví dụ, connection refused trong vài giây đầu có thể do database chưa mở cổng; nếu kéo dài vì hostname trỏ sai máy, thử lại vô hạn chỉ làm chậm phát hiện lỗi. Chính sách cần dựa trên loại lỗi, trạng thái phụ thuộc và deadline.

## 4. Chờ có điều kiện thay vì dựa vào một khoảng sleep cố định

Một cách đơn giản nhưng thiếu tin cậy là cho ứng dụng sleep một khoảng thời gian cố định rồi kết nối phụ thuộc. Ví dụ, chờ 30 giây không bảo đảm database sẽ sẵn sàng sau 30 giây. Nếu database khởi động trong 5 giây, ứng dụng bị trì hoãn không cần thiết; nếu database cần 60 giây, ứng dụng vẫn thất bại.

Thay vào đó, ứng dụng nên kiểm tra điều kiện sẵn sàng theo chu kỳ:

1. Thực hiện một phép kiểm tra nhẹ và có timeout.
2. Nếu thành công, chuyển sang bước khởi tạo tiếp theo.
3. Nếu lỗi có thể phục hồi, chờ theo chính sách rồi thử lại.
4. Nếu lỗi không thể phục hồi, dừng khởi động và báo nguyên nhân.
5. Nếu hết deadline tổng, kết thúc khởi động theo trạng thái lỗi có thể quan sát.

Việc chờ phải có giới hạn thời gian tổng. Một vòng lặp vô hạn khiến deployment có thể treo rất lâu mà không cho biết nguyên nhân; một khoảng sleep cố định lại không phản ánh trạng thái thật của dependency.

Kiểm tra readiness cũng cần đúng mức. Một lệnh ping TCP chỉ cho biết cổng đang mở; nó chưa chứng minh tài khoản có thể xác thực hoặc truy vấn cần thiết có thể thực hiện. Ngược lại, một truy vấn kiểm tra quá nặng có thể tạo tải không cần thiết lên database. Hãy chọn phép kiểm tra nhỏ, đại diện cho điều kiện tối thiểu mà ứng dụng thực sự cần.

## 5. Thiết kế retry có giới hạn

Retry là việc thử lại một thao tác sau khi thất bại. Retry hữu ích khi lỗi có khả năng tự hết, nhưng nguy hiểm nếu áp dụng cho mọi loại lỗi hoặc không có giới hạn.

Một chính sách retry nên xác định ít nhất:

- **Retryable errors:** những loại lỗi được phép thử lại.
- **Attempt timeout:** thời gian tối đa cho một lần thử.
- **Maximum attempts:** số lần thử tối đa, nếu dùng giới hạn theo số lần.
- **Overall deadline:** tổng thời gian được phép chờ, kể cả thời gian thử và thời gian nghỉ.
- **Backoff:** cách tăng khoảng nghỉ giữa các lần thử.
- **Jitter:** độ ngẫu nhiên thêm vào khoảng nghỉ để phân tán tải.
- **Cancellation:** điều kiện dừng khi tiến trình bị hủy hoặc deployment hết thời gian.
- **Failure action:** hành động khi hết ngân sách retry.

Giới hạn theo tổng thời gian đặc biệt quan trọng. Một thao tác có thể mất nhiều thời gian hơn dự kiến nếu mỗi lần thử đều gần chạm timeout. Chỉ giới hạn số lần thử mà không giới hạn thời gian có thể làm startup kéo dài quá lâu.

### Exponential backoff

Exponential backoff tăng khoảng nghỉ sau mỗi lần thất bại. Một công thức cơ bản là:

\[
t_n = \min(t_{\max}, t_0 \times 2^n)
\]

Trong đó:

- \(t_0\) là khoảng nghỉ ban đầu.
- \(n\) là số lần thử lại đã thất bại.
- \(t_{\max}\) là khoảng nghỉ tối đa.

Ví dụ, nếu khoảng nghỉ ban đầu là 1 giây và giới hạn là 16 giây, lịch chờ trước khi áp dụng jitter có thể là 1, 2, 4, 8, 16, 16 giây. Cách này giảm tần suất gọi dependency khi nó chưa phục hồi.

### Jitter

Nếu hàng trăm instance cùng khởi động và đều thử lại sau đúng 1, 2, 4 giây, chúng có thể tạo ra các đợt request đồng thời. Hiện tượng này được gọi là retry synchronization hoặc thundering herd.

Jitter thêm độ ngẫu nhiên vào thời gian chờ. Một cách thường dùng là full jitter:

\[
t_n = U(0,\min(t_{\max}, t_0 \times 2^n))
\]

Trong đó \(U(0,x)\) chọn ngẫu nhiên một giá trị trong khoảng từ 0 đến \(x\). Các instance vì thế thử lại ở những thời điểm khác nhau, giúp giảm tải đột biến lên dependency.

Backoff và jitter không thay thế deadline. Dù khoảng nghỉ tăng dần, tổng thời gian chờ vẫn phải bị giới hạn.

## 6. Chỉ retry lỗi có khả năng phục hồi

Retry chỉ có ích nếu nguyên nhân có khả năng thay đổi theo thời gian. Nhóm nên xây dựng bảng phân loại lỗi dựa trên client thư viện, giao thức và hợp đồng của dependency.

| Tình huống | Hành động thường phù hợp |
|---|---|
| Connection refused trong giai đoạn database khởi động | Thử lại có giới hạn |
| Timeout ngắn do mạng chập chờn | Thử lại nếu thao tác an toàn |
| HTTP 429 hoặc 503 từ dịch vụ phụ trợ | Tôn trọng Retry-After nếu có và deadline cho phép |
| HTTP 401/403 do credential sai hoặc thiếu quyền | Dừng và báo lỗi cấu hình hoặc quyền |
| Hostname không phân giải do tên sai | Dừng; nếu resolver báo lỗi tạm thời thì áp dụng chính sách riêng |
| Chứng thư TLS không hợp lệ hoặc hết hạn | Dừng và yêu cầu sửa chứng thư |
| Schema không tương thích | Dừng và yêu cầu xử lý tương thích |

Không nên retry lỗi xác thực vô hạn. Điều đó có thể tạo nhiều request thất bại, che khuất lỗi secret và làm chậm quá trình phát hiện cấu hình sai. Cũng không nên tự động bỏ qua xác minh TLS chỉ để kết nối thành công.

Khi dependency trả về hướng dẫn thời gian chờ như header Retry-After, client cần cân nhắc giá trị đó nhưng vẫn tuân thủ deadline tổng và giới hạn retry của chính ứng dụng.

## 7. Phân biệt retry khi khởi động và retry trong nghiệp vụ

Retry khi khởi động thường nhằm chờ một dependency bắt đầu hoạt động. Ví dụ, API chờ database mở cổng và chấp nhận kết nối trước khi đánh dấu ready.

Retry trong nghiệp vụ xảy ra khi ứng dụng đang phục vụ và một thao tác cụ thể thất bại. Ví dụ, gửi message đến broker hoặc gọi dịch vụ thanh toán bị timeout. Hai trường hợp cần chính sách khác nhau:

- Startup retry có thể giữ instance ở trạng thái chưa ready và có deadline khởi động.
- Request retry phải tính đến latency mà người dùng chấp nhận, deadline của request và nguy cơ thực hiện thao tác nhiều lần.
- Background job retry cần lịch retry, giới hạn số lần, dead-letter hoặc cơ chế đưa vào hàng đợi xử lý lại.
- Retry khi gửi lệnh có tác động phải bảo đảm tính idempotent hoặc dùng idempotency key.

Một request bị timeout không chứng minh thao tác ở phía server chưa xảy ra. Ví dụ, client gửi yêu cầu tạo đơn, server đã ghi đơn nhưng phản hồi bị mất. Nếu client gửi lại mà không có idempotency key, hệ thống có thể tạo hai đơn. Vì vậy, retry cần được thiết kế cùng ngữ nghĩa của thao tác.

## 8. Timeout, deadline và ngân sách retry

Timeout giới hạn thời gian một thao tác được phép chờ. Deadline là thời điểm cuối cùng mà toàn bộ quá trình phải hoàn tất. Ngân sách retry là phần thời gian hoặc số lần thử còn được phép sử dụng.

Giả sử ứng dụng có 90 giây để khởi động:

- Đọc cấu hình và xác thực secret dùng tối đa 10 giây.
- Kết nối database có deadline 40 giây.
- Kết nối broker có deadline 25 giây.
- Phần khởi tạo nội bộ và đăng ký service có tối đa 15 giây.

Đây là ví dụ phân bổ thời gian. Nếu các bước chạy song song, tổng deadline không nhất thiết là tổng số thời gian từng bước; nếu chạy tuần tự, cần tính tổng và phần dự phòng. Quan trọng là các timeout con không được vượt quá deadline tổng của startup.

Khi một lần thử sắp hết thời gian, cần hủy request hoặc đóng kết nối đang chờ nếu thư viện hỗ trợ. Nếu chỉ ngừng chờ ở tầng gọi mà thao tác nền vẫn tiếp tục, các lần thử sau có thể chồng lấn và tạo nhiều kết nối cùng lúc.

Không nên đặt timeout quá ngắn khiến hệ thống khỏe bị đánh dấu lỗi do dao động mạng bình thường. Timeout quá dài lại giữ tài nguyên và làm chậm phục hồi. Hãy chọn dựa trên độ trễ thực tế, SLO, loại dependency và thời gian khởi động được phép.

## 9. Giới hạn retry để tránh khuếch đại sự cố

Khi một dependency quá tải, retry liên tục làm tăng số request đến chính thành phần đang gặp vấn đề. Nếu nhiều service cùng retry, tải có thể lan truyền và tạo sự cố dây chuyền.

Các biện pháp giới hạn gồm:

- Backoff tăng dần và jitter.
- Deadline tổng và số lần thử tối đa.
- Giới hạn số kết nối đang chờ và số lần thử đồng thời.
- Retry budget theo tỷ lệ request hoặc theo khoảng thời gian.
- Circuit breaker khi dependency liên tục thất bại trong thời gian phục vụ.
- Bulkhead để giới hạn tài nguyên dành cho từng dependency.
- Hàng đợi có giới hạn và chính sách backpressure cho công việc nền.

**Circuit breaker** thường có ba trạng thái:

1. **Closed:** cho phép request đi qua và theo dõi lỗi.
2. **Open:** tạm chặn request khi lỗi vượt ngưỡng, trả lỗi nhanh hoặc dùng fallback.
3. **Half-open:** cho một số request thử nghiệm đi qua để xác định dependency đã phục hồi chưa.

Circuit breaker hữu ích khi ứng dụng đang chạy và gọi dependency không ổn định. Nó không thay thế retry startup có deadline; hai cơ chế có thể phối hợp nhưng cần quy tắc rõ ràng để tránh vừa retry dồn dập vừa mở circuit liên tục.

## 10. Readiness, liveness và startup probe

Trong Kubernetes, ba loại probe có vai trò khác nhau:

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động trong giới hạn cho phép chưa? | Sau số lần thất bại cho phép, container bị xem là khởi động thất bại và có thể được khởi động lại |
| Readiness | Instance hiện có thể nhận lưu lượng chưa? | Pod bị loại khỏi endpoint phục vụ cho đến khi readiness đạt lại |
| Liveness | Tiến trình có còn hoạt động theo tiêu chí đã định không? | Container có thể bị khởi động lại |

Startup probe hữu ích với ứng dụng có thời gian khởi động dài. Khi startup probe chưa thành công, Kubernetes chưa dùng readiness và liveness probe để đánh giá container. Điều này giúp tránh liveness probe khởi động lại ứng dụng chỉ vì nó cần thêm thời gian khởi tạo.

Readiness nên phản ánh những điều kiện cần để nhận traffic. Nếu database là dependency bắt buộc cho mọi request quan trọng, readiness có thể kiểm tra khả năng kết nối hoặc một tín hiệu tương đương. Nếu một dependency tùy chọn tạm lỗi, readiness không nhất thiết phải thất bại nếu ứng dụng vẫn phục vụ được với chức năng suy giảm đã thiết kế.

Liveness nên tập trung vào tình trạng tiến trình, chẳng hạn event loop bị treo hoặc ứng dụng không thể tiếp tục xử lý. Không nên kiểm tra mọi dependency bên ngoài trong liveness. Nếu database tạm mất kết nối, tất cả Pod có thể cùng fail liveness và restart đồng loạt, khiến hệ thống càng khó phục hồi.

Probe cần có timeout, chu kỳ và ngưỡng thất bại phù hợp. Probe quá dày có thể tạo tải; probe quá nhạy có thể loại instance khỏe chỉ vì một dao động ngắn. Endpoint probe nên nhẹ, có hành vi dự đoán được và không thực hiện công việc nghiệp vụ nặng.

## 11. Điều phối thứ tự khởi động không thay thế kiểm tra readiness

Một số nền tảng cho phép khai báo thứ tự khởi động hoặc phụ thuộc giữa service. Ví dụ, Docker Compose có thể chờ một service được đánh dấu healthy trước khi khởi động service phụ thuộc. Kubernetes có init container để thực hiện bước chuẩn bị trước khi container ứng dụng bắt đầu.

Các cơ chế này hữu ích để điều phối một số bước, nhưng cần hiểu giới hạn:

- Khởi động database trước API không đảm bảo database đã sẵn sàng nhận truy vấn.
- Một service có trạng thái healthy lúc bắt đầu vẫn có thể mất kết nối ngay sau đó.
- Thứ tự tạo tài nguyên không đảm bảo dependency luôn khả dụng trong suốt vòng đời.
- Init container chờ một dịch vụ có thể giữ Pod ở trạng thái khởi tạo; nó vẫn cần timeout và xử lý lỗi.

Trong hệ thống phân tán, các thành phần có thể khởi động lại độc lập. Ứng dụng cần tự xử lý việc dependency biến mất sau startup, thay vì chỉ dựa vào thứ tự khởi động ban đầu.

## 12. Xử lý phụ thuộc tùy chọn bằng fallback

Nếu một dependency không thiết yếu, ứng dụng có thể cung cấp chế độ suy giảm có kiểm soát thay vì chặn toàn bộ startup.

Ví dụ:

- Dịch vụ đề xuất chưa sẵn sàng: hiển thị danh sách mặc định.
- Dịch vụ phân tích chưa sẵn sàng: buffer sự kiện trong giới hạn hoặc bỏ qua dữ liệu không thiết yếu theo chính sách.
- Cache không sẵn sàng: truy vấn nguồn dữ liệu chính với giới hạn tải phù hợp.
- Dịch vụ tìm kiếm chưa sẵn sàng: cung cấp chức năng tra cứu cơ bản nếu hệ thống hỗ trợ.

Fallback phải bảo đảm không tạo thêm rủi ro. Chẳng hạn, bỏ qua cache có thể làm database chịu tải tăng đột biến; buffer không giới hạn có thể làm đầy bộ nhớ hoặc đĩa; dùng dữ liệu cũ có thể gây quyết định sai nếu dữ liệu có yêu cầu nhất quán cao.

Ứng dụng nên thể hiện rõ trạng thái suy giảm trong metrics và logs. Nếu fallback được kích hoạt, nhóm vận hành cần biết dependency nào đang lỗi, số request bị ảnh hưởng và điều kiện quay về chế độ bình thường.

## 13. Ví dụ chính sách retry khi chờ database

Giả sử order API cần database để phục vụ request. Khi khởi động, ứng dụng thử kết nối với các quy tắc sau:

- Timeout mỗi lần kết nối: 3 giây.
- Deadline tổng cho bước kết nối: 60 giây.
- Khoảng nghỉ ban đầu: 500 mili giây.
- Backoff nhân đôi, tối đa 8 giây.
- Full jitter để các instance không thử lại cùng thời điểm.
- Retry với lỗi kết nối tạm thời và timeout; dừng ngay với lỗi xác thực hoặc cấu hình không hợp lệ.

Luồng xử lý minh họa:

~~~text
START
  |
  v
Load and validate configuration
  |
  v
Connect to database with per-attempt timeout
  |
  +---- Success ----> Initialize repository layer
  |                         |
  |                         v
  |                    Mark startup complete
  |
  +---- Permanent error --> Stop and report configuration/auth error
  |
  +---- Transient error --> Check overall deadline
                              |
                  +-----------+-----------+
                  |                       |
             Deadline left           Deadline expired
                  |                       |
                  v                       v
          Backoff with jitter       Fail startup with cause
                  |
                  v
              Retry connect
~~~

Nếu database sẵn sàng sau 4 giây, ứng dụng có thể tiếp tục mà không cần chờ hết 60 giây. Nếu database không thể kết nối trong deadline, ứng dụng dừng khởi động với trạng thái lỗi có thể quan sát. Khi lỗi là sai mật khẩu, ứng dụng không lặp lại cùng một yêu cầu trong một phút; nó báo lỗi xác thực để nhóm sửa secret hoặc quyền.

Sau khi khởi động, ứng dụng vẫn cần xử lý database mất kết nối. Connection pool cần loại bỏ connection hỏng, tạo lại kết nối theo giới hạn, và request phải có timeout. Readiness có thể chuyển sang false nếu ứng dụng không thể phục vụ chức năng cốt lõi; liveness không nên restart chỉ vì database đang tạm gián đoạn.

## 14. Quan sát quá trình chờ và thử lại

Một chính sách retry khó vận hành nếu nhóm không biết ứng dụng đang chờ dependency nào, đã thử bao nhiêu lần và vì sao thất bại.

Nên ghi nhận các tín hiệu:

- Tên dependency và loại thao tác, không ghi nội dung credential.
- Số lần thử và thời gian đã tiêu tốn trong deadline.
- Phân loại lỗi: timeout, connection refused, auth failure hoặc lỗi cấu hình.
- Thời gian phản hồi của từng lần thử.
- Trạng thái startup và readiness hiện tại.
- Số instance đang chờ cùng một dependency.
- Tỷ lệ retry, tỷ lệ thành công sau retry và số lần hết deadline.

Logs nên có mức độ phù hợp. Một lần retry tạm thời trong startup không nhất thiết cần log error; có thể ghi warning hoặc event có cấu trúc. Khi hết deadline, cần log error với nguyên nhân và thông tin đủ để điều tra. Không log token, mật khẩu, connection string đầy đủ hoặc payload nhạy cảm.

Metrics giúp phát hiện xu hướng, chẳng hạn thời gian startup p95 tăng, số lần retry trung bình tăng hoặc nhiều Pod cùng chờ database. Traces có thể cho thấy thời gian startup bị tiêu tốn ở bước lấy secret, phân giải DNS hay mở kết nối.

## 15. Checklist thiết kế startup và retry

Trước khi đưa ứng dụng vào môi trường đích, nhóm có thể rà soát:

- [ ] Danh sách dependency đã được lập và phân loại bắt buộc hoặc tùy chọn.
- [ ] Điều kiện sẵn sàng của từng dependency được xác định bằng phép kiểm tra phù hợp.
- [ ] Lỗi tạm thời được phân biệt với lỗi cấu hình, xác thực và tương thích.
- [ ] Mỗi lần thử có timeout và toàn bộ startup có deadline.
- [ ] Retry có giới hạn số lần hoặc ngân sách thời gian, backoff và jitter.
- [ ] Thao tác được retry có tính an toàn; thao tác nghiệp vụ có idempotency khi cần.
- [ ] Dependency tùy chọn có fallback và giới hạn tài nguyên rõ ràng.
- [ ] Readiness, liveness và startup probe có mục đích riêng và ngưỡng phù hợp.
- [ ] Liveness không làm restart hàng loạt chỉ vì dependency bên ngoài tạm gián đoạn.
- [ ] Ứng dụng xử lý được dependency mất kết nối sau khi startup hoàn tất.
- [ ] Logs, metrics và traces cho biết dependency, số lần thử, deadline và nguyên nhân thất bại mà không làm lộ bí mật.
- [ ] Chính sách đã được kiểm tra khi dependency khởi động chậm, quá tải, mất kết nối hoặc trả lỗi vĩnh viễn.

Một ứng dụng triển khai đáng tin cậy cần biết phụ thuộc nào thật sự bắt buộc, chờ điều kiện sẵn sàng bằng kiểm tra có ý nghĩa và dừng khi vượt quá deadline. Retry chỉ nên áp dụng cho lỗi có khả năng phục hồi, có timeout, backoff, jitter và ngân sách rõ ràng. Khi readiness phản ánh đúng khả năng phục vụ, liveness không khuếch đại sự cố và quá trình chờ được quan sát đầy đủ, hệ thống có thể khởi động ổn định hơn mà vẫn phát hiện nhanh cấu hình sai hoặc dependency không thể phục hồi.
