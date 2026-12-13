# Kết quả khác nhau giữa IDE và CI

Trong quy trình continuous inspection, lập trình viên thường nhận phản hồi từ hai nơi: IDE trên máy cá nhân và pipeline CI trên máy chủ. IDE có thể cảnh báo ngay khi đang gõ hoặc lưu file; CI phân tích source đã được checkout trong một môi trường build được quản lý và có thể dùng kết quả để quyết định Quality Gate. Đôi khi cùng một đoạn code lại không có cảnh báo trong IDE nhưng CI báo lỗi, hoặc IDE hiển thị finding mà CI không có.

Sai khác này không nhất thiết có nghĩa một trong hai công cụ bị lỗi. Hai môi trường có thể đang dùng phiên bản analyzer, rule profile, tham số, phạm vi file, dependency, build artifact hoặc baseline khác nhau. IDE cũng có thể chạy phân tích nhẹ trên file đang mở, trong khi CI phân tích toàn bộ project cùng bytecode và dependency classpath. Nếu không so sánh cùng revision và cùng điều kiện, nhóm rất dễ kết luận nhầm.

Mục tiêu chẩn đoán là xác định sai khác thuộc nhóm nào, tái hiện được bằng chứng và đưa cấu hình về trạng thái có thể giải thích. IDE nên cung cấp feedback sớm trong lúc phát triển; CI nên thực thi cấu hình và policy đã được nhóm thống nhất cho commit/PR. Khi hai nơi được đồng bộ có chủ đích, developer có thể xử lý vấn đề trước khi push và tránh bất ngờ ở Quality Gate.

## 1. Phân biệt vai trò của IDE và CI

IDE và CI có mục đích liên quan nhưng không nhất thiết thực hiện cùng một loại công việc.

| Khía cạnh | IDE | CI |
|---|---|---|
| Thời điểm | Trong lúc viết, lưu hoặc review code | Sau khi push, mở/cập nhật PR hoặc chạy pipeline |
| Source | Có thể gồm thay đổi chưa lưu và file đang mở | Checkout revision xác định từ repository |
| Phạm vi | Thường ưu tiên file hiện tại hoặc project đã import | Thường phân tích toàn bộ module/project thuộc scope |
| Runtime | Runtime và plugin cài trên máy developer | Runtime, runner/container và plugin của pipeline |
| Build context | Có thể dùng model project của IDE hoặc build import | Thường dùng build wrapper/task được cấu hình trong CI |
| Rule/profile | Có thể là local profile hoặc profile đồng bộ từ server | Profile và policy được cấu hình cho pipeline/project |
| Baseline | Có thể không có hoặc dùng trạng thái local | Có thể dùng branch, PR target hoặc new-code baseline |
| Kết quả | Highlight, inspection panel, quick fix | Report, PR annotation, status check và Quality Gate |
| Tính quyết định | Hỗ trợ developer phát hiện sớm | Thường là nơi thực thi policy merge/release đã công bố |

Một IDE có thể chạy nhiều nguồn phân tích: inspection tích hợp của IDE, plugin bên thứ ba, language server, formatter hoặc analyzer của tổ chức. Vì vậy, cần xác định chính xác cảnh báo đang so sánh đến từ thành phần nào. Không nên gọi mọi underline trong editor là kết quả của cùng analyzer đang chạy trong CI.

### Feedback sớm và policy nhất quán

Một mô hình thực tế là:

- IDE cung cấp feedback nhanh và gần với code đang viết.
- CI chạy kiểm tra đầy đủ trên commit và tạo kết quả có thể truy nguyên.
- Profile, rule và phiên bản được đồng bộ tối đa trong phạm vi công cụ hỗ trợ.
- Những khác biệt có chủ đích được ghi rõ, ví dụ IDE chạy một tập rule nhẹ để giảm độ trễ.
- Quality Gate được đánh giá theo policy đã công bố, không phụ thuộc vào trạng thái local của từng developer.

## 2. Nhận diện kiểu sai khác trước khi điều tra

Trước tiên, xác định hiện tượng cụ thể:

| Hiện tượng | Ví dụ | Hướng kiểm tra đầu tiên |
|---|---|---|
| IDE không báo, CI báo | CI tìm thấy null dereference trong module | Analyzer version, build metadata, scope và rule profile |
| IDE báo, CI không báo | IDE gạch chân một code smell nhưng CI không có finding | Nguồn inspection, rule active, file scope và CI analysis completeness |
| Cùng finding nhưng severity khác | IDE hiển thị Major, CI hiển thị Critical | Severity mapping và profile parameters |
| Cùng finding nhưng vị trí khác | IDE trỏ vào method, CI trỏ vào argument | Parser, source mapping, line/column convention |
| Cùng file nhưng số finding khác | IDE báo một occurrence, CI báo ba | File scope, whole-project analysis và duplicate handling |
| Finding biến mất sau khi push | Local cảnh báo nhưng CI sạch | Unsaved changes, commit SHA, exclusions và build inputs |
| IDE sạch sau khi đổi branch | Finding cũ không còn trong editor | Branch context, cache, baseline và project re-import |
| Quality Gate fail nhưng IDE không có cảnh báo | Gate fail do coverage hoặc duplication | Gate metrics, report import và new-code definition |

Ghi lại một ví dụ cụ thể trước khi sửa cấu hình. Một báo cáo “IDE và CI không giống nhau” quá chung để chẩn đoán; cần file, rule, vị trí, revision và thời điểm.

## 3. Xác nhận source revision đang được so sánh

Đây là bước đầu tiên vì IDE thường chứa trạng thái làm việc chưa commit, còn CI phân tích một commit cụ thể.

Kiểm tra:

- IDE đang mở đúng repository và branch không?
- File có thay đổi chưa lưu không?
- Có staged và unstaged changes không?
- PR pipeline đang phân tích commit SHA nào?
- CI có checkout merge commit, head commit hay synthetic merge ref?
- Local branch có cùng commit với revision CI không?
- Có generated source hoặc file được tạo trong build mà IDE chưa thấy không?

Nếu IDE đang phân tích nội dung mới hơn hoặc cũ hơn commit CI, kết quả khác nhau là điều có thể dự đoán. Hãy commit/stash thay đổi cần thiết hoặc checkout đúng revision để tái hiện.

### Thu thập metadata revision

Ví dụ lệnh Git:

~~~bash
git status --short
git branch --show-current
git rev-parse HEAD
git rev-parse origin/main
git diff -- src/main/java/example/PaymentService.java
~~~

Các lệnh chỉ minh họa cho Git repository. Với PR, lấy head SHA và merge SHA từ CI provider để biết chính xác pipeline đang kiểm tra revision nào. Không giả định CI luôn chạy trên head commit; một số hệ thống tạo merge ref để kiểm tra khả năng tích hợp với target branch.

## 4. So sánh analyzer và plugin version

IDE và CI có thể dùng hai phiên bản analyzer khác nhau. Parser hoặc rule implementation thay đổi có thể làm một finding mới xuất hiện, biến mất hoặc dịch chuyển vị trí.

Ghi lại:

- Analyzer engine version.
- Language plugin version.
- IDE plugin version.
- Scanner CLI hoặc build plugin version.
- Runtime/JDK cần thiết cho analyzer.
- Rule engine hoặc metadata version nếu được công bố.
- Version của report exporter/importer.

Đừng chỉ nhìn phiên bản IDE. Một IDE plugin có thể tải analyzer engine riêng hoặc kết nối tới server để nhận profile; CI có thể dùng scanner plugin khác. Xác định version thực sự thực thi rule.

### Cách kiểm tra

1. Mở log khởi tạo analyzer trong IDE và ghi version được nạp.
2. Mở log CI và ghi version scanner, plugin và language analyzer.
3. So sánh release notes giữa hai version.
4. Kiểm tra rule có thay đổi logic, parser hoặc fingerprint không.
5. Nếu cần, chạy cùng commit bằng cùng version trên hai môi trường để cô lập nguyên nhân.

Nếu hai version không thể đồng nhất do plugin hoặc nền tảng hỗ trợ khác nhau, ghi nhận đó là khác biệt có chủ đích và xác định CI là nguồn thực thi policy.

## 5. So sánh Quality Profile và rule parameters

Tên profile giống nhau chưa chắc nội dung cấu hình giống nhau. Profile có thể được cập nhật trên server nhưng IDE chưa đồng bộ, hoặc project trong IDE đang gắn profile khác với project CI.

Kiểm tra:

- Project key hoặc project identity có giống nhau không?
- Ngôn ngữ và profile được gán có đúng không?
- Rule có active ở cả hai nơi không?
- Rule parameters có giống nhau không?
- Severity có bị override không?
- Profile có kế thừa profile cha không?
- Có custom rule hoặc organization rule chỉ được nạp ở một môi trường không?
- Lần đồng bộ profile gần nhất của IDE là khi nào?

### Ví dụ

Giả sử rule phát hiện method có quá nhiều nhánh được cấu hình:

| Cấu hình | IDE | CI |
|---|---:|---:|
| Rule active | Có | Có |
| Threshold | 12 | 8 |
| Severity | Major | Critical |

Method có 10 nhánh có thể không bị báo trong IDE nhưng bị CI báo Critical. Đây là khác biệt cấu hình, không phải analyzer phát hiện không ổn định. Cần thống nhất threshold và severity, hoặc ghi rõ lý do nếu hai nơi có policy khác nhau.

### Kiểm tra trạng thái đồng bộ

Nếu nền tảng có connected mode hoặc profile synchronization:

- Xác nhận IDE đang kết nối đúng server/tenant.
- Xác nhận project mapping chính xác.
- Đồng bộ lại profile theo hướng dẫn của plugin.
- Kiểm tra log đồng bộ và timestamp lần sync cuối.
- Xác nhận profile version hoặc checksum nếu nền tảng cung cấp.

Không tự giả định IDE đã dùng profile mới chỉ vì người dùng đã đăng nhập vào server.

## 6. Kiểm tra phạm vi file và project

IDE và CI có thể không phân tích cùng một tập file.

Những nguyên nhân thường gặp:

- IDE chỉ phân tích file đang mở hoặc module đã import.
- CI phân tích toàn bộ module, bao gồm file không mở trong IDE.
- Một file nằm trong source root ở CI nhưng được IDE coi là generated/excluded.
- Test source được phân tích ở một nơi nhưng bị loại ở nơi còn lại.
- Vendor/generated code bị loại trong IDE nhưng không bị loại trong CI.
- Pattern exclusions dùng path tương đối khác nhau.
- Multi-module project chưa được import đầy đủ vào IDE.
- CI có module profile hoặc project key riêng.

### Tạo danh sách file được phân tích

Đối với mỗi môi trường, cố gắng lấy:

- Số lượng file được phát hiện.
- Source roots và test roots.
- Danh sách file bị loại trừ.
- Danh sách module được phân tích.
- File generated hoặc vendor được tính vào scope.
- Lỗi phân tích hoặc file bị bỏ qua.

So sánh số file và module trước khi so sánh số finding. Nếu CI phân tích 1.200 file còn IDE chỉ phân tích 300 file, tổng số finding khác nhau không có gì bất thường.

### Exclusions phải được kiểm soát

Exclusion có thể áp dụng theo path, rule, file type hoặc module. Một pattern đúng trên Linux có thể không khớp với đường dẫn Windows nếu cách chuẩn hóa path khác nhau. Ghi rõ pattern, root và hệ điều hành khi điều tra.

Không thêm exclusion rộng chỉ để làm hai kết quả giống nhau. Trước khi loại file, xác nhận đó là generated/vendor/test code và có chính sách phù hợp.

## 7. Kiểm tra build context, bytecode và dependency classpath

Một số analyzer cần build output hoặc semantic model để hiểu chính xác code. IDE có thể phân tích cú pháp file nhưng thiếu thông tin về type, overload, generic, annotation processor hoặc framework. CI có thể build đầy đủ và phát hiện vấn đề chỉ xuất hiện khi có bytecode/classpath.

Kiểm tra:

- Build có thành công ở cả hai môi trường không?
- IDE đã import lại Maven/Gradle project chưa?
- JDK dùng để build có giống nhau không?
- Compiler flags và language level có giống nhau không?
- Annotation processor có chạy không?
- Dependency classpath có đầy đủ và cùng version không?
- Generated sources có được tạo và đưa vào analysis không?
- CI có dùng profile build khác với IDE không?
- Có module nào bị build skip hoặc fail nhưng scanner vẫn chạy không?

### Java/Maven

IDE có thể dùng project model đã import từ trước, còn CI chạy Maven Wrapper với profile khác. Hãy so sánh:

- Maven Wrapper version.
- JDK và compiler source/target/release.
- Active Maven profiles.
- Dependency tree và plugin versions.
- Source/test roots.
- Generated source directories.
- Build result và vị trí class files.

Ví dụ lệnh để ghi nhận môi trường:

~~~bash
./mvnw -version
./mvnw -q help:active-profiles
./mvnw -q dependency:tree
./mvnw clean verify
~~~

Các lệnh có thể cần plugin hoặc quyền truy cập repository. Không chạy một lệnh có thể thay đổi dependency hoặc profile mà chưa hiểu tác động; trong chẩn đoán, lưu output và so sánh cấu hình đang dùng.

### Java/Gradle

Kiểm tra Gradle Wrapper, JDK, toolchain, active task, dependency locking và source sets. IDE có thể dùng Gradle model chưa refresh trong khi CI resolve dependency theo lockfile mới.

~~~bash
./gradlew --version
./gradlew projects
./gradlew dependencies
./gradlew clean test
~~~

Không chỉ so version Gradle. Cùng một version vẫn có thể cho build graph khác nếu property, environment variable, init script hoặc dependency repository khác nhau.

## 8. Kiểm tra runtime và môi trường hệ điều hành

IDE thường chạy trên máy developer, còn CI chạy trong container hoặc runner. Khác biệt môi trường có thể làm thay đổi parser, path mapping, locale hoặc dependency resolution.

Các yếu tố cần ghi:

- Operating system và architecture.
- JDK/runtime version và vendor.
- Locale, encoding và line endings.
- Environment variables ảnh hưởng build/analyzer.
- Proxy, registry và mirror configuration.
- Filesystem case sensitivity.
- Container image digest.
- Memory/CPU limits.
- Working directory và repository root.

Ví dụ, một file được tham chiếu bằng chữ hoa/chữ thường không nhất quán có thể hoạt động trên filesystem không phân biệt case nhưng thất bại trên Linux runner. Đường dẫn tuyệt đối của workspace cũng có thể làm report mapping sai nếu importer kỳ vọng repository-relative path.

Không nên sửa source path hoặc encoding bằng cách đổi thủ công report để ép kết quả khớp. Xác định nguồn khác biệt và sửa cấu hình tạo report hoặc mapping.

## 9. Phân biệt live inspection với full analysis

IDE có thể phân tích file đang gõ theo cách incremental. Kết quả có thể chưa bao gồm:

- Toàn bộ project dependency graph.
- Interprocedural data flow.
- Cross-file references.
- Build-generated source.
- Test/build context.
- Các rule chỉ chạy trong full project scan.
- Branch/PR baseline và lịch sử finding.

CI thường thực hiện full analysis hoặc một dạng incremental analysis được cấu hình cho pipeline. Một rule có thể không chạy trong live mode vì chi phí cao, nhưng chạy trong full scan.

Khi IDE không báo mà CI báo, hãy kiểm tra rule có hỗ trợ local/live analysis không. Nếu không, ghi nhận rule đó chỉ được đánh giá trong CI và đảm bảo developer biết cách xem kết quả PR.

Ngược lại, IDE có thể có inspection riêng như typo, formatting hoặc code style không thuộc Quality Profile của CI. Những cảnh báo đó không nhất thiết phải xuất hiện trong CI.

## 10. Kiểm tra baseline, branch và new-code definition

IDE và CI có thể đang đánh giá finding theo hai baseline khác nhau.

Các khái niệm cần phân biệt:

- **Current source state:** nội dung code hiện có.
- **Branch baseline:** mốc so sánh của branch.
- **PR target branch:** nhánh đích dùng để xác định thay đổi của PR.
- **New-code period:** khoảng thời gian hoặc revision được dùng để xác định mã mới.
- **Issue history:** finding đã tồn tại hoặc được xác nhận trong các lần scan trước.

Một finding có thể xuất hiện trong IDE như finding của project nhưng được CI đánh dấu legacy vì nó đã tồn tại trước baseline. Ngược lại, finding có thể là new code trong PR do target branch hoặc baseline khác.

Kiểm tra:

- IDE đang phân tích branch nào?
- CI checkout head SHA hay merge SHA?
- PR target branch có đúng không?
- New-code definition là reference branch, date hay previous version?
- Baseline có được fetch đầy đủ Git history không?
- Finding history/fingerprint có được đồng bộ không?

Không reset baseline để làm cho kết quả IDE và CI giống nhau. Baseline là một phần của policy và cần được quản lý có lịch sử.

## 11. Kiểm tra suppressions, exclusions và trạng thái finding

Một finding có thể bị ẩn ở IDE hoặc CI do suppression khác nhau.

Các cơ chế thường gặp:

- Annotation suppression trong source.
- Comment suppression của analyzer.
- IDE local inspection suppression.
- Project-level exclusion.
- Server-side accepted issue hoặc false-positive state.
- Baseline filtering.
- Rule disabled trong profile.

Hãy kiểm tra suppression có áp dụng cho cùng rule ID và cùng scope không. Một suppression local trong IDE không tự động có hiệu lực trong CI; một accepted issue trên server có thể không được IDE tải về nếu project mapping sai.

### Không nhầm suppression với remediation

Suppression chỉ thay đổi cách finding được hiển thị hoặc đánh giá. Nó không chứng minh source đã được sửa. Khi so sánh hai môi trường, ghi rõ:

- Finding có tồn tại trong raw report không?
- Finding có bị filter/suppress sau khi tạo không?
- Ai tạo suppression và lý do gì?
- Scope của suppression là file, rule, project hay finding cụ thể?
- Exception có hết hạn hoặc được thu hồi không?

Nếu finding có trong raw report CI nhưng không hiển thị trên dashboard, điều tra importer và trạng thái issue thay vì kết luận scanner không phát hiện.

## 12. Kiểm tra cache và dữ liệu phân tích cũ

IDE và CI đều có thể sử dụng cache để tăng tốc. Cache sai scope hoặc không được invalidation đúng có thể tạo kết quả cũ.

Các loại cache có thể liên quan:

- IDE project/index cache.
- Analyzer incremental cache.
- Build cache.
- Dependency cache.
- CI workspace reuse.
- Server-side analysis cache.

Quy trình điều tra:

1. Ghi lại run ID, commit và cache key nếu có.
2. Xác nhận cache được tạo từ cùng revision, tool version và profile.
3. Chạy lại một lần với cache bị vô hiệu hóa theo hướng dẫn của công cụ.
4. So sánh raw report và file được phân tích.
5. Nếu kết quả chỉ khác khi dùng cache, kiểm tra cache invalidation hoặc key.

Không xóa toàn bộ cache ngay từ đầu. Xóa cache có thể làm mất bằng chứng và tăng thời gian điều tra. Thực hiện một lần chạy đối chứng có kiểm soát sau khi lưu trạng thái hiện tại.

## 13. Kiểm tra report generation và import

Scanner có thể tạo report đúng nhưng bước upload/import không thành công hoặc làm mất một phần finding.

Kiểm tra:

- Scanner có kết thúc thành công không?
- Report có được tạo từ đúng run không?
- Report format và schema version có được hỗ trợ không?
- Có result bị bỏ do path hoặc rule mapping không?
- Importer có xử lý nhiều runs hoặc nhiều module không?
- Có lỗi kích thước, timeout hoặc rate limit không?
- Finding có bị deduplicate với finding cũ không?
- Dashboard hiển thị raw result hay canonical issue?

Phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Scanner success, report generated | Analyzer đã tạo artifact |
| Upload failed | Artifact chưa tới consumer |
| Import failed | Consumer không đọc được artifact |
| Partial import | Một phần result được tiếp nhận |
| Imported but unmapped | Result được nhận nhưng không gắn đúng file/project/commit |
| Imported and filtered | Finding có trong nguồn nhưng bị policy/suppression lọc |
| Fully evaluated | Scope và report được xác nhận đầy đủ |

Report thiếu hoặc import lỗi phải được đánh dấu Error/Not evaluated. Không coi zero finding trong dashboard là bằng chứng sạch nếu không biết report đã được nhập đầy đủ.

## 14. Quy trình tái hiện sai khác từng bước

Một quy trình chẩn đoán có thể thực hiện như sau:

1. Chọn một finding cụ thể hoặc một file có sai khác.
2. Ghi repository, branch, commit SHA và trạng thái working tree.
3. Xác định nguồn cảnh báo trong IDE và CI.
4. Ghi analyzer/plugin/runtime version của cả hai.
5. So sánh Quality Profile, rule ID, severity và parameters.
6. So sánh project scope, source roots và exclusions.
7. Kiểm tra build outputs, dependency classpath và generated sources.
8. Kiểm tra baseline, branch context và suppressions.
9. Lưu raw report/log và xác nhận import completeness.
10. Chạy đối chứng trên cùng commit với cấu hình đã biết.
11. Phân loại nguyên nhân và xác định thay đổi cần thiết.
12. Xác minh lại bằng một PR hoặc run mới có metadata đầy đủ.

### Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    A[IDE và CI cho kết quả khác nhau] --> B{Cùng commit và source state?}
    B -- Không --> C[Checkout cùng revision và lưu diff]
    B -- Có --> D{Cùng analyzer/profile/rule params?}
    C --> D
    D -- Không --> E[Đồng bộ version và profile hoặc ghi rõ khác biệt]
    D -- Có --> F{Cùng scope/build/classpath?}
    E --> F
    F -- Không --> G[Đối chiếu module, exclusions và build context]
    F -- Có --> H{Baseline/suppression/cache giống nhau?}
    G --> H
    H -- Không --> I[Kiểm tra baseline, state và cache]
    H -- Có --> J{Raw reports giống nhau?}
    I --> J
    J -- Không --> K[Điều tra engine/runtime hoặc live-vs-full mode]
    J -- Có --> L[Điều tra import, mapping, dedup và UI]
    K --> M[Ghi nguyên nhân và kiểm chứng lại]
    L --> M
~~~

## 15. Ma trận nguyên nhân và biện pháp khắc phục

| Nhóm nguyên nhân | Dấu hiệu | Biện pháp |
|---|---|---|
| Source revision | File local khác commit CI | Checkout đúng SHA hoặc commit thay đổi trước khi so sánh |
| Analyzer version | Rule output thay đổi sau nâng cấp | Pin/synchronize version hoặc đánh giá chênh lệch có chủ đích |
| Quality Profile | Rule active/threshold/severity khác | Đồng bộ profile và parameters |
| Project scope | Số file/module phân tích khác | Sửa project mapping, source roots và exclusions |
| Build context | CI có bytecode/classpath, IDE thiếu | Refresh build model và chạy build prerequisite |
| Runtime/environment | Khác JDK, OS, encoding hoặc path | Chuẩn hóa toolchain và mapping |
| Analysis mode | IDE live inspection, CI full scan | Giải thích phạm vi và kiểm tra rule mode |
| Baseline/branch | Finding new/legacy khác nhau | Đồng bộ branch context và reference |
| Suppression | Finding có trong raw report nhưng bị ẩn | Kiểm tra suppression scope và audit |
| Cache | Kết quả thay đổi khi clean run | Sửa cache key/invalidation |
| Report/import | Raw report có nhưng dashboard thiếu | Sửa schema, importer, path mapping hoặc dedup |
| Quality Gate | Gate fail dù IDE không có issue | Kiểm tra metric, threshold và report completeness |

## 16. Ví dụ: IDE không báo nhưng CI phát hiện lỗi

Một developer mở file PaymentService.java. IDE không cảnh báo về một đường đi có thể dereference giá trị null. Khi push PR, CI báo một finding reliability ở cùng method.

Điều tra cho thấy:

1. IDE đang dùng plugin analyzer cũ hơn CI.
2. CI build project bằng Maven Wrapper và có đầy đủ bytecode.
3. IDE chưa refresh dependency model sau khi một module được thêm vào.
4. Rule sử dụng semantic analysis liên module, không chạy trong live file inspection.

Nhóm xác nhận finding bằng cách checkout đúng commit, refresh Maven project và chạy full analysis local bằng analyzer version tương thích. Finding xuất hiện. Nguyên nhân không phải source thay đổi sau push mà là khác biệt engine/build context và analysis mode.

Biện pháp:

- Đồng bộ analyzer/profile trong IDE nếu plugin hỗ trợ.
- Bổ sung hướng dẫn refresh/build trước full local scan.
- Ghi rõ rule liên module chỉ được xác nhận trong full analysis.
- Giữ CI là nơi thực thi Quality Gate chính thức.

## 17. Ví dụ: IDE báo nhưng CI không có finding

Một developer thấy IDE cảnh báo biến không được sử dụng. CI không có finding tương ứng.

Điều tra:

1. Cảnh báo đến từ inspection tích hợp của IDE, không phải plugin analyzer của tổ chức.
2. Rule đó không nằm trong Quality Profile CI.
3. CI loại test/generated source khỏi scope, còn IDE đang kiểm tra file được mở.
4. Raw report CI không chứa rule ID tương ứng.

Kết luận: hai môi trường đang dùng hai bộ quy tắc và phạm vi khác nhau. Nhóm quyết định giữ inspection local để hỗ trợ style, đồng thời chỉ đưa rule có ý nghĩa cho policy tổ chức vào profile CI. Nếu muốn kết quả nhất quán, cần chọn rule tương đương và xác minh false positive trước khi bật.

## 18. Ví dụ: cùng finding nhưng severity khác

IDE hiển thị một code smell ở mức Major, trong khi CI báo Blocker. Rule ID và vị trí giống nhau.

Nguyên nhân có thể là:

- Severity được override trong Quality Profile CI.
- IDE chưa đồng bộ profile mới.
- CI áp dụng mapping severity theo policy tổ chức.
- Rule parameters khác khiến finding thuộc một nhánh phân loại nghiêm trọng hơn.

Không nên sửa code chỉ để làm mất khác biệt severity trước khi hiểu policy. So sánh rule metadata và profile version, sau đó xác định mức nào là chuẩn. Nếu severity CI là mức dùng cho Quality Gate, thông báo rõ để developer biết tác động khi mở PR.

## 19. IDE và CI dùng connected mode hoặc server profile

Một số nền tảng hỗ trợ chế độ kết nối để IDE nhận rule/profile hoặc trạng thái issue từ server. Chế độ này có thể giảm sai khác nhưng không tự đảm bảo hai kết quả giống hệt.

Kiểm tra:

- IDE kết nối đúng server và project không?
- User có quyền đọc project/profile không?
- Project key có ánh xạ đúng repository/module không?
- Profile được đồng bộ có đúng ngôn ngữ và branch không?
- Analyzer engine trong IDE có cùng version hoặc tương thích không?
- Rule nào được thực thi local, rule nào chỉ có trên server?
- Local issue state có được đồng bộ không?
- Có cache profile cũ hoặc lỗi kết nối không?

Connected mode có thể đồng bộ một phần cấu hình, nhưng IDE vẫn có thể dùng engine hoặc phạm vi khác do giới hạn nền tảng. Hãy dựa vào log và tài liệu version cụ thể, không suy luận từ việc trạng thái connection hiển thị Connected.

## 20. Chọn nguồn kết quả có thẩm quyền

Khi IDE và CI còn khác nhau, tổ chức cần xác định nguồn nào có thẩm quyền cho từng quyết định.

Một chính sách phổ biến:

- IDE là công cụ feedback nhanh và có thể có thêm inspection cá nhân.
- CI là nơi xác nhận kết quả trên revision đã push và thực thi Quality Gate.
- Server quality platform lưu issue history, profile, gate và report theo project.
- Raw report và run metadata là bằng chứng để điều tra.
- Issue tracker quản lý công việc remediation và owner, không thay thế finding evidence.

Điều này không có nghĩa mọi cảnh báo IDE đều có thể bỏ qua. Developer nên kiểm tra warning có liên quan tới rule tổ chức hoặc defect thật không. Tuy nhiên, quyết định merge/release cần dựa trên policy CI đã được công bố và dữ liệu phân tích đầy đủ.

Nếu CI không phân tích đủ module hoặc report bị lỗi, trạng thái phải là Error/Not evaluated theo policy; không được lấy IDE sạch làm bằng chứng thay thế cho một CI run chưa hoàn chỉnh.

## 21. Ghi nhận và báo cáo nguyên nhân sai khác

Khi xử lý xong, tạo một diagnostic record để lần sau không phải điều tra lại từ đầu.

Các trường nên có:

- Incident/diagnostic ID.
- Repository, module, branch và commit SHA.
- File, rule ID và finding identity.
- IDE/plugin/analyzer version.
- CI scanner/plugin/runtime version.
- Quality Profile/Gate version.
- Project scope, source roots và exclusions.
- Build/classpath metadata.
- Baseline và suppression context.
- Raw report/log references.
- Nguyên nhân gốc và bằng chứng xác nhận.
- Cấu hình hoặc code change đã thực hiện.
- Người xác nhận và thời điểm kiểm tra lại.

### Ví dụ diagnostic record

~~~yaml
diagnostic:
  id: IDE-CI-017
  repository: payment-service
  commit: "<commit-sha>"
  symptom: "IDE không báo, CI báo null dereference"
  root_cause:
    - "IDE analyzer version cũ"
    - "IDE thiếu semantic model của module phụ thuộc"
  evidence:
    ide_run: "ide-analysis-<id>"
    ci_run: "ci-analysis-<id>"
    rule_id: "JAVA-NULL-04"
  resolution:
    - "Cập nhật plugin và refresh project model"
    - "Chạy full local analysis trên cùng commit"
  verified: true
~~~

Đây là cấu trúc minh họa. Không đưa source code nhạy cảm, secret hoặc dữ liệu khách hàng vào diagnostic record.

## 22. Ngăn sai khác tái diễn

Sau khi tìm được nguyên nhân, cải thiện quy trình để tránh lặp lại:

- Pin analyzer/plugin version hoặc có lịch cập nhật rõ.
- Đồng bộ Quality Profile và lưu version/snapshot.
- Duy trì một cấu hình project chuẩn trong repository.
- Chuẩn hóa build wrapper, runtime và dependency locking.
- Ghi rõ source roots, exclusions và generated code policy.
- Hướng dẫn developer refresh project model sau khi thay dependency/module.
- Kiểm tra report completeness và import status trong CI.
- Hiển thị analyzer/profile version trong CI log và dashboard.
- Có diagnostic playbook cho các kiểu sai khác phổ biến.
- Thông báo thay đổi rule/profile có ảnh hưởng tới developer.

Không cố ép IDE và CI giống nhau bằng cách tắt rule hoặc loại file trên diện rộng. Mục tiêu là làm rõ khác biệt và đồng bộ những gì cần thiết, đồng thời giữ được vai trò feedback nhanh của IDE và policy đầy đủ của CI.

## 23. Checklist chẩn đoán IDE và CI

### Source và revision

- [ ] IDE và CI đang phân tích cùng repository, branch và commit SHA.
- [ ] Không có unsaved changes hoặc local diff làm thay đổi source.
- [ ] Đã xác định CI dùng head commit hay merge commit.
- [ ] File và module có cùng trạng thái generated/source.

### Toolchain và rule

- [ ] Đã ghi analyzer engine, IDE plugin và CI scanner versions.
- [ ] Đã so sánh Quality Profile, active rules, severity và parameters.
- [ ] Đã xác nhận IDE sync đúng server/project nếu có connected mode.
- [ ] Đã xác định rule có hỗ trợ live analysis hay chỉ full scan.

### Scope và build

- [ ] Source roots, test roots, module scope và exclusions tương đương.
- [ ] Build tool, JDK/runtime và dependency classpath đã được đối chiếu.
- [ ] Generated sources và annotation processors được xử lý đúng.
- [ ] Số file/module analyzed và analysis errors đã được kiểm tra.

### Baseline, cache và report

- [ ] Branch baseline/new-code definition giống hoặc khác biệt đã được giải thích.
- [ ] Suppressions, accepted issues và local inspection settings đã được kiểm tra.
- [ ] Cache key và incremental analysis state được xác minh.
- [ ] Raw report, upload/import status và dedup behavior đã được kiểm tra.
- [ ] Error/Not evaluated không bị diễn giải thành zero finding.

### Kết luận và phòng ngừa

- [ ] Có finding/file cụ thể và bằng chứng tái hiện.
- [ ] Nguyên nhân gốc được phân loại, không chỉ ghi “IDE khác CI”.
- [ ] Đã xác định nguồn kết quả có thẩm quyền cho Quality Gate.
- [ ] Cấu hình sửa đổi có owner và lịch sử.
- [ ] Đã chạy lại trên cùng commit và xác minh kết quả.
- [ ] Diagnostic record hoặc hướng dẫn được cập nhật.

## 24. Nguyên tắc thực hành

- Bắt đầu bằng việc xác nhận cùng source revision và trạng thái working tree.
- Xác định chính xác nguồn inspection trong IDE và analyzer chạy trong CI.
- So sánh version, Quality Profile, rule parameters và project mapping.
- Kiểm tra scope, source roots, exclusions, generated code và module coverage.
- Đối chiếu build outputs, JDK, dependency classpath và environment.
- Phân biệt live inspection với full project analysis.
- Kiểm tra branch baseline, suppression, cache và issue history.
- Đối chiếu raw report với kết quả import/dashboard trước khi kết luận.
- Không coi finding biến mất hoặc report rỗng là đã sửa nếu module không được phân tích đầy đủ.
- Dùng CI để thực thi policy merge/release đã công bố; dùng IDE để hỗ trợ feedback sớm.
- Ghi nguyên nhân gốc và xác minh lại trên cùng commit sau khi sửa.

Kết quả khác nhau giữa IDE và CI thường bắt nguồn từ revision, analyzer/profile, phạm vi, build context, baseline hoặc đường đi của report. Khi thu thập đúng metadata, so sánh cùng commit và lần lượt kiểm tra từng lớp, nhóm có thể xác định chính xác sai khác thay vì tắt rule hoặc loại file để làm hai màn hình giống nhau. Mục tiêu là feedback local đủ nhanh và CI đủ đầy, nhất quán để kết quả Quality Gate có thể tin cậy.
