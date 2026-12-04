# Thu stdout, stderr và mã thoát

## 1. Một ứng dụng gọi chương trình khác cần thu thập những gì?

Giả sử một dịch vụ cần chạy công cụ kiểm tra cấu hình, một trình build cần gọi compiler, hoặc một ứng dụng desktop cần chạy công cụ chuyển đổi dữ liệu. Chương trình được gọi có thể **in kết quả lên stdout**, **ghi thông báo chẩn đoán lên stderr** và **trả trạng thái kết thúc**. Nếu ứng dụng gọi chỉ đọc một dòng chữ xuất hiện trên màn hình, nó có thể bỏ sót lỗi, treo vì bộ đệm đầy, phân tích sai encoding hoặc kết luận thành công trước khi tiến trình con kết thúc.

Ví dụ một tiến trình con có hành vi:

```text
stdout: {"files":12,"invalid":0}
stderr: warning: using fallback cache
exit:   0
```

Một kết quả khác:

```text
stdout: {"files":9}
stderr: error: could not read three files
exit:   4
```

Trong ví dụ thứ hai, việc stdout có JSON **không chứng minh** tác vụ thành công: dữ liệu có thể là **kết quả một phần**. Ngược lại, việc stderr có dòng `warning` trong ví dụ đầu **không tự chứng minh** tác vụ thất bại. **Hợp đồng mã thoát của chính chương trình đích** và các quy tắc nghiệp vụ mới quyết định cách hiểu.

Bài học thuộc chương **Gọi từ ứng dụng** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát; viết script, kiểm soát tiến trình, cấu hình PATH, phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này tập trung vào **phía ứng dụng gọi chương trình ngoài** (*parent/caller*), không chỉ thao tác thủ công trong terminal.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **stdout**, **stderr**, **stdin**, **exit status** và **lỗi không khởi chạy được tiến trình**.
- Mô tả vì sao phải đọc stdout và stderr **đồng thời** khi cả hai được chuyển qua pipe.
- Thiết kế hợp đồng trả kết quả gồm dữ liệu, chẩn đoán, mã thoát và trạng thái timeout/cancel.
- Dùng API spawn/process phù hợp thay vì ghép chuỗi lệnh qua shell không cần thiết.
- Thu output dưới dạng **text có encoding rõ** hoặc **byte** nếu dữ liệu nhị phân.
- Biết khi nào dùng `run/communicate` để thu trọn và khi nào đọc **streaming** với giới hạn tài nguyên.
- Hiểu khác biệt POSIX với Windows ở việc truyền arguments, status, signal và dọn tiến trình con.
- Viết ví dụ trong Python, .NET, Node.js và PowerShell; nhận diện các lỗi phổ biến về deadlock, stdin/EOF và timeout.
- Kiểm thử đủ các trường hợp thành công, lỗi, output lớn, stderr nhiều, không tạo được process và tiến trình bị hủy.

### 1.2. Năm câu hỏi cần đặt ra khi dùng một process ngoài

| Câu hỏi | Điều cần xác định |
| --- | --- |
| **Chạy gì?** | Đường dẫn executable, phiên bản, arguments và có dùng shell trung gian không |
| **Input từ đâu?** | Environment, current working directory, file và stdin |
| **Output đi đâu?** | stdout/stderr được kế thừa, chuyển file, pipe vào memory hay stream đến consumer |
| **Khi nào kết thúc?** | Exit status, timeout, cancellation, tiến trình con/cháu và xử lý tài nguyên |
| **Có thành công không?** | Mã thoát theo hợp đồng, khả năng output thiếu, parse/validation của dữ liệu |

Không có quy tắc “in ra chữ đỏ là lỗi” hoặc “không có stderr là thành công” áp dụng cho mọi CLI. Một executable có thể ghi progress lên stderr, trả mã khác 0 cho trạng thái “không tìm thấy”, hoặc trả mã 0 nhưng tạo file không đúng schema — phải đọc đúng hợp đồng.

## 2. Mô hình process cha – con và ba luồng tiêu chuẩn

Khi ứng dụng gọi một chương trình ngoài, hệ điều hành thường tạo một **process con** có **standard input (stdin)**, **standard output (stdout)** và **standard error (stderr)**. Mỗi process có thể kế thừa các luồng hiện có hoặc được parent nối chúng với pipe, file hay thiết bị đặc biệt.

```mermaid
flowchart LR
    A["Ứng dụng gọi / parent"] -->|"spawn + argv + cwd + env"| P["Process con"]
    A -->|"stdin: dữ liệu đầu vào"| P
    P -->|"stdout: kết quả"| O["Pipe stdout → parent đọc"]
    P -->|"stderr: chẩn đoán"| E["Pipe stderr → parent đọc"]
    P -->|"trạng thái khi kết thúc"| W["wait / exit status"]
    O --> A
    E --> A
    W --> A
```

### 2.1. Stdout là một luồng byte, không tự là “một chuỗi JSON”

Ở tầng OS, stdout là **kênh truyền byte**. Ứng dụng đích có thể:

- Ghi text có newline.
- Ghi JSON/CSV được serialize.
- Ghi nội dung nhị phân như ảnh hoặc file nén.
- Ghi từng phần của một record, không kèm newline.
- Không ghi gì cả.

Caller phải biết **giao thức output** do executable định nghĩa. Nếu caller tùy tiện giải mã theo encoding mặc định, tách dòng rồi tự parse JSON, nó có thể làm sai dữ liệu ngay cả khi chương trình đích đã chạy thành công.

### 2.2. Stderr là kênh chẩn đoán, không phải exit status

Stderr thường dành cho warning, error, progress hoặc diagnostic, nhưng **tên kênh không quy định mức độ nghiêm trọng**. Một CLI có thể in một thông báo tiến độ lên stderr với exit code 0. Một chương trình khác có thể in chuỗi `ERROR` lên stdout rồi trả 0.

Muốn biết lỗi hay không phải kết hợp **hợp đồng mã thoát** với việc validate output. Tách stdout khỏi stderr đặc biệt có lợi khi stdout chứa dữ liệu máy cần parse, còn stderr chứa log người đọc.

### 2.3. Stdin là kênh còn lại không được quên

Nếu process con đang đọc stdin để chờ dữ liệu hoặc đợi **EOF**, parent cần:

- Ghi dữ liệu đúng format và encoding.
- **Đóng đầu ghi** hoặc báo EOF khi đã xong.
- Tránh giữ stdin mở mãi khiến child không hoàn tất.
- Không đưa input nhạy cảm qua những kênh không được bảo vệ.

Đọc output nhưng không xử lý stdin cũng có thể làm một chương trình “treo”, dù không có vòng lặp vô hạn.

### 2.4. Exit status là một sự kiện khác với output

Mã thoát không nằm trong stdout/stderr trừ khi chương trình tự in nó như dữ liệu. Parent thường phải **wait/join** process qua API để biết tiến trình đã kết thúc và lấy mã trạng thái.

Một số hệ thống phân biệt:

1. Không thể tạo process vì file không tồn tại, quyền bị từ chối hoặc đường dẫn sai.
2. Process tạo thành công nhưng **exit code khác 0**.
3. Process bị hủy vì timeout, cancellation hoặc signal.
4. Process trả 0 nhưng **output không hợp lệ theo schema**.

Không nén bốn trường hợp này thành một chuỗi lỗi duy nhất nếu ứng dụng cần retry hoặc báo cáo nguyên nhân đáng tin.

## 3. Stdout và stderr được buffer: vì sao parent có thể bị kẹt?

Khi redirection sang pipe, dữ liệu đi qua **bộ đệm có dung lượng hữu hạn** do OS/runtime quản lý. Dung lượng và hành vi buffering không cố định giữa các OS và không phải luôn theo từng dòng.

### 3.1. Vòng chờ gây deadlock kinh điển

Một cách làm sai:

```text
Parent:
    Start child, redirect stdout và stderr
    WaitForExit()
    Read stdout to end
    Read stderr to end

Child:
    Write rất nhiều dữ liệu vào stderr
    Stderr pipe đầy → Write bị block
    Không thể exit

Parent đợi child exit; child đợi parent đọc stderr → deadlock.
```

Ngay cả cách “đọc hết stdout, sau đó mới đọc stderr, sau đó wait” cũng có thể deadlock: child đang chờ parent đọc stderr trong lúc parent đang chờ EOF trên stdout.

### 3.2. Quy tắc đúng: tiêu thụ cả hai luồng song song

**Khi redirect cả stdout và stderr vào hai pipe độc lập, parent phải bảo đảm cả hai được tiêu thụ đồng thời**, trong khi tiến trình có thể vẫn đang chạy.

Có vài cách phổ biến:

- Dùng một **API cấp cao** thực hiện việc này thay bạn (ví dụ Python `subprocess.run()`/`Popen.communicate()`).
- Đọc stdout và stderr **bất đồng bộ/song song** trong hai tasks/threads.
- Dùng event loop hay bộ multiplex I/O có hỗ trợ trên nền tảng.
- Chuyển một hoặc cả hai luồng sang file/thiết bị phù hợp để tránh pipe không được tiêu thụ.

Không nhất thiết phải tự tạo hai thread trong mọi ngôn ngữ; quan trọng là **API được dùng phải giải quyết đồng thời hai nguồn**.

### 3.3. Thứ tự chờ và đọc: tránh chờ trước khi drain

Nếu bạn dùng API thấp như `Process.WaitForExit()` hoặc `waitpid()`, đừng kết luận rằng chỉ cần đổi chỗ dòng chờ là đủ. Chọn **mô hình I/O** trước:

1. Bắt đầu việc đọc stdout và stderr.
2. Giới hạn kích thước và xử lý output.
3. Đảm bảo stdin đã được gửi/đóng theo hợp đồng.
4. Chờ trạng thái kết thúc và chờ drain/copy output hoàn tất.

Không gọi `ReadToEnd()` trên một stream rồi bỏ mặc stream còn lại khi child có khả năng ghi dữ liệu lớn.

### 3.4. Buffer của chương trình con khác buffer của OS pipe

Một số runtime đổi chế độ **buffering** dựa vào việc stdout là terminal hay pipe. Vì thế chương trình có thể in từng dòng ngay khi chạy tương tác, nhưng khi được gọi qua API lại giữ output trong bộ đệm lâu hơn.

**Không nên tự coi thiếu một dòng output tức là child đã ngừng làm việc.** Nếu giao thức cần streaming theo thời gian thực, chương trình đích phải có chế độ flush/unbuffered thích hợp hoặc được sửa để flush.

### 3.5. Gộp hai luồng tránh một kiểu deadlock nhưng mất thông tin

Gộp stderr vào stdout (tùy API) có thể giúp chỉ đọc **một pipe**, nhưng bạn không còn biết một byte đến từ stdout hay stderr, trừ khi chương trình đích tự gắn nhãn.

Đừng gộp luồng chỉ vì tiện nếu caller cần parse stdout như JSON/CSV. Một warning text từ stderr có thể khiến parser JSON hỏng. Hãy chọn theo **hợp đồng dữ liệu và nhu cầu quan sát**, không chỉ để lệnh chạy được.

## 4. Có thể suy ra thứ tự thời gian từ stdout và stderr không?

**Không bảo đảm có một tổng thứ tự tuyệt đối** giữa hai pipe độc lập. Child có thể gọi ghi stdout rồi stderr liên tiếp, nhưng runtime có buffering khác nhau; OS và reader của parent có thể nhận các chunk ở thời điểm khác.

Ví dụ:

```text
Child logical events:
  event A → Write stdout
  event B → Write stderr

Parent observations:
  stderr chunk B arrived
  stdout chunk A arrived
```

Điều đó không chứng minh child đã thực hiện B trước A. Nếu muốn thứ tự đáng tin:

- Gắn **timestamp và sequence number** ngay khi tạo sự kiện trong chương trình đích.
- Hoặc gửi log/data có metadata vào **một kênh đã định nghĩa**.
- Phân biệt **thời điểm sự kiện**, **thời điểm write** và **thời điểm parent nhận byte**.

### 4.1. Line-based API làm mất chi tiết về chunk

Khi dùng `ReadLine()`, event `data` hay `for line in ...`, hệ thống có thể ghép nhiều lần write thành một dòng hoặc chia theo newline. Không có cam kết “một lần Write của child = một event reader của parent”.

Nếu cần phân tích giao thức nhị phân hoặc dữ liệu length-prefixed, **không dùng line parser tùy tiện**. Xử lý byte và frame theo quy tắc thực sự của protocol.

### 4.2. Thiết kế log máy đọc

Nếu muốn thống nhất:

```json
{"sequence":1,"stream":"info","event":"started"}
{"sequence":2,"stream":"warning","event":"cache_missing"}
{"sequence":3,"stream":"info","event":"completed"}
```

Đó là **một giao thức log có cấu trúc giả định**, không có nghĩa OS mặc định biến stdout/stderr thành JSON. Khi muốn tái tạo thứ tự và độ nghiêm trọng, định nghĩa schema/sequence trong producer hoặc logging collector.

## 5. Mã thoát: từ OS process đến hợp đồng nghiệp vụ

Một tiến trình thường có mã trạng thái khi kết thúc. Nhiều công cụ tuân theo quy ước **0 = thành công**, **khác 0 = có điều kiện không thành công**. Nhưng ý nghĩa cụ thể của các mã khác 0 do công cụ định nghĩa: ví dụ “không tìm thấy kết quả”, “có khác biệt”, “lỗi cú pháp” hoặc “I/O thất bại” có thể có mã khác nhau.

### 5.1. Không đặt lại ý nghĩa mã thoát theo màu output

| Quan sát | Có thể kết luận ngay không? |
| --- | --- |
| Stdout không rỗng | Không chứng minh thành công |
| Stderr không rỗng | Không chứng minh thất bại |
| Không có text nào | Không chứng minh thành công |
| Exit code 0 | Chỉ chứng minh process báo thành công theo **hợp đồng của nó** |
| Exit code khác 0 | Cần đọc quy ước từng mã để phân biệt lỗi và kết quả nghiệp vụ |
| API ném lỗi khi spawn | **Chưa có process con chạy thành công** để lấy mã thoát thông thường |

Một chương trình tìm kiếm có thể dùng mã 1 khi **không có kết quả**, khác với mã 2 khi **lỗi I/O**. Nếu caller tự coi tất cả nonzero là “hệ thống hỏng”, nó có thể đưa ra thông báo sai. Ngược lại, nếu caller bỏ qua nonzero, dữ liệu bị thiếu có thể tiếp tục đi qua pipeline.

### 5.2. Sự khác nhau giữa exit code và signal trên POSIX

Trên hệ POSIX, hệ điều hành lưu thông tin **process exit bình thường** khác với việc process bị **kết thúc bởi signal**. API chờ process có thể cung cấp cấu trúc trạng thái cần giải mã (chẳng hạn theo các macro `WIFEXITED`, `WEXITSTATUS` và `WIFSIGNALED` trong C/POSIX).

Trong Bash, `$?` có thể hiển thị một số theo quy ước shell nếu child bị signal; nhiều shell dùng các giá trị lớn hơn 128 trong trường hợp này, nhưng cách biểu diễn cụ thể và phép ánh xạ không phải một mã lỗi ứng dụng thống nhất giữa mọi shell/API.

**Đừng tự gọi mọi status 137 là “ứng dụng cố tình trả exit code 137”** mà không biết process thực sự exit bằng `exit(137)` hay bị signal và wrapper/shell đã ánh xạ nó ra sao.

### 5.3. Windows có mô hình kết thúc khác

Trên Windows, tiến trình có exit code theo mô hình Windows API. Một số chương trình dùng giá trị trạng thái hệ thống, các executable khác định nghĩa mã riêng. Không có cam kết mọi mã lớn/âm quan sát qua API đều có ý nghĩa giống POSIX.

Đừng lấy `SIGTERM`, `SIGKILL` hoặc biểu thức `128 + signal` của Unix gán cho mọi trường hợp Windows; Windows có API terminate, console control events và hành vi khác nhau theo loại process.

### 5.4. Lỗi spawn và exit code là hai nhóm

Ví dụ application muốn gọi `/opt/tools/report-tool` nhưng file không tồn tại:

```text
kind: spawn_error
reason: executable_not_found
exit_code: absent
stdout: absent
stderr: absent
```

Đây là **mô hình ứng dụng tự định nghĩa**, không phải JSON do OS tự trả. Không nên biến mọi lỗi spawn thành exit code 127, vì 127 có thể là quy ước của **shell** khi shell đã chạy nhưng không tìm thấy lệnh bên trong. Còn gọi executable trực tiếp qua API có thể thất bại **trước khi tạo child**.

### 5.5. Trạng thái riêng của timeout và cancellation

Khi hết hạn chờ:

```text
kind: timeout
elapsed: > configured limit
exit_code: may be unavailable at detection time
partial_stdout: possible
partial_stderr: possible
```

Parent có thể quyết định yêu cầu hủy/kill rồi chờ child kết thúc. Kết quả sau khi kill có thể có một trạng thái process, nhưng về nghiệp vụ caller nên vẫn biết **lý do chủ động dừng là timeout**, chứ không nhầm với lỗi ứng dụng tự trả.

Tương tự, nếu người dùng bấm Cancel, nên biểu diễn `cancelled` riêng để không báo “tool failed” như một lỗi bất ngờ.

## 6. Gọi executable trực tiếp hay thông qua shell?

**Gọi executable trực tiếp** nghĩa là parent đưa đường dẫn chương trình và các argument theo giao diện process API, không yêu cầu shell xử lý `|`, `&&`, `>` hoặc biến cú pháp. **Gọi thông qua shell** nghĩa là parent chạy shell như `/bin/sh -c`, `cmd.exe /c` hoặc `pwsh -Command`, rồi shell phân tích chuỗi lệnh.

### 6.1. Truyền argument dưới dạng danh sách

Ví dụ mô hình:

```text
Executable: /usr/bin/convert-tool
Arguments:  ["--input", "/data/A & B.csv", "--format", "json"]
```

Nếu API hỗ trợ argument list, đường dẫn chứa dấu cách/`&` được truyền như **giá trị đối số** mà không cần biến nó thành mảnh shell script.

**Lưu ý:** trên Windows, quy trình tạo process ở tầng API có thể biểu diễn argument bằng một command-line string rồi ứng dụng đích tự parse theo quy tắc của nó. Argument-list API của runtime giúp quote phù hợp với nhiều executable phổ biến nhưng **không thể cam kết mọi chương trình native tự viết parser đều dùng đúng một quy tắc**.

### 6.2. Khi shell được dùng, dữ liệu có thể trở thành cú pháp

Ví dụ trên Unix:

```text
sh -c 'convert-tool --input "/data/A & B.csv" --format json'
```

Đây là một **shell command string**. Nếu ứng dụng tự nối text chưa tin cậy vào đó, các dấu quote, semicolon, ampersand, redirect hoặc command substitution có thể thay đổi câu lệnh. Dùng `shell=True`/`cmd /c` chỉ khi **thực sự cần shell features**, và có cơ chế xây dựng câu lệnh an toàn theo đúng shell.

### 6.3. Tại sao `> output.log` không có nghĩa khi là một argument?

Khi gọi trực tiếp executable với argument:

```text
["--input", "data.csv", ">", "output.log"]
```

API không tự yêu cầu shell chuyển hướng `>`. Chương trình đích có thể nhận chuỗi `>` và `output.log` như tham số bình thường. Nếu muốn thu stdout vào file, hãy **đặt redirection của process API** thay vì nhét `>` vào danh sách argument.

### 6.4. PATH và working directory là những đầu vào khác

Nếu tên executable không có đường dẫn tuyệt đối, cách runtime/OS tìm executable có thể phụ thuộc PATH và platform. Working directory của child có thể làm thay đổi cách nó tìm file tương đối và cấu hình dự án.

Để chạy ổn định trong CI:

- Chọn executable/path đáng tin, có thể pin version.
- Đặt working directory rõ.
- Truyền arguments theo danh sách.
- Chỉ định hoặc kiểm soát môi trường thực sự cần.
- Không dựa vào shell profile hoặc alias của máy phát triển trừ khi hợp đồng yêu cầu.

### 6.5. Script và executable trên Windows

File `.exe` là executable thường được process API chạy trực tiếp. File `.bat`/`.cmd` là **batch script được CMD diễn giải**; một số API/runtime trên Windows có thể tự kích hoạt command processor khi được yêu cầu chạy batch. Quy tắc quoting cho batch khác với một executable dùng parser `argv` kiểu C.

Vì vậy, **không coi `shell=False` là chứng minh rằng một batch file bất kỳ sẽ không được CMD phân tích**. Khi dữ liệu chưa tin cậy phải vào script batch, cần xem kỹ cách runtime/Windows thực thi và thiết kế đường truyền an toàn cho đúng kiểu đích.

### 6.6. Cần shell để pipeline nhiều lệnh?

Đôi khi cần `A | B` thật sự. Thay vì ghép một chuỗi shell dài, ứng dụng có thể **tạo riêng A và B, nối stdout của A vào stdin của B** qua process APIs.

Cách này cho phép:

- Thu **exit code của cả A và B**.
- Tách stderr của từng process.
- Áp timeout/hủy ở cả hai.
- Giảm rủi ro shell injection nếu arguments được truyền trực tiếp.

Đổi lại, ứng dụng phải chịu trách nhiệm quản lý backpressure, đóng pipe đúng lúc và cleanup nhiều process. Không phải lúc nào tự dựng pipeline bằng API cũng đơn giản hơn dùng shell, nhưng nó thường rõ hợp đồng hơn với các tác vụ nhạy cảm.

## 7. Text hay byte: encoding và giới hạn của việc đọc theo dòng

Stdout/stderr của OS là luồng byte. Khi gọi một executable text-based, parent cần thỏa thuận **encoding** và chính sách xử lý byte không hợp lệ.

### 7.1. UTF-8 là lựa chọn tốt khi giao thức được kiểm soát

Nếu công cụ đích cam kết UTF-8:

```text
stdout bytes -> UTF-8 decoder -> JSON parser -> typed object
```

Đừng chọn encoding mặc định của máy chỉ vì terminal hiển thị tiếng Việt đúng. Lúc output đi qua pipe, native tool/Windows console/PowerShell runtime có thể khác đường xử lý với khi trực tiếp hiển thị trên terminal.

### 7.2. Nếu encoding không được công bố

Không có cách suy đoán encoding nào đúng cho mọi dãy byte. Có thể:

- Yêu cầu producer xuất format cụ thể qua flag/setting hỗ trợ.
- Đọc raw bytes rồi chọn decoder theo hợp đồng của công cụ/version.
- Nếu được phép, xử lý byte lỗi bằng `replace` để **log chẩn đoán**, nhưng giữ raw bytes khi cần đối chiếu.
- Từ chối parse dữ liệu nghiệp vụ nếu byte không đáp ứng encoding đã cam kết.

Không dùng `errors='replace'` cho dữ liệu định danh hoặc chữ ký số nếu thay byte có thể làm sai thông tin.

### 7.3. Newline không tự là ranh giới record

Một chương trình có thể in nhiều JSON object trên nhiều dòng (*JSON Lines*), một JSON object dài chứa khoảng trắng/newline được format đẹp, hoặc file CSV có newline bên trong một trường quoted. Reader `ReadLine()` không đủ để parse mọi định dạng.

Chỉ dùng line-based streaming nếu producer đã quy định **mỗi dòng là một record** hoặc thông báo text độc lập.

### 7.4. Output nhị phân phải giữ nguyên byte

Nếu stdout chứa ảnh, file nén, dữ liệu mã hóa hoặc protobuf, **không tự decode thành string rồi encode lại**. Dùng byte stream và các API đọc/ghi binary. Một newline được thêm, BOM hoặc ký tự replacement có thể phá toàn bộ file.

Khi chỉ cần lưu output nhị phân, nên cân nhắc redirect/copy stream trực tiếp đến file có quyền phù hợp thay vì giữ toàn bộ byte trong RAM.

### 7.5. Stderr và stdout có thể dùng encoding khác nhau

Một số chương trình native trên Windows sử dụng API/encoding khác nhau cho console và redirected output; diagnostic của tool có thể không cùng encoding với dữ liệu máy đọc trên stdout. Không mặc định “hai stream cùng là UTF-8” trừ khi công cụ công bố hoặc bạn kiểm chứng.

Nếu phải log cả hai, gắn **stream name, encoding assumption và trạng thái decoding** trong metadata thay vì làm mất dấu nguồn gốc.

## 8. Python: thu cả ba kết quả với `subprocess.run()`

Trong Python, `subprocess.run()` là API cấp cao phù hợp với **tiến trình có thời gian chạy hữu hạn và output dự kiến vừa phải**. Nó có thể chạy executable từ argument list, đợi kết thúc, thu stdout/stderr và trả `CompletedProcess`.

### 8.1. Ví dụ độc lập với executable ngoài: gọi Python con

```python
import subprocess
import sys

child_program = (
    "import sys; "
    "print('RESULT=42'); "
    "print('NOTICE: optional cache unavailable', file=sys.stderr); "
    "sys.exit(0)"
)

completed = subprocess.run(
    [sys.executable, "-c", child_program],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="strict",
    timeout=5,
    check=False,
)

print("Exit:", completed.returncode)
print("Stdout:", repr(completed.stdout))
print("Stderr:", repr(completed.stderr))
```

Trong môi trường Python 3 phù hợp, output dự kiến:

```text
Exit: 0
Stdout: 'RESULT=42\n'
Stderr: 'NOTICE: optional cache unavailable\n'
```

Phân tích:

- `[sys.executable, "-c", child_program]` là **danh sách arguments**, không phải một shell command string.
- `sys.executable` lấy đúng Python interpreter đang chạy parent, giúp ví dụ tránh phụ thuộc tên `python`/`python3` trên PATH.
- `stdin=subprocess.DEVNULL` khiến child nhận EOF nếu cố đọc stdin, không treo chờ input tương tác.
- Hai `PIPE` giữ **stdout và stderr riêng biệt**.
- `text=True, encoding="utf-8"` giải mã byte thành `str`; vì child chỉ in ASCII nên ví dụ không phụ thuộc console locale.
- `timeout=5` đặt thời hạn cho giao tiếp/chờ theo API, không bảo đảm mọi bước tạo process có thể bị ngắt tức thì.
- `check=False` không tự ném exception chỉ vì process trả nonzero; caller kiểm tra `returncode`.

Lưu ý: ví dụ tạo **một process Python con thật** khi chạy; không ghi file, không truy cập mạng và không dùng executable chưa xác minh.

### 8.2. Nonzero vẫn có thể kèm stdout

Thử thay dòng `sys.exit(0)` trong chương trình con thành `sys.exit(7)`. Caller vẫn có thể nhận:

```text
returncode = 7
stdout = "RESULT=42\n"
stderr = "NOTICE: ...\n"
```

Đừng parse `RESULT=42` thành kết quả thành công khi hợp đồng tác vụ yêu cầu **exit code 0**. Nếu chương trình cho phép partial result, hãy gắn nhãn `partial` và có chính sách xử lý rõ.

### 8.3. `check=True` khác kiểm tra exit code thủ công

```python
import subprocess
import sys

try:
    result = subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(3)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
except subprocess.CalledProcessError as exc:
    print("Child exited with:", exc.returncode)
    print("Captured stdout:", repr(exc.stdout))
    print("Captured stderr:", repr(exc.stderr))
```

- `CalledProcessError` là lỗi do **child đã chạy nhưng báo status không thành công** theo quy tắc `check=True`.

- Nó không đồng nghĩa lỗi **không spawn được**.

- `check=True` thích hợp khi hợp đồng coi **mọi nonzero** là lỗi. Nếu một mã nonzero là kết quả nghiệp vụ hợp lệ, dùng `check=False` và xử lý từng mã.

### 8.4. Phân biệt lỗi không spawn được

```python
import subprocess

try:
    subprocess.run(
        ["/path/to/an/executable/that-does-not-exist"],
        check=False,
        timeout=5,
    )
except OSError as exc:
    print("Could not start the process:", type(exc).__name__)
```

Trên Windows, đường dẫn POSIX ở ví dụ không có ý nghĩa như đường dẫn executable Windows, nhưng ý tưởng **xử lý lỗi tạo process** vẫn áp dụng. Khi thiết kế ứng dụng thật, phân biệt `FileNotFoundError`, `PermissionError` và `OSError` khác tùy nền tảng.

Đừng tự tạo `returncode=127` cho trường hợp này rồi giả định đó là mã của executable đích.

### 8.5. Timeout trong `run()`

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        capture_output=True,
        timeout=0.5,
        check=False,
    )
except subprocess.TimeoutExpired:
    print("Timed out; result is not a successful child exit")
```

Python `subprocess.run()` xử lý kill/wait của child trực tiếp khi timeout trong giao tiếp. Nhưng nếu child tự tạo **process cháu**, không mặc định toàn cây process đều được dọn trên mọi OS. Ngoài ra, output bị thu một phần trước timeout có thể tồn tại; không coi nó là kết quả hoàn chỉnh.

## 9. Python: `Popen.communicate()`, streaming và output lớn

Khi cần cấu hình process chi tiết hơn, `subprocess.Popen` cung cấp đối tượng process. Nhưng gọi `Popen` **không tự giải quyết deadlock** nếu bạn đọc hai pipe sai thứ tự.

### 9.1. `communicate()`: gửi stdin và drain đồng thời

```python
import subprocess
import sys

program = (
    "import sys; "
    "payload = sys.stdin.buffer.read(); "
    "print('BYTES_READ=', len(payload)); "
    "print('processed', file=sys.stderr)"
)

with subprocess.Popen(
    [sys.executable, "-c", program],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
) as child:
    stdout_text, stderr_text = child.communicate(
        input="Xin chào",
        timeout=5,
    )
    status = child.returncode

print("code:", status)
print("stdout:", stdout_text.strip())
print("stderr:", stderr_text.strip())
```

Ở ví dụ này, `communicate(input=...)` gửi dữ liệu cho stdin rồi đóng đúng lúc, đồng thời thu stdout và stderr. Nó phù hợp khi **output được dự kiến đủ nhỏ để giữ trong RAM**.

### 9.2. `communicate()` không phải giải pháp streaming vô hạn

Tùy implement, output được giữ trong bộ nhớ trước khi `communicate()` trả. Nếu child in hàng gigabyte, chỉ dùng `communicate()` có thể gây **memory pressure** hoặc OOM. Cần chọn một trong các chiến lược:

- Redirect một hoặc cả hai stream **trực tiếp ra file**, nếu bạn chỉ cần lưu output.
- Đọc hai stream **đồng thời** và đẩy từng chunk vào sink có backpressure.
- Giới hạn byte/log lines được giữ trong memory, đồng thời **vẫn drain phần vượt giới hạn** hoặc chủ động dừng child.
- Thiết kế giao thức streaming theo record và quyết định xử lý khi consumer chậm.

### 9.3. Output lớn: để OS ghi hai file thay vì pipe vào RAM

Ví dụ dưới chỉ ghi trong **thư mục tạm** và sử dụng các file do chính đoạn code tạo:

```python
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="process-demo-") as tmp:
    out_path = Path(tmp) / "stdout.bin"
    err_path = Path(tmp) / "stderr.bin"

    with out_path.open("wb") as out, err_path.open("wb") as err:
        completed = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.stdout.write('data\\n'); "
             "sys.stderr.write('notice\\n')"],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            check=False,
            timeout=5,
        )

    print("exit:", completed.returncode)
    print("stdout bytes:", out_path.stat().st_size)
    print("stderr bytes:", err_path.stat().st_size)
```

Ở cách này, `stdout` và `stderr` được OS nối với hai **file handle**; Python không cần giữ toàn bộ nội dung trong memory để trả về. Khi ra khỏi `TemporaryDirectory`, file demo được dọn theo cơ chế thư viện nếu không bị process ngoài giữ mở.

**Không sử dụng redirect file để vượt qua mọi giới hạn tài nguyên:** child có thể tiếp tục ghi vô hạn và **lấp đầy ổ đĩa**. Nếu output không được tin cậy, đặt quota/dung lượng tối đa và cơ chế hủy/cleanup phù hợp.

### 9.4. Streaming trong Python cần hai consumer

Đoạn giả mã:

```text
proc = Popen(..., stdout=PIPE, stderr=PIPE)
start_reader_task(proc.stdout, sink_stdout)
start_reader_task(proc.stderr, sink_stderr)
close_or_feed_stdin()
status = wait_or_timeout(proc)
await_both_reader_tasks()
```

Nếu dùng thread, phải xử lý exception trong từng reader và không để một reader bị block mãi vì queue/sink đầy trong khi parent đang chờ. Nếu dùng `asyncio.create_subprocess_exec`, hãy dùng `communicate()` hoặc tasks tiêu thụ các stream đồng thời với giới hạn tài nguyên.

### 9.5. Đừng dùng `wait()` trước khi đọc hai PIPE

Một mẫu sai nổi tiếng:

```python
# KHONG CHAY VOI CHILD GHI OUTPUT LON:
# child = subprocess.Popen(..., stdout=PIPE, stderr=PIPE)
# child.wait()
# out = child.stdout.read()
# err = child.stderr.read()
```

Khi pipe đầy, child không thể tiến tới exit. `wait()` đang chờ một điều kiện mà parent vô tình ngăn xảy ra. Hãy dùng `communicate()` hoặc các readers song song.

### 9.6. Timeout của `Popen.communicate()` cần cleanup

Khác với wrapper `subprocess.run()`, khi gọi `Popen.communicate(timeout=...)` trực tiếp, nếu timeout xảy ra, bạn cần **xử lý hủy và chờ process**:

```python
import subprocess
import sys

with subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
) as child:
    try:
        out, err = child.communicate(timeout=0.2)
    except subprocess.TimeoutExpired:
        child.kill()
        out, err = child.communicate()
        print("timed out")
```

Khi gọi lại `communicate()` sau kill, Python có cơ chế tránh mất phần output đã đọc theo cách dùng API được khuyến nghị. Đây là lý do không tự thay `communicate()` bằng các lần `read()` và `wait()` thiếu đồng bộ.

Nếu process có con/cháu riêng, việc `kill()` **process trực tiếp** không bảo đảm dọn mọi descendant trên mọi OS.

## 10. .NET: `ProcessStartInfo` và đọc hai pipe bất đồng bộ

Trong .NET, `System.Diagnostics.Process` cho phép tạo process với executable, argument list, working directory, environment và các tùy chọn redirect. Một ứng dụng .NET gọi tool ngoài cần chủ động quyết định **UseShellExecute**, **RedirectStandardOutput** và **RedirectStandardError**.

### 10.1. Ví dụ C# với .NET hiện đại

Đoạn sau minh họa C# cho .NET 6+ (hoặc runtime phù hợp có `WaitForExitAsync`). Cần có executable `dotnet` được tìm thấy trên máy; nó không phải lệnh giả định có ở mọi môi trường.

```csharp
using System;
using System.Diagnostics;
using System.Text;
using System.Threading.Tasks;

public static class Program
{
    public static async Task<int> Main()
    {
        var start = new ProcessStartInfo
        {
            FileName = "dotnet",
            UseShellExecute = false,
            RedirectStandardInput = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
            CreateNoWindow = true
        };
        start.ArgumentList.Add("--version");

        using var process = new Process { StartInfo = start };
        if (!process.Start())
            throw new InvalidOperationException("Process did not start.");

        // Start BOTH readers before waiting for exit.
        Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
        Task<string> stderrTask = process.StandardError.ReadToEndAsync();

        await process.WaitForExitAsync();
        string stdout = await stdoutTask;
        string stderr = await stderrTask;

        Console.WriteLine($"Exit code: {process.ExitCode}");
        Console.WriteLine($"Stdout: {stdout.TrimEnd()}");
        Console.Error.WriteLine($"Stderr: {stderr.TrimEnd()}");
        return process.ExitCode;
    }
}
```

Phân tích:

1. `UseShellExecute=false` là điều kiện phù hợp để redirect standard streams trong .NET.
2. `ArgumentList.Add("--version")` truyền một argument mà không tự nối chuỗi shell.
3. `StandardOutputEncoding`/`StandardErrorEncoding` chọn decoder của phía .NET; nó **không cưỡng ép executable** thực sự phát UTF-8.
4. **Hai task đọc chạy trước khi `WaitForExitAsync()`**, tránh chờ tiến trình trong khi một pipe chưa được drain.
5. `ExitCode` chỉ hợp lệ khi process đã kết thúc; mã thoát cần được giải thích theo hợp đồng của chương trình đích.

Trong chương trình thật, lời gọi `Start()` có thể ném exception nếu executable không tồn tại hoặc bị từ chối quyền. Cần bắt/ghi nhận **spawn error** khác với `ExitCode != 0`.

### 10.2. Giới hạn bộ nhớ của hai `ReadToEndAsync()`

Ví dụ giữ cả hai output vào `string`; phù hợp với `dotnet --version` có output nhỏ. Với compiler hay command tạo log lớn, hai chuỗi có thể tiêu tốn bộ nhớ đáng kể.

Có thể chuyển sang đọc theo chunk đồng thời, copy trực tiếp ra file, hoặc xử lý line event với **giới hạn số byte**. Nếu không cần output, redirect sang file/sink phù hợp thay vì đọc toàn bộ vào memory.

### 10.3. Timeout trong .NET không chỉ là hủy `WaitForExitAsync()`

Mẫu xử lý ý tưởng:

```csharp
using var timeout = new CancellationTokenSource(
    TimeSpan.FromSeconds(10)
);

try
{
    await process.WaitForExitAsync(timeout.Token);
}
catch (OperationCanceledException)
    when (timeout.IsCancellationRequested)
{
    if (!process.HasExited)
    {
        try { process.Kill(entireProcessTree: true); }
        catch (InvalidOperationException)
        {
            // Process may have exited during the race.
        }
    }

    await process.WaitForExitAsync();
    // Also finish/observe both stream reader tasks.
    throw new TimeoutException("Child process exceeded its deadline.");
}
```

Đoạn trên là **mảnh mã minh họa** cần đặt sau khi process đã khởi chạy và hai readers đã bắt đầu; cần `System.Threading` và `System.Threading.Tasks` trong chương trình. **Cancellation của thao tác đợi không nhất thiết kill process**: parent phải quyết định hành động, chờ cleanup và quan sát lỗi từ các reader.

`Kill(entireProcessTree: true)` có trên những .NET runtime hiện đại nhưng không đảm bảo mọi descendant độc lập đã được thu gom trong mọi tình huống/platform; cũng không có nghĩa kill sẽ làm ứng dụng con flush toàn bộ output hay hoàn tất transaction.

### 10.4. Event-based output cần hiểu giới hạn line

.NET cũng có `BeginOutputReadLine()` và `BeginErrorReadLine()`, đi kèm các events `OutputDataReceived`/`ErrorDataReceived`. Đây là kỹ thuật đọc bất đồng bộ theo dòng, không phải cơ chế bảo toàn frame nhị phân.

Khi dùng events, cần bảo đảm:

- Cả hai stream được đăng ký và bắt đầu đọc.
- Callback không ném exception không được xử lý.
- Callback không block quá lâu khiến output pipeline bị nghẽn.
- Parent đợi sự kiện/process theo đúng vòng đời và không bỏ mất output cuối.

Nếu đầu ra là ảnh/ZIP/protobuf, dùng **Binary stream API**, không đọc line events.

### 10.5. `WorkingDirectory` và `Environment`

```csharp
var start = new ProcessStartInfo
{
    FileName = "/opt/tools/report-tool",
    UseShellExecute = false,
    WorkingDirectory = "/work/project",
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
start.ArgumentList.Add("--check");
start.Environment["REPORT_MODE"] = "ci";
```

Đây là cấu trúc minh họa đường dẫn Unix. Trên Windows chọn đường dẫn hợp lệ của Windows. `start.Environment` đặt biến cho **process con được tạo từ cấu hình đó**, không tự sửa environment toàn hệ thống.

Ngoài PATH và variables, working directory có thể làm chương trình đích đọc **file config khác**. Một kết quả khác nhau giữa máy không nhất thiết đến từ `stderr` hoặc mã thoát mà còn từ context khởi chạy.

## 11. Node.js: `spawn()` và events `data`, `error`, `close`

Trong Node.js, `child_process.spawn()` tạo tiến trình và trả streams để ứng dụng có thể đọc stdout/stderr theo kiểu event. Nó phù hợp với tác vụ streaming khi dùng đúng backpressure và giới hạn bộ nhớ.

### 11.1. Ví dụ chạy một Node process con nhỏ

```javascript
const { spawn } = require('node:child_process');

const childCode = [
  "process.stdout.write('RESULT=42\\n');",
  "process.stderr.write('NOTICE: demo\\n');",
  "process.exitCode = 0;"
].join(' ');

const child = spawn(process.execPath, ['-e', childCode], {
  shell: false,
  windowsHide: true,
  stdio: ['ignore', 'pipe', 'pipe']
});

const stdoutChunks = [];
const stderrChunks = [];
let launchError = null;

child.stdout.on('data', chunk => stdoutChunks.push(chunk));
child.stderr.on('data', chunk => stderrChunks.push(chunk));
child.on('error', err => { launchError = err; });

child.on('close', (code, signal) => {
  if (launchError) {
    console.error('Spawn error:', launchError.message);
    return;
  }

  const stdout = Buffer.concat(stdoutChunks).toString('utf8');
  const stderr = Buffer.concat(stderrChunks).toString('utf8');
  console.log('Exit:', code, 'Signal:', signal);
  console.log('Stdout:', JSON.stringify(stdout));
  console.log('Stderr:', JSON.stringify(stderr));
});
```

Điểm cần biết:

- `process.execPath` chọn Node executable đang chạy parent.
- `stdio: ['ignore', 'pipe', 'pipe']` đặt stdin thành nguồn EOF, stdout/stderr thành hai streams.
- Trong child demo, `process.exitCode = 0` cho Node cơ hội hoàn tất các write đang chờ; gọi `process.exit(0)` ngay sau asynchronous stream writes có thể làm output bị cắt.
- Sự kiện `data` cho **Buffer chunks**, không cam kết mỗi chunk bằng một dòng.
- Sự kiện `error` có thể biểu diễn lỗi không start được process hoặc lỗi liên quan process.
- Sự kiện `close` được phát khi process đã kết thúc và các stdio streams liên quan đã đóng; `code` có thể là `null` nếu process không kết thúc bằng một mã thoát bình thường, còn `signal` cho biết signal khi thích hợp.

Không quyết định thành công ngay khi nhận chunk đầu tiên. Chờ quá trình kết thúc và xử lý kết quả theo hợp đồng.

### 11.2. Thu bằng array chunks cũng có thể OOM

Đoạn trên dùng `Buffer.concat()` nên **giữ trọn stdout/stderr trong RAM**. Với output lớn, cần:

- Pipe tới file stream có xử lý `error` và backpressure.
- Đọc/chuyển từng chunk tới consumer với giới hạn.
- Dừng process khi output vượt quota đã định nghĩa.
- Đảm bảo mọi stream được tiêu thụ, kể cả khi bạn chỉ quan tâm stdout.

Không chỉ đổi `stdoutChunks` thành string nối liên tục; làm vậy vẫn tăng bộ nhớ không giới hạn.

### 11.3. `exec()` và `execFile()` khác `spawn()`

Node.js có các APIs:

| API | Đặc điểm thường gặp |
| --- | --- |
| `spawn()` | Trả streams, phù hợp streaming và giới hạn output tự quản |
| `exec()` | Chạy một shell command string, thu stdout/stderr vào bộ nhớ, có `maxBuffer` |
| `execFile()` | Gọi executable với args, không mặc định shell trên các trường hợp hỗ trợ, thu output ở callback/promise |
| `fork()` | Chạy Node module/process với kênh giao tiếp đặc thù, không phải shell CLI thông thường |

Không dùng `exec("tool " + userInput)` với dữ liệu chưa tin cậy. Nếu chỉ cần gọi executable và arguments, `spawn()`/`execFile()` thường giúp giảm rủi ro shell injection. Việc chọn API còn phụ thuộc yêu cầu về output size và vòng đời.

### 11.4. Giới hạn `maxBuffer` không thay thế một chiến lược xử lý output

Với `exec()`/`execFile()`, vượt `maxBuffer` có thể làm child bị chấm dứt và kết quả chỉ có output một phần theo API. Một limit hữu hạn hữu ích để tránh memory phình vô hạn, nhưng cần coi trường hợp vượt limit là **lỗi/tình trạng bị cắt**, không phải output hoàn chỉnh.

### 11.5. Xử lý timeout và hủy trong Node.js

Node hỗ trợ các option/cơ chế hủy tùy API và phiên bản. Khi hủy, phải xét:

- Child process đã được tạo hay chưa?
- Đã có `close` event và đọc xong output chưa?
- `kill()` gửi signal/yêu cầu kết thúc có **thật sự khiến child thoát** không?
- Nếu tool sinh process con/cháu, có cần quản lý process group/job object không?
- Có output một phần cần gắn nhãn không?

Không tự coi việc gọi `child.kill()` thành công về mặt API là bằng chứng toàn bộ cây tiến trình đã kết thúc và file output đã hoàn chỉnh.

## 12. PowerShell gọi native process: trực tiếp và `Start-Process`

PowerShell có hai lớp thao tác khác nhau: **gọi lệnh native trong pipeline PowerShell** và **tạo process với `Start-Process`**. Cách thu output, status và kiểu dữ liệu có thể khác.

### 12.1. Gọi native trực tiếp bằng `&`

Trên Windows có executable `whoami.exe`:

```powershell
& whoami.exe
$code = $LASTEXITCODE
"Exit code: $code"
```

- `&` là call operator PowerShell.
- `$LASTEXITCODE` thường lưu mã thoát của **native process** vừa chạy.
- Bạn phải lưu code ngay sau lời gọi cần kiểm tra để không vô tình đọc status còn sót của một công cụ native khác.
- Nếu lệnh không tìm được executable, PowerShell có thể báo lỗi resolution/spawn; không phải lúc nào cũng có `$LASTEXITCODE` mới hợp lệ cho lệnh đó.

Nếu `whoami.exe` không tồn tại trên hệ không phải Windows, dùng executable tin cậy khác có hợp đồng đã biết.

### 12.2. Ghi stdout và stderr ra hai file với `Start-Process`

```powershell
# Windows example: creates files in a fresh temp directory.
$directory = Join-Path ([IO.Path]::GetTempPath()) (
    'process-demo-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($directory) | Out-Null

$stdoutFile = Join-Path $directory 'stdout.log'
$stderrFile = Join-Path $directory 'stderr.log'

$startArgs = @{
    FilePath               = 'whoami.exe'
    PassThru               = $true
    Wait                   = $true
    NoNewWindow            = $true
    RedirectStandardOutput = $stdoutFile
    RedirectStandardError  = $stderrFile
}
$process = Start-Process @startArgs

"Exit code: $($process.ExitCode)"
"Stdout file: $stdoutFile"
"Stderr file: $stderrFile"
```

Đoạn này có thể **tạo file mới trên ổ đĩa**; chỉ chạy trong môi trường cho phép và xóa file demo sau khi bạn đã kiểm tra. Nó không dùng `*>` hay `2>&1` để trộn output.

`Start-Process` cung cấp đường dẫn file cho hai luồng; không tự trả về **hai string trong memory**. Nếu đọc file bằng `Get-Content`, cần biết encoding mà executable đã ghi và file redirect chứa.

`-PassThru` cho đối tượng `Process`, `-Wait` chờ hoàn tất theo ngữ nghĩa cmdlet/runtime. Sau đó `ExitCode` cung cấp status của process đích.

Đây là ví dụ trên Windows với `whoami.exe`. Khi muốn gọi chương trình native trên Linux/macOS từ PowerShell, phải chọn executable có sẵn và kiểm tra các option `Start-Process` được nền tảng/phiên bản hỗ trợ.

### 12.3. `2>&1` trong PowerShell không chỉ là “hai string”

```powershell
$items = & {
    Write-Output ([pscustomobject]@{ Id = 42 })
    Write-Error 'Demo failure'
} 2>&1
```

Khi `2>&1` gộp Error stream của **PowerShell cmdlet/function** vào Success stream, pipeline có thể nhận **ErrorRecord** lẫn object dữ liệu. Nếu đưa thẳng `$items` vào `ConvertTo-Json` với giả định tất cả là object `Id`, schema có thể sai.

Với **stderr của native executable**, hành vi PowerShell khi redirect/merge có những khác biệt theo phiên bản, đặc biệt giữa Windows PowerShell 5.1 và các phiên bản PowerShell 7. Không suy rằng mọi native stderr ở mọi phiên bản là một ErrorRecord giống `Write-Error`.

### 12.4. `$?` và `$LASTEXITCODE` không thay thế cho nhau

`$?` phản ánh trạng thái thành công của **lời gọi PowerShell gần nhất** theo ngữ nghĩa tương ứng; `$LASTEXITCODE` phản ánh mã thoát native/script trong các trường hợp được hỗ trợ. Một cmdlet thành công **không nhất thiết cập nhật** `$LASTEXITCODE`.

Không viết:

```powershell
& whoami.exe
Write-Output 'Finished'
$code = $LASTEXITCODE
```

rồi cho rằng `$code` đã được chụp ngay tại đúng điểm gọi. Trong mã thật, lấy `$LASTEXITCODE` **ngay sau lời gọi native**, trước các lệnh khác, và xử lý đúng mã mà chương trình đã trả.

### 12.5. Cẩn thận với encoding và native stdout nhị phân

Chuyển hướng/nhận native stdout bằng PowerShell có thay đổi theo phiên bản: PowerShell 7.4+ hỗ trợ bảo toàn byte trong **một số trường hợp direct native stdout redirection tới file**, nhưng không suy mọi đường `2>&1` hay pipeline qua cmdlet đều binary-safe.

Khi cần bảo toàn byte, dùng API byte stream hoặc đường redirect đã được kiểm thử trên đúng phiên bản. Không giải mã ảnh/ZIP qua `Get-Content` thành text rồi ghi lại như thể bytes không đổi.



## 13. Bash/POSIX shell: chuyển hướng và truyền mã thoát

### 13.1. Tách stdout/stderr trong một Bash wrapper

Ví dụ thử nghiệm, yêu cầu `bash`, `mktemp`, `wc` và Python 3:

```bash
#!/usr/bin/env bash
set -u

stdout_file="$(mktemp)"
stderr_file="$(mktemp)"
trap 'rm -f -- "$stdout_file" "$stderr_file"' EXIT

if python3 -c 'import sys; print("DATA"); print("NOTICE", file=sys.stderr)' \
    >"$stdout_file" 2>"$stderr_file"; then
    status=0
else
    status=$?
fi

printf 'exit=%s\n' "$status"
printf 'stdout bytes=%s\n' "$(wc -c <"$stdout_file")"
printf 'stderr bytes=%s\n' "$(wc -c <"$stderr_file")"
```

Dấu `>` chuyển stdout vào file thứ nhất; `2>` chuyển stderr vào file thứ hai. `$?` được lấy ngay ở nhánh `else` sau lệnh thất bại. Các lệnh `printf` và `wc` chạy về sau không được phép làm mất trạng thái gốc đang cần báo cáo.

Hai file được `mktemp` tạo tại vị trí tạm do môi trường chọn. `trap ... EXIT` dọn chúng khi shell đi qua handler EXIT; nó **không bảo đảm** chạy nếu process bị kill cưỡng bức hoặc máy sập. Dùng quota và cơ chế dọn file cũ đối với output lớn.

### 13.2. Truyền status của lệnh trong wrapper ra caller

```bash
#!/usr/bin/env bash

my_native_tool --check
status=$?

printf 'tool status=%s\n' "$status" >&2
exit "$status"
```

Đây là **mẫu cú pháp**, chỉ chạy khi `my_native_tool` thật sự tồn tại và tin cậy. Wrapper ghi log trạng thái sang stderr rồi trả lại mã cho ứng dụng gọi. Nếu thay dòng cuối bằng `exit 0`, caller sẽ không phát hiện lỗi của tool, trừ khi wrapper cố ý định nghĩa một hợp đồng status khác và đã xử lý lỗi nội bộ.

### 13.3. Pipeline không tự cho status của mọi process

```bash
some_tool | tee output.log
status=$?
```

Trong Bash mặc định, `$?` thường là mã của **lệnh cuối trong pipeline**, không nhất thiết là `some_tool`. Với Bash, có thể dùng `set -o pipefail` hoặc `PIPESTATUS` để nhận status của nhiều phần tử:

```bash
some_tool | tee output.log
statuses=("${PIPESTATUS[@]}")
printf 'tool=%s tee=%s\n' "${statuses[0]}" "${statuses[1]}"
```

Đây chỉ là mã minh họa; `some_tool` cần được thay bằng chương trình có thật. Mảng `PIPESTATUS` là tính năng Bash, **không phải POSIX sh chung**. Cần chụp ngay sau pipeline, vì một lệnh khác sẽ làm trạng thái này thay đổi.

Nếu caller ở ngôn ngữ lập trình có thể tạo hai process trực tiếp, cách nối pipe bằng process API và lưu **mã thoát riêng của từng process** thường dễ kiểm chứng hơn phụ thuộc status của một shell pipeline nhiều tầng.

### 13.4. Thứ tự chuyển hướng có ý nghĩa

Trong POSIX shell thông dụng:

```bash
some_tool >"both.log" 2>&1
```

thường đưa cả stdout/stderr vào `both.log`. Ngược lại:

```bash
some_tool 2>&1 >"stdout.log"
```

có thể chỉ chuyển stdout vào file còn stderr vẫn trỏ tới nơi stdout cũ: thao tác `2>&1` đã sao chép **đích hiện thời** của stdout trước khi stdout được chuyển đến file khác.

Không coi hai cách viết là hoán đổi tự do. Nếu muốn **truyền ký tự `>` như dữ liệu** tới ứng dụng, phải dùng argument API hoặc quoting đúng shell, không dùng toán tử redirect rồi mong child nhận nó như argument.

### 13.5. Đường dẫn có dấu cách phải là một argument

```bash
input_file='/data/My Reports/input.csv'
my_native_tool --input "$input_file"
```

Trong Bash, quote `"$input_file"` giữ đường dẫn thành một tham số dù có dấu cách. Trong Python/Node/.NET process API, truyền argument list thường tránh phải tự dựng shell command string với quoting rủi ro. **Không tự split một command line thành arguments bằng khoảng trắng**.

## 14. Thu output lớn: giới hạn, lưu tệp và streaming

Thu hết stdout/stderr vào bộ nhớ rất tiện khi output nhỏ, nhưng cần quyết định **đường đi của dữ liệu** ngay từ thiết kế. Một command ghi log không giới hạn có thể làm tăng memory, làm đầy ổ đĩa hoặc khiến ứng dụng mất khả năng phục vụ request khác.

### 14.1. Ba chiến lược thường dùng

| Chiến lược | Khi phù hợp | Rủi ro cần xử lý |
| --- | --- | --- |
| **Capture vào memory** | Output nhỏ, hữu hạn, cần parse sau khi child hoàn tất | OOM, giới hạn buffer, text decoder |
| **Redirect vào file** | Output có thể lớn, cần lưu artifact hoặc đọc theo giai đoạn | Đầy ổ đĩa, quyền file, cleanup, dữ liệu một phần |
| **Streaming từng chunk/record** | Cần phản hồi tiến độ, lọc/log gần thời gian thực | Backpressure, đồng bộ hai stream, parser và lỗi sink |

Không một lựa chọn nào luôn tốt nhất. Một ứng dụng có thể đọc stdout như JSON nhỏ vào memory trong khi chuyển stderr lớn vào file, hoặc ngược lại.

### 14.2. Giới hạn bộ nhớ nhưng vẫn phải drain

Sai lầm phổ biến là dừng đọc khi đã nhận 1 MiB nhưng vẫn chờ process kết thúc. Child có thể tiếp tục ghi vào pipe đó; sau khi pipe đầy, nó bị block và parent lại **deadlock**.

Hai chính sách có thể chấp nhận:

1. **Truncate and drain:** chỉ lưu 1 MiB đầu vào memory, tiếp tục đọc và bỏ phần sau, đồng thời ghi cờ `truncated=true`.
2. **Fail fast:** khi vượt quota, chủ động yêu cầu dừng child, đóng/thu stream và chờ cleanup, trả lỗi `output_limit_exceeded`.

Không được âm thầm trả `stdout` bị cắt mà gắn nhãn `complete=true`. Nếu stdout là JSON, việc cắt một byte có thể làm nó không parse được.

### 14.3. Backpressure là cơ chế bảo vệ, không phải lỗi ngẫu nhiên

Khi consumer chậm hơn producer, một pipe hoặc writable stream có thể tạm thời ngừng nhận thêm bytes. Nếu ứng dụng dùng Node.js, Python asyncio hoặc .NET streams, cần chờ tín hiệu sẵn sàng ghi/đọc theo API thay vì tiếp tục đẩy dữ liệu vô hạn vào queue memory.

Không đặt một `data` handler thực hiện CPU work lâu hoặc network request vô hạn ngay trên đường drain mà không có queue/backpressure/cancellation rõ.

### 14.4. File output chưa hoàn chỉnh khi process còn chạy

Một file `report.json` đã tồn tại chưa chứng minh tool đã ghi xong. Parent nên đợi process kết thúc, đảm bảo stream đã đóng/flush và **validate artifact** trước khi công bố.

Nếu cần ghi artifact quan trọng, dùng **file tạm có quyền hạn phù hợp**, ghi xong/kiểm tra rồi đổi tên theo cơ chế atomic mà filesystem đích hỗ trợ. Việc `rename` có atomic hay không phụ thuộc OS, filesystem, volume và cách ứng dụng thao tác; không được coi mọi copy/move đều atomic.

### 14.5. Giới hạn riêng stdout và stderr

Stdout là dữ liệu, còn stderr có thể chứa **log dài hàng triệu dòng** khi lỗi. Không nên giới hạn chỉ stdout rồi để stderr tăng vô hạn. Dùng quota độc lập để biết kênh nào vượt ngưỡng.

Ví dụ mô hình kết quả:

```json
{
  "exit_code": 0,
  "stdout_truncated": false,
  "stderr_truncated": true,
  "stdout_bytes_captured": 256,
  "stderr_bytes_captured": 1048576
}
```

Mẫu này thể hiện **metadata do caller tự xây dựng**, không phải cấu trúc do OS trả. Khi stderr bị cắt nhưng child trả 0, người dùng vẫn cần biết log chẩn đoán đã không được thu đầy đủ.

### 14.6. Đừng lưu secrets vô thời hạn

Stdout/stderr có thể chứa token, đường dẫn người dùng, query hoặc dữ liệu nghiệp vụ. Quy trình capture phải quyết định **retention, masking, phân quyền file, giới hạn log và cách xóa**. Không ghi raw stderr vào một log công khai chỉ vì nó được gắn nhãn “lỗi kỹ thuật”.
## 15. Stdin và EOF: phía ghi cũng có thể làm process treo

Khi ứng dụng gửi dữ liệu vào stdin của child, nó đang trở thành **producer** cho một pipe nữa. Nếu child ngừng đọc, pipe stdin có thể đầy; khi đó parent đang ghi có thể bị block. Đồng thời child có thể chờ parent đọc stdout/stderr. Vì vậy tránh quy trình **ghi hết stdin một cách đồng bộ, rồi mới đọc stdout/stderr** nếu child có thể tạo output trước khi đọc hết input.

### 15.1. Ví dụ Python `run(input=...)`

```python
import subprocess
import sys

program = (
    "import sys; "
    "data = sys.stdin.buffer.read(); "
    "sys.stdout.write(str(len(data)) + '\\n')"
)

completed = subprocess.run(
    [sys.executable, "-c", program],
    input=b"\x00\x01\x02\x03",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

print("exit:", completed.returncode)
print("stdout raw:", completed.stdout)
print("stderr raw:", completed.stderr)
```

Vì `input` là `bytes`, child đọc stdin bằng `sys.stdin.buffer.read()` và parent nhận stdout/stderr dạng bytes. Với input đã biết nhỏ, `run(input=...)` giúp chuyển stdin và thu output theo cách API hỗ trợ, thay vì phải tự tổ chức đồng thời ba luồng.

**Không** vừa đặt `stdin=subprocess.PIPE` vừa dùng `input=...` cho `subprocess.run()`: API cấp cao tự chọn pipe đầu vào khi có `input`; cách kết hợp đó có thể bị từ chối hoặc xung đột theo API.

### 15.2. EOF là tín hiệu hoàn tất dữ liệu

Một chương trình đọc `stdin.read()` thường chỉ trả về khi **đã thấy EOF** (hoặc có quy tắc framing khác). Nếu parent ghi hết text nhưng vẫn giữ đầu ghi mở, child có thể tiếp tục chờ.

Đối với `Popen.communicate(input=...)`, thư viện quản lý quá trình gửi input và đóng kênh theo ngữ nghĩa API. Nếu tự ghi vào `process.stdin`, hãy bảo đảm **flush/close** và bắt `BrokenPipeError` hoặc lỗi I/O tương ứng khi child đã đóng đầu đọc sớm.

### 15.3. Gửi dữ liệu theo frame thay vì phụ thuộc EOF

Với một chương trình chạy lâu và xử lý nhiều request qua stdin, có thể cần protocol riêng:

- Mỗi dòng một JSON object (*JSON Lines*), nếu producer/caller bảo đảm escape newline đúng.
- Length-prefixed binary messages, nếu cần gửi bất kỳ byte.
- Một chuỗi điều khiển kết thúc do giao thức định nghĩa.
- Half-close/stdin close khi không gửi thêm request.

Nếu không có framing, child khó biết khi nào một request đã đủ dữ liệu. Không tự đưa chuỗi `END` vào data tùy ý trừ khi protocol có escaping để phân biệt nó với dữ liệu người dùng.

### 15.4. Một child có thể chủ động không nhận stdin

Một công cụ không cần input nên được gọi với **stdin bị đóng/DEVNULL/ignore** thay vì kế thừa stdin tương tác, nhất là trong CI. Khi đó nó không vô tình đợi câu trả lời tại prompt mật khẩu hay xác nhận.

Ngược lại, một công cụ cần nhập mật khẩu **không nên** được giải quyết bằng cách nhúng mật khẩu vào command-line argument hoặc log. Hãy dùng cơ chế auth/secret input được tool hỗ trợ, có policy bảo mật phù hợp.

### 15.5. Child chờ tương tác trong môi trường không có TTY

Một số chương trình phát hiện có terminal rồi hiển thị progress/prompt màu; khi stdin/stdout được pipe, chúng có thể đổi sang chế độ noninteractive hoặc báo lỗi. Nếu chương trình bắt buộc cần TTY, cần dùng một **pseudo-terminal/console integration** được thiết kế riêng; pipe thông thường không tự mô phỏng đầy đủ terminal.

Không chỉ “thêm một dấu newline” để vượt một câu hỏi xác nhận nguy hiểm nếu nhiệm vụ cần quyền người dùng. Hãy cấu hình chế độ batch/noninteractive được công cụ công bố.

## 16. Timeout, cancellation và tiến trình con/cháu

Timeout không đơn thuần là `wait(timeout)`. Nếu parent ngừng đợi nhưng process vẫn chạy, nó có thể tiếp tục chiếm CPU, giữ file lock, ghi file hoặc tạo child process khác.

### 16.1. Ba loại thời hạn khác nhau

| Loại giới hạn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Startup timeout** | Hạn mong đợi để bắt đầu hoặc đạt trạng thái sẵn sàng | Service khởi động quá chậm |
| **Total execution deadline** | Thời gian tối đa từ khi gọi đến khi hoàn tất | Công cụ chạy tối đa 30 giây |
| **Idle / no-progress timeout** | Quá lâu không nhận tiến triển theo protocol đã định | Job không phát heartbeat trong 60 giây |

Một tiến trình không in stdout không chắc là đang treo: nó có thể thực hiện CPU-intensive work hoặc chờ I/O. Đừng lấy `stdout silence` làm idle timeout khi protocol không hứa sẽ phát heartbeat.

### 16.2. Quy trình timeout hợp lý

```mermaid
flowchart TD
    A["Khởi chạy child và readers"] --> B{"Child hoàn tất trước deadline?"}
    B -->|"Có"| C["Drain kết thúc, lấy exit code"]
    B -->|"Không"| D["Ghi lý do timeout / cancel"]
    D --> E["Yêu cầu dừng nhẹ nếu có thể"]
    E --> F{"Child đã thoát?"}
    F -->|"Có"| G["Chờ readers, cleanup"]
    F -->|"Không, quá grace period"| H["Buộc kết thúc trong phạm vi cho phép"]
    H --> G
    C --> I["Validate output và tạo kết quả"]
    G --> J["Trả timeout/cancel cùng cờ output một phần"]
```

Trong hệ thống cần nhất quán giao dịch, timeout nên còn có **rollback/compensation** phù hợp cho dữ liệu/side effects mà child đã thực hiện. Kill một process không hoàn tác tự động file đã ghi hoặc request đã gửi tới server.

### 16.3. POSIX process group và signal

Một parent trên Unix có thể quản lý process group/session nhằm gửi signal đến nhiều process liên quan. Nhưng điều này đòi hỏi:

- Biết chính xác **process group ID** thuộc quyền sở hữu của lời gọi.
- Không gửi signal tới process group của chính ứng dụng gọi do tạo group sai.
- Giới hạn việc child tự detach/reparent hoặc tạo session mới.
- Chờ và thu thập trạng thái tiến trình được quản lý.
- Xử lý race khi process đã exit trước khi gửi signal.

Không tự dùng `kill -9 -<number>` với PID đọc từ log hoặc input người dùng; đó có thể là **một process group không liên quan**. Dùng API và quyền sở hữu process đã xác minh.

### 16.4. Windows process tree và Job Objects

Windows có cơ chế process termination, console control events và **Job Objects** để quản lý nhóm process với chính sách tài nguyên trong các tình huống hỗ trợ. Cách một runtime như .NET quản lý `Kill(entireProcessTree:true)` phụ thuộc bản/runtime/platform; không đảm bảo mọi process đã detach và mọi descendant được chờ đầy đủ.

Với hệ thống dịch vụ dài hạn, nếu yêu cầu ngăn process con/cháu sống sót sau khi hủy, nên chọn cơ chế quản lý cây process chuyên dụng và kiểm thử trên **Windows/POSIX đích**.

### 16.5. Graced shutdown và forced kill

Một chương trình có thể xử lý tín hiệu đóng mềm để flush log, đóng socket, xóa file tạm hoặc hoàn tất transaction. Khi dừng cưỡng bức, những hành động đó có thể không thực hiện được.

Do đó một chính sách có thể là:

1. Gửi yêu cầu dừng hợp lệ.
2. Chờ một khoảng grace period có giới hạn.
3. Escalate nếu vẫn chưa dừng.
4. Drain những output còn đến, chờ trạng thái kết thúc.
5. Xử lý file/artifact chỉ khi đã kiểm tra tính hoàn chỉnh.

Không được hứa rằng mọi tool phản hồi gracefully với `SIGTERM` hoặc console control event; một số tool bỏ qua, cần tín hiệu/cơ chế riêng.

### 16.6. Child đã exit nhưng stream chưa chắc đã đóng

Nếu child tạo process cháu kế thừa **đầu ghi stdout/stderr**, parent có thể đợi **EOF** trên pipe lâu hơn vòng đời process trực tiếp, vì vẫn còn handle/descriptor đầu ghi mở trong tiến trình cháu.

Trường hợp này khác deadlock vì pipe đầy: parent có thể đọc hết dữ liệu hiện có nhưng không thấy EOF. Khi debug, xem **ai còn giữ đầu ghi**; cách khắc phục cần quản lý việc kế thừa handle, process tree hoặc giới hạn thời gian drain.

### 16.7. Khi parent bị kill trước child

Nếu parent crash hoặc bị kill, child có thể tiếp tục tùy OS, flags và cách group/job được quản lý. Trong hệ thống build/CI, đây là lý do job runner và process supervisor cần có cơ chế dọn process sau khi job kết thúc.

Không tự giả định quan hệ parent/child ở OS có nghĩa “parent chết thì child luôn chết theo”.

## 17. Bảo mật khi gọi chương trình ngoài

Đường gọi executable là một **ranh giới thực thi**: một sai sót trong đường dẫn, arguments, environment, config hoặc log có thể khiến lệnh ngoài ý muốn chạy hoặc làm lộ dữ liệu.

### 17.1. Không ghép untrusted input thành shell command

Mẫu nên tránh:

```python
# Unsafe idea: never build a command this way from user input.
# subprocess.run("report-tool --input " + user_path, shell=True)
```

Ở đây `user_path` có thể chứa dấu quote, operator hoặc command substitution tùy shell. Với executable đáng tin và API process phù hợp:

```python
subprocess.run(
    ["/opt/tools/report-tool", "--input", user_path],
    shell=False,
    check=False,
)
```

Đây chỉ là mẫu gọi nếu path/executable **được xác minh**; không chạy khi tool không tồn tại. Nó giảm rủi ro shell injection vì không tự dựng shell string, nhưng **không tự giải quyết** path traversal, ký tự option như `--help`, hay những hành vi đặc biệt của tool đích. Với path bắt đầu bằng dấu `-`, có thể cần `--` ngăn option parsing nếu executable hỗ trợ.

### 17.2. Executable search và PATH hijacking

Một ứng dụng gọi tên chung `convert-tool` có thể nhận executable **khác bản dự kiến** nếu PATH bị thay hoặc working directory được dùng trong cơ chế tìm lệnh. Khi rủi ro cao:

- Dùng đường dẫn tuyệt đối/đáng tin.
- Pin version hoặc kiểm tra binary/signer/checksum theo chính sách.
- Không tin đường dẫn do user cung cấp mà không xác minh.
- Cấu hình working directory và environment có chủ đích.
- Tránh chạy với đặc quyền cao không cần thiết.

Tên `tool` đúng nhưng binary sai là vấn đề **process selection**, khác với stdout/stderr và lỗi parse output.

### 17.3. Environment có thể chứa bí mật

Child thường nhận một tập environment do parent/launcher xây dựng. Không tự động truyền toàn bộ biến khi child là tool bên ngoài chưa tin cậy, đặc biệt các biến credential, cloud token hoặc private registry URL.

Khi API cho phép, dùng environment tối thiểu cần thiết, tránh logging toàn bộ environment, và quyết định cơ chế secret injection theo chính sách hệ thống.

### 17.4. Arguments cũng có thể lộ

Command-line arguments có thể xuất hiện trong process listing, log, crash report hoặc công cụ giám sát tùy OS/quyền. Không mặc định `--password=secret` an toàn hơn `stdin` hoặc secret store chỉ vì args không nằm trong stdout.

Không in nguyên arguments vào log khi chúng có thể chứa dữ liệu nhạy cảm. Khi ghi diagnostics, giữ tên option và che giá trị.

### 17.5. Log injection và nội dung điều khiển terminal

Child chưa tin cậy có thể in dữ liệu chứa newline, ANSI escape sequences hoặc chuỗi giả dạng thông báo hệ thống. Nếu parent nối raw output thẳng vào log/terminal, người đọc có thể bị nhầm thông báo hoặc terminal bị ảnh hưởng.

Đối với dashboard/logging trung tâm, cân nhắc **escaping các control characters**, giới hạn độ dài dòng, gắn nguồn process và tách dữ liệu khỏi metadata log. Không tự tin chỉ vì text xuất hiện trên stderr nên nó đáng tin.

### 17.6. Chỉ đọc output không có nghĩa lời gọi vô hại

Lệnh `--version` hoặc `--help` thường ít tác dụng phụ, nhưng một executable chưa tin cậy vẫn có thể làm việc tùy ý khi được chạy. Một command gọi tool có khả năng ghi/xóa file, gửi request mạng hay khởi chạy script có thể **tạo tác dụng phụ trước khi exit**.

Khi xây bài kiểm thử, ưu tiên executable/runtime đã xác minh và code child tự kiểm soát. Không chạy tool từ repository lạ với quyền administrator chỉ để xem stderr/exit code.

## 18. Thiết kế kết quả có cấu trúc cho API gọi process

Một hàm `runExternalProcess()` không nên chỉ trả về một chuỗi kết hợp stdout/stderr. Ứng dụng nghiêm túc thường cần biết **cách process kết thúc, thông tin có đầy đủ hay không và nguồn gốc output**.

### 18.1. Mô hình kết quả minh họa

```json
{
  "invocation": {
    "executable": "report-tool",
    "duration_ms": 415
  },
  "termination": {
    "kind": "exited",
    "exit_code": 0
  },
  "stdout": {
    "encoding": "utf-8",
    "data": "{\"rows\":12}",
    "truncated": false
  },
  "stderr": {
    "encoding": "utf-8",
    "data": "notice: cache reused",
    "truncated": false
  }
}
```

Đây là **schema do ứng dụng tự thiết kế**, không phải cấu trúc do OS cấp. Trường duration không chứng minh một deadline tuyệt đối, `encoding` là hợp đồng giải mã được dùng, còn `truncated` thể hiện đã cắt dữ liệu hay chưa.

### 18.2. Trạng thái kết thúc phải là một union có ý nghĩa

Ví dụ có thể phân biệt:

| `termination.kind` | Dữ liệu thường có |
| --- | --- |
| `exited` | exit code, stdout/stderr đã drain |
| `spawn_error` | lỗi khởi chạy, không có exit code child đáng tin |
| `timed_out` | deadline, hành động hủy, output một phần |
| `cancelled` | lý do hủy, hành động cleanup |
| `output_limit_exceeded` | stream vượt quota, bytes giữ lại |
| `io_error` | lỗi đọc/ghi stream, có thể thiếu output |

Không ép một kết quả `spawn_error` thành `exit_code=1` rồi mất thông tin rằng **child chưa được chạy**. Nếu API client chỉ chấp nhận một status code, thêm trường reason riêng.

### 18.3. Parse stdout sau khi kiểm tra trạng thái

Quy trình thường hợp lý:

1. Gọi child với arguments và environment tin cậy.
2. Thu hai stream, áp timeout/size limit.
3. Xác định process kết thúc theo cách nào.
4. Kiểm tra mã thoát theo hợp đồng.
5. Chỉ sau đó parse/validate stdout thành dữ liệu nghiệp vụ, hoặc phân loại nó là partial output.
6. Ghi log stderr đã giới hạn/che dữ liệu nhạy cảm.

Không phải mọi ứng dụng đều phải từ chối stdout khi exit nonzero; một số tool thiết kế **partial data** có ích. Nhưng phải giữ nhãn và hợp đồng, không làm caller hiểu lầm đó là kết quả thành công hoàn chỉnh.

### 18.4. Exit 0 chưa đủ để tin output

Một tool trả 0 nhưng stdout có JSON thiếu trường bắt buộc, sai định dạng số hoặc trùng ID cần thiết vẫn có thể khiến **business operation fail**. Tách hai lớp kiểm tra:

- **Process-level success:** tool kết thúc đúng hợp đồng.
- **Domain-level success:** output đáp ứng schema và quy tắc nghiệp vụ.

Có thể có process-level success nhưng domain-level invalid, và nên báo riêng.

### 18.5. Retry chỉ khi hoạt động idempotent

Một child bị timeout có thể **đã hoàn thành một phần tác vụ** như tạo file hoặc gửi một request. Retry vô điều kiện có thể tạo kết quả trùng lặp.

Trước khi tự động retry:
- Xác định operation idempotent hay có idempotency key.
- Biết cleanup/rollback của lần trước.
- Phân biệt lỗi tạm thời với lỗi input không hợp lệ.
- Có backoff và giới hạn số lần retry.
- Ghi nhận attempt ID và trạng thái các artifact.

Không suy rằng `exit_code != 0` nghĩa là không có tác dụng phụ nào đã xảy ra.

### 18.6. Parent không nên tự đổi stdout thành log trang trí

Nếu stdout chứa JSON máy đọc, một dòng `"Starting..."` do wrapper tự thêm có thể phá parser. Trong hệ thống cần log, đưa thông tin vận hành vào **kênh chẩn đoán riêng** hoặc structured logging collector, giữ stdout đúng schema đã cam kết.

Tương tự, nếu bạn serialize dữ liệu vào file, đừng dùng một cách xuất kiểu bảng console có thể đổi alignment, màu sắc, locale hoặc encoding không dự đoán được.
## 19. Phòng thực hành: chủ động tạo stdout, stderr và exit status

Phần này ưu tiên **Python chuẩn** để người học không phải cài thêm tool hệ thống, sửa PATH hay chạy quyền administrator. Mỗi ví dụ khởi chạy **Python con bằng chính `sys.executable` của parent**, không ghi file và không gọi mạng.

### 19.1. Bài thực hành A — quan sát đủ ba kết quả

```python
import subprocess
import sys

cases = {
    "success": "print('DATA')",
    "warning": (
        "import sys; print('DATA'); "
        "print('NOTICE', file=sys.stderr)"
    ),
    "failure": (
        "import sys; print('PARTIAL'); "
        "print('ERROR', file=sys.stderr); sys.exit(5)"
    ),
    "silent": "import sys; sys.exit(0)",
}

for name, child_code in cases.items():
    result = subprocess.run(
        [sys.executable, "-c", child_code],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("CASE:", name)
    print("  returncode:", result.returncode)
    print("  stdout:", repr(result.stdout))
    print("  stderr:", repr(result.stderr))
```

Hãy tự ghi nhận rằng:

- `success` có stdout và mã 0.
- `warning` có **stderr không rỗng** nhưng vẫn mã 0.
- `failure` có **stdout một phần** và mã 5.
- `silent` có thể không phát byte nhưng vẫn mã 0.

**Kết luận thực hành:** không xây `success = (stderr == "")`, cũng không xây `success = (stdout != "")`.

### 19.2. Bài thực hành B — stderr đủ lớn để lộ lỗi chờ sai

```python
import subprocess
import sys

child_code = (
    "import sys; "
    "sys.stderr.write('E' * 200_000); "
    "sys.stdout.write('DONE\\n')"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    timeout=5,
    check=False,
)

print("exit:", result.returncode)
print("stdout bytes:", len(result.stdout))
print("stderr bytes:", len(result.stderr))
```

Đầu ra stderr khoảng 200.000 bytes là đủ lớn để vượt nhiều cấu hình pipe buffer thông dụng, nhưng ví dụ chỉ dùng cỡ dữ liệu kiểm soát được. `subprocess.run()` có cơ chế thu hai kênh cùng lúc nên **không cần** parent tự gọi `wait()` trước khi đọc stderr.

**Đừng thử sửa ví dụ thành `Popen.wait()` trước khi đọc hai `PIPE`** rồi cho output tăng tùy ý: đó là mô hình deadlock đã giải thích ở phần 3.

### 19.3. Bài thực hành C — timeout khác exit code

```python
import subprocess
import sys

try:
    completed = subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(3)"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=0.2,
    )
    print("exit:", completed.returncode)
except subprocess.TimeoutExpired:
    print("termination kind: timed_out")
```

Từ phía caller, đây là **timeout**, không phải một process exit bình thường mã 1. `run()` quản lý việc kill/wait của process trực tiếp theo ngữ nghĩa API, nhưng không hứa thu gom mọi process cháu nếu code con tự tạo chúng.

### 19.4. Bài thực hành D — không tìm thấy executable

```python
import subprocess
from pathlib import Path

missing = Path.cwd() / "__definitely_missing_executable_42__"

try:
    subprocess.run(
        [str(missing)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=3,
    )
except OSError as exc:
    print("termination kind: spawn_error")
    print("exception type:", type(exc).__name__)
```

Ở đây đường dẫn được chọn để tránh nhầm với một chương trình có thật. Nếu tình cờ ai đó tạo một executable đúng tên trong current directory, test sẽ không còn giả định “missing” hợp lệ; khi kiểm thử tự động, dùng thư mục tạm rỗng do test sở hữu.

### 19.5. Bài thực hành E — phân tích stdout chỉ sau status

```python
import json
import subprocess
import sys

child = (
    "import sys; "
    "print('{\"rows\":12}'); "
    "print('failed after write', file=sys.stderr); "
    "sys.exit(6)"
)
result = subprocess.run(
    [sys.executable, "-c", child],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)

if result.returncode != 0:
    print("failed process; do not accept stdout as a complete result")
else:
    data = json.loads(result.stdout)
    print("rows:", data["rows"])
```

Chuỗi JSON trong stdout **hợp lệ** nhưng do process trả mã 6, caller không coi đó là kết quả hoàn chỉnh. Nếu hợp đồng của tool có partial result, có thể parse riêng ở nhánh lỗi và gắn cờ `partial`.

### 19.6. Bài thực hành F — stdin byte và EOF

```python
import subprocess
import sys

child = (
    "import sys; "
    "payload = sys.stdin.buffer.read(); "
    "print(len(payload))"
)

result = subprocess.run(
    [sys.executable, "-c", child],
    input=b"\x00\x01\xff",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

assert result.returncode == 0
assert result.stdout.strip() == b"3"
print("Sent exactly 3 bytes; child observed EOF")
```

Chương trình con đọc **ba byte tùy ý** và chỉ kết thúc sau khi nhận EOF do API cấp cao gửi. Nếu parent tự mở pipe rồi quên đóng đầu ghi, chương trình đọc `read()` có thể tiếp tục chờ dù đã nhận ba byte.

### 19.7. Bài thực hành G — test matrix cho code sản xuất

| Trường hợp | Output/điều kiện | Kết quả caller cần nhận |
| --- | --- | --- |
| Thành công bình thường | stdout hợp lệ, stderr rỗng, exit 0 | `exited` + code 0 + parse success |
| Cảnh báo | stdout hợp lệ, stderr có text, exit 0 | Không tự fail nếu contract cho phép |
| Thất bại có partial output | stdout một phần, stderr lỗi, code khác 0 | Fail/partial theo hợp đồng |
| Không in gì | cả hai rỗng, exit 0 | Vẫn có thể thành công |
| Không spawn được | executable missing hoặc permission denied | `spawn_error` riêng |
| Output lớn | một hoặc cả hai pipe ghi nhiều | Không deadlock/OOM; quota rõ |
| Timeout | child không thoát đúng hạn | `timed_out`, hủy/cleanup được quản lý |
| Cancellation | user/job hủy chủ động | `cancelled`, không báo thành công |
| Input lớn | parent ghi stdin, child xuất log cùng lúc | Không deadlock; có EOF |
| Encoding lỗi | stdout byte không đúng UTF-8 kỳ vọng | Decode/parse error rõ, không sửa dữ liệu tùy ý |
| JSON sai schema | process code 0 nhưng dữ liệu thiếu key | Domain validation failed |
| Cây process | child tạo descendant giữ pipe | Có deadline/cleanup để không chờ EOF mãi |

Khi chạy kiểm thử, đừng chỉ assert `exit_code == 0`. Cần assert **không bị treo, stream được thu đủ hoặc gắn cờ truncated, không làm lộ secret, file được dọn và lỗi được phân loại đúng**.

### 19.8. Một cách ghi log caller có trách nhiệm

Ví dụ cấu trúc log sau khi đã che dữ liệu nhạy cảm:

```json
{
  "operation_id": "build-42",
  "executable": "compiler",
  "duration_ms": 830,
  "termination_kind": "exited",
  "exit_code": 2,
  "stdout_bytes": 0,
  "stderr_bytes": 845,
  "stdout_truncated": false,
  "stderr_truncated": false
}
```

Đừng log một argument list chứa token hoặc nguyên stderr không được lọc. Các trường byte count và truncation thường giúp điều tra hơn một dòng `failed` chung chung.
## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — Ba thông tin trả về

**Câu hỏi:** Ứng dụng gọi `analyzer`, nhận stdout `{"count":4}`, stderr `warning: optional cache missing` và exit code 0. Có nên coi tác vụ thất bại chỉ vì stderr không rỗng?

**Đáp án:** không. Stderr là **kênh chẩn đoán**, không tự là kết quả thành công/thất bại. Theo hợp đồng thông thường 0 là thành công, nhưng caller còn cần validate JSON/schema. Nếu warning có ý nghĩa nghiệp vụ cần lưu nó riêng, không trộn vào stdout JSON.

### Bài tập B — Stdout không rỗng nhưng code khác 0

Child in `{"count":4}` rồi exit 6. Caller nên xem JSON đó là kết quả hoàn chỉnh?

**Đáp án:** không mặc định. Nếu hợp đồng yêu cầu 0 thì process đã báo thất bại; stdout có thể là **partial result**. Chỉ chấp nhận khi chương trình định nghĩa rõ ý nghĩa partial data và caller xử lý nó với trạng thái riêng.

### Bài tập C — Không có executable

`subprocess.run([...])` báo `FileNotFoundError` trước khi có `CompletedProcess`. Có nên tạo `exit_code=127` để báo cáo?

**Đáp án:** không nên tự gán một mã shell cho **spawn error**. Mã 127 thường gặp trong một số shell khi shell chạy nhưng lệnh bên trong không tìm thấy; gọi executable trực tiếp có thể không tạo process. Biểu diễn `spawn_error` cùng lỗi gốc.

### Bài tập D — Hai pipe cùng được redirect

**Câu hỏi:** vì sao `wait()` trước rồi đọc stdout, sau đó mới đọc stderr có thể deadlock?

**Đáp án:** child có thể bị block khi **stderr pipe đầy**; parent lại đang chờ child exit. Kể cả đọc stdout trước rồi stderr sau vẫn có thể kẹt. Dùng `communicate()` hoặc hai readers đồng thời, rồi mới hoàn tất trạng thái chờ.

### Bài tập E — Một lần write bằng một lần read?

Child gọi `write()` ba lần, mỗi lần 10 byte. Parent có chắc nhận ba `data` events, mỗi event đúng 10 byte?

**Đáp án:** không. Pipe và runtime có thể **gộp/chia chunk** tùy lịch chạy/buffering. Cần parse theo byte count, delimiter/framing do protocol quy định; không dựa vào ranh giới của callback.

### Bài tập F — Thứ tự stdout và stderr

Child ghi `A` vào stdout rồi ghi `B` vào stderr. Parent thấy `B` trước `A`; có chứng minh child thực hiện B trước A?

**Đáp án:** không. Hai stream có buffering/scheduling độc lập. Nếu cần tổng thứ tự, producer phải cung cấp **sequence/timestamp theo quy tắc log** hoặc dùng một kênh sự kiện có cấu trúc.

### Bài tập G — Gộp stderr vào stdout cho JSON

**Câu hỏi:** có nên dùng `2>&1` nếu stdout được một parser JSON đọc?

**Đáp án:** không nên nếu stderr có thể chứa text không phải JSON. Gộp có thể phá schema. Giữ hai stream riêng, hoặc xây một giao thức có cấu trúc và định nghĩa rõ cách phân biệt loại record.

### Bài tập H — UTF-8 text và binary

Chương trình ghi ZIP ra stdout. Parent dùng `text=True` và decode UTF-8 rồi ghi text trở lại file ZIP. Có bảo toàn dữ liệu không?

**Đáp án:** không. Binary có byte không hợp lệ UTF-8 hoặc bị biến đổi khi decode/encode/newline normalization. Dùng **raw byte stream** và copy binary-safe.

### Bài tập I — Chờ newline để đọc một record

Child ghi một JSON object dài không có newline rồi đợi response từ parent. Parent dùng `ReadLine()` và chỉ trả lời sau khi có dòng. Vì sao có thể treo?

**Đáp án:** `ReadLine()` chờ newline hoặc EOF; child chưa gửi newline và đang chờ input. Phải thiết kế giao thức framing, ví dụ newline bắt buộc, length prefix hoặc byte count. Không thể giả định mọi write đều kết thúc bằng newline.

### Bài tập J — `communicate()` có an toàn với output vô hạn?

**Đáp án:** không. Nó giúp tránh một kiểu deadlock khi thu hai pipe, nhưng có thể **tích lũy output trong memory**. Dùng file/streaming có giới hạn và chính sách truncate hoặc fail-fast khi output không giới hạn.
### Bài tập K — Input gửi hết nhưng child không exit

Parent đã ghi hết dữ liệu vào stdin pipe, child đang gọi `stdin.read()` và chưa exit. Điều gì có thể bị bỏ sót?

**Đáp án:** parent chưa **đóng stdin hoặc gửi EOF**. Với API cấp cao có `input/communicate()`, EOF được quản lý; với API thấp, phải đóng đầu ghi sau khi gửi xong theo hợp đồng.

### Bài tập L — Timeout của việc đợi có tự dừng child?

Một ứng dụng .NET hủy token của `WaitForExitAsync(token)` rồi cho rằng process đã bị kill. Kết luận ấy đúng không?

**Đáp án:** không. Cancellation của **thao tác đợi** không nhất thiết là hành động kill process. Caller phải kiểm tra process, chọn cơ chế dừng, chờ cleanup và quan sát reader tasks. Phải trả trạng thái `timed_out`/`cancelled` riêng.

### Bài tập M — `check=True` trong Python

`subprocess.run(..., check=True, capture_output=True)` gặp child trả code 4. Điều gì xảy ra?

**Đáp án:** Python thường ném `subprocess.CalledProcessError`, có `returncode` và có thể chứa stdout/stderr đã thu. Đây là lỗi **child đã chạy nhưng báo nonzero**, khác `OSError` khi spawn. Nếu code 4 là kết quả nghiệp vụ được chấp nhận, dùng `check=False` và xử lý theo hợp đồng.

### Bài tập N — `shell=False` và dấu lớn hơn

Một caller truyền danh sách arguments `["tool", ">", "out.log"]` với `shell=False`. Dấu `>` có tự tạo redirection không?

**Đáp án:** không, khi API gọi executable trực tiếp theo mô hình này, `>` thường chỉ là argument gửi cho tool. Muốn chuyển stdout ra file phải dùng **stdout redirection của process API**. Lưu ý trên Windows `.bat`/`.cmd` có hành vi command processor riêng; không lấy khẳng định này áp mù cho batch.

### Bài tập O — Đường dẫn executable chưa xác minh

Ứng dụng nhận tên `convert-tool` từ PATH bị một process không tin cậy thay đổi. Dù dùng argument list, còn rủi ro nào?

**Đáp án:** có thể chạy **sai executable**. Argument list hạn chế shell injection, nhưng không xác minh identity/cấp quyền của binary. Dùng đường dẫn tin cậy, version/policy phù hợp và kiểm soát PATH/working directory.

### Bài tập P — Node.js `close` và `data`

Vì sao không xem chunk stdout đầu tiên của Node.js `spawn()` là kết quả cuối cùng?

**Đáp án:** `data` chỉ báo **một phần bytes**. Cần xử lý các chunk tiếp theo, stream errors và sự kiện kết thúc `close` để biết các stdio đã đóng, cùng exit code hoặc signal. Nếu output quá lớn, cần quota/backpressure thay vì `Buffer.concat()` vô hạn.

### Bài tập Q — `$LASTEXITCODE` trong PowerShell

Bạn gọi `whoami.exe` rồi một cmdlet PowerShell khác, sau đó đọc `$LASTEXITCODE`. Có chắc giá trị đại diện cho cmdlet gần nhất?

**Đáp án:** không. `$LASTEXITCODE` thường theo dõi status native, không được cập nhật bởi mọi cmdlet. Hãy lưu nó **ngay sau native call**. Nếu call native không spawn được, cần xử lý lỗi riêng chứ không dùng mã cũ.

### Bài tập R — Pipeline Bash và `tee`

Trong `tool | tee result.log`, tool trả mã 6 nhưng `tee` trả 0. Tại sao caller có thể thấy status 0?

**Đáp án:** trong Bash mặc định, status pipeline thường là status của **phần tử cuối**. Có thể bật `pipefail` hoặc lấy `PIPESTATUS` ngay sau pipeline để quan sát thành phần. POSIX `sh` không bảo đảm có `PIPESTATUS` hoặc `pipefail`.

### Bài tập S — File output đã xuất hiện

Một process đang chạy đã tạo file `report.json`. Caller thấy file tồn tại và lập tức tải nó lên server. Có vấn đề gì?

**Đáp án:** file có thể **chưa ghi xong** hoặc chứa partial output dù exit chưa được biết. Cần chờ child, bảo đảm stream/file đã hoàn tất, kiểm tra code và validate schema trước khi công bố; có thể dùng file tạm và đổi tên theo cơ chế được filesystem hỗ trợ.

### Bài tập T — Thiết kế API gọi CLI đáng tin

Hãy nêu ít nhất sáu thông tin/điều kiện nên có trong API gọi process ngoài.

**Đáp án mẫu:** executable path/version; argument list; cwd và environment; policy stdin/EOF; stdout/stderr được tách với encoding và byte count; exit code **hoặc** lỗi spawn/timeout/cancel; output truncated flags; deadline và cleanup; validation của output; log redacted; khả năng retry an toàn. Không bắt buộc một API trả y hệt những field này, nhưng phải **không làm mất các trạng thái có ý nghĩa quan trọng**.

### 20.1. Tự kiểm tra bằng ba khẳng định

Sau khi làm bài tập, tự xác nhận:

1. **Đã thu được stdout/stderr** không có nghĩa child đã exit thành công.
2. **Child đã exit với code 0** không có nghĩa stdout chắc chắn đúng schema hoặc không có tác dụng phụ.
3. **Parent đã hết thời gian chờ** không có nghĩa mọi process con/cháu và file output đã được dọn sạch.

Nắm vững ba khẳng định này giúp tránh phần lớn các lỗi thiết kế process invocation đơn giản.
## 21. Checklist khi một ứng dụng gọi chương trình ngoài

### 21.1. Trước khi khởi chạy

- **Chọn executable:** đường dẫn có đáng tin, đúng phiên bản và không bị PATH/alias/wrapper chuyển sang chương trình khác?
- **Gọi trực tiếp hay shell:** có thật sự cần `cmd /c`, `sh -c` hoặc `pwsh -Command` không?
- **Arguments:** có truyền từng tham số qua argument-list API thay vì nối string từ input chưa tin cậy?
- **Batch trên Windows:** nếu gọi `.bat`/`.cmd`, đã kiểm tra quy tắc command processor/quoting của runtime đích chưa?
- **Working directory:** đã chỉ định đúng cwd thay vì phụ thuộc thư mục IDE/CI đang đứng?
- **Environment:** có gửi đúng biến cần thiết, tránh làm lộ secret và tránh dựa vào profile không được nạp?
- **Quyền thực thi:** child có quyền tối thiểu cần thiết và không chạy elevated chỉ để giải quyết lỗi đường dẫn?
- **Tác dụng phụ:** công cụ có thể tạo file/network request/process cháu ngay cả khi caller chỉ định thu stdout không?

### 21.2. Khi cấu hình stdin/stdout/stderr

- **Stdin:** sẽ inherit TTY, dùng file/pipe, gửi dữ liệu nhỏ, hay đóng/DEVNULL?
- **EOF:** nếu child cần đọc hết stdin, đã có cách đóng đầu ghi sau input?
- **Hai pipe:** stdout/stderr có được **drain đồng thời** khi cả hai redirect?
- **Không deadlock:** có tránh `wait()` trước khi tiêu thụ pipe output?
- **Buffering:** có biết child có thể flush khác nhau giữa terminal và pipe?
- **Output text/binary:** có giữ bytes nếu dữ liệu là binary, không tự decode rồi re-encode?
- **Encoding:** có định nghĩa decoder và chính sách byte invalid cho từng stream?
- **Framing:** có biết output theo line, chunk, JSON/CSV hay length-prefix?
- **Không gộp bừa:** có tránh `2>&1` làm hỏng JSON stdout hoặc mất nguồn gốc diagnostic?
- **Không giả định thứ tự:** có biết hai stream độc lập không tạo một tổng thứ tự đáng tin?

### 21.3. Khi output lớn hoặc chạy lâu

- **Memory:** `communicate()`/`ReadToEndAsync()`/`Buffer.concat()` có thể giữ bao nhiêu bytes?
- **Quota:** có giới hạn riêng stdout/stderr và chính sách rõ khi vượt quota?
- **Truncation:** output bị cắt có được gắn `truncated=true`, không bị coi như kết quả đầy đủ?
- **Backpressure:** stream/queue có chặn hợp lý thay vì tích lũy vô hạn?
- **File output:** có quyền ghi, dung lượng, cleanup, TTL và xử lý file chưa hoàn tất?
- **Timeout:** deadline bắt đầu từ mốc nào; có giới hạn startup, idle và total nếu cần?
- **Cancellation:** hủy `wait` có đi kèm dừng process và cleanup thực sự?
- **Process tree:** child có sinh descendants giữ pipe hoặc tiếp tục làm việc sau timeout không?
- **Graceful stop:** có khoảng dừng mềm rồi escalation phù hợp với OS/process?
- **Reader errors:** có xử lý lỗi của reader task/stream và không bỏ qua data chưa drain?

### 21.4. Khi đánh giá kết quả

- **Spawn hay exit:** đã phân biệt lỗi không tạo được process với child exit nonzero?
- **Exit status:** đã đọc code sau khi process kết thúc và hiểu ý nghĩa riêng của tool?
- **Signal/termination:** có phân biệt signal/terminate với mã exit bình thường khi API cho phép?
- **Không phụ thuộc stderr:** có tránh coi mọi chữ trên stderr là lỗi fatal?
- **Không phụ thuộc stdout:** có tránh coi có output là thành công?
- **Partial result:** có quyết định chính sách cho dữ liệu đã in ra trước nonzero/timeout?
- **Schema:** đã parse/validate stdout theo hợp đồng sau kiểm tra trạng thái?
- **Exit 0 chưa đủ:** có kiểm tra file artifact, data consistency và lỗi nghiệp vụ?
- **Retry:** có xét idempotency/compensation trước khi chạy lại?
- **Log:** có giữ mã thoát, thời gian, byte counts, trạng thái truncated nhưng che secret?

### 21.5. Phân biệt Bash, PowerShell, CMD với API process

| Môi trường | Điểm quan trọng khi thu kết quả |
| --- | --- |
| Python `subprocess.run()` | `CompletedProcess.returncode`, `stdout`/`stderr`, exception timeout/spawn, memory capture |
| Python `Popen` | `communicate()` hoặc readers song song, xử lý EOF và timeout/kill |
| .NET `Process` | `UseShellExecute=false`, redirect streams, hai readers chạy trước `WaitForExitAsync()`, `ExitCode` |
| Node `spawn()` | `data` chunks, `error` và `close`, backpressure, error handling |
| PowerShell `&` | Native `$LASTEXITCODE`, pipeline semantics, lỗi command resolution |
| PowerShell `Start-Process` | `-PassThru`, `-Wait`, `-RedirectStandardOutput` và `-RedirectStandardError` |
| Bash wrapper | `$?` ngay sau lệnh, `PIPESTATUS`/`pipefail` khi dùng Bash pipeline |
| CMD/batch wrapper | `%ERRORLEVEL%`, `exit /b N`, delayed expansion trong block, quoting đúng |
| Windows native executable | Argument parser có thể khác POSIX, batch script cần xem lớp CMD |
| POSIX executable | Phân biệt normal exit với signal và shell-mapped statuses |

**Đừng áp một bảng trạng thái shell lên mọi process API:** ví dụ `$LASTEXITCODE` là cơ chế PowerShell, `CompletedProcess.returncode` là API Python, còn một C API trên POSIX có thể cần giải mã wait status.

### 21.6. Sơ đồ quyết định khi gọi child process

```mermaid
flowchart TD
    A["Ứng dụng cần gọi chương trình ngoài"] --> B{"Executable và args đáng tin?"}
    B -->|"Không"| C["Xác minh binary / hạn chế input"]
    B -->|"Có"| D{"Cần shell syntax?"}
    D -->|"Không"| E["Spawn trực tiếp với argument list"]
    D -->|"Có"| F["Phân tích đúng shell / giới hạn data thành code"]
    E --> G["Cấu hình cwd, env, stdin, stdout, stderr"]
    F --> G
    G --> H{"Output nhỏ và hữu hạn?"}
    H -->|"Có"| I["Capture hai luồng đồng thời"]
    H -->|"Không"| J["Streaming hoặc file + quota/backpressure"]
    I --> K["Wait có deadline + cleanup"]
    J --> K
    K --> L{"Termination kind?"}
    L -->|"spawn/timeout/cancel/I/O error"| M["Trả lỗi riêng + partial metadata"]
    L -->|"exited"| N{"Exit code theo hợp đồng?"}
    N -->|"Không đạt"| M
    N -->|"Đạt"| O["Validate schema / artifact"]
    O --> P{"Domain-level success?"}
    P -->|"Có"| Q["Trả kết quả hoàn chỉnh"]
    P -->|"Không"| M
```

Một ứng dụng có thể cần tiếp nhận **partial result đã được đánh dấu** dù mã exit khác 0; sơ đồ thể hiện đường mặc định bảo thủ và cần được điều chỉnh theo hợp đồng của tool.

### 21.7. Một mẫu hợp đồng cho nhóm phát triển

Khi nhiều người cùng xây wrapper gọi process ngoài, hãy thống nhất:

- **Input:** đường dẫn executable/arguments được validate, working directory, env allowlist, stdin format.
- **Output:** stdout/stderr giữ riêng, encoding/binary policy, max bytes, cờ truncated.
- **Lỗi:** spawn error, nonzero, timeout, cancel, I/O error, schema invalid có trạng thái riêng.
- **Thời gian:** startup/total deadline, grace period, process-tree cleanup theo OS.
- **Bảo mật:** không log secrets, không ghép shell string từ input, file output có quyền và retention.
- **Kiểm thử:** có case lớn ở cả hai stream, không spawn được, stdin chờ EOF, child bị kill, output một phần, stdout sai schema.

**Kết luận:** Khi một ứng dụng gọi chương trình bên ngoài, phải thu **stdout, stderr và mã thoát như ba tín hiệu riêng**, đồng thời quản lý stdin, vòng đời tiến trình và tài nguyên. Stdout có thể là dữ liệu máy, stderr thường là chẩn đoán, còn exit status phản ánh cách process kết thúc theo hợp đồng riêng. Việc redirect cả hai pipe nhưng chỉ đọc một luồng hoặc chờ exit trước khi drain có thể gây deadlock; thu output không giới hạn có thể gây OOM; gộp luồng làm mất nguồn gốc và phá schema. Một lớp process invocation đáng tin cậy cần **argument list, cwd/env rõ, hai reader đồng thời, encoding hoặc bytes đúng, deadline/cleanup, trạng thái phân loại và validation của dữ liệu**. Những nguyên tắc này giúp ứng dụng phối hợp Bash, PowerShell, CMD và các CLI đa nền tảng **an toàn, nhất quán và dễ kiểm tra**.
