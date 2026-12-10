# Phân biệt test chức năng với bằng chứng định lượng về thuộc tính chất lượng

Một hệ thống có thể trả về kết quả nghiệp vụ chính xác nhưng vẫn không đáp ứng nhu cầu sử dụng. API có thể trả đúng danh sách đơn hàng, nhưng mất nhiều giây mới phản hồi khi có nhiều người dùng. Một chức năng thanh toán có thể hoạt động đúng trong từng request riêng lẻ, nhưng tỷ lệ lỗi tăng mạnh khi dependency chậm. Một trang đăng nhập có thể thực hiện đúng quy tắc xác thực, nhưng không đáp ứng yêu cầu về khả năng truy cập bằng bàn phím hoặc công nghệ hỗ trợ.

Vì vậy, kiểm thử cần trả lời hai câu hỏi khác nhau:

- **Hệ thống có làm đúng điều được yêu cầu không?** Đây là trọng tâm của kiểm thử chức năng.
- **Hệ thống làm điều đó với mức chất lượng nào trong điều kiện đã xác định?** Đây là trọng tâm của bằng chứng về các thuộc tính chất lượng như hiệu năng, độ tin cậy, khả năng mở rộng, bảo mật, khả năng sử dụng và tương thích.

Một test chức năng thường đối chiếu đầu vào với kết quả hoặc trạng thái mong đợi. Bằng chứng định lượng về thuộc tính chất lượng cần thêm điều kiện đo, workload, metric, ngưỡng chấp nhận, môi trường và dữ liệu quan sát. Hai loại kiểm thử có thể dùng chung một luồng nghiệp vụ, nhưng chúng trả lời các câu hỏi khác nhau.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn cách phân biệt test chức năng với đánh giá thuộc tính chất lượng, chuyển NFR thành tiêu chí đo được, thiết kế phép đo có thể lặp lại và báo cáo bằng chứng đủ rõ để đưa ra quyết định.

## 1. Phân biệt câu hỏi chức năng và câu hỏi chất lượng

Kiểm thử chức năng xác minh hành vi được quy định: hệ thống nhận đầu vào nào, áp dụng quy tắc gì, trả kết quả nào và thay đổi trạng thái ra sao. Bằng chứng về thuộc tính chất lượng đánh giá hệ thống thực hiện hành vi đó với tốc độ, độ ổn định, mức bảo vệ hoặc trải nghiệm như thế nào trong một bối cảnh cụ thể.

Ví dụ với API tìm kiếm đơn hàng:

| Góc nhìn | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| Chức năng | Lọc theo trạng thái PAID có trả đúng đơn đã thanh toán không? | Tập ID, nội dung response và total count |
| Hiệu năng | API có đáp ứng thời gian phản hồi mục tiêu ở tải quy định không? | Latency distribution, p95/p99 và throughput |
| Khả năng mở rộng | Khi tăng số người dùng đồng thời, năng lực xử lý thay đổi ra sao? | Throughput, latency và resource utilization theo từng mức tải |
| Độ tin cậy | API có duy trì tỷ lệ thành công trong khoảng thời gian quan sát không? | Error rate, availability và số lần gián đoạn |
| Khả năng phục hồi | Hệ thống có khôi phục trong thời gian yêu cầu sau khi dependency lỗi không? | Recovery time, backlog drain time và dữ liệu cuối |
| Bảo mật | Người dùng không có quyền có thể truy cập đơn của tenant khác không? | Kết quả kiểm tra quyền, audit evidence và phạm vi dữ liệu |
| Khả năng sử dụng | Người dùng có hoàn thành tác vụ với tỷ lệ và thời gian chấp nhận được không? | Task completion rate, time on task và lỗi thao tác |
| Tương thích | Hành vi có nhất quán trên browser hoặc nền tảng được hỗ trợ không? | Ma trận môi trường và kết quả theo từng môi trường |

Một test có thể vừa kiểm tra chức năng vừa thu thập số liệu chất lượng. Ví dụ, kịch bản checkout dưới tải có thể xác minh đơn vẫn được tạo đúng và đồng thời đo thời gian hoàn thành. Khi báo cáo, cần tách hai oracle: tính đúng đắn nghiệp vụ và ngưỡng chất lượng.

## 2. Test chức năng không thay thế bằng chứng định lượng

Một test chức năng thành công thường chứng minh rằng một trường hợp cụ thể hoạt động đúng. Nó không tự chứng minh hệ thống có thể xử lý số lượng request lớn, duy trì dịch vụ lâu dài hoặc phục hồi sau sự cố.

Ngược lại, một bài đo hiệu năng có throughput cao không chứng minh dữ liệu được ghi đúng. Nếu hệ thống trả response nhanh nhưng tạo đơn trùng, kết quả hiệu năng tốt không làm cho hệ thống đạt yêu cầu.

| Kết quả quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Một request trả đúng response | Trường hợp chức năng đó hoạt động đúng | Hệ thống đáp ứng SLA ở tải cao |
| 100 request tuần tự đều pass | Các trường hợp đã chạy đều pass | Hệ thống chịu được 100 request đồng thời |
| Thời gian trung bình thấp | Trung bình của mẫu đo thấp | Người dùng ở percentile cao có trải nghiệm tốt |
| Không thấy lỗi trong 5 phút | Không ghi nhận lỗi trong khoảng ngắn đó | Availability hoặc reliability dài hạn đạt mục tiêu |
| Một lần restart thành công | Kịch bản restart đó đã phục hồi | Mọi kiểu lỗi hoặc mọi lần failover đều an toàn |
| Không tìm thấy lỗ hổng trong một lần scan | Công cụ không phát hiện lỗ hổng thuộc phạm vi scan | Hệ thống không có lỗ hổng bảo mật |

Hãy ghi rõ giới hạn của kết luận. Bằng chứng chỉ hỗ trợ phạm vi, workload, môi trường, thời gian và cấu hình thực tế đã kiểm tra.

## 3. NFR và thuộc tính chất lượng

Non-functional requirement (NFR) mô tả ràng buộc hoặc mức chất lượng mà hệ thống cần đáp ứng. NFR có thể liên quan đến toàn hệ thống, một dịch vụ, một API, một luồng hoặc một nhóm người dùng.

Các thuộc tính thường gặp:

| Thuộc tính | Nội dung cần đánh giá | Chỉ số hoặc bằng chứng thường dùng |
|---|---|---|
| Performance efficiency | Tốc độ và hiệu quả sử dụng tài nguyên | Latency, throughput, CPU, memory, I/O |
| Capacity / scalability | Khả năng xử lý khi tải hoặc quy mô tăng | Concurrent users, request rate, capacity curve |
| Reliability | Khả năng duy trì hoạt động đúng trong thời gian xác định | Failure rate, availability, error-free interval |
| Resilience / recoverability | Khả năng chịu lỗi và phục hồi | Recovery time, recovery point, backlog drain time |
| Security | Bảo vệ dữ liệu, danh tính và thao tác | Control coverage, vulnerability findings, time to remediate |
| Usability | Mức dễ hoàn thành tác vụ | Task success, time on task, user error rate |
| Accessibility | Khả năng tiếp cận với nhiều nhu cầu sử dụng | WCAG criteria, keyboard coverage, assistive technology checks |
| Compatibility | Khả năng hoạt động trên môi trường được hỗ trợ | Browser/device/OS matrix, interoperability results |
| Maintainability | Khả năng phân tích, thay đổi và kiểm tra hệ thống | Change failure rate, diagnosis time, testability evidence |
| Operability | Khả năng triển khai, giám sát và vận hành | Alert coverage, detection time, deployment/recovery evidence |

Không phải mọi thuộc tính đều có thể tóm tắt bằng một con số. Ví dụ, bảo mật và accessibility cần kiểm tra tiêu chí, quy trình và bằng chứng định tính bên cạnh metric. Con số chỉ có ý nghĩa khi gắn với định nghĩa, phạm vi và phương pháp đo.

## 4. Chuyển NFR thành tiêu chí có thể kiểm chứng

Các câu như “hệ thống phải nhanh”, “phải ổn định”, “dễ sử dụng” hoặc “có khả năng mở rộng” chưa đủ để thiết kế test. Cần chuyển chúng thành điều kiện có thể đo hoặc đánh giá nhất quán.

Một tiêu chí NFR nên nêu:

1. **Đối tượng:** hệ thống, endpoint, luồng hoặc nhóm người dùng nào.
2. **Điều kiện:** tải, dữ liệu, môi trường, thời gian và trạng thái nào.
3. **Metric:** đại lượng nào được đo và cách tính ra sao.
4. **Ngưỡng:** mức đạt, mức cảnh báo hoặc giới hạn không được vượt.
5. **Phạm vi:** percentile, nhóm người dùng, tenant, region hoặc phiên bản nào.
6. **Thời gian quan sát:** một lần chạy, một giờ, một ngày hay cửa sổ dài hơn.
7. **Phương pháp:** công cụ, điểm đo, cách lấy mẫu và cách loại dữ liệu bất thường.
8. **Điều kiện kết luận:** khi nào pass, fail hoặc inconclusive.

Ví dụ yêu cầu mơ hồ:

> API tìm kiếm phải nhanh khi có nhiều người dùng.

Ví dụ yêu cầu có thể kiểm chứng:

> Trong môi trường staging có cấu hình tương đương production, với dataset 2 triệu bản ghi và tải ổn định 300 request/giây trong 30 phút, p95 thời gian phản hồi của API tìm kiếm không vượt 400 ms, p99 không vượt 900 ms và tỷ lệ response 5xx dưới 0,5%.

Các con số trên chỉ minh họa cách viết tiêu chí; dự án phải lấy ngưỡng từ SLA, SLO, nhu cầu người dùng, phân tích rủi ro hoặc quyết định sản phẩm. Không tự chọn số đo rồi coi đó là yêu cầu đã được phê duyệt.

### 4.1. Ví dụ chuyển đổi NFR

| Yêu cầu ban đầu | Cần làm rõ | Tiêu chí đo được |
|---|---|---|
| Trang phải tải nhanh | Trang nào, thiết bị nào, mạng nào, đo chỉ số nào? | LCP hoặc thời gian hiển thị theo percentile và profile thiết bị/mạng |
| Hệ thống phải ổn định | Đo trong bao lâu, lỗi nào được tính? | Availability hoặc error rate trong cửa sổ thời gian xác định |
| Có thể mở rộng | Tăng tải theo cách nào, giới hạn nào? | Throughput và latency theo từng mức concurrency |
| Phục hồi nhanh | Sau lỗi gì, đo từ mốc nào đến mốc nào? | RTO và thời gian phục hồi dịch vụ/dữ liệu |
| Dữ liệu không bị mất | Loại dữ liệu nào, sự cố nào, mức mất chấp nhận được? | RPO và đối chiếu dữ liệu sau phục hồi |
| Dễ sử dụng | Ai thực hiện, tác vụ nào, tiêu chí thành công? | Task success rate, time on task và user error rate |
| An toàn | Threat và control nào thuộc phạm vi? | Test control, coverage và kết quả kiểm tra bảo mật |

Nếu chưa có ngưỡng được thống nhất, ghi nhận đây là khoảng trống yêu cầu. Có thể đo baseline để cung cấp dữ liệu cho quyết định, nhưng không tự biến baseline thành SLA.

## 5. Định nghĩa metric trước khi đo

Metric phải có định nghĩa rõ. Cùng tên “response time” có thể được đo từ client, gateway hoặc server và tạo ra các kết quả khác nhau.

| Metric | Định nghĩa cần chốt | Lưu ý |
|---|---|---|
| Response time / latency | Thời gian từ mốc bắt đầu đến mốc kết thúc được chọn | Ghi rõ đo tại client hay server |
| Throughput | Số thao tác hoàn tất thành công trong một đơn vị thời gian | Phân biệt request nhận được với request hoàn tất |
| Error rate | Tỷ lệ thao tác lỗi trên tổng thao tác thuộc mẫu | Xác định mã nào được tính là lỗi |
| Availability | Tỷ lệ thời gian dịch vụ đáp ứng điều kiện sẵn sàng | Định nghĩa probe, cửa sổ và planned downtime |
| CPU utilization | Mức sử dụng CPU trong khoảng đo | Cần biết tổng core và container limit |
| Memory usage | Bộ nhớ resident/heap/working set theo định nghĩa | Theo dõi xu hướng và mức tăng liên tục |
| Queue lag | Độ trễ hoặc số lượng message đang chờ | Nêu rõ đo tuổi message hay backlog count |
| Recovery time | Thời gian từ sự cố được xác nhận đến khi đạt điều kiện phục hồi | Định nghĩa thời điểm bắt đầu/kết thúc |
| Task completion rate | Tỷ lệ người tham gia hoàn thành tác vụ theo tiêu chí | Cần xác định nhóm người dùng và số lần thử |
| Vulnerability remediation time | Thời gian từ phát hiện tới khắc phục được xác minh | Phân loại mức độ và quy tắc bắt đầu tính |

### 5.1. Latency không chỉ có một con số

Latency thường có phân phối. Average có thể thấp dù một nhóm request rất chậm. Vì vậy, báo cáo nên xem xét:
- p50: một nửa request hoàn tất trong thời gian này hoặc nhanh hơn.
- p90/p95: phản ánh phần đuôi của phân phối.
- p99: giúp quan sát các request chậm hiếm gặp trong mẫu đủ lớn.
- Maximum: hữu ích để phát hiện outlier nhưng nhạy với một điểm bất thường.

Không dùng p99 với mẫu quá nhỏ rồi diễn giải như một ước lượng ổn định. Ghi số lượng mẫu và cửa sổ đo cùng percentile.

### 5.2. Throughput và tỷ lệ lỗi

Throughput cần đếm thao tác hoàn tất theo đúng định nghĩa. Một server có thể nhận nhiều request nhưng xử lý không xong; request pending hoặc bị timeout không nên được tính là giao dịch thành công.

Error rate cần phân loại:
- Lỗi phía client do input không hợp lệ.
- Lỗi nghiệp vụ được dự kiến.
- Lỗi server hoặc dependency.
- Timeout và cancellation.
- Request bị từ chối do rate limit.

Nếu mục tiêu là reliability của service, không nên gộp business rejection hợp lệ vào server error mà không có lý do.

## 6. Thiết kế bằng chứng hiệu năng

Performance testing đánh giá thời gian phản hồi, throughput và tài nguyên trong một workload cụ thể. Bài đo cần mô tả cả tải lẫn dữ liệu, vì cùng một hệ thống có thể có kết quả rất khác khi truy vấn đơn giản, dataset lớn hoặc cache nóng.

### 6.1. Các loại workload

| Loại test | Mục tiêu | Đặc điểm |
|---|---|---|
| Baseline | Biết hiệu năng ở điều kiện chuẩn | Tải thấp hoặc profile tham chiếu |
| Load test | Đánh giá ở tải dự kiến | Workload gần mô hình sử dụng |
| Stress test | Tìm điểm suy giảm hoặc giới hạn | Tăng tải vượt mức dự kiến có kiểm soát |
| Spike test | Đánh giá khi tải tăng/giảm đột ngột | Thay đổi nhanh request rate hoặc concurrency |
| Soak / endurance test | Phát hiện suy giảm theo thời gian | Duy trì tải trong thời gian dài |
| Capacity test | Ước lượng năng lực tối đa đáp ứng tiêu chí | Tăng tải theo bước và đo ngưỡng |
| Volume test | Đánh giá với khối lượng dữ liệu lớn | Dataset và kích thước lưu trữ đáng kể |

Mỗi loại trả lời một câu hỏi khác. Một load test pass không chứng minh soak test hoặc spike test cũng pass.

### 6.2. Xác định workload

Workload nên mô tả:
- Số người dùng hoặc client đồng thời.
- Request rate và phân bố request theo endpoint.
- Tỷ lệ đọc/ghi.
- Kích thước payload.
- Dataset size và phân bố dữ liệu.
- Cache warm/cold.
- Think time hoặc thời gian nghỉ giữa thao tác.
- Thời lượng ramp-up, steady state và ramp-down.
- Tỷ lệ lỗi hoặc retry có chủ đích nếu cần.

Tránh dùng một con số “1000 users” mà không nói đó là virtual users đồng thời, session đang mở hay request mỗi giây. Các khái niệm này không tương đương.

### 6.3. Đo cả hiệu năng và tính đúng đắn

Trong bài đo tải, cần có assertion để xác minh hệ thống vẫn xử lý đúng:
- Không tạo giao dịch trùng.
- Không mất hoặc nhân đôi bản ghi.
- Không vi phạm invariant.
- Tổng count và trạng thái nhất quán.
- Không có lỗi dữ liệu bị che bởi response thành công.

Nếu chỉ đo latency và throughput, hệ thống có thể đạt số liệu tốt bằng cách bỏ qua hoặc xử lý sai một phần request.

## 7. Thiết kế bằng chứng độ tin cậy và tính sẵn sàng

Reliability đánh giá khả năng thực hiện chức năng đúng trong một khoảng thời gian và điều kiện nhất định. Availability đánh giá mức dịch vụ sẵn sàng sử dụng theo định nghĩa đã thống nhất. Hai thuộc tính liên quan nhưng không đồng nhất.

### 7.1. Availability

Một công thức thường dùng:

~~~text
Availability = Uptime / (Uptime + Downtime) x 100%
~~~

Cần xác định:
- Uptime được tính khi health endpoint trả lời hay khi luồng nghiệp vụ thực sự hoạt động?
- Downtime bắt đầu khi lỗi đầu tiên xuất hiện hay khi SLI vượt ngưỡng?
- Planned maintenance có được loại trừ không?
- Partial availability theo region hoặc feature được tính thế nào?
- Cửa sổ đo là tháng, quý hay một khoảng khác?

Health check trả 200 không đủ nếu người dùng không thể hoàn thành giao dịch chính. Nên có synthetic transaction hoặc SLI phản ánh trải nghiệm và luồng nghiệp vụ quan trọng.

### 7.2. Reliability và failure rate

Có thể theo dõi:
- Tỷ lệ request thành công.
- Tỷ lệ transaction hoàn tất đúng.
- Số incident hoặc failure trong cửa sổ đo.
- Mean time between failures (MTBF) nếu định nghĩa và dữ liệu phù hợp.
- Số lần retry và tỷ lệ retry thành công.
- Tỷ lệ job hoàn thành trước deadline.

Không nên chỉ dùng số request 2xx để đo reliability. Response 2xx có thể chứa kết quả sai hoặc thao tác chưa hoàn tất. Cần đối chiếu với trạng thái và kết quả nghiệp vụ.

### 7.3. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian phục hồi mục tiêu sau sự cố.
- **RPO (Recovery Point Objective):** mức dữ liệu có thể mất tối đa theo thời gian hoặc điểm khôi phục.

Ví dụ, nếu RTO là 30 phút, test cần đo từ mốc sự cố được xác định tới lúc dịch vụ đáp ứng điều kiện phục hồi. Nếu RPO là 5 phút, sau restore/failover cần đối chiếu dữ liệu để xác định phần mất có vượt ngưỡng không.

Các mục tiêu này cần được phê duyệt theo nghiệp vụ. Test không tự đặt RTO/RPO chỉ từ khả năng hiện tại của hệ thống.

## 8. Bằng chứng khả năng mở rộng và sức chứa

Scalability đánh giá cách năng lực hệ thống thay đổi khi tăng tài nguyên hoặc tải. Capacity đánh giá giới hạn mà hệ thống vẫn đáp ứng tiêu chí đã đặt.

Một phép đo có thể tăng concurrency theo từng bậc, ví dụ 50, 100, 200, 400 client, rồi ghi:
- Throughput thành công.
- p50/p95/p99 latency.
- Error rate.
- CPU, memory, database connections.
- Queue lag và dependency saturation.

Đường cong kết quả cho thấy hệ thống tăng năng lực tuyến tính, tăng chậm dần hay bão hòa. Nếu tăng gấp đôi client nhưng throughput gần như không đổi và latency tăng mạnh, có thể đã chạm bottleneck.

Không suy ra scalability chỉ từ một điểm tải. Cần nhiều mức tải và cấu hình tài nguyên được ghi rõ.

## 9. Bằng chứng bảo mật

Security testing xác minh các kiểm soát bảo vệ danh tính, dữ liệu, tính toàn vẹn và ranh giới tin cậy. Một số kết quả có thể định lượng, nhưng không có một “security score” duy nhất chứng minh hệ thống an toàn.

Bằng chứng có thể gồm:
- Tỷ lệ endpoint được bao phủ bởi kiểm tra authentication/authorization.
- Số phát hiện theo mức độ và trạng thái xử lý.
- Thời gian từ phát hiện tới khắc phục được xác minh.
- Kết quả kiểm tra dependency, secret và cấu hình.
- Kết quả kiểm thử phân quyền theo role/tenant.
- Tỷ lệ request bị từ chối đúng khi không đủ quyền.
- Bằng chứng audit log và khả năng truy vết.

Không dùng số lượng lỗ hổng bằng 0 từ một công cụ scan làm bằng chứng duy nhất. Cần nêu phạm vi scan, loại kiểm tra, phiên bản công cụ, cấu hình và giới hạn phát hiện. Kiểm tra bảo mật còn cần review thiết kế, threat modeling và xác minh thủ công khi phù hợp.

## 10. Bằng chứng usability và accessibility

Usability thường cần người dùng thực hiện tác vụ thực tế. Có thể định lượng:
- Task success rate.
- Time on task.
- Tỷ lệ lỗi thao tác.
- Tỷ lệ bỏ dở.
- Số lần cần trợ giúp.
- Mức độ hài lòng theo thang đo được định nghĩa.

Kết quả cần mô tả nhóm người tham gia, kinh nghiệm, thiết bị, tác vụ và cách chọn mẫu. Một nhóm nhỏ không đại diện cho mọi người dùng.

Accessibility cần kiểm tra tiêu chí cụ thể như điều hướng bàn phím, thứ tự focus, tên accessible, độ tương phản, cấu trúc heading và khả năng dùng screen reader. Có thể báo cáo số tiêu chí đạt/tổng tiêu chí được kiểm tra, nhưng tỷ lệ này không thay thế việc mô tả mức độ nghiêm trọng và ảnh hưởng của từng lỗi.

## 11. Bằng chứng compatibility và interoperability

Compatibility đánh giá hệ thống trên các browser, OS, thiết bị, runtime hoặc phiên bản được hỗ trợ. Interoperability tập trung vào khả năng trao đổi dữ liệu và phối hợp với hệ thống khác.

Một test plan nên xác định:
- Ma trận phiên bản được hỗ trợ.
- Thiết bị hoặc browser đại diện.
- API version và schema version.
- Locale, timezone và encoding.
- Giao thức, authentication và TLS profile.
- Kết quả chức năng và khác biệt hiển thị/hành vi.

Không cần kiểm tra mọi tổ hợp nếu số lượng quá lớn. Chọn tổ hợp theo mức sử dụng, rủi ro và khác biệt kỹ thuật; ghi rõ phần nào chưa được kiểm tra.

## 12. Môi trường và tính hợp lệ của phép đo

Một số đo chỉ có ý nghĩa khi môi trường được mô tả. Kết quả trên laptop của tester không thể tự động đại diện cho production cluster.

Ghi nhận:
- CPU, memory, disk và network.
- Số instance, container limit và autoscaling policy.
- Phiên bản OS, runtime, database, broker và dependency.
- Cấu hình cache, connection pool và thread pool.
- Dataset size, data distribution và trạng thái cache.
- Vùng triển khai, network path và latency giữa các thành phần.
- Monitoring agent và overhead của công cụ đo.
- Phiên bản ứng dụng, commit/build và cấu hình feature flag.

Nếu staging nhỏ hơn production, ghi rõ khác biệt và tránh ngoại suy quá mức. Khi môi trường thay đổi giữa các lần chạy, kết quả có thể không so sánh trực tiếp được.

### 12.1. Instrumentation và điểm đo

Xác định nơi thu metric:
- Client-side: thời gian người dùng thực sự chờ, gồm network.
- Gateway: thời gian request qua gateway.
- Server-side: thời gian xử lý bên trong service.
- Dependency-side: thời gian gọi database hoặc provider.
- End-to-end: từ trigger tới kết quả nghiệp vụ cuối.

Dùng trace/correlation ID để nối các đoạn thời gian. Nếu chỉ đo server handler, có thể bỏ qua queue wait, gateway delay hoặc thời gian chờ dependency.

## 13. Phương pháp lấy mẫu và diễn giải số liệu

Kết quả đo có thể dao động do warm-up, cache, JIT, network, background jobs hoặc tải môi trường. Cần thiết kế cách lấy mẫu phù hợp.

### 13.1. Warm-up và steady state

Với runtime có JIT hoặc cache, giai đoạn đầu có thể chậm hơn. Xác định rõ:
- Warm-up có được tính vào kết quả không.
- Khi nào bắt đầu steady state.
- Có reset cache giữa các lần chạy không.
- Có bỏ các mẫu đầu không, và lý do.
- Thời gian giữ tải ổn định là bao lâu.

Không loại bỏ outlier chỉ vì nó làm kết quả xấu. Nếu loại, phải có quy tắc định trước và lưu cả số liệu gốc.

### 13.2. Lặp lại và độ tin cậy thống kê

- Chạy nhiều lần khi biến thiên có ý nghĩa.
- Ghi số mẫu và phân phối.
- So sánh median và percentile thay vì chỉ average.
- Dùng confidence interval hoặc phương pháp thống kê phù hợp khi cần kết luận khác biệt.
- Không kết luận cải thiện từ một lần chạy hoặc chênh lệch nhỏ hơn độ dao động tự nhiên.
- Giữ workload và cấu hình giống nhau khi so sánh hai phiên bản.

### 13.3. Tránh các cách diễn giải sai

| Cách làm sai | Vì sao không đủ | Cách làm tốt hơn |
|---|---|---|
| Chỉ báo cáo average latency | Che giấu tail latency | Báo cáo p50/p95/p99 và số mẫu |
| Chỉ chạy một lần | Không biết độ dao động | Lặp lại theo protocol |
| Không ghi workload | Không thể so sánh | Ghi request mix, concurrency và duration |
| Đo trên môi trường khác nhau | Kết quả bị nhiễu bởi cấu hình | Chuẩn hóa môi trường hoặc nêu khác biệt |
| Bỏ qua error rate | Latency tốt có thể do request fail nhanh | Báo cáo latency và tỷ lệ lỗi cùng nhau |
| Dùng số người dùng thay cho request rate | Không mô tả tải thực tế | Ghi concurrency, think time và RPS |
| Bỏ qua dữ liệu cuối | Không biết test tải có làm sai nghiệp vụ | Kiểm tra integrity sau bài đo |

## 14. Ví dụ thiết kế bằng chứng định lượng cho API tìm kiếm

Giả sử yêu cầu minh họa:
- Dataset: 2 triệu đơn hàng.
- Workload: 300 request/giây.
- Duration: 30 phút sau warm-up.
- p95 latency không vượt 400 ms.
- p99 latency không vượt 900 ms.
- 5xx error rate dưới 0,5%.
- Không có duplicate hoặc missing record do xử lý đồng thời.

Các ngưỡng này là ví dụ minh họa, không phải chuẩn chung.

### 14.1. Chuẩn bị workload

- 50% request tìm theo trạng thái và khoảng thời gian.
- 30% request tìm theo customer ID.
- 20% request phân trang và sort nhiều trường.
- Dùng dataset có phân bố thực tế và một số trường hợp filter hiếm.
- Ghi cache warm/cold và giới hạn database connection.
- Tạo tải từ generator độc lập với service được đo.

### 14.2. Metric và oracle

| Metric | Ngưỡng minh họa | Nguồn đo |
|---|---:|---|
| p95 latency | ≤ 400 ms | Load generator |
| p99 latency | ≤ 900 ms | Load generator |
| Throughput | ≥ 300 successful req/s | Load generator và server metrics |
| 5xx rate | < 0,5% | Gateway/server metrics |
| CPU | Ghi nhận theo instance, đối chiếu limit | Container metrics |
| Memory | Không tăng liên tục ngoài dự kiến | Runtime/container metrics |
| Data integrity | Không duplicate/missing theo invariant | Database reconciliation |

### 14.3. Tách test chức năng khỏi NFR oracle

Trong cùng workload:
- Oracle chức năng: mỗi response có filter, sort, pagination đúng; không trả dữ liệu ngoài quyền.
- Oracle chất lượng: latency và error rate nằm trong ngưỡng.
- Oracle toàn vẹn: dữ liệu cuối không có duplicate hoặc mất bản ghi do concurrency.

Kết quả chỉ pass toàn bộ khi tất cả oracle bắt buộc đều đạt. Nếu chức năng đúng nhưng p99 vượt ngưỡng, test chức năng pass còn NFR performance fail.

## 15. Ma trận test chức năng và bằng chứng NFR

| Luồng | Test chức năng | Bằng chứng thuộc tính chất lượng |
|---|---|---|
| Đăng nhập | Credential hợp lệ/không hợp lệ trả đúng trạng thái | Latency, capacity, accessibility, security controls |
| Tìm kiếm | Filter/sort trả đúng tập kết quả | p95/p99, throughput, resource usage |
| Thanh toán | Trạng thái và số tiền đúng, không thu trùng | Reliability, recovery, timeout behavior |
| Xuất báo cáo | File có nội dung và định dạng đúng | Completion time, capacity, queue lag |
| Upload | File được lưu đúng checksum và metadata | Throughput, size limit, recovery sau ngắt kết nối |
| Đồng bộ dữ liệu | Mapping và conflict resolution đúng | Backlog drain time, convergence time, resource use |
| Phân quyền | User chỉ truy cập resource được phép | Authorization coverage, audit evidence, security findings |

Ma trận này giúp tránh việc một bộ regression chức năng được dùng như bằng chứng cho tất cả thuộc tính chất lượng.

## 16. Viết test case NFR có thể truy vết

Một test case NFR nên có:
- NFR ID và nguồn yêu cầu.
- Thuộc tính chất lượng.
- Hệ thống/luồng/endpoint được đo.
- Workload hoặc điều kiện sử dụng.
- Metric và định nghĩa đo.
- Ngưỡng và đơn vị.
- Môi trường/cấu hình.
- Thời lượng, warm-up và số lần lặp.
- Công cụ và vị trí đo.
- Expected quantitative result.
- Functional/data integrity assertions đi kèm.
- Evidence artifact.
- Giới hạn và rủi ro của phép đo.

Ví dụ:

| Trường | Giá trị minh họa |
|---|---|
| Test ID | NFR-PERF-API-01 |
| Requirement ID | NFR-SEARCH-01 |
| Attribute | Performance efficiency |
| Target | GET /orders |
| Workload | 300 RPS, request mix đã định nghĩa |
| Dataset | 2 triệu bản ghi |
| Duration | 5 phút warm-up, 30 phút steady state |
| Metrics | p95, p99, throughput, 5xx rate, CPU, memory |
| Threshold | p95 ≤ 400 ms; p99 ≤ 900 ms; 5xx < 0,5% |
| Environment | Staging, cấu hình được ghi trong run artifact |
| Oracle | Tất cả metric đạt ngưỡng; response và data integrity assertions pass |
| Evidence | Raw latency samples, dashboard export, build ID, workload config |
| Limitation | Kết quả chỉ áp dụng cho cấu hình và workload đã mô tả |

## 17. Báo cáo bằng chứng và kết luận

Một báo cáo NFR cần cho phép người đọc hiểu điều gì đã được đo, trong điều kiện nào và kết luận có giới hạn ra sao.

Nên bao gồm:
1. NFR và ngưỡng được phê duyệt.
2. Build, cấu hình và môi trường.
3. Workload, dataset và thời lượng.
4. Công cụ, instrumentation và điểm đo.
5. Metric, percentile, số mẫu và error rate.
6. Biểu đồ theo thời gian và phân phối nếu phù hợp.
7. Functional/data integrity result.
8. Sai lệch so với baseline hoặc lần chạy trước.
9. Giới hạn và điều kiện chưa được kiểm tra.
10. Kết luận pass, fail hoặc inconclusive.

### 17.1. Trạng thái kết quả

- **Pass:** mọi tiêu chí bắt buộc được đo hợp lệ và nằm trong ngưỡng.
- **Fail:** ít nhất một tiêu chí bắt buộc vượt ngưỡng hoặc invariant bị vi phạm.
- **Inconclusive:** phép đo không đủ mẫu, môi trường không ổn định, injector/monitoring lỗi hoặc điều kiện workload không đạt.
- **Not run:** chưa thực hiện phép đo.
- **Not applicable:** thuộc tính không áp dụng, có lý do được ghi nhận.

Không đổi inconclusive thành pass chỉ vì không có lỗi hiển thị. Thiếu bằng chứng không phải bằng chứng đạt.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng test chức năng để kết luận hiệu năng | Không có workload và metric định lượng | Thiết kế performance test riêng |
| Dùng throughput cao làm bằng chứng duy nhất | Có thể bỏ sót lỗi và tail latency | Kết hợp latency, error rate và correctness |
| Chỉ đo average | Che giấu nhóm request chậm | Báo cáo percentile và số mẫu |
| NFR không có ngưỡng | Không thể kết luận pass/fail | Thống nhất tiêu chí với stakeholder |
| Không mô tả môi trường | Kết quả không thể tái lập | Ghi cấu hình và phiên bản |
| Chạy tải nhưng không kiểm tra dữ liệu | Hệ thống có thể nhanh nhưng sai | Kiểm tra invariant và persisted state |
| Coi scan không phát hiện lỗi là bảo mật tuyệt đối | Phạm vi công cụ bị hiểu quá rộng | Ghi coverage và giới hạn phương pháp |
| Dùng mẫu người dùng không đại diện | Kết luận usability sai lệch | Mô tả participant profile và sampling |
| So sánh hai build với workload khác nhau | Không biết nguyên nhân chênh lệch | Chuẩn hóa điều kiện và lặp lại |
| Không lưu raw evidence | Khó review hoặc điều tra | Lưu artifact, cấu hình và metric gốc |

## 19. Quy trình thiết kế kiểm thử NFR

1. **Thu thập NFR:** xác định nguồn, stakeholder, luồng và mức ưu tiên.
2. **Làm rõ điều kiện:** workload, dữ liệu, môi trường, thời gian và nhóm người dùng.
3. **Chọn thuộc tính:** performance, reliability, scalability, security, usability, accessibility hoặc compatibility.
4. **Định nghĩa metric:** đơn vị, điểm đo, cách tính và nguồn dữ liệu.
5. **Thống nhất ngưỡng:** SLA/SLO hoặc acceptance criteria được phê duyệt.
6. **Thiết kế workload/method:** profile tải, kịch bản người dùng, fault hoặc môi trường đại diện.
7. **Thiết lập baseline:** xác minh môi trường và luồng chức năng trước khi đo.
8. **Chạy và thu bằng chứng:** lưu raw samples, logs, traces, metrics và cấu hình.
9. **Kiểm tra correctness:** xác minh dữ liệu, response và invariant song song.
10. **Đánh giá thống kê:** percentile, số mẫu, biến thiên và giới hạn.
11. **Kết luận:** pass, fail, inconclusive hoặc not run theo tiêu chí.
12. **Truy vết:** liên kết NFR ID, test ID, build, artifact và quyết định chấp nhận rủi ro.

### 19.1. Checklist review

- Câu hỏi chức năng và câu hỏi chất lượng đã được tách rõ chưa?
- NFR có nguồn yêu cầu và phạm vi cụ thể không?
- Metric có định nghĩa, đơn vị và điểm đo rõ không?
- Ngưỡng đã được stakeholder phê duyệt chưa?
- Workload và dataset có đại diện cho mục tiêu không?
- Môi trường, phiên bản và cấu hình đã được ghi chưa?
- Có warm-up, steady state và thời lượng phù hợp không?
- Có đủ mẫu để diễn giải percentile không?
- Có đo error rate và correctness song song không?
- Có kiểm tra dữ liệu và invariant sau bài đo không?
- Phương pháp có thể lặp lại và so sánh không?
- Giới hạn của bằng chứng có được ghi rõ không?
- Test result có truy vết tới NFR và artifact không?

## 20. Kết luận

Kiểm thử chức năng xác minh hệ thống thực hiện đúng hành vi được yêu cầu. Bằng chứng định lượng về thuộc tính chất lượng đánh giá mức độ hệ thống thực hiện hành vi đó trong điều kiện cụ thể, dựa trên metric, workload, ngưỡng và phương pháp đo được định nghĩa rõ.

Một response đúng không chứng minh API đủ nhanh; throughput cao không chứng minh dữ liệu đúng; một lần restart thành công không chứng minh khả năng phục hồi trong mọi sự cố. Hãy tách các oracle, kiểm tra correctness song song với metric chất lượng và ghi rõ môi trường, workload, số mẫu cùng giới hạn kết luận. Khi NFR được chuyển thành tiêu chí đo được và kết quả được truy vết tới yêu cầu, nhóm có thể đưa ra quyết định chất lượng dựa trên bằng chứng thay vì cảm nhận.
