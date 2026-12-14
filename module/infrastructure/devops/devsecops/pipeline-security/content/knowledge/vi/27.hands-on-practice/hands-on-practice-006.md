# Kiểm tra đầu vào bằng dữ liệu vô hại có ký tự đặc biệt

Bài thực hành này hướng dẫn kiểm tra cách pipeline tiếp nhận, truyền, xác thực và ghi nhận dữ liệu đầu vào có ký tự đặc biệt. Trong `DEVSECOPS_PIPELINE_SECURITY`, dữ liệu có thể đến từ pull request, workflow dispatch, tag, form phát hành, webhook, package metadata hoặc tham số triển khai. Nếu một giá trị được ghép trực tiếp vào shell command, SQL, đường dẫn, YAML, log hay workflow command, ký tự có ý nghĩa trong ngữ cảnh đó có thể làm thay đổi cách hệ thống xử lý dữ liệu.

Mục tiêu của bài là dùng các chuỗi thử nghiệm vô hại để xác minh dữ liệu luôn được xử lý như dữ liệu. Bạn sẽ tạo fixture có dấu nháy, dấu phân cách, dấu ngoặc, ký tự Unicode, khoảng trắng, dấu xuống dòng và chuỗi giống workflow annotation; sau đó kiểm tra validation, encoding, logging và cách truyền tham số. Không dùng payload phá hoại, secret thật hoặc lệnh có tác dụng phụ. Mọi phép thử chạy trong repository/runner sandbox, với quyền tối thiểu và không có production credential.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Xác định nguồn đầu vào không tin cậy trong workflow và script CI/CD.
- Phân biệt validation với escaping/encoding theo từng output context.
- Tạo bộ dữ liệu thử nghiệm vô hại có ký tự đặc biệt và Unicode.
- Kiểm tra dữ liệu qua YAML, workflow expression, environment variable, shell, script và log.
- Truyền tham số bằng API an toàn thay vì ghép chuỗi lệnh.
- Phát hiện lỗi khi dữ liệu làm thay đổi cú pháp, cấu trúc hoặc workflow command.
- Ghi expected result, test evidence và quyết định xử lý khi validation thất bại.

Sản phẩm bàn giao gồm: danh sách nguồn input, fixture dữ liệu, ma trận context, kết quả kiểm thử, các thay đổi cần thiết và evidence liên kết với commit/run. Bài này chỉ kiểm tra cách xử lý input; nó không thay thế review workflow, security scanning hoặc kiểm thử quyền của toàn bộ pipeline.

## 2. Tình huống thực hành

Bạn đang xây dựng workflow release cho dịch vụ giả lập `payments-api`. Workflow nhận một trường `release_note` và một trường `deployment_label` từ form phát hành. Giá trị có thể do developer nhập hoặc được truyền từ webhook. Workflow dùng các giá trị này để tạo metadata, gọi script kiểm tra release và ghi thông tin vào log.

Một số dữ liệu hợp lệ có thể chứa dấu nháy, dấu gạch, dấu ngoặc, ký tự `&`, `|`, `$`, dấu phẩy hoặc chữ tiếng Việt. Không nên mặc định mọi ký tự đặc biệt đều độc hại. Quy tắc đúng phụ thuộc ý nghĩa của trường: deployment label có thể chỉ cho phép chữ/số/gạch nối, trong khi release note có thể cho phép dấu câu và Unicode.

Trong bài thực hành, giả định các giá trị sau là dữ liệu kiểm tra, không phải lệnh:

- `release-candidate-7`
- `O'Brien`
- `quoted "release" note`
- `semi; pipe| amp& dollar$ parens()`
- `` backtick ` fixture ``
- `<label> & text`
- `Thanh toán – bản thử nghiệm`
- `build 🚀`
- `::notice::fixture-data`
- `line one` và `line two` trong một trường đa dòng riêng.

Chuỗi `$(fixture)` nếu được dùng trong fixture cũng chỉ là chuỗi ký tự để kiểm tra cách truyền dữ liệu. Không đưa nội dung fixture vào command string, không chạy nó và không dùng dữ liệu có thể thay đổi/xóa tài nguyên thật.

## 3. Xác định nguồn và luồng của input

Trước khi viết test, lập inventory cho các nguồn dữ liệu có thể đi vào pipeline.

| Nguồn | Ví dụ | Mức độ tin cậy mặc định | Kiểm tra cần có |
|---|---|---|---|
| Pull request title/body | Tiêu đề PR, mô tả thay đổi | Không tin cậy | Giới hạn độ dài, encoding, không ghép vào shell |
| Branch/tag name | `release/2026.12` | Không tin cậy cho đến khi policy xác minh | Kiểm tra ref và protected rule |
| Workflow dispatch input | Release note, target label | Không tin cậy | Schema, length, character policy theo field |
| Webhook payload | Repository, actor, package metadata | Không tin cậy | Xác thực chữ ký webhook, schema và replay protection |
| Artifact metadata | Package name, version, digest | Phải xác minh nguồn | Digest/provenance, không tin tên do caller cung cấp |
| Environment variable | Giá trị được truyền vào job | Phụ thuộc nguồn tạo | Tránh nội suy vào code; kiểm tra ở consumer |
| Secret reference | Tên secret hoặc key ID | Sensitive metadata | Allowlist reference; không log secret value |
| Deployment parameter | Namespace, service, region | Không tin cậy cho đến khi allowlist | Map sang resource ID đã được phê duyệt |

Vẽ đường đi của một giá trị từ nơi nhập đến nơi sử dụng. Ví dụ: workflow dispatch input → workflow expression → environment variable → Node script → JSON metadata → log. Ghi rõ tại mỗi bước dữ liệu được parse, normalize, validate, encode hay serialize như thế nào.

Không coi dữ liệu an toàn chỉ vì nó đã đi qua Git platform hoặc được đưa vào environment variable. Validation cần được thực hiện tại ranh giới nơi ứng dụng hiểu ý nghĩa của giá trị; encoding cần thực hiện tại nơi giá trị được đưa vào một output context cụ thể.

## 4. Phân biệt validation, normalization và encoding

Ba thao tác này giải quyết các vấn đề khác nhau:

- **Validation:** xác định giá trị có đáp ứng quy tắc của trường hay không, ví dụ độ dài, định dạng, enum hoặc giới hạn môi trường.
- **Normalization:** chuyển biểu diễn tương đương về một dạng thống nhất, ví dụ Unicode NFC, nếu nghiệp vụ cho phép.
- **Encoding/escaping:** biểu diễn dữ liệu an toàn trong một context như HTML, URL, JSON hoặc shell argument.

Không dùng một phép thay ký tự chung cho mọi nơi. HTML escaping không bảo vệ SQL; URL encoding không bảo vệ shell; shell quoting không làm một chuỗi an toàn khi đưa vào YAML hoặc workflow command. Dùng serializer hoặc parameterized API dành riêng cho context.

Đặc biệt, không nên tạo denylist chung kiểu “cấm dấu nháy, dấu chấm phẩy, dấu `$`”. Cách này thường vừa chặn dữ liệu hợp lệ vừa bỏ sót cách diễn giải trong context khác. Hãy định nghĩa schema theo trường và sử dụng API an toàn ở điểm tiêu thụ.

## 5. Bước 1 — Xây dựng fixture vô hại

Tạo file fixture chỉ chứa dữ liệu kiểm thử, không chứa secret, đường dẫn thật hoặc thông tin khách hàng. Có thể dùng JSON để giữ chính xác dấu nháy và ký tự Unicode.

```json
{
  "singleLine": [
    "release-candidate-7",
    "O'Brien",
    "quoted \"release\" note",
    "semi; pipe| amp& dollar$ parens()",
    "backtick ` fixture",
    "<label> & text",
    "Thanh toán – bản thử nghiệm",
    "build 🚀",
    "::notice::fixture-data",
    "$(fixture)"
  ],
  "multiLine": "line one\nline two",
  "controlCharacterExample": "nul:\u0000"
}
```

Các chuỗi trên là giá trị dữ liệu. Không copy chúng vào command line hoặc nội suy vào một đoạn shell. `controlCharacterExample` là fixture để xác nhận NUL bị từ chối; JSON biểu diễn nó bằng escape sequence. Không truyền byte NUL trực tiếp qua shell environment vì nhiều API hệ điều hành không hỗ trợ NUL trong tên/giá trị chuỗi.

Tạo thêm fixture biên cho độ dài: một chuỗi ngắn, một chuỗi đúng giới hạn, một chuỗi vượt giới hạn và một chuỗi Unicode có số byte UTF-8 khác số code point. Không cần dùng chuỗi rất lớn; kích thước nhỏ trong sandbox đủ để kiểm tra logic giới hạn.

## 6. Bước 2 — Định nghĩa hợp đồng cho từng trường

Không áp dụng cùng quy tắc cho `deployment_label` và `release_note`.

| Trường | Mục đích | Quy tắc minh họa | Ký tự đặc biệt |
|---|---|---|---|
| `deployment_label` | Nhãn định danh ngắn | Chữ thường, số, dấu gạch nối; giới hạn độ dài; không có khoảng trắng | Từ chối nếu không thuộc allowlist |
| `release_note` | Văn bản mô tả release | Unicode, dấu câu và khoảng trắng; giới hạn byte/code point; một dòng hoặc đa dòng theo schema | Cho phép nếu consumer serialize đúng |
| `environment` | Chọn môi trường | Enum từ `staging`, `production` | Không nhận tên tùy ý |
| `artifact_digest` | Định danh artifact | Thuật toán và digest đúng định dạng; so với provenance | Không nhận tag/name thay digest |
| `service` | Chọn service triển khai | Map từ service ID đã đăng ký | Không dùng trực tiếp làm path/resource name tùy ý |

Với mỗi trường, ghi: kiểu dữ liệu, required/optional, min/max length, đơn vị đo, Unicode policy, control character policy, allowed values, normalization rule, output contexts và hành vi khi invalid. Quy tắc phải đến từ yêu cầu nghiệp vụ, không phải từ một danh sách ký tự “trông nguy hiểm”.

## 7. Bước 3 — Kiểm tra độ dài và Unicode

Độ dài có thể được tính theo byte, code point hoặc grapheme cluster. Các hệ thống có thể dùng cách tính khác nhau. Ví dụ một emoji có thể gồm nhiều code point; chữ có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc ký tự kết hợp.

Quy trình kiểm tra:

1. Xác định giới hạn của giao thức và consumer.
2. Tính kích thước UTF-8 nếu dữ liệu được truyền/lưu theo byte.
3. Tính code point nếu quy tắc nghiệp vụ nói về số ký tự Unicode.
4. Chọn Unicode normalization form (thường NFC nếu phù hợp) và ghi rõ có normalize hay reject.
5. Kiểm tra control characters theo loại trường.
6. Kiểm tra newline/tab chỉ được phép trong trường đa dòng.
7. Không cắt chuỗi giữa một chuỗi byte UTF-8 hoặc grapheme cluster.

Không tự động loại bỏ dấu tiếng Việt hoặc ký tự Unicode chỉ để tránh lỗi kỹ thuật. Nếu một định danh hạ tầng chỉ hỗ trợ ASCII, hãy định nghĩa allowlist riêng và giải thích rõ. Trường ghi chú có thể hỗ trợ Unicode đầy đủ nhưng vẫn giới hạn kích thước và control characters.

## 8. Bước 4 — Kiểm tra input trong workflow mà không nội suy vào shell

Một lỗi thường gặp là ghép trực tiếp dữ liệu vào command trong YAML:

```yaml
# Mẫu không an toàn: expression được chèn vào nội dung shell.
steps:
  - name: Unsafe example
    run: echo "${{ inputs.release_note }}"
```

Nếu input chứa ký tự có ý nghĩa với shell hoặc xuống dòng, nội dung script có thể bị thay đổi trước khi chạy. Dùng environment variable hoặc input API để truyền dữ liệu, rồi đọc như dữ liệu trong chương trình.

```yaml
permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Validate release metadata
        env:
          RELEASE_NOTE: ${{ inputs.release_note }}
          DEPLOYMENT_LABEL: ${{ inputs.deployment_label }}
        run: node scripts/validate-release-input.mjs
```

Trong script, đọc `process.env.RELEASE_NOTE` và `process.env.DEPLOYMENT_LABEL`. Không ghép chúng vào chuỗi command, không dùng `eval`, không dùng shell expansion để tạo thêm câu lệnh. Environment variable giúp tránh việc giá trị được parse như một phần của shell source; nó không tự xác thực nội dung và không nên được log nguyên văn.

Với input đa dòng hoặc kích thước lớn, kiểm tra giới hạn của CI platform và cách nền tảng truyền environment. Nếu cần lưu thành file, dùng API ghi file với encoding xác định và quyền truy cập hạn chế; không xây file path từ input tùy ý.

## 9. Ví dụ validator theo schema trong Node.js

Ví dụ sau minh họa cách validate một nhãn đơn dòng và một release note. Nó chỉ đọc environment variable, không thực thi chuỗi đầu vào và chỉ ghi metadata an toàn ra stdout.

```javascript
const label = process.env.DEPLOYMENT_LABEL ?? "";
const note = process.env.RELEASE_NOTE ?? "";

function validateLabel(value) {
  const bytes = Buffer.byteLength(value, "utf8");
  const allowed = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

  return {
    ok: bytes > 0 && bytes <= 48 && allowed.test(value),
    bytes
  };
}

function validateReleaseNote(value) {
  const bytes = Buffer.byteLength(value, "utf8");
  const hasForbiddenControl = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(value);
  const hasNewline = /[\r\n]/u.test(value);
  const normalized = value.normalize("NFC");

  return {
    ok: bytes <= 2048 && !hasForbiddenControl && !hasNewline,
    bytes,
    normalizedChanged: normalized !== value
  };
}

const labelResult = validateLabel(label);
const noteResult = validateReleaseNote(note);

// Chỉ in kết quả và kích thước; không in nội dung input.
process.stdout.write(JSON.stringify({
  label: labelResult,
  releaseNote: noteResult
}) + "\n");

if (!labelResult.ok || !noteResult.ok) {
  process.exitCode = 1;
}
```

Đây là ví dụ chính sách cho một trường label ASCII và một release note đơn dòng. Nếu release note cần nhiều dòng, thay quy tắc newline bằng schema đa dòng có giới hạn số dòng và byte. Quyết định normalize cần nhất quán: có thể lưu dạng NFC đã chuẩn hóa, hoặc từ chối nếu hệ thống yêu cầu giữ nguyên byte đầu vào. Không chỉ báo `normalizedChanged` rồi bỏ qua kết quả.

Regex allowlist ở `deployment_label` là phù hợp vì trường này là định danh có grammar hẹp. Không áp dụng regex đó cho release note. Các ký tự `'`, `;`, `$`, `&` hoặc `<` không tự động là độc hại; chúng chỉ cần được encode đúng khi đi vào context tương ứng.

## 10. Bước 5 — Kiểm tra truyền tham số cho subprocess

Nếu script cần gọi một công cụ bên ngoài, tránh tạo command string từ input. Dùng API truyền executable và argument tách biệt, tắt shell nếu thư viện hỗ trợ.

Ví dụ Node.js:

```javascript
import { spawn } from "node:child_process";

const label = process.env.DEPLOYMENT_LABEL ?? "";
const result = validateLabel(label);

if (!result.ok) {
  throw new Error("deployment label rejected");
}

const child = spawn(
  "release-metadata-tool",
  ["--label", label],
  { shell: false, stdio: "inherit" }
);

child.on("exit", (code) => {
  process.exitCode = code ?? 1;
});
```

Tên executable phải đến từ cấu hình tin cậy, không từ input. Argument array ngăn shell diễn giải dấu phân cách như cú pháp shell, nhưng công cụ nhận argument vẫn phải validate theo ngữ nghĩa riêng. Một giá trị bắt đầu bằng `-` có thể bị công cụ hiểu là option; dùng `--` end-of-options nếu công cụ hỗ trợ hoặc API chuyên biệt. Không dùng `shell: true` với dữ liệu không tin cậy.

Không truyền secret qua command-line argument vì có thể xuất hiện trong process listing hoặc diagnostic. Dùng cơ chế credential/secret manager phù hợp và giới hạn scope.

## 11. Bước 6 — Kiểm tra cách dữ liệu xuất hiện trong log

CI runner có thể diễn giải một số dòng stdout thành workflow command hoặc annotation. Nếu in trực tiếp input không tin cậy, một chuỗi có cấu trúc giống command có thể làm thay đổi log annotation hoặc output của job.

Các nguyên tắc:

- Không in raw input nếu không cần cho mục đích điều tra.
- Log trạng thái validation, độ dài, field name và request ID thay vì nội dung.
- Nếu cần giữ giá trị để debug, lưu trong evidence store có quyền hạn chế và serialize an toàn.
- Không nối input trực tiếp vào dòng lệnh workflow annotation.
- Kiểm tra quy tắc command parsing của CI provider; không giả định stdout là văn bản thuần.
- Redact secret trước khi log; masking không thay thế việc tránh ghi secret.

Fixture `::notice::fixture-data` chỉ nên nằm trong file test và được xử lý trong bộ kiểm thử. Không echo nguyên văn fixture này ra stdout của runner. Trong kết quả, ghi `input_case=workflow-command-looking-string`, `accepted=true/false` và test ID.

## 12. Bước 7 — Kiểm tra serialize JSON và YAML

Không tạo JSON hoặc YAML bằng cách ghép chuỗi thủ công. Dấu nháy, dấu hai chấm, dấu `#`, newline và Unicode có thể làm thay đổi cấu trúc nếu không được serialize đúng.

Mẫu sai:

```javascript
// Không nối chuỗi input trực tiếp vào cấu trúc JSON.
const output = '{"release_note":"' + note + '"}';
```

Mẫu đúng:

```javascript
const output = JSON.stringify({
  release_note: note,
  deployment_label: label
});
```

Với YAML, dùng thư viện serializer được duy trì và kiểm tra schema sau khi serialize. Không tự tạo YAML bằng nối chuỗi hoặc chèn input vào block scalar. Khi đọc lại, xác minh kiểu dữ liệu và giá trị tương đương; một chuỗi có dấu `:` hoặc `#` không được biến thành mapping/comment ngoài ý muốn.

Nếu output sẽ được dùng như workflow configuration, không cho phép input người dùng ghi trực tiếp vào YAML workflow hoặc policy file. Input runtime chỉ nên cung cấp giá trị cho schema đã được định nghĩa, không được thay đổi cấu trúc quyền hoặc step.

## 13. Bước 8 — Kiểm tra các output context khác

Một chuỗi được validate vẫn cần encode theo context nơi nó được dùng.

| Context | Cách xử lý an toàn | Điều cần tránh |
|---|---|---|
| Shell | Environment variable hoặc argument array; quote đúng; không dùng shell nếu không cần | Ghép input vào command string, `eval`, `shell: true` |
| SQL | Parameterized query/prepared statement | Nối input vào câu SQL |
| HTML | Template auto-escape hoặc `textContent` | Gán dữ liệu không tin cậy vào `innerHTML` |
| URL | Encode từng path/query component theo URL API | Encode cả URL tùy tiện hoặc nối raw value |
| JSON | `JSON.stringify` hoặc serializer chuẩn | Tự nối dấu nháy/escape |
| YAML | Serializer và schema validation | Nối raw input vào YAML source |
| Regex | Escape literal nếu input là chuỗi tìm kiếm; dùng regex cố định nếu có thể | Biên dịch raw input thành regex không giới hạn |
| File path | Chọn từ ID allowlist; resolve và kiểm tra nằm trong root cho phép | Dùng raw input làm path hoặc tên file tùy ý |
| CI workflow command | Không in raw input; dùng output/API có cấu trúc và provider-specific handling | Echo chuỗi bắt đầu bằng cú pháp workflow command |
| Log | Ghi metadata, JSON serialize và redact | In raw input, token hoặc secret |

Validation chỉ trả lời giá trị có phù hợp nghiệp vụ không. Encoding trả lời cách biểu diễn giá trị an toàn ở một context. Cần cả hai khi dữ liệu đi qua nhiều context.

## 14. Bước 9 — Tạo ma trận kiểm thử dữ liệu vô hại

Với mỗi fixture, ghi expected behavior theo field. Không kỳ vọng mọi chuỗi đều được chấp nhận ở mọi nơi.

| Test ID | Fixture | Trường thử | Kết quả mong đợi |
|---|---|---|---|
| IN-01 | `release-candidate-7` | `deployment_label` | Accept |
| IN-02 | `O'Brien` | `release_note` | Accept; serialize đúng |
| IN-03 | `quoted "release" note` | `release_note` | Accept; JSON round-trip giữ nguyên |
| IN-04 | `semi; pipe| amp& dollar$ parens()` | `release_note` | Accept; không tạo command/argument mới |
| IN-05 | `backtick ` fixture` | `release_note` | Accept; không thực thi nội dung |
| IN-06 | `<label> & text` | `release_note` | Accept; HTML output được encode/text-only |
| IN-07 | `Thanh toán – bản thử nghiệm` | `release_note` | Accept; Unicode được giữ đúng |
| IN-08 | `build 🚀` | `release_note` | Accept; length tính đúng theo policy |
| IN-09 | `::notice::fixture-data` | `release_note` | Accept như dữ liệu; không tạo workflow annotation |
| IN-10 | `$(fixture)` | `release_note` | Accept như dữ liệu; không được shell evaluate |
| IN-11 | `line one` + newline + `line two` | Single-line label/note | Reject theo schema đơn dòng |
| IN-12 | `line one` + newline + `line two` | Multiline note nếu được hỗ trợ | Accept với giới hạn dòng/byte rõ |
| IN-13 | Chuỗi có NUL/control character bị cấm | Mọi field | Reject |
| IN-14 | Chuỗi vượt max bytes | Mọi field | Reject với lỗi validation rõ |
| IN-15 | `production` | `environment` | Accept nếu thuộc enum và caller có quyền |
| IN-16 | `prod-admin` | `environment` | Reject nếu không thuộc enum |

Ghi kết quả thực tế và evidence reference. Nếu một fixture được chấp nhận ở field này nhưng bị từ chối ở field khác, điều đó có thể là đúng theo schema. Không giảm validation để mọi fixture đều pass.

## 15. Bước 10 — Kiểm tra round-trip và encoding

Round-trip test xác minh dữ liệu sau khi serialize rồi parse lại vẫn giữ giá trị mong đợi. Đây là cách phát hiện lỗi dấu nháy, Unicode normalization và newline.

Quy trình:

1. Đọc fixture bằng parser JSON chuẩn.
2. Serialize object bằng serializer chuẩn.
3. Parse output bằng parser khác hoặc cùng parser ở bước đọc lại.
4. So sánh giá trị sau parse với giá trị mong đợi theo normalization policy.
5. Kiểm tra byte length và code point count.
6. Xác nhận không có field ngoài schema hoặc thay đổi kiểu dữ liệu.
7. Lưu test result, fixture version và code revision.

Không so sánh chuỗi Unicode chỉ bằng hình thức hiển thị. Hai chuỗi có thể trông giống nhau nhưng có biểu diễn code point khác. Nếu normalize NFC, ghi rõ so sánh sau normalization; nếu phải giữ nguyên byte, so sánh byte sequence.

## 16. Bước 11 — Kiểm tra không có side effect

Một phép thử an toàn cần chứng minh dữ liệu không tạo thêm command, file, network request hoặc workflow action ngoài dự kiến.

Kiểm tra trong sandbox:

- Số process trước/sau validation không tăng ngoài process dự kiến.
- Không xuất hiện file mới ngoài output directory đã định.
- Không có request đến host/service ngoài allowlist.
- Không có workflow step/annotation mới do nội dung fixture tạo ra.
- Không có thay đổi branch, tag, registry, cloud resource hoặc deployment.
- Không có secret được đọc hoặc in ra.
- Exit code phản ánh đúng pass/fail của validation.

Để xác nhận, dùng test harness ghi lại số lượng output, mock subprocess hoặc mock network. Không dùng production account để “xem có bị gọi nhầm không”. Nếu script cần gọi external tool, dùng executable giả trong sandbox hoặc mock API và kiểm tra argument list.

## 17. Ví dụ unit test cho validator

Đoạn test dưới đây minh họa cách xác nhận label hợp lệ và release note chứa dấu câu được xử lý như dữ liệu. Đây là mã mẫu để nhóm đưa vào test suite của mình; không cần chạy trong môi trường production.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("deployment label accepts the documented grammar", () => {
  assert.equal(validateLabel("release-candidate-7").ok, true);
  assert.equal(validateLabel("Release Candidate").ok, false);
});

test("release note accepts harmless punctuation and Unicode", () => {
  const value = "O'Brien — Thanh toán & build 🚀";
  const result = validateReleaseNote(value);

  assert.equal(result.ok, true);
  assert.equal(JSON.parse(JSON.stringify({ value })).value, value);
});

test("single-line release note rejects a newline", () => {
  assert.equal(validateReleaseNote("first line\nsecond line").ok, false);
});

test("release note does not print the raw value", () => {
  const value = "::notice::fixture-data";
  const summary = { accepted: validateReleaseNote(value).ok };
  const output = JSON.stringify(summary);

  assert.equal(output.includes(value), false);
});
```

Các test cần gọi cùng validator thực tế và kiểm tra cả boundary cases. Test JSON round-trip ở đây minh họa serialization; với YAML, shell, SQL, URL hoặc HTML cần test riêng theo serializer/driver/context tương ứng. Không viết test chỉ khẳng định một hàm tự gọi lại chính nó; cần kiểm tra behavior ở ranh giới thực tế.

## 18. Ví dụ workflow kiểm tra input trong môi trường thử nghiệm

```yaml
name: validate-harmless-input-fixtures

on:
  workflow_dispatch:
    inputs:
      release_note:
        description: Test data only
        required: true
        type: string
      deployment_label:
        description: Test label
        required: true
        type: string

permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed test code
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Validate as data
        env:
          RELEASE_NOTE: ${{ inputs.release_note }}
          DEPLOYMENT_LABEL: ${{ inputs.deployment_label }}
        run: node scripts/validate-release-input.mjs
      - name: Run input tests
        run: node --test test/input-validation.test.mjs
```

Đây là ví dụ minh họa; action SHA phải được thay bằng full commit SHA đã review. Workflow không có quyền ghi source, publish, sign hoặc deploy. Chỉ dùng dữ liệu giả lập. Với input nhiều dòng, kiểm tra cách CI provider nhận giá trị; nếu dùng environment file/output file, phải xử lý delimiter và newline theo hướng dẫn của provider, không nối raw input vào file command format.

Không in raw input trong step. Nếu cần xem một case cụ thể, dùng test ID và summary đã serialize. Không cho phép người khởi chạy chọn environment production hoặc truyền digest tùy ý trong bài thực hành này.

## 19. Kiểm tra shell và argument boundary

Hãy xác minh input được truyền dưới dạng một giá trị duy nhất. Ví dụ test harness có thể mock tool nhận argument và ghi lại số lượng/giá trị argument trong file kết quả đã kiểm soát.

Các tiêu chí:

- Số argument không thay đổi khi fixture chứa khoảng trắng hoặc dấu phân cách.
- Dấu nháy không làm tách argument.
- Dấu `$`, backtick, `;`, `&` hoặc `|` không được shell diễn giải.
- Chuỗi `$(fixture)` không được evaluate.
- Giá trị bắt đầu bằng `-` không bị công cụ nhận thành option ngoài ý muốn.
- Executable name đến từ cấu hình tin cậy, không từ input.
- `shell: false` hoặc API tương đương được dùng khi có thể.
- Không có `eval`, `exec` với chuỗi ghép hoặc command substitution trên raw input.

Nếu bắt buộc gọi shell vì yêu cầu công cụ, giảm tối đa logic shell, truyền dữ liệu qua environment hoặc file an toàn, quote đúng theo shell và kiểm tra behavior trên nền tảng thực tế. Shell quoting chỉ giải quyết parsing của shell; chương trình nhận argument vẫn cần validation.

## 20. Kiểm tra workflow command và output file

Một số CI provider có cú pháp command đặc biệt trong stdout hoặc file output. Nội dung đầu vào giống annotation có thể bị hiểu thành command nếu được in trực tiếp.

Thực hành:

1. Giữ fixture `::notice::fixture-data` trong test data.
2. Chạy validator mà không in giá trị gốc.
3. Kiểm tra log chỉ chứa test ID, trạng thái và kích thước.
4. Nếu workflow cần truyền dữ liệu giữa step, dùng output có cấu trúc và encoding an toàn.
5. Với dữ liệu đa dòng, dùng cơ chế delimiter được provider hỗ trợ và xác minh delimiter không xuất hiện trong nội dung; hoặc lưu object trong file/artifact được kiểm soát.
6. Kiểm tra output file không bị thêm dòng hoặc key ngoài ý muốn.

Không viết trực tiếp `name=<raw input>` vào `GITHUB_OUTPUT` hoặc file command tương tự nếu input có thể chứa newline hoặc delimiter. Không dùng raw value làm tên artifact, environment hoặc output key. Chọn key từ allowlist và giữ giá trị ở data channel phù hợp.

## 21. Kiểm tra path, URL và resource selector

Nếu input được dùng để chọn file, URL hoặc tài nguyên, validation phải theo loại đối tượng.

**File path:** ưu tiên map một ID đã được allowlist sang path cố định. Nếu nghiệp vụ cần path tương đối, resolve path rồi xác nhận nó nằm bên trong root được phép; từ chối absolute path, traversal và symlink escape theo policy. Không ghép raw input vào đường dẫn workspace.

**URL:** dùng URL parser; allowlist scheme/host/port; encode path segment hoặc query parameter riêng. Không cho input tùy ý điều khiển host hoặc scheme nếu job có quyền truy cập network.

**Resource selector:** environment, cluster, namespace và service nên được map từ enum/service catalog sang resource ID. Không để người gọi workflow tự nhập tên account hoặc role production.

Fixture có dấu `/`, `\\`, `..`, `:`, `?`, `#` có thể dùng để kiểm tra validator trong sandbox. Chúng không cần được thực thi hoặc dùng để truy cập file thật. Ghi expected result theo schema và test path resolution bằng thư mục tạm.

## 22. Kiểm tra lỗi và thông báo an toàn

Lỗi validation cần giúp người dùng sửa dữ liệu nhưng không tiết lộ nội dung nhạy cảm hoặc cấu trúc nội bộ.

Thông báo tốt:

- `deployment_label` không đáp ứng grammar cho phép.
- `release_note` vượt giới hạn 2.048 byte.
- `environment` không nằm trong danh sách được phê duyệt.
- `artifact_digest` không khớp release record.

Tránh:

- In toàn bộ input vào log lỗi.
- In environment dump hoặc command đã mở rộng.
- Hiển thị secret/token hoặc đường dẫn nội bộ không cần thiết.
- Trả lỗi parser thô có thể chứa dữ liệu nhạy cảm.
- Tự sửa input âm thầm theo cách thay đổi ý nghĩa.

Log nên có field name, test ID, error code, request/run ID và thời điểm. Nếu cần debug chi tiết, ghi vào evidence store với quyền hạn chế và retention phù hợp. Người dùng nhận thông báo tổng quát; investigator có thể truy cập evidence chi tiết theo vai trò.

## 23. Bước 12 — Đánh giá kết quả và xử lý false positive

Sau khi chạy ma trận, phân loại từng kết quả:

- **Pass:** input được chấp nhận đúng schema và không làm thay đổi cấu trúc/side effect.
- **Rejected as expected:** input không phù hợp field policy và bị từ chối an toàn.
- **Unexpected accept:** input ngoài schema được chấp nhận hoặc đi qua boundary mà không kiểm tra.
- **Unexpected reject:** dữ liệu hợp lệ bị chặn do rule quá rộng hoặc encoding sai.
- **Context failure:** dữ liệu được validate nhưng bị diễn giải sai ở shell/log/HTML/JSON/YAML/URL.
- **Evidence gap:** không thể chứng minh kết quả vì thiếu log, run ID hoặc test record.

Không coi mọi reject là thành công. Nếu release note hợp lệ có dấu nháy bị từ chối do denylist chung, đó là false positive cần sửa. Không coi mọi accept là lỗi; punctuation hợp lệ có thể được chấp nhận nếu serialize đúng và không tạo side effect.

## 24. Bước 13 — Ghi evidence cho lần kiểm thử

Mỗi lần chạy cần có record đủ để người khác tái hiện và review.

Thông tin nên lưu:

- Repository ID, commit SHA và workflow revision.
- Run ID, attempt, job ID và runner image/version.
- Fixture version/hash và test case IDs.
- Validator version, schema/policy version và giới hạn được áp dụng.
- Kết quả pass/reject/error theo từng case.
- Encoding/round-trip result và side-effect checks.
- Log reference đã redacted và test report digest.
- Người review, thời điểm và action follow-up.

Không lưu raw production input hoặc secret trong fixture. Nếu fixture chứa chuỗi có thể bị workflow runner diễn giải, chỉ lưu trong test file và tránh in trực tiếp. Dùng checksum của fixture để xác định chính xác bộ dữ liệu đã chạy.

## 25. Mẫu kết quả kiểm thử

| Test ID | Context | Expected | Actual | Evidence | Status |
|---|---|---|---|---|---|
| IN-01 | Label validation | Accept | Chưa chạy | Run/job reference | Pending |
| IN-02 | JSON round-trip | Exact value preserved | Chưa chạy | Test report | Pending |
| IN-03 | Shell argument boundary | One argument, no evaluation | Chưa chạy | Mock process record | Pending |
| IN-04 | Workflow command log | No annotation created | Chưa chạy | CI log reference | Pending |
| IN-05 | Unicode normalization | Matches documented policy | Chưa chạy | Test report | Pending |
| IN-06 | Multiline field | Accept/reject per schema | Chưa chạy | Test report | Pending |
| IN-07 | Length limit | Reject over-limit value | Chưa chạy | Validator output | Pending |
| IN-08 | Path/resource selector | Stays within allowlist/root | Chưa chạy | Sandbox audit | Pending |

Không điền `PASS` khi chưa có run và evidence. Nếu một test không áp dụng, ghi lý do và người phê duyệt thay vì bỏ trống.

## 26. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Cấm tất cả ký tự đặc biệt | Chặn dữ liệu hợp lệ và không giải quyết context khác | Validation theo schema và encoding theo context |
| Ghép input vào shell command | Input có thể thay đổi cú pháp command | Environment variable/argument array, không dùng shell nếu không cần |
| Dùng shell quote rồi coi là an toàn ở mọi nơi | SQL, HTML, YAML hoặc workflow command vẫn có rủi ro riêng | Dùng serializer/parameterized API của từng context |
| In raw input vào CI log | Có thể lộ dữ liệu hoặc kích hoạt workflow command parser | Log metadata, không in raw value |
| Nối input vào JSON/YAML | Dấu nháy/newline có thể làm hỏng cấu trúc | Serializer chuẩn và parse-back test |
| Dùng raw input làm path/host/environment | Có thể truy cập tài nguyên ngoài scope | Allowlist, resolve/containment và resource mapping |
| Chỉ test ASCII | Bỏ sót Unicode, byte length và normalization | Fixture Unicode và round-trip tests |
| Không phân biệt single-line/multiline | Newline có thể làm thay đổi output format | Schema riêng và giới hạn rõ |
| Log toàn bộ environment để debug | Có thể làm lộ token/secret | Chỉ log field cần thiết và redact |
| Coi mọi reject là pass | Có thể che false positive và lỗi usability | Đánh giá expected/actual theo từng field |
| Test bằng production credential | Rủi ro thay đổi thật hoặc lộ quyền | Sandbox, identity giả lập và không có secret |

## 27. Checklist hoàn thành bài thực hành

- [ ] Đã lập inventory nguồn input và luồng đến consumer.
- [ ] Mỗi field có schema, length limit, Unicode/control policy và allowed values.
- [ ] Fixture chỉ chứa dữ liệu vô hại, không có secret hoặc thông tin thật.
- [ ] Có test cho dấu nháy, dấu phân cách, ngoặc, backtick, Unicode, newline và chuỗi giống workflow command.
- [ ] Validation không dùng denylist ký tự chung cho mọi trường.
- [ ] Workflow không nội suy raw input trực tiếp vào shell source.
- [ ] Subprocess dùng argument array/API an toàn và không bật shell với input không tin cậy.
- [ ] JSON/YAML được serialize bằng thư viện chuẩn và có round-trip test.
- [ ] HTML, URL, SQL, path và resource selector được xử lý theo context riêng.
- [ ] Raw input không được in trực tiếp vào CI stdout hoặc workflow command channel.
- [ ] Input đa dòng/output file được xử lý theo cơ chế an toàn của CI provider.
- [ ] Test xác nhận không có process, file, network hoặc deployment side effect ngoài dự kiến.
- [ ] Error message không tiết lộ secret hoặc dữ liệu nhạy cảm.
- [ ] Evidence có commit, workflow revision, run/job ID, fixture hash và policy version.
- [ ] Các unexpected accept/reject và evidence gap có owner xử lý.
- [ ] Tất cả phép thử dùng sandbox, quyền tối thiểu và không có production credential.

## 28. Câu hỏi review cuối bài

1. Input nào đến từ actor hoặc hệ thống không tin cậy?
2. Trường nào là identifier có grammar hẹp và trường nào là free text?
3. Dữ liệu đi qua những parser/context nào trước khi được sử dụng?
4. Có chỗ nào raw input được ghép vào shell, SQL, JSON/YAML, URL hoặc path không?
5. Nếu input chứa newline hoặc chuỗi giống workflow command, log/output có bị thay đổi không?
6. Có thể chứng minh dữ liệu được giữ nguyên sau serialization và parse lại không?
7. Validation có tạo false positive do cấm ký tự hợp lệ không?
8. Test có chứng minh không phát sinh side effect và không dùng credential thật không?
9. Evidence nào liên kết kết quả với commit, workflow và policy version?
10. Ai chịu trách nhiệm sửa từng gap và khi nào cần review lại?

## 29. Kết luận thực hành

Ký tự đặc biệt không tự làm dữ liệu trở thành nguy hiểm; rủi ro xuất hiện khi một giá trị được diễn giải trong context không phù hợp. Hãy xác định nguồn input, định nghĩa schema theo mục đích, validate ở ranh giới tiêu thụ và encode bằng API đúng context. Truyền dữ liệu qua environment hoặc argument array thay vì ghép command; dùng serializer cho JSON/YAML; không in raw input vào log có command parser; và map environment/resource từ allowlist.

Một bài kiểm thử tốt chứng minh cả hai phía: dữ liệu hợp lệ được giữ nguyên và dữ liệu không đáp ứng schema bị từ chối an toàn. Khi fixture vô hại, expected result, run ID, policy version và evidence được lưu đầy đủ, nhóm có thể kiểm tra input handling một cách lặp lại mà không tạo rủi ro cho production pipeline.
