# Xác định mô hình lưu lượng, giờ cao điểm và chu kỳ nghiệp vụ

Service profile là hồ sơ mô tả cách một dịch vụ được sử dụng theo thời gian: ai hoặc hệ thống nào tạo yêu cầu, loại công việc nào chiếm phần lớn tải, lưu lượng biến động ra sao, thời điểm nào thường đạt đỉnh và những chu kỳ nghiệp vụ nào làm thay đổi nhu cầu. Trong hoạt động **DevOps Reliability Operations – Operational Readiness**, hồ sơ này giúp nhóm hiểu tải thực tế và dự kiến trước khi quyết định năng lực production, mục tiêu độ tin cậy, cơ chế tự mở rộng, lịch bảo trì và phương án hỗ trợ.

Một con số như “trung bình 100 request mỗi giây” không đủ mô tả tải. Cùng mức trung bình đó, dịch vụ có thể nhận yêu cầu đều trong cả ngày, tăng gấp nhiều lần vào đầu giờ làm việc, hoặc dồn thành một đợt ngắn khi batch job chạy. Các tình huống này tạo ra áp lực rất khác nhau lên CPU, bộ nhớ, database, hàng đợi và các dependency. Vì vậy, service profile cần mô tả cả quy mô, thành phần và nhịp biến động của workload.

## Service profile trả lời những câu hỏi nào?

Một hồ sơ lưu lượng có ích cần trả lời được các câu hỏi sau:

- **Ai tạo tải?** Người dùng cuối, ứng dụng di động, đối tác, dịch vụ nội bộ, scheduler hay hệ thống xử lý dữ liệu?
- **Họ thực hiện công việc gì?** Đọc dữ liệu, tìm kiếm, tạo giao dịch, tải tệp, gửi thông báo, chạy báo cáo hay xử lý nền?
- **Tải có quy mô bao nhiêu?** Request rate, throughput, số phiên hoạt động, số tác vụ đồng thời, kích thước payload và khối lượng dữ liệu.
- **Tải thay đổi khi nào?** Theo phút, giờ, ngày trong tuần, cuối tháng, mùa vụ, thời hạn nghiệp vụ hoặc sự kiện đặc biệt.
- **Điều gì xảy ra khi tải tăng?** Độ trễ, tỷ lệ lỗi, mức sử dụng tài nguyên, hàng đợi và dependency thay đổi ra sao?
- **Nhóm có thể dự báo và kiểm soát tải như thế nào?** Có thể chuẩn bị capacity, điều chỉnh lịch batch, giới hạn tốc độ, mở rộng tự động hoặc thông báo trước cho đội trực hay không?

Service profile kết nối hành vi nghiệp vụ với đặc tính kỹ thuật. Product hoặc business owner giải thích sự kiện và mức độ quan trọng của từng luồng công việc; nhóm phát triển và SRE/operations chuyển thông tin đó thành workload có thể đo, kiểm thử và vận hành.

## Phân biệt các thành phần của mô hình lưu lượng

Không nên dùng một chỉ số duy nhất để đại diện cho tải. Các khái niệm dưới đây bổ sung cho nhau.

| Thành phần | Ý nghĩa | Cách quan sát |
|---|---|---|
| Request rate | Số yêu cầu đến trong một đơn vị thời gian, thường là requests/second (RPS). | Đếm request theo endpoint, loại tác vụ, client hoặc khoảng thời gian |
| Throughput | Lượng công việc dịch vụ hoàn thành trong một đơn vị thời gian; có thể là giao dịch/giây, bản ghi/giây hoặc MB/giây. | Đếm kết quả xử lý thành công, dữ liệu đọc/ghi hoặc tác vụ hoàn tất |
| Concurrency | Số request, phiên hoặc tác vụ đang được xử lý đồng thời. | Số request in-flight, worker đang hoạt động, connection đang mở |
| Latency | Thời gian một thao tác cần để hoàn thành. | Phân vị p50, p95, p99; thời gian xử lý nội bộ và thời gian chờ dependency |
| Payload và kích thước dữ liệu | Lượng dữ liệu mỗi request hoặc mỗi tác vụ phải đọc, ghi hay truyền. | Kích thước request/response, số bản ghi, dung lượng tệp |
| Workload mix | Tỷ trọng của các loại công việc khác nhau. | Tỷ lệ đọc/ghi, tìm kiếm/giao dịch, API đồng bộ/tác vụ nền |
| Burstiness | Mức độ tập trung của yêu cầu trong khoảng thời gian ngắn. | Đỉnh theo giây/phút so với mức nền, độ biến động và tốc độ tăng tải |
| Saturation | Mức tài nguyên hoặc hàng đợi đã tiến gần giới hạn phục vụ. | CPU, memory, connection pool, thread pool, queue depth, I/O và quota |

**Request rate không đồng nghĩa với throughput.** Một request có thể kích hoạt nhiều thao tác nội bộ; ngược lại, một request có thể chỉ được chấp nhận rồi đưa vào hàng đợi để xử lý sau. Khi lập hồ sơ, cần nói rõ đang đo request đến, tác vụ được nhận hay công việc hoàn tất.

**Lưu lượng trung bình không thể hiện đầy đủ tải đồng thời.** Theo định luật Little, trong điều kiện hệ thống ổn định, số công việc trung bình đang ở trong hệ thống xấp xỉ tốc độ đến nhân với thời gian lưu lại trong hệ thống: (L = \lambda W\). Chẳng hạn, nếu có 80 request/giây và mỗi request ở trong hệ thống trung bình 0,25 giây thì số request đang xử lý trung bình xấp xỉ 20. Khi độ trễ tăng, concurrency có thể tăng dù request rate không đổi. Đây là lý do cần theo dõi cả tốc độ đến, thời gian xử lý và số công việc đang chờ.

## Nhận diện các dạng tải cần đưa vào hồ sơ

Một dịch vụ thường có nhiều dạng tải cùng tồn tại. Nhóm cần nhận diện chúng để chọn cách đo và cách kiểm thử phù hợp.

| Dạng tải | Đặc điểm | Ví dụ |
|---|---|---|
| Tải nền (baseline) | Mức sử dụng thường xuyên khi không có sự kiện đặc biệt. | Người dùng tra cứu dữ liệu trong giờ làm việc bình thường |
| Tải cao điểm (peak) | Mức tải cao lặp lại theo khung giờ hoặc chu kỳ nghiệp vụ. | Nhiều người dùng đăng nhập vào đầu ngày hoặc gửi giao dịch trước hạn chốt |
| Tải tăng đột biến (burst/spike) | Tải tăng nhanh trong thời gian ngắn, có thể không kéo dài. | Một chiến dịch gửi thông báo khiến nhiều client gọi API gần như cùng lúc |
| Tải duy trì cao (sustained) | Tải lớn kéo dài đủ lâu để bộc lộ vấn đề nhiệt, bộ nhớ, connection hoặc backlog. | Xử lý dữ liệu liên tục trong nhiều giờ |
| Tải theo lô (batch) | Nhiều tác vụ được kích hoạt theo lịch hoặc theo một đợt dữ liệu. | Tổng hợp báo cáo, đối soát hoặc nhập dữ liệu cuối ngày |
| Tải tăng dần (ramp-up) | Lưu lượng tăng từ từ theo thời gian. | Mở rộng người dùng sau khi triển khai dịch vụ cho một khu vực mới |
| Tải hỗn hợp (mixed) | Nhiều loại request có chi phí tài nguyên khác nhau cùng chạy. | Truy vấn đọc nhanh diễn ra đồng thời với báo cáo nặng và giao dịch ghi |
| Tải khi có lỗi (failure/degraded mode) | Hành vi tải thay đổi khi dependency chậm hoặc lỗi, có thể xuất hiện retry và backlog. | Database phản hồi chậm khiến request chờ lâu và client thử lại |

Đặc biệt, retry có thể khuếch đại sự cố. Khi một dependency chậm, client hoặc service trung gian có thể gửi lại yêu cầu, làm tăng tải đúng lúc năng lực xử lý đã suy giảm. Service profile nên mô tả chính sách timeout, retry, backoff, giới hạn đồng thời và hành vi khi dependency không sẵn sàng, thay vì chỉ ghi nhận tải trong điều kiện bình thường.

## Xác định giờ cao điểm và chu kỳ nghiệp vụ

Giờ cao điểm là khoảng thời gian nhu cầu sử dụng tăng rõ rệt so với mức nền. Tuy nhiên, “giờ cao điểm” không nhất thiết chỉ là một khung giờ cố định. Dịch vụ có thể có nhiều đỉnh theo loại người dùng, khu vực địa lý, chức năng hoặc lịch nghiệp vụ.

### Các chu kỳ thường gặp

- **Trong ngày:** giờ mở cửa, đầu giờ làm việc, giờ nghỉ trưa, cuối ngày, thời điểm hệ thống chạy đồng bộ hoặc batch.
- **Trong tuần:** ngày làm việc so với cuối tuần, ngày đầu tuần, ngày chốt công việc hoặc lịch vận hành của đối tác.
- **Trong tháng:** đầu tháng, ngày trả lương, kỳ lập hóa đơn, ngày đối soát, ngày chốt sổ hoặc hạn thanh toán.
- **Trong quý và năm:** lập báo cáo, kiểm kê, quyết toán, gia hạn hợp đồng, mùa tuyển sinh, mùa mua sắm hoặc các kỳ cao điểm theo ngành.
- **Theo sự kiện:** chiến dịch marketing, ra mắt tính năng, thông báo diện rộng, chương trình khuyến mại, sự kiện trực tiếp hoặc thay đổi chính sách.
- **Theo múi giờ và khu vực:** người dùng ở các vùng khác nhau có thể tạo ra những đỉnh lệch nhau; một dịch vụ toàn cầu có thể có tải nền liên tục và nhiều đỉnh địa phương.

Chu kỳ nghiệp vụ thường giải thích *vì sao* lưu lượng thay đổi. Ví dụ, đợt chốt hóa đơn có thể làm tăng truy vấn đọc, giao dịch ghi và tác vụ xuất tệp; chiến dịch gửi thông báo có thể tạo ra burst ở API nhận thông báo rồi tạo thêm tải ở hàng đợi và dịch vụ gửi tin. Ghi nhận nguyên nhân nghiệp vụ giúp nhóm dự báo sự kiện tương lai và phối hợp lịch vận hành.

Không nên suy ra giờ cao điểm chỉ từ một biểu đồ tổng hợp. Một endpoint đọc có thể đạt đỉnh vào buổi sáng trong khi endpoint ghi đạt đỉnh vào cuối ngày. Một báo cáo nặng chạy ban đêm có thể không làm tăng RPS nhiều nhưng vẫn tiêu thụ CPU, I/O và bộ nhớ đáng kể. Vì vậy, nên phân tích theo luồng nghiệp vụ, endpoint, loại client, khu vực và dependency quan trọng.

### Phân biệt đỉnh lặp lại và sự kiện bất thường

Một đỉnh xuất hiện đều đặn vào ngày chốt tháng có thể là đặc tính bình thường của nghiệp vụ. Một đỉnh đột ngột không có nguyên nhân đã biết có thể là sự cố, bot traffic, lỗi retry hoặc thay đổi hành vi người dùng. Cả hai đều cần được ghi nhận, nhưng cách dự báo và phản ứng khác nhau.

Khi phân loại một đỉnh, hãy kiểm tra:

1. Nó xuất hiện ở những khoảng thời gian nào và có lặp lại không?
2. Những loại request hoặc người dùng nào tạo ra đỉnh đó?
3. Có sự kiện nghiệp vụ, lịch batch, chiến dịch hoặc thay đổi phần mềm trùng thời điểm không?
4. Đỉnh kéo dài bao lâu, tăng nhanh đến mức nào và giảm tải theo cách nào?
5. Nó ảnh hưởng đến latency, error rate, saturation và các dependency ra sao?

## Thu thập dữ liệu để xây dựng service profile

Hồ sơ tốt kết hợp dữ liệu quan sát kỹ thuật với lịch và ngữ cảnh nghiệp vụ. Không nên chỉ dựa vào ước lượng của một cá nhân hoặc một lần kiểm thử.

### Nguồn dữ liệu kỹ thuật

- Metrics từ API gateway, load balancer, service mesh hoặc ứng dụng: request rate, throughput, latency, status code và kích thước payload.
- Metrics tài nguyên: CPU, memory, network, disk I/O, số thread, connection pool, worker và queue depth.
- Logs và traces: loại thao tác, đường đi qua dependency, thời gian chờ, lỗi, retry và fan-out giữa các service.
- Dữ liệu nền tảng: số pod/instance, thời gian scale, giới hạn quota, số kết nối và lịch sử throttling.
- Kết quả kiểm thử: load test, stress test, spike test, soak test và kiểm thử phục hồi.

### Nguồn dữ liệu nghiệp vụ

- Lịch vận hành và lịch chốt nghiệp vụ của các nhóm liên quan.
- Số lượng giao dịch, người dùng hoạt động, phiên sử dụng và tỷ lệ chuyển đổi theo thời gian.
- Kế hoạch chiến dịch, đợt ra mắt, thời hạn hoặc sự kiện đã được phê duyệt.
- Dự báo tăng trưởng người dùng, thị trường, dữ liệu và khối lượng giao dịch.
- Cam kết với đối tác, lịch đồng bộ và giới hạn sử dụng từ hệ thống bên ngoài.

### Chọn khoảng thời gian và độ phân giải phù hợp

Khoảng thời gian thu thập cần đủ dài để quan sát các chu kỳ có ý nghĩa. Dữ liệu vài giờ có thể cho biết đỉnh trong ngày nhưng không thể chứng minh mô hình cuối tuần, cuối tháng hoặc mùa vụ. Với dịch vụ có chu kỳ tháng, cần xem nhiều kỳ chốt; với dịch vụ theo mùa, nên xem các giai đoạn tương ứng của những năm trước nếu dữ liệu còn phù hợp.

Độ phân giải cũng quan trọng. Tổng hợp theo ngày có thể che mất một spike kéo dài vài phút. Tổng hợp theo phút phù hợp để phân tích nhiều đỉnh ngắn, trong khi dữ liệu theo giờ hoặc ngày giúp nhận diện xu hướng dài hạn. Giữ lại dữ liệu có độ phân giải đủ chi tiết theo chính sách lưu trữ và quyền riêng tư của tổ chức.

Khi phân tích, cần kiểm tra khoảng trống telemetry, thay đổi cách instrument, thời gian hệ thống, múi giờ, request bị loại trừ và sự kiện bất thường. Một dashboard chỉ có dữ liệu từ các request thành công có thể khiến nhóm đánh giá thấp tải nếu các request lỗi hoặc bị từ chối không được đếm. Cần hiểu rõ định nghĩa của từng metric trước khi so sánh.

## Cách phân tích và dự báo lưu lượng

Một quy trình thực tế có thể thực hiện theo các bước sau.

### 1. Chọn ranh giới dịch vụ và luồng công việc

Xác định chính xác điểm bắt đầu và kết thúc của phép đo. Ví dụ, request vào API gateway, request được ứng dụng chấp nhận, giao dịch nghiệp vụ hoàn tất và thông điệp được xử lý là những sự kiện khác nhau. Ghi rõ loại request, client, endpoint, dependency và tác vụ nền thuộc phạm vi phân tích.

### 2. Lập đường cơ sở

Tính hoặc quan sát mức nền theo các khoảng thời gian phù hợp. Dùng trung vị và các phân vị để tránh một vài sự kiện bất thường làm sai lệch đại diện; đồng thời giữ lại giá trị cực đại khi cần đánh giá spike. Phân tích riêng ngày làm việc, cuối tuần, khu vực và các nhóm request có chi phí khác nhau.

### 3. Tìm đỉnh và đo đặc điểm của đỉnh

Ghi nhận peak rate, thời lượng, tốc độ tăng, thời gian duy trì, số tác vụ đồng thời và mức tài nguyên. Phân tích cả đỉnh theo giây/phút và đỉnh kéo dài theo giờ. Với mỗi đỉnh, xác định nguyên nhân nghiệp vụ nếu có và xem dependency nào trở thành nút thắt.

### 4. Ghép dữ liệu kỹ thuật với lịch nghiệp vụ

Đối chiếu các biến động với lịch chiến dịch, lịch batch, thời hạn thanh toán, ngày chốt và các sự kiện khác. Trao đổi với product owner và các nhóm liên quan để xác nhận mối liên hệ. Không nên coi sự trùng thời điểm là quan hệ nhân quả nếu chưa có bằng chứng.

### 5. Lập dự báo theo kịch bản

Tạo ít nhất các kịch bản tải nền, cao điểm thường lệ, sự kiện đặc biệt và tăng trưởng dự kiến. Với hệ thống quan trọng, bổ sung kịch bản burst, sustained load, batch overlap và degraded dependency. Nêu giả định về số người dùng, tỷ lệ hoạt động, số thao tác mỗi phiên, request phát sinh từ mỗi thao tác và tỷ lệ retry.

### 6. Kiểm chứng dự báo

So sánh dự báo với dữ liệu quan sát sau mỗi kỳ hoặc sự kiện. Chạy load test với workload mix và nhịp tăng tải gần với profile đã lập. Nếu kết quả sai khác đáng kể, cập nhật giả định và capacity plan. Dự báo là mô hình cần được hiệu chỉnh, không phải cam kết chính xác tuyệt đối.

## Tính toán sơ bộ từ hoạt động nghiệp vụ

Các phép tính đơn giản giúp chuyển dự báo nghiệp vụ thành workload kỹ thuật ban đầu. Chúng chỉ là ước lượng; cần kiểm chứng bằng telemetry và kiểm thử.

**Tốc độ giao dịch trung bình trong một cửa sổ:**

\[
\text{Transactions/s} = \frac{\text{Số giao dịch trong cửa sổ}}{\text{Số giây của cửa sổ}}
\]

Giả sử một dịch vụ nhận 12.000 giao dịch trong giờ cao điểm. Tốc độ trung bình trong giờ đó là:

\[
\frac{12.000}{3.600} \approx 3{,}33\ \text{giao dịch/giây}
\]

Nếu mỗi giao dịch tạo trung bình 5 request đến dịch vụ đang được phân tích, tải request ước tính khoảng 16,7 RPS trước khi tính các request đọc bổ sung, retry hoặc tác vụ nền. Nếu chỉ nhìn 3,33 giao dịch/giây, nhóm có thể đánh giá thấp tải kỹ thuật. Hệ số fan-out thực tế cần đo theo trace hoặc log.

**Ước lượng concurrency:**

\[
\text{Concurrency trung bình} \approx \text{Request rate} \times \text{Latency trung bình (giây)}
\]

Với 16,7 RPS và latency trung bình 0,3 giây, số request đang xử lý trung bình xấp xỉ 5. Khi latency tăng lên 1,2 giây mà request rate giữ nguyên, concurrency ước tính tăng lên khoảng 20. Vì vậy, nhóm cần xem xét cả thời gian chờ và giới hạn worker/connection.

**Ước lượng theo tỷ lệ tăng trưởng:**

Nếu số giao dịch dự kiến tăng theo tỷ lệ (g) trong khoảng thời gian (n), có thể dùng:

\[
V_n = V_0(1+g)^n
\]

Trong đó (V_0) là khối lượng hiện tại và (V_n) là khối lượng dự kiến. Công thức này chỉ phù hợp khi giả định tăng trưởng kép tương đối ổn định. Các sự kiện như chiến dịch, thay đổi giá, mở thị trường hoặc thay đổi quy trình cần được mô hình hóa riêng, không nên ép vào một tỷ lệ tăng trưởng chung.

## Ví dụ: lập profile cho dịch vụ xử lý đơn hàng

Giả sử một dịch vụ xử lý đơn hàng có người dùng hoạt động trong ngày, một đợt tăng giao dịch vào buổi tối và một chiến dịch định kỳ mỗi tháng. Đây là số liệu minh họa để giải thích cách phân tích, không phải dữ liệu của một hệ thống production cụ thể.

| Khía cạnh | Quan sát hoặc giả định minh họa | Ý nghĩa vận hành |
|---|---|---|
| Tải nền | 2.000 giao dịch/giờ trong phần lớn thời gian | Dùng làm mức tham chiếu cho capacity và dashboard |
| Cao điểm hằng ngày | 12.000 giao dịch trong giờ cao điểm buổi tối | Cần đo peak RPS, latency và tài nguyên trong cửa sổ này |
| Thành phần request | Mỗi giao dịch tạo trung bình 5 request nội bộ đến service | Workload kỹ thuật lớn hơn số giao dịch nghiệp vụ |
| Burst chiến dịch | Lưu lượng có thể tăng nhanh trong vài phút | Cần spike test, rate limit, queue và kiểm tra thời gian scale |
| Batch | Báo cáo và đối soát chạy vào cuối ngày | Tránh để batch cạnh tranh tài nguyên với luồng giao dịch quan trọng |
| Degraded mode | Dependency thanh toán chậm làm request chờ và retry | Cần timeout, retry có backoff, giới hạn đồng thời và cảnh báo backlog |

Từ profile này, nhóm không chỉ chạy một bài load test ở 16,7 RPS. Họ cần kiểm thử workload mix thực tế, thời gian tăng tải, thời gian duy trì, sự chồng lấp với batch và hành vi khi dependency chậm. Nếu autoscaling cần vài phút để có thêm instance, một spike tăng trong vài giây có thể gây lỗi trước khi năng lực mới sẵn sàng. Nhóm có thể cần capacity dự phòng, queue, giới hạn tốc độ hoặc cơ chế làm suy giảm có kiểm soát.

## Ghi lại profile thành tài liệu có thể sử dụng

Service profile cần đủ ngắn gọn để đội ngũ tra cứu nhưng đủ chi tiết để phục vụ thiết kế, kiểm thử và vận hành. Một cấu trúc tham khảo:

```yaml
service: order-processing
scope:
  entrypoint: public-order-api
  measured_events:
    - accepted_request
    - completed_order
traffic:
  baseline:
    request_rate_rps: 20
    window: "09:00-17:00 on business days"
  recurring_peak:
    request_rate_rps: 85
    window: "19:00-21:00 local time"
  burst:
    expected_multiplier: 3
    duration: "5 minutes"
workload_mix:
  reads_percent: 60
  writes_percent: 40
business_cycles:
  - event: monthly_reconciliation
    window: "last business day of month"
    impact: "higher writes and batch processing"
assumptions:
  - "Illustrative values; validate against production telemetry"
evidence:
  - "dashboard and trace query"
  - "load test report"
owner: service-team
reviewed_at: "2026-12-01"
```

Các giá trị trong ví dụ trên chỉ minh họa cấu trúc. Khi dùng thực tế, cần ghi đơn vị, múi giờ, cửa sổ đo, nguồn dữ liệu, phiên bản dịch vụ, phạm vi endpoint, độ tin cậy của dự báo và người duy trì. Không sao chép các số liệu minh họa vào hồ sơ production.

Một profile hữu ích nên phân biệt rõ ba loại thông tin:

- **Observed:** điều đã đo được trong dữ liệu lịch sử, kèm thời gian và nguồn.
- **Expected/forecast:** điều dự kiến trong tương lai, kèm giả định và phương pháp dự báo.
- **Tested:** mức tải và điều kiện đã được kiểm thử, kèm kết quả cùng giới hạn.

Ba loại này không thể thay thế lẫn nhau. Lưu lượng từng quan sát được không tự chứng minh hệ thống chịu được tải đó trong mọi điều kiện; tải dự báo chưa chắc đã xuất hiện; và bài kiểm thử không chứng minh production có cùng workload mix hoặc dependency.

## Dùng service profile trong Operational Readiness

Hồ sơ lưu lượng chỉ có giá trị khi được đưa vào các quyết định vận hành cụ thể.

### Capacity và khả năng mở rộng

Nhóm dùng baseline, peak, burst, sustained load và tăng trưởng dự kiến để lập capacity plan. Cần kiểm tra giới hạn CPU, memory, connection pool, worker, storage, network, quota và năng lực dependency. Xác định headroom phù hợp với mức độ quan trọng của dịch vụ và thời gian cần để mở rộng. Không lấy peak lịch sử làm giới hạn capacity nếu chưa xét đến tăng trưởng và sự kiện bất thường.

### SLI, SLO và cảnh báo

Service profile giúp xác định cửa sổ tải và luồng nghiệp vụ quan trọng cần theo dõi. Dashboard nên thể hiện request rate, throughput, latency theo phân vị, error rate và saturation theo endpoint hoặc workload. Cảnh báo cần phân biệt một đỉnh lưu lượng bình thường với tình trạng người dùng bị ảnh hưởng, chẳng hạn latency vượt SLO, tỷ lệ lỗi tăng hoặc backlog không giảm. Một cảnh báo chỉ dựa trên CPU cao có thể gây nhiễu nếu CPU cao là bình thường trong batch đã được lập lịch.

### Autoscaling, queue và giới hạn tốc độ

Để cấu hình autoscaling, nhóm cần biết tín hiệu tải nào phản ánh đúng nhu cầu: CPU, request rate, số request đang chờ, queue depth hay độ trễ. Cần đo thời gian khởi động instance và thời gian scale-out để biết hệ thống có theo kịp burst hay không. Với workload nền, queue có thể hấp thụ dao động; nhưng cần có giới hạn queue, chính sách backpressure, dead-letter handling và cảnh báo backlog. Rate limit và quota bảo vệ dịch vụ khỏi tải vượt khả năng, đồng thời cần có quy tắc ưu tiên luồng nghiệp vụ quan trọng.

### Lịch batch, bảo trì và phát hành

Đối chiếu chu kỳ nghiệp vụ với lịch batch, backup, báo cáo, bảo trì và phát hành. Tránh chồng nhiều công việc nặng vào một cửa sổ cao điểm. Nếu không thể tránh, hãy kiểm thử cạnh tranh tài nguyên và xác định cách giảm tải hoặc hoãn tác vụ. Lịch freeze hoặc hạn chế thay đổi có thể cần áp dụng trước các mốc nghiệp vụ quan trọng theo chính sách của tổ chức.

### On-call và ứng phó sự cố

Đội trực cần biết những đỉnh nào là bình thường, đỉnh nào cần điều tra, batch nào đang chạy và ai có thể xác nhận sự kiện nghiệp vụ. Runbook nên chỉ rõ dashboard cần mở, cách phân biệt traffic spike với retry storm, cách kiểm tra queue backlog, khi nào bật rate limit hoặc tạm dừng tác vụ nền, và khi nào chuyển cấp cho owner của dependency. Lịch trực cần tính đến các kỳ nghiệp vụ đã biết nếu chúng làm tăng rủi ro hoặc khối lượng hỗ trợ.

## Những sai lầm thường gặp khi lập profile

- **Chỉ dùng số trung bình:** bỏ qua peak, burst, concurrency và workload có chi phí cao.
- **Chỉ xem tổng RPS:** không phân biệt endpoint, loại request, người dùng, khu vực hoặc tỷ lệ đọc/ghi.
- **Không đưa batch vào mô hình:** tác vụ theo lịch có thể tiêu thụ nhiều tài nguyên dù request rate bên ngoài thấp.
- **Không ghi múi giờ và cửa sổ đo:** làm sai lệch phân tích khi so sánh dữ liệu giữa khu vực hoặc hệ thống.
- **Dùng dữ liệu quá ngắn:** bỏ qua chu kỳ tuần, tháng, quý hoặc mùa vụ.
- **Coi dự báo là dữ liệu thực tế:** không ghi giả định, mức bất định và nguồn xác nhận.
- **Bỏ qua retry và dependency:** đánh giá thấp tải khuếch đại khi hệ thống suy giảm.
- **Không cập nhật sau thay đổi:** hành vi người dùng, chiến dịch, kiến trúc và workload mix có thể thay đổi theo thời gian.
- **Dùng dữ liệu cá nhân vượt mục đích:** thu thập thông tin nhận dạng không cần thiết hoặc giữ dữ liệu chi tiết lâu hơn chính sách cho phép.

Khi sử dụng logs hoặc dữ liệu hành vi, chỉ thu thập những trường cần cho phân tích tải, áp dụng quyền truy cập và thời hạn lưu giữ phù hợp. Có thể tổng hợp theo endpoint, loại client hoặc khoảng thời gian thay vì lưu nội dung request hay thông tin nhận dạng người dùng nếu những dữ liệu đó không cần thiết.

## Duy trì và rà soát lại service profile

Service profile là tài liệu sống. Nên rà soát theo chu kỳ phù hợp với mức độ quan trọng của dịch vụ và sau các thay đổi như ra mắt tính năng, mở rộng khu vực, thay đổi kiến trúc, tăng trưởng người dùng, chiến dịch lớn, thay đổi lịch batch hoặc sự cố do tải. Sau mỗi kỳ cao điểm, hãy so sánh dự báo với thực tế, xác định sai lệch và cập nhật profile.

Các tín hiệu cho thấy profile cần được xem xét lại gồm peak mới vượt dự báo, workload mix thay đổi, latency hoặc saturation tăng dù request rate ổn định, queue thường xuyên tồn đọng, autoscaling không theo kịp tải hoặc các nhóm nghiệp vụ thay đổi lịch. Owner của dịch vụ cần xác định ai duy trì dữ liệu, ai xác nhận lịch nghiệp vụ và ai phê duyệt thay đổi giả định.

Trước một đợt triển khai production quan trọng, nhóm nên có thể chỉ ra mức tải nền và tải cao điểm đã quan sát, các chu kỳ nghiệp vụ sắp tới, kịch bản tăng đột biến, dependency có thể trở thành nút thắt, kết quả kiểm thử tương ứng và giới hạn còn chưa được xác minh. Khi những thông tin này được ghi rõ và cập nhật, service profile trở thành đầu vào đáng tin cậy cho capacity planning, SLO, cảnh báo, runbook và quyết định sẵn sàng vận hành.
