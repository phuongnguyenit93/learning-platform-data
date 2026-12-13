# Vai trò của nền tảng như SonarQube trong tổng hợp và cổng chất lượng

Trong quy trình đánh giá chất lượng mã liên tục, nhiều công cụ cùng tạo ra dữ liệu: build tool biên dịch mã, test runner chạy kiểm thử, công cụ coverage đo phần mã được thực thi, analyzer tìm bug hoặc code smell, scanner kiểm tra dependency và CI điều phối các bước. Nếu mỗi công cụ chỉ giữ kết quả riêng, nhóm khó có một cái nhìn thống nhất về chất lượng của một commit hoặc pull request (PR).

Một nền tảng chất lượng mã như **SonarQube** đóng vai trò tập trung kết quả phân tích, quản lý quy tắc và chỉ số, theo dõi lịch sử theo project/branch/PR, đồng thời đánh giá **Quality Gate** để hỗ trợ quyết định có nên tiếp tục quy trình phát triển hay không. Nền tảng giúp biến nhiều kết quả kỹ thuật thành một bức tranh có thể theo dõi và một quyết định theo chính sách. CI vẫn chịu trách nhiệm chạy pipeline và phản hồi trạng thái; các công cụ chuyên biệt vẫn tạo ra test, coverage và những loại bằng chứng riêng.

## 1. Nền tảng chất lượng giải quyết vấn đề gì?

Khi dự án chỉ dùng các công cụ rời rạc, kết quả có thể nằm ở nhiều nơi:

- Lỗi biên dịch xuất hiện trong log của build tool.
- Test failure nằm trong báo cáo JUnit hoặc test runner.
- Coverage nằm trong báo cáo JaCoCo hoặc công cụ tương đương.
- Finding từ phân tích tĩnh nằm trong output của analyzer.
- Trạng thái kiểm tra và lịch sử commit nằm trong hệ thống CI/SCM.
- Tiêu chuẩn chấp nhận mã được ghi trong tài liệu hoặc quy tắc review.

Nền tảng như SonarQube cung cấp một điểm tập trung để:

1. Nhận báo cáo phân tích từ scanner và các báo cáo ngoài được cấu hình import.
2. Liên kết kết quả với project, branch, PR và revision.
3. Quản lý rule theo ngôn ngữ và Quality Profile.
4. Lưu findings, measures và lịch sử chất lượng.
5. Xác định mã mới (New Code) để đánh giá phần thay đổi hiện tại.
6. Đánh giá Quality Gate theo các điều kiện đã cấu hình.
7. Hiển thị kết quả trên dashboard và, khi tích hợp phù hợp, trên PR/check của hệ thống quản lý mã nguồn.

Giá trị chính là tính nhất quán và khả năng truy vết. Người phát triển có thể xem finding ở một nơi, reviewer có thể xem trạng thái gate của PR, còn nhóm kỹ thuật có thể theo dõi xu hướng chất lượng qua các phiên bản.

## 2. Phân biệt vai trò của CI, scanner và nền tảng

Ba thành phần thường phối hợp với nhau nhưng có trách nhiệm khác nhau.

| Thành phần | Trách nhiệm chính | Ví dụ đầu ra |
|---|---|---|
| CI pipeline | Checkout mã, chuẩn bị môi trường, gọi build/test/scanner, chuyển artifact và quyết định trạng thái job | Job status, log, artifact, commit metadata |
| Scanner/analyzer | Đọc source và cấu hình, chạy phân tích cục bộ hoặc thu thập dữ liệu cần thiết, gửi analysis report | Finding, measures, source metadata, analysis report |
| Nền tảng chất lượng | Nhận và xử lý report, quản lý rule/profile/gate, lưu lịch sử và hiển thị kết quả | Project dashboard, issues, measures, Quality Gate status |
| Test/coverage tools | Chạy test và đo dữ liệu thực thi | Test result, coverage XML/HTML |
| SCM/PR platform | Quản lý commit, nhánh, diff, review và trạng thái kiểm tra | PR metadata, diff, checks, annotations |

CI điều phối luồng công việc; scanner thu thập hoặc tạo dữ liệu phân tích; nền tảng tổng hợp và đánh giá theo chính sách. Không nên coi nền tảng chất lượng là công cụ thay thế build, test runner hoặc hệ thống quản lý mã nguồn.

### Luồng xử lý tổng quát

```mermaid
flowchart TD
    A[Commit hoặc cập nhật PR] --> B[CI checkout đúng revision]
    B --> C[Build và chạy test]
    C --> D[Coverage tool tạo report]
    B --> E[Scanner phân tích source]
    D --> F[Scanner/CI cung cấp coverage report]
    E --> G[Analysis report]
    F --> G
    G --> H[SonarQube nhận report]
    H --> I[Compute Engine xử lý analysis]
    I --> J[Cập nhật issues và measures]
    J --> K[Đánh giá Quality Gate]
    K --> L[CI/PR nhận trạng thái]
```

Chi tiết có thể khác theo phiên bản, scanner, ngôn ngữ và cấu hình. Trong một số cách tích hợp, scanner tự gửi report tới server; trong cách khác, CI còn phải cung cấp report ngoài như coverage. Điểm quan trọng là kết quả cuối phải gắn với đúng revision và CI phải đợi nền tảng xử lý xong nếu gate được tính bất đồng bộ.

## 3. SonarQube nhận và xử lý dữ liệu như thế nào?

Trong một triển khai SonarQube điển hình, scanner chạy trong môi trường build hoặc CI. Scanner đọc source code, cấu hình project, thông tin SCM và các báo cáo ngoài được chỉ định; sau đó gửi dữ liệu phân tích lên SonarQube Server. Server tiếp nhận tác vụ, xử lý kết quả và cập nhật dữ liệu project.

Các thành phần logic thường gồm:

- **Scanner:** được gọi từ CI hoặc build tool; chuẩn bị và gửi analysis report.
- **SonarQube Server:** quản lý project, cấu hình, rule profile, quality gate, findings và dashboard.
- **Compute Engine:** xử lý report sau khi nhận, cập nhật issues/measures và trạng thái phân tích.
- **Database:** lưu trữ dữ liệu nền tảng theo kiến trúc triển khai.
- **SCM/CI integration:** cung cấp metadata PR, trạng thái check và liên kết tới kết quả.

Tên thành phần và cách triển khai cụ thể phụ thuộc phiên bản và mô hình cài đặt. Người vận hành cần tham khảo tài liệu đúng phiên bản đang dùng, đặc biệt khi cấu hình scanner, authentication, branch/PR analysis hoặc webhook.

### Phân tích bất đồng bộ

Scanner có thể kết thúc sau khi gửi report, trong khi server còn cần thời gian xử lý. Vì vậy, “scanner upload thành công” và “Quality Gate đã có kết quả cuối” là hai trạng thái khác nhau.

Pipeline cần một cơ chế chờ trạng thái analysis/gate hoàn tất, chẳng hạn cơ chế chờ được scanner hỗ trợ, webhook hoặc API/polling theo cách tích hợp. Nếu pipeline kết thúc ngay sau upload mà không đợi gate, PR có thể chưa nhận được kết quả cuối cùng.

## 4. Quản lý quy tắc bằng Quality Profile

**Quality Profile** là tập hợp các rule được kích hoạt cho một ngôn ngữ hoặc phạm vi phân tích theo cách nền tảng hỗ trợ. Profile xác định analyzer sẽ kiểm tra những quy tắc nào và một số tham số liên quan.

Ví dụ, profile Java có thể bật các rule về:

- Khả năng gây lỗi và xử lý null.
- Quản lý tài nguyên và exception.
- Độ phức tạp và khả năng bảo trì.
- Quy ước và mẫu code không an toàn.
- Một số vấn đề bảo mật theo rule của analyzer.

Profile giúp nhóm áp dụng cùng bộ quy tắc cho các project tương tự. Khi rule set thay đổi, kết quả phân tích có thể thay đổi dù source code không đổi. Do đó, cần quản lý thay đổi profile có kiểm soát và lưu lịch sử hoặc phiên bản cấu hình để giải thích finding.

### Quality Profile không phải Quality Gate

Hai khái niệm giải quyết hai câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Vai trò |
|---|---|---|
| Quality Profile | Analyzer cần kiểm tra những quy tắc nào? | Quy định rule được kích hoạt và cấu hình |
| Quality Gate | Kết quả phân tích có đáp ứng tiêu chuẩn chấp nhận không? | Đánh giá các điều kiện dựa trên measures/issues |

Profile quyết định những gì được phát hiện; gate quyết định kết quả nào được chấp nhận. Một dự án có thể dùng profile Java chung nhưng áp dụng Quality Gate khác nhau theo mục tiêu hoặc mức rủi ro, nếu chính sách tổ chức cho phép.

### Quản lý profile có trách nhiệm

- Chọn profile phù hợp với ngôn ngữ và tiêu chuẩn dự án.
- Xác định owner có quyền bật/tắt rule và thay đổi tham số.
- Thử nghiệm thay đổi trên project đại diện trước khi áp dụng rộng.
- Đánh giá số finding mới, false positive và ảnh hưởng tới CI.
- Ghi nhận lý do thay đổi, thời điểm hiệu lực và người phê duyệt.
- Không tắt rule chỉ để làm Quality Gate chuyển sang đạt.

## 5. Measures, Issues và loại phát hiện

Nền tảng tổng hợp nhiều loại dữ liệu khác nhau. Cần hiểu từng nhóm trước khi thiết kế gate.

### Measures

Measures là các chỉ số được tính hoặc nhập vào project, ví dụ:

- Lines of Code và số dòng mới.
- Coverage và coverage trên mã mới.
- Duplicated Lines và duplication density.
- Complexity và các chỉ số maintainability.
- Số lượng issue theo loại hoặc mức độ.
- Các chỉ số bảo mật hoặc maintainability khác tùy analyzer và phiên bản.

Một số measures được tính từ source; một số cần report ngoài. Ví dụ, coverage thường được tạo bởi test runner và công cụ như JaCoCo, sau đó được scanner import. SonarQube không tự thực thi toàn bộ unit test để đo coverage thay cho test runner.

### Issues

Analyzer có thể báo các loại issue như:

- **Bug:** dấu hiệu có thể dẫn tới hành vi sai hoặc lỗi thực thi.
- **Vulnerability:** vấn đề bảo mật có thể tạo ra rủi ro khai thác.
- **Code Smell:** vấn đề maintainability hoặc cấu trúc có thể làm mã khó hiểu, khó sửa.
- **Security Hotspot:** vị trí cần người có chuyên môn xem xét để xác định có rủi ro bảo mật thực sự hay không, theo mô hình phân loại của nền tảng.

Tên loại, mức độ và workflow cụ thể phụ thuộc sản phẩm, phiên bản và rule. Không nên đánh đồng Security Hotspot với một vulnerability đã được xác nhận; hotspot thường cần review ngữ cảnh.

## 6. Theo dõi mã mới và mã cũ

Một nền tảng chất lượng thường cho phép xem kết quả trên toàn dự án và trên phạm vi New Code. New Code được xác định theo cấu hình của project, chẳng hạn baseline, ngày bắt đầu, phiên bản tham chiếu hoặc quy tắc so sánh branch/PR mà nền tảng hỗ trợ.

Theo dõi mã mới giúp nhóm ngăn PR tiếp tục thêm nợ kỹ thuật mà không cần giải quyết toàn bộ issue lịch sử trong một lần. Các điều kiện gate thường tập trung vào phần mã mới, ví dụ coverage tối thiểu hoặc không có vulnerability mới ở mức nghiêm trọng theo chính sách.

Tuy nhiên, việc xác định New Code phụ thuộc baseline. Nếu target branch, merge base, commit SHA hoặc định nghĩa new-code sai, finding và coverage có thể bị phân loại nhầm. Cần kiểm tra metadata SCM và revision khi số liệu PR bất thường.

### Hai phạm vi báo cáo bổ sung cho nhau

| Phạm vi | Mục tiêu | Cách sử dụng |
|---|---|---|
| Overall/project | Theo dõi tình trạng codebase tích lũy | Dashboard, xu hướng và backlog nợ kỹ thuật |
| New Code/PR | Đánh giá phần thay đổi hiện tại | Review PR và Quality Gate trước merge |

Không nên chỉ nhìn overall metric để kết luận một PR tốt hay xấu. Một PR có coverage mới cao vẫn có thể nằm trong project có coverage tổng thể thấp; ngược lại overall coverage ổn định có thể che giấu một thay đổi mới chưa được kiểm thử.

## 7. Quality Gate: từ chỉ số đến quyết định

**Quality Gate** là tập hợp điều kiện dùng để đánh giá kết quả phân tích. Mỗi điều kiện thường dựa trên một measure hoặc loại issue, có thể áp dụng cho New Code hoặc phạm vi toàn dự án theo cấu hình.

Ví dụ điều kiện minh họa:

| Điều kiện | Ngưỡng ví dụ | Mục đích |
|---|---:|---|
| Coverage trên mã mới | Tối thiểu 80% | Khuyến khích kiểm thử thay đổi mới |
| Duplicated lines trên mã mới | Không vượt ngưỡng dự án | Hạn chế đưa thêm mã trùng |
| Vulnerabilities mới nghiêm trọng | 0 | Không chấp nhận rủi ro bảo mật mới theo tiêu chuẩn này |
| Reliability issues mới mức cao | 0 | Ngăn vấn đề có khả năng gây lỗi nghiêm trọng |

Các con số chỉ minh họa; không phải cấu hình mặc định hoặc khuyến nghị chung của SonarQube. Ngưỡng phải dựa trên khả năng đo, loại ứng dụng, trạng thái codebase và chính sách của tổ chức.

### Gate không tự sửa mã

Gate đánh giá kết quả và trả trạng thái. Khi gate failed, nhóm cần mở điều kiện thất bại, finding hoặc measure liên quan để xác định hành động: sửa bug, bổ sung test, review hotspot, giảm duplication hoặc điều tra cấu hình report.

Gate passed cũng không chứng minh phần mềm không có lỗi. Nó chỉ cho biết các điều kiện đã cấu hình đạt trên dữ liệu và revision được phân tích. Những rủi ro không được rule hoặc metric bao phủ vẫn cần test, review và kiểm tra vận hành.

## 8. Kết nối Quality Gate với CI và PR

Một luồng tích hợp điển hình:

1. CI checkout đúng commit và nhận metadata PR.
2. CI build và chạy test.
3. Coverage tool tạo report nếu dự án đo coverage.
4. Scanner phân tích source và import các report được cấu hình.
5. Scanner gửi analysis report lên SonarQube.
6. Server xử lý report và tính Quality Gate.
7. CI chờ kết quả cuối bằng cơ chế tích hợp được cấu hình.
8. Trạng thái gate được hiển thị trong pipeline hoặc PR check.
9. Reviewer xem finding và quyết định theo chính sách merge.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI
    participant Scanner as SonarScanner
    participant SQ as SonarQube Server
    participant SCM as PR Platform
    Dev->>CI: Push commit / update PR
    CI->>CI: Build và test
    CI->>CI: Tạo coverage report
    CI->>Scanner: Chạy scanner với metadata revision
    Scanner->>SQ: Upload analysis report
    SQ->>SQ: Compute Engine xử lý
    SQ-->>CI: Analysis/gate status qua webhook hoặc API
    CI->>SCM: Cập nhật required check
    SCM-->>Dev: Hiển thị kết quả PR
```

Các cách tích hợp và tên cấu hình phụ thuộc CI, scanner và phiên bản SonarQube. Nếu dùng webhook, endpoint cần được bảo vệ và xử lý sự kiện lặp. Nếu dùng polling, cần giới hạn thời gian chờ và tránh truy vấn quá dày.

### Chờ Quality Gate

Với các scanner và phiên bản hỗ trợ, có thể cấu hình scanner chờ Quality Gate sau khi upload report, ví dụ thông qua thuộc tính `sonar.qualitygate.wait=true`. Cần xác minh cách dùng và giới hạn timeout theo đúng phiên bản scanner/server. Một cách khác là CI nhận webhook hoặc gọi API để lấy trạng thái analysis.

Không nên kết thúc required check ngay sau khi upload nếu gate chưa có kết quả. Trạng thái pending hoặc analysis error phải được phân biệt với passed.

## 9. Ví dụ lệnh phân tích trong pipeline

Ví dụ dưới đây minh họa scanner được gọi sau build/test; tên project, token, đường dẫn report và phiên bản cần cấu hình theo dự án:

```bash
./mvnw -B clean verify

sonar-scanner \
  -Dsonar.projectKey=order-service \
  -Dsonar.sources=src/main/java \
  -Dsonar.tests=src/test/java \
  -Dsonar.java.binaries=target/classes \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml \
  -Dsonar.qualitygate.wait=true
```

Đây là ví dụ tổng quát cho dự án Java dùng Maven và JaCoCo. Nếu dùng SonarScanner for Maven, cách gọi thường được tích hợp qua Maven goal thay vì chạy scanner CLI riêng; tránh phân tích hai lần cùng một revision. Các tham số source/test/binaries và report path phải khớp cấu trúc dự án. Authentication nên lấy từ secret của CI, không ghi token trực tiếp trong file build hoặc log.

Với dự án Gradle, scanner/plugin có cách cấu hình riêng và nên dùng wrapper của repository. Dù công cụ build khác nhau, luồng logic vẫn là build/test → tạo report → phân tích → upload → chờ gate → trả trạng thái.

## 10. PR decoration và phản hồi cho developer

Khi tích hợp SCM phù hợp, nền tảng có thể cung cấp trạng thái check hoặc hiển thị kết quả phân tích trên PR. Tùy phiên bản, edition và nhà cung cấp SCM, trải nghiệm có thể gồm:

- Tóm tắt Quality Gate trên PR.
- Finding hoặc issue được liên kết với vị trí code.
- Measures của New Code.
- Link từ PR tới project dashboard hoặc trang issue.
- Trạng thái check dùng trong branch protection.

PR decoration giúp reviewer nhìn thấy kết quả trong ngữ cảnh thay đổi. Nó không thay thế review thủ công; các finding ngoài diff hoặc cần ngữ cảnh sâu vẫn có thể cần mở dashboard.

Khả năng branch analysis, PR analysis, decoration và một số tính năng quản trị có thể phụ thuộc phiên bản, edition hoặc cấu hình SCM. Trước khi thiết kế quy trình, cần xác minh khả năng có trong bản SonarQube đang triển khai thay vì giả định mọi tính năng đều sẵn có.

## 11. Sử dụng dashboard và lịch sử chất lượng

Dashboard tập trung giúp các vai trò khác nhau xem cùng một nguồn dữ liệu:

- **Developer:** tìm finding, hiểu rule và kiểm tra thay đổi cần sửa.
- **Reviewer:** xem Quality Gate, New Code measures và issue liên quan tới PR.
- **Tech lead:** theo dõi module có complexity/duplication cao và nợ kỹ thuật.
- **Quality owner:** quản lý profile, gate và xu hướng chất lượng.
- **Security/operations:** xem finding bảo mật, hotspot và các khu vực cần xác minh.

Lịch sử theo branch hoặc project giúp phát hiện xu hướng. Khi metric thay đổi đột ngột, cần kiểm tra commit, baseline, phiên bản analyzer, quality profile, exclusions và tính đầy đủ của report. Không nên so sánh hai số liệu nếu phạm vi hoặc cách đo đã thay đổi mà không ghi nhận.

## 12. Những gì nền tảng không thay thế

Một nền tảng như SonarQube có vai trò quan trọng nhưng không bao phủ toàn bộ hoạt động đảm bảo chất lượng.

| Nhu cầu | Thành phần phù hợp | Vai trò nền tảng chất lượng |
|---|---|---|
| Biên dịch ứng dụng | Maven/Gradle và JDK | Có thể hiển thị trạng thái liên quan qua CI, không thay compiler |
| Chạy unit/integration test | JUnit và test framework | Nhận metadata/report nếu được tích hợp, không tự thay test runner |
| Đo coverage | JaCoCo hoặc công cụ coverage | Import và tổng hợp coverage report, không tự tạo test execution data |
| Quản lý source và review | Git và SCM/PR platform | Liên kết project, branch/PR và cung cấp kết quả phân tích |
| Phát hiện mọi lỗi runtime | Test, monitoring và observability | Phân tích tĩnh chỉ tìm được các mẫu vấn đề trong phạm vi rule |
| Kiểm thử hiệu năng | Load/performance testing tools | Không thay công cụ đo latency, throughput hoặc capacity |
| Quản trị release | CI/CD và release management | Cung cấp Quality Gate như một tín hiệu trong quyết định release |

Do đó, không nên dùng một Quality Gate làm tiêu chí duy nhất để tuyên bố hệ thống an toàn hoặc sẵn sàng production. Cần kết hợp build, test, review, bảo mật, kiểm thử tích hợp và quan sát vận hành theo mức rủi ro.

## 13. Giới hạn và các yếu tố cần xác minh khi lựa chọn

Khi đánh giá nền tảng như SonarQube, cần kiểm tra:

- Ngôn ngữ và phiên bản framework dự án có được hỗ trợ không?
- Scanner có tương thích với phiên bản server và build tool không?
- Cách nhập coverage/test report có đáp ứng định dạng hiện có không?
- Có hỗ trợ branch/PR analysis và PR decoration cần thiết không?
- Các tính năng yêu cầu có phụ thuộc edition hoặc license không?
- Rule profile và quality gate có thể quản trị theo vai trò mong muốn không?
- Có thể tích hợp CI, SCM, authentication và webhook an toàn không?
- Khả năng mở rộng, hiệu năng xử lý và lưu trữ có đáp ứng số lượng project không?
- Có cơ chế backup, nâng cấp, giám sát và phục hồi phù hợp không?
- Dữ liệu report và finding có đáp ứng yêu cầu retention và truy xuất của tổ chức không?

Không nên lựa chọn chỉ dựa trên số lượng rule hoặc dashboard. Hãy thử nghiệm trên một project đại diện, đo thời gian pipeline, tỷ lệ finding hữu ích, mức độ dễ xử lý và chi phí vận hành.

## 14. Ví dụ quy trình quản trị Quality Gate

Một nhóm có thể triển khai gate theo từng bước:

1. Chọn các rule và Quality Profile phù hợp với ngôn ngữ.
2. Phân tích baseline để hiểu tình trạng codebase hiện tại.
3. Xác định New Code definition và target branch rõ ràng.
4. Chọn các điều kiện gate có ý nghĩa, ưu tiên finding mới và metric có thể đo tin cậy.
5. Chạy thử gate trên một số PR và xem false positive, report thiếu hoặc chênh lệch baseline.
6. Điều chỉnh ngưỡng qua quy trình có owner và lý do.
7. Bật required check cho nhánh cần bảo vệ.
8. Theo dõi gate fail, thời gian xử lý finding và xu hướng chất lượng.
9. Định kỳ xem lại profile, gate và các rule đã thay đổi.

Với codebase legacy, có thể bắt đầu bằng gate tập trung vào mã mới để ngăn nợ kỹ thuật tăng thêm, đồng thời quản lý issue cũ qua backlog. Các vấn đề nghiêm trọng về bảo mật hoặc correctness vẫn phải tuân theo chính sách rủi ro của tổ chức.

## 15. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách hiểu/cách làm phù hợp |
|---|---|---|
| Coi SonarQube là nơi chạy mọi test | Bỏ qua vai trò của test runner và coverage tool | CI chạy test; nền tảng nhận report được tích hợp |
| Nhầm Quality Profile với Quality Gate | Cấu hình rule và điều kiện chấp nhận bị lẫn lộn | Profile quyết định rule; gate đánh giá kết quả |
| Kết thúc pipeline ngay sau scanner upload | PR chưa có gate status cuối | Chờ server xử lý qua cơ chế hỗ trợ |
| Coi gate passed là không còn bug | Bỏ qua rủi ro ngoài phạm vi rule và test | Kết hợp review, test và kiểm soát vận hành |
| Coi mọi finding là lỗi phải sửa ngay | Tạo nhiễu và làm giảm hiệu quả triage | Xem severity, ngữ cảnh, baseline và loại finding |
| Coi hotspot là vulnerability đã xác nhận | Đánh giá sai trạng thái rủi ro | Thực hiện security review theo workflow |
| Không quản lý baseline | Finding mới/cũ và new-code measures sai lệch | Đồng bộ SCM metadata và new-code definition |
| Thay profile/gate không ghi nhận | Khó giải thích metric thay đổi | Version hóa và review cấu hình |
| Dùng ngưỡng mẫu như chuẩn chung | Gate có thể quá lỏng hoặc quá chặt | Chọn ngưỡng theo dữ liệu và rủi ro dự án |
| Giả định mọi edition có cùng tính năng | Kế hoạch tích hợp không khả thi | Kiểm tra version, edition và tài liệu triển khai |

## 16. Checklist triển khai nền tảng chất lượng

- [ ] Xác định rõ CI, scanner, test runner và nền tảng chịu trách nhiệm cho bước nào.
- [ ] Project key và repository mapping được cấu hình nhất quán.
- [ ] Scanner tương thích với server, ngôn ngữ và build tool.
- [ ] Scanner chạy trên đúng commit SHA, branch và PR metadata.
- [ ] Coverage/test report được tạo bởi công cụ phù hợp và import đúng đường dẫn.
- [ ] Quality Profile có owner, rule set và quy trình thay đổi.
- [ ] Quality Gate có điều kiện, ngưỡng và phạm vi New Code rõ ràng.
- [ ] Pipeline chờ kết quả analysis/gate cuối cùng.
- [ ] Pending, analysis error và gate failed được phân biệt.
- [ ] PR decoration/check được kiểm tra với SCM và edition thực tế.
- [ ] Token, webhook và quyền tích hợp được bảo vệ theo least privilege.
- [ ] Có dashboard và lịch sử để theo dõi finding/measures.
- [ ] Có quy trình xử lý finding, hotspot, false positive và ngoại lệ.
- [ ] Có kế hoạch retention, backup và nâng cấp nền tảng.
- [ ] Gate được thử nghiệm trên project đại diện trước khi áp dụng rộng.

## Kết luận

Nền tảng như SonarQube đóng vai trò trung tâm trong việc tiếp nhận và xử lý kết quả phân tích, quản lý Quality Profile, lưu finding và measures, theo dõi New Code, đánh giá Quality Gate và hiển thị lịch sử chất lượng. CI vẫn điều phối build/test/scanner và trả trạng thái về PR; test runner và công cụ coverage vẫn tạo bằng chứng thực thi riêng. Khi các thành phần được tích hợp bằng đúng project, commit SHA, branch, baseline và report, nhóm có thể dùng một nguồn kết quả nhất quán để review thay đổi, ngăn nợ kỹ thuật mới và theo dõi cải tiến dài hạn. Quality Gate là một tín hiệu có cấu hình và có giới hạn; quyết định merge/release vẫn cần được đặt trong quy trình kiểm thử, review và quản trị rủi ro rộng hơn.
