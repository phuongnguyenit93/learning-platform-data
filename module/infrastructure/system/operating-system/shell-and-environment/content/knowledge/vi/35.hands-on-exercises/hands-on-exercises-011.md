# Lập báo cáo cấu hình đã che thông tin bí mật

Một script chẩn đoán báo “ứng dụng dùng sai cấu hình”, vì thế người vận hành chạy `env`, `set` hoặc `Get-ChildItem Env:` rồi gửi toàn bộ kết quả vào log CI. Báo cáo có thể giúp nhận ra `PATH` khác dự kiến, nhưng cũng có thể làm lộ API token, mật khẩu trong URL kết nối, khoá truy cập hoặc đường dẫn nội bộ. Kể cả khi log được xoá sau đó, giá trị đã có thể được sao chép vào artifact, ticket, hệ thống giám sát hoặc thông báo gửi đến bên khác.

Vậy làm thế nào **đủ thông tin để điều tra cấu hình** mà không đưa bí mật ra khỏi phạm vi được phép?

Trong chương **Thực hành** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn thiết kế và kiểm thử **báo cáo cấu hình an toàn** cho môi trường dòng lệnh. Nội dung kết nối với biến môi trường, `PATH`, đường dẫn, quoting, command-line arguments, stdin/stdout/stderr, pipeline, exit status, script Bash và PowerShell, process con và môi trường CI/Windows/Unix.

**Kết quả học tập:** sau bài, bạn có thể:

- Phân biệt **dữ liệu cần chẩn đoán** với secrets, dữ liệu cá nhân và metadata nhạy cảm.
- Thiết lập chính sách **chỉ thu thập trường cho phép** (*allowlist*), mặc định không xuất giá trị thô.
- Thiết kế sơ đồ đi từ nguồn cấu hình đến **effective configuration** và báo cáo **source/scope/status**.
- Viết bản báo cáo có cấu trúc trong Bash, PowerShell và Python mà không dump toàn bộ environment.
- Che hoặc **không đưa vào báo cáo** những giá trị như credentials, connection strings, headers, argv và đường dẫn bí mật.
- Kiểm output, stderr, file permissions, artifact retention và trường hợp lỗi/tracing trước khi chia sẻ.
- Thực hành trên dữ liệu tổng hợp, đo rằng mẫu bí mật giả **không xuất hiện** trong bất kỳ kênh output được kiểm.

> **Nguyên tắc an toàn:** Các ví dụ chỉ sử dụng giá trị giả, không có khoá hoặc credential thật. Không chạy lệnh liệt kê toàn bộ environment, process command lines hay config files thật để sao chép vào một báo cáo công khai. Báo cáo chỉ hữu ích khi giữ được **tính chính xác của phần được phép tiết lộ**, không phải khi hiển thị càng nhiều càng tốt.

## 1. Báo cáo cấu hình giải quyết vấn đề gì?

Một bản báo cáo dùng để trả lời các câu hỏi như:

- Ứng dụng đang chạy ở chế độ nào trong các chế độ **được phép công khai**?
- Một key đã được cung cấp hay chưa, bị từ chối do validation hay đang dùng fallback?
- Nguồn có hiệu lực là default, file, environment, CLI, CI variable hay remote configuration?
- Process nào, shell/OS nào và thời điểm nào tạo ra kết quả kiểm tra?
- Công cụ được chạy có phiên bản và đường dẫn **thuộc vùng được phê duyệt** hay không?
- Có sự khác nhau giữa terminal tương tác và child process/CI job không?

Một câu hỏi **không nên hỏi trong báo cáo chia sẻ rộng** là: “Mật khẩu hiện tại là gì?” hay “Hãy in toàn bộ environment để so sánh.”

Thay vì giá trị bí mật, báo cáo thường có thể dùng **cờ hiện diện**, nguồn, trạng thái validation hoặc tên profile đã được cho phép.

## 2. Báo cáo debug không phải bản sao cấu hình gốc

Ví dụ dữ liệu gốc **giả lập**:

```text
APP_MODE=staging
APP_TIMEOUT=30
API_TOKEN=DEMO_SECRET_VALUE_DO_NOT_SHARE
DATABASE_URL=postgres://sample-user:DEMO_PASSWORD@db.internal/sample
PATH=/private/toolchain/bin:/usr/bin
```

Bản báo cáo an toàn hơn:

```json
{
  "report_version": 1,
  "component": "demo-worker",
  "configuration": {
    "APP_MODE": {"status": "valid", "effective": "staging", "source": "environment"},
    "APP_TIMEOUT": {"status": "valid", "effective": 30, "source": "default"},
    "API_TOKEN": {"status": "present", "value": "[REDACTED]"},
    "DATABASE_URL": {"status": "present", "value": "[REDACTED]"},
    "PATH": {"status": "present", "value": "[REDACTED]"}
  }
}
```

Các trường `source` và `effective` ở đây **chỉ là ví dụ minh hoạ**: không được suy ra precedence từ giá trị trong environment nếu resolver của ứng dụng thực sự dùng nguồn khác.

Hướng bảo vệ mạnh hơn nữa là **không tạo trường `value` cho secrets**, chỉ báo `present` nếu thông tin đó cũng được phép tiết lộ. Một tên key bí mật hoặc sự hiện diện của key đôi khi đã là thông tin nhạy cảm; khi ấy hãy bỏ cả entry.

## 3. Thu thập tối thiểu và giữ đúng mục đích

Có hai cách xây báo cáo:

1. **Denylist:** lấy toàn bộ cấu hình rồi cố che những key “có vẻ bí mật”.
2. **Allowlist:** chỉ lấy **những key và metadata đã được phê duyệt**, bỏ mọi thông tin khác ngay từ đầu.

**Allowlist là lựa chọn mặc định tốt hơn**. Denylist có thể bỏ sót cách đặt tên như `SESSION_KEY`, `ACCESS_CREDENTIAL`, `APP_AUTH` hay các secrets nằm trong JSON/URL/argument không có từ “password”.

Ví dụ allowlist:

| Trường | Có xuất trong báo cáo? | Cách biểu diễn |
| --- | --- | --- |
| `APP_MODE` | Có, nếu enum cho phép công khai | `development/staging/production` |
| `APP_TIMEOUT` | Có, nếu không nhạy cảm | Số nguyên đã parse và kiểm range |
| `API_TOKEN` | Có điều kiện | Chỉ `present/missing`, hoặc bỏ cả field |
| `DATABASE_URL` | Không xuất thô | Chỉ trạng thái kết nối đã được kiểm và cho phép |
| `PATH` | Không xuất thô | Có mặt hay không, hoặc class trong danh sách được duyệt |
| `HOME`, `USERPROFILE` | Không xuất thô | Không báo nếu không phục vụ mục đích |
| `argv` của process | Không dump | Chỉ mã loại lệnh/operation đã chuẩn hóa |

Một trường không có trong allowlist phải bị **loại khỏi báo cáo**, kể cả khi nó trông vô hại.

## 4. Threat model: bí mật có thể nằm ở đâu?

Các vị trí thường chứa thông tin nhạy cảm:

- Environment variables và file `.env`.
- CLI arguments như `--token ...` hay `--password=...`.
- URL có `user:password@host`, query string chứa token.
- Header `Authorization`, cookie, session ID.
- File cấu hình YAML/JSON/TOML/INI, kể cả nested objects.
- File PEM, private key, SSH key, kubeconfig hoặc credential store.
- Process information, crash dump, trace, stdout và stderr.
- Đường dẫn chứa username, tenant, repository nội bộ, endpoint private.
- Service diagnostics, database errors và response payload từ API.

Một giá trị có thể là **bí mật mặc dù key không gợi ý**. Ví dụ `X=...` có thể là token. Ngược lại, tên key `API_TOKEN` dù value được ẩn vẫn có thể tiết lộ rằng hệ thống tích hợp với một service nhất định.

**Vùng bảo vệ** phải bao gồm nội dung, tên trường, nguồn, metadata và người được quyền xem.

## 5. Phân loại thông tin trước khi viết code

Đề xuất một thang phân loại để trao đổi với người phụ trách bảo mật:

| Lớp | Ví dụ | Cách đưa vào báo cáo |
| --- | --- | --- |
| Công khai nội bộ theo policy | Tên môi trường đã duyệt, phiên bản app | Có thể xuất với schema và validation |
| Nội bộ cần hạn chế | Internal hostname, đường dẫn, topology | Chỉ tóm tắt hoặc nhóm giá trị |
| Nhạy cảm | User ID, email, account, URL kết nối | Bỏ hoặc dùng phép biến đổi được phê duyệt |
| Bí mật | Token, password, private key, session cookie | Không đưa giá trị vào báo cáo |
| Không xác định | Key lạ/structure lạ | **Không xuất** cho tới khi phân loại |

Phân loại phụ thuộc hệ thống và chính sách của tổ chức. **Không có thuật toán chỉ nhìn tên key** nào chắc chắn nhận ra mọi loại secrets.

Khi chưa biết, an toàn hơn là ghi **`status=omitted_by_policy`** ở một cấp tổng hợp, thay vì thử in vài ký tự đầu của giá trị.

## 6. Sơ đồ luồng dữ liệu của báo cáo an toàn

```mermaid
flowchart TD
    A["Config sources: defaults / file / env / CLI / remote"] --> B["Application config resolver"]
    B --> C["Effective configuration trong process"]
    C --> D["Chọn trường theo allowlist"]
    D --> E["Parse + validate + phân loại"]
    E --> F["Projection chỉ gồm metadata được phép"]
    F --> G["Encode JSON / console safe output"]
    G --> H["File / CI artifact / diagnostic channel"]
    I["Secret values"] -. "không đi vào báo cáo" .-> D
```

Điểm quan trọng: báo cáo nên dùng **projection an toàn từ dữ liệu trong bộ nhớ**, không đưa toàn bộ config tới formatter rồi mới thử tìm và thay token bằng regex.

Nếu ứng dụng có chức năng báo **effective config + source**, hãy dùng cơ chế đã thiết kế cho dữ liệu an toàn, không giả định mọi `--show-config` đều tự che credentials.

## 7. Thứ tự ưu tiên của cấu hình phải được xác nhận

Giả sử app có:

```text
default: APP_MODE=production
config file: APP_MODE=development
environment: APP_MODE=staging
CLI: --mode testing
```

Nếu app thiết kế thứ tự **default → file → env → CLI**, effective mode là `testing`. Nếu app ưu tiên file hoặc bỏ qua CLI, câu trả lời khác.

**Báo cáo một environment snapshot không chứng minh nguồn có hiệu lực**. Trường `source` chỉ nên được gán bởi cùng resolver của ứng dụng, hoặc dựa trên bằng chứng chính thức.

Một key đã gán nhưng giá trị invalid có thể bị từ chối và dùng fallback. Khi đó nên báo `status=rejected` cùng `fallback_used=true` nếu được phép, chứ không tuyên bố “environment thắng”.

## 8. Nơi và lúc cấu hình có thể bị ghi đè

Các thời điểm:

```text
T0: launcher cấp environment block
T1: shell startup script chỉnh biến
T2: wrapper cấp env riêng cho child
T3: ứng dụng đọc file + env + CLI
T4: resolver xác định effective value
T5: app cache config object / remote config refresh
T6: report được tạo
```

Nếu bạn lấy `APP_MODE` từ shell ở T6 nhưng app dùng config cache từ T4, báo cáo có thể **không phản ánh state của app đang lỗi**.

Ghi timestamp, process/job identifier (nếu được phép), phiên bản ứng dụng, **thời điểm load** và **config generation/version** khi khả thi. Tránh log raw command line hoặc environment cùng event này.

## 9. Phân biệt unset, empty, invalid và redacted

Một báo cáo cần thể hiện đúng những trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ biểu diễn |
| --- | --- | --- |
| `missing` | Key không được cung cấp ở nguồn đang xét | `{"status":"missing"}` |
| `empty` | Key có mặt nhưng chuỗi rỗng | `{"status":"empty"}` |
| `valid` | Đã parse/validate theo schema | `{"status":"valid"}` |
| `invalid` | Có giá trị nhưng không đạt validation | `{"status":"invalid"}` |
| `present` | Có dữ liệu nhưng không lộ value | `{"status":"present"}` |
| `redacted` | Field được giữ ở dạng che giấu | `{"status":"redacted"}` |
| `omitted` | Không cho phép xuất field | Không có entry trong report |

**`missing` không phải `empty`**, và `redacted` không có nghĩa dữ liệu nguồn không tồn tại. Một báo cáo báo tất cả thành `null` làm mất ý nghĩa troubleshooting.

Với secret, nhiều khi **`present` cũng không được phép tiết lộ**. Policy có thể yêu cầu bỏ cả trường thay vì hiển thị `present=false/true`.

## 10. Che giá trị không đủ: tên key cũng có thể nhạy cảm

Ví dụ một service dùng key `PAYMENT_PROVIDER_PRIVATE_TOKEN`. Nếu báo cáo in:

```json
{"PAYMENT_PROVIDER_PRIVATE_TOKEN": "[REDACTED]"}
```

nó đã tiết lộ sự hiện diện của một tích hợp. Nếu điều đó không được phép, chọn cách biểu diễn theo nhóm:

```json
{"credentials_status": "configured"}
```

nhưng chỉ khi policy cho phép báo cả **trạng thái credentials**. Tốt hơn trong một báo cáo công khai hoàn toàn có thể là:

```json
{"configuration_health": "ok"}
```

Không tự suy rằng “che value thì an toàn”. Người nhận, mục đích báo cáo và phạm vi chia sẻ quyết định metadata nào có thể lộ.

## 11. Che bớt một phần token không phải mặc định an toàn

Những kiểu hiển thị:

```text
token: abcd********
token: ********wxyz
secret_length: 48
token_sha256: ...
```

có thể vẫn tiết lộ prefix, suffix, độ dài hoặc định danh ổn định. Một đoạn ngắn của token có thể đủ để liên kết các sự kiện, hỗ trợ dò đoán hoặc vi phạm chính sách.

**Mặc định:** không xuất prefix/suffix/length/hash của secret. Nếu một nhóm bảo mật thực sự cần kiểm secret có được rotate hay trùng nhau, dùng giải pháp được phê duyệt như secret-version identifier hoặc HMAC có khoá quản lý riêng, scope và thời hạn rõ.

Hash thường (`SHA-256` thuần) **không phải cách ẩn danh an toàn** đối với những giá trị có không gian đoán nhỏ như environment name, email, hostname hay mật khẩu yếu.

## 12. Redaction trước hay sau khi ghi log?

So sánh hai luồng:

```text
Sai:
raw config → raw log file → regex redact → public report

Tốt hơn:
raw config (trong process) → allowlisted projection
                        → JSON encoder → report được phép lưu
```

Nếu ghi raw vào file tạm rồi redact sau, bí mật đã tồn tại trong file, page cache, backup, crash dump hoặc collector. Xoá raw file không đảm bảo mọi bản sao biến mất.

**Không tạo bản sao raw config chỉ để phục vụ báo cáo.** Nếu phải xử lý tệp nhạy cảm trong một quy trình quản trị khác, đó là task với quyền truy cập và lưu trữ riêng, không thuộc bài thực hành tạo report chia sẻ.

## 13. Regex che chuỗi chỉ là lớp bổ trợ, không phải chính sách chính

Một regex như:

```text
(?i)(password|token|secret)=\S+
```

dễ bỏ sót:

- JSON key/value, YAML nested key hoặc XML attribute.
- Header `Authorization: Bearer ...`, HTTP Basic hoặc cookie.
- URL query có dấu `&` và encoded characters.
- Credential tách dòng, multiline PEM key.
- Value trùng một phần với text khác.
- Secret được in bằng base64/URL encoding hoặc format có escape.

Regex còn có thể **che nhầm** giá trị không nhạy cảm và làm báo cáo sai. Khi biết cấu trúc dữ liệu, hãy **parse theo định dạng** rồi chọn trường theo schema. Với một số raw error messages không có schema, redaction bổ sung vẫn cần thiết nhưng **không thể bảo đảm không còn secret**; tốt hơn không phát thông điệp raw ra kênh rộng quyền.

## 14. Cấu hình lồng nhau và duplicate keys

Ví dụ giả lập:

```json
{
  "service": {
    "mode": "testing",
    "auth": {
      "token": "DEMO_SECRET_VALUE_DO_NOT_SHARE"
    }
  },
  "database": {
    "dsn": "postgres://demo:DEMO_PASSWORD@db.invalid/demo"
  }
}
```

Chỉ duyệt top-level keys rồi che `token` là chưa đủ. Những field nested như `database.dsn`, `plugins[*].credentials` hay custom config trong list vẫn có thể chứa bí mật.

Cần dùng **schema path allowlist**: ví dụ chỉ xuất `service.mode` nếu giá trị thuộc enum đã phê duyệt. Không “cho phép cả `service`” rồi dump object con.

Trong YAML/JSON từ nguồn chưa tin cậy, còn phải xem duplicate keys/aliases/merge behavior theo parser và phiên bản. Hai parser có thể chọn giá trị khác nếu gặp duplicate keys; báo cáo nên dựa vào **effective config từ parser thực sự dùng** và nêu lỗi schema thay vì suy diễn.

## 15. Không biến URL thành một trường “không bí mật”

Một URL có thể chứa:

```text
https://user:DEMO_PASSWORD@internal.invalid/api?token=DEMO_TOKEN
```

Ngay cả khi không có credential, hostname, path, tenant ID và query parameters có thể là thông tin nội bộ. Đừng chỉ bỏ `user:password@` rồi phát phần còn lại.

Nếu mục tiêu chẩn đoán là ứng dụng dùng **môi trường endpoint nào**, hãy ánh xạ vào nhãn allowlist:

```text
https://api.test.invalid    -> endpoint_class=testing
https://api.prod.invalid    -> endpoint_class=production
anything else              -> endpoint_class=unrecognized
```

Các host trên chỉ là **tên minh hoạ**. Trong ứng dụng thật, mapping phải được cấp từ cấu hình đáng tin và so khớp chính xác theo policy. Đừng để người dùng tự chọn “nhãn an toàn” cho một URL không tin cậy.

## 16. Đường dẫn filesystem cũng có thể tiết lộ thông tin

Ví dụ path:

```text
C:\Users\SomePerson\CompanyProject\config.json
/home/someone/customer-acme/credentials
/mnt/internal-share/production-reports
```

Chúng có thể tiết lộ user, khách hàng, cấu trúc hệ thống hoặc namespace nội bộ. Một báo cáo cấu hình **không nên mặc định in `PWD`, `HOME`, `USERPROFILE`, `PATH` hoặc working directory nguyên văn**.

Nếu cần kiểm đường dẫn, có thể dùng trạng thái:

```json
{
  "working_directory": {"class": "approved_workspace", "status": "exists"},
  "executable": {"class": "managed_toolchain"}
}
```

Lớp `approved_workspace` chỉ hợp lệ nếu **được xác minh dựa trên filesystem/path policy**, không dùng prefix string hoặc substring check dễ bị symlink/junction qua mặt. Không suy ra filesystem permission an toàn chỉ từ chuỗi path.

## 17. Exit status, stdout và stderr cần được bảo vệ như nhau

Một chương trình có thể in JSON sạch ra stdout nhưng đưa raw config vào stderr khi lỗi:

```text
stdout: {"status":"validation_failed"}
stderr: Invalid database URL: postgres://user:DEMO_PASSWORD@host/db
```

Nếu CI thu thập cả hai streams, bí mật vẫn bị lộ. Một report an toàn phải bao trùm:

- Nội dung stdout/stderr của **chính chương trình tạo báo cáo**.
- Exceptions và stack traces.
- Exit code và error classification.
- Wrapper shell, CI runner và process logs.
- Files/temporary artifacts được tạo trước khi báo cáo cuối xuất hiện.

Một lỗi nên được biểu diễn bằng **error code đã định nghĩa** như `CONFIG_PARSE_INVALID`, không mặc định phát exception message có thể chứa giá trị thô.

## 18. Không bật `set -x` để tìm secret trong Bash

Trong Bash, `set -x` có thể ghi lại commands sau expansion. Nếu script có:

```bash
# Không chạy trong môi trường chứa secret thật:
# set -x
# some_client --token "$API_TOKEN"
```

shell tracing có thể làm lộ token trong stderr. Tương tự, `bash -x`, `echo "$API_TOKEN"`, `printf '%q' "$API_TOKEN"` hoặc `declare -p API_TOKEN` đều có thể đưa nội dung vào output.

Để chẩn đoán “token có được cấp không?”, chỉ cần:

```bash
if [[ ${DEMO_API_TOKEN+x} == x ]]; then
    printf '%s\n' 'demo_token_status=present'
else
    printf '%s\n' 'demo_token_status=missing'
fi
```

Đây là ví dụ với **key giả đã được phép báo trạng thái**. `${VAR+x}` phân biệt unset với set (kể cả set thành chuỗi rỗng). Đừng thay code bằng `env | grep TOKEN`: `env` sẽ phát toàn bộ environment vào pipe, có thể bị tool khác hoặc trace thu lại.

## 19. Bash: report tối thiểu không in raw environment

Mẫu sau **chỉ in trường tĩnh và enum có kiểm**; không ghi file, không đòi quyền đặc biệt:

```bash
#!/usr/bin/env bash
set -euo pipefail

mode_status=missing
mode_label=not_reported

if [[ ${APP_MODE+x} == x ]]; then
    if [[ -z $APP_MODE ]]; then
        mode_status=empty
    else
        case "$APP_MODE" in
            development|staging|production)
                mode_status=valid
                mode_label=$APP_MODE
                ;;
            *)
                mode_status=invalid
                # Không in APP_MODE nếu nằm ngoài enum.
                ;;
        esac
    fi
fi

token_status=missing
if [[ ${DEMO_API_TOKEN+x} == x ]]; then
    token_status=present
fi

printf 'report_version=%s\n' 1
printf 'mode_status=%s\n' "$mode_status"
printf 'mode_label=%s\n' "$mode_label"
printf 'demo_token_status=%s\n' "$token_status"
```

Chỉ báo `demo_token_status` khi đối tượng nhận báo cáo được phép biết key đó có tồn tại. Nếu không, **bỏ hẳn** hai dòng xác định/in trạng thái token.

**Tính chất quan trọng:** dù input `APP_MODE` chứa newline, shell metacharacters hoặc text giống JSON, nó chỉ được **so với enum** và không được in nguyên; output vẫn thuộc tập nhãn cố định. Không ghép giá trị chưa xác minh vào lệnh shell hay tên file.

## 20. Bash: tránh in toàn bộ `PATH` khi chỉ cần biết công cụ có sẵn

Nếu mục tiêu là kiểm một công cụ được quản lý:

```bash
tool_status=missing
if command -v grep >/dev/null 2>&1; then
    tool_status=available
fi
printf 'grep_lookup_status=%s\n' "$tool_status"
```

Điều này chỉ cho thấy **một lookup** thành công trong environment của shell, không chứng minh executable đúng path, version, quyền sửa hoặc package provenance. `command -v` có thể tìm builtin/function hoặc executable tùy tên.

Nếu cần chứng minh “đúng tool do tổ chức duyệt”, hãy dùng **explicit executable path** và kiểm nguồn với cơ chế đáng tin; trong báo cáo xuất một label như `managed_toolchain` khi đã xác minh. Đừng in raw `PATH` để tìm khác biệt vì nó có thể chứa user path, thư mục dự án hay mount nội bộ.

## 21. Bash: tránh xuất mọi biến bằng `set`, `export -p` hoặc `declare -p`

Các lệnh sau có thể chứa bí mật:

```bash
# Không đưa output vào báo cáo chia sẻ:
# env
# printenv
# set
# export -p
# declare -p
```

`set` còn có thể liệt kê shell functions và variables **không được export**, làm tăng phạm vi thông tin bị lộ. Một số giá trị chứa xuống dòng, dấu quote hay escape có thể gây lỗi khi grep/parse bằng text.

Khi chỉ muốn xác nhận tên một biến đã biết, dùng **cú pháp presence check có mục đích**; khi cần một subset của config, gọi **API của ứng dụng** hoặc đọc từng key đã được phê duyệt qua parser có schema.

Đừng chuyển output `env` vào `grep -v TOKEN`: secrets có thể nằm trong keys khác và dòng chứa token có thể bị split/encoded, đồng thời command vẫn xuất toàn bộ environment qua pipe.

## 22. Bash: viết báo cáo thử vào vùng tạm, không ghi nhầm file đang dùng

Ví dụ chỉ thao tác với **directory mới do runner tạo**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

# TMPDIR phải là vùng tạm đáng tin, do runner kiểm soát.
report_root=$(mktemp -d "${TMPDIR:-/tmp}/config-report.XXXXXXXX") || exit 1

cleanup() {
    rm -f -- "$report_root/report.txt"
    rmdir -- "$report_root"
}
trap cleanup EXIT

mode_status=missing
if [[ ${APP_MODE+x} == x ]]; then
    mode_status=present
fi

{
    printf 'report_version=1\n'
    printf 'mode_presence=%s\n' "$mode_status"
    printf 'values_exported=no\n'
} > "$report_root/report.txt"

# Bài thử chỉ đọc nội dung được phép, không tạo artifact dài hạn.
cat -- "$report_root/report.txt"
```

`mktemp -d` và flags của `rm`/`rmdir` có chi tiết khác trên GNU/BSD/BusyBox; kiểm implementation trước khi dùng. `trap EXIT` có thể không chạy sau `SIGKILL` hoặc mất nguồn. Nếu report phải được lưu thật, phải định nghĩa **đích và quyền chia sẻ** riêng; không thay `report_root` bằng `.`, `$HOME` hay đường dẫn production.

Không dùng `rm -rf "$report_root"` theo thói quen. Xóa từng file đã biết rồi `rmdir` sẽ báo lỗi nếu có file lạ trong root, an toàn hơn cho bài demo.

## 23. Bash: báo JSON đúng bằng dữ liệu đã được chuẩn hoá

Việc tự nối raw strings vào JSON thường sai, vì `"`, `\`, tab, newline và Unicode cần được encoder xử lý. Tuy nhiên **giá trị lấy từ enum cố định** có thể được chèn theo định dạng rất hạn chế:

```bash
#!/usr/bin/env bash
set -euo pipefail

mode_label=not_reported
case "${APP_MODE-}" in
    development|staging|production)
        mode_label=$APP_MODE
        ;;
esac

# mode_label luôn thuộc bốn literal cố định.
printf '{"report_version":1,"mode_class":"%s"}\n' "$mode_label"
```

Đây **không phải bộ encode JSON đa dụng**. Không áp dụng mẫu `printf` này với values bất kỳ, file paths, error strings hoặc external input. Với báo cáo nhiều trường/structure, hãy dùng **JSON serializer** trong PowerShell/Python/Node hoặc thư viện đáng tin.

Luôn tách **khâu validation/classification** khỏi **khâu encoding**. Parser JSON không tự loại secrets; sanitizer không tự bảo đảm chuỗi hợp chuẩn JSON.

## 24. PowerShell: biến `Env:` và PowerShell variables là hai lớp khác nhau

Trong PowerShell:

```powershell
$DemoLabel = 'local-variable'
$env:APP_MODE = 'staging'

# Chỉ xuất nhãn do bài thử tạo.
Write-Output 'demo_scope_check=complete'
```

`$DemoLabel` là PowerShell variable; `$env:APP_MODE` thuộc environment của process PowerShell. Process con có thể kế thừa environment khi được tạo, còn PowerShell local/script/module scopes có semantics riêng.

Không dùng:

```powershell
# Tránh khi tạo report chia sẻ:
# Get-ChildItem Env:
# Get-Variable | Format-List *
# Get-ChildItem Env: | ConvertTo-Json
```

Những lệnh đó có thể in raw values và thêm thông tin về session. Hãy xây **đối tượng report mới** chỉ có những thuộc tính an toàn cần thiết.

## 25. PowerShell: đối tượng báo cáo chỉ gồm giá trị allowlist

Ví dụ với `APP_MODE` là enum đã được duyệt:

```powershell
$modeStatus = 'missing'
$modeClass = 'not_reported'
$raw = [Environment]::GetEnvironmentVariable('APP_MODE', 'Process')

if ($null -ne $raw) {
    if ($raw.Length -eq 0) {
        $modeStatus = 'empty'
    }
    elseif (@('development','staging','production') -ccontains $raw) {
        $modeStatus = 'valid'
        $modeClass = $raw
    }
    else {
        $modeStatus = 'invalid'
    }
}

$report = [pscustomobject]@{
    report_version = 1
    mode_status    = $modeStatus
    mode_class     = $modeClass
}

$report | ConvertTo-Json -Depth 3
```

`ConvertTo-Json` xử lý escaping cấu trúc JSON, nhưng **không tự che secrets**. An toàn ở đây đến từ `$report` chỉ chứa literals cố định hoặc enum đã xác minh.

Trên Windows PowerShell 5.1, việc biểu diễn environment variable rỗng có thể khác các phiên PowerShell mới. Trong bài thử, cần ghi đúng runtime; `null` thường biểu diễn unset, còn empty-string behavior phụ thuộc API/cách gán.

## 26. PowerShell: xác định sự hiện diện mà không in token

Trong một bài thử với **key giả**, có thể:

```powershell
$item = Get-Item -Path Env:DEMO_API_TOKEN -ErrorAction SilentlyContinue
$tokenStatus = if ($null -eq $item) { 'missing' } else { 'present' }

$report = [pscustomobject]@{
    report_version = 1
    demo_token_status = $tokenStatus
}
$report | ConvertTo-Json
```

Không truy cập `$item.Value` hoặc in chính đối tượng `$item` ra output; đối tượng environment chứa value. Một sự cố thường gặp là debug bằng `Write-Host $item`, `Format-List *` hoặc serialize toàn bộ object, vô tình vượt qua thiết kế report tối thiểu.

Sự hiện diện key chỉ được phép đưa vào report khi đã được phê duyệt. Với key nhạy cảm hơn, chỉ xuất một **tổng hợp health status** do ứng dụng tạo, hoặc không xuất bất kỳ dấu hiệu nào.

## 27. PowerShell: phân biệt Process/User/Machine trên Windows

Windows có nhiều nơi lưu environment. Đoạn sau **chỉ hỏi sự hiện diện của key giả**:

```powershell
$key = 'DEMO_MODE'
$scopes = @('Process','User','Machine')

$rows = foreach ($scope in $scopes) {
    $value = [Environment]::GetEnvironmentVariable($key, $scope)
    [pscustomobject]@{
        scope = $scope
        status = if ($null -eq $value) { 'missing' } else { 'present' }
    }
}

$rows | ConvertTo-Json -Depth 3
```

Chỉ nên chạy ví dụ khi đang ở Windows và **việc tiết lộ key hiện diện trong từng scope được cho phép**. Trên PowerShell chạy ở Linux/macOS, các target `User`/`Machine` theo Windows có hành vi khác hoặc không được hỗ trợ như Windows registry.

**Kết quả Process/User/Machine không tự cho biết giá trị ứng dụng đang dùng**. Một process đã khởi động có environment snapshot riêng, còn app có thể ưu tiên CLI/config file hơn environment.

## 28. PowerShell: tạo file report với quyền và vòng đời rõ

Tạo một file JSON trong **thư mục tạm của lần thử** thay vì ghi vào CWD chung:

```powershell
$parent = [System.IO.Path]::GetTempPath()
$testRoot = Join-Path $parent ([System.IO.Path]::GetRandomFileName())
$testRoot = (New-Item -ItemType Directory -Path $testRoot -ErrorAction Stop).FullName

$reportFile = Join-Path $testRoot 'report.json'
try {
    $report = [pscustomobject]@{
        report_version = 1
        mode_status = 'not_reported'
        secrets_exported = $false
    }
    $json = $report | ConvertTo-Json -Depth 3
    Set-Content -LiteralPath $reportFile -Value $json -Encoding UTF8

    # Chỉ đọc file được tạo trong root của lần thử.
    Get-Content -LiteralPath $reportFile
}
finally {
    Remove-Item -LiteralPath $reportFile -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $testRoot -ErrorAction Stop
}
```

**Đây là demo file tạm, không phải quy trình cấp quyền production**. Quyền đọc/ghi thực tế phụ thuộc Windows ACL, Unix permissions, phiên PowerShell và filesystem. `-Encoding UTF8` trên Windows PowerShell 5.1 có thể sinh BOM, trong khi PowerShell 7+ thường không; nếu report yêu cầu bytes chính xác, cần kiểm phiên bản.

Trong `finally`, chỉ dọn những đối tượng đã biết; không dùng `-Recurse -Force` với path chưa được xác minh để che lỗi cleanup. File report muốn giữ lâu phải có **đích, quyền xem và retention** riêng.

## 29. Python: báo cáo JSON từ allowlist và enum

Python chuẩn giúp tạo structured data mà không phải tự nối JSON. Ví dụ này **không dump `os.environ`**:

```python
import json
import os
import re
from datetime import datetime, timezone

MODE_ALLOWED = {"development", "staging", "production"}

def classify_mode():
    if "APP_MODE" not in os.environ:
        return {"status": "missing", "class": "not_reported"}
    raw = os.environ["APP_MODE"]
    if raw == "":
        return {"status": "empty", "class": "not_reported"}
    if raw in MODE_ALLOWED:
        return {"status": "valid", "class": raw}
    return {"status": "invalid", "class": "not_reported"}

def classify_port():
    if "APP_PORT" not in os.environ:
        return {"status": "missing"}
    raw = os.environ["APP_PORT"]
    if not re.fullmatch(r"[0-9]{1,5}", raw):
        return {"status": "invalid"}
    number = int(raw)
    if not 1 <= number <= 65535:
        return {"status": "invalid"}
    return {"status": "valid", "value": number}

def build_report():
    return {
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "kind": "process_environment_snapshot",
        "config": {
            "APP_MODE": classify_mode(),
            "APP_PORT": classify_port(),
            "DEMO_API_TOKEN": {
                "status": (
                    "present" if "DEMO_API_TOKEN" in os.environ else "missing"
                )
            },
        },
    }

print(json.dumps(build_report(), ensure_ascii=False, sort_keys=True))
```

Đây là **bản báo cáo environment snapshot của process Python**, không giả vờ biết effective config resolver của ứng dụng khác. Muốn báo source/precedence, dùng API resolver của **chính ứng dụng** hoặc bằng chứng có xác nhận, không đoán từ key trong environment.

**Khi đưa vào sản phẩm thật:** đổi `DEMO_API_TOKEN` thành một field tổng hợp phù hợp policy hoặc **bỏ hẳn**. Đừng cho phép caller tự thêm bất kỳ key tuỳ ý vào `build_report()`.

## 30. Vì sao code Python trên không làm lộ input lạ?

Quan sát các nhánh:

- `APP_MODE` chỉ xuất nguyên văn khi bằng **một trong ba enum literal**.
- Input lạ, newline, chuỗi chứa dấu quote hoặc một token giả được phân loại `invalid` và **không được đưa vào report**.
- `APP_PORT` chỉ được chuyển thành integer sau khi match **1–5 ký tự ASCII `0–9`** và kiểm range; không in raw input trong `ValueError`.
- `DEMO_API_TOKEN` chỉ được kiểm **key membership**, không đọc rồi in value.
- `json.dumps` thực hiện JSON encoding của **bản projection** đã xây.

Ví dụ một người đặt `APP_MODE` thành `staging\nDEMO_SECRET_VALUE_DO_NOT_SHARE`. Code không tạo hai dòng trong report vì giá trị không thuộc allowlist. Chính việc **loại value trước khi serialize** làm giảm rủi ro.

Điều kiện quan trọng: các thư viện import, wrapper và logging xung quanh **không được tự dump environment**. Một hàm build_report an toàn chưa đủ nếu framework bật debug middleware ghi mọi request/config.

## 31. Python: phân biệt key “không có” và value rỗng

Không dùng biểu thức:

```python
# Không đúng nếu cần phân biệt:
# status = "present" if os.environ.get("APP_MODE") else "missing"
```

vì `os.environ.get` trả chuỗi rỗng khi key được gán rỗng, và Python coi chuỗi rỗng là falsy. Thay bằng:

```python
if "APP_MODE" not in os.environ:
    status = "missing"
elif os.environ["APP_MODE"] == "":
    status = "empty"
else:
    status = "present"
```

Đây là logic riêng cho **environment mà process hiện tại đọc được**. Nó không giải thích app có parse value thành Boolean/number hoặc fallback theo quy tắc khác hay không. Với secret, sự phân biệt empty/missing cũng có thể nhạy cảm; chỉ đưa vào report nếu policy cho phép.

## 32. Parser lỗi không được đưa raw value vào exception

Một lỗi thiết kế:

```python
# Không làm với dữ liệu bí mật:
# raise ValueError(f"Invalid value: {raw_config_value}")
```

Khi exception đi lên framework, `raw_config_value` có thể xuất hiện trong stderr, tracing hoặc error tracking.

Mẫu an toàn hơn:

```python
def read_mode(raw):
    allowed = {"development", "staging", "production"}
    if raw not in allowed:
        raise ValueError("CONFIG_MODE_INVALID")
    return raw
```

Trong báo cáo, chỉ xuất **error code và field category đã được phê duyệt**. Nếu cần điều tra input thực, dùng kênh quản trị riêng với quyền kiểm soát chặt, không tạo report chung chứa nội dung thô.

**Không tin rằng mọi exception đều an toàn**: thư viện thứ ba có thể tự chèn URL, query hoặc credentials vào message. Wrapper nên map exceptions sang **mã lỗi cố định**, đồng thời logging có schema với dữ liệu tối thiểu.

## 33. JSON serializer là công cụ định dạng, không phải sanitizer

`json.dumps`, `ConvertTo-Json` và các thư viện YAML/JSON đều có thể biểu diễn chuỗi chứa secret **rất chính xác**. Chúng không hiểu policy.

Sơ đồ trách nhiệm:

```text
Original config object
    |
    +--> Validate/resolve actual config
    |
    +--> Safe projection: chỉ các trường được phép
                |
                +--> Serialize JSON
                            |
                            +--> Write to allowed destination
```

Không làm:

```python
# Không an toàn khi raw_config chứa secrets:
# json.dumps(raw_config, default=str)
```

Một bộ mã hoá JSON chính xác nhưng nhận raw secret vẫn tạo ra **bản sao secret chính xác trong báo cáo**.

## 34. CLI arguments có thể lộ ngay cả khi environment được che

Nhiều ứng dụng gọi tool ngoài với arguments chứa:

```text
--password DEMO_PASSWORD
--api-key=DEMO_TOKEN
--connection=postgres://user:DEMO_PASSWORD@db.invalid/demo
```

Process command lines có thể được quan sát qua công cụ OS, error dumps hoặc build logs theo quyền và runtime. **Không đưa toàn bộ argv vào báo cáo** để “so sánh các lần chạy”.

Thay bằng:

```json
{
  "invocation": {
    "operation_class": "validate_configuration",
    "argument_schema_version": 2,
    "required_arguments_present": true
  }
}
```

Các trường phải do chương trình định nghĩa từ những options đã biết; không được đọc một raw argument rồi coi nó là operation class. Với secrets, ưu tiên API chuyên dụng, stdin/pipe được bảo vệ hoặc secret manager do công cụ hỗ trợ thay vì đặt token vào command-line arguments.

## 35. `PATH`, shell profile và startup scripts cần báo ở mức lớp

Một ứng dụng chạy khác nhau giữa:

- Bash login và interactive/non-interactive.
- PowerShell 5.1 và PowerShell 7+ với profiles khác nhau.
- Shell trong IDE, SSH session, `cron`, `systemd` và CI.
- Windows `Process/User/Machine` environment.

Với troubleshooting, đôi khi chỉ cần những câu trả lời:

```json
{
  "launcher": "ci_job",
  "shell_family": "bash",
  "terminal_attached": false,
  "toolchain_class": "managed",
  "startup_config_source": "runner_configuration"
}
```

Những nhãn này chỉ được ghi khi có bằng chứng. Một process Python đọc `SHELL` trong environment **không thể tự suy ra** shell đã khởi chạy nó. Một tiến trình PowerShell không nên coi `$PROFILE` path tồn tại là chứng minh profile đã được nạp.

Không in `~/.bashrc` hoặc PowerShell profile nguyên văn; nội dung có thể chứa trực tiếp lệnh export secret, wrapper hoặc URL có token.

## 36. Báo cáo từ child process phải nói rõ đang quan sát scope nào

Trong Bash:

```bash
export APP_MODE=staging
env APP_MODE=testing bash -c '
    case "$APP_MODE" in
        development|staging|production) printf "mode_class=%s\n" "$APP_MODE" ;;
        *) printf "%s\n" "mode_class=not_reported" ;;
    esac
'
```

Ví dụ dùng giá trị giả. Output cho biết **child được cấp giá trị `testing`**, nhưng parent shell vẫn có `staging` và app thật có thể có resolver khác.

Báo cáo nên ghi:

```text
scope=child_process_environment
source=launcher_override
mode_class=testing
```

**Source “launcher_override” chỉ hợp lệ vì ngay trong ví dụ ta chủ động tạo override**. Không kết luận nguồn từ một child `printenv` không có thêm thông tin.

Nếu child gọi tiếp process khác, biến có thể bị wrapper đổi lần nữa. Khi đó cần báo **thời điểm và context** của từng quan sát, không ghép các snapshots khác nhau thành một bản “effective config” hư cấu.

## 37. Pipe không tự làm sạch dữ liệu chảy qua

Xét kiểu pipeline không nên dùng với cấu hình nhạy cảm:

```bash
# KHÔNG chạy với dữ liệu thật:
# env | sed 's/TOKEN=.*/TOKEN=[REDACTED]/' | tee report.txt
```

Trước khi `sed` xử lý, toàn bộ environment đã đi qua stdout/pipe. Một biến khác như `SESSION_KEY` sẽ không được che. `tee` sau đó lưu kết quả, và debug/tracing có thể thêm các bản sao.

Thay vì **raw stream → filter**, hãy tạo **safe projection → stdout** từ chương trình biết schema. Nếu cần text filter cho messages đã qua phép chọn trường, dùng nó như lớp hỗ trợ chứ không làm ranh giới bảo mật duy nhất.

**stderr cũng là data flow**: khi pipeline chỉ truyền stdout, lỗi của command đầu có thể vẫn tới terminal/CI logs. Không đánh giá an toàn chỉ bằng cách kiểm output file cuối.

## 38. CI masking không thay thế cấu trúc báo cáo an toàn

Nhiều CI systems hỗ trợ mask secrets trong logs. Điều này hữu ích nhưng không phải lý do để in raw values:

- Secret có thể được format khác, encode, truncate hoặc xuất theo nhiều mảnh.
- Secret có thể nằm trong artifact, file cache hoặc output của tool khác.
- Secret mới có thể chưa được đăng ký với cơ chế masking.
- Tên biến, endpoint và context có thể tiết lộ metadata ngoài phần mask.
- Artifact có quyền xem/retention khác job console log.

Trong CI, chọn **job chỉ đọc các field cần thiết**, chạy với quyền tối thiểu và phát ra JSON report đã qua allowlist. Nếu secrets thật từng bị in, báo nhóm chịu trách nhiệm và xử lý rotate/revoke theo policy; chỉ xoá một dòng log không nhất thiết khắc phục mọi nơi đã nhận bản sao.

Không bật `set -x`, `Write-Host $env:...`, `printenv` hoặc debug echo raw payload để kiểm “masking có hoạt động không” trên CI có secrets thật.

## 39. PowerShell transcript, verbose và debugging có thể tạo kênh rò rỉ

PowerShell có các kênh và tiện ích như `Start-Transcript`, `Write-Verbose`, `Write-Debug`, error records và module diagnostics. Chúng có thể thu nhận command text, output hoặc giá trị được script chủ động in.

**Không xem `SecureString` hay một object custom là bảo đảm report an toàn** nếu sau đó gọi những phép biến đổi khiến nội dung lộ ra. Không thêm `Format-List *` hoặc serialization raw object vào nhánh lỗi.

Một mẫu báo trạng thái đúng:

```powershell
$report = [pscustomobject]@{
    report_version = 1
    validation_status = 'passed'
    sensitive_values_exported = $false
}
$report | ConvertTo-Json
```

Trường `sensitive_values_exported=false` chỉ là **khẳng định của chương trình**, chưa phải bằng chứng toàn bộ job an toàn; cần kiểm transcript, stderr và các bước trước đó có ghi raw values không.

## 40. Docker, Kubernetes và remote runtime có metadata riêng

Container hoặc orchestration workload có thể nhận secrets thông qua environment, mounted files, service accounts và secret stores. Những lệnh inspection có thể hiển thị thông tin vượt nhu cầu:

```text
docker inspect ...
kubectl describe ...
kubectl get ... -o yaml
```

Không sao chép kết quả thô vào bài báo cáo mà chưa hiểu nội dung và quyền truy cập. Ngay cả khi secret value không in, namespace, pod name, mount, image registry hoặc service account có thể là metadata nội bộ.

Một report được phép chia sẻ có thể chỉ nêu:

```json
{
  "runtime_class": "container",
  "config_source_class": "orchestrator",
  "secret_configuration": "validated_by_runtime"
}
```

Chỉ dùng nhãn `validated_by_runtime` nếu hệ thực sự có **bước validation đáng tin**. Không suy đoán rằng một volume mount có tên `secret` nghĩa là secret đã hợp lệ.

## 41. SSH và remote diagnostics: hai hệ, hai phạm vi tiết lộ

Nếu chạy một script chẩn đoán qua SSH:

```text
local terminal → ssh client → network → remote session → child program
                                                      |
                                                  stdout/stderr
                                                      |
                                                   quay về local
```

Tránh gửi raw `env` từ remote về terminal hoặc CI. Một host remote có secret store, user profile và account khác; thông tin có thể thuộc phạm vi quyền hoàn toàn khác.

Bản báo cáo cần thể hiện **host class hoặc environment identifier đã được cho phép**, không mặc định in FQDN, username, home directory hoặc process arguments.

Nếu dùng `ssh host "command string"`, còn phải chú ý quoting và shell parsing phía local/remote: user input không nên biến thành command text. Báo cáo an toàn **không sửa được lỗi remote command injection** trong launcher.

## 42. Permissions, người nhận và thời hạn lưu là một phần của redaction

Một report sạch vẫn cần quyết định:

1. **Ai được đọc?** Chỉ người vận hành, team nội bộ hay tài liệu công khai?
2. **Được lưu ở đâu?** File tạm, CI artifact, ticket hay log collector?
3. **Trong bao lâu?** Retention theo quy định, không giữ vô thời hạn.
4. **Ai có thể sửa?** Tránh tampering khiến người khác tin report giả.
5. **Chia sẻ thế nào?** Có giới hạn workspace/project/tenant và quyền tải xuống không?
6. **Xoá hoặc thu hồi ra sao?** Gắn report ID và lịch sử truy cập khi hệ thống hỗ trợ.

Trên Unix, `umask 077` và file mode như `0600` có thể giảm phạm vi đọc; trên Windows phải xét ACL. **Quyền file tạm không tự bảo vệ nội dung sau khi upload lên artifact store**.

Không có một định dạng JSON nào thay thế được phân quyền và retention. Một báo cáo hợp lý cho đội vận hành có thể vẫn quá chi tiết nếu đưa lên issue công khai.

## 43. Thiết kế schema báo cáo có version và ý nghĩa rõ

Một schema dùng chung giữa các môi trường có thể gồm:

```json
{
  "schema_version": 1,
  "report_type": "configuration_diagnostics",
  "component_class": "batch_worker",
  "runtime_class": "linux_process",
  "observations": {
    "mode": {
      "status": "valid",
      "value_class": "staging",
      "source_class": "resolved_from_environment"
    },
    "retry_limit": {
      "status": "valid",
      "value": 3,
      "source_class": "application_default"
    },
    "credentials": {
      "status": "checked",
      "value_exported": false
    }
  },
  "raw_environment_included": false
}
```

Đây là **mẫu dữ liệu giả**, không có nghĩa source được xác minh chỉ bằng việc thấy key trong environment. Khi implement thật, `source_class` phải đến từ resolver hoặc instrumentation có bằng chứng.

**Quy tắc schema:**

- Tên trường cố định, đặt từ code đáng tin, không lấy key tùy ý do client gửi.
- Các trường có giá trị **enum hoặc số đã qua validation**; field khác chỉ có status.
- Không bao gồm raw `argv`, `env`, `URL`, `file paths`, `exception_message`.
- Có version để reader hiểu các thay đổi và không parse theo regex mơ hồ.
- Mỗi field có **định nghĩa độ nhạy và phạm vi người được xem**.
- Khi thiếu bằng chứng, ghi `unknown/unverified`, không đoán nguồn.

`raw_environment_included=false` cũng chỉ là assertion từ người tạo report. Điều tra an toàn vẫn cần xem những kênh phụ đã phát data trong quá trình chạy.

## 44. Kiểm định report: schema, kích thước và kiểu dữ liệu

Trước khi phát báo cáo:

1. Kiểm toàn bộ keys thuộc allowlist và **không có field bất ngờ**.
2. Kiểm `schema_version` là số nguyên được hỗ trợ.
3. Kiểm `status` và `source_class` thuộc enums đã định nghĩa.
4. Kiểm một trường giá trị xuất hiện **chỉ khi field đó được phép**.
5. Kiểm các string đã được giới hạn độ dài từ đầu vào tổng hợp; không copy raw messages.
6. Kiểm báo cáo có giới hạn dung lượng, tránh log flooding và artifact quá lớn.
7. Không serialize object gốc bằng default serializer nếu projection lỗi.
8. Nếu validation thất bại, **không fallback sang dump toàn bộ config**.

Với Python:

```python
ALLOWED_TOP_LEVEL = {
    "schema_version", "report_type", "component_class",
    "runtime_class", "observations", "raw_environment_included",
}

def validate_report_shape(report):
    if set(report) != ALLOWED_TOP_LEVEL:
        raise ValueError("REPORT_SCHEMA_INVALID")
    if report["schema_version"] != 1:
        raise ValueError("REPORT_SCHEMA_UNSUPPORTED")
    if report["raw_environment_included"] is not False:
        raise ValueError("REPORT_POLICY_INVALID")
```

Đây mới là **kiểm tra khung top-level**: chương trình thật còn phải validate nested `observations`, types, enum values, field-level permissions và giới hạn bytes. Không xem một cờ Boolean là bằng chứng bí mật không lộ.

## 45. Test bằng secret giả có marker để phát hiện rò rỉ

Một bài thử nên sử dụng giá trị **hoàn toàn giả**, ví dụ:

```text
FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9
FAKE_SENTINEL_PASSWORD_DO_NOT_COPY_4Q2
```

Gắn những marker này vào **environment test riêng**, rồi chạy chương trình tạo report. Kiểm marker không xuất hiện trong:

- stdout;
- stderr;
- file JSON kết quả;
- temporary artifacts và test logs do chương trình tạo;
- thông điệp lỗi khi cấu hình bị từ chối.

**Không sử dụng token thật để kiểm hệ thống che secrets.** Khi một raw value bị in, bạn đã thực hiện chính hành vi cần ngăn.

Việc test không tìm thấy một marker **chỉ là bằng chứng cho trường hợp đã kiểm**, không chứng minh mọi encoding, branch hoặc integration đều an toàn. Một hệ thống dựa trên allowlist/permission vẫn phải được review và kiểm bằng các test khác.

## 46. Test tự động cho Python report ở mục 29

Giả sử mã Python trong mục 29 được lưu thành `report.py` trong **sandbox chỉ chứa mã học tập**. Test gọi Python hiện tại bằng executable path đã biết:

```python
import json
import os
import subprocess
import sys

fake_secret = "FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9"
child_env = {
    "APP_MODE": "bad\n" + fake_secret,
    "APP_PORT": fake_secret,
    "DEMO_API_TOKEN": fake_secret,
}

# Một số runtime Windows cần SystemRoot để tạo process ổn định.
if os.name == "nt" and "SystemRoot" in os.environ:
    child_env["SystemRoot"] = os.environ["SystemRoot"]

result = subprocess.run(
    [sys.executable, "report.py"],
    env=child_env,
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)

combined = result.stdout + result.stderr
assert fake_secret not in combined
report = json.loads(result.stdout)
assert report["config"]["APP_MODE"]["status"] == "invalid"
assert report["config"]["APP_PORT"]["status"] == "invalid"
assert report["config"]["DEMO_API_TOKEN"]["status"] == "present"
assert "value" not in report["config"]["DEMO_API_TOKEN"]
```

**Điều kiện:** file `report.py` phải là mã tạo báo cáo đã được viết từ ví dụ, không phải một tên file tùy ý trong CWD ngoài phạm vi bài học. `subprocess` với `shell=False` không gọi shell để parse marker, và environment của child được cấp có chọn lọc.

Test này kiểm output và một phần schema. Nếu chương trình còn ghi file, network hoặc hệ logging khác, cần bổ sung phép kiểm cho **các kênh đó**; không được kết luận toàn hệ thống an toàn từ mỗi `stdout/stderr`.

## 47. Negative tests: nhiều kiểu đầu vào không tin cậy

Ma trận cần có cả giá trị **rỗng, ký tự điều khiển và input lạ**:

| Input giả | Kỳ vọng của report |
| --- | --- |
| Key unset | `missing` |
| Key set rỗng | `empty` nếu runtime biểu diễn được |
| Enum hợp lệ `staging` | `valid` với nhãn `staging` |
| Enum sai `other` | `invalid`, không xuất raw text |
| Giá trị chứa newline | Không tạo log line do input kiểm soát |
| Giá trị chứa `"` hoặc `\` | Không phá JSON structure |
| Giá trị chứa dấu chấm phẩy, pipe và shell substitution | Không biến thành cú pháp shell |
| Token giả trong URL | Không xuất URL gốc |
| Secret giả trong nested JSON | Không xuất object gốc |
| Stack trace giả có chứa secret | Chỉ xuất error code cố định |
| Metadata path có username giả | Không in raw path |
| Giá trị rất dài | Giới hạn input/output và phân loại invalid |
| Unknown config key | Bỏ theo deny-by-default |
| CI debug enabled | Không phát thêm raw data vào stderr/artifacts |

Đối với trường chứa cú pháp như `$(...)`, **chỉ truyền dưới dạng dữ liệu**, không dùng `eval`, `Invoke-Expression` hay xây command string. Khi thử stress/log injection, dùng một process/container test quyền tối thiểu và không có secrets thật.

## 48. Xác minh toàn bộ đường xuất báo cáo

Một pipeline phát báo cáo có thể là:

```mermaid
flowchart TD
    A["Report generator"] --> B["stdout / stderr"]
    A --> C["file / temp artifact"]
    B --> D["CI log collector"]
    C --> E["artifact uploader"]
    D --> F["viewer / ticket / notification"]
    E --> F
    G["Trace / exception handler"] --> D
```

Mỗi cạnh là một nơi dữ liệu có thể bị lưu hoặc sao chép. Một report JSON sạch **không chứng minh stderr sạch**; một CI console log có mask đúng **không chứng minh artifact tải xuống sạch**.

Trước khi chia sẻ, kiểm người nhận, phạm vi quyền, thời hạn lưu và việc các công cụ trung gian có tự thêm metadata nhạy cảm hay không. Khi có giới hạn pháp lý/chính sách, báo cáo phải tuân theo quy trình của tổ chức, không tự chọn kênh tiện nhất.

## 49. Case study: `env` dump trong CI làm lộ credentials

**Bối cảnh:** một job CI lỗi khi tìm executable. Người vận hành thêm `env` để kiểm `PATH` và gửi toàn bộ job log vào một issue.

**Vấn đề:** `env` có thể chứa secrets từ runner, integration credentials, đường dẫn nội bộ và các giá trị không liên quan. Dù báo cáo sau đó cố lọc `TOKEN`, secret khác như `CI_AUTH` hoặc một URL có password có thể vẫn lộ.

**Cách sửa quy trình:**

1. Không dump `env`; dùng **allowlist report** với labels như `toolchain_status=managed`.
2. Chẩn đoán `PATH` bằng **kiểm kết quả lookup của đúng tool** trong process bị lỗi, không in mọi PATH entry.
3. Nếu cần biết một key có được cấp cho job, báo `present/missing` chỉ với key được phê duyệt.
4. Phân quyền job logs và artifact trước khi chia sẻ.
5. Nếu đã có khả năng secret thật bị lộ, báo sự cố và xử lý revoke/rotate theo quy trình.

**Bài học:** mục đích tốt (“xem cấu hình”) không làm thao tác thu thập toàn bộ environment trở nên an toàn.

## 50. Case study: connection string lọt qua error message

**Bối cảnh:** service tạo báo cáo `database_connected=false` nhưng khi validation lỗi, wrapper in:

```text
Could not connect: postgres://demo:DEMO_PASSWORD@db.invalid/demo
```

đến stderr. Report JSON sạch nhưng CI console log vẫn chứa credential giả.

**Nguyên nhân:** formatter của exception đưa raw connection URL vào message, còn tool báo cáo chỉ sanitize trường JSON chính.

**Sửa:**

- Tách error code `DATABASE_CONNECT_FAILED` khỏi lỗi chi tiết.
- Chỉ báo kết quả connection health trong report được phép, không phát raw URL.
- Kiểm logging của thư viện DB/HTTP client và wrapper.
- Kiểm stdout **và stderr** bằng sentinel giả.
- Không “khắc phục” chỉ bằng cách thay password thành dấu `*` trong một format string không biết toàn bộ URL structure.

**Bài học:** sanitizer phải bao trùm **mọi output channel**, và tốt nhất là không đưa URL bí mật vào message ngay từ đầu.

## 51. Case study: CI đã mask token nhưng artifact vẫn chứa nguyên giá trị

**Bối cảnh:** CI console hiển thị `[MASKED]` thay token, nhưng một script đã ghi `config-debug.json` chứa raw environment rồi upload vào artifacts.

**Nguyên nhân:** masking console và filtering artifact là **hai cơ chế khác nhau**. Một bản raw đã được lưu trước khi console che hoặc trước khi formatter chạy.

**Hướng xử lý:**

1. Dừng việc tạo raw config artifact.
2. Thay bằng report được xây từ **schema allowlist** trong memory.
3. Kiểm artifact trước upload, quyền xem, retention và phạm vi tải xuống.
4. Kiểm logs/cache/notifications còn giữ bản sao không.
5. Khi nghi ngờ lộ token thật, xử lý secret rotation và báo cáo sự cố.

**Bài học:** không thể kết luận “secrets đã được che” chỉ vì một màn hình CI không hiển thị giá trị rõ.

## 52. Case study: PowerShell transcript ghi thông tin ngoài dự kiến

**Bối cảnh:** một script PowerShell tạo object `$report` đã an toàn. Tuy nhiên trước đó có bước debug `Get-ChildItem Env:` hoặc format toàn bộ object config, và phiên được bật transcript.

**Nguyên nhân:** transcript/logging có thể thu output **trước khi safe report được tạo**. Điều này không được giải quyết bằng `ConvertTo-Json` trên object sạch ở cuối.

**Cách sửa:**

- Bỏ mọi bước in raw environment/object cấu hình.
- Ghi thông tin chẩn đoán **đúng thời điểm trong resolver**, chỉ với metadata được phép.
- Kiểm PowerShell verbose/debug/error streams và phiên bản chạy.
- Test bằng key/token giả trên môi trường có transcript riêng, không cấp secret thật.
- Cấp quyền/retention cho transcript nếu hệ thống vẫn cần ghi để tuân thủ.

**Bài học:** ranh giới tiết lộ phải được áp dụng từ đầu pipeline, không chỉ ở bước cuối.

## 53. Case study: tool đã che giá trị nhưng còn lộ cấu trúc nội bộ

**Bối cảnh:** một cấu hình được che như sau:

```text
PAYMENT_GATEWAY_TOKEN=[REDACTED]
INTERNAL_DATABASE_PRIMARY_HOST=[REDACTED]
CUSTOMER_ACME_SECRET=[REDACTED]
```

Người dùng báo cáo cho một nhóm không có quyền biết danh sách khách hàng hoặc topology. Giá trị đã che nhưng **tên biến** vẫn tiết lộ điều quan trọng.

**Sửa:** thay report theo nhu cầu chẩn đoán:

```json
{
  "report_version": 1,
  "integration_health": "configured",
  "config_validation": "passed"
}
```

Chỉ xuất hai nhãn đó khi chính **sự hiện diện/chất lượng tích hợp** được phép tiết lộ. Nếu không, báo ở cấp tổng hợp hơn hoặc không báo.

**Bài học:** redaction của value không đồng nghĩa data minimization.

## 54. Case study: hai môi trường có cùng report nhưng hành vi khác

**Bối cảnh:** report ở IDE và CI đều ghi `mode_class=staging`, nhưng một nơi gọi đúng server test còn nơi kia gọi production.

**Các khả năng:**

- Một báo cáo chỉ phản ánh `APP_MODE` trong environment, không phải **effective config**.
- CLI flag hoặc remote config override đã thay endpoint.
- Process dùng cache từ lúc startup trước khi biến được sửa.
- PATH/CWD làm tool hoặc config file khác được chọn.
- Một nhánh runtime thay endpoint theo request/tenant/region.

**Chẩn đoán:** tìm resolver/source class được chứng minh, application version, config generation, launcher type và endpoint class đã được kiểm. Không in raw URL để “chắc chắn”; xác minh bằng **định danh môi trường đã cho phép**.

**Bài học:** báo cáo an toàn vẫn phải **đúng về ngữ nghĩa**, không chỉ sạch bí mật.

## 55. Lab A — Tạo báo cáo Bash từ biến giả

**Mục tiêu:** tập xây báo cáo **chỉ có metadata được phép**, không dùng một lệnh dump config.

**Chuẩn bị:** tạo file thử `report-safe.sh` chỉ chứa code Bash mục 19 trong một directory do bạn sở hữu. Không dùng secrets thật; chỉ dùng tên biến `APP_MODE` và `DEMO_API_TOKEN` theo ví dụ.

**Bước 1 — kiểm trường hợp hợp lệ:**

```bash
fake='FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9'
result=$(
    env APP_MODE=staging DEMO_API_TOKEN="$fake" bash ./report-safe.sh 2>&1
)

case "$result" in
    *"$fake"*)
        printf '%s\n' 'FAIL: fake sentinel leaked'
        ;;
    *)
        printf '%s\n' 'PASS: fake sentinel absent from captured streams'
        ;;
esac
```

Đây là test **chỉ với token giả**. `result` giữ dữ liệu trong shell test; không dùng mẫu capture này với real secret. `2>&1` được dùng để kiểm cả stdout và stderr của chương trình con, chứ không phải để công khai nội dung.

**Bước 2 — kiểm trường hợp lạ:** cho `APP_MODE` nhận một chuỗi giả chứa newline/dấu `;` và marker. Đối chiếu output: `mode_status=invalid`, `mode_label=not_reported`, không xuất raw input.

**Bước 3 — kiểm trường hợp unset và empty:** chạy hai child khác nhau, một child không có `APP_MODE` và một child có `APP_MODE=''`. Phân biệt `missing` và `empty` nếu environment của shell đích hỗ trợ.

**Đầu ra cần nộp:** bảng ba trường hợp + kết quả PASS/FAIL không chứa marker thô + giải thích vì sao `env | grep -v TOKEN` không thay thế được allowlist.

## 56. Lab B — PowerShell report dạng JSON

**Mục tiêu:** dùng `ConvertTo-Json` trên object đã chọn trường và kiểm output không lộ raw environment.

**Điều kiện:** mở một PowerShell session test **không chứa real credentials**, ví dụ `pwsh -NoProfile` khi có sẵn; không thay environment User/Machine hoặc profile thật.

**Bước 1:** tạo các biến giả trong chính session test:

```powershell
$env:APP_MODE = 'staging'
$env:DEMO_API_TOKEN = 'FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9'
```

**Bước 2:** thực hiện đoạn report từ mục 25, và khi policy cho phép, thêm kiểm `DEMO_API_TOKEN` **chỉ ở mức hiện diện** theo mục 26.

**Bước 3:** kiểm các assertions:

```powershell
# Giả sử $report là object đã được xây an toàn:
$json = $report | ConvertTo-Json -Depth 3

if ($json.Contains('FAKE_SENTINEL_TOKEN_DO_NOT_COPY_7X9')) {
    throw 'FAKE_SECRET_LEAK_DETECTED'
}

$parsed = $json | ConvertFrom-Json
if ($parsed.report_version -ne 1) {
    throw 'REPORT_SCHEMA_MISMATCH'
}
Write-Output 'report_validation=passed'
```

**Lưu ý:** đoạn assertion không kiểm những output/debug logs **đã phát trước đó**. Test end-to-end phải capture cả streams và artifacts bằng runner riêng. Khi kết thúc, đóng session test hoặc khôi phục các biến thử; không để fake configuration ảnh hưởng lệnh khác.

**Đầu ra cần nộp:** JSON chỉ chứa fields allowlist, kết quả schema check, mô tả khác biệt phiên PowerShell 5.1 và 7+ khi xử lý empty env/encoding.

## 57. Lab C — Kiểm Python report bằng sentinel giả

**Mục tiêu:** biến chính sách “không chứa secret” thành assertions tự động.

**Chuẩn bị:** đặt mã mục 29 vào `report.py` trong sandbox. Đặt mã kiểm mục 46 vào `test_report.py`, hoặc dùng công cụ kiểm thử Python mà project hỗ trợ. Đây là bài thực hành **học viên tự chạy**, không yêu cầu truy cập sản phẩm thật.

**Các ca cần chạy:**

| Ca | APP_MODE | APP_PORT | DEMO_API_TOKEN | Kỳ vọng |
| --- | --- | --- | --- | --- |
| A | `staging` | `8080` | token giả | Mode/port hợp lệ, token chỉ có status |
| B | unset | unset | unset | Ba trạng thái missing |
| C | chuỗi rỗng | `0` | token giả | Mode empty, port invalid |
| D | text chứa newline và sentinel | text chứa sentinel | token giả | Không lộ sentinel |
| E | `production` | `65536` | token giả | Port invalid dù mode hợp lệ |

**Bằng chứng cần có:** mỗi ca assert JSON parse được, keys đúng allowlist, types đúng và **không có sentinel** trong stdout/stderr/file outputs. Bổ sung negative test cho một key lạ `UNEXPECTED_SECRET_FIELD`: nó **không xuất hiện** trong report.

Một phép kiểm bằng regex tìm sentinel không đủ chứng minh với giá trị được encode/transform; điều quan trọng là **code không có đường lấy nguyên raw config vào output**, rồi mới dùng sentinel tests để phát hiện regression.

## 58. Lab D — So sánh hai báo cáo cấu hình đã tối giản

**Mục tiêu:** tìm nguyên nhân “local chạy đúng, CI chạy khác” mà không sao chép raw environment giữa hai nơi.

Tạo hai report **giả lập, đã qua schema**:

```json
{
  "schema_version": 1,
  "environment_class": "developer_test",
  "mode_status": "valid",
  "mode_class": "staging",
  "toolchain_class": "managed"
}
```

và:

```json
{
  "schema_version": 1,
  "environment_class": "ci_test",
  "mode_status": "invalid",
  "mode_class": "not_reported",
  "toolchain_class": "managed"
}
```

**Nhiệm vụ:** đối chiếu `mode_status` và `mode_class` rồi liệt kê **những giả thuyết** cần kiểm: env assignment, CLI override, parser failure, application cache, startup context. Không suy rằng giá trị raw trong CI là gì.

**Nâng cao:** nếu có provenance do resolver của app báo, bổ sung `source_class` và `config_version` **đã được cho phép** rồi đối chiếu. Nếu không có nguồn, ghi `source_class=unknown`; không gán tên file theo suy đoán.

**Đầu ra cần nộp:** một bảng khác biệt, tối đa ba giả thuyết có độ ưu tiên, kế hoạch xác minh read-only và nhận xét vì sao việc in `PATH`/`DATABASE_URL` không cần thiết cho bước đầu.


## 59. Checklist bảo mật trước khi chia sẻ báo cáo

Các câu hỏi sau được áp dụng cho **toàn bộ pipeline**, không chỉ JSON cuối:

1. **Mục đích:** người nhận cần biết điều gì cụ thể để chẩn đoán?
2. **Phân loại:** từng field có mức độ nhạy cảm và người được phép xem chưa?
3. **Allowlist:** các fields cố định từ code đã được phê duyệt?
4. **Default deny:** field/metadata không nhận diện có bị bỏ không?
5. **Secret values:** mọi token, password, private key, session cookie đã bị loại?
6. **Secret presence:** có được phép báo present/missing cho key này không?
7. **Key names:** tên biến/dịch vụ có làm lộ topology/tích hợp nhạy cảm?
8. **Paths:** có in nguyên `HOME`, `PWD`, `PATH`, user path hay mount nội bộ?
9. **URLs:** có in URL chứa credential, hostname/tenant hoặc query secret?
10. **Arguments:** có raw `argv` hoặc process command-line trong report/log?
11. **Nested data:** nested config, arrays và custom fields có bị dump không?
12. **Format:** có dùng JSON serializer sau bước chọn trường an toàn?
13. **Provenance:** source/scope có bằng chứng từ resolver hay chỉ suy đoán?
14. **Precedence:** có ghi đúng effective state của process ở thời điểm được kiểm?
15. **Unsetting:** missing, empty, invalid và redacted có được phân biệt?
16. **Exceptions:** khi lỗi, chỉ báo stable error code thay vì raw values?
17. **Stdout:** có xét cả mọi output phát trước report cuối?
18. **Stderr:** error stream có chứa raw config không?
19. **Tracing:** `set -x`, PowerShell transcript, verbose/debug và CI echo có lộ?
20. **Child process:** tool được gọi có tự in arguments/environment/URL không?
21. **Intermediate data:** có tạo raw file, cache, temp artifact trước khi sanitize?
22. **Artifacts:** các file upload và test outputs đã được kiểm riêng?
23. **CI masking:** có đang dựa hoàn toàn vào cơ chế mask console không?
24. **Scope:** Windows User/Machine, shell, CI/WSL/container đã được xác định đúng?
25. **Permissions:** ai có thể đọc và sửa file/report/artifact?
26. **Retention:** file/log/ticket được giữ bao lâu và ai có thể xoá?
27. **Size limit:** báo cáo và errors có giới hạn dung lượng chống log flooding?
28. **Test data:** tests chỉ dùng marker giả, không dùng real token?
29. **Negative tests:** unicode, newline, quotes, URL, invalid enum và nested data đã được thử?
30. **Fail closed:** khi schema/validation lỗi, chương trình có tránh fallback sang raw dump?
31. **Review:** có người sở hữu schema và quy trình thay đổi các fields?
32. **Incident response:** đã biết cách xử lý nếu phát hiện bí mật thật trong logs?

**Quy tắc quyết định:** không biết một trường có được phép xuất hay không thì **bỏ trường đó**, ghi một mã trạng thái phù hợp policy thay vì thử che một phần rồi công bố.

**Rubric tự đánh giá (100 điểm):**

| Tiêu chí | Điểm |
| --- | ---: |
| Schema allowlist và phân loại nguồn/field rõ | 25 |
| Không có raw secret, URL, argv, environment hoặc nested leak | 25 |
| Báo đúng missing/empty/invalid, source/precedence có bằng chứng | 15 |
| JSON/schema/type validation và lỗi fail closed | 15 |
| Test bằng sentinel giả trên stdout, stderr và artifacts | 10 |
| Phạm vi quyền truy cập, retention và báo cáo có thể dùng để điều tra | 10 |

Một báo cáo che đúng bí mật nhưng **khẳng định sai nguồn hoặc giá trị có hiệu lực** không được xem là đạt. Tương tự, báo cáo đúng kỹ thuật nhưng làm lộ secrets qua stderr hoặc CI artifact cũng không đạt.

## 60. Bộ 35 bài tập thực hành

Mọi bài tập dùng **giá trị giả, sandbox và process do bạn quản lý**. Không truy xuất cấu hình sản xuất, không đưa token thật vào script, CLI, file hoặc logs. Khi bài yêu cầu “phát hiện rò rỉ”, hãy dùng sentinel giả và đưa ra **kết quả PASS/FAIL**, không cần in lại sentinel trong báo cáo nộp.

**Bài 1 — Mục đích báo cáo.** Một người vận hành chỉ muốn biết vì sao `APP_MODE` không được chấp nhận. Hãy liệt kê ba trường tối thiểu cần xuất và ba trường không liên quan nên bỏ.

**Bài 2 — Phân loại bí mật.** Phân nhóm các dữ liệu `APP_MODE`, `PATH`, `DATABASE_URL`, `API_TOKEN`, `HOME`, `APP_TIMEOUT` và `Authorization` header theo thang phân loại của bài. Giải thích vì sao context và người nhận quan trọng.

**Bài 3 — Allowlist vs denylist.** So sánh phương án `env | grep -v TOKEN` với chỉ xuất `APP_MODE` và `APP_TIMEOUT` đã parse. Vì sao cách thứ nhất không bảo đảm bảo mật?

**Bài 4 — Metadata nhạy cảm.** Một report in tên `CUSTOMER_ACME_PRIVATE_KEY` nhưng value là `[REDACTED]`. Thông tin nào vẫn có thể bị lộ? Thiết kế field tổng hợp thay thế.

**Bài 5 — Trạng thái.** Tạo bảng phân biệt `missing`, `empty`, `invalid`, `present`, `redacted` và `omitted`; với secret nào có thể không được phép công khai ngay cả presence?

**Bài 6 — Precedence.** Có default, file, env và CLI cùng cung cấp `APP_MODE`. Bạn cần bằng chứng gì trước khi ghi `source_class=command_line` trong report?

**Bài 7 — Timeline.** Vẽ các mốc launcher environment, shell startup, app resolver, config cache và report generation. Vì sao một snapshot tại T6 có thể khác effective value của app tại T4?

**Bài 8 — Partial disclosure.** Vì sao chỉ in bốn ký tự cuối token hoặc secret length vẫn có rủi ro? Khi cần kiểm secret rotation, giải pháp nào nên được xem xét theo policy?

**Bài 9 — Hashing.** Một người đề xuất SHA-256 của environment value để so hai machines. Vì sao hash thuần của giá trị dễ đoán không tự làm dữ liệu vô danh?

**Bài 10 — Nested JSON.** Một object có `service.mode`, `service.auth.token` và `database.dsn`. Thiết kế allowlist path chỉ giữ `service.mode` khi là enum được phép.

**Bài 11 — URL.** Một database URL giả chứa password trong authority và token trong query. Đề xuất report chỉ ghi connection status hoặc endpoint class, không in URL.

**Bài 12 — File paths.** Một report tiết lộ `C:\Users\SomePerson\CompanyProject`. Tạo cách phân loại workspace path mà không cần xuất username/directory nguyên văn.

**Bài 13 — Bash presence.** Dùng `${DEMO_API_TOKEN+x}` để phân biệt key unset và set, nhưng không in giá trị. Khi nào bạn phải bỏ hẳn field trạng thái này?

**Bài 14 — Bash enum.** Mở rộng mẫu `APP_MODE` mục 19 để kiểm thêm enum `APP_REGION` gồm ba nhãn giả được duyệt. Chỉ đưa value vào report nếu thuộc enum.

**Bài 15 — Bash output file.** Dùng `mktemp -d`, `umask 077` và `trap EXIT` trên directory thử. Nêu tác dụng và giới hạn của từng cơ chế, không dùng `rm -rf` cho path tùy ý.

**Bài 16 — Bash JSON.** Dùng `printf` tạo JSON chỉ từ bốn literal enum đã được kiểm. Vì sao không được chèn nguyên một giá trị không xác định vào template JSON?

**Bài 17 — Xtrace.** Một script bật `set -x` trước khi gọi tool với `--token`. Vẽ đường rò rỉ sang stderr/CI và nêu cách đo trạng thái cấu hình an toàn hơn mà không bật xtrace.

**Bài 18 — PowerShell presence.** Với key giả `DEMO_API_TOKEN`, dùng `Get-Item Env:` để kiểm tồn tại, không in `Value` hay nguyên object. Kiểm việc sử dụng status có được phép theo policy không.

**Bài 19 — Windows scopes.** Trên máy thử Windows, dùng `[Environment]::GetEnvironmentVariable` với `Process`, `User` và `Machine` cho key giả. Vì sao không được gọi một trong ba scope là “giá trị hiệu lực của ứng dụng” khi chưa biết resolver?

**Bài 20 — PowerShell JSON.** Tạo một `[pscustomobject]` chứa `report_version`, `mode_status` và `mode_class` đã qua enum. Dùng `ConvertTo-Json` và kiểm không có raw environment.

**Bài 21 — PowerShell transcript.** Một report cuối sạch nhưng `Start-Transcript` đã ghi output debug trước đó. Lập checklist các kênh cần kiểm mà không dùng thông tin thật.

**Bài 22 — Python report.** Từ code mục 29, bỏ hoàn toàn entry `DEMO_API_TOKEN` để tạo phiên bản report công khai. So sánh chính sách tiết lộ của hai phiên bản.

**Bài 23 — Parse port.** Một `APP_PORT` là `"08080"`, `"0"`, `"65536"`, `"-1"` và chuỗi chứa newline. Xác định status/value theo parser mục 29 mà không in raw input bất hợp lệ.

**Bài 24 — Sentinel giả.** Chạy `report.py` với marker giả trong `APP_MODE`, `APP_PORT` và `DEMO_API_TOKEN`. Assert marker không có trong stdout/stderr/report file.

**Bài 25 — JSON escaping.** Một input có dấu `"`, `\` và newline. Chứng minh JSON serializer xử lý cú pháp, nhưng vì sao vẫn phải áp allowlist trước khi serialize?

**Bài 26 — Arguments.** Một CLI nhận `--password` và `--endpoint`. Thiết kế báo cáo chỉ lưu `operation_class` và `argument_schema_version`, không dump `argv`.

**Bài 27 — PATH.** Một script không tìm thấy tool sau khi chạy trong CI. Hãy thiết kế report về lookup/managed-toolchain status mà không in `PATH`, username hoặc toàn bộ process environment.

**Bài 28 — Stderr.** Một thư viện báo lỗi kết nối kèm URL giả có password. Thiết kế wrapper ánh xạ sang error code cố định, rồi kiểm cả stdout lẫn stderr.

**Bài 29 — CI masking.** Console CI hiển thị `[MASKED]` nhưng artifact chứa raw config. Giải thích hai ranh giới và thay đổi workflow để không bao giờ tạo raw artifact.

**Bài 30 — Container.** Một container dùng environment và mounted secret files. Hãy đề xuất report chỉ xuất runtime class, validation status và config source class; trường nào về pod/namespace cũng cần phân loại?

**Bài 31 — SSH.** Một remote command có quyền đọc secret store. Lập kế hoạch kiểm môi trường remote bằng summary report, không trả toàn bộ `env` qua SSH.

**Bài 32 — Artifact permissions.** Báo cáo JSON đã sạch nhưng CI artifact có quyền truy cập rộng và retention quá dài. Những chính sách nào còn phải sửa?

**Bài 33 — Đánh giá case study.** Một script che `API_TOKEN` nhưng để `CUSTOMER_NAME_PRIVATE_KEY` trong danh sách key. Giải thích tại sao đây vẫn có thể là một data leak.

**Bài 34 — So sánh hai báo cáo.** Local/CI có cùng `mode_class=staging` nhưng chạy khác endpoint. Liệt kê các giả thuyết precedence, CWD, runtime override và cache, rồi chọn ba phép kiểm read-only.

**Bài 35 — Dự án tổng hợp.** Xây chương trình báo cáo cấu hình có `schema_version`, static allowlist, parser cho enum/số, trạng thái missing/empty/invalid, provenance chỉ khi có bằng chứng, JSON serializer, stable error codes, không in raw env/argv/paths/URLs và quyền lưu file tạm. Viết tests trên Bash, PowerShell hoặc Python tùy hệ hỗ trợ với sentinel giả, kiểm stdout/stderr/artifacts và các case: invalid newline, Unicode, nested data, config source mismatch, CI log và chương trình bị lỗi. Viết một checklist trước khi chia sẻ report và đánh giá theo rubric 100 điểm của mục 59.

## 61. Ghi nhớ

- **Báo cáo cấu hình an toàn không phải bản sao config đã đổi vài giá trị thành `[REDACTED]`**. Thiết kế từ đầu bằng field allowlist, phân loại độ nhạy và dữ liệu tối thiểu.
- **Mặc định không xuất field lạ**. Denylist theo các tên như `TOKEN`, `PASSWORD` không thể phát hiện mọi secrets và nested cấu trúc.
- **Tên key, trạng thái hiện diện, prefix/suffix, độ dài, hash và đường dẫn cũng có thể nhạy cảm**. Với key được bảo vệ, nhiều khi phải bỏ cả entry.
- **Phân biệt source với effective config**: environment snapshot không chứng minh CLI/file/remote config đã ghi đè thế nào; chỉ ghi provenance khi có bằng chứng từ resolver hoặc instrumentation.
- **Unset, empty, invalid, redacted và omitted không đồng nghĩa**. Báo status chính xác mà không biến value chưa được duyệt thành output.
- **Lọc bí mật trước lúc serialize hoặc ghi log**. Không tạo raw file rồi trông chờ một regex chạy sau sẽ xoá mọi dấu vết.
- **JSON serializer giải quyết encoding chứ không tự giải quyết bảo mật**. Chỉ serialize object projection đã có các fields được phép.
- **Bash `set -x`, `env`, `printenv`, `set`, `export -p`, PowerShell `Get-ChildItem Env:` và raw object dumps có thể lộ secrets**. Không dùng chúng làm report mặc định.
- **stdout, stderr, exception, transcript, CI logs, cache và artifacts đều là kênh xuất dữ liệu**. Chỉ kiểm file JSON cuối là chưa đủ.
- **Secrets trong argv, connection URLs và error messages có thể lộ ngoài report**. Hạn chế truyền secrets qua command-line và dùng stable error codes cho chẩn đoán.
- **CI masking chỉ là lớp bổ trợ**. Một artifact raw hoặc text đã biến đổi có thể không được masking của console xử lý.
- **Bash, PowerShell, Python, CMD/Windows, SSH, container và CI có các scope và cơ chế kế thừa cấu hình khác nhau**. Xác minh process, runtime, launcher và quyền trước khi so sánh.
- **Quyền người nhận, file permissions, artifact access và retention nằm trong thiết kế báo cáo**, không tự giải quyết bằng redaction.
- **Kiểm bằng sentinel giả và negative tests**, bao gồm newline, quotes, enum sai, nested URL và lỗi logging; kết quả một test PASS không chứng minh mọi code path an toàn.
- **Khi không biết một trường có được phép báo hay không, loại nó khỏi report**. Khi phát hiện bí mật thật đã bị lộ, xử lý qua quy trình sự cố và secret rotation thích hợp.

Một bản **báo cáo cấu hình đã che thông tin bí mật** đạt yêu cầu khi người nhận hiểu **điều gì đang xảy ra ở lớp cấu hình**, trong khi không nhận thêm quyền nhìn thấy những giá trị không cần thiết. Hãy tách **thu thập dữ liệu, xác định nguồn, validation, projection, serialization và chia sẻ** thành các bước riêng. Khi tất cả kênh output và artifacts được kiểm bằng dữ liệu giả, báo cáo sẽ hữu ích cho troubleshooting Bash/PowerShell và automation mà vẫn tôn trọng ranh giới bảo mật.