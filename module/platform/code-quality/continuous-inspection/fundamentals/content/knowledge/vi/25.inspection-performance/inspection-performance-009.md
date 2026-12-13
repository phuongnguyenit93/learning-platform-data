# Cân bằng tốc độ phản hồi với mức bảo đảm chất lượng

Continuous inspection cần phản hồi đủ nhanh để developer sửa vấn đề khi còn nhớ ngữ cảnh, đồng thời phải kiểm tra đủ sâu để bảo vệ chất lượng trước khi merge và release. Nếu mọi rule, test và phân tích toàn repository đều chạy sau mỗi lần lưu file, IDE và CI sẽ chậm, chi phí runner tăng và developer có thể tìm cách bỏ qua kiểm tra. Ngược lại, nếu chỉ chạy lint nhanh hoặc chỉ phân tích phần diff mà bỏ qua dependency, integration và nợ cũ, pipeline có thể xanh nhưng vẫn để lọt rủi ro quan trọng.

Giải pháp là thiết kế nhiều tầng kiểm tra với mục tiêu, phạm vi, thời gian phản hồi và mức bảo đảm riêng. Kiểm tra nhẹ chạy sớm; PR chạy các điều kiện bắt buộc trên thay đổi và dependency liên quan; full scan, integration test và kiểm tra sâu chạy theo lịch hoặc trước release. Các tầng phải chia sẻ policy và bằng chứng, đồng thời phân biệt rõ pass, fail, error, skipped và unknown. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cân bằng tốc độ phản hồi với mức bảo đảm chất lượng bằng phân tầng kiểm tra, tối ưu pipeline và đo hiệu quả thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích trade-off giữa feedback latency, phạm vi kiểm tra, độ sâu phân tích và chi phí.
- Thiết kế các tầng kiểm tra cho IDE, pre-commit, PR, nhánh chính, lịch định kỳ và release.
- Phân loại kiểm tra theo tốc độ, mức rủi ro và dữ liệu đầu vào cần thiết.
- Chọn scope incremental/analyze changed code mà vẫn bảo đảm dependency và baseline.
- Tối ưu thứ tự bước, chạy song song, cache và test selection có kiểm soát.
- Giữ quality gate bắt buộc đáng tin cậy khi tối ưu pipeline.
- Xử lý flaky tests, timeout, retry, report thiếu và dịch vụ phân tích không sẵn sàng.
- Đặt SLO cho thời gian phản hồi và theo dõi p50/p95, queue time, failure rate cùng chi phí.
- Đánh giá việc tối ưu bằng cả tốc độ lẫn khả năng phát hiện vấn đề.

## 2. Bốn yếu tố cần cân bằng

Tốc độ pipeline không phải mục tiêu duy nhất. Một thiết kế tốt cần cân bằng ít nhất bốn yếu tố:

| Yếu tố | Câu hỏi | Nếu tối ưu quá mức theo một chiều |
|---|---|---|
| **Feedback latency** | Developer nhận được kết quả nhanh đến đâu? | Kiểm tra quá nông hoặc quá ít có thể bỏ sót rủi ro. |
| **Assurance/coverage** | Các loại lỗi và phạm vi nào được kiểm tra? | Chạy mọi thứ ở mọi lần thay đổi làm pipeline quá chậm. |
| **Reliability** | Kết quả có ổn định, đầy đủ và gắn đúng commit không? | Retry/skip không kiểm soát có thể tạo kết quả xanh giả. |
| **Cost/capacity** | Cần bao nhiêu runner, CPU, memory và thời gian vận hành? | Giảm tài nguyên quá mức có thể gây queue dài hoặc timeout. |

Một pipeline nhanh nhưng không kiểm tra đủ không tạo ra bảo đảm chất lượng. Một pipeline kiểm tra rất sâu nhưng developer phải chờ quá lâu mới nhận được lỗi đơn giản cũng làm giảm hiệu quả phát triển. Cần phân phối kiểm tra đúng thời điểm và đúng mức rủi ro.

### Phân biệt queue time và execution time

Thời gian chờ runner (queue time) và thời gian thực thi (execution time) có nguyên nhân khác nhau. Tăng số runner có thể giảm queue time nhưng không làm scanner chạy nhanh hơn. Tối ưu analyzer có thể giảm execution time nhưng không giải quyết tình trạng runner pool quá tải. Báo cáo cần đo riêng hai thành phần.

## 3. Thiết kế các tầng kiểm tra

Một mô hình tham chiếu có sáu tầng:

| Tầng | Thời điểm | Mục tiêu | Loại kiểm tra phù hợp |
|---|---|---|---|
| **IDE/on-save** | Khi viết hoặc lưu file. | Phát hiện lỗi đơn giản ngay trong ngữ cảnh. | Syntax, formatter, lint nhẹ, một số local inspections. |
| **Pre-commit** | Trước khi tạo commit. | Ngăn lỗi rẻ và dễ sửa đi vào lịch sử. | Format check, lint nhanh, unit tests chọn lọc, secret scan cục bộ nếu phù hợp. |
| **PR fast checks** | Ngay sau khi mở/cập nhật PR. | Trả kết quả sớm cho reviewer và tác giả. | Build/compile, unit tests, source analysis, kiểm tra mã mới và policy bắt buộc. |
| **PR deep checks** | Sau các bước nhanh hoặc chạy song song khi đủ input. | Kiểm tra rủi ro cần nhiều dữ liệu hơn. | Bytecode analysis, integration tests, architecture tests, coverage và security analysis sâu. |
| **Scheduled/full scan** | Hằng ngày/tuần hoặc theo lịch phù hợp. | Theo dõi toàn codebase và nợ cũ. | Full static analysis, dependency scan, hotspot, duplication và xu hướng. |
| **Release validation** | Trước phát hành. | Xác nhận artifact và điều kiện release. | Full required suite, integration/e2e, security, artifact integrity và release gate. |

Không phải dự án nào cũng cần sáu workflow riêng. Có thể dùng một pipeline với stage và điều kiện khác nhau. Quan trọng là từng tầng có contract, owner, input, output và success criteria rõ ràng.

### Tầng nhanh không thay thế tầng sâu

IDE và pre-commit cung cấp phản hồi tiện lợi nhưng có thể bị bỏ qua, chạy với môi trường khác hoặc chỉ phân tích một phần. PR CI và release validation là các điểm kiểm soát có thẩm quyền. Scheduled scan giúp tìm nợ cũ hoặc vấn đề không nằm trong diff hiện tại.

## 4. Phân loại kiểm tra theo chi phí và rủi ro

Để quyết định kiểm tra chạy ở tầng nào, hãy xem thời gian, tài nguyên, phạm vi và hậu quả nếu bỏ sót.

| Nhóm kiểm tra | Chi phí tương đối | Phạm vi thường gặp | Vị trí phù hợp |
|---|---|---|---|
| Format/naming/simple lint | Thấp | File thay đổi | IDE, pre-commit, PR. |
| Compile/type checks | Thấp đến trung bình | Module và dependency compile | Local build, PR. |
| Unit tests | Thấp đến trung bình, tùy suite | Component/function | PR fast checks; full suite ở tầng sâu. |
| Source static analysis | Trung bình | File/module/project | IDE subset, PR changed code, full scan theo lịch. |
| Bytecode analysis | Trung bình | Compiled modules | Sau compile trong PR hoặc full scan. |
| Architecture tests | Trung bình | Package/module dependency graph | PR khi liên quan; full suite ở CI. |
| Integration/e2e tests | Cao | Nhiều service và môi trường | PR deep, nightly hoặc release tùy rủi ro. |
| Full repository/security scan | Trung bình đến cao | Toàn repository/dependency graph | PR theo policy và scheduled/release scan. |
| Coverage aggregation/duplication/hotspot | Trung bình đến cao | Nhiều module hoặc toàn codebase | PR metric mã mới và full scan định kỳ. |

Chi phí thực tế phụ thuộc kích thước repository, cache, runner, tool và độ song song. Hãy đo trên hệ thống của mình thay vì dựa vào bảng như một cam kết thời gian.

## 5. Đưa kiểm tra quan trọng nhất lên trước

Thứ tự bước ảnh hưởng thời gian developer biết có vấn đề. Những kiểm tra nhanh, thường thất bại sớm và có thể chạy độc lập nên được ưu tiên.

Một thứ tự tham khảo:

1. Validate workflow/configuration và checkout đúng commit.
2. Kiểm tra format, lint và secret patterns có thể chạy nhanh.
3. Resolve dependencies và compile.
4. Chạy unit tests quan trọng và static checks không cần chờ toàn bộ suite.
5. Chạy các analyzer cần class files, coverage aggregation và architecture tests.
6. Chạy integration/e2e hoặc full scans theo dependency và policy.
7. Tổng hợp report, xác minh metadata và đánh giá quality gate.

Thứ tự cụ thể phụ thuộc dependency graph. Ví dụ, Error Prone chạy trong compile; SpotBugs cần bytecode sau compile; coverage cần test execution data. Không thể đưa một bước lên trước khi input của nó sẵn sàng chỉ để rút ngắn thời gian.

### Fail fast có chọn lọc

Fail fast nghĩa là phát hiện điều kiện không đạt sớm để tránh lãng phí tài nguyên ở bước sau. Có thể dừng các bước phụ thuộc khi compile thất bại. Nhưng nếu một job độc lập vẫn cung cấp thông tin hữu ích, có thể tiếp tục chạy để gom kết quả trong một lần CI, tùy chi phí và chính sách.

Không nên dừng toàn bộ pipeline sau một lỗi lint nhỏ nếu việc chạy các kiểm tra bảo mật độc lập vẫn cần thiết cho mục đích triage. Ngược lại, không nên tiếp tục các bước tốn kém khi input bắt buộc đã sai hoặc không tồn tại.

## 6. Incremental analysis và phạm vi mã thay đổi

Incremental analysis chỉ phân tích phần thay đổi hoặc phần bị ảnh hưởng để giảm thời gian. Cách này hữu ích cho PR lớn và repository nhiều module, nhưng cần bảo đảm analyzer vẫn có đủ context.

### Các cách xác định scope

- File thay đổi trong diff.
- Module chứa file thay đổi.
- Các module phụ thuộc trực tiếp hoặc gián tiếp.
- Package hoặc service bị ảnh hưởng theo dependency graph.
- New code theo merge base/baseline của PR.
- Toàn repository khi cần full scan.

### Rủi ro của changed-files-only

Một thay đổi trong public API có thể ảnh hưởng consumer ở module khác. Một thay đổi build configuration có thể ảnh hưởng toàn bộ project. Một thay đổi rule/profile có thể làm kết quả của mọi module thay đổi. Nếu chỉ chạy analyzer trên file diff, có thể bỏ qua lỗi ở caller, dependency hoặc generated code.

Hãy dùng dependency graph, build system và khả năng incremental của analyzer để mở rộng scope đúng mức. Nếu không thể xác định impact chính xác, chạy module suite hoặc full scan thay vì giả định file diff là đủ.

### Khi nào cần full scan?

- Thay đổi analyzer, rule profile, exclusion hoặc build configuration.
- Thay đổi shared library, public API hoặc module được nhiều consumer sử dụng.
- Thay đổi dependency graph, compiler/JDK hoặc generated code strategy.
- Có finding bảo mật nghiêm trọng hoặc incident cần đánh giá diện rộng.
- Theo lịch để phát hiện nợ cũ không nằm trong diff.
- Trước release hoặc khi policy yêu cầu.

## 7. Quality gate theo mã mới và nợ cũ

Để giữ PR feedback nhanh và công bằng, có thể tập trung quality gate vào mã mới theo baseline đã xác định. Các vấn đề legacy được theo dõi trong full scan và backlog.

Một PR gate có thể yêu cầu:

- Build và test bắt buộc pass.
- Không có finding mới thuộc nhóm blocking đã xác minh.
- Coverage mã mới đạt ngưỡng đã thống nhất.
- Duplication mới không vượt ngưỡng policy nếu metric phù hợp.
- Architecture rules liên quan không bị vi phạm.
- Scanner report đầy đủ và gắn với đúng commit SHA.

### Không hạ bảo đảm vì muốn pipeline nhanh

Rủi ro bắt buộc như vulnerability nghiêm trọng, secret leak, lỗi authorization hoặc nguy cơ mất dữ liệu không nên bị bỏ qua chỉ vì bước kiểm tra tốn thời gian. Có thể tối ưu cách chạy, chạy song song hoặc phân tầng scan, nhưng phải giữ điều kiện phát hành theo policy.

### Xử lý report thiếu

Nếu scanner timeout, coverage report không có hoặc analyzer bỏ qua module bắt buộc, gate cần trả error/unknown hoặc trạng thái chờ theo policy. Không được mặc định report thiếu là zero findings hay pass.

## 8. Chạy song song an toàn

Parallelism giảm tổng thời gian nếu các bước độc lập và runner có đủ tài nguyên.

Có thể chạy song song khi:

- Các bước dùng cùng revision và input snapshot.
- Không ghi đè artifact hoặc cache của nhau.
- Không phụ thuộc output chưa được tạo.
- Runner có đủ CPU, memory và I/O.
- Dịch vụ test/database không bị quá tải bởi số job đồng thời.

Ví dụ:

- Checkstyle và một phần PMD có thể chạy song song sau checkout nếu không cần compile output.
- Unit tests và source analysis có thể chạy song song nếu build model và resource không xung đột.
- SpotBugs và ArchUnit có thể chạy sau compile trên class files đã tạo.
- Quality gate phải chờ mọi report bắt buộc và bước xác minh metadata.

### Parallelism không phải lúc nào cũng nhanh hơn

Chạy quá nhiều job cùng lúc có thể gây CPU contention, memory pressure, disk I/O bottleneck, dependency registry throttling hoặc test database quá tải. Tổng execution time có thể giảm nhưng queue time và failure rate lại tăng.

Hãy giới hạn concurrency theo runner capacity và đo p95 duration. Với test cần tài nguyên dùng chung, dùng worker pool hoặc phân vùng dữ liệu để tránh test can thiệp lẫn nhau.

## 9. Cache đúng cách

Cache dependency và build outputs có thể giảm thời gian resolve/download/compile. Tuy nhiên, cache sai có thể tạo kết quả không tái lập hoặc dùng artifact cũ.

### Cache phù hợp

- Dependency artifacts theo lockfile và repository identity.
- Build cache theo compiler, build tool, platform và input liên quan.
- Analyzer cache theo version, profile, source revision và cấu hình hỗ trợ.
- Generated outputs chỉ khi build system xác định được input/output và tính hợp lệ.

### Cache key cần bao gồm yếu tố ảnh hưởng

Ví dụ key có thể dựa trên:

- OS/architecture và runner image.
- JDK/compiler version.
- Maven/Gradle wrapper và plugin version.
- Dependency lockfile hash.
- Analyzer/scanner version và quality profile revision.
- Build configuration và source set liên quan.

Không dùng một cache key quá rộng cho nhiều trust level hoặc nhiều branch nếu nội dung có thể bị đầu độc. Không cache secret hoặc file credential.

### Khi cache gây nghi ngờ

Chạy một lần với cache mới hoặc clean build để so sánh. Nếu kết quả khác, kiểm tra cache key, stale class files và dependency resolution. Không nên xóa toàn bộ cache thường xuyên nếu chưa xác định nguyên nhân vì điều đó làm pipeline chậm mà không xử lý gốc vấn đề.

## 10. Tối ưu test selection mà vẫn giữ bảo đảm

Test selection chỉ chạy các test có liên quan đến thay đổi. Nó có thể giảm thời gian đáng kể ở repository lớn nhưng có nguy cơ bỏ sót test phụ thuộc gián tiếp hoặc test dùng reflection/dynamic loading.

Biện pháp:

- Dựa trên dependency graph hoặc test impact analysis có độ tin cậy.
- Chạy đầy đủ test của module bị ảnh hưởng và consumer liên quan.
- Có full suite theo lịch và trước release.
- Khi không xác định được impact hoặc metadata thiếu, fallback sang phạm vi rộng hơn.
- Theo dõi tỷ lệ bug/incident được phát hiện muộn để đánh giá chất lượng selection.
- Không cho phép PR tự khai báo rằng test không liên quan nếu policy cần xác minh độc lập.

### Ví dụ

Thay đổi một helper dùng chung cho module `pricing`, `orders` và `refunds` cần chạy test của cả ba module hoặc toàn bộ consumer graph, không chỉ test trong thư mục helper. Nếu thay đổi ở tài liệu không ảnh hưởng code, có thể bỏ qua compile/test ứng dụng theo path filter đã kiểm chứng, nhưng vẫn chạy các kiểm tra tài liệu cần thiết.

## 11. Giảm thời gian phân tích static analysis

Static analysis có thể chậm vì parser, semantic resolution, data-flow, số lượng file, dependency graph hoặc upload report.

Các cách tối ưu:

- Chỉ phân tích source scope cần thiết ở PR nhưng giữ full scan định kỳ.
- Dùng analyzer cache khi cache key và invalidation đáng tin cậy.
- Chạy rule nhẹ trước, rule sâu sau khi có build outputs.
- Chia module và phân tích song song nếu tool hỗ trợ.
- Tránh phân tích lặp generated/vendor code không thuộc scope.
- Tối ưu classpath để tránh resolve dependency thừa.
- Pin analyzer version để tránh tải tool mới không kiểm soát.
- Đo thời gian parse, semantic analysis, rule execution và report upload riêng nếu tool cung cấp.
- Tăng heap hoặc runner size chỉ sau khi xác định memory pressure là bottleneck.

Không nên loại bỏ rule quan trọng chỉ vì nó chậm. Hãy đánh giá rủi ro phát hiện, tần suất chạy và vị trí phù hợp. Một rule nặng có thể chạy trong PR deep checks hoặc full scan, trong khi các rule có thể phát hiện sớm vẫn chạy nhanh.

## 12. Flaky tests, retry và độ tin cậy của feedback

Pipeline nhanh nhưng không ổn định làm developer phải rerun nhiều lần. Flaky test có thể pass/fail không nhất quán dù source không đổi.

### Phân biệt các trạng thái

- **Fail:** test đã chạy và phát hiện hành vi không đạt.
- **Error:** runner, environment hoặc dịch vụ không thể hoàn tất test.
- **Flaky:** cùng input có kết quả không ổn định qua nhiều lần chạy.
- **Skipped:** test không chạy theo điều kiện được khai báo.
- **Unknown/incomplete:** thiếu report hoặc không đủ dữ liệu kết luận.

### Retry có kiểm soát

- Retry lỗi hạ tầng tạm thời với giới hạn và backoff.
- Không tự động retry assertion failure để biến đỏ thành xanh.
- Nếu có retry flaky test, lưu kết quả lần đầu và lần retry, gắn nhãn flaky.
- Theo dõi test flaky và giao owner khắc phục.
- Không để retry vô hạn kéo dài feedback hoặc che dấu regression.

Một required check chỉ nên pass theo policy đã định nghĩa. Ví dụ, nếu lần chạy đầu fail và lần retry pass, policy cần nói rõ kết quả cuối được xem là flaky/unstable hay pass sau retry; không nên âm thầm xóa lịch sử fail.

## 13. Đặt SLO cho thời gian phản hồi

SLO giúp nhóm định lượng mục tiêu feedback. Mỗi tầng có thể có mục tiêu khác nhau.

Ví dụ mục tiêu minh họa:

| Tầng | SLO minh họa | Ý nghĩa |
|---|---|---|
| IDE feedback | p95 dưới vài giây cho rule nhẹ | Không làm gián đoạn thao tác viết code. |
| Pre-commit | p95 trong khoảng một phút | Developer nhận lỗi nhanh trước khi commit. |
| PR fast checks | p90 trong vài phút | Có kết quả sớm để bắt đầu review. |
| PR required suite | p95 trong một khoảng thời gian đã thống nhất theo dự án | Đủ kiểm tra bắt buộc trước merge. |
| Scheduled full scan | Hoàn tất trong cửa sổ vận hành được cấp | Theo dõi toàn codebase mà không chặn từng lần push. |

Các mốc thời gian chỉ là ví dụ, không phải chuẩn áp dụng cho mọi repository. Hãy đo baseline, trao đổi với developer/reviewer và đặt SLO theo quy mô, rủi ro và năng lực runner.

### Đo p50, p90 và p95

Average có thể che các lần chạy rất chậm. p50 mô tả trải nghiệm điển hình; p90/p95 cho thấy nhóm PR thường xuyên bị chậm ở đuôi phân phối. Theo dõi thêm queue time, execution time và thời gian từ push đến kết quả đầu tiên.

## 14. Các chỉ số theo dõi hiệu năng pipeline

| Metric | Cách hiểu | Dùng để phát hiện |
|---|---|---|
| **Queue time** | Thời gian từ lúc job được tạo đến khi runner bắt đầu. | Thiếu runner, concurrency limit hoặc lịch tải cao. |
| **Execution time** | Thời gian job thực thi. | Analyzer/test/build chậm hoặc bottleneck tài nguyên. |
| **Time to first feedback** | Thời gian từ push đến kết quả đầu tiên có ích. | Bước nhanh đang đặt quá muộn hoặc dependency không hợp lý. |
| **Total PR validation time** | Thời gian đến khi toàn bộ required checks hoàn tất. | Pipeline tổng thể chậm và ảnh hưởng merge lead time. |
| **p50/p90/p95 duration** | Phân vị thời gian chạy. | Độ ổn định và trải nghiệm của phần lớn PR. |
| **Failure/error rate** | Tỷ lệ job fail hoặc error. | Chất lượng code, môi trường hoặc công cụ không ổn định. |
| **Retry/flaky rate** | Tỷ lệ job/test cần retry hoặc có kết quả không ổn định. | Test reliability và chi phí rerun. |
| **Cache hit rate** | Tỷ lệ cache được sử dụng thành công. | Hiệu quả cache và cache key không phù hợp. |
| **Runner utilization** | CPU, memory, disk/network và concurrency. | Tài nguyên thiếu hoặc phân bổ không hợp lý. |
| **Cost per PR/build** | Chi phí runner/storage/service theo lần chạy. | Hiệu quả chi phí và cơ hội tối ưu. |

Đừng chỉ tối ưu tổng pipeline duration. Time to first feedback có thể quan trọng hơn với developer, trong khi release validation vẫn cần đủ kiểm tra sâu.

## 15. Thiết kế pipeline tham chiếu

Một PR pipeline có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Push / PR event] --> B[Checkout and validate revision]
    B --> C[Fast checks: format, lint, config]
    B --> D[Resolve dependencies]
    D --> E[Compile]
    E --> F[Unit tests]
    E --> G[Static analysis requiring build model]
    F --> H[Coverage aggregation]
    E --> I[Bytecode and architecture checks]
    C --> J[Collect fast results]
    G --> K[Validate all required reports]
    H --> K
    I --> K
    F --> K
    J --> L[Early PR feedback]
    K --> M[Quality gate]
    M --> N[Required check result]
```

Trong thiết kế này:

- Fast checks có thể trả kết quả sớm trong khi compile/test đang chạy.
- Compile là dependency của bytecode analysis và một số architecture tests.
- Unit tests tạo execution data cho coverage.
- Quality gate chỉ chạy khi đủ report bắt buộc và metadata khớp commit.
- Một fast check fail có thể hiển thị sớm; pipeline vẫn có thể thu thập các kết quả độc lập cần thiết theo policy.

Full scan toàn repository, dependency inventory và hotspot trend có thể chạy theo lịch. Release workflow cần xác minh artifact đã được kiểm tra, không chỉ dựa trên kết quả PR cũ.

## 16. Ví dụ cấu hình pipeline nhiều tầng

YAML dưới đây minh họa cấu trúc khái niệm, không phải schema của một CI provider cụ thể:

```yaml
stages:
  - name: fast-feedback
    trigger: pull_request
    checks:
      - format
      - lint
      - workflow-validation
    output: early-feedback

  - name: required-pr
    trigger: pull_request
    depends_on:
      - fast-feedback
    checks:
      - compile
      - unit-tests
      - static-analysis-new-code
      - coverage-new-code
      - architecture-tests
    success_criteria:
      reports_complete: true
      revision_matches: true
      blocking_conditions_pass: true

  - name: scheduled-full-scan
    trigger: scheduled
    checks:
      - full-static-analysis
      - dependency-analysis
      - duplication-and-hotspots
      - technical-debt-trend

  - name: release-validation
    trigger: release_candidate
    checks:
      - full-tests
      - security-analysis
      - artifact-integrity
      - release-quality-gate
```

Các tên stage và trường trong ví dụ được dùng để giải thích ý tưởng. Khi triển khai, cần chuyển thành cú pháp provider cụ thể, khai báo đúng dependency, permission, timeout và artifact identity.

## 17. Xử lý thay đổi có rủi ro cao

Không phải mọi PR đều nên dùng cùng một mức kiểm tra. Có thể tăng scope dựa trên loại thay đổi:

- Thay đổi authentication/authorization: chạy security rules, access-control tests và các consumer tests liên quan.
- Thay đổi payment/pricing: chạy test ngưỡng, rounding, transaction và regression tests chuyên biệt.
- Thay đổi shared library/public API: chạy consumer suite rộng hơn hoặc full compatibility tests.
- Thay đổi build/CI/profile: chạy validation pipeline và full analysis phù hợp.
- Thay đổi dependency hoặc JDK: chạy compatibility, dependency/security scan và test matrix.
- Thay đổi migration/schema: chạy integration tests và kiểm tra tương thích dữ liệu.

Risk-based pipeline có thể tiết kiệm thời gian cho thay đổi đơn giản nhưng tăng bảo đảm khi thay đổi ảnh hưởng vùng trọng yếu. Quy tắc phân loại cần được quản lý tập trung và không chỉ dựa vào label do tác giả PR tự chọn.

## 18. Scheduled scan không được trở thành nơi giấu lỗi PR

Scheduled full scan rất hữu ích cho legacy debt, nhưng không nên chuyển các điều kiện bắt buộc của mã mới sang lịch đêm chỉ để PR nhanh hơn.

Phân chia hợp lý:

- PR gate: kiểm tra blocking conditions mới, test liên quan và report đầy đủ.
- Scheduled scan: phát hiện issue cũ, hotspot toàn codebase, dependency drift và xu hướng.
- Release gate: xác nhận trạng thái đầy đủ của artifact và rủi ro release.

Nếu một kiểm tra bảo mật hoặc compatibility là bắt buộc trước merge, phải giữ nó trong required PR checks hoặc có cơ chế đồng bộ đáng tin cậy chứng minh kết quả tương ứng revision. Không được coi lần scan đêm của commit cũ là bằng chứng cho commit mới.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chạy mọi kiểm tra ở mọi lần push. | Feedback chậm, runner tốn kém và developer mất kiên nhẫn. | Phân tầng theo thời điểm, chi phí và rủi ro. |
| Chỉ chạy lint nhanh trong PR. | Bỏ sót compile, bytecode, integration và security issues. | Giữ required PR suite phù hợp với rủi ro. |
| Chỉ phân tích file diff. | Bỏ qua consumer, dependency hoặc module bị ảnh hưởng. | Dùng dependency graph và mở rộng scope khi cần. |
| Chạy song song không kiểm soát. | Resource contention, flaky tests và tổng thời gian tăng. | Đo tài nguyên, giới hạn concurrency và xác định dependency. |
| Cache không có key theo toolchain/profile. | Dùng output cũ và kết quả không tái lập. | Key cache theo input ảnh hưởng và xác minh artifact. |
| Retry mọi failure. | Che assertion failure và tạo kết quả xanh giả. | Retry lỗi tạm thời, giữ lịch sử attempt và gắn nhãn flaky. |
| Dùng scheduled scan thay required PR check. | Commit mới có thể merge trước khi kiểm tra bắt buộc hoàn tất. | Giữ điều kiện blocking ở PR/release theo policy. |
| Coi report thiếu là pass. | Gate không có bằng chứng nhưng vẫn cho merge. | Dùng error/unknown và không pass khi thiếu input bắt buộc. |
| Chỉ đo average duration. | Các PR rất chậm bị che khuất. | Theo dõi p50/p90/p95, queue và execution riêng. |
| Tối ưu thời gian mà không đo detection quality. | Có thể giảm thời gian bằng cách bỏ sót vấn đề. | Theo dõi escape defects, regression và coverage của checks. |

## 20. Checklist cân bằng tốc độ và bảo đảm chất lượng

### Phân tầng và phạm vi

- [ ] IDE/pre-commit chỉ chạy các kiểm tra phù hợp với phản hồi nhanh.
- [ ] PR có tập required checks theo rủi ro và policy.
- [ ] Full scan và legacy debt được theo dõi theo lịch.
- [ ] Release validation kiểm tra đúng artifact và revision.
- [ ] Incremental analysis tính đến dependency và consumer liên quan.
- [ ] Có fallback sang phạm vi rộng khi impact analysis không chắc chắn.

### Tối ưu thực thi

- [ ] Các bước có dependency rõ và chỉ chạy song song khi an toàn.
- [ ] Fail fast được dùng có chọn lọc.
- [ ] Cache key bao gồm toolchain, dependency, analyzer và profile liên quan.
- [ ] Test selection có full-suite fallback và lịch chạy đầy đủ.
- [ ] Retry có giới hạn; flaky tests được ghi nhận riêng.
- [ ] Timeout và concurrency phù hợp với năng lực runner.

### Bảo đảm và đo lường

- [ ] Quality gate không pass khi report bắt buộc thiếu hoặc stale.
- [ ] Rủi ro bắt buộc không bị loại bỏ chỉ để rút ngắn pipeline.
- [ ] Mỗi kết quả gắn với đúng commit SHA, run ID và tool/profile version.
- [ ] Đo queue time, execution time, time-to-first-feedback và total PR time.
- [ ] Theo dõi p50/p90/p95, retry rate, flaky rate và cost.
- [ ] Đánh giá cả defect escape, regression và hiệu quả phát hiện sau tối ưu.

Cân bằng tốc độ phản hồi với mức bảo đảm chất lượng bằng cách đưa kiểm tra nhẹ đến sớm, giữ các điều kiện bắt buộc ở PR/release và dùng full scan để quản lý rủi ro tích lũy. Incremental analysis, parallelism, cache và test selection chỉ có giá trị khi input, dependency và fallback được kiểm soát. Khi đo cả latency, độ ổn định, chi phí và khả năng phát hiện vấn đề, nhóm có thể làm pipeline nhanh hơn mà vẫn giữ được bằng chứng cần thiết để quyết định merge và release.
