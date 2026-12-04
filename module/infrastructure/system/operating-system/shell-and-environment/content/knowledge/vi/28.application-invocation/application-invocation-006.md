# Tránh bế tắc do bộ đệm đầu ra chưa được đọc

> **Chương:** Gọi từ ứng dụng  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và cách ứng dụng gọi chương trình bên ngoài.  
> **Trọng tâm:** Process cha chạy một lệnh bên ngoài bằng pipe cho `stdout`/`stderr` nhưng không đọc kịp. Khi pipe đầy, process con có thể bị chặn ở thao tác `write`; nếu process cha đang `wait` hoặc đang ghi vào `stdin`, toàn hệ thống có thể dừng tiến triển. Bài giải thích nguyên nhân, các mẫu đọc đồng thời và chiến lược timeout, giới hạn dung lượng, cleanup trên nhiều runtime.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **process**, **file descriptor/handle**, **pipe**, **buffer của hệ điều hành**, **buffer của thư viện** và **terminal**.
2. Giải thích vì sao pipe stdout/stderr có **dung lượng hữu hạn**, khiến lời gọi ghi của process con có thể bị chặn khi không còn chỗ.
3. Nhận diện bế tắc do `waitFor()`/`WaitForExit()` xảy ra trước khi cha đọc output, hoặc do đọc stdout và stderr **tuần tự**.
4. Phân biệt **deadlock**, **backpressure bình thường**, **starvation**, **buffering làm output xuất hiện muộn**, **child chạy lâu thật** và **chờ EOF trên stdin**.
5. Chọn API an toàn: Python `subprocess.run`/`communicate()`; Java `ProcessBuilder` kết hợp redirect hoặc drain; Node.js `spawn`; .NET `ProcessStartInfo` với đọc bất đồng bộ.
6. Quản lý stdout, stderr **đồng thời** hoặc hợp nhất có chủ đích; không bỏ quên một stream vì “chỉ dùng stdout”.
7. Đóng stdin để báo EOF khi protocol cần; hiểu cách pipeline hai chiều có thể tạo vòng chờ.
8. Kiểm tra exit code, timeout, cancellation, giới hạn memory, bảo mật output và cleanup các child processes.
9. Tái hiện tình huống treo **an toàn** bằng dữ liệu giả và timeout, không ảnh hưởng tiến trình thật.
10. Đưa ra checklist trước khi tích hợp lệnh ngoài vào CLI, service, CI hoặc ứng dụng có nhiều request đồng thời.

**Phạm vi:** Bài nói về **runtime của chương trình nói chung**, không gắn với duy nhất một ngôn ngữ. Những ví dụ Java, Python, Node.js và .NET là **các cách biểu diễn cùng một bài toán OS pipe**, không phải các cơ chế deadlock khác nhau. Không thực hiện thí nghiệm treo vô hạn trên máy production.

## 2. Bức tranh tổng thể: cha gọi con và các luồng I/O

Một ứng dụng gọi chương trình bên ngoài thường tạo ba kênh tiêu chuẩn:

~~~text
                     Process cha (application)
                   +---------------------------+
  input to child <-| ghi vào stdin của child   |
                   |                           |
  child output  --->| đọc stdout của child      |
  child errors  --->| đọc stderr của child      |
                   | chờ child kết thúc        |
                   +---------------------------+
                           |    |    |
                    stdin  |    |    | stderr
                           v    ^    ^
                   +---------------------------+
                   | Process con (command)     |
                   | đọc stdin                 |
                   | ghi stdout và stderr      |
                   | kết thúc, trả exit code   |
                   +---------------------------+
~~~

Trong thực tế, mỗi kênh có **hai đầu**, có **buffer ở kernel**, có thể được thư viện runtime bọc thành các stream và có lifecycle riêng. Khi cha chuyển hướng output để đọc (capture), stdout/stderr của con không còn tự động được terminal hiển thị; **cha phải tiêu thụ** các byte ấy hoặc chọn redirect đến nơi khác.

### 2.1. stdout, stderr và stdin có vai trò khác nhau

| Stream | Thông thường chạy theo hướng | Dữ liệu ví dụ | Rủi ro khi xử lý sai |
|---|---|---|---|
| stdin (fd 0 trên POSIX) | Cha → con | Văn bản cấu hình, request, binary payload | Con chờ input/EOF; cha chờ con. |
| stdout (fd 1) | Con → cha | Kết quả cần parse, JSON, log | Pipe đầy nếu cha không đọc. |
| stderr (fd 2) | Con → cha | Cảnh báo, progress, diagnostics | Pipe đầy dù cha đã đọc stdout. |

Đừng suy rằng chương trình con **chỉ** ghi stdout. Nhiều công cụ CLI ghi progress hoặc thông báo thông thường ra stderr, và số lượng log có thể tăng nhanh khi gặp lỗi.

### 2.2. Pipe có khả năng chặn ghi

Đơn giản hóa một unidirectional pipe:

~~~text
child write(stdout) -> [ kernel pipe buffer ] -> parent read(stdout)
                         capacity hữu hạn

Khi pipe còn chỗ: child có thể ghi thêm.
Khi pipe đầy: ghi ở chế độ blocking phải chờ reader tạo chỗ.
Khi reader không bao giờ đọc: child có thể bị kẹt tại write.
~~~

Dung lượng pipe thực tế **phụ thuộc hệ điều hành, phiên bản, cờ, runtime và cách tạo pipe**; không dựa vào một con số cố định như “64 KiB trên mọi máy”. Một `write` cũng có thể hoàn thành một phần, trả lỗi hoặc hoạt động nonblocking theo API/cờ. Bài tập trung vào **blocking pipes** do API process thông thường tạo.

### 2.3. Buffer của kernel khác buffer của ứng dụng

**Kernel pipe buffer** là phần giữ byte giữa các tiến trình. Ngoài nó, con có thể dùng `stdio` buffering (C), `print` buffering (Python), `BufferedWriter` (Java), logging queue hoặc thư viện khác.

Vì vậy có hai hiện tượng khác nhau:

- **Output chưa xuất hiện vì con chưa flush**: byte còn trong buffer của **con**, pipe chưa chắc đầy.
- **Con bị chặn vì pipe đầy**: byte đã được con đẩy đến mức kernel không nhận thêm; **cha phải đọc**, đổi redirect hoặc giải quyết consumer bị chậm.

Gắn cờ “unbuffered output” có thể giúp output hiển thị sớm, nhưng **không chữa deadlock do cha không đọc pipe**.

## 3. Vòng chờ cổ điển: wait trước, đọc sau

### 3.1. Một thứ tự trông hợp lý nhưng nguy hiểm

~~~text
Parent:
    start child
    wait for child to exit
    read all stdout
    read all stderr

Child:
    write lots of stdout
    ...
    exit
~~~

Nếu stdout pipe đầy trước khi con có thể `exit`:

~~~text
Parent chờ child thoát
       ^               |
       |               v
Child chờ pipe có chỗ để write
       ^               |
       |               v
Parent chưa đọc pipe vì còn chờ
~~~

Đây là **vòng chờ không tiến triển**. Cha chỉ định đọc sau khi con thoát, nhưng con không thể thoát vì đang chờ cha đọc.

### 3.2. Điều kiện cần để deadlock xảy ra

Không phải cứ gọi `waitFor()` trước khi đọc là **chắc chắn** treo. Nếu lượng output nhỏ hơn dung lượng pipe, hoặc child tự redirect ra file, nó có thể hoàn tất bình thường. Bế tắc phụ thuộc **lượng dữ liệu, cách ghi, trạng thái reader và thời điểm scheduling** — khiến bug rất dễ chỉ xuất hiện trong CI/production với output nhiều hơn.

### 3.3. Một lỗi thiết kế không sửa được bằng cách tăng pipe size

Tăng kích thước pipe nếu OS cho phép chỉ **dịch ngưỡng bắt đầu treo**. Khi dữ liệu đủ lớn, cha vẫn không đọc và vòng chờ vẫn tồn tại. Giải pháp đúng là **đọc khi process còn chạy** hoặc **redirect output đến sink phù hợp**.

### 3.4. Vì sao timeout không tự động giải quyết nguyên nhân?

Timeout giúp hệ thống không chờ vô hạn và cho phép **báo lỗi có kiểm soát**; nó không làm pipe tự có thêm dung lượng. Nếu timeout chỉ làm parent ngừng chờ nhưng **không hủy và reap child**, process con vẫn có thể kẹt, giữ tài nguyên hoặc bị bỏ lại.

Một xử lý timeout đầy đủ cần xem cả: **cancel/kill policy, đóng stream, đợi process kết thúc (reap), và ghi trạng thái thất bại**.

## 4. Bẫy thứ hai: đọc stdout xong mới đọc stderr

### 4.1. Đọc tuần tự có thể tạo vòng chờ mới

Ngay cả khi cha đã quyết định đọc output **trước khi wait**, thứ tự sau vẫn nguy hiểm:

~~~text
Parent:
    start child
    read stdout until EOF
    read stderr until EOF
    wait

Child:
    write a lot to stderr
    write to stdout
    exit
~~~

Khi pipe stderr đầy, child dừng ở thao tác ghi stderr, chưa đến đoạn ghi stdout hay exit. Trong khi đó parent đang đọc stdout **đến EOF**, vốn chỉ đến khi mọi writer của stdout đã đóng; child vẫn sống. Thế là:

~~~text
Parent muốn stdout EOF
           |
           v
Child phải kết thúc/đóng stdout
           |
           v
Child đang bị chặn ghi stderr
           |
           v
Parent phải đọc stderr để giải phóng chỗ
           |
           +---- Parent chưa đọc stderr (còn chờ stdout EOF)
~~~

**Kết luận:** Đọc stdout trước rồi stderr sau **không phải** giải pháp tổng quát. Phải đọc **hai kênh đồng thời** hoặc gộp chúng có chủ đích, hoặc redirect một/both streams khỏi pipe.

### 4.2. Chiều ngược lại cũng có thể kẹt

Đọc stderr đến EOF rồi đọc stdout sau cũng có thể treo nếu stdout đầy trước khi child đóng stderr. Không có quy tắc “stderr thường ít dữ liệu nên an toàn”; khi lỗi xảy ra, stderr có thể cực nhiều.

### 4.3. Lỗi thường không xuất hiện khi test trên máy nhỏ

Nếu chương trình chỉ in vài dòng, cả hai pipe chưa đầy nên mọi thứ tưởng bình thường. Khi CI bật verbose/debug, dữ liệu vượt ngưỡng buffer và treo. Lời khuyên không phải “đợi đến lúc log lớn rồi sửa”, mà là **thiết kế drain từ đầu**.

### 4.4. ReadToEnd cũng có thể block

Một API `ReadToEnd()` chờ **EOF**, không phải “đọc những byte hiện có rồi trả ngay”. Gọi `ReadToEnd(stdout)` trước khi tiêu thụ stderr có thể chờ mãi như trên. Đừng nhầm “đọc liên tục” với “đọc nhiều stream đồng thời”.

## 5. Bẫy thứ ba: stdin và stdout chờ lẫn nhau

### 5.1. Một giao thức tương tác có thể bị tắc hai chiều

Giả sử parent định ghi toàn bộ input rồi mới đọc output:

~~~text
Parent:
    write huge input to child stdin
    close stdin
    read stdout

Child:
    read small input block
    produce a lot of stdout
    read next input block
~~~

Nếu stdout đầy, child dừng ghi stdout nên ngừng đọc stdin. Parent tiếp tục ghi stdin cho đến khi **pipe stdin cũng đầy**, rồi bị chặn. Cả hai đang chờ đối phương tiêu thụ:

~~~text
Parent write(stdin)  -- blocked: child not reading
     ^                                      |
     |                                      v
Child write(stdout) -- blocked: parent not reading
~~~

Giải pháp là **cho input producer và output consumers hoạt động đồng thời**, hoặc dùng API như `communicate` quản lý tất cả pipe, không tự viết giao thức hai chiều sai thứ tự.

### 5.2. Không đóng stdin có thể khiến child chờ EOF

Một số chương trình đọc cho tới **end-of-file** trước khi tính kết quả, ví dụ bộ lọc text chạy ở chế độ lấy toàn input. Nếu parent mở stdin pipe nhưng không bao giờ **đóng writer** sau khi gửi xong, child có thể chờ mãi:

~~~text
Parent: gửi "hello" rồi wait
Child:  read(...) chờ thêm input hoặc EOF
Parent: chưa close stdin
~~~

Đây có thể là **chờ do protocol/EOF**, không cần stdout đầy. Khi thiết kế API, cần định nghĩa thông điệp kết thúc bằng **EOF**, newline, độ dài payload hay một ký hiệu riêng.

### 5.3. EOF khác newline

Gửi `\n` có thể giúp chương trình đọc theo dòng xử lý một request, nhưng **không** thay thế EOF đối với chương trình đọc tới hết stream. Ngược lại, đóng stdin quá sớm có thể khiến một chương trình cần nhiều request không còn nhận thêm dữ liệu.

### 5.4. Half-close có ý nghĩa trong giao thức phù hợp

Với pipe stdin của process, việc **đóng đầu ghi** cho con biết không còn input. Không nhất thiết phải đóng các đầu đọc stdout/stderr ngay lúc đó: parent thường cần **tiếp tục đọc output** cho đến khi child hoàn tất.

Trình tự phổ biến:

~~~text
1. Start process.
2. Start draining stdout/stderr.
3. Feed stdin (if needed).
4. Close stdin once finished, signaling EOF.
5. Await process completion and drain completion.
6. Evaluate exit status; release handles.
~~~

Nếu child có thể ghi rất nhiều output **trước** khi nhận thêm input, cần bảo đảm bước 2 diễn ra trước hoặc đồng thời với bước 3.

## 6. Deadlock, starvation, buffering và timeout: đừng chẩn đoán nhầm

| Triệu chứng | Bản chất có thể | Dấu hiệu phân biệt | Hướng xử lý |
|---|---|---|---|
| Child không thoát, stdout pipe đầy | Circular wait vì parent chờ exit | Parent đang wait; child blocked write | Drain output trong khi chạy. |
| Parent đọc stdout chờ EOF, stderr đầy | Circular wait giữa hai stream | Một reader hoạt động, stream kia không đọc | Drain concurrent hoặc merge/redirect. |
| Parent đang write stdin, child đang write stdout | Circular wait hai chiều | Cả hai write bị chặn | Đọc/ghi đồng thời hoặc `communicate`. |
| Child chờ đọc input | Protocol thiếu EOF/delimiter | Con blocked read, parent chưa close | Kết thúc input đúng giao thức. |
| Output tới rất muộn nhưng child vẫn chạy | Buffer trong child chưa flush | Khi con exit hoặc flush mới thấy | Điều chỉnh flushing, `-u` nếu tool hỗ trợ. |
| Con xử lý dữ liệu lớn và vẫn tiến triển | Thao tác lâu thật | CPU/I/O progress tăng; output chưa phải căn cứ duy nhất | Timeout phù hợp và progress/metrics. |
| Parent không tiêu thụ kịp stream | Backpressure bình thường | Producer chậm lại nhưng consumer vẫn đọc | Điều tiết tốc độ; bounded queues. |
| Process con bị treo vì lock/network riêng | Không nhất thiết liên quan pipe | Thread dump / trạng thái system call khác | Debug đúng resource và timeout. |

**Deadlock** có nghĩa không tiến triển vì các bên chờ lẫn nhau; **backpressure** là cơ chế điều tiết hợp lệ khi consumer chậm nhưng vẫn tiêu thụ. Khi hệ thống đứng, phải điều tra cả hai chứ không dán nhãn “deadlock” dựa chỉ vào thời gian chờ.

### 6.1. Một timeout không cho biết nguyên nhân

Timeout sau 30 giây có thể do pipe đầy, network chậm, lock, child cần input, hoặc tool không có trên PATH. Khi báo lỗi cần đính kèm **lệnh đã được chuẩn hóa/an toàn**, thời hạn, trạng thái process, stdout/stderr được thu thập **giới hạn**, và nguyên nhân có thể kiểm chứng, tránh in raw secrets.

### 6.2. Vì sao ít output không bảo đảm an toàn?

Không phải mọi output đều là dòng text. Một chương trình có thể ghi dữ liệu nhị phân, image, archive hoặc protobuf theo từng block. Chỉ một lần ghi lớn có thể vượt pipe capacity. Thiết kế phải an toàn với **output không biết trước kích thước**.

### 6.3. Khi child spawn grandchildren

Nếu process con tạo process cháu vẫn giữ **đầu ghi stdout/stderr pipe** mở, parent có thể không thấy EOF ngay cả khi direct child đã exit. Điều này không phải lúc nào cũng là deadlock: writer còn sống sẽ khiến read-to-EOF tiếp tục chờ. Cần quản lý **process tree, handle inheritance** và đóng những handles không cần thiết.

## 7. Chọn mô hình I/O trước khi gọi process

| Nhu cầu | Mẫu thường phù hợp | Điều cần lưu ý |
|---|---|---|
| Muốn output hiện trực tiếp trên terminal | Inherit stdout/stderr, không tạo pipes capture | Log có thể hiển thị, không có dữ liệu để parse. |
| Chỉ quan tâm exit code | Inherit/redirect stdout+stderr tới sink | Đừng tạo PIPE rồi bỏ quên. |
| Output nhỏ, biết trước giới hạn | Capture stdout+stderr đồng thời | Kiểm soát memory/timeout. |
| Output lớn cần parse từng phần | Streaming consumers cho cả stdout/stderr | Chống queue/memory phình to, có backpressure. |
| Cần ghi file log lớn | Redirect trực tiếp tới file được phép | Quy tắc overwrite/append/quota/cleanup. |
| Muốn một kênh log duy nhất | Gộp stderr vào stdout khi API cho phép | Mất khả năng phân biệt hai stream và một phần ngữ nghĩa. |
| Giao thức có stdin lớn | Feed stdin và drain output đồng thời | Đóng stdin/half-close đúng lúc. |
| Gọi tool không tin cậy | Sandbox, timeout, bounded capture, quyền tối thiểu | Không tự chạy shell với chuỗi không tin cậy. |

### 7.1. “Consume output” không đồng nghĩa “giữ hết trong RAM”

Reader có thể tiêu thụ output bằng cách ghi file, gửi logger với backpressure, parse stream theo chunks, hoặc **bỏ dữ liệu có chủ đích** sau khi kiểm tra không cần giữ. Một parent gọi `ReadToEndAsync()` và giữ chuỗi 10 GB tuy tránh pipe deadlock nhưng có thể gây **out-of-memory**.

### 7.2. Tránh dùng global shared buffer không giới hạn

Đọc đồng thời có thể đẩy dữ liệu vào một `List`, queue hoặc `StringBuilder` không giới hạn. Nếu consumer chậm, queue có thể phình to dù pipe được drain đúng cách. Thiết kế production nên xác định:

- Giới hạn byte/bản ghi của output được lưu.
- Hành vi khi vượt giới hạn: cancel child, spill-to-disk, sample hoặc truncate có ghi dấu.
- Chính sách dữ liệu binary/UTF-8 text và decoder khi gặp partial multibyte sequence.
- Xử lý log chứa secret/ANSI control characters.

### 7.3. Đọc cả hai stream có thể bị đánh đổi thứ tự

Khi đọc stdout và stderr từ **hai pipe khác nhau** bằng hai thread/task, không có một timestamp hoặc thứ tự tuyệt đối được bảo đảm cho các byte phát ra giữa hai stream. Nếu gộp stderr vào stdout ở tầng OS trước khi đọc, bạn có một kênh chung nhưng vẫn cần hiểu buffering của child và vấn đề phân biệt nguồn. Đừng hứa “giữ nguyên thứ tự stdout/stderr” khi đã capture riêng rồi ghép hai mảng sau đó.

## 8. Java ProcessBuilder: sai khi waitFor trước khi đọc

### 8.1. Mẫu không an toàn: child có thể ghi nhiều output

~~~java
// CHỈ LÀ MẪU SAI: không chạy nếu lệnh con ghi nhiều output.
Process process = new ProcessBuilder("some-command", "--verbose").start();

int exitCode = process.waitFor();         // Có thể kẹt ở đây.
byte[] out = process.getInputStream().readAllBytes();
byte[] err = process.getErrorStream().readAllBytes();
~~~

`waitFor()` chờ process kết thúc, nhưng child có thể **không kết thúc được** vì stdout hoặc stderr pipe đầy. Việc gọi `readAllBytes()` **sau** `waitFor()` không giúp gì cho child đang bị chặn.

Đừng suy rằng `getInputStream()` là stdin của child. Từ góc nhìn **parent**, `getInputStream()` là stream để **đọc stdout của child**; `getOutputStream()` là stream để **ghi stdin của child**.

### 8.2. Mẫu sai thứ hai: drain stdout rồi mới drain stderr

~~~java
// CHỈ LÀ MẪU SAI nếu stderr có thể nhiều:
Process process = new ProcessBuilder("some-command").start();

byte[] out = process.getInputStream().readAllBytes(); // Chờ stdout EOF.
byte[] err = process.getErrorStream().readAllBytes(); // Chưa đọc stderr.
int exitCode = process.waitFor();
~~~

Nếu child viết rất nhiều vào stderr, nó có thể kẹt trước khi đóng stdout, và `readAllBytes(stdout)` sẽ chờ mãi. **Thứ tự hai stream không giải quyết được bằng cách đổi chỗ cho nhau.**

### 8.3. Nếu chỉ cần hiển thị: inheritIO

~~~java
Process process = new ProcessBuilder("java", "-version")
        .inheritIO()
        .start();

int exitCode = process.waitFor();
System.out.println("exit=" + exitCode);
~~~

`inheritIO()` nối các standard streams của child với streams tương ứng của process cha, tránh tạo các pipe capture stdout/stderr mà Java code cần drain. Ví dụ gọi `java -version` trong môi trường đã cài Java, không có thao tác phá hoại.

**Cẩn trọng:** Nếu parent stdout/stderr chính nó cũng là pipe mà supervisor **không đọc**, backpressure chỉ được chuyển lên tầng cao hơn. Inherit không phải lời hứa “không bao giờ có pipe”; nó chỉ tránh quên drain những pipes do lời gọi này tạo.

### 8.4. Có thể redirect riêng từng stream

~~~java
ProcessBuilder pb = new ProcessBuilder("java", "-version");
pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
pb.redirectError(ProcessBuilder.Redirect.INHERIT);

Process process = pb.start();
int exit = process.waitFor();
~~~

`Redirect.DISCARD` (Java 9+) vứt stdout; stderr được hiển thị theo parent stderr. Chỉ vứt dữ liệu khi nó **không cần cho kiểm chứng**. Một process có thể trả exit code 0 nhưng không tạo kết quả như kỳ vọng; ứng dụng cần tự kiểm tra hậu điều kiện.

### 8.5. Các mode của ProcessBuilder

| Cơ chế | Ý nghĩa | Rủi ro/đánh đổi |
|---|---|---|
| `Redirect.PIPE` (mặc định) | Java parent có stream đọc/ghi | **Phải** tiêu thụ output và quản lý stdin. |
| `Redirect.INHERIT` | Dùng stream của parent | Parent/supervisor phải xử lý I/O của mình. |
| `Redirect.DISCARD` | Không giữ output | Mất log/result nếu không được phép bỏ. |
| `redirectOutput(file)` | Output đi thẳng vào file | Cần quản lý đường dẫn, permission, quota, overwrite. |
| `redirectError(file)` | Stderr đi thẳng vào file | Không được ghi đè file log quan trọng vô tình. |
| `redirectErrorStream(true)` | Merge stderr vào stdout | Chỉ còn một stream đọc; mất phân tách. |

### 8.6. Merge stderr vào stdout khi không cần phân biệt

Ví dụ Java 11+:

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

class OneMergedStream {
    public static void main(String[] args) throws Exception {
        ProcessBuilder pb = new ProcessBuilder("java", "-version");
        pb.redirectErrorStream(true);
        Process child = pb.start();

        // Không truyền input; báo EOF nếu child cần đọc stdin.
        child.getOutputStream().close();

        // Đọc ngay khi child còn chạy, trước waitFor.
        try (InputStream merged = child.getInputStream()) {
            merged.transferTo(System.out);
        }

        int exit = child.waitFor();
        System.out.println("exit=" + exit);
    }
}
~~~

Vì `redirectErrorStream(true)` được thiết lập **trước `start()`**, hai stream được gộp. `getErrorStream()` của child không còn là nguồn stderr độc lập có dữ liệu hữu ích để đọc.

**Giới hạn:** Merged stream có thể là binary hoặc lớn vô hạn; `transferTo(System.out)` truyền nguyên bytes nhưng nếu **parent stdout bị chặn**, vấn đề tiêu thụ chậm vẫn tồn tại ở downstream. Nếu cần parse stderr riêng, không merge.

### 8.7. Đừng làm sai thứ tự setup và start

~~~java
ProcessBuilder pb = new ProcessBuilder("java", "-version");
pb.redirectErrorStream(true);  // Trước start.
Process child = pb.start();
~~~

Cấu hình `ProcessBuilder` sau khi `start()` **không tái nối các pipe của process đã tạo**. Tương tự, gọi `pb.directory(...)` sau startup không làm đổi CWD của child đang chạy.

## 9. Java: drain stdout và stderr bằng hai luồng đồng thời

Khi cần **giữ riêng stdout/stderr**, đặt reader chạy song song trước khi chờ child. Ví dụ Java 11+ dưới đây chỉ đếm số byte, không giữ log lớn trong RAM:

~~~java
import java.io.InputStream;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class DrainBothStreams {
    static long drain(InputStream in) throws Exception {
        byte[] buffer = new byte[8192];
        long count = 0;
        try (InputStream stream = in) {
            int n;
            while ((n = stream.read(buffer)) != -1) {
                count += n;
            }
        }
        return count;
    }

    public static void main(String[] args) throws Exception {
        Process process = new ProcessBuilder("java", "-version").start();
        process.getOutputStream().close();

        ExecutorService readers = Executors.newFixedThreadPool(2);
        Future<Long> stdout = readers.submit(
            () -> drain(process.getInputStream())
        );
        Future<Long> stderr = readers.submit(
            () -> drain(process.getErrorStream())
        );

        try {
            if (!process.waitFor(10, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
                throw new IllegalStateException("child timed out");
            }

            // Hai reader đã chạy trong lúc child ghi dữ liệu.
            System.out.println("stdout-bytes=" + stdout.get());
            System.out.println("stderr-bytes=" + stderr.get());
            System.out.println("exit=" + process.exitValue());
        } finally {
            readers.shutdownNow();
        }
    }
}
~~~

Đoạn này có hai readers độc lập ngay khi process được start và một timeout **cho process**. Nó mô tả mẫu cơ bản; mã production cần thêm **deadline cho futures**, đóng streams khi timeout, xử lý lỗi thread, quản lý **descendant processes**, và giới hạn số process/readers đồng thời.

### 9.1. Vì sao đọc sang bộ đếm byte vẫn có ích?

Khi mục tiêu chỉ là **không làm child bị chặn**, reader có thể tiêu thụ byte rồi đếm; không nhất thiết giữ toàn bộ dữ liệu. Trong thực tế stderr thường cần lưu một đoạn ngắn để chẩn đoán, còn stdout có thể được parse từng record và chuyển đến consumer.

### 9.2. Những nguy cơ khác của mô hình hai threads

- Khởi chạy hàng nghìn process cùng lúc có thể tạo **hàng nghìn threads**, làm cạn tài nguyên.
- Reader thread có thể bị chặn vì downstream (logger/network) quá chậm.
- `Future.get()` vẫn có thể đợi vô hạn nếu **process cháu giữ pipe writer** sau khi child chính đã kết thúc.
- Nếu callback reader ném exception, cần phát hiện và xử lý, không âm thầm coi stdout bị rỗng là thành công.
- Nếu output là UTF-8, mỗi lần `read()` không bảo đảm kết thúc đúng ranh giới code point; decoder phải xử lý chunk boundaries.

### 9.3. Mẫu thay thế: chuyển thẳng cả hai stream ra file

Nếu công cụ sinh nhiều output và cần lưu log, có thể redirect **trước khi start**:

~~~java
// Chỉ là mẫu cấu hình; tạo các path mới trong workspace được phép.
ProcessBuilder pb = new ProcessBuilder("some-command", "--verbose");
pb.redirectOutput(stdoutLogFile);
pb.redirectError(stderrLogFile);
Process child = pb.start();
int code = child.waitFor();
~~~

Ở đây `stdoutLogFile`/`stderrLogFile` là các `java.io.File` được tạo trước trong code thực. Không giả định file tồn tại hay được ghi đè an toàn. OS/file descriptors vẫn có thể bị chặn do ổ đĩa đầy/chậm, nhưng không còn vòng chờ do Java parent bỏ quên **pipe capture**.

## 10. Python subprocess: vì sao communicate() an toàn hơn wait()

### 10.1. Mẫu sai: wait trước khi đọc PIPE

~~~python
import subprocess
import sys

# MINH HỌA SAI; đừng chạy biến thể không có timeout.
process = subprocess.Popen(
    [sys.executable, "-c",
     "import sys; sys.stdout.buffer.write(b'X' * 1000000)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
process.wait()                  # Có thể chờ vô hạn vì stdout đầy.
output = process.stdout.read()  # Chưa bao giờ tới dòng này.
~~~

Tài liệu Python cảnh báo `Popen.wait()` với `stdout=PIPE` hoặc `stderr=PIPE` có thể deadlock nếu child tạo đủ output. Lỗi nằm ở **ghép wait với pipes mà không drain**.

### 10.2. API thích hợp cho lệnh ngắn: subprocess.run

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; sys.stdout.write('ok\\n'); sys.stderr.write('note\\n')",
    ],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)

print("stdout:", result.stdout.strip())
print("stderr:", result.stderr.strip())
print("exit:", result.returncode)
~~~

Kết quả:

~~~text
stdout: ok
stderr: note
exit: 0
~~~

`subprocess.run` quản lý trao đổi I/O và chờ process hoàn tất. Với `capture_output=True`, stdout và stderr đều được thu thập. `timeout` giới hạn thời gian xử lý sau khi có thể tạo process (trên một số nền tảng việc tạo process ban đầu không bị ngắt tức thời).

### 10.3. check=True không thay cho việc drain

~~~python
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    capture_output=True,
    text=True,
    timeout=5,
    check=False,
)
print(result.returncode)  # 7
~~~

Nếu dùng `check=True`, `run` sẽ ném `subprocess.CalledProcessError` khi exit code khác 0. Việc phân loại mã trả về là bước **sau** bài toán tiêu thụ output đúng cách.

### 10.4. capture_output giữ toàn bộ dữ liệu trong RAM

`run(capture_output=True)` không phù hợp với command có thể xuất gigabyte hoặc output không giới hạn. Nó giải quyết bài toán đọc pipe, nhưng có thể làm **parent hết memory**. Với output lớn, chọn file redirect hoặc streaming consumers với giới hạn.

### 10.5. Khi chỉ cần exit code: không tạo capture PIPE

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('visible through parent stdout')"],
    stdin=subprocess.DEVNULL,
    stdout=None,              # Inherit stdout.
    stderr=None,              # Inherit stderr.
    timeout=5,
    check=False,
)
print("exit:", result.returncode)
~~~

Với `stdout=None` và `stderr=None`, con dùng các stream chuẩn của parent. Nếu **không cần hiển thị**, dùng `stdout=subprocess.DEVNULL` và `stderr=subprocess.DEVNULL` có chủ đích. Lưu ý một supervisor có thể vẫn chặn stdout của chính parent.

## 11. Python Popen.communicate: stdin, stdout và stderr cùng một giao dịch

### 11.1. communicate quản lý input và hai output pipes

~~~python
import subprocess
import sys

child_code = (
    "import sys; "
    "data = sys.stdin.read(); "
    "sys.stderr.write('received\\n'); "
    "sys.stdout.write(data.upper())"
)

process = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

try:
    out, err = process.communicate(input="xin chao\n", timeout=5)
except subprocess.TimeoutExpired:
    process.kill()              # Chỉ hủy child do lab tạo.
    out, err = process.communicate()
    raise

print("stdout:", out.strip())
print("stderr:", err.strip())
print("exit:", process.returncode)
~~~

Kết quả:

~~~text
stdout: XIN CHAO
stderr: received
exit: 0
~~~

`communicate()` ghi input, đọc stdout và stderr, đóng input đúng lúc và đợi process kết thúc. Nó được tài liệu Python khuyến nghị hơn tự gọi `stdin.write()`, `stdout.read()`, `stderr.read()` tuần tự.

### 11.2. TimeoutExpired không có nghĩa child đã được hủy

Với `Popen.communicate(timeout=...)`, khi hết giờ Python **không tự hủy child**. Caller cần policy `kill` hoặc `terminate` và sau đó `communicate()` lần nữa để hoàn tất thu hồi output/process. Nếu con tạo process cháu, có thể cần process-group/job-object cancellation thích hợp OS; không tự kill process khác không thuộc phạm vi.

### 11.3. Không dùng communicate làm giao thức nhiều request

`communicate(input=...)` được thiết kế đưa input rồi hoàn tất; không dùng để trao đổi nhiều lượt đợi prompt rồi trả lời như socket song công. Với giao thức interactive, cần event loop/threads, framing (newline/length/EOF), timeout và concurrent drains.

### 11.4. Đừng ghi stdin khối lớn trước communicate

~~~python
# Mẫu SAI nếu input lớn và child cũng ghi output:
# process.stdin.write(huge_input)
# process.stdin.flush()
# out, err = process.communicate()
~~~

`write` có thể block trước khi `communicate` có cơ hội drain output. Với input hữu hạn, truyền qua `communicate(input=payload)`.

### 11.5. Text decoding và dữ liệu binary

Với `text=True` và `encoding="utf-8"`, Python giải mã stdout/stderr bytes thành string. Nếu tool phát bytes theo code page khác, có thể xảy ra `UnicodeDecodeError` hoặc văn bản bị sai. Đây không phải deadlock; nếu cần raw data, giữ chế độ binary và decode theo hợp đồng tool.

### 11.6. Merge hai stream khi không cần phân biệt

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print('data'); print('warning', file=sys.stderr)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    timeout=5,
)
print(result.stdout)
~~~

Output là **một stream** gồm kết quả và diagnostics; thứ tự cụ thể phụ thuộc buffering/scheduling bên child. `result.stderr` không có dữ liệu riêng hữu ích khi đã merge.

### 11.7. Chỉ cần đóng stdin đúng lúc nếu con chờ EOF

Nếu tool không cần input, `stdin=subprocess.DEVNULL` cho nó nhận EOF. Nếu tool cần input, dùng `communicate(input=...)`; nếu là giao thức request/response lâu dài thì có cơ chế gửi và dừng theo protocol. Không dùng một newline để giả lập EOF nếu công cụ đọc đến hết stream.

### 11.8. Binary output lớn và file redirect

~~~python
import subprocess
import sys

# Chỉ là ví dụ trong thư mục lab mới và file đích chưa tồn tại.
# Không chạy trên đường dẫn quan trọng.
with open("lab_stdout.bin", "xb") as output_file:
    result = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.stdout.buffer.write(b'example-data')"],
        stdout=output_file,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        timeout=5,
        check=False,
    )
~~~

`"xb"` tạo file mới theo binary exclusive mode, tránh vô tình ghi đè. Với output lớn, redirect trực tiếp giúp không giữ toàn bộ ở RAM. Trong code thật, phải xem cả quota/disk full và chính sách bảo quản logs; stdout không được đọc vào biến Python nên không tạo pipe capture bị bỏ quên.

## 12. Node.js child_process: spawn và hai readable streams

### 12.1. spawn tạo streams, nhưng phải đăng ký consumer

`child_process.spawn()` trả một `ChildProcess`. Theo cấu hình `stdio`, stdout/stderr có thể là Node readable streams nối với pipes. Nếu không có reader cho `child.stdout` hay `child.stderr`, process con có thể bị chặn ở thao tác ghi.

~~~javascript
const { spawn } = require("node:child_process");

const source = [
  "process.stdout.write('out\\n');",
  "process.stderr.write('err\\n');"
].join("");

const child = spawn(process.execPath, ["-e", source], {
  stdio: ["ignore", "pipe", "pipe"],
  shell: false
});

child.stdout.on("data", chunk => {
  process.stdout.write("stdout-bytes=" + chunk.length + "\n");
});
child.stderr.on("data", chunk => {
  process.stdout.write("stderr-bytes=" + chunk.length + "\n");
});
child.on("error", err => {
  process.stderr.write("spawn failed: " + err.message + "\n");
});
child.on("close", (code, signal) => {
  process.stdout.write("exit-code=" + code + ", signal=" + signal + "\n");
});
~~~

Một `data` event có thể chứa một phần hoặc nhiều lần ghi của child. **Chunk boundary không phải message boundary**; đừng coi mỗi event là một dòng. Khi decode UTF-8 qua nhiều chunks, phải dùng decoder streaming để giữ các ký tự nhiều byte bị cắt giữa chunks.

### 12.2. close và exit không đồng nghĩa

Node `exit` event cho biết process đã kết thúc; `close` xuất hiện sau khi các stdio streams liên quan đã đóng. Dùng `close` khi cần biết lifecycle stream hoàn tất; nếu spawn thất bại, `error` có thể xảy ra rồi vẫn có `close`. Promise wrapper phải tránh báo kết quả hai lần.

### 12.3. Không cần capture: inherit

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn(process.execPath, ["-e", "console.log('hello')"], {
  stdio: "inherit",
  shell: false
});
~~~

`stdio: "inherit"` nối output vào parent. Nếu parent cũng đang ghi ra pipe CI không được đọc, backpressure vẫn có thể xuất hiện ở **tầng phía trên**.

### 12.4. exec, execFile và maxBuffer

`child_process.exec()` hoặc `execFile()` ở chế độ callback thường **gom output trong memory**. `maxBuffer` đặt ngưỡng, và khi vượt có thể làm hủy child kèm lỗi. Với output liên tục/lớn, dùng `spawn` và consumer streaming.

`exec()` còn chạy thông qua shell, dễ bị command injection nếu ghép input không tin cậy. Không cần shell syntax thì dùng `spawn(executable, args, {shell: false})` với argv riêng.

### 12.5. Backpressure tại downstream

Nếu reader `data` ghi vào logger/network chậm, queue của Node cũng có thể lớn không giới hạn. Dùng `stream.pipeline()` hoặc cơ chế `pause()`, `resume()` và `drain` đúng hợp đồng stream. Đừng chuyển pipe deadlock thành memory exhaustion.

### 12.6. Kết thúc stdin đúng protocol

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, [
  "-e",
  "process.stdin.on('data', c => process.stdout.write(c));"
], { stdio: ["pipe", "pipe", "pipe"] });

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));
child.stdin.end("hello\n");  // Gửi input rồi EOF.
~~~

Readers được đăng ký trước khi parent gửi input. Với input lớn, `child.stdin.write()` có thể trả `false`: cần đợi `drain` hoặc dùng pipeline, không viết vòng lặp bất chấp backpressure.

### 12.7. Buffering của child là chuyện riêng

Nếu child dùng line/chunk buffering, Node không thể ép child flush chỉ bằng cách lắng nghe `data`. Một số chương trình có tùy chọn unbuffered output (ví dụ Python `-u`), nhưng nó **không thay thế việc drain pipes**.

## 13. .NET Process: redirect hai stream và đọc bất đồng bộ

### 13.1. Mẫu sai trong C#

~~~csharp
// Mẫu SAI khi child ghi nhiều output.
using var process = new System.Diagnostics.Process();
process.StartInfo.FileName = "some-command";
process.StartInfo.UseShellExecute = false;
process.StartInfo.RedirectStandardOutput = true;
process.StartInfo.RedirectStandardError = true;

process.Start();
process.WaitForExit();  // Child có thể bị chặn do pipe đầy.
string stdout = process.StandardOutput.ReadToEnd();
string stderr = process.StandardError.ReadToEnd();
~~~

Tài liệu .NET cũng cảnh báo mối quan hệ giữa redirected streams, `ReadToEnd()` và `WaitForExit()`. Không để child phải chờ pipe trống trong khi parent đang chờ child.

### 13.2. Mẫu .NET 6+: đọc hai stream khi child còn chạy

~~~csharp
using System;
using System.Diagnostics;
using System.Threading.Tasks;

var startInfo = new ProcessStartInfo
{
    FileName = "dotnet",
    UseShellExecute = false,
    RedirectStandardInput = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    CreateNoWindow = true
};
startInfo.ArgumentList.Add("--info");

using var process = new Process { StartInfo = startInfo };
if (!process.Start()) throw new InvalidOperationException("Start failed");

Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = process.StandardError.ReadToEndAsync();

await process.WaitForExitAsync();

string stdout = await stdoutTask;
string stderr = await stderrTask;
Console.WriteLine($"exit={process.ExitCode}");
Console.WriteLine($"stdout-chars={stdout.Length}");
Console.WriteLine($"stderr-chars={stderr.Length}");
~~~

Hai `ReadToEndAsync()` được gọi **trước** `WaitForExitAsync()` nên stdout và stderr được drain đồng thời. Ví dụ yêu cầu .NET SDK/runtime cung cấp `dotnet --info`; không sửa dữ liệu.

**Giới hạn:** `ReadToEndAsync()` vẫn giữ toàn bộ output trong strings. `WaitForExitAsync()` ở đoạn trên chưa có timeout; production cần timeout/cancellation, memory bound và chính sách dừng child.

### 13.3. Đọc cả hai stream nhưng quên chờ reader là chưa đủ

Nếu parent không `await` các reader tasks, có thể bỏ sót lỗi reader hoặc trả kết quả trước khi output được xử lý hết. Thường cần hoàn thành **cả hai reader** và kiểm tra process status trước khi công bố thành công.

### 13.4. Mẫu line-oriented: BeginOutputReadLine / BeginErrorReadLine

Ở .NET Framework và .NET hiện đại có thể gắn handlers `OutputDataReceived` và `ErrorDataReceived` rồi gọi `BeginOutputReadLine()` và `BeginErrorReadLine()` trước khi `WaitForExit()`. Các callbacks phải thread-safe và không block dài.

Đây là giải pháp **theo dòng**, không phù hợp với binary output, một dòng cực dài hoặc giao thức không có newline. Chọn byte-oriented stream readers nếu cần giữ đúng dữ liệu.

### 13.5. UseShellExecute phải là false

Muốn redirect stdout/stderr qua `ProcessStartInfo` thì đặt `UseShellExecute = false`. Nếu bật `UseShellExecute` đồng thời redirect, chương trình có thể gặp lỗi cấu hình ngay lúc start — **khác với pipe deadlock**.

### 13.6. Timeout trong .NET 6+

~~~csharp
using System;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;

using var process = new Process();
process.StartInfo = new ProcessStartInfo("dotnet")
{
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
process.StartInfo.ArgumentList.Add("--info");

process.Start();
Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = process.StandardError.ReadToEndAsync();

using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
try
{
    await process.WaitForExitAsync(cts.Token);
}
catch (OperationCanceledException) when (cts.IsCancellationRequested)
{
    if (!process.HasExited)
        process.Kill(entireProcessTree: true);
    await process.WaitForExitAsync();
    throw new TimeoutException("Child did not finish in time");
}
finally
{
    // Nếu process kết thúc bình thường, vẫn phải chờ reader tasks.
    // Mã production cần xử lý lỗi reader/descendants/stream closing.
}
string output = await stdoutTask;
string errors = await stderrTask;
Console.WriteLine(process.ExitCode);
~~~

Đây là **mẫu policy**, không phải thư viện hoàn chỉnh. Hủy wait **không** tự bảo đảm child bị hủy. `Kill(entireProcessTree: true)` là API chỉ nên dùng cho **process do ứng dụng sở hữu**; trạng thái descendants, quyền truy cập và stream handles còn phải được xử lý trên hệ đích. Nếu pipe writer bị giữ bởi process khác, đọc tới EOF có thể cần thêm deadline/stream cancellation riêng.

### 13.7. Đừng để logging callback làm reader chậm hơn child quá nhiều

Nếu `OutputDataReceived` callback ghi synchronous network log hoặc chờ lock của thread đang gọi `WaitForExit()`, bạn có thể tạo **vòng chờ mới ở tầng ứng dụng**. Đặt callback gọn; chuyển log sang bounded queue/consumer có chiến lược backpressure rõ.

## 14. Shell pipelines và redirection: có thể giải quyết ngay từ lúc launch

### 14.1. Shell pipeline thường chạy các thành phần đồng thời

Trong POSIX shell:

~~~sh
printf '%s\n' 'one' 'two' 'three' | wc -l
~~~

Shell thiết lập pipe và chạy producer/consumer để truyền byte từ stdout của producer tới stdin của consumer. Nếu consumer đọc liên tục, producer có thể chờ khi consumer chậm nhưng vẫn tiến triển. Tuy nhiên script phải kiểm soát **exit status của pipeline**, stderr của mỗi command và cách kết thúc reader.

### 14.2. Dùng /dev/null khi chắc chắn không cần output

~~~sh
# Chỉ là ví dụ lệnh có output nhỏ, không thao tác dữ liệu thật.
printf '%s\n' 'hello' > /dev/null
~~~

Với một child được gọi từ shell và **không cần thu output**, có thể redirect stdout/stderr tới `/dev/null` trên Unix hoặc `NUL` trong CMD. Điều này tránh tạo pipe capture cần reader trong một số đường gọi, nhưng đánh đổi mất diagnostics; không lạm dụng khi cần điều tra thất bại.

### 14.3. POSIX redirection có thứ tự

~~~sh
# Ví dụ cú pháp, không chạy trên file log có sẵn.
# command >run.log 2>&1
# command 2>&1 >run.log
~~~

Hai dòng **khác nhau**:

- `>run.log 2>&1`: stdout chuyển vào file trước, sau đó stderr duplicate cùng đích stdout.
- `2>&1 >run.log`: stderr lấy đích stdout **trước** khi stdout được chuyển tới file; stderr có thể vẫn ở terminal/parent stdout.

Không tạo file log tại path có thể ghi đè dữ liệu quan trọng. Khi cần capture hai stream riêng, định nghĩa file đích mới, kiểm tra quyền/quota rồi redirect.

### 14.4. tee không miễn trừ backpressure

~~~sh
printf 'line1\nline2\n' | tee /dev/null | wc -l
~~~

`tee` đọc input rồi ghi tới các sinks. Nếu một sink của `tee` (file, stdout pipe, network writer) chậm hoặc chặn, toàn pipeline có thể chậm/chặn. Nó không tự tạo một consumer vô hạn có thể theo kịp mọi producer.

### 14.5. Consumer thoát sớm và SIGPIPE

~~~sh
# Ví dụ chỉ minh họa, không chạy producer vô hạn mà thiếu guard:
# yes data | head -n 1
~~~

Khi reader đóng pipe sớm, producer ghi tiếp có thể nhận `SIGPIPE`/`EPIPE` trên Unix thay vì chờ vô hạn. Vì vậy một pipeline có thể kết thúc nhưng producer trả mã lỗi do pipe đã đóng. Không tự kết luận “nonzero exit = lỗi dữ liệu” khi tiêu thụ có chủ đích chỉ một phần; đọc contract của command và policy `pipefail` nếu dùng Bash.

### 14.6. Command substitution có giới hạn riêng

~~~sh
result=$(printf '%s\n' 'hello')
printf 'captured=<%s>\n' "$result"
~~~

`$(command)` thu output vào biến shell; shell thường tiêu thụ pipe khi command chạy, nhưng dữ liệu lớn có thể bị **giữ trong RAM**, command substitution **bỏ các newline cuối**, và shell variables không giữ NUL như binary containers. Không dùng nó để capture dữ liệu binary/không giới hạn.

### 14.7. PowerShell: pipeline đối tượng và native streams

PowerShell pipeline giữa cmdlets thường truyền **đối tượng** theo cơ chế engine, nhưng khi gọi native programs vẫn có các OS handles/pipes và encoding/redirection. Chỉ dùng:

~~~powershell
# Tùy tool và phiên bản PowerShell:
# & $tool @arguments | Out-Null
~~~

không bảo đảm stderr được tiêu thụ hoặc mọi lỗi bị xử lý đúng. Cần kiểm tra `$LASTEXITCODE` ngay sau native tool và hiểu `$PSNativeCommandUseErrorActionPreference` trên PowerShell 7 nếu đang dùng. Khi ứng dụng .NET/Java/Python/Node gọi PowerShell child, các nguyên tắc pipe không thay đổi.

## 15. Buffer ở kernel, runtime và logging: nhiều nơi có thể nghẽn

### 15.1. Hai buffer có thể cùng tồn tại

~~~text
Application code -> C stdio/Python/Java buffer -> kernel pipe -> parent reader
                   ^                            ^
                   |                            |
              Có thể chưa flush             Có thể đã đầy
~~~

Nếu parent không thấy output từ child, hãy phân biệt:

1. Child **chưa ghi** dữ liệu.
2. Child có dữ liệu trong **user-space buffer** nhưng chưa flush.
3. Child đang **chặn tại write** vì kernel pipe đầy.
4. Parent đang drain nhưng **downstream consumer** chậm.
5. Child ghi vào **stderr** trong khi parent chỉ đọc stdout.

### 15.2. isatty ảnh hưởng hành vi chương trình

Nhiều chương trình dùng line buffering khi ghi ra TTY nhưng block buffering khi stdout được redirect vào pipe. Khi chạy tương tác, log xuất hiện từng dòng; khi chạy qua parent subprocess, log có thể xuất hiện theo block hoặc lúc exit.

Không sửa deadlock bằng cách chỉ cho child `flush()`: flush giúp bytes đi tới pipe **sớm hơn**, nhưng nếu pipe đầy và không ai đọc, chính `flush()` có thể là nơi child bị chặn.

### 15.3. PTY khác PIPE

Pseudo-terminal (PTY) có semantics của terminal: line discipline, tín hiệu, echo, xử lý ký tự điều khiển, kích thước màn hình. Một số ứng dụng yêu cầu TTY để bật interactive mode. PTY **không phải** giải pháp tổng quát cho deadlock; nó vẫn cần được đọc và xử lý flow control, có thể làm ANSI progress/escape codes xuất hiện.

### 15.4. Logging queue cũng có thể tạo circular wait

Kịch bản:
- Reader thread nhận `stderr` rồi gọi logger đồng bộ.
- Logger giữ một lock/đợi main thread.
- Main thread đang chờ child exit.
- Child đang ghi stderr, đầy pipe vì reader bị block ở logger.

**Đọc stdout/stderr song song chưa đủ** nếu consumer ở phía sau cũng bị chặn trong một vòng chờ. Mỗi sink phải có chính sách backpressure/cancellation, không giữ lock chung quá lâu.

## 16. Lifetime đúng: start, read, close stdin, await, cleanup

### 16.1. Các bước bền vững

~~~text
CONFIGURE
  - executable + argv riêng
  - cwd, env riêng cho child
  - stdout/stderr/stdin policy
       |
       v
START CHILD
       |
       v
START READERS (stdout/stderr)
       |
       v
FEED STDIN (if needed) + SIGNAL EOF WHEN DONE
       |
       v
WAIT WITH DEADLINE and cancellation
       |
       v
DRAIN READERS TO EOF (with deadline)
       |
       v
INSPECT EXIT CODE + OUTPUT CONTRACT
       |
       v
CLOSE HANDLES / FREE RESOURCES
~~~

Thứ tự có thể được triển khai bằng event loop/asynchronous tasks thay vì threads, nhưng cần bảo đảm **đọc diễn ra khi child còn có thể ghi**, và sau khi child kết thúc vẫn **đợi readers hoàn tất**.

### 16.2. Ba trạng thái kết thúc khác nhau

| Trạng thái | Có nghĩa gì? | Điều phải làm |
|---|---|---|
| Child exit 0 | Chương trình trực tiếp trả mã 0 | Vẫn kiểm tra output/hậu điều kiện ứng dụng. |
| Child exit nonzero | Child báo trạng thái khác 0 | Dùng contract tool, giữ diagnostics giới hạn. |
| Timeout/cancellation | Không hoàn tất trong deadline | Hủy/reap child, dọn readers, báo trạng thái thất bại riêng. |

`exit=0` không bảo đảm stdout đã được **parse thành công**, output không bị truncate hay file kết quả đã được ghi đúng; thành công hệ thống phải gồm cả **exit status và validation đầu ra**.

### 16.3. Reap và zombie process trên Unix

Sau khi child exit, parent thường cần `wait()/waitpid()` hoặc API process tương đương để thu hồi trạng thái. Trên Unix, không reap có thể gây zombie entries; trên Windows cần đóng handles process/thre​ad theo runtime API. Không nhầm **process đã exit** với **mọi resource handle đã được đóng**.

### 16.4. Process tree và descendants

`kill()` một direct child không tự bảo đảm tất cả grandchildren bị dừng. Một descendant còn giữ stdout/stderr writer có thể khiến parent reader không nhận EOF. Cần cân nhắc process group/session (Unix) hoặc job objects/process tree handling (Windows), nhưng chỉ áp dụng các thao tác dừng tới **process thuộc workflow của ứng dụng**.

### 16.5. Không dùng wait vô hạn trong server xử lý request

Một request của người dùng không nên giữ thread/worker vô thời hạn chỉ vì external tool không kết thúc. Đặt time budget phù hợp, giới hạn số child đồng thời, resource quota, cancellation khi client disconnect, và observability cho trạng thái `start → drain → wait → cleanup`.

## 17. Timeout, cancellation và cleanup: tránh “chống treo” nửa vời

### 17.1. Phân biệt những deadline cần thiết

Một workflow gọi native command có thể có nhiều giai đoạn:

| Giai đoạn | Có thể chờ lâu vì | Deadline cần xét |
|---|---|---|
| Start process | OS, antivirus, mạng/container/launcher | Launch timeout/cancellation khi API hỗ trợ. |
| Write stdin | Child không đọc, input lớn | Write deadline và cơ chế hủy producer. |
| Read stdout/stderr | Không nhận EOF, logger chậm, writer bị giữ | Reader deadline; cancellation/close handles. |
| Wait child | Child tự treo, network, pipe đầy | Process execution timeout. |
| Reap after kill | Descendants/OS chưa dọn | Cleanup deadline và báo tài nguyên còn tồn. |

Một `waitFor(timeout)` thành công chỉ nói **direct child đã kết thúc**. Reader task chờ EOF vẫn có thể mắc kẹt nếu process khác giữ đầu ghi. Một timeout **không được áp dụng tới mọi giai đoạn** thì chưa bảo đảm request sẽ kết thúc trong thời gian dự định.

### 17.2. Timeout phải làm trạng thái ứng dụng rõ ràng

Khi quá hạn, cần phân biệt:
- `TimedOut`: process chưa hoàn tất trong deadline.
- `Cancelled`: caller chủ động hủy.
- `ExitedNonzero`: process đã kết thúc và báo lỗi.
- `OutputLimitExceeded`: dữ liệu vượt quota đã định.
- `SpawnFailed`: executable/permission/working-directory không hợp lệ.

Không ép tất cả thành message “command failed” mà bỏ qua nguyên nhân. Đồng thời tránh log raw command line nếu chứa token hoặc dữ liệu người dùng.

### 17.3. Graceful terminate trước forced kill nếu phù hợp

Một số tool hỗ trợ shutdown hợp tác bằng stdin EOF, signal hoặc protocol. Có thể:
1. Ngừng nhận input mới.
2. Gửi yêu cầu dừng/đóng stdin.
3. Tiếp tục drain output trong một grace period ngắn.
4. Hủy process/process tree thuộc workflow nếu không dừng.
5. Reap, close handles và báo timeout/failure.

**Không có tín hiệu chung cho mọi OS**: `SIGTERM`/`SIGKILL` (Unix), `TerminateProcess` (Windows) và API runtime khác nhau. Không sử dụng lệnh kill với PID không thuộc workflow thử nghiệm.

### 17.4. Timeout không chữa memory leak và disk full

Nếu parent capture output vào một string không giới hạn, một child có thể gây OOM **trước** deadline. Nếu redirect output vào file không giới hạn, có thể đầy ổ đĩa. Cần **cả time limit, output limit và resource quota**.

### 17.5. Không block event loop hoặc UI thread

Trong Node.js, UI frameworks và các async servers, gọi API blocking đồng bộ trên event loop có thể chặn cả các callback đang được kỳ vọng để drain output. Trên .NET, deadlock có thể xuất hiện khi thread đang chặn trên `Task.Result` trong một synchronization context mà continuation cần quay về. Dùng thiết kế async phù hợp và không giữ lock khi chờ child.

## 18. Quản lý khối lượng dữ liệu: drain không đồng nghĩa capture hết

### 18.1. Bốn chính sách thu output

| Chính sách | Cách hoạt động | Khi dùng |
|---|---|---|
| **Capture bounded** | Chỉ giữ tối đa N bytes, vượt ngưỡng thì trả lỗi/stop. | Kết quả nhỏ, cần parse. |
| **Spill to file** | Chuyển chunks ra file mới/quota. | Log lớn, cần forensic. |
| **Stream parse** | Xử lý từng bản ghi/chunk. | Dữ liệu lớn, ETL/CLI streaming. |
| **Discard/inherit** | Không giữ kết quả trong parent. | Chỉ cần exit status hoặc có console/log sink khác. |

Nếu chỉ giữ **N byte đầu** nhưng vẫn tiếp tục drain và bỏ phần còn lại, parent tránh pipe deadlock nhưng **đã truncate dữ liệu**. Phải báo rõ output truncated và không được parse nội dung như thể đầy đủ. Nếu output là JSON toàn bộ, truncation có thể làm sai dữ liệu; nên **hủy child hoặc chuyển sang file** theo contract.

### 18.2. Giới hạn theo bytes, không theo “số dòng” sơ sài

Một stream không có newline có thể chứa nhiều gigabyte; đọc với `ReadLine()` hoặc buffer theo “một dòng” có thể làm ứng dụng giữ một string cực lớn. Với untrusted output, đặt **byte cap** và parser streaming có giới hạn độ dài record.

### 18.3. Dữ liệu UTF-8 có thể bị cắt giữa các chunks

Một `read()` trả byte array không bảo đảm kết thúc đúng ranh giới UTF-8 code point. Nếu xử lý từng chunk thành text bằng decoder độc lập, có thể tạo ký tự thay thế `�` sai. Dùng decoder streaming giữ trạng thái qua chunks (Python incremental decoder, Node StringDecoder, .NET Decoder, Java CharsetDecoder).

### 18.4. Dữ liệu binary không nên đi qua text APIs

Nếu tool tạo PNG, archive, protobuf, encrypted bytes hoặc stream có NUL, `text=True`/`ReadLine`/`StreamReader` có thể sửa dữ liệu hoặc thất bại vì encoding. Dùng byte streams để bảo toàn nguyên dạng và chỉ decode những stream được giao thức quy định là text.

### 18.5. Giữ diagnostics mà không làm lộ secret

Khi command lỗi, vài trăm dòng stderr đầu/cuối có thể giúp chẩn đoán. Nhưng output có thể chứa tokens, file paths riêng tư, command-line args hoặc dữ liệu nhạy cảm. Log nên:
- Giới hạn dung lượng, số dòng và thời gian lưu.
- Redact dữ liệu nhạy cảm trước khi chia sẻ.
- Ghi mã thoát/trạng thái/timeouts và phần diagnostics đã lọc.
- Không in toàn bộ environment hoặc raw command line theo mặc định.

### 18.6. Chia stdout và stderr có giá trị về semantics

Nếu stdout là JSON và stderr là diagnostics, merge chúng sẽ tạo một stream **không còn là JSON hợp lệ**. Trong trường hợp đó phải drain đồng thời nhưng **giữ hai kênh riêng**. Chỉ merge khi nội dung không có protocol phân biệt và việc mất nguồn là chấp nhận được.

## 19. Quoting, security và contract của lệnh bên ngoài

### 19.1. Truyền argv dưới dạng danh sách

Các API `subprocess.run([exe, arg1, arg2])`, `new ProcessBuilder(exe, arg1, arg2)`, `spawn(exe, args)` và `ProcessStartInfo.ArgumentList` giúp phân biệt **tên executable** và **từng đối số**. Tránh ghép input không tin cậy thành một shell command string rồi giao cho `sh -c`, `cmd /c` hoặc PowerShell `Invoke-Expression`.

### 19.2. Xác định working directory và environment rõ ràng

Một command có thể chạy đúng trong terminal nhưng lỗi trong service vì:
- `PATH` chọn tool khác hoặc không tìm thấy executable.
- `cwd`/working directory khác, relative file path trỏ nơi khác.
- Encoding/locale của process child khác.
- Environment được runner/service hạn chế hoặc bị ghi đè.
- stdin của child bị thừa hưởng từ một nguồn không mong muốn.

Các yếu tố này có thể khiến child **chờ input** hoặc liên tục ghi lỗi vào stderr, gián tiếp làm pipe đầy. Khi debug, kiểm tra environment và command resolution của **process thực**, không chỉ terminal người phát triển.

### 19.3. Không dùng shell=True chỉ để tránh deadlock

`shell=True` (Python) hay `exec()` (Node) không tự drain output; nó tạo thêm shell process và làm phức tạp escaping, signal handling, process tree. Chỉ dùng shell khi cần pipeline/redirection syntax thật và đầu vào đã được kiểm soát.

### 19.4. Không kiểm tra “thành công” chỉ bằng việc không bị treo

Một chương trình có thể hoàn tất, exit 0 nhưng output sai schema, thiếu dòng vì bị truncate hoặc stderr chứa cảnh báo quan trọng. Hợp đồng hoàn tất nên kiểm tra:
1. Không timeout/cancel/spawn failure.
2. Direct child và readers kết thúc đúng.
3. Exit code được hiểu theo tool.
4. Dữ liệu output đầy đủ và đúng format.
5. File/side effect mong muốn thật sự tồn tại nếu workflow yêu cầu.

### 19.5. Không tự động retry mọi command lỗi

Nếu command ghi database, gửi tiền, upload file hoặc thay trạng thái bên ngoài, timeout **không chứng minh command chưa hoàn tất side effect**. Trước khi retry, cần xác minh idempotency và trạng thái hệ thống đích. Đặc biệt không retry chỉ vì “không nhận được stdout” khi pipe hoặc network đang chậm.

### 19.6. Dùng dữ liệu giả để kiểm thử

Các lab bên dưới tạo **process con ngắn**, output lặp ký tự giả, timeout và đếm bytes. Không gọi lệnh hệ thống phá hoại, không ghi lên file dữ liệu thật và không kill process ngoài phạm vi lab.

## 20. Lab 1 (Python): tạo lượng output vượt nhiều pipe buffers và drain an toàn

**Mục tiêu:** Chứng minh một parent có thể nhận stdout/stderr dung lượng lớn hơn vài dòng mà **không bị treo**, nhờ `communicate`. Lab chỉ dùng Python chuẩn, tạo process con của chính nó và không ghi file.

### 20.1. Mã chạy trong Python 3

~~~python
import subprocess
import sys

child_code = (
    "import sys\n"
    "sys.stdout.buffer.write(b'A' * 262144)\n"
    "sys.stdout.buffer.flush()\n"
    "sys.stderr.buffer.write(b'B' * 262144)\n"
    "sys.stderr.buffer.flush()\n"
)

child = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    stdout, stderr = child.communicate(timeout=10)
except subprocess.TimeoutExpired:
    child.kill()
    stdout, stderr = child.communicate()
    raise RuntimeError("lab child timed out")

print("stdout-bytes:", len(stdout))
print("stderr-bytes:", len(stderr))
print("exit:", child.returncode)
~~~

Kết quả dự kiến:

~~~text
stdout-bytes: 262144
stderr-bytes: 262144
exit: 0
~~~

Nếu môi trường rất hạn chế, một process có thể mất nhiều thời gian hoặc bị cản bởi resource policy; khi đó kiểm tra timeout/exit và không thử tăng dữ liệu vô hạn.

### 20.2. Phân tích

1. Child tạo 256 KiB stdout rồi 256 KiB stderr.
2. Parent chỉ đọc output qua `communicate()`, không gọi `wait()` trước.
3. Python quản lý cả stdout/stderr khi child đang ghi. Vì vậy cả hai streams được tiêu thụ mà không tạo vòng chờ cổ điển.
4. `len(stdout)` và `len(stderr)` kiểm chứng **byte count** thực, không dựa vào màn hình hiển thị log.
5. Timeout và `kill()` của code chỉ xử lý child của lab.

**Điểm giới hạn:** Ví dụ giữ 512 KiB tổng output trong RAM, thích hợp để minh họa. Không thay `262144` bằng nhiều gigabyte mà vẫn dùng `communicate()` vì RAM có thể cạn.

### 20.3. Các bài tập suy luận (không chạy mẫu treo vô hạn)

1. **Đổi `stderr=subprocess.DEVNULL`.** Parent có còn nhận 262144 byte từ stderr không? **Không**; stderr bị bỏ.
2. **Đổi `stderr=subprocess.STDOUT`.** stdout capture sẽ có gì? **Gồm cả A và B**, nếu đúng cách merge.
3. **Gọi `wait()` trước `communicate()`.** Vì sao không an toàn? **Child có thể bị chặn khi pipe đầy trước khi exit**.
4. **Đọc stdout đến EOF rồi mới đọc stderr.** Có bảo đảm không treo không? **Không**, vì stderr có thể đầy.
5. **Dùng `text=True`.** `len(stdout)` là byte count nữa không? **Không**, đó là độ dài chuỗi đã decode; phải phân biệt nếu dữ liệu không phải ASCII.

## 21. Lab 2 (Python): stdin cần EOF, parent phải drain stdout

**Mục tiêu:** Kiểm chứng chương trình con đọc toàn bộ input và chỉ trả kết quả sau **EOF**; `communicate(input=...)` thực hiện đúng chu trình ghi/đọc/đóng. Không gọi dịch vụ mạng.

### 21.1. Mã chạy

~~~python
import subprocess
import sys

child_code = (
    "import sys\n"
    "payload = sys.stdin.buffer.read()\n"
    "sys.stderr.write('input complete\\n')\n"
    "sys.stdout.write(str(len(payload)) + '\\n')\n"
)

child = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

payload = b"ABCD" * 100000

try:
    out, err = child.communicate(input=payload, timeout=10)
except subprocess.TimeoutExpired:
    child.kill()
    out, err = child.communicate()
    raise RuntimeError("lab child timed out")

print("received:", out.decode("ascii").strip())
print("status:", err.decode("ascii").strip())
print("exit:", child.returncode)
~~~

Kết quả dự kiến:

~~~text
received: 400000
status: input complete
exit: 0
~~~

### 21.2. Tại sao lab không deadlock?

- Input có 400000 bytes, có thể vượt dung lượng stdin pipe của nhiều môi trường.
- Child dùng `read()` tới EOF, nên phải được báo không còn bytes.
- `communicate(input=payload)` đưa input và đóng stdin đúng lúc.
- Parent đồng thời có cơ chế thu stdout/stderr khi child đang chạy.
- Sau khi con thoát, `communicate` trả output và mã thoát được lấy qua `returncode`.

### 21.3. Những thay đổi cần tránh

Không thử tạo một vòng chờ vô hạn như:

~~~python
# CHỈ ĐỌC, KHÔNG CHẠY:
# child.stdin.write(huge_input)   # Có thể block.
# child.wait()                    # Không đóng stdin để báo EOF.
# print(child.stdout.read())      # Không có cơ hội đọc output.
~~~

Đừng suy rằng chỉ thêm `sleep(1)` giữa các bước sẽ sửa lỗi; đây là vấn đề **đồng bộ và vòng đời stream**, không phải thời điểm ngủ.

### 21.4. Bài tập

1. **Tại sao newline không thay thế được EOF ở đây?** Vì `sys.stdin.buffer.read()` đợi hết stream, không chỉ một dòng.
2. **Nếu child không đọc stdin thì input rất lớn có thể gây điều gì?** Parent bị backpressure hoặc chặn khi ghi.
3. **Nếu stdout reader của parent không chạy đồng thời thì child có thể bị chặn ở đâu?** `write/flush` vào stdout.
4. **Nếu child trả mã 7 sau khi ghi output hợp lệ thì sao?** I/O có thể hoàn tất nhưng **exit status vẫn là 7**; caller phải theo hợp đồng.

## 22. Lab 3 (Node.js): streaming counters, deadline và close event

**Mục tiêu:** Không capture toàn bộ output trong string mà vẫn tiêu thụ hai streams, đếm số byte và có timeout để không chờ vô hạn.

### 22.1. Code Node.js

~~~javascript
const { spawn } = require("node:child_process");

const source = [
  "process.stdout.write('X'.repeat(200000));",
  "process.stderr.write('Y'.repeat(200000));"
].join("");

const child = spawn(process.execPath, ["-e", source], {
  stdio: ["ignore", "pipe", "pipe"],
  shell: false
});

let stdoutBytes = 0;
let stderrBytes = 0;
let timedOut = false;

child.stdout.on("data", chunk => {
  stdoutBytes += chunk.length;
});
child.stderr.on("data", chunk => {
  stderrBytes += chunk.length;
});

const deadline = setTimeout(() => {
  timedOut = true;
  child.kill();             // Chỉ gửi signal đến child do lab tạo.
}, 10000);

child.on("error", error => {
  process.stderr.write("spawn error: " + error.message + "\n");
});

child.on("close", (code, signal) => {
  clearTimeout(deadline);
  console.log("stdout-bytes:", stdoutBytes);
  console.log("stderr-bytes:", stderrBytes);
  console.log("exit:", code);
  console.log("timed-out:", timedOut);
  if (signal) console.log("signal:", signal);
});
~~~

Trong môi trường Node bình thường với thời gian đủ, kết quả:

~~~text
stdout-bytes: 200000
stderr-bytes: 200000
exit: 0
timed-out: false
~~~

Không có bảo đảm mỗi `data` event nhận đúng số byte nào; tổng cuối mới quan trọng. Nếu runtime không tìm được executable, `error` cũng có thể xuất hiện, nên log nguyên nhân đó để chẩn đoán.

### 22.2. Tại sao không gom chunks bằng += chuỗi?

Lab chỉ cộng `chunk.length` — byte count — nên memory của parent không tăng tương ứng với output. Nếu viết `text += chunk.toString()` cho output không giới hạn, bạn vẫn giải phóng pipe nhưng tích lũy trong RAM; ứng dụng thực phải có output cap/streaming parser.

### 22.3. Bài tập kiểm tra hiểu

1. Bỏ listener `child.stderr.on("data", ...)` có nguy cơ gì? **Stderr pipe không có consumer và có thể đầy**.
2. Dùng `stdio: "inherit"` rồi cố truy cập `child.stdout` để đọc có được không? **Không theo kiểu pipe capture đó**.
3. Vì sao dùng `close` để tổng hợp kết quả? Nó được phát khi các stdio streams liên quan đã đóng.
4. Nếu child cần input, phải thêm gì? Cấu hình stdin `pipe`, producer có backpressure và đóng stdin khi gửi xong.
5. Khi hết deadline, `child.kill()` có đảm bảo toàn bộ process tree đã dừng không? **Không**, cần process-tree policy nếu child có descendants.

## 23. Các lỗi thường gặp khi gọi ứng dụng con

### 23.1. “Chỉ treo khi chạy trong CI, ngoài terminal vẫn chạy”

**Nguyên nhân có thể:** CI capture stdout/stderr bằng pipe, trong khi terminal tương tác cho child ghi trực tiếp ra TTY. Khi output verbose đủ lớn, pipe đầy. **Cách sửa:** Xem stdio config của process trong CI, đọc hai streams đồng thời hoặc redirect tới sink được kiểm soát.

### 23.2. “Java waitFor() không trả về nhưng process vẫn tồn tại”

**Nguyên nhân có thể:** Child đang bị chặn ở `write` vào stdout/stderr, hoặc chờ stdin/lock/network. **Cách sửa:** Kiểm tra readers và stream states; không chỉ kéo dài timeout.

### 23.3. “Đã đọc stdout mà vẫn treo”

**Nguyên nhân:** Stderr chưa được drain; child có thể đang chờ ghi stderr. **Cách sửa:** Drain **cả hai** stream đồng thời, gộp có chủ đích hoặc redirect stderr.

### 23.4. “Đọc stderr trước cũng không khỏi”

**Nguyên nhân:** Stdout có thể là stream bị đầy; đổi thứ tự đọc tuần tự không phá vòng chờ. **Cách sửa:** Đọc song song.

### 23.5. “ReadToEnd đợi mãi dù đã có vài dòng output”

**Nguyên nhân:** `ReadToEnd()` chờ EOF, không phải chỉ chờ một lần có dữ liệu. **Cách sửa:** Xem lifecycle của writers và đọc stream còn lại.

### 23.6. “Child không có output và vẫn chờ”

**Nguyên nhân có thể:** Chương trình chờ stdin/EOF hoặc không flush output, không nhất thiết pipe đầy. **Cách sửa:** Kiểm tra input protocol, đóng stdin đúng lúc; phân biệt user-space buffering.

### 23.7. “Tăng kích thước pipe xong bug ít xuất hiện hơn”

**Nguyên nhân:** Chỉ nâng ngưỡng output cần để làm pipe đầy. **Cách sửa:** Drain thay vì dùng pipe size làm giải pháp chính.

### 23.8. “Tôi thêm sleep rồi hết treo trên máy tôi”

**Nguyên nhân:** Thay đổi timing che một race/deadlock. **Cách sửa:** Đổi thứ tự I/O theo thiết kế producer/consumer có đồng bộ và deadline.

### 23.9. “Python Popen.wait() không trả khi có stdout=PIPE”

**Nguyên nhân:** Output đủ lớn nhưng parent chưa drain. **Cách sửa:** Dùng `subprocess.run` hoặc `Popen.communicate` với timeout cho output có giới hạn.

### 23.10. “Python communicate xử lý được nhưng process Python parent hết RAM”

**Nguyên nhân:** `communicate()` gom toàn bộ captured output. **Cách sửa:** Redirect output ra file mới an toàn hoặc streaming parser với byte cap.

### 23.11. “Ghi stdin khối lớn bị block trước khi bắt đầu đọc output”

**Nguyên nhân:** Child đang ghi stdout trong khi parent đang write stdin; cả hai pipes có thể đầy. **Cách sửa:** Feed và drain đồng thời, hoặc dùng `communicate(input=...)` cho giao thức hữu hạn.

### 23.12. “Gửi một newline nhưng child vẫn chờ”

**Nguyên nhân:** Child đọc đến EOF, không đọc đúng một dòng. **Cách sửa:** Đóng đầu ghi stdin khi hoàn tất input, hoặc theo framing do protocol quy định.

### 23.13. “Đã đóng stdin mà child vẫn không exit”

**Nguyên nhân có thể:** Child chờ network/lock hoặc đang bị chặn ghi stdout/stderr; có thể có protocol khác. **Cách sửa:** Kiểm tra tất cả streams, trạng thái và timeout.

### 23.14. “Node spawn() chạy, listener stdout có data, nhưng close không tới”

**Nguyên nhân có thể:** stderr chưa được tiêu thụ, child đang block, hoặc descendant giữ pipe handles. **Cách sửa:** Drain cả stderr và kiểm tra process tree/EOF.

### 23.15. “Node exec() trả maxBuffer exceeded”

**Nguyên nhân:** Output bị gom vào RAM và vượt `maxBuffer`. **Cách sửa:** Chuyển sang `spawn()` với bounded streaming khi output lớn.

### 23.16. “Một event data của Node chứa hai dòng hoặc nửa dòng”

**Nguyên nhân:** OS streams truyền bytes theo chunks, không bảo đảm boundaries của ứng dụng. **Cách sửa:** Dùng line parser có state/buffer giới hạn hoặc framing bằng độ dài.

### 23.17. “Dùng UTF-8 decoder cho mỗi chunk rồi mất dấu tiếng Việt”

**Nguyên nhân:** Multibyte sequences có thể bị tách qua ranh giới reads. **Cách sửa:** Decoder streaming/incremental, không decode từng chunk như một message độc lập.

### 23.18. “Process báo exit rồi vẫn còn output”

**Nguyên nhân:** Những bytes cuối vẫn đang được stream/reader xử lý; event `exit` khác `close`. **Cách sửa:** Đợi drain completion và stream close trước khi hoàn tất result.

### 23.19. “Gộp stderr vào stdout làm JSON không parse được”

**Nguyên nhân:** JSON payload và diagnostics bị trộn. **Cách sửa:** Giữ stdout và stderr **riêng** nhưng đọc song song.

### 23.20. “Tôi muốn biết log của hai stream xen kẽ theo thời gian chính xác”

**Nguyên nhân:** Capture riêng không bảo toàn một total order chung. **Cách sửa:** Tool chủ động timestamp/sequence logs hoặc gộp stream ở tầng writer nếu hợp đồng cho phép.

### 23.21. “Redirect output sang file rồi ổ đĩa đầy”

**Nguyên nhân:** Đã bỏ pipe deadlock nhưng tạo resource exhaustion mới. **Cách sửa:** Disk quota, rotation, thời gian lưu và giới hạn output.

### 23.22. “Dùng ReadLineAsync trên một dòng không xuống dòng rất dài”

**Nguyên nhân:** Line parser có thể giữ nhiều dữ liệu đến newline/EOF. **Cách sửa:** Giới hạn record/byte count hoặc parse theo chunks.

### 23.23. “Timeout chỉ thoát khỏi wait nhưng process con vẫn chạy”

**Nguyên nhân:** Hủy việc chờ không đồng nghĩa hủy process. **Cách sửa:** Terminate/kill theo policy, reap child và thu hồi streams.

### 23.24. “Kill child rồi reader vẫn đợi EOF”

**Nguyên nhân có thể:** Process cháu hoặc handle khác vẫn giữ đầu ghi pipe. **Cách sửa:** Kiểm tra descendants, handle inheritance và có deadline cho readers.

### 23.25. “Một service nhiều request tạo quá nhiều gobbler threads”

**Nguyên nhân:** Hai reader threads × số child đồng thời vượt giới hạn. **Cách sửa:** Hạn chế concurrency, dùng executor hoặc async I/O với bounded resources.

### 23.26. “Gobbler đã chạy nhưng vẫn treo”

**Nguyên nhân:** Consumer logger/queue của gobbler chặn, hoặc reader bị lỗi rồi không đọc nữa. **Cách sửa:** Bounded queue, nonblocking/logging policy, giám sát reader failure.

### 23.27. “Dùng inheritIO mà supervisor cũng treo”

**Nguyên nhân:** Parent/supervisor stdout bản thân là pipe không có consumer. **Cách sửa:** Theo dõi I/O **xuyên các tầng**, không chỉ trong process hiện tại.

### 23.28. “Ứng dụng coi mọi stderr text là thất bại”

**Nguyên nhân:** Một số tool ghi progress/cảnh báo lên stderr rồi exit 0. **Cách sửa:** Phân biệt data/diagnostics/exit code theo contract tool.

### 23.29. “Ứng dụng chỉ xem exit code 0, bỏ qua output bị truncate”

**Nguyên nhân:** Exit code không xác minh tính đầy đủ của captured output. **Cách sửa:** Thêm output limit status, schema/length validation và hậu điều kiện.

### 23.30. “Bị command injection khi thêm shell=True để chạy dễ hơn”

**Nguyên nhân:** Chuỗi command có user input được shell parse lại. **Cách sửa:** Dùng executable và argv array, `shell=False`/`UseShellExecute=false` nếu không cần shell.

### 23.31. “Lỗi chạy chương trình biến thành error do decode UTF-8”

**Nguyên nhân:** Bytes của tool không đúng encoding mà parent đang chọn. **Cách sửa:** Dùng binary capture và decode theo protocol hoặc dùng strict decoder có handling rõ.

### 23.32. “Không có lỗi gì trong log nhưng process chính không thoát”

**Nguyên nhân có thể:** Con/cháu vẫn giữ handles, parent chờ reader, request bị treo ở logger hoặc network. **Cách sửa:** Quan sát trạng thái process/handles, thread dump, I/O deadlines.

### 23.33. “Có timeout nên tôi tăng payload test lên 10 GB”

**Nguyên nhân:** Timeout không bảo vệ khỏi memory/disk exhaustion xảy ra trước deadline. **Cách sửa:** Test dữ liệu cỡ vừa, quota độc lập, không dùng process tạo output vô hạn.

### 23.34. “Task exception bị mất khi dùng fire-and-forget readers”

**Nguyên nhân:** Parent chờ child nhưng không await reader tasks. **Cách sửa:** Ghi nhận hoàn tất và exception của **mỗi** reader trước khi báo success.

### 23.35. “Một command vừa đọc stdin vừa ghi stdout mà parent thao tác tuần tự”

**Nguyên nhân:** Duplex protocol yêu cầu input/output progress song song. **Cách sửa:** Tách producer/consumers hoặc dùng `communicate` nếu protocol là giao dịch hữu hạn.

## 24. Câu hỏi tự kiểm tra

1. Vì sao khi gọi chương trình con, stdout/stderr thường đi qua pipe thay vì tự hiện ở terminal?
2. Kernel pipe buffer có dung lượng vô hạn không?
3. Khi pipe đầy, một blocking `write()` thường phải chờ điều gì?
4. Vì sao `waitFor()` trước `read(stdout)` có thể tạo vòng chờ?
5. Có phải mọi lời gọi `waitFor()` trước khi đọc output đều chắc chắn deadlock?
6. Vì sao tăng pipe capacity chỉ che vấn đề, không sửa thiết kế?
7. Đọc stdout đến EOF trước khi đọc stderr có an toàn không?
8. Tại sao đọc stderr trước cũng không bảo đảm an toàn?
9. `ReadToEnd()` chờ điều gì để kết thúc?
10. Vì sao parent đang ghi stdin khối lớn có thể chờ child đang ghi stdout?
11. Gửi newline có luôn thay thế EOF không?
12. Khi nào parent nên đóng đầu ghi stdin của child?
13. Phân biệt kernel pipe buffer và stdio buffer trong child.
14. Vì sao khi redirect stdout tới pipe, output của Python/C có thể xuất hiện chậm hơn TTY?
15. Gắn `flush()` ở child có chữa vấn đề parent không drain pipe không?
16. `inheritIO()` trong Java có ý nghĩa gì?
17. `ProcessBuilder.Redirect.DISCARD` đánh đổi điều gì?
18. Vì sao `redirectErrorStream(true)` giúp giảm số stream cần đọc?
19. Tại sao merge stderr vào stdout có thể phá JSON output?
20. Với Java, hai gobbler/readers nên chạy trước hay sau `waitFor()`?
21. Vì sao `Future.get()` của một reader vẫn có thể block sau khi child đã exit?
22. Python `Popen.wait()` an toàn khi `stdout=PIPE` nhưng parent không đọc không?
23. Python `subprocess.run(capture_output=True)` tránh loại deadlock nào?
24. Vì sao `capture_output=True` không thích hợp với output không giới hạn?
25. `Popen.communicate(input=...)` quản lý những stream nào?
26. Khi `Popen.communicate(timeout=...)` hết giờ, Python có tự kill child không?
27. Tại sao phải gọi `communicate()` sau khi kill child khi timeout?
28. Node `spawn()` với `stdio: ["ignore","pipe","pipe"]` cần những listeners nào?
29. Event `data` trong Node có tương ứng một lần child ghi hoặc một dòng không?
30. Event `exit` và `close` của Node có hoàn toàn đồng nghĩa không?
31. Node `exec()` có rủi ro gì với output rất lớn?
32. Vì sao trong .NET cần khởi động cả hai `ReadToEndAsync()` trước khi wait?
33. `UseShellExecute` nên có giá trị nào khi redirect stdout/stderr bằng `ProcessStartInfo`?
34. Khi nào `ReadLineAsync()` không phù hợp với output?
35. Timeout có tự giải phóng process con, descendants và file handles không?
36. Khi parent muốn giữ một phần output tối đa N bytes, nó có thể ngừng đọc phần còn lại vô điều kiện không?
37. Vì sao decode từng chunk UTF-8 độc lập có thể hỏng ký tự?
38. Vì sao mã thoát 0 không chứng minh stdout đã đầy đủ/đúng schema?
39. Một child trả stderr text và exit 0 có luôn phải coi là thất bại không?
40. Những điều kiện tối thiểu nào cần xác minh trước khi báo job gọi ứng dụng con thành công?

## 25. Đáp án gợi ý

1. Vì parent chọn capture/redirect các standard streams; output không tự gửi tới terminal khi stdout/stderr nối vào pipes.
2. Không, dung lượng hữu hạn và phụ thuộc OS/runtime/cấu hình.
3. Reader phải tiêu thụ bytes để giải phóng chỗ, hoặc thao tác ghi bị ngắt/trả lỗi theo API.
4. Parent chờ con exit; con chờ parent đọc output để pipe có chỗ; vòng chờ đóng kín.
5. Không; output nhỏ có thể không làm đầy pipe. Đây là bug phụ thuộc kích thước/timing.
6. Nếu producer tạo nhiều output hơn ngưỡng mới thì vòng chờ tái xuất hiện.
7. Không; stderr có thể đầy trong khi child chưa đóng stdout.
8. Stdout có thể là kênh đầy nếu stderr được đọc trước.
9. EOF — khi không còn writer giữ stream mở và dữ liệu còn lại đã được đọc.
10. Child không đọc stdin vì đang bị chặn ghi stdout; parent ghi stdin tới khi đầy.
11. Không; chương trình đọc cho tới EOF cần close đầu ghi stdin hoặc cơ chế end-of-input tương đương.
12. Khi đã gửi xong input theo protocol, muốn báo child rằng không còn dữ liệu.
13. Kernel buffer giữ bytes giữa process; stdio/user-space buffer ở child có thể chưa flush.
14. Một số runtime thay đổi buffering khi `isatty` là false; output chỉ flush theo block/explicit flush/exit.
15. Không; flush chỉ đẩy bytes vào pipe, vẫn bị chặn nếu parent không drain.
16. Nối standard streams của child tới streams tương ứng của parent, không tạo các capture pipes riêng cần Java code tiêu thụ.
17. Bỏ output, mất diagnostics/result nếu ứng dụng thật cần chúng.
18. Gộp hai kênh thành một output reader, đổi lại không phân biệt nguồn.
19. Diagnostics có thể xuất hiện trong payload cần parse, làm output không còn JSON thuần.
20. Trước khi wait, ngay sau khi start; phải có readers đang chạy khi child ghi.
21. Descendant hoặc handle khác còn giữ đầu ghi, reader chưa nhận EOF; hoặc reader/logger bị block.
22. Không được coi an toàn với output đủ lớn; dùng `communicate` hoặc redirection thích hợp.
23. Tránh chặn vì cha bỏ quên stdout/stderr pipes bằng cách đọc trong lúc con chạy.
24. Output được tích lũy vào RAM, có thể OOM.
25. Ghi stdin input, thu stdout, thu stderr, đóng input khi phù hợp và đợi child.
26. Không theo `Popen.communicate`; caller phải hủy/reap child.
27. Để thu hồi process, tiêu thụ output còn lại và đóng lifecycle đúng quy tắc.
28. Reader cho cả stdout và stderr, cộng xử lý `error`/`close`.
29. Không; chunks do stream cung cấp không đồng nhất với messages hoặc lines.
30. Không; `close` phản ánh việc các stdio streams liên quan đã đóng.
31. Callback buffer có thể vượt `maxBuffer` hoặc giữ nhiều RAM; `exec` còn dùng shell.
32. Để cả hai pipes được tiêu thụ trong lúc child ghi, không chờ tuần tự.
33. `false`.
34. Khi output binary, không có newline, có dòng cực dài hoặc framing khác.
35. Không; phải triển khai termination/reap/close/cancellation riêng, có giới hạn.
36. Không. Dừng đọc có thể làm child bị kẹt lại; cần tiếp tục drain phần bỏ đi hoặc hủy child có kiểm soát.
37. Một code point UTF-8 có thể nằm trên hai chunks; decoder độc lập tạo replacement/error.
38. Parent có thể đã truncate output hoặc parse sai, trong khi process đã exit 0.
39. Không; nhiều công cụ dùng stderr để báo warning/progress. Cần đọc tool contract và exit status.
40. Xác minh spawn thành công; không timeout/cancel; child và readers hoàn tất; exit status hợp lệ; output đầy đủ/đúng format; side effects/hậu điều kiện đạt; không vi phạm quota/bảo mật.

## 26. Checklist thiết kế lời gọi chương trình bên ngoài an toàn

| Câu hỏi trước khi chạy child process | Quy tắc thực hành |
|---|---|
| **Có thật sự cần capture stdout không?** | Không cần thì inherit/redirect/discard theo contract, đừng tạo PIPE rồi bỏ quên. |
| **Có thể có output lớn hơn vài KiB không?** | Coi như **có** nếu chưa được contract bảo đảm; thiết kế streaming/quota. |
| **Stderr có thể ghi nhiều không?** | Có. Đọc **đồng thời** với stdout hoặc redirect/gộp có chủ đích. |
| **Có đang gọi wait trước khi drain?** | Không. Start readers trước khi đợi con thoát. |
| **Có đang đọc hai streams tuần tự?** | Không khi cả hai dùng pipes và output không giới hạn chặt. |
| **ReadToEnd có thể chờ EOF lâu không?** | Có; quản lý cả writer handles và process tree. |
| **Parent cần ghi stdin không?** | Dùng producer đồng thời với readers; có backpressure. |
| **Con cần EOF để tính kết quả không?** | Đóng stdin sau khi gửi đủ input. |
| **Input được gửi theo newline hay length framing?** | Theo giao thức thực, không tự dùng newline thay EOF. |
| **Output là text hay binary?** | Chọn byte streams/encoding và parser đúng. |
| **Output là JSON/structured data?** | Giữ stderr riêng để không làm hỏng stdout. |
| **Có giữ cả output trong memory?** | Đặt byte cap/streaming; không capture vô giới hạn. |
| **Có log qua network/queue chậm?** | Bounded queue, backpressure, cancellation. |
| **Có cần dữ liệu theo thứ tự stdout/stderr?** | Thiết kế timestamp/protocol hoặc gộp có chủ đích; hai pipes không có total order bảo đảm. |
| **Có dùng Java ProcessBuilder?** | Inherit/redirect hoặc drain cả hai streams khi con đang chạy. |
| **Có dùng Python subprocess?** | `run`/`communicate` cho lệnh hữu hạn; streaming nếu output lớn. |
| **Có dùng Node spawn?** | Đọc cả `child.stdout` và `child.stderr`; xử lý `error`, `close`. |
| **Có dùng .NET Process?** | `UseShellExecute=false`, đọc hai streams async trước wait. |
| **Có deadline cho child không?** | Có; phân biệt timeout/cancellation/exit nonzero. |
| **Readers có deadline riêng không?** | Có nếu descendants có thể giữ pipe writers. |
| **Timeout có hủy process chưa?** | Không chỉ cancel wait; triển khai stop/kill/reap đúng scope. |
| **Có descendants/handles thừa kế không?** | Có thể; kiểm tra EOF và process group/job-object policy. |
| **Mã thoát có được kiểm tra không?** | Có, theo hợp đồng chương trình. |
| **Output có đúng schema/đủ dữ liệu không?** | Validate ngoài exit code. |
| **Có dùng shell command string với input người dùng?** | Tránh; truyền executable/argv array. |
| **Working directory, PATH, locale rõ không?** | Xác định đúng process và môi trường chạy thật. |
| **Đang redirect tới file?** | Dùng path được phép, không overwrite ngoài ý muốn, quota/rotation. |
| **Có thông tin nhạy cảm trong output?** | Không dump raw logs; giới hạn và redact. |
| **Có retry sau timeout?** | Chỉ khi idempotent/hậu điều kiện được kiểm tra. |
| **Lab có thể treo vô hạn không?** | Không; dùng deadline, dữ liệu giả và chỉ tác động child tự tạo. |

### 26.1. Bảng lựa chọn nhanh theo ngôn ngữ

| Runtime | Output hữu hạn cần capture | Output lớn / streaming | Không cần output |
|---|---|---|---|
| Java | `redirectErrorStream(true)` + drain, hoặc hai readers | Hai stream consumers với giới hạn, hoặc redirect file | `inheritIO()`, `Redirect.DISCARD` nếu phù hợp |
| Python | `subprocess.run(capture_output=True, timeout=...)` | `Popen` + readers/asyncio/file handles, bounded | `DEVNULL` hoặc inherit |
| Node.js | `execFile` với `maxBuffer` hữu hạn | `spawn` + streams/pipeline | `stdio: "ignore"` / `"inherit"` |
| .NET | Hai `ReadToEndAsync()` song song, output nhỏ | Reader async từng chunk, bounded | Không redirect nếu dùng inherit |

Không một API đơn lẻ nào tự bảo đảm **an toàn với dữ liệu vô hạn, process bị treo, descendants, OOM, disk full và bảo mật**. Mỗi workflow phải có các giới hạn phù hợp.

### 26.2. Pseudocode cho lời gọi lệnh đáng tin cậy

~~~text
function runCommand(executable, args, input?, deadline, maxOutputBytes):
    validateExecutableAndArguments()
    child = startWithExplicitStdioPolicy(executable, args)
    stdoutConsumer = startDrain(child.stdout, maxOutputBytes)
    stderrConsumer = startDrain(child.stderr, maxOutputBytes)
    stdinProducer = startFeedAndClose(child.stdin, input)
    try:
        await childExitAndReadersWithDeadline()
        if outputLimitExceeded: fail("too much output")
        if child.exitStatus is unacceptable: fail("command failed")
        if output is incomplete/invalid: fail("bad result")
        return parsedResult
    catch timeout/cancellation/error:
        stopOwnedChildProcessAndDescendantsAsAuthorized()
        finishOrCancelReadersAndProducer()
        recordSafeDiagnostics()
        raise appropriate failure
    finally:
        closeAllOwnedHandles()
~~~

Đây là **pseudocode** mô tả contracts, không phải một đoạn code có thể paste chạy trong Bash/PowerShell. Nó nhấn mạnh ba hoạt động **feed, drain, wait** phải phối hợp, thay vì một chuỗi blocking calls theo thứ tự ngẫu nhiên.

## 27. Tài liệu tham khảo

Các nguồn chính thức dưới đây giúp xác minh hành vi theo đúng OS/runtime và phiên bản:

- [Linux man-pages — pipe(7)](https://man7.org/linux/man-pages/man7/pipe.7.html): dung lượng pipe, blocking/nonblocking, EOF, SIGPIPE/EPIPE và những khác biệt theo Linux.
- [POSIX Shell Command Language — Redirection](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_07): cách áp dụng redirection và file descriptors.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `Popen.wait()` deadlock warning, `communicate()`, `run()`, timeout, `DEVNULL` và `STDOUT`.
- [Java SE — Process](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html): `waitFor()`, `getInputStream()`, `getErrorStream()`, `getOutputStream()` và `destroyForcibly()`.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `inheritIO()`, `Redirect` và `redirectErrorStream`.
- [Node.js — Child process](https://nodejs.org/api/child_process.html): `spawn`, `exec`, `execFile`, `stdio`, `maxBuffer` và lifecycle `close/exit`.
- [Node.js — Stream](https://nodejs.org/api/stream.html): backpressure, `pipeline`, writable `drain`, readable streams.
- [Microsoft Learn — ProcessStartInfo.RedirectStandardOutput](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.redirectstandardoutput): lưu ý deadlock khi đọc output và chờ process.
- [Microsoft Learn — Process.StandardError](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.standarderror): đọc stderr và cảnh báo khi xử lý output tuần tự.
- [Microsoft Learn — Process.WaitForExitAsync](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.waitforexitasync): chờ bất đồng bộ/cancellation theo .NET version.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): PowerShell stream redirection và native command output.

**Phạm vi áp dụng:** Các hệ điều hành, Java/Python/Node/.NET versions có khác biệt API, buffering và process tree handling. Không suy từ một con số pipe capacity trên Linux ra mọi OS. Tài liệu API không thay thế việc đo thực nghiệm tại process và môi trường triển khai.

## 28. Tổng kết

Một ứng dụng có thể gọi chương trình ngoài hoàn toàn hợp lệ nhưng **treo vô hạn** nếu chỉ tạo `stdout=PIPE`/`stderr=PIPE` rồi chờ child thoát mà không đọc. Vì pipes có dung lượng hữu hạn, khi con ghi đủ nhiều bytes, một thao tác write có thể block. Nếu parent chờ con exit, đọc stdout tới EOF trước stderr, hoặc ghi stdin trong khi child không đọc, hệ thống có thể hình thành **vòng chờ không tiến triển**.

**Giải pháp cốt lõi:** Quyết định **stdio policy ngay khi launch**; nếu tạo pipes để capture, **drain stdout và stderr khi child còn chạy**, đồng thời feed/close stdin theo protocol. Chỉ sau đó mới hoàn tất wait, đọc kết quả, kiểm tra exit status và hậu điều kiện.

Java có `ProcessBuilder.inheritIO`, redirect và concurrent readers; Python có `subprocess.run`/`Popen.communicate`; Node.js có `spawn` và streaming listeners; .NET có redirected streams và asynchronous readers. Mỗi giải pháp đều cần thêm timeout, output cap, cancellation, cleanup, process-tree handling và chính sách bảo mật khi vận hành thực tế.

**Ghi nhớ cuối bài:** **Không đợi process kết thúc trong khi giữ một pipe output mà bạn không đọc. Không đọc hai output pipes tuần tự nếu chúng có thể đầy. Không ghi toàn bộ stdin rồi mới bắt đầu đọc output khi giao thức cho phép con ghi lại.** Tổ chức tiến trình theo **feed + drain + await + validate + cleanup** là nền tảng để tích hợp CLI vào ứng dụng an toàn và dễ kiểm chứng.
