# Phân bổ quét trước commit, trên pull request, khi build và sau triển khai thử

## 1. Tại sao không chạy mọi công cụ ở mọi bước?

Một pipeline DevSecOps có thể dùng **Semgrep**, **CodeQL** và **OWASP ZAP** để phát hiện điểm yếu trong mã nguồn và hành vi của ứng dụng đang chạy. Tuy nhiên, ba công cụ cần **đầu vào, môi trường và thời gian thực thi khác nhau**:

- **Semgrep** có thể đọc mã nguồn nhanh theo các rule phù hợp, kể cả trước khi có artifact triển khai; một số chế độ/phân tích sâu có yêu cầu bổ sung.
- **CodeQL** phân tích cơ sở dữ liệu mã nguồn được tạo từ quá trình trích xuất, có thể cần **build hoặc cách cấu hình đặc thù cho ngôn ngữ**, và thường phù hợp với môi trường CI được chuẩn hóa.
- **OWASP ZAP** cần **ứng dụng hoặc API đang chạy và reachable** trong scope được cho phép. Việc quét có xác thực còn cần tài khoản/phiên, dữ liệu thử và kế hoạch giới hạn tác động.

Nếu chạy một bài active DAST tốn nhiều thời gian ở **pre-commit**, lập trình viên sẽ phải chờ một môi trường chưa chắc tồn tại. Nếu chỉ chạy SAST khi **release**, nhiều lỗi dễ sửa sẽ được phát hiện quá muộn. Nếu xem ZAP **passive scan** là bằng chứng đã kiểm tra mọi hành vi nguy hiểm, pipeline có thể báo “xanh” dù chưa truy cập những API quan trọng. Vì vậy cần phân bổ kiểm tra theo **độ sớm của phản hồi, chi phí, độ tin cậy, phạm vi và điều kiện sẵn có**.

Bài thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Mục tiêu rộng của module là phân biệt **SAST** (phân tích tĩnh) với **DAST** (kiểm thử động), biết chọn kỹ thuật và công cụ phù hợp, đọc/xác minh phát hiện, xử lý cảnh báo sai, tích hợp kết quả vào quy trình tạo phần mềm. Bài này tập trung vào câu hỏi vận hành: **Nên quét cái gì, ở đâu, khi nào, sâu tới đâu và dùng kết quả để chặn như thế nào?**

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt **pre-commit, pull request, build, staging sau triển khai** theo loại mã/ứng dụng sẵn có.
2. Lập ma trận phân bổ **Semgrep, CodeQL, ZAP** theo trigger, phạm vi, chi phí và năng lực phát hiện.
3. Thiết kế hai lớp **kiểm tra nhanh** và **kiểm tra sâu**, không để kiểm tra nặng cản mọi commit.
4. Phân biệt **diff scan, full scan, baseline, scheduled scan và scan theo release**.
5. Áp dụng security gate theo **finding đã xác minh, độ nghiêm trọng, chính sách và sức khỏe phép quét**, không nhầm “0 alert” với “đã an toàn”.
6. Cấu hình nguyên tắc **quét DAST an toàn**: staging cô lập, danh tính thử, dữ liệu tổng hợp, giới hạn request, không gửi mail/thanh toán thật.
7. Bảo vệ **secret, token, báo cáo SARIF/JSON, log và evidence**, phân quyền job/runners.
8. Xác định owner, tiêu chí hoàn thành, chiến lược regression và số đo hiệu quả để cải tiến pipeline.

**An toàn:** ví dụ và cấu hình chỉ dùng **repository/ứng dụng lab được phép**. Không chủ động chạy ZAP active scan trên production, hệ thống bên thứ ba hoặc endpoint tạo thanh toán/xóa dữ liệu/gửi email thật. Các đoạn pipeline mô tả phải được đối chiếu với phiên bản công cụ và chính sách cụ thể trước khi dùng.

## 2. Bốn điểm chặn và những gì đã có ở mỗi điểm

~~~mermaid
flowchart LR
    A["Máy lập trình viên: trước commit"] --> B["Pull request: kiểm tra thay đổi"]
    B --> C["Build CI: compile, test, package"]
    C --> D["Deploy staging: API đang chạy"]
    D --> E["Triage / release decision"]
    A -. "Semgrep rule chọn lọc" .-> A
    B -. "Semgrep + CodeQL tùy mô hình build" .-> B
    C -. "CodeQL/full SAST + artifact tests" .-> C
    D -. "ZAP passive/active trong scope" .-> D
~~~

### 2.1. Điều kiện đầu vào

| Thời điểm | Đầu vào có sẵn | Kiểm tra nên ưu tiên | Không nên giả định |
| --- | --- | --- | --- |
| **Trước commit** | File vừa sửa, working tree, môi trường developer | Rule SAST nhẹ/chọn lọc, lint bảo mật, kiểm tra bí mật lộ nếu được tổ chức trang bị | Có CI secret, database đầy đủ, ứng dụng staging hoặc quyền active DAST |
| **Pull request (PR)** | Diff, commit, nhánh nền, runner CI, phụ thuộc tùy cấu hình | SAST nhanh trên thay đổi, analysis cần build khi đủ hạ tầng, test authz/unit, security review | Chỉ diff scan đã bao phủ mọi path qua code cũ |
| **Khi build** | Source nguyên bản, dependency resolution, build logs, binaries/images | Full SAST/CodeQL extraction, unit/integration security tests, verify config/artifact | Build thành công nghĩa có thể truy cập API để DAST |
| **Sau triển khai thử** | Artifact ứng dụng đang chạy, API contract, tài khoản và fixture test | ZAP baseline/passive, DAST có xác thực, active scan có giới hạn và manual verification | Toàn bộ target, role, tenant, endpoint hoặc side effect đã được bao phủ |

Tên “khi build” không nhất thiết đồng nghĩa **sau PR** về mặt thời gian: nhiều đội thực hiện build trên PR và build lại trước release. Một job CodeQL có thể chạy **ngay trong workflow PR** nếu có compilation/extraction cần thiết. Phân bổ đúng dựa trên **điều kiện kỹ thuật và nhu cầu phản hồi**, không áp một trình tự cứng cho mọi tổ chức.

### 2.2. Hai trục quan trọng

- **Shift left:** phát hiện sớm những lỗi có thể nhìn thấy từ source/config; tăng tính dễ sửa và giảm vòng feedback.
- **Runtime verification:** chứng minh hành vi ở môi trường chạy thật với phiên, tenant, gateway, TLS và trạng thái nghiệp vụ.

Không phải “càng trái càng tốt” trong mọi trường hợp. Một lỗ hổng **BOLA** ở API phụ thuộc dữ liệu và tài khoản A/B có thể chỉ chứng minh tốt bằng integration hoặc DAST staging; một cấu hình **trust-all TLS client** có thể được phát hiện trước commit mà không cần khởi động server.

## 3. Ma trận phân bổ quét theo mục tiêu

| Loại kiểm tra | Pre-commit | Pull request | Build CI | Staging sau deploy |
| --- | --- | --- | --- | --- |
| Semgrep rules nhanh, nguồn thay đổi | **Ưu tiên** | **Bắt buộc theo policy** | Có thể chạy lại | Chỉ khi phục vụ phân tích |
| Semgrep full repository/ruleset lớn | Tránh nếu nặng | Chạy theo tài nguyên và baseline | **Ưu tiên** hoặc nightly | Không bắt buộc |
| CodeQL analysis/dataflow | Thường không thích hợp nếu build nặng | **Có thể chạy** khi setup bảo đảm | **Rất phù hợp** | Không dùng thay DAST |
| Unit tests kiểm tra input/guards | Có thể chọn lọc | **Ưu tiên** | **Bắt buộc theo kế hoạch** | Regression tùy ứng dụng |
| Static config/secrets checks | Nhẹ, rất sớm | Đủ phạm vi | Trên artifact/deploy config | Kiểm chứng runtime khi cần |
| ZAP passive/baseline | Không phù hợp nếu không có app | Chỉ với ephemeral preview an toàn | Không phù hợp khi app chưa chạy | **Ưu tiên** |
| ZAP active scan | **Không nên chạy** | Chỉ trong preview sandbox riêng, đã cấp quyền | Không chạy trên build output tĩnh | **Chạy chọn lọc, có kiểm soát** |
| Authenticated API negative tests | Không có data thì không | Integration nếu có test IdP | Integration sandbox | **Ưu tiên**, theo account/role |
| Deep/manual business logic review | Code review tại chỗ | Security review nếu thay đổi nhạy cảm | Integration hỗ trợ | DAST/manual test theo kịch bản |
| Full scheduled security scan | Không | Có thể là branch policy | **Nightly/weekly** theo chính sách | **Nightly/pre-release** trong môi trường phù hợp |

Ma trận là **hướng dẫn phân bổ**, không phải quy tắc bắt buộc của Semgrep/CodeQL/ZAP. Những bộ scan cần nhiều tài nguyên có thể chạy song song khi nhóm có runner/caching. Không gộp mọi kiểm tra vào một job chỉ vì muốn có một dấu “Security Passed”.

## 4. Nguyên tắc quyết định quét gì ở đâu

### 4.1. Sáu câu hỏi thiết kế

Đối với mỗi loại rule/phép kiểm tra, hãy trả lời:

1. **Đầu vào:** cần source, compiled program, dependency graph, container image hay URL runtime?
2. **Độ trễ:** thời gian phản hồi mục tiêu ở local hook, PR và release là bao nhiêu?
3. **Phạm vi:** changed lines, full module, monorepo, API operation, roles/tenant hay mọi asset?
4. **Bằng chứng:** rule match, taint trace, response, browser execution, side effect hay policy verification?
5. **Tác động:** phép kiểm tra chỉ đọc hay có thể ghi/xóa, gọi webhook, đổi token hoặc tạo dữ liệu?
6. **Quyết định:** thất bại của rule nào chặn PR, làm nhiệm vụ triage, hay chỉ báo cáo?

Một rule không có chi phí lớn và không cần môi trường chạy nên được đẩy sớm. Một test cần DB seeded/IdP riêng hoặc tài khoản moderator nên ở **integration/staging** với fixture được quản lý.

### 4.2. Đừng đánh đồng độ rộng và độ sâu

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Diff SAST** | Nhanh, tập trung lỗi vừa xuất hiện | Có thể bỏ path cũ bị làm reachable qua thay đổi mới |
| **Full SAST** | Nhìn toàn repository hoặc module đã chọn | Tốn thời gian, có thể nhiều findings cũ |
| **CodeQL path analysis** | Có đường source→sink theo mô hình | Phụ thuộc database extraction và thư viện/framework được model |
| **ZAP passive** | Ít thay đổi trạng thái vì phân tích traffic đã có | Không tự chứng minh lỗi cần payload/đăng nhập/workflow |
| **ZAP active** | Có thể gửi request kiểm tra hành vi | Có nguy cơ side effect, cần scope, quota và cleanup |
| **Targeted manual test** | Xác minh logic nghiệp vụ, object/tenant rõ | Tốn công và có giới hạn tính lặp |

Không dùng **số cảnh báo** làm thước đo duy nhất. Một scan chạy 20 giây và báo 0 alerts trên route anonymous có thể kém hữu ích hơn một integration test 5 giây xác nhận **user B không đọc order A**.

## 5. Trước commit: kiểm tra nhẹ, phản hồi ngay tại máy lập trình viên

**Pre-commit** là bước trước khi tạo commit ở môi trường local hoặc qua một git hook. Nó phù hợp để báo sớm những mẫu code nguy hiểm **dễ xác định, nhanh và có tỷ lệ nhiễu chấp nhận được**. Mục tiêu là hỗ trợ lập trình viên sửa trước khi mở PR, không tạo một pipeline security đầy đủ trên từng máy cá nhân.

### 5.1. Những việc nên làm

- Chạy **Semgrep** với rules đã duyệt cho ngôn ngữ/project, ưu tiên nhóm lỗi có tín hiệu rõ như nguy cơ **hard-coded credential, command execution không kiểm soát, disabled TLS verification, unsafe deserialization** khi rule phù hợp.
- Chạy linters/config checks nhẹ và **test đơn vị đã chọn** nếu thời gian đáp ứng chấp nhận được.
- Duy trì danh sách **rule ID, version/pin và ignore policy** nhất quán giữa developer và CI.
- Có hướng dẫn developer hiểu **rule message, affected code và cách sửa**, không chỉ một exit code.
- Không buộc pre-commit phụ thuộc **IdP staging, ZAP proxy, internet công ty hoặc token production**.

### 5.2. Những việc không nên làm

- Không tự khởi động **active DAST** đến một host chung mỗi khi developer commit.
- Không yêu cầu **CodeQL full extraction** ở mọi commit nếu project cần build rất lớn và máy không đủ tài nguyên.
- Không chèn **credential staging/production** vào git hooks hoặc config developer.
- Không đưa mọi warning heuristic thành lỗi chặn không có waiver/reviewer; dễ tạo thói quen **tắt hook** để làm việc.
- Không coi việc người dùng có thể **bypass hook local** là lỗ hổng trong quy trình: **CI server-side vẫn phải enforce** các policy bắt buộc.

### 5.3. Ví dụ lệnh Semgrep local trên mã lab

Giả sử team đã có **bộ rule cục bộ được kiểm duyệt** trong thư mục cấu hình của project, ví dụ **security-rules/**. Lệnh minh họa:

~~~bash
semgrep scan --config security-rules/ .
~~~

Đây là **ví dụ cú pháp tổng quát**, không khẳng định thư mục security-rules/ tồn tại trong module thực hoặc cấu hình đủ cho mọi phiên bản. Kiểm tra phiên bản Semgrep, ngôn ngữ, quy tắc ignore và yêu cầu kết nối của config trước khi đưa vào hook. Có thể dùng script wrapper để chỉ quét file staged/changed theo cơ chế hỗ trợ của tool và repository, nhưng phải xử lý các tình huống **rename, delete, space trong path và staged vs working tree**.

### 5.4. Kiểm tra trên staged content hay working tree?

**Git pre-commit hook** được kích hoạt trước khi tạo commit, nhưng một scanner đọc **working tree** có thể thấy nội dung **chưa được git add**, khác với staged snapshot sẽ được commit. Điều này có thể gây:

- Báo finding ở nội dung không nằm trong commit.
- Bỏ lỡ finding ở phiên bản staged đã thay đổi nhưng file working tree khác.
- Kết quả không tái lập giữa developer và CI.

Nếu security gate phụ thuộc **đúng nội dung được commit**, hãy dùng cơ chế hook/scanner hỗ trợ staged files hoặc tạo snapshot/index checkout tạm trong quy trình tin cậy. **Không ghi đè, tự stash hoặc reset thay đổi của người dùng** một cách âm thầm. CI vẫn phải chạy trên commit thực tế.

### 5.5. Một mẫu quy tắc định tính cho pre-commit

| Phát hiện | Xử lý local gợi ý | Lưu ý |
| --- | --- | --- |
| Key/token có hình dạng secret được đưa vào source | Cảnh báo/chặn theo policy, xác minh và rotate nếu là secret thật | Secret scan là lớp bổ trợ, không thay SAST |
| Bật verify=False trong HTTPS client production | Chặn hoặc yêu cầu reviewer | Xem trường hợp test-only, custom trust bundles |
| Rule Semgrep Low-confidence về SQL sink custom | Cảnh báo và tạo việc triage trong PR | Không ép dev sửa giả thuyết chưa xác minh ngay |
| Test hoặc parser không chạy do thiếu môi trường | Hiển thị setup failure, không khẳng định sạch | Tài liệu onboarding và CI backstop |

### 5.6. Đầu ra tốt của pre-commit

Một thông báo nên trả lời:

~~~text
Rule: training.tls-client-verify-disabled
File: src/main/java/lab/ApiClient.java
Location: method createClient()
Why: TLS hostname/certificate verification may be bypassed.
Suggested action: use approved trust manager and hostname verifier.
Status: review required; not proof of exploit.
Docs: internal rule guidance
~~~

**Pre-commit là điểm phản hồi, không phải ranh giới tin cậy cuối**. Sau khi commit, CI phải xác minh rules bắt buộc trên nguồn đã ghi trong version control.

## 6. Pull request: ưu tiên những thay đổi mới và rủi ro do thay đổi làm phát sinh

PR là nơi hợp lý để **comment findings, chạy unit/integration tests và chặn merge theo chính sách**. Đây cũng là nơi review code biết **vì sao logic bị thay đổi**, khác với báo cáo full scan không có ngữ cảnh diff.

### 6.1. Checklist cho PR security scan

| Nội dung | Mục tiêu |
| --- | --- |
| Commit SHA và base ref | Xác định chính xác diff được kiểm |
| Language/module inventory | Không bỏ file hoặc module mới |
| Semgrep ruleset đã pin version | Kết quả ổn định và audit được |
| CodeQL analysis khi cần | Bổ sung dataflow/semantic analysis |
| Unit tests cho validation/authorization | Chứng minh guard mới không bị phá |
| Baseline chính sách | Phân biệt issue có sẵn với issue do PR thêm |
| Changed paths và dependent modules | Tránh bỏ path cũ bị thay đổi gián tiếp |
| Scanner exit/diagnostics | Không “xanh” khi tool lỗi |
| Review/suppression có owner | Không bỏ qua finding chỉ vì nhiều cảnh báo |

### 6.2. Phân biệt changed-lines scan và changed-behavior scan

Ví dụ PR thay đổi code:

~~~java
// Trước thay đổi: API không gọi hàm này với input bên ngoài.
String value = internalConstant;
queryService.search(value);

// Sau thay đổi: request input đi vào hàm cũ.
String value = request.getParameter("q");
queryService.search(value);
~~~

**Sink SQL yếu** có thể nằm trong file không đổi, trong khi PR chỉ thêm **source mới ở controller**. Một bộ lọc findings **chỉ trên dòng mới** có thể không báo vấn đề ở sink cũ, dù PR đã làm một đường source→sink mới reachable. Vì vậy:

1. Quét diff để trả phản hồi nhanh.
2. Chạy **dataflow/full analysis** phù hợp cho module bị ảnh hưởng.
3. Review **dependency paths và public entry points mới**, không chỉ dòng thay đổi.
4. Nếu PR sửa library dùng chung, kiểm tra mọi consumer quan trọng theo inventory.

### 6.3. Baseline giúp quản trị nợ nhưng không được che lỗi mới

Một dự án có thể có 100 findings lịch sử. Chính sách “chặn mọi High trước khi merge” ngay lập tức có thể không thực tế nếu chưa triage. Một cách triển khai:

- Giữ **baseline có owner và thời điểm**, ghi rõ findings cũ và trạng thái/ngoại lệ.
- PR gate ưu tiên **finding mới hoặc biến nặng**, với quy tắc cho bề mặt rủi ro cao.
- Có **backlog xử lý findings lịch sử** và scheduled full scans để chúng không tồn tại vĩnh viễn.
- Khi rule engine đổi và thêm nhiều alerts, phân biệt **thay đổi coverage/rules** với code regression.
- Baseline không miễn trách nhiệm khi **asset exposure thay đổi** hoặc issue cũ trở nên reachable.

**Không mặc định “đã tồn tại từ trước” nghĩa an toàn**. Một PR mở API ra internet có thể làm một vấn đề cũ tăng tác động, dù dòng lỗi không đổi.

## 7. Pull request: tổ chức Semgrep và CodeQL để bổ sung cho nhau

### 7.1. Semgrep trên PR

Một PR SAST job nên:

1. Xác nhận **checkout đúng commit và branch/base** của PR.
2. Nạp **ruleset được review**, có version/lock và chính sách nâng cấp.
3. Quét changed files hoặc module tùy kích thước; giữ **chính sách full scan định kỳ**.
4. Thu **rule ID, file, line, message, severity và scan status**.
5. So với baseline theo fingerprint/semantic location khi được hỗ trợ.
6. Đưa **finding mới quan trọng** tới triage, không tự gán confirmed.
7. Lưu artifact **đã kiểm soát quyền**, tránh xuất source/secret bừa bãi.

Ví dụ lệnh trên nguồn CI lab:

~~~bash
semgrep scan --config security-rules/ --json --output semgrep-results.json .
~~~

Đây là **lệnh minh họa khi đã có ruleset local phù hợp**. Nó không mặc định quét diff hoặc liên kết PR comments; việc xác định **new findings** có thể cần nền tảng Semgrep/CI logic riêng. Quy trình phải kiểm tra **exit code, diagnostics, những file bị skip** và khả năng parse, thay vì chỉ đếm phần tử trong JSON.

### 7.2. CodeQL trên PR hoặc build

**CodeQL** có thể cần môi trường trích xuất/code database khác nhau giữa ngôn ngữ:

- Một số ngôn ngữ có thể phân tích theo đường **không yêu cầu build thủ công** trong điều kiện hỗ trợ.
- Với **Java/Kotlin, C/C++ và những dự án compile**, quy trình trích xuất/build cần phù hợp mode/language/tool version; thiếu dependencies hoặc build sai có thể làm coverage kém.
- Với **monorepo**, một CodeQL database/job có thể chỉ bao phủ một phần project nếu build command không đúng.
- Truy vấn **dataflow** có thể làm lộ path từ source mới đến sink cũ, bổ sung tín hiệu cho diff Semgrep.

Không có quy tắc “CodeQL chỉ được chạy sau khi build xong” cho mọi ngôn ngữ. Điều cốt lõi là **analysis có input đúng và build/trích xuất đủ**. Nếu runner và timing cho phép, chạy ngay trong PR; nếu nặng, đặt ở CI build/nightly và định nghĩa rõ **gate nào chặn merge/release**.

### 7.3. Sơ đồ quyết định chạy phân tích sâu trong PR

~~~mermaid
flowchart TD
    A["PR được mở/cập nhật"] --> B["Quét nhanh Semgrep + unit security tests"]
    B --> C{"PR chạm authn/authz/input parser/query/crypto?"}
    C -->|Có| D["Ưu tiên dataflow/full module analysis"]
    C -->|Không| E["Quét theo policy + nightly full scan"]
    D --> F{"CodeQL extraction đủ và runner sẵn?"}
    F -->|Có| G["CodeQL analysis trong PR"]
    F -->|Không| H["Analysis ở build CI + policy hold nếu bắt buộc"]
    E --> I["Triage new findings và scan health"]
    G --> I
    H --> I
~~~

**Đây là sơ đồ thiết kế**, không phải phép phân loại tự động được bảo đảm. Nếu PR làm thay đổi **dependency, IAM policy, gateway routing hoặc shared library**, rủi ro có thể lan qua module khác dù không có từ khóa “auth” trong tên file.

### 7.4. Không tự đổi mức tin cậy thành trạng thái xác minh

| Trường | Công dụng | Không được suy ra |
| --- | --- | --- |
| Semgrep rule severity | Mức rule/nhãn báo cáo | Lỗ hổng đã bị khai thác |
| CodeQL precision | Độ chính xác kỳ vọng của query | Đường path reachable trong runtime |
| ZAP Risk/Confidence | Mức rule alert và độ tin cậy theo plugin | Tự tương đương severity nghiệp vụ/TP |
| Verification status nội bộ | Đã review/đối chứng/kiểm chứng tới đâu | Fix đã deploy |
| CI gate outcome | Quyết định theo policy tại build | Cam kết toàn bộ ứng dụng không có lỗ hổng |

Một alert **High severity, Low confidence** có thể cần **triage sớm** ở vùng nhạy cảm; không được báo là **confirmed exploit**. Một finding đã confirmed ở source cũng cần kiểm tra **artifact deploy và regression** trước khi đóng.

## 8. PR security tests: kiểm tra chức năng bảo mật gần source

Không phải mọi lỗ hổng được phát hiện tốt nhất bởi một scanner. **Unit/integration security tests** có thể chạy trong CI ngay trên PR, miễn có fixture phù hợp.

### 8.1. Nên thử ở PR những gì?

| Kiểm soát | Test tương ứng | Vì sao chạy sớm? |
| --- | --- | --- |
| Input validation | Giá trị hợp lệ/bị từ chối theo schema | Nhanh, ít phụ thuộc |
| Output encoding | HTML/JSON/URL context unit tests | Phát hiện regression trước browser |
| Authorization guard | User thiếu scope/role bị chặn | Dễ điều khiển principal giả |
| Object-level policy | A đọc A, B không đọc A | Cần test DB fixture nhưng tương đối rẻ |
| Token validation | Wrong issuer/audience/exp/nbf fixture | Tốt khi có test issuer/certificate riêng |
| Secure HTTP client | Cert sai CA/hostname bị từ chối | Lab TLS server không cần production |
| Query parameterization | Input được bind như data, không ghép SQL syntax | Có thể chứng minh ở repository test |
| Headers/cookie config | Bảo đảm contract header theo profile | Bổ trợ DAST staging |

### 8.2. Không đẩy test tạo side effect thật vào PR

Ví dụ test một endpoint **POST /payments** hoặc **DELETE /users** phải sử dụng **service mock/test doubles, database riêng, fake event sink** hoặc sandbox chính thức được owner chấp thuận. Không tự cấu hình PR của người ngoài gửi request đến billing/email service đang hoạt động. Phải có **cleanup, idempotency, quota và quyền tài khoản test**.

### 8.3. Ví dụ policy test BOLA ở integration

~~~python
# Pseudocode pytest minh họa: chỉ chạy với API lab và dữ liệu tổng hợp.
def test_user_b_cannot_read_user_a_order(api_lab, token_a, token_b):
    order_a = api_lab.create_synthetic_order(owner="user-a-lab")
    try:
        own = api_lab.get_order(order_a.id, token=token_a)
        assert own.status_code == 200
        assert own.json()["id"] == order_a.id

        other = api_lab.get_order(order_a.id, token=token_b)
        assert other.status_code in (403, 404)
        assert "synthetic-private-field-a" not in other.text
    finally:
        api_lab.delete_synthetic_fixture(order_a.id)
~~~

Các đối tượng **api_lab, token_a/token_b** được test harness/IdP lab cung cấp; đoạn này **không chạy độc lập**. Khẳng định **403/404** phụ thuộc API contract; phần quan trọng là **không lộ dữ liệu riêng và không có side effect trái quyền**. Test phải xác nhận token B hợp lệ và fixture tồn tại, nếu không một 401 do token hết hạn không chứng minh object authorization.

## 9. Build CI: nơi có dependency graph, compiled code và artifact

Ở bước build, runner có thể **checkout commit đã được duyệt, resolve dependencies, chạy compile/test và tạo JAR/image**. Vì có nhiều thông tin hơn pre-commit, bước này thích hợp cho **full/static/dataflow analysis** và kiểm tra security regression gắn với đúng artifact.

### 9.1. Những nhiệm vụ nên có

- **Full Semgrep** hoặc các rules quan trọng trên toàn phạm vi module đã xác định.
- **CodeQL database creation/extraction + analysis** khi project/language yêu cầu.
- **Unit/integration security tests** chạy cùng môi trường dependency được khóa.
- **Phân tích dependency và SBOM** nếu pipeline quản trị phần mềm có công cụ phù hợp; đây là lớp bổ trợ, không thay SAST/DAST.
- **Kiểm tra cấu hình build/deploy** như debug profile, feature flags, HTTP/TLS verification, secrets exposure.
- **Lưu provenance**: commit SHA, artifact/image digest, tool/rule/query versions, dependency manifest.
- **Tách artifact sản phẩm** và artifact scanner/report; không đóng gói secret test vào release image.

### 9.2. Build “xanh” không đủ để khẳng định SAST đầy đủ

Một CodeQL job có thể exit 0 nhưng không phân tích đủ module nếu:

- Dự án Java build thành công chỉ một submodule, thiếu service chứa API.
- Monorepo có source ở thư mục chưa được include.
- Build dùng profile khác đường production.
- Database extraction cảnh báo không có file hoặc thiếu compiled units.
- Ngôn ngữ và plugin query không tương thích phiên bản.
- CI skip job khi có cache/hook condition không đúng.

Do đó, scan health cần xét **các file/module/languages đã phân tích**, không chỉ **lệnh cuối thành công**.

### 9.3. Phân biệt artifact build và deployment

Một Docker image chứa application code **không tự nhận request HTTP** cho tới khi chạy cùng env, network, secrets và backing services. Cần phân biệt:

~~~text
Source commit
   ↓
SAST / CodeQL / tests
   ↓
Build artifact (jar / image)
   ↓
Sign/registry/provenance nếu quy trình yêu cầu
   ↓
Deploy ephemeral/staging
   ↓
Runtime API/DAST với config thực được thử
~~~

Các biến môi trường **issuer/audience, auth modes, CSP, gateway route, database permissions** có thể thay đổi hành vi sau deploy dù source không đổi. DAST staging cần gắn với **image digest và deployment configuration** cụ thể.

### 9.4. Bảng khác biệt của các phương án chạy CodeQL

| Phương án | Ưu điểm | Cần chú ý |
| --- | --- | --- |
| Chạy trên mỗi PR | Phản hồi sớm, phù hợp merge gate | Build có thể tốn nhiều thời gian, cần runner chuẩn |
| Chạy trong build sau merge | Phân tích artifact hoàn chỉnh | Vấn đề được phát hiện sau merge; phải có release gate |
| Chạy nightly/weekly | Dùng query packs sâu hơn với quota rõ | Findings xuất hiện muộn; cần SLA và owner |
| Chạy theo release candidate | Bám đúng build trước phát hành | Không thay các kiểm tra liên tục trước đó |

Giải pháp thường là **hai tầng**: kiểm tra đủ nhanh ở PR, kết hợp phân tích sâu hoặc full ở build và theo lịch. Không có một lịch duy nhất áp dụng cho mọi ngôn ngữ và quy mô repository.

## 10. Liên hệ kết quả quét với artifact bất biến

Nếu Semgrep chạy ở **commit A**, CodeQL ở **commit B**, còn ZAP chạy trên image build từ **commit C**, triage có thể nối nhầm evidence:

~~~text
SAST source commit:          a1b2c3
CodeQL source commit:        d4e5f6
Staging image source commit: g7h8i9
~~~

Khi các phiên bản không khớp, phải ghi rõ bằng chứng chỉ liên quan tới bản nào. Quy trình lý tưởng:

1. Gắn **source commit SHA** vào artifact build.
2. Ghi **image digest** (khác tag có thể trỏ tới artifact mới).
3. Ghi **dependency lockfile/build profile** và security configuration version.
4. Triển khai artifact đã build, không rebuild âm thầm từ source khác.
5. Dùng **deployment ID** để ZAP test đúng revision.
6. Đính **scan ID, thời điểm, target và role** vào report.
7. Triage finding với **source path, runtime route, asset** của cùng hoặc các build đã ghi rõ.

Một rule biến mất khỏi lần quét source commit mới **không chứng minh staging đã sửa**, nếu image đang chạy vẫn là phiên bản cũ.

## 11. Sau triển khai thử: điều kiện để DAST có ý nghĩa

**DAST** quan sát ứng dụng **đang chạy** qua HTTP/API/browser hoặc giao thức liên quan. Với **ZAP**, bước staging chỉ nên bắt đầu khi:

- Ứng dụng lab/staging reachable ở **host/path/port được cấp phép**.
- Dịch vụ phụ trợ, database fixture, test IdP, DNS/TLS và gateway sẵn sàng.
- Tài khoản test đủ **role, scope, tenant** cho các operation được chọn.
- Không có dữ liệu người dùng thật hoặc hệ thống tác động thật trong phạm vi test.
- Có **API specification/route inventory** và xác định endpoint nào chỉ đọc, endpoint nào ghi.
- Có **rate limits, concurrency caps, timeout, stop conditions và cleanup**.
- Có **egress allowlist** để không đi theo redirect hoặc URL ngoài quyền.
- Có phương án báo **SCAN_FAILURE/PARTIAL** khi authentication hoặc fixture bị lỗi.

### 11.1. Ba cấp độ kiểm tra động

| Cấp | Phương pháp | Công dụng | Ràng buộc |
| --- | --- | --- | --- |
| **D0 — Health/API discovery** | Kiểm tra đúng build, routes, identity và read-only fixture | Bảo đảm scanner có thể thấy chức năng | Không ghi pass an toàn từ health status |
| **D1 — Passive/baseline ZAP** | Proxy/nhập API, quan sát requests và passive alerts | Header, cookie, một số cấu hình/chỉ dấu | Không chứng minh injection hoặc object auth đầy đủ |
| **D2 — Targeted active/logic tests** | ZAP active rules đã duyệt và API test client với fixture | Kiểm tra hành vi injection, auth/authorization | Cần sandbox, quota, side-effect protection, cleanup |

Các nhãn **D0–D2 là quy ước minh họa của bài**, không phải thang chuẩn của ZAP. Một team có thể chạy ZAP baseline ở PR preview nếu môi trường cô lập đã được tạo; không bắt buộc đợi đến một staging lâu dài.

### 11.2. Tại sao phải preflight authentication trước ZAP?

Giả sử ZAP import 120 operations từ OpenAPI nhưng test token đã hết hạn. Scanner gửi 500 requests và nhận chủ yếu **401**. Không có alert SQLi/XSS không có nghĩa API an toàn: nhiều route protected **chưa vào logic nghiệp vụ**.

Vì vậy cần một **positive baseline**:

~~~text
Environment: isolated-staging
Deployment ID: release-candidate-lab-17
Identity: support-user-lab
Token scope: reports:read
Operation: GET /lab/reports/fixture-1
Expected: response chứa đúng report synthetic đã cấp quyền
Observed: đúng subject/tenant và fixture
Authentication preflight: PASS
~~~

Sau đó mới chạy negative tests với role/token khác. Nếu preflight thất bại, status phải là **AUTH_SETUP_FAIL** hoặc **BLOCKED**, không ghi “0 vulnerabilities”.

### 11.3. Khởi tạo dữ liệu thử và dọn dẹp

Một kế hoạch test nên có:

~~~text
scan_id: sast-dast-staging-lab-2026-12
environment: isolated-staging
owned_test_accounts: user-a-lab, user-b-lab, admin-lab
synthetic_records: order-a-1, order-b-1, comment-1
allowed_hosts: api.staging.lab.example.test
allow_write_endpoints: only /lab/fixtures with fake dependencies
blocked_actions: payment, real email, deletion of shared data
request_budget: defined by environment owner
cleanup: revoke lab sessions, remove fixtures, verify queue/index/cache
report: redacted logs and test outcomes
~~~

Đây là **kế hoạch giả định**, không phải cấu hình công cụ. Thực hiện cleanup bằng API fixture được phê duyệt, không dùng lệnh xóa dữ liệu thật hoặc cố bypass quyền để dọn sạch.

## 12. ZAP baseline, passive và active: triển khai đúng nghĩa

### 12.1. Passive/baseline là khởi đầu, không phải kết luận toàn diện

**ZAP passive scanner** quan sát thông điệp HTTP đã được tạo; nó có thể tìm dấu hiệu như cookie attributes, thiếu một số security headers hoặc thông tin nhạy cảm trong response theo plugin. Nếu proxy/browser không truy cập endpoint hoặc không đăng nhập đúng, **passive scan không nhìn thấy traffic tương ứng**.

Một lệnh/automation dạng baseline có thể:

1. Tải API contract hoặc crawl các route chỉ đọc theo phạm vi.
2. Gửi request qua ZAP/proxy với danh tính test được cấp.
3. Thu passive alerts với **rule/plugin ID, risk, confidence, evidence**.
4. So response/HTTP status với expected behavior để xác nhận **coverage**.
5. Lưu báo cáo có xử lý secret.

**Không coi mọi passive warning là confirmed vulnerability**. Một cookie thiếu Secure có thể không phải session cookie; một header thiếu có thể được thêm ở edge khác, và scanner cần xem đúng response chính xác.

### 12.2. Active scan chỉ cho những endpoint được duyệt

**Active scanning** gửi request biến thể và có thể gây side effect, kể cả khi giao thức HTTP là GET nếu API thiết kế sai. Trước khi bật:

- Có **URL/operation allowlist**, không chỉ domain wildcard.
- Có **policy các plugin/rules** được phép, chặn nhóm test tác động mạnh.
- Có **test fixtures**, account riêng và hồi phục trạng thái.
- Có **fake mail/payment/webhook/event sinks**; không tác động bên ngoài.
- Giới hạn **request rate, concurrency, max duration và error thresholds**.
- Không tự theo redirect ra IdP/partner ngoài scope.
- Có owner giám sát và **stop conditions** khi 5xx/latency tăng hoặc dữ liệu lạ xuất hiện.

Một active scan thất bại do **403 từ WAF** hoặc session bị mất không chứng minh API đã chặn được mọi payload; cần triage **WAF/identity/role/coverage**.

### 12.3. Phân biệt ZAP với script logic nghiệp vụ

ZAP hữu ích cho nhiều rule HTTP, nhưng không tự biết:

- Object **order-1** thuộc user A hay user B.
- Scope OAuth nào cấp quyền cho action write.
- Tình trạng business workflow như “chỉ duyệt đơn chưa hủy”.
- Email/webhook nào được phép gửi trong lab.
- GraphQL field nào cần quyền cao hơn cùng một POST /graphql.
- WebSocket subscription nào là private.

Vì vậy dùng **API integration/negative tests** với fixture A/B, roles và dữ liệu được phép cùng với ZAP. Không để số ZAP alerts quyết định toàn bộ coverage của business-logic testing.

## 13. Phân biệt loại trigger: commit, PR, merge, lịch và phát hành

Các job security không nên chỉ có một trigger “mỗi lần push” nếu chi phí và ràng buộc khác nhau.

| Trigger | Công việc phù hợp | Thận trọng |
| --- | --- | --- |
| **Local pre-commit** | Semgrep nhanh, lint, tests chọn lọc | Hooks có thể bị bỏ qua; không để secret quan trọng ở local |
| **PR opened/updated** | SAST diff/full theo policy, CodeQL nếu phù hợp, unit integration tests | PR từ fork có trust boundary riêng |
| **PR merged/main branch** | Full scan/tracking baseline, build artifact, cập nhật finding backlog | Không được triển khai lỗi nghiêm trọng bỏ qua release gate |
| **Release candidate/build artifact** | CodeQL/full static/config checks với provenance, test artifact | Phân biệt source vừa đổi và image đang thử |
| **Deploy preview/staging** | ZAP baseline/passive, API auth/role tests, targeted active scan | Phải có allowlist và test environment riêng |
| **Nightly/weekly** | Full scans sâu, tăng coverage, phân tích rules mới và remediation regression | Phân biệt findings do code, rules hoặc environment đổi |
| **Manual security review** | Business-logic, route nhạy cảm, auth design, triage khó | Hạn chế scope/tác động, lưu evidence và owner |

### 13.1. Những tình huống cần tăng mức quét

Không nhất thiết mọi PR đều cần cùng chi phí. Có thể tăng coverage khi:

- Thay đổi **authn/authz**, token issuer/audience, session hoặc key/trust store.
- Thay đổi **input parser**, serializer, file upload, SQL/ORM/NoSQL query builder.
- Thay đổi **routing, GraphQL resolver, WebSocket handler, API gateway**.
- Thay đổi **admin function, tenant boundary, object ownership, billing/email workflows**.
- Thay đổi **shared libraries**, chính sách dependency hoặc image base.
- Thay đổi **framework version, rule pack, security configuration, ingress/TLS**.
- Có **incident, finding confirmed mới hoặc regression** ở một module liên quan.

Lưu ý: “không thấy file nhạy cảm được thay đổi” không đủ để chứng minh rủi ro thấp. Một thay đổi nhỏ trong route config có thể mở đường vào sink cũ. Trigger nâng mức quét cần được ghi và kiểm thử.

### 13.2. Nightly full scan không được dùng làm lý do bỏ PR gates

Nightly giúp chạy checks sâu nhưng có một khoảng trễ. Nếu tổ chức yêu cầu **không merge code gây lỗ hổng xác định**, PR vẫn cần một tập kiểm tra tối thiểu. Ngược lại, PR-only scan dễ bỏ qua nợ cũ, thay đổi threat model, parser mới và những route không liên quan diff; nightly/full là lớp bổ sung.

## 14. Thiết kế pipeline song song để giảm thời gian phản hồi

Một pipeline không cần nối tuần tự tất cả nhiệm vụ. Nhiều bước có thể chạy song song trên một commit:

~~~mermaid
flowchart TD
    A["PR commit SHA"] --> B["Fast Semgrep + lint"]
    A --> C["Unit & authorization tests"]
    A --> D["CodeQL/extraction khi đủ runner"]
    A --> E["Build artifact"]
    E --> F["Ephemeral test deployment được cấp quyền"]
    F --> G["Authenticated DAST preflight"]
    G --> H["ZAP passive + targeted active policy"]
    B --> I["Aggregate security result"]
    C --> I
    D --> I
    H --> I
    I --> J["Triage, coverage và gate decision"]
~~~

### 14.1. Gợi ý tính toán critical path

Giả sử (chỉ là ví dụ):

| Job | Thời lượng minh họa | Phụ thuộc |
| --- | ---: | --- |
| Fast Semgrep | 1 phút | Checkout |
| Unit tests | 3 phút | Checkout |
| CodeQL analysis | 12 phút | Build/extraction |
| Build artifact | 6 phút | Checkout |
| Deploy preview + test data | 4 phút | Artifact |
| DAST baseline | 5 phút | Preview |
| DAST targeted active | 10 phút | Preview, safety preflight |

Nếu chạy tuần tự tất cả, vòng feedback có thể rất dài. Có thể:

- Chạy Semgrep + unit tests + CodeQL job song song khi runner cho phép.
- Để preview deployment bắt đầu sau khi build artifact xong.
- Chỉ chạy active DAST sâu với **release candidate/scheduled** thay vì mọi PR nhỏ.
- Gắn **gate ở điểm quyết định phù hợp**, nhưng không bỏ job bắt buộc chỉ để giảm thời gian.

Các thời lượng chỉ để minh họa tradeoff; **không phải benchmark** của ba công cụ. Thời gian thực phụ thuộc repository, số rule, cache, API size, test data và hạ tầng.

### 14.2. Hạn chế cache sai

Cache dependencies, CodeQL artifacts hoặc scan results có thể tiết kiệm thời gian nhưng phải gắn với:

- **Commit hoặc input content** liên quan.
- **Tool, query/rule version**.
- **Build command, compiler, language mode, dependencies**.
- **Configuration và project/module set**.
- **Platform/runner** khi kết quả phụ thuộc môi trường.

Không sử dụng scan report cũ làm gate cho **source mới** chỉ vì tên branch trùng. Không cache **token/secret/active session** trong artifact có thể được job khác đọc.

### 14.3. Loại bỏ flakiness thay vì tắt tests

Các nguyên nhân flakiness thường gặp: token hết hạn, môi trường staging dùng chung, data fixtures va chạm, rate limit, network proxy, backend cold start hoặc chính sách time-based. Cách xử lý:

1. Gắn một **scan_id** duy nhất và fixture namespace riêng.
2. Chạy readiness/authentication preflight.
3. Dùng **test issuer/client identity** riêng cho mỗi run khi cần.
4. Hạn chế concurrency và định nghĩa retries cho **lỗi hạ tầng**, không retry vô hạn để che findings.
5. Thu diagnostics có redact và phân loại lỗi.
6. Dọn fixture sau run thành công hoặc thất bại.
7. Ghi **flaky/setup failure** riêng với security fail.

## 15. Mô hình security gates theo độ trưởng thành

Không phải mọi team có thể lập tức chặn mọi alert. Một lộ trình thực tế:

| Mức | Mô hình | Điều cần tránh |
| --- | --- | --- |
| **Observe** | Chạy scanner, thu baseline, đo coverage và FP | Báo scanner xanh khi lỗi hoặc không quét |
| **Triage-first** | Alert mới High/Critical có owner và thời hạn xác minh | Để alerts tồn đọng vô hạn |
| **Block confirmed** | Chặn vấn đề đã xác minh vượt policy | Bỏ mọi alert chưa xác minh ở vùng nguy hiểm |
| **Risk-aware release** | Gồm priority, exposure, assets, approved exception, regression | Dùng một số severity mặc định để quyết mọi trường hợp |
| **Adaptive coverage** | Điều chỉnh độ sâu theo đường thay đổi/rủi ro, full scan định kỳ | Thổi phồng phạm vi đã quét |

### 15.1. Tối thiểu phải có hai loại gate độc lập

**Gate A — Sức khỏe phép quét (scan health):**

- Tool chạy với đúng version/config và **hoàn tất**.
- SAST đọc đủ source/module bắt buộc.
- DAST xác thực đúng account/role và **gọi được các operation bắt buộc**.
- Artifact/report parse được, không bị thiếu/chưa upload.
- Các phép test gây side effect đã cleanup theo quy trình.

**Gate B — Phát hiện bảo mật (security finding policy):**

- Có **confirmed issue** vượt ngưỡng policy chưa được sửa/ngoại lệ phê duyệt?
- Có **new high-impact alert** cần triage khẩn theo policy?
- Một finding **false positive** đã có evidence và review chưa?
- **Risk acceptance** có owner, scope và expiry hợp lệ không?
- Bản sửa đã được regression trên đúng build/asset chưa?

Một pipeline có **0 security findings và scan-health FAIL** không được coi PASS. Một pipeline có **1 confirmed High** có thể cần chặn dù mọi job tool chạy thành công.

### 15.2. Bộ trạng thái đề xuất

| Trạng thái | Tình huống | Hành động |
| --- | --- | --- |
| **PASS** | Required checks/coverage đạt, findings đáp ứng policy | Cho phép tiếp tục trong phạm vi test |
| **SECURITY_FAIL** | Vi phạm đã xác minh, chưa khắc phục/chấp nhận hợp lệ | Chặn theo policy, tạo/ưu tiên remediation |
| **NEEDS_TRIAGE** | Alert mới cần xác minh, có thể có policy hold | Giao reviewer, ghi due date |
| **SCAN_FAILURE** | Tool job lỗi/extraction thất bại/report hỏng | Sửa job, không báo an toàn |
| **AUTH_SETUP_FAIL** | DAST không vào được route protected | Sửa identity/role/session, chạy lại |
| **PARTIAL_COVERAGE** | Thiếu endpoint/file/module/role theo phạm vi bắt buộc | Không pass nếu thiếu bắt buộc, ghi gap |
| **CLEANUP_FAIL** | Fixture DAST/credential thử còn tồn tại ngoài policy | Dừng/kiểm soát lab, giao owner cleanup |
| **RISK_ACCEPTED** | Có finding thật, owner có thẩm quyền cho ngoại lệ còn hạn | Theo dõi exception, không đổi thành FP |
| **FIX_PENDING_VERIFY** | Patch merged nhưng chưa deploy/verify | Giữ issue open tới regression |

Đây là các nhãn **quy ước nội bộ minh họa**, không phải status được mọi CI vendor hỗ trợ sẵn. Pipeline cần ánh xạ chúng tới **job conclusion, ticket disposition và release approval** một cách nhất quán.

### 15.3. Tách mức nghiêm trọng, mức tin cậy và xác minh

~~~text
Finding:
  rule_severity: High
  tool_confidence: Medium
  verification_status: NEEDS_VERIFICATION
  remediation_status: NOT_STARTED

Pipeline:
  scan_health: PASS
  coverage: PASS
  release_decision: NEEDS_TRIAGE / HOLD according to policy
~~~

Không tự diễn giải **High severity = confirmed exploit** hoặc **tool confidence high = đã sửa**. Triage và phát hành là quyết định riêng, cần evidence.

## 16. Đối với PR từ fork và mã chưa tin cậy

**PR từ contributor hoặc fork** có thể chứa mã workflow/scripts không đáng tin. Nếu CI chạy mã đó với **token triển khai, vault secret, registry credentials hoặc quyền cloud cao**, attacker có thể tìm cách làm lộ credential hoặc sửa môi trường, ngay cả khi pipeline đang “quét bảo mật”.

### 16.1. Quy tắc ranh giới tin cậy

- **Không cấp production/staging secrets mặc định** cho workflow chạy trực tiếp code của PR chưa tin.
- Dùng **read-only checkout và token ít quyền** cho SAST PR jobs khi có thể.
- Không dùng **workflow event có quyền cao** để checkout/chạy code PR chưa được review theo cách có thể truy cập secrets.
- Chỉ cho **DAST preview deployment** từ PR khi đã thiết kế isolation, per-PR credentials, network egress limits và ephemeral data.
- Phân biệt job **đọc artifact scan** với job **deploy hoặc comment với quyền ghi**.
- Không cho một file từ PR tự thay đổi **security gate policy, trusted ruleset hoặc allowlist** rồi được chính job có quyền chấp nhận.
- Kiểm soát **third-party actions/tools**, pin version/digest theo policy và giới hạn quyền.

### 16.2. Ví dụ mô hình phân quyền

~~~text
Untrusted PR job:
  repository read
  run approved SAST / tests in isolation
  write restricted scan artifact
  no staging/cloud secrets
  no production credentials

Trusted post-review job:
  reads approved artifact and commit identity
  may comment PR with limited token
  may deploy ephemeral preview with scoped credentials
  audit approval and permission boundary
~~~

Đây là **mẫu logic**, không phải quyền mặc định của bất kỳ nhà cung cấp CI nào. Không tự cho rằng “chạy trong CI” đồng nghĩa code được tin. Đặc biệt tránh để scan report chứa **secret hoặc token** được publish công khai cho người tạo PR.

## 17. Preview environment theo PR: cơ hội và rủi ro

Một môi trường preview riêng cho từng PR cho phép chạy **DAST sớm hơn** staging lâu dài. Tuy nhiên:

| Ưu điểm | Ràng buộc |
| --- | --- |
| Cùng build với PR | Cần artifact provenance và trạng thái deploy rõ |
| Phát hiện runtime bug trước merge | Cần IdP/test accounts và network isolation riêng |
| Dễ cleanup theo PR | Phải xóa/thu hồi cả DB, queue, cache, tokens và preview URLs |
| Có thể chạy ZAP read-only cho UI/API | Không được theo redirect hoặc gọi partner ngoài scope |
| Test nhiều vai trò/tenant | Fixture phải tách per-PR, không dùng chung dữ liệu nhạy cảm |

### 17.1. Tiêu chí chọn PR nào được bật DAST

Không nhất thiết preview mọi PR. Một số policy có thể kích hoạt khi:

- Thay đổi **public API routes, authentication, admin/tenant access**.
- Thay đổi **form rendering, upload, output encoding hoặc headers**.
- Thay đổi **gateway config, TLS, cookie, OAuth flow**.
- Có **manual security label** sau review.
- Là **release candidate** cần kiểm chứng behavior.

Nếu preview không sẵn sàng hoặc không được cấp quyền cho PR chưa tin cậy, hãy để DAST ở **staging sau merge** và thiết kế release gate không cho phát hành trước khi có bằng chứng cần thiết.

### 17.2. Xử lý preview cleanup

Một job teardown không chỉ xóa URL: cần xử lý **test sessions, account tokens, DB records, queues, fake mail sink, search index, object storage, temporary secrets và artifacts** theo policy. Nếu không thể xác nhận cleanup, báo **CLEANUP_FAIL/PARTIAL** và owner, không âm thầm coi preview đã biến mất.

## 18. Ví dụ thiết kế workflow CI: đủ rõ để triển khai, không giả làm cấu hình đã chạy

Các nền tảng **GitHub Actions, GitLab CI/CD, Jenkins, Azure Pipelines** có cú pháp, quyền và cơ chế secrets khác nhau. Không nên học SAST/DAST bằng cách sao chép một file YAML rồi tin rằng nó tự tạo được quyền, target scope và môi trường sạch. Hãy bắt đầu từ **dependency graph** và **security contract của từng job**.

### 18.1. Bản thiết kế trung lập

~~~yaml
# PSEUDOCODE - KHÔNG phải workflow có thể chạy trực tiếp.
pipeline: security-validation
on:
  - pull_request
  - merge_to_main
  - nightly
  - staging_deployed

jobs:
  fast_sast:
    input: exact_commit
    tools: [semgrep-curated-rules]
    scope: changed_modules_plus_security_sensitive_dependencies
    output: semgrep_report_and_scan_health

  security_unit_tests:
    input: exact_commit
    tests: [input_validation, authorization, output_encoding]
    output: results_and_fixture_cleanup

  build_and_codeql:
    input: exact_commit
    requires: [compiler, locked_dependencies]
    tools: [codeql, full_semgrep_if_required]
    output: [artifact_digest, codeql_sarif, extraction_coverage]

  deploy_isolated_staging:
    requires: [build_and_codeql]
    environment: restricted_staging
    output: [deployment_id, approved_base_url]

  authenticated_dast:
    requires: [deploy_isolated_staging]
    tools: [zap_passive, approved_targeted_active_tests]
    auth: lab_only_short_lived_identity
    tests: [positive_auth_baseline, role_and_object_negative_cases]
    safety: [endpoint_allowlist, rate_cap, no_real_side_effects]
    output: [zap_report, test_assertions, route_coverage, cleanup_status]

  security_gate:
    requires: [fast_sast, security_unit_tests, build_and_codeql, authenticated_dast]
    policy: [scan_health, coverage, confirmed_findings, pending_triage, approvals]
    output: release_decision_with_reason
~~~

Đây là **YAML khái niệm**, không phải cấu hình thực thi của GitHub Actions hay một ZAP automation file. Nó không tự tạo runner, network allowlist, test IdP hoặc secrets manager. Khi triển khai, đội DevSecOps phải chuyển thành cú pháp chính xác, pin phiên bản tools/actions, thiết lập permissions và thêm kiểm tra lỗi/tính toàn vẹn artifact.

### 18.2. Ví dụ có phân nhánh theo trigger

~~~text
Local pre-commit:
  semgrep-curated + local quick tests
  feedback: developer
  authority: advisory/local; CI backstop required

Pull request:
  fast Semgrep + CodeQL when feasible + security unit tests
  feedback: PR checks + review comments
  gate: new/unaccepted policy violations + scan health

Main/release build:
  full SAST/query suites + reproducible artifact tests
  feedback: issue tracker + release team
  gate: artifact identity + scan completeness + finding policy

After isolated staging deployment:
  DAST preflight -> ZAP passive -> targeted active -> cleanup
  feedback: evidence, route/role/asset coverage
  gate: runtime policy + cleanup + staging build identity

Nightly/scheduled:
  deeper full scans + rule updates + regression
  feedback: backlog and risk owners
  gate: scheduled result policy and escalation
~~~

Đơn vị quản trị cần định nghĩa rõ **PR merge gate** khác **release gate**: có thể cho phép PR merge một finding mới đang chờ triage ở vùng ít tác động nhưng **chưa được phép phát hành** nếu finding ấy nằm trong danh sách blocker. Việc này là quyết định policy có owner và thời hạn, không phải mặc định của tool.

## 19. Ví dụ GitHub Actions tối giản cho tầng fast SAST

Workflow dưới đây chỉ minh họa **tầng Semgrep nhanh** trong một repository lab giả định đã có rules ở **security-rules/**. Nó **không thay thế các job CodeQL và DAST**. Cú pháp actions/permission cần kiểm tra theo phiên bản nền tảng đang dùng, nên phần checkout được mô tả bằng **bước thực thi do tổ chức pin** thay vì khẳng định một phiên bản action mới nhất.

~~~yaml
# MẪU CẤU TRÚC - cần bổ sung checkout action đã pin và
# môi trường cài Semgrep trước khi chạy. KHÔNG chạy nguyên xi.
name: fast-sast-lab
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted source revision
        run: echo "Replace with organization-approved pinned checkout step"
      - name: Setup pinned Semgrep runtime
        run: echo "Replace with approved container/tool installation"
      - name: Scan curated rules
        run: semgrep scan --config security-rules/ --json --output semgrep-results.json .
      - name: Validate scan and route result to report/gate
        run: echo "Implement scanner exit, parsed report, coverage and policy checks"
~~~

**Không triển khai nguyên xi:** phần checkout/setup là placeholder để tránh đưa action version không khớp hoặc chạy mã chưa pin. Bản thực cần:

- Checkout đúng **PR merge commit hoặc head SHA** theo policy.
- Quyền tối thiểu, **không inject production secrets** cho PR không tin cậy.
- Semgrep được cài/pin version; ruleset tồn tại, engine hỗ trợ ngôn ngữ.
- Lưu **exit status** và diagnostics ngay cả khi lệnh không tạo report; job không được tiếp tục “pass” chỉ vì file output cũ tồn tại.
- Report được parse và lưu an toàn; findings được gán triage/policy gate chứ không dựa vào **echo**.
- Nếu scan nặng thì có timeout và **failure state riêng**, không silently skip.

### 19.1. Đừng dùng continue-on-error để làm mất tín hiệu

Một số CI systems cho phép job vẫn “thành công” khi một lệnh thất bại. Đây có thể là chính sách tạm thời **observe-only**, nhưng phải **ghi rõ**:

~~~text
Scanner execution: FAILED
Finding evaluation: NOT_AVAILABLE
Release gate: BLOCKED / policy exception required
CI transport job: may continue to collect diagnostics
~~~

Nếu sử dụng cách tiếp tục chạy để upload log, **aggregate gate phải biết scan đã fail**. Không đổi “scanner exited with error” thành “no High findings found”.

### 19.2. Không nạp ruleset ngoài quyền review bằng URL không tin cậy

Một PR có thể sửa **security-rules/** hoặc CI workflow để vô hiệu hóa rule. Nếu policy bắt buộc, ruleset cần có **nguồn đã pin/owner review**; mọi thay đổi rule hoặc suppression phải được đánh giá như code có tác động tới security gate.

## 20. Ví dụ CodeQL CLI ở build: quy trình và giới hạn

Một project Java lab giả định có lệnh build chuẩn có thể tổ chức CodeQL theo mô hình:

~~~bash
# Ví dụ cho build Java lab; không khẳng định áp dụng mọi dự án.
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# <suite-or-query-pack> là placeholder phải chọn theo policy/project.
codeql database analyze codeql-db <suite-or-query-pack> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Đây là **ví dụ workflow trình bày ý tưởng**, yêu cầu CodeQL CLI được cài hợp lệ, Java/Maven/project dependencies sẵn sàng và query suite được tổ chức duyệt. Tùy phiên bản CodeQL và chế độ build, cú pháp/tùy chọn có thể thay đổi; **kiểm tra tài liệu của phiên bản đang triển khai**. Không chạy lệnh này trên repository được giao trong nhiệm vụ bài học.

### 20.1. Những gì phải đo trong bước CodeQL

| Kiểm tra | Vì sao quan trọng? |
| --- | --- |
| Database được tạo cho đúng language | Không phân tích nhầm project |
| Build/extraction hoàn tất | Không bỏ mất compiled units |
| Có diagnostics về file bỏ qua | Không báo full coverage giả |
| Query pack và model version được pin | Kết quả có thể tái lập |
| SARIF parse được | Report không hỏng |
| Query errors được xử lý | Không gộp lỗi scanner với zero findings |
| Build SHA được lưu | Liên kết nguồn với artifact staging |
| Custom frameworks được model/review | Không kỳ vọng query hiểu mọi wrapper |

**SARIF** là định dạng trao đổi kết quả phân tích tĩnh, không phải bằng chứng lỗ hổng đã được khai thác. Những trường như **result level, precision và security severity** có định nghĩa riêng; trạng thái xác minh/ưu tiên nội bộ phải được quản lý tách biệt.

### 20.2. Tại sao không chạy CodeQL ngay tại pre-commit của mọi developer?

CodeQL có thể hoạt động ở local trong những workflow nhất định, nhưng với **build đa module**, cần dependencies, compiler và query processing, nó thường khó giữ phản hồi nhanh/nhất quán như một tập Semgrep rules chọn lọc. Nếu team có máy và project nhỏ, có thể tự động hóa local analysis **tùy chọn**; nhưng đừng làm CI phụ thuộc vào kết quả trên laptop khác môi trường.

## 21. Ví dụ ZAP automation sau deploy: tách phạm vi và trách nhiệm

Một khung job triển khai cho staging nên xác định:

~~~yaml
# PSEUDOCODE mô tả DAST job, không phải ZAP Automation Framework
# config chính thức và không thể chạy nguyên xi.
dast_job:
  trigger: isolated-staging-ready
  deployment_id: staging-image-digest-from-ci
  target:
    base_url: https://api.staging.lab.example.test
    allowed_operations:
      - GET /lab/health/ready
      - GET /lab/orders/{id}
    excluded_operations:
      - POST /real-payments
      - DELETE /shared-users
      - POST /send-real-email
  authentication:
    identity_source: lab-idp
    roles: [user-a-lab, user-b-lab]
    token_source: short-lived-scoped-secret
    preflight: verify_subject_role_and_owned_fixture
  zap:
    phase_1: import-approved-api-contract
    phase_2: run-request-sequence-and-passive-scan
    phase_3: targeted-active-rules-if-approved
  safety:
    destination_egress_allowlist: strict
    scan_budget: provided-by-env-owner
    fake_external_integrations: required
  after:
    - validate_http_and_auth_coverage
    - triage_alerts_with_evidence
    - revoke_test_credentials
    - cleanup_and_verify_synthetic_records
    - redact_reports
  gate:
    require_scan_health: true
    require_cleanup_success: true
    require_required_coverage: true
    evaluate_confirmed_findings_per_policy: true
~~~

Đoạn này **không phải schema của ZAP Automation Framework**. Để thực thi phải chuyển sang các jobs/scripts/ZAP contexts của phiên bản đang sử dụng. Không dùng danh sách ví dụ như cấp phép tự động tới host ngoài môi trường của người học.

### 21.1. Một chuỗi DAST đúng thứ tự

~~~mermaid
flowchart TD
    A["Staging deployed from known artifact"] --> B["Validate URL/allowlist, TLS and identity"]
    B --> C{"Auth + fixture positive baseline PASS?"}
    C -->|Không| X["AUTH_SETUP_FAIL / stop"]
    C -->|Có| D["Import/crawl approved read-only operations"]
    D --> E["ZAP passive + runtime observations"]
    E --> F{"Active scan approved for target?"}
    F -->|Không| G["Mark active coverage excluded"]
    F -->|Có| H["Targeted active scan with budget"]
    G --> I["API logic tests A/B, roles, tenants"]
    H --> I
    I --> J["Check state/side effects and reports"]
    J --> K["Cleanup, revoke, verify"]
    K --> L["Gate security findings + scan health"]
~~~

**Không gọi bước bị loại trừ là PASS.** Nếu active scan không được phép do nguy cơ ghi dữ liệu thật, báo cáo **excluded by safety policy**, thay vì tạo ấn tượng đã kiểm tra active injections.

### 21.2. Kiểm soát redirect và phạm vi API contract

Một API contract/OpenAPI file có thể liệt kê endpoint thuộc dịch vụ khác hoặc URL callback ngoài quyền. Công cụ import spec **không tự bảo đảm mọi operation trong scope**. Cần validate **base URLs, server fields, route allowlist, allowed methods và egress** trước khi chạy. Nếu response trả Location đến host lạ, dừng hoặc ghi excluded, không tự follow để “kiểm chứng”.

### 21.3. Thời hạn token trong scan dài

Với authenticated DAST, token có thể hết hạn giữa các pha quét. Có thể cần test IdP phát **short-lived tokens** và cơ chế refresh/reauth đã duyệt. Nếu scanner mất role đúng, các kết quả từ thời điểm đó phải được đánh dấu **partial/auth failure**. Không sử dụng refresh token thật lâu hạn trong CI chỉ để giảm lỗi login.

## 22. Bảo vệ bí mật, quyền runner và artifact của scanner

Security scanning cũng là **một hoạt động xử lý dữ liệu nhạy cảm**. CodeQL có thể xuất trace tới đoạn code nội bộ; Semgrep có thể ghi ví dụ secret literal; ZAP có thể thu **Authorization header, cookie, dữ liệu response và thông tin user**. Nếu upload mọi report công khai, công cụ bảo mật lại tạo đường rò rỉ mới.

### 22.1. Quy tắc cho secret

- Cấp **token test ngắn hạn, quyền tối thiểu**, chỉ cho đúng host/method/role cần kiểm.
- Lưu secrets qua **CI secret manager, workload identity hoặc vault được duyệt**; không commit vào YAML/script.
- Không đưa **refresh token, private key, client certificate keystore** vào debug log, command line echo hoặc artifact.
- Nếu CI cần token khác quyền, **tách job/identity** thay vì dùng một token admin cho tất cả requests.
- Cấu hình **egress allowlist** và bảo vệ redirect để token không bị gửi sang hostname ngoài quyền.
- Thu hồi phiên/token test sau run nếu chính sách hỗ trợ; không cho scanner dùng session shared quá lâu.
- Bảo vệ **artifact upload step** và runner cache, không cho untrusted PR đọc secret từ run khác.

### 22.2. Dữ liệu nên lưu và không nên lưu

| Đối tượng | Có thể lưu | Không nên lưu trong report chia sẻ rộng |
| --- | --- | --- |
| SAST finding | Rule ID, code location, sanitized source/sink, tool version | Source chứa secret thực, full build env variables |
| CodeQL SARIF | Query ID, trace references, commit, severity/precision | Dữ liệu riêng trong annotations không được phép chia sẻ |
| ZAP alert | Plugin ID, redacted request/response, route, actor test | Authorization header, cookie session, PII, payment data |
| DAST fixture | Scan ID, synthetic object ID, cleanup status | Tài khoản thật, dữ liệu thật, private endpoint inventory ngoài scope |
| CI diagnostic | Exit code, stderr đã redact, timing, coverage | Secret environment dump, signing key, vault token |
| Risk acceptance | Owner, scope, rationale, expiry, approval | Bí mật không cần thiết cho quyết định |

**Redaction phải được thực hiện trước khi publish/upload**; một khi log chứa secret đã lưu trong artifact có quyền rộng, sửa mask trong dashboard sau đó có thể không xóa được bản gốc. Cần chính sách retention và phản ứng khi accidental exposure.

### 22.3. Tách control plane và test target

Một runner dùng để điều khiển scan có quyền truy cập **CI API, secrets và registry**; ứng dụng staging được scan có thể gặp payload nguy hiểm hoặc code chưa tin. Không đặt hai đối tượng chung quyền rộng một cách mặc định.

~~~text
Security CI controller:
  - Read approved source / scan reports
  - Store limited secrets, issue scoped test token
  - Decide policy gate

DAST runner (isolated):
  - Connect only to approved staging target
  - Use short-lived lab identities
  - Restricted network egress, storage and CPU budget

Application preview/staging:
  - Synthetic data and fake integrations
  - No production billing/email credentials
  - Resettable environment
~~~

Không assume staging là môi trường vô hại chỉ vì không phải production; nó vẫn có thể được kết nối tới email/queue/database thật nếu thiết kế sai. Phải xác minh **dependency wiring và data isolation** trước active DAST.

## 23. Tương quan phát hiện giữa các giai đoạn

Một lỗi có thể xuất hiện:

1. **Pre-commit:** Semgrep báo một mẫu nguy hiểm.
2. **PR:** CodeQL chỉ ra đường source→sink.
3. **Build:** Full SAST phát hiện thêm caller cũ của shared function.
4. **Staging:** ZAP hoặc API test chứng minh hành vi trên endpoint.

Đây có thể là **một root cause với nhiều bằng chứng**, không nhất thiết bốn vấn đề độc lập. Tuy nhiên, **không gộp chỉ vì chung CWE hoặc severity**.

### 23.1. Một finding record nên tách ba tầng

~~~yaml
# Mẫu nội bộ khái niệm; không phải schema chính thức của tool.
canonical_issue:
  id: SEC-LAB-88
  root_cause: input_may_be_inserted_into_sql_syntax
  coordinating_owner: orders-team
  remediation_status: FIX_IN_PROGRESS
  observations:
    - tool: Semgrep
      phase: precommit
      rule_id: training.sql-query-review
      commit: lab-a1b2c3
      verification: NEEDS_VERIFICATION
    - tool: CodeQL
      phase: pull_request
      query_id: java/example-query
      commit: lab-a1b2c3
      verification: NEEDS_VERIFICATION
    - tool: ZAP
      phase: staging
      plugin_id: example-sql-observation
      deployment: lab-image-digest
      verification: NEEDS_VERIFICATION
  occurrences:
    - path: OrdersController_to_QueryBuilder
      asset: synthetic_orders_tenant_a
      test_id: REG-ORDER-01
    - path: ReportsController_to_QueryBuilder
      asset: synthetic_reports
      test_id: REG-REPORT-02
  decision:
    technical_severity: HIGH_PROVISIONAL
    rationale: requires_final_safe_verification
~~~

**Một alert ZAP trả HTTP 500 chưa tự chứng minh SQL injection**; trong ví dụ mọi observation vẫn needs verification. Khi một path được xác minh, **đường còn lại vẫn cần kiểm tra riêng**. Giữ raw tool metadata và mỗi affected asset để bản sửa không bị nghiệm thu thiếu.

### 23.2. Fingerprint phải đủ ngữ cảnh

| SAST fingerprint | DAST fingerprint |
| --- | --- |
| Repo, rule/query ID, symbol, source/sink, path | Service, protocol, method, route, parameter, role, tenant |
| Commit là version của observation | Deployment ID là version của runtime |
| File/line có thể đổi do refactor | URL ID ngẫu nhiên có thể đổi theo fixture |
| Tool precision/severity không phải identity | ZAP risk/confidence không phải identity |

Fingerprint dùng cho **tương quan**, không tự đưa ra quyết định root-cause merge. Nếu cùng một source sinh nhiều sinks hoặc cùng route có object ownership khác, cần giữ **occurrences và regression test IDs** riêng.

### 23.3. Không đánh số lượng alert giảm thành tỷ lệ sửa lỗi

Ví dụ sáu raw alerts có thể được liên kết vào hai canonical issues nhưng **bốn đường bị ảnh hưởng**. Việc gộp không làm thay đổi lỗ hổng ở runtime. Báo cáo phải tách:

~~~text
raw_alerts: 6
canonical_issues: 2
affected_paths: 4
confirmed_paths: 1
needs_verification_paths: 3
remediation_verified_paths: 0
~~~

Con số chỉ minh họa. Không dùng “6 xuống 2” làm cơ sở nói **đã sửa 67% rủi ro**.

## 24. Xử lý cảnh báo sai và ngoại lệ CI/CD có kiểm soát

### 24.1. False positive không giống “không tái hiện”

| Kết luận | Nghĩa | Hành động |
| --- | --- | --- |
| **True/confirmed positive** | Có bằng chứng vi phạm thuộc tính bảo mật | Sửa/giảm thiểu/risk acceptance |
| **False positive** | Bằng chứng bác bỏ giả thuyết của rule trong ngữ cảnh cụ thể | Lưu rationale và reviewer; tune rule nếu cần |
| **Not reproducible** | Chưa tái hiện do điều kiện/test không đủ hoặc lỗi không còn | Ghi build và giới hạn, không tự đổi FP |
| **Duplicate** | Quan hệ với issue khác | Link root cause; giữ occurrence |
| **Needs verification** | Dấu hiệu chưa đủ | Reviewer và due date |
| **Scan/setup failure** | Công cụ không đánh giá được | Khắc phục job/fixture, không coi pass |

### 24.2. Suppression nên hẹp và có ngày xem lại

Một suppression hợp lệ nên ghi:

~~~text
Finding: SEC-LAB-135
Rule: training.tls-verify-disabled
Scope: test-only fixture, exact file/symbol
Reason: code not packaged into any deployable artifact
Evidence: build source-set analysis + integration test
Reviewer: appsec-lab
Approval: according to internal policy
Expiry/review: next ruleset update or before new deployment
Reopen condition: function used by production HTTP client
~~~

Không dùng **global ignore** chỉ vì một callsite gây FP. Đối với code test có thể được import vào production, cần đánh giá **build path/dependencies** chứ không dựa vào tên folder. Suppression không đồng nghĩa **accepted risk**, và accepted risk không đồng nghĩa **fixed**.

### 24.3. Bảng quyết định release

| Tình huống | Security decision minh họa |
| --- | --- |
| Semgrep High mới ở auth module, chưa triage, sản phẩm internet-facing | Provisional hold/urgent review theo policy |
| CodeQL High được xác minh là code path không reachable và không deploy | FP/out-of-scope có bằng chứng và reviewer |
| ZAP Medium được xác minh là BOLA xuyên tenant trong staging | SECURITY_FAIL theo đánh giá tác động, dù plugin risk không High |
| ZAP chỉ quét được trang login | AUTH_SETUP_FAIL/PARTIAL; không phát hành nếu DAST mandatory |
| Lỗi đã sửa trên PR nhưng staging vẫn chạy image cũ | FIX_PENDING_DEPLOY, chưa verified |
| Confirmed issue có waiver được risk owner duyệt còn hạn | Ghi accepted risk, áp chính sách ngoại lệ |
| Active DAST bị loại do tác động tới payment thật | Ghi excluded gap, thay bằng sandbox test, không báo tested |
| Scanner lỗi do rate limit/timeout | SCAN_FAILURE; điều chỉnh quota và chạy lại có kiểm soát |

Các quyết định là **ví dụ**: chính sách release thực tế phụ thuộc asset, môi trường, SLA, tiêu chuẩn tổ chức và người có thẩm quyền.

## 25. Đo coverage: “đã quét” phải có mẫu số rõ

Một pipeline có thể báo **Semgrep 0 findings** hoặc **ZAP 0 alerts**, nhưng giá trị phụ thuộc vào **phạm vi đã thử**. Cần lập inventory:

| Phạm vi | Mẫu số | Tử số | Chú ý |
| --- | --- | --- | --- |
| SAST file coverage | Files thuộc ngôn ngữ/ruleset được yêu cầu | Files thực sự parse/analyze | Excluded/generated/test code cần có policy |
| CodeQL module coverage | Modules/build targets cần trích xuất | Modules có extraction hợp lệ | Build exit 0 chưa chắc đủ source |
| PR change coverage | Modules/code paths impacted theo dependency | Modules kiểm tra bởi SAST/tests | Diff không đồng nghĩa chỉ dòng mới |
| DAST operation coverage | Operations trong API contract đã duyệt | Operations đã thực thi đúng điều kiện auth | HTTP 401/403 không tự chứng minh test logic |
| DAST role coverage | Roles/principals cần thử | Roles đã xác thực đúng và đi đúng workflow | Token hết hạn là setup failure |
| Object/tenant coverage | Cặp actor-object-tenant cần kiểm | Cặp positive/negative có assertion | Một route có nhiều context khác |
| Remediation coverage | Confirmed affected paths/assets | Paths/assets đã deploy + regression | Patch merge không bằng fixed at runtime |

### 25.1. Công thức tỷ lệ và giới hạn

Ví dụ:

~~~text
Required API operations: 80
Operations exercised with correct test identity: 52
Excluded by approved safety policy: 10
Not reached due to fixture/auth setup: 18
~~~

Có thể báo **52/80 operations đã thực thi**, cùng **10 excluded** và **18 incomplete**; không được tự biến **52/70** thành “toàn bộ đã quét” nếu không giải thích định nghĩa mẫu số. Một operation được gọi một lần chưa có nghĩa mọi input/role/tenant của nó đã kiểm.

### 25.2. Scan health dashboard cần gì?

- **Tool version/query pack/ruleset**, lần cập nhật.
- **Job exit code, parser errors, skipped files và error budget**.
- **SAST analyzed paths / expected paths**.
- **DAST identity/session health** từng pha.
- **API operations/roles/tenants/fixtures** được thực thi.
- **Finding counts theo severity, confidence và verification** riêng.
- **New vs existing vs suppressed** và owner/risk acceptance.
- **Cleanup status** sau active scan.
- **Artifact commit/image digest** và thời điểm deploy.

Một dashboard tốt giúp người quản trị phân biệt **công cụ hoạt động hiệu quả hơn** với **ứng dụng có thêm lỗ hổng** khi số alerts tăng.

### 25.3. Thước đo tốc độ và độ tin cậy

| Chỉ số | Mục đích | Cách tránh bị đánh lừa |
| --- | --- | --- |
| Pre-commit latency | Giữ phản hồi nhanh | Không giảm rule quan trọng vô căn cứ |
| PR security feedback time | Thời gian có kết quả review | Tách queue time và scan time |
| Time to triage | Từ alert tới đánh giá của người chịu trách nhiệm | Không coi auto severity là triage |
| Time to verified fix | Từ confirmed tới regression sau deploy | PR merged chưa bằng fixed |
| False positive rate (đã triage) | Đánh giá chất lượng rules | Chỉ tính trên tập có kết luận |
| New issue rate | Theo dõi rủi ro của code mới | Rule upgrade/coverage change làm thay đổi số |
| Scan failure rate | Độ ổn định hạ tầng security | Không trộn với finding count |
| Coverage gap age | Thời gian các routes/modules chưa được kiểm | Cần owner và SLA |

**Không tối ưu KPI bằng cách bỏ scan hoặc suppression diện rộng.** Giảm thời gian chỉ hữu ích nếu giữ được bảo đảm có ý nghĩa và báo rõ khoảng trống.

## 26. Case study: đưa ứng dụng Java Spring API qua bốn giai đoạn

### 26.1. Bối cảnh

Nhóm sở hữu một ứng dụng **orders-api-lab** viết bằng Java/Spring, kết nối database test và authorization server riêng. Các API giả định:

~~~text
GET  /lab/orders/{id}        - trả đơn tổng hợp cho chủ sở hữu
GET  /lab/orders/search?q   - tra cứu dữ liệu thử
POST /lab/orders             - tạo đơn giả ở fake database
GET  /lab/admin/audit        - admin lab đọc log giả
POST /lab/comments           - lưu comment tổng hợp
GET  /lab/moderation         - moderator lab render comment
~~~

Tài khoản:

~~~text
user-a-lab: tenant A, orders:read
user-b-lab: tenant A, orders:read
admin-lab: tenant A, admin scope theo contract
moderator-lab: chỉ xem comment lab
service-client-lab: client credentials theo policy
~~~

**Không có email, thanh toán, webhook hoặc database thật.** Hạ tầng thử có fake mail sink, quota và reset fixture. Deployment staging được gắn **image digest** để kết quả scan liên kết đúng commit.

### 26.2. Giai đoạn 1 — Pre-commit

Một developer sửa **SearchRepository.java** để thêm filter. Hook local chạy Semgrep ruleset chọn lọc và cảnh báo:

~~~text
Rule: training.java.query-concatenation-review
File: SearchRepository.java
Severity: WARNING (rule metadata)
Observation: input variable may be used to construct SQL
Status: Needs review, not yet confirmed
~~~

Developer đọc finding và đổi từ nối chuỗi sang **parameter binding**; chạy unit test. Thời gian feedback nhanh, không cần start API. Nếu hook bị bỏ qua, PR job vẫn phải chạy trên commit vừa push.

**Bài học:** source-level issue có thể sửa sớm, nhưng warning không tự là một exploit đã được chứng minh.

### 26.3. Giai đoạn 2 — Pull request

PR thêm endpoint **GET /lab/orders/{id}**. CodeQL path analysis báo code lấy order theo ID nhưng không thấy ownership guard trên một path:

~~~text
Source: request path parameter id
Propagation: OrderController -> OrderService
Sensitive operation: repository.findById(id)
Potential weakness: missing object authorization review
~~~

CI integration test tạo đơn cho A, rồi gọi bằng token B. Nếu B nhìn thấy dữ liệu riêng A trái policy, đây là **confirmed BOLA trong lab**. Nếu token B hết hạn và request 401, test chưa kiểm quyền object; phải sửa fixture, không gắn TP/FP.

PR gate **chặn theo policy** khi có bằng chứng confirmed violation, yêu cầu fix ở service và thêm regression A/B, tenant A/B. Một rule không bắt được custom authorizer có thể tạo false positive, vì vậy reviewer phải xem implementation và runtime.

**Bài học:** code analysis + unit/integration kiểm tra được logic quyền sớm hơn staging, nhưng cần đúng principal và object fixture.

### 26.4. Giai đoạn 3 — Build

CI trên commit được duyệt chạy:

~~~text
Build commit: abc123-lab
Full Semgrep: curated full repository rules
CodeQL: database extraction for all required Java modules
Security tests: input/authorization/token/encoding
Artifact: orders-api-lab image with digest ...
~~~

Hồ sơ phải gồm **ruleset/query versions, extraction coverage, skipped files và artifact digest**. Nếu một submodule bị bỏ do compile error, ghi **SCAN_FAILURE/PARTIAL_COVERAGE**, không chỉ nhìn Maven package thành công ở module chính.

**Bài học:** full scan phải bám chính artifact và các dependency/module thực sự triển khai.

### 26.5. Giai đoạn 4 — Deploy staging và DAST

Deploy image **abc123-lab** đến URL staging được phê duyệt. Job DAST:

1. Xác nhận **health/ready** và **build ID** phù hợp.
2. Xác nhận token A/B đang hợp lệ và /me trả đúng principal.
3. Import OpenAPI cho các route đã duyệt.
4. Chạy **ZAP passive** trên traffic chỉ đọc và thu header/cookie findings.
5. Chạy **targeted active** trên endpoint safe fixture có quota, nếu được owner phê duyệt.
6. Chạy **negative API auth tests**: token B không đọc order A; user thường không đọc admin audit.
7. Kiểm tra XSS render trong moderator với **marker vô hại** và browser lab theo kế hoạch; không lưu payload gây tác động trong hệ thống dùng chung.
8. Xác minh **không có side effect sai**, reset database/index/queue và revoke phiên test.
9. Ghi **coverage**; route không test do policy được báo excluded.

Nếu ZAP báo **High Risk, Medium Confidence** cho một response lỗi SQL, người triage đối chiếu code và thử có đối chứng trong DB lab. Không đặt ngay **confirmed SQLi** chỉ vì công cụ đánh nhãn High. Nếu API staging trả 401 vì token hết hạn, **không chuyển report thành 0 findings = PASS**.

### 26.6. Bảng nghiệm thu theo từng giai đoạn

| Giai đoạn | Evidence cần có | Gate/điều kiện |
| --- | --- | --- |
| Pre-commit | Ruleset và kết quả local hoặc lý do không chạy | Hỗ trợ developer; CI là backstop |
| PR | Diff/full findings, security tests, triage owner | Không merge confirmed blocker |
| Build | Full analysis, CodeQL extraction, artifact digest | Không release artifact khi scan required thiếu |
| Staging | ZAP report, auth coverage, A/B tests, cleanup | Không phát hành nếu runtime gate chưa đạt |
| Release approval | Tổng hợp findings, exceptions, limitations | Có người có thẩm quyền theo policy |

### 26.7. Kịch bản phát hiện bị bỏ sót

Giả sử diff Semgrep chỉ quét controller mới còn sink SQL nguy hiểm nằm trong **helper cũ**. Nếu không có CodeQL/full module scan, PR có thể pass dù source mới làm sink cũ reachable. Đây là lý do **diff scan không thay thế phân tích đường dữ liệu và full periodic scan**.

Ngược lại, nếu full CodeQL báo một helper đã không còn nằm trong artifact production, chưa thể gọi đó là lỗ hổng runtime; cần **build reachability** và disposition rõ.

## 27. Monorepo và microservice: xác định đơn vị quét và triển khai

Với monorepo, một commit có thể thay đổi một shared library được nhiều service dùng. Chạy full scan mỗi PR có thể đắt; chỉ quét thư mục thay đổi lại dễ bỏ consumer.

### 27.1. Impact graph

~~~mermaid
flowchart TD
    S["Shared auth/validation library"] --> A["Orders service"]
    S --> B["Reports service"]
    S --> C["Admin portal"]
    A --> DA["Orders API staging"]
    B --> DB["Reports API staging"]
    C --> DC["Admin portal staging"]
~~~

Khi **shared auth library** đổi, impact graph có thể yêu cầu:

- Semgrep/CodeQL tại shared module.
- Security unit tests của **Orders, Reports và Admin**, ngay cả khi source các consumer không đổi.
- Build và scan artifact của các service sẽ deploy.
- Targeted DAST ở staging cho những operation quan trọng theo thay đổi auth.

Không lấy **đường dẫn file changed** làm danh sách affected assets duy nhất. Dependency graph cần xét **dependency version, runtime linking, config và deployment rollout**.

### 27.2. Một ma trận phân bổ monorepo

| Thay đổi | Fast PR | Build/full | Staging |
| --- | --- | --- | --- |
| UI component riêng | Semgrep JS/TS + encoding tests | Build frontend + static analysis phù hợp | Browser/XSS/CSP checks ở route bị ảnh hưởng |
| Shared JWT verifier | SAST auth rules + token negative tests | Build/test mọi consumers | Token audience/issuer/expiry ở API liên quan |
| Shared SQL helper | Taint/dataflow + parameterization tests | Full scan consumers | Targeted input/DB fixture tests |
| Ingress/TLS config | Config lint + review | Validate packaged config | Direct TLS/HTTPS/HSTS checks trong scope |
| API role policy | Policy/unit tests | Build service + guard review | A/B/tenant/role DAST |
| Dependency update | Dependency/SAST checks | Rebuild impacted services | Smoke/critical security regression |

### 27.3. Không coi một service pass thay toàn bộ hệ thống

Một canonical finding có thể nằm ở shared code nhưng ảnh hưởng **Orders và Reports**. Sau merge patch, Orders deploy bản mới còn Reports vẫn chạy version cũ. **Không đóng remediation tổng thể** nếu asset Reports còn chịu ảnh hưởng theo policy.

Giữ **finding → occurrences → services/assets → deployed versions → regression test IDs**. Điều này cũng cho biết phải quét bổ sung endpoint nào sau khi shared library được nâng cấp.

## 28. Runbook khi một job bảo mật không đạt

### 28.1. Phân loại lỗi trước khi chạy lại

| Dấu hiệu | Phân loại ban đầu | Hành động an toàn |
| --- | --- | --- |
| Semgrep parser lỗi hoặc không có ruleset | **SCAN_FAILURE** | Sửa config/tool, không coi 0 findings |
| CodeQL extraction thiếu module | **PARTIAL_COVERAGE** | Sửa build command/language extraction |
| ZAP auth indicator không đạt | **AUTH_SETUP_FAIL** | Kiểm tra test token/role và rerun preflight |
| API staging trả 5xx hàng loạt sau active scan | **RUNTIME/SAFETY_STOP** | Dừng scan, kiểm tra app health và side effects |
| Confirmed BOLA ở tenant lab | **SECURITY_FAIL** | Chặn theo policy, sửa guard, regression |
| Finding High nhưng evidence còn mơ hồ | **NEEDS_TRIAGE** | Giao owner, xác minh có đối chứng |
| Report chứa credential chưa redact | **ARTIFACT_SECURITY_INCIDENT** | Hạn chế truy cập, revoke token và xử lý theo quy trình |
| Test data vẫn nằm trong search index | **CLEANUP_FAIL** | Cô lập lab, cleanup và xác nhận |
| SAST và DAST khác build | **PROVENANCE_MISMATCH** | Đối chiếu commit/image, rerun đúng artifact |

### 28.2. Runbook tối thiểu khi ZAP báo kết quả đáng ngờ

1. **Dừng mở rộng phạm vi:** chỉ xử lý URL/operation đã được cấp quyền.
2. **Lưu metadata:** scan ID, plugin ID, risk, confidence, role, build, request/response đã redact.
3. **Kiểm tra positive baseline:** test user/fixture hợp lệ có đi đúng business path không.
4. **Tạo giả thuyết rõ:** thuộc tính bảo mật nào có thể vi phạm?
5. **Thử negative có đối chứng** trên synthetic data, một biến mỗi lần.
6. **Đối chiếu source:** Semgrep/CodeQL path, guard, middleware, configuration.
7. **Xác định disposition:** confirmed/FP/needs verification/scan failure với evidence.
8. **Đánh giá impact và priority** theo tài sản, không chỉ theo plugin risk.
9. **Đề xuất fix và regression**, giao engineering owner.
10. **Cleanup và báo cáo coverage** kể cả khi finding không xác nhận được.

### 28.3. Chạy lại thế nào để không che lỗi?

Chạy lại hợp lý khi **tool hỏng, auth hết hạn, target chưa sẵn, fixture chưa có hoặc kết quả bị nhiễu bởi outage**. Nhưng nếu request test làm lộ dữ liệu trái quyền trong một ca confirmed, không “retry tới khi xanh” rồi xóa fail cũ. Giữ **first failing evidence** và bản sửa/hoàn cảnh rerun để điều tra.

Tương tự, có thể đánh dấu một **flaky test** và điều tra nguyên nhân, nhưng không được tự động **xếp nó vào ignored** không có owner và ngày xem lại.

## 29. Bài thực hành: thiết kế pipeline SAST/DAST có phản hồi nhanh và release gate

### 29.1. Bối cảnh

Giả sử bạn phụ trách module **DEVSECOPS_SAST_DAST** trong một đội gồm frontend, backend Java và Platform. Có một ứng dụng **support-portal-lab** gồm:

~~~text
frontend:
  React UI hiển thị hồ sơ và comment của account lab

backend:
  Java Spring API
  GET /lab/me
  GET /lab/orders/{id}
  POST /lab/comments
  GET /lab/admin/audit

infrastructure:
  Ingress TLS, staging namespace, test IdP,
  synthetic database, fake email sink

security tools:
  Semgrep ruleset đã duyệt
  CodeQL query suite cho ngôn ngữ liên quan
  OWASP ZAP trong mạng staging cho phép
~~~

Chỉ dùng **tài khoản thử, token ngắn hạn, dữ liệu synthetic** và fake integrations. Mọi quyền quét phải được ghi rõ theo host, method, environment và operations. Giả sử đội có thể tạo preview per-PR, nhưng **không được cấp cloud production secret** cho PR từ fork.

### 29.2. Yêu cầu 1 — Viết ma trận job

Hãy thiết kế một bảng:

| Giai đoạn | Trigger | Tool/test | Mức sâu và coverage | Kết quả/gate |
| --- | --- | --- | --- | --- |
| Pre-commit | ... | ... | ... | ... |
| PR | ... | ... | ... | ... |
| Build | ... | ... | ... | ... |
| Staging | ... | ... | ... | ... |
| Nightly | ... | ... | ... | ... |

Phải giải thích tại sao **Semgrep nhẹ** đặt trước commit, **CodeQL** đặt ở PR/build theo extraction và **ZAP** chỉ chạy khi app đã được deploy vào môi trường được phép.

### 29.3. Yêu cầu 2 — Xử lý ba thay đổi khác nhau

**PR-A: đổi CSS và static copy.**

- Chạy những fast checks nào?
- Có bắt buộc chạy active DAST đầy đủ không, hay chỉ dùng policy/scheduled full scan?
- Nếu UI render đường dữ liệu user ở component mới thì trigger cần thay đổi thế nào?

**PR-B: đổi authorization của GET /lab/orders/{id}.**

- Cần Semgrep/CodeQL review những guard/route nào?
- Viết positive/negative tests với user A/B và tenant A/B.
- Cần quét staging nào, với identity và fixture nào?
- Khi ZAP trả 200 cho B đọc A nhưng body chỉ là error object, kết luận phải ra sao?

**PR-C: nâng shared HTTP client và sửa trust store.**

- Phát hiện **verify=False/NoopHostnameVerifier** bằng SAST thế nào?
- Tạo test TLS client với CA/hostname đúng và sai trong lab ra sao?
- Có cần direct TLS check trên staging không?
- Nếu thay shared library, phải kiểm tra consumers nào?

### 29.4. Yêu cầu 3 — Xử lý một run bị lỗi

Một release candidate có log:

~~~text
Fast Semgrep: PASS, 0 new alerts
Security unit tests: PASS
CodeQL: exit 0, but extraction skipped admin module
Build: PASS, image digest recorded
ZAP: ran 400 requests, 390 returned 401
DAST role/object tests: NOT_RUN
Cleanup: PASS for created fixtures
~~~

Hãy điền status:

| Hạng mục | Trạng thái đúng | Vì sao |
| --- | --- | --- |
| Semgrep | PASS trong phạm vi đã scan | Không khẳng định toàn bộ project an toàn |
| CodeQL | ... | ... |
| Build | ... | ... |
| ZAP scan health | ... | ... |
| API authorization coverage | ... | ... |
| Overall release gate | ... | ... |

**Gợi ý:** không được báo **release PASS** nếu việc phân tích admin module và phép kiểm tra authorization là yêu cầu bắt buộc. 400 requests không chứng minh 400 business paths đã được quét.

### 29.5. Yêu cầu 4 — Đưa ra quyết định triage

Giả sử pipeline có thêm:

~~~text
F-01:
  Semgrep rule severity=WARNING, SQL concatenation in test helper
  Verification=NEEDS_VERIFICATION

F-02:
  CodeQL query precision=HIGH, missing authz guard in service
  Verification=CONFIRMED by lab A/B test

F-03:
  ZAP Risk=HIGH, Confidence=LOW, HTTP 500 on search endpoint
  Verification=NEEDS_VERIFICATION
~~~

Nhiệm vụ:

1. Không gộp **rule severity, confidence và verification** vào một nhãn.
2. Đánh giá F-01 bằng **build reachability/test-only scope**.
3. Giao remediation ưu tiên cho F-02 theo asset impact.
4. Đặt F-03 vào triage có đối chứng, không tự kết luận SQLi.
5. Xác định khi nào một **false positive suppression** được chấp nhận.
6. Đề xuất **gate cho release candidate** khi F-02 vẫn confirmed chưa sửa.

### 29.6. Yêu cầu 5 — Thiết kế DAST an toàn

Hãy viết một DAST safety plan có:

- Approved hostname/path/method và danh sách **explicit exclusions**.
- Synthetic accounts A/B và role moderator/admin test.
- Phân biệt **read-only passive**, targeted active và API logic tests.
- **Request budget**, thời gian chạy, giới hạn đồng thời và stop conditions.
- **Fake mail/payment/webhook** hoặc cách loại thao tác gây tác động ngoài.
- Authentication preflight với endpoint trả principal đúng.
- Phương pháp phát hiện **token expired hoặc role mismatch**.
- **Cleanup manifest** cho DB, cache, index, queue và token/session.
- Cơ chế redact Authorization/cookie/PII trước upload artifacts.
- Quy tắc **không follow redirect ngoài scope**.

### 29.7. Yêu cầu 6 — Báo cáo coverage và gate

Lập scorecard:

~~~text
source_commit: ...
image_digest: ...
semgrep_scan_version: ...
codeql_query_pack: ...
analyzed_modules: ... / expected_modules
staging_deployment_id: ...
approved_api_operations: ...
authenticated_operations_exercised: ...
roles_and_tenants_tested: ...
new_findings: ...
confirmed_findings: ...
needs_verification: ...
scanner_failures: ...
excluded_by_safety_policy: ...
cleanup_status: ...
release_gate_decision: ...
owner_and_review_timestamp: ...
~~~

**Không điền “0” thay cho “NOT_RUN” hoặc “UNKNOWN”.** Việc chưa đo một chỉ số khác với đo được giá trị bằng 0.

### 29.8. Rubric nghiệm thu

| Tiêu chí | Đạt khi |
| --- | --- |
| Chọn đúng công cụ theo điểm quét | Pre-commit nhanh, PR review, build sâu, staging runtime |
| Đủ scope | Source/module/operation/role/tenant có mẫu số |
| Artifact identity | Commit, image digest và deployment được đối chiếu |
| Phản hồi sớm | Không đẩy toàn bộ active DAST vào mỗi commit |
| Kết hợp SAST/DAST | Không yêu cầu một tool chứng minh mọi thuộc tính |
| Auth/fixture | Positive baseline trước negative tests |
| An toàn | Không side effect thật, có fake dependencies và cleanup |
| Findings triage | Severity/confidence/verification tách riêng |
| Scan failures | Tool lỗi/partial không biến thành PASS |
| CI policy | Chặn confirmed blocker và quản lý alert pending/exception |
| Monorepo impact | Shared changes kích hoạt impacted consumers |
| Bảo vệ dữ liệu | Token/headers/secret không lộ qua artifacts |

## 30. Câu hỏi tự đánh giá

**Câu 1.** Vì sao Semgrep rules nhẹ thường phù hợp pre-commit hơn ZAP active scanning?

**Câu 2.** Pre-commit local hook được bỏ qua có làm CI security gate mất tác dụng không? Điều kiện nào phải có?

**Câu 3.** Khi quét working tree thay vì staged content, có thể xảy ra sai lệch gì?

**Câu 4.** Vì sao một PR chỉ sửa controller vẫn có thể làm sink SQL cũ trở nên nguy hiểm?

**Câu 5.** CodeQL luôn bắt buộc chạy sau khi artifact đã được đóng gói không?

**Câu 6.** Một CodeQL job exit 0 nhưng thiếu extraction module quan trọng có thể coi full pass không?

**Câu 7.** Vì sao phải lưu commit SHA và image digest khi đối chiếu SAST với DAST?

**Câu 8.** Build JAR thành công có đủ điều kiện chạy DAST chưa?

**Câu 9.** ZAP passive scan chứng minh những gì và không thể tự chứng minh những gì?

**Câu 10.** Điều kiện tối thiểu nào cần có trước khi bật targeted active DAST?

**Câu 11.** Tại sao mọi request ZAP trả 401 là scan health issue, không phải chứng cứ API an toàn?

**Câu 12.** Một token B nhận 403 khi đọc order A nhưng token B đã hết hạn. Đã chứng minh object authorization chưa?

**Câu 13.** Một API payment đang có kết nối nhà cung cấp thật. Nên kiểm thử DAST action ghi thế nào?

**Câu 14.** Một ZAP alert High Risk, Low Confidence tự đồng nghĩa confirmed High business impact không?

**Câu 15.** “New findings = 0” và “scanner failed” có thể cùng xuất hiện không? Gate xử lý thế nào?

**Câu 16.** Vì sao không nên cấp staging/admin secret cho PR từ fork chưa tin cậy?

**Câu 17.** Khi nào có thể chuyển DAST từ staging sang per-PR preview environment?

**Câu 18.** Nightly full scan bổ sung điều gì mà chỉ PR diff scan thường thiếu?

**Câu 19.** Một suppression cho finding FP cần những trường quản trị nào?

**Câu 20.** Một patch đã merge nhưng runtime staging vẫn dùng image cũ. Có thể đánh dấu FIX_VERIFIED không?

**Câu 21.** Vì sao Semgrep, CodeQL và ZAP có thể báo chung một root cause nhưng vẫn phải giữ mỗi source→sink path/asset?

**Câu 22.** SAST phát hiện hard-coded secret trong PR. Việc xóa literal khỏi PR có phải luôn đủ không?

**Câu 23.** Nếu API contract có 80 operations nhưng scanner chỉ thực thi 52 đúng auth, nên báo coverage ra sao?

**Câu 24.** Điều gì có thể xảy ra nếu CI cache một report bảo mật từ commit cũ rồi dùng cho commit mới?

**Câu 25.** Khi một active scan gây lỗi 5xx hàng loạt, bước đầu cần làm là gì?

**Câu 26.** Nếu ZAP test ghi dữ liệu đã dọn DB nhưng search index còn payload, tình trạng cleanup là gì?

**Câu 27.** Một rule Semgrep bị disable trong chính PR sẽ dùng rule ấy. Rủi ro quản trị là gì?

**Câu 28.** Vì sao không thể dùng công thức severity × confidence để quyết định release một cách máy móc?

### Đáp án gợi ý

1. Semgrep có thể phân tích mã nhanh không cần ứng dụng đang chạy; active DAST cần target, auth, quota và có rủi ro side effect.
2. Không, nếu **CI server-side** quét/kiểm tra commit thực và enforce policy; local hook chỉ là phản hồi sớm.
3. Working tree có thay đổi chưa staged hoặc khác snapshot staged, gây findings không khớp commit.
4. Source mới có thể làm dữ liệu user tới sink cũ; diff-only trên dòng mới có thể bỏ luồng source→sink.
5. Không. Có thể chạy CodeQL trên PR nếu extraction/build phù hợp; thời điểm dựa trên ngôn ngữ và hạ tầng.
6. Không. Cần báo **PARTIAL_COVERAGE/SCAN_FAILURE** theo mức bắt buộc và sửa extraction.
7. Để biết source đã phân tích có khớp binary/image đang chạy không, tránh kết luận sửa nhầm phiên bản.
8. Chưa. Cần deploy app có cấu hình, network, DB/IdP, account/fixture và scope được cấp phép.
9. Quan sát traffic/headers/cookie và chỉ dấu thụ động; không chứng minh mọi injection, BOLA, workflow hoặc route chưa truy cập.
10. Target/operations allowlist, test data/identities, fake integrations, request budget, stop conditions, cleanup và owner phê duyệt.
11. Auth chưa vào được các business paths; 0 alerts ở các response 401 không cho biết kiểm soát bên trong.
12. Chưa. 403/401 có thể xuất hiện trước object check; phải dùng token B hợp lệ và fixture rõ.
13. Dùng sandbox/mocks/fake payment sink được duyệt hoặc loại trừ khỏi active scan; không gửi thanh toán thật.
14. Không. Risk/Confidence của ZAP là metadata plugin; cần đối chứng và asset impact assessment.
15. Có. Báo **SCAN_FAILURE** và không pass vì không có dữ liệu phát hiện hợp lệ.
16. Code PR có thể tìm cách đọc/exfiltrate secret khi được chạy; phải tách trust boundary và quyền.
17. Khi preview được cô lập, có test IdP/data, egress/secret policy, quyền cấp phép và teardown có thể xác minh.
18. Full scan bao phủ code/module không đổi, ruleset mới, đường dữ liệu gián tiếp và nợ lịch sử.
19. Rationale, exact scope, reviewer, owner, thời hạn, evidence, điều kiện mở lại và quyền phê duyệt.
20. Không. Cần deploy đúng artifact rồi regression runtime theo asset/path.
21. Một root cause có nhiều callers, routes, roles, tenants và assets; sửa một path chưa chứng minh các path khác đã khắc phục.
22. Nếu secret thật đã lộ, thường cần **thu hồi/rotate** và xử lý lịch sử/artifact/log theo chính sách, không chỉ xóa dòng.
23. Báo **52/80 thực thi**, cùng số excluded/blocked và nguyên nhân; không gọi 80/80 hoặc 0 vulnerabilities.
24. Có thể tạo PASS giả cho mã chưa được scan; cache key phải ràng buộc source và config/rules/tool versions.
25. Dừng/giới hạn scan theo stop policy, kiểm tra sức khỏe và side effects, lưu diagnostics đã redact.
26. **CLEANUP_PARTIAL/FAIL**; cần xử lý index và chứng minh không còn tác động theo policy.
27. Gate có thể bị vô hiệu hóa bằng thay đổi chưa được reviewer tin cậy; ruleset/policy phải được pin và review.
28. Severity là tác động giả định, confidence là chất lượng bằng chứng; quyết định cần verification, exposure, asset, scan health và policy.

## 31. Checklist triển khai và tổng kết

Một trưởng nhóm triển khai có thể dùng checklist sau trước khi cho một pipeline làm release gate:

| Câu hỏi | Chấp nhận khi |
| --- | --- |
| **Pre-commit** chạy nhanh và có hướng dẫn? | Curated rules, feedback tốt, không đòi secret/runtime DAST |
| **PR** quét đúng commit và module impacted? | Diff + phân tích sâu khi cần, unit security tests |
| **CodeQL** có extraction đủ? | Database/language/module coverage được kiểm |
| **Build** tạo artifact có danh tính rõ? | Commit + image digest + dependency/config version |
| **Staging** đã được cấp quyền? | Host/route/method và owner/test account rõ |
| **ZAP** có positive authentication baseline? | Role/tenant/fixture đúng trước khi negative test |
| **Active scan** đã được duyệt? | Budget, allowlist, fake dependencies, stop/cleanup |
| **Scan health** là gate độc lập? | Lỗi công cụ/partial không báo PASS |
| **Severity/confidence/verification** lưu riêng? | Có evidence, reviewer và risk owner |
| **Reports/secrets** được bảo vệ? | Redact, ACL, retention, limited credentials |
| **Coverage** có mẫu số? | Files/modules/operations/roles/paths đã kiểm và chưa kiểm |
| **Sau sửa** được xác minh trên đúng deployment? | Regression từng required path và affected asset |
| **Nightly/periodic scans** có owner? | Bù blind spots của diff/PR và theo dõi nợ cũ |

### Bốn câu hỏi quyết định vị trí phép kiểm tra

1. **Có cần ứng dụng đang chạy không?** Nếu không, hãy cân nhắc đưa sớm vào pre-commit/PR/build.
2. **Có cần build/extraction đầy đủ không?** Nếu có, chạy ở PR CI/build với runner và dependency chuẩn.
3. **Có cần phiên, role, dữ liệu hoặc network thực không?** Nếu có, chuẩn bị integration sandbox hoặc staging/preview được phép.
4. **Thất bại nghĩa gì?** Luôn phân biệt **lỗ hổng, false positive, thiếu dữ liệu, lỗi công cụ và coverage chưa đạt**.

**Ghi nhớ:** **Trước commit** ưu tiên kiểm tra nhanh, ít phụ thuộc để lập trình viên sửa sớm. **Trên pull request** kiểm tra thay đổi và những đường dữ liệu/quyền bị ảnh hưởng, dùng Semgrep, CodeQL và security unit tests theo điều kiện. **Khi build** phân tích đủ source/module và gắn bằng chứng với artifact bất biến. **Sau triển khai thử** dùng ZAP và API tests trên ứng dụng đang chạy, với **phạm vi, danh tính, dữ liệu, side effect và cleanup được kiểm soát**. Luôn giữ **scan-health gate độc lập với finding gate**, đo coverage thực và chỉ coi bản sửa hoàn tất sau khi **từng đường quan trọng được xác minh trên phiên bản đã triển khai**.
