# Đánh đổi nền tảng: tốc độ, chi phí, độ tin cậy, an toàn và tính đơn giản

## 1. Vì sao thiết kế hệ thống luôn có đánh đổi?

Một hệ thống máy tính tốt cần chạy đủ nhanh, có chi phí hợp lý, hoạt động ổn định, bảo vệ dữ liệu và dễ vận hành. Nhưng trong thực tế, rất khó tối đa hóa tất cả các thuộc tính cùng lúc.

Ví dụ:

- Thêm máy chủ dự phòng có thể tăng khả năng phục vụ khi một máy hỏng, nhưng làm tăng chi phí phần cứng, điện năng và vận hành.
- Mã hóa dữ liệu giúp bảo vệ thông tin, nhưng cần quản lý khóa và có thể tăng chi phí xử lý.
- Cache giảm thời gian phản hồi, nhưng tạo thêm bản sao dữ liệu và bài toán đồng bộ.
- Chia một ứng dụng thành nhiều dịch vụ có thể giúp mở rộng từng phần độc lập, nhưng làm tăng số thành phần, mạng nội bộ, giám sát và điểm lỗi.
- Tối ưu sâu cho một workload có thể tăng tốc đáng kể, nhưng làm mã khó hiểu và khó thay đổi.

Đó là **đánh đổi trong thiết kế hệ thống (system design tradeoff)**: cải thiện một thuộc tính có thể làm thuộc tính khác kém đi, tăng chi phí hoặc tạo thêm độ phức tạp.

Mục tiêu của kỹ sư không phải tìm một thiết kế hoàn hảo cho mọi trường hợp. Mục tiêu là hiểu yêu cầu, đo lường các giới hạn, chọn mức đánh đổi phù hợp và làm rõ hệ quả của lựa chọn.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối kiến trúc máy tính, hệ điều hành, bộ nhớ, mạng, bảo mật, lưu trữ, hệ phân tán và kỹ thuật hiệu năng. Nó giúp người học đánh giá một quyết định ở cấp CPU, tiến trình, máy chủ hay toàn hệ thống.

## 2. Yêu cầu chức năng và thuộc tính chất lượng

Trước khi chọn công nghệ, cần phân biệt hai nhóm yêu cầu.

- **Yêu cầu chức năng (functional requirements):** hệ thống phải làm được việc gì. Ví dụ: người dùng đăng nhập, tải tệp, tìm kiếm bản ghi hoặc thanh toán.
- **Thuộc tính chất lượng (quality attributes):** hệ thống phải thực hiện các chức năng đó với đặc tính nào. Ví dụ: phản hồi dưới 200 ms ở percentile 95, duy trì tính sẵn sàng 99,9%, bảo vệ dữ liệu cá nhân và vận hành trong ngân sách nhất định.

Các thuộc tính chất lượng thường được mô tả bằng một tình huống cụ thể:

| Thành phần | Câu hỏi |
|---|---|
| Stimulus | Điều gì xảy ra? Ví dụ: tải tăng gấp đôi hoặc một máy chủ bị lỗi |
| Environment | Hệ thống đang ở điều kiện nào? Ví dụ: giờ cao điểm, một vùng mạng bị gián đoạn |
| Response | Hệ thống phải phản ứng ra sao? Ví dụ: tiếp tục phục vụ hoặc từ chối có kiểm soát |
| Measure | Đo bằng gì? Ví dụ: p99 dưới 500 ms, RPO 5 phút, không mất giao dịch đã xác nhận |

Câu “hệ thống phải nhanh và an toàn” chưa đủ để thiết kế. Cần xác định nhanh đối với thao tác nào, ở tải bao nhiêu, đo percentile nào; an toàn trước loại đối thủ nào, bảo vệ tài sản nào và chấp nhận mức rủi ro ra sao.

## 3. Năm thuộc tính thường phải cân nhắc

Bài học tập trung vào năm thuộc tính nền tảng:

1. **Tốc độ (performance):** hệ thống hoàn thành công việc nhanh đến đâu và xử lý được bao nhiêu công việc.
2. **Chi phí (cost):** cần bao nhiêu tiền, tài nguyên và công sức để xây dựng, chạy, bảo trì và mở rộng.
3. **Độ tin cậy (reliability):** hệ thống có thực hiện đúng chức năng trong điều kiện và khoảng thời gian yêu cầu hay không.
4. **An toàn và bảo mật (safety & security):** hệ thống ngăn trạng thái nguy hiểm và bảo vệ dữ liệu, thao tác trước truy cập hoặc thay đổi trái phép như thế nào.
5. **Tính đơn giản (simplicity):** hệ thống có dễ hiểu, phát triển, kiểm thử, triển khai và vận hành hay không.

Các thuộc tính này không độc lập. Ví dụ, kiến trúc đơn giản có thể giảm lỗi vận hành và chi phí; bảo mật tốt có thể tăng độ tin cậy; hiệu năng tốt hơn có thể giảm số máy cần dùng. Một quyết định cần được đánh giá theo toàn bộ hệ quả, không chỉ theo một chỉ số riêng lẻ.

## 4. Pareto tradeoff: không có lựa chọn tốt nhất theo mọi tiêu chí

Một thiết kế A **trội hơn Pareto** so với thiết kế B nếu A tốt ít nhất bằng B trên mọi tiêu chí đang xét và tốt hơn B trên ít nhất một tiêu chí.

Một thiết kế nằm trên **Pareto frontier** nếu không thể cải thiện một tiêu chí mà không làm ít nhất một tiêu chí khác xấu đi, trong tập phương án đang xét.

~~~mermaid
flowchart TD
    A["Xác định yêu cầu và giới hạn"]
    B["Tạo các phương án khả thi"]
    C["Đo tốc độ, chi phí, độ tin cậy, bảo mật và độ phức tạp"]
    D["Loại phương án bị trội trên mọi tiêu chí"]
    E["Chọn phương án phù hợp ưu tiên và rủi ro"]
    A --> B --> C --> D --> E
~~~

Pareto frontier không tự cho biết nên chọn phương án nào. Một hệ thống y tế, ngân hàng hoặc điều khiển công nghiệp có thể ưu tiên độ tin cậy và an toàn hơn chi phí. Một công cụ dùng một lần có thể ưu tiên tính đơn giản và chi phí thấp.

Trọng số chỉ có ý nghĩa khi phản ánh yêu cầu thật. Không nên chấm điểm tùy ý rồi coi tổng điểm là bằng chứng khách quan. Một số yêu cầu nên được xem là ràng buộc bắt buộc, ví dụ không để lộ dữ liệu nhạy cảm hoặc không vượt ngân sách tối đa.

## 5. Tốc độ: latency, throughput và hiệu năng cảm nhận

**Performance** không chỉ là thời gian CPU chạy một lệnh.

- **Latency (độ trễ):** thời gian từ lúc bắt đầu một thao tác đến khi có kết quả.
- **Throughput (thông lượng):** số thao tác hoặc lượng dữ liệu hệ thống xử lý trong một đơn vị thời gian.
- **Tail latency:** độ trễ ở phần đuôi phân phối, thường được theo dõi bằng p95, p99 hoặc p99.9.
- **Resource utilization:** mức sử dụng CPU, RAM, bộ nhớ đệm, đĩa, mạng và các tài nguyên khác.

Một dịch vụ có thể đạt throughput trung bình cao nhưng một nhóm nhỏ request vẫn rất chậm. Vì vậy, chỉ đo trung bình có thể che giấu trải nghiệm xấu ở tail latency.

Ví dụ: p50 = 40 ms nghĩa là một nửa request hoàn tất trong 40 ms hoặc nhanh hơn; p99 = 900 ms cho thấy khoảng 1% request mất ít nhất xấp xỉ 900 ms. Các percentile cần được tính trên cùng khoảng thời gian và cùng tập request để so sánh có ý nghĩa.

### 5.1. Hàng đợi làm độ trễ tăng

Khi tốc độ request đến gần hoặc vượt khả năng xử lý, hàng đợi tăng. Theo định luật Little trong trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó L là số công việc trung bình trong hệ thống, \(\lambda\) là tốc độ đến trung bình và W là thời gian trung bình một công việc ở trong hệ thống.

Nếu throughput xử lý gần chạm giới hạn, một lượng tăng nhỏ của tải có thể làm thời gian chờ tăng mạnh. Vì vậy, tối ưu hiệu năng cần xem cả năng lực xử lý, concurrency, hàng đợi và giới hạn tải.

## 6. Chi phí: không chỉ là giá máy chủ

Chi phí hệ thống gồm nhiều phần:

- **Chi phí đầu tư (CapEx):** thiết bị, máy chủ, mạng, trung tâm dữ liệu và phần cứng ban đầu.
- **Chi phí vận hành (OpEx):** điện, làm mát, cloud usage, băng thông, giấy phép, sao lưu và hỗ trợ.
- **Chi phí nhân lực:** phát triển, kiểm thử, trực vận hành, bảo mật và xử lý sự cố.
- **Chi phí thay đổi:** di chuyển dữ liệu, nâng cấp, tích hợp và đào tạo.
- **Chi phí sự cố:** thời gian ngừng dịch vụ, mất dữ liệu, khôi phục và tác động tới người dùng.

Có thể mô hình hóa tổng chi phí sở hữu (Total Cost of Ownership, TCO) trong một khoảng thời gian:

\[
TCO = C_{\text{build}} + C_{\text{infra}} + C_{\text{license}}
+ C_{\text{ops}} + C_{\text{change}} + C_{\text{incident}}
\]

Đây là mô hình phân loại để lập ngân sách, không phải công thức kế toán bắt buộc. Một lựa chọn có giá mua thấp có thể có TCO cao nếu cần nhiều nhân lực vận hành hoặc thường xuyên gây sự cố.

## 7. Độ tin cậy, tính sẵn sàng và độ bền dữ liệu

Các khái niệm này liên quan nhưng khác nhau:

- **Reliability:** xác suất hệ thống thực hiện đúng chức năng trong khoảng thời gian và điều kiện xác định.
- **Availability:** tỷ lệ thời gian hệ thống có thể cung cấp dịch vụ theo định nghĩa đã chọn.
- **Durability:** khả năng dữ liệu đã được xác nhận vẫn tồn tại sau lỗi hoặc khởi động lại.
- **Fault tolerance:** khả năng tiếp tục cung cấp một mức dịch vụ khi một số thành phần bị lỗi.
- **Recoverability:** khả năng khôi phục dịch vụ và dữ liệu sau sự cố.

Một hệ thống có thể sẵn sàng nhưng trả dữ liệu cũ; có thể giữ dữ liệu bền vững nhưng tạm thời không truy cập được. Một hệ thống điều khiển cũng có thể hoạt động liên tục nhưng tạo ra lệnh nguy hiểm. Vì vậy, cần xác định thuộc tính nào quan trọng với từng thao tác và từng hazard.

Ví dụ, một kho lưu trữ có thể ưu tiên durability để không mất tệp đã xác nhận, trong khi một cache có thể chấp nhận mất dữ liệu vì có thể tạo lại từ nguồn chính.

## 8. Availability, MTBF và MTTR

Với mô hình hệ thống có thể sửa chữa và hoạt động ổn định, availability xấp xỉ:

\[
A = \frac{MTBF}{MTBF + MTTR}
\]

Trong đó:

- **MTBF (Mean Time Between Failures):** thời gian hoạt động trung bình giữa các lần lỗi theo định nghĩa đo.
- **MTTR (Mean Time To Repair/Recover):** thời gian trung bình để sửa chữa hoặc khôi phục dịch vụ.

Công thức giúp thấy hai hướng cải thiện: giảm tần suất lỗi hoặc rút ngắn thời gian khôi phục. Đây là mô hình đơn giản; hệ thống dự phòng, lỗi phụ thuộc, bảo trì theo lịch và cách định nghĩa downtime có thể cần mô hình khác.

Một mục tiêu availability 99,9% trong một tháng 30 ngày tương ứng ngân sách downtime khoảng 43,2 phút nếu tính theo thời gian liên tục và không loại trừ khoảng bảo trì. Mục tiêu 99,99% tương ứng khoảng 4,32 phút. Chênh lệch một chữ số thập phân có thể làm yêu cầu vận hành thay đổi rất lớn.

### 8.1. Reliability khác Availability

Một thiết bị có thể hiếm khi hỏng nhưng mỗi lần hỏng mất nhiều ngày để khôi phục: reliability cao theo một số cách đo nhưng availability có thể thấp. Ngược lại, hệ thống có lỗi thường xuyên nhưng tự chuyển sang bản dự phòng nhanh có thể duy trì availability tốt hơn.

Do đó, không dùng một con số duy nhất để đại diện cho mọi khía cạnh độ tin cậy.

## 9. An toàn và bảo mật là thuộc tính xuyên suốt

**Safety (an toàn)** tập trung ngăn hệ thống đi vào trạng thái có thể gây hại cho con người, tài sản hoặc môi trường, kể cả khi lỗi xuất phát từ sự cố ngẫu nhiên hay thao tác ngoài dự kiến. Các biện pháp có thể gồm giới hạn giá trị đầu vào, interlock, watchdog, kiểm tra trạng thái và chuyển về chế độ an toàn khi phát hiện lỗi.

**Security (bảo mật)** tập trung chống hành động trái phép hoặc có chủ đích, như đọc dữ liệu, chiếm quyền, sửa trạng thái hay làm gián đoạn dịch vụ. Hai lĩnh vực giao nhau nhưng không đồng nhất: một hệ thống có thể chống truy cập trái phép tốt mà vẫn có lỗi điều khiển gây nguy hiểm; ngược lại, lỗi vô ý cũng có thể tạo ra nguy cơ an toàn mà không có đối thủ.

Trong bảo mật, ba mục tiêu cơ bản thường được nhắc đến là:

- **Confidentiality (bí mật):** chỉ chủ thể được phép mới đọc được dữ liệu.
- **Integrity (toàn vẹn):** dữ liệu và trạng thái không bị thay đổi trái phép.
- **Availability (sẵn sàng):** người dùng hợp lệ vẫn truy cập được dịch vụ khi cần.

Các kiểm soát thường gồm xác thực, phân quyền, mã hóa, quản lý khóa, cập nhật phần mềm, ghi nhật ký, giới hạn tốc độ, phân vùng mạng và quy trình phản ứng sự cố.

Bảo mật không phải một tính năng có thể thêm vào cuối dự án. Quyết định về lưu trữ, API, mạng, danh tính và vận hành đều ảnh hưởng đến bề mặt tấn công.

## 10. Tính đơn giản và chi phí của độ phức tạp

Một hệ thống đơn giản thường có ít thành phần, ít trạng thái và ít đường đi lỗi hơn. Điều đó giúp:

- Người mới hiểu hệ thống nhanh hơn.
- Kiểm thử bao phủ dễ hơn.
- Triển khai và rollback ít bước hơn.
- Sự cố dễ khoanh vùng hơn.
- Chi phí thay đổi và bảo trì thấp hơn.

Nhưng đơn giản không có nghĩa là bỏ qua yêu cầu. Một máy chủ duy nhất có thể rất dễ hiểu nhưng không đáp ứng yêu cầu chịu lỗi. Một hệ thống nhiều node có thể cần thiết để đạt mức availability hoặc throughput đã cam kết.

Cần phân biệt **đơn giản cục bộ** với **đơn giản toàn hệ thống**. Một giải pháp có thể làm code của một module ngắn hơn nhưng tạo thêm hàng đợi, service, giao thức, cấu hình và quy trình vận hành ở nơi khác.

Độ phức tạp cũng là một loại chi phí. Nó tích lũy qua số trạng thái, phụ thuộc, cấu hình, ngoại lệ và kiến thức cần giữ trong đầu để thay đổi hệ thống an toàn.

## 11. Đánh đổi tốc độ với chi phí

Một cách phổ biến để tăng tốc là thêm tài nguyên:

- Thêm CPU hoặc tăng số worker.
- Dùng RAM lớn hơn hoặc cache.
- Dùng SSD/NVMe thay cho lưu trữ chậm hơn.
- Tăng băng thông mạng.
- Nhân bản dịch vụ để xử lý nhiều request.
- Dùng phần cứng chuyên dụng như GPU hoặc accelerator.

Các cách này có thể tăng throughput hoặc giảm latency, nhưng làm tăng chi phí mua, thuê, điện, giám sát và vận hành.

Một số tối ưu giảm cả thời gian lẫn chi phí:

- Tránh tính toán lặp.
- Chọn cấu trúc dữ liệu phù hợp.
- Giảm copy không cần thiết.
- Đặt dữ liệu gần nơi xử lý.
- Dùng batching khi latency cố định chi phối.
- Giảm request dư thừa hoặc query kém hiệu quả.

Tuy nhiên, tối ưu phần mềm cũng có chi phí phát triển và bảo trì. Một thuật toán phức tạp tiết kiệm 5% CPU nhưng khiến nhóm mất nhiều tuần bảo trì có thể không đáng nếu CPU không phải bottleneck.

## 12. Đánh đổi độ tin cậy với chi phí

Dự phòng (redundancy) giúp hệ thống tiếp tục hoạt động khi một thành phần hỏng. Ví dụ:

- Hai nguồn điện thay vì một.
- Nhiều instance ứng dụng sau load balancer.
- Replica dữ liệu ở node khác.
- Nhiều đường mạng.
- Backup độc lập và bản sao ở vùng khác.

Dự phòng làm tăng chi phí và số thành phần phải giám sát. Nó cũng tạo các lỗi mới: replica có thể lệch dữ liệu, failover có thể cấu hình sai, backup có thể không khôi phục được.

**Replication không thay thế backup.** Replica có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu bị mã hóa bởi ransomware. Backup có phiên bản, được bảo vệ quyền truy cập và được kiểm tra khôi phục giúp phục hồi từ những sự cố đó.

Cần chọn mục tiêu theo mức thiệt hại chấp nhận được, chẳng hạn RPO và RTO:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ.

RPO gần 0 và RTO rất ngắn thường đòi hỏi kiến trúc, quy trình và chi phí cao hơn.

## 13. Đánh đổi tốc độ với độ tin cậy: timeout, retry và circuit breaker

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn có thể làm hệ thống quá tải hơn.

Ví dụ: dịch vụ A gọi B. B đang chậm; A chờ lâu rồi retry. Nhiều request cùng làm vậy khiến B nhận thêm tải đúng lúc đang yếu. Hàng đợi tăng, timeout lan rộng và tạo **retry storm**.

Một chính sách an toàn hơn thường có:

- Timeout hữu hạn cho mỗi lần gọi.
- Tổng deadline cho toàn request.
- Retry có giới hạn và chỉ áp dụng với lỗi có thể thử lại.
- Exponential backoff và jitter để tránh mọi client retry cùng lúc.
- Idempotency key hoặc cơ chế bảo đảm retry không lặp tác dụng phụ.
- Circuit breaker để tạm ngừng gọi dịch vụ đang lỗi.
- Giới hạn concurrency và queue để bảo vệ tài nguyên.

Ví dụ pseudocode:

~~~text
deadline = monotonic_now() + request_budget

for attempt in 1..max_attempts:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return timeout

    result = call_dependency(timeout=min(per_try_limit, remaining))

    if result is success:
        return result

    if error is not retryable or attempt == max_attempts:
        return error

    delay = exponential_backoff_with_jitter(attempt)
    if delay >= deadline - monotonic_now():
        return timeout
    wait(delay)

return unavailable
~~~

Retry tăng khả năng thành công trong một số trường hợp, nhưng cũng tăng latency và lượng tải. Thiết kế cần ưu tiên bảo vệ hệ thống khi dependency đang suy giảm.

## 14. Đánh đổi bảo mật với hiệu năng và trải nghiệm sử dụng

Kiểm soát bảo mật có thể thêm bước xử lý:

- Mã hóa và giải mã dữ liệu.
- Xác minh chữ ký hoặc token.
- Kiểm tra quyền trên mỗi request.
- Quét tệp hoặc kiểm tra nội dung.
- Ghi audit log.
- Xoay vòng khóa và xác minh danh tính.

Các bước này có thể tăng CPU, latency hoặc độ phức tạp vận hành. Tuy nhiên, phần cứng hiện đại thường có hỗ trợ tăng tốc mã hóa và cache có thể giảm một phần chi phí; tác động cần được đo trên workload thật thay vì giả định mã hóa luôn quá chậm.

Bảo mật cũng có thể ảnh hưởng trải nghiệm: xác thực nhiều yếu tố tăng bước đăng nhập nhưng giảm rủi ro chiếm tài khoản; quyền quá rộng thuận tiện ban đầu nhưng làm hậu quả khi lộ credential nghiêm trọng hơn.

Một số nguyên tắc cân bằng:

- Dùng TLS cho dữ liệu truyền qua mạng không tin cậy.
- Mã hóa dữ liệu lưu trữ khi mức nhạy cảm và mô hình đe dọa yêu cầu.
- Dùng least privilege để giảm quyền mặc định.
- Dùng token có thời hạn và phạm vi quyền phù hợp.
- Cache kết quả xác thực/quyền chỉ khi có chính sách hết hạn và thu hồi rõ.
- Đưa kiểm soát bảo mật vào đường xử lý hiệu quả thay vì bỏ qua kiểm tra.

## 15. Đánh đổi nhất quán, độ trễ và tính sẵn sàng

Trong hệ phân tán, dữ liệu có thể được sao chép giữa nhiều node. Khi một node cập nhật, các bản sao khác cần nhận thay đổi. Có nhiều mô hình nhất quán:

- **Strong/linearizable consistency:** thao tác đọc/ghi được quan sát như thể có một thứ tự tuần tự phù hợp với thời gian thực.
- **Eventual consistency:** nếu không có cập nhật mới và quá trình đồng bộ tiếp tục, các bản sao cuối cùng sẽ hội tụ.
- **Causal consistency:** bảo toàn thứ tự nhân quả giữa các thao tác liên quan theo mô hình hệ thống.

Đợi nhiều replica xác nhận có thể tăng mức bảo đảm rằng bản ghi đã được nhân bản tới các node cần thiết, nhưng thường làm tăng latency. Đọc từ replica gần người dùng có thể nhanh hơn nhưng có thể trả dữ liệu cũ.

Định lý CAP cần được diễn giải chính xác: khi xảy ra network partition, một hệ thống dữ liệu phân tán không thể đồng thời bảo đảm mọi thao tác đọc/ghi đều có tính nhất quán tuyến tính và vẫn luôn trả lời thành công ở mọi phía. CAP không nói rằng trong mọi thời điểm hệ thống chỉ được chọn hai trong ba thuộc tính một cách tùy ý; điểm đánh đổi xuất hiện khi partition xảy ra.

Lựa chọn nhất quán cần dựa vào ý nghĩa dữ liệu. Số dư tài khoản hoặc quyền truy cập có thể cần kiểm soát chặt; số lượt xem hoặc số liệu phân tích có thể chấp nhận hội tụ trễ.

## 16. Đánh đổi tính đơn giản với khả năng mở rộng

Một ứng dụng monolith có thể triển khai như một đơn vị, dùng chung một quy trình và một cơ sở dữ liệu. Nó thường dễ phát triển, debug và triển khai ở giai đoạn đầu.

Khi tải hoặc quy mô nhóm tăng, có thể tách một số thành phần thành dịch vụ độc lập. Cách này cho phép mở rộng hoặc phát hành từng phần, nhưng tạo thêm:

- Giao tiếp qua mạng và lỗi timeout.
- Service discovery và cấu hình.
- Xác thực giữa dịch vụ.
- Distributed tracing và giám sát.
- Quản lý version API.
- Retry, circuit breaker và xử lý dữ liệu không đồng bộ.
- Vấn đề nhất quán và triển khai nhiều phiên bản.

Microservices không tự động làm hệ thống nhanh hơn hoặc tin cậy hơn. Chúng chuyển một phần độ phức tạp từ code nội bộ sang vận hành hệ phân tán. Chỉ nên tách dịch vụ khi có ranh giới nghiệp vụ, nhu cầu mở rộng, quyền sở hữu nhóm hoặc yêu cầu phát hành độc lập đủ rõ.

## 17. Đánh đổi khả năng quan sát với chi phí và quyền riêng tư

Logs, metrics và traces giúp phát hiện lỗi, tìm bottleneck và hiểu hành vi hệ thống. Nhưng thu thập quá nhiều dữ liệu có thể làm tăng:

- Chi phí lưu trữ và truyền log.
- CPU để tạo và xử lý telemetry.
- Độ phức tạp truy vấn và cảnh báo.
- Rủi ro lộ thông tin nhạy cảm.
- Chi phí quản lý retention và quyền truy cập.

Một thiết kế cân bằng cần:

- Chọn metrics phản ánh SLO và tài nguyên quan trọng.
- Dùng sampling cho traces hoặc log khối lượng lớn.
- Không ghi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết.
- Đặt retention theo mục đích và yêu cầu pháp lý.
- Phân quyền truy cập telemetry.
- Giữ đủ dữ liệu để điều tra sự cố và kiểm toán cần thiết.

Thiếu quan sát làm sự cố khó chẩn đoán; thu thập không kiểm soát làm chi phí và rủi ro tăng. Cần xác định câu hỏi vận hành nào cần trả lời trước khi quyết định ghi gì.

## 18. Đánh đổi hiệu năng với năng lượng và tài nguyên

Tốc độ cao hơn đôi khi cần nhiều điện năng hơn: tăng xung CPU, thêm node, dùng accelerator hoặc giữ cache nóng. Nhưng tối ưu hiệu quả có thể cải thiện cả tốc độ lẫn năng lượng:

- Tránh tính toán và truyền dữ liệu dư thừa.
- Dùng phần cứng phù hợp với workload.
- Batch công việc để giảm overhead.
- Scale down tài nguyên khi tải thấp.
- Đưa xử lý gần dữ liệu để giảm truyền qua mạng.
- Dùng cache có chính sách hợp lý thay vì giữ dữ liệu không cần thiết.

Đo hiệu quả năng lượng có thể dùng joule trên mỗi request, watt ở tải mục tiêu hoặc năng lượng trên một đơn vị công việc. Công suất đỉnh và tổng năng lượng là hai đại lượng khác nhau: một hệ thống chạy nhanh hơn có thể dùng công suất cao hơn nhưng hoàn thành sớm hơn.

## 19. Đặt ngân sách chất lượng: SLO và error budget

Một **Service Level Objective (SLO)** là mục tiêu định lượng cho một thuộc tính dịch vụ, ví dụ tỷ lệ request thành công hoặc độ trễ p99 trong một cửa sổ thời gian.

Ví dụ minh họa:

- Availability SLO: 99,9% trong 30 ngày.
- Latency SLO: 95% request đọc hoàn tất dưới 200 ms.
- Durability objective: dữ liệu đã xác nhận không mất trong các tình huống lỗi được định nghĩa.

Nếu availability SLO là 99,9%, error budget tương ứng là 0,1% thời gian hoặc request theo cách đo của SLO. Với cửa sổ 30 ngày và cách tính theo thời gian, ngân sách downtime xấp xỉ 43,2 phút.

Error budget giúp thảo luận giữa tốc độ phát hành và độ ổn định. Khi hệ thống tiêu hết ngân sách, nhóm có thể giảm thay đổi rủi ro và tập trung khắc phục độ tin cậy. SLO phải có định nghĩa đo, cửa sổ, loại trừ và phạm vi rõ ràng.

## 20. Đánh giá rủi ro thay vì chỉ nhìn xác suất lỗi

Một lỗi hiếm vẫn có thể cần ưu tiên nếu hậu quả rất lớn. Một cách đơn giản để sắp xếp rủi ro là:

\[
Risk \approx P(\text{event}) \times Impact(\text{event})
\]

Đây là phép ước lượng hỗ trợ thảo luận, không phải xác suất chính xác cho mọi rủi ro. Impact có thể bao gồm thiệt hại dữ liệu, thời gian gián đoạn, chi phí tài chính, tác động người dùng và hậu quả pháp lý.

Với bảo mật, cần xem thêm khả năng bị khai thác, mức độ phơi bày và tài sản bị ảnh hưởng. Với độ tin cậy, cần xem lỗi đơn lẻ, lỗi tương quan và khả năng khôi phục.

Không nên chỉ tối ưu cho lỗi thường gặp mà bỏ qua một failure mode có hậu quả không thể chấp nhận.

## 21. Ví dụ thực tế: thiết kế dịch vụ tải tệp

Giả sử cần xây dựng dịch vụ cho phép người dùng tải tệp lên và tải xuống. Hệ thống có năm mục tiêu:

- Tốc độ: tải lên/tải xuống nhanh và hỗ trợ nhiều người dùng.
- Chi phí: không phải giữ máy chủ hoặc dung lượng lớn hơn nhu cầu.
- Độ tin cậy: tệp đã xác nhận không bị mất khi một máy chủ lỗi.
- Bảo mật: chỉ chủ sở hữu hoặc người được cấp quyền mới truy cập được tệp.
- Đơn giản: nhóm có thể triển khai và vận hành mà không cần quá nhiều thành phần.

Có ba phương án khái quát:

| Phương án | Ưu điểm | Chi phí/đánh đổi |
|---|---|---|
| Lưu trên đĩa cục bộ của một máy | Dễ triển khai, đường đi dữ liệu ngắn | Khó mở rộng ngang; máy hỏng có thể làm mất khả năng truy cập nếu không có backup |
| Lưu trên NAS hoặc storage dùng chung | Nhiều máy ứng dụng có thể truy cập cùng dữ liệu | Thêm hạ tầng lưu trữ và điểm cần giám sát; hiệu năng phụ thuộc mạng/storage |
| Dùng object storage có versioning và chính sách truy cập | Mở rộng dung lượng thuận tiện; có thể tích hợp lifecycle và replication | Có chi phí request/egress; phụ thuộc dịch vụ và cấu hình quyền, retention |

Không có phương án tốt nhất trong mọi môi trường. Nếu dịch vụ chỉ dùng nội bộ, ít tệp và có thể chấp nhận thời gian khôi phục dài, đĩa cục bộ cùng backup có thể đủ. Nếu có nhiều instance ứng dụng và cần tăng trưởng dung lượng, storage dùng chung hoặc object storage có thể phù hợp hơn.

## 22. Phân tích sâu các lựa chọn của dịch vụ tải tệp

Một thiết kế object storage có thể tạo URL tải lên có thời hạn để client gửi dữ liệu trực tiếp vào kho lưu trữ. Cách này giảm việc máy chủ ứng dụng phải chuyển tiếp toàn bộ byte, nhưng cần xử lý:

- Xác thực người dùng trước khi cấp URL.
- Giới hạn object key, kích thước, loại tệp và thời hạn URL.
- Kiểm tra quyền khi tải xuống.
- Kiểm tra checksum hoặc metadata để phát hiện upload không hoàn chỉnh.
- Quét nội dung nếu threat model yêu cầu.
- Versioning hoặc soft delete để phục hồi khi xóa nhầm.
- Lifecycle policy để chuyển dữ liệu cũ sang lớp lưu trữ rẻ hơn.
- Audit log và quy trình thu hồi quyền.

Đánh đổi cụ thể:

- **Tốc độ:** upload trực tiếp có thể giảm một chặng proxy; kiểm tra nội dung và mã hóa có thể thêm thời gian.
- **Chi phí:** giảm CPU và băng thông máy ứng dụng nhưng có thể phát sinh phí lưu trữ, request và egress.
- **Độ tin cậy:** versioning và replication giúp phục hồi hoặc tăng khả năng truy cập; cần kiểm tra chính sách durability và quy trình restore.
- **Bảo mật:** URL có thời hạn giảm nhu cầu chia sẻ credential dài hạn; URL bị lộ vẫn có thể bị sử dụng trong phạm vi và thời hạn cho phép.
- **Đơn giản:** giảm code truyền dữ liệu ở backend nhưng thêm cấu hình IAM, lifecycle, CORS và quy trình quản lý object.

Đây là ví dụ cho thấy một quyết định có thể giảm chi phí ở một thành phần nhưng chuyển chi phí hoặc độ phức tạp sang thành phần khác.

## 23. Cách so sánh phương án có cấu trúc

Có thể lập bảng để tránh bỏ sót thuộc tính. Ví dụ dưới đây chỉ minh họa cách đặt câu hỏi; đánh giá thực tế phải dựa trên workload, giá và yêu cầu đã xác nhận.

| Tiêu chí | Câu hỏi đo lường | Bằng chứng cần có |
|---|---|---|
| Tốc độ | p95/p99, throughput, thời gian khởi động là bao nhiêu? | Benchmark và production metrics |
| Chi phí | TCO theo tháng/năm và theo mỗi request là bao nhiêu? | Báo giá, usage và công sức vận hành |
| Độ tin cậy | RPO/RTO, availability và failure mode nào được hỗ trợ? | Fault test, restore test, SLO |
| An toàn và bảo mật | Hazard, tài sản, đối thủ và đường truy cập nào cần kiểm soát? | Hazard analysis, threat model, access review, security test |
| Đơn giản | Có bao nhiêu thành phần, trạng thái và bước vận hành? | Sơ đồ kiến trúc, runbook, số bước triển khai |

Có thể đặt ngưỡng bắt buộc trước khi chấm điểm. Ví dụ: phương án phải đáp ứng RPO dưới 5 phút và không lưu dữ liệu nhạy cảm ở dạng rõ. Phương án không đạt ràng buộc bị loại dù có tốc độ hoặc chi phí hấp dẫn.

## 24. Quy trình ra quyết định kỹ thuật

Một quy trình thực tế:

1. **Làm rõ mục tiêu:** ai dùng hệ thống, thao tác quan trọng nào và hậu quả khi lỗi.
2. **Đặt ngưỡng đo:** latency, throughput, availability, RPO, RTO, ngân sách và giới hạn bảo mật.
3. **Xác định workload:** kích thước dữ liệu, tỷ lệ đọc/ghi, mức tải đỉnh, phân bố địa lý và tăng trưởng.
4. **Liệt kê failure modes:** máy hỏng, mất mạng, hết dung lượng, credential bị lộ, lỗi triển khai hoặc dữ liệu sai.
5. **Tạo một số phương án:** giữ thiết kế đơn giản trước, thêm thành phần khi có yêu cầu rõ.
6. **Ước lượng TCO và độ phức tạp:** tính cả vận hành, giám sát, cập nhật và phục hồi.
7. **Đo bằng prototype hoặc benchmark:** kiểm tra giả định quan trọng thay vì chỉ dựa trên thông số quảng cáo.
8. **Kiểm tra bảo mật và khôi phục:** thử quyền truy cập, backup restore, failover và xử lý sự cố.
9. **Ghi lại quyết định:** nêu lựa chọn, lý do, phương án bị loại và điều kiện khiến quyết định cần xem lại.
10. **Theo dõi sau triển khai:** so sánh số liệu thực tế với SLO, ngân sách và giả định ban đầu.

Một bản ghi quyết định kiến trúc (Architecture Decision Record, ADR) ngắn giúp nhóm hiểu vì sao chọn phương án và tránh lặp lại tranh luận khi người tham gia thay đổi.

## 25. Khi nào nên tối ưu và khi nào nên giữ đơn giản?

Tối ưu đáng làm khi:

- Đã đo được bottleneck lặp lại.
- Bottleneck ảnh hưởng một SLO hoặc chi phí đáng kể.
- Có cách đo trước/sau đáng tin cậy.
- Lợi ích dự kiến lớn hơn chi phí triển khai và bảo trì.
- Nhóm hiểu được rủi ro và có thể kiểm thử thay đổi.

Nên giữ thiết kế đơn giản khi:

- Chưa có dữ liệu chứng minh vấn đề.
- Tải hiện tại thấp hơn nhiều giới hạn hệ thống.
- Tối ưu làm tăng trạng thái hoặc đường lỗi khó kiểm soát.
- Lợi ích chỉ xuất hiện trong tình huống hiếm và không quan trọng.
- Một lựa chọn chuẩn, được hỗ trợ tốt đã đáp ứng yêu cầu.

Tối ưu quá sớm có thể tạo mã khó hiểu và khóa hệ thống vào một giả định về workload. Nhưng trì hoãn tối ưu vô thời hạn cũng không hợp lý nếu số liệu cho thấy chi phí hoặc độ trễ đã vượt ngưỡng.

## 26. Những sai lầm thường gặp khi đánh giá tradeoff

- **Tối đa hóa một chỉ số:** tốc độ tăng nhưng chi phí, lỗi hoặc vận hành trở nên không chấp nhận được.
- **Dùng trung bình thay cho phân phối:** latency trung bình tốt nhưng p99 rất xấu.
- **Bỏ qua chi phí vận hành:** giải pháp mua rẻ nhưng khó cập nhật, giám sát và khôi phục.
- **Nhầm replication với backup:** xóa nhầm hoặc dữ liệu hỏng được sao chép sang mọi replica.
- **Retry vô hạn:** làm dependency đang lỗi quá tải thêm.
- **Mã hóa mà không quản lý khóa:** dữ liệu được mã hóa nhưng khóa bị lộ hoặc không thể khôi phục.
- **Tách microservices quá sớm:** tăng network call và vận hành trước khi có nhu cầu.
- **Bỏ qua quyền riêng tư của telemetry:** log giúp debug nhưng chứa token hoặc dữ liệu cá nhân.
- **Đánh giá bảo mật chỉ bằng checklist:** không xác định tài sản, đối thủ và đường tấn công thực tế.
- **Không kiểm tra restore/failover:** có backup hoặc replica nhưng chưa chứng minh khôi phục được.
- **Không ghi lại quyết định:** nhóm sau không hiểu giả định và lặp lại các lựa chọn cũ.

## 27. Checklist đánh giá một quyết định hệ thống

Trước khi chấp nhận một thiết kế, hãy trả lời:

- Chức năng và người dùng chính là gì?
- Thuộc tính chất lượng nào là bắt buộc, thuộc tính nào chỉ là ưu tiên?
- Latency, throughput và tail latency được đo ở đâu?
- TCO đã tính hạ tầng, nhân lực, năng lượng, thay đổi và sự cố chưa?
- Những lỗi nào hệ thống phải chịu được?
- RPO, RTO và availability objective là bao nhiêu?
- Dữ liệu nào nhạy cảm và ai được quyền truy cập?
- Khóa, credential và audit log được quản lý thế nào?
- Có thể hiểu và vận hành hệ thống bằng runbook rõ ràng không?
- Phương án có thêm thành phần nào mà chưa có nhu cầu thực tế?
- Các giả định quan trọng đã được benchmark hoặc thử nghiệm chưa?
- Điều kiện nào sẽ khiến nhóm xem lại quyết định?

## 28. Ghi nhớ

- Thiết kế hệ thống luôn có đánh đổi giữa tốc độ, chi phí, độ tin cậy, bảo mật và tính đơn giản.
- Yêu cầu chất lượng phải đo được bằng latency, throughput, availability, RPO, RTO, ngân sách hoặc tiêu chí bảo mật cụ thể.
- Pareto frontier mô tả các phương án mà không thể cải thiện một tiêu chí nếu không làm tiêu chí khác xấu đi.
- Performance gồm latency, throughput, tail latency và mức sử dụng tài nguyên.
- TCO gồm xây dựng, hạ tầng, giấy phép, vận hành, thay đổi và chi phí sự cố.
- Reliability, availability, durability và recoverability là các thuộc tính khác nhau.
- Redundancy tăng khả năng chịu lỗi nhưng làm tăng chi phí và độ phức tạp; replication không thay backup.
- Timeout, retry, backoff, circuit breaker và idempotency cần phối hợp để tránh retry storm.
- Bảo mật có thể thêm chi phí xử lý và vận hành, nhưng phải được thiết kế theo threat model và mức rủi ro.
- Trong hệ phân tán, consistency, latency và availability phụ thuộc mô hình dữ liệu và hành vi khi network partition.
- Microservices có thể giúp mở rộng độc lập nhưng chuyển thêm độ phức tạp sang giao tiếp và vận hành.
- Observability cần cân bằng giá trị điều tra với chi phí, retention và quyền riêng tư.
- Tối ưu nên dựa trên số liệu và bottleneck đã xác định.
- Quyết định kỹ thuật tốt cần nêu rõ mục tiêu, ràng buộc, bằng chứng, rủi ro và điều kiện xem xét lại.

