# Phân biệt đo từ bên ngoài và đo từ bên trong hệ thống

Một dịch vụ có thể trông khỏe khi nhìn từ máy chủ nhưng vẫn thất bại đối với người dùng. CPU, bộ nhớ và số tiến trình đều bình thường, trong khi DNS không phân giải được, chứng chỉ TLS hết hạn, một vùng mạng không truy cập được hoặc giao dịch bị lỗi ở bước cuối. Ngược lại, một máy chủ có CPU cao chưa chắc đang làm người dùng bị ảnh hưởng nếu tải vẫn được xử lý trong giới hạn đã cam kết.

Vì vậy, thiết kế tín hiệu cho `DEVOPS_ALERTING_STRATEGY` cần kết hợp hai góc nhìn: **đo từ bên ngoài hệ thống (outside-in/black-box)** để xác nhận dịch vụ có thực sự đáp ứng nhu cầu của bên tiêu thụ, và **đo từ bên trong hệ thống (inside-out/white-box)** để hiểu thành phần nào đang hoạt động ra sao và vì sao kết quả có thể suy giảm. Hai góc nhìn bổ sung cho nhau, giúp cảnh báo bám vào sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa phép đo outside-in và inside-out, black-box và white-box.
- Chọn phép kiểm tra bên ngoài phù hợp cho endpoint, giao thức và hành trình người dùng quan trọng.
- Chọn tín hiệu nội bộ từ metrics, logs và traces để quan sát lưu lượng, lỗi, độ trễ, độ bão hòa và phụ thuộc.
- Nhận biết điểm mù của từng góc nhìn và kết hợp chúng để xác định ảnh hưởng cũng như nguyên nhân.
- Thiết kế cảnh báo dựa trên triệu chứng bên ngoài, dùng tín hiệu nội bộ để chẩn đoán hoặc cảnh báo sớm khi có hành động rõ ràng.

## 1. Hai góc nhìn đo lường

### Đo từ bên ngoài: dịch vụ có đáp ứng được bên tiêu thụ không?

Đo từ bên ngoài quan sát dịch vụ qua giao diện mà người dùng hoặc hệ thống tiêu thụ thực sự sử dụng. Bộ đo gửi yêu cầu tới một điểm vào, thực hiện một thao tác hoặc quan sát một giao dịch, sau đó đánh giá kết quả nhận được. Nó không cần biết dịch vụ được triển khai bằng bao nhiêu pod, tiến trình hay máy chủ.

Góc nhìn này thường được gọi là **black-box monitoring** vì phép đo đánh giá hành vi có thể quan sát được mà không cần truy cập vào cấu trúc bên trong của dịch vụ. Điểm đo có thể đặt trên Internet, tại mạng doanh nghiệp, trong một vùng cloud khác hoặc ngay tại mạng của một nhóm người tiêu thụ. “Bên ngoài” có nghĩa là bên ngoài ranh giới quan sát của dịch vụ đang đo, không nhất thiết luôn là một máy ở ngoài công ty.

Ví dụ về các câu hỏi outside-in:

- DNS có phân giải tên miền của dịch vụ không?
- Kết nối TCP và bắt tay TLS có hoàn tất không?
- Endpoint có trả kết quả đúng trong thời gian chấp nhận được không?
- Người dùng có đăng nhập, tìm kiếm hoặc hoàn tất một giao dịch thử được không?
- Dịch vụ có truy cập được từ các vùng địa lý hoặc mạng quan trọng không?
- Một hệ thống tiêu thụ nội bộ có gọi được API qua đúng đường đi mà nó sử dụng trong thực tế không?

Đo từ bên ngoài trả lời tốt câu hỏi **“bên tiêu thụ có đang nhận được kết quả mong đợi không?”**. Nó đặc biệt có giá trị khi đánh giá khả dụng đầu cuối, độ trễ, tính đúng đắn của hành trình và sự cố ở lớp DNS, CDN, gateway, firewall, mạng hoặc chứng chỉ.

### Đo từ bên trong: các thành phần đang vận hành như thế nào?

Đo từ bên trong thu thập telemetry do ứng dụng, runtime, nền tảng và các phụ thuộc phát ra. Hệ thống quan sát có thể biết số request được xử lý, tỷ lệ lỗi theo route, thời gian ở từng bước, độ dài hàng đợi, số kết nối cơ sở dữ liệu, mức dùng CPU, bộ nhớ và trạng thái worker.

Góc nhìn này thường được gọi là **white-box monitoring** vì phép đo sử dụng thông tin về cấu trúc và hoạt động nội bộ. Nó trả lời các câu hỏi như:

- Thành phần nào đang xử lý nhiều request hoặc phát sinh lỗi?
- Độ trễ tăng ở bước ứng dụng, database hay dịch vụ phụ thuộc?
- Worker có bị dừng, thiếu tài nguyên hoặc tụt lại phía sau không?
- Connection pool, thread pool, hàng đợi hoặc bộ nhớ đệm có sắp cạn không?
- Lỗi tập trung ở phiên bản, vùng triển khai, tenant hoặc loại thao tác nào?

Đo từ bên trong giúp giải thích triệu chứng, phát hiện nguy cơ trước khi người dùng nhận thấy và khoanh vùng nguyên nhân. Tuy nhiên, một thành phần báo trạng thái “healthy” theo kiểm tra nội bộ chưa chứng minh toàn bộ hành trình của người dùng hoạt động.

### So sánh nhanh

| Khía cạnh | Outside-in / black-box | Inside-out / white-box |
|---|---|---|
| Điểm quan sát | Từ phía người dùng hoặc bên tiêu thụ | Từ ứng dụng, runtime, hạ tầng và phụ thuộc |
| Cách đo | Gửi yêu cầu, chạy hành trình thử hoặc thu nhận trải nghiệm thực | Thu thập metrics, logs, traces và telemetry nền tảng |
| Trả lời chính | Dịch vụ có đáp ứng đúng và kịp thời không? | Điều gì đang xảy ra bên trong và ở đâu? |
| Điểm mạnh | Xác nhận khả năng truy cập và kết quả đầu cuối | Chi tiết, phân đoạn tốt, hỗ trợ điều tra và cảnh báo sớm |
| Điểm mù | Khó xác định nguyên nhân nội bộ; hành trình thử có thể không đại diện mọi người dùng | Có thể bỏ sót lỗi ở đường mạng hoặc hành trình ngoài phạm vi instrument; nhiều metric tốt không đồng nghĩa trải nghiệm tốt |
| Ví dụ | Kiểm tra đăng nhập từ nhiều vùng | Tỷ lệ lỗi API, độ trễ truy vấn DB, CPU và hàng đợi |

Không có góc nhìn nào thay thế hoàn toàn góc nhìn còn lại. Thiết kế đáng tin cậy cần xác định tín hiệu nào xác nhận ảnh hưởng và tín hiệu nào giúp tìm nguyên nhân.

## 2. Các hình thức đo từ bên ngoài

### Kiểm tra khả dụng ở lớp kết nối và giao thức

Các phép kiểm tra cơ bản có thể đi theo từng lớp:

1. **DNS:** tên miền có phân giải thành địa chỉ mong đợi không?
2. **TCP:** có thiết lập được kết nối tới cổng dịch vụ không?
3. **TLS:** chứng chỉ có hợp lệ, đúng tên miền và còn hạn không?
4. **HTTP hoặc giao thức ứng dụng:** endpoint có phản hồi theo hợp đồng không?
5. **Nội dung và ngữ nghĩa:** phản hồi có chứa dữ liệu hoặc trạng thái đúng, thay vì chỉ trả một mã thành công không?

Mỗi lớp có thể giúp khoanh vùng một kiểu lỗi. Ví dụ, TCP kết nối thành công nhưng HTTP trả lỗi 503 cho thấy đường mạng tới cổng vẫn hoạt động nhưng dịch vụ hoặc lớp gateway chưa thể phục vụ yêu cầu. HTTP 200 cũng chưa chắc là thành công nếu nội dung phản hồi báo lỗi nghiệp vụ hoặc dữ liệu cũ.

### Synthetic monitoring và kiểm thử hành trình

**Synthetic monitoring** chủ động tạo yêu cầu mô phỏng một thao tác người dùng theo lịch. Phép kiểm tra có thể chỉ gọi một endpoint hoặc đi qua nhiều bước của hành trình.

Ví dụ, kiểm tra tổng hợp cho dịch vụ đăng nhập có thể:

1. Mở trang hoặc gọi điểm vào đăng nhập.
2. Gửi thông tin của tài khoản kiểm thử được quản lý riêng.
3. Xác nhận hệ thống tạo phiên hợp lệ.
4. Truy cập một tài nguyên được bảo vệ.
5. Xác nhận nội dung và thời gian phản hồi đạt yêu cầu.
6. Kết thúc phiên và dọn dữ liệu kiểm thử nếu có phát sinh.

Một kiểm tra chỉ gọi `/health` có thể phát hiện endpoint không phản hồi, nhưng không xác nhận được người dùng có đăng nhập thành công. Hành trình tổng hợp có giá trị cao hơn khi nó kiểm tra đúng kết quả cần bảo vệ.

Khi thiết kế synthetic check:

- Chọn hành trình đại diện cho chức năng quan trọng và giữ số bước vừa đủ để kết quả dễ diễn giải.
- Chạy từ các vùng hoặc mạng đại diện cho nhóm người dùng cần bảo vệ.
- Dùng tài khoản và dữ liệu kiểm thử riêng; không tạo giao dịch thật hoặc thay đổi dữ liệu khách hàng.
- Đảm bảo thao tác có thể lặp lại an toàn, có cơ chế dọn dữ liệu và giới hạn tải phát sinh.
- Đặt timeout, lịch chạy và số lần xác nhận phù hợp với SLO; tránh retry quá nhiều làm che khuất lỗi hoặc tạo tải phụ.
- Ghi nhận bước thất bại, vùng chạy và thời điểm để người trực có thể điều tra.

Synthetic monitoring cho biết hệ thống có thể hoàn thành hành trình tại thời điểm kiểm tra. Nó không đại diện đầy đủ cho mọi thiết bị, mạng, tài khoản hoặc giao dịch thật, vì vậy cần được đối chiếu với dữ liệu người dùng thực.

### Real User Monitoring (RUM)

**Real User Monitoring** thu thập dữ liệu trải nghiệm từ phiên sử dụng thật, thường ở trình duyệt hoặc ứng dụng khách. RUM có thể cho biết thời gian tải trang, độ trễ thao tác, tỷ lệ lỗi phía client, loại thiết bị, phiên bản ứng dụng và phân bố theo vùng.

RUM trả lời câu hỏi người dùng thực tế đang trải nghiệm điều gì. Nó phát hiện được khác biệt mà một số ít synthetic probe có thể bỏ qua, chẳng hạn một phiên bản trình duyệt, mạng di động hoặc nhóm người dùng cụ thể gặp lỗi.

RUM có một số giới hạn:

- Dữ liệu chỉ xuất hiện khi có người dùng hoạt động; không có traffic thì không thể xác nhận dịch vụ sẵn sàng.
- Lưu lượng người dùng không phân bố đều giữa các vùng hoặc phân khúc.
- Dữ liệu client có thể bị thiếu do trình chặn, mất mạng hoặc cấu hình thu thập.
- Cần giảm thiểu dữ liệu cá nhân, thông tin xác thực và nội dung nhạy cảm trong telemetry.

Synthetic monitoring và RUM bổ sung cho nhau: synthetic tạo mẫu kiểm tra có kiểm soát và chạy cả khi ít người dùng; RUM phản ánh phân bố trải nghiệm thật.

## 3. Các hình thức đo từ bên trong

### Metrics: xu hướng và trạng thái có thể tổng hợp

Metric là số đo có cấu trúc theo thời gian. Những loại phổ biến gồm:

- **Counter:** giá trị chỉ tăng, ví dụ tổng request, tổng lỗi hoặc tổng job hoàn tất.
- **Gauge:** giá trị có thể tăng giảm, ví dụ số kết nối đang mở, độ dài hàng đợi hoặc mức dùng bộ nhớ.
- **Histogram:** phân bố quan sát, ví dụ thời gian xử lý request hoặc kích thước payload.
- **Summary:** phép tổng hợp phân vị được tính tại nơi phát metric; cần hiểu giới hạn khi tổng hợp nhiều instance.

Các metric ứng dụng nên phản ánh lưu lượng, lỗi và độ trễ. Các metric tài nguyên giúp nhận biết độ bão hòa:

| Nhóm | Câu hỏi | Ví dụ metric |
|---|---|---|
| Lưu lượng | Có bao nhiêu công việc đang đi qua? | Request/giây, job được nhận, giao dịch bắt đầu |
| Lỗi | Có bao nhiêu công việc thất bại? | Số lỗi, tỷ lệ lỗi, retry, timeout |
| Độ trễ | Công việc hoàn thành nhanh hay chậm? | Histogram thời gian xử lý, phân vị p95/p99 |
| Độ bão hòa | Tài nguyên hoặc năng lực nào gần giới hạn? | CPU, memory, thread pool, connection pool, queue depth |
| Phụ thuộc | Các dịch vụ cần thiết có hoạt động ổn định? | DB query latency, cache hit rate, broker publish failure |

RED là cách nhìn thường dùng cho dịch vụ xử lý request: **Rate** (lưu lượng), **Errors** (lỗi), **Duration** (thời gian). USE thường dùng cho tài nguyên: **Utilization** (mức sử dụng), **Saturation** (mức chờ hoặc quá tải), **Errors** (lỗi). Đây là các khung giúp đặt câu hỏi khi instrument; chúng không tự xác định ngưỡng cảnh báo hay mức độ nghiêm trọng.

### Logs: sự kiện và chi tiết theo ngữ cảnh

Log ghi lại sự kiện xảy ra tại một thời điểm. Log có cấu trúc giúp lọc theo service, operation, severity, version, region, request ID hoặc mã lỗi. Chúng hữu ích khi cần biết một request cụ thể đã đi qua những nhánh xử lý nào hoặc vì sao một thao tác thất bại.

Log không nên là nguồn duy nhất để tính mọi SLI. Khối lượng log lớn, định dạng không đồng nhất, lấy mẫu hoặc thiếu bản ghi có thể làm phép đếm không chính xác. Hãy dùng metric cho phép tổng hợp liên tục và log cho ngữ cảnh điều tra. Không ghi mật khẩu, token, khóa bí mật hoặc dữ liệu cá nhân không cần thiết.

### Traces: đường đi của một yêu cầu qua nhiều thành phần

Distributed trace mô tả một request hoặc giao dịch qua các service bằng một tập span có quan hệ cha-con. Trace cho thấy thời gian tiêu tốn ở từng bước, thành phần nào gọi thành phần nào và lỗi xuất hiện ở đâu.

Ví dụ, checkout có thể mất 4 giây. Trace cho thấy 3,2 giây nằm ở lời gọi nhà cung cấp thanh toán, 500 ms ở database và phần còn lại ở ứng dụng. Nếu chỉ nhìn latency tổng, đội trực biết có vấn đề nhưng chưa biết bước nào chiếm phần lớn thời gian.

Trace cần được lấy mẫu có chủ đích. Nếu chỉ giữ trace thành công hoặc lấy mẫu quá thấp, các lỗi hiếm nhưng nghiêm trọng có thể không được giữ lại. Cần bảo đảm trace context được truyền qua các lời gọi liên quan và có cơ chế liên kết trace với log hoặc metric khi có thể.

### Telemetry nền tảng và phụ thuộc

Các tín hiệu nội bộ cũng bao gồm trạng thái của runtime và nền tảng:

- Số lần restart, trạng thái readiness/liveness và lịch sử rollout.
- CPU throttling, bộ nhớ, disk I/O, dung lượng đĩa và network error.
- Số worker hoạt động, số job đang chờ, tuổi của job cũ nhất và tỷ lệ retry.
- Kết nối database, lock wait, query chậm, replication lag và connection pool.
- Broker consumer lag, publish failure, partition imbalance và dead-letter queue.

Một health check nội bộ thường chỉ xác nhận một tập điều kiện hạn chế. Liveness có thể cho biết tiến trình còn phản hồi; readiness có thể cho biết instance có sẵn sàng nhận traffic theo tiêu chí của nó. Chúng không tự chứng minh một giao dịch đầu cuối thành công hoặc mọi vùng đều truy cập được.

## 4. Điểm mạnh và điểm mù cần nhận biết

### Khi outside-in báo lỗi nhưng inside-out có vẻ bình thường

Các khả năng thường gặp:

- DNS, CDN, WAF, load balancer, firewall hoặc chứng chỉ gặp lỗi trên đường đi từ một vùng.
- Một nhóm người dùng, ISP, thiết bị hoặc phiên bản client bị ảnh hưởng nhưng metric tổng hợp che khuất phân khúc đó.
- Synthetic probe dùng đường mạng hoặc tài khoản khác với người dùng thật.
- Ứng dụng trả phản hồi kỹ thuật thành công nhưng kết quả nghiệp vụ sai hoặc thiếu.
- Điểm instrument nằm sau một lớp gateway, do đó không ghi nhận được request chưa tới ứng dụng.

Trong tình huống này, hãy phân đoạn kết quả theo vùng, endpoint, client và bước hành trình. Kiểm tra DNS, TLS, gateway và dữ liệu RUM. Đừng kết luận phép đo bên ngoài sai chỉ vì CPU và error rate của ứng dụng không tăng.

### Khi inside-out báo bất thường nhưng outside-in vẫn tốt

Các khả năng thường gặp:

- Tải CPU hoặc memory cao nhưng vẫn còn headroom và độ trễ người dùng vẫn trong SLO.
- Một instance lỗi nhưng traffic đã được cân bằng sang instance khỏe.
- Queue depth tăng trong một khoảng ngắn nhưng tuổi job vẫn nằm trong giới hạn.
- Một metric có nhãn hoặc mẫu số không đúng, hoặc một batch job tạo ra tải định kỳ.
- Sự cố đang ở giai đoạn sớm, chưa làm ảnh hưởng tới người dùng nhưng có thể tiến triển.

Đây là lúc tín hiệu nội bộ có thể tạo cảnh báo sớm hoặc ticket cho đội sở hữu. Chỉ paging khi tín hiệu dự báo một hậu quả cần can thiệp ngay, có ngưỡng được hiểu rõ và có hành động cụ thể.

### Bảng diễn giải kết hợp

| Outside-in | Inside-out | Cách diễn giải và hướng điều tra |
|---|---|---|
| Xấu | Xấu | Có khả năng sự cố dịch vụ thực sự; dùng trace, log và metric để khoanh vùng nguyên nhân, đồng thời xác nhận phạm vi người dùng |
| Xấu | Bình thường | Kiểm tra đường mạng, DNS, TLS, gateway, client, vùng địa lý và điểm mù instrument |
| Tốt | Xấu | Đánh giá nguy cơ sớm, mức headroom, khả năng tự phục hồi và xu hướng; cân nhắc cảnh báo nội bộ có chủ sở hữu |
| Tốt | Tốt | Không có dấu hiệu suy giảm tại thời điểm đo; tiếp tục theo dõi và kiểm tra độ bao phủ của phép đo |

“Tốt” ở cả hai góc nhìn không đảm bảo mọi trường hợp đều ổn. Có thể thiếu hành trình quan trọng, probe chạy quá thưa, dữ liệu telemetry bị mất hoặc phép đo không bao gồm một nhóm người dùng. Độ bao phủ và chất lượng của phép đo cũng cần được quản lý.

## 5. Kết hợp hai góc nhìn trong thiết kế cảnh báo

### Bắt đầu từ kết quả người dùng cần bảo vệ

Với mỗi dịch vụ quan trọng, hãy chọn một hoặc nhiều hành trình rồi xác định điều kiện thành công. Từ đó chọn SLI và xác định cách đo có thể quan sát kết quả ở ranh giới dịch vụ.

Ví dụ cho một API đăng nhập:

- Kết quả cần bảo vệ: người dùng hợp lệ tạo được phiên và truy cập tài nguyên được bảo vệ.
- SLI khả dụng: tỷ lệ lượt đăng nhập hợp lệ hoàn tất thành công.
- SLI độ trễ: tỷ lệ lượt đăng nhập hợp lệ hoàn tất trong giới hạn thời gian.
- Outside-in: synthetic login từ các vùng quan trọng và RUM về thời gian đăng nhập trên client.
- Inside-out: request rate, error rate theo bước xác thực, độ trễ truy vấn user store, cache hit rate, số kết nối và trace của luồng đăng nhập.

Outside-in giúp xác nhận hành trình; inside-out giúp giải thích bước xác thực, kho dữ liệu hoặc phụ thuộc nào gây ra vấn đề.

### Dùng tín hiệu bên ngoài cho triệu chứng, tín hiệu nội bộ cho chẩn đoán

Một nguyên tắc thực tế là:

- Cảnh báo mức dịch vụ nên ưu tiên triệu chứng phản ánh SLI hoặc hành trình mà người dùng quan tâm.
- Cảnh báo nội bộ nên chỉ ra rủi ro có thể hành động, chẳng hạn hàng đợi vượt tuổi tối đa, dung lượng đĩa sắp cạn hoặc connection pool gần bão hòa.
- Dashboard và runbook nên đặt các tín hiệu liên quan cạnh nhau để người trực chuyển từ ảnh hưởng sang nguyên nhân nhanh chóng.
- Không tạo một cảnh báo paging cho mọi metric nội bộ. Hãy cân nhắc mức ảnh hưởng, xu hướng, thời gian còn lại trước khi chạm giới hạn và hành động có thể thực hiện.

Nếu một sự cố lớn làm nhiều tín hiệu con cùng báo động, grouping và inhibition có thể giảm thông báo trùng lặp. Ví dụ, cảnh báo “checkout SLI vi phạm” có thể là cảnh báo chính; các cảnh báo latency ở nhiều instance hoặc lỗi kết nối DB có thể được nhóm theo service và dùng làm thông tin chẩn đoán. Quy tắc suppression cần được thiết kế thận trọng để không che mất sự cố độc lập.

### Liên kết dữ liệu để điều tra nhanh

Hai góc nhìn chỉ kết hợp tốt khi có thể đối chiếu dữ liệu. Nên chuẩn hóa một tập nhãn và định danh chung, chẳng hạn:

- `service`: tên dịch vụ theo danh mục vận hành.
- `environment`: môi trường như production hoặc staging.
- `region`: vùng triển khai hoặc vùng chạy probe.
- `operation`: hành trình, endpoint hoặc thao tác nghiệp vụ.
- `version`: phiên bản ứng dụng hoặc bản phát hành.
- `dependency`: phụ thuộc liên quan khi đo ở bước gọi ra ngoài.
- `probe`: tên phép kiểm tra tổng hợp.
- `trace_id` hoặc `request_id`: định danh để nối log và trace cho một giao dịch cụ thể.

Không đưa ID người dùng, email, token hoặc dữ liệu không giới hạn vào nhãn metric. Nhãn có cardinality cao làm tăng chi phí lưu trữ và có thể gây khó khăn khi truy vấn. Định danh request hoặc trace phù hợp hơn trong log và trace có kiểm soát.

## 6. Ví dụ thực tế: dịch vụ checkout

Giả sử một nền tảng bán hàng có hành trình checkout gồm kiểm tra giỏ hàng, giữ hàng, thanh toán và ghi nhận đơn hàng. Đội vận hành triển khai hai nhóm phép đo.

**Outside-in:** một synthetic transaction chạy từ hai vùng địa lý, kiểm tra điểm vào checkout, dùng tài khoản kiểm thử, tạo một đơn hàng thử có thể hủy và xác nhận trạng thái cuối cùng. RUM thu thập thời gian thao tác checkout và lỗi client của người dùng thật.

**Inside-out:** ứng dụng phát metric số lượt checkout theo trạng thái, thời gian từng bước, lỗi gọi inventory và payment, queue depth của worker, connection pool database; trace nối các bước trong một giao dịch; log ghi mã lỗi và request ID.

Các tình huống có thể xảy ra:

1. **Probe ở một vùng thất bại, vùng khác thành công; metric ứng dụng bình thường.** Điều tra DNS, CDN, routing hoặc kết nối từ vùng đó. Phân đoạn RUM theo khu vực để xác định người dùng thật có cùng bị ảnh hưởng không.
2. **Probe và RUM đều cho thấy checkout chậm; trace cho thấy lời gọi payment chiếm phần lớn thời gian.** Cảnh báo dịch vụ phản ánh SLI độ trễ; trace hỗ trợ xác định phụ thuộc thanh toán là bước chậm.
3. **Queue depth tăng nhưng tuổi job còn thấp, checkout đồng bộ vẫn đạt SLO.** Theo dõi xu hướng và khả năng tiêu thụ; nếu chưa có nguy cơ ảnh hưởng, có thể tạo cảnh báo nội bộ mức thấp hoặc chỉ hiển thị dashboard.
4. **Tỷ lệ checkout thành công giảm, nhưng HTTP 200 vẫn cao.** Kiểm tra sự kiện nghiệp vụ và trạng thái đơn hàng. Có thể ứng dụng đang trả phản hồi thành công trước khi giao dịch được ghi nhận đúng.
5. **CPU một instance tăng và instance bị restart; probe vẫn thành công nhờ cân bằng tải.** Theo dõi sức chứa còn lại, số instance khỏe và khả năng chịu lỗi. Nếu dự phòng sắp cạn, cảnh báo nội bộ cần hành động trước khi SLI suy giảm.

Ví dụ này cho thấy không nên chỉ hỏi “máy chủ có hoạt động không?”. Cần hỏi “người dùng có hoàn thành được giao dịch không?”, sau đó dùng telemetry nội bộ để biết bước nào đang làm kết quả suy giảm.

## 7. Lập danh mục tín hiệu và kiểm tra độ bao phủ

Một danh mục tín hiệu giúp đội vận hành hiểu mỗi phép đo tồn tại để trả lời câu hỏi nào. Với mỗi tín hiệu, hãy ghi:

| Trường | Nội dung cần ghi |
|---|---|
| Tên tín hiệu | Tên dễ nhận biết, gắn với dịch vụ hoặc hành trình |
| Góc nhìn | Outside-in, RUM hoặc inside-out |
| Mục tiêu | Câu hỏi vận hành mà tín hiệu trả lời |
| Nguồn và vị trí | Probe, client, ứng dụng, runtime, nền tảng hoặc phụ thuộc |
| Phạm vi | Service, endpoint, operation, region và môi trường |
| Tần suất/cửa sổ | Chu kỳ probe hoặc cách tổng hợp metric |
| Điều kiện tốt | Kết quả hoặc phạm vi giá trị được xem là bình thường |
| Chủ sở hữu | Đội chịu trách nhiệm khi tín hiệu bất thường |
| Hành động | Dashboard, runbook, truy vấn hoặc bước điều tra |

Sau khi lập danh mục, kiểm tra các câu hỏi sau:

- Mỗi hành trình quan trọng có ít nhất một phép đo xác nhận kết quả đầu cuối không?
- Có vùng, mạng, endpoint hoặc nhóm người dùng quan trọng nào chưa được quan sát không?
- Có tín hiệu nội bộ cho những phụ thuộc có thể làm hỏng hành trình không?
- Có thể nối cảnh báo ngoài với dashboard, log và trace nội bộ không?
- Nếu probe ngừng chạy hoặc telemetry pipeline bị lỗi, đội vận hành có biết rằng chính phép đo đang mất tác dụng không?
- Tài khoản thử, dữ liệu và lưu lượng do synthetic tạo ra có được quản lý an toàn không?
- Các metric có nhãn giới hạn và định nghĩa mẫu số rõ ràng không?

Độ khỏe của hệ thống quan sát cũng cần được theo dõi. Một probe không gửi dữ liệu có thể khiến dashboard trông yên tĩnh dù dịch vụ đang lỗi. Hãy phân biệt “không có lỗi được quan sát” với “không có dữ liệu quan sát”.

## 8. Mẫu mô tả kế hoạch đo lường

Ví dụ YAML dưới đây minh họa cách ghi nhận hai góc nhìn cho một hành trình. Đây là mẫu tài liệu tham khảo, không phải cấu hình bắt buộc của một sản phẩm giám sát cụ thể.

```yaml
service: checkout
journey: place_order
protected_outcome: đơn hàng hợp lệ được ghi nhận đúng một lần

outside_in:
  - name: checkout_synthetic
    method: giao dịch thử có kiểm soát
    vantage_points:
      - region-a
      - region-b
    assertions:
      - endpoint truy cập được
      - giao dịch thử có trạng thái hoàn tất
      - thời gian hoàn tất nằm trong mục tiêu
    owner: commerce-on-call
  - name: checkout_rum
    method: telemetry từ phiên người dùng thật
    dimensions:
      - region
      - client_version
      - operation

inside_out:
  metrics:
    - checkout_requests_total
    - checkout_failures_total
    - checkout_duration_seconds
    - payment_dependency_duration_seconds
    - order_queue_oldest_job_age_seconds
  logs:
    fields:
      - service
      - operation
      - error_code
      - request_id
  traces:
    spans:
      - validate_cart
      - reserve_inventory
      - authorize_payment
      - persist_order

correlation:
  common_dimensions:
    - service
    - environment
    - region
    - version
    - operation
  runbook: runbook-checkout
```

Khi đưa mẫu vào thực tế, hãy xác minh tên metric, nhãn, vùng và đội sở hữu theo hệ thống của tổ chức. Không sao chép nguyên các tên ví dụ thành cấu hình production nếu chúng chưa tồn tại.

## 9. Bài tập thực hành

Chọn một dịch vụ quan trọng mà bạn có thể mô tả, chẳng hạn đăng nhập, thanh toán, tìm kiếm hoặc đồng bộ dữ liệu. Hoàn thành bài tập:

1. Viết một câu mô tả kết quả người dùng cần nhận và điều kiện thành công có thể kiểm chứng.
2. Chọn một phép đo outside-in. Nêu điểm chạy, giao thức hoặc hành trình, tần suất và các điều kiện cần xác nhận.
3. Chọn ba tín hiệu inside-out từ metrics, logs hoặc traces. Với mỗi tín hiệu, ghi câu hỏi điều tra mà nó trả lời.
4. Nêu một tình huống outside-in thất bại nhưng inside-out có thể vẫn bình thường, và cách điều tra.
5. Nêu một tình huống inside-out bất thường nhưng chưa ảnh hưởng người dùng, và tiêu chí quyết định có cần paging không.
6. Viết nội dung cảnh báo có dịch vụ, triệu chứng, phạm vi ảnh hưởng, chủ sở hữu và liên kết tới dashboard hoặc runbook.

Tự kiểm tra bằng cách nhờ một người khác đọc kế hoạch đo. Họ có xác định được người dùng bị ảnh hưởng không? Có biết phép đo nào xác nhận sự cố và tín hiệu nào hỗ trợ tìm nguyên nhân không? Có nhận ra trường hợp phép đo bị mất dữ liệu không? Nếu chưa, hãy làm rõ phạm vi, điều kiện thành công và cách liên kết telemetry.

## Kết luận

Outside-in cho biết dịch vụ có thực sự đáp ứng người dùng và hệ thống tiêu thụ. Inside-out cho biết các thành phần đang xử lý công việc ra sao và nguyên nhân suy giảm có thể nằm ở đâu. Dùng phép đo bên ngoài để xác nhận kết quả và phạm vi ảnh hưởng; dùng telemetry nội bộ để giải thích, phát hiện rủi ro sớm và hướng dẫn hành động. Khi hai góc nhìn được liên kết bằng cùng ngữ cảnh dịch vụ, hành trình và định danh vận hành, cảnh báo sẽ có căn cứ hơn và người trực có thể chuyển từ phát hiện sang xử lý nhanh hơn.
