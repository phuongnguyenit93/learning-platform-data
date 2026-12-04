# Thiết kế đầu ra máy đọc được và mã thoát có nghĩa

Một lệnh chạy từ terminal có thể rất dễ hiểu đối với con người: in “Đã xử lý 12 mục” rồi kết thúc. Nhưng khi lệnh được gọi từ một script Bash, PowerShell, một pipeline CI hoặc một dịch vụ giám sát, hệ thống cần biết **12 là dữ liệu gì, kết quả có hoàn chỉnh không, lệnh thành công hay thất bại và phải làm gì tiếp theo**. Một thông báo đẹp mắt không tự trả lời được các câu hỏi đó.

Bài **“Thiết kế đầu ra máy đọc được và mã thoát có nghĩa”** thuộc chương **Tự động hóa**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module tập trung vào shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script và tiến trình, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn và dễ kiểm tra. Bài này hướng dẫn thiết kế **giao diện đầu ra của chương trình dòng lệnh** sao cho một ứng dụng khác có thể tiêu thụ đáng tin cậy.

**Sau khi học, bạn có thể:**

- Phân biệt ba kênh **stdout (dữ liệu), stderr (thông tin chẩn đoán) và exit status (trạng thái hoàn tất)**.
- Chọn JSON, JSON Lines/NDJSON, CSV/TSV hoặc văn bản theo đặc tính người tiêu thụ.
- Thiết kế schema, kiểu dữ liệu, encoding, tên trường, phiên bản và cam kết tương thích.
- Trả mã thoát 0 và nonzero **theo hợp đồng nghiệp vụ**, không dựa vào sự hiện diện của chữ “Success” trong output.
- Phân biệt **không có kết quả hợp lệ**, **kết quả rỗng**, **lỗi**, **cảnh báo** và **dữ liệu một phần**.
- Bảo vệ stdout không bị lẫn log/progress/ANSI color, và bảo vệ stderr không làm lộ token hoặc thông tin nhạy cảm.
- Xử lý pipeline, redirection, streaming, pipe bị đóng, timeout và signal mà không đánh dấu thành công sai.
- Viết một chương trình Python hoàn chỉnh xuất JSON/JSONL, tự kiểm tra bằng subprocess và gọi an toàn từ Bash/PowerShell/CMD.
- Tạo test contract cho cả payload, mã lỗi, schema và tính toàn vẹn đầu ra.
- Thiết kế quy tắc CI/automation có thể debug và mở rộng phiên bản.

## 1. Vì sao đầu ra dành cho máy khác đầu ra dành cho người?

Con người có thể đọc:

~~~text
Đang kiểm tra...
Đã tìm thấy 3 mục.
Xử lý hoàn tất!
~~~

Nhưng một chương trình khác không thể chắc chắn:

- Dòng nào chứa dữ liệu chính?
- Chữ “3” là count hay một phần thông báo?
- Lệnh có trả đủ tất cả mục hay chỉ in một thông báo?
- Nếu có lỗi, câu chữ được dịch sang ngôn ngữ khác thì parser làm sao?
- Khi format console thêm màu, progress bar, timestamp thì parser có vỡ không?

Một giao diện máy đọc được nên có **hợp đồng được công bố và được kiểm thử**, chứ không đòi consumer dựa vào từng chữ của thông báo console.

### 1.1. Một câu lệnh có hai loại người tiêu thụ

| Người tiêu thụ | Thông tin cần | Thiết kế phù hợp |
| --- | --- | --- |
| Con người | Tóm tắt, giải thích, tiến độ | `--human` hoặc chẩn đoán thân thiện |
| Script, CI, API gateway | Schema cố định, status, dữ liệu | `--format json` / `--format jsonl`, exit contract |
| Công cụ lọc stream | Một bản ghi trên một dòng | JSON Lines hoặc TSV theo hợp đồng |
| Hệ giám sát | Trạng thái, số lượng, thời gian | Structured event/metric và exit status |
| Trình xử lý hậu kỳ | Dữ liệu đầy đủ, dễ validate | JSON document với schema và phiên bản |

Không bắt buộc một CLI hỗ trợ tất cả các format. Một công cụ nhỏ có thể chỉ cần một định dạng chuẩn ổn định, nhưng **phải nói rõ nó xuất cái gì**.

### 1.2. “Máy đọc được” không có nghĩa “chỉ toàn chữ số”

Ví dụ JSON có thể biểu diễn string tiếng Việt, boolean, số, mảng và object. Quan trọng là consumer biết **schema** và parser hỗ trợ encoding, chứ không phải chương trình chỉ in ASCII.

### 1.3. Chương trình có thể vẫn dễ sử dụng với con người

Một CLI hữu ích có thể chọn format theo flag, chẳng hạn:

~~~text
mytool scan --format json
mytool scan --format jsonl
mytool scan --format human
~~~

Đây là **ví dụ giao diện do ta thiết kế**, không phải cú pháp được mọi tool hỗ trợ. Khi cho script dùng, nên chọn format tường minh thay vì dựa vào việc stdout có gắn TTY hay không.

## 2. Ba kênh độc lập: stdout, stderr và exit status

~~~text
                  process / CLI
                       |
           +-----------+------------+
           |           |            |
           v           v            v
        stdout       stderr      exit status
        (fd 1)       (fd 2)      (khi process
       dữ liệu      diagnostic    kết thúc)
           |           |            |
           +--> parser |            +--> control flow
                       +--> logs / operator
~~~

Trên POSIX và trong nhiều môi trường shell, stdout là file descriptor 1, stderr là descriptor 2. Trên Windows, standard output/error handles có khái niệm tương ứng nhưng không nên suy mọi API Windows đều là POSIX FD.

### 2.1. Quy tắc thực dụng

- **stdout:** chuỗi dữ liệu hợp lệ theo format mà consumer đã yêu cầu.
- **stderr:** thông báo chẩn đoán, cảnh báo, tiến độ khi phù hợp và có thể được che thông tin nhạy cảm.
- **exit status:** câu trả lời ngắn về *kết quả toàn bộ thao tác* theo hợp đồng chương trình.

Nếu tool trả JSON, stdout nên chứa **JSON hợp lệ và chỉ JSON**. Một dòng `Loading...` chen trước JSON có thể làm parser không đọc được.

### 2.2. stderr không phải một “bit thất bại”

Một command có thể in cảnh báo ở stderr và kết thúc mã 0 khi dữ liệu vẫn chính xác. Ngược lại, command có thể trả mã 4 và không có stderr do lỗi đã được báo bằng cách khác. **Không suy thành công/thất bại chỉ từ việc stderr rỗng hay không.**

### 2.3. stdout không phải tín hiệu hoàn tất

Một process có thể in `{"status":"ok"}` rồi bị kill trước khi commit output file. Bên gọi cần quan sát **process termination** và, nếu nghiệp vụ cần, **kết quả đầu ra**. Chỉ thấy payload không đủ để suy thao tác đã hoàn tất.

### 2.4. Cần quan sát theo đúng process

Nếu một wrapper gọi child, mã thoát mà CI thấy có thể là **mã wrapper**, không phải mã child. Wrapper phải chủ động chuyển hoặc ánh xạ lỗi; nếu wrapper luôn trả 0 thì thông tin trạng thái bị mất.

## 3. Hợp đồng tối thiểu trước khi viết code

Trước khi chọn lệnh `print`/`Write-Output`, hãy chốt một bản hợp đồng:

| Thành phần | Câu hỏi cần quyết định |
| --- | --- |
| Command/flags | Lệnh nào? `--format` có những giá trị gì? |
| stdout format | JSON document hay mỗi dòng là một record? |
| Schema | Trường bắt buộc, kiểu, ý nghĩa, đơn vị |
| Empty result | `[]`, object count 0, hoặc không có dòng? |
| Error behavior | stdout rỗng, partial data, hay error envelope? |
| stderr | Message cho người, mã diagnostic, có progress không? |
| Exit status | 0 khi nào? Mã khác 0 có phân loại không? |
| Version | Thêm field/đổi kiểu xử lý ra sao? |
| Encoding | UTF-8, LF, BOM hoặc locale theo OS nào? |
| Resource limit | Giới hạn size, timeout, max records |
| Security | Có secrets/PII không, khi nào được log? |
| Completion | Đâu là bằng chứng payload hoàn chỉnh? |

### 3.1. Một hợp đồng demo rõ ràng

Bài này dùng chương trình giả định `record-report`:

~~~text
Input: --count N, --format json|jsonl, --verbose, --simulate-error
N: số nguyên từ 0 đến 10
Success: code 0, xuất dữ liệu đúng schema
Invalid invocation/config: code 2, stdout rỗng, stderr báo lỗi
Simulated operation failure: code 4, stdout rỗng, stderr báo lỗi
Diagnostic verbosity: stderr, không thay schema stdout
~~~

Các mã này do **chúng ta tự định nghĩa cho demo**, không phải quy ước bắt buộc của mọi ứng dụng. Phần thực hành sẽ triển khai hợp đồng rồi chạy test.

### 3.2. Hãy viết consumer expectation

Một consumer theo hợp đồng trên nên:

1. Khởi chạy công cụ với format rõ.
2. Chờ process kết thúc, có timeout.
3. Kiểm tra exit status.
4. Chỉ parse stdout như JSON/JSONL khi quy tắc cho phép.
5. Validate schema, dữ liệu và số lượng.
6. Dùng stderr để điều tra lỗi, không xem stderr như dữ liệu.
7. Không commit kết quả không hoàn chỉnh.

Thứ tự xử lý có thể thay đổi khi stream lớn, nhưng **điều kiện đánh dấu thành công** không nên thay.

## 4. JSON document: lựa chọn phù hợp cho kết quả hữu hạn

Ví dụ một payload JSON đầy đủ:

~~~json
{
  "schema_version": 1,
  "status": "ok",
  "count": 2,
  "items": [
    {"id": 1, "label": "item-1"},
    {"id": 2, "label": "item-2"}
  ]
}
~~~

Ưu điểm:

- Biểu diễn nested data, array, string, number, boolean, null.
- Có parser chuẩn trong Python, JavaScript, PowerShell và nhiều ngôn ngữ.
- Có thể validate type, required fields và semantic invariants.
- Một document chỉ được xem là hoàn chỉnh sau khi parse thành công và process có kết quả hợp lệ.

### 4.1. JSON phải là JSON, không phải “gần giống JSON”

~~~text
{count: 2}           # không phải JSON chuẩn: key thiếu quote
{'count': 2}         # single quote không hợp lệ
{"count": 2,}        # trailing comma không hợp lệ
{"count": NaN}       # NaN không hợp lệ theo JSON chuẩn
~~~

Các dòng trên là **ví dụ sai**. Đừng tự ghép JSON bằng string interpolation với dữ liệu chưa escape. Dùng serializer chuẩn và cấu hình nó tạo JSON hợp lệ, không cho phép NaN/Infinity tùy tiện.

### 4.2. JSON string và Unicode

Chuỗi `"tiếng Việt"` hợp lệ trong JSON; có thể xuất trực tiếp trong UTF-8 hoặc biểu diễn bằng escapes như `\u...`. Consumer cần dùng cùng quy ước encoding/decoding, nhất là khi output đi qua Windows console hoặc file.

### 4.3. JSON number và độ chính xác liên ngôn ngữ

Một số consumer JavaScript biểu diễn số bằng IEEE-754 double, nên số nguyên vượt `2^53-1` không được biểu diễn chính xác trong dạng Number thông thường. Với ID rất lớn, hãy cân nhắc **string có schema rõ** thay vì JSON number rồi yêu cầu consumer đoán.

### 4.4. Không thay schema vì con người muốn câu chữ đẹp hơn

Nếu key `count` đã có nghĩa “số bản ghi”, không đổi nó thành `total_items` mà không versioning/migration. Một thay đổi nhỏ trong console UI có thể là thay đổi **API hợp đồng** đối với consumer tự động.

## 5. JSON Lines (NDJSON): nhiều bản ghi, mỗi dòng một JSON

JSON Lines/NDJSON hữu ích khi số bản ghi lớn hoặc cần stream ngay thay vì giữ toàn bộ mảng:

~~~jsonl
{"schema_version":1,"type":"item","id":1,"label":"item-1"}
{"schema_version":1,"type":"item","id":2,"label":"item-2"}
{"schema_version":1,"type":"summary","count":2}
~~~

Mỗi dòng trên là **một JSON value**; consumer đọc theo line boundary. Các format JSON Lines và NDJSON có các quy ước tương tự nhưng mức bắt buộc cụ thể phụ thuộc hợp đồng; ghi rõ quy tắc của tool.

### 5.1. Một dòng vật lý phải chứa trọn một record

Nếu field chứa newline, serializer phải escape thành `\n` **bên trong JSON string**, không tự in thành newline vật lý. Điều này giữ invariant một dòng = một record.

### 5.2. Empty result vẫn cần được định nghĩa

Với demo:

~~~json
{"schema_version":1,"type":"summary","count":0}
~~~

Không có item, nhưng có **summary record** xác nhận chuỗi kết thúc thành công. Một tool khác có thể cho dòng output rỗng cho “không tìm thấy”, nhưng consumer cần biết điều này trước.

### 5.3. Hãy có cách xác nhận stream hoàn tất

Nếu process stream hai item rồi bị kill, consumer có thể đã thấy một số item dù công việc chưa hoàn chỉnh. Demo dùng **summary cuối cùng** cùng **exit code 0**; consumer chỉ commit sau khi thấy đủ record và summary. Summary không tự bảo đảm output nếu process vẫn fail — cần cả hai điều kiện.

### 5.4. Không gộp nhiều JSON documents tùy tiện

~~~text
{"id":1}{"id":2}
~~~

Đây không phải một JSON document hợp lệ và cũng không phải hai dòng NDJSON. Đã chọn JSONL thì mỗi record phải có delimiter đúng, kể cả record cuối.

## 6. CSV/TSV: bảng dữ liệu cần parser đúng

Khi kết quả là các hàng/cột phẳng, CSV hoặc TSV có thể tiện hơn JSON:

~~~csv
id,name,count
1,"Alice, A.",4
2,"Dòng ""đặc biệt""",0
~~~

Với CSV, dấu phẩy, dấu nháy và newline có thể nằm **trong một ô**; không thể parse tổng quát bằng `line.split(',')`. Dùng thư viện CSV chuẩn và định nghĩa delimiter, quoting, encoding, header, kiểu dữ liệu và cách biểu diễn null/empty.

### 6.1. Kiểu dữ liệu và số 0 đầu

CSV cung cấp text; khi consumer tự đổi `00124` thành số 124, nó có thể làm hỏng một ID. Nêu rõ trường nào phải được giữ là string, trường nào là số, cách encode boolean và thời gian. Thứ tự cột cũng là một phần hợp đồng.

### 6.2. Header không chứng minh file hoàn chỉnh

Một process có thể in header rồi lỗi ở dòng thứ hai. CSV partial vẫn có thể đọc được, nhưng không có nghĩa batch đã thành công. Consumer cần exit status, expected count hoặc marker hoàn tất.

### 6.3. Formula injection khi mở bằng spreadsheet

Một cell từ input không tin cậy bắt đầu bằng `=`, `+`, `-` hoặc `@` có thể bị một số ứng dụng spreadsheet diễn giải thành công thức tùy phiên bản/cấu hình. **CSV hợp lệ về cú pháp chưa chắc an toàn khi mở bằng bảng tính**; nếu định xuất cho spreadsheet, cần chính sách xử lý riêng và thử nghiệm ở consumer.

### 6.4. Chọn format phù hợp

| Nhu cầu | Thường chọn |
| --- | --- |
| Object lồng nhau, boolean/null/list | JSON |
| Stream hàng triệu bản ghi | JSONL/NDJSON |
| Dữ liệu phẳng, dùng bảng tính | CSV/TSV với schema rõ |
| Một giá trị duy nhất, script đơn giản | Text có grammar được công bố |

## 7. Text thuần vẫn cần một hợp đồng

Đầu ra `42` có thể hợp lý nếu hợp đồng nói: “stdout chứa một số nguyên thập phân, newline cuối, không có dòng khác”. Nếu ngày mai đổi thành `42 items`, một script dùng `int(output)` sẽ hỏng.

### 7.1. key=value không tự thành format chuẩn

~~~text
count=42
status=ok
~~~

Cần quy định dấu `=` trong value, newline, khoảng trắng, duplicate keys và encoding. Nếu không, mỗi consumer sẽ tự xây parser khác nhau. Với nhiều trường, chọn JSON/CSV đã có parser chuẩn thường dễ duy trì hơn.

### 7.2. Color và progress không được chen vào stdout máy đọc được

ANSI escapes, spinner hoặc progress bar có thể làm hỏng JSON. Nếu tool hỗ trợ `--format json`, giữ stdout chỉ chứa payload. Diagnostic có thể ở stderr với `--quiet`/`--no-color` theo contract.

### 7.3. TTY detection không thay lựa chọn tường minh

Một tool có thể tự chọn human format khi stdout là TTY. Scripts nên truyền `--format json` hoặc flag tương đương thay vì dựa vào terminal/pipe detection, vốn có thể khác giữa local, CI và service.

## 8. Schema: cấu trúc, kiểu và invariant

Xét JSON:

~~~json
{
  "schema_version": 1,
  "status": "ok",
  "count": 2,
  "items": [
    {"id": 1, "label": "item-1"},
    {"id": 2, "label": "item-2"}
  ]
}
~~~

| Key | Kiểu | Bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `schema_version` | integer | Có | Phiên bản schema |
| `status` | string enum | Có | Trong payload thành công là `ok` |
| `count` | integer ≥ 0 | Có | Số record |
| `items` | array | Có | Danh sách record |
| `items[].id` | integer ≥ 1 | Có | ID của record demo |
| `items[].label` | string | Có | Nhãn demo |

Invariant: `count == len(items)` và các ID trong ví dụ là `1,2,...,count`. **JSON parse thành công không đủ** nếu count không khớp dữ liệu.

### 8.1. Missing, null, empty, zero khác nhau

`{"count":0,"items":[]}` là kết quả rỗng **hợp lệ**; `{"count":null,"items":null}` hoặc object không có key là schema khác. Nêu rõ optional/null và không đoán từ truthiness.

### 8.2. Đừng in string thay cho boolean hoặc number

`{"enabled":false}` và `{"enabled":"false"}` khác kiểu. Duration nên có đơn vị trong key (ví dụ `duration_ms`); timestamp nên có timezone rõ như ISO 8601 với `Z`/offset.

### 8.3. Thứ tự và độ chính xác

JSON object không cần được consumer dựa vào thứ tự key, nhưng **thứ tự item trong array** có thể có ý nghĩa. ID lớn hơn `2^53-1` có thể không giữ chính xác khi vào JavaScript Number; cân nhắc xuất string cho định danh nguyên lớn xuyên ngôn ngữ.

## 9. Exit code: tín hiệu về kết quả, không thay payload

Quy ước thường gặp là **0 thành công**, giá trị khác 0 có ý nghĩa cần xử lý. Tuy nhiên không có bảng mã chung bắt buộc mọi chương trình sử dụng giống nhau: ví dụ `grep` có thể trả 1 khi không tìm thấy match; `diff` có thể trả 1 khi hai tệp khác nhau; các tool như `robocopy` có quy tắc riêng. Đọc hợp đồng của chính tool trước khi diễn giải.

### 9.1. Hợp đồng exit code của demo

| Code | Ý nghĩa | stdout | stderr |
| --- | --- | --- | --- |
| 0 | Operation hoàn tất theo contract | JSON/JSONL hợp lệ | Có thể có diagnostic khi verbose |
| 2 | CLI usage/value sai | Rỗng | Usage/error |
| 4 | Operation mô phỏng thất bại | Rỗng | Diagnostic |
| Khác | Lỗi launch/runtime/wrapper khác | Không được giả định | Dùng diagnostic đáng tin |

Mã `2` và `4` là **quy ước của chương trình demo**, không phải luật cho mọi CLI.

### 9.2. Không có dữ liệu có thể là thành công

Liệt kê một danh sách rỗng có thể trả `0` với `[]` hoặc `count=0`. Nhưng “không tìm thấy record bắt buộc” trong một workflow khác có thể là lỗi. Hãy định nghĩa theo nghiệp vụ, đừng dùng nonzero hay zero chỉ theo cảm giác.

### 9.3. Mã lỗi nên đủ ít và rõ

Nếu chọn `2=usage`, `3=missing resource`, `4=processing failed`, cần document trường hợp phát sinh, hành vi retry, mức độ nghiêm trọng và cách caller xử lý. Không đặt quá nhiều số không có ý nghĩa thực tế.

### 9.4. Không trả 0 để che lỗi

Một wrapper in `Failed` rồi `exit 0` có thể khiến scheduler đánh dấu job thành công. Cần **chuyển mã child hoặc ánh xạ** về mã của workflow, không mặc định 0 vì script đã chạy tới cuối.

## 10. Đặc điểm exit status theo OS và shell

### 10.1. POSIX và mã 0–255

Trên các Unix-like shell phổ biến, exit status thường được trình bày trong khoảng 0–255, các giá trị vượt miền có thể bị quy đổi. Với CLI portable, nên chọn tập mã nhỏ, tránh các giá trị dễ nhập nhằng với signal/launcher.

### 10.2. Signal termination khác chủ động exit

Bash có thể trình bày signal termination bằng mã ≥128 liên quan số signal; Python `subprocess.returncode` trên POSIX có thể là số âm. Đây là **hai cách biểu diễn termination**, không phải hai lệnh `exit` khác nhau do child tự thực hiện.

### 10.3. Windows có exit code 32-bit

Windows process có mã thoát 32-bit; CMD/PowerShell hoặc language wrapper có thể trình bày signed/unsigned khác nhau. Đừng áp quy tắc modulo 256 của Unix shell lên tất cả ứng dụng Windows.

### 10.4. sysexits không phải chuẩn bắt buộc

Một số môi trường tham khảo `sysexits.h`, nhưng nhiều công cụ không sử dụng. Nếu dự án chọn bảng đó, ghi rõ dependency; nếu không, công bố mã của riêng mình.

### 10.5. Lỗi launch có thể không có child exit code

Executable không tồn tại hoặc OS từ chối tạo process là **lỗi launcher**, có thể xuất hiện qua exception hoặc mã do shell/wrapper sinh ra. Không suy đây là exit code do một child đã chạy tự trả.

## 11. Lỗi, cảnh báo và dữ liệu: nên ở kênh nào?

Không nên đặt mọi thứ vào stdout chỉ vì `print` dễ dùng.

| Thông tin | Kênh khuyến nghị | Điều kiện |
| --- | --- | --- |
| JSON kết quả | stdout | Đúng schema đã chọn |
| Progress “10/100” | stderr hoặc kênh telemetry | Không làm bẩn stdout |
| Warning recoverable | stderr | Vẫn có thể code 0 nếu hợp đồng cho phép |
| Lỗi validation CLI | stderr | Nonzero, không in payload thành công |
| Stack trace nội bộ | stderr/log được bảo vệ | Không lộ bí mật; có thể che ở production |
| Dữ liệu lớn binary | stdout bytes hoặc file | Không trộn text, chọn protocol rõ |
| Kết quả nghiệp vụ rỗng | stdout theo schema | Code 0 hoặc nonzero theo contract |

### 11.1. Việc phân kênh không tự động trong mọi ngôn ngữ

Python `print` mặc định ra stdout, còn `print(..., file=sys.stderr)` ra stderr. Bash `printf ... >&2` ra stderr. PowerShell có các output streams riêng và native executable không nhất thiết diễn giải giống PowerShell cmdlet; phải kiểm tra đúng layer.

### 11.2. Cảnh báo vẫn cần mã/loại rõ

Một cảnh báo “cache stale” có thể chấp nhận nếu dữ liệu hợp lệ; “checksum mismatch” có thể là fatal. Nếu warning ảnh hưởng độ tin cậy, đừng cứ in một dòng rồi trả 0 mà không có field thể hiện tình trạng trong payload hoặc exit code tương ứng.

### 11.3. Diagnostic không phải là schema máy đọc được mặc định

Đừng viết automation phụ thuộc vào câu `"Error: file missing"` bằng regex khi chương trình có thể được dịch hoặc đổi wording. Dùng exit code/documented error envelope; nếu cần machine-readable error, định nghĩa kênh/schema lỗi riêng hoặc JSON error response rõ.

## 12. Atomicity: kết quả có đầy đủ hay chưa?

**Atomic output** theo nghĩa hợp đồng là consumer chỉ nhận/commit kết quả khi đã đáp ứng các điều kiện hoàn tất. Nó không đồng nghĩa mọi command có thể bảo đảm atomic file write hoặc transaction xuyên hệ thống.

~~~text
Producer                             Consumer
   |                                     |
   |----> stdout bytes ----------------> | buffer/parse
   |                                     | validate schema
   |----> process exit status ---------> |
   |                                     | check success
   |                                     v
   |                                  commit/use result
~~~

### 12.1. Với JSON document nhỏ

Có thể tính toàn bộ payload trong memory, serialize hoàn chỉnh rồi ghi stdout, kết thúc code 0. Nếu quá trình bị ngắt trong lúc ghi, stdout có thể là một **JSON document bị cắt**; parser sẽ từ chối.

### 12.2. Với JSONL streaming

Consumer có thể xử lý từng item nhưng nên **chưa ghi commit không thể đảo ngược** trước khi nhận summary cuối + status 0, trừ khi giao thức có cơ chế idempotency/recovery riêng. Cần quy định record cuối là gì, count hay checksum được validate thế nào.

### 12.3. Với output file quan trọng

Một pattern phổ biến: ghi tệp tạm **trong cùng filesystem và thư mục phù hợp**, flush/đóng, validate, rồi thay tên/replace theo khả năng OS. **Rename/replace atomicity và durability** phụ thuộc OS/filesystem và API; không hứa mọi đường dẫn network hoặc cross-volume rename đều atomic/durable. Cần sync/transaction nếu ứng dụng yêu cầu độ bền cao.

### 12.4. Consumer không được “chốt” chỉ vì nhìn thấy dòng đầu

Nếu process in:

~~~jsonl
{"type":"item","id":1}
{"type":"item","id":2}
~~~

rồi bị kill, record cuối hợp lệ JSON nhưng **chuỗi kết quả vẫn chưa hoàn chỉnh** theo contract có summary. Consumer phải phát hiện thiếu summary/nonzero status.

### 12.5. Success phải bao hàm hậu điều kiện nghiệp vụ

Code 0 cho lệnh export nên có nghĩa các dữ liệu/đối tượng được yêu cầu đã được xuất đầy đủ theo định nghĩa. Nếu output được tạo nhưng checksum không khớp, tool cần trả lỗi và không công bố “success” chỉ vì lệnh ghi đã chạy.

## 13. Flush, buffering, backpressure và Broken Pipe

### 13.1. Buffering giúp hiệu năng nhưng ảnh hưởng độ trễ

stdout nối với terminal, pipe hoặc file có thể có chế độ buffering khác nhau tùy runtime. Chương trình xuất JSONL theo thời gian có thể cần flush theo batch/record khi consumer cần thấy cập nhật kịp thời. Flush quá thường xuyên làm tăng overhead.

### 13.2. Pipe có dung lượng giới hạn

Nếu child ghi stdout nhanh hơn consumer đọc, producer có thể **block** (backpressure). Đây là điều bình thường của stream, không nhất thiết là lỗi. Một producer không kiểm soát tốc độ có thể tiêu thụ nhiều memory nếu thư viện tự buffer vô hạn.

### 13.3. Consumer đóng pipe sớm

Ví dụ:

~~~bash
# Pipe consumer chỉ đọc một dòng:
producer | head -n 1
~~~

Khi `head` đóng đầu đọc sau một dòng, producer có thể nhận SIGPIPE hoặc lỗi ghi như `BrokenPipeError`. Đây có thể là kết quả có chủ đích của consumer. **Không tự xem pipeline thành công chỉ vì head trả 0**; phải biết các thành phần nào cần hoàn tất.

### 13.4. Không in traceback vào stdout khi pipe bị đóng

Nếu ghi stdout thất bại, tool không nên in một JSON “success” khác. Có thể xử lý Broken Pipe ở wrapper theo chính sách riêng, nhưng không che một thao tác nghiệp vụ thất bại hoặc ghi sai trạng thái nếu chưa hiểu nguyên nhân.

### 13.5. Output quá lớn cần giới hạn và kiểm thử

JSON document đơn lẻ có thể ngốn RAM cả producer lẫn consumer; JSONL giúp stream nhưng cần cơ chế theo dõi count/size, event IDs và summary. Khi child sinh output vô hạn, supervisor cần timeout/quota và cách terminate phù hợp.

## 14. Pipe và exit code: điểm dễ mất lỗi trong Bash

Bash pipeline:

~~~bash
producer | consumer
~~~

Theo mặc định thông thường, status của pipeline phản ánh lệnh **cuối cùng**, không tự động là “tất cả lệnh đều thành công”. Nếu producer lỗi nhưng consumer trả 0, automation có thể đánh dấu thành công sai.

### 14.1. Bật pipefail có chủ đích

~~~bash
#!/usr/bin/env bash
set -o pipefail

# Dùng các công cụ có thật trong project:
# producer --format json | consumer
# rc=$?
~~~

Với `pipefail` trong Bash, pipeline trả status của **lệnh ngoài cùng bên phải có nonzero** (nếu có), ngược lại 0. Không mặc định cơ chế này tồn tại trong POSIX `sh` hoặc mọi shell.

### 14.2. Khi cần biết mã của từng process

~~~bash
# Ví dụ các commands chỉ in text/không thay dữ liệu:
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")

printf 'producer=%s consumer=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

`PIPESTATUS` là Bash array chứa status các pipeline components gần nhất. **Phải chụp ngay sau pipeline**, trước khi chạy lệnh khác làm thay đổi trạng thái này. Mã 7 ở đây do producer demo cố ý trả; consumer `cat` thường 0.

### 14.3. set -e không phải một bộ phân loại lỗi tự động

`set -e` có ngoại lệ/phức tạp trong `if`, `&&`, `||`, pipelines và functions. Đừng xem nó thay thế kiểm tra return codes theo contract. Với workflow quan trọng, kiểm tra và truyền trạng thái có chủ đích.

### 14.4. grep hoặc diff có thể trả 1 không phải hỏng công cụ

`grep` không có match thường trả 1, `diff` phát hiện khác biệt trả 1. Khi dùng `pipefail`, cần hiểu “1” đó có phải **kết quả nghiệp vụ bình thường** trong pipeline không, nếu không consumer/wrapper có thể xử lý sai.

## 15. Bash redirection: giữ dữ liệu sạch và trạng thái đúng

Ví dụ mong muốn đưa JSON vào file, lỗi vào stderr/log:

~~~bash
# Chỉ minh họa khi đã có tool và thư mục output được phép ghi:
# mytool --format json > ./result.json 2> ./diagnostics.log
# rc=$?
~~~

### 15.1. Redirection không tự xác nhận JSON

`> result.json` tạo/ghi output stream; file vẫn có thể rỗng hoặc chứa JSON dở dang nếu process lỗi. Consumer cần kiểm tra code, parse và validation trước khi dùng file.

### 15.2. Một dòng progress trên stdout làm hỏng JSON

~~~bash
# Không làm trong wrapper xuất JSON:
# echo "Starting..."
# mytool --format json
~~~

Hãy chuyển diagnostic ra stderr:

~~~bash
# Chỉ minh họa:
# printf '%s\n' 'Starting...' >&2
# mytool --format json
~~~

### 15.3. Tránh mất status của lệnh chính khi log

~~~bash
# Phác thảo:
# mytool --format json >result.json
# rc=$?
# printf 'mytool exit=%s\n' "$rc" >&2
# exit "$rc"
~~~

`rc=$?` phải xảy ra **ngay sau command** trước khi `printf`/cleanup ghi đè last status. Bên gọi vẫn phải validation file, không chỉ chuyển code.

### 15.4. Tránh lẫn stdout của wrapper với stdout của child

Nếu wrapper chính nó in thông tin như `Running tool...` ra stdout, consumer thấy chuỗi không phải JSON. Quy tắc: wrapper có machine-output contract nên **không in thêm gì vào stdout**, trừ khi đang tự tạo một payload khác theo schema được công bố.

## 16. Chương trình Python hoàn chỉnh: JSON/JSONL và mã thoát theo hợp đồng

Lưu script sau thành `record_report.py` **trong thư mục lab của bạn**. Nó chỉ tạo các record giả trong memory, in ra stdout và, nếu được yêu cầu, in thông báo chẩn đoán ở stderr. Nó **không đọc/xóa/sửa file, không gọi network và không nâng quyền**.

~~~python
#!/usr/bin/env python3
"""Demo machine-readable CLI. Python 3.10+; no external packages."""

import argparse
import json
import re
import sys


SCHEMA_VERSION = 1


def count_value(text: str) -> int:
    # Only ASCII decimal digits, no leading zeros except "0".
    if re.fullmatch(r"(?:0|[1-9][0-9]*)", text) is None:
        raise argparse.ArgumentTypeError(
            "count must be an integer written in decimal"
        )

    value = int(text)
    if not 0 <= value <= 10:
        raise argparse.ArgumentTypeError(
            "count must be between 0 and 10"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="record-report",
        description="Output synthetic records as JSON or JSONL",
    )
    parser.add_argument(
        "--count",
        type=count_value,
        default=2,
        help="number of synthetic records, from 0 to 10",
    )
    parser.add_argument(
        "--format",
        choices=("json", "jsonl"),
        default="json",
        help="machine output format",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="write a diagnostic to stderr",
    )
    parser.add_argument(
        "--simulate-error",
        action="store_true",
        help="fail before emitting any data",
    )
    return parser


def write_json(value: dict) -> None:
    # Do not permit NaN/Infinity, which are not valid standard JSON.
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    print(encoded)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    # All expected errors happen BEFORE writing machine output.
    if args.simulate_error:
        print(
            "error: simulated processing failure",
            file=sys.stderr,
        )
        return 4

    items = [
        {"id": index, "label": f"item-{index}"}
        for index in range(1, args.count + 1)
    ]

    if args.verbose:
        print(
            f"info: generated {len(items)} synthetic records",
            file=sys.stderr,
        )

    if args.format == "json":
        write_json({
            "schema_version": SCHEMA_VERSION,
            "status": "ok",
            "count": len(items),
            "items": items,
        })
    else:
        for item in items:
            write_json({
                "schema_version": SCHEMA_VERSION,
                "type": "item",
                **item,
            })

        write_json({
            "schema_version": SCHEMA_VERSION,
            "type": "summary",
            "count": len(items),
        })

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 16.1. Vì sao chương trình không tự ghép JSON text?

`json.dumps` xử lý escape cho dấu nháy, newline và Unicode. `allow_nan=False` tránh xuất NaN/Infinity sai JSON chuẩn. Dữ liệu đầu ra được tạo qua object và serializer, không ghép từ các phần raw input.

### 16.2. Vì sao có bộ parser tham số?

`argparse` tự kiểm tra tên flag, dạng giá trị của `--count` và `--format`. Giá trị sai khiến chương trình in usage/error ra **stderr** và kết thúc mã 2 theo cơ chế chuẩn của argparse. Điều này khác lỗi operation được mô phỏng với mã 4.

### 16.3. Vì sao lỗi mô phỏng xuất hiện trước khi in record?

Với `--simulate-error`, chương trình trả `4`, stderr có diagnostic và stdout **rỗng**. Đây là cách đơn giản để consumer không nhìn thấy payload “thành công” khi bài lab chủ động mô phỏng lỗi.

### 16.4. Vì sao luôn có summary trong JSONL?

Nếu `--count 0`, format JSONL vẫn xuất một summary có count 0. Với count >0, summary đứng sau tất cả item. Consumer có thể kiểm tra thứ tự, ID và số item trước khi công bố kết quả.

### 16.5. Ngoại lệ: --help là giao diện dành cho người

`argparse` có `--help`: in hướng dẫn ra stdout rồi kết thúc 0. Đây là **một control mode riêng**, không phải một lời gọi trả dữ liệu JSON/JSONL. Consumer không được truyền `--help` rồi cố parse help text như JSON. Nếu ứng dụng yêu cầu “mọi lời gọi code 0 phải luôn JSON”, cần một thiết kế protocol chặt hơn cho cả help/version; bài demo chọn UX thông thường.

### 16.6. Giới hạn của ví dụ Python

- Chỉ tạo dữ liệu giả, không có business transaction.
- Buffering, encoding của stdout, pipe bị đóng và OS kill có thể khiến output không hoàn chỉnh; consumer vẫn phải kiểm tra.
- Không xử lý riêng mọi lỗi bất ngờ; các lỗi runtime có thể trả code khác 0 và traceback trên stderr.
- Không có secret, path từ input, network hoặc output file. Nếu thêm các thao tác đó, cần validation, kiểm soát identity, size và cleanup.
- JSONL có thể được đọc streaming nhưng code 0 vẫn được xác định **sau khi process kết thúc**; summary một mình không thay thế status.

## 17. Kiểm thử hợp đồng từ một process cha

Để kiểm tra ba kênh một cách khách quan, lưu `test_record_report.py` cạnh `record_report.py`. Script này dùng Python hiện tại để gọi chương trình lab rồi xác minh status, stdout, stderr và schema.

~~~python
#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("record_report.py").resolve(
    strict=True
)


def run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=5,
    )


def test_json_success():
    result = run_tool("--format", "json", "--count", "2")
    assert result.returncode == 0
    assert result.stderr == ""
    obj = json.loads(result.stdout)
    assert obj["schema_version"] == 1
    assert obj["status"] == "ok"
    assert type(obj["count"]) is int
    assert obj["count"] == 2
    assert obj["items"] == [
        {"id": 1, "label": "item-1"},
        {"id": 2, "label": "item-2"},
    ]


def test_empty_result():
    result = run_tool("--count", "0")
    assert result.returncode == 0
    assert json.loads(result.stdout)["items"] == []


def test_jsonl():
    result = run_tool("--format", "jsonl", "--count", "2")
    assert result.returncode == 0
    records = [json.loads(x) for x in result.stdout.splitlines()]
    assert [x["type"] for x in records] == [
        "item", "item", "summary"
    ]
    assert [x["id"] for x in records[:-1]] == [1, 2]
    assert records[-1]["count"] == 2
    assert all(x["schema_version"] == 1 for x in records)


def test_jsonl_empty():
    result = run_tool("--format", "jsonl", "--count", "0")
    assert result.returncode == 0
    records = [json.loads(x) for x in result.stdout.splitlines()]
    assert records == [{
        "schema_version": 1,
        "type": "summary",
        "count": 0,
    }]


def test_expected_errors():
    failure = run_tool("--simulate-error")
    assert failure.returncode == 4
    assert failure.stdout == ""
    assert "simulated" in failure.stderr

    bad_input = run_tool("--count", "01")
    assert bad_input.returncode == 2
    assert bad_input.stdout == ""
    assert "count" in bad_input.stderr


def test_verbose_keeps_stdout_clean():
    result = run_tool("--verbose", "--count", "1")
    assert result.returncode == 0
    assert "generated" in result.stderr
    assert json.loads(result.stdout)["count"] == 1


if __name__ == "__main__":
    test_json_success()
    test_empty_result()
    test_jsonl()
    test_jsonl_empty()
    test_expected_errors()
    test_verbose_keeps_stdout_clean()
    print("All contract tests passed")
~~~

### 17.1. Điều gì được chứng minh?

| Test | Điều kiện |
| --- | --- |
| JSON thành công | Code 0, stderr rỗng, đúng type/count/items |
| JSON rỗng | Code 0 và mảng rỗng |
| JSONL | Item records + summary cuối, count khớp |
| JSONL count 0 | Có summary, không có item |
| Simulated error | Code 4, stdout rỗng |
| Input sai | Code 2, stderr có diagnostic |
| Verbose | Diagnostic chỉ nằm ở stderr |

### 17.2. Vì sao check=False?

Test cần **quan sát** code 2/4, nên không dùng `check=True` để ném exception trước phần assertion. Trong một wrapper production, `check=True` có thể phù hợp khi mọi nonzero đều cần dừng, nhưng test contract phải phân biệt các loại lỗi.

### 17.3. Vì sao dùng sys.executable và timeout?

`sys.executable` thường chỉ tới interpreter đang chạy test, tránh PATH chọn Python khác. `timeout=5` hạn chế một test bị treo; nó không bảo đảm total wall time chính xác tuyệt đối hoặc dừng mọi grandchild nếu process con tạo thêm.

### 17.4. Không phải mọi loại lỗi đã được kiểm thử

Bài demo không thử SIGPIPE, SIGKILL, output rất lớn, encoding console cũ, disk full, filesystem race hoặc retry. Các trường hợp này cần integration/chaos tests riêng tùy yêu cầu production.

## 18. Bash wrapper: chỉ công bố payload đã validate

Trong Bash, wrapper có thể capture JSON, kiểm tra mã child và parse lại trước khi gửi stdout tới consumer:

~~~bash
#!/usr/bin/env bash
set -u

# stderr của child vẫn đến stderr của wrapper.
payload=$(python3 ./record_report.py --format json --count 2)
rc=$?

if (( rc != 0 )); then
    printf 'error: producer returned %s\n' "$rc" >&2
    exit "$rc"
fi

if ! python3 -c '
import json
import sys

data = json.load(sys.stdin)
if not isinstance(data, dict):
    raise SystemExit(1)
items = data.get("items")
count = data.get("count")
if (
    data.get("schema_version") != 1
    or data.get("status") != "ok"
    or type(count) is not int
    or not isinstance(items, list)
    or count != len(items)
):
    raise SystemExit(1)
' <<< "$payload"; then
    printf '%s\n' 'error: invalid machine output' >&2
    exit 5
fi

printf '%s\n' "$payload"
exit 0
~~~

### 18.1. Chụp status ngay sau command

`rc=$?` phải nằm ngay sau command substitution, không chen `echo` hoặc command khác. Nếu child lỗi, wrapper trả mã tương ứng và không công bố dữ liệu như success.

### 18.2. Vì sao không dùng echo “Starting” ở stdout?

Wrapper có JSON contract; thêm progress vào stdout khiến output không parse được. Diagnostic dùng `>&2`. Chỉ khi status và validation đạt, wrapper mới chuyển JSON ra stdout.

### 18.3. Hạn chế của command substitution

`$(...)` giữ text và loại trailing newlines; nó không phù hợp với binary/NUL. Với JSON document nhỏ demo, có thể dùng. Với stream JSONL lớn, cần một consumer streaming có cơ chế xác nhận summary và final code riêng.

### 18.4. Khi validation thất bại sau code 0

Wrapper có thể chọn mã `5` cho invalid payload, là mã **riêng của wrapper**. Nếu tool gốc trả 0 nhưng output hỏng, wrapper không nên trả 0 chỉ vì child tin rằng đã thành công.

## 19. PowerShell: success stream, error stream và native exit code

PowerShell có các luồng success, error, warning, verbose, debug và information. Khi gọi native executable, stdout và stderr vẫn là các kênh của process đích. Không coi chúng mặc nhiên giống object stream của PowerShell cmdlet.

| Cơ chế | Vai trò |
| --- | --- |
| `Write-Output` | Success output |
| `Write-Error` | Error stream; thường có thể là non-terminating error |
| `Write-Warning` | Warning stream |
| `Write-Verbose` | Verbose diagnostic |
| `$LASTEXITCODE` | Mã của native program gần nhất có cập nhật nó |
| `$?` | Boolean trạng thái command/pipeline PowerShell gần nhất |

### 19.1. Đọc JSON từ native CLI

Ví dụ đặt trong **PowerShell script entry point**, không dùng `exit` tùy tiện ở module/function thư viện:

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source

$raw = & $python .\record_report.py --format json --count 2
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    [Console]::Error.WriteLine("record-report failed: $rc")
    exit $rc
}

try {
    $text = $raw -join [Environment]::NewLine
    $data = $text | ConvertFrom-Json -ErrorAction Stop

    if ($data.schema_version -ne 1 -or $data.status -ne 'ok') {
        throw 'schema mismatch'
    }
    if ($data.count -ne @($data.items).Count) {
        throw 'count mismatch'
    }
}
catch {
    [Console]::Error.WriteLine('invalid machine output')
    exit 5
}

[Console]::Out.WriteLine($text)
exit 0
~~~

### 19.2. Chụp $LASTEXITCODE ngay sau native command

Một lời gọi khác có thể cập nhật `$LASTEXITCODE`. Biến `$?` là boolean, không lưu mã nguyên. Chụp ngay sau đúng child để không chuyển status của công cụ khác.

### 19.3. Error stream không tự bảo đảm nonzero process exit

`Write-Error` có thể là non-terminating error trong PowerShell script và script vẫn tiếp tục. Entry point phải chuyển trạng thái sai thành `exit N` hoặc exception được quản lý có ý nghĩa; không xem màu đỏ ở terminal là bằng chứng CI nhận nonzero.

### 19.4. ConvertTo-Json cần kiểm tra -Depth và kiểu

Khi phát JSON từ PowerShell object, `ConvertTo-Json -Depth` quá nhỏ có thể không giữ được các object lồng nhau. Dùng serializer đúng, kiểm tra array vs scalar và test output bằng parser/schema validator.

### 19.5. Đừng gộp stderr vào JSON

`2>&1` có thể trộn diagnostics và stdout. Nếu consumer muốn JSON, tránh gộp hai kênh hoặc redirect lỗi vào cùng payload; xử lý chúng riêng biệt.

## 20. CMD/batch: bảo toàn ERRORLEVEL

Một batch wrapper `run-report.bat` có thể chuyển kết quả Python demo:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chạy trong thư mục lab khi python/record_report.py có thật.
python record_report.py --format json --count 2
set "report_rc=%ERRORLEVEL%"

if not "%report_rc%"=="0" (
    echo error: producer returned %report_rc% 1>&2
)

endlocal & exit /b %report_rc%
~~~

### 20.1. Wrapper giữ mã nhưng chưa validate JSON

Batch chuyển stdout của child ra caller và trả mã child. Nó **không parse JSON**; nếu child in payload sai schema nhưng trả 0, wrapper vẫn trả 0. Dùng consumer chuyên biệt nếu yêu cầu validation trước commit.

### 20.2. IF ERRORLEVEL kiểm tra ngưỡng

~~~bat
rem Đúng khi internal errorlevel >= 2:
if errorlevel 2 echo Code at least 2
~~~

`if errorlevel N` là điều kiện **>= N**, không phải bằng N. Khi phân loại nhiều mã, kiểm tra theo ngưỡng phù hợp.

### 20.3. Chụp status trước khi chạy lệnh khác

`set "report_rc=%ERRORLEVEL%"` nên xuất hiện ngay sau child. `setlocal`, cleanup hoặc một command sau đó có thể ảnh hưởng mã quan sát được. `endlocal & exit /b %report_rc%` chuyển giá trị đã lưu ra ngoài local scope.

### 20.4. Biến môi trường ERRORLEVEL có thể che expansion động

Nếu ai đó tự gán biến tên `ERRORLEVEL`, `%ERRORLEVEL%` có thể lấy chuỗi từ environment thay vì dynamic value. Không dùng tên này làm biến dữ liệu thông thường; cần phân biệt biến và internal exit state khi chẩn đoán.

### 20.5. CALL khi batch gọi batch khác

Nếu batch cha cần chạy batch con rồi quay lại dòng sau, dùng `call child.bat`. Không có CALL, quyền điều khiển có thể bị chuyển hẳn sang batch kia. Tầng wrapper cuối phải trả code có nghĩa, không trả 0 vô điều kiện.

## 21. Structured pipelines cần cả dữ liệu và trạng thái

~~~text
producer --format jsonl
        |
        v
validator / transformer
        |
        v
consumer / storage
~~~

Mỗi component có thể fail. Đừng chỉ quan sát stdout consumer cuối rồi suy toàn pipeline thành công.

### 21.1. Bash pipefail

~~~bash
#!/usr/bin/env bash
set -o pipefail

# Khi các công cụ thực sự tồn tại:
# producer --format jsonl | consumer
# rc=$?
~~~

`pipefail` trong Bash trả mã của **lệnh ngoài cùng bên phải có nonzero** hoặc 0 nếu tất cả thành công. Muốn mã từng component, dùng Bash `PIPESTATUS` ngay sau pipeline; POSIX `sh` không bắt buộc có hai cơ chế này.

### 21.2. PowerShell pipeline có quy tắc khác

PowerShell cmdlets chuyển objects, native programs trao đổi bytes/text. Một pipeline native-to-cmdlet không tự áp Bash `pipefail`. Khi cần status của native tool, gọi tường minh, chụp `$LASTEXITCODE` đúng lúc rồi validate payload trước khi chuyển cho stage khác.

### 21.3. Consumer đóng pipe sớm

Khi consumer kiểu `head` đóng pipe, producer có thể nhận SIGPIPE/BrokenPipe. Đây có thể là hành vi mong muốn hoặc là mất dữ liệu, tùy contract. Không tự áp “SIGPIPE luôn hỏng” hoặc “consumer trả 0 nên tất cả thành công”.

### 21.4. Đừng parse JSON bằng grep theo chuỗi

Một phép grep `"count":` không thể phân biệt nested fields, JSON formatting hoặc kiểu dữ liệu. Dùng parser JSON, validate fields và toàn bộ stream summary.

### 21.5. Console decoration phá protocol

ANSI color, progress bar, timestamps hay thông báo `Started...` trên stdout làm parser lỗi. Nếu công bố máy đọc được, output cần đúng format độc lập với terminal, TTY và localization.

## 22. Versioning và tương thích schema

Machine-readable output là một **API**: đổi tên field hoặc kiểu dữ liệu có thể làm hỏng consumer ngay cả khi con người vẫn đọc được.

| Thay đổi | Tác động |
| --- | --- |
| Thêm field optional | Có thể tương thích nếu consumer chấp nhận unknown fields |
| Xóa field bắt buộc | Breaking change |
| Đổi `count` từ integer sang string | Breaking change |
| Đổi `duration_seconds` thành milliseconds nhưng giữ tên | Sai ngữ nghĩa nguy hiểm |
| Đổi enum `ok` thành `success` | Có thể phá consumer |
| Đổi array thành object | Phá consumer dựa trên cấu trúc |
| Thêm event type trong JSONL | Cần policy cho unknown types |
| Đổi ý nghĩa exit status 1 | Phá luồng điều khiển của wrapper |

### 22.1. Schema version không thay tài liệu

Trường `schema_version:1` hữu ích để consumer kiểm tra, nhưng vẫn cần tài liệu cho required fields, types, units, enums, range, khả năng null và thứ tự records.

### 22.2. Chiến lược strict/lenient

Một consumer có thể bỏ qua unknown fields nhưng **fail** khi thiếu required field. Một consumer khác dùng schema `additionalProperties=false` sẽ từ chối field mới. Chọn chính sách trước, không tự khẳng định “thêm field luôn an toàn”.

### 22.3. Phiên bản schema khác phiên bản chương trình

Tool version 2.1 có thể vẫn xuất schema 1 ổn định. Nếu thay đổi phá vỡ compatibility, tăng schema version hoặc cho consumer chỉ định phiên bản với flag rõ; test cả producer/consumer thực tế.

### 22.4. Không dịch field names theo locale

Diagnostic trên stderr có thể bản địa hóa, nhưng `schema_version`, `status` và enum values đã công bố nên ổn định. Tương tự, số thập phân trong JSON không được tự thêm dấu phân cách hàng nghìn hoặc đổi decimal separator vì locale.

## 23. Thiết kế error protocol cho máy

Có ba cách phổ biến; hãy **chọn một hợp đồng duy nhất**.

### 23.1. Nonzero + stderr, stdout rỗng

~~~text
stdout: (empty)
stderr: error: invalid input
exit:   2
~~~

Đây là cách của demo. Ưu điểm: stdout chỉ chứa success payload. Hạn chế: stderr text có thể không đủ ổn định để parser phân loại lỗi chi tiết.

### 23.2. Error envelope JSON trên stdout

~~~json
{
  "schema_version": 1,
  "status": "error",
  "error": {
    "code": "INVALID_INPUT",
    "retryable": false
  }
}
~~~

Nếu chọn cách này, consumer cần được phép parse error payload **dù process trả nonzero**. Không âm thầm đổi từ cách 23.1 sang cách này, vì đó là breaking change.

### 23.3. JSON diagnostic trên stderr

Một số ứng dụng có thể định nghĩa stderr JSON Lines riêng cho warnings/errors. Cần giữ schema ổn định và không trộn các dòng traceback/progress tự do nếu consumer dự kiến parse stderr.

### 23.4. Đừng để status và payload mâu thuẫn

Nếu JSON bảo `"status":"ok"` nhưng exit code là 4, consumer nên mặc định **không commit success** trừ khi hợp đồng chỉ rõ ý nghĩa partial. Nếu có cả error code string và exit status, ghi bảng ánh xạ và test cho chúng thống nhất.

## 24. Retry, idempotency và dữ liệu một phần

**Nonzero exit không chứng minh mọi tác động đã được rollback.**

~~~text
Step 1: ghi 2/3 records thành công
Step 2: ghi record thứ ba thất bại
Step 3: process trả code 4
~~~

Nếu caller retry cả batch, hai record đã commit có thể bị tạo trùng. Đó là lý do automation cần phân biệt **lỗi**, **trạng thái đã commit** và **hành động retry an toàn**.

### 24.1. Retry cần policy riêng

Một lỗi mạng transient có thể retry với backoff; schema invalid thường retry y nguyên sẽ không giúp. Nếu có retry, xác định timeout, max attempts, idempotency key, điều kiện safe-to-retry và deadline.

### 24.2. Mã 0 không tự chứng minh output nghiệp vụ

Một export command có thể trả 0 nhưng file thiếu checksum, record count sai hoặc chưa sẵn sàng trên remote server. Producer nên xác minh trước khi trả 0; consumer quan trọng vẫn có thể kiểm tra hậu điều kiện độc lập.

### 24.3. Timeout không tự rollback

SIGKILL/OS termination có thể ngăn cleanup/`finally`. Cần staging, commit, recovery/reconcile hoặc transactional API phù hợp với nghiệp vụ.

### 24.4. Cho phép partial thì phải nói rõ

Nếu công cụ hỗ trợ partial results, schema nên nêu `processed_count`, `failed_count`, `is_complete`/status, danh sách lỗi và ý nghĩa mã thoát. Đừng xuất `status=ok` chung khi consumer đang cần toàn bộ kết quả.

## 25. CI và scheduler cần nhận đúng trạng thái

Một workflow có thể bị đánh dấu xanh chỉ vì **wrapper cuối cùng trả 0**, dù child quan trọng đã thất bại.

### 25.1. Anti-pattern: in thông báo rồi success vô điều kiện

~~~bash
#!/usr/bin/env bash
# Ví dụ sai, không dùng làm CI script.
python3 ./record_report.py --simulate-error
printf '%s\n' 'Job finished'
exit 0
~~~

### 25.2. Chuyển mã đúng

~~~bash
#!/usr/bin/env bash

python3 ./record_report.py --format json --count 2
rc=$?

if (( rc != 0 )); then
    printf 'error: report failed, code=%s\n' "$rc" >&2
    exit "$rc"
fi

exit 0
~~~

Ví dụ này chuyển status nhưng **chưa validate JSON**; khi output là artifact quan trọng, áp dụng bước validator như mục 17–18.

### 25.3. Đừng lẫn shell và environment

Bash có `pipefail`, POSIX `sh` không bắt buộc; PowerShell và CMD có quy tắc status riêng. CI runner có thể dùng shell khác terminal developer. Ghi rõ shell/runtime và kiểm thử trên nơi deploy.

### 25.4. Redirection có thể tạo file trước khi tool thành công

~~~bash
# Chỉ minh họa:
# python3 record_report.py >report.json
~~~

Shell có thể tạo/truncate `report.json` trước khi Python chạy. Sau lỗi file có thể rỗng/dở dang. Kiểm tra status, validate schema và chỉ công bố artifact sau khi hoàn tất qua staging/commit phù hợp.

### 25.5. Exit code chỉ là một phần của success contract

Ngoài code, CI có thể kiểm tra file tồn tại, checksum, số record, schema, kết quả test, deployment health và trạng thái remote. Không dùng màu chữ “SUCCESS” hay màu UI log làm một giao thức thành công.

## 26. Bảo mật của dữ liệu máy đọc được

### 26.1. JSON hợp lệ vẫn có thể tiết lộ secret

Payload chứa password, token, private path hoặc customer data vẫn parse hoàn hảo. Hãy giới hạn field theo consumer và quyền cần thiết. Mã hóa JSON không phải mã hóa bảo mật.

### 26.2. stderr cũng có thể bị lưu lâu

CI/log aggregator có thể lưu stderr và chia sẻ nội bộ. Không in toàn bộ environment, authentication headers, private key, raw request body hoặc stack trace chứa secrets chỉ để debug.

### 26.3. Serializer đúng chưa đủ khi output chuyển ngữ cảnh

JSON escaping khác HTML escaping, shell quoting, SQL parameterization và CSV-for-spreadsheet security. Nếu consumer lại đưa giá trị sang một hệ khác, cần validation/escaping **theo đúng ngữ cảnh đích**.

### 26.4. Resource limits và dữ liệu khổng lồ

Producer có thể in output vô hạn, làm đầy disk/pipe hoặc memory. Đặt count/byte limits, timeout, streaming/backpressure và quản lý process tree; không capture toàn bộ vào RAM khi output không giới hạn.

### 26.5. Input từ chương trình ngoài không mặc nhiên đáng tin

Dù schema parse đúng, giá trị vẫn có thể sai, chứa path nguy hiểm hoặc count bất hợp lý. Consumer cần validate range, file ownership và authorization trước khi tự động thay đổi hệ thống.

### 26.6. Diagnostic không cần tiết lộ toàn bộ nguyên nhân nội bộ

Có thể trả error class và correlation ID thay vì path/credential/host topology cụ thể cho consumer thiếu quyền; log sâu hơn ở nơi được kiểm soát theo policy và retention.

## 27. Quy trình chẩn đoán khi automation đọc sai output hoặc báo sai trạng thái

Khi một pipeline có vẻ chạy nhưng consumer báo lỗi parse hoặc CI đánh dấu sai, hãy phân tích **đúng process và đúng kênh**, không vội thay toàn bộ lệnh.

1. **Xác định executable, version và shell** của producer thực tế.
2. **Xác định format được yêu cầu**: JSON, JSONL, CSV hay human text; không đoán theo extension.
3. **Tách stdout và stderr** để xem log có chen vào data không.
4. **Chụp exit status ngay khi process kết thúc**, không đợi một lệnh khác ghi đè biến status.
5. **Kiểm tra có wrapper nào** làm mất mã lỗi hoặc tự in thêm lên stdout.
6. **Kiểm tra command/argument boundaries**: chương trình có thật sự nhận `--format json` không?
7. **Kiểm tra schema_version** trước khi dùng các trường.
8. **Parse bằng parser chuẩn**, không dùng regex hoặc split thủ công khi format phức tạp.
9. **Validate kiểu dữ liệu**, required fields, enum, count và đơn vị.
10. **Phân biệt empty success** (count 0) với không xuất payload/lỗi.
11. **Kiểm tra có partial output không**: JSON bị cắt, JSONL thiếu summary hoặc file tạm chưa commit.
12. **Kiểm tra pipeline status**, `pipefail`/`PIPESTATUS` nếu dùng Bash.
13. **Kiểm tra PowerShell `$LASTEXITCODE`** ngay sau native command, không nhầm `$?`.
14. **Kiểm tra CMD `ERRORLEVEL`** và có block expansion/biến shadow hay không.
15. **Kiểm tra locale/encoding**: UTF-8, CRLF, BOM, stdout text decode hay binary mode.
16. **Kiểm tra ANSI escape/progress/TTY detection** đã làm bẩn stdout không.
17. **Kiểm tra pipe/backpressure**, consumer dừng sớm, Broken Pipe hoặc output bị truncation.
18. **Kiểm tra timeout/signal/launch failure** khác nonzero tự trả.
19. **Kiểm tra tài nguyên và quyền**: disk full, permission, working directory, env và executable path.
20. **Kiểm tra secret trong log/artifact**, redaction và phạm vi truy cập.
21. **Đối chiếu tool contract với business contract**, nhất là “no match”, partial và retry.
22. **Tạo test tái hiện nhỏ nhất** với dữ liệu giả/không nhạy cảm.
23. **Chỉ sửa nguyên nhân đã xác định**, sau đó chạy lại test success/failure/empty/schema.
24. **Giữ lại evidence an toàn**: version, code, error class, số bytes/records, không lưu raw token.
25. **Đánh giá rollback/cleanup** nếu quá trình có side effects.

### 27.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra trước |
| --- | --- | --- |
| JSON parser lỗi ở ký tự đầu | Có “Starting...” hoặc ANSI color trước JSON | Xem stdout raw bytes |
| JSON parse được nhưng thiếu field | Sai version/schema hoặc output dở dang | Schema và required fields |
| Script nhận 0 dù child trả 4 | Wrapper không propagate status | Chụp rc ngay sau child |
| Báo lỗi khi kết quả rỗng | Consumer không cho phép `count=0` | Business empty contract |
| Bash pipeline trả 0 dù producer fail | Status là consumer cuối | `pipefail`/`PIPESTATUS` |
| PowerShell nhận code cũ | `$LASTEXITCODE` không được chụp đúng lúc | Gọi native/biến mới nhất |
| CMD `if errorlevel 1` bắt cả code 5 | Đây là phép so sánh >= | Thứ tự conditions |
| JSONL có 10 item nhưng thiếu summary | Producer chết giữa chừng | Exit code, final sentinel |
| CSV có số cột sai | Comma/newline trong quoted cell | Parser CSV chuẩn |
| Nhãn tiếng Việt bị lỗi | Encoding mismatch | Raw bytes và UTF-8 config |
| stderr có warning, code 0 | Warning không fatal theo contract | Exit policy/tool manual |
| Không có stderr nhưng code nonzero | Tool ít diagnostic hoặc lỗi launch | Process exception/status |
| Tool đứng khi capture output | Pipe đầy/deadlock | Đọc đồng thời/communicate |
| Consumer chỉ cần dòng đầu, producer SIGPIPE | Pipe reader đóng sớm | Intended early termination? |
| File report tồn tại nhưng rỗng | Redirection tạo file trước khi child fail | Code/parse/schema |
| CI xanh dù output JSON hỏng | Chỉ check exit, bỏ validation | Thêm validator |
| Có log lộ token | Raw stderr/argv/environment đã bị ghi | Containment/rotation policy |

### 27.2. Có thể có hơn một lỗi đồng thời

Một job có thể vừa dùng tool version cũ, vừa in progress vào stdout, vừa đặt sai PIPESTATUS. Sửa một vấn đề không có nghĩa toàn bộ workflow đúng. Dùng bảng chứng cứ: **lệnh nào, format nào, số bytes, schema, mã nào, file/artifact nào, stage nào**.

### 27.3. Đừng “sửa lỗi” bằng cách lọc bỏ dòng đầu tùy tiện

Một workaround như `tail -n +2` để bỏ chữ “Starting” có thể hỏng ngay khi thông báo được dịch hoặc khi progress xuất nhiều dòng. Sửa **producer** để giữ stdout sạch hoặc dùng format chính thức, không huấn luyện consumer dựa trên vị trí một thông báo không có hợp đồng.

## 28. Tình huống thực tế và quyết định thiết kế

### 28.1. Trường hợp A — Job trả 0 nhưng không có dữ liệu bắt buộc

Một export command in `{"count":0,"items":[]}` và trả 0. Với tác vụ “liệt kê các file tồn tại”, đây có thể là thành công. Với tác vụ “bắt buộc phải có ít nhất một backup”, consumer phải thêm invariant `count >= 1` và fail workflow nếu không đạt.

**Kết luận:** success theo producer khác success theo business requirement của caller.

### 28.2. Trường hợp B — Log bị trộn vào JSON

~~~text
Starting...
{"count":2,"items":[...]}
~~~

Producer đã làm bẩn stdout; consumer không parse được một JSON document. Không nên sửa bằng regex xóa chữ “Starting” mà không có schema.

**Thiết kế:** stdout chỉ JSON, tiến độ ở stderr hoặc telemetry. Test `json.loads(stdout)` trên cả normal và verbose mode.

### 28.3. Trường hợp C — Hai event JSONL được nhận, chưa có summary

Consumer stream được hai record nhưng producer bị terminate trước khi xuất summary. Việc từng record là JSON hợp lệ **không chứng minh toàn bộ report hoàn chỉnh**.

**Thiết kế:** yêu cầu summary cuối + code 0 + count đúng, hoặc một transaction/commit protocol phù hợp.

### 28.4. Trường hợp D — Wrapper Bash làm mất lỗi

~~~bash
python3 record_report.py --simulate-error
printf '%s\n' "Finished"
~~~

Nếu wrapper kết thúc ngay sau `printf`, mã cuối có thể là 0 dù Python trả 4.

**Thiết kế:** chụp `rc=$?` ngay sau Python, log stderr rồi `exit "$rc"`. Nếu còn cleanup, giữ riêng work_rc và cleanup_rc.

### 28.5. Trường hợp E — PowerShell error stream không đồng nghĩa exit 1

Một script phát `Write-Error` rồi chạy tiếp và kết thúc mà không thiết lập code rõ. Một scheduler chỉ nhìn mã process có thể đánh dấu thành công tùy cách script kết thúc.

**Thiết kế:** ở entry point, quyết định fatal condition, dừng hoặc throw/exit đúng policy; chụp native `$LASTEXITCODE` riêng.

### 28.6. Trường hợp F — CSV export cho Excel

Một record chứa text bắt đầu `=`, được serialize CSV đúng cú pháp. Khi mở bằng spreadsheet, một số cấu hình có thể nhận nó thành formula.

**Thiết kế:** phân biệt file trao đổi data giữa máy với file dành cho spreadsheet; có chính sách chống formula injection ở định dạng đích.

### 28.7. Trường hợp G — Lệnh tìm kiếm “no match”

Một chương trình tìm kiếm trả mã 1 khi không có match. Workflow A cần “có match” nên xem đó là failure; workflow B chỉ đang thống kê nên xem “no match” là một kết quả hợp lệ.

**Thiết kế:** đọc code table của tool, ánh xạ sang business meaning của workflow, không chuyển mọi nonzero thành 0 hoặc mọi code 1 thành lỗi nghiêm trọng.

### 28.8. Trường hợp H — Timeout khi ghi artifact

Producer đã tạo `result.json` nhưng bị timeout giữa chừng. File có thể còn, nhưng chưa hoàn chỉnh.

**Thiết kế:** validate file trước khi publish, dùng staging + rename/commit phù hợp filesystem, theo dõi process tree và cleanup/recovery.

### 28.9. Trường hợp I — Schema version đổi mà không thông báo

Consumer đợi `duration_ms` nhưng producer đổi sang `duration_seconds`, đều là number nên JSON parse thành công nhưng tính toán sai.

**Thiết kế:** version schema, giữ tên/đơn vị ổn định và test compatibility trong CI.

### 28.10. Trường hợp J — Secret xuất hiện trong stderr

Một child error ghi cả URL chứa access token vào stderr, được CI lưu trong artifact dài hạn.

**Thiết kế:** redaction tại nguồn, log access control và xử lý lộ secret theo policy (thường gồm revoke/rotate), không đơn thuần xóa một dòng log trong bản báo cáo mới.

## 29. Bài tập thực hành và đáp án

Các câu hỏi dưới đây giả định **hợp đồng của `record_report.py` trong bài**, trừ khi đề nói về một tool khác. Không cần chạy lệnh destructive hoặc nâng quyền để trả lời.

### Bài tập A — Ba kênh nào?

**Hỏi:** Program in JSON vào stdout, cảnh báo vào stderr, trả code 0. Consumer có được parse cả stderr như một phần JSON không?

**Đáp án:** Không. Stdout chứa payload theo schema; stderr là diagnostic. Code 0 cho biết operation hoàn tất theo contract, không bảo đảm stderr rỗng.

### Bài tập B — Chữ “SUCCESS” có đủ không?

**Hỏi:** Program in `SUCCESS` rồi trả code 4.

**Đáp án:** Không đánh dấu success chỉ vì text; code 4 là lỗi processing theo hợp đồng demo. Consumer còn phải xử lý payload/side effects theo policy.

### Bài tập C — Kết quả rỗng

`record_report.py --count 0 --format json` trả:

~~~json
{"schema_version":1,"status":"ok","count":0,"items":[]}
~~~

**Đáp án:** Đây là **empty success** hợp lệ, code 0, không phải lỗi parse hay missing output.

### Bài tập D — JSONL rỗng

**Hỏi:** Với `--format jsonl --count 0`, có bao nhiêu item và record nào xuất hiện?

**Đáp án:** Không có item record, có **một summary record** với count 0 theo demo.

### Bài tập E — JSONL bị cắt

Producer in hai item rồi bị kill trước summary.

**Đáp án:** Không commit toàn bộ report: thiếu summary cuối và termination status thành công theo contract.

### Bài tập F — Thông báo trước JSON

~~~text
Processing...
{"count":2}
~~~

**Hỏi:** Parser JSON document chuẩn có đọc cả stdout trên như một JSON document hợp lệ không?

**Đáp án:** Không. Diagnostic phải đi stderr; stdout chỉ có format đã chọn.

### Bài tập G — Type mismatch

~~~json
{"count":"2","items":[{},{}]}
~~~

**Hỏi:** Có cùng schema với `count` kiểu integer không?

**Đáp án:** Không. JSON string `"2"` khác JSON number `2`. Cần validate type, không tự ép kiểu im lặng nếu hợp đồng không nói thế.

### Bài tập H — JSON number rất lớn

**Hỏi:** ID nguyên lớn hơn `2^53-1` đưa qua JavaScript Number có chắc còn chính xác không?

**Đáp án:** Không. Với ID cần lossless xuyên ngôn ngữ, cân nhắc string có schema rõ.

### Bài tập I — grep 1 nghĩa là lỗi gì?

Một lệnh tìm kiếm `grep` trả code 1.

**Đáp án:** Thường nghĩa “không có match”; không tự kết luận process hỏng. Caller ánh xạ “no match” theo nghiệp vụ, phân biệt với lỗi thực của tool.

### Bài tập J — Chiến lược mã lỗi

**Hỏi:** Vì sao demo chọn 2 cho usage và 4 cho processing failure?

**Đáp án:** Đây là **bảng mã do demo định nghĩa** để consumer phân biệt sai tham số với thất bại nghiệp vụ. Không phải luật toàn cầu; phải document/test.

### Bài tập K — Bash mất mã lỗi

~~~bash
false
echo "finished"
echo "$?"
~~~

**Hỏi:** Dòng cuối thường in mã của lệnh nào?

**Đáp án:** Của `echo "finished"` gần nhất, thường là 0; không phải mã `false`. Phải chụp ngay sau lệnh cần kiểm tra.

### Bài tập L — Bash pipeline

~~~bash
bash -c 'exit 7' | cat >/dev/null
~~~

**Hỏi:** Khi không dùng pipefail, pipeline status thường bằng bao nhiêu?

**Đáp án:** Thường là 0 của `cat`, dù producer trả 7. Dùng `pipefail` hoặc chụp `PIPESTATUS` theo yêu cầu.

### Bài tập M — PowerShell native code

**Hỏi:** Tại sao `$?` không thay được `$LASTEXITCODE` khi cần phân loại mã 2 và 4?

**Đáp án:** `$?` là boolean, không chứa con số lỗi native; `$LASTEXITCODE` chứa mã native command gần nhất có cập nhật nó và phải chụp đúng thời điểm.

### Bài tập N — CMD if errorlevel

CMD đang có internal ERRORLEVEL = 4.

~~~bat
if errorlevel 2 echo At least 2
if errorlevel 5 echo At least 5
~~~

**Đáp án:** Dòng đầu khớp, dòng thứ hai không. `if errorlevel N` so sánh **>= N**.

### Bài tập O — stderr có WARNING, code 0

**Hỏi:** Có nhất thiết fail job vì stderr không rỗng không?

**Đáp án:** Không. Nếu warning không ảnh hưởng thành công theo tool contract, code 0 có thể hợp lệ. Nhưng nếu warning chỉ ra dữ liệu sai, nghiệp vụ cần policy và validation bổ sung.

### Bài tập P — Output file tồn tại

Một command ghi qua `>report.json` thất bại, file vẫn tồn tại.

**Đáp án:** Redirection có thể đã tạo/truncate file trước khi producer chạy. File tồn tại không chứng minh success; kiểm tra status, JSON/schema và commit.

### Bài tập Q — CSV với dấu phẩy

Một tên là `Alice, A.`, xuất vào CSV không được quote.

**Đáp án:** Parser có thể hiểu thành hai cột. Dùng thư viện CSV chuẩn để quote/escape theo dialect đã chọn.

### Bài tập R — Thêm optional field

**Hỏi:** Thêm field optional vào JSON có luôn backward compatible không?

**Đáp án:** Không đảm bảo. Consumer strict schema có thể từ chối unknown field; cần policy compatibility và test thực.

### Bài tập S — Secret nằm trong stderr

**Hỏi:** Có an toàn vì stdout sạch không?

**Đáp án:** Không. CI có thể lưu stderr/log; phải redact, giới hạn log access và xử lý credential nếu bị lộ.

### Bài tập T — Retry khi nonzero

Một CLI đã ghi hai record rồi lỗi ở record thứ ba, trả 4. Có nên retry toàn bộ ngay?

**Đáp án:** Không nếu chưa kiểm tra idempotency/partial commit. Có thể tạo record trùng. Cần state, rollback/reconcile hoặc idempotency key theo policy.

### Bài tập U — stdout JSON hợp lệ, mã 5

**Hỏi:** Có thể parse và công bố là successful report không?

**Đáp án:** Không theo hợp đồng thông thường của demo. Wrapper có thể trả 5 vì payload invalid hoặc hậu điều kiện không đạt; phải xem error contract.

### Bài tập V — Thời điểm nhận JSONL summary

Consumer nhận summary count 100 nhưng process vẫn chưa thoát.

**Đáp án:** Chưa commit success chỉ vì summary; còn phải chờ exit code 0 và kiểm tra record count/các invariant.

### Bài tập W — Buffering

**Hỏi:** Vì sao JSONL producer đã in logic 100 record nhưng consumer chưa thấy kịp thời?

**Đáp án:** Có thể do stdout buffering hoặc backpressure; nếu cần near-real-time, thiết kế flush theo batch/record và đo độ trễ, không lạm dụng flush mỗi byte.

### Bài tập X — Báo lỗi “script completed” nhưng job xanh

Bash wrapper gọi child lỗi, chạy cleanup thành công rồi `exit 0`.

**Đáp án:** Đã làm mất status công việc chính. Lưu work_rc trước cleanup rồi quyết định final status theo policy.

### 29.1. Bảng tự kiểm tra Đúng/Sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Một dòng chữ Success chứng minh lệnh thành công” | Sai | Cần exit/validation |
| “stderr có text nên mã luôn nonzero” | Sai | Warning có thể đi với code 0 |
| “stdout có thể chứa log tuỳ ý mà vẫn là một JSON document” | Sai | Parser JSON sẽ lỗi |
| “0 luôn nghĩa giống nhau ở mọi ứng dụng” | Sai | Nghĩa thành công phụ thuộc contract |
| “Một số công cụ dùng mã 1 cho no match/difference” | Đúng | Contract riêng |
| “JSONL là một object JSON lớn chứa nhiều dòng đẹp mắt” | Sai | Một JSON value per line |
| “JSONL cần định nghĩa cách biết đã kết thúc đủ” | Đúng | Summary + code/commit |
| “JSON parse thành công chứng minh count đúng” | Sai | Cần invariant validation |
| “Empty success và failure là cùng trạng thái” | Sai | Code/schema khác |
| “Số nguyên JSON lớn luôn lossless trong JavaScript Number” | Sai | Precision limit |
| “CSV được parse bằng split(',') trong mọi trường hợp” | Sai | Quote/newline/delimiter |
| “CSV file mở bằng spreadsheet có thể có formula risk” | Đúng | Tùy app/version |
| “Bash pipeline mặc định luôn tổng hợp mọi lỗi” | Sai | Thường status cuối |
| “PIPESTATUS phải được chụp kịp thời” | Đúng | Lệnh sau có thể ghi đè |
| “PowerShell $? là số exit code của native program” | Sai | Boolean |
| “CMD if errorlevel N là bằng N” | Sai | >= N |
| “File tồn tại chứng minh producer ghi thành công” | Sai | Có thể partial/truncated |
| “Kết quả valid JSON nhưng mã nonzero có thể là failure” | Đúng | Cần xem contract |
| “Exit status tự rollback side effects” | Sai | Cần transaction/recovery |
| “Schema_version tự đảm bảo compatibility” | Sai | Cần test/schema docs |
| “Token trên stderr vẫn có thể bị lộ” | Đúng | Logs thu stderr |
| “Một stream JSONL lớn cần kiểm soát output limits” | Đúng | Backpressure/memory/disk |
| “Công việc CI xanh nên không cần validate artifacts” | Sai | Business contract riêng |
| “Report chỉ được commit sau khi điều kiện hoàn tất đạt” | Đúng | Tránh partial success |

## 30. Checklist trước khi đưa một CLI vào automation

- [ ] Tôi đã xác định **consumer nào** sẽ đọc đầu ra, thay vì chỉ tối ưu giao diện console?
- [ ] Tôi công bố một format máy đọc được rõ ràng như JSON, JSONL hoặc CSV?
- [ ] Tôi không mặc định mọi tool hỗ trợ `--format json` nếu tài liệu không nói vậy?
- [ ] Stdout có **duy nhất** dữ liệu theo format được chọn, không chen log/progress?
- [ ] Diagnostic và warning không làm hỏng stdout, kể cả khi bật verbose?
- [ ] Tôi phân biệt stdout, stderr và exit status là ba kênh độc lập?
- [ ] Tôi không xem stderr có nội dung là luôn thất bại?
- [ ] Tôi không dùng text “SUCCESS” thay cho exit code?
- [ ] Tôi đã định nghĩa thành công theo **hợp đồng nghiệp vụ**, không chỉ process kết thúc?
- [ ] Tôi biết rõ mã 0 có nghĩa gì với tool được gọi?
- [ ] Tôi document mã nonzero và chính sách caller xử lý từng trường hợp?
- [ ] Tôi không áp bảng mã demo lên `grep`, `diff`, `git` hoặc `robocopy`?
- [ ] Tôi không dùng mã 0 để che lỗi child hoặc stage quan trọng?
- [ ] Tôi đã phân biệt lỗi khởi chạy, timeout, signal, nonzero exit và invalid payload?
- [ ] Tôi biết status theo POSIX, Windows, Bash, CMD và PowerShell có khác nhau?
- [ ] Tôi đã kiểm tra mã child ngay sau lời gọi, trước khi log/cleanup?
- [ ] Với Bash pipeline, tôi đã cân nhắc `pipefail` hoặc `PIPESTATUS`?
- [ ] Tôi không xem `set -e` là thay thế cho thiết kế error handling?
- [ ] Với PowerShell native command, tôi dùng đúng `$LASTEXITCODE` khi cần mã nguyên?
- [ ] Tôi không coi PowerShell `$?` là số mã native process?
- [ ] Với CMD, tôi hiểu `if errorlevel N` là phép kiểm tra >= N?
- [ ] Tôi không dùng biến môi trường `ERRORLEVEL` làm nơi lưu dữ liệu ứng dụng?
- [ ] Tôi không in thêm stdout từ wrapper khi đang chuyển JSON của child?
- [ ] Tôi đã kiểm tra chương trình có hỗ trợ machine-output mode **tường minh**?
- [ ] Tôi không dựa vào TTY/color detection như contract duy nhất?
- [ ] Tôi có schema gồm required fields, types, enum, range và ý nghĩa?
- [ ] Tôi phân biệt missing/null/empty/zero/false đúng theo schema?
- [ ] Tôi đã chỉ rõ các đơn vị như milliseconds, bytes và timezone?
- [ ] Tôi biết JSON object key order có thể không đáng tin để suy logic?
- [ ] Tôi không để ID nguyên lớn mất precision ở consumer?
- [ ] Tôi đã định nghĩa `schema_version` và chính sách thay đổi backward compatibility?
- [ ] Tôi đã kiểm thử consumer khi thêm optional field và gặp unknown enum/event?
- [ ] Tôi không đổi tên field/kiểu/đơn vị ngầm vì muốn output “đẹp hơn”?
- [ ] Tôi dùng JSON serializer thay vì ghép string thủ công?
- [ ] Với JSONL, mỗi dòng chứa một JSON value đầy đủ và có delimiter đúng?
- [ ] Với JSONL, consumer biết cách xác nhận hoàn tất và record cuối/summary?
- [ ] Tôi không commit dữ liệu streaming dở dang nếu protocol yêu cầu đầy đủ?
- [ ] Tôi validate `count` khớp số item thực nhận?
- [ ] Tôi kiểm tra output code 0 nhưng schema sai như một lỗi riêng?
- [ ] Tôi xác định kết quả rỗng hợp lệ khác kết quả không được sinh ra?
- [ ] Với CSV/TSV, tôi dùng parser/serializer chuẩn và document dialect?
- [ ] Nếu CSV được mở trong spreadsheet, tôi đã xét formula injection?
- [ ] Encoding UTF-8, BOM, newline và locale đã được xác minh trên OS/runtime đích?
- [ ] Tôi đã tắt ANSI color/progress khi xuất machine-readable data?
- [ ] Tôi không đưa secret, raw token/credential hoặc dữ liệu nhạy cảm vào stdout?
- [ ] Tôi không in secret lên stderr/CI log để debug?
- [ ] Tôi có redaction, access control và retention cho logs/artifacts?
- [ ] Nếu secret từng lộ, tôi biết quy trình báo cáo và revoke/rotate?
- [ ] Tôi đã cân nhắc backpressure, flush và Broken Pipe trong streaming?
- [ ] Tôi đã giới hạn kích thước stdout/stderr theo nhu cầu?
- [ ] Khi capture output từ child, tôi không block chỉ vì pipe đầy?
- [ ] Tôi có timeout, cancellation và process-tree cleanup khi cần?
- [ ] Tôi biết timeout/nonzero **không tự rollback** các tác động đã commit?
- [ ] Tôi có idempotency/retry/backoff policy nếu job có side effects?
- [ ] Tôi đã xác định khi nào partial result được chấp nhận hoặc phải discard?
- [ ] Nếu xuất file, tôi kiểm tra code/schema trước khi công bố artifact?
- [ ] Tôi đã cân nhắc staging/atomic replace phù hợp filesystem và durability?
- [ ] Tôi đã kiểm thử success, empty, usage error, processing failure và verbose?
- [ ] Tôi đã kiểm thử stream bị cắt, JSON không hợp lệ và schema mismatch?
- [ ] Tôi đã kiểm tra status wrapper/CI chứ không chỉ status trong terminal?
- [ ] Tôi phân biệt producer success với business requirement của consumer?
- [ ] Tôi có metadata đủ để debug: tool version, schema, status, record count và error class?
- [ ] Tôi không log nguyên argv/environment khi chứa thông tin nhạy cảm?
- [ ] Tôi chỉ sửa lỗi sau khi xác định đúng nguồn: producer, wrapper, shell, consumer hay scheduler?

### 30.1. Sơ đồ quyết định cuối cùng

~~~text
          Process kết thúc?
                 |
           +-----+------+
           |            |
          No           Yes
           |            |
    Timeout/recovery   Exit code có được chấp nhận?
                        |
                    +---+----+
                    |        |
                   No       Yes
                    |        |
             Error policy   Payload có đúng format/schema?
                             |
                         +---+---+
                         |       |
                        No      Yes
                         |       |
                  Invalid data  Đủ record, không partial?
                                 |
                             +---+---+
                             |       |
                            No      Yes
                             |       |
                       Retry/recover  Business invariant đạt?
                                          |
                                      +---+---+
                                      |       |
                                     No      Yes
                                      |       |
                                   Fail    Commit/use
~~~

Sơ đồ minh họa một workflow cần **kết quả đầy đủ**. Một ứng dụng chủ động cho phép partial hoặc long-running stream phải có policy khác được công bố, không lặng lẽ bỏ bước xác minh.

### 30.2. Nhớ ba câu hỏi cốt lõi

| Câu hỏi | Câu trả lời cần được kiểm tra |
| --- | --- |
| Máy sẽ đọc **cái gì**? | Payload stdout có format/schema ổn định |
| Job đã **thành công hay thất bại**? | Exit status theo contract, không đoán từ text |
| Kết quả có **thật sự dùng được**? | Validation, completeness, business invariant và quyền |

**Kết luận:** một CLI đáng tin cho **tự động hóa** phải có **đầu ra máy đọc được** (schema, kiểu, encoding và phiên bản rõ), **stderr dành cho chẩn đoán** không làm bẩn dữ liệu, cùng **mã thoát có nghĩa** để caller quyết định tiếp tục hay dừng. JSON/JSON Lines/CSV giải quyết bài toán biểu diễn, nhưng không thay exit status, kiểm tra payload, sự hoàn chỉnh hay xử lý dữ liệu một phần. Bash, PowerShell và CMD có cơ chế status/pipeline khác nhau nên wrapper phải chụp và chuyển mã đúng; CI phải kiểm tra cả payload lẫn hậu điều kiện nghiệp vụ. Hãy dùng dữ liệu lab không nhạy cảm, test đầy đủ thành công/lỗi/empty/partial và giữ nguyên tắc đặc quyền tối thiểu để hệ thống tự động hóa có thể kiểm chứng, chẩn đoán và phục hồi an toàn.
