# Kiểm tra tham số, biến môi trường, thư mục làm việc và kênh tiêu chuẩn

> **Chương:** Thực hành nền tảng
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài thực hành dùng một chương trình bất kỳ để kiểm tra bốn đầu vào quan trọng khi process khởi chạy: command-line arguments, environment variables, current working directory và standard streams.

## 1. Mục tiêu thực hành

Một chương trình có thể chạy đúng khi được khởi động từ terminal của lập trình viên nhưng thất bại khi chạy từ service manager, scheduler, IDE, container hoặc script triển khai. Nguyên nhân đôi khi không nằm trong thuật toán mà nằm ở cách process nhận đầu vào và giao tiếp với môi trường bên ngoài.

Bài thực hành này giúp bạn kiểm tra có hệ thống:

1. **Tham số dòng lệnh:** chương trình nhận được những argument nào, theo thứ tự nào và với ranh giới chuỗi ra sao.
2. **Biến môi trường:** process kế thừa những giá trị nào, giá trị nào bị override và cấu hình hiệu lực là gì.
3. **Thư mục làm việc:** process bắt đầu ở đâu và các relative path được phân giải như thế nào.
4. **Kênh tiêu chuẩn:** dữ liệu đi vào qua stdin, kết quả đi ra qua stdout, lỗi đi ra qua stderr như thế nào.

Sau khi hoàn thành, bạn có thể tạo một lần chạy có thể tái lập, thu thập đủ bằng chứng để so sánh hai môi trường và xác định khác biệt đến từ launcher, shell, process hay chính chương trình.

## 2. Mô hình đầu vào của một process

Khi một process được tạo, runtime và hệ điều hành thiết lập một số thông tin ban đầu. Mô hình khái quát:

~~~mermaid
flowchart TD
    A[Shell / service / scheduler / IDE] --> B[Khởi tạo process]
    B --> C[Command-line arguments]
    B --> D[Environment variables]
    B --> E[Current working directory]
    B --> F[Standard handles]
    C --> G[Chương trình đang chạy]
    D --> G
    E --> G
    F --> G
    G --> H[stdout]
    G --> I[stderr]
    J[stdin / pipe / file / terminal] --> F
~~~

Bốn nhóm đầu vào có liên quan nhưng độc lập. Ví dụ, đường dẫn được truyền qua argument vẫn có thể là relative path và được phân giải dựa trên current working directory. Một biến môi trường có thể chỉ định file cấu hình, nhưng file đó vẫn cần quyền đọc. stdout có thể là terminal trong lần chạy thủ công và là file hoặc pipe khi chạy qua service.

### 2.1. Phân biệt shell với process

Shell đọc dòng lệnh, xử lý quoting, biến, wildcard, pipe và redirection trước khi yêu cầu hệ điều hành tạo process. Chương trình nhận các argument sau bước xử lý của shell, không nhất thiết nhận nguyên văn dòng lệnh người dùng đã gõ.

Vì vậy, khi điều tra, cần ghi cả command được nhập và danh sách argument thực tế mà process nhận được nếu công cụ cho phép.

### 2.2. Môi trường khởi chạy là một phần của runtime

Process có thể được tạo bởi terminal, service manager, task scheduler, container runtime, orchestrator, IDE hoặc một process cha khác. Mỗi launcher có thể đặt environment, working directory, standard handles và identity khác nhau.

Không giả định process luôn được khởi chạy từ terminal hoặc luôn có stdin tương tác.

## 3. Kiểm tra command-line arguments

Command-line arguments là các chuỗi đầu vào được truyền cho process lúc khởi chạy. Chương trình có thể dùng chúng để chọn chế độ chạy, đường dẫn file, mức log, endpoint hoặc hành vi cụ thể.

### 3.1. Argument là các phần tử riêng biệt

Ví dụ, một lần chạy có ý nghĩa như sau:

~~~text
runtime-probe --mode inspect --input 'sample data.txt' --verbose
~~~

Chương trình dự kiến nhận các phần tử argument tương ứng:

| Vị trí minh họa | Giá trị |
|---|---|
| 1 | `--mode` |
| 2 | `inspect` |
| 3 | `--input` |
| 4 | `sample data.txt` |
| 5 | `--verbose` |

Tên chương trình hoặc phần tử đầu tiên có được tính trong danh sách argument hay không phụ thuộc API/runtime. Khi đọc tài liệu của một nền tảng, hãy xác định rõ quy ước đó.

Dấu nháy trong ví dụ giúp shell giữ khoảng trắng trong một argument. Dấu nháy thường không trở thành một phần của giá trị argument sau khi shell xử lý.

### 3.2. Kiểm tra ranh giới argument

Chạy thử các trường hợp:

- Một argument đơn giản không có khoảng trắng.
- Một argument có khoảng trắng.
- Argument rỗng nếu ứng dụng có hỗ trợ.
- Đường dẫn có khoảng trắng hoặc ký tự Unicode.
- Giá trị bắt đầu bằng dấu gạch ngang.
- Nhiều argument có cùng tên option.

Không chỉ kiểm tra chuỗi hiển thị. Hãy xác minh số lượng argument, thứ tự và giá trị từng phần tử. Hai lệnh nhìn gần giống nhau có thể tạo ra danh sách argument khác nhau.

### 3.3. Quoting và escaping phụ thuộc shell

Shell có quy tắc quoting riêng. POSIX shell, PowerShell và Windows Command Prompt không xử lý mọi chuỗi theo cùng một cách. Một số runtime trên Windows còn phải phân tích command-line string thành argument theo quy tắc riêng của runtime.

Ví dụ POSIX shell:

~~~sh
./runtime-probe --input 'data files/input one.txt' --label 'nightly run'
~~~

Ví dụ PowerShell:

~~~powershell
.\runtime-probe.exe --input 'data files/input one.txt' --label 'nightly run'
~~~

Dùng quoting phù hợp với shell đang chạy. Không sao chép nguyên cú pháp từ một shell sang shell khác mà chưa kiểm tra danh sách argument cuối cùng.

### 3.4. Dấu phân cách kết thúc option

Nhiều command-line parser quy ước `--` là dấu kết thúc option. Các phần tử sau nó được xem là positional argument, kể cả khi bắt đầu bằng dấu gạch ngang. Đây là quy ước phổ biến chứ không phải mọi chương trình đều bắt buộc hỗ trợ; hãy kiểm tra contract của ứng dụng.

~~~sh
./runtime-probe --mode inspect -- -input-file
~~~

### 3.5. Giá trị thiếu, lặp và không hợp lệ

Một parser tốt cần có quy tắc rõ cho option không có value, option lặp, option không biết, giá trị sai kiểu và giá trị ngoài phạm vi. Hãy kiểm tra chương trình có báo lỗi rõ ràng, trả exit status phù hợp và tránh tiếp tục với cấu hình nửa đúng hay không.

### 3.6. Đường dẫn trong argument

Argument có thể là absolute path hoặc relative path. Nếu là relative path, cần kiểm tra process sẽ phân giải nó dựa trên working directory nào. Không suy ra rằng path tương đối với vị trí executable hoặc vị trí file script trừ khi ứng dụng định nghĩa rõ như vậy.

## 4. Kiểm tra environment variables

Environment variables là các cặp tên/giá trị được cung cấp cho process khi khởi chạy. Chúng thường dùng để cấu hình chế độ chạy, endpoint, locale, thư mục dữ liệu, proxy hoặc mức logging.

### 4.1. Process kế thừa environment từ đâu?

Khi tạo process, launcher thường cung cấp một environment block. Process nhận một bản environment ban đầu theo cơ chế của nền tảng. Các thay đổi environment bên trong process thường không tự động cập nhật environment của process cha hoặc các process đã được tạo trước đó.

Một process con mới có thể nhận environment đã được process cha sửa đổi trước thời điểm tạo con. Vì vậy, hãy xác định process nào đặt biến, biến được đặt lúc nào và process nào thực sự nhận giá trị đó.

### 4.2. Kiểm tra giá trị hiệu lực

Không chỉ kiểm tra biến có tồn tại. Cần ghi nhận tên biến chính xác, có được định nghĩa hay không, giá trị hiệu lực sau khi launcher và cấu hình override, nguồn thiết lập và trường hợp giá trị rỗng hoặc có khoảng trắng đầu/cuối.

Ví dụ POSIX shell:

~~~sh
printenv APP_MODE
~~~

Ví dụ PowerShell:

~~~powershell
$env:APP_MODE
Get-Item Env:APP_MODE
~~~

Lệnh kiểm tra ở shell chỉ cho biết environment của shell hiện tại. Để biết process service nhận gì, cần kiểm tra service configuration hoặc dùng diagnostic của chính process; không mặc định shell tương tác và service có cùng environment.

### 4.3. Environment có thể được override

Một giá trị có thể đến từ nhiều nguồn. Ví dụ, shell đặt `APP_MODE=dev`, service manager đặt `APP_MODE=production`, còn application config có default `local`. Giá trị hiệu lực phụ thuộc quy tắc ưu tiên mà ứng dụng và launcher định nghĩa.

Hãy lập bảng nguồn và thứ tự ưu tiên. Nếu không biết thứ tự, thay đổi từng nguồn trong môi trường thử nghiệm và quan sát giá trị process thực sự sử dụng.

### 4.4. Tên biến và khác biệt nền tảng

Tên environment variable thường được quy ước viết hoa và dùng dấu gạch dưới, nhưng đây là convention chứ không phải yêu cầu phổ quát. Trên hệ thống POSIX, tên biến phân biệt chữ hoa/chữ thường; trên Windows, tên environment variable thường không phân biệt case. Điều này có thể khiến cấu hình hoạt động ở một OS nhưng thất bại ở OS khác.

Giá trị environment về cơ bản là dữ liệu dạng chuỗi theo cơ chế nền tảng. Ứng dụng phải tự parse số, boolean, danh sách hoặc path và xử lý trường hợp sai định dạng.

### 4.5. Biến môi trường không phải kho bí mật an toàn

Environment có thể bị lộ qua process inspection, diagnostic report, crash dump, log hoặc công cụ quản trị. Tránh đặt credential lâu dài vào biến môi trường nếu nền tảng có secret store hoặc cơ chế cấp credential phù hợp hơn.

Không dump toàn bộ environment vào log để debug. Chỉ in allowlist biến không nhạy cảm; với secret, ghi nhận tên biến hoặc trạng thái đã được cấu hình mà không in giá trị.

### 4.6. Thực hành kiểm tra environment

1. Chọn một biến không nhạy cảm như `APP_MODE`.
2. Đặt giá trị trong shell hoặc launcher.
3. Khởi chạy process và quan sát giá trị mà ứng dụng báo cáo.
4. Thay giá trị rồi khởi chạy process mới.
5. So sánh process cũ và process mới để hiểu environment được chụp tại thời điểm tạo process.
6. Thử trường hợp biến không tồn tại, rỗng, có khoảng trắng và sai kiểu.

## 5. Kiểm tra current working directory

Current working directory (CWD) là thư mục làm việc hiện tại của process. Nhiều API file system phân giải relative path dựa trên CWD.

### 5.1. CWD khác vị trí executable

CWD không nhất thiết là thư mục chứa binary, script hoặc file cấu hình. Launcher có thể đặt CWD ở thư mục home, thư mục service, thư mục tạm hoặc một vị trí khác.

Ví dụ, cùng một chương trình mở `data/input.txt`: nếu CWD là `/srv/app`, path được phân giải thành `/srv/app/data/input.txt`; nếu CWD là `/`, nó có thể thành `/data/input.txt`. Kết quả khác nhau dù argument không đổi.

### 5.2. Kiểm tra CWD

POSIX shell:

~~~sh
pwd
~~~

PowerShell:

~~~powershell
Get-Location
~~~

Đây là CWD của shell hiện tại. Khi kiểm tra process đã chạy, hãy dùng diagnostic của process hoặc công cụ hệ điều hành để đọc CWD thực tế của process đó.

### 5.3. Relative path và absolute path

Absolute path xác định vị trí từ root hoặc volume theo quy tắc của OS. Relative path cần một base directory. Hãy xác định base directory cho từng path: argument, config file, log file, temporary file và file dữ liệu.

Một ứng dụng có thể cố ý phân giải config tương đối với executable nhưng dữ liệu tương đối với CWD. Không gộp các quy tắc này thành một giả định chung.

### 5.4. Permission và mount

CWD tồn tại chưa đủ để process sử dụng được. Process cần quyền traverse thư mục, quyền đọc/ghi phù hợp và mount phải có mặt trong namespace của process. Service account hoặc container có thể nhìn thấy filesystem khác với terminal.

### 5.5. Launcher có thể đặt CWD

Script, service manager, scheduler, IDE và container runtime có thể đặt CWD trước khi khởi chạy. Ghi lại cấu hình đó trong reproduction recipe. Nếu chương trình phụ thuộc vào CWD, hãy khai báo rõ thay vì dựa vào thư mục tình cờ của launcher.

### 5.6. Thực hành kiểm tra CWD

1. Chạy chương trình từ thư mục dự án.
2. Chạy lại từ một thư mục khác bằng absolute path tới executable.
3. Dùng cùng relative path và quan sát kết quả.
4. Chuyển relative path thành absolute path rồi so sánh.
5. Thử dưới service account hoặc container có working directory riêng trong môi trường thử nghiệm.

## 6. Kiểm tra standard input, output và error

Nhiều process được tạo với ba kênh tiêu chuẩn:

| Kênh | Vai trò | Nguồn/đích thường gặp |
|---|---|---|
| `stdin` | Dữ liệu đi vào process | Terminal, file, pipe hoặc stream do launcher cấp |
| `stdout` | Kết quả thông thường | Terminal, file, pipe hoặc collector |
| `stderr` | Chẩn đoán và thông báo lỗi | Terminal, file riêng hoặc collector |

Đây là các handle/descriptor được process nhận khi khởi chạy. Chúng không nhất thiết là terminal; có thể được nối tới file, pipe, socket hoặc thiết bị khác.

### 6.1. Kiểm tra stdin

Chương trình có thể đọc dữ liệu từ stdin đến EOF, đọc từng dòng hoặc chờ tương tác. Nếu launcher không cấp terminal, thao tác chờ nhập liệu có thể treo hoặc nhận EOF ngay lập tức.

Ví dụ đưa file vào stdin trên POSIX shell:

~~~sh
./runtime-probe < input.txt
~~~

Ví dụ PowerShell:

~~~powershell
Get-Content input.txt | .\runtime-probe.exe
~~~

Hai cách truyền dữ liệu này không phải lúc nào cũng tương đương về encoding, newline, buffering và kiểu stream. Cần kiểm tra contract của chương trình và shell.

### 6.2. Phân biệt stdout và stderr

stdout thường dành cho kết quả mà chương trình hoặc pipeline tiếp theo xử lý. stderr thường dành cho thông báo tiến trình, warning và error. Nếu ghi diagnostic vào stdout, chương trình phía sau có thể đọc nhầm nội dung đó như dữ liệu.

Hãy kiểm tra một lần chạy thành công và một lần chạy lỗi: kết quả nào xuất hiện trên stdout, nội dung nào xuất hiện trên stderr, exit status là bao nhiêu.

### 6.3. Redirect output

Ví dụ POSIX shell:

~~~sh
./runtime-probe > result.txt 2> error.txt
~~~

Lệnh trên tách stdout và stderr thành hai file. Thứ tự redirection có ý nghĩa. Trong POSIX shell, cú pháp chuyển stderr tới đích stdout hiện tại sẽ cho kết quả khác với việc đổi đích stdout trước rồi mới chuyển stderr.

Ví dụ PowerShell:

~~~powershell
.\runtime-probe.exe 1> result.txt 2> error.txt
~~~

PowerShell có các stream riêng của shell ngoài stdout/stderr native của process. Với chương trình native, cần hiểu phiên bản PowerShell và quy tắc chuyển đổi stream trước khi kết luận hai lệnh redirect có cùng semantics.

### 6.4. Pipe và backpressure

Khi stdout được nối tới pipe, process ghi dữ liệu có thể phải chờ nếu consumer đọc chậm hoặc ngừng đọc. Pipe có buffer hữu hạn. Một pipeline bị treo có thể do producer đang block khi ghi, trong khi consumer đang chờ điều kiện khác.

Kiểm tra cả hai đầu pipe, tốc độ đọc/ghi, exit status và cách lỗi được truyền qua pipeline. Một số shell có quy tắc riêng để giữ hoặc tổng hợp exit status của nhiều lệnh trong pipeline.

### 6.5. Buffering và flush

stdout nối tới terminal có thể được buffer khác với stdout nối tới file hoặc pipe. Vì vậy, dòng log có thể xuất hiện ngay trong terminal nhưng chỉ xuất hiện muộn trong file. Khi process crash hoặc bị kill, dữ liệu còn trong user-space buffer có thể chưa được flush.

stderr thường được cấu hình ít buffer hơn stdout trong nhiều runtime, nhưng không nên dựa vào giả định phổ quát. Hãy kiểm tra buffering và flush behavior của ứng dụng/runtime cụ thể.

### 6.6. Encoding và newline

Terminal, file và pipe có thể dùng encoding hoặc newline convention khác nhau. Ký tự Unicode, byte không hợp lệ và newline CRLF/LF có thể làm parser nhận dữ liệu khác. Ghi rõ encoding và định dạng input/output trong reproduction recipe.

### 6.7. Exit status

Exit status thường cho biết process hoàn tất thành công hay thất bại theo quy ước của chương trình và OS. Không chỉ xem nội dung stdout; hãy ghi lại exit code, stderr và trạng thái pipeline. Một process có thể in kết quả một phần rồi vẫn kết thúc với lỗi.

## 7. Quy trình kiểm tra một lần chạy có thể tái lập

Dùng cùng một executable/package và cùng input trong mọi lần so sánh. Chỉ thay một yếu tố mỗi lần để biết khác biệt nào làm hành vi thay đổi.

### 7.1. Ghi nhận baseline

Trước khi chạy, ghi lại version/build ID hoặc digest của executable/package, command line chính xác, danh sách argument mong đợi, các environment variable không nhạy cảm, CWD thực tế, nguồn stdin, đích stdout/stderr, user/identity, quyền file, resource limit và exit status.

### 7.2. Chạy một lần cơ sở

Chạy chương trình với input nhỏ, có thể kiểm soát. Thu riêng stdout và stderr, ghi exit code, không chỉ dựa vào thông báo trên terminal.

### 7.3. Thay đổi từng đầu vào

Lặp lại lần chạy với từng thay đổi:

1. Thêm hoặc bỏ một argument.
2. Thay một environment variable.
3. Đổi CWD.
4. Đổi stdin từ terminal sang file hoặc pipe.
5. Đổi stdout/stderr từ terminal sang file.
6. Thử một lần chạy thành công và một lần chạy lỗi có kiểm soát.

Giữ các yếu tố khác cố định. Nếu thay argument, environment và CWD cùng lúc, bạn sẽ khó xác định yếu tố gây ra khác biệt.

### 7.4. So sánh kết quả

So sánh nội dung stdout, stderr, exit code, file được tạo, thời gian chạy và side effect. Nếu output khác, kiểm tra liệu khác biệt có đến từ encoding, newline, buffering hoặc timestamp hay không trước khi kết luận logic chương trình khác.

### 7.5. Ghi reproduction recipe

Một reproduction recipe nên có command, shell/launcher, CWD, allowlist environment, stdin fixture, đích stdout/stderr, exit code mong đợi và cleanup. Không ghi secret hoặc dữ liệu production vào recipe.

## 8. Ví dụ thực hành kết hợp

Giả sử có một chương trình minh họa tên `runtime-probe`. Đây là tên giả định để trình bày cách chạy; thay bằng executable hoặc chương trình đang được kiểm tra. Chương trình được giả định hỗ trợ `--mode`, `--input` và đọc dữ liệu từ stdin nếu không có input file.

### 8.1. POSIX shell

~~~sh
cd /srv/runtime-lab
APP_MODE=diagnostic ./runtime-probe --mode inspect --input 'fixtures/input file.txt' < fixtures/stdin.txt > result.txt 2> error.txt
status=$?
echo exit_status=$status
~~~

Trong ví dụ này:

- `cd` đặt CWD cho lần chạy.
- `APP_MODE=diagnostic` cung cấp environment cho process được khởi chạy bởi lệnh đó.
- `--mode` và `--input` là arguments.
- `<` nối file vào stdin.
- `>` ghi stdout vào file kết quả.
- `2>` ghi stderr vào file lỗi.
- `$?` lưu exit status của lệnh vừa chạy.

### 8.2. PowerShell

~~~powershell
Push-Location C:/runtime-lab
$env:APP_MODE = 'diagnostic'
Get-Content -Raw 'fixtures/stdin.txt' | ./runtime-probe.exe --mode inspect --input 'fixtures/input file.txt' 1> result.txt 2> error.txt
$code = $LASTEXITCODE
Write-Output ('exit_status=' + $code)
Pop-Location
~~~

Trong ví dụ này, `Push-Location`/`Pop-Location` quản lý CWD của shell, `$env:APP_MODE` đặt environment cho process con và `$LASTEXITCODE` lấy exit code của chương trình native gần nhất. Pipeline `Get-Content -Raw` chuyển nội dung file vào stdin qua cơ chế PowerShell; encoding và cách chuyển dữ liệu có thể khác cách redirect byte trực tiếp trong POSIX shell.

Nếu cần khôi phục environment ban đầu sau thử nghiệm, lưu giá trị cũ trước khi thay đổi và đặt lại hoặc xóa biến sau khi chạy. Ví dụ này dùng một biến không nhạy cảm; không dùng credential thật trong bài thực hành.

## 9. Khoanh vùng theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Bằng chứng cần thu thập |
|---|---|---|
| Argument sai hoặc thiếu | Shell quoting và option parser | Số lượng, thứ tự và giá trị argument |
| Không tìm thấy file | CWD, relative path và permission | CWD thực tế, path đã resolve, identity |
| Cấu hình khác giữa terminal và service | Environment của launcher | Giá trị allowlist và nguồn thiết lập |
| Chương trình chờ vô hạn | stdin, EOF và pipe | Loại handle, input fixture, process state |
| Kết quả lẫn thông báo lỗi | stdout/stderr và redirection | Hai output stream riêng |
| Output xuất hiện muộn | Buffering và flush | Destination, exit code và thời điểm ghi |
| Pipeline bị treo | Producer/consumer và pipe buffer | Tốc độ đọc/ghi và trạng thái process |
| Ký tự hoặc parser sai | Encoding, newline và locale | Encoding đầu vào và newline convention |
| Có output nhưng lệnh thất bại | Exit status | Exit code của process và pipeline |

### 9.1. Thứ tự kiểm tra nhanh

Khi một lần chạy không giống kỳ vọng, kiểm tra theo thứ tự:

1. Executable/package có đúng phiên bản không?
2. Process nhận đúng argument chưa?
3. Environment hiệu lực có đúng không?
4. CWD và path được resolve có đúng không?
5. stdin có dữ liệu và kết thúc đúng cách không?
6. stdout/stderr có được nối tới đúng nơi không?
7. Exit status và lỗi có được ghi nhận không?
8. Identity, permission và resource limit có khác môi trường đối chiếu không?

## 10. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Dòng lệnh nhìn đúng thì argument chắc chắn đúng. | Shell xử lý quoting và escaping trước khi tạo process. |
| Environment của terminal giống environment của service. | Launcher có thể cung cấp environment khác. |
| CWD luôn là thư mục chứa executable. | Launcher quyết định CWD; relative path thường dựa vào CWD. |
| stdout luôn là terminal. | stdout có thể là file, pipe hoặc collector. |
| Có output nghĩa là process thành công. | Cần kiểm tra exit status và stderr. |
| In toàn bộ environment giúp debug đầy đủ hơn. | Có thể làm lộ token, password và dữ liệu nhạy cảm. |

## 11. Checklist kiểm tra một process

Trước khi so sánh hai lần chạy, hãy xác nhận:

1. Executable hoặc package có đúng version/build ID không?
2. Shell hoặc launcher nào tạo process?
3. Danh sách argument thực tế có đúng số lượng, thứ tự và giá trị không?
4. Khoảng trắng, dấu nháy, ký tự Unicode và argument rỗng đã được kiểm tra chưa?
5. Environment variable nào được sử dụng và giá trị hiệu lực là gì?
6. Có nguồn override nào từ service, container hoặc process cha không?
7. Có tránh ghi secret vào log và diagnostic không?
8. CWD thực tế của process là gì?
9. Relative path được resolve từ base directory nào?
10. Identity và permission có cho phép truy cập file không?
11. stdin là terminal, file, pipe hay EOF?
12. stdout và stderr đang được nối tới đâu?
13. Redirection có tách kết quả và lỗi đúng cách không?
14. Encoding, newline và buffering có ảnh hưởng không?
15. Exit code của process và pipeline là bao nhiêu?
16. Input, command và điều kiện chạy có được lưu thành reproduction recipe không?

## 12. Bài tập vận dụng

### Bài 1 — Argument có khoảng trắng

Chạy một chương trình với argument chứa khoảng trắng. Xác minh số lượng và giá trị argument mà process nhận được trong POSIX shell và PowerShell. Giải thích vì sao dấu nháy không nhất thiết xuất hiện trong giá trị cuối.

### Bài 2 — Option bắt đầu bằng dấu gạch ngang

Truyền một tên file bắt đầu bằng dấu gạch ngang. Tìm hiểu parser có hỗ trợ dấu phân cách kết thúc option hay cần cách truyền path khác.

### Bài 3 — Environment inheritance

Đặt APP_MODE thành hai giá trị khác nhau rồi khởi chạy hai process mới. So sánh environment mà mỗi process nhận được. Giải thích vì sao đổi biến trong shell không tự thay đổi process đã chạy.

### Bài 4 — Working directory

Chạy cùng executable từ hai thư mục khác nhau và truyền cùng một relative path. Ghi lại CWD, path sau khi resolve và kết quả mở file. Sau đó chạy lại bằng absolute path.

### Bài 5 — stdin và EOF

Chạy chương trình một lần với stdin tương tác, một lần với file và một lần với pipe. Quan sát chương trình kết thúc khi nào, xử lý EOF ra sao và có bị chờ vô hạn không.

### Bài 6 — stdout, stderr và exit code

Tạo một lần chạy thành công và một lần chạy lỗi có kiểm soát. Redirect stdout và stderr sang hai file riêng, ghi exit code và giải thích vì sao nội dung có thể xuất hiện ở một stream dù process thất bại.

### Bài 7 — Pipeline bị treo

Tạo pipeline có producer phát nhiều dữ liệu và consumer đọc chậm. Quan sát backpressure và mô tả cách xác định process nào đang block. Không dùng dữ liệu nhạy cảm.

### Bài 8 — Tái lập lỗi giữa hai launcher

Chạy cùng package từ terminal và từ một launcher khác như service, scheduler hoặc IDE trong môi trường thử nghiệm. So sánh argument, environment, CWD, stdin/stdout/stderr, identity và exit status. Viết reproduction recipe nêu rõ khác biệt gây ra kết quả.

## 13. Kết luận

Command-line arguments, environment variables, current working directory và standard streams là một phần của điều kiện khởi chạy process. Chúng có thể khác giữa terminal, service manager, scheduler, IDE và container dù executable giống nhau. Muốn điều tra đáng tin cậy, cần kiểm tra giá trị thực tế mà process nhận, không chỉ nhìn dòng lệnh hoặc cấu hình dự kiến.

Một lần chạy có thể tái lập cần giữ cố định executable và input, ghi nhận argument, environment, CWD, stdin/stdout/stderr và exit status, rồi thay từng yếu tố để tìm nguyên nhân. Khi làm đúng quy trình, nhiều lỗi tưởng như khó hiểu sẽ trở thành khác biệt đầu vào có thể quan sát, so sánh và kiểm chứng.
