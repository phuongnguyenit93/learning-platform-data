# Khi nào cần học sâu thêm về chiến lược, thiết kế hoặc loại kiểm thử chuyên biệt

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết dấu hiệu cho thấy các phương pháp kiểm thử nền tảng chưa đủ để kiểm soát rủi ro của sản phẩm.
2. Phân biệt nhu cầu học sâu về test strategy, test design và các loại kiểm thử chuyên biệt.
3. Chọn hướng học tiếp theo dựa trên vấn đề cần giải quyết, bằng chứng hiện có và rủi ro của miền nghiệp vụ.
4. Giải thích các khái niệm nền cần có trước khi đi sâu vào performance, security, accessibility, compatibility và data testing.
5. Xác định các rủi ro đặc thù theo domain như thanh toán, danh tính, dữ liệu, marketplace và ứng dụng đa nền tảng.
6. Lập lộ trình học tập theo mức độ ưu tiên, từ kiến thức nền đến kỹ thuật và công cụ chuyên môn.
7. Áp dụng quyết định chọn phạm vi kiểm thử vào một tình huống phát hành sản phẩm thực tế.

## 1. Vì sao kiến thức kiểm thử nền tảng đôi khi chưa đủ?

Các kiến thức nền tảng như phân biệt error, defect và failure; verification và validation; test levels; test types; test case; dữ liệu; môi trường; assertion và báo cáo lỗi tạo nên cách làm việc chung. Chúng giúp người học biết cách đặt câu hỏi, tạo tình huống, thực thi và ghi nhận bằng chứng.

Tuy nhiên, một sản phẩm thực tế có thể chứa nhiều rủi ro mà một bộ test chức năng thông thường không thể phát hiện. Một trang thanh toán có thể hoạt động đúng với một người dùng nhưng chậm hoặc thất bại khi hàng nghìn người cùng thao tác. Một API có thể trả đúng dữ liệu cho tài khoản hợp lệ nhưng để lộ dữ liệu giữa hai tenant. Một giao diện có thể hiển thị đúng bằng chuột nhưng không thể sử dụng bằng bàn phím hoặc trình đọc màn hình. Một bản cập nhật có thể chạy qua các test chức năng nhưng làm sai lệch dữ liệu lịch sử sau migration.

Khi gặp những tình huống như vậy, câu hỏi không còn chỉ là “cần thêm test case nào?”. Nhóm cần xác định **loại bất định và rủi ro nào chưa được kiểm soát**, rồi chọn đúng hướng học sâu:

- **Test strategy (chiến lược kiểm thử):** cần quyết định kiểm thử điều gì, ở đâu, bằng cách nào, với nguồn lực và mức rủi ro nào.
- **Test design (thiết kế kiểm thử):** cần tìm các điều kiện, tổ hợp, trạng thái, dữ liệu và oracle phù hợp để phát hiện sai lệch.
- **Specialized testing (kiểm thử chuyên biệt):** cần kiến thức, tiêu chí, kỹ thuật hoặc công cụ chuyên môn cho một thuộc tính chất lượng hay miền rủi ro cụ thể.

Ba hướng này bổ trợ nhau. Một chiến lược tốt có thể yêu cầu kiểm thử bảo mật; thiết kế kiểm thử bảo mật lại cần kỹ thuật threat modeling và kiểm tra quyền. Không phải lúc nào cũng chọn đúng một hướng duy nhất, nhưng cần nhận diện hướng giải quyết vấn đề chính trước để tránh học công cụ rời rạc mà không biết dùng vào rủi ro nào.

## 2. Ba hướng học sâu khác nhau ở câu hỏi cần trả lời

### 2.1. Học sâu về test strategy khi cần quyết định phạm vi và cách tiếp cận

Test strategy trả lời các câu hỏi ở mức tổ chức và sản phẩm:

- Rủi ro chất lượng quan trọng nhất là gì?
- Phần nào cần kiểm thử ở unit, component, integration, system hoặc acceptance level?
- Thuộc tính chất lượng nào cần được xác minh?
- Cần môi trường, dữ liệu, thiết bị và dịch vụ phụ thuộc nào?
- Kiểm thử thủ công và tự động được phân bổ ra sao?
- Ai chịu trách nhiệm, khi nào bắt đầu và điều kiện kết thúc là gì?
- Rủi ro nào còn lại cần được chấp nhận hoặc giảm thiểu?

Hãy học sâu về strategy khi nhóm chưa thống nhất được phạm vi, thiếu căn cứ để phân bổ công sức, test bị trùng lặp giữa các cấp hoặc những rủi ro lớn không có chủ sở hữu.

Ví dụ: một nền tảng thương mại điện tử chuẩn bị mở bán chiến dịch lớn. Nhóm có hàng trăm test chức năng nhưng chưa xác định workload, giới hạn tải, phạm vi kiểm thử payment provider, browser support và điều kiện dừng phát hành. Đây là vấn đề chiến lược trước khi là vấn đề viết thêm test case.

### 2.2. Học sâu về test design khi đã biết phạm vi nhưng chưa biết kiểm tra đủ tốt

Test design tập trung vào cách chuyển test basis và rủi ro thành điều kiện kiểm thử cụ thể:

- Phân vùng tương đương và giá trị biên.
- Bảng quyết định và tổ hợp điều kiện.
- State transition và event sequence.
- Pairwise hoặc combinatorial testing.
- Use case, scenario và exploratory testing.
- Risk-based test design.
- Test oracle, expected result và coverage criteria.

Hãy học sâu về design khi yêu cầu có nhiều quy tắc, trạng thái, tổ hợp hoặc trường hợp biên; test hiện tại bỏ sót defect dù coverage cấu trúc cao; hoặc nhóm không giải thích được vì sao chọn một tập test case cụ thể.

Ví dụ: quy tắc voucher phụ thuộc vai trò khách hàng, khu vực, thời hạn, giá trị giỏ hàng, loại sản phẩm và số lần sử dụng. Viết vài test happy path không đủ. Nhóm cần học bảng quyết định, phân vùng dữ liệu, giá trị biên và kỹ thuật giảm tổ hợp có kiểm soát.

### 2.3. Học sâu về loại kiểm thử chuyên biệt khi rủi ro thuộc một thuộc tính chất lượng riêng

Một số rủi ro cần phương pháp đo và tiêu chí chuyên môn:

- Performance testing cho tải, độ trễ, thông lượng và khả năng mở rộng.
- Security testing cho xác thực, phân quyền, bảo vệ dữ liệu và khả năng chống khai thác.
- Accessibility testing cho khả năng sử dụng bởi người có nhu cầu tiếp cận khác nhau.
- Compatibility testing cho sự khác biệt giữa trình duyệt, hệ điều hành, thiết bị, cấu hình và phiên bản.
- Data testing cho chất lượng, tính toàn vẹn, tính nhất quán, migration và vòng đời dữ liệu.

Hãy đi sâu vào loại chuyên biệt khi yêu cầu, sự cố, domain hoặc bằng chứng cho thấy một thuộc tính cụ thể có rủi ro mà kiểm thử chức năng cơ bản không thể đánh giá đầy đủ.

## 3. Dấu hiệu cho thấy phương pháp nền tảng chưa đủ

Không cần đợi tới khi xảy ra sự cố lớn mới học sâu. Những dấu hiệu sau cho biết nhóm nên xem xét mở rộng kỹ năng.

| Dấu hiệu quan sát | Khoảng trống có thể có | Hướng học nên cân nhắc |
| --- | --- | --- |
| Không thống nhất chức năng nào phải test trước release | Thiếu cách ưu tiên và phân bổ phạm vi | Test strategy, risk-based testing |
| Test case tăng nhanh nhưng vẫn bỏ sót tổ hợp quy tắc | Thiết kế test chưa có kỹ thuật phù hợp | Decision table, pairwise, state transition |
| Test PASS ở tải thấp nhưng production timeout khi đông người dùng | Chưa đo thuộc tính hiệu năng | Performance testing |
| Người dùng có quyền thấp truy cập được dữ liệu nhạy cảm | Chưa kiểm soát threat, trust boundary và authorization | Security testing |
| Giao diện hoạt động bằng chuột nhưng không dùng được bằng bàn phím | Chưa kiểm tra accessibility | Accessibility testing |
| Ứng dụng lỗi trên một trình duyệt hoặc thiết bị cụ thể | Ma trận tương thích chưa đủ | Compatibility testing |
| Dữ liệu sau migration thiếu, trùng hoặc sai quan hệ | Chưa kiểm tra chất lượng và đối soát dữ liệu | Data testing, migration testing |
| Test suite xanh nhưng nhiều defect chỉ xuất hiện khi tích hợp | Ranh giới và hợp đồng giữa thành phần chưa được kiểm tra | Integration strategy, contract testing |
| Test thỉnh thoảng đỏ và không tái hiện | Thiếu kiểm soát thời gian, trạng thái, concurrency hoặc phụ thuộc | Testability, reliability, concurrency testing |
| Không biết khi nào có thể dừng kiểm thử | Thiếu tiêu chí coverage, exit criteria và residual risk | Test strategy, coverage analysis |

### 3.1. Một tín hiệu chưa đủ để kết luận nguyên nhân

Ví dụ, API phản hồi chậm có thể do:

- Thuật toán xử lý không hiệu quả.
- Database thiếu index hoặc truy vấn không phù hợp.
- Network hoặc dịch vụ phụ thuộc chậm.
- Workload test không đại diện.
- Runner quá tải.
- Metric được đo sai.

Không vội chọn performance testing chỉ vì thấy một request chậm. Trước hết cần xác minh phép đo, môi trường, workload và mục tiêu. Sau đó mới quyết định có cần học workload modeling, profiling, database performance hoặc capacity planning.

## 4. Cây quyết định chọn hướng học tiếp theo

Hãy bắt đầu bằng câu hỏi: **Điều gì đang khiến nhóm chưa thể đưa ra kết luận chất lượng đáng tin cậy?**

~~~mermaid
flowchart TD
    A["Xác định rủi ro hoặc khoảng trống bằng chứng"] --> B{"Chưa rõ phạm vi, trách nhiệm, môi trường hoặc điều kiện release?"}
    B -->|"Có"| C["Học sâu Test Strategy"]
    B -->|"Không"| D{"Đã biết phạm vi nhưng chưa bao phủ tốt quy tắc, trạng thái hoặc tổ hợp?"}
    D -->|"Có"| E["Học sâu Test Design"]
    D -->|"Không"| F{"Rủi ro thuộc thuộc tính chất lượng hoặc domain chuyên biệt?"}
    F -->|"Có"| G["Chọn Specialized Testing phù hợp"]
    F -->|"Chưa rõ"| H["Thu thập thêm bằng chứng và làm rõ test basis"]
    C --> I["Xác định tiêu chí, owner, môi trường và residual risk"]
    E --> J["Tạo điều kiện, dữ liệu, oracle và coverage"]
    G --> K["Chọn tiêu chuẩn, kỹ thuật, công cụ và chuyên môn"]
    H --> A
~~~

### 4.1. Đường đi Strategy

Chọn strategy nếu câu hỏi chủ yếu là:

- “Phải kiểm tra những khu vực nào trước khi release?”
- “Cần cấp độ test và môi trường nào?”
- “Rủi ro nào chưa có test owner?”
- “Có thể giảm phạm vi ở đâu mà vẫn kiểm soát rủi ro?”
- “Điều kiện entry/exit và release gate là gì?”

### 4.2. Đường đi Design

Chọn design nếu câu hỏi chủ yếu là:

- “Những tổ hợp đầu vào nào có thể làm sai quy tắc?”
- “Giá trị biên hoặc trạng thái chuyển tiếp nào dễ bị bỏ sót?”
- “Làm sao giảm số tổ hợp mà vẫn giữ mức phát hiện phù hợp?”
- “Expected result được suy ra từ nguồn nào?”
- “Coverage hiện tại chứng minh điều gì và còn thiếu gì?”

### 4.3. Đường đi Specialized Testing

Chọn chuyên biệt nếu câu hỏi chủ yếu là:

- “Hệ thống chịu được bao nhiêu tải và suy giảm ra sao?”
- “Có thể truy cập dữ liệu vượt quyền hoặc khai thác trust boundary không?”
- “Người dùng chỉ dùng bàn phím hoặc screen reader có hoàn tất được luồng không?”
- “Hành vi có nhất quán giữa thiết bị, browser và phiên bản không?”
- “Dữ liệu có đầy đủ, chính xác, nhất quán và truy vết được sau biến đổi không?”

### 4.4. Khi cần kết hợp nhiều hướng

Một release lớn thường cần cả ba:

1. Strategy xác định rủi ro, phạm vi, cấp độ và tiêu chí phát hành.
2. Design tạo các test case đại diện cho quy tắc và trạng thái.
3. Specialized testing kiểm tra thuộc tính như hiệu năng, bảo mật hoặc accessibility.

Đừng xem ba hướng là các khóa học loại trừ nhau. Chúng là các lớp năng lực được kích hoạt theo vấn đề.

## 5. Những khái niệm nền cần nắm trước khi đi sâu

Học chuyên biệt hiệu quả hơn khi người học đã hiểu những khái niệm nền sau:

| Khái niệm nền | Vì sao cần | Câu hỏi tự kiểm tra |
| --- | --- | --- |
| Requirement và acceptance criteria | Biết tiêu chí nào là đúng | Có nguồn expected result rõ không? |
| Test basis và test oracle | Tránh tự suy đoán kết quả | Expected lấy từ đâu và ai xác nhận? |
| Risk và impact | Ưu tiên theo hậu quả | Nếu lỗi xảy ra, điều gì bị ảnh hưởng? |
| Test levels và test types | Chọn nơi kiểm tra phù hợp | Lỗi nên được phát hiện ở cấp nào? |
| Test design techniques | Chọn dữ liệu và tình huống có chủ đích | Có biên, trạng thái hoặc tổ hợp nào? |
| Environment và test data | Tạo điều kiện có thể tái lập | Có thể tái tạo và cô lập dữ liệu không? |
| Observability và evidence | Kết luận dựa trên bằng chứng | Có log, metric, trace hoặc output phù hợp không? |
| Automation fundamentals | Chọn mức tự động hóa đúng | Test có ổn định, lặp lại và bảo trì được không? |
| Defect reporting và triage | Chuyển kết quả thành hành động | Người khác có tái hiện và hiểu tác động không? |

Không cần thành thạo mọi công cụ trước khi bắt đầu học chuyên biệt. Nhưng phải hiểu mục tiêu, nguồn expected, cách tạo điều kiện và cách đánh giá kết quả. Công cụ không thể thay thế những điều đó.

## 6. Khi nào cần học sâu về test strategy?

Strategy trở nên quan trọng khi sản phẩm có nhiều nhóm, nhiều dịch vụ, nhiều loại rủi ro hoặc giới hạn thời gian và nguồn lực.

### 6.1. Các dấu hiệu cụ thể

- Không có danh sách rủi ro chất lượng được ưu tiên.
- Nhiều test lặp lại cùng một nội dung nhưng các rủi ro quan trọng chưa được kiểm tra.
- Không rõ chức năng nào cần unit, integration, system hay acceptance test.
- Không có môi trường đại diện cho production hoặc không rõ giới hạn của môi trường.
- Không xác định ai chịu trách nhiệm cho security, performance, data hoặc accessibility.
- Không có tiêu chí bắt đầu, kết thúc hoặc dừng kiểm thử.
- Báo cáo chỉ có số test PASS mà không nêu phạm vi chưa kiểm tra và rủi ro còn lại.

### 6.2. Nội dung nên học

1. **Risk-based testing:** xác định rủi ro, likelihood, impact và ưu tiên.
2. **Test levels and test pyramid:** chọn cấp độ kiểm tra theo ranh giới và chi phí phản hồi.
3. **Test approach:** manual, automation, exploratory và specialized testing.
4. **Environment strategy:** môi trường, dữ liệu, phụ thuộc, sandbox và tính đại diện.
5. **Coverage model:** requirement coverage, risk coverage, workflow coverage và technical coverage.
6. **Entry/exit criteria:** điều kiện bắt đầu, kết thúc và tiêu chí release.
7. **Defect management:** triage, severity, priority, ownership và residual risk.
8. **Resource and schedule planning:** năng lực, thời gian, phụ thuộc và contingency.

### 6.3. Ví dụ quyết định chiến lược

Một ứng dụng quản lý đơn hàng sắp triển khai tính năng hoàn tiền. Nhóm cần quyết định:

- Các luồng tiền và trạng thái đơn nào có rủi ro cao?
- Cần unit test cho phép tính, integration test cho payment/refund API và end-to-end test cho hành trình người dùng ở đâu?
- Cần sandbox của nhà cung cấp hay môi trường giả lập?
- Cần kiểm tra idempotency, quyền truy cập và đối soát dữ liệu nào?
- Tiêu chí nào phải đạt trước khi bật tính năng?

Đây là các quyết định strategy. Sau khi xác định chúng, nhóm mới thiết kế test case cụ thể cho từng quy tắc.

## 7. Khi nào cần học sâu về test design?

Design là hướng tiếp theo khi đã biết phạm vi nhưng chưa biết chọn các tình huống đủ đại diện và có khả năng phát hiện sai lệch.

### 7.1. Các dấu hiệu cụ thể

- Nhiều điều kiện nghiệp vụ tương tác với nhau.
- Có nhiều trạng thái và chuyển trạng thái.
- Lỗi tập trung ở giá trị biên hoặc tổ hợp dữ liệu.
- Test case lặp lại nhiều nhưng giá trị phát hiện thấp.
- Expected result không rõ hoặc phụ thuộc implementation.
- Coverage metric cao nhưng defect vẫn xuất hiện ở đường đi chưa được kiểm tra.
- Test khó duy trì vì nhiều nhánh và setup phức tạp.

### 7.2. Nội dung nên học

| Kỹ thuật | Phù hợp khi | Ví dụ |
| --- | --- | --- |
| Equivalence partitioning | Đầu vào có các nhóm được xử lý tương đương | Số lượng hợp lệ, bằng 0, âm, vượt giới hạn |
| Boundary value analysis | Lỗi dễ xuất hiện tại ngưỡng | Ngay dưới, đúng tại và ngay trên giới hạn |
| Decision table | Kết quả phụ thuộc tổ hợp điều kiện | Vai trò, trạng thái tài khoản và quyền |
| State transition | Hành vi phụ thuộc trạng thái trước và sự kiện | Đơn PENDING_PAYMENT, PAID, REFUNDED |
| Pairwise/combinatorial | Nhiều tham số tạo số tổ hợp lớn | Browser, OS, locale, role và feature flag |
| Use case/scenario | Cần kiểm tra hành trình và tương tác | Đăng ký, thanh toán, hủy và hoàn tiền |
| Exploratory testing | Cần học thêm về hành vi và rủi ro chưa biết | Khám phá luồng mới hoặc vùng có nhiều lỗi |
| Property-based testing | Cần kiểm tra bất biến trên nhiều dữ liệu | Tổng phân bổ luôn bằng tổng nguồn |

### 7.3. Không dùng kỹ thuật theo phong trào

Pairwise không đảm bảo phát hiện mọi lỗi tương tác bậc ba hoặc bậc cao. Equivalence partitioning không thay thế kiểm tra biên. State transition không đủ nếu lỗi phụ thuộc tải hoặc quyền. Mỗi kỹ thuật có giả định và giới hạn; chọn theo loại rủi ro và cấu trúc bài toán.

## 8. Khi nào cần học sâu về Performance Testing?

Performance testing đánh giá hệ thống phản hồi và sử dụng tài nguyên như thế nào dưới workload xác định. Nó không chỉ là “chạy thật nhiều request”.

### 8.1. Tín hiệu cần học

- Độ trễ tăng khi số người dùng đồng thời tăng.
- Hệ thống timeout trong giờ cao điểm.
- Queue backlog tăng và không giảm sau khi tải hạ.
- CPU, memory, connection pool hoặc I/O bị bão hòa.
- Thông lượng không tăng tương ứng khi thêm tài nguyên.
- Job batch không hoàn thành trong cửa sổ vận hành.
- Một API chậm kéo theo nhiều dịch vụ phụ thuộc chậm.

### 8.2. Các loại kiểm thử hiệu năng

| Loại | Mục đích | Câu hỏi chính |
| --- | --- | --- |
| Load testing | Đánh giá ở workload dự kiến | Với tải bình thường và đỉnh dự kiến, hệ thống có đạt mục tiêu không? |
| Stress testing | Tìm giới hạn và hành vi khi vượt năng lực | Khi quá tải, hệ thống suy giảm và phục hồi thế nào? |
| Spike testing | Đánh giá thay đổi tải đột ngột | Hệ thống phản ứng ra sao khi lượng request tăng nhanh? |
| Soak/endurance testing | Phát hiện vấn đề tích lũy theo thời gian | Có memory leak, queue growth hoặc suy giảm dài hạn không? |
| Scalability testing | Đánh giá khả năng tăng năng lực | Thêm instance hoặc tài nguyên có cải thiện thông lượng không? |

### 8.3. Khái niệm cần nắm

- **Latency:** thời gian hoàn tất một thao tác; cần xem phân phối thay vì chỉ trung bình.
- **Percentile:** p50, p95, p99 cho biết ngưỡng mà một tỷ lệ request hoàn tất trong khoảng thời gian đó.
- **Throughput:** số request hoặc giao dịch xử lý trong một đơn vị thời gian.
- **Concurrency:** số thao tác đang diễn ra đồng thời.
- **Error rate:** tỷ lệ request hoặc giao dịch thất bại.
- **Resource utilization:** CPU, memory, disk, network, connection pool và queue.
- **Workload model:** phân bố hành vi người dùng, tốc độ gửi, thời gian suy nghĩ, dữ liệu và chu kỳ tải.
- **SLO/threshold:** mục tiêu hiệu năng đã được thống nhất.

Ví dụ: mục tiêu API tìm kiếm có p95 dưới 800 ms ở 150 request/giây, error rate dưới 1% trong workload đã định nghĩa. Test cần tạo đúng workload và đo ở môi trường đủ đại diện. Không thể kết luận đạt chỉ từ một lần gọi đơn lẻ mất 100 ms.

### 8.4. Lộ trình học

1. Hiểu latency, throughput, concurrency và resource metrics.
2. Xây dựng workload model từ hành vi thực tế.
3. Thiết lập baseline và tiêu chí đo.
4. Học công cụ tạo tải và cách tránh bottleneck ở load generator.
5. Phân tích kết quả, trace và profiling.
6. Học capacity planning, scaling và resilience khi cần.

## 9. Khi nào cần học sâu về Security Testing?

Security testing đánh giá khả năng bảo vệ hệ thống, dữ liệu và hành động trước việc truy cập hoặc sử dụng trái phép. Đây là lĩnh vực cần kiến thức chuyên môn; một test chức năng đăng nhập thành công không đủ chứng minh sản phẩm an toàn.

### 9.1. Tín hiệu cần học

- Nhiều vai trò, tenant hoặc ranh giới dữ liệu.
- Hệ thống lưu thông tin cá nhân, bí mật, tài chính hoặc dữ liệu quan trọng.
- API public, webhook, file upload hoặc chức năng quản trị.
- Có token, session, quyền tạm thời hoặc luồng xác thực liên kết.
- Hệ thống nhận input không tin cậy hoặc xử lý nội dung do người dùng cung cấp.
- Có yêu cầu compliance, audit hoặc chính sách bảo mật.
- Đã xuất hiện lỗi vượt quyền, lộ dữ liệu, injection hoặc cấu hình sai.

### 9.2. Các vùng kiểm tra quan trọng

- **Authentication:** xác minh danh tính và quản lý phiên.
- **Authorization:** xác minh người dùng chỉ thực hiện hành động được phép.
- **Tenant/data isolation:** ngăn truy cập dữ liệu giữa tenant hoặc phạm vi.
- **Input handling:** validation, encoding và xử lý input không tin cậy.
- **Session/token:** expiration, revocation, scope, rotation và bảo vệ bí mật.
- **Rate limiting/abuse controls:** giới hạn hành vi lạm dụng theo chính sách.
- **Configuration and secrets:** bảo vệ secret, quyền cấu hình và môi trường.
- **Auditability:** ghi nhận hành động quan trọng mà không làm lộ bí mật.
- **Dependency and API security:** kiểm tra hợp đồng, cấu hình và phụ thuộc có rủi ro.

### 9.3. Khái niệm cần học

- Threat modeling: xác định tài sản, tác nhân, trust boundary, đường tấn công và biện pháp kiểm soát.
- Least privilege: chỉ cấp quyền tối thiểu cần thiết.
- Attack surface: các điểm có thể bị tương tác hoặc khai thác.
- Security requirements: tiêu chí bảo mật có thể kiểm chứng.
- Secure test data: dữ liệu thử không chứa bí mật hoặc dữ liệu thật không được phép.
- Static, dynamic và dependency analysis: các góc nhìn kiểm tra khác nhau, có giới hạn riêng.

### 9.4. Ví dụ

Một API trả thông tin hóa đơn theo invoiceId. Test chức năng với chủ sở hữu hóa đơn có thể PASS. Nhưng rủi ro quan trọng là người dùng A có thể đổi ID để đọc hóa đơn của người dùng B.

Nhóm cần thiết kế kiểm tra authorization ở ranh giới API:

1. Tạo hai người dùng và hai hóa đơn thuộc phạm vi riêng.
2. Xác minh người dùng A đọc được hóa đơn của mình.
3. Gửi request của A tới ID hóa đơn của B.
4. Xác minh API từ chối theo hợp đồng và không tiết lộ nội dung.
5. Kiểm tra audit event phù hợp mà không ghi token hoặc dữ liệu nhạy cảm.

Việc này cần hiểu identity, ownership, authorization policy và test oracle. Không chỉ kiểm tra status code nếu response lỗi vẫn có thể chứa dữ liệu.

## 10. Khi nào cần học sâu về Accessibility Testing?

Accessibility testing đánh giá liệu người dùng có nhu cầu tiếp cận khác nhau có thể nhận biết, hiểu, điều hướng và sử dụng sản phẩm hay không. Khả năng tiếp cận là một phần của chất lượng sản phẩm và có thể liên quan tới yêu cầu pháp lý hoặc hợp đồng.

### 10.1. Tín hiệu cần học

- Luồng chính chỉ thao tác được bằng chuột.
- Focus bị mất hoặc đi theo thứ tự không hợp lý.
- Screen reader đọc nhãn hoặc trạng thái không rõ.
- Màu sắc là cách duy nhất biểu diễn trạng thái.
- Nội dung bị cắt khi phóng to hoặc thay đổi kích thước chữ.
- Video hoặc nội dung âm thanh thiếu phụ đề/transcript cần thiết.
- Form báo lỗi nhưng không chỉ ra trường và cách sửa.
- Sản phẩm hướng tới công chúng hoặc nhóm người dùng đa dạng.

### 10.2. Các vùng kiểm tra

- Keyboard navigation: mọi thao tác cần thiết có dùng được bằng bàn phím không?
- Focus order and visibility: focus đi đúng trình tự và luôn nhìn thấy không?
- Semantics and labels: thành phần có role, name và state phù hợp không?
- Screen reader: nội dung, lỗi, thông báo và thay đổi trạng thái có được thông báo không?
- Contrast and color: chữ và trạng thái có đủ tương phản, không phụ thuộc màu đơn lẻ không?
- Reflow and zoom: nội dung có sử dụng được ở mức phóng to và viewport hẹp không?
- Forms and errors: nhãn, hướng dẫn và thông báo lỗi có liên kết đúng không?
- Captions and alternatives: nội dung đa phương tiện có phương án thay thế phù hợp không?

### 10.3. Tiêu chuẩn và giới hạn tự động hóa

WCAG là bộ hướng dẫn kỹ thuật phổ biến để xác định tiêu chí accessibility. Khi áp dụng, cần chọn phiên bản, mức conformance và phạm vi theo yêu cầu của dự án hoặc quy định liên quan.

Automated accessibility scanners có thể phát hiện một số vấn đề như thiếu thuộc tính, cấu trúc hoặc tương phản theo quy tắc máy có thể đo. Chúng không thể thay thế hoàn toàn đánh giá thủ công về ý nghĩa nhãn, luồng bàn phím, trải nghiệm screen reader hoặc tính dễ hiểu của nội dung.

### 10.4. Ví dụ

Form thanh toán có nút “Đặt hàng” và một thông báo lỗi xuất hiện khi số thẻ không hợp lệ. Test chức năng có thể xác minh API từ chối thẻ. Accessibility test cần xác minh:

- Lỗi được liên kết với trường nhập tương ứng.
- Người dùng bàn phím có thể tới trường và nút theo thứ tự hợp lý.
- Focus được chuyển hoặc thông báo lỗi được công bố phù hợp.
- Screen reader đọc được nhãn và trạng thái lỗi.
- Người dùng không phải dựa vào màu đỏ duy nhất để nhận biết lỗi.

## 11. Khi nào cần học sâu về Compatibility Testing?

Compatibility testing kiểm tra hành vi và trải nghiệm trên các môi trường hoặc cấu hình được hỗ trợ. “Chạy được trên máy của tester” không chứng minh chạy được trên toàn bộ nền tảng mục tiêu.

### 11.1. Tín hiệu cần học

- Lỗi chỉ xuất hiện trên một browser, OS hoặc thiết bị.
- Layout thay đổi theo viewport, DPI, font hoặc zoom.
- API hoặc ứng dụng cần tương thích với client cũ.
- Locale, timezone hoặc encoding làm thay đổi kết quả.
- Phần cứng, camera, storage hoặc quyền hệ điều hành khác nhau.
- Một số cấu hình mạng hoặc offline mode không hoạt động.

### 11.2. Ma trận tương thích

Các chiều có thể gồm:

- Browser và version.
- Operating system và version.
- Device class, viewport và input method.
- Locale, timezone và language.
- Network conditions.
- App version, API version và backward compatibility.
- Feature flag hoặc cấu hình triển khai.

Không kiểm tra mọi tổ hợp một cách máy móc. Xác định ma trận support chính thức, dữ liệu người dùng, mức sử dụng, rủi ro và tổ hợp quan trọng. Dùng pairwise hoặc phân tầng theo rủi ro để giảm số tổ hợp khi phù hợp.

### 11.3. Ví dụ

Một form địa chỉ hoạt động trên desktop Chrome nhưng không thể cuộn tới nút xác nhận trên màn hình điện thoại nhỏ. Nhóm cần:

1. Xác định viewport và thiết bị thuộc ma trận hỗ trợ.
2. Ghi browser/OS/version và cách mở bàn phím.
3. Kiểm tra scroll, focus, zoom và bàn phím ảo.
4. Xác minh nội dung không bị che và thao tác có thể hoàn tất.
5. Chạy lại trên các cấu hình đại diện có cùng layout engine hoặc rủi ro.

Đây là compatibility issue có thể giao thoa với accessibility. Một lỗi có thể thuộc nhiều góc nhìn chất lượng; báo cáo nên ghi rõ tiêu chí nào bị vi phạm.

## 12. Khi nào cần học sâu về Data Testing?

Data testing đánh giá dữ liệu có đúng, đầy đủ, nhất quán, hợp lệ, kịp thời và có thể truy vết qua quá trình thu thập, lưu trữ, biến đổi, truyền và sử dụng hay không.

### 12.1. Tín hiệu cần học

- Dữ liệu sau import hoặc migration bị thiếu, trùng hoặc sai quan hệ.
- Tổng báo cáo không khớp nguồn giao dịch.
- Các hệ thống hiển thị trạng thái khác nhau cho cùng một thực thể.
- Dữ liệu đến trễ hoặc không theo đúng thứ tự.
- Schema thay đổi làm consumer cũ không đọc được.
- Pipeline xử lý lại tạo bản ghi trùng.
- Dữ liệu nhạy cảm xuất hiện trong log, export hoặc môi trường test.
- Không biết nguồn gốc hoặc phép biến đổi đã tạo ra một giá trị.

### 12.2. Các chiều chất lượng dữ liệu

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Accuracy | Giá trị có phản ánh thực tế hoặc nguồn chuẩn không? | Tổng thanh toán khớp giao dịch đã xác nhận. |
| Completeness | Trường hoặc bản ghi bắt buộc có bị thiếu không? | Mọi đơn đã thanh toán có payment reference. |
| Consistency | Các biểu diễn ở nhiều hệ thống có mâu thuẫn không? | Order service và reporting store cùng trạng thái hợp lệ. |
| Validity | Dữ liệu có tuân theo schema và quy tắc không? | Currency code nằm trong tập được hỗ trợ. |
| Uniqueness | Có bản ghi trùng theo khóa nghiệp vụ không? | Một external transaction ID không tạo hai giao dịch. |
| Timeliness | Dữ liệu có đến đúng thời hạn không? | Báo cáo cập nhật trong cửa sổ SLA. |
| Integrity | Quan hệ và ràng buộc có được giữ không? | Chi tiết đơn tham chiếu tới đơn tồn tại. |

### 12.3. Các kỹ thuật cần học

- Schema validation và contract testing.
- Reconciliation giữa nguồn và đích.
- Referential integrity và uniqueness checks.
- Migration testing và rollback verification.
- Data lineage và kiểm tra transformation.
- Sampling và profiling dữ liệu.
- Idempotency và duplicate detection.
- Privacy-aware test data và masking.
- Backup/restore và kiểm tra khả năng phục hồi dữ liệu.

### 12.4. Ví dụ migration

Một hệ thống chuyển dữ liệu đơn hàng từ schema cũ sang schema mới. Trước migration, nhóm cần xác định:

- Tổng số bản ghi nguồn theo trạng thái và khoảng thời gian.
- Quy tắc chuyển đổi trường cũ sang trường mới.
- Cách xử lý null, giá trị mặc định và enum không còn hỗ trợ.
- Quan hệ giữa order, item, payment và customer.
- Những trường nào phải giữ nguyên, trường nào được tính lại.
- Cách đối soát tổng số tiền và số lượng bản ghi.

Sau migration, so sánh count, aggregate, khóa duy nhất, quan hệ và các mẫu bản ghi đại diện. Chỉ kiểm tra ứng dụng mở được một vài đơn không đủ chứng minh dữ liệu đã chuyển đổi chính xác.

## 13. Rủi ro đặc thù theo miền nghiệp vụ

Domain quyết định điều gì có giá trị, điều gì không thể sai và hậu quả của failure. Cùng một kỹ thuật kiểm thử có thể cần mức sâu khác nhau theo domain.

| Domain | Rủi ro nổi bật | Hướng chuyên sâu thường cần |
| --- | --- | --- |
| Thanh toán/tài chính | Ghi nhận trùng, sai số tiền, đối soát lệch, quyền giao dịch | Security, data integrity, concurrency, resilience, reconciliation |
| Identity/access management | Vượt quyền, session sai, token không thu hồi, tenant isolation | Security, state transition, compatibility |
| Marketplace/thương mại điện tử | Bán vượt tồn, giá/voucher sai, peak traffic, callback trùng | Performance, decision-table design, concurrency, data |
| Nội dung/truyền thông | Hiển thị đa thiết bị, phụ đề, locale, accessibility | Accessibility, compatibility, content/data validation |
| Data platform/analytics | Mất dữ liệu, schema drift, pipeline trễ, metric sai | Data testing, contract testing, performance |
| Ứng dụng doanh nghiệp | Phân quyền theo vai trò, tích hợp hệ thống cũ, migration | Strategy, security, compatibility, data |

### 13.1. Domain risk cần được xác nhận

Không suy đoán domain chỉ từ tên chức năng. Hãy trao đổi với chủ sở hữu nghiệp vụ và kiến trúc để xác định:

- Tài sản quan trọng nhất.
- Hành vi không được phép xảy ra.
- Nghĩa vụ pháp lý, hợp đồng hoặc chính sách.
- Người dùng và nhóm bị ảnh hưởng.
- Nguồn dữ liệu chuẩn.
- Phụ thuộc và ranh giới tin cậy.
- Mức phục hồi chấp nhận được.

Nếu thiếu những thông tin này, test strategy và test design có thể tối ưu nhầm rủi ro.

## 14. Cách kết hợp các loại kiểm thử chuyên biệt

Các thuộc tính chất lượng thường giao nhau. Một tình huống không nhất thiết chỉ thuộc một loại test.

Ví dụ luồng thanh toán:

- Functional test: giao dịch thành công tạo trạng thái đúng.
- Security test: người dùng không thể thanh toán thay người khác hoặc đọc dữ liệu thẻ.
- Performance test: hệ thống đáp ứng workload dự kiến.
- Data test: số tiền và transaction reference được lưu, đối soát chính xác.
- Compatibility test: luồng hoạt động trên các browser/thiết bị được hỗ trợ.
- Accessibility test: form và thông báo lỗi dùng được bằng bàn phím và screen reader.
- Resilience test: hệ thống xử lý timeout hoặc callback gửi lại mà không tạo giao dịch trùng.

Để tránh test trùng lặp, mỗi test cần một mục tiêu và oracle rõ. Có thể liên kết nhiều rủi ro vào cùng scenario, nhưng báo cáo phải cho biết tiêu chí nào đã được kiểm tra và tiêu chí nào chưa.

## 15. Lộ trình học sâu theo từng bước

Một lộ trình hiệu quả đi từ câu hỏi và bằng chứng đến kỹ thuật, sau đó mới chọn công cụ.

### 15.1. Lộ trình chung

1. **Củng cố nền tảng:** requirement, test basis, oracle, test levels, risk, test case, dữ liệu và môi trường.
2. **Nhận diện khoảng trống:** xem defect, incident, coverage gap, phản hồi người dùng và rủi ro domain.
3. **Chọn hướng:** strategy, design hoặc một loại testing chuyên biệt.
4. **Học khái niệm và tiêu chí:** hiểu điều cần đo hoặc chứng minh trước khi chọn tool.
5. **Thực hành trên tình huống nhỏ:** tạo một test có oracle, dữ liệu và bằng chứng rõ.
6. **Mở rộng sang môi trường thực:** tích hợp với pipeline, dữ liệu, phụ thuộc và workload phù hợp.
7. **Đánh giá hiệu quả:** xem test có phát hiện rủi ro, ổn định và được duy trì không.
8. **Cập nhật strategy:** điều chỉnh phạm vi dựa trên kết quả và rủi ro còn lại.

### 15.2. Gợi ý lộ trình theo hướng

| Hướng | Bước học | Sản phẩm đầu ra nên tạo |
| --- | --- | --- |
| Test strategy | Risk analysis → test levels → environment → coverage → entry/exit | Test approach, risk register, coverage map và release criteria |
| Test design | Test basis → partitions/boundaries → decision/state models → combinatorial → oracle | Bộ test case có lý do chọn, expected và coverage |
| Performance | Workload → SLI/SLO → baseline → load/stress/soak → analysis | Workload model, script, report và bottleneck evidence |
| Security | Assets/trust boundaries → threat model → controls → security tests → triage | Threat model, security test cases và findings |
| Accessibility | User needs → WCAG criteria → keyboard/screen reader → automated checks → manual evaluation | Accessibility checklist, issue evidence và conformance findings |
| Compatibility | Support matrix → risk selection → representative devices → cross-platform checks | Compatibility matrix, test results và known limitations |
| Data | Schema/contracts → quality dimensions → reconciliation → migration/lineage → recovery | Data assertions, reconciliation report và migration evidence |

### 15.3. Học theo rủi ro, không học tất cả cùng lúc

Nếu sản phẩm chủ yếu là API xử lý giao dịch, có thể ưu tiên security, data integrity, idempotency và performance. Nếu sản phẩm là ứng dụng công chúng có giao diện phong phú, accessibility và compatibility có thể cần sớm. Nếu sản phẩm thay đổi dữ liệu quy mô lớn, migration và reconciliation có thể là rủi ro trọng tâm.

Hãy chọn một năng lực có tác động cao nhất, thực hành đến khi có thể tự tạo và đánh giá bằng chứng, rồi mới mở rộng. Điều này giúp kiến thức chuyên sâu gắn với công việc thực tế.

## 16. Ví dụ thực hành tổng hợp: chuẩn bị mở bán marketplace

### 16.1. Bối cảnh

Một marketplace chuẩn bị mở chiến dịch bán hàng trong một tuần. Hệ thống có:

- Người mua và người bán với nhiều vai trò.
- Tồn kho được cập nhật qua Inventory Service.
- Coupon có điều kiện theo nhóm khách và thời hạn.
- Thanh toán qua một provider bên ngoài.
- Webhook cập nhật trạng thái giao dịch.
- Web và ứng dụng di động.
- Kho dữ liệu phục vụ báo cáo doanh thu.

Nhóm có test chức năng cơ bản cho đăng nhập, tìm kiếm, thêm giỏ và tạo đơn. Nhưng chưa có bằng chứng về tải đỉnh, quyền truy cập chéo, khả năng dùng bằng bàn phím, ma trận thiết bị và đối soát dữ liệu.

### 16.2. Nhận diện tín hiệu

| Quan sát hoặc câu hỏi | Hướng cần học sâu | Lý do |
| --- | --- | --- |
| Chưa biết có thể mở bán với bao nhiêu người dùng đồng thời | Strategy + Performance | Cần workload, mục tiêu và capacity evidence. |
| Coupon phụ thuộc vai trò, thời gian và giá trị giỏ | Test Design | Cần decision table và boundary cases. |
| Người bán có thể xem đơn của người bán khác không? | Security | Cần threat boundary và authorization tests. |
| Form thanh toán có dùng được bằng bàn phím không? | Accessibility | Functional success không chứng minh khả năng tiếp cận. |
| Ứng dụng có lỗi trên một số thiết bị cũ không? | Compatibility | Cần support matrix và thiết bị đại diện. |
| Báo cáo doanh thu có khớp giao dịch đã thanh toán không? | Data Testing | Cần reconciliation và kiểm tra pipeline. |

### 16.3. Đường đi Strategy

Nhóm lập risk register, xếp ưu tiên:

1. Thanh toán và dữ liệu giao dịch.
2. Tồn kho và chống bán vượt tồn.
3. Quyền truy cập của buyer/seller/admin.
4. Khả năng chịu tải chiến dịch.
5. Luồng mua hàng trên thiết bị và browser được hỗ trợ.
6. Báo cáo và đối soát sau giao dịch.

Tiếp theo, nhóm xác định:

- Unit/component test cho quy tắc giá, coupon và trạng thái.
- Integration test cho Inventory, Payment và webhook.
- System/end-to-end test cho hành trình mua hàng đại diện.
- Specialized tests cho performance, security, accessibility, compatibility và data.
- Môi trường, sandbox, dữ liệu giả lập và tiêu chí release.

### 16.4. Đường đi Test Design

Với coupon, nhóm xác định:

- Điều kiện hợp lệ: ngày bắt đầu/kết thúc, nhóm khách, giá trị tối thiểu, loại sản phẩm.
- Giá trị biên: ngay trước thời hạn, đúng thời hạn và sau thời hạn.
- Tổ hợp xung đột: coupon không áp dụng cho sản phẩm giảm giá hoặc người bán cụ thể.
- Oracle: quy tắc coupon được chủ sở hữu nghiệp vụ xác nhận.

Dùng decision table để liệt kê quy tắc và chọn các trường hợp có khả năng phát hiện lỗi cao. Dùng pairwise cho những chiều cấu hình độc lập khi giả định tương tác bậc thấp phù hợp; vẫn giữ test riêng cho các quy tắc tương tác đặc biệt.

### 16.5. Đường đi Specialized Testing

- Performance: tạo workload đại diện cho lượt tìm kiếm, thêm giỏ, checkout và webhook; đo p95/p99, throughput, error rate, queue lag và tài nguyên.
- Security: kiểm tra buyer không đọc đơn của buyer khác; seller chỉ đọc đơn thuộc phạm vi được phép; webhook phải xác minh nguồn và chống xử lý trùng.
- Accessibility: kiểm tra keyboard, focus, nhãn form, thông báo lỗi và screen reader ở luồng checkout.
- Compatibility: chọn browser, OS, viewport và thiết bị theo support matrix cùng dữ liệu sử dụng.
- Data: đối soát số đơn, tổng tiền, phí, coupon, payment reference và trạng thái trong báo cáo.

### 16.6. Quyết định phát hành

Nhóm không chỉ đếm số test PASS. Cần xem:

- Các rủi ro Critical/High đã có bằng chứng chưa?
- Workload có đại diện cho chiến dịch không?
- Quyền buyer/seller/admin đã được xác minh ở các trust boundary chưa?
- Luồng checkout có thể sử dụng được với công nghệ hỗ trợ không?
- Các nền tảng trong support matrix đã được kiểm tra chưa?
- Dữ liệu và giao dịch có đối soát được không?
- Test nào BLOCKED hoặc NOT RUN và rủi ro còn lại là gì?

Nếu một kiểm tra bắt buộc chưa có bằng chứng, nhóm phải nêu rõ và đưa ra quyết định theo release criteria. Một pass rate cao ở test chức năng không tự chứng minh marketplace sẵn sàng cho chiến dịch tải lớn.

## 17. Những sai lầm thường gặp khi quyết định học sâu

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Học công cụ trước khi xác định rủi ro | Tạo script nhưng không biết cần chứng minh điều gì | Bắt đầu từ requirement, risk và oracle. |
| Chọn strategy khi vấn đề là thiếu test case biên | Kế hoạch rộng nhưng vẫn bỏ sót logic | Dùng kỹ thuật test design phù hợp. |
| Thêm nhiều test case chức năng để giải quyết lỗi hiệu năng | Không đo được workload và resource behavior | Học performance testing và workload modeling. |
| Dùng scanner tự động để kết luận bảo mật hoàn chỉnh | Bỏ sót logic authorization và trust boundary | Kết hợp threat modeling, manual review và kiểm tra chuyên biệt. |
| Chỉ dùng automated accessibility scan | Bỏ sót trải nghiệm keyboard và screen reader | Bổ sung đánh giá thủ công với tiêu chí rõ. |
| Kiểm tra mọi tổ hợp thiết bị một cách máy móc | Chi phí lớn, khó duy trì | Dùng support matrix và lựa chọn theo rủi ro. |
| Chỉ so sánh số lượng bản ghi sau migration | Bỏ sót sai giá trị hoặc quan hệ | Đối soát schema, aggregate, khóa và mẫu dữ liệu. |
| Học tất cả loại test cùng lúc | Thiếu chiều sâu và khó áp dụng | Ưu tiên một khoảng trống có tác động cao. |
| Cho rằng coverage cao đồng nghĩa rủi ro thấp | Nhầm mức thực thi với chất lượng bằng chứng | Kết hợp requirement, risk và quality-attribute coverage. |
| Không xem lại strategy sau sự cố | Lặp lại cùng loại thiếu sót | Cập nhật risk register và test approach từ bài học thực tế. |

## 18. Checklist chọn hướng học tiếp theo

### Làm rõ vấn đề

- [ ] Có bằng chứng về defect, incident, phản hồi người dùng hoặc khoảng trống coverage.
- [ ] Xác định được hành vi, thuộc tính hoặc rủi ro chưa được đánh giá.
- [ ] Expected result và test basis có nguồn xác nhận.
- [ ] Phân biệt được vấn đề về phạm vi, thiết kế hay chuyên môn đặc thù.

### Chọn hướng

- [ ] Strategy nếu cần quyết định phạm vi, cấp độ, môi trường, owner và release criteria.
- [ ] Design nếu cần tạo điều kiện, dữ liệu, tổ hợp, trạng thái và oracle.
- [ ] Specialized testing nếu rủi ro thuộc performance, security, accessibility, compatibility, data hoặc domain khác.
- [ ] Kết hợp các hướng khi rủi ro cần cả quyết định chiến lược lẫn kỹ thuật chuyên sâu.

### Lập kế hoạch học

- [ ] Xác định kiến thức nền còn thiếu.
- [ ] Chọn một kỹ thuật hoặc tiêu chí có thể thực hành.
- [ ] Xác định môi trường và dữ liệu an toàn.
- [ ] Chọn công cụ sau khi hiểu mục tiêu đo hoặc kiểm tra.
- [ ] Đặt đầu ra cụ thể như test plan, test case, report hoặc risk evidence.
- [ ] Đánh giá kết quả và cập nhật lộ trình.

## 19. Bài tập áp dụng

### Bài tập 1 — Chọn hướng học

Một nhóm có 500 test case chức năng, nhưng không biết liệu hệ thống có đáp ứng 2.000 người dùng đồng thời hay không. Nên học sâu về strategy, design hay performance testing? Giải thích vai trò của các hướng còn lại.

**Gợi ý tự đối chiếu:** Performance testing là hướng chuyên môn chính vì cần workload, latency, throughput và resource evidence. Strategy xác định mức tải, môi trường, tiêu chí và release gate. Design tạo workload scenario đại diện. Ba hướng phối hợp nhưng không thay thế nhau.

### Bài tập 2 — Nhận diện khoảng trống test design

Một tính năng coupon phụ thuộc vai trò khách, ngày hiệu lực, giá trị giỏ và loại sản phẩm. Test hiện chỉ kiểm tra một coupon hợp lệ. Hãy chọn kỹ thuật thiết kế và nêu đầu ra cần tạo.

**Gợi ý tự đối chiếu:** Dùng decision table cho tổ hợp điều kiện; boundary analysis cho ngày và giá trị tối thiểu; equivalence partitions cho nhóm khách và loại sản phẩm. Đầu ra là bảng quy tắc, test condition, expected result và tập test case có lý do chọn.

### Bài tập 3 — Phân loại rủi ro chuyên biệt

Một ứng dụng công khai có các vấn đề: người dùng bàn phím không gửi được form; seller có thể xem đơn của seller khác; dữ liệu báo cáo thiếu giao dịch hoàn tiền; ứng dụng lỗi trên một browser được hỗ trợ. Hãy phân loại hướng học và bằng chứng cần có.

**Gợi ý tự đối chiếu:** Accessibility cần keyboard/focus/form evaluation; security cần authorization và tenant isolation; data testing cần reconciliation và transformation checks; compatibility cần support matrix và browser-specific evidence. Strategy xác định owner và ưu tiên theo tác động.

### Bài tập 4 — Xác định kiến thức tiên quyết

Một người học muốn bắt đầu security testing nhưng chưa biết phân biệt authentication và authorization, chưa hiểu tenant boundary và chưa có test oracle cho quyền truy cập. Nên học gì trước?

**Gợi ý tự đối chiếu:** Củng cố identity, role, resource ownership, authentication, authorization, least privilege, trust boundary và requirement/oracle. Sau đó mới lập threat model và thiết kế security test. Không bắt đầu bằng việc chạy công cụ mà chưa biết điều kiện đúng.

### Bài tập 5 — Lập lộ trình cho một sản phẩm

Chọn một sản phẩm bạn biết. Viết một trang đề xuất gồm:

1. Ba rủi ro chất lượng quan trọng nhất.
2. Dấu hiệu hoặc bằng chứng cho từng rủi ro.
3. Hướng cần học sâu: strategy, design hoặc specialized testing.
4. Khái niệm nền còn thiếu.
5. Một kỹ thuật sẽ thực hành đầu tiên.
6. Đầu ra để đánh giá việc học có hiệu quả.

**Gợi ý tự đối chiếu:** Mỗi hướng phải gắn với một khoảng trống cụ thể. Ví dụ, nếu rủi ro là dữ liệu migration, đầu ra nên là reconciliation plan và báo cáo so sánh nguồn/đích; nếu rủi ro là accessibility, đầu ra nên là test criteria, kết quả keyboard/screen reader và defect có bằng chứng.

## Ghi nhớ để áp dụng

Học sâu thêm khi kiến thức nền tảng không còn đủ để giải thích rủi ro hoặc tạo bằng chứng đáng tin cậy. Nếu chưa rõ phạm vi, trách nhiệm và điều kiện phát hành, đi sâu vào test strategy. Nếu đã biết phạm vi nhưng chưa chọn được tình huống, dữ liệu và oracle phù hợp, đi sâu vào test design. Nếu rủi ro thuộc một thuộc tính chất lượng hoặc miền nghiệp vụ đặc thù, chọn loại kiểm thử chuyên biệt tương ứng.

Hãy bắt đầu từ vấn đề và bằng chứng, xác định kiến thức tiên quyết, chọn một kỹ thuật có thể thực hành rồi đánh giá kết quả. Performance, security, accessibility, compatibility và data testing đều cần tiêu chí riêng; không có một bộ test chức năng hoặc một công cụ duy nhất thay thế được tất cả. Lộ trình tốt là lộ trình giúp nhóm kiểm soát rủi ro quan trọng nhất của sản phẩm bằng bằng chứng rõ ràng và có thể hành động.
