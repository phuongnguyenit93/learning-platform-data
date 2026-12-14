# Đưa dữ liệu vào biến thay vì ghép trực tiếp thành mã lệnh

Pipeline CI/CD thường nhận dữ liệu từ pull request, tên nhánh, tag, webhook, tham số chạy thủ công, metadata commit, file cấu hình và hệ thống bên ngoài. Các giá trị này có thể ảnh hưởng đến lệnh build, test, đóng gói hoặc triển khai. Nếu ghép trực tiếp dữ liệu vào chuỗi lệnh, một giá trị được xem là văn bản có thể bị shell, trình thông dịch hoặc công cụ tiếp theo hiểu thành cú pháp thực thi. Hậu quả có thể là chạy lệnh ngoài dự kiến, đọc secret, sửa workspace hoặc thay đổi artifact phát hành.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, nguyên tắc quan trọng là giữ ranh giới giữa **dữ liệu** và **mã lệnh**. Đưa đầu vào vào biến hoặc tham số được truyền riêng, kiểm tra kiểu và giá trị, sau đó gọi chương trình bằng danh sách đối số hoặc API có cấu trúc. Không tạo một chuỗi lệnh mới bằng cách nối các giá trị do người dùng hoặc hệ thống bên ngoài kiểm soát. Cách làm này cần đi cùng quyền tối thiểu, runner phù hợp và kiểm soát secret, vì một tiến trình nhận dữ liệu không đáng tin vẫn có thể gây hại nếu được chạy với quyền quá rộng.

## 1. Hiểu ranh giới giữa dữ liệu và mã

Một giá trị đầu vào có thể là:

- Tên nhánh, tag, revision, tên file hoặc đường dẫn.
- Tiêu đề và nội dung pull request, commit message, tên người dùng hoặc metadata webhook.
- Tham số workflow như môi trường đích, phiên bản, chế độ build hoặc tùy chọn kiểm thử.
- Tên package, image, registry, URL hoặc tham số truy vấn dịch vụ.
- Nội dung file được tải xuống, sinh ra, giải nén hoặc lấy từ repository khác.

Các giá trị này phải được xem là dữ liệu không đáng tin cho đến khi được xác thực theo ngữ cảnh. Việc đầu vào đến từ repository nội bộ hoặc được gửi qua giao diện CI không tự làm nó an toàn. Người đóng góp có thể kiểm soát nội dung pull request; webhook có thể nhận payload từ dịch vụ khác; người khởi chạy thủ công có thể nhập chuỗi đặc biệt hoặc chọn giá trị ngoài dự kiến.

**Mã lệnh** là nội dung được shell hoặc trình thông dịch phân tích thành thao tác. Ví dụ gồm shell script, PowerShell, Python, JavaScript, biểu thức template, SQL động, câu lệnh CLI và file cấu hình có khả năng gọi plugin hoặc hook. Khi dữ liệu được nối vào mã trước khi trình thông dịch phân tích, ký tự trong dữ liệu có thể thay đổi cấu trúc lệnh.

Luồng cần kiểm soát thường có dạng:

1. Pipeline tiếp nhận một giá trị từ nguồn bên ngoài hoặc người dùng.
2. Workflow chuyển giá trị đến một bước thực thi.
3. Shell, script hoặc công cụ phân tích giá trị đó.
4. Giá trị tác động đến lệnh, đường dẫn, truy vấn, tên tài nguyên hoặc lựa chọn môi trường.
5. Tiến trình thực hiện thao tác dưới danh tính và quyền của job.

Hãy tìm điểm mà dữ liệu đi vào một *sink* có khả năng thực thi hoặc truy cập tài nguyên. Kiểm soát ở điểm tiếp nhận cần phù hợp với cách dữ liệu được sử dụng ở sink; kiểm tra một chuỗi là tên môi trường hợp lệ không đủ nếu sau đó nó vẫn được ghép vào một đoạn shell động khác.

## 2. Nhận diện lỗi ghép dữ liệu thành lệnh

### 2.1. Nội suy trực tiếp vào script

Một mẫu nguy hiểm là đưa biểu thức lấy dữ liệu bên ngoài trực tiếp vào phần thân lệnh của workflow:

```yaml
# Mau khong an toan: gia tri PR duoc chen vao chuoi shell truoc khi shell phan tich
steps:
  - name: Deploy
    run: deploy-cli --message "${{ github.event.pull_request.title }}"
```

Nếu tiêu đề pull request chứa dấu nháy, dấu phân cách hoặc cú pháp shell, chuỗi lệnh sau nội suy có thể bị thay đổi trước khi shell thực thi. Dấu nháy bao quanh biểu thức không bảo đảm an toàn, vì quá trình nội suy của nền tảng xảy ra trước khi shell phân tích script.

Một trường hợp khác là nối tên nhánh hoặc tham số vào lệnh:

```sh
# Mau khong an toan
eval "build-tool --target $BUILD_TARGET"
```

`eval` yêu cầu shell phân tích chuỗi thêm một lần nữa. Dữ liệu vốn chỉ là giá trị biến có thể trở thành cú pháp mới. Các cách tương tự gồm `sh -c`, `bash -c`, `Invoke-Expression`, lệnh sinh từ template không escape và script được tạo bằng cách nối chuỗi.

### 2.2. Truyền dữ liệu qua biến môi trường

Với nền tảng CI hỗ trợ khai báo biến môi trường theo từng bước, hãy đưa giá trị vào biến trước, sau đó đọc biến trong script. Ví dụ minh họa theo cú pháp của một số nền tảng workflow:

```yaml
steps:
  - name: Deploy
    env:
      TARGET_ENV: ${{ inputs.target_environment }}
    run: |
      case "$TARGET_ENV" in
        staging|production) ;;
        *) printf '%s\n' 'Invalid deployment environment' >&2; exit 1 ;;
      esac

      deploy-cli --environment "$TARGET_ENV" manifest.yaml
```

Giá trị được truyền như dữ liệu trong môi trường của bước. Shell không phân tích lại các ký tự như dấu chấm phẩy hoặc dấu ngoặc nằm bên trong phần mở rộng biến được đặt trong dấu nháy kép. Tuy nhiên, vẫn cần kiểm tra giá trị theo danh sách cho phép, vì công cụ nhận đối số có thể diễn giải giá trị theo quy tắc riêng. Cú pháp `env` và biểu thức phụ thuộc nền tảng CI; hãy dùng cơ chế truyền input/environment được tài liệu chính thức hỗ trợ.

Biến môi trường giúp tách dữ liệu khỏi mã, nhưng không phải vùng lưu trữ bí mật tự động. Tiến trình con có thể kế thừa biến; log debug, dump môi trường hoặc script không đáng tin có thể đọc chúng. Không đặt secret vào biến của job xử lý mã không đáng tin và không truyền một biến có quyền rộng qua nhiều bước không cần dùng.

## 3. Truyền đối số theo cấu trúc thay vì tạo chuỗi lệnh

Khi gọi một chương trình từ script, ưu tiên API nhận tên chương trình và danh sách đối số riêng. Cách này tránh việc shell phân tích lại một chuỗi do ứng dụng tự ghép.

### 3.1. Python

```python
import os
import subprocess

target = os.environ["TARGET_ENV"]
allowed_targets = {"staging", "production"}

if target not in allowed_targets:
    raise SystemExit("Invalid deployment environment")

subprocess.run(
    ["deploy-cli", "--environment", target, "manifest.yaml"],
    check=True,
    shell=False,
)
```

Danh sách truyền cho `subprocess.run` giữ từng đối số tách biệt và `shell=False` tránh mở thêm shell để phân tích chuỗi. Chương trình đích vẫn có thể có quy tắc riêng cho đối số, nên cần kiểm tra giá trị và dùng cú pháp kết thúc phần tùy chọn như `--` khi công cụ hỗ trợ và khi dữ liệu có thể bị hiểu là cờ lệnh.

Không đổi ví dụ thành `subprocess.run("deploy-cli --environment " + target, shell=True)`. Cách đó quay lại việc tạo mã lệnh từ dữ liệu.

### 3.2. PowerShell

```powershell
$target = $env:TARGET_ENV
$allowedTargets = @("staging", "production")

if ($target -notin $allowedTargets) {
    throw "Invalid deployment environment"
}

$cliArgs = @("--environment", $target, "manifest.yaml")
& "deploy-cli" @cliArgs
```

Toán tử gọi `&` thực thi chương trình đã xác định; mảng đối số truyền từng giá trị riêng. Tránh dùng `Invoke-Expression` hoặc tạo một chuỗi PowerShell rồi thực thi chuỗi đó. Với đường dẫn hoặc tên file, cần xác thực và giới hạn trong thư mục làm việc được phép.

### 3.3. JavaScript/Node.js

```javascript
const { spawnSync } = require("node:child_process");

const target = process.env.TARGET_ENV;
const allowedTargets = new Set(["staging", "production"]);

if (!allowedTargets.has(target)) {
  throw new Error("Invalid deployment environment");
}

const result = spawnSync(
  "deploy-cli",
  ["--environment", target, "manifest.yaml"],
  { shell: false, stdio: "inherit" }
);

if (result.status !== 0) {
  throw new Error("Deployment command failed");
}
```

Đặt `shell: false` và truyền mảng đối số để tránh shell phân tích chuỗi. Không dùng `exec` với chuỗi lệnh chứa dữ liệu không đáng tin. Nếu cần chạy shell script, hãy gọi script cố định và truyền từng đối số theo cơ chế của runtime.

## 4. Xác thực đầu vào theo ngữ cảnh sử dụng

Đưa dữ liệu vào biến hoặc đối số giúp giữ cấu trúc lệnh, nhưng không thay thế xác thực. Giá trị có thể hợp lệ về cú pháp shell mà vẫn gây ra hành vi không mong muốn ở công cụ đích. Ví dụ, một chuỗi bắt đầu bằng `-` có thể bị CLI hiểu là tùy chọn; một đường dẫn có thể trỏ ra ngoài workspace; một URL có thể dẫn đến host không được phép.

Áp dụng các nguyên tắc sau:

- **Ưu tiên allowlist:** với môi trường, region, action hoặc chế độ chạy có tập giá trị hữu hạn, chỉ chấp nhận các giá trị đã định nghĩa.
- **Kiểm tra kiểu và miền giá trị:** số phải nằm trong khoảng cho phép; boolean phải là boolean; chuỗi phải có độ dài tối đa và định dạng rõ ràng.
- **Kiểm tra cấu trúc:** tên nhánh, revision, package, image và định danh tài nguyên cần theo cú pháp mà hệ thống đích hỗ trợ.
- **Chuẩn hóa trước khi kiểm tra:** chuẩn hóa Unicode, dấu phân cách đường dẫn hoặc biểu diễn URL khi phù hợp; không kiểm tra một dạng rồi sử dụng một dạng khác.
- **Giới hạn đường dẫn:** resolve đường dẫn, kiểm tra nó nằm trong workspace hoặc thư mục được phép và cân nhắc symlink.
- **Giới hạn URL/network:** chỉ cho phép scheme và host cần thiết; kiểm tra redirect và địa chỉ đích khi job có thể truy cập mạng nội bộ.
- **Từ chối đầu vào lỗi:** không âm thầm chuyển giá trị không hợp lệ thành môi trường production, đường dẫn mặc định hoặc lệnh thay thế.
- **Kiểm tra tại nơi sử dụng:** xác thực lại ở thành phần thực thi quan trọng, vì đầu vào có thể đến từ workflow khác hoặc artifact trung gian.

Ví dụ kiểm tra đường dẫn trong Python:

```python
from pathlib import Path

workspace = Path(".").resolve()
requested = Path(input_path)
resolved = (workspace / requested).resolve()

if resolved != workspace and workspace not in resolved.parents:
    raise SystemExit("Path is outside the workspace")
```

Kiểm tra sau `resolve()` giúp phát hiện đường dẫn chứa `..` và symlink trỏ ra ngoài workspace. Hãy xác định trước việc có cho phép thư mục gốc hay symlink không; ví dụ trên minh họa giới hạn phạm vi, không phải chính sách phù hợp cho mọi công cụ.

## 5. Tránh các cơ chế thực thi động

Một số API có chủ đích phân tích dữ liệu thành mã. Chúng thường làm mờ ranh giới dữ liệu/mã và cần được loại bỏ khỏi đường xử lý đầu vào không đáng tin:

| Cơ chế | Rủi ro | Cách xử lý |
|---|---|---|
| `eval`, `exec` hoặc `Invoke-Expression` | Diễn giải chuỗi dữ liệu thành biểu thức/lệnh. | Dùng cấu trúc dữ liệu, hàm có tên cố định hoặc dispatch qua allowlist. |
| `sh -c`, `bash -c`, `cmd /c` với chuỗi ghép | Shell phân tích lại chuỗi chứa đầu vào. | Gọi executable cố định và truyền đối số riêng; nếu cần shell, giữ script cố định. |
| Template chứa nội dung người dùng | Nội dung có thể được diễn giải thành biểu thức template hoặc mã. | Dùng template cố định, truyền dữ liệu vào trường đã escape theo ngữ cảnh. |
| Sinh YAML/JSON bằng nối chuỗi | Dấu nháy, newline hoặc ký tự đặc biệt có thể thay đổi cấu trúc. | Dùng serializer chuẩn và schema validation. |
| SQL hoặc truy vấn động | Dữ liệu có thể thay đổi cú pháp truy vấn. | Dùng parameterized query và API truy vấn có tham số. |
| Script tải từ URL rồi chạy trực tiếp | Nguồn bên ngoài kiểm soát mã được thực thi trong runner. | Pin nguồn/version, xác minh checksum/chữ ký, review và chạy trong môi trường cô lập. |

Nếu pipeline cần chọn một thao tác trong số nhiều thao tác, dùng bảng ánh xạ từ giá trị đã xác thực sang hàm hoặc lệnh cố định. Không để đầu vào quyết định một đoạn mã tùy ý.

## 6. Cẩn trọng với tên tùy chọn, đường dẫn và nội dung file

Ngay cả khi không có shell injection, dữ liệu có thể bị công cụ đích diễn giải sai:

- **Option injection:** một tên file bắt đầu bằng dấu `-` có thể bị CLI hiểu là cờ. Khi công cụ hỗ trợ, dùng `--` để kết thúc phần tùy chọn hoặc chuyển đường dẫn qua tham số chuyên biệt.
- **Path traversal:** `../` hoặc symlink có thể khiến bước đọc/ghi truy cập ngoài thư mục dự kiến. Resolve đường dẫn và kiểm tra phạm vi sau chuẩn hóa.
- **Wildcard/globbing:** shell có thể mở rộng `*`, `?` hoặc pattern thành nhiều file. Quote biến và dùng API file thay vì ghép pattern từ dữ liệu.
- **Newline/control characters:** giá trị có thể làm hỏng file cấu hình, log hoặc giao thức dòng lệnh. Kiểm tra độ dài, ký tự và escape theo định dạng đích.
- **Parser khác nhau:** YAML, JSON, TOML, XML và template có quy tắc escape riêng. Dùng serializer thay vì tự nối chuỗi.
- **Archive extraction:** tên file trong archive có thể chứa đường dẫn bất thường hoặc symlink. Kiểm tra đích giải nén và không thực thi file chỉ vì nó vừa được giải nén.

Không áp dụng một hàm escape chung cho mọi ngữ cảnh. Escape HTML không bảo vệ shell; quote shell không bảo vệ SQL; JSON serialization không tự xác thực đường dẫn. Chọn biện pháp theo đúng parser hoặc API sẽ nhận dữ liệu.

## 7. Xử lý đầu vào trong workflow CI/CD

Workflow cần phân biệt input đáng tin và không đáng tin theo nguồn phát sinh. Pull request từ fork, webhook bên ngoài, metadata commit và input thủ công nên được xem là không đáng tin cho đến khi được kiểm tra. Các bước sau cần được rà soát:

1. **Trigger:** ai có thể tạo sự kiện, gửi payload hoặc khởi chạy workflow?
2. **Expression:** giá trị nào được nội suy vào YAML, shell, template hoặc tên job?
3. **Environment/argument:** dữ liệu có được truyền qua biến hoặc danh sách đối số riêng không?
4. **Validation:** có allowlist, giới hạn độ dài, kiểu và miền giá trị không?
5. **Execution:** chương trình nào sử dụng dữ liệu, dưới danh tính và quyền nào?
6. **Output:** dữ liệu có được ghi ra log, summary, artifact, cache hoặc workflow command không?

Ví dụ với metadata pull request, hãy chuyển giá trị vào một biến môi trường theo cơ chế được nền tảng hỗ trợ, rồi dùng script cố định để xử lý. Nếu cần hiển thị tiêu đề PR, escape newline và ký tự điều khiển trước khi ghi vào summary; không ghép tiêu đề vào một lệnh shell.

Các biểu thức workflow cũng cần được xem xét. Một biểu thức được đặt trong trường `run` có thể được nội suy trước khi shell phân tích; cùng biểu thức đặt trong trường `env` hoặc input có cấu trúc có thể được nền tảng truyền như dữ liệu. Chi tiết khác nhau giữa các nền tảng, vì vậy hãy kiểm tra thứ tự đánh giá và cơ chế truyền biến trong tài liệu của nền tảng CI đang dùng.

## 8. Không để đầu vào điều khiển secret hoặc quyền triển khai

Giữ dữ liệu và mã tách biệt vẫn chưa đủ nếu job xử lý đầu vào không đáng tin có thể đọc secret hoặc truy cập tài nguyên nhạy cảm. Một pull request có thể sửa script test, sau đó script đọc mọi biến môi trường của job. Do đó:

- Tách job kiểm tra mã đóng góp khỏi job phát hành có secret.
- Không cấp credential production, token ghi repository hoặc quyền ký artifact cho job từ fork.
- Dùng runner tạm thời và workspace riêng cho mã không đáng tin; không chia sẻ cache ghi được với job đặc quyền nếu chưa có kiểm soát nguồn.
- Giới hạn network, filesystem, container capability và quyền truy cập socket của tiến trình build/test.
- Cấp credential ngắn hạn theo workload identity cho đúng job và đúng môi trường.
- Đặt bước phê duyệt và security gate trước thao tác triển khai hoặc ghi artifact phát hành.
- Ghi lại nguồn trigger, revision, danh tính job, digest đầu ra và kết quả kiểm tra.

Biến môi trường là phương thức truyền dữ liệu, không phải ranh giới cô lập. Mọi mã chạy trong cùng job có thể có khả năng đọc các biến mà job nhận. Secret chỉ nên được cấp cho bước đáng tin cậy và thực sự cần sử dụng nó.

## 9. Kiểm soát dữ liệu khi ghi log và tạo đầu ra

Đầu vào không đáng tin cũng có thể tấn công người hoặc hệ thống đọc đầu ra. Một tiêu đề PR chứa newline có thể làm giả nhiều dòng log; ký tự điều khiển có thể tác động đến terminal; nội dung Markdown có thể chèn liên kết hoặc làm sai định dạng báo cáo; chuỗi đặc biệt có thể bị hiểu thành workflow command của nền tảng CI.

Khi ghi đầu ra:

- Không in nguyên văn dữ liệu đầu vào nếu không cần thiết; ưu tiên ghi mã định danh hoặc thông báo đã chuẩn hóa.
- Loại bỏ hoặc escape ký tự điều khiển và newline theo định dạng log/summary.
- Dùng thư viện logging và serializer thay vì tự ghép chuỗi JSON, YAML hoặc Markdown.
- Không cho dữ liệu đầu vào tạo lệnh điều khiển workflow như thiết lập biến, annotation hoặc output nếu nền tảng có giao thức đặc biệt.
- Không ghi secret, token, header xác thực hoặc dữ liệu cá nhân vào log.
- Giới hạn kích thước output để tránh log flooding và kiểm soát quyền đọc báo cáo.

Nếu cần hiển thị giá trị để phục vụ chẩn đoán, ghi rõ đó là dữ liệu chưa xác thực và mã hóa các ký tự có thể làm thay đổi cấu trúc đầu ra. Luôn kiểm tra cơ chế command/annotation của nền tảng CI trước khi ghi nội dung do người dùng kiểm soát.

## 10. Ví dụ luồng xử lý input an toàn

Sơ đồ sau minh họa cách một tham số môi trường đi từ trigger đến bước triển khai. Dữ liệu được truyền như một giá trị, kiểm tra theo allowlist, sau đó được chuyển thành đối số riêng cho lệnh cố định. Job chỉ được cấp quyền triển khai sau khi qua điều kiện phê duyệt.

```mermaid
flowchart TD
    A[Manual input / PR metadata] --> B[Workflow input binding]
    B --> C[Environment variable]
    C --> D[Type and allowlist validation]
    D --> E{Valid?}
    E -->|No| F[Reject and record safe error]
    E -->|Yes| G[Fixed script / argument array]
    G --> H[CLI with least privilege]
    I[Approval + security gate] --> H
    H --> J[Deployment result]
    J --> K[Audit event]
```

Một luồng an toàn cần giữ các thuộc tính sau:

- Workflow nhận dữ liệu qua input có kiểu hoặc trường môi trường được hỗ trợ.
- Script không nội suy dữ liệu vào mã nguồn hoặc tạo chuỗi lệnh động.
- Giá trị được kiểm tra trước khi chuyển đến công cụ; lỗi thì dừng với thông báo an toàn.
- Lệnh và executable được xác định cố định; đối số được truyền riêng.
- Job chỉ có quyền cần thiết, không giữ secret ngoài phạm vi nhiệm vụ.
- Kết quả và metadata được ghi theo định dạng an toàn, có thể kiểm toán.

## 11. Quy trình rà soát input-to-command

Khi review một workflow hoặc script, thực hiện theo các bước:

1. **Liệt kê nguồn:** trigger, input thủ công, payload webhook, metadata PR/commit, biến môi trường, file tải xuống và artifact.
2. **Tìm nơi sử dụng:** `run`, shell, PowerShell, `subprocess`, `exec`, template, SQL, CLI, script build và lệnh deploy.
3. **Lần theo luồng:** xác định giá trị nào từ nguồn đi đến tham số hoặc biểu thức nào ở sink.
4. **Kiểm tra cách truyền:** dữ liệu có được đưa vào biến hoặc đối số riêng hay bị ghép vào chuỗi mã?
5. **Kiểm tra xác thực:** allowlist, kiểu, độ dài, miền giá trị, chuẩn hóa và giới hạn đường dẫn/URL có phù hợp không?
6. **Kiểm tra quyền:** tiến trình có thể đọc secret, ghi repository/registry, truy cập cloud hoặc triển khai không?
7. **Kiểm tra đầu ra:** giá trị có thể làm hỏng log, summary, artifact hoặc workflow command không?
8. **Ghi bằng chứng:** lưu revision workflow, kết quả review, test đầu vào biên và các kiểm soát đã xác minh.

Nên bổ sung test với đầu vào rỗng, quá dài, sai kiểu, ký tự nháy, dấu phân cách, newline, ký tự Unicode, tiền tố `-`, đường dẫn `..` và giá trị ngoài allowlist. Test cần chứng minh dữ liệu được xử lý như dữ liệu và đầu vào không hợp lệ bị từ chối; không cần chạy payload thực thi nguy hiểm trên môi trường có quyền thật.

## 12. Checklist rà soát

- [ ] Đã xác định tất cả nguồn input từ PR, fork, webhook, tag, API và thao tác thủ công.
- [ ] Không nội suy trực tiếp dữ liệu không đáng tin vào phần thân shell hoặc script.
- [ ] Không dùng `eval`, `exec`, `Invoke-Expression` hoặc `sh -c` với chuỗi ghép từ input.
- [ ] Dữ liệu được truyền qua biến môi trường hoặc input có cấu trúc theo cơ chế của nền tảng.
- [ ] Chương trình được gọi bằng executable cố định và danh sách đối số riêng khi có thể.
- [ ] Input có allowlist, kiểm tra kiểu, độ dài, miền giá trị và chuẩn hóa phù hợp.
- [ ] Đường dẫn được resolve và giới hạn trong workspace; URL/host được giới hạn khi cần.
- [ ] Option injection, wildcard, newline, symlink và archive extraction đã được xem xét.
- [ ] Template và file YAML/JSON được tạo bằng serializer hoặc API an toàn.
- [ ] Job xử lý input không đáng tin không có secret hoặc quyền triển khai không cần thiết.
- [ ] Log, summary và workflow command không diễn giải dữ liệu đầu vào thành cấu trúc điều khiển.
- [ ] Có test đầu vào biên và bằng chứng review cho các đường input-to-command quan trọng.

## 13. Hồ sơ cần lưu

Với mỗi luồng input quan trọng, lưu:

1. **Nguồn và chủ sở hữu:** loại trigger, người/hệ thống tạo dữ liệu, mức tin cậy và quyền gửi.
2. **Đường truyền:** workflow, biến, file hoặc đối số đi qua trước khi đến bước thực thi.
3. **Sink và trình thông dịch:** shell, runtime, CLI, template hoặc API tiếp nhận giá trị.
4. **Kiểm soát:** cách truyền dữ liệu, quy tắc validation, allowlist, quyền job, cô lập runner và xử lý lỗi.
5. **Bằng chứng:** review, test đầu vào biên, log đã làm sạch, workflow revision và kết quả kiểm tra.

Rà soát lại khi thêm trigger, tham số workflow, script, action/plugin, công cụ build hoặc bước triển khai. Giữ dữ liệu ở dạng dữ liệu từ điểm tiếp nhận đến nơi sử dụng giúp ngăn đầu vào bên ngoài thay đổi cấu trúc lệnh, đồng thời làm rõ quyền và trách nhiệm của từng bước trong pipeline CI/CD.
