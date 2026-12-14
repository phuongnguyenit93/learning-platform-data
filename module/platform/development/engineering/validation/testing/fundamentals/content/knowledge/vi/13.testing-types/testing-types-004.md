# Kiểm thử hiệu năng và các câu hỏi về tốc độ, tải, tài nguyên

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích kiểm thử hiệu năng và phân biệt nó với việc chỉ đo thời gian phản hồi; (2) chuyển yêu cầu tốc độ, tải và tài nguyên thành mục tiêu có thể đo; (3) hiểu latency, percentile, throughput, concurrency, error rate và saturation; (4) phân biệt load, stress, spike, endurance, scalability và volume testing; (5) xây dựng mô hình tải gần với cách người dùng và hệ thống thực sự hoạt động; (6) chuẩn bị môi trường, dữ liệu và công cụ đo phù hợp; (7) phân tích kết quả để tìm bottleneck thay vì chỉ nhìn một con số; và (8) lập báo cáo, đánh giá rủi ro và đề xuất hành động dựa trên bằng chứng.

Bài thuộc chương **Các loại kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một câu hỏi quan trọng: **Hệ thống có đáp ứng thời gian phản hồi, lưu lượng xử lý và giới hạn tài nguyên trong điều kiện sử dụng dự kiến, cũng như khi tải thay đổi hay không?**

## 1. Kiểm thử hiệu năng là gì?

**Kiểm thử hiệu năng (performance testing)** đánh giá tốc độ phản hồi, khả năng xử lý công việc, mức sử dụng tài nguyên, độ ổn định và khả năng mở rộng của một hệ thống trong các điều kiện được xác định.

Hiệu năng không chỉ là “trang tải nhanh”. Một hệ thống có thể trả phản hồi nhanh nhưng xử lý sai giao dịch; có thể đạt throughput cao nhưng độ trễ của một nhóm người dùng rất lớn; có thể chạy tốt trong vài phút nhưng suy giảm sau nhiều giờ; hoặc có thể đáp ứng tải hiện tại nhưng hết tài nguyên khi số người dùng tăng.

Vì vậy, kiểm thử hiệu năng cần xem xét đồng thời:

- **Thời gian phản hồi (response time/latency):** người dùng hoặc hệ thống gọi phải chờ bao lâu?
- **Thông lượng (throughput):** hệ thống xử lý được bao nhiêu request, transaction hoặc tác vụ trong một đơn vị thời gian?
- **Tải và đồng thời (load/concurrency):** có bao nhiêu công việc đang đến hoặc được xử lý cùng lúc?
- **Tài nguyên (resource utilization):** CPU, memory, disk, network, database connection, thread, queue được sử dụng thế nào?
- **Độ ổn định (stability):** hiệu năng có giữ được qua thời gian dài không?
- **Khả năng mở rộng (scalability):** khi tăng tài nguyên hoặc tăng tải, hệ thống thay đổi ra sao?
- **Chất lượng dưới tải:** tỷ lệ lỗi, timeout, dữ liệu sai hoặc giao dịch không hoàn tất có tăng không?

Một kết quả performance test chỉ có ý nghĩa khi gắn với **mô hình tải, môi trường, dữ liệu, cấu hình và tiêu chí chấp nhận cụ thể**.

### 1.1. Phân biệt performance testing với load testing

Performance testing là nhóm hoạt động rộng. **Load testing** là một loại kiểm thử hiệu năng, tập trung đánh giá hệ thống dưới mức tải dự kiến hoặc các mức tải đại diện.

Ví dụ:
- Kiểm tra API tìm kiếm có đáp ứng p95 dưới 500 ms ở 300 request/giây là một bài kiểm thử hiệu năng với workload mục tiêu.
- Tăng tải từ 100 lên 300 người dùng đồng thời để kiểm tra hệ thống có đáp ứng nhu cầu thường gặp là load test.
- Tiếp tục tăng tải vượt mức thiết kế để tìm giới hạn là stress test.

Không nên dùng từ load test để gọi mọi hoạt động đo tốc độ. Hãy nói rõ loại test, tải và câu hỏi cần trả lời.

### 1.2. Hiệu năng là thuộc tính của cả hành trình

Người dùng bấm “Tìm chuyến bay” và chờ kết quả. Thời gian họ cảm nhận có thể gồm:

1. Trình duyệt gửi request.
2. DNS, TLS và kết nối mạng.
3. Gateway xác thực và định tuyến.
4. Backend xử lý nghiệp vụ.
5. Database truy vấn.
6. Dịch vụ tìm kiếm hoặc đối tác phản hồi.
7. Backend tổng hợp kết quả.
8. Trình duyệt nhận và hiển thị nội dung.

Nếu chỉ đo thời gian một hàm backend, ta chưa đo toàn bộ trải nghiệm người dùng. Ngược lại, nếu chỉ đo browser end-to-end, ta có thể biết chậm nhưng khó xác định thành phần nào gây chậm. Cần chọn điểm đo theo câu hỏi và có trace/metric để nối các tầng.

## 2. Chuyển yêu cầu hiệu năng thành tiêu chí đo được

Một yêu cầu như “hệ thống phải nhanh khi nhiều người dùng” chưa đủ để thiết kế test. Cần làm rõ **hành động nào, tải nào, điều kiện nào, đo ở đâu và ngưỡng nào được chấp nhận**.

### 2.1. Cấu trúc của một tiêu chí hiệu năng

Một tiêu chí tốt thường nêu:

- **Đối tượng:** API, trang, tác vụ nền hay toàn hành trình?
- **Điều kiện tải:** request rate, số user đồng thời, dữ liệu và phân bố thao tác?
- **Chỉ số:** latency, throughput, error rate, CPU, memory hoặc queue lag?
- **Ngưỡng:** mục tiêu, giới hạn và percentile cần đạt?
- **Cửa sổ đo:** warm-up, steady state và thời gian quan sát?
- **Môi trường:** cấu hình ứng dụng, database, network và dependency?
- **Điều kiện chất lượng:** giao dịch có phải hoàn tất đúng và không mất dữ liệu?

Ví dụ yêu cầu có thể được làm rõ thành:

> Trong môi trường staging có cấu hình gần production, khi workload hỗn hợp tạo ra 200 request/giây trong 20 phút ổn định, API tra cứu đơn phải đạt p95 không quá 400 ms và p99 không quá 900 ms; tỷ lệ lỗi ngoài các phản hồi nghiệp vụ dự kiến dưới 0,5%; không có giao dịch bị mất hoặc tạo trùng; CPU ứng dụng không duy trì trên ngưỡng vận hành đã thống nhất.

Các con số là ví dụ minh họa, không phải chuẩn chung. Ngưỡng thực tế phải đến từ nhu cầu người dùng, SLO, năng lực hạ tầng và tác động kinh doanh.

### 2.2. Phân biệt SLA, SLO và ngưỡng test

- **SLA (Service Level Agreement):** cam kết dịch vụ giữa nhà cung cấp và khách hàng, có thể kèm hệ quả nếu không đạt.
- **SLO (Service Level Objective):** mục tiêu chất lượng dịch vụ mà đội vận hành hướng tới, ví dụ tỷ lệ request thành công hoặc latency trong một cửa sổ.
- **SLI (Service Level Indicator):** chỉ số đo thực tế dùng để đánh giá SLO, ví dụ tỷ lệ request hoàn tất trong 500 ms.
- **Performance test threshold:** ngưỡng dùng trong một bài kiểm thử cụ thể để đánh giá kết quả dưới workload và môi trường đã định nghĩa.

Không nên lấy SLA production rồi áp nguyên xi vào một môi trường test có cấu hình khác mà không giải thích. Cũng không nên đặt ngưỡng test tùy ý để dễ pass. Phải nêu mối quan hệ giữa tiêu chí test, mục tiêu dịch vụ và giới hạn môi trường.

### 2.3. Tiêu chí phải gắn với kết quả nghiệp vụ

Một API có thể trả HTTP 200 rất nhanh nhưng không tạo đơn. Nếu chỉ đo latency và throughput, nhóm có thể kết luận sai rằng hiệu năng tốt.

Với tác vụ tạo đơn, cần đo:
- thời gian từ request đến phản hồi;
- thời gian đến khi trạng thái đơn đạt trạng thái cuối theo quy trình;
- số đơn tạo thành công;
- tỷ lệ lỗi nghiệp vụ và lỗi kỹ thuật;
- số giao dịch trùng hoặc mất;
- độ trễ hàng đợi và thời gian xử lý nền.

Hiệu năng phải được đánh giá cùng tính đúng đắn của hành vi. Không tối ưu tốc độ bằng cách bỏ validation, bỏ ghi dữ liệu hoặc trả kết quả thành công trước khi hệ thống có thể bảo đảm điều đã hứa.

## 3. Những chỉ số hiệu năng cơ bản

### 3.1. Latency và response time

**Latency** thường chỉ độ trễ của một thao tác hoặc một phần đường đi. **Response time** là khoảng thời gian từ lúc gửi request đến khi nhận được response theo điểm đo đã định nghĩa.

Cần thống nhất:
- bắt đầu đo tại client, gateway hay server?
- kết thúc khi nhận byte đầu tiên, toàn bộ response hay khi UI hiển thị xong?
- có bao gồm DNS/TLS/network không?
- có tính thời gian xử lý bất đồng bộ sau response không?

Ví dụ API trả 202 Accepted sau 80 ms nhưng job hoàn tất sau 4 giây. Response time của request là 80 ms; end-to-end completion time của tác vụ là 4 giây. Cả hai đều có thể quan trọng, nhưng đo hai câu hỏi khác nhau.

### 3.2. Average và percentile

Trung bình (mean) hữu ích để xem xu hướng tổng quát, nhưng có thể che khuất các request chậm ở đuôi phân phối.

Giả sử 100 request có:
- 90 request mất 100 ms;
- 9 request mất 400 ms;
- 1 request mất 5.000 ms.

Trung bình là:

\[
\frac{90(100)+9(400)+1(5000)}{100}=185\text{ ms}
\]

185 ms nghe có vẻ tốt, nhưng một người dùng trong nhóm đã phải chờ 5 giây. Vì vậy thường xem thêm percentile:

- **p50:** 50% request có latency không vượt quá giá trị này; gần median.
- **p90:** 90% request không vượt quá giá trị này.
- **p95:** 95% request không vượt quá giá trị này.
- **p99:** 99% request không vượt quá giá trị này.

Nếu p95 = 400 ms, điều đó có nghĩa khoảng 95% quan sát nằm ở hoặc dưới 400 ms trong mẫu và cửa sổ đo; khoảng 5% còn lại chậm hơn. Đây không phải cam kết rằng mọi request đều dưới 400 ms.

Percentile phụ thuộc kích thước mẫu, phân bố tải và cách thu thập. p99 từ 100 request chỉ dựa trên rất ít quan sát ở phần đuôi nên không ổn định; cần đủ mẫu và nhiều lần chạy để diễn giải đáng tin.

### 3.3. Throughput

**Throughput** là lượng công việc hoàn thành trong một đơn vị thời gian, ví dụ:
- request/giây (RPS);
- transaction/giây (TPS);
- message/giây;
- tác vụ hoàn tất/phút;
- MB/giây đối với truyền dữ liệu.

Phải phân biệt:
- request được gửi;
- request được server nhận;
- request được phản hồi;
- transaction thực sự hoàn tất thành công.

Nếu client gửi 1.000 request/giây nhưng chỉ 700 transaction hoàn tất đúng, throughput thành công không phải 1.000 transaction/giây.

### 3.4. Concurrency và arrival rate

- **Concurrency:** số request, session hoặc công việc đang hoạt động đồng thời tại một thời điểm.
- **Arrival rate:** tốc độ công việc mới đến hệ thống, ví dụ 200 request/giây.
- **Virtual users (VU):** người dùng ảo mô phỏng các phiên tương tác.
- **Think time:** thời gian người dùng tạm dừng giữa các hành động, ví dụ đọc trang hoặc điền biểu mẫu.

Số VU không đồng nghĩa trực tiếp với RPS. Một người dùng ảo có thể gửi nhiều request trong một hành trình, hoặc chờ lâu giữa hai thao tác. Mô hình tải cần nêu rõ cách sinh request.

### 3.5. Error rate và tỷ lệ hoàn tất

Tỷ lệ lỗi cần được định nghĩa theo mục tiêu. Không phải mọi HTTP 4xx đều là lỗi hệ thống: một request thiếu quyền có thể được từ chối đúng theo nghiệp vụ. Ngược lại, HTTP 200 có thể chứa kết quả thất bại ở tầng domain.

Có thể theo dõi riêng:
- lỗi kỹ thuật: 5xx, timeout, connection reset;
- lỗi phụ thuộc: provider unavailable, database timeout;
- lỗi nghiệp vụ: thanh toán bị từ chối, coupon không hợp lệ;
- lỗi dữ liệu: giao dịch mất, trùng hoặc sai trạng thái;
- request bị client hủy.

Báo cáo phải nói rõ mẫu số, bộ lọc và loại lỗi được tính. Nếu trộn lỗi validation hợp lệ với lỗi server, error rate có thể gây hiểu nhầm.

### 3.6. Resource utilization và saturation

**Resource utilization** đo mức sử dụng tài nguyên:
- CPU utilization;
- memory và heap;
- garbage collection;
- disk I/O, IOPS và disk latency;
- network bandwidth, packet loss và connection;
- database connection pool;
- thread pool, worker pool;
- queue depth và queue lag.

**Saturation** là mức một tài nguyên hoặc thành phần gần hết khả năng phục vụ, khiến công việc phải chờ hoặc bị từ chối. CPU chưa đạt 100% không có nghĩa hệ thống chưa bão hòa: connection pool có thể cạn, thread pool bị nghẽn hoặc database lock có thể làm request chờ lâu.

Cần đo cả mức sử dụng và dấu hiệu chờ/bão hòa, không chỉ một phần trăm CPU.

## 4. Hiểu mối quan hệ giữa latency, throughput và concurrency

Ba chỉ số này liên quan nhau nhưng không thể thay thế cho nhau.

- Tăng concurrency có thể tăng throughput lúc đầu vì tận dụng thêm tài nguyên.
- Khi một thành phần đạt giới hạn, request bắt đầu xếp hàng và latency tăng.
- Nếu tiếp tục tăng tải, throughput có thể đi ngang hoặc giảm, error rate tăng.
- Giảm latency ở một service chưa chắc cải thiện toàn hành trình nếu bottleneck nằm ở database hoặc dịch vụ ngoài.

### 4.1. Định luật Little

Trong hệ thống ổn định, một quan hệ hữu ích là định luật Little:

\[
L=\lambda W
\]

Trong đó:
- \(L\): số công việc trung bình đang ở trong hệ thống (có thể hiểu là concurrency trung bình);
- \(\lambda\): tốc độ công việc hoàn tất/đến hệ thống trong điều kiện ổn định;
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống xử lý trung bình 50 request/giây và thời gian một request ở trong hệ thống trung bình 0,4 giây:

\[
L=50\times0{,}4=20
\]

Trung bình có khoảng 20 request đang ở trong hệ thống. Công thức hữu ích để kiểm tra tính hợp lý của số liệu, nhưng giả định hệ thống ở trạng thái ổn định và các đại lượng được định nghĩa nhất quán. Không dùng nó để suy ra trực tiếp giới hạn tối đa của hệ thống.

### 4.2. Minh họa điểm bão hòa

<text>Ví dụ xu hướng khi tăng tải: throughput tăng rồi đạt trần, trong khi latency tăng mạnh sau điểm bão hòa.</text>

~~~mermaid
flowchart LR
  A["Tải thấp"] --> B["Throughput tăng"]
  B --> C["Tài nguyên gần ngưỡng"]
  C --> D["Queue và latency tăng"]
  D --> E["Bão hòa: lỗi/timeout tăng"]
~~~

Trong một hệ thống cụ thể, điểm bão hòa có thể đến từ CPU, database, lock, connection pool, network, dịch vụ ngoài hoặc giới hạn cấu hình. Cần dùng metric và trace để xác định.

## 5. Các loại kiểm thử hiệu năng

Tên gọi có thể khác nhau giữa tổ chức và công cụ. Điều quan trọng là mô tả câu hỏi, workload và tiêu chí của bài test.

### 5.1. Load testing – kiểm thử tải

Mục tiêu: xác minh hệ thống đáp ứng tải dự kiến hoặc tải thông thường đã xác định.

Ví dụ:
- 300 người dùng hoạt động theo hành trình tìm kiếm và đặt lịch;
- 150 request/giây cho API tra cứu;
- hỗn hợp 70% đọc, 20% cập nhật, 10% tạo giao dịch.

Câu hỏi:
- Latency và throughput có đạt mục tiêu?
- Tỷ lệ lỗi có nằm trong giới hạn?
- Tài nguyên có còn dư địa?
- Có lỗi dữ liệu hoặc giao dịch trùng dưới tải không?

### 5.2. Stress testing – kiểm thử sức chịu đựng vượt mức

Mục tiêu: tăng tải vượt mức thiết kế hoặc năng lực dự kiến để tìm điểm giới hạn, cách hệ thống suy giảm và khả năng phục hồi.

Câu hỏi:
- Khi quá tải, hệ thống từ chối có kiểm soát hay sập toàn bộ?
- Có bảo vệ dữ liệu và tính toàn vẹn giao dịch không?
- Hàng đợi có tăng vô hạn?
- Có thể phục hồi sau khi tải giảm?
- Cảnh báo và cơ chế backpressure có hoạt động?

Stress test cần môi trường và giới hạn an toàn rõ ràng. Không thực hiện trên production hoặc dịch vụ bên thứ ba nếu chưa có phê duyệt, kiểm soát tải và kế hoạch dừng.

### 5.3. Spike testing – kiểm thử tăng tải đột biến

Mục tiêu: đánh giá phản ứng khi tải tăng hoặc giảm rất nhanh.

Ví dụ:
- chiến dịch mở bán khiến traffic tăng gấp nhiều lần trong vài phút;
- thông báo push tạo nhiều request đồng thời;
- một batch job gửi message dồn vào queue.

Quan sát:
- autoscaling có theo kịp không?
- queue có tích tụ và xử lý hết sau spike không?
- rate limiting và retry có khuếch đại tải không?
- latency và error rate hồi phục bao lâu?

### 5.4. Endurance/soak testing – kiểm thử tải kéo dài

Mục tiêu: phát hiện suy giảm theo thời gian dưới tải ổn định hoặc biến động nhẹ.

Có thể phát hiện:
- memory leak;
- connection không được giải phóng;
- queue backlog tích tụ;
- log hoặc cache tăng không giới hạn;
- garbage collection ngày càng nặng;
- token/session hoặc tài nguyên hết hạn không được dọn.

Một test ngắn vài phút có thể không phát hiện vấn đề chỉ xuất hiện sau nhiều giờ. Thời gian chạy cần dựa trên rủi ro và chu kỳ hoạt động của hệ thống.

### 5.5. Scalability testing – kiểm thử khả năng mở rộng

Mục tiêu: đánh giá hệ thống phản ứng khi tăng tài nguyên hoặc thay đổi quy mô tải.

- **Vertical scaling:** tăng CPU/RAM hoặc năng lực một node.
- **Horizontal scaling:** tăng số instance/worker/node.
- Đo throughput và latency khi tăng tài nguyên.
- Kiểm tra shared database, cache, lock hoặc dependency có trở thành bottleneck mới không.

Mở rộng gấp đôi số instance không đảm bảo throughput tăng gấp đôi. Nếu database là điểm nghẽn, thêm application server có thể chỉ làm nhiều request hơn cùng tranh chấp database.

### 5.6. Volume testing – kiểm thử khối lượng dữ liệu

Mục tiêu: đánh giá hiệu năng khi dữ liệu tăng lớn, ví dụ:
- bảng có hàng chục triệu bản ghi;
- một tài khoản có lịch sử giao dịch dài;
- báo cáo tổng hợp trên dữ liệu nhiều tháng;
- tìm kiếm với index lớn hoặc phân bố dữ liệu lệch.

Volume test tập trung vào quy mô dữ liệu, query plan, index, storage và thời gian xử lý. Nó có thể kết hợp load test nếu cần đánh giá nhiều người dùng truy vấn tập dữ liệu lớn cùng lúc.

### 5.7. Capacity testing – kiểm thử năng lực tối đa có thể đáp ứng mục tiêu

Mục tiêu: xác định mức tải tối đa hệ thống có thể duy trì trong khi vẫn đạt tiêu chí đã định.

Kết quả có thể giúp:
- lập kế hoạch hạ tầng;
- đặt giới hạn concurrency hoặc rate limit;
- dự báo tăng trưởng;
- quyết định khi nào cần scale;
- xác định margin an toàn.

Capacity không phải con số duy nhất vĩnh viễn. Nó phụ thuộc workload, dữ liệu, cấu hình, dependency và tiêu chí latency/error đã chọn.

### 5.8. Baseline và comparative testing

- **Baseline testing:** đo hiệu năng trong một cấu hình/workload xác định để làm mốc.
- **Comparative testing:** so sánh hai build, hai cấu hình hoặc hai kiến trúc trong điều kiện tương đương.

Ví dụ sau khi tối ưu query, so sánh p95, throughput, CPU và database I/O giữa build trước/sau với cùng dữ liệu và workload. Không kết luận cải thiện chỉ từ một lần chạy nếu môi trường hoặc traffic khác nhau đáng kể.

### 5.9. Bảng phân biệt nhanh

| Loại test | Câu hỏi chính | Đặc điểm tải |
|---|---|---|
| Load | Hệ thống chịu được tải dự kiến không? | Mức tải mục tiêu |
| Stress | Hệ thống suy giảm và phục hồi ra sao khi quá tải? | Tăng vượt thiết kế |
| Spike | Hệ thống phản ứng thế nào với biến động đột ngột? | Tăng/giảm nhanh |
| Endurance/Soak | Có suy giảm khi chạy lâu không? | Kéo dài |
| Scalability | Tăng tài nguyên có cải thiện năng lực không? | Thay đổi tài nguyên và tải |
| Volume | Dữ liệu lớn ảnh hưởng ra sao? | Quy mô dữ liệu lớn |
| Capacity | Tải tối đa nào vẫn đáp ứng tiêu chí? | Tăng đến giới hạn |
| Baseline/Comparative | Build/cấu hình mới tốt hơn hay xấu đi? | Điều kiện đo có kiểm soát |

## 6. Xây dựng mô hình workload đại diện

Một bài test có thể chạy hàng nghìn request nhưng vẫn không đại diện cho người dùng nếu chỉ lặp một endpoint với dữ liệu giống hệt nhau.

**Workload model** mô tả cách công việc đến và được thực hiện:
- nhóm người dùng hoặc client;
- tỷ lệ từng hành trình;
- tốc độ request hoặc số phiên đồng thời;
- thời gian suy nghĩ giữa thao tác;
- thời gian chạy và giai đoạn tăng tải;
- dữ liệu và phân bố dữ liệu;
- hành vi retry, timeout và lỗi phụ thuộc.

### 6.1. Phân tích hành trình và transaction mix

Ví dụ một cửa hàng:
- 60% lượt truy cập xem sản phẩm;
- 25% tìm kiếm/lọc;
- 10% thêm vào giỏ;
- 4% bắt đầu checkout;
- 1% xác nhận đơn.

Đây là tỷ lệ minh họa. Cần lấy số liệu analytics, access log, nghiệp vụ hoặc giả định đã được stakeholder xác nhận. Không nên tạo tải với 100% thao tác checkout nếu production chủ yếu là đọc, trừ khi mục tiêu riêng là stress luồng checkout.

### 6.2. Closed workload và open workload

**Closed workload model:** xác định số user/session đồng thời. Một user hoàn tất hành trình rồi mới bắt đầu vòng tiếp theo, thường có think time. Khi hệ thống chậm, user tạo request mới chậm theo.

**Open workload model:** xác định tốc độ công việc đến hệ thống độc lập với thời gian xử lý trước đó, ví dụ 200 request/giây. Khi server chậm, request tiếp tục đến và hàng đợi có thể tăng.

Hai mô hình trả lời câu hỏi khác nhau:
- Closed model phù hợp với một nhóm người dùng đồng thời tương tác theo phiên.
- Open model phù hợp khi hệ thống nhận traffic theo arrival rate từ bên ngoài, event hoặc dịch vụ khác.

Nếu chọn sai mô hình, kết quả có thể đánh giá thấp hoặc cao hơn tải thực tế. Cần mô tả rõ cách công cụ sinh tải.

### 6.3. Think time và pacing

Một người dùng thực tế không gửi request liên tục không nghỉ. Họ đọc trang, nhập dữ liệu, xem kết quả và quyết định bước tiếp theo. **Think time** mô phỏng thời gian này.

- Think time quá thấp làm workload giống bot hơn người dùng.
- Think time quá cao có thể làm request rate thấp hơn dự kiến.
- Pacing kiểm soát khoảng thời gian giữa các vòng giao dịch hoặc thời điểm bắt đầu hành trình.

Ghi rõ think time cố định hay phân bố theo khoảng, và vì sao cách mô phỏng đại diện.

### 6.4. Dữ liệu tải phải có phân bố hợp lý

Nếu mọi virtual user dùng một product ID hoặc một account, test có thể tạo cache hit quá cao, lock bất thường hoặc xung đột dữ liệu không giống production.

Nên xem:
- số lượng user/account/product/order;
- tỷ lệ dữ liệu nóng và lạnh;
- phân bố tenant;
- kích thước payload;
- tỷ lệ cache hit kỳ vọng;
- trạng thái dữ liệu;
- cách tạo và dọn dữ liệu;
- quyền và giới hạn an toàn.

Dữ liệu tổng hợp nên có cấu trúc và phân bố đại diện, tránh sử dụng dữ liệu cá nhân thật không cần thiết.

### 6.5. Mô hình tải mẫu

| Tham số | Giá trị giả định | Ý nghĩa |
|---|---:|---|
| Virtual users | 300 | Số phiên người dùng đồng thời trong mô hình closed |
| Think time | 2–6 giây | Thời gian giữa các thao tác |
| Arrival rate | 150 request/giây | Chỉ áp dụng nếu dùng mô hình open tương ứng |
| Test duration | 20 phút steady state | Cửa sổ đo ổn định |
| Ramp-up | 5 phút | Tăng dần tải đến mức mục tiêu |
| Transaction mix | 60/25/10/4/1 | Tỷ lệ hành trình đã mô tả |
| Data set | 10.000 account, 100.000 product | Giảm xung đột và mô phỏng quy mô dữ liệu |
| Acceptance | p95, p99, error rate, throughput | Tiêu chí quyết định |

Không nên đặt đồng thời VU và arrival rate như thể chúng độc lập nếu công cụ chỉ hỗ trợ một mô hình. Cần mô tả rõ cấu hình thật được dùng.

## 7. Chuẩn bị môi trường và công cụ kiểm thử

### 7.1. Môi trường có ý nghĩa so sánh

Môi trường performance test nên mô tả:
- phiên bản ứng dụng và database schema;
- số node, CPU, RAM, autoscaling;
- loại database, connection pool, index;
- cache và cấu hình;
- network, region, latency tới dependency;
- service mock hay sandbox;
- giới hạn container, quota và rate limit;
- cấu hình load generator.

Nếu staging nhỏ hơn production nhiều lần, kết quả vẫn có thể hữu ích để so sánh build trong staging, nhưng không nên ngoại suy trực tiếp thành capacity production nếu chưa có mô hình hiệu chỉnh.

### 7.2. Load generator cũng có thể trở thành bottleneck

Công cụ tạo tải phải đủ năng lực:
- CPU/RAM của generator không bị bão hòa;
- network đủ băng thông;
- số socket/connection đủ;
- script không tiêu thụ quá nhiều CPU;
- nhiều generator được đồng bộ nếu cần;
- thời gian đồng hồ được đồng bộ khi đối chiếu trace.

Nếu generator chỉ tạo được 80 request/giây dù mục tiêu là 200, hệ thống có vẻ nhẹ tải và kết quả không hợp lệ. Theo dõi metric của generator cùng metric SUT.

### 7.3. Chọn công cụ theo giao thức và câu hỏi

Công cụ có thể hỗ trợ:
- HTTP/API load testing;
- browser-based performance;
- protocol-level testing;
- message queue và event workload;
- database benchmark;
- mobile/network performance;
- profiling và tracing.

Chọn theo giao thức, khả năng mô phỏng workload, tích hợp CI, thu percentile, phân phối tải, quản lý dữ liệu và khả năng xuất kết quả. Không chọn chỉ vì công cụ phổ biến.

### 7.4. Kiểm soát an toàn

Trước khi chạy:
- xác nhận đúng môi trường;
- kiểm tra endpoint và tài khoản;
- đặt giới hạn tải và thời gian;
- thông báo cho đội vận hành;
- xác định điều kiện dừng khẩn cấp;
- dùng sandbox hoặc dữ liệu thử;
- tránh gửi email/SMS/thanh toán thật;
- xác minh cleanup và rollback;
- bảo đảm load generator không vô tình gọi hệ thống bên ngoài không được phép.

Performance test có thể gây quá tải thật. Cần quản lý rủi ro như một thay đổi vận hành có kiểm soát.

## 8. Thiết kế và thực hiện một bài performance test

### 8.1. Bước 1: Xác định câu hỏi và phạm vi

Ví dụ:
- API tìm kiếm có đáp ứng 200 RPS không?
- Checkout có chịu được 100 giao dịch đồng thời không?
- Worker xử lý được 5.000 message/phút không?
- Sau 6 giờ tải ổn định, memory có tăng liên tục không?

Mỗi test nên có một câu hỏi chính, các chỉ số liên quan và tiêu chí kết luận.

### 8.2. Bước 2: Xác định workload và acceptance criteria

Ghi:
- hành trình và tỷ lệ transaction;
- user concurrency hoặc arrival rate;
- ramp-up, steady-state, ramp-down;
- think time và retry;
- kích thước dữ liệu;
- latency percentile, throughput, error rate;
- resource utilization và saturation;
- giới hạn thời gian và điều kiện dừng.

### 8.3. Bước 3: Chuẩn bị và xác minh dữ liệu

- Tạo account và dữ liệu theo phân bố.
- Đảm bảo dữ liệu không bị dùng chung sai cách.
- Làm rõ cache cold/warm.
- Chuẩn bị dữ liệu lớn nếu volume test.
- Có setup và cleanup có thể lặp lại.
- Xác minh request generator tạo đúng payload.

### 8.4. Bước 4: Warm-up và chạy thử nhỏ

Trước khi đo chính thức:
- kiểm tra kết nối và script;
- chạy ít user để xác nhận hành vi;
- warm-up JVM/runtime/cache nếu phù hợp;
- kiểm tra metric và trace;
- xác nhận load generator đủ sức;
- xác nhận kết quả nghiệp vụ đúng.

Không đưa giai đoạn warm-up vào steady-state measurement nếu mục tiêu là đo trạng thái ổn định; nhưng nếu khởi động chậm là vấn đề người dùng thật gặp phải, hãy đo riêng startup/cold-start.

### 8.5. Bước 5: Ramp-up, steady state và ramp-down

- **Ramp-up:** tăng tải từ từ để quan sát phản ứng và tránh bước nhảy không cần thiết, trừ khi mục tiêu là spike test.
- **Steady state:** giữ tải mục tiêu đủ lâu để thu mẫu ổn định.
- **Ramp-down:** giảm tải có kiểm soát và quan sát khả năng giải phóng tài nguyên, queue và phục hồi.

Một test có thể thất bại ngay trong ramp-up; cần lưu toàn bộ timeline để hiểu ngưỡng bắt đầu suy giảm.

### 8.6. Bước 6: Lặp lại và kiểm soát biến động

Kết quả chịu ảnh hưởng bởi:
- noisy neighbor;
- autoscaling;
- cache state;
- background job;
- network;
- dữ liệu;
- garbage collection;
- thời điểm chạy.

Lặp lại test với điều kiện tương đương, ghi median/range hoặc phân bố kết quả khi phù hợp. Không xóa lần chạy xấu chỉ vì nó không giống kỳ vọng; hãy điều tra xem đó là nhiễu môi trường hay dấu hiệu bất ổn thực.

### 8.7. Bước 7: Thu bằng chứng

Lưu:
- test script và version;
- workload parameters;
- build/configuration;
- timestamp và test window;
- latency histogram/percentile;
- throughput và error breakdown;
- CPU, memory, GC, disk, network;
- database metrics, lock, slow query;
- queue depth/lag;
- trace và log liên quan;
- trạng thái dữ liệu/giao dịch;
- cảnh báo và thay đổi môi trường trong lúc chạy.

## 9. Đọc kết quả và tìm bottleneck

**Bottleneck** là thành phần hoặc tài nguyên giới hạn khả năng xử lý của toàn hệ thống trong điều kiện cụ thể.

### 9.1. Đừng chỉ nhìn một dashboard

Nếu p95 tăng, hãy đặt các metric lên cùng timeline:
- request rate;
- throughput thành công;
- p50/p95/p99;
- error rate;
- CPU và memory;
- thread/connection pool;
- database query latency/lock;
- queue depth;
- dependency latency.

Mối tương quan thời gian có thể gợi ý nơi điều tra, nhưng chưa đủ chứng minh nguyên nhân. Cần trace, profiling hoặc phép thử phân biệt.

### 9.2. Một số mẫu bottleneck thường gặp

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng tiếp theo |
|---|---|---|
| CPU cao, latency tăng | Thuật toán tốn CPU, serialization, mã hóa, contention | CPU profile, flame graph, thread dump |
| CPU thấp nhưng request chờ | I/O, lock, connection pool, dependency chậm | Trace, wait event, pool metrics |
| Memory tăng liên tục | Leak, cache không giới hạn, object retention | Heap profile, GC logs, memory trend |
| GC pause tăng | Heap pressure, allocation rate, object churn | GC metrics, heap analysis |
| Database chậm | Query thiếu index, lock, connection cạn, I/O | Query plan, slow query, lock wait |
| Queue depth tăng | Consumer không theo kịp producer, poison message | Queue lag, consumer throughput, retry count |
| Network tăng hoặc mất gói | Payload lớn, retransmission, băng thông | Network metrics, packet/connection telemetry |
| Throughput đi ngang, latency tăng | Saturation ở một thành phần | Resource metrics, queue và trace |
| Chỉ p99 tăng | Một số request đụng cache miss, lock, GC hoặc dependency chậm | Tail trace, phân nhóm theo route/tenant |
| Tất cả API chậm cùng lúc | Gateway, database hoặc dependency dùng chung | Trace liên dịch vụ, shared resource metrics |

Đây là gợi ý điều tra, không phải quy tắc kết luận tự động.

### 9.3. Dùng trace để phân rã thời gian

Một request end-to-end có thể gồm các span:
- gateway: 10 ms;
- order service: 35 ms;
- database: 220 ms;
- payment provider: 80 ms;
- serialization/network: 25 ms.

Tổng khoảng 370 ms nếu các phần tuần tự và không tính phần overlap. Nếu database chiếm phần lớn, tối ưu CSS ở browser không giải quyết bottleneck backend. Nếu các span chạy song song, không thể đơn giản cộng thời gian; cần đọc trace topology.

### 9.4. Xác nhận bottleneck bằng thử nghiệm có kiểm soát

Ví dụ giả thuyết: query database thiếu index làm p95 tăng.

Có thể:
1. Lưu baseline với build, dataset và workload hiện tại.
2. Thu query plan, rows scanned, lock và I/O.
3. Tạo index trên nhánh/môi trường thử theo thiết kế.
4. Chạy lại cùng workload và dữ liệu tương đương.
5. So sánh latency, throughput, CPU, I/O và chi phí ghi.
6. Kiểm tra index không làm chậm đáng kể thao tác ghi hoặc tăng storage quá mức.

Không nên chỉ nhìn p95 giảm mà bỏ qua việc write throughput hoặc tài nguyên khác xấu đi.

## 10. Tail latency và các vấn đề phân tán

Trong hệ thống nhiều dịch vụ, một request có thể gọi nhiều dependency. Dù mỗi dependency thường nhanh, phần đuôi latency có thể làm end-to-end chậm đáng kể.

### 10.1. Tail latency

**Tail latency** là độ trễ ở phần đuôi phân phối, thường được xem qua p95, p99 hoặc percentile cao hơn. Một nhóm request nhỏ nhưng rất chậm có thể ảnh hưởng mạnh tới trải nghiệm và SLA của các giao dịch quan trọng.

Nguyên nhân:
- GC pause;
- lock contention;
- cache miss;
- noisy neighbor;
- queueing;
- retry;
- network retransmission;
- dependency chậm;
- shard hoặc tenant có dữ liệu lệch.

### 10.2. Retry có thể khuếch đại tải

Nếu một dịch vụ chậm, client retry có thể làm số request tăng thêm, khiến dịch vụ càng quá tải. Đây là retry amplification.

Cần xem:
- retry có giới hạn và backoff không?
- có jitter để tránh nhiều client retry cùng lúc không?
- request có idempotent không?
- timeout của caller có hợp lý với dependency không?
- circuit breaker/rate limit có hoạt động?
- retry có được tính vào workload và error breakdown?

Không nên thêm retry để che một dependency chậm mà không đánh giá tác động tải.

### 10.3. Coordinated omission

Trong một số mô hình tạo tải kiểu closed-loop, generator chỉ gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, generator tự giảm tốc và không ghi nhận đầy đủ các request đáng lẽ đã đến trong khoảng thời gian server bị nghẽn. Điều này có thể làm latency được báo cáo thấp hơn trải nghiệm của một hệ thống nhận arrival rate độc lập.

Đây thường được gọi là **coordinated omission**. Để giảm nguy cơ:
- chọn mô hình open-loop khi câu hỏi là arrival rate cố định;
- hiểu cách công cụ lập lịch request và ghi histogram;
- kiểm tra missed/late scheduled iterations;
- báo rõ mô hình tải và giới hạn của phép đo.

Không phải mọi bài test cần open-loop; chọn theo hành vi thực tế và câu hỏi cần trả lời.

## 11. Kiểm thử hiệu năng ở các tầng khác nhau

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| **Frontend/browser** | Người dùng nhìn thấy nội dung nhanh và tương tác mượt không? | LCP, INP, CLS, tải tài nguyên, JavaScript execution |
| **API/service** | Endpoint đáp ứng latency/throughput nào? | RPS, p95/p99, error rate |
| **Database** | Query và transaction chịu được dữ liệu/tải nào? | Query latency, lock, IOPS, connection |
| **Cache** | Hit ratio và invalidation ảnh hưởng ra sao? | Hit/miss, eviction, stale data |
| **Message/worker** | Hàng đợi xử lý kịp tốc độ phát sinh không? | Queue lag, message throughput, processing time |
| **Mobile/client** | Ứng dụng tiêu thụ tài nguyên và phản hồi ra sao trên thiết bị? | Startup time, memory, CPU, battery, network |
| **End-to-end** | Toàn hành trình đạt thời gian và tỷ lệ hoàn tất nào? | Search-to-book, checkout completion time |

Các chỉ số frontend như LCP, INP và CLS đo những khía cạnh trải nghiệm khác nhau; chúng không thay thế latency API. Cần nêu metric nào đang được sử dụng và điểm đo cụ thể.

## 12. Phân tích một ví dụ performance test

### 12.1. Bối cảnh

Một API tra cứu lịch hẹn được dùng bởi ứng dụng khách hàng và nhân viên. Mục tiêu minh họa:

- tải ổn định 120 request/giây trong 15 phút;
- p95 không quá 350 ms;
- p99 không quá 800 ms;
- tỷ lệ lỗi kỹ thuật dưới 0,5%;
- throughput thành công ít nhất 118 request/giây;
- không có dữ liệu lịch hẹn bị mất hoặc trả nhầm;
- database connection pool và queue không duy trì ở trạng thái bão hòa.

### 12.2. Kết quả giả định

| Chỉ số | Mục tiêu | Kết quả |
|---|---:|---:|
| Offered load | 120 RPS | 120 RPS |
| Successful throughput | >= 118 RPS | 113 RPS |
| p50 latency | Theo dõi | 110 ms |
| p95 latency | <= 350 ms | 620 ms |
| p99 latency | <= 800 ms | 1.450 ms |
| Technical error rate | < 0,5% | 1,8% |
| App CPU | Dưới ngưỡng vận hành | 55% |
| DB connection pool | Không bão hòa | 98% sử dụng, wait tăng |
| Data correctness | Không mất/nhầm lịch | Không phát hiện sai trong mẫu đã kiểm |

Kết quả không đạt mục tiêu dù CPU ứng dụng chỉ 55%. Database connection pool gần cạn và thời gian chờ tăng; đây là hướng điều tra đáng chú ý. Tuy nhiên cần trace và database metrics để xác nhận connection bị giữ lâu do query, transaction, lock hay pool configuration.

### 12.3. Kết luận có căn cứ

Có thể báo cáo:
- offered load đạt 120 RPS;
- throughput thành công chỉ 113 RPS;
- p95/p99 và error rate vượt ngưỡng;
- DB pool có dấu hiệu bão hòa;
- dữ liệu đúng trong tập kiểm tra đã thực hiện, nhưng kết quả này không chứng minh toàn bộ tính toàn vẹn cho mọi dữ liệu;
- cần phân tích connection wait và query trace trước khi đề xuất thay đổi.

Không nên kết luận “server còn CPU nên chỉ cần tăng CPU”. Bằng chứng hiện tại hướng tới một giới hạn ở đường truy cập database, nhưng nguyên nhân chính xác vẫn cần xác minh.

## 13. Các lỗi thường gặp khi kiểm thử hiệu năng

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đo average latency | Che khuất request chậm ở đuôi | Xem p50/p90/p95/p99 và histogram |
| Dùng số VU làm đại diện duy nhất cho tải | Không biết request rate và hành trình thực | Ghi VU, think time, arrival rate và transaction mix |
| Chỉ lặp một endpoint | Không đại diện workload thực | Xây workload hỗn hợp theo hành trình |
| Dùng dữ liệu quá nhỏ | Cache hit cao, query và index không giống production | Tạo dataset đại diện |
| Không warm-up hoặc không tách warm-up | Kết quả bị trộn cold-start và steady state | Đo riêng startup và steady state |
| Load generator bị giới hạn | Tải tạo ra thấp hơn mục tiêu | Theo dõi generator và dùng nhiều node nếu cần |
| Không kiểm tra correctness | Throughput cao nhưng dữ liệu sai | Assertion nghiệp vụ và đối soát sau test |
| Chạy trên môi trường khác biệt lớn | Ngoại suy sai sang production | Ghi cấu hình và hiệu chỉnh có căn cứ |
| Chỉ chạy một lần | Nhiễu môi trường làm kết luận thiếu chắc chắn | Lặp lại, so sánh phân bố và điều kiện |
| Tăng tải không có điều kiện dừng | Có thể gây sự cố lan sang hệ thống khác | Giới hạn tải, giám sát và runbook dừng |
| Chỉ nhìn CPU | Bỏ sót pool, lock, queue, I/O | Đo saturation ở mọi thành phần quan trọng |
| Retry để test pass | Che latency/error và khuếch đại tải | Phân tích retry, timeout và idempotency riêng |
| Kết luận từ một percentile không đủ mẫu | Kết quả thiếu ổn định | Tăng số quan sát và nêu giới hạn thống kê |

## 14. Báo cáo kết quả kiểm thử hiệu năng

Một báo cáo cần cho người đọc hiểu điều kiện đo, kết quả, mức đạt, bottleneck và giới hạn.

### 14.1. Cấu trúc báo cáo

~~~text
1. Mục tiêu và phạm vi
   Hệ thống/API/hành trình được kiểm
   Câu hỏi hiệu năng cần trả lời

2. Môi trường
   Build, cấu hình app/DB/cache
   Network, dependency, load generator
   Các khác biệt so với production

3. Workload
   Loại test
   VU hoặc arrival rate
   Think time, transaction mix, dữ liệu
   Ramp-up, steady state, ramp-down

4. Tiêu chí
   p95/p99, throughput, error rate
   Resource budget và điều kiện correctness

5. Kết quả
   Offered load và successful throughput
   Latency distribution
   Error breakdown
   CPU, memory, DB, network, queue

6. Phân tích
   Bottleneck có bằng chứng
   Giả thuyết còn mở
   So sánh baseline/build

7. Kết luận và hành động
   Đạt/không đạt theo tiêu chí
   Rủi ro còn lại
   Owner, việc tiếp theo và điều kiện retest
~~~

### 14.2. Phân biệt đạt, không đạt và chưa đủ bằng chứng

- **Đạt:** tất cả tiêu chí bắt buộc trong phạm vi và điều kiện đã xác định đều đạt, bằng chứng đủ tin cậy.
- **Không đạt:** ít nhất một tiêu chí bắt buộc không đạt hoặc có failure ảnh hưởng kết quả.
- **Chưa đủ bằng chứng:** generator không đạt tải, môi trường không đúng, dữ liệu sai, metric thiếu hoặc mẫu quá nhỏ để kết luận.
- **Blocked:** không thể thực hiện do dependency, quyền hoặc điều kiện an toàn.

Không chuyển kết quả “chưa đủ bằng chứng” thành pass. Nếu một tiêu chí không đo được, hãy nêu rõ giới hạn và người có thẩm quyền quyết định bước tiếp.

### 14.3. Ví dụ tóm tắt báo cáo

> **Kết quả: Không đạt.** Workload 120 RPS được tạo đủ trong 15 phút. Successful throughput đạt 113 RPS so với mục tiêu tối thiểu 118; p95 là 620 ms và p99 là 1.450 ms, đều vượt ngưỡng. DB connection pool sử dụng gần hết và wait tăng trong cùng cửa sổ. Chưa đủ trace để kết luận nguyên nhân gốc; đề nghị kiểm tra thời gian giữ connection, query plan và lock wait, sau đó chạy lại cùng workload trên cùng cấu hình.

## 15. Bài thực hành: đánh giá hiệu năng API đặt lịch

### Bối cảnh

Một ứng dụng đặt lịch có ba hành trình:
- tìm khung giờ trống;
- xem chi tiết bác sĩ;
- tạo lịch hẹn và nhận xác nhận.

Nhóm đặt mục tiêu thử tải:
- 70% request tìm khung giờ;
- 25% xem chi tiết;
- 5% tạo lịch;
- 200 RPS tổng trong 20 phút;
- p95 của tìm kiếm dưới 400 ms;
- p95 của tạo lịch dưới 700 ms;
- error rate kỹ thuật dưới 0,5%;
- không có hai khách cùng nhận một slot duy nhất.

Kết quả giả định:
- offered load: 200 RPS;
- successful throughput: 194 RPS;
- p95 tìm kiếm: 320 ms;
- p95 tạo lịch: 1.100 ms;
- p99 tạo lịch: 2.800 ms;
- error rate kỹ thuật: 0,3%;
- database lock wait tăng mạnh ở thao tác tạo lịch;
- có một trường hợp hai request nhận cùng slot trong dữ liệu kiểm tra.

### 15.1. Nhiệm vụ

1. Kết luận tiêu chí nào đạt và không đạt.
2. Giải thích vì sao error rate thấp không có nghĩa hệ thống đạt yêu cầu.
3. Nêu các metric và trace cần thu thêm để điều tra tạo lịch chậm.
4. Đề xuất ít nhất ba giả thuyết cho lock wait tăng.
5. Thiết kế test concurrency để xác minh invariant mỗi slot chỉ được đặt một lần.
6. Nêu các biện pháp an toàn khi chạy lại stress hoặc concurrency test.
7. Viết kết luận ngắn cho release owner, ghi rõ giới hạn bằng chứng.

### 15.2. Gợi ý đáp án

**Tiêu chí:**
- Offered load đạt.
- p95 tìm kiếm đạt 320 ms so với ngưỡng 400 ms.
- p95 tạo lịch không đạt vì 1.100 ms vượt 700 ms.
- Error rate kỹ thuật đạt theo ngưỡng 0,5%, nhưng không phản ánh lỗi nghiệp vụ trùng slot.
- Successful throughput 194 RPS cần đối chiếu tiêu chí throughput nếu có; đề bài chưa nêu ngưỡng riêng.
- Invariant slot duy nhất không đạt do phát hiện hai request nhận cùng slot.

**Metric cần thêm:**
- trace theo request và transaction;
- query latency, lock wait, deadlock;
- connection pool wait;
- transaction duration và isolation level;
- queue, retry và số lần conflict;
- CPU/I/O database;
- phân bố latency theo endpoint và loại slot.

**Giả thuyết:**
- Thiếu unique constraint hoặc cơ chế khóa phù hợp.
- Transaction giữ lock quá lâu.
- Hai request đọc slot còn trống trước khi một request commit.
- Index không phù hợp khiến phạm vi lock rộng.
- Retry sau conflict tạo hành vi không idempotent.

**Concurrency test:**
- Chuẩn bị đúng một slot còn trống.
- Gửi nhiều request độc lập đồng thời với các khách khác nhau.
- Thu response, appointment record, slot state và event.
- Expected: tối đa một booking thành công; các request còn lại nhận conflict/slot unavailable theo contract; không có hai booking hoặc thông báo xác nhận cho cùng slot.
- Chạy nhiều lần với dữ liệu cô lập và correlation ID riêng.

**An toàn:**
- Chỉ dùng môi trường test và tài khoản thử.
- Giới hạn RPS, thời gian, số request và điều kiện dừng.
- Thông báo vận hành; không gọi SMS thật hoặc dịch vụ bên ngoài không được phép.
- Cleanup lịch thử và xác minh không còn booking/notification thật.

**Kết luận mẫu:**

> Kết quả chưa đạt mục tiêu phát hành: endpoint tìm kiếm đạt p95, nhưng tạo lịch vượt ngưỡng và kiểm tra đồng thời phát hiện vi phạm tính duy nhất của slot. Error rate kỹ thuật thấp không loại trừ lỗi nghiệp vụ nghiêm trọng. Cần điều tra transaction/locking và ràng buộc duy nhất, bổ sung test concurrency, sau đó chạy lại workload hỗn hợp và đối soát dữ liệu trước khi xem xét release.

### Câu hỏi tự kiểm tra

1. Performance testing khác load testing như thế nào?
2. Vì sao p95 và p99 thường có ích hơn average khi đánh giá trải nghiệm?
3. Throughput thành công khác offered load ở đâu?
4. Concurrency có phải luôn bằng số request/giây không?
5. Phân biệt load, stress, spike và endurance test.
6. Vì sao cần mô hình workload đại diện và transaction mix?
7. Closed workload khác open workload như thế nào?
8. Load generator có thể làm sai kết quả ra sao?
9. CPU thấp nhưng latency cao có thể do những nguyên nhân nào?
10. Coordinated omission là gì và khi nào cần lưu ý?
11. Vì sao phải kiểm tra correctness cùng với hiệu năng?
12. Một bài test không tạo đủ tải mục tiêu nên được báo cáo thế nào?

**Định hướng trả lời:** (1) Performance testing là nhóm rộng; load testing là một loại kiểm tra dưới tải dự kiến. (2) Percentile cho thấy phần đuôi chậm mà average có thể che. (3) Offered load là lượng gửi tới; successful throughput là lượng hoàn tất đúng trong thời gian. (4) Không; concurrency là số công việc đang hoạt động, RPS là tốc độ đến/hoàn tất. (5) Tải mục tiêu, vượt giới hạn, tăng đột biến và tải kéo dài. (6) Để kết quả phản ánh hành vi thực, dữ liệu và tỷ lệ hành trình. (7) Closed phụ thuộc số phiên và think time; open đặt tốc độ đến độc lập với thời gian xử lý trước. (8) Generator bão hòa khiến tải thực thấp hơn mục tiêu hoặc đo sai latency. (9) Database wait, lock, pool, network, queue hoặc dependency. (10) Closed-loop generator có thể giảm tốc khi server chậm, bỏ sót request đáng lẽ đến. (11) Tốc độ cao nhưng dữ liệu sai không phải chất lượng tốt. (12) Chưa đủ bằng chứng hoặc blocked tùy nguyên nhân, không kết luận pass.

## 16. Checklist trước, trong và sau performance test

**Trước khi chạy**
- [ ] Câu hỏi kiểm thử và phạm vi đã rõ?
- [ ] Có mục tiêu latency percentile, throughput, error rate và resource budget?
- [ ] Workload model phản ánh hành trình, arrival rate/VU, think time và transaction mix?
- [ ] Dữ liệu và kích thước dataset đại diện?
- [ ] Môi trường, build, cấu hình và dependency được ghi lại?
- [ ] Load generator đủ năng lực?
- [ ] Có warm-up, ramp-up, steady state và thời lượng đo?
- [ ] Có giới hạn tải, điều kiện dừng và thông báo vận hành?
- [ ] Có kiểm tra correctness và side effect?

**Trong khi chạy**
- [ ] Offered load có đạt mục tiêu?
- [ ] Latency distribution, throughput và error breakdown được thu?
- [ ] CPU, memory, GC, disk, network, DB, pool và queue được quan sát?
- [ ] Generator có bị bão hòa?
- [ ] Có thay đổi môi trường hoặc tác vụ nền ảnh hưởng kết quả?
- [ ] Có điều kiện dừng khi hệ thống vượt giới hạn an toàn?

**Sau khi chạy**
- [ ] Kết quả được đối chiếu với acceptance criteria?
- [ ] Đã phân biệt successful throughput với request được gửi?
- [ ] Bottleneck có bằng chứng hay mới là giả thuyết?
- [ ] Có lưu script, build, cấu hình, workload và raw evidence?
- [ ] Các lần chạy so sánh có điều kiện tương đương?
- [ ] Data correctness, duplicate và lost transaction đã được kiểm?
- [ ] Giới hạn môi trường và phần chưa đo được ghi rõ?
- [ ] Hành động tiếp theo, owner và điều kiện retest được xác định?

---

**Ghi nhớ:** Kiểm thử hiệu năng trả lời ba nhóm câu hỏi liên quan: **hệ thống phản hồi nhanh đến đâu, xử lý được bao nhiêu công việc và tiêu thụ tài nguyên ra sao**. Cần chọn đúng loại test, mô hình tải và dữ liệu; đo percentile, throughput, error rate cùng dấu hiệu saturation; quan sát cả load generator và các dependency; rồi dùng trace và phép thử có kiểm soát để tìm bottleneck. Kết quả chỉ đáng tin khi điều kiện đo được ghi rõ, hành vi nghiệp vụ vẫn đúng và giới hạn bằng chứng được công khai.
