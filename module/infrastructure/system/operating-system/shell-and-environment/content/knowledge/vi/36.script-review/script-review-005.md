# Kiểm tra stdin, stdout, stderr và mã thoát

## 1. Vì sao review script phải nhìn vào bốn giao diện này?

Một script có thể chạy được trong terminal nhưng hỏng khi dùng trong pipeline, CI hoặc cron. Nguyên nhân không nhất thiết nằm ở thuật toán: script có thể **đọc sai nguồn stdin**, in log vào stdout khiến JSON parser lỗi, gửi lỗi vào kênh dữ liệu hoặc trả **mã thoát 0 khi công việc đã thất bại**.

Giả sử một bước nhận bản ghi, chuyển thành JSON và được gọi bởi chương trình khác:

```text
Producer ──stdin──> Script ──stdout──> Consumer
                         │
                         └──stderr──> Log / diagnostic collector
                         │
                         └──exit status──> Scheduler / parent process
```

Consumer cần dữ liệu hợp lệ, scheduler cần status trung thực, operator cần thông tin chẩn đoán không làm hỏng kết quả. Nếu script gộp tất cả vào một kênh, các hợp đồng đó bị phá.

Bài **“Kiểm tra stdin, stdout, stderr và mã thoát”** thuộc chương **Đánh giá script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module tập trung vào shell, đường dẫn, quoting, biến môi trường, các luồng, pipeline, mã thoát, Bash và PowerShell để tự động hóa công việc an toàn, dễ kiểm chứng. Bài này biến những kiến thức đó thành **quy trình review có tiêu chí PASS/FAIL và phép thử quan sát được**.

## 2. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Đọc một script và viết **hợp đồng stdin/stdout/stderr/exit status** ngắn gọn.
2. Chỉ ra khi nào stdin là pipe, file, terminal, closed stream hoặc dữ liệu rỗng.
3. Phân biệt dữ liệu text, bytes, EOF, encoding và record delimiters.
4. Kiểm tra stdout có giữ đúng schema và không chứa diagnostic noise.
5. Xác định stderr phục vụ cảnh báo/lỗi, nhưng **không** suy mọi dữ liệu stderr đều đồng nghĩa thất bại.
6. Phân biệt shell redirection, file descriptors, pipeline và process exit code.
7. Phát hiện Bash `$?` bị ghi đè, lỗi trong pipeline bị che và phạm vi thực của `set -e`.
8. Hiểu khác biệt PowerShell **object pipeline**, success/error/verbose/debug streams với byte streams của native command.
9. Phân biệt PowerShell `$?` với `$LASTEXITCODE`; CMD `%ERRORLEVEL%` với `$?` của Bash.
10. Lập bộ test success/failure/EOF/binary/encoding/timeout và đánh giá evidence sau mỗi case.
11. Ngăn leakage qua raw logs, xtrace hoặc stdout chứa secrets.
12. Gửi nhận xét code review cụ thể, có mức độ nghiêm trọng, chứng cứ và sửa chữa khả thi.

## 3. Bốn trục cần có trong một hợp đồng script

| Trục | Câu hỏi review | Hợp đồng ví dụ |
|---|---|---|
| stdin | Đọc từ đâu, đến EOF ra sao? | Nhận UTF-8 text qua pipe hoặc file được chỉ định |
| stdout | Chỉ chứa cái gì, theo format nào? | Một JSON object hợp lệ và newline kết thúc |
| stderr | Ghi loại thông tin nào? | Diagnostics không chứa secrets, có stage/code |
| exit status | Mã nào thể hiện thành công/lỗi? | 0 nếu output hợp lệ; khác 0 nếu xử lý thất bại |

Trước khi đọc từng dòng source code, phải biết **script được dùng như CLI trả dữ liệu**, **filter trong pipeline**, **command vận hành** hay **interactive prompt**. Những kiểu giao diện này có thể có quy ước khác nhau nhưng đều cần mô tả rõ.

Ví dụ, một CLI chạy thuần tương tác có thể hỏi người dùng qua terminal, còn một filter không được chặn vô hạn để chờ người dùng nhập thông tin khi stdin được redirect từ file rỗng.

## 4. Tại sao review hành vi thay vì chỉ xem cú pháp?

Hai đoạn đều hợp lệ về cú pháp Bash:

```bash
printf 'processing...\n'
printf '{"ok":true}\n'
```

và

```bash
printf 'processing...\n' >&2
printf '{"ok":true}\n'
```

Đoạn đầu **làm hỏng stdout nếu consumer chỉ chấp nhận JSON**, đoạn sau giữ stdout là dữ liệu và gửi message sang stderr. Tuy vậy stderr cũng có thể được collector lưu lại hoặc pipe tiếp; không dùng nó để in token, mật khẩu hay nội dung riêng.

Review cần chạy hoặc mô phỏng một consumer thật, thay vì chấp nhận câu trả lời “mình thấy output vẫn đẹp trong terminal”.

## 5. Mô hình file descriptor cơ bản trên Unix

Một process thông thường được khởi tạo với các descriptor chuẩn:

| Descriptor | Ký hiệu | Chức năng thường gặp |
|---|---|---|
| 0 | stdin | Nguồn dữ liệu vào |
| 1 | stdout | Kết quả tiêu chuẩn |
| 2 | stderr | Chẩn đoán, cảnh báo, lỗi |

Trên Unix, file descriptor là một tham chiếu tới một *open file description* hoặc đối tượng I/O như pipe, terminal hay socket. Shell redirection thay nơi các descriptor trỏ tới **trước khi process con được chạy** (theo cú pháp shell).

```mermaid
flowchart LR
    P["Producer"] -->|"pipe to fd 0"| S["Script/CLI"]
    S -->|"fd 1"| C["Consumer"]
    S -->|"fd 2"| L["Diagnostic sink"]
    S -->|"numeric status"| W["Parent / scheduler"]
```

Mã thoát **không phải** một file descriptor và không phải dòng text in ra. Parent/shell nhận status qua cơ chế wait/process APIs; in chuỗi “SUCCESS” lên stdout không biến exit code thành 0.

## 6. stdin là luồng, không phải “file bàn phím”

Dữ liệu stdin có thể đến từ:

- Terminal tương tác.
- Pipe từ một process khác.
- File được mở bằng redirection.
- Here-document hoặc here-string (tùy shell).
- Socket/IPC do launcher cung cấp.
- Một stream rỗng/được đóng, dẫn đến EOF ngay.
- `/dev/null` trên Unix; các tương đương trong runtime khác.

Script không nên giả stdin luôn cho phép hỏi người dùng. Khi stdin là pipe do CI cung cấp, một lệnh `read` có thể bị EOF ngay hoặc chờ lâu hơn dự kiến. Hợp đồng cần nêu: **có chấp nhận input rỗng không, chấp nhận stdin không phải TTY không và chờ đến lúc nào**.

## 7. stdout là giao diện máy đọc được khi có consumer

Nếu stdout có hợp đồng JSON, CSV, TSV hoặc NDJSON, mọi bytes đi qua descriptor 1 đều phải tuân hợp đồng.

```text
stdout mẫu hợp lệ (JSON Lines):
{"id":1,"status":"ok"}
{"id":2,"status":"ok"}

stdout sai nếu consumer chỉ chấp nhận JSON Lines:
Starting...
{"id":1,"status":"ok"}
Finished!
```

Một script chạy như filter nên thiết kế **data channel trước**: mỗi record encode ra sao, cuối dòng bằng gì, hành vi khi input lỗi, có được in partial output không, stream ordering và buffering có quan trọng không.

Đừng để `set -x`, `echo "debug"` hoặc progress bar ghi ngẫu nhiên vào stdout của CLI dữ liệu.

## 8. stderr không tự thể hiện thất bại

Một tool có thể in cảnh báo lên stderr nhưng vẫn hoàn thành với exit code 0. Ngược lại, một tool có thể trả khác 0 mà không in gì lên stderr.

```text
Case A: stdout=valid report; stderr="warning: optional cache missed"; exit=0
Case B: stdout=empty; stderr=empty; exit=2
Case C: stdout=partial report; stderr="parse error"; exit=1
```

Review phải dựa trên **exit status kết hợp với output contract**, không dùng quy tắc giản lược “stderr nonempty thì script fail”. Một số chương trình còn có legacy behavior ghi progress vào stderr ngay cả khi thành công.

Nhưng điều đó không có nghĩa stderr có thể in bất cứ gì: nếu CI collector và support ticket lưu stderr, cần phân loại thông tin nhạy cảm.

## 9. Exit status là kết quả điều khiển, khác output text

Trên phần lớn hệ Unix, status 0 thường biểu thị thành công và nonzero biểu thị một điều kiện lỗi/khác biệt theo hợp đồng của **command cụ thể**. Không phải mọi nonzero là “crash”: `grep` có thể dùng 1 để biểu thị không có match, ví dụ; `diff` dùng các mã phân biệt khác biệt và lỗi.

Với chương trình bị signal kết thúc, shell thường hiển thị status dạng `128 + signal number`, nhưng chi tiết và mã số không phải chuẩn chung cho mọi API/OS.

Một job có thể in “OK” rồi trả 1; đó là một contract mâu thuẫn nếu consumer tin text mà scheduler tin status. Quy tắc review: **trạng thái cuối cùng phải khớp ý nghĩa của output đã được công bố**.

## 10. Đầu ra có thể bị mất một phần khi job thất bại

Một command streaming có thể in được vài records rồi thất bại:

```text
stdout: record 1, record 2, record 3
stderr: invalid record 4
exit:   2
```

Đối với stream consumer, một số records đã tới và không thể “thu hồi” sau đó. Vì vậy cần quyết định rõ:

- **Streaming contract:** consumer xử lý được partial success hay dừng/retry theo offset?
- **All-or-nothing contract:** script tạo staging tạm, validate rồi mới publish; không để downstream đọc partial output.
- **Retry/idempotency:** làm sao tránh records bị xử lý hai lần?
- **Backpressure:** consumer ngừng đọc thì producer sẽ block hoặc nhận broken pipe thế nào?

Không tự viết mọi output vào `report.json` ngay từ đầu nếu người đọc có thể thấy file mới viết nửa chừng.

## 11. Mã lỗi cần gắn với ý nghĩa hành động

Một CLI có thể định nghĩa:

| Status | Ý nghĩa minh họa | Consumer nên làm gì |
|---|---|---|
| 0 | Công việc hoàn thành, output hợp lệ | Nhận dữ liệu |
| 2 | Dữ liệu đầu vào sai | Sửa input, không retry mù |
| 3 | Phụ thuộc/config không sẵn | Kiểm tra môi trường |
| 4 | Lỗi I/O không tạm thời | Điều tra filesystem/quyền |
| 5 | Phụ thuộc bên ngoài tạm lỗi | Retry có giới hạn khi phù hợp |

Đây là **bảng ví dụ của một tool giả định**, không có ý nghĩa universal. Một số tool dùng status 1 cho “không match”, 2 cho lỗi; PowerShell cmdlet còn có *non-terminating errors* không quy về một numeric status giống Bash.

Review nên tìm tài liệu exit-code contract của command được gọi, phân biệt lỗi có thể retry và lỗi input; đừng thay tất cả mã nonzero bằng 1 rồi đánh mất khả năng xử lý.

## 12. Review không có nghĩa log tất cả nội dung để debug

Khi phát hiện script bỏ qua lỗi, người review có thể đề nghị bật trace để xem arguments. Nhưng Bash `set -x` có thể in values sau expansion, PowerShell `Trace-Command` hoặc transcript có thể đưa credentials/path riêng vào log, native tool có thể in URL/headers lên stderr.

Để debug an toàn, ưu tiên:

```text
event=process_started tool=validator
event=process_failed stage=read_input exit_code=2
event=cleanup_completed
```

Không in `env`, raw input chứa PII, bearer token hoặc toàn bộ error object chưa phân loại. Log collector không phải secret store.

## 13. Chu trình review có chứng cứ

```mermaid
flowchart TD
    A["Xác định CLI contract"] --> B["Review input sources/EOF"]
    B --> C["Review stdout format và FD routing"]
    C --> D["Review stderr/error metadata"]
    D --> E["Review exit status propagation"]
    E --> F["Kiểm thử success/failure/edge cases"]
    F --> G{"Đạt contract?"}
    G -->|"Không"| H["Nhận xét với reproduction và fix"]
    H --> F
    G -->|"Có"| I["Ghi evidence + remaining risks"]
```

Một nhận xét code review có ích cần nêu **dòng logic gây lỗi, input tái hiện, stdout/stderr thực tế, status mong đợi và thay đổi tối thiểu**. Đừng chỉ nói “hãy cải thiện error handling”.

## 14. Review hợp đồng stdin trước khi chọn cách đọc

Với một script nhận dữ liệu từ stdin, hãy trả lời:

| Câu hỏi | Ví dụ contract cần viết |
|---|---|
| Dữ liệu đến từ pipe/file/terminal? | Ưu tiên pipe, cho phép file qua option riêng |
| Phân tách records bằng gì? | Newline `\n`, không tự split theo spaces |
| Dữ liệu được encode theo gì? | UTF-8, không có BOM hoặc BOM được xử lý |
| Có chấp nhận input rỗng? | Input rỗng tạo output rỗng, status 0 |
| Đâu là giới hạn dung lượng? | Stream theo từng dòng, không đọc vô hạn vào RAM |
| Input invalid thì sao? | Ghi diagnostic stderr, trả code 2 |
| Input thiếu newline cuối? | Xử lý record cuối đúng contract |
| Có cần tương tác TTY không? | Không; chế độ batch không đòi prompt |
| Khi consumer dừng sớm? | Ngừng producer hoặc xử lý broken pipe |

Nếu không có câu trả lời, test với một file “đẹp” duy nhất chưa chứng minh script là một filter có thể tích hợp.

## 15. EOF không phải là một ký tự nằm trong nội dung

EOF là trạng thái khi đọc luồng mà không còn bytes, không đồng nhất với dòng trống hay ký tự newline.

```text
Input A: bytes "alpha\nbeta\n"
Input B: bytes "alpha\nbeta"
Input C: bytes ""
Input D: bytes "\n"
```

A có hai dòng kết thúc bằng newline; B có record cuối không có newline; C là zero-byte input; D là một dòng **rỗng** kết thúc bằng newline.

Review phải hỏi parser có muốn coi B là record hợp lệ không, và C có ý nghĩa success empty dataset hay missing required data. Một vòng `while read` viết thiếu phần xử lý record cuối có thể làm rơi `beta` của B.

## 16. Bash: đọc từng dòng, giữ spaces và backslashes

Một mẫu Bash cho text line records:

```bash
#!/usr/bin/env bash
set -euo pipefail

while IFS= read -r line || [[ -n "$line" ]]; do
    printf 'record_bytes=%s\n' "${#line}"
done
```

`IFS=` tránh loại bỏ whitespace đầu/cuối do `read` theo IFS; `-r` tránh diễn giải backslash như escape. Điều kiện phụ `[[ -n "$line" ]]` cho phép xử lý record cuối không có newline. **Dữ liệu ví dụ phải là text**, không chứa NUL; Bash variables không lưu NUL bytes theo cách an toàn cho binary.

`${#line}` đếm độ dài chuỗi theo semantics locale của Bash, **không phải chắc chắn số bytes UTF-8**. Vì vậy tên event `record_bytes` trong ví dụ sẽ gây hiểu nhầm trên locale multibyte: khi review, đổi thành `record_length` hoặc dùng API đếm bytes rõ ràng nếu contract thực sự đòi bytes.

## 17. Sửa ngay một trường log sai đơn vị đo

Dòng:

```bash
printf 'record_bytes=%s\n' "${#line}"
```

có thể chạy nhưng **tên field sai** đối với chữ có dấu ở locale UTF-8. Bản sửa phù hợp nếu chỉ cần độ dài theo Bash:

```bash
printf 'record_length=%s\n' "${#line}" >&2
```

Chuyển event sang stderr cũng bảo vệ stdout nếu script là một filter trả dữ liệu. Đây là một bài review quan trọng: **đầu ra đúng cú pháp chưa chắc đúng nghĩa/đúng kênh**.

Nếu mục tiêu đo bytes thực sự, dùng một API/lệnh đếm byte stream có contract rõ, không lấy string length rồi đổi tên giả.

## 18. Bash: parser dòng đúng không tự phù hợp binary stream

Text line parser với `read`/`printf '%s'` không phải là pipeline binary-safe:

- Bash variables không thể chứa NUL một cách toàn vẹn.
- Locale có thể thay semantics của length, case conversion hoặc pattern.
- Chuyển bytes qua command substitution có thể loại newline cuối.
- `echo` không có behavior portable cho mọi chuỗi bắt đầu bằng `-n` hoặc có backslashes.
- Consumer có thể cần exact bytes, không muốn thêm newline.

Nếu contract là **binary passthrough**, đơn giản dùng `cat` hoặc API stream bytes là hợp lý hơn tự đọc từng dòng:

```bash
# Dùng khi ý nghĩa là chuyển nguyên bytes stdin sang stdout.
cat
```

Bash script ở trên chỉ gọi external `cat`; vẫn phải kiểm tra status, stderr và hành vi broken pipe. Không in “starting” lên stdout nếu đang passthrough bytes.

## 19. NUL-delimited filenames và dấu newline trong tên file

Trên Unix, tên file có thể chứa newline/tab/spaces, nhưng không có NUL. Khi pipeline truyền **danh sách filename**, định dạng newline-delimited có thể không phân biệt được một filename có newline.

Với producer và consumer hỗ trợ, NUL delimiter an toàn hơn cho danh sách path:

```bash
# Mẫu vòng đọc NUL-delimited (Bash):
while IFS= read -r -d '' file; do
    printf 'received one filename with %s characters\n' "${#file}" >&2
done
```

`read -d ''` dùng một NUL delimiter trong Bash, không portable cho mọi `/bin/sh`. **Không** đưa `$file` vào `rm -rf` hoặc một lệnh phá hoại mà không xác nhận ownership; đọc filename chính xác chỉ giải quyết ranh giới đối số, không cấp quyền xóa.

## 20. stdin không phải terminal: phát hiện TTY đúng chỗ

Bash có thể dùng:

```bash
if [[ -t 0 ]]; then
    printf 'stdin_is_tty=true\n' >&2
else
    printf 'stdin_is_tty=false\n' >&2
fi
```

`-t 0` kiểm tra descriptor stdin có kết nối tới terminal không. Khi false, stdin có thể là file, pipe, socket hoặc rỗng; **không** suy là luôn có dữ liệu. Khi true, script vẫn không nên yêu cầu interactive input nếu chạy trong chế độ noninteractive theo hợp đồng.

Một script batch tốt nên có option rõ như `--non-interactive` hoặc xử lý EOF một cách có chủ đích; không gọi prompt vô thời hạn khi nguồn dữ liệu bị đóng.

## 21. Một command đọc stdin trước khiến command sau thiếu dữ liệu

Ví dụ giả định:

```bash
# MẪU DỄ SAI nếu hai command cùng cần toàn bộ input:
# validator <&0
# transformer <&0
```

stdin là luồng được tiêu thụ. Nếu `validator` đọc đến EOF, `transformer` không thể tự đọc lại từ cùng pipe.

Các lựa chọn thiết kế tùy contract:

1. Dùng validator/transformer kết hợp trong **một lượt streaming**.
2. Tạo staging file **an toàn** khi cần đọc lại, có size/retention limits.
3. Dùng `tee` để nhân luồng khi consumer/protocol cho phép, nhưng không giả tách kênh tự động cho một pipeline nhiều tiến trình.
4. Dùng file input có khả năng seek nếu việc đọc lại là một yêu cầu.
5. Cung cấp explicit input path thay vì ngầm đọc cùng fd nhiều lần.

Khi review, tìm mọi lệnh có thể đọc fd 0, kể cả `ssh`, `cat`, CLI prompts và subprocess nhận stdin thừa kế không mong muốn.

## 22. Pipeline và backpressure: consumer có thể khiến producer block

Trong pipeline:

```bash
producer | transformer | consumer
```

mỗi bước có thể xử lý nhanh/chậm khác nhau. Nếu consumer ngừng đọc, pipe buffer có thể đầy, producer block hoặc gặp broken pipe khi reader đóng. Lỗi này có thể là **hành vi bình thường** với command cố ý lấy một phần output, như `head`, hoặc là dấu hiệu hỏng pipeline nếu lẽ ra phải nhận đủ dữ liệu.

Review cần nêu: producer có xử lý `SIGPIPE`/`EPIPE` phù hợp không; script có phân biệt consumer chủ động kết thúc sớm với lỗi ghi; pipeline status được lấy ra sao? Không chèn `sleep` ngẫu nhiên để “sửa” một vấn đề backpressure.

## 23. Không trộn prompts hoặc progress vào stdout của filter

Một script có thể cố:

```bash
printf 'Enter API key: '
IFS= read -r api_key
```

Nếu stdout đang đi vào JSON parser, prompt trở thành dữ liệu rác. Nếu stdin là pipe, `read` có thể ăn mất record đầu tiên thay vì password. Cả hai vi phạm contract.

Với command thực sự interactive, giao thức có thể mở `/dev/tty` trên Unix khi được phép và kiểm tra khả dụng; trong automation, nên dùng kênh cung cấp credentials phù hợp thay vì hỏi qua stdin dữ liệu. Không lưu `api_key` vào raw trace.

Phương án review: **tách chế độ interactive và filter**; fail-fast rõ lỗi nếu thiếu cấu hình ở batch mode, không đoán nguồn input.

## 24. Input redirection có thể vô tình làm sai nguồn dữ liệu

Trong Bash:

```bash
tool < input.txt
tool < /dev/null
producer | tool
```

Ba invocation có thể tạo dữ liệu khác nhau cho cùng `tool`. Một review cần test file/pipe/EOF riêng; cũng cần xem **thư mục làm việc** vì `input.txt` là relative path và CI/cron có cwd khác terminal.

Khi filename có spaces hoặc bắt đầu bằng dấu `-`, quote và dùng option end-of-options nếu CLI hỗ trợ. Trong redirection `< "file name.txt"`, shell mở file trực tiếp, không đi qua parser option của tool.

## 25. Locale và encoding có thể đổi record interpretation

`LC_ALL`/`LANG`, console code page, UTF-8 BOM, CRLF và ký tự Unicode đều ảnh hưởng một số tools. Với data contract chặt:

- Nêu encoding cụ thể, thường UTF-8.
- Test input có chữ Việt, dấu cách, tabs và ký tự Unicode.
- Test CRLF vs LF nếu consumer cần phân biệt.
- Test invalid byte sequences và quyết định fail/replace rõ ràng.
- Không dựa vào `sort` hoặc case conversion mặc định locale nếu cần deterministic output.
- Với binary, sử dụng API bytes thay vì text decoding vô thức.

PowerShell pipelines thường truyền **objects/text**, không tương đương tự động với raw Unix byte pipe; phần sau sẽ review riêng.

## 26. Danh sách lỗi stdin thường gặp khi review

| Dấu hiệu | Vì sao có vấn đề | Kiểm tra nên thêm |
|---|---|---|
| `read line` không `IFS=`, thiếu `-r` | Trim/sửa backslashes | Leading spaces, backslash |
| `while read` mất record cuối | Không xử lý EOF thiếu newline | File không có newline cuối |
| Dùng `$(cat file)` cho binary | NUL/newline/size có thể bị thay | Binary fixture |
| Đọc stdin hai lần từ pipe | Luồng không seek lại | Validator rồi transformer |
| Prompt lúc chạy CI | Không có TTY, pipeline có thể treo | stdin=/dev/null |
| Không kiểm tra read failure | Lỗi I/O bị biến thành EOF | Fault injection |
| Dùng newline làm path delimiter | Filename có newline | NUL-delimited list |
| Input locale không xác định | Text parse khác giữa host | Cố định encoding/locale theo contract |
| Tool con thừa kế stdin | Ăn mất data của bước chính | Redirect fd 0 rõ ràng |
| Không giới hạn record size | Exhaustion/bộ nhớ | Long-record fixture và limit |

## 27. Review stdout như một API công khai của script

Nếu consumer đọc stdout, mỗi byte của luồng này là một phần giao diện. Khi review, đặt câu hỏi:

1. Script có in header/progress/debug bằng `echo` trước dữ liệu không?
2. Format là một JSON document, NDJSON, CSV hay plain text?
3. Có newline cuối không? Nếu có, là một dấu newline hay nhiều?
4. Nếu không có records, stdout rỗng hay một JSON array `[]`?
5. Nếu gặp error ở record giữa, có in partial output không?
6. Output order có ổn định không, hay phụ thuộc parallel completion?
7. Encoding, locale, line endings có được xác định không?
8. Script có thêm ký tự ANSI/color nếu stdout không phải terminal?
9. Có output size limits hay consumer có thể dừng đọc sớm?
10. Dữ liệu có bị leak qua progress/errors không?

Một script in `{"ok":true}` nhưng có một dòng “done” phía sau có thể vẫn được con người hiểu, nhưng **không phải một JSON document duy nhất**.

## 28. Bash: `printf` dự đoán được hơn `echo`

`echo` có khác biệt implementations khi argument bắt đầu `-n` hoặc có backslashes. `printf` có format string rõ ràng:

```bash
value='-n \ sample'
printf '%s\n' "$value"
```

**Không** dùng user-controlled string làm format trực tiếp:

```bash
# Không nên: format lấy từ input chưa tin cậy.
# printf "$value"
```

Nếu `value` chứa `%s`/`\n`, nó có thể thay behavior của format parsing. Review yêu cầu dùng format constant `'%s\n'` và truyền data làm argument. Đây là cách giữ nguyên giá trị theo contract text và tránh một nguồn lỗi output khó thấy.

## 29. Bash: stdout dữ liệu và stderr diagnostic

Một mẫu đúng kênh:

```bash
#!/usr/bin/env bash
set -euo pipefail

printf 'stage=load status=started\n' >&2
printf '{"records":2,"status":"ok"}\n'
printf 'stage=load status=completed\n' >&2
```

Nếu stdout được capture, nó chỉ chứa JSON. Nhưng stderr vẫn được ghi bởi CI/log collector; **không in secrets** hoặc toàn bộ input ở đây.

Để test, dùng hai file khác nhau trong một thư mục thử nghiệm:

```bash
bash ./example.sh > output.json 2> diagnostics.log
```

Đây là hình thức invocation; `example.sh` chỉ là file minh họa. Mỗi redirect tạo/truncate file tại cwd của caller, nên khi dùng thật phải tạo nơi ghi an toàn, kiểm tra quyền và tránh overwrite dữ liệu quan trọng.

## 30. Thứ tự redirection trong Bash quyết định điểm đến

Hai lệnh sau **khác nhau**:

```bash
command > output.log 2>&1
command 2>&1 > output.log
```

Với lệnh thứ nhất, shell redirect stdout vào `output.log` rồi nhân bản descriptor 2 tới **đích đang được fd 1 trỏ đến**, nên stdout/stderr cùng đi vào file.

Với lệnh thứ hai, fd 2 trước tiên được nhân bản tới **đích cũ của fd 1** (thường terminal), rồi fd 1 mới được redirect vào file; stderr vì thế vẫn ra terminal nếu không bị launcher chuyển hướng trước.

`2>&1` là phép **sao chép kết nối descriptor tại thời điểm đó**, không tạo quan hệ động rằng fd 2 luôn theo fd 1 về sau.

## 31. Bài quan sát redirection chỉ dùng data giả

Có thể kiểm tra bằng một Bash process nhỏ:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > both.log 2>&1
```

Kết quả `both.log` chứa cả OUT và ERR (thứ tự thường như script in, nhưng khi dùng process/buffering thực tế không giả thứ tự tuyệt đối giữa hai luồng). Bài tạo **một file ở cwd**, chỉ nên chạy trong thư mục test; không chạy nơi có file `both.log` thật cần giữ.

So sánh trong môi trường thử:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > only-out.log
```

Nếu fd 1 ban đầu là terminal, ERR vẫn xuất hiện ở terminal và only-out.log chứa OUT. Không dùng các lệnh này để khẳng định host/CI luôn giữ stderr/stout riêng, vì collector có thể đã gộp ở tầng khác.

## 32. `|&` và `2>&1 |` có ý nghĩa về kênh

Bash hỗ trợ `|&`, thường tương đương việc pipe cả stdout/stderr của command trái sang stdin của command phải, với các quy tắc redirection của Bash.

```bash
# Minh họa việc gộp output:
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' 2>&1 | cat
```

Consumer `cat` sẽ nhận cả DATA và WARN. Nếu consumer thực sự cần **chỉ dữ liệu**, cách gộp này phá hợp đồng. Đừng dùng `2>&1 | jq ...` khi stderr có thể chứa cảnh báo: JSON parser sẽ gặp dòng không phải JSON.

**Dùng merge streams khi chủ đích là hiển thị/log tổng hợp**, không khi cần bảo toàn một data protocol.

## 33. Review `tee`: nhân bản stdout cũng có thể nhân bản thông tin nhạy cảm

Trong Bash:

```bash
producer | tee capture.txt | consumer
```

`tee` nhận data từ stdin, ghi ra file và stdout. Nếu stdout chứa credentials hoặc PII, `capture.txt` trở thành **một bản sao dữ liệu cần bảo vệ**, không phải log an toàn tự động.

Ngoài ra, pipeline status có thể chỉ phản ánh `consumer` nếu không bật cơ chế ghi nhận các stage khác. Review cần kiểm tra khi `tee` lỗi ghi file: script có biết thất bại không? Nếu `consumer` dừng đọc sớm, `tee` và producer có xử lý broken pipe đúng không?

Trong bài, `producer` và `consumer` là tên minh họa, không phải executables mặc định có sẵn.

## 34. Đừng coi stdout/stderr đã “cách ly” nếu collector gộp lại

Một application có thể dùng descriptor 1 cho JSON và descriptor 2 cho diagnostics. Nhưng khi chạy trong CI, service manager hoặc container runtime, cả hai có thể được thu vào **cùng job log**.

Tách luồng trong code giúp consumer máy đọc được, nhưng không thay:

- ACL/RBAC của log viewer.
- Redaction/retention rules.
- Thứ tự hiển thị giữa streams.
- Quy định in secrets, raw requests, URLs hoặc environment.
- Quyền sở hữu file transcript/debug.
- Logging độc lập của native child.

Review **cả luồng logic trong source** và **đường đi thực tế trong deployment** nếu thông tin nhạy cảm quan trọng.

## 35. stdout và stderr có buffering khác nhau

Khi in vào terminal, text có thể xuất hiện ngay; khi redirect sang file/pipe, runtime có thể buffer output khác. stdio của nhiều runtime dùng line-buffering hoặc block-buffering theo TTY và configuration.

Nếu script chạy:

```text
write stdout "A"
write stderr "warning"
write stdout "B"
```

rồi logger gộp hai streams, thứ tự nhận được có thể không phản ánh chính xác thứ tự gọi ở source. Không dùng thứ tự giữa stderr và stdout từ hai FDs độc lập để suy một happens-before tuyệt đối.

Nếu protocol yêu cầu ordering chặt, dùng một channel event có sequence numbers, flush policy, hoặc một single writer có framing; không trộn logs và data channel chỉ để xem dòng nào trước.

## 36. Chuyển stdout sang file không có nghĩa file đã được publish đúng

Ví dụ:

```bash
producer > report.json
```

Shell có thể tạo/truncate `report.json` **trước khi producer chạy**, kể cả producer thất bại ngay sau đó. Người đọc có thể thấy file rỗng hoặc partial. Với dữ liệu quan trọng:

```text
secure temp creation
  → write to staging
  → confirm process exit and validate schema
  → publish with authorized collision policy
  → cleanup staging
```

Atomic creation của staging không tự bảo đảm atomic publish; rename giữa volumes có thể không atomic; persistence sau power loss còn cần sync theo filesystem contract. Review phải xem output lifecycle, không chỉ redirect syntax.

## 37. stdout binary cần giữ nguyên bytes, không qua text conversions vô tình

Nếu một CLI truyền ảnh, archive, protobuf hoặc compressed bytes qua stdout, một bước `Write-Output`, `echo`, text decoding hoặc newline addition có thể phá dữ liệu.

```text
Binary producer → raw byte pipe → binary consumer
```

Ở Bash, redirect/pipeline với native commands thường truyền bytes, nhưng nếu chèn `read`/`printf` xử lý biến shell thì không còn binary-transparent. Trong PowerShell, pipeline là object pipeline và behavior của native stdout/redirection phụ thuộc phiên bản; cần test byte-for-byte trên runtime đích.

Không dùng “nhìn output trong terminal thấy đúng” làm chứng cứ cho dữ liệu binary; so sánh bytes/hash bằng fixture không nhạy cảm.

## 38. stdout không phải nơi để báo lỗi rồi trả status 0

Anti-pattern:

```bash
#!/usr/bin/env bash
if false; then
    printf '{"ok":true}\n'
else
    printf 'ERROR: processing failed\n'
fi
```

Script ở trên có thể kết thúc với status **0** vì `printf` cuối thành công, dù bước `false` cố ý fail. Một consumer nhận text “ERROR” trên stdout nhưng scheduler thấy success.

Bản sửa:

```bash
#!/usr/bin/env bash
if false; then
    printf '{"ok":true}\n'
else
    rc=$?
    printf 'stage=process status=failed code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Lỗi phải ra diagnostic channel và status phải khớp. Trong real CLI, status code của dependency có thể cần được ánh xạ theo contract của script, không nhất thiết lộ nguyên mã của tool dưới tầng.

## 39. stderr cũng có thể bị ứng dụng ghi thành JSON hoặc cấu trúc khác

Một số tools cung cấp machine-readable diagnostics qua stderr dưới dạng JSON events. Không mặc định stderr phải là plain text. Review cần kiểm tra schema cho cả hai luồng nếu được công bố.

Ví dụ:

```text
stdout: {"result":"ok"}
stderr: {"event":"warning","code":"CACHE_MISS"}
exit:   0
```

Điều này có thể hợp lệ khi được mô tả rõ. Nhưng khi script bao bọc một native tool, không được tự append một dòng text vào một stderr JSON protocol rồi khiến collector parse fail.

## 40. stderr là dữ liệu chẩn đoán, cũng cần bounded size

Một lỗi có thể tạo stack trace hàng MB hoặc lặp warnings vô hạn. CI logs có quotas và truncation; thu toàn bộ stderr vào memory có thể làm test/harness hết RAM.

Review yêu cầu:

- Giới hạn kích thước log và thời gian thu.
- Ghi lỗi dạng event có IDs và stage.
- Phân loại/ẩn credentials, URL queries và object dumps.
- Phân biệt diagnostic truncation với application failure.
- Không in terminal control sequences từ untrusted input.
- Có cơ chế lưu full detail **riêng và được cấp quyền** nếu thực sự cần.

Khi log bị cắt, một “không thấy error” chưa thể chứng minh script không phát sinh error.

## 41. Color, carriage return và terminal control characters

Một CLI có thể in ANSI color codes, progress spinner với `\r` hoặc những escape sequences nhằm cập nhật cùng dòng. Điều này có thể hữu ích cho terminal, nhưng phá schema nếu gửi vào pipe/file.

Tùy ứng dụng, review nên yêu cầu **tắt color/progress khi stdout không phải TTY**, hoặc hỗ trợ option `--no-color`/`--quiet`; không tự đoán mọi CLI có option đó.

Nếu dữ liệu đến từ user, in raw control characters còn tạo nguy cơ *log injection* hoặc đánh lừa log viewer. Structured logging cần escape control chars và dùng allowlist fields.

## 42. Bảng anti-pattern stdout/stderr

| Đoạn code hoặc hành vi | Lỗi contract | Hướng sửa |
|---|---|---|
| `echo debug` trước JSON | stdout bị trộn diagnostics | Ghi stderr hoặc tắt |
| `tool 2>&1` rồi parse JSON | Error text vào data channel | Giữ fd 2 riêng |
| `cmd >file 2>&1` dùng làm output API | Data/log bị trộn | Hai file/kênh theo purpose |
| `cmd 2>&1 >file` mà kỳ vọng gộp | Sai thứ tự FD | Xác định redirect left-to-right |
| `echo "$binary"` | Mất bytes/NUL, thêm newline | Raw stream API |
| `printf "$input"` | Input bị xem là format | `printf '%s' "$input"` |
| `tee` ghi private data ra file chung | Tạo bản sao sensitive | Kiểm soát nơi lưu và quyền |
| Ghi thẳng final output path | Có partial output | Stage, validate, publish |
| Progress với ANSI khi stdout là pipe | Consumer parser lỗi | Disable progress khi non-TTY |
| Stderr quá lớn | Truncation/resource exhaustion | Bounded diagnostics |
| Log raw exception/config | Rò secrets/PII | Allowlists, restricted details |
| Dùng stderr nonempty làm test failure | Warning hợp lệ bị coi lỗi | Kiểm tra status + schema |

## 43. Review trạng thái cuối của một Bash script

Nếu không có `exit N` tường minh, Bash thường kết thúc với status của command cuối cùng đã thực thi (với các quy tắc liên quan traps/functions). Ví dụ:

```bash
#!/usr/bin/env bash
false
printf 'done\n'
```

Dòng `false` trả nonzero, nhưng `printf` chạy thành công nên status cuối có thể là 0. Điều này dễ gặp trong cleanup/logging: job chính fail, đoạn in “đã hoàn tất” vô tình che mất mã lỗi.

Trong code review, tìm mọi `exit`, `return`, `$?`, `if`, `&&`/`||` và lệnh in cuối; viết bảng đường điều khiển: **trên mỗi nhánh, command nào quyết định status cuối?**

## 44. Chụp `$?` ngay sau command cần kiểm tra

Trong Bash, `$?` là numeric status của command/pipeline vừa hoàn tất. Nó có thể bị lệnh tiếp theo thay đổi:

```bash
false
rc=$?
printf 'status=%s\n' "$rc" >&2
exit "$rc"
```

Trình tự trên giữ status gốc của `false`. Nhưng nếu giữa `false` và `rc=$?` có `printf` hoặc một lệnh gán/kiểm tra khác, mã đã không còn phản ánh `false`.

Trong script thật dùng `set -e`, gọi `false` ở top-level có thể khiến shell thoát ngay trước khi chụp; dùng `if command; then ... else rc=$? ... fi` để xử lý thất bại có chủ ý rõ ràng.

## 45. Vì sao `if ! command; then rc=$?` là một bẫy?

Ví dụ:

```bash
if ! false; then
    rc=$?
    printf 'observed=%s\n' "$rc"
fi
```

`!` đã **đảo** status của `false` trong biểu thức điều kiện. Khi nhánh `then` chạy, `$?` thường là 0, không phải code gốc của `false`.

Nếu muốn giữ code thật:

```bash
if false; then
    printf 'operation=ok\n' >&2
else
    rc=$?
    printf 'operation=failed code=%s\n' "$rc" >&2
fi
```

Đây là lỗi review thường gặp bởi code có vẻ xử lý failure nhưng lại lưu nhầm status.

## 46. `set -e` không phải error-handling contract hoàn chỉnh

`set -e` (errexit) có nhiều ngoại lệ theo ngữ cảnh, trong đó có tests của `if`, một số thành phần pipeline và danh sách `&&`/`||`. Một function có lệnh thất bại cũng có thể tiếp tục khi function được gọi trong ngữ cảnh mà errexit bị bỏ qua.

```bash
#!/usr/bin/env bash
set -e

do_work() {
    false
    printf 'still reached in some conditional contexts\n'
}

# Không thực thi trong ví dụ này:
# if do_work; then
#     printf 'function looks successful\n'
# fi
```

Nếu một bước là critical, review yêu cầu **xử lý status tường minh tại call site**, không chỉ thêm `set -e` rồi tuyên bố mọi lỗi đã được bắt. Không dùng errexit để thay cleanup/rollback contract.

## 47. Bash pipeline mặc định có thể che lỗi stage đầu

Bash pipeline:

```bash
false | true
printf 'pipeline_status=%s\n' "$?"
```

Khi `pipefail` tắt, status của pipeline thường là status của **command cuối**, vì vậy ở ví dụ trên có thể là 0 dù `false` fail.

Bật Bash `pipefail`:

```bash
set -o pipefail
false | true
rc=$?
printf 'pipeline_status_with_pipefail=%s\n' "$rc"
```

Với `pipefail`, pipeline trả status nonzero của command thất bại ở phía phải nhất (hoặc 0 nếu mọi stage thành công), theo semantics Bash. Một pipeline parse/filter dữ liệu có thể bị mất records nếu upstream fail mà downstream vẫn trả 0.

`pipefail` **không là option bắt buộc** của mọi POSIX `sh`; không đổi shebang sang `/bin/sh` rồi dùng `set -o pipefail` mà không kiểm tra shell.

## 48. Bash `PIPESTATUS` cho biết status của từng stage

Nếu cần biết chính xác stage nào thất bại, Bash cung cấp array `PIPESTATUS`:

```bash
false | true | true
stages=("${PIPESTATUS[@]}")
printf 'stage0=%s stage1=%s stage2=%s\n' "${stages[0]}" "${stages[1]}" "${stages[2]}"
```

Kết quả thường là `stage0=1 stage1=0 stage2=0`. Đọc `PIPESTATUS` **ngay sau pipeline**, trước một command mới: `printf`, `echo` hay một assignment khác đều có thể thay trạng thái được shell ghi nhận. Assignment đầu tiên vào `stages` lưu bản sao để dùng ở những dòng sau.

`PIPESTATUS` là Bash-specific; script yêu cầu POSIX `sh` cần thiết kế khác nếu phải kiểm tra từng stage.

## 49. Một lệnh logging cũng có thể làm mất `PIPESTATUS`

Anti-pattern:

```bash
false | true
printf 'pipeline finished\n' >&2
codes=("${PIPESTATUS[@]}")
```

Lúc gán `codes`, `PIPESTATUS` phản ánh command `printf` vừa chạy, **không còn đầy đủ mã lỗi của pipeline ban đầu**. Cách sửa:

```bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'first=%s last=%s\n' "${codes[0]}" "${codes[1]}" >&2
```

Review không chỉ tìm `pipefail` có được bật không, mà còn kiểm tra **thời điểm chụp status**. Những tests cho pipeline cần đối chiếu từng stage với kết quả stdout/stderr.

## 50. POSIX sh: khi không có `PIPESTATUS` hoặc `pipefail`

Bash-specific features như `PIPESTATUS` không có trong POSIX `sh`. Một script cần chạy bằng `/bin/sh` không được sử dụng `[[ ... ]]`, array syntax hoặc `PIPESTATUS` nếu không có compatibility layer.

Một cách thiết kế portable hơn là:

- Tránh ghép các bước critical vào pipeline khi phải kiểm tra code riêng.
- Lưu output vào một staging file an toàn rồi gọi bước tiếp theo, kiểm tra từng status.
- Hoặc dùng một helper được hỗ trợ có contract rõ về pipeline error propagation.
- Khi environment bảo đảm Bash, khai báo Bash shebang và test shell version.

Không khuyên thay mọi pipeline thành file tạm nếu dữ liệu nhạy cảm/khối lượng lớn mà không có ownership, ACL, quotas và cleanup.

## 51. Command substitution có thể che exit status

Xét:

```bash
result="$(false)"
rc=$?
printf 'command_substitution_status=%s\n' "$rc"
```

Ở đây assignment đơn thuần thường phản ánh status của command substitution. Nhưng nếu trộn declaration builtin:

```bash
# DỄ CHE LỖI:
# local result="$(false)"
```

thì status của `local` có thể là 0 dù `false` fail.

Cách review/sửa rõ ràng trong function Bash:

```bash
check_value() {
    local result
    if result="$(false)"; then
        printf 'result=%s\n' "$result"
    else
        local rc=$?
        printf 'subcommand_failed=%s\n' "$rc" >&2
        return "$rc"
    fi
}
```

Đoạn function tự chứa nhưng không được gọi tự động. Quy tắc là **không gộp declaration và command substitution khi muốn kiểm tra status của command bên trong**.

## 52. `$(...)` còn có thể sửa dữ liệu stdout

Ngoài status, command substitution có thể **loại bỏ các newline cuối** của stdout. Vì vậy:

```bash
content="$(printf 'a\n\n')"
printf 'length=%s\n' "${#content}"
```

không lưu nguyên hai newline cuối. Nếu tool có binary bytes, NUL, dữ liệu lớn hoặc newline có ý nghĩa, dùng direct pipe/redirect hoặc byte streams thay vì command substitution.

Review cần xem **đầu ra có bị thay hình dạng** khi đi qua biến shell, không chỉ code command chạy thành công.

## 53. Background child: status đến khi `wait`, không phải khi spawn

Bash:

```bash
sleep 1 &
pid=$!
if wait "$pid"; then
    printf 'owned_child=completed\n' >&2
else
    rc=$?
    printf 'owned_child=failed code=%s\n' "$rc" >&2
fi
```

`$!` là PID/job gần nhất do shell khởi chạy ở background theo semantics Bash. Một command spawn thành công chưa chứng minh child **đã hoàn thành thành công**.

Không dùng `kill -0` với PID lưu từ lâu làm xác thực identity tuyệt đối: PID có thể tái sử dụng. Đừng `wait` không tham số nếu shell phiên làm việc có nhiều background jobs không thuộc bài thử.

## 54. SIGPIPE và exit status 141: một ví dụ không nên assert cứng

Khi consumer đóng pipe sớm, producer có thể nhận SIGPIPE. Trong Bash trên nhiều Unix, status hiển thị có thể là 141 (=128+13), nhưng **không chắc luôn là 141**: producer có thể kết thúc ghi trước khi pipe đóng hoặc xử lý EPIPE theo contract riêng.

```bash
# Mẫu quan sát với dữ liệu giả, kết quả có thể thay theo timing:
# producer | head -n 1
```

Review cần phân biệt consumer cố ý chỉ đọc một record với lỗi thật ở producer; dùng `pipefail` thiếu phân loại có thể khiến một pipeline lấy head một dòng bị xem thất bại do SIGPIPE dù kết quả mong đợi đã đủ.

## 55. `grep` không tìm thấy là status có ý nghĩa riêng

Trên nhiều implementations, `grep` dùng:

- 0: tìm thấy ít nhất một match.
- 1: không match.
- 2 hoặc mã khác: lỗi I/O/cú pháp theo implementation.

Ví dụ:

```bash
if printf 'alpha\n' | grep -q 'beta'; then
    printf 'match=true\n'
else
    rc=$?
    if (( rc == 1 )); then
        printf 'match=false\n'
    else
        printf 'grep_failed code=%s\n' "$rc" >&2
        exit "$rc"
    fi
fi
```

Không xem mọi nonzero của `grep` là “test suite failed” nếu không có match chính là một kết quả business hợp lệ. Nhưng cũng không biến mọi nonzero thành “không match” rồi che mất permission/regex errors.

## 56. `&&` và `||` có thể làm return status khó nhìn

Một mẫu Bash thường gặp:

```bash
command_a && command_b || command_c
```

Nếu `command_b` fail, `command_c` có thể chạy như fallback, kể cả `command_a` đã thành công. Vì thế chuỗi trên không tương đương đầy đủ với “if A then B else C”.

Trong review, ưu tiên nhánh tường minh:

```bash
if command_a; then
    if command_b; then
        printf 'both succeeded\n' >&2
    else
        rc=$?
        printf 'B failed with %s\n' "$rc" >&2
        exit "$rc"
    fi
else
    rc=$?
    printf 'A failed with %s\n' "$rc" >&2
    exit "$rc"
fi
```

`command_a`/`command_b` là placeholders conceptual, không phải commands để chạy. Ưu tiên có status mapping và không gộp dữ liệu stdout với debug.

## 57. `trap EXIT` có thể làm mất lỗi hoặc log không đúng kênh

Bash cleanup an toàn hơn khi chụp status đầu handler:

```bash
cleanup() {
    local main_rc=$?
    trap - EXIT
    if ! rm -f -- "$temporary_file"; then
        printf 'cleanup_failed=true\n' >&2
        if (( main_rc == 0 )); then main_rc=70; fi
    fi
    exit "$main_rc"
}
```

Đây là **mẫu cấu trúc**: chỉ dùng khi `temporary_file` đã được tạo và xác nhận thuộc job, có trap đăng ký ở thời điểm phù hợp. Không áp vào path arbitrary hoặc production file.

Bài review cần kiểm tra: nếu main nonzero mà cleanup thành công, script vẫn trả nonzero không? Nếu main success mà cleanup critical thất bại, status là gì? Cleanup failure có được ghi và có orphan recovery không?

## 58. Shell redirection có thể fail trước khi chương trình bắt đầu

```bash
tool > /restricted/path/output.txt
```

Nếu shell không mở được file output, `tool` có thể **chưa hề chạy**. Exit status phản ánh thất bại trong shell redirection, không phải error code của tool.

Tương tự, `tool < missing-file` có thể thất bại ngay từ bước mở stdin file. Review cần phân biệt:

- Dependency không chạy được vì path/permissions.
- Tool chạy nhưng trả lỗi.
- Tool chạy, thành công nhưng output schema sai.
- Output file còn từ lần chạy trước và bị hiểu nhầm là kết quả mới.

Tránh tạo output ở shared path cố định khi test. Dùng private workspace được cấp an toàn và xác minh output freshness.

## 59. Timeout: “đã hết thời gian chờ” chưa chắc child đã dừng

Một wrapper hoặc API có thể chỉ **return do timeout chờ**, trong khi native child vẫn chạy và tiếp tục ghi stdout/file.

Ví dụ semantics cần phân biệt:

| Công cụ/API | Timeout là gì? | Tác động tới child |
|---|---|---|
| GNU `timeout` | Giới hạn execution theo wrapper | Thường gửi signal theo options |
| Bash `wait` | Chờ child | Không có deadline portable tự thân |
| PowerShell `Wait-Job -Timeout` | Dừng chờ job sau N giây | Không tự stop job |
| .NET `Process.WaitForExit(ms)` | Giới hạn chờ | Không tự kill |
| Python `subprocess.run(timeout=)` | Giới hạn chờ/communicate | Kill và wait direct child theo API |
| Python `Popen.communicate(timeout=)` | Giới hạn chờ I/O | Caller phải terminate/kill và reap |
| Node timer/AbortSignal | Tùy caller/API/version | Không cam kết descendants |

Một review status đúng cần kiểm tra **child đã dừng/reaped** và partial output không còn được publish, thay vì chỉ log `timed_out=true`.

## 60. Mã thoát trong shell nên được kết hợp với output validation

Ngay cả khi exit status là 0, output vẫn có thể sai schema hoặc rỗng trái hợp đồng. Một bộ review cần hai lớp assertion:

```text
process_status == expected_status
AND
stdout_matches_schema_or_expected_absence
AND
stderr_matches_diagnostic_contract
AND
no_unexpected_side_effects
```

Không dùng `exit=0` làm chứng cứ duy nhất cho một tool sinh JSON. Ngược lại, khi exit nonzero, consumer không nên parse partial JSON như kết quả hợp lệ trừ khi contract cho phép streaming partial results.

## 61. PowerShell pipeline không tương đương byte pipeline của Bash

Trong PowerShell, pipeline chủ yếu truyền **đối tượng .NET**, không phải chỉ các dòng text bytes. Ví dụ:

```powershell
Get-Item -LiteralPath . | Select-Object -Property Name, FullName
```

Các lệnh có thể truyền object mang properties; khi hiển thị trên terminal, formatting system mới dựng thành text. Một object được in đẹp trong console không đồng nghĩa stdout đã là **JSON/CSV text contract** cho native consumer.

Bash `grep`/`awk`/`cat` thường nhận byte/text streams từ pipeline. PowerShell cmdlets có parameter binding và object processing, nên phải review **type, enumeration, serialization, formatting và error streams** trước khi dùng như một CLI dữ liệu.

## 62. Các PowerShell streams và số hiệu

| Stream | Number | Nội dung |
|---|---:|---|
| Success | 1 | Objects/data |
| Error | 2 | ErrorRecords |
| Warning | 3 | Warnings |
| Verbose | 4 | Verbose messages |
| Debug | 5 | Debug messages |
| Information | 6 | Information records (PowerShell 5+) |
| Progress | Không phải luồng redirect số 1–6 thông thường | Host progress records |

Redirection của PowerShell dùng các số hiệu như `2>`, `3>`, `4>`, `5>`, `6>`, `*>` và `2>&1` theo PowerShell rules. **Đừng áp máy móc semantics của Bash file descriptors lên object/error pipeline PowerShell**.

Trong code review, xác định message thật xuất hiện ở stream nào và host/runner render ra sao. Stream tách biệt không bảo đảm mỗi collector lưu tách.

## 63. `Write-Output`, `Write-Error`, `Write-Warning` là hợp đồng khác nhau

```powershell
Write-Output 'DATA:ok'
Write-Warning 'CACHE_MISS'
Write-Error 'INPUT_INVALID' -ErrorAction Continue
```

`Write-Output` gửi data vào success pipeline; `Write-Warning` và `Write-Error` dùng streams tương ứng. Nhưng không thể từ việc `Write-Error` xuất hiện suy mọi PowerShell invocation tự trả numeric exit nonzero cho process bên ngoài.

`Write-Error` thường tạo **non-terminating error** theo mặc định. Với một CLI batch, phải xác định chính sách báo lỗi và exit code cho host/process, không chỉ in dòng lỗi.

## 64. PowerShell `try/catch` không tự bắt mọi non-terminating error

Ví dụ với một file không tồn tại do bài tự đặt tên:

```powershell
try {
    Get-Content -LiteralPath './__no_such_lab_file__.txt' -ErrorAction Stop | Out-Null
    Write-Output 'unexpected success'
}
catch {
    Write-Error 'stage=load status=failed' -ErrorAction Continue
}
```

`-ErrorAction Stop` yêu cầu một số non-terminating errors của cmdlet thành terminating error để `catch` nhận được. Trong snippet, chỉ in diagnostic đã được chọn; không dump `$_`/full stack/secret config.

Tuy vậy **in Write-Error trong catch chưa là exit contract** cho một executable script khi gọi từ CI. Nếu script cần báo lỗi numeric, phải `exit N` theo application contract, hoặc throw/handle ở boundary phù hợp.

## 65. `$?` và `$LASTEXITCODE` trong PowerShell

| Biến | Kiểu/nguồn | Sai lầm thường gặp |
|---|---|---|
| `$?` | Boolean success của hoạt động PowerShell gần nhất | Tưởng là numeric exit status Unix |
| `$LASTEXITCODE` | Numeric code của native process/script invocation gần nhất theo semantics PS | Đọc giá trị cũ sau cmdlet không cập nhật |
| `$Error` | Collection error records trong session | Dump toàn bộ rồi vô tình lộ dữ liệu |
| `$ErrorActionPreference` | Chính sách xử lý non-terminating errors | Tưởng nó áp giống nhau cho mọi native command/version |

Ví dụ làm rõ:

```powershell
# Sau một native executable đã xác minh:
# & $trustedTool '--check'
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     Write-Error "stage=check code=$nativeCode" -ErrorAction Continue
#     exit $nativeCode
# }
```

Chụp `$LASTEXITCODE` **ngay sau native invocation**, rồi mới gọi các cmdlets khác. Đừng dùng `$?` trong PowerShell giống như numeric `$?` của Bash.

## 66. PowerShell: khi muốn CLI trả numeric exit code

Một file `.ps1` dùng như CLI có thể định nghĩa:

```powershell
param([ValidateSet('ok', 'fail')][string] $Mode = 'ok')

if ($Mode -eq 'fail') {
    [Console]::Error.WriteLine('stage=validate status=failed')
    exit 2
}

[Console]::Out.WriteLine('{"ok":true}')
exit 0
```

Đoạn này dùng `[Console]::Out` và `[Console]::Error` như **text streams** để minh họa một CLI host process, không sinh PowerShell objects cho consumer. Chạy qua launcher riêng (`pwsh -NoProfile -File script.ps1 ...` hoặc Windows PowerShell tương ứng) giúp quan sát process exit code ở parent.

Nếu dot-source script hoặc chạy trong interactive session, `exit` có thể kết thúc phạm vi shell/process theo ngữ cảnh; **không dot-source mẫu CLI vào terminal đang làm việc**. Test trong process riêng.

## 67. PowerShell pipeline objects có thể được enumerate

Trong PowerShell, `Write-Output` có thể đưa từng phần tử của một collection ra pipeline theo semantics cmdlet. Một function trả array có thể vô tình làm consumer nhận nhiều objects thay vì một object.

```powershell
$items = @(1, 2, 3)
Write-Output $items
```

Review yêu cầu biết output contract là **một mảng** hay **ba records**. Nếu consumer là JSON, cần serialization tại boundary:

```powershell
$payload = [pscustomobject]@{
    items = @(1, 2, 3)
}
$payload | ConvertTo-Json -Compress -Depth 3
```

Output của `ConvertTo-Json` là JSON **text**. Khi dùng cmdlet format như `Format-Table`, thứ được truyền trong PowerShell pipeline là formatting objects, không nên chuyển thẳng thành serialized API response.

## 68. Object pipeline sang native process cần làm rõ encoding

PowerShell có thể serialize objects thành text khi gửi vào stdin của native executable. Từng phiên bản có quy tắc về `$OutputEncoding`, newline, encoding và redirection khác nhau.

```text
PowerShell objects
  → conversion/format to text
  → encoding into native stdin bytes
  → native tool parses those bytes
```

Vì vậy một pipeline chạy đúng trên PowerShell 7+ chưa chắc cho cùng bytes khi chạy trên Windows PowerShell 5.1. Test cần có **fixtures tiếng Việt, CRLF/LF, ký tự NUL nếu binary và newline cuối**, rồi so sánh output thật trên runtime mục tiêu.

Nếu cần raw binary, ưu tiên APIs byte streams/`System.IO.Stream` hoặc native-to-native pipes có semantics đã xác minh; không chèn `Out-String` vô thức.

## 69. PowerShell stdin từ file/pipe và việc đọc từng dòng

Trong một PowerShell script được khởi chạy theo chế độ nhận **data trên standard input**, có thể đọc text qua .NET Console:

```powershell
while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }
    [Console]::Error.WriteLine("read_line_length=$($line.Length)")
}
```

`ReadLine()` trả `$null` ở EOF, còn dòng rỗng là chuỗi `''` và vẫn phải xử lý. Đây là **text parser** làm mất line terminators và không phải binary passthrough. Code chỉ log length, không in raw text.

Cách chạy PowerShell rất quan trọng: `pwsh -File script.ps1` khác `pwsh -Command -` (trường hợp stdin có thể được interpreter đọc như script commands) và khác `-Command`/`-EncodedCommand`. **Đừng dùng một test invocation để suy stdin là data với mọi chế độ launcher**.

## 70. PowerShell redirection và phiên bản encoding

Một số khác biệt thực tế cần review:

- Windows PowerShell 5.1 dùng default encoding khác PowerShell 7+ ở một số cmdlets/redirections.
- `>`/`Out-File` trong Windows PowerShell cũ có thể ghi UTF-16LE, trong khi PowerShell 7+ thường mặc định UTF-8 không BOM cho text output.
- PowerShell 7.4 có cải tiến để giữ byte stream của native stdout khi redirect vào file ở những đường được hỗ trợ.
- `2>&1` trong PowerShell có behavior gắn với ErrorRecords/object streams, không được giả byte-for-byte giống Bash.
- Host rendering/formatting có thể thêm layout khác khi output là objects.

**Bài test phải ghi chính xác `$PSVersionTable.PSVersion` và OS**, không chỉ ghi “PowerShell”. Nếu yêu cầu portable, chỉ rõ encoding khi ghi files và kiểm tra bytes trên Windows PowerShell 5.1 lẫn PowerShell 7+ nếu hai runtime được hỗ trợ.

## 71. PowerShell: truyền objects và in diagnostic tách bạch

```powershell
function Convert-SafeRecord {
    param(
        [Parameter(ValueFromPipeline)]
        [string] $InputObject
    )
    process {
        Write-Verbose 'stage=convert state=processing'
        [pscustomobject]@{
            length = $InputObject.Length
        }
    }
}

'abc' | Convert-SafeRecord | ConvertTo-Json -Compress
```

Với input `abc`, stdout dự kiến là một JSON object có `length` bằng 3. `Write-Verbose` mặc định không phải success output và có thể hiện nếu caller bật `-Verbose`.

Review vẫn cần xác minh không có function ngoài ý muốn in thêm objects, và không dùng verbose/debug để in raw secret; một CLI wrapping function phải quyết định rõ **empty input/parse errors/exit code** ở boundary ngoài cùng.

## 72. `Write-Host` không phải stdout contract thay thế

`Write-Host` phục vụ host-facing output. Trong nhiều PowerShell versions hiện đại nó liên quan information stream, nhưng không có cùng pipeline semantics như `Write-Output`.

```powershell
Write-Host 'status=started'
Write-Output '{"ok":true}'
```

Trong một host/CI, cả hai có thể xuất hiện trên console log. Vì vậy `Write-Host` không phải cách đảm bảo “message không được capture”; cũng không nên để host-facing progress chen vào một CLI data protocol.

Nếu cần xác định chính xác stdout/stderr native process, dùng `[Console]::Out`/`[Console]::Error` hoặc stream API phù hợp và kiểm thử **từ parent process**.

## 73. PowerShell `*>` và gộp streams có thể phá data protocol

PowerShell redirection `*>` có thể thu nhiều streams vào một file. Đây là ý định **chẩn đoán tổng hợp**, không phải định dạng JSON response tự động.

```powershell
# MẪU DỄ PHÁ API OUTPUT:
# & ./script.ps1 *> combined.log
```

Nếu script ghi JSON success, warning, error hoặc verbose vào các streams, file `combined.log` có thể chứa cả dữ liệu lẫn diagnostics. Khi cần hai file riêng, chọn các redirections cho success/error theo contract, nhưng phải xem streams 3–6 và native child semantics trên đúng PowerShell version.

Đừng lấy một output file tổng hợp rồi chuyển vào `ConvertFrom-Json` mà không bảo đảm nó chỉ chứa JSON.

## 74. PowerShell native stderr và cmdlet errors khác nhau

Một native tool ghi bytes vào stderr không nhất thiết tạo PowerShell `ErrorRecord` cùng semantics như `Write-Error`. Behavior khác nhau giữa Windows PowerShell 5.1, PowerShell 7.x và cấu hình native-command error handling.

Review không nên suy chỉ vì thấy dòng `ERROR` ở stderr thì `catch` của PowerShell đã được kích hoạt. Phải chụp **numeric native exit code**, kiểm tra error data và quyết định ánh xạ sang terminating exception/exit code của wrapper theo contract.

## 75. Một CLI PowerShell có thể thành công nhưng output sai định dạng

Một script trả `[pscustomobject]` rồi host tự format thành table:

```powershell
[pscustomobject]@{
    Id = 12
    Name = 'demo'
}
```

trông đẹp trên terminal nhưng **không phải JSON bytes** cho consumer Linux. Nếu contract là JSON document, serialize rõ ràng:

```powershell
[pscustomobject]@{
    Id = 12
    Name = 'demo'
} | ConvertTo-Json -Compress
```

Test không chỉ so sánh strings từ terminal mà phải kiểm tra consumer parse thành công và dữ liệu field có đúng type/encoding.

## 76. Ma trận lỗi PowerShell cần nhận diện

| Dấu hiệu | Nguyên nhân | Hướng review |
|---|---|---|
| `Write-Error` in lỗi nhưng process exit 0 | Non-terminating error/không ánh xạ exit | Explicit boundary status |
| `try/catch` không chạy | Cmdlet error không terminating | `-ErrorAction Stop` khi phù hợp |
| `$LASTEXITCODE` là giá trị cũ | Không có native invocation mới | Chụp ngay sau tool |
| `$?` bị hiểu là numeric | Khác Bash status model | Boolean và native code tách biệt |
| Output object format thành table | Chưa serialize dữ liệu | `ConvertTo-Json`/CSV contract |
| Native stdin nhận ký tự lỗi | Text encoding mismatch | Test exact bytes và runtime |
| `*>` file lẫn warning/error/data | Merge streams | Giữ data channel riêng |
| Transcript/log chứa secrets | Logging chưa phân loại | Allowlist, scope, ACL |
| `Wait-Job -Timeout` job vẫn chạy | Chỉ dừng chờ | Stop/confirm owned job |
| `Remove-Item -Path` match nhiều paths | Wildcard expansion | `-LiteralPath` và ownership |

## 77. CMD/batch có cú pháp và status model riêng

Trong Windows CMD/batch:

- `%ERRORLEVEL%` thường được dùng để đọc numeric return code của command gần nhất.
- `exit /b N` thoát batch/subroutine với mã N mà không nhất thiết đóng toàn bộ terminal nếu gọi từ batch.
- `1>file`/`2>file`/`2>&1` thực hiện redirection stdout/stderr theo CMD parsing.
- `@echo off` giúp không echo command text trong batch, nhưng không ngăn tool native in stdout/stderr.
- `set /p` đọc text input theo CMD semantics, không là một binary stream parser.
- `for /f` có parsing/tokenization, mặc định không giữ mọi dòng/byte như một filter chuẩn.

Không chép lệnh Bash `set -euo pipefail` vào file `.cmd`. Để review portability, phải phân biệt đúng interpreter: `cmd.exe`, PowerShell hay Bash.

## 78. CMD: truyền exit code bằng `exit /b`

Một batch tự chứa, chỉ tạo status giả:

```bat
@echo off
setlocal
cmd /c exit /b 7
set "rc=%ERRORLEVEL%"
1>&2 echo stage=demo exit_code=%rc%
exit /b %rc%
```

Trong một batch file, `cmd /c exit /b 7` khởi chạy CMD child cố ý trả 7; status được lưu ngay sau đó, trước các lệnh diagnostic có thể làm thay return code. Dòng `1>&2 echo` dùng descriptor 2 để ghi message.

Đây là ví dụ quan sát code, không thao tác file/service. Một shell/caller khác cần đọc **process exit status** của batch, không parse text “exit_code=7” làm nguồn sự thật.

## 79. CMD: `if errorlevel N` không phải so sánh bằng N

Trong CMD:

```bat
@echo off
cmd /c exit /b 7
if errorlevel 1 echo last-command-failed-or-at-least-one
```

`if errorlevel 1` kiểm tra `ERRORLEVEL` **lớn hơn hoặc bằng 1**, không phải bằng đúng 1. Nếu cần phân loại chính xác, capture code và so sánh theo cú pháp CMD phù hợp.

Trong batch có parenthesized blocks, `%VAR%` thường được expand **khi toàn block được parse**, trước khi từng command bên trong chạy. Một `echo %ERRORLEVEL%` trong cùng block có thể in giá trị cũ thay vì status của command ngay trước đó.

Review CMD cần xem cả **parse-time expansion** và `setlocal EnableDelayedExpansion` khi được dùng, nhưng delayed expansion có rủi ro với data chứa dấu `!`. Đừng bật nó mù quáng cho input không tin cậy.

## 80. CMD: stdout/stderr redirection và thứ tự

```bat
@echo off
echo DATA
1>&2 echo diagnostic message
```

Dòng đầu ra stdout, dòng sau gửi diagnostic vào stderr theo CMD. Với:

```text
my-job.cmd 1>data.txt 2>errors.txt
my-job.cmd 1>combined.txt 2>&1
my-job.cmd 2>&1 1>data.txt
```

thứ tự redirection quyết định destination, tương tự nguyên tắc descriptor duplication. Không lẫn `cmd.exe` syntax với `Write-Error` trong PowerShell.

Khi review, mở các file kết quả **chỉ trong thư mục thử nghiệm**, không ghi đè file production do dùng tên cố định như `data.txt`.

## 81. CMD `for /f` không giữ nguyên toàn bộ stdin text

`for /f` trong batch thường parse text lines với các quy tắc mặc định về blank lines, delimiters và comment prefix. Một batch dùng:

```bat
@echo off
for /f %%A in ('echo hello world') do echo %%A
```

không là một raw stdin passthrough. Trong file batch, cú pháp loop variable là `%%A`; tại interactive CMD prompt, cú pháp khác (`%A`).

Nếu contract là xử lý mọi bytes hoặc bảo toàn whitespace/newlines, chọn CLI/runtime có API stream thích hợp thay vì ép `for /f` thành binary parser.

## 82. CMD, code page và Unicode

Windows console code page, encoding của file `.cmd`, native process và redirection ảnh hưởng khả năng truyền text tiếng Việt. `chcp` đổi active code page trong một số môi trường nhưng không tự buộc mọi application đọc/ghi UTF-8 đúng.

Review không nên yêu cầu thay code page **toàn cục** để xử lý một test; thay vào đó chọn runtime/encoding contract và test end-to-end trên Windows thực.

Nếu pipeline phải kết hợp Windows CMD, PowerShell và Bash trong WSL/Git Bash, cần kiểm tra **mỗi ranh giới encoding**; đúng trên terminal không chứng minh bytes trong file/bộ nhớ đúng.

## 83. Bảng đối chiếu Bash, PowerShell và CMD

| Nhu cầu | Bash | PowerShell | CMD |
|---|---|---|---|
| In dữ liệu | `printf '%s\n'` | `Write-Output` hoặc `Console.Out` cho text CLI | `echo` |
| In diagnostics | `printf ... >&2` | `Write-Error`/`Console.Error` theo contract | `1>&2 echo` |
| Lấy status native | `$?` ngay sau command | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Test success | Numeric 0 | `$?` Boolean hoặc code native | `if errorlevel` theo ngưỡng |
| Redirect stdout | `>` | `>` với serialization semantics PS | `1>` |
| Redirect stderr | `2>` | `2>` Error stream PS/native theo version | `2>` |
| Gộp streams | `2>&1` | `2>&1` nhưng object semantics khác | `2>&1` |
| Pipeline | Bytes/text giữa processes | .NET objects giữa cmdlets | Text/byte process pipe qua CMD |
| Đọc stdin từng dòng | `IFS= read -r` | `Console.In.ReadLine` hoặc pipeline binding | `set /p`/`for /f` (giới hạn) |
| Kết thúc có code | `exit N` | `exit N` ở script/process boundary | `exit /b N` |

Bảng là **định hướng review**, không thay version-specific docs. Nếu một codebase gọi lẫn Bash và PowerShell, cần test **giao diện ở ranh giới process** chứ không giả object/bytes luôn giữ nguyên.

## 84. Script wrappers phải giữ status của executable bên trong

Một wrapper dễ mắc lỗi:

```text
run native CLI
print friendly message
return success because print succeeded
```

Review hỏi:

- Có capture status native **trước khi gọi lệnh tiếp theo** không?
- Nếu stderr của native tool có secret, wrapper có vô tình tee toàn bộ không?
- Native child fail mà wrapper vẫn in output “success” không?
- Nếu tool chưa chạy do PATH/permissions, có phân biệt spawn failure không?
- Nếu timeout, child có còn chạy sau wrapper thoát không?
- Có giữ nguyên schema stdout của tool hay thêm progress lines?

Wrapper đúng không nhất thiết truyền nguyên từng mã lỗi: có thể ánh xạ theo API contract, nhưng **không được biến failure thành success im lặng**.

## 85. Phân biệt lỗi ở process launcher và lỗi của script

Khi gọi một tool, có ít nhất các nguồn lỗi:

| Tầng | Ví dụ | Bằng chứng |
|---|---|---|
| Lookup | Không tìm được executable trên PATH | Command-not-found/exception trước process |
| Permission | Không có quyền chạy executable | OS/shell spawn error |
| Syntax | Parser shell từ chối command | Parser error, không chạy logic |
| Input | Dữ liệu sai schema/encoding | Diagnostic và code ứng dụng |
| Runtime | Tool exception/native failure | Nonzero/exception/output partial |
| I/O redirection | Không mở được file/pipe | Shell/host I/O error |
| Timeout/cancel | Chỉ dừng wait hoặc dừng process | Deadline event, process state |
| Publish | Tool chạy xong nhưng output chưa commit | File/checksum/transaction state |

Review nên tách những tầng ấy trước khi nói “script fail”: lỗi PATH hoặc redirection có thể xảy ra **trước khi body script bắt đầu**, còn crash sau publish cần xử lý hoàn toàn khác.

## 86. Không dùng dòng chữ “error” làm status detector duy nhất

Một đoạn grep log như:

```bash
# CHỈ MINH HỌA một anti-pattern:
# command 2>&1 | grep -i error
```

có thể hiểu sai khi:

- Một warning chứa từ “error” nhưng job thành công.
- Error thực tế không có từ khóa ấy.
- Log bằng ngôn ngữ/locale khác.
- Output là binary/structured JSON.
- Pipeline status của command bị che bởi `grep`.
- Lỗi xảy ra trước khi command chạy và không được pipeline capture.

Dùng **mã thoát theo hợp đồng + schema validation + event mã hóa có cấu trúc** sẽ đáng tin hơn heuristic dựa vào chuỗi text tự do.

## 87. Thực hành 1 — lập hợp đồng cho một filter thực tế

Ta review một CLI gọi là `review_filter.sh` với contract:

| Yếu tố | Quy định |
|---|---|
| Input | UTF-8 text qua stdin, một record mỗi dòng |
| Đầu cuối thiếu newline | Vẫn xử lý record cuối |
| Dòng rỗng | Một record có độ dài 0 |
| Chuỗi `INVALID` | Lỗi dữ liệu, báo trên stderr, status 2 |
| Stdout | NDJSON: mỗi record hợp lệ thành một object |
| Stderr | Event `event=complete` hoặc `event=input_invalid`, không in raw record |
| Empty input | Stdout rỗng, stderr báo 0 records, exit 0 |
| Exit codes | 0 success, 2 invalid data, 64 invocation/setup error; I/O failure tùy shell |
| Binary input | **Không hỗ trợ**, cần reject/contract khác khi có NUL bytes |
| Kết quả khi lỗi giữa dòng | Có thể có các records đã stream trước lỗi |

Đây là **streaming contract**, không bảo đảm all-or-nothing. Consumer phải kiểm tra exit status trước khi công bố dataset cuối, hoặc dùng staging nếu cần atomic publish.

## 88. Thực hành 2 — Bash filter hoàn chỉnh có thể review

Trong thư mục thực hành người học sở hữu, tạo file `review_filter.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 0 )); then
    printf 'event=usage_error\n' >&2
    exit 64
fi
if [[ -t 0 ]]; then
    printf 'event=stdin_requires_redirection\n' >&2
    exit 64
fi

count=0
while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" == 'INVALID' ]]; then
        printf 'event=input_invalid record=%s\n' "$((count + 1))" >&2
        exit 2
    fi
    count=$((count + 1))
    printf '{"index":%d,"characters":%d}\n' "$count" "${#line}"
done

printf 'event=complete records=%d\n' "$count" >&2
```

**Giới hạn công khai:** `${#line}` đo độ dài chuỗi theo Bash/locale, không phải chắc chắn số bytes hoặc grapheme clusters. Tool chỉ công bố một **character-count-style metric** cho dữ liệu text, không dùng nó để xác định kích thước UTF-8. Với nội dung có NUL/binary, Bash `read`/shell variable không đủ đảm bảo nguyên bytes; input contract loại trừ trường hợp đó.

`set -euo pipefail` giúp nhận ra một số errors, nhưng **không thay đầy đủ việc phân biệt lỗi đọc stdin so với EOF** hoặc error schema. Một phiên bản production cần giới hạn record size và một streaming parser phân biệt I/O failure theo runtime API.

## 89. Tại sao Bash filter không in input raw ra stderr?

Khi gặp `INVALID`, filter chỉ ghi `event=input_invalid record=N`. Nó không in full line, path khách hàng hoặc token. Đây là lựa chọn review có chủ đích:

- Đủ biết lỗi xuất hiện ở record thứ mấy.
- Không cần dump dữ liệu nhạy cảm ra job log.
- Stdout vẫn chỉ chứa NDJSON của các records đã được xử lý trước lỗi.
- Mã 2 giúp parent biết dataset không hoàn tất.
- Nếu consumer cần all-or-nothing, phải buffer/stage ngoài filter trước publish.

Khi test, dùng `INVALID` là chuỗi **giả dành riêng cho lab**, không đưa dữ liệu production vào log.

## 90. Thực hành 3 — kiểm tra stdout/stderr/exit bằng các file riêng

Để test một chương trình xuất JSON Lines, không đủ chỉ xem terminal. Một invocation minh họa trong Bash:

```bash
printf 'aa\nbbb\n' | bash ./review_filter.sh > stdout.ndjson 2> stderr.log
rc=$?
printf 'observed_exit=%s\n' "$rc"
```

Khi dùng thật, hai file đích được tạo/truncate tại cwd; hãy chạy trong directory thử nghiệm và không overwrite file quan trọng. Kỳ vọng stdout:

```json
{"index":1,"characters":2}
{"index":2,"characters":3}
```

Stderr:

```text
event=complete records=2
```

Exit code: 0. Không cộng thêm một dòng “success” vào stdout chỉ để người xem biết script đã xong.

## 91. Thực hành 4 — tạo harness Bash có thư mục thử nghiệm riêng

Tạo file `verify_filter.sh` trong thư mục bài tập:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

root="${TMPDIR:-/tmp}"
[[ "$root" = /* && -d "$root" && -w "$root" ]] || exit 73
workdir="$(mktemp -d "${root%/}/review-stream.XXXXXXXX")" || exit 73

cleanup() {
    local main_rc=$?
    local failed=0
    trap - EXIT
    if ! rm -f -- "$workdir/input.txt" "$workdir/out.txt" \
            "$workdir/err.txt" "$workdir/expected.txt"; then
        failed=1
    fi
    if ! rmdir -- "$workdir"; then
        failed=1
    fi
    if (( failed != 0 && main_rc == 0 )); then main_rc=70; fi
    exit "$main_rc"
}
trap cleanup EXIT

assert_output() {
    if ! cmp -s -- "$workdir/out.txt" "$workdir/expected.txt"; then
        printf 'FAIL: stdout content mismatch\n' >&2
        exit 1
    fi
}

printf 'aa\nbbb\n' > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"

printf '{"index":1,"characters":2}\n{"index":2,"characters":3}\n' \
    > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=complete records=2' "$workdir/err.txt"
printf 'PASS: success case\n'

printf 'aa\nINVALID\n' > "$workdir/input.txt"
if bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"; then
    printf 'FAIL: invalid input returned 0\n' >&2
    exit 1
else
    observed=$?
fi
[[ "$observed" -eq 2 ]]
printf '{"index":1,"characters":2}\n' > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=input_invalid record=2' "$workdir/err.txt"
printf 'PASS: failure status + partial stdout contract\n'

printf 'last' > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"
printf '{"index":1,"characters":4}\n' > "$workdir/expected.txt"
assert_output
grep -Fxq 'event=complete records=1' "$workdir/err.txt"
printf 'PASS: final line without newline\n'

: > "$workdir/input.txt"
bash ./review_filter.sh < "$workdir/input.txt" \
    > "$workdir/out.txt" 2> "$workdir/err.txt"
[[ ! -s "$workdir/out.txt" ]]
grep -Fxq 'event=complete records=0' "$workdir/err.txt"
printf 'PASS: empty input\n'
```

Harness chỉ tạo/đọc/xóa `input.txt`, `out.txt`, `err.txt`, `expected.txt` **trong directory mới do `mktemp -d` cấp**. Nó không xóa temp root hoặc files khác. Khi một assertion fail, `EXIT` handler cố dọn đúng những files đã biết và giữ main failure status.

Phụ thuộc: Bash, `mktemp`, `cmp`, `grep`, `rm`, `rmdir` theo implementation của máy thử. **Không chạy bước script tự động trong giai đoạn soạn bài STEP 4**; người học hoặc giai đoạn QA sau có thể kiểm tra khi được phép.

## 92. Thực hành 5 — đọc kết quả harness đúng cách

Từ một Bash terminal trong thư mục chứa **hai scripts**:

```bash
bash ./verify_filter.sh
rc=$?
printf 'harness_status=%s\n' "$rc"
```

Trong môi trường đáp ứng dependencies và contract, kết quả kỳ vọng:

```text
PASS: success case
PASS: failure status + partial stdout contract
PASS: final line without newline
PASS: empty input
harness_status=0
```

Nếu một assertion fail, `set -e` có thể khiến harness thoát nonzero; cleanup vẫn được đăng ký. Đừng sửa bằng cách thêm `|| true` lên mọi bước, vì sẽ che lỗi. Review yêu cầu **lưu lại input case, stdout/stderr tách biệt, expected/observed status** theo môi trường thử nghiệm.

## 93. Thực hành 6 — thay một dòng để tái hiện lỗi trộn stdout/stderr

Trong **bản sao script lab**, thay:

```bash
printf 'event=complete records=%d\n' "$count" >&2
```

bằng:

```bash
printf 'event=complete records=%d\n' "$count"
```

Harness kỳ vọng stdout chỉ chứa NDJSON nên sẽ phát hiện **stdout mismatch**. Dòng diagnostic vẫn có thể nhìn đẹp trong terminal nhưng sai contract của consumer.

**Không chỉnh script production** để làm bài test. Đây là fault injection đơn giản chứng minh vì sao phải kiểm tra toàn bộ stdout bytes, không chỉ xem status 0.

## 94. Thực hành 7 — cố tình làm mất mã thoát

Một anti-pattern phổ biến:

```bash
# MẪU SAI để người học review, không thay trong bản chính:
# if invalid_input; then
#     printf 'error\n' >&2
# fi
# printf 'done\n'
```

Khi `invalid_input` fail nhưng cuối script in `done` thành công, status có thể là 0. Trong `review_filter.sh` bản đúng, nhánh `INVALID` dùng `exit 2` trước khi in `event=complete`.

**Bài tập:** sửa một bản sao thành lỗi “bỏ `exit 2` ở nhánh INVALID” và dự đoán harness: status 0 hoặc output khác, event success sai, assertion phải FAIL. Điều đó giúp chứng minh **exit code là API**, không phải phần trang trí.

## 95. Thực hành 8 — dùng dữ liệu tiếng Việt để kiểm tra đơn vị đo

```bash
printf 'đ\n' | bash ./review_filter.sh
```

Trong locale UTF-8 thông thường, `${#line}` của Bash có thể đếm ký tự theo locale chứ không phải số bytes của UTF-8; ký tự `đ` thường có nhiều bytes. Vì vậy field `characters` trong lab không nên được đổi tên thành `bytes`.

**Bài review:** nếu business contract thật đòi số bytes đầu vào, đề xuất thay implementation bằng API bytes có thể xác minh, hoặc đo bytes trước text decoding. Đừng chỉ sửa nhãn metric nếu code vẫn đếm khác đơn vị.

## 96. Thực hành 9 — kiểm tra pipeline status ở từng stage

Trên Bash:

```bash
false | true | true
codes=("${PIPESTATUS[@]}")
printf 'codes=%s,%s,%s\n' "${codes[0]}" "${codes[1]}" "${codes[2]}"
```

Kết quả minh họa: `codes=1,0,0`. Nếu người review chèn `echo "debug"` giữa pipeline và dòng `codes=...`, array có thể không còn phản ánh ba stages đã chạy.

Bài chỉ dùng builtins không thay file. Khi pipeline thực có secret hoặc dữ liệu khách hàng, không bật `set -x` để in raw arguments; capture status và stage IDs có chọn lọc.

## 97. Thực hành 10 — chứng minh stderr không đồng nghĩa exit nonzero

Một Bash child giả:

```bash
bash -c 'printf "warning: cache unavailable\n" >&2; exit 0'
rc=$?
printf 'exit=%s\n' "$rc"
```

Kết quả có warning trên stderr nhưng exit=0. Vì vậy review không thể áp một test rule “stderr empty” cho mọi command. Nếu contract của chính ứng dụng nói “không phát cảnh báo”, lúc đó stderr nonempty mới có thể là điều kiện test riêng.

## 98. Thực hành 11 — thử lỗi stdout partial và không publish vội

Khi input:

```text
aa
INVALID
```

script có thể đã in object tương ứng `aa` rồi gặp INVALID, trả 2. Một consumer đọc stream trước khi biết exit status có thể đã nhận record đầu.

**Đề bài:** nếu hệ thống yêu cầu all-or-nothing, thiết kế một wrapper:

```text
create private staging safely
run filter with stdin fixture, stdout to staging, stderr to restricted log
wait for process completion and capture exit status
if exit=0: validate full staged NDJSON
if validated: publish with approved collision/idempotency policy
else: discard staging, do not publish
cleanup owned temp resources
```

Đây là thiết kế trên giấy, không sửa report production. **Không** kết luận chỉ cần thêm `set -e` là đủ: partial bytes đã được ghi trước lỗi, và consumer có thể đã đọc chúng.

## 99. Thực hành 12 — PowerShell CLI dùng text stdin/stdout/stderr

Trong thư mục bài tập, tạo `review_filter.ps1`:

```powershell
param(
    [ValidateSet('ok','fail')][string] $Mode = 'ok'
)

try {
    $count = 0
    while ($true) {
        $line = [Console]::In.ReadLine()
        if ($null -eq $line) { break }
        if ($line -ceq 'INVALID' -or $Mode -eq 'fail') {
            [Console]::Error.WriteLine("event=invalid record=$($count + 1)")
            exit 2
        }

        $count++
        $record = [pscustomobject]@{
            index = $count
            string_units = $line.Length
        }
        [Console]::Out.WriteLine(
            (ConvertTo-Json -InputObject $record -Compress)
        )
    }

    [Console]::Error.WriteLine("event=complete records=$count")
    exit 0
}
catch {
    [Console]::Error.WriteLine('event=processing_exception')
    exit 3
}
```

Ví dụ là một **text CLI** được chạy bằng PowerShell process riêng với standard streams (như `pwsh -NoProfile -File ...`), không phải function trả objects qua runspace. `ReadLine()` trả `$null` khi EOF, còn dòng rỗng là chuỗi `''`. Metric `string_units` biểu thị UTF-16 code units của .NET `String.Length`, **không phải UTF-8 bytes/grapheme count**.

Trong PowerShell ISE, embedded hosts hoặc mode launcher đọc commands từ stdin, `Console.In` có thể có hành vi khác; kiểm thử ở runtime/host mục tiêu trước khi coi là interface portable.

## 100. Thực hành 13 — so sánh JSON theo schema thay vì thứ tự fields

Input:

```text
aa
bbb
```

Contract cho PowerShell CLI:

```text
stdout record 1: JSON object with index=1, string_units=2
stdout record 2: JSON object with index=2, string_units=3
stderr: event=complete records=2
exit: 0
```

Khi JSON serialization thay thứ tự properties nhưng vẫn đúng giá trị, **không nên coi là lỗi** nếu API contract chỉ quy định semantic JSON. Test parse từng NDJSON line và assert types, counts, values, stderr và exit code.

Nếu cần byte-identical output giữa Bash và PowerShell, phải thống nhất encoding, newline, field names, string-length definition và serialization. Đặc biệt Bash `${#line}` có thể đếm ký tự theo locale, còn PowerShell `$line.Length` đếm UTF-16 units.

## 101. Thực hành 14 — native status không được thay bằng `$?` sau một cmdlet

Anti-pattern PowerShell:

```powershell
# KHÔNG NÊN:
# & $nativeTool '--check'
# Write-Output 'done'
# if ($?) { exit 0 }
```

`$?` ở đây phản ánh hoạt động PowerShell gần nhất, không là numeric native status. Review sửa:

```powershell
# Khung cấu trúc với executable đã xác minh:
# & $nativeTool '--check'
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     [Console]::Error.WriteLine("event=tool_failed exit=$code")
#     exit $code
# }
# [Console]::Out.WriteLine('{"ok":true}')
# exit 0
```

Đối với **cmdlet** thay vì executable, dùng error handling của PowerShell như `-ErrorAction Stop`/terminating exceptions rồi ánh xạ ra status ở boundary ngoài cùng; `$LASTEXITCODE` có thể stale với lỗi cmdlet.

## 102. Thực hành 15 — CMD status có thể được kiểm tra từ bên ngoài

Tạo file `review_status.cmd`:

```bat
@echo off
setlocal
cmd /c exit /b 9
set "rc=%ERRORLEVEL%"
if "%rc%"=="9" (
  1>&2 echo event=synthetic_failure code=9
)
exit /b %rc%
```

Một caller có thể kiểm tra process status 9 và stderr event tương ứng. Không thay `cmd /c exit /b 9` bằng process production chỉ để làm thử.

Trong CMD, `%VAR%` bên trong `(...)` block có thể được expand từ lúc **parse block**, không phải ngay trước mỗi command; bài cố ý chụp `rc` ngoài block để giữ code.

## 103. Thực hành 16 — viết nhận xét cho lỗi stdout lẫn status

Đoạn Bash:

```bash
#!/usr/bin/env bash
printf 'starting\n'
if false; then
    printf '{"ok":true}\n'
else
    printf 'failed\n'
fi
```

Người review cần nêu:

- **Input tái hiện:** không cần input, builtin `false` luôn trả nonzero.
- **Chứng cứ:** stdout là text diagnostics, không phải JSON; status cuối thường 0 vì `printf` thành công.
- **Tác động:** JSON consumer không parse được; scheduler có thể đánh dấu success giả.
- **Fix:** đưa diagnostic vào stderr, chụp/đặt mã thất bại theo contract, không công bố JSON success.
- **Test:** kiểm tra cả stdout format, stderr diagnostic và exit status.

## 104. Thực hành 17 — pipeline che lỗi hai lần

Đoạn:

```bash
#!/usr/bin/env bash
false | cat
printf 'processed\n'
```

Pipeline mặc định có status `cat`, có thể là 0; `printf` cuối lại thành công. Reviewer cần chỉ ra cả hai lần mất status.

Với Bash, có thể dùng `pipefail` **kết hợp xử lý status ngay sau pipeline**; chỉ thêm `set -o pipefail` mà vẫn luôn in message cuối không đủ. Với POSIX `sh`, cần thiết kế portable để lấy status upstream. Test synthetic upstream failure với expected nonzero wrapper status và stdout không chứa success giả.

## 105. Ma trận chẩn đoán stdin, stdout, stderr và mã thoát

| Triệu chứng khi review | Nguyên nhân thường gặp | Bằng chứng/sửa chữa |
|---|---|---|
| JSON parser báo ký tự lạ đầu file | Script in progress ra stdout | Chỉ data trên stdout |
| JSON parser lỗi ở cuối file | Script in “done” sau output | Chuyển diagnostic sang stderr |
| stdout trống dù script báo OK | Không in output hoặc redirect sai | Kiểm tra FD 1 và schema |
| stderr có warning nhưng exit 0 | Tool cho phép cảnh báo | Không coi stderr nonempty là fail mặc định |
| exit 0 khi có lỗi ứng dụng | Lệnh log cuối che status | Chụp status và exit tường minh |
| exit 0 sau `false` trong pipeline | Last stage trả 0 | Bash `pipefail`/`PIPESTATUS` |
| `PIPESTATUS` chỉ còn một value | Đã chạy `printf` trước capture | Lấy array ngay sau pipeline |
| `if ! command` ghi code 0 | `!` đã đảo status | Dùng if/else và `$?` ở else |
| `set -e` không dừng như dự kiến | Errexit ngoại lệ theo ngữ cảnh | Kiểm tra status critical tại call site |
| `local x=$(...)` báo success giả | `local` che status substitution | Khai báo riêng, gán riêng |
| Biến shell mất newline cuối | Command substitution trim | Dùng pipe/file/byte stream |
| Text line cuối bị bỏ | `read` trả false khi thiếu LF | Xử lý record cuối |
| Input có backslash bị biến | `read` thiếu `-r` | `IFS= read -r` |
| Input leading spaces mất | `read` split theo IFS | `IFS=`/text parser đúng |
| Input rỗng bị coi là một dòng | Nhầm EOF với newline | Test zero bytes và single LF |
| Script chờ input trong CI | Prompt/TTY assumption | Noninteractive mode và EOF policy |
| Tool con đọc mất stdin | Inherited fd 0 | Redirect input của từng child |
| Validator chạy xong transformer không có input | Pipe đã bị tiêu thụ | One-pass/staging strategy |
| Filename có newline bị chia sai | Newline delimiter cho paths | NUL delimiter hỗ trợ |
| NUL bytes biến mất trong Bash var | Shell variable không binary-safe | Raw byte API |
| UTF-8 length sai | Đếm ký tự như bytes | Đổi unit/API |
| CRLF khiến parser không match | CR giữ lại trong text | Xác định newline contract |
| Output không ổn định giữa hosts | Locale/encoding khác | Pin/verify runtime |
| Terminal in màu vào JSON | ANSI progress output | No-color non-TTY mode |
| Output binary bị hỏng | Chèn text conversion/newline | Byte-for-byte test |
| `tee` file chứa secrets | Data channel có sensitive content | Quản lý bản sao/ACL |
| `2>&1` làm hỏng JSON | Merge stderr với stdout | Giữ streams tách biệt |
| `2>&1 >file` không gộp | Descriptor duplication chạy trước | Dùng redirect order phù hợp |
| stderr không xuất hiện trong file | FD 2 trỏ tới terminal cũ | Quan sát từng sink |
| Lỗi redirection khiến tool chưa chạy | Shell không mở được input/output | Phân loại launcher error |
| Stdout file rỗng dù tool fail | Shell truncate trước khi chạy tool | Staging và freshness check |
| File final có dữ liệu nửa chừng | Ghi thẳng output path | Validate rồi publish |
| Consumer nhận partial records trước lỗi | Streaming contract | Staging hoặc idempotent consumer |
| Logger gộp luồng sai thứ tự | Buffering/collector scheduling | Sequence/event protocol |
| `grep` no-match bị xem là crash | Không phân loại status 1 | Hiểu tool-specific statuses |
| `grep` lỗi bị xem là no-match | Nuốt mọi nonzero | Nhánh lỗi cho code khác 1 |
| Producer bị SIGPIPE khi consumer dừng sớm | Broken pipe | Đánh giá early termination contract |
| Bash background child fail nhưng wrapper success | Không `wait`/capture status | Wait owned child |
| Parent timeout nhưng child còn chạy | Timeout chỉ ngừng chờ | Stop/reap theo API |
| PowerShell error xuất hiện, exit vẫn 0 | Non-terminating cmdlet error | Explicit process-boundary status |
| PowerShell `catch` không chạy | Thiếu `-ErrorAction Stop` | Chuyển error đúng khi cần |
| `$LASTEXITCODE` stale | Cmdlet không update numeric code | Capture ngay sau native |
| PowerShell `$?` được so numeric | Boolean success semantics | Phân biệt native status |
| PS object hiển thị table thay JSON | Host formatting, chưa serialize | `ConvertTo-Json` |
| PS native stdin nhận text lỗi | Encoding/`$OutputEncoding` | Test exact bytes trên đúng version |
| Windows PS output có BOM/UTF-16 | Khác biệt 5.1/7+ | Chỉ rõ encoding |
| `Write-Host` hiện trong CI log | Host output bị capture | Không in secrets |
| PS `*>` file lẫn warnings/data | Merge nhiều streams | Chọn data sink riêng |
| CMD code đổi trước khi log | `%ERRORLEVEL%` không được chụp ngay | Lưu mã ngay sau child |
| CMD `if errorlevel 1` match code 7 | Điều kiện là >=1 | So sánh chính xác khi cần |
| CMD block in status cũ | Expansion khi parse block | Capture ngoài block, kiểm tra delayed expansion |
| CMD `for /f` bỏ blank lines | Parser tokenization | Runtime text parser khác |
| CMD/PS/Bash khác bytes Unicode | Code page/runtime khác | End-to-end encoding fixture |
| CI pass dù stdout sai schema | Chỉ assert exit 0 | Parse/validate output |
| Job log chứa bearer token | Trace/diagnostic in raw value | Allowlist events, incident response |
| Log bị truncate, lỗi biến mất | Output quota/collector | Bounded logs và error IDs |
| Test pass trên laptop, fail trong CI | cwd/env/locale/TTY khác | Ghi metadata runtime và fixtures |

**Trình tự chẩn đoán:** xác nhận interpreter và stdin thực → xem stdout đúng schema không → xem stderr có nội dung nhạy cảm hoặc lỗi gì → chụp đúng numeric status → kiểm tra pipeline/child/timeout → đối chiếu output đã publish. Không sửa cả bốn mặt cùng lúc nếu chưa xác định lớp gây lỗi.

## 106. Checklist 50 điểm khi đánh giá một script qua bốn giao diện

1. **Xác định interpreter thực**: Bash, POSIX sh, PowerShell, CMD hay runtime khác.
2. **Viết rõ mục đích script**: filter, CLI dữ liệu, batch task hay interactive tool.
3. **Xác định nguồn stdin** từ terminal, pipe, file hoặc EOF.
4. **Mô tả encoding của stdin** và cách xử lý bytes không hợp lệ.
5. **Xác định record delimiter**: newline, NUL, length-prefix hoặc protocol khác.
6. **Thử input zero bytes** để phân biệt EOF với một dòng rỗng.
7. **Thử dòng rỗng** trong nội dung.
8. **Thử record cuối không có newline**.
9. **Thử leading/trailing spaces, tabs và backslashes**.
10. **Thử ký tự Unicode/tiếng Việt** và ghi rõ length units.
11. **Không ép Bash shell variables giữ nguyên binary NUL data**.
12. **Không coi command substitution là byte-preserving**.
13. **Không dùng newline-delimited filenames khi tên có thể chứa LF**.
14. **Kiểm tra các native children có ăn stdin ngoài ý muốn không**.
15. **Không để batch filter prompt vô hạn** khi stdin không tương tác.
16. **Đặt giới hạn kích thước input/record** hoặc streaming backpressure policy.
17. **Xác định stdout schema**: JSON, NDJSON, CSV, text, binary.
18. **Không in progress/debug vào stdout machine-readable**.
19. **Dùng `printf` với format constant cho Bash text output**.
20. **Không in ANSI controls vào data stream** nếu protocol không cho phép.
21. **Không dùng `echo` làm binary-safe output API**.
22. **Kiểm tra output empty case** và trailing newline.
23. **Kiểm tra partial-output behavior** khi lỗi giữa stream.
24. **Chỉ publish dữ liệu đã validate** nếu contract yêu cầu all-or-nothing.
25. **Không ghi thẳng final output file** mà bỏ qua staging/commit policy.
26. **Phân loại stderr là diagnostics**, không tự xem mọi byte là failure.
27. **Không in secrets/PII thô lên stderr, trace hoặc transcript**.
28. **Phân biệt stdout/stderr ngay tại process boundary** khi test.
29. **Hiểu thứ tự `>file 2>&1` khác `2>&1 >file`**.
30. **Không gộp stderr vào stdin của JSON parser** khi không có framing.
31. **Kiểm tra `tee` tạo bản sao dữ liệu ở đâu và có quyền gì**.
32. **Không suy thứ tự tổng tuyệt đối khi collector gộp hai streams**.
33. **Giới hạn kích thước diagnostics** tránh log/truncation attacks.
34. **Chụp numeric exit status ngay sau command cần kiểm tra**.
35. **Không để lệnh logging/cleanup cuối che lỗi chính**.
36. **Không dùng `if ! command` rồi lấy `$?` làm mã gốc**.
37. **Không coi `set -e` là bắt mọi failure**.
38. **Với Bash pipeline, kiểm tra `pipefail` và `PIPESTATUS` đúng thời điểm**.
39. **Với POSIX sh, không sử dụng Bash-only features ngầm**.
40. **Phân loại status đặc thù của `grep`, `diff` và dependencies**.
41. **Không gộp declaration builtin và command substitution để kiểm status**.
42. **Nếu spawn background child, cần `wait` và capture status đúng process**.
43. **Phân biệt timeout dừng chờ với hủy/reap process**.
44. **PowerShell tách cmdlet errors khỏi native `$LASTEXITCODE`**.
45. **PowerShell xác nhận object serialization, streams 1–6 và encoding version**.
46. **CMD nhận diện `%ERRORLEVEL%`, `exit /b` và expansion trong blocks**.
47. **Đặt test cho lookup/permission/redirection failure trước khi CLI chạy**.
48. **Không dùng raw stdout/stderr string keyword làm success oracle duy nhất**.
49. **Kiểm tra hậu điều kiện**: output validity, side effects, temp files, running children.
50. **Viết code review comment có input tái hiện, actual/expected, impact và fix**.

### Mẫu hợp đồng review ngắn

```text
script: review_filter
runtime: Bash version verified
stdin:
  mode: UTF-8 line records
  empty: allowed
  missing_final_newline: accepted
stdout:
  format: NDJSON
  diagnostic_noise: forbidden
  partial_output_on_failure: possible
stderr:
  format: event fields only
  secrets: forbidden
exit_status:
  0: complete
  2: invalid record
  64: invalid invocation
verification:
  assert stdout schema + stderr policy + status + cleanup
```

Mẫu chỉ là **template tài liệu**, không phải chứng cứ một chương trình đang chạy đúng. Đối với script bất kỳ, sửa từng trường dựa trên yêu cầu và quan sát thực tế; đừng tự áp hợp đồng của `review_filter` cho mọi CLI.

## 107. Câu hỏi tự kiểm tra

1. Bốn giao diện cần kiểm tra khi review một script là gì?
2. Vì sao in “SUCCESS” lên stdout chưa chứng minh process thành công?
3. Khi nào stdin nhận EOF ngay thay vì dữ liệu?
4. Dòng rỗng và zero-byte stdin khác nhau thế nào?
5. Tại sao file không có newline cuối dễ bị vòng `while read` bỏ sót record?
6. `IFS= read -r` giải quyết hai vấn đề gì?
7. Vì sao Bash variable không là nơi an toàn để giữ binary NUL bytes?
8. Khi truyền danh sách filename qua pipeline trên Unix, khi nào nên dùng NUL delimiter?
9. `-t 0` trong Bash dùng để kiểm tra gì?
10. Vì sao một tool con thừa kế stdin có thể làm hỏng pipeline của parent?
11. Backpressure có thể khiến producer xảy ra hành vi nào?
12. Vì sao `head` kết thúc sớm có thể gây SIGPIPE?
13. stdout chứa JSON rồi thêm dòng debug có còn là một JSON document không?
14. `echo` có thể kém ổn định hơn `printf '%s\n'` ở đâu?
15. Vì sao `printf "$userInput"` không phải cách in text an toàn?
16. Một stderr warning có luôn đồng nghĩa exit nonzero không?
17. Một process trả exit 2 có bắt buộc in stderr không?
18. `2>&1` trong Bash nhân bản connection của descriptor nào?
19. Hai lệnh `>file 2>&1` và `2>&1 >file` khác nhau ra sao?
20. Khi nào gộp stderr vào stdout phá một parser JSON?
21. `tee` có thể làm tăng bản sao dữ liệu nhạy cảm như thế nào?
22. Khi collector gộp stdout/stderr, có đảm bảo thứ tự mọi dòng giống source không?
23. Vì sao binary output không nên đi qua text decoding tự động?
24. Lý do nên tạo staging trước khi publish output cuối?
25. Trong Bash, status mặc định của pipeline thường lấy từ stage nào?
26. `set -o pipefail` thay đổi cách xác định pipeline status thế nào?
27. `PIPESTATUS` cần được đọc khi nào?
28. Vì sao `printf 'debug'` giữa pipeline và `PIPESTATUS` là lỗi?
29. `if ! command; then rc=$?` có thể lưu status sai như thế nào?
30. `set -e` có hoạt động như try/catch cho mọi lệnh Bash không?
31. Vì sao `local value="$(tool)"` có thể che code của `tool`?
32. Command substitution có giữ nguyên newline cuối stdout không?
33. Vì sao background process cần `wait` để biết kết quả cuối?
34. `grep` không match thường dùng status nào và có phải crash không?
35. Khi nào shell redirection có thể fail trước khi executable chạy?
36. Vì sao exit 0 chưa chứng minh output đúng schema?
37. PowerShell object pipeline khác Unix byte pipe ở đâu?
38. `Write-Output`, `Write-Error` và `Write-Warning` đi qua những streams nào?
39. PowerShell `$?` thuộc kiểu gì và khác Bash `$?` thế nào?
40. `$LASTEXITCODE` nên được chụp vào lúc nào?
41. PowerShell `Write-Error` có mặc định luôn ném terminating exception không?
42. Khi nào `-ErrorAction Stop` hữu ích?
43. `Start-Transcript` hay `Write-Host` có bảo đảm secret không được log không?
44. Vì sao output của `Format-Table` không là JSON API tự động?
45. Windows PowerShell 5.1 và PowerShell 7+ có những rủi ro encoding nào?
46. `Wait-Job -Timeout` có tự dừng job không?
47. CMD `if errorlevel 1` có phải so sánh `ERRORLEVEL==1` không?
48. Vì sao `%ERRORLEVEL%` trong CMD parenthesized block có thể cũ?
49. Khi script bị timeout, ngoài exit status cần kiểm tra thêm những hậu điều kiện nào?
50. Mô tả một nhận xét code review đầy đủ cho lỗi stdout trộn diagnostics với JSON và trả exit 0 khi thất bại.

## 108. Gợi ý đáp án và hướng tự đánh giá

- **1–5:** Stdin, stdout, stderr và numeric exit status. “SUCCESS” là text; parent đọc status qua process API. EOF xảy ra khi input stream hết/đóng. Dòng rỗng có newline còn zero-byte input không có record. `read` có thể trả false với record cuối thiếu newline, cần xử lý phần dữ liệu đã đọc.
- **6–10:** `IFS=` giữ whitespace, `-r` giữ backslash. Bash variable không bảo toàn NUL. NUL delimiter giúp phân biệt filename có newline trên Unix. `-t 0` kiểm tra stdin là terminal. Child có thể tiêu thụ bytes của pipe trước bước chính.
- **11–15:** Consumer chậm làm pipe buffer đầy và producer block; consumer đóng sớm có thể gây SIGPIPE/EPIPE. Debug line phá JSON protocol. `echo` có behavior option/escape khác implementations. `printf` cần format constant để input không bị parse như định dạng.
- **16–20:** Stderr có thể là warning; nonzero có thể không có stderr. `2>&1` sao chép stderr tới đích fd1 tại thời điểm chạy. Thứ tự redirection thay destination. Gộp streams hỏng JSON khi diagnostic không tuân schema.
- **21–25:** `tee` ghi thêm file/log copy; hai streams/collector có buffering. Text conversion phá binary bytes. Staging tránh partial final output. Pipeline Bash mặc định thường lấy status stage cuối.
- **26–30:** `pipefail` phản ánh stage nonzero phía phải nhất; `PIPESTATUS` phải đọc ngay. Một lệnh log làm status array thay đổi. `!` đảo status. Errexit có ngoại lệ ngữ cảnh, không thay kiểm tra lỗi tường minh.
- **31–35:** `local` có thể trả 0 che command substitution; `$(...)` bỏ newline cuối. `wait` thu status child. `grep` 1 thường là no-match, không phải crash. Shell có thể fail khi mở file redirection trước khi chạy program.
- **36–40:** Exit 0 không chứng minh schema; PowerShell pipeline truyền objects .NET. Success/error/warning tương ứng streams 1/2/3. PowerShell `$?` Boolean, Bash `$?` numeric. `$LASTEXITCODE` lấy ngay sau native command.
- **41–45:** Cmdlet errors thường có thể non-terminating; `-ErrorAction Stop` giúp catch theo trường hợp phù hợp. Host/transcript vẫn capture data. `Format-Table` tạo formatting representation, không JSON. PowerShell 5.1/7+ khác defaults về encoding/redirect native stdout và BOM.
- **46–50:** Wait-Job timeout chỉ giới hạn chờ; phải stop owned job riêng. CMD `if errorlevel 1` là lớn hơn hoặc bằng 1; percent expansion trong block có thể dùng giá trị trước đó. Timeout cần xác minh child dừng/reaped, temp resources và output state. Review comment phải có input tái hiện, stdout/stderr/status actual/expected, impact, fix và testcase.

Một câu trả lời đúng định nghĩa chưa đủ chứng minh script đã được review. Với câu 50, hãy trình bày **ít nhất một case có stdin cụ thể, kết quả của từng stream, exit status và phép kiểm tra sau sửa**. Nếu chưa chạy test ở runtime đích, ghi “CHƯA XÁC MINH” thay vì gán PASS.

## 109. Mẫu phiếu nhận xét code review có thể dùng ngay

```text
REVIEW_TARGET: <script path or component ID>
RUNTIME: <Bash/POSIX sh/PowerShell/CMD + version>
USE_CASE: <filter, CLI, batch, interactive>
SEVERITY: <critical, high, medium, low>
CONTRACT:
  stdin: <source, encoding, delimiter, EOF rules>
  stdout: <schema/bytes, empty/partial policy>
  stderr: <diagnostics and data-classification>
  exit: <success/failure codes>
REPRO:
  invocation: <safe fixture command>
  input_case: <dummy data only>
OBSERVED:
  stdout: <sanitized value or schema failure>
  stderr: <sanitized diagnostic>
  status: <numeric code>
EXPECTED:
  stdout: <schema or absence>
  stderr: <diagnostic policy>
  status: <numeric code>
IMPACT: <consumer failure, success false-positive, data leak>
FIX: <minimal code change with boundary ownership>
TESTS: <success/error/empty/no-final-newline/encoding/timeout>
EVIDENCE: <observed or NOT VERIFIED>
```

**Severity gợi ý:** critical/high khi script có thể công bố dữ liệu sai, xóa nhầm output, che thất bại deployment hoặc làm lộ secrets; medium khi phá parser trong một workflow xác định; low khi diagnostic naming chưa nhất quán mà không ảnh hưởng API. Mức độ thực tế còn phụ thuộc tác động và bối cảnh tổ chức, không chỉ tên lỗi.

Không đưa raw credential, customer input hoặc path riêng vào phiếu. Nếu lỗi phát sinh từ CI runner hoặc hệ điều hành cụ thể, ghi version, invocation mode và những ràng buộc quan sát được.

## 110. Kết luận

**Đánh giá một script qua stdin, stdout, stderr và mã thoát là đánh giá giao diện giữa các tiến trình, không chỉ đọc từng lệnh cho đúng cú pháp.** Stdin có thể là pipe rỗng, file, terminal hoặc một text/binary protocol với quy tắc EOF riêng. Stdout phải giữ đúng định dạng dữ liệu mà consumer mong đợi. Stderr phục vụ chẩn đoán nhưng không tự đồng nghĩa thất bại và không phải kênh được phép in mọi thông tin nhạy cảm. Mã thoát phải phản ánh kết quả thực, kể cả khi pipeline, wrapper, cleanup hoặc native process gặp lỗi.

Trong **Bash**, hãy kiểm tra `IFS= read -r`, file descriptors, `2>&1`, `$?`, `pipefail`, `PIPESTATUS`, command substitution và `wait`. Trong **PowerShell**, phân biệt object pipeline với native text/byte streams, `Write-Output`/`Write-Error`, `$?` với `$LASTEXITCODE`, encoding và process-boundary exit. Với **CMD/batch**, cần hiểu `%ERRORLEVEL%`, `exit /b`, các vòng expansion và redirection.

Một review có giá trị cần chứng minh bằng **fixtures, stdout/stderr tách biệt, numeric status, schema validation và hậu điều kiện**, đồng thời biết khi nào output có thể partial và cần staging trước publish. Đây là cách kết hợp kiến thức shell, quoting, PATH, streams, pipeline, process và exit codes của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** để tạo automation **dễ tích hợp, dễ kiểm thử và không che giấu lỗi**.
