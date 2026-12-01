# Xác định yêu cầu về độ trễ, khả dụng, thông lượng và độ chính xác

Mục tiêu chất lượng mô tả mức dịch vụ cần đạt để người dùng hoàn thành công việc với độ tin cậy có thể dự đoán. Trong hoạt động **DevOps Reliability Operations – Operational Readiness**, nhóm cần chuyển kỳ vọng như “dịch vụ phải nhanh, ổn định và xử lý đúng” thành các chỉ tiêu đo được về độ trễ, khả dụng, thông lượng và độ chính xác. Những chỉ tiêu này là cơ sở để thiết kế hệ thống, kiểm thử tải, xây dựng dashboard và cảnh báo, lập capacity plan, đồng thời quyết định dịch vụ đã sẵn sàng đưa vào production hay chưa.

Không có một bộ con số phù hợp cho mọi dịch vụ. Một API tra cứu nội bộ, hệ thống thanh toán và nền tảng xử lý dữ liệu có mức ảnh hưởng khi gián đoạn khác nhau. Mục tiêu cần xuất phát từ hành trình người dùng, cam kết nghiệp vụ, rủi ro dữ liệu, mô hình lưu lượng và năng lực kỹ thuật đã kiểm chứng. Nhóm phải nêu rõ cách đo, phạm vi, cửa sổ thời gian và người chịu trách nhiệm cho từng mục tiêu; nếu thiếu các yếu tố đó, con số đặt ra khó dùng để vận hành.

## Bốn khía cạnh chất lượng cần xác định

| Khía cạnh | Câu hỏi chính | Ví dụ chỉ tiêu |
|---|---|---|
| Độ trễ (latency) | Người dùng phải chờ bao lâu để một thao tác hoàn tất? | p95 thời gian phản hồi của API tạo đơn nhỏ hơn 300 ms |
| Khả dụng (availability) | Khi người dùng cần dịch vụ, tỷ lệ yêu cầu hoặc khoảng thời gian dịch vụ hoạt động đạt mức nào? | 99,9% yêu cầu hợp lệ được xử lý thành công trong cửa sổ 30 ngày |
| Thông lượng (throughput) | Dịch vụ hoàn thành được bao nhiêu công việc trong một đơn vị thời gian ở mức chất lượng yêu cầu? | Duy trì 400 giao dịch thành công mỗi giây trong workload đã xác định |
| Độ chính xác (correctness/accuracy) | Kết quả trả về và trạng thái nghiệp vụ có đúng theo quy tắc đã định không? | Ít nhất 99,99% giao dịch được ghi nhận đúng, không mất hoặc tạo trùng giao dịch đã xác nhận |

Bốn khía cạnh có quan hệ với nhau. Khi tải tăng, hàng đợi có thể dài hơn làm latency tăng; nếu vượt timeout, availability giảm. Nếu hệ thống cố tăng throughput bằng cách bỏ qua kiểm tra hoặc xử lý không an toàn, correctness có thể suy giảm. Một dịch vụ có tỷ lệ phản hồi HTTP thành công cao nhưng trả về số dư sai vẫn không đáp ứng chất lượng mà người dùng cần.

Do đó, không nên tối ưu một chỉ tiêu riêng lẻ. Mục tiêu cần được xem xét như một tập hợp phản ánh chất lượng của hành trình nghiệp vụ và các đánh đổi mà tổ chức chấp nhận.

## Phân biệt SLI, SLO và SLA

Ba thuật ngữ này thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

- **SLI (Service Level Indicator):** chỉ số đo lường một khía cạnh chất lượng. Ví dụ: tỷ lệ request hợp lệ được xử lý thành công, p95 latency hoặc tỷ lệ giao dịch khớp với quy tắc nghiệp vụ.
- **SLO (Service Level Objective):** mục tiêu nội bộ đặt ra cho một SLI trong một cửa sổ thời gian. Ví dụ: ít nhất 99,9% request hợp lệ thành công trong 30 ngày.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng hoặc đối tác, có thể kèm điều khoản hỗ trợ, tín dụng dịch vụ hoặc trách nhiệm hợp đồng.

SLO thường được đặt đủ chặt để giúp nhóm phát hiện suy giảm trước khi vi phạm SLA. SLA không tự động trở thành SLO; tổ chức cần xác định cách đo, phạm vi và quy trình xử lý nội bộ tương ứng. Một con số phần trăm không có định nghĩa SLI và cửa sổ đo rõ ràng chưa phải là mục tiêu vận hành hoàn chỉnh.

## Bắt đầu từ hành trình người dùng và mức độ quan trọng

Trước khi chọn con số, hãy xác định dịch vụ đang phục vụ công việc nào và điều gì xảy ra khi công việc đó chậm, thất bại hoặc trả kết quả sai. Cùng một nền tảng có thể chứa nhiều luồng với yêu cầu chất lượng khác nhau:

- Tra cứu danh mục có thể chấp nhận độ trễ cao hơn một chút và có thể dùng cache.
- Tạo đơn hàng cần phản hồi đủ nhanh để người dùng biết giao dịch đã được tiếp nhận.
- Xác nhận thanh toán cần bảo đảm trạng thái không mơ hồ, tránh ghi nhận trùng hoặc báo thành công khi giao dịch chưa được xác nhận.
- Báo cáo tổng hợp có thể chạy nền và hoàn tất trong một khoảng thời gian dài hơn, miễn là dữ liệu đủ mới và kết quả chính xác.

Hãy lập bản đồ các luồng nghiệp vụ, xác định điểm bắt đầu và kết thúc của mỗi thao tác, người dùng bị ảnh hưởng, mức độ quan trọng và dependency liên quan. Sau đó phân loại theo mức tác động, chẳng hạn critical, high, standard hoặc best-effort theo quy ước của tổ chức. Mức phân loại giúp xác định luồng nào cần SLO riêng, mức dự phòng nào cần thiết và phát hiện nào có thể chặn triển khai.

Không nên gán cùng một SLO cho mọi endpoint chỉ vì chúng nằm trong cùng một service. Nếu các thao tác có đặc tính và tác động khác nhau, hãy đo riêng hoặc nhóm chúng theo một hành trình có ý nghĩa. Chỉ số tổng hợp có thể che giấu việc một luồng quan trọng đang suy giảm trong khi nhiều endpoint ít quan trọng vẫn hoạt động tốt.

## Xác định mục tiêu độ trễ

Latency là thời gian từ một mốc bắt đầu đã định nghĩa đến khi người dùng hoặc hệ thống nhận được kết quả cần thiết. Với API đồng bộ, mốc đo thường là lúc gateway hoặc ứng dụng nhận request đến lúc response hoàn tất. Với tác vụ bất đồng bộ, cần đo riêng thời gian xác nhận tiếp nhận và thời gian từ lúc đưa vào hàng đợi đến khi công việc hoàn thành.

### Dùng phân vị thay vì chỉ nhìn số trung bình

Độ trễ thường có phân bố lệch: phần lớn request nhanh nhưng một nhóm nhỏ có thể chậm hơn nhiều. Trung bình có thể che khuất nhóm request chậm đó. Các phân vị thường được dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | Một nửa request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này; thể hiện trải nghiệm điển hình |
| p90 | 90% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này |
| p95 | 95% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này; thường hữu ích để theo dõi phần lớn trải nghiệm |
| p99 | 99% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này; nhạy với nhóm request chậm ở đuôi phân bố |
| Max | Giá trị lớn nhất quan sát được; dễ bị ảnh hưởng bởi một ngoại lệ nhưng hữu ích khi điều tra sự cố |

Ví dụ, p50 là 80 ms nhưng p99 là 2,5 giây cho thấy trải nghiệm thông thường khá nhanh nhưng một nhóm request vẫn phải chờ lâu. Nếu chỉ theo dõi trung bình, nhóm có thể bỏ qua vấn đề ở đuôi phân bố. Cần chọn phân vị phù hợp với lưu lượng và tác động; p99 trên một endpoint rất ít request có thể biến động mạnh do cỡ mẫu nhỏ.

### Định nghĩa rõ phép đo

Một mục tiêu latency phải ghi rõ:

- **Phạm vi:** endpoint, hành trình hoặc loại tác vụ nào được đo.
- **Điểm bắt đầu và kết thúc:** từ gateway, ứng dụng hay thao tác người dùng; kết quả đồng bộ hay hoàn tất nghiệp vụ.
- **Đơn vị:** mili giây hoặc giây.
- **Phân vị và cửa sổ:** ví dụ p95 trong từng cửa sổ 5 phút, tổng hợp đánh giá SLO theo 30 ngày.
- **Điều kiện tải:** workload mix, vùng triển khai, kích thước payload và dependency.
- **Cách xử lý timeout và lỗi:** request timeout phải được ghi nhận là thất bại của chỉ tiêu liên quan, không được âm thầm bỏ khỏi phép đo để làm đẹp latency.

Với tác vụ bất đồng bộ, hai mốc thời gian thường cần theo dõi riêng:

1. **Acknowledgement latency:** thời gian từ lúc gửi yêu cầu đến lúc hệ thống xác nhận đã tiếp nhận an toàn.
2. **Completion latency:** thời gian từ lúc tiếp nhận đến lúc công việc hoàn tất và trạng thái có thể được kiểm tra.

Ví dụ, API nhận yêu cầu xuất báo cáo có thể trả lời trong 100 ms nhưng báo cáo chỉ sẵn sàng sau 4 phút. Nếu chỉ đo thời gian phản hồi API, nhóm chưa đo được trải nghiệm hoàn chỉnh của người dùng.

### Chọn ngưỡng theo nhu cầu thực tế

Ngưỡng latency nên xuất phát từ kỳ vọng của người dùng, các bước tiếp theo trong hành trình và giới hạn của dependency. Ví dụ minh họa cho một API tạo đơn có thể là p95 dưới 300 ms và p99 dưới 800 ms ở tải cao điểm đã xác định. Đây không phải ngưỡng chuẩn chung; nhóm cần kiểm chứng bằng dữ liệu production hoặc thử nghiệm đại diện.

Nếu mục tiêu quá chặt so với lợi ích người dùng, chi phí hạ tầng và độ phức tạp có thể tăng mà không cải thiện trải nghiệm tương ứng. Nếu mục tiêu quá lỏng, người dùng có thể gặp thời gian chờ khó chấp nhận dù hệ thống vẫn được xem là “đạt”.

## Xác định mục tiêu khả dụng

Availability mô tả khả năng người dùng sử dụng được chức năng cần thiết khi họ có nhu cầu. Với dịch vụ dựa trên request, có thể đo bằng tỷ lệ request đủ điều kiện được xử lý thành công. Với một thành phần hoạt động liên tục, có thể đo tỷ lệ thời gian sẵn sàng. Cần chọn mô hình phù hợp với hành vi dịch vụ và không trộn hai cách tính mà không nêu rõ.

### Tỷ lệ thành công theo request

Một định nghĩa thường dùng là:

~~~text
Availability (%) =
  số request hợp lệ được xử lý thành công
  / tổng số request hợp lệ
  × 100
~~~

Nhóm phải định nghĩa thế nào là request hợp lệ và thành công. Ví dụ, một request sai dữ liệu do người dùng gửi có thể không phải lỗi availability của service; một lỗi 5xx, timeout hoặc lỗi nội bộ khiến thao tác không hoàn tất thường là thất bại. Quy tắc phân loại phải được áp dụng nhất quán, tránh loại các request lỗi ra khỏi mẫu số chỉ để tăng tỷ lệ thành công.

### Tỷ lệ thời gian sẵn sàng

Với phép đo theo thời gian:

~~~text
Availability (%) =
  (thời gian đủ điều kiện - thời gian gián đoạn)
  / thời gian đủ điều kiện
  × 100
~~~

Phải ghi rõ cách xác định một khoảng thời gian là gián đoạn: toàn bộ dịch vụ không truy cập được, hay một chức năng quan trọng không thể hoàn tất? Một endpoint có thể trả HTTP 200 nhưng không tạo được giao dịch; vì vậy, kiểm tra tổng hợp (synthetic check) nên xác minh hành trình người dùng hoặc kết quả nghiệp vụ thiết yếu thay vì chỉ kiểm tra cổng mạng.

### Hiểu ý nghĩa của các mức phần trăm

Với cửa sổ giả định 30 ngày liên tục, ngân sách gián đoạn tương ứng xấp xỉ:

| Mục tiêu availability | Thời gian gián đoạn tối đa trong 30 ngày |
|---|---:|
| 99% | 7 giờ 12 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19 giây |

Các giá trị trên là phép quy đổi toán học cho một tháng 30 ngày, không bao gồm cách tính SLA cụ thể, lịch bảo trì hay quy tắc loại trừ của hợp đồng. Khi đánh giá theo request, ngân sách lỗi phụ thuộc vào tổng số request trong cửa sổ và phân bố lưu lượng; một phút cao điểm có thể chứa nhiều request bị ảnh hưởng hơn một phút thấp điểm.

### Phân biệt khả dụng của thành phần và khả dụng của hành trình

Một API có thể hoạt động nhưng người dùng vẫn không hoàn thành được giao dịch vì database, hệ thống định danh hoặc nhà cung cấp thanh toán đang lỗi. Vì vậy, ngoài availability của từng thành phần, cần đo khả năng hoàn tất hành trình quan trọng từ góc nhìn người dùng. Sơ đồ dependency giúp nhóm xác định những thành phần nào nằm trên đường đi bắt buộc và những thành phần nào có thể suy giảm mà không làm mất chức năng cốt lõi.

Đối với một số chức năng, degraded mode là hành vi chấp nhận được. Ví dụ, người dùng có thể xem dữ liệu cache khi dịch vụ phân tích tạm thời không hoạt động, nhưng không thể xác nhận một giao dịch ghi. Nếu chấp nhận chế độ suy giảm, phải mô tả rõ chức năng nào vẫn hoạt động, thông tin nào có thể cũ và cách khôi phục trạng thái đầy đủ.

## Xác định mục tiêu thông lượng

Throughput là lượng công việc dịch vụ hoàn thành trong một đơn vị thời gian. Tùy hệ thống, đơn vị có thể là request thành công/giây, giao dịch/giây, bản ghi/giây, tác vụ/giờ hoặc MB/giây. Cần phân biệt:

- **Offered load:** lượng công việc được gửi đến hệ thống.
- **Accepted rate:** lượng công việc hệ thống chấp nhận để xử lý.
- **Completed throughput:** lượng công việc thực sự hoàn tất thành công.

Nếu hàng đợi tăng liên tục, accepted rate có thể cao nhưng completed throughput thấp hơn offered load. Vì vậy, mục tiêu thông lượng cần gắn với trạng thái hoàn tất và chất lượng, không chỉ số request đã nhận.

Một mục tiêu thông lượng cần nêu:

- Loại công việc và đơn vị đếm.
- Mức tải nền, tải cao điểm, burst và thời gian duy trì.
- Workload mix, payload và concurrency.
- Ngưỡng latency, error rate và correctness phải giữ trong khi đạt thông lượng.
- Mức headroom và hành vi khi một dependency suy giảm.

Ví dụ, “xử lý 400 giao dịch/giây” chưa đầy đủ. Mô tả tốt hơn là: “hoàn tất ít nhất 400 giao dịch hợp lệ/giây trong 60 phút với workload mix đã định nghĩa, p95 latency dưới 300 ms, tỷ lệ lỗi dưới 0,1%, không tăng backlog theo thời gian và kết quả giao dịch đúng theo quy tắc nghiệp vụ”. Các con số chỉ mang tính minh họa và cần được xác nhận bằng thử nghiệm.

### Kiểm chứng thông lượng bền vững

Load test cần tái tạo nhịp tải và thành phần công việc dự kiến. Stress test giúp tìm giới hạn và cách hệ thống suy giảm; spike test kiểm tra khả năng phản ứng với tải tăng nhanh; soak test tìm vấn đề khi tải duy trì lâu như rò rỉ bộ nhớ hoặc cạn connection. Với dịch vụ phụ thuộc nhiều hệ thống, cần kiểm thử cả đường đi qua dependency và giới hạn quota.

Khi thông lượng tăng, theo dõi latency, error rate, CPU, memory, I/O, connection pool, worker pool và queue depth. Điểm bão hòa thường xuất hiện trước khi hệ thống hoàn toàn ngừng hoạt động. Nhóm cần xác định vùng vận hành an toàn, không đặt mục tiêu sát giới hạn tối đa đo được trong một lần thử nghiệm.

Thông lượng còn phụ thuộc vào khả năng mở rộng. Nếu autoscaling mất vài phút để tạo instance, một spike ngắn có thể kết thúc trước khi capacity mới sẵn sàng. Khi đó cần xem xét headroom, queue, rate limit, backpressure hoặc cơ chế ưu tiên công việc quan trọng.

## Xác định mục tiêu độ chính xác và tính đúng đắn

Trong hồ sơ chất lượng dịch vụ, độ chính xác cần được hiểu theo kết quả mà nghiệp vụ yêu cầu. Đây là **tính đúng đắn của kết quả và trạng thái dữ liệu**, không phải độ chính xác của một mô hình học máy trừ khi dịch vụ thực sự có chức năng dự đoán.

Các câu hỏi cần trả lời gồm:

- Response có phản ánh đúng trạng thái và dữ liệu nguồn không?
- Giao dịch có được ghi nhận đầy đủ, đúng một lần theo ngữ nghĩa nghiệp vụ và không tạo trạng thái mâu thuẫn không?
- Phép tính, quy tắc giá, thuế, số dư hoặc phân quyền có được áp dụng đúng không?
- Dữ liệu giữa các thành phần có hội tụ trong thời gian cho phép không?
- Khi retry, timeout hoặc mất kết nối xảy ra, hệ thống có thể xác định giao dịch đã hoàn tất hay chưa?

### Định nghĩa đơn vị và cách xác minh

Độ chính xác phải có mẫu số, điều kiện đúng và cách kiểm chứng. Ví dụ:

~~~text
Tỷ lệ giao dịch đúng (%) =
  số giao dịch được xác minh đúng theo quy tắc nghiệp vụ
  / tổng số giao dịch đủ điều kiện xác minh
  × 100
~~~

Với hệ thống xử lý đơn hàng, nhóm có thể kiểm tra số lượng, giá, thuế, tổng tiền, trạng thái thanh toán và quan hệ giữa đơn hàng với bản ghi kho. Với hệ thống quản lý tồn kho, cần xác định quy tắc cập nhật đồng thời và cách xử lý hai giao dịch cạnh tranh cùng một mặt hàng. Với tác vụ đồng bộ, cần đo tỷ lệ bản ghi được chuyển đầy đủ và độ trễ hội tụ.

Một số lỗi có tác động nghiêm trọng không nên được che bởi tỷ lệ tổng hợp. Mất một giao dịch đã xác nhận hoặc ghi nhận trùng một khoản thanh toán có thể cần ngưỡng bằng không trong phạm vi kiểm soát cụ thể, cùng cơ chế phát hiện và xử lý ngoại lệ. Nhóm cần nêu riêng các bất biến quan trọng và quy trình reconciliation thay vì chỉ dựa vào một phần trăm chung.

### Tách tính đúng đắn khỏi độ mới của dữ liệu

Dữ liệu có thể đúng nhưng chưa mới, hoặc mới nhưng sai. Ví dụ, dashboard hiển thị số liệu đúng của 10 phút trước có thể không đáp ứng nhu cầu theo dõi tồn kho tức thời. Vì vậy, với luồng bất đồng bộ hoặc dữ liệu sao chép, nên đặt thêm mục tiêu freshness:

- Độ trễ từ lúc phát sinh sự kiện đến lúc dữ liệu đích được cập nhật.
- Tỷ lệ bản ghi được đồng bộ trong khoảng thời gian cho phép.
- Thời gian phát hiện và xử lý sai lệch.
- Khả năng đối soát để xác định bản ghi thiếu, trùng hoặc sai.

Correctness và freshness là hai chỉ tiêu riêng, dù chúng thường cùng ảnh hưởng đến chất lượng trải nghiệm.

## Cách xây dựng bộ mục tiêu chất lượng

Một quy trình thực tế có thể đi theo các bước sau:

### 1. Xác định luồng nghiệp vụ quan trọng

Liệt kê hành trình người dùng, loại giao dịch và các dependency bắt buộc. Ghi rõ hậu quả khi thao tác chậm, thất bại hoặc sai. Ưu tiên những luồng ảnh hưởng đến dữ liệu, tiền, quyền truy cập hoặc hoạt động cốt lõi.

### 2. Chọn SLI phù hợp cho từng luồng

Chọn chỉ số đo trực tiếp chất lượng mà người dùng cảm nhận. Ví dụ, đo tỷ lệ tạo đơn thành công thay vì chỉ đo số pod đang chạy; đo thời gian hoàn tất báo cáo thay vì chỉ đo thời gian API nhận yêu cầu; đo tỷ lệ giao dịch đối soát đúng thay vì chỉ đo số HTTP 200.

### 3. Xác định cách đo và cửa sổ thời gian

Ghi rõ nguồn metric, điểm đo, mẫu số, điều kiện loại trừ, phân vị, đơn vị, vùng triển khai và cách xử lý thiếu telemetry. Chọn cửa sổ phù hợp với tốc độ phát hiện vấn đề và chu kỳ nghiệp vụ, chẳng hạn rolling 5 phút cho cảnh báo nhanh và 30 ngày cho SLO tháng.

### 4. Thu thập baseline và hiểu phân bố

Dùng dữ liệu production hiện có, synthetic monitoring, log, trace, kết quả kiểm thử và thông tin từ nhóm nghiệp vụ. Phân tích theo endpoint, vùng, loại người dùng và giờ cao điểm. Kiểm tra các giai đoạn có sự kiện đặc biệt để tránh đặt mục tiêu dựa trên một ngày bình thường duy nhất.

### 5. Đề xuất ngưỡng và xác nhận với các bên liên quan

Product/business owner xác nhận kỳ vọng người dùng và tác động nghiệp vụ; service owner chịu trách nhiệm tổng thể; SRE/operations đánh giá khả năng đo, cảnh báo và vận hành; nhóm phát triển xác nhận khả năng kỹ thuật. Security, data hoặc các nhóm chuyên môn khác tham gia khi luồng có yêu cầu liên quan.

### 6. Kiểm thử mục tiêu trong điều kiện đại diện

Thực hiện load, stress, spike và soak test khi phù hợp. Kiểm thử correctness bằng các trường hợp biên, retry, xử lý đồng thời, timeout và phục hồi. Mục tiêu chưa được kiểm chứng phải được ghi là giả định hoặc rủi ro, không đánh dấu đạt chỉ vì đã có cấu hình.

### 7. Thiết lập dashboard, cảnh báo và người sở hữu

Mỗi SLI/SLO cần có nơi xem, nguồn dữ liệu, người duy trì và hướng dẫn khi vi phạm. Cảnh báo nên phản ánh tác động người dùng hoặc nguy cơ vi phạm SLO, có ngưỡng, thời gian duy trì, tuyến gửi và runbook tương ứng. Tránh tạo cảnh báo chỉ vì một metric tài nguyên dao động nếu không có hành động vận hành rõ ràng.

### 8. Rà soát và cập nhật

Theo dõi mức đạt SLO, error budget, các sự cố và thay đổi workload. Điều chỉnh mục tiêu khi hành vi người dùng, kiến trúc hoặc cam kết nghiệp vụ thay đổi. Mọi thay đổi cần có lý do và lịch sử để tránh việc hạ mục tiêu sau một sự cố mà không giải quyết nguyên nhân.

## Ví dụ: bộ mục tiêu cho dịch vụ xử lý đơn hàng

Giả sử một dịch vụ xử lý đơn hàng phục vụ thao tác tạo đơn và tra cứu trạng thái. Bảng dưới đây là ví dụ minh họa cách viết mục tiêu; các ngưỡng phải được thay bằng số liệu phù hợp với hệ thống thực tế.

| Luồng | Khía cạnh | Mục tiêu minh họa | Cách đo |
|---|---|---|---|
| Tạo đơn | Availability | Ít nhất 99,9% request hợp lệ hoàn tất thành công trong cửa sổ 30 ngày | Request thành công / tổng request hợp lệ tại gateway và đối chiếu sự kiện tạo đơn |
| Tạo đơn | Latency | p95 dưới 300 ms và p99 dưới 800 ms ở tải cao điểm đã định nghĩa | Histogram latency từ lúc gateway nhận đến lúc response xác nhận an toàn |
| Tạo đơn | Throughput | Duy trì 400 giao dịch hoàn tất/giây trong 60 phút với workload mix thử nghiệm | Đếm giao dịch hoàn tất, đồng thời theo dõi queue, lỗi và saturation |
| Tạo đơn | Correctness | Ít nhất 99,99% giao dịch được xác minh đúng; không có giao dịch đã xác nhận bị mất hoặc tạo trùng không được xử lý | Đối soát đơn hàng, thanh toán, tồn kho và sự kiện nghiệp vụ |
| Tra cứu trạng thái | Latency | p95 dưới 200 ms trong điều kiện tải bình thường và cao điểm đã xác định | Histogram latency theo endpoint và vùng |
| Tra cứu trạng thái | Availability | Ít nhất 99,9% request hợp lệ thành công trong cửa sổ 30 ngày | Tỷ lệ request thành công, kiểm tra synthetic theo hành trình |
| Đồng bộ trạng thái | Freshness | 99% cập nhật xuất hiện ở hệ thống đọc trong vòng 30 giây | Thời gian từ sự kiện nguồn đến khi trạng thái đích có thể đọc |

Các mục tiêu này không tự chứng minh dịch vụ sẵn sàng. Nhóm còn phải xác nhận cách đo hoạt động ở production, tải thử nghiệm đại diện, dependency và phương án khi mục tiêu bị vi phạm. Nếu giao dịch có bước xử lý bất đồng bộ, phải phân biệt thời điểm API xác nhận tiếp nhận với thời điểm đơn hàng thực sự hoàn tất.

## Error budget và đánh đổi giữa các mục tiêu

Khi SLO được đặt theo tỷ lệ tốt trong một cửa sổ thời gian, phần còn lại có thể được xem là error budget. Ví dụ, SLO availability 99,9% theo request cho phép tối đa 0,1% request đủ điều kiện thất bại trong cửa sổ đó. Error budget giúp nhóm thảo luận mức độ rủi ro của thay đổi, ưu tiên độ tin cậy hay tốc độ phát hành và quyết định khi nào cần giảm nhịp thay đổi để xử lý nguyên nhân gây lỗi.

Error budget chỉ hữu ích nếu SLI được định nghĩa chính xác và dữ liệu đủ tin cậy. Với dịch vụ có nhiều luồng, một ngân sách tổng hợp có thể che lấp lỗi ở luồng quan trọng. Có thể cần SLO riêng cho hành trình critical và theo dõi error budget tương ứng.

Các mục tiêu cũng có thể xung đột:

- Giảm latency có thể đòi hỏi thêm capacity, cache hoặc giảm bước xử lý; cache có thể làm dữ liệu cũ hơn nếu không có chính sách freshness phù hợp.
- Tăng availability có thể yêu cầu redundancy và failover; hệ thống phân tán có thể phải cân nhắc consistency trong lúc phân vùng mạng.
- Tăng throughput bằng batching có thể cải thiện hiệu suất nhưng kéo dài thời gian hoàn tất từng tác vụ.
- Kiểm tra correctness chặt chẽ có thể tăng latency, nhưng bỏ kiểm tra có thể tạo sai lệch hoặc mất dữ liệu.

Nhóm cần ghi rõ đánh đổi được chấp nhận, lý do nghiệp vụ và biện pháp kiểm soát. Với luồng thanh toán hoặc ghi nhận dữ liệu quan trọng, tính đúng đắn có thể quan trọng hơn việc trả lời nhanh trong vài mili giây. Với luồng đọc nội dung công khai, cache có thể là lựa chọn phù hợp nếu freshness được định nghĩa rõ.

## Đưa mục tiêu chất lượng vào Operational Readiness Review

Trong ORR, mục tiêu chất lượng cần đi kèm bằng chứng rằng hệ thống có thể đo và duy trì chúng. Người rà soát nên xác minh:

- Các luồng quan trọng và SLI/SLO đã được service owner cùng business owner thống nhất.
- Định nghĩa mẫu số, phạm vi, phân vị, cửa sổ thời gian và quy tắc loại trừ đã được ghi lại.
- Dashboard có thể hiển thị latency, availability, throughput, saturation và correctness/freshness ở mức cần thiết.
- Cảnh báo được kiểm thử, gửi đến đúng người trực và có runbook chỉ dẫn hành động.
- Load test chứng minh thông lượng trong workload đại diện mà vẫn giữ latency và error rate trong ngưỡng.
- Kiểm thử lỗi, retry, timeout, failover và phục hồi xác minh trạng thái giao dịch không bị mất hoặc nhân đôi ngoài quy tắc.
- Có quy trình đối soát và xử lý sai lệch dữ liệu; quyền truy cập và lưu giữ dữ liệu đo lường phù hợp.
- Những mục tiêu chưa đạt hoặc chưa có bằng chứng được ghi thành phát hiện với tác động, owner, hạn xử lý và quyết định chấp nhận rủi ro.

Nếu không thể đo một SLI quan trọng, nhóm chưa có cơ sở để chứng minh SLO tương ứng. Nếu thông lượng chỉ đạt trong một bài test ngắn nhưng queue tiếp tục tăng, năng lực bền vững chưa được chứng minh. Nếu API trả thành công nhưng không có cách xác minh kết quả nghiệp vụ, correctness vẫn là một khoảng trống.

Kết quả ORR có thể là Go khi các mục tiêu quan trọng đã được xác minh; Conditional Go khi rủi ro còn lại có biện pháp giảm thiểu, owner, thời hạn và người có thẩm quyền chấp nhận; hoặc No-Go khi thiếu năng lực thiết yếu hay rủi ro vượt ngưỡng chấp nhận. Quyết định cần ghi rõ phiên bản, phạm vi và bằng chứng đã xem xét.

## Những lỗi thường gặp khi đặt mục tiêu

- **Chọn số đẹp mà không có cơ sở:** đặt 99,99% hoặc p95 rất thấp chỉ vì nghe có vẻ tốt, trong khi chưa hiểu tác động và chi phí.
- **Chỉ đo hạ tầng:** CPU thấp hoặc pod khỏe không chứng minh người dùng hoàn tất được công việc.
- **Dùng trung bình cho latency:** che khuất nhóm request chậm ở đuôi phân bố.
- **Đếm request được nhận thay cho công việc hoàn tất:** bỏ qua backlog và tác vụ thất bại sau khi API trả lời.
- **Không định nghĩa mẫu số availability:** loại lỗi hoặc request timeout khỏi phép đo khiến SLI sai lệch.
- **Đồng nhất HTTP 200 với correctness:** response thành công về giao thức có thể chứa trạng thái nghiệp vụ sai.
- **Gộp mọi luồng vào một SLO:** luồng critical bị che bởi lưu lượng lớn từ chức năng ít quan trọng.
- **Không ghi điều kiện tải và cửa sổ:** kết quả kiểm thử hoặc dashboard không thể so sánh đáng tin cậy.
- **Không kiểm tra chất lượng telemetry:** metric thiếu, sai nhãn, lệch thời gian hoặc không bao phủ request lỗi.
- **Không gắn mục tiêu với hành động:** dashboard có số liệu nhưng không có ngưỡng cảnh báo, người trực hoặc runbook.

## Duy trì mục tiêu sau khi đưa vào production

Mục tiêu chất lượng cần được theo dõi liên tục và rà soát khi có thay đổi đáng kể về lưu lượng, hành trình người dùng, kiến trúc, dependency, vùng triển khai hoặc cam kết nghiệp vụ. Sau mỗi đợt cao điểm và sự cố, hãy so sánh SLI thực tế với mục tiêu, xem xét error budget, xác định điểm nghẽn và cập nhật capacity hoặc runbook nếu cần.

Service owner chịu trách nhiệm duy trì bộ mục tiêu và phối hợp với product/business owner khi kỳ vọng thay đổi. SRE/operations duy trì phép đo, dashboard, cảnh báo và quy trình phản ứng; nhóm phát triển xử lý nguyên nhân trong ứng dụng; các nhóm dữ liệu hoặc bảo mật tham gia xác minh tính đúng đắn và yêu cầu liên quan. Quyền sở hữu phải rõ để các chỉ tiêu không trở thành những con số không ai hành động.

Một bộ mục tiêu tốt giúp đội ngũ trả lời được dịch vụ cần nhanh đến mức nào, phải sẵn sàng ra sao, cần hoàn tất bao nhiêu công việc trong điều kiện nào và kết quả phải đúng như thế nào. Khi mỗi mục tiêu có định nghĩa đo lường, bằng chứng kiểm chứng, người sở hữu và cách phản ứng, chúng trở thành tiêu chí thực tế để đánh giá mức sẵn sàng vận hành trước production và duy trì chất lượng sau khi bàn giao.
