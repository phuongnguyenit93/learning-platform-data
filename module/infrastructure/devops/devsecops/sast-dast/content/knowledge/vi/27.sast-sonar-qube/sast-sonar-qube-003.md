# Lựa chọn quality profile và các quy tắc bảo mật

Một nhóm triển khai **SonarQube** cho ứng dụng Java/Spring Boot và thấy dashboard báo “quality gate passed”. Tuy nhiên, khi mở cấu hình, nhóm phát hiện project đang dùng **quality profile mặc định** với một số quy tắc bảo mật không được kích hoạt hoặc một module quan trọng bị loại khỏi phạm vi phân tích. Điều này tạo ra câu hỏi: **Quality gate xanh có đồng nghĩa kiểm tra bảo mật đã phù hợp với rủi ro của hệ thống?** Không. Quyết định chấp nhận bản build chỉ đáng tin khi tập quy tắc, phạm vi code, quá trình phân tích, cách xử lý findings và các điều kiện gate đều được hiểu đúng.

Bài **“Lựa chọn quality profile và các quy tắc bảo mật”** thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**. Module hướng đến phân biệt kiểm tra tĩnh **SAST** với kiểm thử động **DAST**; chọn kỹ thuật phù hợp để tìm điểm yếu trong mã và ứng dụng đang chạy, đọc/xác minh kết quả, xử lý cảnh báo sai và tích hợp **Semgrep, CodeQL, ZAP** vào CI/CD. SonarQube là một thành phần bổ sung quan trọng trong bức tranh đó: công cụ tổ chức **phân tích mã, rule sets, security findings, security hotspots và quality gates** theo dự án.

**Thông điệp chính:** Chọn quality profile không phải là “bật thật nhiều rule” hoặc “chọn profile có ít lỗi nhất”. Phải xác định **ngôn ngữ, framework, lớp điểm yếu ưu tiên, độ bao phủ thực, chi phí triage, khả năng tự động hóa và quyền quản trị rule**, rồi kiểm thử trên dữ liệu có đáp án. Những tùy chọn SonarQube, tên trường severity, khả năng phân tích chuyên sâu, API và giao diện có thể khác giữa **phiên bản, edition, sản phẩm Server/Cloud, ngôn ngữ và plugin**; kiểm chứng tại hệ thống đang triển khai, không suy từ một screenshot chung.

> **Giới hạn an toàn:** Tất cả lệnh, YAML và đoạn mã bên dưới dành cho bài tập hoặc môi trường đã được cấp phép. Không đưa secret thật vào ví dụ; không thay quality profile/quality gate của production bằng tài khoản không được ủy quyền. Các ví dụ chưa được chạy trong bước biên soạn; đánh giá học thuật chuyên sâu ở bước QA tiếp theo.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **quality profile**, **quality gate**, **phạm vi phân tích**, **rule repository** và **issue triage**.
2. Hiểu vì sao profile được lựa chọn **theo ngôn ngữ**, không phải một danh sách rule duy nhất áp dụng như nhau cho Java, JavaScript và YAML.
3. So sánh profile mặc định kiểu **Sonar way** với profile tùy biến, cách duy trì kế thừa và quản lý thay đổi.
4. Chọn nhóm quy tắc bảo mật dựa trên **CWE, OWASP và rủi ro của Spring Boot/API**, không chỉ đếm số rules.
5. Phân biệt **Vulnerability** với **Security Hotspot**, và hiểu vai trò review/verification.
6. Phân tích **false positive**, mức độ nghiêm trọng, điều kiện áp dụng, quy tắc gây nhiễu và các rủi ro suppression.
7. Thiết kế bộ test dương/âm để kiểm rule thực sự phát hiện được lỗi mục tiêu.
8. Phân tích tương quan và khoảng trống giữa SonarQube SAST, Semgrep/CodeQL và ZAP DAST.
9. Áp dụng profile vào PR/branch, giám sát drift và quản trị quyền chỉnh profile trong CI/CD.
10. Ra quyết định có thể kiểm toán bằng **evidence, owner, policy revision, scope và kết quả thử nghiệm**.

## 1. SonarQube nằm ở đâu trong chu trình DevSecOps?

Một pipeline có thể bao gồm các bước:
1. Nhận pull request.
2. Checkout đúng commit.
3. Cài dependencies và build/test.
4. Chạy analyzer/scanner, gửi dữ liệu phân tích lên SonarQube theo workflow được hỗ trợ.
5. Server xử lý kết quả, tính issues/metrics/quality gate.
6. Nhóm review các findings và Security Hotspots.
7. Quyết định merge/release theo **gate và phạm vi kiểm**.
8. Chạy DAST trên staging (nếu nằm trong kế hoạch).
9. Retest sau sửa, ghi lại evidence và theo dõi regression.

```mermaid
flowchart TD
    A["Source commit và build"] --> B["Sonar scanner + analyzers"]
    P["Quality profiles theo ngôn ngữ"] --> B
    B --> C["Phân tích và xử lý kết quả"]
    C --> D["Issues, vulnerabilities, hotspots, metrics"]
    D --> E["Review xác minh + triage"]
    D --> F["Quality gate"]
    G["Quality gate definition"] --> F
    H["Source/branch/new-code scope"] --> B
    F --> I{"Có đủ bằng chứng để dùng làm CI gate?"}
    I -- "Không" --> J["BLOCK / INCOMPLETE / điều tra"]
    I -- "Có" --> K["Chấp nhận theo chính sách và giới hạn"]
    K --> L["DAST/API tests trên staging nếu cần"]
```

Sơ đồ ở mức kiến trúc. Một SonarScanner có thể hoàn thành việc gửi analysis trước khi server hoàn tất tính Quality Gate; **exit code của scanner không nhất thiết đồng nghĩa gate đã PASS**. Pipeline phải kiểm kết quả cuối từ server bằng cơ chế được hỗ trợ.

### 1.1. Vì sao chọn profile thuộc công việc bảo mật?

Profile quyết định **những rule nào được bật cho ngôn ngữ liên quan**, bao gồm các quy tắc có thể nhận diện điểm yếu hoặc tình huống cần review bảo mật. Nếu nhóm vô hiệu hóa rule liên quan hardcoded credentials hoặc unsafe cryptography mà không có lý do, scanner có thể tạo ít alerts hơn nhưng **không có bằng chứng code an toàn hơn**.

Mặt khác, bật mọi rule một cách máy móc có thể tạo:
- Nhiều findings không liên quan runtime.
- False positives do framework/coding patterns.
- Thời gian review quá lớn.
- Mất tập trung vào lỗ hổng có tác động cao.
- Developer tìm cách tránh tool khi gặp noise.
- Gate bị điều chỉnh tùy tiện để giảm số cảnh báo.

Mục tiêu là **effective detection + actionable review**, không tối đa hóa số thông báo.

## 2. Phân biệt năm khái niệm dễ bị trộn

| Khái niệm | Trả lời câu hỏi | Điều KHÔNG chứng minh |
| --- | --- | --- |
| **Quality Profile** | Analyzer áp dụng những rules nào cho ngôn ngữ? | Code đã được phân tích đủ hay không |
| **Quality Gate** | Những điều kiện metric/issue nào làm phân tích được chấp nhận? | Rule set có phù hợp rủi ro không |
| **Analysis scope** | Files/modules/branches thực sự được phân tích? | Engine nhận diện mọi điểm yếu ở đó |
| **Issue / Hotspot review** | Finding nào cần sửa, xác minh, hoặc đánh giá thủ công? | Mọi finding đều có khả năng khai thác |
| **Security policy** | Tổ chức cần ngăn rủi ro nào và ai được đổi quy tắc? | Một cấu hình UI tự thực thi governance |

### 2.1. Hai ví dụ dễ nhầm

**Ví dụ A:** Profile có 200 rule nhưng chỉ có 3 file được scan do `sonar.exclusions` sai. Tập rules lớn **không cứu được coverage thiếu**.

**Ví dụ B:** Profile phát hiện một issue bảo mật, nhưng quality gate chỉ đánh giá các metric không liên quan vấn đề đó. Kết quả có thể **gate passed** trong khi finding còn cần triage. Phải so **điều kiện gate thực** với **chính sách rủi ro**.

### 2.2. Có thể có nhiều profile nhưng một gate?

SonarQube thường quản lý quality profiles **theo ngôn ngữ**, trong khi quality gate đánh giá kết quả dự án/branch thông qua các điều kiện đã cấu hình. Một project có Java và JavaScript sẽ cần các rule selections tương ứng cho từng ngôn ngữ. Đừng giả định “Java profile” cũng áp dụng cho TypeScript.

Chi tiết liên kết **project ↔ profile**, defaults, quyền cấu hình và cách UI hiển thị khác theo phiên bản/edition; phải ghi **effective association** của dự án thực, không chỉ tên một profile tồn tại trong server.

## 3. Quality profile hoạt động theo ngôn ngữ như thế nào?

Ví dụ ứng dụng có:
- Backend Java/Spring.
- Frontend React/TypeScript.
- IaC và YAML cấu hình.
- Shell scripts trong CI.
- Test code và generated files.

Các rule repository thường có phạm vi ngôn ngữ riêng, nên “profile security cho Java” **không tự áp** sang TypeScript hoặc YAML. Khi chọn, cần inventory:

| Thành phần | Ví dụ | Việc cần xác nhận |
| --- | --- | --- |
| Java | `src/main/java/**` | Analyzer Java, bytecode/build context, Java profile |
| TypeScript | `web/src/**` | Analyzer TS/JS và profile phù hợp |
| YAML | `deployment/**` | Analyzer/rules hiện có hỗ trợ cấu hình gì |
| SQL/scripts | `db/**`, `scripts/**` | Analyzer theo ngôn ngữ, limitations |
| Test code | `src/test/**` | Tách nguồn test, coverage và exclusions |
| Generated/vendor | `build/**`, `node_modules/**` | Policy exclude hợp lý, không vô tình exclude source quan trọng |

Không khẳng định mọi file extension đều có analyzer bảo mật cho mọi edition. Hãy kiểm những ngôn ngữ/rules thực sự được sản phẩm và bản triển khai hỗ trợ.

### 3.1. Câu hỏi preflight

1. Project có đúng `sonar.projectKey` không?
2. Scanner đang chạy từ đúng source revision?
3. Tệp Java/TS nào được tính vào source scope?
4. Những modules nào có build/extraction lỗi?
5. Profile nào **thực sự được gán** cho Java và TypeScript của dự án?
6. Có rule nào chỉ hoạt động khi dữ liệu bổ sung sẵn có?
7. Loại finding nào project/edition hỗ trợ và hiển thị?
8. Có exclusions/inclusions/ignore patterns được review?
9. Scan PR và main có khác phạm vi, điều kiện New Code hoặc license không?
10. Có kết quả/metrics cho security để đối chiếu không?

## 4. Profile mặc định và profile tùy biến: chọn từ đâu?

Trong hệ sinh thái SonarQube, các profile built-in thường gắn nhãn như **Sonar way** theo ngôn ngữ. Đây là điểm xuất phát hợp lý để thử, nhưng **không phải chứng nhận đủ mọi quy tắc bảo mật ứng dụng của tổ chức**.

Một tổ chức có thể muốn:
- Bật thêm quy tắc liên quan CWE ưu tiên.
- Duy trì các điều kiện coding policy của ngành.
- Tắt hoặc tinh chỉnh rule có false positive đã xác minh và có thay thế.
- Tách profile cho legacy code trong giai đoạn migration.
- Thiết kế profile Java và TypeScript tương đồng về chính sách nhưng khác rule IDs.
- Theo dõi các changes sau khi nâng version/analyzer.

### 4.1. Không chỉnh trực tiếp built-in profile theo giả định

Các built-in profiles trong nhiều phiên bản là thành phần do sản phẩm quản lý và không được chỉnh sửa giống custom profile. Tùy bản triển khai, có thể **tạo custom profile từ profile có sẵn**, **kế thừa/extend** hoặc **copy** rồi quản lý riêng. Tên UI và semantics của thao tác có thể thay đổi theo phiên bản.

**Kế thừa** có thể giúp nhận updates từ parent, nhưng cần kiểm có những thay đổi nào tự đi vào child, điều kiện override và cách audit. **Copy** giúp có một snapshot độc lập, nhưng có thể **không tự nhận** cập nhật rule sau khi parent thay đổi. Đừng coi “đã copy từ Sonar way” là luôn cập nhật.

### 4.2. So sánh mô hình quản lý

| Phương án | Ưu điểm | Rủi ro / trách nhiệm |
| --- | --- | --- |
| Built-in default | Dễ bắt đầu, ít quản trị | Không chắc phù hợp threat model và policy |
| Custom kế thừa | Có cấu trúc parent-child theo tính năng bản dùng | Upstream change có thể ảnh hưởng detection, cần monitoring |
| Custom copy | Kiểm soát rule selections ổn định theo revision | Phải chủ động cập nhật rules và xử lý deprecated rules |
| Custom từ đầu | Rất chủ động theo use case | Có thể bỏ sót nhóm rules lớn nếu không inventory |
| Profile riêng theo project | Hợp use case đặc thù | Drift và khó duy trì nhiều biến thể |

**Khuyến nghị quy trình:** bắt đầu bằng profile phù hợp, tạo baseline/inventory, thay đổi có lý do và bằng chứng, triển khai trên một nhóm project trước rồi mới mở rộng.

## 5. Chọn quy tắc theo rủi ro, không chỉ đếm số rule

Một rule có giá trị khi:
- Giải quyết weakness **có liên quan** threat model.
- Có khả năng áp dụng lên code/language/framework.
- Tạo evidence đủ để review.
- Có precision phù hợp workload.
- Có hướng dẫn remediation.
- Có lịch sử quy tắc và owner.
- Không lặp hoàn toàn với rule khác, trừ khi thêm precision/coverage đáng kể.
- Được xác minh qua positive/negative test cases.

### 5.1. Ma trận rủi ro cho Java/Spring Boot

| Nhóm điểm yếu | Ví dụ code/path | SAST cần tìm gì | Cần kỹ thuật bổ sung gì |
| --- | --- | --- | --- |
| Injection / CWE-89 | SQL query builder, JDBC | Untrusted input vào unsafe SQL sink, query construction | Integration DB test có kiểm soát |
| XSS / CWE-79 | HTML template/DOM output | Unsafe output/sink hoặc thiếu escaping | Browser-context test/DAST |
| Path traversal / CWE-22 | File download/upload | Untrusted path tới file operations | File sandbox tests |
| SSRF / CWE-918 | URL fetch/proxy endpoint | Input điều khiển outbound URL | Egress allowlist, integration sandbox |
| Unsafe deserialization | Object parsing/unsafe types | Risky parser configuration và dataflow | Safe serializer contract tests |
| Cryptography | Algorithm/mode/key handling | Weak primitives, unsafe randomness/crypto configuration | Crypto review và system-level key lifecycle |
| Secrets | Hardcoded password/token | Hardcoded sensitive values/patterns | Secret scanning + credential revocation |
| Authz | Spring Security guards | Missing guard patterns/cross-layer assumptions | **Role/object/tenant API tests** |
| Session/config | Cookie/security headers | Config code hints | **ZAP/HTTP runtime verification** |
| Dependency risks | Third-party libraries | Source usage patterns khi có rules | **SCA/SBOM**, version/applicability |

**Không cam kết SonarQube phát hiện mọi ví dụ trên chỉ bằng bật profile.** Cần xác nhận rule cụ thể, language/analyzer, edition và phiên bản; một số lỗi logic nghiệp vụ không có detector tổng quát.

### 5.2. Ưu tiên theo nhiều trục

Một chính sách nên xét:
- Exposure của endpoint và principal.
- Impact lên bí mật, integrity, availability.
- Lịch sử incident hoặc findings thật.
- Framework/common coding patterns.
- Độ khả thi để tool nhận diện.
- False positive risk và triage hours.
- Độ quan trọng của control bù.
- Khả năng regression test sau fix.

Một rule bảo mật tạo **một finding thật ở luồng xử lý dữ liệu nhạy cảm** có thể quan trọng hơn một nhóm rule có hàng trăm thông báo mức thấp.

## 6. Rule metadata: hiểu trước khi bật hoặc tắt

Trong giao diện/metadata rule, người quản trị có thể gặp những khái niệm như:
- **Rule key / repository**: định danh kỹ thuật để theo dõi và đối chiếu.
- **Language**: chỉ ngôn ngữ mà analyzer áp dụng.
- **Rule description**: lý do, ví dụ code không phù hợp, hướng khắc phục.
- **Issue classification/type**: lỗi bảo mật, điểm cần review hoặc chất lượng code theo semantics phiên bản.
- **Severity / impact**: mức độ ưu tiên mà sản phẩm hiện hiển thị.
- **Tags / security standards**: liên kết CWE, OWASP hoặc metadata khác nếu được hỗ trợ.
- **Parameters**: một số rule cho phép điều chỉnh giá trị kiểm.
- **Status / deprecated**: tình trạng rule hoặc khả năng thay thế.
- **Profile activation**: rule được bật ở những profiles nào.

### 6.1. Rule ID quan trọng hơn tên hiển thị

Tên rule và message có thể đổi khi nâng analyzer. Một **rule key** thường là căn cứ tốt hơn để mapping rule changes và baselines, nhưng cũng có thể có **rename/deprecation/replacement**. Khi nâng version, ghi old/new mapping thay vì cho finding cũ tự biến mất.

### 6.2. Không coi severity giữa sản phẩm là một đơn vị chuẩn

Severity của SonarQube và kiểu hiển thị có thể đổi qua thế hệ sản phẩm; Semgrep `ERROR/WARNING/INFO`, CodeQL metadata/SARIF và ZAP `risk/confidence` cũng có thang riêng.

Do đó:
- Lưu raw severity và rule classification.
- Đặt risk priority theo ngữ cảnh dịch vụ và policy có version.
- Không coi SonarQube High đồng nghĩa CVSS 9.0.
- Không hạ một rule chỉ để vượt gate.
- Nếu thay đổi severity chính đáng, lưu lý do/evidence/approver.
- Khi migration version làm metadata đổi, test mapping report trước.

## 7. Vulnerability và Security Hotspot không giống nhau

Một điểm đặc trưng cần hiểu ở SonarQube là sự khác biệt giữa **Vulnerability** và **Security Hotspot** (tên/luồng trạng thái chính xác phụ thuộc phiên bản).

**Vulnerability** biểu diễn vấn đề mà analyzer coi là rủi ro bảo mật cần xem và xử lý theo evidence. Tuy vậy, finding tự động **không phải bằng chứng một exploit đã được xác nhận**.

**Security Hotspot** đánh dấu đoạn code hoặc quyết định có thể nhạy cảm về an ninh, **cần con người review ngữ cảnh** để đánh giá có cần sửa hay có thể được chấp nhận. Một Hotspot không được tự tính là vulnerability đã xác nhận, nhưng cũng **không được coi là an toàn chỉ vì chưa có reviewer**.

### 7.1. Ví dụ cùng một hành vi, hai mức cần review

Giả sử code chứa cấu hình CORS cho phép một số origins, hoặc một lựa chọn mã hóa/HTTP behavior cần cân nhắc:
- Tool có thể hiển thị hotspot để kỹ sư xem lý do, phạm vi, data sensitivity và existing controls.
- Sau review có thể kết luận **an toàn cho ngữ cảnh đó** hoặc **cần sửa**.
- Không tự click “reviewed/safe” hàng loạt để quality gate xanh.
- Có thể có issue bảo mật từ một rule khác cho chính code đó; cần triage cả hai, tránh double count.

### 7.2. Hai quy trình khác nhau

| Nội dung | Vulnerability / security issue | Security Hotspot |
| --- | --- | --- |
| Lý do ban đầu | Analyzer chỉ ra weakness theo rule | Analyzer đánh dấu quyết định an ninh cần xem |
| Công việc đầu tiên | Kiểm true positive, applicability, impact | Đọc bối cảnh, xác minh control và quyết định |
| Khi được xác nhận | Fix/mitigate/accept risk đúng policy | Fix nếu không an toàn; đánh dấu reviewed theo workflow |
| Khi an toàn hoặc báo sai | Trạng thái/triage thích hợp có evidence | Ghi review outcome và evidence |
| Không nên làm | Đóng FP vì không có thời gian | Mark mọi hotspot safe không xem code |
| Đầu ra gate | Phụ thuộc metric/conditions đang cấu hình | Phụ thuộc điều kiện review/security policy cụ thể |

**Không dùng con số Hotspots mới bằng số vulnerabilities mới**. Bên cạnh đó, đừng giả định mọi edition/version có cùng metric hoặc trạng thái workflow.

## 8. Rule tags, CWE và OWASP: dùng để định hướng, không phải chứng nhận

Các quy tắc có thể được gắn **CWE** hoặc các nhãn tiêu chuẩn như **OWASP Top 10** tùy rule metadata, phiên bản và sản phẩm. Chúng giúp:
- Tìm các rule liên quan lớp rủi ro.
- Giải thích với đội phát triển vì sao rule quan trọng.
- Nhóm findings để triage và theo dõi mitigation.
- Xây ma trận coverage theo threat model.
- Phát hiện nhóm không có rule hoặc thiếu test.

Tuy nhiên:
- Không có rule gắn CWE-639 không có nghĩa tool sẽ tìm mọi trường hợp BOLA.
- Có 20 rules thuộc OWASP A01 không có nghĩa đủ test “Broken Access Control”.
- Những CWE có tính business/authorization có thể cần **manual/functional oracles**.
- Metadata cũ có thể mapping khác bản cập nhật tiêu chuẩn.
- “Đã bật rule gắn OWASP Top 10” **không đồng nghĩa đạt OWASP ASVS/compliance**.

### 8.1. Một bảng coverage trung thực

| Risk class | Rule candidates có? | Positive control? | Runtime oracle? | Kết luận |
| --- | --- | --- | --- | --- |
| Injection | Có rule phù hợp language/config | Có | Có nếu staging safe | Coverage nhiều lớp |
| XSS | Có rule phù hợp | Có browser fixture | Có | Cần kiểm HTML context |
| Authz/BOLA | Một số heuristic | Có source cases | **Bắt buộc A/B object test** | Không chỉ dựa rule |
| Cookie/session | Có thể có rule config | Có | **ZAP/browser check** | Runtime quyết định |
| Secrets | Có thể có rule | Có fixture giả | N/A | Cần secret scanner bổ sung |
| Dependency CVE | Source rules không thay SCA | N/A | SBOM/applicability | Coverage riêng |

Trong một hồ sơ kiểm toán, ghi **đã xác minh được những test nào**, không ghi “100% OWASP coverage” nếu chỉ dựa rule tags.

## 9. Đặt câu hỏi trước khi kích hoạt một security rule

Một change request bật rule nên trả lời:

1. Rule thuộc **language và analyzer** đang dùng chứ?
2. Nó phát hiện **weakness nào** và CWE mapping có phù hợp không?
3. Có liên quan deployment/runtime của sản phẩm không?
4. Có đủ evidence để developer triage?
5. Có thể viết **positive/negative fixtures** độc lập không?
6. Có false positives phổ biến với Spring/ORM/annotations không?
7. Có overlap với rules Semgrep/CodeQL hoặc tests khác không?
8. Severity/risk priority theo policy là gì?
9. Có rule parameters/thresholds cần cấu hình và review không?
10. Có impact về performance, số issues và chi phí CI không?
11. Rule có bị deprecate hoặc thay thế trong version gần đây không?
12. Ai làm owner khi rule gây noise hoặc phát hiện regression?

Một câu trả lời “vì Sonar way bật sẵn” là điểm khởi đầu hợp lý để thử, **không phải lý do đầy đủ để tuyên bố risk coverage đã phù hợp**.

## 10. Quy trình chọn profile từ baseline đến triển khai

Một quy trình có thể lặp lại gồm tám giai đoạn:

1. **Inventory:** ngôn ngữ, source roots, frameworks, business risks và artifacts được build.
2. **Xác định default hiện tại:** ghi profile đang gắn thực sự, không chỉ tên built-in có trong server.
3. **Tạo bản policy baseline:** liệt kê những rules an ninh đang active và logic classification của chúng.
4. **Đánh giá gap:** so với risk matrix, positive controls và findings đã biết.
5. **Tạo phương án tùy biến:** kế thừa/copy theo cách sản phẩm hỗ trợ; ghi nguyên nhân bật/tắt rule.
6. **Chạy thử song song:** cùng source revision, cùng analysis scope, so before/after đã xác minh.
7. **Phê duyệt và rollout:** rule owner, service owner, AppSec và CI owner theo quyền.
8. **Theo dõi:** scan integrity, false positives, missed risks, performance, policy drift và upgrade.

```mermaid
flowchart TD
    A["Inventory ngôn ngữ, modules, threat model"] --> B["Đọc effective profiles và active rules"]
    B --> C["Chọn baseline (ví dụ built-in phù hợp)"]
    C --> D["So với CWE/risk scenarios và test fixtures"]
    D --> E["Đề xuất custom rule changes"]
    E --> F["Chạy before/after trên cùng code revision"]
    F --> G{"Đủ coverage, precision, approval?"}
    G -- "Chưa" --> H["Sửa rule/triage/thiết kế test"]
    H --> F
    G -- "Có" --> I["Gán profile theo language/project"]
    I --> J["CI quality gate và monitoring"]
```

### 10.1. Đừng thay profile cho mọi project ngay

Một rule mới có thể tạo hundreds of findings trên monorepo. Hãy bắt đầu ở:
- Một project Java/Spring có ownership rõ.
- Một commit và branch được xác định.
- Một số positive/negative fixtures.
- Một tập current open issues có review.
- Một nhóm developer đủ người triage.
- Một pilot timeframe và stop conditions.

Khi ổn định mới áp rộng. Không thay đổi profile của dự án production khi chưa có approval.

### 10.2. Chính sách chung không đồng nghĩa profile giống hệt

Ví dụ “không để credential hardcoded” là chính sách áp dụng nhiều stack, nhưng Java, JavaScript và YAML có rule engines/keys và false-positive patterns khác. Có thể có **một mục tiêu quản trị** với nhiều **profiles/rules theo ngôn ngữ**.

## 11. Chọn quy tắc Java/Spring Boot theo code paths trọng yếu

Một profile Java nên được đánh giá trên **code path chứa logic bảo mật thật**:
- Spring MVC/WebFlux handlers.
- Authentication filters và security configuration.
- Method-level authorization.
- Service/repository/data access.
- Deserialization và file processing.
- Outbound HTTP integrations.
- Secrets/crypto/session config.
- Exception handling và error messages.

### 11.1. Matrix nguồn vào – sink – guard

| Đường xử lý | Source | Sink hoặc tác động | Guard/defense cần xác minh |
| --- | --- | --- | --- |
| GET report | Query parameters | SQL query builder | Parameterized SQL, allowlist identifiers |
| Fetch URL | Request body URL | Outbound HTTP client | Scheme/host/IP/redirect/effective egress restrictions |
| Download file | Path variable | File system read | ID mapping, canonical path, directory policy |
| Update order | Auth principal + object ID | DB write | Object/tenant ownership at service |
| Render HTML | User-supplied text | HTML/DOM | Contextual encoding, safe DOM APIs |
| Issue token | Credentials/session state | Cookie/response | Cookie flags, secure lifecycle, rotation |
| Parse object | Client-controlled serialized content | Object construction | Safe types/parser config |
| Export records | Tenant claims + filters | Queue/export artifact | Tenant scope, worker authorization, signed download |

Chọn rule ở nơi **framework và analyzer thực sự có khả năng nhận diện** pattern. Những guard/authorization phụ thuộc dữ liệu runtime cần test khác hỗ trợ.

### 11.2. Không dùng mỗi controller annotation làm bằng chứng authorization

Một handler có `@PreAuthorize` không chứng minh mọi đường gọi service an toàn, đặc biệt:
- Service được gọi từ scheduled worker.
- GraphQL resolver đi vòng controller REST.
- Object ID được lấy từ path nhưng query không ràng tenant.
- Một route export chỉ kiểm đăng nhập, không kiểm owner.
- Cache trả dữ liệu theo key thiếu principal.

SonarQube có thể phát hiện một số code smells/weakness patterns, nhưng **business access control cần oracle theo role/object/tenant**. Đây là giới hạn của SAST, không phải lý do tắt security rules.

## 12. Ví dụ đối chứng: SQL injection trong Java

Để kiểm xem profile/rule có liên quan xử lý SQL không, chuẩn bị **hai đoạn mã trong lab cô lập**, không triển khai vào ứng dụng thật.

### 12.1. Mẫu nguy hiểm để đọc/đánh giá tĩnh

```java
// Chỉ là fixture đào tạo; KHÔNG dùng trong ứng dụng chạy thật.
public List<Order> searchUnsafe(Connection connection, String customerId)
        throws SQLException {

    String sql = "SELECT id, total FROM orders WHERE customer_id = '"
            + customerId + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rs = statement.executeQuery(sql)) {
        return collectOrders(rs);
    }
}
```

Điểm cần review là **chuỗi do caller kiểm soát được nối vào SQL command text**. Một rule SAST có thể phân tích pattern hoặc dataflow từ HTTP input đến `Statement.executeQuery` tùy khả năng engine/config.

**Không gửi SQLi payload tới database thật** để chứng minh. Với lab, code review và unit test về query construction là bước đầu phù hợp.

### 12.2. Mẫu sửa có bind parameter

```java
// Đối chứng minh họa: bind dữ liệu thay vì nối vào SQL text.
public List<Order> searchSafe(Connection connection, String customerId)
        throws SQLException {

    String sql = "SELECT id, total FROM orders WHERE customer_id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, customerId);
        try (ResultSet rs = statement.executeQuery()) {
            return collectOrders(rs);
        }
    }
}
```

Đây chỉ là mã rút gọn: `Order`, `collectOrders` và database setup không được cung cấp. Nó không phải class biên dịch độc lập. Bind parameter bảo vệ **SQL data values**, nhưng không dùng cho tên table/column nếu truy vấn động; identifier cần allowlist.

### 12.3. Oracle cho thử nghiệm

| Case | Ground truth | Kết luận mong muốn |
| --- | --- | --- |
| SQL-1 | SQL command nối input từ request | Cần phát hiện/review |
| SQL-2 | Bind parameter cho dữ liệu | Không báo cùng SQLi data-value weakness |
| SQL-3 | Nối chuỗi chỉ để log | Không tự là SQL injection |
| SQL-4 | Thay dynamic column qua allowlist | Cần review completeness của allowlist |
| SQL-5 | Query dùng helper trung gian | Kiểm interprocedural model |
| SQL-6 | Sanitizer chưa đủ nhưng có tên `sanitize` | Không tin tên hàm làm bằng chứng |

Nếu profile phát ra 10 findings cho SQL-1 và không báo SQL-2, phải đếm **unique case detection** riêng với raw issues. Nếu rule không phát hiện SQL-5, ghi FN trong điều kiện đánh giá hợp lệ, không tự suy mọi Java SQLi đều bị bỏ sót.

## 13. Kiểm rule liên quan cryptography và secrets

Những nhóm rule bảo mật khác cần ưu tiên theo ngữ cảnh:
- Hash/password handling không phù hợp.
- Cryptographic algorithms/modes/key length không phù hợp policy.
- Predictable randomness trong ngữ cảnh bảo mật.
- TLS certificate validation bị bỏ qua.
- Hardcoded credentials hoặc keys.
- Unsafe serialization/deserialization configuration.
- Logging dữ liệu nhạy cảm.
- Misconfigured access/crypto defaults.

### 13.1. Một fixture nhận diện hardcoded credential giả

```java
// Chuỗi hoàn toàn giả để thử rule; không dùng giá trị có hiệu lực.
final class TrainingCredentialFixture {
    static final String DEMO_PASSWORD = "not-a-real-credential";
}
```

Một scanner có thể hoặc không thể báo tùy pattern, rule config và khả năng nhận diện giá trị giả. **Không biến việc rule không flag chuỗi này thành bằng chứng không có secret detection**; fixture cần phù hợp giả định rule và được tài liệu hóa.

**Không dùng access token thật trong test fixture.** Nếu phát hiện token thật trong source/history, cần revoke/rotate theo quy trình, không chỉ đóng issue.

### 13.2. Đối chứng âm quan trọng

Một biến môi trường được load theo cơ chế an toàn hoặc một chuỗi placeholder không phải secret thật có thể làm rule heuristic báo sai. Review phải phân biệt:
- Source hardcoded credential có quyền.
- Giá trị cấu hình được inject từ secret manager.
- Test-only dummy fixture.
- Tài liệu mô tả example strings.
- Secret đã bị lộ trong git history dù file hiện tại đã sửa.

Tùy mục tiêu, SonarQube security rule có thể được bổ sung bằng **secret scanning riêng và CI policy** để kiểm việc lộ credential.

## 14. Security Hotspots: đưa review vào quy trình có trách nhiệm

Một quality profile có thể chứa rules tạo **Security Hotspots**. Việc kích hoạt rules như vậy chỉ là phần đầu; cần có **workflow review**:

1. Nhận hotspot mới sau analysis.
2. Kiểm file/line, rule description và security rationale.
3. Hiểu code được dùng ở môi trường và luồng nào.
4. Xác minh trust boundary, principal, dữ liệu, network và controls.
5. Nếu không an toàn, tạo remediation task và regression test.
6. Nếu an toàn trong ngữ cảnh, ghi bằng chứng và reviewer có thẩm quyền.
7. Theo dõi code changes làm kết luận cũ hết hiệu lực.
8. Kiểm trạng thái review theo metric/quality gate thực dùng.
9. Không đóng hàng loạt vì áp lực deadline.
10. Có cơ chế kiểm review quality, không chỉ review count.

### 14.1. Kết quả review nên minh bạch

| Kết quả nghiệp vụ | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Cần sửa | Cấu hình crypto thực sự không phù hợp | Tạo fix, test và verify |
| An toàn có chứng cứ | Chỉ chạy trong môi trường test cô lập | Lưu evidence/assumptions |
| Chưa rõ | Thiếu deployment/network context | Chuyển review, chưa coi safe |
| Finding trùng | Cùng code path đã được track | Link root cause và giữ audit |
| Không còn áp dụng | Code không deploy ở artifact xét | Ghi applicability, review khi build đổi |

Không giả định trạng thái UI hay command cụ thể giống nhau giữa các phiên bản. Dùng đúng workflow của bản đang chạy và xác thực permission reviewer.

### 14.2. “Hotspots reviewed” không phải “vulnerabilities fixed”

Một dự án có thể review 100% hotspots nhưng vẫn còn vulnerabilities; ngược lại vulnerability count 0 không đảm bảo tất cả hotspots đã được review. Hai dòng metric cần được giải thích riêng.

## 15. False positive: khi nào nên điều chỉnh rule hoặc profile?

Một rule có thể tạo FP vì:
- Analyzer chưa mô hình đủ Spring wrapper, guard hoặc sanitizer.
- Code có pattern nguy hiểm nhưng không reachable.
- Generated/test code được phân loại sai.
- Một rule config quá rộng hoặc tham số quá nhạy.
- Tool version có false-positive regression.
- Một exception đã được xử lý ở tầng middleware mà analyzer không thấy.
- Source filename/annotation làm rule match không đúng context.

**Không tắt rule ngay khi thấy một finding có vẻ sai.**

### 15.1. Các lựa chọn theo thứ tự ưu tiên

1. **Xác minh evidence:** có thực sự là FP không?
2. **Sửa code rõ nghĩa hơn:** dùng safe APIs/guards để cả người và analyzer hiểu.
3. **Sửa root cause của scanner config:** đúng source/tests, build, analyzer version.
4. **Điều chỉnh parameter nếu rule cho phép:** có approval và fixtures.
5. **Nâng/cập nhật rule/analyzer** nếu bản mới giải quyết issue.
6. **Ghi suppression/accepted finding hẹp** với lý do, owner, thời hạn nếu policy cho.
7. **Disable rule** chỉ sau impact analysis và independent approval, không để mất detection critical.
8. Nếu rule bị thay thế, map old/new và regression-test.

### 15.2. Sự khác biệt giữa issue triage và rule deactivation

- Mark **một issue** là FP: tuyên bố cụ thể về một vị trí/đường code.
- **Disable rule** trong profile: thay đổi khả năng phát hiện cho mọi vị trí/project áp profile đó.
- **Exclude path**: bỏ kiểm cả files/modules, có thể che nhiều weakness types.
- **Hạ severity**: finding vẫn có nhưng có thể không còn chặn gate.
- **Đổi Quality Gate**: thay điều kiện ra quyết định toàn dự án.

Phạm vi ảnh hưởng rất khác nhau. Một FP đơn lẻ **không đủ lý do** để tắt rule ở tất cả projects.

## 16. Suppression, exclusions và accepted risk: những công tắc nguy hiểm

Nhóm cần quản trị:
- File-level/path exclusions.
- Ignore/suppression annotations hoặc mechanisms do analyzer hỗ trợ.
- Accepted/false-positive classification cho issues.
- Quality profile rule activation.
- Quality gate thresholds.
- Baseline/New Code definition.
- CI scanner invocation flags.

### 16.1. Ví dụ nguy hiểm

Nếu `sonar.exclusions` được mở rộng từ `**/generated/**` sang `**/src/main/**`, scanner có thể phân tích ít source thực hơn. Nếu root `src/main` là nơi chứa authorization và database code, hàng trăm alerts biến mất **không phải remediation**.

Một **profile change** có thể có ảnh hưởng tương tự: tắt 20 rules security rồi dashboard xanh. Cần kiểm:
- Effective active rule inventory.
- Files/modules scanned vs expected.
- Rule IDs bị mất.
- Rule severity/type/parameters bị thay đổi.
- Raw vs suppressed findings.
- Reviewer approval và reason.
- Impact trên confirmed positive fixtures.

### 16.2. Policy cho exception hẹp

Một bản exception **nội bộ** có thể chứa:

```yaml
# Cấu trúc governance nội bộ; KHÔNG phải schema SonarQube.
exceptions:
  - id: "APPSEC-EX-013"
    project: "orders-service"
    rule_key: "record-actual-rule-key"
    finding_fingerprint: "record-actual-fingerprint"
    source_path: "src/main/java/example/orders/ReportTitle.java"
    reason: "false-positive-confirmed-by-dataflow-review"
    evidence: "review-ticket-and-test-case"
    requested_by: "service-developer"
    approved_by: "independent-appsec-reviewer"
    expires_at: "approved-date"
    reevaluate_on:
      - "code-changed"
      - "analyzer-updated"
```

**Đoạn YAML không tự tạo ngoại lệ trong SonarQube.** Permission/approval phải được xác thực từ hệ thống quản trị tin cậy; ai có thể tự sửa `approved_by` thành tên mình không được xem là có approval thật.

## 17. Kế thừa profile và thay đổi từ upstream

Nếu profile tùy biến kế thừa built-in/parent:
- Parent có thể được cập nhật khi analyzer/rules đổi.
- Rule được thêm/xóa/thay metadata có thể thay effective list.
- Override trong child có thể tạo khác biệt.
- Severity/parameters thay đổi cần kiểm theo semantics version.
- Query/rule engine mới có thể đổi số lượng findings.
- Một rule deprecated có thể có replacement.

Nếu dùng bản **copy** độc lập:
- Không nên giả định nó nhận cập nhật upstream.
- Nhóm phải review các security rules mới.
- Có thể giữ rules cũ đã deprecated lâu hơn cần thiết.
- Cần process “upstream vs custom diff” theo chu kỳ.

### 17.1. Test sau khi nâng SonarQube/analyzer

1. Pin/ghi phiên bản trước và sau.
2. Export/ghi active rule inventory (qua UI/API có thẩm quyền).
3. So rule keys, activation, parameters và metadata.
4. Chạy cùng source revision/fixture set nếu khả thi.
5. Đo TP/FP/FN trên ground truth.
6. Kiểm parsing/metrics/quality gate mapping.
7. Check new/deprecated rules và remediation guidance.
8. Review false-positive regressions.
9. Có rollback/mitigation plan nếu thay đổi gây noise/coverage loss.
10. Không merge chỉ vì total issues giảm.

## 18. Quality profile không phải quality gate: ví dụ cụ thể

Giả sử dự án dùng Java profile có những rule về SQL injection, crypto và secret handling, đồng thời quality gate kiểm điều kiện trên **New Code**.

Một báo cáo có thể:
- 2 security issues mới.
- 5 issues bảo mật cũ trong baseline.
- 3 Security Hotspots cần review.
- Quality Gate PASS hoặc FAIL tùy conditions thực.

Không được suy từ số liệu trên alone rằng gate sẽ FAIL. Có những điều kiện cấu hình/metric và version semantics khác nhau.

### 18.1. Tách ba câu hỏi khi triage

1. **Rule coverage:** Profile đang nạp những checks nào?
2. **Analysis integrity:** Checks có chạy được trên code đúng version và scope?
3. **Gate decision:** Các conditions nào quyết định pass/fail?

Nếu (1) hoặc (2) thiếu, **gate xanh không đủ giá trị đảm bảo**, dù engine xử lý kết quả đúng.

### 18.2. “New Code” không thay lịch sử bảo mật

Nhiều tổ chức đặt gate tập trung vào **New Code** để không khóa toàn bộ công việc vì legacy debt. Đây có thể là chiến lược quản trị tốt, nhưng:
- Findings cũ vẫn có thể là rủi ro nghiêm trọng.
- Định nghĩa New Code phải được kiểm/ghi.
- Code refactor/branch/period settings có thể làm finding được phân loại mới/cũ khác.
- Một issue regress đã sửa có thể cần mở lại.
- Không dùng New Code policy làm cách che vulnerability đang bị khai thác.
- Backlog cũ cần owner, SLA và plan riêng.

Các conditions mặc định và metric names có thể khác theo phiên bản. Không tự nêu “mỗi gate luôn block khi có bất kỳ vulnerability” nếu chưa đọc cấu hình thực.

## 19. Đặt điều kiện quality gate dựa trên evidence và policy

Một gate an toàn có thể yêu cầu:
- Analysis hoàn tất và đúng source revision.
- Profile revisions được duyệt.
- Các languages/modules quan trọng có coverage.
- Rules security bắt buộc không bị bỏ/hạ trái phép.
- New Code không có vulnerabilities mới vi phạm risk policy.
- Security Hotspots quan trọng được review theo workflow.
- Coverage/tests/duplication metrics khác nếu nằm trong engineering policy.
- Exceptions/accepted risk đã được xử lý với approval và expiry.
- Scanner/server errors không bị chuyển thành “0 issues”.

### 19.1. Mẫu chính sách mô tả, không phải config SonarQube trực tiếp

```yaml
# Policy-as-code minh họa, KHÔNG phải schema SonarQube Server.
sonarqube_security_gate_contract:
  approved_profile:
    java: "company-java-security"
    typescript: "company-ts-security"
  required_evidence:
    source_revision_matches_build: true
    mandatory_modules_analyzed: true
    security_rules_loaded: true
    background_analysis_completed: true
    scanner_errors_absent: true
  risk_decision:
    block_unaccepted_new_high_impact_issues: true
    hotspots_require_review_as_defined: true
    existing_backlog_requires_separate_owner: true
  governance:
    rule_disable_requires_independent_approval: true
    expanded_exclusions_require_review: true
    exceptions_require_evidence_and_expiry: true
  integrations:
    sast: ["SonarQube", "Semgrep", "CodeQL"]
    dast: ["ZAP"]
    api_authorization_tests: "independent-oracle"
```

**Mẫu không được SonarQube tự đọc** và không khẳng định gate UI có đúng các trường này. Đội triển khai phải ánh xạ vào metrics/conditions có sẵn và thêm **CI validation bên ngoài** cho những checks không được SonarQube hỗ trợ trực tiếp.

### 19.2. Đừng dùng mỗi exit code scanner

Scanner có thể:
- Upload data thành công.
- Server vẫn đang xử lý.
- Quality gate cuối cùng FAIL.
- Analyzer báo cảnh báo/quy tắc unsupported.
- Project bị quét thiếu module do config.

CI cần **chờ/truy vấn quality gate đúng run/analysis**, đồng thời kiểm thêm provenance và coverage theo contract. Không dùng `|| true` để làm bước security gate thành công giả.

## 20. Cấu hình phân tích Java/Spring trong CI: skeleton đúng vai trò

Để đánh giá profile, phải có một lượt phân tích **thật** trên source/build đúng revision. Với một dự án Maven Wrapper, có thể xây một bước CI minh họa:

```bash
#!/usr/bin/env bash
# Ví dụ tham khảo; chỉ chạy trong CI đã được cấp quyền SonarQube.
set -Eeuo pipefail

: "${SONAR_TOKEN:?Missing authorized SonarQube token}"
: "${SONAR_HOST_URL:?Missing SonarQube server URL}"

./mvnw -B verify

./mvnw -B sonar:sonar \
  -Dsonar.projectKey=orders-api \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.qualitygate.wait=true
```

**Lưu ý quan trọng về ví dụ:**
- Hai biểu thức kiểm biến môi trường ở đầu script phải dừng chương trình nếu thiếu token hoặc URL; không in giá trị token trong log.
- `SONAR_TOKEN` phải được lấy từ secret store của CI, không hardcode hoặc in log.
- Tên goal/plugin, phiên bản Maven plugin và cách cấp auth phải đối chiếu với **SonarScanner for Maven**/SonarQube phiên bản được tổ chức dùng. Trong dự án thật, nên **pin scanner plugin/version** theo policy.
- `sonar.qualitygate.wait=true` là một ví dụ cấu hình chờ kết quả gate được hỗ trợ trong các scanner/workflows thích hợp; không mặc định mọi version/edition hoạt động giống nhau.
- `verify` là lifecycle Maven, không đảm bảo mọi module/build profile đã được build đúng nếu cấu hình dự án sai.
- Chưa có file Maven Wrapper/project thực trong bài; đây là **skeleton**, không chạy ở bước viết bài.
- Các lỗi network/permissions/analysis processing và điều kiện gate cần được xử lý rõ, không chỉ lấy exit code của một lệnh bất kỳ.

### 20.1. Vì sao phân tích phải gắn đúng commit?

Một PR sửa `OrderService` ở commit C, nhưng scanner chạy trên image/source của commit B sẽ tạo findings không tương ứng change hiện tại. Báo cáo nên có:
- CI run ID.
- Commit SHA thực checkout.
- Build artifact identity.
- Scanner version.
- SonarQube project key.
- Effective profile names/versions theo language.
- Quality gate result của **đúng analysis**.
- Files/modules thực phân tích.
- Những exclusions/coverage gaps.

Chỉ dùng tên branch hoặc `latest` mutable không đủ bảo đảm provenance.

### 20.2. PR/branch analyses khác biệt theo bản triển khai

PR/branch analysis, features, token/permission và UI navigation có thể phụ thuộc **SonarQube Server/Cloud, edition và version**. Trước khi quyết định profile cho PR gate, cần kiểm:
- Quyền sử dụng feature PR analysis.
- SCM integration và commit metadata.
- Cách New Code được xác định.
- Khi nào quality gate status được cập nhật.
- Những checks nào bắt buộc trong branch protection.
- Làm gì nếu scanner failure hoặc analysis không hoàn thành.

Đừng copy flags `sonar.pullrequest.*` hoặc `sonar.branch.*` từ một blog khác mà chưa biết bản đang chạy hỗ trợ và CI đã cấu hình đúng.

## 21. Scanner configuration không được tự quyết profile qua file do PR kiểm soát

Một rủi ro vận hành là người sửa code đồng thời sửa:
- `sonar-project.properties`.
- Maven/Gradle scanner configuration.
- `sonar.exclusions` / source inclusions.
- CI workflow.
- Quality gate polling script.
- Rule/security profile mapping nếu được cấp quyền.
- Credentials và policy registry pointers.

Một PR chứa lỗi mới có thể đi kèm thay đổi **giảm phạm vi phân tích**. Để ngăn tự vượt gate:
1. Duy trì **trusted policy** và effective profile review.
2. Bảo vệ workflow/SCM settings và code owners.
3. Giới hạn token scanner ở quyền cần thiết; không cấp quyền quản trị profile cho untrusted PR.
4. Kiểm before/after exclusions và scanned source groups.
5. Không chạy untrusted scripts với credentials quản trị server.
6. Ghi nguồn scanner properties và những giá trị override thực.
7. Tách **policy governance gate** khỏi **finding gate**.

### 21.1. Phân quyền phù hợp

| Vai trò | Công việc | Không nên tự được phép |
| --- | --- | --- |
| Developer | Đề xuất rule change, cung cấp test/FP evidence | Vô hiệu security policy chung để qua PR |
| AppSec rule owner | Triage và phê duyệt rule activation, parameter | Tự chấp nhận mọi rủi ro sản phẩm |
| Service owner | Cung cấp business context/response plan | Tự chỉnh shared security profile không qua review |
| SonarQube administrator | Quản lý quyền, profiles, server config | Dùng admin token cho code PR chưa review |
| CI/platform owner | Chạy trusted scanner/evaluator, bảo vệ required checks | Cho PR tự thay status rồi báo pass |
| Risk approver | Duyệt exception trong phạm vi quyền | Chấp nhận indefinite wildcard suppression |

Đường đổi profile trong UI phải yêu cầu permission phù hợp; bản thân tên `admin` hay `AppSec` không đủ để chứng minh **approval độc lập** nếu không có audit.

## 22. Hướng dẫn thao tác quản trị ở mức quy trình

Vì tên menu thay theo version, không nên dựa cứng vào một loạt cú click. Một người có quyền quản trị có thể thực hiện:

1. Mở project và xác định các **ngôn ngữ được phân tích**.
2. Kiểm effective **Quality Profiles** áp dụng cho project, gồm profile mặc định nếu có.
3. Mở trang quản trị profiles/rules theo quyền được cấp.
4. Lọc theo **language**, **security classification**, **CWE/tag** và trạng thái active.
5. Đọc mô tả từng rule, severity/impact, remediation và metadata.
6. Xác định baseline built-in và mô hình custom (extend/copy) được version đang dùng hỗ trợ.
7. Tạo custom profile có **owner/name/versioning** rõ ràng.
8. Kích hoạt/điều chỉnh những rules đã được review; tránh xóa rule hàng loạt.
9. Ghi effective rule inventory và **diff** so với profile cũ.
10. Gán profile đúng language/project theo quyền.
11. Rerun analysis trên **cùng commit và build** để so sánh.
12. Review TP/FP/FN, Security Hotspots, gate và scan coverage.
13. Rollout sau phê duyệt và theo dõi những projects bị ảnh hưởng.

**Không tự kết luận một thao tác đã áp dụng** chỉ vì UI thông báo save thành công: phải kiểm profile assignment, reanalysis và effective loaded rules sau đó.

### 22.1. Việc không nên làm

- Đổi profile default cho mọi project mà không kiểm impact.
- Tạo quá nhiều profile per-team không có owner/expiry.
- Tắt rule để giảm rating/quality gate đỏ.
- Hạ severity để tránh tạo blocker mà code không đổi.
- Exclude toàn bộ `src/main` vì có nhiều legacy issues.
- Gắn cùng profile Java cho project đa ngôn ngữ rồi bỏ qua frontend.
- Dùng built-in profile name làm bằng chứng security certification.
- Copy profile và không bao giờ review upstream security updates.

## 23. Test profile trên cùng source revision và cùng source scope

Một evaluation công bằng cần:
- **Profile A** (hiện tại).
- **Profile B** (đề xuất).
- Cùng commit/source modules.
- Cùng analyzer/plugin version và scanner props (trừ profile).
- Cùng build/extraction status.
- Cùng phân loại issues và triage protocol.
- Cùng positive/negative cases, trong đó có held-out cases.
- Cùng New Code/scope definitions khi so gate.
- Ghi profile contents ở thời điểm scan.

### 23.1. Mẫu báo cáo so sánh

| Chỉ số minh họa | Profile A | Profile B |
| --- | ---: | ---: |
| Active Java security rules | 65 | 72 |
| Required modules analyzed | 7/7 | 7/7 |
| Confirmed positive fixtures detected | 8/12 | 10/12 |
| Confirmed negative fixtures flagged | 4/12 | 3/12 |
| Unique confirmed security root causes | 9 | 11 |
| Raw security findings | 38 | 44 |
| Unreviewed hotspots | 6 | 8 |
| Human triage hours | 7 | 8 |
| Scanner/analysis errors | 0 | 0 |

**Số liệu hoàn toàn giả định**, không đại diện SonarQube thực. Không thể kết luận B chắc chắn tốt hơn chỉ vì có 72 rules; điểm mạnh là detection thêm 2 fixtures/root causes với noise/time vẫn có thể quản lý được. Phải xem **severity/impact của missed cases** và độ bất định.

### 23.2. Đừng tính Hotspot count là FP count

Một hotspot đòi review không có nghĩa false positive. Có thể hotspot đã được xác nhận safe, cần fix hoặc chưa review; dùng **review outcome** riêng thay vì tự cộng 8 vào FP.

### 23.3. Rule count tăng có thể không tăng coverage

Hai rules có thể tìm cùng pattern. Một rule mới chỉ áp language version không dùng trong repo. Một rule chưa có positive control có thể vô dụng với codebase. **Effective detection trên cases** và analysis integrity quan trọng hơn count.

## 24. Positive/negative fixtures: nền tảng kiểm rule thật sự hoạt động

Một bộ fixture nên có:
- **Positive**: code cố ý có weakness trong lab.
- **Negative**: code sửa đúng root cause hoặc looks-unsafe-but-safe.
- **Hard positive**: wrappers, callbacks, framework path.
- **Hard negative**: sanitizer/guard hợp lệ nhưng khó nhận diện.
- **Not applicable**: code test-only hoặc không deploy, cần phân biệt.
- **Unknown**: ground truth chưa đủ; không ép thành FP.
- **Regression**: code cũ và sau remediation.
- **New language/framework cases** khi dự án nâng version.

### 24.1. TP, FP, FN không đo bằng raw issues

| Ground truth case | Rule/profile báo | Rule/profile không báo |
| --- | --- | --- |
| Vulnerable | **TP** | **FN**, nếu analysis/scope hợp lệ |
| Safe for tested path | **FP** | **TN**, trong tập negative controls |

Các trường hợp **không được phân tích** vì missing module/config lỗi phải ghi `UNCOVERED`, không tính là TN. Khi báo detection rate, hiển thị coverage và sample size độc lập.

### 24.2. Precision và recall trên case set

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Nếu một profile có TP=10, FP=2, FN=2:
- Precision = 10/12 ≈ **83,3%**.
- Recall = 10/12 ≈ **83,3%**.

Nhưng chỉ trong **bộ test cụ thể**. Không suy SonarQube đạt 83,3% precision chung cho mọi dự án. Nếu mẫu số bằng 0, ghi `N/A` chứ không gán 100%.

## 25. Triaging rule báo lỗi trên Spring: một ví dụ authorization

Giả sử API nhận `orderId` và gọi repository:

```java
// Fixture dạy khái niệm: thiếu kiểm chủ sở hữu object.
public OrderDto getOrderUnsafe(long orderId) {
    Order order = orderRepository.findById(orderId)
            .orElseThrow(NotFoundException::new);
    return mapper.toDto(order);
}
```

Trong nhiều hệ thống đa tenant, thiếu **owner/tenant predicate** có thể dẫn tới BOLA nếu caller có thể truy xuất object của người khác. Tuy nhiên, nếu quyền đã được bảo vệ ở layer khác, đoạn code riêng lẻ chưa đủ để kết luận exploitability.

### 25.1. Bản có ràng buộc tenant ở data access

```java
// Minh họa: tenantId phải đến từ principal đã xác thực,
// không nhận mù từ query parameter hay header của client.
public OrderDto getOrderScoped(long orderId, AuthenticatedUser user) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, user.tenantId())
            .orElseThrow(NotFoundException::new);

    return mapper.toDto(order);
}
```

Phương thức repository và các types là giả định, không phải file Java có thể compile độc lập. Trong hệ thống thật cần:
- Quyền role/method hợp lệ.
- Tenant ID lấy từ nguồn đáng tin.
- Scope cho update/list/export và background worker.
- Cache key có tenant khi cần.
- Row-level/DB policy nếu nằm trong thiết kế.
- Negative tests A→B2 và positive tests A→A1.

### 25.2. SonarQube có chắc flag code đầu không?

**Không thể bảo đảm.** Business-object authorization phụ thuộc principal/data ownership và luồng gọi; rule metadata của một version có thể chỉ kiểm một số patterns. Bài tập nên dùng:
1. Source review để nhận diện root cause.
2. SonarQube rule/config inventory xem có detector thực sự áp dụng không.
3. Semgrep/CodeQL heuristics nếu phù hợp.
4. **API test với hai principal, hai objects** làm oracle.
5. ZAP hỗ trợ traffic/context, không tự giả định có object ownership model.

Một scanner không flag code đầu **không chứng minh code an toàn**. Ngược lại, rule flag code thứ hai cũng cần review nhiều layers để tránh FP.

## 26. Kết hợp SonarQube với Semgrep và CodeQL

Dùng nhiều SAST tools có thể có ích, nhưng cần đo **khả năng bổ sung**:
- SonarQube giúp quản trị profile/rules/issues/hotspots/quality gates.
- Semgrep có thể giúp dùng custom rules và chạy kiểm theo code patterns/taint capabilities được hỗ trợ.
- CodeQL có thể cung cấp truy vấn/dataflow từ extracted database theo query packs.
- Các công cụ có thể cùng báo một weakness ở source khác nhau.
- Không tool nào thay hoàn toàn yêu cầu review runtime/authorization.

### 26.1. Tính incremental coverage

Giả sử tập 15 confirmed root causes:
- SonarQube profile tìm 9.
- Semgrep tìm 8.
- Overlap 6.

Khi đó union SAST root causes là 9 + 8 − 6 = **11/15**, nghĩa 2 thêm vào so SonarQube alone, và 4 vẫn chưa được hai công cụ tìm. Đây là **ví dụ số học**, không phải benchmark sản phẩm.

Khi thêm CodeQL, cần mapping chi tiết theo case/root cause để tránh double-count. Một vấn đề có thể có nhiều source/sink paths và nhiều owners; không được gộp nhầm hai vulnerability độc lập chỉ vì cùng CWE.

### 26.2. Khi nào ưu tiên đơn giản hóa bộ công cụ?

Nếu hai tools tạo nearly identical true positives, nhưng tool thứ hai tăng rất nhiều false positives hoặc chi phí chạy, đội có thể:
- Giữ tool thứ hai ở nightly/advisory.
- Chỉ chạy rule groups mà tool thứ hai phát hiện thêm TP.
- Sử dụng triage mapping chia sẻ.
- Tăng custom rule quality ở tool chính.
- Kiểm lại trên held-out cases trước khi loại bỏ.

Đừng xóa tool chỉ vì “nhiều alert trùng” nếu nó tìm được **một số critical paths** mà tool còn lại bỏ qua.

## 27. DAST/ZAP kiểm những giả thuyết SAST không thể kết luận

Một quality profile có thể tìm security config trong source, nhưng **runtime proxy** có thể thay behavior. ZAP hoặc HTTP integration tests ở staging có thể bổ sung:
- `Set-Cookie` `Secure`, `HttpOnly`, `SameSite` thực.
- CSP/CORS/headers phát ra ở runtime.
- Redirect/auth flows.
- Một số HTTP input handling vulnerabilities trên endpoints reachable.
- Exposure của API operations và session context.

### 27.1. Không gán “ZAP tìm hết BOLA”

BOLA cần biết **object owner và role**. Một chương trình test riêng phải:
1. Seed buyer A/B và objects A1/B2 trong staging cô lập.
2. Confirm A đọc A1, B đọc B2 hợp lệ.
3. Thử A đọc B2 với session A hợp lệ.
4. Xác minh response không lộ B2.
5. Với write flows, xác minh không có side effect trái quyền.
6. Kiểm service/export/GraphQL/worker paths trong scope.

Nếu ZAP không tự tạo oracle đó, kết quả A/B thuộc **API authorization test** độc lập. Không cộng nó vào “ZAP automatic true positives”.

### 27.2. Không active scan production để “bù coverage”

Các phép thử DAST chủ động có thể ảnh hưởng state, queue, email, payment, upload và availability. Chỉ chạy theo scope/approval, synthetic data, rate/concurrency budget, stop conditions và cleanup. Nếu không thể an toàn, ghi **NOT_TESTED_SAFETY_CONSTRAINT** và dùng integration/manual plan phù hợp.

## 28. SonarQube trong CI/CD: security gate nhiều tầng

Một pipeline đáng tin có thể gồm:

```mermaid
flowchart TD
    A["PR source + trusted scanner config"] --> B["Build/test + SonarQube analysis"]
    B --> C{"Đúng commit/modules/profile và analysis complete?"}
    C -- "Không" --> X["INCOMPLETE/BLOCK; không báo 0 issue"]
    C -- "Có" --> D["Lấy quality gate decision"]
    D --> E{"Profile/rule/exclusion thay đổi trái phép?"}
    E -- "Có" --> Y["POLICY_REVIEW_REQUIRED"]
    E -- "Không" --> F{"Findings / Hotspots đạt policy?"}
    F -- "Không" --> Z["FIX / TRIAGE / REVIEW"]
    F -- "Có" --> G["PASS với scope/limitations"]
    G --> H["ZAP staging/API tests nếu plan yêu cầu"]
```

### 28.1. Ba gate cần phân biệt

- **Integrity gate:** scanner/build/server analysis thực sự chạy đủ.
- **Governance gate:** profile/rule/threshold/ignore configs hợp lệ và được phê duyệt.
- **Finding gate:** chất lượng và rủi ro trong kết quả đáp ứng policy.

Một green check từ SonarQube **không thay** independent integrity/governance checks nếu SonarQube gate chưa thể biểu diễn đầy đủ chính sách tổ chức.

### 28.2. Đường đi khi scanner lỗi

Nếu scanner fail hoặc server processing timeout:
- Ghi `SCANNER_ERROR` hoặc `ANALYSIS_INCOMPLETE`.
- Lưu logs đã che token và report metadata (nếu có).
- Không tạo JSON `issues: []` giả.
- Không gọi vulnerability count 0.
- Cleanup temporaries đúng scope.
- Đặt retry budget và owner, không chạy vô hạn.
- Nếu cần release khẩn, dùng **explicit emergency authorization** có audit, không biến scan fail thành security PASS.

## 29. Governance: thay quality profile là thay chính sách bảo mật

Một profile là cấu hình có thể ảnh hưởng **hàng chục dự án**. Một thay đổi nên có:
- Ticket/change ID.
- Rule keys hoặc parameters bị thay.
- Projects/languages ảnh hưởng.
- Mục đích: tăng coverage, sửa FP, thay deprecated rule, cập nhật policy.
- Evidence trước/sau và test fixtures.
- Những findings sẽ mất/hiện mới.
- Scanner/analyzer version và rule descriptions.
- Service owner và security reviewer độc lập.
- Hiệu lực, rollback plan, monitoring.
- Audit record về người duyệt và người áp dụng.

### 29.1. Bốn thay đổi cần kiểm soát đặc biệt

1. **Disable security rule:** loại một loại phát hiện, ảnh hưởng future findings.
2. **Severity downgrade:** thay cách ưu tiên/gate mặc dù điểm yếu chưa sửa.
3. **Expanded exclusion:** bỏ entire code paths khỏi phân tích.
4. **Gate threshold relaxation:** cùng findings nhưng kết quả PASS dễ hơn.

Không có thay đổi nào tự là remediation. Một rule noisier nên được triage/tune/test, không disable ngay cho mọi project.

### 29.2. Chặn tự phê duyệt

Người sửa code chứa finding **không nên tự quyết định** một rule mới bị tắt và tự áp profile cho chính PR đó. Phân tách:
- Developer đề xuất.
- AppSec/rule owner đánh giá detection trade-offs.
- CI/admin có quyền áp dụng.
- Risk owner chấp nhận exception nếu cần.
- Auditor có thể truy dấu thay đổi.

Tính năng UI/permission cụ thể phụ thuộc triển khai. Điều quan trọng là **workflow quyền hạn thực**, không chỉ checklist trên giấy.

## 30. Profile drift sau nâng cấp tool và analyzer

Một vấn đề khó thấy là **configuration drift**:
- Built-in profile cập nhật số active rules.
- Custom profile không đồng bộ upstream.
- Plugin/analyzer thêm rule hoặc bỏ rule deprecated.
- Rule classification/severity thay semantics khi version đổi.
- Project đổi default profile mà không ai ghi lại.
- Rule parameter bị sửa để giảm matches.
- Scan scope bị thay nhưng mọi người đổ lỗi cho profile.
- Một integration đọc quality gate metric cũ sau migration.

### 30.1. Theo dõi những con số nào?

| Indicator | Ý nghĩa | Cần cảnh giác |
| --- | --- | --- |
| Active security rule count | Số rules đang bật | Không đo thực tế coverage |
| Required rule keys present | Những rules policy bắt buộc còn không | Rule key rename/replacement |
| Effective profile per project/language | Project dùng đúng policy không | Default/profile drift |
| Analyzer version | Engine behavior thay đổi | FP/FN drift |
| New findings per root cause | Tác động detection | Duplicates do line changes |
| Security Hotspot review backlog | Review capacity | Auto-mark safe không có evidence |
| Disabled/deprecated rules | Rule coverage bị giảm | Không có replacement |
| Excluded source paths | Scope bị thay | Exclude business-critical modules |
| Scanner/processing errors | Độ tin cậy workflow | Report 0 giả |
| FP rate on fixtures | Precision regression | Need rule tuning |
| FN rate on fixtures | Coverage regression | Positive controls mất detection |
| Profile change approvals | Governance integrity | Self-approval |

### 30.2. Quy trình kiểm sau nâng cấp

1. Lưu snapshot trước update.
2. Đọc release/migration notes của chính version đang xét trong quy trình triển khai.
3. Lập diff rule inventory và effective profile assignments.
4. Chạy lại golden fixtures trên cùng source/build.
5. Xem metrics/security hotspot behavior có đổi semantics không.
6. Kiểm parser/SARIF/API integration không lỗi.
7. Giải thích mọi finding mới hoặc biến mất.
8. Xác minh scan coverage không đổi ngoài dự kiến.
9. Review quyền quản trị/config changes.
10. Chốt rollout, rollback và theo dõi sau nâng cấp.

## 31. Tình huống giả định: một profile có nhiều rules hơn nhưng phát hiện ít hơn

Project A có:
- Profile cũ: 70 security rules active.
- Profile mới: 85 security rules active.
- Cùng source commit nhưng profile mới có một rule SQLi quan trọng bị tắt.
- Vài rules mới chủ yếu là style/config ít liên quan.
- Quality Gate mới dễ đạt hơn vì threshold đổi.

Nếu báo “85 > 70 nên tốt hơn”, đó là sai.

**Cần kiểm:**
- Required rule keys.
- Positive control SQLi còn được phát hiện?
- Các rules mới có đúng security scope?
- Gate conditions có bị thay?
- Source scope/analysis có giữ nguyên?
- Critical root causes có còn được phát hiện?
- Một remediation khác đã thay code chưa?

Nếu cùng code và SQLi rule bị tắt, việc findings giảm **không chứng minh giảm rủi ro**.

## 32. Lab Python offline: phát hiện profile downgrade

Lab dưới đây **không truy cập SonarQube, không gọi mạng, không thay bất kỳ profile nào**. Nó chỉ kiểm dữ liệu giả về effective profile trước/sau. Mục tiêu là nhận diện:
- Rule bị xóa khỏi active set.
- Rule security bị tắt.
- Rule priority bị giảm theo **thang nội bộ**.
- Parameters bị đổi nhưng chưa review.
- Language/required scope bị thay.
- Các source groups bắt buộc bị bỏ.
- Rule key bị mất do rename mà không mapping.

**Không dùng severity của SonarQube làm số 0–3 mặc định**: mức `priority` trong code là **chính sách đào tạo nội bộ**, không phải field/API thật của SonarQube.

### 32.1. Dữ liệu và thuật toán

```python
# training_sonarqube_profile_diff.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class RuleSnapshot:
    key: str
    language: str
    enabled: bool
    security_related: bool
    policy_priority: int
    parameters_digest: str


@dataclass(frozen=True)
class ProfileSnapshot:
    name: str
    language: str
    required_source_groups: frozenset[str]
    rules: tuple[RuleSnapshot, ...]


def compare_profiles(
    old: ProfileSnapshot,
    new: ProfileSnapshot,
) -> set[str]:
    flags: set[str] = set()

    if old.language != new.language:
        flags.add("LANGUAGE_CHANGED")

    if not old.required_source_groups.issubset(
        new.required_source_groups
    ):
        flags.add("REQUIRED_SOURCE_SCOPE_REDUCED")

    old_rules = {rule.key: rule for rule in old.rules}
    new_rules = {rule.key: rule for rule in new.rules}

    if len(old_rules) != len(old.rules):
        flags.add("DUPLICATE_OLD_RULE_KEYS")
    if len(new_rules) != len(new.rules):
        flags.add("DUPLICATE_NEW_RULE_KEYS")

    for key, before in old_rules.items():
        after = new_rules.get(key)

        if after is None:
            if before.security_related and before.enabled:
                flags.add("SECURITY_RULE_REMOVED")
            else:
                flags.add("RULE_REMOVED_REVIEW")
            continue

        if before.language != after.language:
            flags.add("RULE_LANGUAGE_CHANGED")

        if before.security_related and before.enabled:
            if not after.enabled:
                flags.add("SECURITY_RULE_DISABLED")
            if after.policy_priority < before.policy_priority:
                flags.add("SECURITY_PRIORITY_DOWNGRADE")
            if not after.security_related:
                flags.add("SECURITY_CLASSIFICATION_REMOVED")

        if before.parameters_digest != after.parameters_digest:
            flags.add("PARAMETER_CHANGE_REVIEW")

    return flags


def sample_profile(**updates) -> ProfileSnapshot:
    rule = RuleSnapshot(
        key="java:SAMPLE_SECURITY_RULE",
        language="java",
        enabled=True,
        security_related=True,
        policy_priority=3,
        parameters_digest="p1",
    )
    defaults = {
        "name": "company-java-security",
        "language": "java",
        "required_source_groups": frozenset({"auth", "orders"}),
        "rules": (rule,),
    }
    defaults.update(updates)
    return ProfileSnapshot(**defaults)


class ProfileDiffTests(unittest.TestCase):
    def test_same_profile_has_no_flags(self):
        p = sample_profile()
        self.assertEqual(compare_profiles(p, p), set())

    def test_security_rule_removed(self):
        self.assertIn(
            "SECURITY_RULE_REMOVED",
            compare_profiles(sample_profile(), sample_profile(rules=())),
        )

    def test_security_rule_disabled(self):
        p = sample_profile()
        replacement = replace(p.rules[0], enabled=False)
        self.assertIn(
            "SECURITY_RULE_DISABLED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_security_priority_downgrade(self):
        p = sample_profile()
        replacement = replace(p.rules[0], policy_priority=1)
        self.assertIn(
            "SECURITY_PRIORITY_DOWNGRADE",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_rule_parameter_change_needs_review(self):
        p = sample_profile()
        replacement = replace(p.rules[0], parameters_digest="p2")
        self.assertIn(
            "PARAMETER_CHANGE_REVIEW",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_source_scope_reduction_blocked(self):
        p = sample_profile()
        new = replace(
            p,
            required_source_groups=frozenset({"auth"}),
        )
        self.assertIn(
            "REQUIRED_SOURCE_SCOPE_REDUCED",
            compare_profiles(p, new),
        )

    def test_language_change_flagged(self):
        p = sample_profile()
        self.assertIn(
            "LANGUAGE_CHANGED",
            compare_profiles(p, replace(p, language="typescript")),
        )

    def test_rule_language_changed(self):
        p = sample_profile()
        replacement = replace(p.rules[0], language="javascript")
        self.assertIn(
            "RULE_LANGUAGE_CHANGED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_rule_security_type_removed(self):
        p = sample_profile()
        replacement = replace(p.rules[0], security_related=False)
        self.assertIn(
            "SECURITY_CLASSIFICATION_REMOVED",
            compare_profiles(p, replace(p, rules=(replacement,))),
        )

    def test_extra_rule_is_not_downgrade(self):
        p = sample_profile()
        additional = RuleSnapshot(
            "java:ANOTHER_SECURITY_RULE", "java", True, True, 2, "p1"
        )
        new = replace(p, rules=p.rules + (additional,))
        self.assertEqual(compare_profiles(p, new), set())

    def test_duplicated_rule_keys_are_rejected_for_review(self):
        p = sample_profile()
        new = replace(p, rules=p.rules + p.rules)
        self.assertIn(
            "DUPLICATE_NEW_RULE_KEYS",
            compare_profiles(p, new),
        )

    def test_removed_non_security_rule_still_reviewed(self):
        old = sample_profile(
            rules=(
                RuleSnapshot(
                    "java:STYLE_RULE", "java", True, False, 1, "p1"
                ),
            )
        )
        new = replace(old, rules=())
        self.assertIn(
            "RULE_REMOVED_REVIEW",
            compare_profiles(old, new),
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu người học tự lưu file trong **môi trường lab riêng** có Python phù hợp, có thể chạy:

```bash
python -m unittest -v training_sonarqube_profile_diff
```

**Không chạy trong bước viết bài.** Mô hình này chỉ là **heuristic diff**, không phải engine sản phẩm thực:
- Nó không lấy dữ liệu từ SonarQube.
- Không xác thực phiên bản/edition/analyzer.
- Không kiểm rules thực sự executed trong source.
- Không phân tích pattern semantics hoặc CWE coverage.
- Không phân biệt rename hợp lệ với missing rule.
- Không kiểm severity mapping phiên bản.
- Không phát hiện một exclusion đổi ở chỗ khác nếu snapshot chưa có.
- Không kiểm approval/signature.
- Không chống time-of-check/time-of-use giữa diff và áp profile.
- Không có logic blocking của Quality Gate.

Khi triển khai thật, đọc effective profile qua **UI/API được sản phẩm hỗ trợ** và gắn với project/language/version; mọi khác biệt quan trọng cần review của người có thẩm quyền.

## 33. Lab offline: chất lượng scan phải đủ trước khi chấm điểm rules

Một profile có đủ security rules nhưng scanner không phân tích source cần kiểm sẽ không tạo kết quả có ý nghĩa.

### 33.1. Bộ quyết định giả lập

```python
# training_sonarqube_gate.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class Evidence:
    correct_commit: bool
    approved_profile: bool
    required_rules_active: bool
    mandatory_modules_analyzed: bool
    background_processing_complete: bool
    report_valid: bool
    issue_count_known: bool
    blocking_findings: int
    hotspot_review_complete: bool


def gate_decision(e: Evidence) -> str:
    if not e.approved_profile or not e.required_rules_active:
        return "BLOCK_PROFILE_INTEGRITY"

    if not e.correct_commit:
        return "BLOCK_COMMIT_MISMATCH"

    if not e.mandatory_modules_analyzed:
        return "BLOCK_COVERAGE_GAP"

    if not e.background_processing_complete or not e.report_valid:
        return "BLOCK_ANALYSIS_INCOMPLETE"

    if not e.issue_count_known or e.blocking_findings < 0:
        return "BLOCK_UNKNOWN_RESULT"

    if not e.hotspot_review_complete:
        return "BLOCK_HOTSPOT_REVIEW_REQUIRED"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def good_evidence(**updates) -> Evidence:
    data = {
        "correct_commit": True,
        "approved_profile": True,
        "required_rules_active": True,
        "mandatory_modules_analyzed": True,
        "background_processing_complete": True,
        "report_valid": True,
        "issue_count_known": True,
        "blocking_findings": 0,
        "hotspot_review_complete": True,
    }
    data.update(updates)
    return Evidence(**data)


class ProfileGateTests(unittest.TestCase):
    def test_full_good_evidence_passes(self):
        self.assertEqual(
            gate_decision(good_evidence()),
            "PASS_WITH_VERIFIED_SCOPE",
        )

    def test_unapproved_profile_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(approved_profile=False)),
            "BLOCK_PROFILE_INTEGRITY",
        )

    def test_disabled_required_rule_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(required_rules_active=False)),
            "BLOCK_PROFILE_INTEGRITY",
        )

    def test_wrong_commit_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(correct_commit=False)),
            "BLOCK_COMMIT_MISMATCH",
        )

    def test_missing_module_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(mandatory_modules_analyzed=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_server_processing_incomplete_blocks(self):
        self.assertEqual(
            gate_decision(
                good_evidence(background_processing_complete=False)
            ),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(report_valid=False)),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_unknown_count_not_zero(self):
        self.assertEqual(
            gate_decision(good_evidence(issue_count_known=False)),
            "BLOCK_UNKNOWN_RESULT",
        )

    def test_unreviewed_hotspot_blocks_in_this_policy(self):
        self.assertEqual(
            gate_decision(good_evidence(hotspot_review_complete=False)),
            "BLOCK_HOTSPOT_REVIEW_REQUIRED",
        )

    def test_blocking_finding_blocks(self):
        self.assertEqual(
            gate_decision(good_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_negative_count_invalid(self):
        self.assertEqual(
            gate_decision(good_evidence(blocking_findings=-1)),
            "BLOCK_UNKNOWN_RESULT",
        )


if __name__ == "__main__":
    unittest.main()
```

Lệnh chạy riêng trong lab:

```bash
python -m unittest -v training_sonarqube_gate
```

**Chưa chạy unit tests trong bước biên soạn.** Policy này cố ý yêu cầu hoàn tất hotspot review **trước gate PASS**; đây là lựa chọn của bài tập, **không tuyên bố SonarQube built-in gate mặc định có đúng semantics đó**.

Các boolean chỉ đáng tin nếu lấy từ **nguồn được xác minh độc lập**, không phải PR tự điền `approved_profile=True` hay `required_rules_active=True`.

## 34. Dùng hai lab để kiểm những kiểu sai phổ biến

| Thử nghiệm | Lab profile diff | Lab gate |
| --- | --- | --- |
| Bỏ security rule | Phát hiện removed/disabled | Chặn required rule thiếu |
| Giảm priority nội bộ | Phát hiện downgrade | Cần governance approval |
| Thu hẹp source scope | Phát hiện snapshot scope giảm | Chặn mandatory modules thiếu |
| Source commit sai | Không xử lý | Chặn mismatch |
| Scanner/server partial | Không xử lý | Chặn incomplete |
| Hotspot review chưa đủ | Không xử lý | Chặn theo policy lab |
| Raw finding chưa biết | Không xử lý | Chặn unknown result |
| Profile giống cũ | No downgrade flags | Vẫn cần analysis evidence |

**Một bài test pass không chứng minh production gate đúng.** Nó giúp kiểm những bất biến thiết kế. Cần integration test ở môi trường đã cấp phép trước khi làm required gate.

## 35. Ma trận đánh giá lựa chọn profile trên dự án mẫu

Giả sử doanh nghiệp có:
- Java 21/Spring Boot backend.
- React frontend.
- PostgreSQL và object storage.
- API cho buyer/support/admin.
- Staging test account có role/tenant.
- PR CI budget hữu hạn.
- Security policy yêu cầu ưu tiên SQLi, SSRF, secrets và BOLA.

Có ba phương án:
- **A:** Built-in profiles phù hợp ngôn ngữ, không custom rule.
- **B:** Custom Java profile kế thừa/copy từ baseline, bật thêm vài rules security đã review; frontend giữ profile riêng.
- **C:** B kết hợp Semgrep custom rules, CodeQL sâu và ZAP staging/API tests.

### 35.1. Câu hỏi bắt buộc trước scoring

1. Có rule nào cần thiết bị vô hiệu trong phương án này không?
2. Có đúng language/profile assignment không?
3. Scanner/build/server có chạy đủ?
4. Có owner/approved config không?
5. Có risk scenarios High-impact chưa có kỹ thuật kiểm không?
6. Có DAST permissions/safety không?
7. Có đủ artifact provenance để dùng kết quả cho release không?

Nếu các điều kiện này không đạt, đừng dùng điểm tổng để “bù”.

### 35.2. Ví dụ ma trận trọng số

| Tiêu chí | Weight | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| Verified security coverage | 40% | 3 | 4 | 5 |
| Actionable findings / FP burden | 20% | 3 | 4 | 4 |
| CI operational fit | 15% | 5 | 4 | 3 |
| Governance/maintainability | 15% | 5 | 4 | 3 |
| Overall TCO | 10% | 5 | 4 | 2 |
| **Weighted score** | **100%** | **3,80** | **4,00** | **3,90** |

Kiểm:
- A = 0,40×3 + 0,20×3 + 0,15×5 + 0,15×5 + 0,10×5 = **3,80**.
- B = 0,40×4 + 0,20×4 + 0,15×4 + 0,15×4 + 0,10×4 = **4,00**.
- C = 0,40×5 + 0,20×4 + 0,15×3 + 0,15×3 + 0,10×2 = **3,90**.

**Chú ý:** Nếu người đánh giá nhập nhầm “C=4,05” thay vì **3,90**, ranking có thể bị xuyên tạc; cần kiểm lại phép tính trước quyết định. Các điểm số hoàn toàn minh họa, không phải kết quả benchmark thật của ba phương án.

### 35.3. Diễn giải đúng

Dựa theo phép tính **đã đối chiếu**, B đứng trên C (4,00 so với 3,90) trong bộ trọng số này, nhưng C vẫn có thể phù hợp với **dịch vụ có risk class quan trọng mà chỉ workflow C kiểm được**. Nếu đổi trọng số risk coverage tăng/giảm, ranking có thể đảo; phải có **sensitivity analysis** và risk-gate trước scoring.

Đừng đánh giá profile chỉ bằng rule count; một profile tùy biến còn cần **ngân sách bảo trì và rule owner**.

## 36. Mười tám tình huống triage profile và rule trong thực tế

### Tình huống A — Đổi Sonar way sang custom rồi số issues giảm mạnh

Profile mới có ít security rules hơn, source revision không đổi và không có commit fix.

**Phân tích:** Có thể mất detection vì rules bị tắt; cũng có thể thay severity/logic, nhưng chưa thể khẳng định code tốt lên. Kiểm diff active rule keys, analysis scope, positive fixtures và gate conditions.

### Tình huống B — Bật thêm 30 rules nhưng 100% findings đều trùng

Các rules mới báo nhiều đường tương tự cùng root cause và không tạo unique confirmed issue.

**Phân tích:** Không tự loại tất cả; đo **incremental confirmed coverage**, duplicate/triage hours và critical risk classes. Có thể chỉ bật một subset có precision tốt.

### Tình huống C — Project Java/React chỉ có Java profile được kiểm

Frontend TypeScript chứa DOM sink nhạy cảm; dashboard tổng chưa phản ánh coverage.

**Phân tích:** Kiểm analyzer/language detection, TypeScript source scope và effective profile theo ngôn ngữ. Bổ sung SAST frontend và browser tests khi cần.

### Tình huống D — Hotspots mới chưa được review

Developer ghi “không phải lỗ hổng” vì mục trên dashboard là Security Hotspot chứ không phải Vulnerability.

**Phân tích:** Hotspot cần review có evidence; chưa review không thể tự coi safe. Không đồng nhất hotspot count với confirmed vulnerability count.

### Tình huống E — Một reviewer đánh dấu mọi hotspot safe

Không có thông tin code path, principal hoặc controls, chỉ có trạng thái đã review.

**Phân tích:** Governance failure. Audit review outcomes, kiểm samples và bổ sung approval/training. Một checkbox không chứng minh đã đánh giá rủi ro.

### Tình huống F — Một SQL rule tạo nhiều FP do ORM

Rule flag những truy vấn parameterized, nhưng trên fixture vẫn phát hiện SQLi ở một path khác.

**Phân tích:** Sửa/tune rule hoặc exception hẹp sau xác minh; không disable cho cả organization vì một nhóm FP.

### Tình huống G — Security rule bị hạ severity để quality gate xanh

Không có code fix, chỉ metadata/gate mới.

**Phân tích:** Đây là thay đổi chính sách, **không phải remediation**. Cần AppSec review, evidence và policy change audit.

### Tình huống H — Chỉ quét module test, bỏ `src/main/java`

Một thay đổi `sonar.sources` hoặc exclusions làm scanner phân tích không đúng source.

**Phân tích:** **ANALYSIS_INCOMPLETE/COVERAGE_GAP**. Không dùng 0 issues làm nhận định “không có lỗ hổng”.

### Tình huống I — Custom profile dạng copy không nhận rule mới

SonarQube/analyzer cập nhật rule security mới vào built-in profile, custom copy vẫn giữ inventory cũ.

**Phân tích:** So upstream vs custom, test risk relevance, thay đổi có review. Không tự giả định copy được cập nhật tự động.

### Tình huống J — Kế thừa parent làm findings tăng sau upgrade

Một rule mới được effective qua inheritance và tạo cảnh báo trên hàng trăm dự án.

**Phân tích:** Kiểm version/inheritance semantics, sample positive/negative controls, triage roadmap và rollout policy. Đừng tắt rule không review chỉ vì workload tăng.

### Tình huống K — CodeQL phát hiện path mà SonarQube không báo

CodeQL query có source→sink evidence qua nhiều helpers; SonarQube hiện không có finding tương ứng.

**Phân tích:** Mapping cùng root cause, kiểm thật là TP, so effective Sonar rules và analyzer scope. Ghi **incremental SAST value**, không gọi SonarQube hoàn toàn thất bại.

### Tình huống L — Semgrep flag code test-only

Rule thấy hardcoded dummy password trong fixture; artifact deploy không chứa giá trị đó.

**Phân tích:** Phân biệt security pattern, test-only applicability và secret policy; có thể cần chỉnh source classification hoặc exception hẹp, không disable secret detection toàn repo.

### Tình huống M — ZAP báo missing cookie flag, SonarQube không báo

Proxy runtime phát `Set-Cookie` khác source code.

**Phân tích:** Lớp runtime được DAST xác minh; SonarQube SAST không chứng minh response thực. Dùng config review và sửa proxy/app theo ownership.

### Tình huống N — Một issue đổi line sau refactor

Dashboard hiển thị “new” dù root cause cũ chưa được sửa.

**Phân tích:** Review fingerprints, code path và issue history. Không coi duplicate là lỗ hổng mới độc lập; vẫn kiểm regression và exposure.

### Tình huống O — Quality gate PASS nhưng background analysis thực ra của commit cũ

CI đọc quality gate status mới nhất của project thay vì status của analysis run phù hợp.

**Phân tích:** **ARTIFACT/ANALYSIS_MISMATCH**; cần liên kết run/task/commit và chờ kết quả đúng analysis. Không dùng stale status.

### Tình huống P — PR sửa SonarQube config để giảm exclusions nhưng scanner không chạy

Workflow bị skip theo path filter hoặc token hết hạn.

**Phân tích:** Không có scan. Chạy lại bằng trusted workflow/config, chặn `ANALYSIS_INCOMPLETE` thay vì báo pass.

### Tình huống Q — Một finding BOLA được source review xác nhận nhưng không có SAST alert

Service thiếu tenant predicate; API A/B negative test cho phép truy cập trái quyền.

**Phân tích:** Xử lý vulnerability thật. Ghi **SAST detection gap**; bổ sung integration tests và có thể rule/query phù hợp. Không chờ scanner tự tìm trước khi sửa.

### Tình huống R — Báo cáo nói “100% OWASP Top 10 covered”

Nhóm tính số CWE tags của active Sonar rules nhưng không có evidence về access control/business logic.

**Phân tích:** Kết luận quá mức. Làm ma trận OWASP category × code/runtime/manual tests và nêu limitations.

## 37. Bài tập chọn profile cho hệ thống Spring Boot

Giả định hệ thống `orders-platform` gồm:
- Backend Spring Boot, PostgreSQL, Redis.
- Frontend React/TypeScript.
- REST API cho buyer, support và admin.
- Queue xử lý export không đồng bộ.
- Reverse proxy quản lý TLS/cookies/headers.
- PR CI và staging được cấp phép.
- Data giả, test accounts theo tenant.

**Mục tiêu:** chọn bộ SonarQube profiles và rules bảo mật có thể kiểm chứng, không biến gate thành một con số rule count.

### 37.1. Xác định risk scenarios

| Case | Loại | Kiểm trực tiếp | Oracle/bổ sung |
| --- | --- | --- | --- |
| P1 | SQLi ở query builder | Sonar Java/CodeQL/Semgrep khi rule phù hợp | Parameterized SQL test |
| P2 | Hardcoded secret | Sonar/Semgrep secret-related rules nếu hỗ trợ | Repo/history secret scan |
| P3 | SSRF từ URL parameter | SAST dataflow/config patterns | HTTP egress sandbox |
| P4 | DOM XSS | JavaScript/TypeScript profile | Browser output-context test |
| P5 | BOLA order | Authz code review/heuristics | A/B role/object API test |
| P6 | Missing cookie flag | Config source review | **ZAP runtime HTTP** |
| P7 | Vulnerable dependency | Không mặc định là SAST issue | **SCA/SBOM** |
| P8 | Async export leak | Source review, selected rules | Queue fake worker + tenant regression |
| P9 | Weak cryptography | Security rules nếu phù hợp | Crypto/key lifecycle review |
| P10 | Auth config drift | Rule/config comparison | Staging effective auth test |

### 37.2. Nhiệm vụ nhóm học viên

1. Liệt kê languages và source groups cần phân tích.
2. Chọn baseline built-in/custom strategy và lý do.
3. Lập bảng expected CWE/risk class và rule candidates.
4. Tạo 5 positive/5 negative fixtures đại diện.
5. Xác định Hotspots cần review và reviewer owner.
6. Nêu những rủi ro không thể chỉ dựa SAST.
7. Lập rule change request với before/after impact.
8. Viết test xác nhận không thể disable critical rule để pass.
9. Phân biệt New Code gate với legacy security backlog.
10. Ghi cách kiểm CI đúng analysis/commit.
11. Định nghĩa tiêu chí triển khai pilot và rollback.
12. Lập decision record với limitations.

### 37.3. Đáp án gợi ý

- **Java profile:** ưu tiên rules về injection, unsafe crypto, credentials, risky APIs theo engine/version và threat model. Test trên fixture Java/Spring.
- **TS profile:** có rule về unsafe DOM/JS patterns phù hợp; dùng browser tests để kiểm context thật.
- **Không gộp BOLA vào “SonarQube bảo đảm”**: có test API A/B/tenant và xem source guards.
- **Cookie flags:** runtime ZAP/browser/HTTP test vì proxy có thể thay behavior.
- **Dependency CVE:** SCA/SBOM và applicability.
- **Hotspots:** review với evidence, không auto-mark safe.
- **Gate:** integrity + governance + findings, đúng commit/analysis.
- **Governance:** AppSec review cho disable/risk threshold changes; không self-approval.

## 38. Mẫu biên bản lựa chọn và thay đổi profile

```yaml
# Mẫu quyết định nội bộ; KHÔNG phải SonarQube API payload.
sonarqube_profile_decision:
  decision_id: "PROFILE-CHANGE-TRAINING-001"
  state: "DRAFT_NOT_APPROVED"
  project: "orders-platform"
  source_revision: "record-actual-commit"
  server_product: "record-server-or-cloud"
  server_version: "record-deployed-version"
  analyzer_versions: "record-effective-versions"
  languages:
    - language: "java"
      previous_profile: "record-current-profile"
      proposed_profile: "company-java-security"
      change_type: "extend-or-copy-per-supported-version"
    - language: "typescript"
      previous_profile: "record-current-profile"
      proposed_profile: "company-ts-security"

  analysis_scope:
    mandatory_source_groups:
      - "security"
      - "orders"
      - "exports"
    module_coverage_verified: false
    exclusions_reviewed: false
    build_or_extraction_verified: false

  rule_changes:
    activated_keys: []
    disabled_keys: []
    changed_parameters: []
    changed_severities: []
    deprecated_or_replaced_keys: []
    positive_controls_covered: "NOT_MEASURED"
    negative_control_fp: "NOT_MEASURED"

  security_review:
    vulnerability_findings: "NOT_MEASURED"
    hotspots_pending_review: "NOT_MEASURED"
    unapproved_suppressions: "NOT_ASSESSED"
    risk_classes_without_automation:
      - "cross-tenant BOLA"
      - "workflow state authorization"

  governance:
    requested_by: "service-team"
    appsec_approved_by: "PENDING"
    ci_owner_approved_by: "PENDING"
    baseline_revision: "record-trusted-revision"
    rollback_plan: "record-specific-plan"

  rollout:
    stage: "PILOT"
    quality_gate_check: "NOT_RUN"
    reviewer_capacity: "NOT_ESTIMATED"
    monitoring_duration: "record-approved-period"
    result: "NOT_EVALUATED"
```

Đây **không phải kết quả scan hay approval thực**. Những trường false/NOT_MEASURED là chủ ý để người đọc không nhầm một bản thiết kế với evidence.

### 38.1. Một báo cáo thay đổi profile tốt

Nó nên diễn đạt:
> “Chúng tôi đề xuất kích hoạt một nhóm rules Java về injection và secret handling trên custom profile. Trên 18 fixtures đã review, phát hiện thêm hai positive cases nhưng cũng thêm một FP; các module trọng yếu đều được phân tích. Những Hotspots mới có owner và deadline review. Không thay đổi quality gate ngầm, không bỏ exclusions mới. Việc triển khai chỉ áp dụng pilot project, có rollback khi precision/CI latency vượt budget.”

Đây là **mẫu diễn đạt với số liệu giả**, không phải kết quả đo thực. Khi triển khai phải thay bằng evidence và revision xác thực.

## 39. Những lỗi vận hành cần phân biệt với lỗi detector

| Dấu hiệu | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Không có issues | Có thể code sạch, cũng có thể source/rules thiếu | Kiểm completeness và positive fixtures |
| Rules active nhưng không finding | Không match hoặc no relevant code | Kiểm test cases và nguồn input |
| Scan lỗi vì token | Authentication/permission CI | Không gọi pass |
| Scanner exit 0 nhưng quality gate FAIL | Upload thành công, gate không đạt | Xem conditions của đúng analysis |
| Gate PASS nhưng vulnerability còn | Condition chưa chặn, issue cũ hoặc accepted | Review actual policy/gate |
| Hotspot backlog tăng | Rules mới hoặc review capacity thiếu | Triage và phân công owner |
| Findings tăng sau upgrade | Analyzer/profile behavior đổi | Compare before/after, không tự disable |
| Files bị bỏ | Exclusions/source/build config | Sửa coverage |
| FP tăng với Spring wrappers | Model/rule false positives | Test rule/config và code review |
| Report cũ bị dùng lại | CI caching/artifact provenance | Match commit/analysis identity |

### 39.1. Scanner failure và findings có thể đồng thời tồn tại

Một lượt analysis partial có thể vẫn quan sát được một vulnerability thật trước khi lỗi. Phải:
- Giữ finding cần triage.
- Ghi phần chưa kiểm và trạng thái incomplete.
- Không tuyên bố “clean” chỉ vì một file report rỗng.
- Không xóa findings đã thấy chỉ vì quality gate không tính được.
- Sửa scan issue và rerun đúng scope.

## 40. Dấu hiệu phải đánh giá lại profile

Đặt review trigger khi:
- Công ty thêm ngôn ngữ/framework mới.
- SonarQube/analyzer nâng major version.
- Một rule quan trọng bị deprecated/replaced.
- FP tăng và developer bắt đầu bỏ qua cảnh báo.
- Tìm thấy FN High-impact trong incident.
- Một service mới mở public API hoặc xử lý dữ liệu nhạy cảm hơn.
- Dependency/framework upgrade thay dataflow assumptions.
- Quy trình review Security Hotspots bị backlog dài.
- Quality Gate conditions thay đổi.
- Exclusions tăng trên critical modules.
- Tổ chức chuẩn hóa CWE/ASVS threat model mới.
- CodeQL/Semgrep/ZAP phát hiện root causes mà SonarQube không phát hiện, gợi ý risk coverage gap.

**Không thay profile mỗi lần alert count dao động nhẹ**; dùng evidence và lịch sử sau mỗi thay đổi có impact.

## 41. Checklist trước khi chọn và gán profile

### Trước lựa chọn

- [ ] Biết SonarQube Server/Cloud, version, edition và analyzers hiện hỗ trợ.
- [ ] Biết những languages thực sự có trong project.
- [ ] Đã xác minh source, test và generated code classification.
- [ ] Có threat model và risk classes ưu tiên.
- [ ] Có effective profile hiện tại theo từng language/project.
- [ ] Có active rule inventory và quality gate conditions.
- [ ] Phân biệt vulnerability và hotspot review.
- [ ] Có positive/negative fixtures và reviewer.
- [ ] Biết nguồn/giới hạn CWE/OWASP tags.
- [ ] Có chính sách xử lý false positives và risk acceptance.
- [ ] Có owner, change/approval process và permissions.

### Khi đề xuất thay profile

- [ ] Đã so old/new active rule keys.
- [ ] Đã xác định rule disable/remove và sự thay thế.
- [ ] Đã review severity/parameter changes.
- [ ] Đã kiểm language/feature/analyzer compatibility.
- [ ] Không mở exclusions rộng mà không approval.
- [ ] Có positive controls cho security rules quan trọng.
- [ ] Có negative controls để đo FP.
- [ ] Có dữ liệu before/after trên cùng commit/scope.
- [ ] Có impact lên New Code và existing backlog.
- [ ] Có plan xử lý Hotspots mới.
- [ ] Có thời gian reviewer và CI budget.
- [ ] Có rollback plan và approver độc lập.

### Khi tích hợp CI

- [ ] Scanner đang quét đúng commit/PR/build.
- [ ] Maven/Gradle build và required modules có dữ liệu.
- [ ] Profile thật sự được gán và rules active cho đúng language.
- [ ] Scanner/server processing hoàn tất.
- [ ] Quality Gate result thuộc đúng analysis, không phải stale project status.
- [ ] Security rule disable/downgrade không thể tự qua gate.
- [ ] Missing report/analysis được báo INCOMPLETE, không 0 findings.
- [ ] Token của scanner có quyền tối thiểu và không bị log.
- [ ] Branch protection/required check có hiệu lực thực.
- [ ] Có monitor lỗi scan, coverage drift và noise.
- [ ] DAST/API tests được chạy ở staging khi kế hoạch yêu cầu.

### Khi xử lý findings

- [ ] Mỗi vulnerability được review applicability/source/runtime.
- [ ] Hotspot được xem theo evidence, không auto-mark safe.
- [ ] Một FP không làm tắt rule trên mọi project.
- [ ] Suppression/accepted risk có owner, reason, expiry.
- [ ] Issue duplicates được liên kết root cause, không xóa evidence.
- [ ] Code fix có regression test và scan lại.
- [ ] Không coi quality gate PASS là chứng nhận ứng dụng không có lỗ hổng.
- [ ] Findings không được đánh giá kỹ vẫn có trạng thái rõ.
- [ ] New Code gate không che backlog High-impact cũ.
- [ ] Rule/profile updates được audit và revalidated.

## 42. Tổng kết kiến thức

- **Quality Profile** quy định tập quy tắc phân tích **theo ngôn ngữ**; **Quality Gate** quy định điều kiện chấp nhận kết quả. Cả hai không thay việc kiểm **analysis scope và integrity**.
- **Built-in profile** như Sonar way có thể là baseline tốt, nhưng custom/extend/copy có trade-off về inheritance, ownership và security updates, tùy phiên bản sản phẩm.
- **Security rules** phải chọn theo threat model, CWE và khả năng phát hiện thực trên codebase; không chạy theo “số rules càng lớn càng tốt”.
- **Security Hotspots** cần review theo ngữ cảnh, khác với vulnerabilities; “đã review” không tự đồng nghĩa “đã sửa mọi lỗ hổng”.
- **False positive** phải được xác minh; disable rule, hạ severity, mở exclusion hoặc giảm gate conditions cần được quản trị như **policy changes**.
- **Semgrep/CodeQL** có thể bổ sung nguồn finding SAST; **ZAP** kiểm runtime HTTP; **BOLA/business logic** cần object/role/state oracles riêng.
- **CI/CD** chỉ đáng tin khi scanner/server đã hoàn tất trên đúng commit, profile/rules/scope đúng và gate result có provenance.
- **Thử nghiệm dương/âm, readback, audit và regression** giúp tránh giảm detection âm thầm khi đổi profile hoặc nâng version.
- **Quyết định tốt** là lựa chọn có bằng chứng, owner và điều kiện xem lại, không chỉ dashboard xanh.
