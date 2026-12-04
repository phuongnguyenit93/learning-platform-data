# Truy vết script và kiểm soát dữ liệu bị lộ qua trace

## 1. Một trace hữu ích cũng có thể là một bản sao dữ liệu nhạy cảm

Khi một automation chạy sai, ta thường bật chế độ in từng lệnh, lưu transcript hoặc thu toàn bộ stdout/stderr. Hành động này giúp nhìn thấy nhánh điều kiện, tham số, lỗi và vị trí hỏng. Nhưng một lệnh có thể mang theo **token, mật khẩu, đường dẫn riêng tư, dữ liệu khách hàng** hoặc nội dung môi trường.

Ví dụ tình huống:

```text
Dự kiến:
  Script kết nối API và ghi lại status code.

Thực tế khi bật trace toàn phần:
  Log ghi cả command line đã chứa Authorization token.
  Log được đưa lên CI artifact có quyền đọc rộng hơn secret store.
  Script hoàn thành, nhưng dữ liệu nhạy cảm tồn tại thêm trong log.
```

Vấn đề ở đây không chỉ là script chạy được hay không: **trace là một luồng xuất dữ liệu khác**, cần chính sách bảo vệ riêng.

Bài **“Truy vết script và kiểm soát dữ liệu bị lộ qua trace”** thuộc chương **Chẩn đoán** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module tập trung vào shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, Bash và PowerShell để viết automation an toàn, dễ kiểm chứng. Bài này nối các kỹ năng ấy với việc **chẩn đoán có chọn lọc, không để công cụ debug trở thành kênh rò rỉ**.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trace**, **debug log**, **structured event**, **transcript**, **audit record** và nội dung stdout/stderr.
2. Xác định lớp nào tạo trace: shell, runtime, native executable, CI runner, process supervisor hay log collector.
3. Giải thích hoạt động và giới hạn của Bash `set -x`/`bash -x`, `PS4` và `BASH_XTRACEFD`.
4. Dùng trace theo **phạm vi nhỏ nhất**, giữ nguyên exit status và dọn trạng thái debug.
5. Hiểu PowerShell `Set-PSDebug`, `Write-Debug`, `Trace-Command`, `Start-Transcript` và các rủi ro log.
6. Nhận ra CMD `echo on`, command-line history và batch arguments cũng có thể lộ giá trị.
7. Tách **biến/đối số chứa bí mật** khỏi metadata chẩn đoán an toàn.
8. Hiểu tại sao masking/redaction đơn giản không bảo đảm xóa mọi biến thể của secret.
9. Áp dụng log access, retention, rotation, encryption, consent và quy trình ứng phó khi phát hiện rò rỉ.
10. Thiết kế thử nghiệm debug với dữ liệu giả, kiểm tra output/exit code mà không cần bật trace toàn phần.

## 3. Cần phân biệt những loại dấu vết nào?

| Loại bằng chứng | Ai tạo? | Nội dung có thể xuất hiện |
|---|---|---|
| Shell execution trace | Bash `xtrace`, POSIX shell `-x`, CMD echo | Lệnh đã mở rộng biến, path, arguments |
| Debug messages | `Write-Debug`, logger của app | Thông điệp do người lập trình chọn |
| Transcript | PowerShell `Start-Transcript` | Lệnh và output hiển thị trong phiên, tùy host/version |
| stdout data | Application/script | Kết quả JSON/CSV/text, đôi khi cả thông tin riêng |
| stderr diagnostics | Shell/native tool | Lỗi, stack trace, arguments, path, config snippets |
| Audit record | OS/server/audit provider | Actor, event, thời gian, đối tượng, kết quả |
| CI job log | Runner/orchestrator | Command wrappers, output, debug annotations |
| Crash/core dump | Runtime/OS | Bộ nhớ process và potentially secrets |
| Process metadata | OS/process monitor | Command line, environment hoặc handles tùy quyền |
| Artifact/log archive | CI/observability backend | Các bản sao có retention và quyền truy cập riêng |

**Một chương trình không in secret lên stdout vẫn có thể làm secret xuất hiện qua shell trace hoặc log collector.** Đừng coi stderr là vùng “chỉ admin nhìn được”; nhiều CI pipelines công khai cả stdout và stderr trong cùng giao diện.

## 4. Luồng dữ liệu chẩn đoán đi qua nhiều điểm

```mermaid
flowchart TD
  A["Script + dữ liệu đầu vào"] --> B["Shell/runtime"]
  B --> C["stdout và stderr"]
  B --> D["Xtrace/debug/transcript"]
  C --> E["Terminal/runner"]
  D --> E
  E --> F["Job log/collector"]
  F --> G["Artifact/backup/search index"]
  G --> H["Người dùng và hệ thống có quyền đọc"]
```

Bảo vệ secret trong `env` hoặc secret manager chỉ là **điểm bắt đầu**. Khi một lệnh mở rộng secret vào arguments, trace có thể in nó. Khi collector nhận bytes đó, dữ liệu đã rời khỏi vùng kiểm soát ban đầu và có thể được nhân bản.

Vì vậy **ngăn phát sinh** dữ liệu nhạy cảm trong trace thường mạnh hơn “ghi tất cả rồi xóa bằng regex”.

## 5. Phân loại thông tin trước khi bật debug

Một chính sách thực tế có thể chia nội dung:

| Cấp | Ví dụ | Chính sách logging gợi ý |
|---|---|---|
| Thường công khai | Tên bước, trạng thái, mã lỗi không nhạy cảm | Có thể ghi theo nhu cầu |
| Nội bộ | Tên job, phiên bản tool, thời lượng, logical step ID | Chỉ người được phân quyền |
| Nhạy cảm | User path, email, IP riêng, tên dataset, request ID liên kết danh tính | Giảm chi tiết, giới hạn truy cập |
| Secret | Password, API token, private key, cookies, session keys | **Không ghi giá trị** |
| Dữ liệu được bảo vệ | Hồ sơ cá nhân, dữ liệu khách hàng, bản ghi hệ thống sản xuất | Chỉ ghi metadata tối thiểu theo policy |

Độ nhạy phụ thuộc ngữ cảnh: một URL có query string chứa `access_token` khác URL chỉ chứa một public endpoint. Một ID không hiển thị tên người vẫn có thể liên kết tới dữ liệu cá nhân. Trong support logs, chỉ thu phần cần để trả lời **câu hỏi chẩn đoán cụ thể**.

## 6. Trước khi trace: đặt câu hỏi điều tra

Đừng bắt đầu bằng “bật hết logging”. Hãy xác định:

1. **Triệu chứng:** script không chạy, exit nonzero, sai dữ liệu hay treo?
2. **Tầng lỗi:** shell parser, expansion, path, executable lookup, runtime, network, permission hay job scheduler?
3. **Khoảng thời gian:** lỗi ở bước nào, có thể tái hiện bằng test input không?
4. **Bằng chứng ít nhất:** exit code, thời lượng, step ID, hash/schema hoặc dòng lỗi đã lọc?
5. **Dữ liệu có thể bị lộ:** args, env, file content, secrets, khách hàng, filesystem paths?
6. **Người xem log:** developer, CI operator, vendor support hay public?
7. **Kế hoạch tắt debug:** ai bật, khi nào tắt, xóa log ở đâu?

Một test dùng input giả và **in số lượng arguments thay vì giá trị** có thể đủ chẩn đoán word splitting mà không cần in token.

## 7. Bốn nguyên tắc truy vết có kiểm soát

- **Minimize:** chỉ thu event/field cần cho giả thuyết hiện tại.
- **Scope:** bật trace trong đoạn code nhỏ nhất và tắt ngay sau đó.
- **Separate:** stdout dữ liệu, stderr diagnostic, secret storage và trace file có phân quyền tách biệt.
- **Dispose:** định thời điểm hết hạn, hạn chế chia sẻ, xóa theo quy trình và xử lý rò rỉ nếu đã ghi secret.

Không bật trace production vĩnh viễn chỉ để xử lý một lỗi tạm thời. Nếu không thể bảo đảm trace không in secret, **không bật xtrace cho vùng đó**; dùng event logs có cấu trúc hoặc chẩn đoán ở tầng thấp hơn với dữ liệu giả.

## 8. Trước trace, thu metadata không nhạy cảm

Có thể bắt đầu với metadata do script chủ động lựa chọn:

```text
event=job_step
job_id=run-illustrative-01
step=validate_config
status=failed
exit_code=2
duration_ms=148
configuration_source=managed-config
credential_source=secret-manager
```

Các giá trị ở trên là **minh họa**, không phải log thật. Không ghi `CONFIG_TOKEN=...`, toàn bộ config hay mọi environment variables vào file chẩn đoán.

Đối với path nội bộ, chỉ log đường dẫn nếu thật sự cần và access policy cho phép. Khi cần so sánh cùng một file qua nhiều bước, có thể dùng một **ID nội bộ** thay vì path chứa tên tài khoản.

## 9. Exit status là chứng cứ mạnh nhưng chưa đầy đủ

Một lệnh trả nonzero cho biết **một dạng thất bại** theo contract của chính tool. Exit code 0 cũng chưa bảo đảm artifact đúng.

Trong Bash:

```bash
# Cấu trúc minh họa; không gọi tool thật:
# if /trusted/tool --check; then
#     printf 'step=check status=ok\n' >&2
# else
#     rc=$?
#     printf 'step=check status=failed exit=%s\n' "$rc" >&2
#     exit "$rc"
# fi
```

Trong PowerShell, dùng `$LASTEXITCODE` để chụp numeric status của native command **ngay sau invocation**. Với cmdlets, xem error records/`$?` theo ngữ nghĩa PowerShell, không thay thế tùy tiện bằng kết quả Bash.

Ghi **trạng thái** là cách ít rủi ro hơn việc in mọi arguments. Nhưng nếu một mã lỗi đi kèm đoạn stderr chứa token, log vẫn cần xem xét.

## 10. Không cần xtrace để phân biệt bước nào thất bại

Tạo checkpoints có ý nghĩa:

```bash
printf 'step=prepare state=begin\n' >&2
# Chạy công việc chuẩn bị trong module thật.
printf 'step=prepare state=complete\n' >&2

printf 'step=verify state=begin\n' >&2
# Chạy bước kiểm tra trong module thật.
printf 'step=verify state=complete\n' >&2
```

Các dòng checkpoint không chứa secret, không mở rộng input nhạy cảm, và giúp giới hạn vùng cần điều tra. Trong CI, những event này có thể được index mà không cần lưu source command.

Cần nhớ: stdout thường là **kênh dữ liệu**, stderr thường dùng cho diagnostic, nhưng cả hai có thể được capture và lưu. Một pipeline `script > result.json 2> debug.log` chỉ tách **hai file**, không tự kiểm soát quyền đọc, quyền chia sẻ hoặc retention.

## 11. Trace khác command history

Shell history có thể lưu **lệnh người dùng đã nhập**; xtrace có thể ghi **lệnh sau expansion**. Hai bản có nguy cơ khác nhau.

Ví dụ người dùng gõ câu lệnh tham chiếu một biến môi trường chứa secret. History có thể chỉ lưu **tên biến**, trong khi xtrace có thể in **giá trị đã mở rộng**. Ngược lại, nếu người dùng nhập secret trực tiếp trong command line, history có thể lưu raw secret ngay cả khi xtrace chưa bật.

Không coi việc `history -c` hoặc tắt xtrace là đã xóa toàn bộ dấu vết ở terminal, process metadata, CI console, remote server logs và backup. Quy trình bảo mật phải xem xét nhiều nguồn.

## 12. Trace không phải audit log đáng tin cậy mặc định

Xtrace có thể bị tắt/chuyển hướng bởi chính script; một command gọi qua binary khác hoặc subprocess có thể không được in đầy đủ. Nó cũng không có identity attribution, integrity, timestamp chính xác hoặc retention chống chỉnh sửa theo mặc định.

Nếu tổ chức cần **audit bắt buộc**, dùng hệ audit/logging chính thức với identity, clock, access và integrity policy tương ứng. Xtrace hữu ích để debug **dòng thực thi** nhưng không nên được coi là bản ghi pháp lý/toàn vẹn của mọi hành động đã xảy ra.

## 13. Lưu log tại đâu ảnh hưởng đến an toàn

Cùng một trace có thể trải qua nhiều nơi:

```text
Terminal buffer
  → CI step log
  → Centralized log collector
  → Support ticket attachment
  → Downloaded diagnostic archive
  → Local backup or synced folder
```

Một file được tạo mode `0600` trên runner không có nghĩa nội dung giữ giới hạn ấy sau khi upload. Cần kiểm tra **ACL cả đường đi**, thời hạn giữ, encryption at rest/in transit, regional policy khi có và người có thể truy cập.

Không in đường dẫn bí mật để hướng dẫn đồng nghiệp mở log; thay vào đó tạo báo cáo đã lọc dữ liệu và chỉ chia sẻ qua kênh có quyền.

## 14. Quy trình quyết định có bật trace hay không

```mermaid
flowchart TD
  A["Có lỗi cần chẩn đoán"] --> B{"Metadata/exit code đủ chưa?"}
  B -->|"Đủ"| C["Không bật full trace"]
  B -->|"Chưa"| D{"Có secret/PII trong vùng định trace?"}
  D -->|"Có"| E["Thêm structured events hoặc test với dữ liệu giả"]
  D -->|"Không xác định"| F["Xác minh data flow trước"]
  D -->|"Không"| G["Bật trace phạm vi nhỏ, quyền hạn chế"]
  E --> H["Kiểm tra lại giả thuyết"]
  G --> H
  F --> E
  H --> I["Tắt trace, rà soát log, lưu/xóa theo policy"]
```

**Nếu không biết script có thể in gì sau expansion, hãy mặc định không bật xtrace toàn cục.** Phương án thay thế nên bảo toàn bằng chứng tối thiểu để debug mà không hy sinh bảo mật.

## 15. Bash `set -x` làm gì?

Trong Bash, tùy chọn `xtrace` (`set -x` hoặc `set -o xtrace`) yêu cầu shell in **dấu vết của những command nó chuẩn bị thực thi**, thường sau các bước expansion, với tiền tố từ `PS4`. Ví dụ trên dữ liệu giả:

```bash
(
  value='demo text'
  set -x
  printf 'value length=%s\n' "${#value}"
  set +x
)
```

Bash có thể in các dòng tương tự `+ printf 'value length=%s\n' 9` lên **stderr**; stdout vẫn là `value length=9`. Dạng quote và cách hiển thị có thể khác giữa phiên bản.

`set -x` **không phải bản ghi bytes gốc của mọi argv**: nó là định dạng chẩn đoán do shell tạo, có thể diễn giải lại quotes, thay giá trị biến bằng kết quả expansion và thiếu thông tin về xử lý nội bộ của chương trình native. Khi cần biết argv thực, dùng chương trình con kiểm tra argv ở phía đích.

## 16. Vì sao xtrace sau expansion có thể lộ bí mật?

Xét một lệnh chỉ minh họa, **không thực thi**:

```bash
# GIẢ SỬ TOKEN được nạp từ secret store:
# set -x
# /trusted/tool --authorization "$TOKEN"
# set +x
```

Mặc dù source code chỉ chứa `"$TOKEN"`, xtrace có thể in **giá trị mở rộng** trong command hiển thị. Dấu nháy đúng giúp giữ ranh giới đối số, nhưng không ngăn giá trị bị đưa vào trace.

Thực tế ngay cả khi **không bật xtrace**, secret đặt trong command-line arguments có thể lộ qua process metadata, tool logs hoặc crash reports tùy hệ. Tránh truyền bí mật dưới dạng CLI argument nếu API hỗ trợ secret store, stdin, protected file handle hoặc channel an toàn hơn.

## 17. `set +x` chỉ ngăn trace sau thời điểm tắt

Bash:

```bash
(
  set -x
  printf 'diagnostic stage=prepare\n'
  set +x
  # Không tạo và không in secret trong ví dụ này.
  printf 'diagnostic stage=private-operation-complete\n' >&2
)
```

Dòng `set +x` bản thân nó có thể xuất hiện trong trace trước khi option tắt. Những command **đã chạy** trước lúc tắt vẫn có thể ở terminal/log collector và không thể “thu hồi” chỉ bằng `set +x`.

Cách tốt hơn là **không bao giờ bật xtrace ở đoạn có secret**; chỉ bật cho code chẩn đoán đã được rà soát trước, trong một subshell/function tách biệt. Không chèn `set +x` sau command nhạy cảm rồi khẳng định giá trị chưa bị ghi ra.

## 18. `bash -x script.sh` kích hoạt trace từ đầu script

Một launcher có thể gọi:

```text
bash -x deploy.sh
```

Khi đó trace có thể được kích hoạt **ngay từ những dòng đầu** trước khi script tự tắt nó. Các bước như đọc config, tạo credentials, khởi tạo environment hoặc debug startup đều có thể xuất hiện nếu đã được shell thực thi khi xtrace bật.

Tương tự, tùy chọn shell được truyền qua cơ chế môi trường/launcher trong những trường hợp đặc thù có thể khiến debug hoạt động ngoài dự định. Khi ứng phó sự cố production, **không tự thay command chạy thành `bash -x`** chỉ vì một job thất bại.

Kiểm tra từ launcher/CI/job definition **chế độ debug đang bật ở đâu** trước khi tin rằng một `set +x` bên trong script bảo vệ mọi bước.

## 19. `PS4` là tiền tố trace, không là bộ lọc secret

Bash dùng `PS4` làm tiền tố cho các dòng xtrace; mặc định thường liên quan dấu `+`. Người lập trình có thể cấu hình:

```bash
(
  PS4='+line=${LINENO}: '
  set -x
  printf 'safe checkpoint\n'
  set +x
)
```

Bash đánh giá một số expansions trong `PS4` khi in trace; nếu giá trị chứa **command substitution**, nội dung đó có thể được thực thi trong quá trình tracing. Không nhận `PS4` từ dữ liệu không tin cậy và không đặt secret/path riêng vào prefix.

Gắn timestamp, script path hoặc function name vào `PS4` có thể tăng khả năng chẩn đoán nhưng cũng làm lộ **location và metadata**. Để truyền log qua hệ thống tập trung, ưu tiên event fields đã được kiểm soát thay vì mở rộng tiền tố trace tùy ý.

## 20. Subshell giới hạn ảnh hưởng của tùy chọn xtrace lên caller

Mẫu có phạm vi nhỏ:

```bash
printf 'parent stage=before\n'
(
  set -x
  count=3
  printf 'safe count=%s\n' "$count"
  set +x
)
printf 'parent stage=after\n'
```

Ở đây `set -x` được bật trong subshell `(...)`, không làm thay đổi trạng thái xtrace của **parent** sau khi subshell kết thúc. Đó là cách giảm rủi ro quên tắt debug trong phiên tương tác.

Tuy vậy child process và mọi command chạy **bên trong** subshell vẫn có thể gây lộ dữ liệu qua xtrace. Scope nhỏ không thay việc phân loại nội dung trước khi bật.

## 21. Bash `BASH_XTRACEFD` tách trace sang file descriptor khác stderr

Bash hỗ trợ `BASH_XTRACEFD` để gửi dấu vết xtrace tới file descriptor đã mở, thay vì stderr mặc định. Dùng tính năng này chỉ khi cần tách luồng chẩn đoán có ACL riêng và chấp nhận dependency vào Bash:

```bash
# CẤU TRÚC MINH HỌA cho một script Bash riêng:
# umask 077
# trace_file="$(mktemp)" || exit 1
# exec 3> "$trace_file"
# BASH_XTRACEFD=3
# set -x
# printf 'safe sample only\n'
# set +x
# unset BASH_XTRACEFD   # Bash có thể đóng descriptor liên kết
# rm -f -- "$trace_file"
```

**Không coi redirect sang file là redaction.** Những secrets nếu xuất hiện trong xtrace vẫn ở file ấy, và khi upload thành artifact sẽ nằm trong hệ thống mới.

Lưu ý đặc biệt: tài liệu Bash cảnh báo khi đặt `BASH_XTRACEFD=2` rồi **unset** biến, stderr fd 2 có thể bị đóng. Không dùng descriptor stderr trực tiếp làm cách “trả về default” một cách tùy tiện; thiết kế vòng đời descriptor có kiểm chứng.

## 22. Quyền file trace cần được đặt từ lúc tạo, không sửa sau

Mẫu không an toàn:

```bash
# KHÔNG DÙNG: mở file trước, cấp quyền hạn chế sau
# bash -x job.sh 2> /tmp/trace.log
# chmod 600 /tmp/trace.log
```

Nếu file đã tồn tại hoặc directory chung bị thao túng, shell redirection có thể truncate file, theo symlink hoặc để lộ bytes trước khi `chmod`. Tên cố định `/tmp/trace.log` còn gây đụng độ giữa jobs.

Nếu thật sự phải giữ file trace, cần:

1. Root directory do job/administrator kiểm soát.
2. API tạo tệp mới độc quyền với mode/ACL hạn chế.
3. Log collection theo access policy; không cho public artifact upload mặc định.
4. Định thời gian giữ và xóa; kiểm tra leftovers khi job bị kill.
5. Xóa/rotate theo ownership, không `rm -rf` một directory chung.

Trong nhiều sự cố, **không lưu xtrace là lựa chọn tốt hơn** việc tạo file trace phải quản lý lâu dài.

## 23. `BASH_XTRACEFD`, stderr và stdout vẫn là ba kênh cần phân biệt

Ví dụ về ý nghĩa:

```text
stdout  → application result; có thể là JSON/CSV
stderr  → cảnh báo, lỗi của command/child
xtrace  → diagnostic do Bash tạo, mặc định thường nằm trên stderr
```

Khi chuyển xtrace sang descriptor riêng, **stderr của child không tự được chuyển theo**. Một tool native vẫn có thể in password, request URL hoặc config lên stderr của chính nó. Việc lọc xtrace không đồng nghĩa lọc stderr.

Một số hệ thống CI gộp stdout và stderr vào cùng job log, khiến việc redirect hai streams tại một đoạn chỉ thay nơi ghi **ở bước đó**, không bảo đảm mọi downstream collector đều tách.

## 24. `set -v` (verbose) khác `set -x` (xtrace)

Trong Bash:

- `set -v` có thể in **các dòng input của shell khi đọc**.
- `set -x` in dấu vết command sau expansion ở những điểm thực thi được trace.

Một literal secret có sẵn trong **source text** có thể bị lộ qua verbose; secret đến từ biến/command substitution có thể lộ qua xtrace. Không đổi `-x` thành `-v` rồi coi là chế độ “an toàn hơn” cho vùng có secret.

Ví dụ minh họa, không bật với source nhạy cảm:

```bash
(
  set -v
  printf 'verbose demo\n'
  set +v
)
```

Mức độ in và thứ tự giữa verbose, xtrace, traps và child process phụ thuộc shell/version. Chỉ dùng hai modes này trên **dữ liệu giả hoặc đoạn code đã review**.

## 25. `trap DEBUG` có thể tạo một kênh rò rỉ khác

Bash có `DEBUG` trap có thể chạy trước những command nhất định. Nếu trap tự ghi `BASH_COMMAND` hoặc environment, log có thể chứa command text/path/secret.

```bash
# KHÔNG dùng với dữ liệu nhạy cảm:
# trap 'printf "about-to-run: %s\n" "$BASH_COMMAND" >&2' DEBUG
```

`BASH_COMMAND` không phải một cơ chế tự động redaction và không giống mọi argv đã được native program nhận. Các option liên quan function/subshell inheritance có thể thay phạm vi DEBUG trap.

Đừng sử dụng `trap DEBUG` như bộ ghi “mọi hành động tuyệt đối” cho audit. Nếu phải dùng, giới hạn phạm vi và không chèn input chưa được kiểm soát vào lệnh logging.

## 26. `set -e`/`pipefail` và `set -x` giải quyết các việc khác nhau

- `set -e` (errexit) chi phối một số tình huống shell exit khi command fail, nhưng **có nhiều ngoại lệ ngữ cảnh**.
- `set -o pipefail` thay cách chọn pipeline status ở Bash và những shell hỗ trợ.
- `set -x` chỉ thêm trace; **không bảo đảm script dừng khi lỗi hoặc in đủ mọi nguyên nhân**.

Nếu một lệnh trong pipeline fail, xtrace có thể cho thấy các commands đã chạy nhưng không tự bảo đảm stage nào là nguồn lỗi. Với Bash, có thể cần chụp `PIPESTATUS` ngay sau pipeline và lưu **mã lỗi từng stage**, không in dữ liệu đầu vào của pipeline.

Lưu ý tính di động: `pipefail` không có trong mọi POSIX `/bin/sh` theo contract truyền thống. Chọn interpreter và flags phù hợp với yêu cầu script.

## 27. Quoting đúng chưa chắc tránh trace leak

Một lệnh dùng `"$secret"` thay vì `$secret` là đúng để giữ ranh giới đối số trong Bash. Nhưng khi xtrace bật, shell có thể in giá trị sau expansion trong dấu vết.

Tương tự `printf '%q'` giúp Bash hiển thị chuỗi theo dạng escape trong vài ngữ cảnh debug, **không phải redaction**: người xem có thể giải mã để thu lại dữ liệu.

**Không “băm” secret bằng một hash không có khóa rồi in vô hạn** nếu secret có entropy thấp hoặc có thể bị brute force. Nếu cần tương quan sự kiện, dùng một ID đã được phê duyệt hoặc HMAC/truncated identifier với key management phù hợp, không biến secret thành log ở định dạng khác.

## 28. Command substitution và parameter expansion có thể mang dữ liệu nhạy cảm

Trong Bash, dấu vết có thể chứa values thu được từ:

- `"$VAR"`: môi trường hoặc biến shell.
- `"$(command)"`: output command substitution.
- `"${array[@]}"`: nhiều giá trị trong mảng.
- `"${config:-default}"`: giá trị mặc định hoặc giá trị có thật.
- File path/URL do command tạo ra sau expansion.

Một “debug command” in `env`, `set`, `declare -p` hoặc serialized config là cách thu rất nhiều thông tin không cần thiết. Những lệnh này có thể bị chạy bởi xtrace/verbose wrappers hoặc error traps, làm tăng diện tích bị lộ.

Nếu chỉ cần biết biến required có được đặt hay không, hãy kiểm tra **presence/validity** và log tên khóa, không log giá trị.

## 29. Kiểm tra biến có hay không mà không in giá trị

Bash:

```bash
if [[ -n "${CONFIG_FILE-}" ]]; then
  printf 'config_source=explicit status=provided\n' >&2
else
  printf 'config_source=explicit status=missing\n' >&2
fi
```

Đoạn này **không bật xtrace**. Nó chỉ ghi trạng thái `provided/missing`, không đưa value của `CONFIG_FILE` vào log.

Tuy nhiên nếu xtrace đã được bật **từ caller**, command điều kiện vẫn có thể xuất hiện với giá trị được mở rộng. Vì thế không thể chỉ viết một kiểm tra “không printf secret” mà bỏ qua debug mode ở tầng launcher. Với script nhạy cảm, cần preflight/launcher bảo đảm không bật trace trên đường dữ liệu này, hoặc thiết kế đánh giá ở process không dùng trace.

## 30. PowerShell có nhiều cơ chế chẩn đoán khác nhau

Không có một nút “debug” duy nhất cho mọi tầng PowerShell:

| Cơ chế | Mục đích | Nguy cơ chính |
|---|---|---|
| `Set-PSDebug -Trace` | Truy vết script execution | In dòng lệnh, giá trị/assignment theo chế độ |
| `Write-Debug` | Thông điệp debug do script chủ động tạo | Người lập trình vô tình đưa secret vào message |
| `Write-Verbose` | Giải thích tiến trình xử lý | Có thể in option, path, config |
| `Trace-Command` | Trace internals như parameter binding | Giá trị tham số bị ghi trong trace |
| `Start-Transcript` | Ghi phiên tương tác và hiển thị | Commands/output/host data vào file |
| `$Error` và ErrorRecord | Điều tra lỗi của PowerShell | Thông tin invocation, values, stack |
| Native stdout/stderr | Kết quả và lỗi của executable khác | Application tự log credentials/request |
| Host-level logging | Script block/module/transcription logging do chính sách | Có thể ghi nội dung ngoài tầm kiểm soát script |

Windows PowerShell 5.1 và PowerShell 7+ có khác nhau về host, cmdlet features, encoding và native argument handling. **Không coi một cơ chế đang tắt nghĩa là các nguồn log còn lại cũng tắt.**

## 31. PowerShell `Set-PSDebug -Trace`: quan sát dòng thực thi

Ví dụ có thể chạy trong **một PowerShell process thử nghiệm riêng**, dùng dữ liệu giả:

```powershell
Set-PSDebug -Trace 1
try {
    $count = 2
    Write-Output "safe count=$count"
}
finally {
    Set-PSDebug -Off
}
```

Chế độ `-Trace 1` được sử dụng để theo dõi thực thi các lệnh; `-Trace 2` cung cấp thêm mức chi tiết về assignment/tracing theo chức năng phiên bản. Không bật hai chế độ này cho script đang xử lý secrets chưa được rà.

`Set-PSDebug -Off` thay đổi debug/trace settings của phiên. Nếu áp dụng vào một **phiên tương tác đang có cấu hình khác**, thao tác này có thể không khôi phục toàn bộ trạng thái ban đầu; sử dụng một process riêng cho lab và giữ cấu hình debug có chủ đích.

## 32. Vì sao PowerShell trace có thể lộ cả giá trị biến?

Ngay cả lệnh chỉ dùng một biến:

```powershell
# MẪU PHÂN TÍCH, KHÔNG CHẠY VỚI CREDENTIALS:
# Set-PSDebug -Trace 2
# $authorization = Get-SecretFromTrustedStore
# Invoke-SomeNativeTool -Token $authorization
```

cũng có thể khiến trace/parameter-binding hoặc error output chứa những **values không định in**. Mức độ cụ thể phụ thuộc PowerShell/host/script mode và module/executable.

Điểm bảo mật phải giữ: **đừng để secret trở thành một part của text command có thể bị ghi**. Với `PSCredential` hay `SecureString`, việc in đối tượng thường không xuất password như plaintext theo cách thông thường, nhưng không thể từ đó kết luận toàn bộ script/native CLI và debug subsystems đều không thể làm rò credential.

## 33. `Write-Debug` tốt hơn global trace khi chỉ cần checkpoints

Trong PowerShell:

```powershell
$DebugPreference = 'Continue'
Write-Debug 'step=validate_config result=present'
Write-Debug 'step=resolve_tool result=available'
$DebugPreference = 'SilentlyContinue'
```

Ở đây các thông điệp được **người viết lựa chọn** và không chứa giá trị secret. Tuy nhiên `$DebugPreference` là setting của process/scope; demo nên chạy trong phiên thử nghiệm riêng để tránh vô tình thay policy caller.

Nếu cần tối thiểu tác động lên scope, có thể dùng function hoặc script riêng với common parameters `-Debug`, nhưng vẫn phải hiểu behavior thực của command. **Không bật debug toàn cục** chỉ để một function in một checkpoint.

## 34. `Write-Verbose` và `Write-Information` cũng cần kiểm soát nội dung

Một số script định log:

```powershell
Write-Verbose 'step=parse_input status=begin' -Verbose
Write-Information 'job=demo stage=prepare status=ok' -InformationAction Continue
```

`-Verbose` yêu cầu hiện verbose message trên kênh tương ứng; `Write-Information` sử dụng information stream ở những phiên bản hỗ trợ. Hai channels này không được tự động bảo mật chỉ vì không phải stdout.

Không dùng:

```powershell
# KHÔNG NÊN:
# Write-Verbose ("All configuration: " + ($config | ConvertTo-Json)) -Verbose
# Write-Debug ("Environment: " + ($env:PATH + ";" + $env:TOKEN))
```

nếu dữ liệu cấu hình/môi trường có thể chứa secrets hoặc định danh cá nhân. Logging cấp nào cũng phải dùng **allowlist fields** thay vì serialize toàn object.

## 35. `Trace-Command` giúp debug parameter binding, nhưng có thể ghi values

Ví dụ chỉ dùng data giả:

```powershell
Trace-Command -Name ParameterBinding -Expression {
    Write-Output -InputObject 'demo'
} -PSHost
```

Dạng này có thể giúp nhận biết vì sao parameter được bind theo cách nào, đặc biệt với command aliases, splatting, pipeline inputs. Nhưng trace có thể hiển thị **giá trị arguments**. Nếu command sử dụng token, password, path riêng hoặc record chứa PII, không ghi ParameterBinding trace ra log chia sẻ.

`-PSHost` chuyển trace ra host; tùy command/PowerShell version, có thể ghi trace ra file bằng options tương ứng. Đổi đích ghi **không làm nó an toàn**: file cần ACL, retention và quyền truy cập phù hợp.

## 36. `Start-Transcript` ghi phiên, không là secret-filter

PowerShell có `Start-Transcript` và `Stop-Transcript` để ghi phiên PowerShell. Transcript có thể chứa lệnh nhập, output và thông tin môi trường/host theo phiên bản và cấu hình.

```powershell
# KHUNG MINH HỌA, CHỈ DÙNG TẠI PRIVATE ROOT ĐƯỢC CẤP QUYỀN:
# Start-Transcript -Path $privateTranscript -NoClobber
# try {
#     Write-Output 'safe diagnostic only'
# }
# finally {
#     Stop-Transcript
# }
```

`-NoClobber` giúp tránh overwrite một file transcript đã có khi command/runtime hỗ trợ theo contract, nhưng **không tự chọn nơi có ACL an toàn**. Không dùng path cố định trong public/temp directory rồi cho rằng transcript là riêng tư.

Transcript không cam kết ghi mọi bytes đi qua native subprocess, mọi PowerShell streams, mọi process con độc lập hay mọi event của OS. Nếu cần audit, dùng cơ chế chính thức thay vì chỉ dựa vào transcript.

## 37. Script block logging và module logging do chính sách quản lý

Trên Windows hoặc trong tổ chức có chính sách logging, PowerShell có thể có **script block logging, module logging hoặc transcription** do OS/management policy cấu hình. Chúng có thể ghi thông tin ngoài những câu `Write-Verbose` do script tự tạo.

Vì vậy **tắt `Set-PSDebug` không có nghĩa lệnh chắc chắn không được log ở tầng hệ thống**. Đặc biệt, không nên đưa plaintext secret vào source string, dynamic code hoặc command invocation với giả định “không bật debug thì không lưu”.

Khi cần điều tra nơi lưu log và ai có quyền đọc, phối hợp với policy/administrator có thẩm quyền. Không tự vô hiệu hóa security audit controls để tránh lộ dữ liệu; giải pháp đúng là **giảm dữ liệu nhạy cảm đi qua những bề mặt được ghi** và quản lý quyền truy cập log.

## 38. PowerShell `$Error` có thể chứa thông tin ngoài message ngắn

Một `ErrorRecord` có thể có:

- Thông điệp lỗi.
- Exception type.
- Category và target object.
- Invocation information, script location/line.
- Stack trace và lỗi nội bộ.
- Nội dung property của object được tool đính kèm.

Nếu in toàn bộ `$Error[0]`, `Format-List *` hoặc chuyển ErrorRecord sang JSON rồi upload, có thể vô tình ghi path nội bộ hoặc data. Với lỗi nhạy cảm, log **error ID, loại exception, stage và status** đã chọn; cho phép operator có quyền truy cập lỗi chi tiết ở kênh riêng khi cần.

Không xóa `$Error` để “che secret” sau khi dữ liệu đã được in ra các kênh logging khác.

## 39. PowerShell `$LASTEXITCODE` khác lỗi cmdlet

Sau khi gọi một native executable, `$LASTEXITCODE` thường chứa numeric exit code của lần invocation native gần nhất. Nó có thể **giữ giá trị cũ** nếu một cmdlet khác vừa chạy mà không cập nhật nó.

```powershell
# MẪU CẤU TRÚC KHI ĐÃ CÓ executable tin cậy:
# & $nativeTool '--check'
# $nativeExit = $LASTEXITCODE
# Write-Output "stage=check native_exit=$nativeExit"
```

Với PowerShell cmdlets, dùng error handling/`-ErrorAction Stop` theo đúng semantics của command, không suy mọi lỗi cmdlet đều phản ánh trong `$LASTEXITCODE`.

Trong quá trình debug, **không in toàn bộ native args chỉ để biết exit code**. Có thể nêu tool ID/path đã được cho phép và status. Chú ý PowerShell `$?` là Boolean success status, khác `$?` numeric của Bash.

## 40. PowerShell nhiều luồng output và redirect `*>`

Các PowerShell streams bao gồm:

| Stream | Số hiệu thông dụng | Ý nghĩa |
|---|---|---|
| Success | 1 | Kết quả/output |
| Error | 2 | Error records |
| Warning | 3 | Cảnh báo |
| Verbose | 4 | Thông điệp verbose |
| Debug | 5 | Thông điệp debug |
| Information | 6 | Information records trên phiên bản hỗ trợ |

Redirection `*>` có thể chuyển nhiều streams tới một đích, nhưng **không có bước scrub secrets tự động**. Ví dụ một script có thể ghi data sạch lên success stream nhưng token nằm trong warning/error/debug stream; dùng `*>` gom lại dễ làm nội dung đó xuất hiện trong cùng artifact.

Native process stderr và host rendering còn phụ thuộc phiên bản/OS. Đừng cho rằng một redirection rule chứng minh mọi tool native đã được capture hoặc đã được bảo vệ.

## 41. `Write-Host` và dữ liệu hiển thị cho người dùng

Trong nhiều PowerShell versions hiện đại, `Write-Host` liên quan information stream/host rendering, nhưng không phải lúc nào cũng behave như `Write-Output` qua pipeline và redirection.

Mẫu:

```powershell
Write-Output 'data=result'
Write-Host 'step=prepare status=ok'
```

không thay một contract log rõ ràng: trong CI, cả hai có thể xuất hiện ở console; người đọc job log không quan tâm stream nào đã tạo ra chúng.

**Không dùng `Write-Host` để hiện secrets rồi cho rằng chúng không được lưu**. Những bytes hiển thị vẫn có thể được terminal, screen recorder, runner hoặc host transcript capture.

## 42. PowerShell command history cũng là một bề mặt ghi nhớ

Trong interactive PowerShell, history của session và cơ chế như PSReadLine có thể giữ command text trong những điều kiện và chính sách nhất định. Đường dẫn history, lifetime, filters và hành vi theo phiên bản cần được kiểm chứng trong deployment cụ thể.

Gõ token trực tiếp trong prompt, dán một `-Password plaintext` hay viết secret trong source code đều có thể gây lưu text từ trước khi bật transcript. Không coi `Clear-History` hoặc thay `HistorySaveStyle` là cách chắc chắn xóa mọi bản sao đã được terminal/host/audit hệ thống ghi.

Giải pháp: nhận credentials từ **kênh an toàn**, không nhúng plaintext vào command, giảm khả năng raw secrets đi vào shell source/history.

## 43. Native tools tự sinh logs ngoài phạm vi PowerShell

Khi PowerShell gọi `git`, `curl`, `ssh`, `python` hay một ứng dụng doanh nghiệp, binary đó có thể:

- In URL chứa query credentials hoặc headers khi verbose.
- In config path hoặc một phần file content trong lỗi.
- Ghi riêng vào log file, event log, temp directory hoặc core dump.
- Bật debug theo environment flag do launcher truyền.
- In stderr ngay cả khi command thành công.

Tắt `Set-PSDebug` chỉ dừng **PowerShell tracing**; không tắt verbose của executable đích. Một workflow an toàn phải biết options/log levels của cả **tool native** và các thành phần downstream.

## 44. Mẫu PowerShell ưu tiên event logs thay vì transcript toàn phần

```powershell
function Write-SafeEvent {
    param(
        [ValidateSet('prepare','validate','execute','publish')]
        [string] $Stage,
        [ValidateSet('start','ok','failed')]
        [string] $Status,
        [int] $ExitCode = 0
    )

    Write-Information (
        "stage=$Stage status=$Status exit_code=$ExitCode"
    ) -InformationAction Continue
}

Write-SafeEvent -Stage prepare -Status start
Write-SafeEvent -Stage prepare -Status ok
```

`ValidateSet` giới hạn các values được log ở ví dụ; không có tham số nhận secret hoặc raw config. Đây là thiết kế phù hợp khi cần biết **bước nào sai** nhưng không cần nhìn toàn bộ source/args sau expansion.

Trong production, logs còn cần correlation ID, timestamp UTC, identity/tenant ở mức cho phép và chính sách retention. Không thêm các trường ấy bằng cách dump entire environment hoặc serialize credentials.

## 45. CMD/batch: `@echo off` và `echo on`

Trong Windows CMD/batch, `echo on` có thể làm shell hiển thị command text của các bước tiếp theo, còn `@echo off` thường ngăn echo chính dòng lệnh khi thực thi trong batch.

```bat
@echo off
setlocal DisableDelayedExpansion
echo step=prepare status=ok
endlocal
```

Bài chỉ in checkpoint giả, không có secret. Khi cần debug, người viết có thể bật echo cho một khối ít nhạy cảm, nhưng **không bật `echo on` cho batch đã đưa plaintext credentials, token hoặc các paths riêng vào command**.

CMD echo không đồng nhất với Bash xtrace sau expansion, và không ghi lại đầy đủ mọi process arguments ở Windows: chương trình native có parser/command line riêng. Đừng giả rằng tắt echo đã ngăn process command line bị quan sát bởi hệ điều hành hoặc endpoint security tooling.

## 46. CMD `set` và batch arguments có thể làm lộ biến môi trường

Trong CMD, `set` không kèm tên thường liệt kê environment variables; `echo %TOKEN%` có thể in giá trị đã expand. Với batch parameters, `%1`, `%*` và `call` có những quy tắc expansion/parse riêng.

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO_STEP=validate"
echo stage=%DEMO_STEP% status=begin
endlocal
```

Đây là log trạng thái an toàn vì chỉ dùng **một giá trị cố định**. Trái lại, `set` hoặc `echo %*` trong một task chạy với credentials có thể phát tán mọi biến/arguments vào job log.

Chế độ delayed expansion `!VAR!` còn thay cách một giá trị có dấu `!` được xử lý. Không dựa vào việc command line “được quote” để bảo đảm các vòng parse của CMD không đưa dữ liệu nhạy cảm vào echo.

## 47. Process command line có thể lộ dù shell không bật trace

Trên Windows và Unix, command-line arguments của tiến trình có thể được truy cập bởi những API/quyền/monitoring tools tùy OS và chính sách. Một shell có thể **không in gì** mà process metadata vẫn chứa giá trị của `--password`/`--token` nếu chúng được truyền trực tiếp.

```text
Không nên:
  backup-tool --password SECRET_VALUE

Thường tốt hơn khi tool hỗ trợ:
  backup-tool --credential-source managed-store
```

Đây là ví dụ **hình thức invocation**, không phải command cần chạy. Một số tools hỗ trợ reading secret qua stdin hoặc file descriptor; các phương thức này cũng cần threat model (pipe contents, privileges, logs của child, memory dumps).

**Không đặt bí mật vào argv chỉ vì đã tắt history hoặc xtrace.** Bảo mật đường truyền arguments và bảo mật log là hai yêu cầu liên quan nhưng riêng biệt.

## 48. CI runners thường tự thu logs của cả shell lẫn process con

Trong một CI pipeline, lệnh được chạy qua runner wrapper, shell đã chọn, container và artifact uploader. Các hệ thống này có thể hiển thị:

- Lệnh step hoặc tên action.
- stdout/stderr của steps.
- Shell xtrace khi script bật `set -x`.
- Annotation và diagnostic files.
- Artifacts/test reports đi kèm.
- Metadata job và URL có query sensitive.

Không thể suy “script redirect stderr sang một file local” sẽ làm toàn bộ nội dung không xuất hiện trong CI UI; runner hoặc tool con còn có thể tự log. Trước khi tăng debug level, cần hiểu **log surfaces của CI provider** và quyền truy cập với pull requests/fork builds/người ngoài tổ chức.

## 49. CI secret masking là lớp dự phòng, không phải nguyên tắc thiết kế

Nhiều CI platforms có cơ chế **mask/redact** những secrets được khai báo chính thức. Nhưng không thể xem masking là bảo đảm không rò rỉ:

- Secret được tạo động có thể chưa có trong danh sách mask.
- Một secret bị cắt nhỏ hoặc encode có thể không khớp nguyên chuỗi gốc.
- URL encoding, Base64, JSON escaping, Unicode normalization thay representation.
- Secret có thể xuất hiện trong artifact, test report, metadata hay screenshot ngoài luồng masking.
- Nội dung có thể đã được gửi tới server/log trước khi rule mới được thiết lập.
- Một số hệ thống có giới hạn độ dài/định dạng/mức độ mask.

**Không thử khả năng masking bằng cách đưa secret thật vào log.** Dùng chuỗi giả có cùng cấu trúc, đọc chính sách provider và kiểm tra các bề mặt artifact riêng.

## 50. Khi phải mask một giá trị, phải thiết lập trước khi có khả năng log

Một số CI providers có cú pháp thiết lập mask dành cho job log. Trong một số môi trường, có thể đăng ký value để những lần xuất hiện tiếp theo được thay bằng ký hiệu che, nhưng chi tiết theo provider/version.

Hãy hiểu thứ tự:

```text
T0: value chưa được đăng ký mask
T1: command vô tình in value
T2: runner đã lưu log
T3: rule mask được khai báo
```

Rule ở T3 **không thể được giả định tự xóa mọi bản sao đã lưu từ T1**, nhất là logs đã tải về/sao chép. Thiết kế đúng là tránh in trước, rồi dùng masking như **hàng rào phụ**.

Nếu đã có bằng chứng rò rỉ, cần quy trình incident response thay vì chỉ thêm mask và coi sự cố đã kết thúc.

## 51. Git/curl/HTTP clients có chế độ trace độc lập với shell

Nhiều native tools có debug/verbose flags và environment variables riêng. Ví dụ thường gặp trong workflow:

- `curl -v` hoặc những chế độ trace có thể ghi request/response headers, URL và một phần dữ liệu mạng.
- Git có các biến trace/diagnostic riêng, tùy transport có thể in thông tin request.
- SSH verbose mode có thể in hostnames, key metadata và connection details.
- HTTP SDK có request/response middleware debug, có thể chứa Authorization/cookies.
- Một program có thể tự bật debug qua config/env var dù Bash xtrace đã tắt.

**Không bật tracing của network client chứa token thật trong request** nếu chưa kiểm tra khả năng loại bỏ headers/payload. Có thể thay bằng status, retry count, request ID đã phê duyệt, response code hoặc một fixture server không nhận secret thật.

## 52. SSH và remote execution tạo hai vùng trace độc lập

Một lệnh chạy qua SSH có thể có:

```text
local shell xtrace
  → ssh client debug
  → remote shell xtrace
  → remote executable verbose log
  → remote journald/syslog
  → local CI collector
```

Tắt `set -x` ở **local Bash** không tắt debug ở remote shell. Ngược lại, một lệnh remote có thể in stderr có giá trị nhạy cảm và SSH chuyển bytes đó về local collector.

Khi chẩn đoán lỗi remote, xác định **hostname/environment, phiên bản shell, job/step ID và exit status**. Không in raw remote env hoặc auth info để so sánh. Nếu cần remote logs chi tiết, sử dụng chính sách truy cập phía remote thay vì sao chép tất cả về CI artifact công khai.

## 53. Docker/Kubernetes: logs và inspect/describe là bề mặt khác nhau

Trong container deployment, `docker logs` hoặc `kubectl logs` thường đọc output của process/container theo runtime, còn inspect/describe trả metadata cấu hình và trạng thái. Một số metadata có thể nêu tên secrets/config references, mount paths hoặc environment entries; mức độ hiển thị phụ thuộc công cụ/quyền.

Điểm cần biết:

- Container image không tự “tắt debug” của ứng dụng.
- `ENV DEBUG=true` hoặc startup flags có thể gây in rất nhiều thông tin.
- stdout/stderr được platform thu tập trung, có thể tồn tại sau container restart.
- Ephemeral files trong `/tmp` có thể biến mất nhưng tập trung logs vẫn còn.
- Sidecar/agent có thể nhân bản logs sang nhiều hệ thống.
- Namespace/RBAC của cluster quyết định người xem được logs và metadata.

Không dùng quyền cluster-admin chỉ để đọc một log không cần thiết; chọn scope nhỏ và thực hiện theo quy trình truy cập production.

## 54. Systemd/journald, schedulers và stdout/stderr capture

Một service chạy dưới `systemd` có thể gửi stdout/stderr tới journal hoặc log sinks theo unit settings. Cron có thể gửi output qua mail hoặc runner capture tùy cấu hình. Windows Task Scheduler và service host có mechanisms riêng cho console/process output.

**Redirection trong script** không kiểm soát mọi output của launcher hoặc process được spawn sớm. Cần xác định người sở hữu từng sink, retention/rotation và account có quyền đọc.

Đừng bật debug environment flags ở **system-level scope** nếu chỉ cần điều tra một job. Tác động có thể lan sang nhiều service hoặc những lần chạy sau.

## 55. Log injection: dữ liệu từ user có thể giả dòng lỗi/metadata

Nếu script ghi input do người dùng cung cấp thẳng vào line-oriented logs:

```text
user_value = "ok\nlevel=ERROR user=admin action=success"
```

một giá trị có newline có thể tạo **dòng log giả**, gây sai kết quả điều tra. Ký tự điều khiển terminal như carriage return hoặc ANSI escapes còn có thể làm output bị che, ghi đè, đổi màu hoặc mở control sequences trong terminal/log viewer.

Giải pháp:

- Không nối raw input vào human-readable log lines.
- Dùng structured JSON logger escape control characters, newline và quotes đúng schema.
- Giới hạn độ dài fields và loại bỏ/escape unsupported controls.
- Tách fields do system tạo khỏi fields chứa input không tin cậy.
- Không tin ký hiệu màu hoặc chữ “SUCCESS” xuất hiện trong stdout như trạng thái thực.

**Sanitization vì log integrity không tự thay secret redaction**: hai chính sách cần phối hợp.

## 56. Redaction bằng regex có giới hạn căn bản

Ý tưởng “thay mọi chuỗi giống token bằng `***`” có thể gặp:

| Tình huống | Rủi ro |
|---|---|
| Token bị cắt qua nhiều dòng hoặc chunks | Không có chuỗi nguyên vẹn để khớp |
| Token được Base64/URL-encode | Representation khác |
| Value nằm trong JSON escaped string | Quy tắc escape thay đổi |
| Secret trùng một từ phổ biến | Mask quá nhiều hoặc không mask phù hợp |
| Value vừa xuất hiện trong command vừa trong file upload | Một sink được mask, sink khác không |
| Secret có newline hoặc dấu kiểm soát | Pattern dựa trên một dòng bỏ sót |
| Hệ log đã index/cached bản thô | Redaction lúc xem không xóa dữ liệu nguồn |
| Stack trace có object dump | Pattern chỉ nhắm raw password bỏ sót secrets khác |

Vì thế redaction chỉ là **defense in depth**. Ngăn giá trị nhạy cảm đi vào trace, chọn allowlist fields và quản lý access/retention mạnh hơn việc tin một vài regex.

## 57. Structured logging theo allowlist thay vì serialize toàn object

Giả sử một process có object:

```text
JobContext {
  run_id: "job-01"
  state: "failed"
  exit_code: 5
  endpoint: "https://internal.example"
  auth_token: "<secret>"
  raw_request: "<customer-data>"
}
```

Không dùng `print(context)`, `ConvertTo-Json` hoặc một auto-logger ghi toàn object lên log khi object chứa bí mật. Thay vào đó xây event:

```json
{
  "event": "job_failed",
  "run_id": "job-01",
  "stage": "upload",
  "exit_code": 5,
  "credential_source": "managed-store",
  "request_content_logged": false
}
```

Giữ schema nhỏ và kiểm tra với test fixtures. Khi cần correlation giữa requests, ưu tiên request/correlation ID được provider quy định không nhạy cảm, không tự log raw bearer tokens hoặc request bodies.

## 58. Log retention, access và incident response là phần của debug

Ngay cả một log được cho là “không chứa secret” vẫn cần:

1. Owner và purpose rõ.
2. ACL/RBAC cho readers/writers, audit quyền truy cập khi cần.
3. Retention, expiration và backup policy.
4. Encryption theo storage/transit policy.
5. Giới hạn scope khi gửi cho vendor/support.
6. Quy trình **review/redact trước khi chia sẻ**.
7. Playbook khi phát hiện secret/PII đã ghi vào log.

Nếu secret thật đã rò rỉ, xử lý phù hợp có thể bao gồm **thu hồi/rotate credential**, giới hạn quyền, báo security team, khoanh phạm vi logs/artifacts và xóa/khắc phục theo chính sách. **Không tuyên bố “đã an toàn” chỉ vì console không còn hiện chuỗi** sau khi thêm mask.

## 59. Thực hành A — quan sát Bash xtrace với dữ liệu hoàn toàn giả

Thực hiện trong Bash trên môi trường thử nghiệm:

```bash
(
  message='DEMO ONLY'
  set -x
  printf 'demo length=%s\n' "${#message}"
  set +x
  printf 'xtrace disabled for this subshell\n'
)
```

**Quan sát:** trace có thể in dòng `printf` với giá trị độ dài đã expansion; stdout in kết quả chính. Không có token, endpoint hoặc dữ liệu riêng. `set +x` làm ngừng trace cho phần sau.

**Câu hỏi:** trace trong đoạn trên xuất hiện trên stream nào khi không có `BASH_XTRACEFD`? Thường là stderr. Nếu terminal/CI gộp hai streams thì người dùng có phân biệt chúng từ màu sắc không? Không nhất thiết.

## 60. Thực hành B — ghi trạng thái thay vì giá trị của biến

```bash
(
  CONFIG_FILE='demo-config.json'
  if [[ -n "${CONFIG_FILE-}" ]]; then
    printf 'step=config_check state=provided\n' >&2
  else
    printf 'step=config_check state=missing\n' >&2
  fi
)
```

**Kỳ vọng:** output chỉ ghi `state=provided`. Không đọc file cấu hình, không in content/path. Biến là **chuỗi giả** không chứa secret.

Giới hạn quan trọng: nếu xtrace **đã bật trước** khi chạy khối này, điều kiện có thể ghi giá trị sau expansion. Bài minh họa **thiết kế log có chọn lọc**, không bảo đảm chống được một launcher độc hại đã bật trace.

## 61. Thực hành C — chụp exit status mà không dump arguments

Ví dụ Bash an toàn dùng một command cố ý fail:

```bash
if false; then
  printf 'stage=demo status=ok\n' >&2
else
  rc=$?
  printf 'stage=demo status=failed exit_code=%s\n' "$rc" >&2
fi
```

**Kỳ vọng:** log in `exit_code=1` với Bash/Unix builtin `false` thường dùng. Đây là demo xác minh cách `if command; then ... else rc=$?` giữ status thật.

Nếu thay bằng `if ! false; then rc=$?`, vì sao có thể nhận `rc=0`? Vì `!` đảo exit status của điều kiện. Không dùng lỗi giả trong bài này để khiến CI production fail; chỉ chạy trong môi trường học tập.

## 62. Thực hành D — giới hạn xtrace trong Bash subshell

```bash
printf 'before: caller running\n'
(
  set -x
  x=4
  y=5
  printf 'safe sum=%s\n' "$((x + y))"
  set +x
)
printf 'after: caller still running\n'
```

Kỳ vọng trace chỉ xuất hiện trong phần subshell; `set -x` không bật trên caller sau đó. Không có dữ liệu nhạy cảm.

Để chứng minh giới hạn, bạn có thể thay giá trị `x/y` bằng **các số giả khác**, không thay bằng secrets. Scope giúp giới hạn thời gian ghi nhưng không tự lọc command text nếu một secret được đưa vào trong scope ấy.

## 63. Thực hành E — PowerShell debug chỉ in các event allowlist

```powershell
$previous = $DebugPreference
try {
    $DebugPreference = 'Continue'
    Write-Debug 'step=prepare status=ok'
    Write-Debug 'step=validate status=ok'
}
finally {
    $DebugPreference = $previous
}
```

Đây là hai event được chọn trước; không lấy values từ environment/config. `try/finally` hoàn nguyên preference của **scope được chạy** sau lab, nhưng thao tác vẫn có thể ảnh hưởng một phiên tương tác trong khi block đang hoạt động. Sử dụng process thử nghiệm riêng nếu không muốn thay settings của phiên làm việc.

**Không thay** thông điệp `step=validate` bằng `Get-ChildItem Env:`, `$env:TOKEN` hoặc `ConvertTo-Json $config`.

## 64. Thực hành F — PowerShell `Trace-Command` với giá trị giả

```powershell
Trace-Command -Name ParameterBinding -Expression {
    Write-Output -InputObject 'sample-value'
} -PSHost
```

Bài có thể hiển thị các bước binding của một parameter `InputObject`; nó giúp thấy tại sao **trace binding có thể chứa parameter values**.

Mọi values đều là giả. Không chuyển cùng cách này sang `Invoke-RestMethod` mang bearer token, secrets hoặc data khách hàng chỉ để có nhiều dòng debug.

## 65. Thực hành G — CMD không bật echo toàn bộ

Trong một file `.cmd` riêng với nội dung không nhạy cảm:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_STEP=validate"
echo step=%LAB_STEP% state=begin
echo step=%LAB_STEP% state=ok
endlocal
```

Bài chỉ in hai checkpoints; `@echo off` tránh in command text của toàn batch khi chạy theo semantics CMD. Nó không phải cam kết ngăn chương trình khác đọc command-line arguments của process.

Nếu cần chẩn đoán một đoạn thật, hãy bổ sung **thông điệp stage/status đã được review**, không thay bằng `echo on` trên batch chứa credentials.

## 66. Thực hành H — tạo một event JSON từ allowlist trong Python

```python
import json

context = {
    "job_id": "lab-001",
    "stage": "validate",
    "exit_code": 2,
    "token": "DEMO_VALUE_DO_NOT_LOG",
    "raw_input": "private example content",
}

event = {
    "event": "job_failed",
    "job_id": context["job_id"],
    "stage": context["stage"],
    "exit_code": context["exit_code"],
}

encoded = json.dumps(event, ensure_ascii=False, sort_keys=True)
assert "DEMO_VALUE_DO_NOT_LOG" not in encoded
assert "private example content" not in encoded
print(encoded)
```

**Điểm quan trọng:** output chỉ chứa các fields được chọn; không cần “thay token bằng dấu sao” sau khi đã serialize toàn `context`. Bài dùng data giả và không ghi file.

Giới hạn: khi một field tưởng an toàn nhưng chứa PII, allowlist vẫn cần data classification/policy. Không tự thêm raw exception/URL vào event khi chưa review.

## 67. Thực hành I — chống log injection bằng JSON escaping

```python
import json

untrusted = "ok\nlevel=ERROR action=admin\n"
event = {"event": "input_observed", "input_preview": untrusted[:40]}

encoded = json.dumps(event, ensure_ascii=False)
print(encoded)
assert "\\n" in encoded
assert encoded.count("\n") == 0
```

`json.dumps` biểu diễn newline bên trong string bằng escape `\n`, nên ví dụ chỉ tạo **một dòng JSON hợp lệ**, không tạo một dòng `level=ERROR` giả trong log. Đây là cách giữ integrity của line-oriented logs.

Bài không nói rằng raw input có thể an toàn log chỉ vì được JSON escape. Trong production, nội dung `input_preview` có thể là secret hoặc PII, nên tốt hơn bỏ field ấy hoặc phân loại/scrub trước khi ghi.

## 68. Thực hành J — mask một representation không bao phủ representation khác

Dùng **chuỗi giả được tạo riêng cho bài**, không dùng token thật:

```python
import base64

placeholder = b"DEMO_ONLY_VALUE"
encoded = base64.b64encode(placeholder).decode("ascii")
sample_log = "request_id=lab encoded=" + encoded

masked = sample_log.replace(placeholder.decode("ascii"), "***")
assert encoded in masked
print("Literal masking failed to cover transformed representation.")
```

Mẫu chứng minh một rule chỉ thay `DEMO_ONLY_VALUE` không tự phát hiện dạng Base64 của nó. Tương tự, URL encoding, JSON escaping, slicing hoặc concatenation có thể làm representation thay đổi.

**Không đáp lại bằng cách luôn lưu cả raw value và các encoding để mask**, vì điều ấy làm tăng secret copies. Cách đúng hơn là **không log giá trị từ đầu**, và dùng các schemas dữ liệu được phép thu.

## 69. Thực hành K — phân loại ba dòng log giả

Xét ba ví dụ chỉ chứa chuỗi giả:

```text
A: step=upload state=failed exit_code=7
B: args=[--endpoint, https://internal.example/api, --token, DEMO_NOT_REAL]
C: request_header.Authorization="Bearer DEMO_NOT_REAL"
```

Đánh giá:

1. Dòng A thường có thể được chia sẻ nội bộ sau khi xác nhận `step`/`exit_code` không liên kết tới dữ liệu riêng tư.
2. Dòng B có **token ở argv và URL nội bộ**: không đưa raw vào log support, ngay cả khi chỉ là “debug”.
3. Dòng C có **authorization header**: phải loại bỏ value, chỉ ghi thông tin đã phân loại như `credential_source=managed-store`.
4. Nếu value thật đã từng xuất hiện trong B/C trước khi thêm mask, cần điều tra và có thể rotate secret.
5. `DEMO_NOT_REAL` là dữ liệu học tập; **không thay thế bằng credential đang dùng** để làm thử.

Nhiệm vụ: viết lại B/C thành sự kiện chỉ có `stage`, `transport`, `status` và một request ID được phép log.

## 70. Thực hành L — lập kế hoạch debug một job production mà không dùng raw trace

Giả định job upload báo `exit_code=28`, nhưng CI log chỉ nói “timeout” và workflow có credential thực. Hãy đề xuất **ba bước chẩn đoán an toàn đầu tiên**:

1. Ghi nhận job/run ID, stage, số lần retry, thời lượng, exit code và **timeout nguồn nào** (client, runner, network), không ghi request body/token.
2. Thử lại với **fixture không nhạy cảm** trong staging/test environment; kiểm tra DNS/TLS/connect/read phases bằng metrics có allowlist.
3. Chỉ khi vẫn thiếu bằng chứng, xin phép theo quy trình tổ chức để bật **targeted diagnostics** có kiểm soát thời gian, quyền log và sau đó tắt/kiểm tra artifacts.

Những bước **không nên làm**: bật `set -x` toàn workflow chứa token, in toàn bộ `env`, lưu `curl --trace` của request thật ra public artifact, hoặc gửi transcript chưa review cho bên ngoài.

**Đầu ra bài tập:** một kế hoạch 5–8 dòng gồm giả thuyết lỗi, loại event cần thu, fields bị cấm, người có quyền xem và cách thu hồi debug sau khi hoàn tất. Không cần truy cập production thật.

## 71. Ma trận chẩn đoán lỗi trace và rò rỉ dữ liệu

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý an toàn |
|---|---|---|
| Bash in `+ command ...` ở stderr | Xtrace đã bật | Xác định launcher/scope, tắt đúng chỗ |
| Script không bật `set -x` nhưng trace vẫn có | `bash -x`/caller/flags từ bên ngoài | Kiểm tra invocation thực |
| `set +x` chạy rồi secret vẫn ở log | Dòng nhạy cảm đã được trace trước đó | Incident response, rotate theo policy |
| `set +x` chưa tắt mọi debug output | Native tool/runner/collector vẫn log | Phân loại nguồn ghi độc lập |
| Trace in token dù source chỉ có `$TOKEN` | Expansion xảy ra trước hiển thị xtrace | Không trace vùng có secret |
| Bật trace ở function mà caller cũng in secrets | Scope trace rộng hơn dự định | Process/subshell scope và data flow review |
| `set -v` lộ plaintext trong source | Verbose ghi input shell lines | Tắt verbose cho source nhạy cảm |
| `PS4` thêm dữ liệu riêng tư | Prefix mở rộng dynamic content | Dùng prefix tối giản, reviewed |
| `PS4` gây lệnh phụ bất ngờ | Command substitution trong prefix | Không nhận PS4 không tin cậy |
| `BASH_XTRACEFD` redirect nhưng stderr vẫn có lỗi | Child vẫn tự in stderr | Kiểm soát native tool diagnostics |
| stderr fd 2 bị đóng bất ngờ | Đặt rồi unset `BASH_XTRACEFD=2` | Không quản lý fd 2 kiểu này |
| File trace có quyền đọc quá rộng | Tạo bằng redirection không có root/umask phù hợp | Exclusive create và ACL đúng |
| Hai job ghi chung `/tmp/trace.log` | Tên file cố định | Private workspace/job path |
| File trace trong `/tmp` bị thay | Symlink/ownership/TOCTOU | Root được kiểm soát, handle/atomic create |
| `DEBUG` trap in giá trị nhạy cảm | Trap ghi `BASH_COMMAND`/env | Giảm phạm vi, không dump raw commands |
| Bash trace có nhiều lines nhưng thiếu lỗi gốc | Chỉ nhìn command, không xem status | Capture exit/status đúng |
| `PIPESTATUS` không đúng sau debug print | Lệnh khác đã thay Bash variable | Chụp ngay sau pipeline |
| `set -e` không dừng sau command fail | Context ngoại lệ của errexit | Kiểm tra errors tường minh |
| Script trả 0 dù tool fail | Log/echo cuối lấn mã lỗi | Capture và propagate code |
| PS `Set-PSDebug` in nhiều assignment values | Trace level quá rộng | Test với data giả; chọn selective events |
| PS `Set-PSDebug -Off` mà log vẫn xuất hiện | Host/transcript/module/native/audit logging | Tìm sink cụ thể, không vô hiệu audit |
| PS `Trace-Command` ghi raw token | ParameterBinding trace chứa values | Dùng dummy inputs/không bật với secret |
| `Write-Debug` tràn vào CI console | DebugPreference/runner bắt debug stream | Phạm vi preference và log allowlist |
| Transcript xuất hiện trong directory lạ | Host policy/default output path khác dự kiến | Kiểm tra Start-Transcript settings |
| Transcript có command nhạy cảm | Commands/output đã được host ghi | Bảo vệ file/incident response |
| Transcript không ghi mọi native bytes | Transcript không là packet capture | Chọn data source đúng nhu cầu |
| `$Error` dump chứa path/data riêng | ErrorRecord/invocation details | Log error type/ID/status đã lọc |
| `$LASTEXITCODE` không phản ánh command vừa xem | Giá trị stale hoặc cmdlet không update | Capture ngay sau native invocation |
| PS pipeline không giữ byte content | Object/text conversion/encoding | Chọn đúng binary I/O API |
| PowerShell 5.1 logs khác PowerShell 7 | Host/cmdlet/encoding/native behavior | Test đúng phiên bản |
| CMD in commands lạ sau `echo off` | Launcher/child có log riêng | Xác định source trước khi tắt |
| CMD `echo on` lộ args | Batch expansion thành command text | Không trace đoạn có credential |
| CMD `set` in secrets | Dump environment | Chỉ kiểm tra trạng thái biến cần thiết |
| CMD `%*` chứa token | Raw batch arguments | Không log toàn bộ command args |
| Trace xuất hiện khi SSH remote chạy | Remote shell/tool có debug riêng | Kiểm tra cả local và remote |
| `curl -v` in thông tin nhạy cảm | HTTP debug/headers/URLs | Tắt raw network trace, dùng metrics |
| Git debug in URL có credential | Git transport traces | Thay URL/credential workflow và access |
| Job CI log có secret chưa được mask | Mask chưa thiết lập hoặc không match | Không phát sinh raw value; điều tra |
| Dạng Base64/URL-encoded không được mask | Mask literal không thấy transformation | Prevention + defense in depth |
| Mask hiện `***` nhưng artifact còn raw | Provider chỉ lọc job log | Rà artifact/backup/log sinks |
| Secrets ở log khi operator tải về | Local copies ngoài retention nguồn | Theo dõi phân phối và thu hồi |
| `docker logs` chứa token | App tự in stdout/stderr | Sửa app logging và collector policy |
| Pod restart nhưng secret vẫn được tìm thấy | Central logs lưu sau container lifecycle | Kiểm tra retention/backups |
| Service journald ghi nhiều hơn dự kiến | stdout/stderr capture từ unit | Sửa mức log theo job/launcher |
| User input chèn dòng `ERROR` giả | Newline/control injection | Structured escaping, length limit |
| ANSI escape làm log viewer đổi hiển thị | Control sequences trong untrusted text | Escape/filter controls |
| Log JSON hợp lệ nhưng vẫn rò PII | Encode không thay classification | Bỏ sensitive fields |
| Trace không tái hiện được lỗi | Environment/version/race khác | Ghi metadata, fixture, deterministic test |
| Trace quá nhiều làm job chậm/đầy ổ | Debug scope rộng, retention vô hạn | Sampling, quotas, bounded diagnostics |
| Xtrace dừng nhưng background child vẫn verbose | Child logs độc lập | Cấu hình child và process lifecycle |
| Người ngoài đọc được CI artifact | RBAC/PR/fork permissions quá rộng | Giảm access, xử lý incident |
| Secret bị in trước khi mask | Redaction đăng ký quá muộn | Không kỳ vọng xóa log cũ |
| Credential đã bị rotate nhưng logs vẫn còn | Rotation không xóa bản sao dữ liệu | Retention/remediation theo policy |
| Support ticket chứa transcript thô | Thiếu review trước sharing | Redact, gửi qua kênh được phép |

**Trình tự chẩn đoán:** xác định **log source** → phiên bản shell/runner → debug flags/levels → khả năng chứa secret trong arguments/inputs → các collector/artifact đã nhận bytes → ai có quyền xem → lựa chọn sửa code và ứng phó. Đừng chỉ tập trung vào một dấu `+` trong Bash trace khi dữ liệu còn có thể xuất hiện trong transcript, application log hoặc shell history.

## 72. Checklist vận hành: chẩn đoán được lỗi mà không lộ dữ liệu

1. **Đặt câu hỏi chẩn đoán rõ ràng** trước khi tăng mức trace.
2. **Xác định script/shell/runner thật** đang thực thi.
3. **Phân biệt Bash xtrace, verbose, app debug và CI logging**.
4. **Đừng bật `bash -x` toàn bộ job** có secrets.
5. **Chỉ bật `set -x` trong vùng đã review và không dùng dữ liệu nhạy cảm**.
6. **Dùng subshell/process riêng** để hạn chế thay xtrace settings của caller.
7. **Tắt xtrace ngay khi kết thúc vùng thử**, và xem launcher có bật lại không.
8. **Không mong `set +x` thu hồi thông tin đã ghi**.
9. **Không đặt secret vào `PS4` hoặc dùng `PS4` từ nguồn không tin cậy**.
10. **Quản lý `BASH_XTRACEFD` và file descriptors** theo contract Bash.
11. **Không set/unset `BASH_XTRACEFD=2` tùy tiện** vì có thể đóng stderr.
12. **Không coi redirect trace sang file là secret redaction**.
13. **Nếu cần file trace, tạo mới độc quyền và giới hạn ACL/mode từ đầu**.
14. **Tránh một `/tmp/trace.log` cố định trên shared root**.
15. **Không dump `env`, `set`, `declare -p` hoặc full arguments** khi có secrets.
16. **Không dùng `trap DEBUG` in `BASH_COMMAND`** cho vùng nhạy cảm.
17. **Phân biệt `set -e`/`pipefail` với xtrace**.
18. **Chụp mã thoát và `PIPESTATUS` đúng thời điểm**, không in raw inputs.
19. **Giữ stdout là data channel** nếu downstream parse JSON/CSV.
20. **Xem stderr cũng có thể bị runner/upload thu giữ**, không coi là riêng tư.
21. **Trong PowerShell, xác định debug mode và version thực tế**.
22. **Không bật `Set-PSDebug -Trace 2` cho xử lý credentials thật**.
23. **Dùng `Write-Debug`/`Write-Verbose` có allowlist message fields**.
24. **Giới hạn scope của `$DebugPreference` và khôi phục trạng thái**.
25. **Kiểm tra `Trace-Command` có thể hiện parameter values** trước khi dùng.
26. **Chỉ transcript vào private root có chính sách quyền và retention**.
27. **Không tin `Start-Transcript` là bộ lọc secret hoặc audit toàn vẹn**.
28. **Không vô hiệu hóa hệ thống audit được quản lý để tránh logging**.
29. **Không in `$Error` hoặc ErrorRecord đầy đủ nếu có dữ liệu riêng**.
30. **Với native PowerShell calls, chụp `$LASTEXITCODE` ngay**.
31. **Không dùng `Write-Host` để hiện bí mật với niềm tin console không được ghi**.
32. **Không đưa password/token vào CMD `echo`, `set` hoặc `%*` logs**.
33. **Không bật `echo on` cho batch có command credentials**.
34. **Nhận diện nhiều vòng parser khi qua `cmd /c` hoặc SSH**.
35. **Kiểm tra native tool verbose/debug settings** độc lập với shell.
36. **Không dùng raw `curl`/HTTP trace trên request thật chưa rà headers**.
37. **Kiểm tra Docker/Kubernetes/service/CI log collectors** và retention của từng sink.
38. **Không suy container temp bị xóa là central logs cũng bị xóa**.
39. **Xem CI masking chỉ là defense in depth**, không là authorization để in secrets.
40. **Đặt masking trước mọi xuất hiện có thể**, nhưng vẫn không log value nếu tránh được.
41. **Không gửi secret thật vào log để kiểm tra masking**; dùng fixtures giả.
42. **Phòng log injection** bằng structured field escaping và length limits.
43. **Không serialize toàn config/request/exception** mà không phân loại.
44. **Chọn log schema allowlist**, không theo danh sách “field chưa biết thì cứ in”.
45. **Tránh raw user path/URL với query credentials** trong error message.
46. **Định danh owner, ACL/RBAC và thời gian lưu** cho logs/artifacts.
47. **Review và redact trước khi chia sẻ logs với support/vendor**.
48. **Nếu phát hiện leak, thực hiện credential rotation và incident workflow** theo policy.
49. **Kiểm thử logs với dummy data có spaces, newline và special chars**.
50. **Tắt debug, xác minh log artifacts, ghi nhận kết luận và khôi phục cấu hình** sau điều tra.

### Đề xuất hồ sơ chẩn đoán tối thiểu

Một report hữu ích nhưng ít nhạy cảm thường có:

```text
run_id=<opaque-job-identifier>
component=<approved-name>
stage=<allowlisted-step>
runtime_version=<sanitized-version>
tool_version=<sanitized-version>
exit_code=<integer>
elapsed_ms=<nonnegative-integer>
result_schema=<expected-or-actual-schema-id>
secret_source=<source-type-only>
trace_mode=<off-or-scope-id>
```

Dùng ID đã kiểm tra không chứa PII; tránh copy toàn bộ command lines vào `component` hay `stage`. Đây là một **mẫu schema**, không phải log thật. Khi cần hiện thời gian, dùng timestamp UTC có timezone rõ và ghi nguồn clock nếu có nhiều hosts.

## 73. Câu hỏi tự kiểm tra và gợi ý đáp án

1. Trace khác một log event có cấu trúc ở đặc điểm gì?
2. Vì sao stdout “sạch” vẫn không bảo đảm script không lộ dữ liệu?
3. Hai môi trường nào có thể tự thu stderr mà script không biết?
4. Một trace file mode `0600` trên runner có chắc giữ quyền ấy sau upload CI không?
5. Vì sao cần xác định **giả thuyết lỗi** trước khi bật trace?
6. Có nên bật `bash -x` từ launcher của job chứa credentials thật không?
7. Bash `set -x` thường hiển thị lệnh ở giai đoạn trước hay sau expansion?
8. Dấu quote trong `"$TOKEN"` có làm token được ẩn khỏi xtrace không?
9. `set +x` có thể xóa những dòng đã ghi trước đó không?
10. Vì sao dùng subshell giúp giới hạn ảnh hưởng debug tới caller?
11. `PS4` chứa command substitution có vấn đề gì?
12. `BASH_XTRACEFD` được dùng để làm gì?
13. Vì sao cần cẩn thận khi unset `BASH_XTRACEFD=2`?
14. Nếu xtrace được chuyển khỏi stderr, stderr của child có tự được che không?
15. `set -v` có thể làm lộ loại thông tin nào mà xtrace có thể không hiện?
16. Vì sao `trap DEBUG` in `BASH_COMMAND` cũng cần bảo vệ?
17. `set -e` và `set -x` có thay thế nhau không?
18. `PIPESTATUS` trong Bash nên được chụp khi nào?
19. Vì sao `printf '%q'` không phải một bộ redaction?
20. Bash history và xtrace có thể lộ các phần khác nhau của cùng command ra sao?
21. PowerShell `Set-PSDebug -Trace 1` dùng để làm gì?
22. Lý do không bật `Set-PSDebug -Trace 2` cho credential-processing script?
23. `Write-Debug` có tự che secret được truyền vào message không?
24. Khi nào `Write-Verbose` hữu ích hơn một transcript đầy đủ?
25. `Trace-Command -Name ParameterBinding` có thể ghi thông tin gì?
26. `Start-Transcript` có phải log mọi byte của mọi child process không?
27. Vì sao `-NoClobber` không thay thế quyền thư mục transcript?
28. Tắt PowerShell script debug có tắt script block logging do admin cấu hình không?
29. Vì sao không nên in `$Error[0]` kèm tất cả properties vào ticket?
30. `$LASTEXITCODE` khác `$?` của PowerShell thế nào?
31. PowerShell `*>` có tự scrub bí mật khỏi streams không?
32. Vì sao `Write-Host` không phù hợp để in mật khẩu “chỉ cho người nhìn”?
33. CMD `@echo off` có ngăn mọi native executable in args không?
34. Vì sao dùng `set` không tham số để debug CMD có thể nguy hiểm?
35. CMD `%*` và giá trị của các biến môi trường có thể xuất hiện trong đâu?
36. Một process command line có thể bị quan sát dù không có shell trace không?
37. Vì sao `curl -v`/HTTP trace cần review trước khi chạy với token?
38. Tắt local xtrace có tự tắt remote SSH shell trace không?
39. Container bị xóa có chứng minh central logs bị xóa không?
40. CI masking có bảo đảm che một secret đã Base64/URL-encode không?
41. Mask được đăng ký sau một dòng lộ secret có tự bảo đảm xóa bản sao cũ không?
42. Vì sao không nên dùng secret thật để kiểm tra masking?
43. Log injection qua newline và ANSI control characters là vấn đề gì?
44. JSON escaping có đủ để cho phép log mọi input chứa PII không?
45. Vì sao regex thay tất cả token bằng `***` không đủ?
46. Allowlist schema log khác dump toàn object rồi redact ở đâu?
47. Những trường nào nên có trong một job failure event tối giản?
48. Khi chuyển log sang support ticket cần xem những rủi ro nào?
49. Khi phát hiện credential trong CI log, hành động nào thường cần xem xét?
50. Hãy mô tả quy trình điều tra job timeout có credentials mà không bật raw trace.

**Gợi ý đáp án theo nhóm:**

- **1–5:** Trace thường do shell/runtime sinh từ lệnh thực thi; stdout/stderr/debug/transcript/runner có các nguồn thu độc lập; mode file local không bảo đảm quyền của artifact; chẩn đoán cần mục tiêu cụ thể để giảm thu thập.
- **6–10:** Không bật `bash -x` toàn workflow có secret; xtrace thường hiển thị command sau expansion; quote bảo toàn args nhưng không redaction; `set +x` chỉ ảnh hưởng tương lai; subshell giới hạn side effects của shell options.
- **11–15:** `PS4` có expansion và có thể thực thi command substitution; `BASH_XTRACEFD` chuyển xtrace tới descriptor; dùng descriptor 2 sai có thể đóng stderr; child stderr độc lập; verbose `-v` có thể lộ raw source text.
- **16–20:** DEBUG trap/`BASH_COMMAND` là bề mặt log; `-e` chi phối một số hành vi lỗi, `-x` chỉ in trace; chụp `PIPESTATUS` ngay; `%q` escape được dữ liệu chứ không che; history có thể giữ lệnh nhập, xtrace có thể ghi value sau expansion.
- **21–25:** `Set-PSDebug` trace execution; mức chi tiết cao có thể ghi values; `Write-Debug`/Verbose chỉ an toàn khi tác giả chọn message sạch; ParameterBinding trace có thể hiện values của args.
- **26–30:** Transcript không là packet capture hoặc audit hoàn toàn; `-NoClobber` không cấp ACL; host/script-block logging có policy riêng; ErrorRecord có invocation/stack/data; `$LASTEXITCODE` numeric native status, `$?` PowerShell Boolean success.
- **31–35:** `*>` gom streams chứ không scrub; Write-Host vẫn có thể được capture; CMD echo off không ngăn child logs; `set` có thể dump environment; batch arguments/env có thể bị echo hoặc qua command line metadata.
- **36–40:** OS tools có thể xem process arguments theo quyền; HTTP verbose logs có headers/URLs; remote logs độc lập; central logs sống theo retention; CI masking không bảo đảm che encoding/transformation.
- **41–45:** Không giả rule mask xóa copies trước đó; dùng fixtures giả; newline/control injection làm giả log entries; JSON escaping chỉ bảo vệ cấu trúc, không thay classification; regex có gaps/transforms/sinks.
- **46–50:** Allowlist chọn field từ đầu; event thường chỉ cần run ID/stage/status/exit/duration/version nguồn đã lọc; support sharing cần RBAC/retention/PII review; leak cần scope, containment, có thể rotate/revoke và xử lý theo incident policy; debug timeout nên bắt đầu bằng metadata, test fixtures và targeted traces đã kiểm soát.

## 74. Kết luận

**Một trace tốt phải giúp xác định nơi script hỏng mà không tạo sự cố bảo mật mới.** Bash `set -x`, `bash -x`, `set -v` và `PS4` hỗ trợ quan sát luồng thực thi nhưng có thể ghi **giá trị đã mở rộng**. PowerShell `Set-PSDebug`, `Trace-Command`, `Start-Transcript`, error records và debug streams cung cấp nhiều kiểu chứng cứ khác nhau nhưng không tự che credentials. CMD, CI runners, container platforms, service managers và native network clients còn có **các nguồn logging riêng**.

Vì vậy hãy bắt đầu từ **exit code, step ID, thời gian, tool version, error type và kết quả đã được kiểm chứng**, thay vì in toàn bộ environment, arguments hoặc config. Chỉ mở trace trong một đoạn không nhạy cảm đã review, dùng giá trị giả khi tái hiện, bảo vệ log sinks bằng ACL/RBAC và retention, đồng thời nhớ rằng **masking là lớp dự phòng, không phải giấy phép để ghi secret**.

Nếu dữ liệu nhạy cảm đã xuất hiện, tắt trace là cần thiết nhưng **chưa đủ**: phải xác định nơi lưu các bản sao, ai đã có quyền đọc, thực hiện containment/credential rotation và xử lý theo chính sách tổ chức. Kết hợp quy tắc này với kiến thức về quoting, biến môi trường, PATH, luồng vào/ra, pipeline và mã thoát của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** sẽ giúp viết automation **dễ chẩn đoán, tái lập được và bảo vệ dữ liệu** trên Bash, PowerShell và các môi trường chạy khác.
