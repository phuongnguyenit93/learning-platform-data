# Kiểm tra dữ liệu metadata được xử lý như dữ liệu, không thành lệnh

Trong module **DEVSECOPS_PIPELINE_SECURITY**, pipeline CI/CD liên tục truyền dữ liệu giữa source control, workflow, runner, scanner, artifact registry, approval service và deployment system. Dữ liệu này có thể là branch name, pull request title, commit message, package version, image reference, file path, test result, scan report, JSON/YAML metadata hoặc output do một job trước tạo ra. Một số giá trị do người dùng, dependency hoặc source code không tin cậy kiểm soát được.

Rủi ro xuất hiện khi dữ liệu được ghép trực tiếp vào câu lệnh, script, expression, query, file cấu hình hoặc API điều khiển. Khi đó, một giá trị vốn chỉ nên được hiển thị hoặc phân tích có thể bị diễn giải thành lệnh. Ví dụ, pull request title được chèn vào shell script, artifact metadata được dùng làm đường dẫn mà không kiểm tra, output của scanner được đưa vào lệnh deploy, hoặc tên branch được nội suy vào biểu thức workflow. Đây là nhóm lỗi injection và data-to-control confusion.

Nguyên tắc cốt lõi là giữ ranh giới rõ giữa **data plane** và **control plane**. Dữ liệu phải được parse theo schema, validate theo ngữ cảnh và truyền qua API có cấu trúc. Không biến chuỗi dữ liệu thành mã thực thi, shell fragment, expression hay quyền điều khiển chỉ vì nó đến từ một job có trạng thái success. Một giá trị hợp lệ trong JSON vẫn có thể nguy hiểm nếu được dùng sai ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện luồng dữ liệu không tin cậy đi qua workflow, job output, artifact và deployment.
- Phân biệt dữ liệu với lệnh, expression, path, URL, query và policy control.
- Phát hiện command injection, expression injection, output injection và parser confusion.
- Truyền dữ liệu qua biến môi trường, file hoặc API theo cách an toàn.
- Validate kiểu dữ liệu, định dạng, độ dài, encoding và allowlist theo đúng ngữ cảnh.
- Xử lý JSON/YAML, log, archive, file path và URL mà không thực thi nội dung.
- Thiết kế handoff contract và kiểm tra provenance cho metadata liên job.
- Viết negative tests chứng minh input độc hại không thể thay đổi hành vi pipeline.

## 1. Data plane và control plane trong CI/CD

Data plane chứa dữ liệu được xử lý: source text, package metadata, report, artifact, tên file, commit message, test output và cấu hình được parse. Control plane quyết định hành động: chạy command nào, job nào được kích hoạt, artifact nào được publish, role nào được cấp, target nào được deploy và policy nào được áp dụng.

Một lỗi phổ biến là để dữ liệu tự quyết định hành động mà không có bước xác minh có thẩm quyền. Ví dụ:

- Pull request title trở thành một phần của shell command.
- Tên branch được dùng để chọn cloud account.
- Một trường trong JSON đặt giá trị role hoặc deployment target.
- Scanner report chứa command được job sau thực thi.
- Tên artifact quyết định đường dẫn ghi vào workspace đặc quyền.
- Log text được parse để quyết định gate pass/fail mà không xác minh nguồn.
- YAML từ repository được nạp như cấu hình điều khiển của runner có quyền cao.

Control plane phải lấy quyết định từ policy và identity đã được xác minh. Dữ liệu từ producer có thể đề xuất một giá trị, nhưng không được tự cấp quyền hoặc thay đổi trust boundary.

### Dữ liệu có thể không tin cậy dù đến từ repository nội bộ

Commit, branch, tag, PR title, file name và package version có thể do contributor kiểm soát. Dependency install script và build tool cũng có thể tạo output tùy ý. Ngay cả artifact từ trusted build cũng có thể chứa nội dung do source quyết định. Trust phải được xác định theo nguồn, workflow, identity, provenance và mục đích sử dụng, không chỉ theo vị trí lưu trữ.

## 2. Các nguồn input cần xem là không tin cậy

Lập danh mục input theo nguồn gốc và nơi chúng được sử dụng.

| Nguồn | Ví dụ | Ngữ cảnh có nguy cơ |
|---|---|---|
| SCM event | PR title/body, branch, tag, commit message, author field | Shell, workflow expression, notification, release name. |
| Source repository | File path, manifest, script, generated config | Build command, deploy template, parser, plugin. |
| Dependency/package | Package name/version, lifecycle script, archive path | Install command, cache key, build tool. |
| Build output | Version string, artifact name, generated manifest | Registry path, publish tag, deployment target. |
| Test/scanner output | Finding title, filename, rule message, report field | Gate logic, shell, HTML renderer, ticket automation. |
| Artifact metadata | JSON/YAML, SBOM, provenance, labels, annotations | Path resolution, policy evaluation, release orchestration. |
| External webhook | Status, repository name, run ID, URL, event body | Workflow dispatch, approval, downstream trigger. |
| User input | Manual workflow parameters, release notes, environment choice | Job condition, account selection, command argument. |
| Runtime output | Environment variable, stdout, generated file, exit message | Shell expansion, command file, template rendering. |

Một giá trị có thể được tin cậy ở một ngữ cảnh nhưng không ở ngữ cảnh khác. Commit SHA đã được xác minh có thể dùng làm identifier; nó vẫn không nên được ghép vào shell command bằng cách nội suy tùy tiện. JSON hợp lệ có thể chứa một đường dẫn nguy hiểm. Một URL hợp lệ về cú pháp có thể trỏ tới host không được phép.

## 3. Command injection trong shell step

Command injection xảy ra khi input được ghép vào command string và shell diễn giải các ký tự đặc biệt như cú pháp. Ký tự nguy hiểm phụ thuộc shell, nhưng có thể gồm dấu nháy, dấu phân cách lệnh, pipe, redirect, command substitution, newline và expansion.

Ví dụ không an toàn:

~~~yaml
steps:
  - name: Show pull request title
    run: echo "PR title: EVENT_TITLE_VALUE"
~~~

Trong workflow thực, nếu EVENT_TITLE_VALUE được thay trực tiếp vào source script trước khi shell parse, giá trị do contributor kiểm soát có thể làm thay đổi câu lệnh. Việc đặt chuỗi trong dấu nháy kép ở YAML không bảo đảm an toàn, vì interpolation có thể xảy ra trước khi shell parse.

Mẫu an toàn hơn là chuyển dữ liệu qua environment rồi dùng nó như một đối số được quote:

~~~yaml
steps:
  - name: Show pull request title
    env:
      PR_TITLE: EVENT_TITLE_VALUE
    run: |
      printf '%s\n' "$PR_TITLE"
~~~

Cách này giảm nguy cơ shell syntax injection vì giá trị không được chèn vào source script trước khi parse. Tuy nhiên, vẫn cần xem xét giới hạn kích thước, encoding, log exposure và cách giá trị được chuyển tiếp sang công cụ khác. Không dùng biến đó làm một phần của lệnh qua eval hoặc shell string.

### Quote theo shell không thay thế validation

Bash, PowerShell và Windows command interpreter có quy tắc quote khác nhau. Một cách quote đúng trong Bash không tự động an toàn khi chuyển sang PowerShell hoặc cmd.exe. Ưu tiên API nhận argument array hoặc process invocation có tách executable và arguments. Nếu phải dùng shell, kiểm tra ngữ cảnh shell cụ thể, quote đúng và validate allowlist.

Không dùng:

- eval trên chuỗi có nguồn từ PR, artifact hoặc tool output.
- sh -c hoặc powershell -Command với chuỗi được nối từ input.
- Command substitution từ metadata chưa xác minh.
- Một biến chứa cả executable và arguments.
- Tên file hoặc branch name làm command option mà không có quy tắc phân tích option.

## 4. Expression injection trong workflow engine

Workflow engine thường có expression syntax để đọc event payload, job output, context và secret. Nếu dữ liệu không tin cậy được chèn trực tiếp vào một đoạn script hoặc expression động, nó có thể thay đổi logic workflow.

Các vị trí cần xem xét:

- Nội suy event field trực tiếp trong khối run script.
- Dùng output của job trước trong if/condition hoặc matrix mà không validate.
- Dùng manual input làm workflow path, reusable workflow hoặc action reference.
- Dùng branch/tag string để chọn environment hoặc permission.
- Tạo dynamic matrix từ JSON không giới hạn số phần tử hoặc giá trị.

Quy tắc:

- Không nối event text vào source script.
- Đọc dữ liệu qua context/variable được nền tảng cung cấp, rồi validate trước khi dùng.
- Chỉ cho phép các giá trị environment/target trong allowlist.
- Không cho input chọn workflow/action bất kỳ.
- Dynamic matrix phải có schema, giới hạn kích thước và allowlist.
- Không để dữ liệu PR thay đổi permission block hoặc deployment protection.

Workflow expression có thể chạy trước khi shell khởi động. Vì vậy, chỉ quote shell variable không xử lý được mọi dạng expression injection. Cần kiểm tra cả giai đoạn template/expression evaluation và giai đoạn shell execution.

## 5. Truyền dữ liệu qua environment an toàn

Environment variable thường là cách đơn giản để truyền một giá trị vào process. Cần phân biệt truyền dữ liệu với ghép chuỗi thành mã.

Thực hành:

- Đặt một giá trị vào một biến riêng.
- Quote biến khi dùng trong shell.
- Không bật shell tracing quanh dữ liệu nhạy cảm.
- Không dump toàn bộ environment.
- Validate type, length và character set trước khi dùng.
- Không đưa giá trị vào eval, command string hoặc dynamic code.
- Không cho child process không cần thiết kế thừa secret environment.
- Xóa biến hoặc kết thúc process sau bước cần dùng.

Environment variable không phải kho secret an toàn tuyệt đối. Giá trị có thể xuất hiện trong process inspection, crash dump, debug log hoặc child process. Với credential, ưu tiên workload identity, secret broker hoặc file descriptor khi phù hợp.

## 6. Output file và command channel injection

CI runner có thể dùng file đặc biệt để nhận output hoặc environment update từ step. Nếu một step ghi chuỗi không tin cậy vào file điều khiển theo format dòng, newline hoặc delimiter collision có thể tạo thêm field ngoài dự kiến.

Ví dụ, một PR title được ghi theo cách nối chuỗi:

~~~bash
printf 'title=%s\n' "$PR_TITLE" >> "$GITHUB_OUTPUT"
~~~

Nếu PR_TITLE có newline, nội dung sau newline có thể bị hiểu là một output field mới. Vì vậy, không dùng format dòng đơn giản cho arbitrary multiline text.

Các lựa chọn:

- Với identifier ngắn, validate chỉ chứa ký tự allowlist và từ chối newline.
- Với nội dung multiline, dùng delimiter ngẫu nhiên đủ mạnh và kiểm tra delimiter không xuất hiện trong dữ liệu.
- Tốt hơn, lưu nội dung vào file riêng với tên cố định, kiểm soát quyền và truyền reference đã xác minh.
- Với dữ liệu cấu trúc, serialize JSON bằng thư viện chuẩn và parse bằng schema đã định nghĩa.
- Không ghi dữ liệu do PR kiểm soát vào command file nếu không cần.

Không để một step có quyền ghi output file điều khiển workflow đặc quyền chỉ vì nó có thể ghi file trong workspace. Giới hạn step nào được phép phát output điều khiển và consumer nào được tin.

## 7. Validate theo ngữ cảnh, không dùng một bộ lọc chung

Validation phải phù hợp với cách giá trị sẽ được sử dụng. Một bộ lọc ký tự chung có thể vừa chặn dữ liệu hợp lệ vừa bỏ lọt payload nguy hiểm trong ngữ cảnh khác.

| Ngữ cảnh | Validation phù hợp |
|---|---|
| Commit SHA | Độ dài/format theo loại hash và đối chiếu repository/control plane. |
| Container digest | Thuật toán được hỗ trợ, format digest và xác minh với registry. |
| Branch/ref | Quy tắc ref của SCM, giới hạn độ dài và không dùng trực tiếp làm command. |
| Environment | Enum allowlist như dev, staging, production; ánh xạ qua policy server-side. |
| Namespace/service | Allowlist theo project và target; không tự suy ra account từ chuỗi tùy ý. |
| Version | Parser version phù hợp; không coi version string là shell fragment. |
| File path | Canonicalize, kiểm tra nằm trong root cho phép, kiểm tra symlink. |
| URL | Scheme/host/port allowlist, DNS/IP policy, redirect validation và TLS. |
| JSON/YAML | Schema, kiểu dữ liệu, giới hạn độ sâu/kích thước và duplicate key policy. |
| Scanner finding | Schema report, source/digest binding và trạng thái complete. |
| Log message | Escape khi hiển thị, giới hạn ký tự điều khiển và không parse thành command. |

Validation không chứng minh nguồn gốc. Một digest có format đúng vẫn có thể là digest của artifact không được phép. Sau validation cú pháp, cần xác minh semantic và provenance với nguồn có thẩm quyền.

## 8. Allowlist và deny-by-default cho giá trị điều khiển

Khi input chọn target, environment, role, workflow hoặc action, ưu tiên allowlist thay vì cố lọc các chuỗi nguy hiểm.

Ví dụ:

~~~bash
case "$DEPLOY_ENV" in
  staging)
    TARGET_ID="staging-service"
    ;;
  production)
    TARGET_ID="production-service"
    ;;
  *)
    printf '%s\n' "Unsupported deployment environment" >&2
    exit 1
    ;;
esac
~~~

Trong ví dụ, TARGET_ID được ánh xạ từ tập giá trị do pipeline quản lý. Không dùng DEPLOY_ENV trực tiếp để tạo tên cloud account hoặc role. Broker vẫn phải xác minh target và approval ở server side.

Với các trường điều khiển, giá trị không được nhận diện phải bị từ chối. Không tự động chọn production, default admin hoặc target gần giống khi input sai.

## 9. Dữ liệu metadata không được quyết định quyền

Artifact metadata, SBOM, report và build manifest thường chứa các field như publisher, owner, environment, channel, approval status hoặc deployment target. Những field này có thể hữu ích để đối chiếu nhưng không nên là nguồn duy nhất quyết định quyền.

Ví dụ không an toàn:

- Metadata chứa role=production-admin và consumer dùng role đó.
- Report ghi approved=true và pipeline bỏ qua approval service.
- Artifact label ghi environment=production và job tự chọn production target.
- JSON chứa command field và deployment job thực thi command.
- SBOM chứa package URL và job tự tải package theo URL đó mà không xác minh registry.

Quy tắc:

- Metadata chỉ mô tả artifact hoặc đề xuất tham số.
- Permission và target được lấy từ policy/control plane.
- Approval được xác minh qua approval service hoặc record đã ký.
- Command thực thi được định nghĩa trong workflow/tool đã review.
- Artifact identity được xác định bằng digest và provenance.
- Field không biết hoặc mâu thuẫn phải làm handoff fail.

Không biến metadata thành policy chỉ vì nó được ký cùng artifact. Chữ ký xác minh nguồn phát hành của metadata; nó không tự cấp thẩm quyền cho producer thay đổi deployment policy.

## 10. Parse JSON và YAML an toàn

JSON/YAML là định dạng dữ liệu, nhưng parser và cách sử dụng có thể tạo rủi ro.

Kiểm soát:

- Dùng parser chuẩn, được cập nhật và có giới hạn kích thước/depth.
- Không dùng parser YAML cho phép arbitrary object construction hoặc thực thi tag nguy hiểm.
- Từ chối duplicate key hoặc định nghĩa rõ cách xử lý.
- Validate schema version, required fields, type và range.
- Giới hạn số phần tử, độ dài string và nesting.
- Không tự động load file cấu hình từ path do input không tin cậy cung cấp.
- Không merge config theo cách cho phép input ghi đè field bảo mật.
- Không deserialize object tùy ý từ producer khác trust tier.
- Giữ nguyên raw input trong quarantine khi cần điều tra.

### Cấu hình hợp lệ không đồng nghĩa được phép

Một YAML có schema hợp lệ vẫn có thể yêu cầu privileged mode, host mount, wildcard IAM hoặc public ingress. Sau schema validation, cần chạy policy validation theo ngữ nghĩa. Parser trả thành công không phải security gate pass.

### Tránh merge precedence không rõ ràng

Khi nhiều file cấu hình được merge, xác định rõ nguồn nào có thể ghi đè field nào. Không cho PR-controlled values ghi đè security baseline, runner permission, environment protection hoặc deployment role. Ghi rendered configuration và digest để reviewer thấy kết quả cuối.

## 11. File path và tên artifact

File path từ metadata hoặc archive có thể chứa traversal, absolute path, symlink hoặc ký tự đặc biệt. Tên artifact có thể được dùng trong path hoặc URL.

Trước khi mở/ghi file:

- Canonicalize path theo filesystem thực tế.
- Xác minh resolved path nằm trong root được phép.
- Từ chối absolute path nếu chỉ cho phép relative path.
- Từ chối path traversal sau normalization.
- Kiểm tra symlink và link target.
- Không nối path từ user input vào thư mục đặc quyền.
- Giới hạn tên file và ký tự được phép.
- Tạo file trong thư mục tạm riêng, không ghi đè file cấu hình tin cậy.
- Không dùng tên artifact để chọn lệnh hoặc executable.

Với archive, kiểm tra entry path, file type, số lượng file, kích thước giải nén và compression ratio trước khi extract. Không giải nén trực tiếp vào workspace có credential hoặc thư mục chứa script deploy.

## 12. URL, registry reference và redirect

Metadata có thể chứa URL tải dependency, scanner database, artifact hoặc report. URL hợp lệ về cú pháp vẫn có thể trỏ tới host không được phép hoặc địa chỉ nội bộ.

Kiểm soát:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Allowlist hostname, port và registry namespace.
- Từ chối userinfo trong URL nếu không được thiết kế rõ.
- Kiểm tra redirect từng bước; không theo redirect tới host tùy ý.
- Kiểm tra DNS resolution và chặn truy cập IP nội bộ/metadata endpoint khi không được phép.
- Xác minh TLS hostname và certificate.
- Giới hạn kích thước, thời gian tải và số lần redirect.
- Xác minh digest/signature sau tải.
- Không gửi credential tới host khác sau redirect.

Không để package metadata hoặc scan report quyết định endpoint download của job có quyền cao. Nếu cần nhiều registry, map package namespace tới registry được phê duyệt bằng policy.

## 13. Dữ liệu thành command argument: parameterization

Nếu công cụ cần nhận dữ liệu làm tham số, dùng API/process invocation có executable và arguments tách biệt thay vì ghép một chuỗi command.

Mẫu tư duy an toàn:

~~~text
executable = trusted-tool
arguments = [--artifact-digest, validated_digest]
working-directory = fixed_workspace
environment = minimal_allowlisted_environment
~~~

Ví dụ trên là mô hình khái niệm. Thư viện process API của từng ngôn ngữ có cách truyền argument riêng. Kiểm tra tool có diễn giải argument bắt đầu bằng dấu gạch ngang như option hay không; dùng dấu kết thúc option nếu công cụ hỗ trợ, hoặc xác thực giá trị trước khi truyền.

Với SQL, dùng parameterized query thay vì nối chuỗi. Với HTTP API, dùng client library và field có kiểu thay vì dựng raw request từ chuỗi. Với Terraform/Kubernetes, tạo cấu trúc dữ liệu đã validate và dùng tool chính thức; không tạo command line từ metadata.

Parameterization ngăn dữ liệu bị diễn giải như cú pháp của ngôn ngữ đích, nhưng không thay thế authorization. Một câu SQL có parameter vẫn có thể truy cập bảng không được phép nếu identity có quyền quá rộng.

## 14. Không thực thi script hoặc plugin chỉ vì nó nằm trong artifact

Build artifact có thể chứa script, hook, plugin, package lifecycle file hoặc binary. Consumer không nên thực thi những nội dung này chỉ vì producer job success hoặc artifact có chữ ký.

Trước khi thực thi:

- Xác minh producer identity và provenance.
- Xác minh digest và signer.
- Kiểm tra file inventory và loại file.
- Quét nội dung theo policy.
- Xác định script nào được phép chạy và ai review.
- Chạy bằng user không đặc quyền trong sandbox nếu phù hợp.
- Giới hạn filesystem, network và credential.
- Không cho script tự chọn role, target hoặc approval.

Nếu deployment yêu cầu script từ artifact, pin digest script và gắn nó với release snapshot. Tốt hơn, giữ logic deploy trong tool/workflow được quản lý riêng và truyền dữ liệu cấu hình đã validate.

## 15. Output của scanner và test tool vẫn là dữ liệu

Scanner, test framework và compiler có thể ghi ra report do source hoặc dependency ảnh hưởng. Một finding message có thể chứa filename, code snippet hoặc chuỗi được tạo từ input độc hại.

Không:

- Parse report bằng cách tìm chuỗi PASS/FAIL trong log text.
- Thực thi remediation command được in trong finding.
- Đưa file path từ report vào shell mà không validate.
- Render HTML report không tin cậy trong browser có session nhạy cảm.
- Dùng scanner message để tự chọn policy exception.
- Coi report tồn tại là scan complete.

Thay vào đó:

- Validate report schema và version.
- Gắn report với commit/artifact digest và run ID.
- Xác minh scanner identity, version, rule/database version.
- Kiểm tra trạng thái complete, coverage và exit result.
- Dùng policy engine để quyết định gate.
- Escape output khi hiển thị trên web/UI.
- Giữ raw report trong kho có quyền phù hợp.

## 16. Log injection và hiển thị an toàn

Input có thể chứa newline, tab, ANSI escape, terminal control sequence hoặc ký tự điều khiển. Khi được ghi trực tiếp vào log, nó có thể giả mạo dòng log, che thông tin hoặc làm hỏng công cụ phân tích.

Biện pháp:

- Escape hoặc encode control characters khi ghi log có cấu trúc.
- Dùng JSON logger thay vì nối chuỗi tự do.
- Giới hạn độ dài field.
- Ghi source field và producer identity.
- Tách event time với receive time.
- Không render ANSI/HTML tùy ý trong dashboard.
- Không đưa raw log line vào shell hoặc SQL.
- Giữ raw evidence trong vùng hạn chế nếu cần điều tra.

Khi log một giá trị do user kiểm soát, ghi rõ tên field và nguồn. Không cho chuỗi chứa newline giả mạo thông điệp audit hoặc thay đổi cách người vận hành hiểu timeline.

## 17. Templating và cấu hình sinh tự động

Pipeline có thể sinh YAML, JSON, shell, Terraform, Helm values hoặc deployment manifest từ template. Nếu input được nối trực tiếp vào template, có thể xảy ra template injection, cấu hình sai hoặc tạo lệnh.

Kiểm soát:

- Dùng template engine có auto-escaping phù hợp với output context.
- Phân biệt dữ liệu và template code.
- Không cho user input chọn template path tùy ý.
- Validate schema của dữ liệu trước render.
- Không cho input ghi đè security-sensitive field.
- Render ra file staging rồi validate lại toàn bộ output.
- Chạy policy checks trên rendered artifact, không chỉ template gốc.
- Lưu digest của rendered output gắn với approval.

Một giá trị cần escape khác nhau khi được đưa vào HTML, YAML scalar, shell, SQL hay URL. Không dùng một hàm escape chung cho mọi ngữ cảnh.

## 18. Tên branch, tag và version không phải quyền

Branch/tag thường được dùng để điều khiển release flow. Nhưng tên branch do contributor có thể kiểm soát và không nên trực tiếp quyết định quyền.

Không:

- Nếu branch name bắt đầu bằng release thì cấp production role.
- Dùng tag text để chọn cloud account.
- Dùng version string để tạo shell command.
- Tin tag tồn tại đồng nghĩa release đã được phê duyệt.
- Dùng branch name làm cache namespace duy nhất giữa trust tier.

Nên:

- Xác minh ref với SCM control plane.
- Kiểm tra protected branch/tag policy.
- Liên kết tag với commit SHA bất biến.
- Dùng environment protection và approval service.
- Map release channel sang target bằng policy server-side.
- Xác minh artifact digest/provenance trước publish/deploy.

## 19. Job output và dynamic matrix

Job output thường được dùng để truyền artifact digest, version hoặc danh sách component sang job khác. Dynamic matrix giúp pipeline linh hoạt nhưng cũng mở rộng số job và có thể điều khiển các input downstream.

Kiểm soát:

- Output có schema và type rõ ràng.
- Giới hạn kích thước, số phần tử và độ sâu.
- Chỉ chấp nhận component ID trong allowlist.
- Không nhận executable, command hoặc workflow path từ output.
- Không cho matrix chọn runner group đặc quyền tùy ý.
- Không cho output thay permission, environment protection hoặc secret mapping.
- Gắn output với producer run/attempt và commit.
- Revalidate output tại consumer.

Nếu output không hợp lệ, dừng workflow và ghi reason code. Không âm thầm bỏ phần tử sai rồi tiếp tục nếu điều đó làm thay đổi phạm vi kiểm tra hoặc release.

## 20. Handoff metadata phải có nguồn gốc và mục đích

Metadata liên job cần mô tả ai tạo, từ input nào, theo schema nào và consumer được phép làm gì.

Handoff record nên có:

- Contract/schema version.
- Producer repository/workflow/run/attempt/job identity.
- Source commit/ref và trigger type.
- Artifact name/reference/digest.
- Report/SBOM/provenance references.
- Output type, size và content format.
- Consumer purpose và trust tier.
- Environment/target reference nếu có.
- Timestamp, expiry và event ID.

Consumer xác minh các trường quan trọng với CI control plane, registry, signature verifier hoặc approval service. Không dùng field producer khai báo để tự cấp quyền. Không cho report từ untrusted PR trở thành input trực tiếp cho deployment job.

## 21. Ví dụ GitHub Actions: nhận input không tin cậy an toàn

Ví dụ này đưa PR title vào environment variable và chỉ in như dữ liệu. Không chèn trực tiếp event field vào source shell script.

~~~yaml
name: validate-pr-metadata

on:
  pull_request:

permissions:
  contents: read

jobs:
  report:
    runs-on: ubuntu-latest
    steps:
      - name: Display title as data
        env:
          PR_TITLE: EVENT_TITLE_VALUE
        run: |
          printf 'Pull request title: %s\n' "$PR_TITLE"

      - name: Validate release channel
        env:
          RELEASE_CHANNEL: RELEASE_CHANNEL_INPUT
        run: |
          case "$RELEASE_CHANNEL" in
            preview|staging)
              printf 'Accepted channel: %s\n' "$RELEASE_CHANNEL"
              ;;
            *)
              printf '%s\n' "Unsupported channel" >&2
              exit 1
              ;;
          esac
~~~

Các giá trị EVENT_TITLE_VALUE và RELEASE_CHANNEL_INPUT là placeholder cho dữ liệu được chuyển vào context phù hợp của workflow. Workflow thực tế cần khai báo input đúng event, không dùng input PR để chọn production environment, và giữ permission tối thiểu. Khi chuyển dữ liệu multiline hoặc arbitrary text sang job output, không dùng định dạng dòng đơn giản nếu chưa xử lý newline/delimiter. Việc đưa dữ liệu qua environment không thay thế validation hay authorization.

## 22. Ví dụ JSON metadata được validate trước khi dùng

Một consumer có thể parse metadata và kiểm tra schema/allowlist trước khi tạo deployment request:

~~~python
import json
import re

MAX_BYTES = 16384
ALLOWED_ENVIRONMENTS = {"staging", "production"}

def load_release_metadata(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES:
        raise ValueError("metadata too large")

    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("metadata must be an object")

    required = {"artifact_digest", "environment", "release_id"}
    if not required.issubset(data):
        raise ValueError("missing required field")

    digest = data["artifact_digest"]
    if not isinstance(digest, str) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", digest
    ):
        raise ValueError("invalid artifact digest")

    environment = data["environment"]
    if environment not in ALLOWED_ENVIRONMENTS:
        raise ValueError("unsupported environment")

    release_id = data["release_id"]
    if not isinstance(release_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", release_id
    ):
        raise ValueError("invalid release id")

    return data
~~~

Đoạn mã kiểm tra kích thước, cấu trúc và một số định dạng. Trong hệ thống thật, cần schema version, duplicate-key policy, giới hạn depth, kiểm tra field thừa và xác minh digest với registry/approval record. Giá trị environment chỉ là yêu cầu; control plane phải xác định target thật theo policy.

## 23. Ví dụ gọi process không ghép command string

Với Python, dùng process API truyền executable và argument list riêng:

~~~python
import re
import subprocess

digest = metadata["artifact_digest"]
if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
    raise ValueError("invalid digest")

subprocess.run(
    [
        "trusted-deploy-client",
        "deploy",
        "--artifact-digest",
        digest,
        "--environment",
        "staging",
    ],
    check=True,
    shell=False,
    timeout=300,
)
~~~

Đoạn mã tránh yêu cầu shell parse một chuỗi command được ghép từ input. Executable phải đến từ tool image đã được pin; metadata phải được xác minh; environment và target phải được ánh xạ qua policy. shell=False không tự bảo vệ khỏi option injection nếu tool nhận giá trị bắt đầu bằng dấu gạch ngang hoặc có semantics nguy hiểm; tiếp tục validate theo contract của tool.

## 24. Không dùng output của job để tự nâng quyền

Một job trước có thể tạo field như deploy=true, role=admin, environment=production hoặc skip_scan=true. Consumer không được coi những field này là authorization.

Quy tắc:

- Job output chỉ mang dữ liệu/đề xuất đã được schema cho phép.
- Quyền lấy từ identity provider và policy service.
- Approval lấy từ nguồn có thẩm quyền và gắn với digest/target.
- Security gate được tính từ report đã xác minh.
- Environment protection không bị override bởi metadata.
- Workflow dispatch không được cho producer chọn quyền tùy ý.
- Field unknown hoặc conflict phải bị từ chối.

Nếu một job cần yêu cầu bước đặc quyền, nó tạo request có correlation ID. Control plane xác minh request và quyết định cấp quyền; producer không tự phát hành credential hoặc tự đánh dấu request approved.

## 25. Encoding, canonicalization và Unicode

Encoding khác nhau có thể làm validation và execution diễn giải cùng một dữ liệu theo cách khác. Ví dụ, path có ký tự Unicode tương đương, URL có percent encoding hoặc chuỗi có newline khác kiểu có thể vượt qua kiểm tra đơn giản.

Thực hành:

- Chọn encoding rõ ràng, thường UTF-8 cho metadata.
- Từ chối byte sequence không hợp lệ nếu schema yêu cầu UTF-8.
- Canonicalize trước khi kiểm tra path/identifier.
- Kiểm tra Unicode normalization khi identifier được so sánh.
- Không decode/encode nhiều lần theo các lớp không thống nhất.
- Giới hạn control characters và zero byte.
- Kiểm tra percent-encoding trước khi quyết định URL/path.
- Dùng parser cùng quy tắc canonicalization ở producer và consumer.

Không canonicalize theo cách làm mất khác biệt có ý nghĩa. Với security-sensitive identifier, ưu tiên alphabet đơn giản được định nghĩa rõ và ánh xạ sang internal ID.

## 26. Bảo vệ parser và công cụ xử lý metadata

Parser là một phần của attack surface. File metadata có thể rất lớn, lồng sâu, chứa key trùng, cấu trúc bất thường hoặc kích hoạt bug trong thư viện cũ.

Kiểm soát:

- Dùng parser được cập nhật và có lịch vá.
- Đặt giới hạn bytes, nesting depth, element count và string length.
- Tắt tính năng dynamic object construction nếu không cần.
- Không tải schema hoặc reference từ URL do input chỉ định.
- Không resolve external entity hoặc remote include tùy tiện.
- Parse trong process/container có quyền tối thiểu.
- Dùng timeout và memory limit.
- Xử lý parse error theo fail-closed policy cho gate bắt buộc.
- Ghi parser version và schema version trong evidence.

Nếu parser lỗi, không chuyển metadata sang shell hoặc công cụ khác để thử đọc. Giữ file ở quarantine và xử lý bằng parser/validator được phê duyệt.

## 27. Negative testing cho data-to-command boundary

Kiểm thử trong repository và runner thử nghiệm để chứng minh input chỉ được xử lý như dữ liệu.

| Kịch bản | Kết quả mong đợi |
|---|---|
| PR title chứa dấu nháy, newline hoặc shell metacharacter | Chỉ được hiển thị như text; không phát sinh command. |
| Branch name chứa ký tự ngoài quy tắc | Validation từ chối; không chọn target hoặc role. |
| Manual input yêu cầu environment không có trong allowlist | Job dừng trước khi cấp credential. |
| JSON có field role=admin hoặc deploy=true | Field bị bỏ qua/từ chối theo schema; không thay đổi quyền. |
| Metadata có duplicate key | Parser từ chối hoặc áp dụng policy duplicate-key rõ ràng. |
| YAML có tag/construct không được phép | Parser safe mode từ chối. |
| Artifact path chứa traversal hoặc symlink | File operation bị chặn. |
| URL metadata redirect sang host ngoài allowlist | Downloader dừng và không gửi credential. |
| Scanner finding chứa HTML/script | Dashboard escape output; không thực thi nội dung. |
| Job output chứa newline tạo field mới | Output validator từ chối hoặc dùng encoding an toàn. |
| Dynamic matrix vượt số phần tử cho phép | Workflow từ chối trước khi tạo job. |
| Tool output chứa command đề xuất | Consumer hiển thị/ghi nhận, không thực thi. |
| Digest có format đúng nhưng không khớp registry | Handoff bị từ chối. |
| Event payload tự khai repository/run ID | Consumer đối chiếu control plane; mismatch bị chặn. |
| Parser gặp file quá lớn hoặc lồng sâu | Dừng có giới hạn tài nguyên, không làm treo runner. |

Mỗi test cần xác minh cả hành vi và audit: input đến từ đâu, validation nào chạy, quyết định nào được đưa ra và không có credential/command nào bị kích hoạt. Không chỉ kiểm tra job trả exit code thất bại.

## 28. Checklist kiểm tra dữ liệu metadata như dữ liệu

- [ ] Đã lập danh mục input không tin cậy từ SCM event, source, dependency, artifact, webhook và tool output.
- [ ] Workflow không nội suy trực tiếp dữ liệu không tin cậy vào shell script hoặc expression động.
- [ ] Dữ liệu được truyền qua biến/file/API có cấu trúc và được quote/validate theo ngữ cảnh.
- [ ] Không dùng eval, shell command string hoặc dynamic code trên input.
- [ ] Job output/command file xử lý newline, delimiter và multiline data an toàn.
- [ ] Environment, role, workflow, action và deployment target dùng allowlist/control plane mapping.
- [ ] Metadata không tự quyết định approval, permission, secret access hoặc security gate.
- [ ] JSON/YAML parser có schema, size/depth limit, duplicate-key policy và safe parsing.
- [ ] File path được canonicalize; symlink, traversal và archive entry được kiểm tra.
- [ ] URL/registry reference có host/scheme/redirect allowlist, TLS và digest verification.
- [ ] Scanner/test report được xác minh schema, source digest, tool version và completeness.
- [ ] Log và dashboard escape control characters/HTML; không biến log thành command.
- [ ] Template render tách data khỏi template code và validate rendered output.
- [ ] Branch/tag/version không trực tiếp cấp quyền hoặc chọn account/role.
- [ ] Dynamic matrix và job output có giới hạn kích thước, phần tử và trust tier.
- [ ] Consumer xác minh producer/run/commit/artifact digest với nguồn có thẩm quyền.
- [ ] Process invocation dùng argument list hoặc API có cấu trúc; không nối command string.
- [ ] Parser/tool xử lý metadata chạy với quyền tối thiểu, timeout và memory limit.
- [ ] Negative tests bao phủ shell injection, expression injection, path traversal, URL redirect và output injection.
- [ ] Audit ghi nguồn input, validation result, policy decision và hành động downstream mà không lưu secret value.

Nếu một mục chưa đạt, ghi rõ source, consumer, ngữ cảnh diễn giải, dữ liệu điều khiển có thể bị ảnh hưởng, owner và điều kiện khắc phục. Ưu tiên luồng dữ liệu có thể kích hoạt command, cấp credential, chọn production target hoặc thay đổi security policy.

## Kết luận

Dữ liệu metadata trong CI/CD phải luôn được xử lý theo schema và ngữ cảnh của nó, không được biến thành lệnh hoặc quyền điều khiển chỉ vì pipeline đã nhận nó. Hãy giữ data plane tách khỏi control plane: xác minh producer và provenance, parse bằng thư viện an toàn, validate kiểu/độ dài/allowlist, truyền tham số qua API có cấu trúc và kiểm tra output tại consumer. Không nội suy input không tin cậy vào shell hoặc expression, không thực thi command được đề xuất trong report, và không để metadata tự chọn role, secret hay production target. Negative tests phải chứng minh injection không thay đổi hành vi; audit phải ghi nguồn input và quyết định. Những biện pháp này giúp pipeline xử lý metadata linh hoạt mà vẫn giữ ranh giới tin cậy, đặc quyền tối thiểu và tính toàn vẹn của bước phát hành.
