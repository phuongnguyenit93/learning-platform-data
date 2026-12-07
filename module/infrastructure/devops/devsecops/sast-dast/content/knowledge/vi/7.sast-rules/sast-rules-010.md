# Quản lý phiên bản, chủ sở hữu và quy trình thay đổi bộ quy tắc

## 1. Vì sao bộ quy tắc SAST cần được quản trị như mã nguồn?

Trong module **DEVSECOPS_SAST_DAST**, các công cụ **Semgrep** và **CodeQL** tìm dấu hiệu lỗ hổng trong mã nguồn nhờ những quy tắc hoặc truy vấn được cấu hình. Khi áp dụng SAST trong CI/CD, bộ quy tắc trở thành một phần của cơ chế kiểm soát chất lượng và bảo mật: sửa một rule có thể làm thay đổi số lượng cảnh báo, mức độ ưu tiên và việc pull request được phép đi tiếp hay bị chặn.

Ví dụ, một rule phát hiện SQL injection có thể bỏ sót trường hợp mới nếu source/sink được mô hình hóa quá hẹp. Ngược lại, nếu mở rộng source mà không kiểm thử, rule có thể báo nhầm hàng trăm vị trí sử dụng truy vấn tham số hóa. Việc tăng severity từ WARNING lên ERROR còn có thể làm nhiều pipeline đang thành công chuyển sang thất bại dù mã nguồn không đổi.

**Bộ quy tắc là sản phẩm có phiên bản, người chịu trách nhiệm, kiểm thử, hồ sơ phê duyệt và kế hoạch khôi phục.** Chỉ thêm file YAML hoặc query vào kho chưa đủ để vận hành đáng tin cậy.

Mục tiêu của bài thuộc chương **Quy tắc SAST**:

1. Phân biệt phiên bản **công cụ**, **bộ quy tắc**, **từng rule**, **query pack**, **cấu hình kích hoạt** và **baseline**.
2. Thiết lập người sở hữu, người phản biện và quyền phê duyệt cho thay đổi rule.
3. Tổ chức quy trình đề xuất → viết rule → kiểm thử → đánh giá tác động → phát hành → theo dõi → rollback.
4. Xây dựng bộ test có mẫu **true positive**, **false positive**, ví dụ an toàn và biến thể ở nhiều framework.
5. Đưa quá trình cập nhật Semgrep/CodeQL vào CI/CD có kiểm soát; phân biệt lỗi của scanner với phát hiện bảo mật.
6. Quản lý ngoại lệ, thay đổi severity, rule ID, tài liệu hướng dẫn khắc phục và chỉ số chất lượng.

## 2. Các lớp phiên bản cần quản lý riêng

Một kết quả SAST không chỉ phụ thuộc mã đang quét. Nó còn phụ thuộc engine, rule, thư viện phân tích, phạm vi file và cấu hình thực thi:

~~~mermaid
flowchart TD
    A["Commit mã ứng dụng"] --> R["Lần chạy SAST"]
    B["Phiên bản scanner / CodeQL CLI"] --> R
    C["Rule pack / query pack + lockfile"] --> R
    D["Config: include, exclude, severity, options"] --> R
    E["Ngôn ngữ, build, framework, dependencies"] --> R
    R --> F["Findings, trace, SARIF/JSON"]
    F --> G["Baseline, triage, ngoại lệ và policy gate"]
~~~

| Thành phần | Ví dụ | Vì sao phải lưu phiên bản/nguồn gốc? |
| --- | --- | --- |
| **Scanner engine** | Semgrep CLI/engine, CodeQL CLI | Parser, dataflow và hành vi phân tích có thể thay đổi theo phiên bản |
| **Rule/query** | Rule ID Semgrep, CodeQL query ID | Xác định logic phát hiện, mẫu source/sink và hướng dẫn sửa |
| **Rule pack/query suite** | Bộ rule theo ngôn ngữ và mức rủi ro | Một release có thể thêm/xóa/sửa nhiều rule đồng thời |
| **Dependency của rule** | Semgrep registry rule, CodeQL library/query-pack dependency | Nguồn bên ngoài thay đổi có thể tác động kết quả dù code không đổi |
| **Cấu hình kích hoạt** | Path filters, exclude, severity, lựa chọn rule | Thay đổi phạm vi làm số finding tăng/giảm mà không sửa rule |
| **Build/extraction** | CodeQL database, lệnh build Java/TypeScript | Database thiếu module có thể dẫn đến false negative |
| **Baseline/triage** | Finding đã được xác minh, suppression | Giúp phân biệt nợ bảo mật cũ, cảnh báo sai và vấn đề mới |
| **Gate CI/CD** | Chính sách fail đối với finding mới | Quyết định hành vi pipeline, độc lập với việc rule có tạo finding hay không |

Một run có thể được nhận diện bằng bản ghi:

~~~text
repository: shop-monorepo
commit: 7ab12cd                 # minh họa
scanner: Semgrep
scanner_version: <approved-version>
ruleset: org-sast/1.4.2
ruleset_commit: <immutable-commit>
scope: services/orders + packages/common-auth
config_hash: <sha256-of-effective-config>
result: 3 findings, 0 scanner errors
policy: gate-high-confidence-new-findings/v2
~~~

Đây là **mẫu siêu dữ liệu minh họa**, không phải định dạng cấu hình mà Semgrep tự động yêu cầu. Các placeholder phải được thay bằng giá trị thật từ lần chạy; không tự điền phiên bản hay số liệu không được quan sát.

**Khả năng tái hiện** nghĩa là biết chính xác bộ mã, công cụ, rule, dependency và cấu hình đã dùng. Chỉ ghi “đã chạy Semgrep trên nhánh main” thường không đủ để giải thích vì sao hai lần quét cho kết quả khác nhau.

## 3. Phiên bản của rule và của cả bộ quy tắc

### 3.1. Rule ID là định danh, không phải số thứ tự ngẫu nhiên

Ví dụ rule IDs:

~~~text
org.python.subprocess-shell-true
org.java.sql-concatenation
org.javascript.dom-innerhtml-untrusted
~~~

Định danh nên **ổn định**, có namespace và mô tả mục đích cụ thể. Không tái sử dụng ID của rule đã ngừng hoạt động cho một kiểu lỗi hoàn toàn khác: làm vậy khiến báo cáo lịch sử, suppression và thống kê mất ý nghĩa.

Khi thay đổi rule:

- **Chỉnh thông báo/hướng dẫn** mà vẫn giữ ý nghĩa phát hiện: thường giữ ID.
- **Sửa false positive hoặc mở rộng biến thể** trong cùng loại rủi ro: thường giữ ID, tăng phiên bản của bộ quy tắc, ghi changelog.
- **Thay hẳn điều kiện, source/sink hoặc bản chất rủi ro**: cần đánh giá liệu có phải tạo rule ID mới và khai báo rule cũ được thay thế.
- **Chia một rule thành nhiều rule**: cần kế hoạch chuyển trạng thái, ánh xạ từ ID cũ sang ID mới và xử lý suppression/baseline.
- **Gộp nhiều rule**: giữ bằng chứng để người xem không hiểu nhầm finding “biến mất” là đã được sửa.

Không bắt buộc mọi công cụ đều có trường version cho từng rule. Có thể quản lý **phiên bản bộ quy tắc bằng tag/commit bất biến**, kèm changelog ánh xạ tới các rule ID bên trong.

### 3.2. Quy ước versioning thực dụng

Nhóm có thể chọn **Semantic Versioning** cho bộ rule nội bộ, nếu định nghĩa rõ “tương thích” nghĩa là gì đối với pipeline:

| Loại phiên bản | Ví dụ | Quy tắc tham khảo |
| --- | --- | --- |
| **MAJOR** | 1.x → 2.0.0 | Thay đổi không tương thích trong cấu hình, rule IDs, hợp đồng gate hoặc phạm vi có thể chặn hàng loạt |
| **MINOR** | 1.3.x → 1.4.0 | Thêm khả năng phát hiện/rule mới theo quy trình rollout được kiểm soát |
| **PATCH** | 1.4.1 → 1.4.2 | Sửa metadata, cải thiện độ chính xác nhỏ, giảm nhiễu không làm đổi hợp đồng đáng kể |

Đây là **quy ước của nhóm**, không phải chuẩn Semgrep/CodeQL bắt buộc. Một thay đổi được xem là “patch” về mặt mã vẫn có thể sinh nhiều cảnh báo mới; quyết định loại release nên xét **ảnh hưởng tới người dùng rule** và gate.

Ngoài version, ghi rõ **maturity**:

- **experimental**: đang nghiên cứu, dùng cho thử nghiệm/dry-run, chưa dùng làm điều kiện chặn.
- **candidate**: đã có test, đang đo trên kho đại diện; có owner xử lý cảnh báo.
- **stable**: được phê duyệt, đã xác định cách phản hồi và có thể dùng trong gate theo policy.
- **deprecated**: còn cho tương thích nhưng có hướng dẫn thay thế và thời điểm ngừng.
- **retired**: không còn kích hoạt; kết quả cũ và lý do ngừng được lưu.

Maturity không phải severity: một rule thử nghiệm có thể nhắm tới loại lỗi nghiêm trọng, nhưng chưa đủ dữ liệu để chặn CI ổn định.

## 4. Phân định vai trò và chủ sở hữu

Một bộ rule dùng cho nhiều service cần nhiều vai trò phối hợp, nhưng **mỗi quyết định vẫn phải có một đầu mối chịu trách nhiệm cuối cùng**.

| Vai trò | Trách nhiệm thực tế |
| --- | --- |
| **Rule owner** | Hiểu rule, bảo trì test, giải thích cảnh báo, quản lý phiên bản và đề xuất nâng maturity |
| **Security reviewer** | Kiểm tra mô hình đe dọa, source/sink/sanitizer, CWE, độ chính xác và ảnh hưởng bảo mật |
| **Language/framework reviewer** | Đối chiếu API thật của Java, Python, JavaScript…; kiểm tra rule với framework/driver đang dùng |
| **Developer/service owner** | Đánh giá cảnh báo trên code thực, khả năng sửa, tác động đến pipeline và phản hồi false positive |
| **CI/platform maintainer** | Quản lý runner, quyền truy cập, bộ rule được phép, cache, báo cáo và rollback |
| **Release approver** | Chấp thuận mở rộng rule hoặc tăng mức gate theo chính sách tổ chức |

Một mô hình RACI tham khảo:

| Công việc | Rule owner | Security reviewer | Service owner | CI/platform | Release approver |
| --- | --- | --- | --- | --- | --- |
| Viết và cập nhật rule | **R** | C | C | I | I |
| Kiểm thử positive/negative | **R** | **A** | C | I | I |
| Đánh giá tác động trên kho thật | **R** | C | **A** | C | I |
| Thay đổi gate phát hành | C | C | C | **R** | **A** |
| Rollback release rule lỗi | **R** | C | I | **R** | **A** theo chính sách |
| Rà soát ngoại lệ / suppression | C | **A** | **R** | I | I |

**R** = thực hiện; **A** = chịu trách nhiệm/phê duyệt cuối cùng; **C** = được tham vấn; **I** = được thông báo. Nếu thực tế nhóm nhỏ, một người có thể kiêm vai trò, nhưng cần tránh trường hợp người viết rule tự phê duyệt thay đổi có khả năng chặn toàn bộ pipeline mà không có kiểm tra độc lập.

Ví dụ metadata nội bộ có thể được quản lý trong **manifest riêng**, không sửa cấu trúc YAML dành cho công cụ:

~~~yaml
# security/rules-manifest.yml -- ví dụ schema nội bộ
rules:
  - id: org.python.subprocess-shell-true
    owner_team: appsec
    technical_reviewers: [python-platform, appsec-review]
    languages: [python]
    category: command-injection-review
    severity: WARNING
    maturity: candidate
    test_directory: security/rule-tests/python-shell
    documentation: security/docs/subprocess-shell-true.md
    introduced_in: "1.4.0"
    rollout: observe
~~~

Manifest này **chỉ có giá trị khi tổ chức có quy trình đọc/kiểm tra nó**; Semgrep và CodeQL không tự hiểu các trường owner_team, maturity hay rollout. Có thể dùng CODEOWNERS của nền tảng Git để yêu cầu review đường dẫn rule và manifest, nhưng CODEOWNERS một mình không xác minh độ chính xác học thuật.

## 5. Cấu trúc quản lý rule trong repository

Một cách bố trí minh họa:

~~~text
security/
├── sast/
│   ├── semgrep/
│   │   ├── python/
│   │   │   └── subprocess-shell.yml
│   │   ├── java/
│   │   └── javascript/
│   ├── codeql/
│   │   ├── python-queries/
│   │   │   ├── qlpack.yml
│   │   │   └── ...
│   │   └── java-queries/
│   ├── rule-tests/
│   │   ├── positive/
│   │   └── negative/
│   ├── rules-manifest.yml
│   ├── changelog.md
│   ├── baseline/
│   └── docs/
└── ci/
    └── sast-policy.yml
~~~

Đây là **cấu trúc đề xuất**, không phải đường dẫn có sẵn trong module này. Tên thư mục thực tế nên khớp cách công cụ tìm rule và test. Bất kỳ ai cập nhật rule đều phải có khả năng xác định:

1. File rule/query nằm ở đâu, bản phát hành nào đã bao gồm nó?
2. Tệp kiểm thử nào chứng minh rule phát hiện lỗi thật và không báo nhầm trường hợp an toàn?
3. Ai sở hữu rule, ai duyệt thay đổi và ai nhận phản hồi từ các service?
4. Rule đang chạy ở chế độ quan sát hay có thể chặn PR?
5. Có hướng dẫn xác minh, sửa lỗi và ngoại lệ hay không?
6. Muốn trở lại phiên bản cũ thì dùng tag/commit nào?

Nếu bộ quy tắc dùng riêng một repository, service tiêu thụ nên tham chiếu **release/tag hoặc commit bất biến đã được duyệt**. Nếu rules nằm trong monorepo, cần phân biệt commit cập nhật rules và commit ứng dụng, không để lệnh tự tải “latest” thay đổi hành vi CI mà không có review.

## 6. Phân loại mức độ ảnh hưởng của một thay đổi

Không phải mọi PR sửa rule đều có mức rủi ro như nhau.

| Loại thay đổi | Ví dụ | Nguy cơ/kiểm tra cần thiết |
| --- | --- | --- |
| **Metadata** | Sửa mô tả, liên kết CWE, khuyến nghị sửa | Bảo đảm không thay đổi cú pháp hoặc severity ngoài ý muốn |
| **Detection logic** | Thêm pattern, nguồn taint hoặc sink | Có thể tạo finding mới hoặc mở rộng false positive |
| **Sanitizer/model** | Thêm hàm được coi là làm sạch | Có thể tạo **false negative** nếu sanitizer quá rộng |
| **Severity/confidence** | WARNING → ERROR | Thay đổi ưu tiên và điều kiện chặn pipeline |
| **Scope** | Thêm language, path, module, framework | Tăng tải, mở rộng số nơi xuất hiện cảnh báo |
| **Rule disable/retirement** | Tắt một rule gây nhiễu | Có thể mất khả năng phát hiện lỗ hổng thật |
| **Engine/query pack upgrade** | Nâng Semgrep CLI, CodeQL CLI/library | Parser, trace, kết quả và hiệu năng có thể thay đổi |
| **Gate policy** | Chặn mọi finding mới mức high | Tác động trực tiếp vào tiến độ phát hành |

Một thay đổi “giảm cảnh báo” cần cùng mức xem xét như thay đổi “tăng cảnh báo” nếu nó làm mất khả năng phát hiện. Ví dụ rule taint gọi một hàm **validateNonEmpty** là sanitizer cho SQL injection có thể biến hàng loạt cảnh báo thành im lặng dù đầu vào vẫn được nối thành cú pháp SQL.

**Không đổi severity chỉ để làm pipeline xanh.** Severity của tool phản ánh phân loại kỹ thuật của rule; mức ưu tiên xử lý còn cần xét phơi lộ, reachability, dữ liệu bị tác động và bối cảnh nghiệp vụ. Nếu một finding không đúng, hãy sửa rule hoặc suppression hẹp có bằng chứng.

## 7. Quy trình thay đổi tiêu chuẩn

~~~mermaid
flowchart TD
    A["Đề xuất / bug report rule"] --> B["Xác nhận mục tiêu và owner"]
    B --> C["Viết rule, test và tài liệu"]
    C --> D["Kiểm tra cú pháp + positive/negative"]
    D --> E{"Đủ điều kiện?"}
    E -->|Không| C
    E -->|Có| F["Review bảo mật + review stack"]
    F --> G["Chạy so sánh trên kho đại diện"]
    G --> H{"Tác động chấp nhận được?"}
    H -->|Không| C
    H -->|Có| I["Release candidate / observe"]
    I --> J["Phê duyệt kích hoạt hoặc gate"]
    J --> K["Phát hành version bất biến"]
    K --> L["Theo dõi FP/FN, coverage, scan health"]
    L --> M{"Hành vi bất thường?"}
    M -->|Có| N["Rollback hoặc giảm phạm vi theo policy"]
    M -->|Không| O["Duy trì và rà soát định kỳ"]
~~~

### Bước 1 — Mở yêu cầu với mục tiêu rõ ràng

Yêu cầu thay đổi nên gồm: **loại rủi ro/CWE**, ngôn ngữ và framework, source/sink hoặc pattern, ví dụ code dễ mắc lỗi, các tình huống an toàn, lý do rule hiện tại chưa đủ và phạm vi dịch vụ dự kiến. Nếu thay đổi rule để xử lý false positive, cần lưu **finding gốc và bằng chứng code** cho kết luận FP.

Mẫu mô tả ngắn:

~~~text
Title: Detect Python subprocess.run(..., shell=True) for review
Risk: Shell invocation may interpret uncontrolled input
Rule ID: org.python.subprocess-shell-true
Owner: AppSec
Scope: Python services
Expected: Report calls using shell=True
Out of scope: Not a complete command-injection proof
Proposed maturity: candidate (observe)
Acceptance: Detect known positive, pass negative examples,
            classify new findings from representative repos
~~~

### Bước 2 — Chọn cách phát hiện và giới hạn

Quyết định xem cần **pattern matching**, **taint analysis**, **control/data flow** hay rule về API/config. Việc dùng taint analysis không tự làm rule chính xác hơn nếu source/sink/sanitizer chưa được mô hình đúng. Phải ghi rõ **điều rule khẳng định**:

- “Có lời gọi API đáng xem xét” khác với “đã chứng minh có lỗ hổng khai thác”.
- “Giá trị không đáng tin đi đến shell string” khác với “dữ liệu đến một API được gọi với argument array an toàn”.
- “Dữ liệu HTML chưa escape tại sink” phụ thuộc ngữ cảnh text node, attribute, JavaScript hay HTML markup.
- “ID từ request đi vào truy vấn tham số hóa” có thể an toàn cho SQL injection nhưng vẫn cần phân quyền đối tượng; không đánh đồng loại rủi ro.

### Bước 3 — Viết test trước hoặc song song với rule

Tối thiểu chuẩn bị:

| Nhóm test | Nội dung |
| --- | --- |
| **Positive** | Mã thực sự chứa mẫu nguy hiểm rule dự định phát hiện |
| **Negative** | Mã hợp lệ có cấu trúc gần giống nhưng an toàn |
| **Boundary** | Trường hợp rỗng, alias, wrapper, multiline, options và biểu thức lồng nhau |
| **Framework variants** | Các API/ngôn ngữ/framework được nêu là hỗ trợ |
| **Regression FP** | Mẫu mã từng bị báo sai, đã được xác minh |
| **Regression FN** | Mẫu lỗ hổng từng bị bỏ sót |
| **Performance** | Tệp lớn, repo nhiều module, thời gian và bộ nhớ cho phép |
| **Metadata** | Rule ID duy nhất, severity, message, CWE/reference, owner đúng |

Không thể chứng minh rule hoàn hảo qua một vài mẫu; nhưng nếu không có test negative, rule rất dễ biến thành cảnh báo “mọi nơi đều đáng ngờ”. Nếu không có test positive, một thay đổi sanitizer có thể khiến rule không còn tìm được lỗi thật.

### Bước 4 — Review độc lập và kiểm tra tác động

Reviewer cần kiểm tra code rule, test, bằng chứng FP/FN, tài liệu, mức severity, danh sách repository bị ảnh hưởng, scanner/query-pack version và hành vi của gate. Chạy cả **phiên bản hiện tại** lẫn **phiên bản đề xuất** trên **cùng commit, cùng tập file và môi trường** để tách tác động của rule khỏi thay đổi mã.

Ghi kết quả:

~~~text
Candidate: org-sast/1.5.0-rc.1
Baseline:  org-sast/1.4.2
Code commit: <same-commit>
Engine: <same-approved-scanner-version>
Repositories: <approved-representative-set>
New findings: <measured>
Resolved findings: <measured>
Potential false positives reviewed: <measured>
Scan runtime and memory change: <measured>
Decision: candidate / revise / reject
~~~

Các trường là **mẫu báo cáo**, không phải số liệu thực tế. Việc finding biến mất có thể do model tốt hơn nhưng cũng có thể do rule không còn chạy, build/extraction hỏng hoặc phạm vi bị rút hẹp. Vì vậy phải kiểm tra **scan health và coverage**.

### Bước 5 — Phê duyệt và phát hành theo giai đoạn

Đầu tiên phát hành ở chế độ **observe**, gắn owner triage và thống kê tỷ lệ TP/FP. Sau đó có thể chuyển **candidate → stable** và áp dụng gate có chọn lọc cho finding mới. Không nên nâng hàng loạt rule chưa được hiệu chỉnh thành điều kiện chặn ở mọi repository.

Khi phát hành, lưu **tag/commit bất biến**, changelog, manifest phiên bản, rule test outcome và tài liệu rollout/rollback. Bản release phải đủ để CI có thể tải đúng version, kể cả khi upstream registry đã thay đổi.

## 8. Ví dụ Semgrep: viết, thử và quản lý một rule nhỏ

Xét rule nhận diện việc gọi **subprocess.run** bằng shell trong Python:

~~~yaml
# Ví dụ file security/sast/semgrep/python/subprocess-shell.yml
rules:
  - id: org.python.subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: "Review subprocess.run with shell=True; avoid shell interpretation."
    pattern: subprocess.run(..., shell=True, ...)
~~~

Rule này tìm một **mẫu API cần review**, **không chứng minh đầu vào có thể khai thác command injection**. Một lời gọi với lệnh hằng có thể vẫn được rule báo; đó là giới hạn có chủ đích của rule pattern. Nếu muốn xác định luồng input không đáng tin, cần thiết kế rule taint theo source/sink tương ứng.

Trong test file Python dành riêng cho rule có thể đánh dấu expected finding bằng chú thích Semgrep:

~~~python
import subprocess

# ruleid: org.python.subprocess-shell-true
subprocess.run("echo demo", shell=True, check=True)

# ok: org.python.subprocess-shell-true
subprocess.run(["echo", "demo"], check=True)

# ok: org.python.subprocess-shell-true
subprocess.run(["echo", "demo"], shell=False, check=True)
~~~

Thực hành với Semgrep CLI đã được cài và **version đã được nhóm chấp thuận**:

~~~bash
# Quét mẫu mã Python với rule riêng.
semgrep scan --config security/sast/semgrep/python/subprocess-shell.yml security/rule-tests/python/

# Chạy chế độ kiểm thử rule; cú pháp/đường dẫn fixture cần phù hợp phiên bản CLI.
semgrep scan --test --config security/sast/semgrep/python/
~~~

Để test bằng chế độ hỗ trợ annotation, cần bố trí file rule/fixture theo quy ước test của **phiên bản Semgrep đang dùng**; đường dẫn trên chỉ là ví dụ sơ đồ và phải điều chỉnh cho cây tệp thật. Cần lưu output test và sửa test mỗi khi thay đổi phạm vi phát hiện.

### 8.1. Vì sao test negative khó hơn vẻ ngoài?

Một file có cùng API **subprocess.run** nhưng gọi với **shell=False** phải được phân biệt với trường hợp **shell=True**. Tuy nhiên, có những lỗi khác vẫn có thể tồn tại ở lệnh có arguments không an toàn. Vì vậy negative ở đây chỉ khẳng định **rule shell=True không được báo**, không chứng minh toàn bộ đoạn mã an toàn trước mọi kiểu injection.

Tương tự, Semgrep rule SQL injection không nên coi một hàm tên **sanitize** là barrier nếu chưa hiểu implementation. Một rule **source → sink** dùng sai sanitizer sẽ tạo false negative, đôi khi nghiêm trọng hơn việc rule pattern báo nhiễu.

### 8.2. Một PR thay đổi rule cần cập nhật những gì?

- Rule YAML, giữ ID nếu vẫn cùng mục tiêu hoặc ghi ánh xạ nếu thay.
- Bộ positive/negative/regression tests và phiên bản CLI xác minh.
- Manifest owner, maturity, severity và ngôn ngữ/phạm vi.
- Changelog nêu điều kiện phát hiện mới/mất đi.
- Báo cáo so sánh trên kho đại diện, xác định người triage finding mới.
- Kế hoạch observe, bật gate, ngoại lệ và rollback.

## 9. CodeQL: quản lý query, library model và query pack

Với **CodeQL**, đơn vị thay đổi có thể là:

1. **Query .ql** dùng để phát hiện vấn đề bảo mật.
2. **Library/model** mô tả nguồn, sink, dữ liệu đi qua API hoặc sanitizer.
3. **Query suite/config** quyết định truy vấn nào được chạy.
4. **Query pack** được định danh bằng tên và phiên bản, kèm dependency tới các pack khác.
5. **CodeQL CLI và cơ sở dữ liệu** được trích xuất từ bản build cụ thể.

Hai loại thay đổi cần phân biệt:

| Thay đổi | Ảnh hưởng ví dụ |
| --- | --- |
| Sửa query chỉ tìm một API cụ thể | Có thể thay đổi một nhóm finding |
| Sửa model của API thư viện chung | Có thể ảnh hưởng nhiều truy vấn data-flow ở các service khác nhau |
| Nâng query pack dependency | Có thể thay đổi thư viện phân tích, kiểu dữ liệu và trace |
| Thay query suite | Có thể thêm hoặc vô hiệu hóa toàn bộ nhóm phát hiện |
| Thay lệnh build / database extraction | Có thể thay đổi lượng code được phân tích dù query không đổi |

Ví dụ metadata khái niệm cho pack CodeQL:

~~~yaml
# qlpack.yml ví dụ với tên và version minh họa
name: example-org/python-security-queries
version: 1.4.0
~~~

Trong một pack thật cần khai báo dependency và cấu trúc theo loại pack/phiên bản CodeQL tương ứng; **không coi hai dòng minh họa là pack bảo mật đầy đủ có thể chạy độc lập**. Ghi nhận và quản lý lockfile/dependency thực tế của pack để giảm thay đổi ngoài ý muốn. Khi phát hành, đồng bộ version pack, test và tập query được CI chọn.

**Kiểm thử CodeQL** nên có test case nêu rõ kết quả mong đợi, sử dụng cơ chế test dành cho query theo phiên bản đang dùng, ví dụ lệnh **codeql test run** trong môi trường đã chuẩn bị. Nếu thay đổi **data extension/model** phục vụ nhiều query, chạy cả bộ regression liên quan, không chỉ test cho một query vừa thêm.

**Không dùng số finding bằng 0 làm kiểm thử duy nhất.** Một query chạy xong nhưng không có findings có thể là do code không chứa vấn đề, nhưng cũng có thể do test fixture/build extraction chưa đưa đúng source vào database hoặc dependency model bị mất.

### 9.1. Pin phiên bản và giới hạn dependency

Đối với cả Semgrep và CodeQL:

- Chốt phiên bản engine/query pack/rule pack có thể tái hiện, ưu tiên tham chiếu **release/tag/commit hoặc digest bất biến** theo hạ tầng triển khai.
- Khai báo dependency version hoặc lockfile phù hợp; thay đổi dependency phải được review như thay đổi rule.
- Không tải/cài trực tiếp “latest” trong job chặn merge nếu chưa có quá trình phê duyệt.
- Bản nâng engine nên được kiểm thử trên tập code và corpus cũ trước khi thay đổi CI production.
- Chỉ chạy rule/query từ nguồn được tin cậy; xác minh quyền sửa và quy trình công bố pack.

CodeQL query pack và rule/config ngoài nguồn tin cậy là một phần của **software supply chain**. Hạn chế quyền của runner, credential, network và artifact; tránh để job quét PR không đáng tin có khả năng công bố kết quả hoặc đọc secret ngoài nhu cầu.

## 10. Quy tắc phê duyệt theo mức rủi ro

Có thể đặt tiêu chí phê duyệt theo mức ảnh hưởng:

| Nhóm thay đổi | Review tối thiểu gợi ý | Cách triển khai |
| --- | --- | --- |
| Chỉ sửa typo/tài liệu | Rule owner + kiểm tra cú pháp | Patch release |
| Thêm pattern hoặc test mới cùng mục tiêu | Rule owner + security/stack review | Test + observe trước khi gate |
| Sửa source/sink/sanitizer taint | Security reviewer + framework owner | Regression mở rộng, đo FP/FN |
| Đổi severity, scope hoặc bật blocking | Security owner + service/CI owner + người duyệt phát hành | Phân tích tác động, thông báo, rollout theo giai đoạn |
| Xóa/tắt rule ổn định | Security owner + người duyệt phát hành | Chứng minh lý do, thay thế và kế hoạch theo dõi |
| Nâng major engine/query pack | Security + CI/platform + đại diện service | Canary, benchmark, rollback cụ thể |

Đây là **mô hình tham khảo để tổ chức tự hiệu chỉnh**, không phải quy định pháp lý hay giới hạn bắt buộc của công cụ. Yêu cầu quan trọng là thay đổi có khả năng chặn phát hành hoặc mất khả năng phát hiện không được đi vào CI chỉ bằng việc merge một file chưa kiểm chứng.

### 10.1. Mẫu nội dung pull request thay đổi rule

~~~text
Problem:
  Current rule misses Flask input passed through wrapper X.
Change:
  Extend source model to wrapper X; keep rule ID.
Scope:
  Python API services.
Tests:
  4 positive, 6 negative, 2 false-positive regressions.
Baseline comparison:
  Same code commits and scanner version; attach diff report.
New alerts:
  Triage owner, expected volume, non-blocking trial period.
Policy:
  Stay at candidate/observe until sign-off.
Rollback:
  Restore org-sast release 1.4.2 via pinned version.
Review:
  Rule owner + Python maintainer + AppSec.
~~~

Con số test và version trong mẫu chỉ minh họa cách mô tả một PR; phải thay bằng kết quả thật.

## 11. Đo chất lượng rule trước khi bật gate

| Chỉ số | Ý nghĩa | Lưu ý khi sử dụng |
| --- | --- | --- |
| **True positives (TP)** | Findings đã được xác minh là vấn đề thật | Cần xét đúng ngữ cảnh môi trường và loại rủi ro |
| **False positives (FP)** | Findings được chứng minh là báo sai | Không tự phân loại FP chỉ vì chưa tái hiện được |
| **False negatives (FN)** | Vấn đề thật nhưng rule bỏ sót | Thường phát hiện qua regression, review và kiểm thử khác |
| **Precision** | TP / (TP + FP) trên tập findings đã đánh giá | Không suy ra precision toàn bộ code nếu chỉ xét mẫu dễ |
| **Recall** | TP / (TP + FN) trên tập lỗi đã biết | FN thực tế thường khó thống kê đầy đủ |
| **Runtime/CPU/RAM** | Chi phí mỗi lần quét | Cần đo trên kho đại diện và giữ hiệu năng ổn định |
| **Coverage** | Số module/file/ngôn ngữ hợp lệ được phân tích | Alert ít không có nghĩa chất lượng cao nếu scope bị thu hẹp |
| **Triage latency** | Thời gian từ finding đến kết luận | Cảnh báo quá nhiều sẽ làm giảm khả năng phản ứng |
| **Remediation rate** | Tỷ lệ phát hiện được sửa và kiểm tra lại | Cho thấy rule có dẫn đến cải thiện thực tế hay không |

Ví dụ, trong corpus đã được chuyên gia gắn nhãn có 20 lỗi thật, rule phát hiện 15 lỗi thật và 5 cảnh báo sai, còn 5 lỗi thật không phát hiện:

~~~text
Precision = 15 / (15 + 5) = 75%
Recall    = 15 / (15 + 5) = 75%
~~~

Đây là **phép tính trên corpus giả định**, không phải số đo chung của Semgrep/CodeQL. Trong dự án thật thường không biết hết false negatives; nên báo cáo rõ phương pháp gắn nhãn và độ bao phủ thay vì công bố recall tuyệt đối.

Thêm một phân tích quan trọng: **“số alert giảm” có thể là tín hiệu xấu** nếu rule bị disable, build thiếu mã hoặc sanitizer quá rộng. Do đó mọi release phải kèm **scan health, file coverage và kết quả positive regression**, không chỉ histogram findings.

## 12. Quản lý cảnh báo sai, ngoại lệ và baseline

**False positive** là kết luận kỹ thuật rằng rule đã báo một tình huống không tạo thành lỗ hổng như mô tả. **Risk acceptance** là quyết định chấp nhận một rủi ro có thật trong một phạm vi/thời hạn; không được coi là FP. **Suppression** là cơ chế giảm hoặc ẩn cảnh báo, cần ghi rõ lý do.

| Cách xử lý | Khi nào thích hợp | Bằng chứng |
| --- | --- | --- |
| Sửa rule | Nhiều FP do logic phát hiện/model sai | Positive/negative tests và diff findings |
| Sửa mã | Finding đúng, nguyên nhân có thể loại bỏ | PR sửa, test hồi quy, scan lại |
| Suppress hẹp | Một trường hợp đặc thù đã được xem xét | Rule ID, file/line, owner, lý do, hạn rà soát |
| Risk acceptance | Rủi ro thật nhưng chưa thể khắc phục trong thời hạn | Người phê duyệt, tài sản, biện pháp giảm thiểu, thời hạn |
| Retire rule | Rule không còn ý nghĩa hoặc đã có rule thay thế được kiểm chứng | Changelog, mapping, dữ liệu tác động |

Không tự động chuyển **mọi finding đã tồn tại** vào baseline mà không xem xét. Baseline giúp tập trung vào finding mới nhưng vẫn cần backlog remediation của nợ bảo mật cũ. Khi thay rule ID hoặc cách tính fingerprint, cần thiết kế **migration** để một vấn đề cũ không bị ghi sai thành hàng loạt vấn đề mới, hoặc ngược lại bị ẩn đi.

Một bản ghi ngoại lệ tối thiểu nên có:

~~~text
rule_id: org.python.subprocess-shell-true
repository: <repo>
file_and_location: <path:line>
status: false-positive | accepted-risk
reason: <technical evidence or approved risk rationale>
owner: <team>
reviewer: <authorized reviewer>
created_at: <date>
expires_at: <date>
linked_issue: <issue-id>
~~~

Tránh suppression ở cấp toàn repository chỉ vì một service có nhiều cảnh báo. Nếu rule thật sự gây nhiễu trên diện rộng, mở issue cho rule owner, hiệu chỉnh test và phát hành lại có kiểm soát.

## 13. Tích hợp thay đổi rule vào CI/CD

Nên phân biệt **pipeline kiểm thử chính bộ rule** với **pipeline dùng rule để kiểm tra mã ứng dụng**.

~~~mermaid
flowchart LR
    A["PR sửa rule/query"] --> B["Lint + schema + unit/regression tests"]
    B --> C["Diff scan trên kho đại diện"]
    C --> D["Security/stack review"]
    D --> E["Tag release candidate"]
    E --> F["Observe/canary"]
    F --> G["Approve stable release"]
    G --> H["Ứng dụng pin ruleset version"]
    H --> I["SAST PR/main + gate + triage"]
~~~

### 13.1. Pipeline kiểm thử rule

Các bước thực tế:

1. Kiểm tra cú pháp YAML/query và **ID trùng**, metadata thiếu hoặc owner không tồn tại.
2. Chạy test positive/negative, regression tests và kiểm thử model/pack dependency.
3. Chạy scan trên tập project đại diện với **cùng commit mã**, so kết quả phiên bản cũ/mới.
4. Đánh giá hiệu năng, số skipped files, lỗi scanner và thay đổi coverage.
5. Kiểm tra tài liệu/rule ID/severity/CWE, release notes và thông tin phê duyệt.
6. Xuất artifact đủ để reviewer xem **finding mới, finding biến mất và nguyên nhân**.

### 13.2. Pipeline tiêu thụ rule

Khi nhóm ứng dụng dùng ruleset đã phê duyệt:

- Pin **version đã chọn**, không lấy bản chưa kiểm thử theo mặc định.
- Ghi **tool/ruleset version**, commit code, phạm vi scan và exit status trong report.
- Chạy Semgrep/CodeQL phù hợp ngôn ngữ và build; lưu JSON/SARIF ở nơi có quyền truy cập được kiểm soát.
- Phân biệt **finding vi phạm gate**, **scanner failure**, **không có finding**, **module chưa được quét** và **ngoại lệ có hạn**.
- Dùng chính sách chặn có chọn lọc theo rủi ro và finding mới; cho phép xử lý nợ cũ theo baseline rõ ràng.
- Nâng ruleset theo PR có reviewer, có thể khôi phục release trước nếu kết quả bất thường.

Ví dụ pipeline **khái niệm**, không phải cú pháp của một CI engine cụ thể:

~~~yaml
rule_change_pipeline:
  - validate_rule_syntax_and_metadata
  - run_positive_negative_regressions
  - compare_against_previous_release
  - review_new_and_disappeared_findings
  - approve_candidate
  - publish_immutable_release

application_pipeline:
  ruleset_ref: org-sast/1.4.2
  steps:
    - scan_with_approved_version
    - check_scan_health_and_coverage
    - compare_new_findings_with_baseline
    - apply_security_gate
    - upload_sanitized_reports
~~~

YAML trên là **sơ đồ trách nhiệm**. Phải chuyển thành cú pháp hợp lệ của GitHub Actions, GitLab CI, Jenkins hoặc nền tảng đang dùng và gắn bước thực thi cụ thể. Việc chỉ ghi ruleset_ref trong cấu hình minh họa **không tự pin** Semgrep registry rules hoặc CodeQL packs.

### 13.3. Tránh lỗi cung ứng và rò rỉ thông tin

- Runner xử lý mã PR hoặc rule/query ngoài nguồn tin cậy phải có **quyền tối thiểu**.
- Không để secret production trong job kiểm thử rule do contributor chưa được tin cậy sửa.
- Kiểm soát network và dependency được tải, dùng cache/registry nội bộ khi có yêu cầu.
- Không lưu token, credential, dữ liệu cá nhân hoặc source nhạy cảm trong artifact công khai.
- Có thời gian xử lý timeout, giới hạn bộ nhớ và kiểm tra trạng thái artifact hợp lệ.
- Đừng để việc upload báo cáo thất bại làm mất bằng chứng scanner failure; nhưng cũng không được coi pipeline pass nếu job scan không hoàn tất.

## 14. Rollout và rollback một release gây nhiễu

Giả sử release **1.5.0** thêm rule taint SSRF mới và tạo nhiều finding ở các HTTP client wrapper. Thay vì tắt toàn bộ SAST:

1. **Đóng băng điều kiện so sánh:** lưu commit, version engine/ruleset, log scan và danh sách cảnh báo.
2. **Triage mẫu đại diện:** xác minh wrapper có allowlist host/redirect hay không; phân biệt TP, FP và chưa đủ dữ liệu.
3. **Khoanh vùng rule mới:** xem lỗi xuất phát từ model source, sink, sanitizer, severity hay scope.
4. **Quyết định giảm tác động:** giữ ở observe, giảm phạm vi với lý do được duyệt hoặc rollback **phiên bản ruleset** về release đã được kiểm thử.
5. **Bổ sung regression test:** ghi lại những trường hợp TP/FP vừa gặp, cập nhật rule và review.
6. **Phát hành bản sửa:** version mới có changelog và báo cáo so sánh; bật lại theo giai đoạn.
7. **Kiểm tra không mất coverage khác:** scan health phải cho thấy những rule ổn định vẫn chạy bình thường.

Rollback cần có **đích phiên bản cụ thể và cách thực thi được kiểm tra trước**. Khôi phục rulepack không tự sửa lỗ hổng đã có trong mã; nó chỉ phục hồi hành vi phát hiện/gate về trạng thái đã biết. Nếu phát hiện TP quan trọng trước khi rollback, tiếp tục theo dõi và xử lý, không để nó biến mất khỏi backlog.

Một rollback tốt cũng giữ nguyên nhật ký: ai yêu cầu, tại sao, khi nào, phiên bản từ/đến, dịch vụ bị ảnh hưởng, finding mới có nguy cơ bị mất và thời điểm dự kiến đánh giá lại.

## 15. Theo dõi lâu dài và bảo trì định kỳ

| Hoạt động | Nhịp thực hiện gợi ý | Đầu ra |
| --- | --- | --- |
| Rà soát rule mới và FP/FN từ người dùng | Theo phát sinh/triage | Issue, test hồi quy và owner |
| Kiểm tra ngoại lệ sắp hết hạn | Theo chu kỳ phù hợp chính sách | Gia hạn có duyệt, sửa lỗi hoặc gỡ suppression |
| Kiểm tra scanner, query dependency, pack mới | Theo lịch bảo trì | Đề xuất nâng cấp cùng số liệu so sánh |
| Chạy full scan trên kho đại diện | Định kỳ và trước phát hành lớn | Trend, coverage, hiệu năng, skipped reasons |
| Kiểm kê rule không có owner hoặc không được dùng | Theo quý hoặc sau thay đổi tổ chức | Bàn giao, retire hoặc bổ sung test |
| Tái đánh giá severity và maturity | Khi có bằng chứng mới hoặc thay đổi mô hình đe dọa | Manifest/changelog/gate policy cập nhật |

**Chất lượng vận hành** không chỉ đo bằng số quy tắc hoặc số cảnh báo. Một bộ rule ít nhưng có độ chính xác, độ bao phủ, chủ sở hữu và quy trình sửa rõ ràng thường hữu ích hơn tập rule rất lớn không ai xử lý.

Trong cùng chương trình DevSecOps, cần phối hợp với **DAST**: phát hiện từ ZAP hoặc kiểm thử runtime có thể chỉ ra lỗ hổng mà rule SAST bỏ sót, tạo **regression case mới** cho tác giả rule. Ngược lại, một cảnh báo SAST cần runtime để xác minh có thể được thử trên staging/lab được phép, với dữ liệu và tài khoản kiểm soát. SAST và DAST cung cấp bằng chứng bổ trợ, không thay thế việc quản trị rule.

## 16. Bài thực hành: phát hành một rule mới an toàn

**Bối cảnh:** bạn là thành viên nhóm AppSec quản lý bộ rule Semgrep cho nhiều service Python. Nhóm muốn thử rule nhận diện **subprocess.run(..., shell=True)** và triển khai trước ở chế độ quan sát.

Thực hiện trong repository lab hoặc nhánh thực hành được cấp quyền:

1. **Đặt định danh và owner.** Chọn một rule ID có namespace, ghi mục tiêu phát hiện, ngôn ngữ và người phản biện.
2. **Tạo rule và test.** Dùng rule tại mục 8; lập tối thiểu hai positive/negative case khác nhau, gồm một trường hợp với arguments array và shell=False.
3. **Chạy kiểm thử.** Kiểm tra cú pháp, annotation và kết quả thực thi với phiên bản Semgrep đã định.
4. **Chạy baseline comparison.** Dùng cùng commit của hai project lab có mã đại diện; chạy ruleset cũ/mới và ghi chênh lệch finding, runtime và file coverage.
5. **Triage cảnh báo.** Xác minh ít nhất một finding là đường đi nguy hiểm có thật hoặc chỉ là API cần review; không mặc định tất cả shell=True đều có input không đáng tin.
6. **Review.** Nhờ người hiểu Python và người phụ trách bảo mật kiểm tra rule, negative cases, message và severity.
7. **Phát hành candidate.** Tạo version/tag bất biến, changelog và owner, giữ chế độ observe trong CI của ứng dụng lab.
8. **Giả lập rollback.** Chủ động tạo một trường hợp false positive trong lab; thực hành chuyển về version đã duyệt và xác minh rule cũ vẫn chạy.
9. **Báo cáo.** Ghi rõ những lỗi đã phát hiện, phần không được rule bao phủ, việc sửa mã và điều kiện để nâng maturity.

### Mẫu biên bản nghiệm thu

| Tiêu chí | Bằng chứng tối thiểu |
| --- | --- |
| Rule có chủ sở hữu | ID, owner, reviewer, mô tả mục tiêu và phạm vi |
| Phiên bản tái hiện được | Commit/tag ruleset, engine, dependency/config |
| Test đạt | Positive, negative và regression; không có lỗi parse |
| Review có chất lượng | Quyết định TP/FP, rationale và thay đổi được duyệt |
| So sánh tác động | Finding mới/biến mất, runtime, coverage trên cùng commit |
| Rollout rõ ràng | Candidate, observe, tiêu chí nâng lên stable và gate |
| Rollback làm được | Version đích, người có quyền, log khôi phục |
| Báo cáo trung thực | Scanner failure và coverage gap không bị ghi thành pass |

## 17. Câu hỏi tự đánh giá

**Câu 1.** Một release chỉ sửa cách nhận diện sanitizer làm số cảnh báo giảm 40%. Có thể kết luận rule tốt hơn ngay không?

**Câu 2.** Vì sao cần lưu **phiên bản engine** bên cạnh phiên bản bộ rule khi so hai lần quét?

**Câu 3.** Rule được mở rộng cho repository Python mới nhưng thiếu owner triage. Có nên bật chặn pull request ngay không?

**Câu 4.** Một finding SQL injection đã được xác nhận nhưng nhóm tạm chấp nhận rủi ro. Có thể phân loại là false positive để ẩn khỏi báo cáo không?

**Câu 5.** Vì sao việc đổi ID rule để “làm sạch” báo cáo có thể phá hỏng baseline và ngoại lệ?

**Câu 6.** Pipeline tải bộ rules mới nhất mỗi lần chạy, dù code không đổi. Điều gì khiến kết quả hôm nay khác hôm qua?

**Câu 7.** Một job CodeQL chạy xong nhưng database không chứa một service quan trọng. Đây có phải bằng chứng service đó không có finding không?

**Gợi ý trả lời:**

1. Không. Có thể cải thiện precision, nhưng cũng có thể tạo false negative; phải kiểm tra positive regressions, coverage và rule diff.
2. Engine quyết định parser và mô hình dataflow; cùng một bộ rule có thể cho kết quả khác khi engine thay đổi.
3. Chưa. Cần owner, review, số liệu từ observe và chính sách xử lý trước khi kích hoạt gate.
4. Không. FP có nghĩa công cụ báo sai; risk acceptance nghĩa lỗ hổng có thật nhưng được chấp nhận theo quy trình và thời hạn.
5. ID là khóa liên kết kết quả, baseline, suppression và thống kê theo thời gian; đổi không có migration có thể tạo finding “mới” giả hoặc ẩn việc theo dõi.
6. Rulepack/query dependency hoặc engine đã thay đổi ngoài kiểm soát; cần pin và lưu phiên bản có thể tái hiện.
7. Không. Đó là khoảng trống coverage hoặc lỗi cấu hình trích xuất; cần khắc phục và quét lại.

**Ghi nhớ:** quản lý bộ quy tắc SAST là vòng lặp **định danh và ownership → version pinning → test positive/negative → review và đo tác động → phát hành theo giai đoạn → giám sát TP/FP/FN → rollback và cải tiến**. Khi gắn Semgrep/CodeQL vào CI/CD, mỗi lần thay rule phải có bằng chứng về **điều phát hiện được, điều có thể bị bỏ sót và hệ quả đối với người phát triển**.
