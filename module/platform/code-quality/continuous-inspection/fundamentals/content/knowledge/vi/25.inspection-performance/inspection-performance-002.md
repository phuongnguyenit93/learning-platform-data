# Tách bước nhanh và bước chuyên sâu theo mục đích phản hồi

## 1. Vì sao cần chia inspection thành nhiều giai đoạn?

Continuous inspection có thể chạy nhiều loại kiểm tra: phân tích tĩnh, kiểm thử, coverage, duplication, complexity, dependency analysis và đánh giá quality gate. Nếu mọi kiểm tra đều chạy đầy đủ sau mỗi lần developer push một commit, thời gian phản hồi có thể kéo dài. Developer phải chờ lâu mới biết lỗi cú pháp, test failure hoặc một finding đơn giản trong phần code vừa sửa.

Ngược lại, nếu chỉ chạy một tập kiểm tra rất nhanh ở mọi thời điểm, nhóm có thể bỏ sót vấn đề liên quan tới toàn repository, dependency, kiến trúc hoặc tương tác giữa các module. Một PR có thể pass nhưng bản phát hành vẫn chưa được kiểm tra đầy đủ.

Cách tổ chức phù hợp là chia inspection theo mục đích phản hồi và thời điểm cần quyết định:

- **Bước nhanh (fast feedback):** phát hiện sớm lỗi có thể xác định trong phạm vi thay đổi, trả kết quả trong thời gian ngắn để developer sửa ngay.
- **Bước chuyên sâu (deep inspection):** kiểm tra rộng và sâu hơn, có thể chạy lâu hơn, dùng nhiều tài nguyên hơn và phục vụ tích hợp nhánh chính, lịch định kỳ hoặc phát hành.

Chia giai đoạn không có nghĩa giảm yêu cầu chất lượng. Mỗi giai đoạn cần có phạm vi, tiêu chí bắt buộc và kết quả rõ ràng. Các kiểm tra quan trọng đối với quyết định merge hoặc release phải được chạy ở thời điểm phù hợp trước khi quyết định đó được chấp nhận.

## 2. Phân biệt mục đích phản hồi với độ sâu kiểm tra

Không nên chỉ phân loại job theo tên như lint, test hoặc scan. Hãy bắt đầu từ câu hỏi mà người nhận phản hồi cần được trả lời.

| Người nhận và thời điểm | Câu hỏi cần trả lời | Loại kiểm tra phù hợp |
|---|---|---|
| Developer khi lưu hoặc commit | Có lỗi hiển nhiên nào trong phần vừa sửa? | Formatter, lint nhanh, compile/check chọn lọc |
| Reviewer khi mở PR | Thay đổi có lỗi mới hoặc vi phạm policy không? | Changed-scope analysis, unit tests, new-code gate |
| Maintainer khi merge vào main | Tích hợp có làm suy giảm chất lượng toàn nhánh không? | Full build/test, full analysis, gate của main |
| Team trong lịch định kỳ | Nợ kỹ thuật hoặc rủi ro nào đang tồn tại trên toàn hệ thống? | Full scan, integration tests, trend và dependency review |
| Release owner trước phát hành | Artifact này có đủ bằng chứng để phát hành không? | Release build, test suite bắt buộc, security/dependency scan và gate |

Một kiểm tra có thể xuất hiện ở nhiều giai đoạn với cấu hình khác nhau. Ví dụ, unit test nhanh chạy trên module bị ảnh hưởng trong PR, sau đó toàn bộ unit test và integration test chạy trên main. Điều quan trọng là người nhận biết kết quả đại diện cho phạm vi nào.

## 3. Fast feedback: kiểm tra sớm và tập trung

Fast feedback ưu tiên thời gian từ lúc developer gửi thay đổi đến lúc nhận được kết quả có thể hành động.

Một bước nhanh thường có các đặc điểm:

- Phạm vi giới hạn ở code mới, file thay đổi hoặc module bị ảnh hưởng.
- Dùng các công cụ có thời gian khởi động và thực thi thấp.
- Tận dụng dependency/build cache đã được xác minh.
- Chạy song song các task độc lập.
- Ưu tiên lỗi có thể sửa ngay: compile, formatting, lint, test failure và finding mới nghiêm trọng.
- Trả kết quả ngắn gọn, chỉ rõ file, rule, test hoặc điều kiện gate.
- Không chờ các báo cáo không liên quan tới quyết định hiện tại.

Ví dụ, khi PR chỉ thay đổi module order, pipeline có thể compile module đó cùng dependency cần thiết, chạy unit test liên quan và phân tích source mới. Tuy nhiên, nếu order thay đổi public API được module payment sử dụng, pipeline cần kiểm tra thêm payment hoặc contract test tương ứng.

Fast feedback chỉ có ích khi phạm vi chọn lọc vẫn bao phủ rủi ro có thể phát sinh từ thay đổi. Chọn phạm vi quá hẹp sẽ tạo cảm giác nhanh nhưng không đáng tin.

## 4. Deep inspection: kiểm tra rộng và đầy đủ

Deep inspection nhằm phát hiện vấn đề mà bước nhanh có thể không nhìn thấy do phạm vi hoặc ngân sách thời gian.

Một lượt chuyên sâu có thể bao gồm:

- Build toàn bộ repository hoặc toàn bộ release target.
- Unit test và integration/contract test trên nhiều module.
- Static analysis toàn bộ source trong phạm vi dự án.
- Đánh giá coverage, duplication và complexity theo module lẫn toàn project.
- Phân tích dependency, license và vulnerability.
- Kiểm tra cấu hình, generated code và các thành phần ít thay đổi.
- Đánh giá xu hướng so với baseline.
- Kiểm tra kết quả và quality gate ở cấp sản phẩm.

Deep inspection thường chạy khi merge vào main, theo lịch nightly/weekly, trước release hoặc khi có thay đổi lớn về toolchain/profile. Có thể chạy các task song song, nhưng phải tổng hợp đủ kết quả trước khi công bố trạng thái cuối.

Không nên dùng một lượt deep scan cũ để thay thế kiểm tra trên commit release mới. Kết quả cần gắn với đúng commit, dependency resolution và cấu hình của artifact sắp phát hành.

## 5. So sánh fast và deep inspection

| Tiêu chí | Fast feedback | Deep inspection |
|---|---|---|
| Mục tiêu | Sửa lỗi sớm trong vòng review | Đánh giá đầy đủ chất lượng và rủi ro |
| Phạm vi | Changed files, affected modules, new code | Toàn project hoặc release scope |
| Độ sâu | Các kiểm tra nhanh, có tính hành động | Nhiều loại scan/test và phân tích rộng |
| Thời gian | Ngân sách ngắn, ưu tiên vài phút | Có thể kéo dài hơn tùy dự án |
| Tài nguyên | Giới hạn để phục vụ nhiều PR đồng thời | Có thể dùng worker lớn hoặc lịch riêng |
| Thời điểm | Local, commit, PR | Main, scheduled, release |
| Kết quả | Feedback sớm và trạng thái PR | Evidence đầy đủ, trend và release decision |
| Rủi ro chính | Bỏ sót tác động ngoài phạm vi thay đổi | Chi phí cao, feedback đến muộn |
| Cách giảm rủi ro | Affected-module mapping và policy bắt buộc | Gắn đúng commit, đầy đủ report và gate |

Không có một mốc thời gian chung cho mọi tổ chức. Ngân sách phản hồi phải được đo theo thời gian thực tế, quy mô repository, loại test và yêu cầu của team.

## 6. Chọn kiểm tra nào cho từng giai đoạn?

Một cách thiết kế là phân loại kiểm tra theo chi phí và mức độ cần thiết.

| Kiểm tra | Local/commit | PR fast | Main/deep | Release |
|---|---:|---:|---:|---:|
| Format/lint nhanh | Có | Có | Có thể | Có thể |
| Compile/compile affected modules | Có | Có | Có | Có |
| Unit tests chọn lọc | Có thể | Có | Có | Có |
| Unit tests toàn repository | Không nhất thiết | Tùy thời gian | Có | Có |
| Static analysis mã mới | Có thể | Có | Có | Có |
| Static analysis toàn project | Không nhất thiết | Tùy dự án | Có | Có |
| Coverage report | Có thể | Mã mới/affected | Toàn project | Theo policy |
| Integration/contract tests | Chọn lọc | Theo rủi ro | Có | Có |
| Dependency vulnerability scan | Có thể dùng cache | Scan phù hợp policy | Full scan | Fresh scan |
| License/policy review | Không nhất thiết | Khi dependency đổi | Định kỳ | Theo policy |
| Architecture/expensive checks | Không nhất thiết | Chọn lọc nếu cần | Có thể | Theo risk |
| Quality gate | Local advisory | Gate bắt buộc cho PR | Gate main | Release gate |

Bảng này là gợi ý phân bổ, không phải quy tắc cứng. Ví dụ, một dự án xử lý thanh toán có thể yêu cầu một số integration/security checks chạy ngay trên PR vì rủi ro cao. Dự án nhỏ có thể chạy gần như toàn bộ test trong PR mà vẫn đáp ứng ngân sách thời gian.

## 7. Xác định ngân sách thời gian phản hồi

Một pipeline nên có mục tiêu thời gian theo từng loại phản hồi thay vì chỉ đặt một timeout tổng.

Ví dụ ngân sách minh họa:

| Giai đoạn | Mục tiêu nội bộ minh họa | Ý nghĩa |
|---|---:|---|
| Local lint/format | Dưới 30 giây | Phản hồi ngay khi chỉnh sửa |
| PR quick checks | 3–8 phút | Developer có thể xử lý trong vòng review |
| PR full required checks | 10–20 phút | Đủ bằng chứng cho quyết định merge |
| Main deep suite | 20–60 phút | Kiểm tra tích hợp rộng |
| Nightly full inspection | Theo cửa sổ chạy định kỳ | Bao phủ toàn bộ repository |
| Release validation | Theo yêu cầu release | Xác minh artifact cụ thể |

Các con số chỉ là ví dụ để lập mục tiêu. Hãy đo median, p90 và p95 của pipeline thực tế. Một pipeline có median 5 phút nhưng p95 35 phút vẫn khiến nhiều developer phải chờ lâu.

### 7.1. Đo đúng loại thời gian

Nên phân biệt:

- Queue time: thời gian chờ runner hoặc worker.
- Checkout/setup time: thời gian chuẩn bị môi trường.
- Build/test time: thời gian build và test.
- Scanner time: thời gian phân tích phía client.
- Server processing time: thời gian máy chủ xử lý task.
- Gate wait time: thời gian chờ trạng thái cuối.
- Publish time: thời gian cập nhật PR/dashboard.
- End-to-end feedback time: từ lúc trigger đến lúc người dùng nhận kết quả.

Nếu chỉ đo tổng thời gian, nhóm khó biết nên tối ưu runner capacity, build, scanner hay server queue.

## 8. Thiết kế pipeline theo các tầng phản hồi

Một luồng tham khảo:

~~~mermaid
flowchart TD
    A[Developer push commit] --> B[Fast checks]
    B --> C{Fast checks pass?}
    C -->|No| D[Feedback ngay trên PR]
    C -->|Yes| E[Required PR analysis và gate]
    E --> F{PR gate pass?}
    F -->|No| D
    F -->|Yes| G[Merge vào main]
    G --> H[Deep build và full test]
    H --> I[Full static/dependency analysis]
    I --> J[Quality gate và evidence]
    J --> K[Scheduled trend / release validation]
~~~

Một số pipeline có thể gộp fast checks với required PR analysis. Một số khác chạy song song compile, test và scan. Sơ đồ mô tả luồng logic; dependency thực tế cần được xác định theo build tool và CI provider.

Các nguyên tắc:

1. Chạy kiểm tra rẻ và dễ phát hiện lỗi trước.
2. Không chờ deep job để báo lỗi cú pháp hoặc unit test rõ ràng.
3. Chỉ cho phép merge khi các required checks của commit hiện tại hoàn tất.
4. Sau merge, chạy full inspection trên main để phát hiện vấn đề ngoài phạm vi PR.
5. Trước release, kiểm tra lại đúng artifact và dependency state sẽ phát hành.
6. Lưu kết quả từng giai đoạn cùng commit/run identifiers.

## 9. Chọn phạm vi PR bằng changed files và dependency graph

Changed-file analysis có thể giảm thời gian đáng kể, nhưng danh sách file thay đổi không đủ để xác định toàn bộ module cần kiểm tra.

Ví dụ:

- Sửa implementation trong module catalog: chạy catalog tests và các caller bị ảnh hưởng.
- Sửa API trong common: kiểm tra tất cả module phụ thuộc.
- Sửa build convention hoặc plugin version: có thể cần build/test rộng hơn.
- Sửa quality profile hoặc scanner config: cần đánh giá phạm vi project dùng profile đó.
- Sửa shared schema hoặc generated contract: chạy các module tạo và tiêu thụ schema.

Một cơ chế affected-module tốt cần kết hợp:

- Git diff để xác định file thay đổi.
- Build graph để biết dependency giữa module.
- API/contract ownership để xác định caller.
- Loại thay đổi (source, test, build config, dependency, policy).
- Quy tắc rủi ro cho module quan trọng.

Không nên chỉ chạy test trong thư mục có file diff nếu thay đổi có thể ảnh hưởng module khác.

## 10. Changed-code analysis và full analysis

Một số nền tảng hỗ trợ phân tích mã mới hoặc incremental analysis. Cần hiểu chính xác semantics:

- Changed-code analysis có thể tập trung vào file/dòng mới hoặc phạm vi PR.
- Incremental analysis có thể tái sử dụng dữ liệu hoặc chỉ phân tích phần thay đổi theo cơ chế của scanner.
- Full analysis quét toàn bộ source scope đã cấu hình.
- New-code quality gate đánh giá các điều kiện trên phần mã mới theo baseline đã định nghĩa.

Các chế độ này không tương đương. New-code gate không chứng minh toàn bộ codebase không còn issue cũ. Incremental scan cũng không nhất thiết có cùng mục đích với full scan.

Hãy ghi rõ loại analysis trong check name hoặc report metadata. Ví dụ: `PR / New Code`, `Main / Full Analysis`, `Nightly / Dependency Audit`. Người đọc cần biết phạm vi trước khi diễn giải kết quả.

## 11. Giữ quality gate đúng với mục đích từng giai đoạn

Fast và deep inspection có thể có các điều kiện gate khác nhau, nhưng cần có policy rõ.

### 11.1. PR gate

PR gate thường tập trung vào chất lượng thay đổi mới:

- Không thêm blocker/critical issue theo policy.
- Coverage mã mới đạt ngưỡng.
- Không thêm vulnerability nghiêm trọng.
- Không tạo regression vượt ngưỡng duplication hoặc maintainability.
- Các required tests hoàn tất.

Điều kiện thực tế tùy sản phẩm và mức rủi ro. Gate phải gắn với đúng commit SHA và đúng analysis.

### 11.2. Main gate

Main gate có thể kiểm tra full analysis và bảo đảm nhánh tích hợp giữ tiêu chuẩn chung. Nếu phát hiện issue ngoài PR, cần phân loại đó là regression mới, issue lịch sử hay thay đổi do profile/baseline.

### 11.3. Release gate

Release gate xác minh artifact cụ thể có đủ bằng chứng bắt buộc: build, tests, full analysis, dependency/security scan và approvals cần thiết. Không dùng một kết quả PR cũ nếu artifact hoặc dependency resolution đã thay đổi sau đó.

### 11.4. Deep scan không được âm thầm thay thế PR check

Nếu PR gate pass nhưng nightly deep scan phát hiện issue mới, cần có quy trình triage và xác định ảnh hưởng. Nếu issue đó là điều kiện bắt buộc phải chặn merge/release, policy phải nói rõ ở giai đoạn nào nó được đánh giá.

Không nên để người dùng hiểu rằng một check passed đại diện cho toàn bộ loại kiểm tra mà pipeline chưa chạy.

## 12. Parallelism: chạy song song có kiểm soát

Có thể chạy các bước độc lập song song để rút ngắn thời gian:

- Compile các module không phụ thuộc nhau.
- Unit test theo module.
- Static analysis và dependency scan nếu input đã sẵn sàng.
- Tạo report test và coverage theo module.

Tuy nhiên, cần xác định các điểm đồng bộ:

- Aggregate coverage phải đợi mọi report cần thiết.
- Quality gate phải đợi server analysis hoàn tất.
- Release decision phải đợi tất cả required checks.
- Không để nhiều job ghi cùng report path.
- Mỗi job phải có workspace/artifact riêng.

Song song hóa quá mức có thể làm thời gian tăng do tranh chấp CPU, memory, disk I/O hoặc database. Đo thời gian theo job và theo runner trước khi tăng concurrency.

## 13. Cache để giảm thời gian mà không dùng dữ liệu sai

Cache có thể giảm tải dependency download, compile và scanner startup. Nhưng cache key phải phản ánh đầu vào ảnh hưởng tới output.

Ví dụ:

- Dependency cache: theo lockfile, repository và platform.
- Build cache: theo source, compiler, plugin, toolchain và build config.
- Test result cache: theo input/task semantics của build tool.
- Scanner cache: theo cơ chế và version của scanner.

Không tái sử dụng coverage report hoặc analysis output chỉ vì file còn tồn tại. Report cần gắn với commit, test execution và binary tương ứng.

### 13.1. Cache miss không phải lúc nào cũng là lỗi

Cache miss làm pipeline chậm hơn nhưng thường có thể tiếp tục. Cache hit sai có thể làm kết quả không chính xác. Ưu tiên correctness và khả năng tái lập; tối ưu cache sau khi đã xác định input/output rõ ràng.

### 13.2. Đo tỷ lệ cache hit cùng với thời gian

Theo dõi cache hit rate, download time, restore time và task execution time. Nếu cache restore mất lâu hơn build lại, cần điều chỉnh kích thước hoặc phạm vi cache.

## 14. Lập lịch deep inspection

Không phải mọi deep check đều cần chạy sau mỗi commit. Có thể dùng nhiều nhịp:

| Nhịp | Mục tiêu | Ví dụ |
|---|---|---|
| Mỗi PR | Kiểm soát rủi ro của thay đổi | New-code scan, affected tests |
| Mỗi merge vào main | Xác nhận trạng thái tích hợp | Full unit test, full analysis |
| Nightly | Tìm issue trên toàn repository | Full scan, dependency scan, integration suite |
| Weekly | Theo dõi xu hướng và nợ kỹ thuật | Duplication, complexity, stale findings |
| Trước release | Xác minh artifact sẽ phát hành | Release build, full test, fresh security scan |
| Khi thay đổi toolchain/profile | Đánh giá tác động policy | Re-scan project đại diện hoặc toàn bộ theo kế hoạch |

Lịch phải phản ánh rủi ro và tốc độ thay đổi. Với dependency vulnerability, tần suất cần đủ nhanh để phát hiện advisory mới; không nên chỉ dựa vào weekly scan nếu policy yêu cầu phản hồi nhanh hơn.

## 15. Ưu tiên theo rủi ro thay vì chỉ theo thời gian chạy

Fast checks nên ưu tiên các lỗi có xác suất cao và chi phí sửa thấp. Tuy nhiên, kiểm tra bảo mật hoặc an toàn quan trọng có thể cần chạy ngay cả khi tốn thời gian.

Một cách phân loại:

- **Critical, cần phản hồi ngay:** compile failure, unit test failure rõ ràng, secret exposure, vulnerability theo ngưỡng policy.
- **High, thường nên nằm trong PR:** static findings nghiêm trọng trên changed code, contract test liên quan, coverage mã mới.
- **Medium, có thể deep nếu không ảnh hưởng quyết định merge:** full duplication scan, toàn bộ complexity trend, integration suite dài.
- **Long-running governance:** license review, architecture trend, full historical debt analysis.

Đây chỉ là ví dụ. Quyết định đưa kiểm tra nào vào PR cần dựa trên threat model, domain và yêu cầu release.

## 16. Không biến fast lane thành đường bỏ qua kiểm soát

Một pipeline hai tầng dễ bị sử dụng sai nếu fast lane cho phép merge trong khi deep checks bắt buộc chưa chạy.

Cần quy định:

- Check nào là required trước merge.
- Check nào chỉ cung cấp thông tin.
- Deep check nào bắt buộc trước release.
- Điều kiện nào cho phép ngoại lệ và ai phê duyệt.
- Nếu deep scan phát hiện blocker sau merge thì quy trình xử lý ra sao.
- Có cần tạm dừng release hoặc mở incident không.

Nếu deep scan là bắt buộc trước khi phát hành, release gate phải chặn phát hành khi deep scan chưa hoàn tất. Không để trạng thái pending bị hiểu thành pass.

## 17. Tránh trùng lặp công việc giữa các tầng

Fast và deep có thể dùng chung công cụ nhưng không nhất thiết chạy trùng mọi thứ.

Có thể tối ưu bằng:

- Dùng fast lint trên changed files, full lint trên main.
- Dùng test selection theo affected modules trong PR, full suite trên main.
- Dùng new-code analysis trong PR, full project analysis định kỳ.
- Reuse dependency download cache, nhưng resolve dependency theo đúng lockfile.
- Dùng cùng rule/profile version khi so sánh kết quả.
- Lưu report fast và deep theo loại analysis để không ghi đè nhau.

Tuy nhiên, không bỏ full analysis chỉ vì từng file đã được phân tích trong PR. Các module không thay đổi có thể vẫn có issue cần phát hiện do rule mới, dependency advisory mới hoặc cấu hình scanner thay đổi.

## 18. Ví dụ pipeline cho dự án Java nhiều mô-đun

Giả sử repository có common, catalog, order và payment.

Một PR chỉ sửa logic order:

1. Xác định changed files và module order.
2. Tính dependency closure để build common nếu order cần.
3. Chạy compile và unit tests của order cùng các module bị ảnh hưởng.
4. Tạo JUnit XML và coverage report cho các test đã chạy.
5. Phân tích mã mới trong order và kiểm tra gate PR.
6. Cập nhật PR check khi analysis hoàn tất.
7. Sau merge, chạy full reactor build/test trên main.
8. Chạy full analysis cho cả bốn module.
9. Nightly chạy integration suite, dependency scan và trend.
10. Trước release, build artifact release và chạy required release validation.

Nếu PR sửa public API trong common, affected-module logic phải thêm catalog, order và payment nếu chúng phụ thuộc API đó. Chỉ dựa trên thư mục có diff sẽ bỏ sót caller.

## 19. Quản lý trạng thái bất đồng bộ và timeout

Scanner server có thể xử lý analysis bất đồng bộ. Fast lane không nên giữ runner hoạt động chờ vô hạn.

Cần:

- Lưu task ID và commit SHA sau khi submit.
- Dùng polling/backoff hoặc webhook theo khả năng nền tảng.
- Có timeout riêng cho submit, server processing và gate retrieval.
- Phân biệt task pending, failed và gate failed.
- Không submit analysis mới chỉ vì polling timeout.
- Khi hết ngân sách PR, có thể chuyển trạng thái check thành pending/error theo policy và cho phép hệ thống tiếp tục theo dõi task mà không báo pass giả.

Nếu PR check bắt buộc cần gate cuối cùng, pipeline phải chờ hoặc giữ trạng thái pending cho tới khi có kết quả. Không dùng timeout như cách tự động biến kết quả chưa biết thành passed.

## 20. Đo hiệu quả của mô hình hai tầng

Sau khi triển khai, cần đo cả tốc độ lẫn khả năng phát hiện vấn đề.

Các chỉ số gợi ý:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first feedback | Thời gian từ trigger đến phản hồi đầu tiên |
| PR required-check duration | Thời gian hoàn tất các check bắt buộc |
| p50/p90/p95 pipeline duration | Phân phối thời gian thực tế |
| Queue wait | Thời gian chờ runner/worker |
| Fast-lane failure rate | Tỷ lệ fast checks phát hiện lỗi |
| Deep-only finding rate | Tỷ lệ vấn đề chỉ được phát hiện ở deep scan |
| Escaped defect rate | Vấn đề được phát hiện sau merge/release |
| Cache hit rate | Tỷ lệ task lấy được dữ liệu cache hợp lệ |
| Flaky test rate | Tỷ lệ test không ổn định |
| Analysis timeout rate | Tỷ lệ task không hoàn tất trong ngân sách |
| Resource utilization | CPU, memory, disk và worker usage |

Nếu deep-only finding rate cao đối với lỗi đáng lẽ phải phát hiện trước merge, cần xem lại fast scope hoặc rule selection. Nếu fast lane chiếm nhiều thời gian nhưng ít phát hiện lỗi có giá trị, cần tối ưu thứ tự và phạm vi.

## 21. Chẩn đoán pipeline chậm

Khi PR pipeline chậm, phân tích từng giai đoạn:

1. Queue time tăng: thiếu runner, concurrency limit hoặc lịch sử dụng tài nguyên.
2. Checkout/setup chậm: dependency fetch, container pull hoặc workspace provisioning.
3. Compile chậm: build graph, incremental compile, compiler cache.
4. Unit tests chậm: test selection, flaky test, fixture hoặc parallelism.
5. Scanner chậm: scope quá rộng, server queue, rule profile hoặc upload size.
6. Gate wait chậm: server processing hoặc polling interval.
7. Publish chậm: API rate limit hoặc nhiều annotation.

Không tối ưu dựa trên cảm giác. Dùng timing data của từng stage, so sánh p50/p90 và tìm bottleneck có tác động lớn nhất.

### 21.1. Khi deep scan làm quá tải server

Có thể phân tán lịch chạy theo project hoặc nhóm module, giới hạn concurrency và ưu tiên job release/PR theo policy. Tránh cho mọi repository chạy full scan cùng một thời điểm nếu server queue không đủ capacity.

### 21.2. Khi fast lane vẫn chậm

Kiểm tra liệu fast lane có vô tình chạy full tests, full dependency resolution hoặc full scanner scope hay không. Đảm bảo changed-module detection đúng và report aggregation không chờ các task không liên quan.

## 22. Quản lý thay đổi profile, rule và toolchain

Khi nâng scanner version hoặc thay quality profile, kết quả có thể thay đổi ngay cả khi source không đổi. Cần quyết định thay đổi đó được triển khai ở fast lane, deep lane hay cả hai.

Một quy trình an toàn:

- Thử profile/toolchain mới trên project đại diện.
- Chạy deep analysis để đo số finding và thời gian thay đổi.
- Xác định rule nào ảnh hưởng PR gate.
- Thông báo cho team trước khi policy mới có hiệu lực.
- Gắn revision vào analysis metadata.
- Triển khai đồng bộ theo mốc rõ ràng.
- Giữ khả năng rollback khi cần.

Không để PR fast lane và main deep lane dùng hai rule set khác nhau mà không ghi nhận. Nếu cần rollout từng bước, dashboard phải cho biết phiên bản policy đang áp dụng.

## 23. Ví dụ: cân bằng tốc độ và độ sâu trong một tuần

Một nhóm có thể tổ chức nhịp kiểm tra như sau:

| Thời điểm | Kiểm tra | Mục đích |
|---|---|---|
| Mỗi lần lưu/commit local | Format, lint, test rất nhanh | Sửa lỗi ngay tại máy |
| Mỗi PR | Affected tests, new-code scan, PR gate | Quyết định review/merge |
| Mỗi merge vào main | Full build, full unit tests, full analysis | Kiểm tra tích hợp |
| Mỗi đêm | Integration tests, dependency scan, full trend | Phát hiện issue toàn hệ thống |
| Trước release | Release artifact validation, fresh scan, release gate | Quyết định phát hành |

Nếu phát hiện vulnerability nghiêm trọng hoặc lỗi ảnh hưởng nhiều module, nhóm có thể kích hoạt deep scan ngoài lịch. Lịch định kỳ không nên cản trở phản ứng nhanh với rủi ro mới.

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chạy full suite sau mọi thay đổi nhỏ | PR feedback kéo dài, runner quá tải | Dùng affected scope và deep suite theo lịch |
| Chỉ chạy fast checks, không có full scan | Bỏ sót issue ngoài phạm vi PR | Lập lịch full analysis và release validation |
| Chỉ chọn module theo file diff | Bỏ sót module phụ thuộc | Dùng dependency graph và contract impact |
| Gọi incremental scan là full scan | Người xem hiểu sai phạm vi | Ghi rõ analysis mode và scope |
| Cho merge khi deep check bắt buộc còn pending | Quyết định merge thiếu bằng chứng | Required checks và branch protection |
| Dùng deep result cũ cho release mới | Kết quả không thuộc artifact sắp phát hành | Phân tích lại đúng release commit/artifact |
| Cache report không theo commit | Coverage/findings sai snapshot | Gắn report với run, SHA và binary |
| Tăng parallelism không đo tài nguyên | Tranh chấp CPU/memory, thời gian còn tăng | Đo bottleneck và giới hạn worker |
| Để polling timeout thành pass | Gate chưa biết bị coi là đạt | Giữ pending/error theo policy |
| Fast lane quá nhiều kiểm tra không cần thiết | Không đạt mục tiêu feedback sớm | Sắp xếp theo chi phí và giá trị |
| Hai lane dùng policy khác nhau âm thầm | Kết quả khó giải thích | Version hóa profile và gate |
| Chỉ đo thời gian tổng | Không biết bottleneck | Đo từng stage và percentile |

## 25. Checklist thiết kế fast và deep inspection

### Mục đích và phạm vi

- [ ] Mỗi stage có người nhận và câu hỏi phản hồi rõ ràng.
- [ ] Fast scope dựa trên changed files và affected-module graph.
- [ ] Deep scope bao phủ toàn project hoặc release scope cần thiết.
- [ ] New-code analysis và full analysis được phân biệt.
- [ ] Các kiểm tra bắt buộc được gắn với quyết định merge/release.

### Pipeline và policy

- [ ] Có thứ tự fast checks và deep checks hợp lý.
- [ ] Required PR gate gắn với đúng commit SHA.
- [ ] Main/deep gate có phạm vi rõ.
- [ ] Release validation chạy trên artifact đúng.
- [ ] Pending/timeout không bị coi là pass.
- [ ] Ngoại lệ có owner, lý do và thời hạn.

### Hiệu năng và tài nguyên

- [ ] Có ngân sách thời gian theo stage.
- [ ] Theo dõi queue, build, test, scanner, server và publish time.
- [ ] Parallelism không gây ghi đè report.
- [ ] Cache key phản ánh đầu vào cần thiết.
- [ ] Full scans được phân lịch theo capacity.
- [ ] Có theo dõi p50/p90/p95 và flaky rate.

### Độ tin cậy và khả năng truy nguyên

- [ ] Mỗi report gắn với commit, run ID và analysis ID.
- [ ] Profile/rule/gate revision được ghi nhận.
- [ ] Artifact/report không bị tái sử dụng sai commit.
- [ ] Deep-only findings được phân tích để cải thiện fast scope.
- [ ] Có quy trình xử lý issue nghiêm trọng phát hiện sau merge.

## 26. Nguyên tắc vận hành lâu dài

Fast feedback và deep inspection là hai phần của cùng một hệ thống kiểm soát chất lượng. Fast lane giúp developer sửa vấn đề khi thay đổi còn nhỏ; deep lane phát hiện rủi ro rộng hơn và cung cấp bằng chứng cho main branch, xu hướng và release.

Hãy định kỳ so sánh các finding được phát hiện ở PR với finding chỉ xuất hiện trong deep scan. Dùng dữ liệu này để điều chỉnh affected-module logic, test selection và thứ tự kiểm tra. Theo dõi thời gian phản hồi, tỷ lệ timeout, flaky tests và tài nguyên để tránh tối ưu một stage nhưng làm chậm toàn pipeline.

Khi thêm module hoặc loại kiểm tra mới, xác định stage phù hợp, thời điểm bắt buộc và người chịu trách nhiệm xử lý kết quả. Ghi rõ phạm vi analysis để người đọc không hiểu một fast check là bằng chứng của full inspection.

## 27. Kết luận

Tách bước nhanh và bước chuyên sâu giúp continuous inspection trả phản hồi kịp thời mà vẫn giữ độ bao phủ cần thiết. Fast feedback tập trung vào thay đổi và rủi ro cần xử lý ngay; deep inspection kiểm tra rộng hơn trên main, theo lịch hoặc trước release. Mỗi bước cần có scope, ngân sách thời gian, required conditions và metadata riêng.

Một thiết kế đáng tin cậy kết hợp affected-module analysis, new-code gate, full scan, test selection, cache có kiểm soát, parallelism phù hợp và release validation. Đo thời gian theo từng giai đoạn, theo dõi những vấn đề chỉ deep scan phát hiện và điều chỉnh fast scope dựa trên bằng chứng. Nhờ đó, developer nhận phản hồi sớm trong khi tổ chức vẫn duy trì được kiểm tra chất lượng sâu và có thể truy nguyên.
