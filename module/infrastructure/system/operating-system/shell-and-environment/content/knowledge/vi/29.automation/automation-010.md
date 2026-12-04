# Ghi log có kiểm soát và che thông tin bí mật

Một script tự động hóa có thể chạy thành công hàng trăm lần rồi bất ngờ thất bại trong CI. Người vận hành cần biết **lệnh nào đang chạy, lỗi phát sinh ở bước nào và mã thoát thực tế**. Nhưng nếu bật `set -x` trong Bash, `Start-Transcript` trong PowerShell hoặc in toàn bộ biến môi trường để debug, log có thể vô tình chứa API token, chuỗi kết nối, mật khẩu hoặc dữ liệu cá nhân. Một dòng log bị đẩy lên hệ thống tập trung có thể tồn tại lâu hơn cả phiên chạy và được nhiều người xem hơn file cấu hình gốc.

Trong chương **Tự động hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này xây dựng một phương pháp **ghi log đủ để chẩn đoán nhưng không phát tán dữ liệu nhạy cảm**. Phương pháp kết hợp kiến thức shell và runtime độc lập ngôn ngữ: biến môi trường, quoting, command arguments, stdin/stdout/stderr, pipeline, exit status, Bash, PowerShell và CMD.

Kết thúc bài, bạn có thể:

- Xác định **đối tượng, mức độ và mục đích** của một sự kiện log trước khi phát ra.
- Thiết kế contract log: level, thời gian, mã sự kiện, correlation ID, trạng thái và output theo kênh.
- Ưu tiên **không tạo log chứa bí mật** thay vì chỉ phụ thuộc vào thao tác che sau khi dữ liệu đã rò rỉ.
- Giải thích các rủi ro từ `set -x`, verbose/debug mode, PowerShell transcript, CMD echo, shell history, argv, environment và child process.
- Phân biệt **redaction**, **masking**, **pseudonymization**, **hashing** và **secret rotation**.
- Viết ví dụ log an toàn trong Bash, PowerShell, CMD và ứng dụng gọi subprocess, bảo toàn mã thoát.
- Kiểm soát byte/encoding, log injection, output khối lượng lớn, quyền truy cập, retention và hành vi CI.
- Kiểm thử log bằng **dữ liệu giả** trong nhiều tình huống lỗi, kể cả giá trị bí mật bị biến đổi hoặc tách thành nhiều dòng.

> **Nguyên tắc bảo mật:** Không dùng mật khẩu, API key hay token thật trong các bài tập. Các chuỗi như `DEMO_SECRET_DO_NOT_USE` chỉ là dữ liệu thử giả. Khi có sự cố rò secret thật, **che log sau đó không đủ**; cần thu hồi/rotate theo quy trình.

## 1. Ghi log là một phần của hợp đồng tự động hóa

Script làm nhiệm vụ:

```text
read config -> validate -> invoke tool -> process output -> publish result
```

Nếu thất bại, người quản trị thường muốn biết:

1. **Bước nào** đã bắt đầu và kết thúc?
2. **Kết quả nào** đã được xác nhận, kết quả nào chưa rõ?
3. **Mã lỗi hoặc mã thoát** là gì?
4. Có **timeout/cancellation** hoặc retry không?
5. Có thể lần theo **một request/job** qua nhiều process không?
6. Có **dữ liệu nhạy cảm** bị lẫn vào bất kỳ kênh nào không?

Log không nên là bản sao toàn bộ environment hay mọi byte của ứng dụng. **Hợp đồng log** phải nói rõ trường nào được ghi, phạm vi truy cập, thời hạn lưu giữ và điều gì bị cấm.

## 2. Vì sao log của công cụ dòng lệnh có nguy cơ cao?

Một workflow chạy qua nhiều lớp:

```mermaid
flowchart LR
    A["Launcher / IDE / CI"] --> B["Bash / PowerShell / CMD"]
    B --> C["Native process"]
    C --> D["stdout"]
    C --> E["stderr"]
    B --> F["Wrapper diagnostics"]
    D --> G["Collector / log file"]
    E --> G
    F --> G
    G --> H["Dashboard / storage / backup"]
```

Một giá trị bí mật có thể xuất hiện không chỉ ở lệnh `echo`:

- Command line được tool debug in lại.
- Stack trace hoặc exception chứa request URL có token.
- Child process tự dump cấu hình.
- Bash xtrace, CI runner trace hoặc PowerShell transcript.
- Tên file/đường dẫn có chứa ID nhạy cảm.
- HTTP headers, database connection strings hoặc payload.
- Logs tập trung được sao chép qua backup, ticket, chat và artifact.

**Càng nhiều nơi sao chép, càng khó kiểm soát việc thu hồi thông tin.** Thiết kế log tốt cần giảm dữ liệu ngay tại **điểm phát sinh**, trước khi qua collector.

## 3. Một log hữu ích không cần chứa payload gốc

Ví dụ một lời gọi API thất bại:

| Log thiếu kiểm soát | Log có kiểm soát |
| --- | --- |
| Toàn bộ request URL kèm token | `event=api_request_failed` |
| HTTP Authorization header | `auth_present=true`, không ghi giá trị |
| Body JSON của khách hàng | `body_bytes=845`, `schema_valid=false` |
| Full connection string | `db_host_alias=primary` hoặc identifier không nhạy cảm |
| Stack trace có giá trị cấu hình | Error code/class đã được lọc |
| Dòng `curl ... -H 'Authorization: ...'` | Tool name, operation ID và exit code |

Log có thể bao gồm **số lượng bản ghi, duration, stage, retry count, status code và mã sự kiện**. Các trường này thường hỗ trợ chẩn đoán tốt hơn việc in nguyên secret.

Giá trị bị phân loại nhạy cảm phải được **loại bỏ hoặc thay thế ở nguồn**. Không nên lưu raw request trước rồi kỳ vọng một collector phía sau “dọn sạch” được mọi bản sao.

## 4. Phân loại dữ liệu trước khi thiết kế log

Một ma trận minh họa:

| Nhóm | Ví dụ | Chính sách đề xuất |
| --- | --- | --- |
| **Public/low risk** | Mã sự kiện, bước xử lý, tên thao tác chung | Có thể log theo contract |
| **Operational metadata** | Duration, exit code, tool version, count | Log theo mức độ cần thiết |
| **Internal/restricted** | Host nội bộ, full path, account name, IP, project ID | Giới hạn quyền, rút gọn hoặc thay bằng alias |
| **Personal data** | Email, số điện thoại, identifier người dùng | Chỉ log khi có mục đích/pháp lý rõ, tối thiểu hóa |
| **Secrets** | Password, API key, access token, private key, session cookie | **Không log giá trị** |
| **High-risk payload** | Nội dung khách hàng, database row, headers, body, dump memory | Không ghi mặc định; cần phê duyệt/thiết kế riêng |

Đây là khung thực hành, không thay thế chính sách nội bộ hoặc nghĩa vụ pháp lý của tổ chức. **Một đường dẫn file có thể chứa tên cá nhân hoặc token**, nên không mặc định path luôn là thông tin vô hại.

## 5. Độ hữu ích và độ an toàn là hai mục tiêu đồng thời

Một log quá ít thông tin:

```text
ERROR: failed
```

khó điều tra. Một log quá nhiều:

```text
DEBUG: every environment variable, full arguments, complete API response
```

có thể gây rò dữ liệu. Cần tạo **sự kiện có cấu trúc**:

```json
{
  "timestamp": "2026-12-04T02:30:00Z",
  "level": "ERROR",
  "event": "conversion_failed",
  "job_id": "job-demo-001",
  "tool": "file-converter",
  "exit_code": 7,
  "elapsed_ms": 3200,
  "secret_fields_redacted": true
}
```

Đây là **dữ liệu minh họa** chứ không phải một chuẩn áp dụng sẵn cho mọi sản phẩm. Các tên `job_id` và `tool` phải là **identifier được phép log**, không chứa token hoặc thông tin khách hàng nhạy cảm.

## 6. Đừng biến người đọc log thành người có quyền đọc secrets

Phân biệt:

- **Người được phép chạy tác vụ**.
- **Process được cấp token/secret để làm việc**.
- **Người có thể xem CI logs**.
- **Người có quyền tải artifacts, backup hoặc crash dumps**.
- **Hệ thống nhận log tập trung**.

Đây có thể là **những tập quyền khác nhau**. Một chương trình được quyền dùng credentials không có nghĩa mọi người xem log phải được biết credentials ấy.

Nguyên tắc thực tế: *độ nhạy cảm của log phải thấp hơn hoặc bằng mức mà tất cả người được phép đọc log có thể tiếp nhận*. Nếu một sự kiện không thể làm sạch đủ, **đừng phát sự kiện đó lên kênh thông thường**.

## 7. Thu thập tối thiểu ngay từ nguồn

Một chiến lược theo thứ tự ưu tiên:

1. **Không tạo giá trị nhạy cảm trong nội dung log.**
2. **Chỉ chọn những field được phép log** (allowlist).
3. **Biến đổi có chủ đích** sang metadata ít nhạy cảm (ví dụ count, status, boolean).
4. Nếu buộc nhận string không tin cậy, áp **redaction trên dữ liệu đã được phân loại** trước khi serialize/phát.
5. Giới hạn **quyền xem, lưu trữ, truyền tải và retention** cho toàn bộ kênh log.
6. Có quy trình ứng phó khi một secret thật vẫn bị lộ.

Phụ thuộc vào regex hậu kỳ để tìm tất cả secrets chỉ nên là **lớp phòng thủ bổ sung**, không phải lớp bảo vệ duy nhất. Secret có thể xuất hiện ở dạng đã encode, bị cắt dòng, thay chữ hoa/thường, URL-escaped, một phần hoặc qua một công cụ khác.

## 8. Các mức log phải có ý nghĩa thống nhất

Một chính sách phổ biến:

| Level | Mục đích | Ví dụ được phép |
| --- | --- | --- |
| `ERROR` | Công việc thất bại hoặc không đạt điều kiện | `export_failed`, mã lỗi, stage |
| `WARN` | Bất thường có thể phục hồi | `retry_scheduled`, số lần retry |
| `INFO` | Mốc vận hành chính | `job_started`, `job_completed`, duration |
| `DEBUG` | Chẩn đoán bổ sung đã được lọc | Tên option, trạng thái parse, nguồn cấu hình |
| `TRACE` | Thông tin sâu theo policy có kiểm soát | Các transition không nhạy cảm của state machine |

Mức `DEBUG` **không có nghĩa được phép lộ secrets**. Tăng verbosity chỉ được làm tăng số **sự kiện an toàn**, không xóa bỏ quy tắc cấm ghi dữ liệu nhạy cảm.

Với log có nhiều tầng, tránh in sự kiện `ERROR` giống nhau ở từng hàm rồi tạo hàng trăm dòng trùng: log tại **ranh giới có ngữ cảnh tốt nhất**, hoặc thêm event ID để đối soát mà không lặp dữ liệu.

## 9. Log có cấu trúc giúp giảm nhu cầu parse văn bản tự do

Một event JSONL:

```json
{"ts":"2026-12-04T02:30:00Z","level":"INFO","event":"tool_started","run_id":"demo-42","tool":"archive"}
```

Giao thức gợi ý:

- **UTF-8**; thống nhất không BOM nếu consumer yêu cầu.
- **Mỗi dòng là một JSON object**, kết thúc bằng LF.
- `ts` là timestamp ISO 8601 có offset/UTC rõ.
- `event` là **mã máy đọc được**, không phải câu dịch theo locale.
- `level` là enum thống nhất.
- `run_id` là identifier ngẫu nhiên không chứa thông tin cá nhân khi có thể.
- Các field chỉ được xuất khi có **chính sách dữ liệu** cho từng field.

Nếu có nhiều process cùng append vào một file, **đừng mặc định việc ghi một object dài luôn atomic** giữa nhiều writer trên mọi hệ thống. Dùng collector/queue/file writer có chính sách concurrency rõ, hoặc cho mỗi process ghi stream riêng.

## 10. Timestamp, timezone và duration không cùng một ý nghĩa

| Field | Định nghĩa | Ví dụ |
| --- | --- | --- |
| `timestamp` | Thời điểm sự kiện được ghi nhận | `2026-12-04T02:30:00Z` |
| `elapsed_ms` | Thời gian trôi qua được đo bằng monotonic clock | `235` |
| `deadline_ms` | Ngân sách còn lại hoặc timeout của một bước theo contract | `3000` |

Trong tự động hóa, **timestamp** giúp đối chiếu giữa các host; **elapsed** giúp phân tích hiệu năng ngay cả khi đồng hồ tường thay đổi. Nếu sự kiện được buffer trước khi phát, cần xác định timestamp là **thời điểm xảy ra** hay **thời điểm collector nhận**.

Không ghi `date`/`Get-Date` theo cách hiển thị locale mặc định rồi dùng parser máy đọc dựa trên `dd/MM/yyyy` hoặc `MM/dd/yyyy`. Khi cần độ ổn định, dùng UTC/offset, serializer và format đã định.

Đừng gắn nhãn `Z` lên thời gian local mà chưa chuyển UTC. Một lỗi này có thể làm các log giữa nhiều server tưởng như xuất hiện sai thứ tự.

## 11. Correlation ID và trace ID phải được coi là dữ liệu

Một `run_id` giúp nối:

```text
run_id=demo-42 job_started
run_id=demo-42 tool_started
run_id=demo-42 tool_failed
run_id=demo-42 job_finished
```

Nhưng không nên lấy **access token, email, session cookie hoặc một chuỗi do client tùy ý gửi** làm `run_id`. Nếu nhận request ID bên ngoài, cần validate độ dài/bộ ký tự, ngăn ký tự điều khiển và cân nhắc **tạo ID nội bộ riêng**.

Một hệ thống truy vết phân tán có thể dùng `trace_id`/`span_id` theo giao thức riêng. Không thêm raw trace headers chưa kiểm soát vào log, bởi chúng có thể bị một client chủ động dùng làm **log injection** hoặc gây cardinality quá lớn.

## 12. stdout, stderr và log file có vai trò khác nhau

Với CLI phát dữ liệu máy đọc:

```text
stdout (fd 1) -> JSON/CSV/bản ghi được consumer parse
stderr (fd 2) -> diagnostics/log, không lẫn vào data
exit status   -> thành công/thất bại theo contract
```

Ví dụ:

```bash
printf '%s\n' '{"status":"ok","count":2}'
printf 'INFO processed 2 records\n' >&2
```

Trong demo, dòng JSON nằm trên stdout; thông báo nằm trên stderr. Khi caller chạy `producer | consumer`, consumer chỉ nhận stdout của producer theo pipeline thông dụng.

**stderr không phải nơi tự động an toàn để in secrets.** CI runner và terminal thường vẫn thu/hiển thị stderr; tách kênh giúp giữ **hợp đồng dữ liệu**, không thay thế chính sách che thông tin.

## 13. Mã thoát phải được kiểm tra riêng với log

Một script có thể in "Success" rồi trả exit code khác 0; hoặc in warning trên stderr rồi kết thúc thành công. **Không parse text log để quyết định trạng thái job** khi tool có hợp đồng exit status.

Ví dụ Bash:

```bash
if some_tool --safe-option; then
    printf '%s\n' 'INFO tool_completed' >&2
else
    rc=$?
    printf 'ERROR tool_failed exit_code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

`some_tool` là **tên minh họa**, không phải lệnh có sẵn. Trong công việc thật, kiểm tra tool/path đáng tin, quoting và ý nghĩa exit code của chính tool.

Đoạn `rc=$?` được chạy ngay trong nhánh `else` để lấy mã lỗi của lời gọi trong điều kiện. Nếu đặt một lệnh `echo` hoặc helper giữa lời gọi và thao tác lưu mã lỗi, `$?` có thể phản ánh **lệnh log**, không phải lệnh chính.

## 14. Redaction, masking, hashing và rotation khác nhau

| Thuật ngữ | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Omission** | Không đưa field vào log | Thường là lựa chọn an toàn nhất |
| **Masking** | Hiển thị dấu `****` hoặc nhãn thay thế | Có thể vẫn lộ chiều dài, tiền tố/hậu tố nếu giữ một phần |
| **Redaction** | Xóa/thay nội dung nhạy cảm theo quy tắc | Có thể bỏ sót biến thể chưa biết |
| **Pseudonymization** | Thay identifier bằng ID giả có bảng ánh xạ | Vẫn có thể thuộc dữ liệu cá nhân và cần bảo vệ mapping |
| **Hashing** | Tạo digest từ giá trị | Giá trị có entropy thấp có thể bị đoán bằng dictionary; không tự ẩn danh |
| **Rotation/revocation** | Thay hoặc vô hiệu credentials đã lộ | Xử lý hậu quả, không xóa bản sao log đã rò |

Đừng dùng `hash(secret)` như một cách vô điều kiện để log secret an toàn. Một hash ổn định của email, mã khách hàng hoặc token có thể trở thành **identifier theo dõi**; với input đoán được, còn có thể khôi phục bằng thử giá trị. Nếu thật sự cần so sánh mà không giữ giá trị gốc, hãy thiết kế phương án HMAC/tokenization với khóa được quản lý, mục đích và retention rõ ràng.

## 15. Những dạng bí mật cần nhận diện

Ví dụ các nguồn có thể chứa secrets:

| Nguồn | Ví dụ minh họa | Chính sách |
| --- | --- | --- |
| Biến môi trường | `API_TOKEN=DEMO_SECRET_DO_NOT_USE` | Không log value |
| URL có credentials | `https://user:password@example.invalid` | Chỉ log service alias hoặc host được phép |
| Query string | `?access_token=...` | Không in nguyên URL |
| HTTP header | `Authorization: Bearer ...` | Bỏ field hoặc chỉ `auth_present=true` |
| Cookie | `Cookie: session=...` | Không log session ID |
| Connection string | `Server=...;Password=...` | Không log raw string |
| Key/certificate | PEM private key, client certificate | Không log material, kể cả multiline |
| Command line | `--password=...` | Không log argv raw |
| Stack trace/exception | Error message nhúng token hoặc URL | Chỉ log thông tin được lọc |

Một secret có thể được **ghép từ nhiều mảnh**, base64-encoded, URL-encoded, JSON-escaped hoặc che một phần. Một regex chỉ tìm `password=` không chứng minh log không chứa bí mật.

## 16. Che sau khi đã in ra không thu hồi được secret

Một workflow lỗi:

```text
Tool prints token -> terminal/CI collector receives token
           |
           +-> Script applies replace() on its own later copy
```

Ngay cả khi script thay token bằng `[REDACTED]` trước khi ghi một file riêng, **collector upstream đã nhìn thấy bản gốc**. Chuyện tương tự xảy ra khi tool hoặc logger đã flush event ra network trước lúc một middleware hậu kỳ chạy.

Vì vậy, mức bảo vệ tốt nhất là **không cho secret đi vào kênh log ngay từ đầu**. Khi một tool của bên thứ ba có verbose mode in dữ liệu nhạy cảm, hãy tắt mode đó hoặc chọn API ít tiết lộ hơn. Nếu vẫn buộc lọc, cần kiểm soát **toàn bộ đường truyền của raw output** và không cho raw bytes tới terminal/collector.

## 17. Mask theo giá trị đã biết có nhiều giới hạn

Một chiến lược phổ biến là thay một giá trị cụ thể:

```text
input:   "operation failed for token DEMO_SECRET_DO_NOT_USE"
output:  "operation failed for token [REDACTED]"
```

Điểm yếu:

- Tool có thể in **một phần** token.
- Tool URL-encode hoặc base64-encode token.
- Secret bị xuống dòng giữa chừng.
- Logger escape Unicode hoặc JSON trước khi filter chạy.
- Dữ liệu có thể được stream từng chunk, token bị tách giữa hai chunk.
- Secret bị đổi trước/sau prefix hoặc suffix, hoặc được nối với ký tự điều khiển.

Nếu dùng streaming redactor, cần thuật toán **có trạng thái và xử lý biên chunk**, không chỉ `chunk.replace(secret, mask)`. Đối với đầu ra không kiểm soát, kể cả thuật toán tốt vẫn không phát hiện tất cả biến thể chưa biết.

## 18. Đừng log nguyên biến môi trường để debug

Trong Bash:

```bash
# Không dùng trong CI có secrets:
# env
# printenv
# export -p
```

Trong PowerShell:

```powershell
# Không dùng để ghi ra log công khai:
# Get-ChildItem Env:
```

Trong CMD:

```bat
rem Không dump toàn bộ environment:
rem set
```

Những lệnh này có thể hiển thị credentials, proxy URL có password, thông tin endpoint nội bộ hoặc biến cấu hình nhạy cảm. Quyền xem console/log thường **rộng hơn quyền đọc secret store**, làm tăng nguy cơ rò rỉ.

Thay bằng câu hỏi cụ thể:

```bash
if [[ -v API_TOKEN ]]; then
    printf '%s\n' 'INFO API_TOKEN configured' >&2
else
    printf '%s\n' 'ERROR API_TOKEN missing' >&2
fi
```

`[[ -v VAR ]]` là cú pháp **Bash**, không thuộc mọi POSIX `sh`. Chỉ log **sự tồn tại của biến**, không in giá trị. Khi log cả trạng thái `present`, hãy cân nhắc nó có thể tiết lộ cấu hình nhạy cảm trong một số tổ chức.

## 19. Environment của process con là một kênh rò rỉ riêng

Một ứng dụng có thể nạp biến môi trường rồi tạo child với **toàn bộ environment được kế thừa**. Child có thể bật debug và in toàn bộ environment; thậm chí một process con không cần token vẫn nhận token.

Ví dụ Python với môi trường giới hạn:

```python
import os
import subprocess
import sys

child_env = {
    "PATH": os.environ.get("PATH", ""),
    "APP_MODE": "test",
}

subprocess.run(
    [sys.executable, "-c", "print('hello from child')"],
    env=child_env,
    check=True,
)
```

Đây là ví dụ đơn giản về **allowlist environment**, không phải tập biến đầy đủ cho mọi ứng dụng. Trên Windows, một số biến như `SystemRoot` hoặc biến môi trường cần thiết của runtime có thể phải được cung cấp; thiếu chúng có thể làm child không hoạt động. Trong hệ thống thật, chọn allowlist **phù hợp OS và tool**, không copy nguyên môi trường chứa secrets nếu child không cần.

Khi có biến secret phải truyền cho child, sử dụng cơ chế secret injection, file descriptor/pipe hoặc file có ACL phù hợp khi tool hỗ trợ; vẫn cần xem **threat model** vì dữ liệu cuối cùng phải được process có quyền đọc.

## 20. Command-line arguments có thể bị ghi nhận ngoài log của ứng dụng

Ví dụ không khuyến nghị:

```bash
# KHÔNG truyền secret thật theo cách này:
# trusted-tool --password 'DEMO_SECRET_DO_NOT_USE'
```

Tùy hệ điều hành, quyền, chính sách và công cụ, argv có thể xuất hiện trong process inspection, history, debug traces hoặc log. **Ẩn dòng `echo` không tự xóa argv khỏi các kênh khác.**

Ưu tiên phương thức phù hợp với tool:

- API nhận secret qua stdin/pipe nếu hỗ trợ, không echo lại.
- Secret file với ACL chặt, vòng đời ngắn, cleanup an toàn.
- Secret manager/service identity/managed credentials.
- Environment chỉ khi đây là contract của tool và đã chấp nhận rủi ro.

Không đẩy bí mật qua một chuỗi shell `bash -c "..."` hoặc `powershell -Command "..."` chỉ để gọi nhanh. Lệnh và đối số có thể bị parse, mở rộng và ghi lại ở nhiều lớp.

## 21. Shell history là nơi lưu lệnh có thể lâu hơn phiên chạy

Trong shell tương tác, các lệnh nhập tay có thể vào history theo cấu hình và phiên shell. Ví dụ một lệnh chứa token trong đối số hoặc assignment có thể còn trong:

- History file.
- Terminal scrollback.
- Ảnh chụp màn hình hoặc nhật ký buổi hỗ trợ.
- Remote session recording.
- IDE terminal history.

Không dựa vào cách thêm dấu cách đầu dòng hoặc xóa dòng history để tuyên bố bí mật đã an toàn; behavior phụ thuộc shell, settings, shell integration và hệ thống lưu khác.

Khi cần dùng secret, chọn cơ chế nhập không echo, credential store hoặc secret injection được phê duyệt; hạn chế hướng dẫn người dùng copy secret trực tiếp vào terminal.

## 22. Bash `set -x` và `bash -x` có thể tiết lộ giá trị sau expansion

Ví dụ:

```bash
TOKEN='DEMO_SECRET_DO_NOT_USE'
set -x
printf '%s\n' "token configured"
set +x
```

Trong Bash, `set -x` (*xtrace*) in lệnh sau những bước mở rộng theo ngữ nghĩa trace; một lệnh khác có tham chiếu `$TOKEN` trong đối số có thể làm **giá trị secret xuất hiện trong trace**, kể cả khi chính ứng dụng không in token.

**Không bật xtrace cho code xử lý credentials trong CI hoặc production.** Nếu workflow đã bật xtrace trước đó, cần bảo đảm code xử lý secret không bị trace trước cả khi tắt. Tránh lưu secret trong nội dung dòng shell/here-document hoặc command substitution bị ghi lại.

Ví dụ `set +x` không phải “mask” cho các byte đã log. Tắt tracing chỉ ngăn **những trace tương lai trong phạm vi liên quan**; nếu đã có rò rỉ thì cần xử lý sự cố.

## 23. Bash: hàm log an toàn với metadata có cấu trúc

Một logger đơn giản có thể log **mã sự kiện và thông số đếm/mã thoát đã được chọn**, không nhận biến secret:

```bash
#!/usr/bin/env bash
set -u

log_event() {
    local level=$1
    local event=$2
    local detail=$3
    # Chỉ truyền các field đã được kiểm soát, không truyền raw input/secret.
    printf 'level=%s event=%s detail=%s\n' \
        "$level" "$event" "$detail" >&2
}

log_event INFO job_started "stage=validation"

if test 1 -eq 1; then
    log_event INFO validation_completed "records=1"
else
    log_event ERROR validation_failed "error_code=invalid_input"
fi
```

Đây là mẫu log **văn bản đơn giản**, chưa phải serializer JSONL hoặc một logger chống log injection. Hàm trên **không được nhận dữ liệu tùy ý chưa lọc**, vì dấu newline/tab/control characters có thể phá cấu trúc log.

Với log máy đọc được, ưu tiên thư viện JSON encoder/structured logger đã kiểm tra schema; không ghép JSON bằng `printf '{"message":"%s"}'` khi message có thể chứa quote, backslash hoặc newline.

## 24. Bash: giữ đúng mã lỗi khi ghi log

Mẫu đúng khi gọi command:

```bash
#!/usr/bin/env bash

if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'INFO python_available' >&2
else
    rc=$?
    printf 'ERROR python_unavailable exit_code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Điểm quan trọng:

1. `command -v` kiểm tra khả năng tìm lệnh, không chạy Python hay tiết lộ environment.
2. `rc=$?` lưu trạng thái **ngay sau điều kiện thất bại**.
3. Logger chỉ in mã lỗi đã chọn, không in toàn bộ `PATH` hoặc tên đường dẫn có thể nhạy cảm.
4. `exit "$rc"` giữ nguyên mã của bước thất bại thay vì để `printf` làm lệnh cuối.

Trong Bash pipeline, mã exit mặc định thường là mã của **lệnh cuối**, không phải mọi stage. Nếu cần phát hiện lỗi upstream, dùng `set -o pipefail` trong Bash và hiểu quy tắc exit của pipeline trước khi log.

## 25. Bash: lựa chọn trace có kiểm soát thay vì mở xtrace toàn cục

Khi cần chẩn đoán một nhánh không nhạy cảm:

```bash
#!/usr/bin/env bash

# Không đặt secret trong các biến/lệnh được trace.
demo_value="not-secret"

set -x
printf 'demo=%s\n' "$demo_value" >/dev/null
set +x

printf '%s\n' 'INFO debug_section_completed' >&2
```

**Mẫu trên chỉ để hiểu cơ chế**; trong script dùng chung nên biết trạng thái xtrace ban đầu để không vô ý **tắt xtrace của caller** đã được phép dùng. Với hàm/library, có thể cần thiết kế trạng thái trace riêng, không dùng `set +x` vô điều kiện.

Trong Bash có `BASH_XTRACEFD` cho phép chuyển xtrace sang file descriptor đã chọn trong một số trường hợp. **Chuyển nơi lưu trace không làm trace an toàn hơn**: file log mới vẫn có thể chứa secret; kiểm soát descriptor, quyền file và cleanup riêng.

Một wrapper muốn log argv cần **allowlist tên cờ được phép** như `--mode` hoặc `--format`, không in nguyên `"$@"` khi bất kỳ đối số nào có thể là token/password.

## 26. PowerShell: phân biệt các output streams và thông báo host

PowerShell có nhiều luồng như:

| Stream/khái niệm | Công dụng |
| --- | --- |
| Success output | Giá trị/đối tượng cho pipeline; có thể được consumer xử lý |
| Error | `Write-Error` và lỗi theo quy tắc runtime |
| Warning | `Write-Warning` |
| Verbose | `Write-Verbose` khi được bật |
| Debug | `Write-Debug` khi được bật |
| Information | `Write-Information`/một số thông báo host |

`Write-Host` có hành vi liên quan host/information stream tùy phiên bản PowerShell; **không nên coi nó là kênh xuất dữ liệu máy đọc**.

Nếu một script xuất JSON qua success stream, cần tránh ghi text chẩn đoán xen vào:

```powershell
Write-Verbose 'Starting sample operation'

[pscustomobject]@{
    schema_version = 1
    status = 'ok'
    count = 2
} | ConvertTo-Json -Compress
```

`Write-Verbose` chỉ đưa thông tin **không nhạy cảm**. Tuyệt đối không đặt `$env:API_TOKEN` hay raw Authorization header vào `Write-Verbose` chỉ vì verbose stream mặc định có thể bị ẩn; CI có thể bật hoặc redirect stream này.

## 27. PowerShell: tránh in toàn bộ exception, request hoặc object chưa lọc

Một script có thể vô tình xuất:

```powershell
# Ví dụ KHÔNG khuyến nghị trong hệ có dữ liệu nhạy cảm:
# Write-Verbose ($request | ConvertTo-Json -Depth 99)
# Write-Error $_
```

Lệnh debug serialize cả object có thể chứa headers, credential, request body hoặc token. Một số thông điệp exception cũng có thể nhúng URL có query string nhạy cảm.

Ưu tiên event được xây dựng từ **field an toàn**:

```powershell
try {
    $n = [int]::Parse('not-an-integer')
}
catch {
    [pscustomobject]@{
        event = 'integer_parse_failed'
        error_type = $_.Exception.GetType().Name
        stage = 'input_validation'
    } | ConvertTo-Json -Compress
}
```

Ví dụ cố ý parse sai một chuỗi thử, không gọi API. Nó ghi **loại lỗi và stage** thay vì serialize toàn bộ error record. Trong trường hợp cần thêm chi tiết, chỉ thêm **error code, operation ID và những trường đã cho phép**.

## 28. PowerShell `Start-Transcript` không phải secret-safe logging

PowerShell có cơ chế transcript giúp ghi lại hoạt động phiên trong những ngữ cảnh hỗ trợ. Tuy nhiên nội dung transcript có thể bao gồm **lệnh, output và thông tin người dùng** theo cơ chế của host/phiên bản, vì vậy:

- Không mặc định transcript đã che secrets.
- Không dùng transcript như lý do in cả `Get-ChildItem Env:` hoặc raw credentials.
- Xác định **vị trí file**, quyền ACL, retention và nơi copy.
- Không tắt audit bắt buộc của tổ chức chỉ để che một lệnh chứa password; **sửa cách chương trình nhận secret**.
- Với chính sách bắt buộc transcript, cần xác nhận cách thực hiện tác vụ nhạy cảm **không đẩy secret vào command text**.

Lệnh `Stop-Transcript` kết thúc transcript theo API nhưng không thu hồi những byte đã được lưu hoặc gửi đến nơi khác. Hệ thống logging chính sách tổ chức có thể có những bản ghi khác ngoài transcript của script.

## 29. PowerShell: logger nhận event code, không nhận secret

Ví dụ:

```powershell
function Write-SafeLog {
    param(
        [ValidateSet('INFO','WARN','ERROR')]
        [string]$Level,
        [ValidatePattern('^[a-z0-9_]+$')]
        [string]$Event,
        [int]$ExitCode = 0
    )

    $record = [pscustomobject]@{
        ts = [DateTimeOffset]::UtcNow.ToString(
            'o', [Globalization.CultureInfo]::InvariantCulture
        )
        level = $Level
        event = $Event
        exit_code = $ExitCode
    }
    $record | ConvertTo-Json -Compress -Depth 5
}

Write-SafeLog -Level INFO -Event job_started
```

Hàm này **cố tình không nhận tham số chứa thông điệp tùy ý** hoặc credential. `ValidatePattern` giới hạn event code vào tập ký tự nhỏ, giảm nguy cơ log injection ở field này.

Vì ví dụ phát log JSON trên **success output stream**, **không dùng nguyên hàm trong pipeline có stdout reserved cho dữ liệu**. Ở đó nên đưa log qua một writer/stream đã thiết kế riêng, cùng với JSON encoder và encoding phù hợp. Cần xác định rõ việc ứng dụng muốn log JSONL hay kết quả JSON trước khi chọn stream.

## 30. CMD: `@echo off` giúp giảm command echo, nhưng không mask secrets

Trong batch:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Chỉ là một biến giả, không chứa secret.
set "JOB_STAGE=validate"
1>&2 echo INFO job_started stage=validate

endlocal
exit /b 0
```

`@echo off` giúp CMD không in lại các dòng lệnh batch theo cơ chế echo thông thường. Nhưng nó **không chặn**:

- Lệnh `echo %TOKEN%` cố ý hoặc vô ý in giá trị.
- Một executable con tự in environment/arguments.
- Một wrapper hoặc CI runner ghi lệnh vào trace riêng.
- Logger đã ghi file hoặc dữ liệu đã phát qua stdout/stderr.

`setlocal` giới hạn thay đổi environment của batch, **không đảm bảo dữ liệu bên trong scope không bị log hoặc process con kế thừa**. `DisableDelayedExpansion` giúp tránh một số lỗi xử lý dấu `!`, nhưng không phải công cụ mã hóa/masking.

## 31. CMD: giữ đúng `ERRORLEVEL` và tránh log biến nhạy cảm

Trong CMD batch, sau khi chạy công cụ:

```bat
@echo off
setlocal

rem Tool thử an toàn, chỉ trả mã 7.
cmd /d /c exit /b 7
set "RC=%ERRORLEVEL%"

1>&2 echo ERROR demo_child_failed exit_code=%RC%
endlocal & exit /b %RC%
```

`set "RC=%ERRORLEVEL%"` phải chạy **ngay sau công cụ** để không bị các lệnh khác ảnh hưởng. `endlocal & exit /b %RC%` giúp truyền một **mã số đã kiểm soát** qua ranh giới scope.

Trong khối `(...)`, `%VAR%` có thể được mở rộng **khi parse cả khối**, không phản ánh các gán mới diễn ra giữa khối. Khi một script cần đọc biến thay đổi trong vòng lặp, phải hiểu delayed expansion; đừng chỉ bật `EnableDelayedExpansion` cho dữ liệu chứa `!` rồi kỳ vọng mọi giá trị được giữ nguyên.

Không ghi `echo %PASSWORD%` để debug sự tồn tại của biến. Một chuỗi có dấu `&`, `|`, `>` hoặc newline còn có thể phá cấu trúc command khi bị chèn vào code CMD.

## 32. Redirect stderr trong Bash, PowerShell, CMD phải hiểu đúng

Trong Bash và CMD, các mẫu thông dụng:

```bash
# stderr của command vào file riêng:
some_tool 2>tool-errors.log

# stdout vào file dữ liệu, stderr vào file chẩn đoán:
some_tool >tool-data.jsonl 2>tool-errors.log
```

Không chạy `some_tool` trước khi xác minh đó là executable đúng và file output đích không bị ghi đè dữ liệu cần giữ.

PowerShell có redirection theo **nhiều stream**, và cơ chế native stdout/stderr cũng phụ thuộc phiên bản PowerShell. Mẫu:

```powershell
# Chỉ minh họa đường dẫn; không chạy tool không có sẵn.
# & 'C:\Tools\trusted-tool.exe' 2> '.\tool-errors.log'
```

không tự bảo đảm `tool-errors.log` không có secret. **Redirect chỉ chuyển nơi lưu dữ liệu**, không lọc. Trên PowerShell, `2>&1` có thể nhập error stream vào success stream, làm hỏng hợp đồng JSONL; trong Bash/CMD, `2>&1` cũng nhập stderr vào stdout theo thứ tự redirect.

Nếu stdout là dữ liệu máy đọc, luôn kiểm **đúng stream nào được parser/consumer tiếp nhận** trước khi dùng các toán tử redirect.

## 33. Gọi subprocess: đừng log argv và environment nguyên vẹn

Ví dụ Python với **allowlist metadata**:

```python
import subprocess
import sys
import time

started = time.monotonic()
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(2)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

event = {
    "event": "child_finished",
    "tool": "python_demo",
    "exit_code": result.returncode,
    "elapsed_ms": round((time.monotonic() - started) * 1000),
    "stdout_bytes": len(result.stdout),
    "stderr_bytes": len(result.stderr),
}
print(event)
```

Ví dụ này tạo child Python trả mã `2`, không sửa file. Nó chỉ log **kết quả đã chọn**, không in `result.stdout`/`result.stderr` hoặc toàn bộ command line.

Giới hạn: `stdout=PIPE`, `stderr=PIPE` vẫn **thu toàn bộ output vào RAM** qua `subprocess.run`; chỉ dùng mẫu này cho công cụ có output nhỏ/được giới hạn. Nếu công cụ có thể phát rất nhiều dữ liệu, cần streaming với byte limits hoặc redirect vào nơi được bảo vệ.

Trong ứng dụng thật, `timeout=5` có thể nâng `TimeoutExpired`; phải bắt riêng và báo `TIMED_OUT`, không giả vờ nhận được `CompletedProcess`. Log không được chứa secret từ exception, object command hoặc output raw.

## 34. Giới hạn kích thước, tốc độ và cardinality của log

Không chỉ secret mới gây hại. Một vòng lặp lỗi có thể ghi hàng triệu dòng log:

- Đầy disk hoặc làm collector tăng chi phí.
- Che mất sự kiện quan trọng.
- Làm chậm tool, thay đổi thời gian chạy, dẫn tới timeout.
- Đẩy dữ liệu quá lớn vào RAM khi `capture_output=True`.
- Tạo cardinality quá cao nếu mỗi giá trị người dùng trở thành event name/metric label.

Các biện pháp thường dùng:

| Cơ chế | Mục tiêu |
| --- | --- |
| Rate limiting | Giới hạn số event cùng loại trong khoảng thời gian |
| Sampling | Lấy mẫu event lặp không quan trọng |
| Byte/line cap | Không để một event chiếm dung lượng tùy ý |
| Truncation có cờ | Báo `truncated=true`, không giả vờ dữ liệu đầy đủ |
| Deduplication | Gom nhiều lỗi giống nhau kèm số lượng |
| Bounded queue | Tránh backlog vô hạn |
| Separate audit channel | Giữ các sự kiện kiểm toán quan trọng theo chính sách |

**Cắt bớt output chưa chắc làm secret an toàn**: tiền tố token vẫn có thể nhạy cảm, và sự kiện bị cắt có thể mất escape/JSON delimiter. Nếu dữ liệu là binary hoặc Unicode, cần cắt theo **ranh giới encoding/record**, không cắt byte tùy tiện rồi coi kết quả là JSON hợp lệ.

## 35. Encoding, newline và Unicode cũng thuộc contract log

Log tự động hóa có thể qua Bash, Windows PowerShell 5.1, PowerShell 7+, CMD và native executable. Hãy quy định:

```text
encoding=UTF-8
bom=none
newline=LF
format=JSON Lines
timestamp=UTC with explicit offset
one_record_per_line=true
secret_fields=never serialized
```

Đây là **hợp đồng ví dụ** cho một pipeline máy đọc được. Khi ghi text file, các phiên bản PowerShell khác nhau có thể có mặc định encoding khác nhau; `Out-File` trong Windows PowerShell 5.1 thường liên quan UTF-16LE BOM, trong khi PowerShell mới có mặc định UTF-8 khác.

Đừng sửa encoding bằng cách thay font terminal. Một parser JSONL có thể chấp nhận UTF-8 nhưng từ chối BOM hoặc dòng INFO không phải JSON; lỗi này là vấn đề **bytes/format**, không phải màu sắc và phông chữ trên màn hình.

## 36. Log injection: newline và ký tự điều khiển có thể giả tạo sự kiện

Giả sử ứng dụng ghép input người dùng vào log:

```text
INFO login failed for user=<untrusted_input>
```

Nếu input chứa newline và đoạn `ERROR admin_action_succeeded`, một người xem log dạng text có thể bị **đánh lừa rằng có sự kiện khác đã xảy ra**.

Các ký tự đáng chú ý:

- LF/CR và tab có thể phá ranh giới record/cột.
- ANSI escape có thể đổi màu, xóa hoặc định vị lại nội dung terminal trong host hỗ trợ.
- Ký tự điều khiển/backspace có thể làm output hiện khác bytes thực.
- Unicode bidi controls có thể khiến thứ tự hiển thị gây nhầm lẫn.
- Chuỗi rất dài có thể gây tràn giao diện và bỏ qua event.

Giải pháp: dùng **serializer có quy tắc escape**, validate event identifiers, loại bỏ/biểu diễn rõ control characters ở nơi hiển thị và không đặt raw input vào field `event` hay `level`.

JSON encoder giúp escape newline/quote trong string theo chuẩn JSON, nhưng **JSON serialization không tự thực hiện phân loại dữ liệu nhạy cảm**. Một secret vẫn là secret khi được serialize đúng JSON.

## 37. CI masking giúp giảm hậu quả nhưng không phải cam kết không rò

Nhiều hệ CI có cơ chế **mask/redact những secret được khai báo** khi output xuất hiện trên log. Tuy vậy không được mặc định chúng xử lý đầy đủ:

- Token đã URL/base64-encode hoặc transform.
- Giá trị bị tách qua nhiều lần ghi vào stream.
- Chuỗi multiline hay secret bị cắt một phần.
- Secrets do tool tự lấy từ network, chưa đăng ký với CI.
- Secret trong artifact, cache, test report, crash dump hoặc file output.
- Output được copy sang dashboard ngoài CI.
- Log xuất hiện ở bước trước khi CI biết giá trị cần mask.

Chính sách đúng là **không xuất secret ngay từ ứng dụng**, dùng tính năng masking của CI như lớp phòng thủ bổ sung. Nếu runner có cờ debug/trace, cần hiểu các tùy chọn có thể mở rộng tập dữ liệu bị ghi.

Đừng thêm secret thật vào một lệnh thử để “xem CI mask được không”; dùng **giá trị giả có marker dễ phát hiện** và môi trường cô lập.

## 38. Một bước pipeline có thể làm rò dữ liệu của bước khác

Trong CI hoặc script nối lệnh:

```text
step 1: secret injected into process
step 2: wrapper invokes native tool
step 3: tool prints diagnostic
step 4: aggregator captures stdout + stderr
step 5: artifact uploader publishes logs
```

Ranh giới cần kiểm:

1. Secret đi vào **process nào**, có bị truyền thừa cho child không?
2. Tool có tự in **argv, headers, URL, environment** ở chế độ lỗi không?
3. Wrapper có bật trace/xtrace, echo, transcript không?
4. Output có qua bước `tee`/redirect/cache/artifact tự động không?
5. Collector có che trước hay sau khi **bản raw đã được lưu**?
6. Những người nào đọc được logs và artifacts?

Tính bảo mật phải xét **toàn bộ đường đi của byte**, không chỉ câu lệnh ghi log do bạn trực tiếp viết. Một ứng dụng có thể không hề gọi `print(secret)` nhưng logger của thư viện HTTP vẫn tự ghi header nhạy cảm nếu cấu hình sai.

## 39. Quyền truy cập log và retention cần được định nghĩa

Khi log được ghi file:

- Đặt file vào **thư mục được kiểm soát**, không vào nơi mọi user có quyền đọc.
- Kiểm owner và ACL/permission theo nền tảng.
- Tránh tạo file với quyền rộng rồi mới chmod/siết ACL sau khi nội dung đã ghi.
- Quy định thời hạn lưu, điều kiện xóa và cơ chế backup.
- Đảm bảo truyền log tới collector qua kênh an toàn phù hợp với hệ thống.
- Xác định log nào phục vụ audit và log nào chỉ phục vụ debug ngắn hạn.

Trên POSIX, `umask` có thể góp phần ảnh hưởng quyền file mới; trên Windows cần quản lý ACL phù hợp. **Không khẳng định một giá trị umask giải quyết được mọi quyền của log trong môi trường container, volume hoặc network share**.

Một file đã chứa secret **không trở nên an toàn chỉ vì đổi quyền sau đó**. Nếu đã được backup hoặc upload, còn cần xử lý mọi bản sao liên quan và thực hiện rotation khi thích hợp.

## 40. Rotation, xóa và quyền kiểm toán

Log rotation giúp giới hạn kích thước và tuổi thọ file, nhưng là vấn đề **khác** với che bí mật. Chính sách có thể bao gồm:

| Tình huống | Hành động |
| --- | --- |
| File log đạt ngưỡng | Rotate/rollover theo policy, không làm mất event bắt buộc |
| Dữ liệu debug quá hạn | Xóa theo retention |
| Sự kiện audit bắt buộc | Lưu đủ thời gian và chống sửa trái phép theo quy định |
| Phát hiện secret trong log | Ngăn ghi tiếp, hạn chế truy cập, đánh giá bản sao, rotate credential |
| Xóa log đã lộ | Kiểm cả collector, archive, backup, artifacts và các bản sao đã phân phối |

Việc xóa file ở nơi phát **không đảm bảo xóa tất cả bản sao trong backup, filesystem snapshots hoặc collector**. Cần quy trình sự cố và tiêu chuẩn bảo toàn chứng cứ nếu dữ liệu đã bị lộ.

## 41. Khi phát hiện secret thật trong log, xử lý ra sao?

Một quy trình tổng quát (tuân thủ chính sách của tổ chức):

1. **Ngừng nguồn phát rò rỉ**: tắt câu lệnh trace/log không an toàn hoặc cô lập job.
2. **Không chia sẻ thêm** dòng log chứa secret qua chat, issue hay ticket công khai.
3. **Thông báo đúng đầu mối an ninh** với thông tin tối thiểu, tránh copy secret.
4. **Thu hồi/rotate credential** bị ảnh hưởng bằng hệ thống quản lý secrets.
5. Kiểm khả năng truy cập hoặc sử dụng credential bất thường theo quy trình điều tra.
6. Hạn chế quyền truy cập và xử lý **logs/artifacts/backups** theo quy định retention, pháp lý và audit.
7. Sửa **đường đi phát sinh** rồi thêm test chống tái diễn.

Một giá trị secret đã phát vào log phải được coi là **có khả năng đã bị lộ**, ngay cả khi giao diện CI hiện `****`. Masking UI không chứng nhận mọi bản raw đã được loại bỏ khỏi hệ thống.

## 42. Kiểm thử khả năng che dữ liệu bằng sentinel giả

Thay vì dùng token thật, tạo một chuỗi giả không dùng để xác thực:

```text
FAKE_TOKEN_ABC_123_NOT_A_CREDENTIAL
```

Thiết kế test:

1. Đưa sentinel vào **một field được đánh dấu secret**.
2. Chạy logger với `INFO`, `DEBUG` và `ERROR` trong sandbox.
3. Gây lỗi có kiểm soát ở các nhánh spawn, timeout, nonzero và exception.
4. Thu tất cả **stdout, stderr, log file và artifact** trong môi trường test.
5. Xác nhận **không có sentinel** trong dữ liệu xuất ra.
6. Thử sentinel được URL-escaped, JSON-escaped, chứa newline và chia chunk **nếu kiến trúc có đường phát raw liên quan**.
7. Xác nhận các **field nghiệp vụ hữu ích** như event, exit code, duration vẫn được giữ.

Test không tìm thấy một sentinel **không chứng minh mọi secret đều được che**. Đây chỉ là một phần của chiến lược: allowlist dữ liệu, review đường đi, kiểm thư viện log và policy collector.

## 43. Case study: Bash `set -x` làm lộ token trên CI

**Tình huống:** script nhận `API_TOKEN` từ secret store, rồi bật `set -x` để debug một lỗi. Khi chạy command có chứa tham số token, xtrace có thể in lệnh **sau expansion** vào stderr.

**Vấn đề:** người viết tưởng rằng “tool không echo token thì an toàn”. Nhưng một lớp shell bên ngoài có thể ghi lại đối số trước khi tool chạy.

**Sửa thiết kế:**

- Không bật xtrace trong những đoạn xử lý credentials.
- Chuyển sang log **event code, stage và exit code**, không in argv raw.
- Nếu tool hỗ trợ, đưa secret qua cơ chế được thiết kế cho secrets, không qua command string.
- Kiểm cả CI runner trace và bước thu stdout/stderr.
- Nếu đã lộ token thật, thực hiện **rotation và quy trình sự cố**, không chỉ xóa một dòng log.

Đừng dùng `set +x` **sau khi** một lệnh có token đã được trace rồi tuyên bố rò rỉ đã được xử lý: thời điểm phòng ngừa phải là **trước khi shell mở rộng và in câu lệnh nhạy cảm**.

## 44. Case study: URL với access token xuất hiện trong exception

**Tình huống:** một ứng dụng gọi API bằng URL có query string `?access_token=...`. Khi kết nối thất bại, HTTP client in **full URL** trong exception, rồi wrapper gọi `Write-Error $_` hoặc `print(exc)`.

**Vấn đề:** dù developer không chủ động log token, exception của thư viện đã chứa raw input có khả năng nhạy cảm.

**Hướng sửa:**

1. Nếu API hỗ trợ, tránh đặt credential trong URL; dùng cơ chế xác thực phù hợp.
2. Không log raw exception/message khi nó có thể chứa request details.
3. Chọn mã lỗi, operation ID và HTTP status đã được phép đưa vào log.
4. Với hệ thống có nhu cầu exception detail, sanitize **trước khi phát event**, theo cấu trúc và chính sách.
5. Thêm test với URL/query string **giả** để bảo đảm không có token trong stdout/stderr/collector.

Không tạo regex chung “xóa mọi dấu hỏi trong URL” rồi xem đó là bảo đảm an toàn: URL có thể chứa userinfo, fragment, encoding khác hoặc giá trị xuất hiện bên ngoài URL.

## 45. Case study: `DEBUG=false` nhưng logger vẫn bật verbose mode

**Tình huống:** file `.env` có:

```dotenv
DEBUG=false
```

Ứng dụng Python dùng:

```python
# KHÔNG dùng để quyết định debug từ chuỗi:
# debug_enabled = bool(os.environ.get("DEBUG"))
```

Vì `"false"` là chuỗi không rỗng, biểu thức `bool("false")` là `True`. Ứng dụng bất ngờ bật logging chi tiết, có thể phát dữ liệu không nên log.

**Sửa:** parse Boolean một cách tường minh:

```python
import os

raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG must be true or false")

debug_enabled = raw == "true"
```

Dù `debug_enabled=True`, chương trình vẫn phải tuân thủ **field allowlist và không log secrets**. Tăng verbosity không được phép nới chính sách dữ liệu.

## 46. Case study: log một dòng bị chèn thành ba sự kiện

**Tình huống:** tên tài nguyên lấy từ input chứa newline:

```text
resource-name
ERROR deployment_succeeded
INFO fake_job_completed
```

Một logger dùng `printf "INFO resource=%s\n" "$name"` có thể phát ba dòng vật lý, khiến người đọc nhầm hai dòng sau thành sự kiện thật.

**Sửa:**

- Không dùng input chưa tin cậy làm event code hay level.
- Serialize text qua **JSON encoder** để newline được escape trong string của JSONL.
- Giới hạn độ dài và loại/escape control characters ở lớp hiển thị.
- Gắn event ID không thể tùy ý sửa từ input của người dùng.
- Kiểm cả CR, LF, ANSI escape, Unicode bidi controls và chuỗi rất dài.

**Lưu ý:** JSON encoder giúp giữ **ranh giới record**, không tự che dữ liệu nhạy cảm. Một trường `name` chứa email/token vẫn cần được loại bỏ hay thay bằng field khác.

## 47. Case study: công cụ con in config ra stderr khi lỗi

**Tình huống:** wrapper chạy một CLI native, redirect stdout sang JSONL và stderr vào log file. Khi lỗi, CLI in toàn bộ cấu hình gồm API key vào stderr.

Wrapper không có `echo $API_TOKEN`, nhưng secret vẫn rò qua **output của child**. Redirect stderr sang file chỉ thay **vị trí lưu secret**.

Giải pháp:

1. Kiểm tài liệu/debug flags của tool, tắt mode ghi config/headers nhạy cảm nếu có.
2. Dùng phiên bản/tool an toàn với cấu hình logging cần thiết.
3. Nếu tool không bảo đảm output sạch, không forward raw stderr đến collector rộng quyền.
4. Dùng proxy/adapter có **phân tích và chính sách lọc tại nguồn**, đồng thời hạn chế quyền xem output.
5. Nếu không thể làm sạch đáng tin, phải **đánh giá lại công cụ hoặc luồng vận hành**.

Không mặc định secret chỉ ở stdout. Trong nhiều môi trường CI, **cả stdout lẫn stderr đều được thu và hiển thị**.

## 48. Case study: đổi tên file log không xóa dấu vết credentials

**Tình huống:** một secret vô tình xuất vào `build.log`. Người vận hành đổi tên thành `build.old` hoặc xóa bản hiện tại và kết luận sự cố đã khép lại.

Thực tế có thể còn:

- CI job log theo từng step.
- Log collector và dashboard.
- Artifacts, archive, backup và snapshot.
- File được người khác tải về.
- Ticket/chat/screenshot chứa đoạn log.

**Cách xử lý:** xác định thời điểm/đường phát, ngăn rò tiếp, thu hồi/rotate credential, hạn chế quyền xem, phối hợp an ninh và xử lý toàn bộ bản sao theo policy. Không tự xóa dấu vết sự cố trái quy trình kiểm toán hoặc điều tra.

## 49. Case study: mã thoát bị logger làm mất

**Tình huống Bash:**

```bash
false
printf '%s\n' 'ERROR command_failed' >&2
rc=$?
printf 'exit_code=%s\n' "$rc" >&2
```

Ở đây `rc` có thể trở thành mã thành công của `printf`, **không còn mã của `false`**. Cùng một lỗi có thể xảy ra trong CMD với `%ERRORLEVEL%` và PowerShell khi đọc một trạng thái khác sau thao tác mới.

**Sửa Bash:**

```bash
false
rc=$?
printf 'ERROR command_failed exit_code=%s\n' "$rc" >&2
exit "$rc"
```

Đây là script minh họa kết thúc mã `1` nếu lưu đúng. Không chạy đoạn `exit` bên trong một interactive shell đang làm việc quan trọng; thử trong file/script riêng.

**Giá trị bài học:** log đủ thông tin nhưng **không thay đổi nguồn sự thật về trạng thái**. Exit code và cấu trúc xử lý lỗi quan trọng hơn một câu `ERROR` nhìn thấy trên terminal.

## 50. Checklist thiết kế logging có kiểm soát

Trước khi đưa một workflow lên CI/production, kiểm tra:

1. **Mục tiêu:** log để điều tra lỗi, audit, metric hay dữ liệu nghiệp vụ? Mỗi mục tiêu cần schema/quyền riêng.
2. **Field allowlist:** mỗi event chỉ nhận field đã được phê duyệt.
3. **Phân loại:** field nào là secret, personal, restricted metadata?
4. **Không log secret:** không in password, token, private key, cookie, Authorization header hay connection string raw.
5. **Exit status:** lưu ngay sau lệnh; phân biệt lỗi tool, timeout, cancellation và lỗi wrapper.
6. **Streams:** stdout dành cho dữ liệu máy đọc hay log? stderr đã được định nghĩa và xử lý chưa?
7. **Trace:** Bash `set -x`, PowerShell transcript, CMD echo và verbose của tool có được đánh giá không?
8. **Argument/env:** có in `"$@"`, full argv, `env`, `printenv`, `Get-ChildItem Env:` hoặc `set` không?
9. **Child inheritance:** process con chỉ nhận những secrets thực sự cần?
10. **Exceptions:** stack trace/URL/request object có thể chứa secret không?
11. **Masking:** CI masker chỉ là lớp bổ sung; dữ liệu đã encode/split có thể lọt không?
12. **Encoding:** UTF-8, BOM, newline, Unicode và JSONL escaping đã có contract?
13. **Injection:** input có CR/LF/ANSI escape/bidi và chuỗi quá dài được xử lý thế nào?
14. **Số lượng:** có byte cap, rate limit và dấu hiệu log bị cắt?
15. **Access:** ai được đọc log file, dashboard, artifact và backup?
16. **Retention:** thời hạn lưu/xóa có phù hợp với dữ liệu chứa trong log?
17. **Transport:** collector nhận log qua kênh được bảo vệ; đường đi raw có bị copy sớm?
18. **Tương quan:** run ID, stage, tool version có đủ để tra lỗi mà không cần payload gốc?
19. **Incident plan:** nếu một secret thật đã bị lộ, ai chịu trách nhiệm cô lập và rotate?
20. **Tests:** sentinel giả phải vắng mặt khỏi tất cả output ở INFO/DEBUG/ERROR và nhánh lỗi?

Đặc biệt, nếu công cụ bên thứ ba không kiểm soát được nội dung stderr, hãy coi đó là **đường phát tiềm ẩn dữ liệu nhạy cảm**, không chỉ là thông tin gỡ lỗi vô hại.

## 51. Bài tập thực hành

Các bài tập chỉ dùng **dữ liệu giả** và thư mục thử bạn sở hữu; không đưa token thật, thông tin tài khoản thật, dữ liệu khách hàng hoặc biến môi trường production vào bất kỳ output nào. Các đoạn chứa `exit` nên chạy trong **file script thử riêng**, không dán nguyên vào phiên shell quan trọng đang mở.

**Bài 1 — Hợp đồng log.** Thiết kế một log contract cho script backup: level, event, run ID, timestamp UTC, exit code, duration, kênh output và policy secret.

**Bài 2 — Phân loại.** Phân loại `exit_code`, `run_id` giả, hostname nội bộ, đường dẫn chứa tên người dùng, email, API token và count theo bốn mức dữ liệu phù hợp.

**Bài 3 — Tối thiểu hóa.** Một wrapper đang log nguyên HTTP request/response. Chuyển thành event chứa stage, status code, response size và operation ID không nhạy cảm.

**Bài 4 — Levels.** Chọn `ERROR`, `WARN`, `INFO`, `DEBUG` cho các tình huống: retry, công cụ thất bại, bắt đầu job, validation field. Vì sao không được in secret ở `DEBUG`?

**Bài 5 — JSONL.** Tạo ba JSON objects mỗi dòng một event. Vì sao việc thêm `Processing...` vào stdout có thể khiến parser JSONL hỏng?

**Bài 6 — Thời gian.** Giải thích khác biệt giữa UTC timestamp và `elapsed_ms`. Vì sao nên đo duration bằng monotonic clock?

**Bài 7 — Correlation.** Thiết kế một `run_id` giả không chứa email/session token, truyền nó qua ba process và nối log theo ID.

**Bài 8 — stdout/stderr.** Viết script Bash chỉ phát JSON lên stdout và log INFO lên stderr; kiểm output khi chạy qua pipeline consumer.

**Bài 9 — Exit status.** Sửa đoạn Bash `false; printf ...; rc=$?` để bảo toàn mã của `false`. Vì sao in log trước khi lấy `$?` là lỗi?

**Bài 10 — Masking.** Phân biệt omission, redaction, masking, hashing và rotation. Chọn cơ chế an toàn nhất khi không cần log giá trị secret.

**Bài 11 — Hash.** Vì sao hash một email hoặc chuỗi password ngắn không tự đảm bảo anonymity? Trường hợp nào cần đánh giá HMAC/tokenization thay vì hash đơn giản?

**Bài 12 — Dạng secret.** Liệt kê ít nhất sáu nguồn mà token có thể đi vào log ngoài câu `echo`: argv, exception, request URL, header, stderr của tool, CI trace…

**Bài 13 — Mask theo chuỗi.** Dùng sentinel giả `FAKE_TOKEN_ABC_123_NOT_A_CREDENTIAL`; viết hàm thay chính xác chuỗi này bằng `[REDACTED]`, rồi chỉ ra ba biến thể mà hàm có thể không bắt được.

**Bài 14 — Streaming.** Một token bị chia qua hai chunk stdout. Vì sao `chunk.replace(token, mask)` không phải redactor streaming đủ tin cậy?

**Bài 15 — Environment.** Nêu vì sao `env`, `printenv`, `Get-ChildItem Env:` và `set` không đối số đều không phù hợp để ghi vào log CI chứa secrets.

**Bài 16 — Presence check.** Viết phép kiểm chỉ báo một biến thử có tồn tại trong Bash và PowerShell mà không in value. Khi nào ngay cả trạng thái `configured` cũng nên giữ riêng?

**Bài 17 — Child environment.** Dùng Python tạo `child_env` từ allowlist các key thử và tạo child không cần secret. Vì sao truyền nguyên `os.environ` có thể làm mở rộng quyền truy cập?

**Bài 18 — argv.** Một CLI hỗ trợ cả `--password=...` và secret file/secure input. So sánh khả năng xuất hiện bí mật qua process inspection, trace và logs theo từng cách.

**Bài 19 — History.** Một người gõ token vào terminal rồi xóa dòng khỏi history. Vì sao không đủ để khẳng định bí mật chưa rò qua scrollback, session recording hoặc log?

**Bài 20 — Bash xtrace.** Dùng biến giả trong script riêng để quan sát `set -x` in lệnh ra stderr. Vì sao không dùng xtrace trong vùng xử lý credentials?

**Bài 21 — Bash logger.** Viết hàm `log_event` nhận level, event code và exit code nhưng không nhận raw string từ user. Giới hạn event code vào tập ký tự cho phép.

**Bài 22 — PowerShell streams.** Phân biệt success, error, warning, verbose, debug và information. Vì sao bật `-Verbose` không có nghĩa được phép in secret?

**Bài 23 — PowerShell transcript.** Tạo checklist bảo vệ transcript trong môi trường thử: phạm vi thu, nơi lưu, ACL, retention, các lệnh có nguy cơ chứa credentials.

**Bài 24 — PowerShell JSON.** Dùng `ConvertTo-Json` xuất object gồm timestamp UTC, event code và exit code giả. Phân biệt JSON serializer với masking dữ liệu.

**Bài 25 — CMD echo.** Giải thích `@echo off` ngăn loại output nào và không ngăn output nào. Vì sao `setlocal` không đồng nghĩa mã hóa hoặc bảo vệ giá trị secret?

**Bài 26 — CMD ERRORLEVEL.** Chạy `cmd /d /c exit /b 7` trong batch thử, lưu `%ERRORLEVEL%` ngay sau lệnh, in event ERROR và trả `7` qua `endlocal & exit /b %RC%`.

**Bài 27 — Redirect.** So sánh `some_tool >data.jsonl 2>error.log` với `some_tool 2>&1 | consumer`. Khi stdout dành riêng JSONL, cách nào giữ được format? Cách nào vẫn cần kiểm secrets?

**Bài 28 — Python subprocess.** Tạo một Python child tự thoát mã `2`, log `elapsed_ms` và byte count của stdout/stderr, nhưng không in raw output hoặc argv.

**Bài 29 — Byte limits.** Một tool ghi 300 MB stderr trong một phút. Vì sao chỉ dùng `timeout=60` chưa hạn chế RAM/disk/log collector?

**Bài 30 — Log injection.** Dùng input giả chứa LF và chuỗi `ERROR fake_success`. So sánh log ghép bằng chuỗi với JSON serializer và nhận diện giới hạn của serializer.

**Bài 31 — CI masking.** Dùng sentinel giả trong một job sandbox để kiểm các biến thể raw, URL-escaped, JSON-escaped và dữ liệu bị chia chunk. Vì sao một test PASS không chứng minh mọi secret đã được bảo vệ?

**Bài 32 — Incident response.** Mô tả những bước cần thực hiện khi token thật bị in vào log: ngăn nguồn rò, báo cáo, rotate, rà logs/artifacts/backups và thêm regression tests. Không tái đăng secret trong bài làm.

**Bài 33 — Retention.** Xác định chính sách giữ log debug khác audit log như thế nào; ai được xem, khi nào rotate/xóa và điều gì xảy ra với backup.

**Bài 34 — Case study.** Một tool ném exception có URL gồm query token và wrapper log `str(exc)`. Đề xuất event schema thay thế và bộ kiểm thử negative.

**Bài 35 — Thiết kế tổng hợp.** Xây workflow mẫu gọi tool ngoài có input từ config/CI, log JSONL UTF-8, exit status và timeout rõ, không xuất raw argv/env/headers, có byte limits, quyền đọc log tối thiểu, retention, secret rotation plan và test sentinel. Thử success, nonzero, cancel, lỗi parse, stdout chứa dòng lạ, secret xuất từ stderr child, log injection và xtrace vô tình bật. Chỉ dùng dữ liệu giả.

## 52. Ghi nhớ

- **Log là sản phẩm đầu ra có hợp đồng và quyền truy cập riêng**, không phải nơi chép lại mọi thứ chương trình nhìn thấy.
- **Không phát secret ngay từ nguồn** là ưu tiên cao nhất. Masking/redaction chỉ là lớp phòng thủ bổ sung, không cam kết che mọi biến thể hoặc thu hồi dữ liệu đã gửi.
- **Phân loại từng field**: event, status, count, duration thường hữu ích; password, token, private key, cookie, Authorization header và raw payload không được log.
- **Tách stdout dữ liệu máy đọc với stderr diagnostic**, nhưng **stderr không tự an toàn**. Cả hai có thể bị CI và collectors thu lại.
- **Không bật xtrace/verbose/transcript thiếu kiểm soát** quanh credentials. Bash `set -x` có thể in lệnh sau expansion; CMD `@echo off` không chặn mọi output; PowerShell streams không thay chính sách dữ liệu.
- **Không dump toàn bộ environment hay argv**, vì secret có thể lan sang process con, history, process inspection, CI logs hoặc crash reports.
- **Giữ đúng mã thoát ngay sau công cụ chính** trước khi logger thay đổi trạng thái shell. Log dòng `ERROR` không thay thế exit status.
- **Dùng structured logger/JSON serializer**, UTF-8, timestamp có offset/UTC, event code và correlation ID không nhạy cảm để chẩn đoán mà không cần payload gốc.
- **Kiểm soát log injection** với CR/LF, ANSI escape, Unicode control và dữ liệu quá dài; serializer giúp escape cú pháp nhưng không tự phát hiện secret.
- **Thiết kế giới hạn byte, tốc độ log và khả năng truncate**, tránh OOM, đầy disk và che khuất sự kiện quan trọng.
- **Áp dụng quyền truy cập, retention, rotation và bảo vệ transport**, kể cả ở artifacts, collectors, backups, không chỉ file log tại nguồn.
- **Nếu secret thật đã bị lộ, phải xử lý sự cố và rotate/revoke khi phù hợp**. Đổi tên hoặc xóa một bản log không bảo đảm xóa mọi bản sao.
- **Kiểm thử bằng sentinel giả và kiểm tất cả kênh output** ở các trường hợp success, failure, timeout, cancellation, xtrace, lỗi của child và encoding khác nhau.

**Ghi log có kiểm soát và che thông tin bí mật** là cân bằng giữa khả năng điều tra và mức độ lộ dữ liệu. Một workflow tự động hóa đáng tin phải trả lời được **đã làm gì, ở bước nào, kéo dài bao lâu và kết thúc ra sao**, mà không buộc người xem log nhận cả **quyền đọc credentials hoặc dữ liệu nhạy cảm của tiến trình**.
