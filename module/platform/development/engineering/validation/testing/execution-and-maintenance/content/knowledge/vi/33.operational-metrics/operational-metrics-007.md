# Phân tích lỗi lọt qua và giới hạn của bộ test hiện có

Một defect được phát hiện sau khi phát hành cho thấy hoạt động kiểm thử trước release đã không ngăn được một rủi ro cụ thể đi tới người dùng hoặc môi trường vận hành. Hiện tượng này thường được gọi là escaped defect hoặc defect escape. Nó là tín hiệu để xem lại cả chất lượng sản phẩm lẫn khả năng phát hiện của quy trình kiểm thử.

Không nên nhìn một lỗi production rồi chỉ thêm một test có cùng input. Cần xác định lỗi biểu hiện như thế nào, điều kiện nào làm nó xuất hiện, yêu cầu hoặc invariant nào đã bị vi phạm, vì sao các lớp kiểm thử hiện tại không phát hiện và hệ thống có đủ telemetry để nhận ra sớm hơn hay không. Một lỗi có thể lọt vì thiếu test, test oracle sai, dữ liệu không đại diện, môi trường khác production, dependency không được kiểm tra, assertion quá yếu hoặc failure không có tín hiệu quan sát.

Bài học này hướng dẫn cách đo lỗi lọt qua, phân tích nguyên nhân theo rủi ro, đánh giá giới hạn của test suite và chuyển mỗi escaped defect thành cải tiến có thể kiểm chứng. Các chỉ số chỉ có ý nghĩa khi định nghĩa, mẫu số, cửa sổ thời gian và quy tắc phân loại được thống nhất.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích escaped defect và phân biệt lỗi lọt qua với lỗi được phát hiện sau release nhưng không có tác động thực tế.
- Định nghĩa defect escape rate và defect removal effectiveness (DRE) với mẫu số rõ ràng.
- Phân tích lỗi theo severity, feature, release, môi trường và giai đoạn phát hiện.
- Thực hiện post-escape review để tìm điều kiện gây lỗi và khoảng trống kiểm thử.
- Phân biệt thiếu test coverage với test oracle yếu hoặc dữ liệu không đại diện.
- Đánh giá giới hạn của unit, integration, contract, end-to-end và non-functional testing.
- Sử dụng production telemetry, incident evidence và regression test để xác minh giả thuyết.
- Chọn hành động khắc phục ở đúng tầng và đo hiệu quả sau cải tiến.
- Tránh dùng một chỉ số tổng hợp để kết luận chất lượng test suite.

## 1. Lỗi lọt qua là gì?

Escaped defect là lỗi sản phẩm được phát hiện sau ranh giới phát hành hoặc sau thời điểm quy trình kiểm thử dự kiến phải phát hiện. Ranh giới này cần được định nghĩa theo quy trình của tổ chức: có thể là production deployment, phát hành cho khách hàng, bàn giao cho vận hành hoặc kết thúc một giai đoạn nghiệm thu.

Ví dụ:

- Một API trả sai tổng tiền trong production dù unit và integration test đều pass.
- Một race condition chỉ xuất hiện khi nhiều khách hàng cập nhật cùng bản ghi.
- Một migration làm mất dữ liệu ở database có kích thước thực tế nhưng test chỉ dùng vài record.
- Một UI lỗi trên browser hoặc kích thước màn hình không có trong ma trận kiểm thử.
- Một service phụ thuộc bị chậm, khiến request timeout trong điều kiện tải cao.

Lỗi lọt qua không tự động chứng minh test suite yếu. Có thể test đã phát hiện và release process bỏ qua failure; có thể lỗi phát sinh sau khi kiểm thử; hoặc điều kiện gây lỗi không thể quan sát trong môi trường test hiện tại. Phân tích cần xác định đúng cơ chế và trách nhiệm ở từng bước.

### 1.1. Phân biệt thời điểm phát hiện và thời điểm phát sinh

Một defect có thể đã tồn tại trước release nhưng chỉ được phát hiện sau release. Ngày phát hiện không nhất thiết là ngày defect được đưa vào sản phẩm.

Ghi riêng:

- **Introduced at:** commit, change hoặc release có khả năng đưa defect vào.
- **First observable:** thời điểm điều kiện lỗi xuất hiện trong hệ thống.
- **Detected at:** thời điểm test, người dùng, monitoring hoặc support nhận ra.
- **Resolved at:** thời điểm fix được triển khai hoặc rủi ro được kiểm soát.

Các mốc này giúp phân biệt lỗi cũ vừa được kích hoạt với lỗi mới do release gần nhất. Không suy ra introduced at chỉ từ ngày incident.

### 1.2. Xác định ranh giới escape

Trước khi tính metric, thống nhất lỗi nào được tính là escaped:

- Lỗi được người dùng báo sau production release.
- Lỗi do monitoring phát hiện sau deployment.
- Lỗi được tìm thấy trong production canary hoặc phased rollout.
- Lỗi được phát hiện ở UAT hoặc nghiệm thu sau khi nhóm đã tuyên bố hoàn tất test.
- Lỗi được phát hiện trong production nhưng không ảnh hưởng hành vi hoặc dữ liệu.

Tổ chức có thể báo cáo riêng các nhóm này. Không gộp UAT escape và production escape nếu mục tiêu là đo rủi ro người dùng production.

### 1.3. Defect, incident và symptom

Một incident có thể chứa nhiều defect; một defect có thể gây nhiều incident; một symptom có thể đến từ nhiều nguyên nhân. Ví dụ, nhiều khách hàng báo timeout có thể cùng do một defect connection pool, trong khi một incident lớn cũng có thể chứa lỗi code, cấu hình và dữ liệu.

Đếm số ticket support, số incident và số defect như cùng một đại lượng sẽ làm metric sai lệch. Cần có quy tắc liên kết và deduplicate.

## 2. Đo lỗi lọt qua một cách nhất quán

Không có một công thức duy nhất phù hợp mọi tổ chức. Điều quan trọng là định nghĩa metric trước khi dùng để so sánh và giữ cùng cách tính qua các release.

### 2.1. Defect escape rate

Một định nghĩa thường dùng:

\[
\text{Escape Rate} =
\frac{\text{Số defect được phát hiện sau ranh giới release}}
{\text{Tổng defect đã xác nhận trong phạm vi đo}}
\times 100\%
\]

Trong đó tổng defect có thể bao gồm defect phát hiện trước release và sau release của cùng cohort release. Ví dụ:

- 42 defect được phát hiện trước release.
- 8 defect được xác nhận sau production release.
- Tổng defect thuộc cohort là 50.

\[
\text{Escape Rate} = \frac{8}{42+8}\times100\%=16\%
\]

Chỉ số này trả lời: trong số defect đã biết của cohort, bao nhiêu phần được phát hiện sau ranh giới release?

### 2.2. Defect Removal Effectiveness (DRE)

Một cách biểu diễn phổ biến:

\[
\text{DRE} =
\frac{\text{Defect được phát hiện trước release}}
{\text{Defect trước release}+\text{Defect sau release}}
\times100\%
\]

Với ví dụ trên:

\[
\text{DRE} = \frac{42}{42+8}\times100\%=84\%
\]

Theo cùng phạm vi và cách đếm, DRE và escape rate là hai cách nhìn bổ sung, tổng của chúng bằng 100%. Một số tổ chức dùng định nghĩa DRE khác hoặc phân chia theo phase; khi đó phải công bố rõ công thức.

### 2.3. Chọn mẫu số phù hợp

Các mẫu số khác nhau trả lời các câu hỏi khác nhau:

| Metric | Tử số | Mẫu số | Câu hỏi |
|---|---|---|---|
| Escape rate theo defect | Defect phát hiện sau release | Tổng defect đã xác nhận trong cohort | Tỷ trọng defect lọt qua là bao nhiêu? |
| Production defect density | Defect production | KLOC, module size hoặc đơn vị quy mô đã chọn | Mật độ defect so với quy mô ra sao? |
| Incident rate | Incident thuộc sản phẩm | Request, user, transaction hoặc thời gian vận hành | Tần suất tác động vận hành ra sao? |
| Regression recurrence | Defect tái phát | Defect đã đóng hoặc regression liên quan | Fix có bền vững không? |
| Severity-weighted escape | Tổng trọng số severity của escaped defect | Tổng trọng số severity của mọi defect trong cohort | Mức rủi ro của defect lọt qua thay đổi ra sao? |

Không dùng số lượng defect production chia cho số test case để tạo một tỷ lệ có vẻ chính xác. Hai đại lượng này không có quan hệ mẫu số tự nhiên.

### 2.4. Dùng cohort release và cửa sổ thời gian

Defect có thể được phát hiện nhiều tuần sau release. Nếu so sánh release A sau 7 ngày với release B sau 90 ngày, release B có nhiều thời gian để tích lũy escaped defect hơn.

Chọn một trong các cách:

- Cửa sổ cố định sau release, ví dụ 30 ngày hoặc 90 ngày.
- Cohort theo release và cập nhật metric khi có defect mới.
- Báo cáo rolling window, đồng thời hiển thị tuổi của từng release.

Khi có bằng chứng, gán defect về release hoặc change đã đưa lỗi vào, không mặc định gán về release tại thời điểm phát hiện. Nếu chưa xác định được introduced release, đánh dấu unattributed và báo riêng thay vì đoán. Ghi rõ ngày chốt dữ liệu. Với lỗi nghiêm trọng phát hiện sau cửa sổ, vẫn liên kết về cohort ban đầu và cập nhật báo cáo lịch sử theo quy tắc đã thống nhất.

### 2.5. Severity-weighted score và rate

Đếm mỗi defect như nhau có thể làm nhẹ đi một lỗi mất dữ liệu hoặc thanh toán sai. Có thể dùng trọng số severity để hỗ trợ ưu tiên:

\[
\text{Weighted Escape Score} =
\sum_{i=1}^{n} w(\text{severity}_i)
\]

Ví dụ tổ chức có thể quy ước Critical = 10, High = 5, Medium = 2, Low = 1. Đây là trọng số quản trị nội bộ, không phải thang đo phổ quát. Báo cáo cả số lượng thô và trọng số để người đọc không nhầm điểm số với số defect.

Nếu cần so sánh theo tỷ lệ, có thể tính:

\[
\text{Weighted Escape Rate} =
\frac{\sum w(\text{severity của escaped defect})}
{\sum w(\text{severity của mọi defect trong cohort})}
\times 100\%
\]

Weighted escape score chỉ là tổng trọng số escaped defect; nó không phải tỷ lệ và không nên dùng thay cho weighted escape rate khi quy mô cohort khác nhau.

### 2.6. Phân tầng thay vì chỉ xem tổng

Tổng escape rate có thể che giấu một vùng rủi ro. Phân tầng theo:

- Feature hoặc business capability.
- Service/module và dependency.
- Severity và loại tác động.
- Release, change type và team.
- Giai đoạn phát hiện.
- Browser, OS, region hoặc deployment ring.
- Loại test được kỳ vọng phát hiện defect.

Nếu escape rate tổng giảm nhưng lỗi Critical trong luồng thanh toán tăng, chất lượng kiểm soát rủi ro không thể được coi là cải thiện.

## 3. Phân tích một escaped defect

Mục tiêu của post-escape analysis là hiểu cơ chế, điểm có thể phát hiện sớm hơn và hành động ngăn tái phát. Không dừng ở câu trả lời “thiếu test”.

### 3.1. Bảo toàn bằng chứng

Trước khi log hết hạn hoặc môi trường thay đổi, thu thập:

- Incident timeline và deployment timeline.
- Release/commit/config revision và image digest.
- Request ID, correlation ID, trace và application log.
- Error rate, latency, resource và dependency metrics.
- Test report, CI artifact và kết quả các attempt liên quan.
- Dữ liệu đầu vào đã sanitize và trạng thái database cần thiết.
- Browser, OS, region, tenant hoặc feature flag liên quan.
- Hành động người dùng hoặc luồng hệ thống dẫn đến symptom.

Không sao chép secret, token hoặc dữ liệu cá nhân thật vào báo cáo. Dùng ID đã redact và lưu artifact theo quyền truy cập.

### 3.2. Viết mô tả failure có thể kiểm tra

Tránh mô tả chung như “đơn hàng đôi khi sai”. Ghi:

- Điều kiện đầu vào.
- Hành động hoặc chuỗi sự kiện.
- Expected behavior.
- Actual behavior.
- Tần suất và phạm vi ảnh hưởng.
- Version và môi trường.
- Cách tái hiện hoặc bằng chứng quan sát.

Ví dụ:

~~~text
Khi hai request cập nhật cùng một order version được gửi gần đồng thời,
API trả 200 cho cả hai nhưng một cập nhật bị ghi đè.
Expected: chỉ một cập nhật được chấp nhận hoặc conflict được trả theo contract.
Actual: response thứ hai thành công nhưng trạng thái cuối không chứa thay đổi của request đó.
Observed on: release 5.12, production region A.
Evidence: request IDs, trace IDs, order version history và database audit events.
~~~

### 3.3. Dựng timeline và causal chain

Nối sự kiện từ trigger đến symptom. Kiểm tra event time, log time và ingest time; tính đến clock skew giữa runner, service và database.

Ví dụ chuỗi giả thuyết:

~~~text
Hai request đọc cùng version
    -> cả hai vượt qua bước kiểm tra version
    -> request sau ghi đè kết quả request trước
    -> dữ liệu cuối thiếu một cập nhật
    -> người dùng nhìn thấy số liệu không đúng
~~~

Mỗi mũi tên cần bằng chứng. Nếu chỉ biết hai request đến gần nhau và dữ liệu sai, chưa đủ để kết luận race condition. Trace, transaction log và phép tái hiện có kiểm soát giúp kiểm tra cơ chế.

### 3.4. Xác định nơi đáng lẽ có thể phát hiện

Hỏi lần lượt:

- Requirement hoặc acceptance criteria có mô tả hành vi cần bảo vệ không?
- Unit test có thể kiểm tra logic bị sai không?
- Integration test có cần xác minh transaction, schema hoặc dependency không?
- Contract test có phát hiện sai request/response giữa service không?
- End-to-end test có cần xác minh luồng người dùng không?
- Load, stress hoặc concurrency test có cần kích hoạt điều kiện?
- Security, compatibility hoặc resilience test có cần kiểm tra failure mode?
- Production monitoring có thể phát hiện symptom sớm hơn không?

Không mặc định mọi escaped defect đều cần thêm end-to-end test. Chọn tầng nhỏ nhất có thể tái hiện cơ chế, rồi bổ sung kiểm tra ở tầng cao hơn nếu rủi ro nằm ở tích hợp.

### 3.5. Phân biệt test chưa tồn tại với test đã tồn tại nhưng không bắt lỗi

Hai trường hợp cần hành động khác nhau:

**Thiếu test:** không có test nào bao phủ điều kiện hoặc contract liên quan. Cần bổ sung scenario, test data và tầng kiểm tra phù hợp.

**Test có nhưng không phát hiện:** test chạy nhưng oracle yếu, assertion sai, fixture không tạo điều kiện, test bị skip/quarantine, retry che failure hoặc kết quả không được gate. Cần sửa chất lượng test và cơ chế vận hành.

Nếu không phân biệt hai trường hợp, nhóm có thể tăng số lượng test nhưng vẫn giữ nguyên lỗ hổng.

## 4. Những giới hạn thường gặp của test suite

Test suite chỉ kiểm tra các hành vi, input, trạng thái và môi trường mà nó được thiết kế để quan sát. Pass không chứng minh hệ thống không có lỗi; nó chỉ cho biết các assertion đã thực hiện không phát hiện sai lệch trong phạm vi lần chạy đó.

### 4.1. Requirement và acceptance criteria không đầy đủ

Nếu yêu cầu không mô tả hành vi biên, lỗi có thể không được đưa vào test design. Ví dụ, yêu cầu “cập nhật số dư” không nói cách xử lý hai request đồng thời, retry hoặc duplicate message.

Cải tiến:

- Bổ sung invariant và business rule.
- Xác định negative case, boundary và failure mode.
- Làm rõ ownership khi nhiều request cùng sửa dữ liệu.
- Đưa điều kiện phi chức năng vào tiêu chí chấp nhận.

### 4.2. Test oracle yếu hoặc sai

Test oracle quyết định kết quả nào được xem là đúng. Một test có thể có nhiều input nhưng vẫn không phát hiện lỗi nếu expected được tính bằng cùng logic sai với production.

Ví dụ, test tính expected total bằng cùng hàm rounding đang được kiểm tra. Cả production và test cùng làm tròn sai, nên test vẫn pass.

Cải tiến:

- Tạo expected độc lập từ quy tắc nghiệp vụ hoặc ví dụ đã được xác minh.
- Dùng golden data có nguồn rõ.
- Kiểm tra invariant, side effect và kết quả qua một đường độc lập.
- Review expected values trong test quan trọng.

### 4.3. Input và test data không đại diện

Test chỉ dùng dữ liệu nhỏ, sạch và đồng nhất có thể bỏ qua:

- Giá trị biên, null, empty và duplicate.
- Dữ liệu cũ sau migration.
- Unicode, timezone và locale khác nhau.
- Kích thước lớn hoặc phân phối lệch.
- Quan hệ dữ liệu phức tạp.
- Trạng thái bị gián đoạn giữa workflow.

Cải tiến bằng boundary-value analysis, equivalence partitioning, dữ liệu tổng hợp sát thực tế và seed tái lập. Không cần sao chép production data nguyên trạng; dữ liệu tổng hợp có thể bảo vệ privacy và tái sử dụng.

### 4.4. Môi trường test khác production

Khác biệt có thể nằm ở:

- OS, runtime, JDK hoặc browser.
- CPU, memory, disk và network.
- Database engine, collation, isolation level hoặc schema.
- Cache, queue, connection pool và autoscaling.
- Feature flag, secrets/config và deployment topology.
- Region, latency và service quota.

Cải tiến:

- Dùng image và dependency version có thể truy vết.
- Giữ cấu hình gần production ở ranh giới cần kiểm tra.
- Kiểm tra migration trên dữ liệu có quy mô và phân phối phù hợp.
- Chạy canary hoặc smoke test sau deploy.
- Ghi metadata môi trường vào report.

### 4.5. Chỉ kiểm tra unit, thiếu tích hợp

Unit test có thể xác minh logic trong isolation nhưng không phát hiện:

- Serialization/deserialization không tương thích.
- Query hoặc transaction sai trên database thật.
- Message schema không tương thích.
- Timeout, retry và circuit breaker cấu hình sai.
- Wiring hoặc permission giữa service.

Cải tiến bằng integration test và contract test tập trung vào ranh giới có rủi ro. Giữ unit test để kiểm tra logic nhanh; không thay toàn bộ bằng E2E.

### 4.6. End-to-end test không đủ đại diện

E2E test thường chậm, tốn tài nguyên và bao phủ ít tổ hợp. Một suite chỉ có vài happy path có thể bỏ qua error handling, role, data state, concurrency và browser compatibility.

Cải tiến:

- Chọn E2E theo luồng nghiệp vụ có rủi ro cao.
- Bổ sung test ở tầng thấp hơn cho nhiều biến thể.
- Phân tầng theo role, state, feature flag và dependency.
- Giữ regression cho incident thật.

### 4.7. Thiếu non-functional testing

Test chức năng pass không chứng minh hệ thống đáp ứng:

- Performance và latency dưới tải.
- Capacity và resource limits.
- Resilience khi dependency chậm hoặc mất kết nối.
- Recovery sau restart hoặc failover.
- Security và authorization.
- Accessibility, usability và compatibility.

Chọn non-functional test theo risk profile, SLA/SLO và hậu quả khi vi phạm. Không đợi production mới phát hiện queue backlog, memory leak hoặc throughput giảm.

### 4.8. Thiếu concurrency và asynchronous testing

Test tuần tự có thể không phát hiện race condition, lost update, duplicate processing, message ordering hoặc eventual consistency.

Cải tiến:

- Tạo test concurrency với barrier/latch hoặc workload có kiểm soát.
- Assert invariant nghiệp vụ thay vì thứ tự thread.
- Kiểm tra idempotency và duplicate delivery.
- Kiểm tra timeout, retry, dead-letter và recovery.
- Dùng trace để liên kết producer, consumer và request.

### 4.9. Thiếu security và authorization coverage

Happy path với admin account không kiểm tra:

- User không có quyền.
- Tenant isolation.
- Object-level authorization.
- Expired/revoked token.
- Input validation và abuse cases.
- Secret leakage trong log hoặc error response.

Cải tiến ma trận role/resource/action và negative authorization test. Dùng dữ liệu test an toàn, không đưa credential thật vào fixture.

### 4.10. Test flaky, retry và quarantine làm giảm tín hiệu

Nếu pipeline chỉ giữ kết quả cuối cùng, fail-then-pass có thể biến thành pass. Test quarantine lâu ngày hoặc bị skip cũng tạo vùng mù.

Cải tiến:

- Lưu từng attempt và phân loại fail-then-pass.
- Theo dõi quarantine với owner và deadline.
- Báo cáo test skipped/disabled riêng.
- Không retry assertion failure như mặc định.
- Đưa test trở lại gate khi đạt tiêu chí.

### 4.11. Observability chưa đủ

Test có thể phát hiện failure nhưng thiếu request ID, trace hoặc log khiến defect không được phân loại đúng. Ngược lại, monitoring có thể chỉ báo CPU tăng mà không liên kết được với request gây lỗi.

Cải tiến:

- Correlation ID xuyên service.
- Structured log và distributed trace.
- Metric theo endpoint, tenant/region phù hợp và dependency.
- Alert gắn với user impact hoặc SLO.
- Lưu evidence và deployment metadata.

## 5. Phân tích giới hạn theo tầng kiểm thử

Mỗi tầng có phạm vi và giới hạn riêng. Không có một loại test nào thay thế hoàn toàn các loại còn lại.

| Tầng | Phát hiện tốt | Giới hạn thường gặp |
|---|---|---|
| Static analysis | Một số lỗi cấu trúc, type, lint, security pattern | Không xác minh hành vi runtime |
| Unit | Logic nhỏ, boundary và state transition | Mock có thể che lỗi tích hợp |
| Component | Hành vi module với collaborator kiểm soát | Có thể bỏ qua topology và dependency thật |
| Integration | Database, broker, serialization và service boundary | Chạy chậm hơn, số tổ hợp vẫn hữu hạn |
| Contract | Tương thích request/response và schema | Không chứng minh toàn bộ workflow |
| End-to-end | Luồng người dùng xuyên hệ thống | Ít scenario, khó chẩn đoán, phụ thuộc môi trường |
| Performance/load | Latency, throughput, capacity và saturation | Kết quả phụ thuộc workload và môi trường |
| Resilience | Timeout, retry, failover và recovery | Cần fault injection có kiểm soát |
| Security | Authorization, input handling và threat cases | Phụ thuộc threat model và phạm vi kiểm tra |
| Production monitoring | Hành vi thật và user impact | Thường phát hiện sau khi tác động đã bắt đầu |

Khi một defect lọt qua, hãy xác định tầng nào có thể phát hiện nó với chi phí và độ tin cậy hợp lý. Ví dụ, logic tính phí có thể được bảo vệ bằng unit test với oracle độc lập; transaction race cần integration/concurrency test; latency dưới tải cần performance test và production SLO.

## 6. Phân tích lỗi theo severity và tác động

Không phải mọi escaped defect đều có cùng rủi ro. Ưu tiên điều tra dựa trên tác động, phạm vi, khả năng tái hiện và hậu quả.

### 6.1. Severity và priority

- **Severity:** mức độ nghiêm trọng của tác động khi lỗi xảy ra.
- **Priority:** mức ưu tiên xử lý theo thời điểm, phạm vi và nguồn lực.

Một lỗi severity cao có thể có priority khẩn cấp dù chỉ ảnh hưởng một nhóm nhỏ. Một lỗi cosmetic severity thấp có thể có priority cao trước một sự kiện ra mắt, nhưng không nên đánh đồng hai khái niệm.

### 6.2. Các chiều tác động cần ghi

- Số user, tenant hoặc transaction bị ảnh hưởng.
- Dữ liệu mất, sai hoặc bị lộ.
- Tác động tài chính hoặc vận hành.
- Thời gian kéo dài và khả năng tự phục hồi.
- Có workaround an toàn hay không.
- Phạm vi region, platform và version.
- Có vi phạm SLA/SLO hoặc nghĩa vụ hợp đồng không.

### 6.3. Phân tầng escaped defect

Ví dụ:

| Nhóm | Ví dụ | Hướng phân tích |
|---|---|---|
| Critical | Mất dữ liệu hoặc giao dịch sai diện rộng | Invariant, transaction, recovery và alert |
| High | Luồng nghiệp vụ chính không dùng được | Integration, contract, role và dependency |
| Medium | Một nhóm điều kiện hoặc nền tảng bị lỗi | Boundary, compatibility và test data |
| Low | Sai lệch hiển thị ít ảnh hưởng | UI assertion, visual/accessibility và browser matrix |

Severity phải theo quy trình phân loại của tổ chức; bảng chỉ minh họa cách liên kết tác động với hướng điều tra.

## 7. Post-escape review: quy trình điều tra sau khi lỗi lọt qua

Một review hiệu quả không nhằm tìm cá nhân để quy lỗi. Nó nhằm xác định hệ thống kiểm soát nào đã thiếu, sai hoặc không được vận hành.

### 7.1. Bước 1 — Mô tả và xác nhận defect

Xác minh symptom, expected/actual, điều kiện, version, phạm vi và tác động. Phân biệt lỗi sản phẩm với cấu hình, dữ liệu, thao tác vận hành hoặc dependency ngoài.

### 7.2. Bước 2 — Bảo toàn và nối bằng chứng

Liên kết incident, request, trace, log, deployment, config và test run. Ghi rõ dữ liệu nào thiếu, sampling hoặc clock skew có thể ảnh hưởng kết luận.

### 7.3. Bước 3 — Tái hiện hoặc tạo reproduction gần nhất

Dùng test data tổng hợp, môi trường cô lập, replay request hoặc fault injection an toàn. Nếu không thể tái hiện, ghi điều kiện chưa kiểm soát thay vì khẳng định lỗi đã hết.

### 7.4. Bước 4 — Xác định test gap

Đặt câu hỏi:

- Test case nào lẽ ra phải phát hiện?
- Test có tồn tại và có chạy trong pipeline không?
- Input có tạo điều kiện gây lỗi không?
- Expected/oracle có độc lập và đủ chặt không?
- Assertion có kiểm tra đúng field/invariant không?
- Test có bị retry, skip, quarantine hoặc gate policy bỏ qua không?
- Môi trường có đại diện cho điều kiện gây lỗi không?
- Kết quả có được lưu và review không?

### 7.5. Bước 5 — Xác định nguyên nhân hệ thống

Phân loại khoảng trống:

- Requirement/test design gap.
- Test implementation/oracle gap.
- Test data/fixture gap.
- Environment/configuration gap.
- Integration/dependency gap.
- Non-functional/security/concurrency gap.
- CI gate/ownership/process gap.
- Observability/alerting gap.

Một defect có thể có nhiều nguyên nhân góp phần. Ví dụ, test không tạo tải đồng thời là design gap; thiếu request tracing là observability gap; review bỏ qua failure là process gap.

### 7.6. Bước 6 — Chọn hành động và owner

Mỗi action cần:

- Mô tả thay đổi cụ thể.
- Owner và deadline.
- Tầng test hoặc hệ thống được sửa.
- Evidence cần để xác nhận.
- Metric hoặc tín hiệu theo dõi sau triển khai.

Không kết thúc review bằng action chung chung như “tăng test coverage” hoặc “cải thiện chất lượng”.

### 7.7. Bước 7 — Xác minh và theo dõi

Chạy regression có thể tái hiện defect, kiểm tra test gate, theo dõi cùng metric trong các release tiếp theo và xác nhận không có tái phát. Nếu metric thay đổi do cách phân loại hoặc cửa sổ đo, ghi lại để tránh so sánh sai.

## 8. Ví dụ phân tích escaped defect

### 8.1. Sai tổng tiền do rounding

**Symptom:** một số đơn hàng có tổng tiền lệch một đơn vị nhỏ sau khi áp dụng giảm giá.

**Điều kiện:** tổng tiền có phần thập phân ở ranh giới làm tròn và nhiều dòng hàng.

**Test suite hiện có:** unit test chỉ dùng số tròn; expected được tính bằng cùng helper rounding với production.

**Khoảng trống:** boundary data thiếu; oracle không độc lập; test không kiểm tra nhiều dòng hàng.

**Cải tiến:**

1. Xác định quy tắc rounding theo currency và cấp tính toán.
2. Tạo expected độc lập bằng ví dụ đã được nghiệp vụ xác nhận.
3. Thêm unit test cho boundary và thứ tự áp dụng discount/tax/rounding.
4. Thêm integration test xác minh persisted amount và API response.
5. Theo dõi metric mismatch giữa ledger và order total.

### 8.2. Lost update khi hai request đồng thời

**Symptom:** một cập nhật biến mất khi hai client sửa cùng entity.

**Test suite hiện có:** API integration test chạy tuần tự; không có version conflict hoặc concurrency scenario.

**Khoảng trống:** thiếu concurrency test; test chỉ kiểm tra response 200 mà không xác minh invariant cuối.

**Cải tiến:**

1. Xác định contract optimistic locking hoặc conflict response.
2. Tạo hai request đọc cùng version rồi đồng bộ thời điểm gửi.
3. Xác minh chỉ một cập nhật thành công hoặc kết quả được merge đúng contract.
4. Kiểm tra database state và audit/version history.
5. Thêm alert cho conflict bất thường hoặc lost-update symptom nếu có thể quan sát.

### 8.3. Migration chậm trên dữ liệu lớn

**Symptom:** deployment hoàn tất ở staging nhưng production migration vượt maintenance window.

**Test suite hiện có:** migration test dùng database rỗng và vài record.

**Khoảng trống:** dữ liệu không đại diện; không đo duration, lock hoặc transaction log growth.

**Cải tiến:**

1. Tạo dataset tổng hợp có quy mô và phân phối gần production.
2. Đo migration duration, lock wait, memory và disk.
3. Kiểm tra backward compatibility khi application version cũ và mới cùng tồn tại.
4. Thử rollback/recovery theo runbook.
5. Đặt ngưỡng performance và theo dõi migration trong canary.

### 8.4. Authorization sai ở một tenant

**Symptom:** user của tenant A đọc được tài nguyên thuộc tenant B.

**Test suite hiện có:** E2E chỉ chạy với admin account và một tenant.

**Khoảng trống:** thiếu negative authorization test và kiểm tra tenant isolation ở object level.

**Cải tiến:**

1. Tạo hai tenant và user có quyền khác nhau.
2. Kiểm tra truy cập chéo bằng ID trực tiếp, list/search và nested resource.
3. Xác minh cả response lẫn side effect/log.
4. Thêm security regression ở API/service layer.
5. Theo dõi access denied và truy cập bất thường mà không ghi secret.

### 8.5. Timeout chỉ xuất hiện dưới tải

**Symptom:** request chậm và timeout khi lượng công việc tăng.

**Test suite hiện có:** functional test chạy một request tại một thời điểm.

**Khoảng trống:** không có workload đại diện, không đo tail latency hoặc queue saturation.

**Cải tiến:**

1. Xác định workload, concurrency và latency objective.
2. Chạy load test theo profile thực tế và tăng tải có kiểm soát.
3. Đo p50/p95/p99, error rate, queue depth và resource saturation.
4. Kiểm tra timeout/retry/circuit breaker và recovery.
5. Đưa SLO alert và canary metric vào vận hành.

## 9. Chuyển escaped defect thành cải tiến test suite

Một escaped defect nên tạo ra một hoặc nhiều hành động có thể kiểm chứng. Chọn nơi sửa dựa trên nguyên nhân.

| Nguyên nhân | Hành động kiểm thử | Hành động vận hành/sản phẩm |
|---|---|---|
| Thiếu boundary case | Unit/parameterized test với biên và giá trị bất thường | Làm rõ rule và validation |
| Oracle sai | Expected độc lập, golden data hoặc invariant | Review acceptance criteria |
| Data không đại diện | Dataset tổng hợp sát phân phối thực | Data generation và privacy controls |
| Transaction/race | Integration/concurrency regression | Locking, versioning hoặc idempotency |
| Contract mismatch | Contract test consumer/provider | Versioning và compatibility policy |
| Migration/performance | Test với volume, profile và threshold | Migration plan, canary, rollback |
| Authorization gap | Negative role/tenant matrix | Policy enforcement và audit |
| Dependency failure | Fault injection và resilience test | Timeout, retry, circuit breaker |
| Test bị bỏ qua | CI gate và ownership rule | Review skip/quarantine |
| Thiếu observability | Assertion/log/trace correlation | Dashboard, alert và retention |

### 9.1. Thêm regression ở tầng nhỏ nhất có thể

Nếu lỗi nằm trong phép tính thuần, unit test thường là nơi nhanh và chính xác nhất. Nếu lỗi phụ thuộc database transaction, dùng integration test với database phù hợp. Nếu lỗi do interaction giữa service, contract hoặc end-to-end test có thể cần thiết.

Không chỉ thêm một E2E test cho mọi incident. E2E chậm và khó cô lập; nó nên xác minh các ranh giới quan trọng, trong khi nhiều biến thể được kiểm tra ở tầng thấp hơn.

### 9.2. Giữ reproduction input

Lưu seed, request shape đã sanitize, dataset fixture, version và điều kiện gây lỗi. Regression phải có thể chạy lại mà không cần dữ liệu production nhạy cảm.

### 9.3. Kiểm tra test có thực sự bắt defect

Khi an toàn, tái tạo điều kiện defect hoặc dùng mutation/fault injection để xác minh regression thất bại trước fix và pass sau fix. Nếu test vẫn pass khi lỗi được đưa lại, assertion hoặc oracle chưa đủ mạnh.

### 9.4. Cập nhật test strategy và risk model

Nếu defect cho thấy một lớp rủi ro chưa được kiểm tra, cập nhật ma trận risk-to-test:

- Rủi ro và hậu quả.
- Điều kiện kích hoạt.
- Tầng test chịu trách nhiệm.
- Test ID/regression.
- Môi trường và dữ liệu.
- Owner.
- Evidence và metric sau release.

## 10. Dùng operational metrics để biết suite đang cải thiện

Một dashboard nên kết hợp chỉ số kết quả sản phẩm với chỉ số chất lượng kiểm thử và khả năng vận hành.

### 10.1. Metrics về escaped defect

- Escape rate theo release/cohort.
- DRE theo cùng cohort.
- Số escaped defect theo severity.
- Weighted escape score nếu tổ chức có thang trọng số.
- Defect recurrence sau khi đóng.
- Thời gian từ first observable đến detected.
- Thời gian từ detected đến mitigated/resolved.
- Tác động user/transaction và SLO.

### 10.2. Metrics về test suite

- Regression coverage cho escaped defect đã biết.
- Tỷ lệ regression bắt được fault/mutation ở phạm vi chọn mẫu.
- Test pass rate lần đầu và fail-then-pass rate.
- Flaky rate theo suite, test và môi trường.
- Test skipped/disabled/quarantined count và tuổi quarantine.
- Tỷ lệ test có owner, metadata và evidence đầy đủ.
- Duration p50/p95 và timeout rate.
- Tỷ lệ CI gate failure được phân loại trong thời gian mục tiêu.

### 10.3. Metrics về vận hành

- Time to detect và time to mitigate.
- Alert precision/false positive.
- Tỷ lệ incident có trace/log đủ để điều tra.
- SLO error budget burn.
- Tỷ lệ canary rollback hoặc release pause do tín hiệu chất lượng.

Không nên tối ưu một metric đơn lẻ. Ví dụ, test pass rate tăng có thể do test bị skip nhiều hơn; escape rate giảm có thể do cửa sổ quan sát ngắn hơn hoặc defect chưa được báo cáo.

### 10.4. Định nghĩa metric trong data dictionary

Với mỗi metric, ghi:

- Tên và mục tiêu.
- Công thức chính xác.
- Định nghĩa defect/incident.
- Nguồn dữ liệu và owner.
- Cohort và cửa sổ thời gian.
- Quy tắc deduplicate.
- Cách xử lý reopen/reclassify.
- Tần suất cập nhật.
- Giới hạn và caveat.

Ví dụ:

| Trường | Định nghĩa |
|---|---|
| Metric | Production escape rate |
| Cohort | Defect thuộc release 5.12 |
| Numerator | Defect được xác nhận sau production deployment |
| Denominator | Defect trước release + defect sau release của cohort |
| Window | 30 ngày sau deployment, cập nhật khi có defect mới |
| Exclusions | Duplicate ticket được gộp vào defect gốc |
| Owner | Quality engineering |

Định nghĩa này giúp người xem hiểu vì sao số liệu có thể thay đổi khi defect mới được xác nhận hoặc ticket được deduplicate.

## 11. Đọc metric mà không tạo động cơ sai

Metric có thể khiến hành vi nhóm lệch khỏi mục tiêu nếu được dùng như chỉ tiêu thưởng/phạt đơn lẻ.

### 11.1. Không phạt team chỉ vì phát hiện nhiều defect

Team báo cáo defect sớm và minh bạch có thể có số defect cao hơn team ít ghi nhận. Đếm defect đơn lẻ không phản ánh chất lượng.

### 11.2. Không khuyến khích đóng ticket quá sớm

Nếu DRE được dùng như mục tiêu, nhóm có thể phân loại defect production thành change request hoặc duplicate để giảm escape rate. Cần quy tắc phân loại chung và review độc lập cho defect nghiêm trọng.

### 11.3. Không so sánh team khi scope khác nhau

Team có hệ thống legacy, lượng traffic và risk profile khác nhau không nên được xếp hạng chỉ bằng escape rate. Phân tầng theo severity, domain, release size và exposure.

### 11.4. Không nhầm code coverage với khả năng phát hiện

Code coverage cho biết code được thực thi trong test, không cho biết expected đúng, assertion đủ mạnh hoặc input đại diện. Coverage tăng không tự động làm escaped defect giảm.

### 11.5. Báo cáo cả tín hiệu tích cực và giới hạn

Ví dụ, escape rate giảm từ 18% xuống 12%, nhưng số Critical defect giữ nguyên và quarantine tăng. Kết luận phù hợp là tỷ trọng defect lọt qua giảm trong cohort đo, nhưng rủi ro nghiêm trọng chưa cải thiện rõ và suite có thêm test bị loại khỏi gate.

## 12. Thiết kế review sau release và vòng phản hồi

Post-release review nên có lịch và dữ liệu nhất quán, không chỉ diễn ra sau incident lớn.

### 12.1. Review định kỳ

Theo chu kỳ release hoặc tháng:

- Xem escaped defect theo severity và feature.
- Kiểm tra defect tái phát và regression bị thiếu.
- Xem test bị skip/quarantine và lý do.
- So sánh flaky rate, first-attempt pass và test duration.
- Xác định release hoặc môi trường có thay đổi bất thường.
- Kiểm tra action còn mở, owner và deadline.

### 12.2. Review ngay sau defect nghiêm trọng

Với Critical/High defect, review sớm khi bằng chứng còn đầy đủ. Tập trung vào:

- Tác động và phạm vi.
- Causal chain.
- Vì sao detection không xảy ra trước release.
- Vì sao monitoring không phát hiện sớm hơn.
- Biện pháp giảm tác động ngay.
- Regression và guardrail cần bổ sung.

### 12.3. Đóng action bằng evidence

Không đóng action chỉ vì code đã merge. Yêu cầu evidence:

- Regression chạy trong CI.
- Test fail khi điều kiện defect được mô phỏng.
- Test pass sau fix.
- Gate/monitoring đã được cấu hình.
- Owner xác nhận và tài liệu vận hành được cập nhật.

### 12.4. Theo dõi tái phát

Liên kết regression với defect gốc. Khi cùng symptom hoặc nguyên nhân xuất hiện lại, đánh dấu recurrence và xem lại giả thuyết, không mở một ticket rời rạc làm mất lịch sử.

## 13. Quy trình tổng hợp phân tích lỗi lọt qua

Một quy trình thực tế:

1. Xác định defect, release cohort, ranh giới escape và severity.
2. Ghi expected/actual, điều kiện kích hoạt và user impact.
3. Bảo toàn log, trace, test report, deployment và environment metadata.
4. Dựng timeline và causal chain.
5. Tái hiện trong môi trường kiểm soát hoặc ghi rõ giới hạn reproduction.
6. Xác định test nào lẽ ra phát hiện và vì sao không phát hiện.
7. Phân loại gap: requirement, oracle, data, environment, integration, non-functional, security, CI/process hoặc observability.
8. Chọn regression ở đúng tầng và giữ reproduction input.
9. Thêm action cho sản phẩm, test suite và vận hành với owner/deadline.
10. Xác minh regression bắt được defect và gate/monitoring hoạt động.
11. Cập nhật metric theo cohort, cửa sổ và quy tắc deduplicate.
12. Theo dõi recurrence và hiệu quả qua các release tiếp theo.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Defect được phát hiện sau release"] --> B["Xác định cohort, severity và impact"]
    B --> C["Bảo toàn evidence và dựng timeline"]
    C --> D["Tái hiện và xác định causal chain"]
    D --> E["Tìm test/detection gap"]
    E --> F["Phân loại requirement, oracle, data, env, integration, NFR, CI hoặc observability"]
    F --> G["Tạo regression và action có owner"]
    G --> H["Xác minh test bắt defect và gate hoạt động"]
    H --> I["Cập nhật escape metrics"]
    I --> J["Theo dõi recurrence và review release tiếp theo"]
~~~

## 14. Những sai lầm thường gặp

- **Chỉ thêm một test có cùng input:** không tìm nguyên nhân và điều kiện kích hoạt thực.
- **Cho rằng mọi lỗi production là do thiếu test:** có thể là test bị bỏ qua, gate sai hoặc lỗi phát sinh sau kiểm thử.
- **Không định nghĩa ranh giới escape:** trộn UAT, canary và production.
- **Tính escape rate không có cohort/window:** so sánh các release không công bằng.
- **Đếm ticket thay vì defect đã deduplicate:** một lỗi tạo nhiều incident hoặc support ticket.
- **Chỉ nhìn tổng defect:** bỏ qua severity và user impact.
- **Dùng code coverage làm bằng chứng test effectiveness:** coverage không đánh giá oracle.
- **Expected được tính bằng cùng logic production:** test và code cùng sai.
- **Chỉ chạy happy path:** thiếu boundary, negative, role và failure mode.
- **Chỉ dùng unit test:** bỏ qua transaction, serialization và service contract.
- **Chỉ dùng E2E:** suite chậm nhưng vẫn thiếu nhiều tổ hợp và khó chẩn đoán.
- **Bỏ qua concurrency và non-functional behavior:** lỗi chỉ xuất hiện dưới tải hoặc lịch thực thi khác.
- **Test data quá sạch:** không phản ánh dữ liệu cũ, lớn hoặc không đồng nhất.
- **Môi trường khác production:** không ghi version/config và topology.
- **Retry che failure:** chỉ lưu kết quả cuối cùng.
- **Quarantine vô thời hạn:** tạo vùng mù trong CI gate.
- **Không có owner cho action:** post-escape review không dẫn tới thay đổi.
- **Đóng action sau khi merge code:** chưa xác minh regression và monitoring.
- **Dùng metric để xếp hạng team:** tạo động cơ che giấu defect hoặc thay đổi phân loại.

## Checklist phân tích lỗi lọt qua

- [ ] Ranh giới escape và release cohort được xác định rõ.
- [ ] Defect được phân biệt với incident, symptom và duplicate ticket.
- [ ] Severity, user impact và phạm vi được ghi nhận.
- [ ] Introduced at, first observable, detected at và resolved at được tách riêng.
- [ ] Log, trace, test report, deployment và environment metadata được bảo toàn.
- [ ] Timeline và causal chain có bằng chứng cho từng bước.
- [ ] Đã xác định test nào lẽ ra phát hiện defect.
- [ ] Đã kiểm tra test có tồn tại, có chạy và có được gate hay không.
- [ ] Đã đánh giá expected/oracle, assertion và test data.
- [ ] Đã đánh giá khác biệt môi trường và dependency.
- [ ] Đã xem xét integration, concurrency, performance, resilience và security khi phù hợp.
- [ ] Regression được thêm ở đúng tầng và có reproduction input.
- [ ] Regression fail khi defect được mô phỏng và pass sau fix.
- [ ] Action có owner, deadline và evidence hoàn tất.
- [ ] Escape rate/DRE có công thức, mẫu số, cohort và cửa sổ rõ.
- [ ] Metric được phân tầng theo severity/feature/release.
- [ ] Retry, skip và quarantine được báo cáo riêng.
- [ ] Có kế hoạch theo dõi recurrence và review sau release.

## Kết luận

Lỗi lọt qua là tín hiệu cho thấy một rủi ro đã đi qua ranh giới kiểm soát, nhưng không tự nói nguyên nhân nằm ở đâu. Phân tích tốt phải bảo toàn bằng chứng, dựng causal chain, xác định nơi có thể phát hiện sớm hơn và phân biệt thiếu test với oracle yếu, dữ liệu không đại diện, môi trường khác biệt, gate bị bỏ qua hoặc observability chưa đủ. Đo escape rate và DRE theo cohort, mẫu số và cửa sổ thống nhất; phân tầng theo severity và tác động; rồi chuyển kết quả review thành regression, guardrail và monitoring có owner. Khi đo lường và hành động được nối với nhau, test suite có thể cải thiện theo rủi ro thực tế thay vì chỉ tăng số lượng test hoặc code coverage.
