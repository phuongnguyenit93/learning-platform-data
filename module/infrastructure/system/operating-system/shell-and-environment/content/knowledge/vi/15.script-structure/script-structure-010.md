# CRLF, LF, BOM và lỗi trình thông dịch

## 1. Vấn đề: file trông đúng nhưng không chạy được

Một Bash script có nội dung nhìn thấy như sau:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

Trên máy phát triển, lệnh <code>./hello.sh</code> chạy được. Khi file được đưa sang Linux CI, cùng lệnh có thể báo:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

Hoặc một file khác xuất hiện thông báo tương tự:

~~~text
./hello.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

Trong editor, cả hai file có thể trông bình thường. Nguyên nhân nằm ở **byte thật**: CRLF làm ký tự carriage return lọt vào tên interpreter; BOM ở đầu file có thể khiến hệ điều hành không nhận ra shebang. Khi gọi trình thông dịch tường minh, một số triệu chứng biến mất nhưng ký tự CR hoặc BOM còn trong nội dung vẫn có thể gây lỗi khác.

Bài học thuộc chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu CRLF, LF, BOM và cách trình thông dịch nhận file giúp bạn làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline, mã thoát, PATH và các tình huống chạy Bash/PowerShell trên CI hoặc scheduler. Mục tiêu không phải chỉ “sửa file cho chạy được”, mà là **xác định đúng tầng lỗi và giữ nguyên nội dung mong muốn**.

Sau bài này, bạn có thể:

- Nhận diện LF (<code>0A</code>), CRLF (<code>0D 0A</code>) và UTF-8 BOM (<code>EF BB BF</code>) bằng cách xem byte.
- Giải thích cơ chế Unix shebang và tại sao <code>#!</code> phải ở đầu file khi chạy trực tiếp.
- Phân biệt lỗi <code>bash\r</code>, <code>/bin/bash^M</code>, <code>$'\r': command not found</code> và lỗi BOM.
- Hiểu khác nhau giữa <code>./script.sh</code>, <code>bash ./script.sh</code> và <code>sh ./script.sh</code>.
- Chẩn đoán và chuyển đổi line endings/encoding có kiểm tra, tránh thao tác phá hủy file khác.
- Giải thích khác biệt Windows PowerShell 5.1 và PowerShell 7+ về encoding script.
- Thiết lập quy ước file cho editor, Git và CI; kiểm tra mã thoát chính xác.

## 2. Phân biệt ba tầng: byte, hệ điều hành, interpreter

Mỗi lần chạy script, có thể có ba nhóm xử lý:

1. **Đọc byte của file:** BOM, encoding, CR, LF có nằm đúng vị trí không?
2. **Chọn chương trình thực thi:** shell yêu cầu OS chạy file trực tiếp hay khởi chạy Bash/PowerShell trước?
3. **Parser của interpreter:** chương trình được chọn đọc những byte đó như mã Bash, POSIX sh hay PowerShell?

~~~mermaid
flowchart TD
    A["File script: encoding, BOM, newline"] --> B{"Lệnh dùng để khởi chạy"}
    B -->|"./job.sh"| C["Unix exec: quyền + shebang"]
    B -->|"bash ./job.sh"| D["Bash được gọi tường minh"]
    B -->|"pwsh -File ./job.ps1"| E["PowerShell được gọi tường minh"]
    C --> F["Interpreter do shebang chọn nếu hợp lệ"]
    F --> G["Parser nhận nội dung file"]
    D --> G
    E --> G
    G --> H["Thực thi / lỗi cú pháp / mã thoát"]
~~~

Lỗi <code>bad interpreter</code> có thể xảy ra **trước khi Bash kịp đọc các dòng script**. Trái lại, lỗi <code>$'\r': command not found</code> có thể xuất hiện khi **Bash đã mở file** và coi CR trong mã là một phần token.

Đổi quyền thực thi không xóa BOM. Thay PATH không đổi byte CR. Gọi Bash tường minh có thể bỏ qua lỗi chọn interpreter tại shebang nhưng không tự chuyển CRLF thành LF. Cần chọn cách sửa phù hợp với đúng tầng gây lỗi.

## 3. LF và CRLF là byte nào?

Dấu kết thúc dòng phổ biến:

| Tên | Byte hex | Dạng escape | Thường gặp |
| --- | --- | --- | --- |
| LF – line feed | <code>0A</code> | <code>\n</code> | Unix/Linux, nhiều repository |
| CR – carriage return | <code>0D</code> | <code>\r</code> | Ký tự điều khiển, thành phần của CRLF |
| CRLF | <code>0D 0A</code> | <code>\r\n</code> | Nhiều file văn bản Windows |

Hai file cùng hiển thị chữ <code>OK</code> có thể chứa:

~~~text
LF:    4F 4B 0A
CRLF:  4F 4B 0D 0A
~~~

Tự quan sát trong Bash trên Unix có <code>od</code>:

~~~bash
printf 'A\nB\n' | od -An -tx1
printf 'A\r\nB\r\n' | od -An -tx1
~~~

Giá trị tương ứng:

~~~text
41 0a 42 0a
41 0d 0a 42 0d 0a
~~~

Editor có thể vẽ CRLF và LF cùng một dấu xuống dòng, nhưng trình thông dịch không nhất thiết bỏ qua CR.

### 3.1. Line ending không phải character encoding

Một file có thể là UTF-8 **không BOM** và dùng LF; vẫn có thể là UTF-8 **không BOM** nhưng dùng CRLF. Một file UTF-16 LE có BOM cũng có thể dùng CRLF. Vì vậy hai câu “file mã hóa UTF-8” và “file dùng LF” trả lời **hai câu hỏi độc lập**.

Nếu script có CRLF ở shebang, yêu cầu “chuyển encoding sang UTF-8” mà vẫn giữ CRLF có thể **không sửa được lỗi**. Ngược lại, nếu script bị đọc sai ký tự Unicode vì encoding, chỉ đổi CRLF sang LF sẽ không giải quyết được việc giải mã.

## 4. BOM là gì? Nhận diện bằng byte thay vì nhìn chữ

**BOM** (byte order mark) là một chuỗi byte có thể đứng ở đầu file để giúp nhận diện encoding. Các dấu thường gặp:

| Dạng văn bản | Byte đầu |
| --- | --- |
| UTF-8 có BOM | <code>EF BB BF</code> |
| UTF-16 little-endian có BOM | <code>FF FE</code> |
| UTF-16 big-endian có BOM | <code>FE FF</code> |
| UTF-8 không BOM | Không có tiền tố BOM; byte đầu là nội dung file |

Đối với Bash script Unix:

~~~bash
#!/usr/bin/env bash
~~~

nếu được lưu UTF-8 **không BOM**, byte đầu thường là:

~~~text
23 21 2f 75 73 72 2f 62 69 6e 2f 65 6e 76 ...
 #  !  /  u  s  r  /  b  i  n  /  e  n  v
~~~

Nếu thêm UTF-8 BOM:

~~~text
ef bb bf 23 21 2f 75 73 72 ...
         #  !
~~~

Trình soạn thảo có thể **ẩn BOM** và hiển thị đúng một dòng shebang. Nhưng ở tầng kernel, file **không còn bắt đầu bằng hai byte <code>23 21</code>** như cơ chế shebang mong đợi.

UTF-8 không bắt buộc BOM; BOM không phải thước đo file “chuẩn hơn” hay “an toàn hơn”. Tùy công cụ, có trường hợp cần BOM để nhận diện Unicode và trường hợp cần loại BOM để chạy Unix script trực tiếp. Không xóa BOM đại trà khỏi mọi loại file.

## 5. Unix shebang hoạt động thế nào khi chạy trực tiếp?

Trên hệ Unix hỗ trợ shebang, một script có quyền phù hợp:

~~~bash
#!/usr/bin/env bash
printf 'Running\n'
~~~

được gọi bằng:

~~~bash
./job.sh
~~~

thường trải qua:

1. Shell yêu cầu OS thực thi đường dẫn <code>./job.sh</code>.
2. OS kiểm tra quyền và định dạng file.
3. Nếu hai byte đầu là <code>#!</code>, OS nhận đường dẫn interpreter và đối số shebang theo quy tắc hệ thống.
4. Interpreter đó được khởi chạy để thực thi file.

Những điều kiện cần kiểm tra:

- **File có quyền execute** và đường dẫn/thư mục/mount cho phép thực thi.
- Shebang **đứng ngay đầu file**, không có BOM hoặc ký tự nào đứng trước.
- Đường dẫn interpreter có thật; nếu dùng <code>/usr/bin/env bash</code>, công cụ <code>env</code> và Bash trong PATH phải khả dụng.
- Dòng shebang không có CR bị diễn giải vào tên chương trình.

Một số shell có cơ chế fallback khi OS trả lỗi định dạng thực thi <code>ENOEXEC</code>, tức thử đọc file như shell script. Hành vi này phụ thuộc shell và ngữ cảnh, **không phải cam kết rằng file thiếu shebang hợp lệ luôn chạy được**. Đối với CI, hãy chọn đường đi rõ ràng và kiểm chứng đúng OS.

## 6. Lỗi /usr/bin/env tìm bash kèm ký tự CR

Giả sử shebang của file có byte tương đương:

~~~text
#!/usr/bin/env bash\r\n
~~~

Trong file thật, <code>\r\n</code> ở trên đại diện cho byte <code>0D 0A</code>, không phải bốn ký tự in ra. Với cơ chế shebang của nhiều hệ Unix, tham số mà <code>env</code> nhận có thể là **<code>bash</code> cộng thêm byte CR**. Hệ thống tìm tên lệnh không tồn tại này và báo:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

Cách biểu diễn byte CR trong log phụ thuộc bản <code>env</code>, locale và terminal: có thể hiện <code>\r</code>, <code>^M</code>, hoặc làm con trỏ quay về đầu dòng. Hãy xem byte thay vì phỏng đoán theo cách thông báo được trình bày.

### 6.1. Vì sao sửa PATH không đúng trọng tâm?

Kiểm tra:

~~~bash
command -v bash
bash --version
od -An -tx1 -N 64 ./job.sh
~~~

Nếu Bash bình thường có trên PATH mà ở cuối dòng đầu file lại có <code>0d 0a</code>, vấn đề không phải thiếu chương trình <code>bash</code>, mà là **ký tự CR trong tham số interpreter**. Chỉ thêm đường dẫn Bash vào PATH không tạo ra một chương trình có tên <code>bash\r</code>.

### 6.2. Trường hợp env khác nhau theo nền tảng

Không phải mọi hệ Unix đều có <code>/usr/bin/env</code> ở cùng vị trí hoặc hỗ trợ những tùy chọn shebang dài giống nhau. Cũng cần phân biệt lỗi đường dẫn <code>/usr/bin/env</code> không tồn tại với lỗi <code>env</code> chạy rồi nhưng không tìm thấy tên <code>bash\r</code>. Thông báo đầy đủ và byte file giúp xác định đúng bên gây lỗi.

## 7. Lỗi /bin/bash^M: bad interpreter

Khi shebang dùng đường dẫn tuyệt đối:

~~~bash
#!/bin/bash
~~~

nhưng kết thúc bằng CRLF, hệ Unix có thể thử thực thi interpreter mang tên <code>/bin/bash</code> **kèm CR**:

~~~text
/bin/bash\r
~~~

Thông báo thường thấy:

~~~text
./job.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

Điều này khác lỗi thiếu quyền thực thi. Nếu file không có execute bit, shell có thể báo <code>Permission denied</code> trước khi đến bước nhận diện interpreter.

Đừng chỉ thay <code>#!/bin/bash</code> thành <code>#!/usr/bin/env bash</code> khi file vẫn CRLF: CR có thể tiếp tục lọt vào tên <code>bash</code>. Cần sửa **line ending**, sau đó kiểm tra quyền và interpreter.

## 8. BOM ở trước shebang tạo lỗi ra sao?

Nếu ba byte đầu là:

~~~text
ef bb bf 23 21 ...
~~~

kernel Unix thường **không nhận ra shebang** vì <code>#!</code> không ở byte 0. Tùy shell/OS:

- Lời gọi trực tiếp có thể thất bại với lỗi định dạng thực thi.
- Một số shell có thể fallback và thử parse file như script, khiến BOM nằm ở đầu token dòng thứ nhất và báo <code>command not found</code>.
- Một launcher không có fallback có thể dừng ngay.

Ví dụ đầu file UTF-8 có BOM nhưng hiển thị như shebang bình thường có thể gây thông báo tương tự:

~~~text
line 1: $'\357\273\277#!/usr/bin/env': command not found
~~~

Không mặc định tất cả shell cho cùng thông báo. Điều quan trọng là **BOM đứng trước <code>#!</code> làm sai vị trí nhận diện của Unix shebang**.

### 8.1. BOM và CRLF có thể cùng tồn tại

Một file có thể vừa bắt đầu bằng <code>ef bb bf</code>, vừa kết thúc dòng đầu bằng <code>0d 0a</code>. Nếu chỉ bỏ BOM, lỗi <code>bash\r</code> có thể lộ ra; nếu chỉ sửa CRLF, shebang vẫn không nằm đúng hai byte đầu.

Hãy kiểm tra **hai vị trí**: byte đầu file và byte cuối dòng shebang. Không kết luận sau khi sửa một triệu chứng riêng lẻ.

### 8.2. UTF-16 LE không trở thành Bash script chỉ vì chmod

File UTF-16 LE có BOM thường bắt đầu:

~~~text
ff fe 23 00 21 00 2f 00 ...
~~~

Các byte <code>00</code> xen giữa ký tự là dấu hiệu encoding khác UTF-8. Kernel không nhận dòng shebang UTF-16 như shebang ASCII thông thường, và Bash không tự đọc file UTF-16 rồi chuyển thành mã shell. Cần chuyển **encoding** đúng trước khi kiểm tra newline và quyền.

## 9. Gọi Bash tường minh có khắc phục mọi lỗi không?

So sánh:

~~~bash
./job.sh
bash ./job.sh
sh ./job.sh
~~~

- <code>./job.sh</code>: trên Unix, dựa vào cơ chế thực thi trực tiếp, execute permission và shebang.
- <code>bash ./job.sh</code>: gọi Bash tường minh; Bash mở file để đọc, **không dùng shebang của file để chọn lại interpreter**.
- <code>sh ./job.sh</code>: gọi chương trình <code>sh</code>, có thể không hỗ trợ những cú pháp Bash-only.

Chạy Bash tường minh đôi khi làm biến mất lỗi chọn interpreter ở shebang, nhưng **byte CRLF/BOM của file không tự biến mất**.

### 9.1. CR còn trong mã có thể phá token hoặc từ khóa

Với file dùng CRLF, Bash có thể nhìn thấy CR trước LF trong nội dung. Tùy dòng lệnh, CR có thể:

- Trở thành một phần giá trị biến hoặc một đối số.
- Khi đứng một mình ở dòng trống, trở thành tên lệnh lạ và báo <code>$'\r': command not found</code>.
- Làm từ khóa <code>then</code>, <code>do</code>, <code>done</code>, <code>fi</code> bị kèm CR, dẫn đến lỗi cú pháp khó hiểu.

Những lỗi đó cho thấy **Bash đã bắt đầu đọc và parse file**. Sửa interpreter path hoặc execute bit không thay đổi các CR này.

### 9.2. BOM ở đầu file vẫn có thể làm Bash parse sai

Khi gọi <code>bash ./job.sh</code>, kernel không cần nhận shebang của file, nhưng Bash vẫn phải đọc nội dung. Các byte BOM có thể trở thành một phần token ở đầu dòng đầu và gây lỗi. Không nên dựa vào việc Bash tự bỏ qua BOM; với Bash script Unix thông thường, hãy lưu **UTF-8 không BOM, LF**.

### 9.3. sh không phải bí danh chắc chắn của Bash

Trên một số Linux, <code>/bin/sh</code> là <code>dash</code>; nơi khác có thể là Bash hoặc shell khác. Nếu script dùng arrays, <code>[[ ... ]]</code>, <code>source</code> hoặc process substitution, chạy qua <code>sh</code> có thể lỗi **độc lập** với line ending. Hãy xác định rõ interpreter script cần trước khi sửa byte.

## 10. Kiểm tra byte trên Unix mà không cần chạy script

Khi file không rõ nguồn gốc, hãy **quan sát trước, thực thi sau**. Một script có thể chứa mã ảnh hưởng hệ thống; chỉ để xem BOM/CRLF thì không cần chạy nó.

### 10.1. od: xem các byte đầu tiên

~~~bash
od -An -tx1 -N 96 './job.sh'
~~~

- <code>-An</code>: bỏ cột địa chỉ.
- <code>-tx1</code>: hiển thị từng byte theo hex.
- <code>-N 96</code>: đọc tối đa 96 byte đầu, thường đủ nhìn shebang.
- Tên file được quote để không bị word splitting hoặc globbing.

Cách diễn giải:

| Byte quan sát | Câu hỏi cần đặt |
| --- | --- |
| Bắt đầu <code>23 21</code> | File có shebang <code>#!</code> tại vị trí đầu không? |
| Bắt đầu <code>ef bb bf</code> | Có UTF-8 BOM trước shebang không? |
| Dòng đầu kết thúc <code>0d 0a</code> | Tên interpreter có bị kèm CR không? |
| Dòng đầu kết thúc <code>0a</code> | Shebang có line ending LF không? |
| Bắt đầu <code>ff fe</code> hoặc nhiều byte <code>00</code> xen chữ | Có khả năng là UTF-16 hoặc binary không? |

Không nên khẳng định mọi file không có BOM đều là UTF-8 hợp lệ. Nếu file có ký tự ngoài ASCII, vẫn cần xác nhận encoding.

### 10.2. sed và file giúp đọc dấu hiệu, nhưng không thay byte check

Nếu môi trường có <code>sed</code> hỗ trợ lệnh <code>l</code>:

~~~bash
LC_ALL=C sed -n '1l' './job.sh'
~~~

Nó cho biết dạng có thể hiển thị của một số ký tự không in được trong **dòng đầu**. Ký tự CR có thể xuất hiện bằng ký pháp <code>\r</code>, <code>^M</code> hoặc hình thức khác theo triển khai.

Tiện ích <code>file</code> có thể cho biết nhận định về encoding/CRLF:

~~~bash
file './job.sh'
~~~

Đây là dấu hiệu tham khảo của chương trình nhận diện, **không phải kết luận thay cho byte thực tế**. Nếu đầu ra mâu thuẫn hoặc lỗi tinh vi, đối chiếu bằng <code>od</code>.

### 10.3. Kiểm tra quyền, interpreter và syntax riêng

~~~bash
ls -l './job.sh'
command -v bash
bash --version
bash -n './job.sh'
~~~

<code>bash -n</code> chỉ parse mà không thực thi lệnh script thông thường, hữu ích để kiểm tra cú pháp. Nhưng nó **không kiểm tra cơ chế shebang của kernel**, cũng không chứng minh việc chạy trực tiếp sẽ thành công. Một token BOM có thể không khiến bước parse báo lỗi dù sau đó lệnh tương ứng không tồn tại.

Checklist ngắn khi chẩn đoán:

1. Đúng đường dẫn file chưa?
2. File có quyền đọc/thực thi cần thiết không?
3. Ba byte đầu có BOM không?
4. Dòng shebang kết thúc LF hay CRLF?
5. Interpreter có tồn tại đúng ở đường dẫn và PATH không?
6. Nội dung có dùng cú pháp không thuộc interpreter đã chọn không?
7. Mã lỗi do kernel, shell hay script đang chạy tạo ra?

## 11. Kiểm tra file bằng PowerShell theo byte

Trên Windows, không nên dùng lệnh đọc text rồi đoán byte gốc khi mục đích là kiểm tra BOM. API .NET đọc nguyên byte:

~~~powershell
$path = (Resolve-Path -LiteralPath './job.sh').ProviderPath
[byte[]]$bytes = [System.IO.File]::ReadAllBytes($path)

$limit = [Math]::Min(32, $bytes.Length)
if ($limit -gt 0) {
    $head = ($bytes[0..($limit - 1)] |
        ForEach-Object { '{0:X2}' -f $_ }) -join ' '
    Write-Output "First bytes: $head"
}
~~~

Dạng này không phụ thuộc việc <code>Get-Content</code> tự chọn encoding để tạo chuỗi. Nó cũng xử lý file rỗng mà không cố truy cập chỉ số âm trong mảng.

### 11.1. Phát hiện BOM UTF-8

~~~powershell
$hasUtf8Bom = $bytes.Length -ge 3 -and
    $bytes[0] -eq 0xEF -and
    $bytes[1] -eq 0xBB -and
    $bytes[2] -eq 0xBF

Write-Output "UTF-8 BOM: $hasUtf8Bom"
~~~

Nếu điều kiện sai, file có thể là UTF-8 không BOM, UTF-16, encoding khác hoặc binary. Không kết luận “UTF-8 không BOM” chỉ từ một phép thử BOM.

### 11.2. Đếm cặp CRLF

~~~powershell
$crlfCount = 0
for ($i = 0; $i -lt ($bytes.Length - 1); $i++) {
    if ($bytes[$i] -eq 0x0D -and $bytes[$i + 1] -eq 0x0A) {
        $crlfCount++
    }
}
Write-Output "CRLF byte pairs: $crlfCount"
~~~

Đây là **phép đếm byte** cho file được coi là text đơn byte/UTF-8, không phải parser phân dòng tổng quát. Với file nhị phân, cặp <code>0D 0A</code> có thể chỉ là dữ liệu; với UTF-16, byte của CR/LF còn có các byte <code>00</code> xen giữa.

### 11.3. Vì sao Get-Content -Raw không đủ?

~~~powershell
$text = Get-Content -LiteralPath './job.sh' -Raw
~~~

Lệnh này lấy **văn bản đã giải mã**. PowerShell có thể bỏ BOM khi đọc, và encoding mặc định thay đổi theo phiên bản. Vì vậy chuỗi <code>$text</code> không chứng minh file ban đầu chứa đúng những byte nào. Để kiểm tra <code>EF BB BF</code>, <code>0D 0A</code> và <code>23 21</code>, đọc byte là đường rõ nhất.

## 12. Chuyển CRLF/BOM sang dạng phù hợp trên Unix

Trước khi sửa, đảm bảo file là **script text** bạn được phép thay đổi. Một số định dạng dữ liệu yêu cầu CRLF và một số file chứa CRLF có chủ đích trong payload; không chạy công cụ chuyển line ending trên mọi file nhị phân hoặc file đã ký.

### 12.1. Tạo bản sao và dùng dos2unix

Nếu có tiện ích <code>dos2unix</code>:

~~~bash
cp './job.sh' './job.sh.bak'
dos2unix './job.sh'
od -An -tx1 -N 96 './job.sh'
~~~

<code>cp</code> tạo backup để khôi phục. <code>dos2unix</code> thường chuyển line ending DOS/Windows sang Unix trên text theo quy tắc của phiên bản công cụ; việc nó xử lý BOM/Unicode ra sao cần kiểm tra qua tài liệu và byte sau khi ghi.

**Hành động có tác động:** lệnh ghi đè file <code>job.sh</code> và tạo <code>job.sh.bak</code>. Chỉ chạy trong thư mục thực hành hoặc trên file đã được phép chỉnh.

### 12.2. Dùng Perl để chỉ thay các cặp CRLF

Khi Perl được cài:

~~~bash
perl -pi.bak -e 's/\r\n/\n/g' './job.sh'
~~~

Câu lệnh thay CRLF bằng LF và tạo bản sao có hậu tố <code>.bak</code>. Nó **không tự xóa UTF-8 BOM**, nên cần kiểm tra tiếp ba byte đầu.

Với một **Bash script UTF-8 đã xác minh** có cả BOM và CRLF, có thể dùng:

~~~bash
perl -pi.bak -e 's/^\xEF\xBB\xBF// if $. == 1; s/\r\n/\n/g' './job.sh'
~~~

Đây là ví dụ xử lý **một file**: bỏ tiền tố BOM UTF-8 nếu ở dòng đầu, và thay CRLF bằng LF. Không áp dụng lên file UTF-16 hoặc binary. Nếu nội dung có CRLF có ý nghĩa, cần dùng quy trình biên tập/serializer theo định dạng chứ không thay mù quáng.

### 12.3. Kiểm tra sau chuyển đổi

~~~bash
od -An -tx1 -N 96 './job.sh'
bash -n './job.sh'
~~~

Nếu file cần chạy trực tiếp, hãy xác minh thêm:

~~~bash
ls -l './job.sh'
command -v bash
~~~

Chỉ chạy <code>./job.sh</code> sau khi đã kiểm tra nguồn file và các tác dụng của script. Không coi status 0 của <code>dos2unix</code> là chứng minh script có logic đúng hoặc đã chạy thành công.

### 12.4. Giữ nguyên CR đơn lẻ khi cần

Chỉ thay <code>\r\n</code> sẽ không thay các ký tự CR đứng một mình. Một file có hỗn hợp LF, CRLF hoặc CR đơn lẻ cần quyết định rõ **đâu là dấu kết thúc dòng, đâu là dữ liệu**, chứ không mặc định xóa sạch mọi byte <code>0D</code>. Nếu dữ liệu phải bảo toàn byte chính xác, hãy giữ nguyên và điều chỉnh bộ đọc phù hợp.

## 13. PowerShell: chuyển file UTF-8 có BOM/CRLF thành UTF-8 không BOM + LF

Khi bạn đang trên Windows nhưng cần chuẩn bị **Bash script chạy trực tiếp trên Unix**, mục tiêu thường là:

- File vẫn chứa đúng mã nguồn đã chọn và các ký tự Unicode hợp lệ.
- Byte đầu bắt đầu bằng <code>#!</code>, không có UTF-8 BOM.
- Các dòng mã dùng LF, không có CR đính kèm ở cuối.
- Có bản backup trước khi biến đổi.

Ví dụ dưới đây dành riêng cho **file text UTF-8 đã được xác minh**, không dùng để chuyển UTF-16, binary hoặc encoding không rõ nguồn gốc:

~~~powershell
$path = (Resolve-Path -LiteralPath './job.sh').ProviderPath

# Bao toan ban goc truoc khi chinh.
[byte[]]$original = [System.IO.File]::ReadAllBytes($path)
[System.IO.File]::WriteAllBytes("$path.bak", $original)

# UTF-8 strict: gap byte khong hop le se bao loi.
$strictUtf8 = [System.Text.UTF8Encoding]::new($false, $true)
$text = $strictUtf8.GetString($original)

# Neu BOM duoc giai ma thanh U+FEFF o dau file thi bo no.
if ($text.Length -gt 0 -and $text[0] -eq [char]0xFEFF) {
    $text = $text.Substring(1)
}

# Doi CRLF sang LF, khong xoa CR don le.
$text = $text.Replace("`r`n", "`n")

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
~~~

Với file UTF-8 hợp lệ, đây là phép chuyển minh bạch: giải mã rõ ràng, chỉ bỏ ký tự U+FEFF ở đầu nếu có, thay CRLF bằng LF, ghi UTF-8 không BOM. Một số ký tự đặc biệt như CR đơn lẻ vẫn giữ nguyên.

**Không chạy lệnh này trên file chưa chắc là UTF-8**, vì strict decoder có thể báo lỗi hoặc dữ liệu chứa byte không hợp lệ. Cũng không chạy nếu file text chứa CRLF có ý nghĩa cần bảo toàn nguyên vẹn. Lệnh ghi đè file mục tiêu, nên backup và so sánh nội dung là bước bắt buộc trong thực tế.

### 13.1. Xác minh sau ghi

~~~powershell
[byte[]]$after = [System.IO.File]::ReadAllBytes($path)

$hasShebang = $after.Length -ge 2 -and
    $after[0] -eq 0x23 -and $after[1] -eq 0x21

$hasBom = $after.Length -ge 3 -and
    $after[0] -eq 0xEF -and
    $after[1] -eq 0xBB -and
    $after[2] -eq 0xBF

Write-Output "Starts with #!: $hasShebang"
Write-Output "Has BOM: $hasBom"
~~~

Nếu file cần Unix shebang, kỳ vọng <code>hasShebang</code> là True và <code>hasBom</code> là False. Đó mới chỉ là **điều kiện byte đầu**; cũng phải kiểm tra line ending, execute permission và interpreter trên máy đích.

### 13.2. Vì sao không chỉ dùng Set-Content?

Lệnh sau nhìn đơn giản:

~~~powershell
Get-Content -LiteralPath './job.sh' |
    Set-Content -LiteralPath './job-copy.sh'
~~~

Nhưng nó đọc dưới dạng **các dòng text**, rồi ghi lại với encoding và newline do PowerShell/cmdlet quyết định. Có thể thay BOM, thêm hoặc chuẩn hóa newline, và khác nhau giữa các phiên bản.

Khi cần kiểm soát chặt byte mở đầu và line ending cho script Unix, hãy khai báo rõ encoding và xác minh byte sau khi ghi. Khi chỉ muốn chỉnh một dòng comment, editor được cấu hình đúng encoding/line endings cũng là lựa chọn hợp lý.

## 14. Windows PowerShell 5.1 và PowerShell 7+ đọc script khác nhau

Đây là điểm quan trọng khi một nhóm vừa dùng Bash/Unix, vừa có máy Windows chạy PowerShell.

### 14.1. Windows PowerShell 5.1 với script chứa Unicode

Windows PowerShell 5.1 thường giả định một **Windows ANSI code page** cho một số script text **không có BOM**. Khi file <code>.ps1</code> lưu bằng UTF-8 không BOM nhưng có tiếng Việt hoặc ký tự ngoài ASCII, nó có thể bị đọc sai.

Với Windows PowerShell 5.1, **UTF-8 có BOM** thường là lựa chọn thực tế để interpreter nhận diện chính xác nguồn Unicode. Nhưng lựa chọn này không phù hợp nếu **cũng yêu cầu cùng file bắt đầu bằng shebang Unix ở byte đầu**.

Ví dụ:

~~~powershell
Set-Content -LiteralPath './message.ps1' -Value 'Write-Output "Xin chào"' -Encoding UTF8
~~~

Trên **Windows PowerShell 5.1**, <code>-Encoding UTF8</code> thường ghi file **có BOM**. Điều này khác với hành vi của PowerShell 7.

Một số lệnh ghi file trong Windows PowerShell 5.1 như <code>Out-File</code> hoặc toán tử redirect văn bản mặc định còn có thể tạo **UTF-16 LE có BOM**. Nếu dùng chúng để sinh Bash script mà không kiểm soát encoding, file sẽ không chạy trực tiếp đúng cách trên Unix.

### 14.2. PowerShell 7 trở lên

PowerShell 7 dùng **UTF-8 không BOM** làm mặc định cho nhiều thao tác text. Khi dùng:

~~~powershell
Set-Content -LiteralPath './message.ps1' -Value 'Write-Output "Xin chào"' -Encoding utf8NoBOM
~~~

file sẽ được lưu bằng UTF-8 không BOM theo tùy chọn được chỉ định.

Trên PowerShell 7, <code>-Encoding utf8</code> thông thường cũng biểu thị UTF-8 không BOM; khi muốn BOM có thể chỉ định <code>utf8BOM</code> ở các phiên bản hỗ trợ. **Không sao chép giả định này sang Windows PowerShell 5.1**.

Trên Unix, PowerShell 7 script có thể chứa shebang:

~~~powershell
#!/usr/bin/env pwsh
param([string]$Name = 'World')
Write-Output "Hello, $Name"
~~~

Nếu muốn chạy trực tiếp bằng <code>./job.ps1</code>, file cần byte đầu là <code>#!</code>, thường chọn **UTF-8 không BOM, LF**, đồng thời có quyền execute và interpreter <code>pwsh</code> hiện diện.

### 14.3. Một file vừa hỗ trợ PowerShell 5.1 vừa chạy trực tiếp Unix thì sao?

Có thể phát sinh **xung đột về BOM**:

| Nhu cầu | Quy tắc thường phù hợp |
| --- | --- |
| Bash script <code>.sh</code> chạy trực tiếp Unix | UTF-8 không BOM, LF, shebang ở byte đầu |
| PowerShell 7 <code>.ps1</code> chạy trực tiếp Unix | UTF-8 không BOM, LF, shebang <code>pwsh</code> |
| PowerShell 7 script chạy bằng <code>pwsh -File</code> | UTF-8, thường không BOM; phiên bản kiểm thử cụ thể |
| Windows PowerShell 5.1 với mã nguồn Unicode | UTF-8 có BOM thường dễ tương thích hơn |
| Batch/CMD chỉ chạy Windows | Quy ước riêng theo CMD, code page và công cụ; thường CRLF |

Không nên tuyên bố có **một encoding bất biến tối ưu cho mọi host**. Với script đa nền tảng, xác định phạm vi phiên bản được hỗ trợ; cân nhắc entry point riêng, dùng PowerShell 7 thống nhất nếu phù hợp, hoặc chọn phương án tương thích dựa trên nội dung thực tế.

### 14.4. CRLF trong PowerShell không đồng nghĩa bad interpreter

PowerShell trên Windows thường hiểu cả LF và CRLF của file text hợp lệ. Điều đó khác **kernel Unix đọc shebang**. Nếu <code>.\job.ps1</code> báo lỗi trên Windows, hãy kiểm tra:

- PowerShell version và encoding thực tế.
- Cú pháp script.
- Đường dẫn, module và quyền truy cập.
- Execution policy/chính sách tổ chức.
- Tham số và trạng thái của chương trình bên ngoài.

Không tự động kết luận CRLF là nguyên nhân mọi lỗi PowerShell. Ngược lại, lỗi “script execution is disabled” liên quan chính sách thực thi, không phải dấu CR trên shebang. Kiểm tra:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Không tự vô hiệu hóa execution policy như mẹo sửa encoding.

## 15. Git và editor có thể làm lỗi tái xuất hiện

### 15.1. Quy ước text cho từng loại file trong Git

Ví dụ nội dung một file <code>.gitattributes</code> (đây là **mẫu cấu hình**, không phải lệnh phải tự áp dụng cho mọi repository):

~~~gitattributes
*.sh   text eol=lf
*.ps1  text eol=lf
*.bat  text eol=crlf
*.cmd  text eol=crlf
*.png  binary
*.zip  binary
~~~

Tác dụng chính của <code>text eol=lf</code>/<code>eol=crlf</code> là hướng dẫn **chuẩn hóa line ending** trong Git cho những file phù hợp. Nó không tự bảo đảm UTF-8 hợp lệ và **không phải bộ xóa BOM**.

Với <code>.ps1</code> hỗ trợ Windows PowerShell 5.1 có Unicode, BOM cần chính sách riêng. Nếu pipeline chỉ dùng PowerShell 7 đa nền tảng, UTF-8 không BOM + LF là lựa chọn thuận tiện.

### 15.2. core.autocrlf khác .gitattributes và khác BOM

Các thiết lập Git như <code>core.autocrlf=true</code>, <code>input</code> hoặc <code>false</code> ảnh hưởng chuyển đổi line ending trong những tình huống tương ứng. Khi có quy tắc thuộc tính theo file, Git còn dùng chúng để quyết định việc xử lý.

Trên một repository Git, có thể xem trạng thái line ending theo index/working tree:

~~~bash
git ls-files --eol -- './scripts/job.sh'
~~~

Kết quả giúp chẩn đoán nhưng không thay thế kiểm tra **byte file thực tế** khi lỗi shebang xảy ra. Hãy hiểu quy tắc repository trước khi thêm thay đổi làm toàn bộ file bị coi là sửa hết các dòng.

### 15.3. Editor: nhìn thấy trạng thái encoding và EOL

Khi chỉnh file script, nên xác minh trong editor:

1. File đang là UTF-8, UTF-16 hay encoding khác?
2. Có BOM hay không?
3. Line endings là LF, CRLF hay hỗn hợp?
4. Shebang có đúng là dòng đầu **và byte đầu** không?
5. Editor có đang tự thêm BOM hoặc chuyển line endings lúc save không?
6. Diff có xuất hiện thay đổi ngoài ý định không?

Không sửa mọi file binary, file dữ liệu yêu cầu CRLF hoặc script có chữ ký số theo cùng một quy tắc. Việc thay byte có thể làm sai checksum/chữ ký và dẫn đến lỗi ở hệ thống khác.

## 16. Chạy trực tiếp và chạy qua interpreter: chọn cách nào để chẩn đoán?

Giả sử file <code>job.sh</code> bị lỗi:

| Cách thử | Điều nó kiểm tra | Điều không chứng minh |
| --- | --- | --- |
| <code>./job.sh</code> | Quyền chạy trực tiếp, shebang, interpreter, mã nguồn | Không riêng biệt chỉ ra CRLF hay BOM |
| <code>bash ./job.sh</code> | Bash mở file và parse mã trực tiếp | Không kiểm tra kernel shebang của file |
| <code>bash -n ./job.sh</code> | Một số lỗi cú pháp Bash | Không đảm bảo script chạy hoặc shebang hoạt động |
| <code>od -An -tx1 ...</code> | Byte gốc của file | Không kiểm tra chức năng script |
| <code>command -v bash</code> | Bash nào được tìm qua PATH | Không bảo đảm tên <code>bash\r</code> tồn tại |
| <code>pwsh -File ./job.ps1</code> | PowerShell cụ thể đọc file <code>.ps1</code> | Không kiểm tra Unix execute bit/shebang trực tiếp |
| <code>./job.ps1</code> trên Unix | OS nhận shebang PowerShell và quyền execute | Không chứng minh runtime PowerShell phiên bản nào nếu PATH khác |

Để tránh “sửa nhầm”, chỉ thử chạy script trong môi trường có kiểm soát và với file đáng tin. Đầu tiên kiểm tra byte, sau đó kiểm tra interpreter/path, rồi mới chạy thử và đo **stdout, stderr, exit status** riêng.

## 17. Phòng thí nghiệm: tự tạo hai file có lỗi byte

Bài thực hành sau dành cho **Bash trên Unix** và chỉ dùng các lệnh có sẵn như <code>printf</code>, <code>mktemp</code>, <code>od</code>. Nó tạo hai script **do chính bạn kiểm soát** trong một thư mục tạm mới; không sử dụng script tải từ Internet.

### 17.1. Tạo file CRLF

~~~bash
lab_dir=$(mktemp -d) || exit 1
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"

printf '#!/usr/bin/env bash\r\nprintf "OK\\n"\r\n' > "$lab_dir/crlf.sh"
chmod u+x "$lab_dir/crlf.sh"

od -An -tx1 -N 64 "$lab_dir/crlf.sh"
~~~

Tìm byte <code>0d 0a</code> ở cuối dòng đầu. Vì shebang ghi <code>/usr/bin/env bash</code> cộng CR, bạn có thể quan sát khác biệt giữa:

~~~bash
"$lab_dir/crlf.sh"
direct_rc=$?
printf 'Direct status: %s\n' "$direct_rc"

bash "$lab_dir/crlf.sh"
explicit_rc=$?
printf 'Bash status: %s\n' "$explicit_rc"
~~~

Lời gọi trực tiếp có thể thất bại vì tên interpreter bị kèm CR. Lời gọi Bash tường minh bỏ qua bước chọn interpreter từ shebang của file nhưng vẫn phải parse các CR ở những dòng tiếp theo, nên **không bảo đảm thành công**.

Mã trạng thái cụ thể phụ thuộc hệ điều hành, shell gọi và cách interpreter xử lý lỗi. Hãy ghi lại chính xác kết quả thay vì dự đoán một mã duy nhất cho mọi máy.

### 17.2. Tạo file UTF-8 BOM + LF

Bash <code>printf</code> hỗ trợ escape hex cho phép mô phỏng BOM mà không cần editor:

~~~bash
printf '\xEF\xBB\xBF#!/usr/bin/env bash\nprintf "OK\\n"\n' > "$lab_dir/bom.sh"
chmod u+x "$lab_dir/bom.sh"

od -An -tx1 -N 64 "$lab_dir/bom.sh"
~~~

Kỳ vọng ba byte đầu là <code>ef bb bf</code>, sau đó mới là <code>23 21</code>. So sánh:

~~~bash
"$lab_dir/bom.sh"
direct_rc=$?
printf 'Direct status: %s\n' "$direct_rc"

bash "$lab_dir/bom.sh"
explicit_rc=$?
printf 'Bash status: %s\n' "$explicit_rc"
~~~

Do hành vi fallback của shell, lỗi ở lời gọi trực tiếp có thể khác theo môi trường. Lời gọi Bash tường minh có thể báo lỗi token ở dòng đầu chứa BOM. **Không dùng lỗi xuất hiện giống hoặc khác để thay thế byte check.**

### 17.3. Tạo file chuẩn để đối chiếu

~~~bash
printf '#!/usr/bin/env bash\nprintf "OK\\n"\n' > "$lab_dir/lf.sh"
chmod u+x "$lab_dir/lf.sh"

od -An -tx1 -N 64 "$lab_dir/lf.sh"
"$lab_dir/lf.sh"
printf 'Exit status: %s\n' "$?"
~~~

Với Bash và <code>env</code> trong PATH phù hợp, file chuẩn thường in <code>OK</code> và trả 0. Nếu file chuẩn vẫn không chạy, cần kiểm tra **quyền**, **mount <code>noexec</code>**, **đường dẫn interpreter** và chính sách OS trước khi đổ lỗi line endings.

Các file thực hành vẫn nằm trong <code>$lab_dir</code>; chỉ dọn khi bạn chắc chắn đó là thư mục tạm vừa tạo và không có dữ liệu cần giữ. Không tạo lệnh xóa thư mục bằng biến chưa xác minh.

## 18. Chẩn đoán các trường hợp thực tế

### 18.1. Script chạy tốt với bash script.sh nhưng lỗi với ./script.sh

Các khả năng:

- File không có quyền execute.
- Shebang dùng CRLF làm sai interpreter.
- UTF-8 BOM đứng trước <code>#!</code>.
- Shebang chỉ interpreter không tồn tại, hoặc <code>env</code> không tìm thấy trên PATH.
- File nằm trên mount có <code>noexec</code>, mặc dù vẫn đọc được.
- Script được viết cho Bash nhưng shebang chỉ <code>sh</code> và parser hỗ trợ khác.

**Thứ tự hợp lý:** kiểm tra quyền, byte đầu, byte cuối shebang, interpreter và PATH; sau đó mới thử syntax check/nội dung. Đừng kết luận file được viết đúng chỉ vì chạy bằng <code>bash file.sh</code> không báo lỗi shebang.

### 18.2. Lỗi chỉ xuất hiện sau khi lưu script trong một editor Windows

Một editor có thể thay đổi file từ UTF-8 không BOM + LF sang UTF-8 có BOM + CRLF, hoặc thay encoding mặc định. Hãy so sánh byte trước/sau trong một bản sao, kiểm tra cài đặt EOL/encoding của editor và quy tắc Git trên working tree.

Nếu file bị đổi **cả encoding và EOL**, hãy giải quyết cả hai. Đừng thử thêm <code>chmod</code> hoặc thay <code>#!/usr/bin/env bash</code> khi byte đầu/line endings vẫn sai.

### 18.3. PowerShell script tiếng Việt bị lỗi ở Windows PowerShell 5.1

Nếu script <code>.ps1</code> chạy đúng trong PowerShell 7 nhưng ký tự Unicode trong mã bị sai khi chạy Windows PowerShell 5.1, trước tiên kiểm tra:

- Phiên bản thực tế bằng <code>$PSVersionTable.PSVersion</code>.
- File được lưu UTF-8 có BOM hay không BOM.
- Các biến và chuỗi Unicode có đang nằm ngay trong mã nguồn không.
- File có được đọc bởi interpreter hoặc công cụ trung gian khác không.

Với hệ Windows PowerShell 5.1 có hỗ trợ Unicode, UTF-8 **có BOM** thường giải quyết vấn đề nhận diện encoding của script nguồn. Nếu cùng file còn cần chạy trực tiếp bằng Unix shebang, cần thiết kế lại phạm vi hỗ trợ thay vì thêm/xóa BOM tùy lần chạy.

### 18.4. CI Linux báo lỗi dù chạy tốt ở terminal

Trong CI:

- Shell dùng để chạy có thể là <code>/bin/sh</code>, không phải Bash.
- Thư mục làm việc có thể khác.
- PATH có thể không chứa Bash/pwsh ở vị trí dự kiến.
- File được checkout với line endings khác theo cấu hình Git hoặc quá trình tạo artifact.
- Execute bit có thể không được bảo toàn như mong đợi khi copy file ra khỏi Git/zip/filesystem.
- Interpreter có thể khác phiên bản và hỗ trợ cú pháp khác nhau.

Hãy log **thông tin kỹ thuật không nhạy cảm**: shell/version, working directory, đường dẫn interpreter, trạng thái execute bit, byte đầu file và status của lệnh. Không log toàn bộ biến môi trường vì có thể chứa secret.

## 19. Bảng lỗi thường gặp và hướng xử lý

| Triệu chứng | Tầng gây lỗi đáng kiểm tra | Cách xác minh |
| --- | --- | --- |
| <code>env: 'bash\r': No such file</code> | CRLF trong tham số shebang | <code>od</code> thấy <code>0d 0a</code> cuối dòng đầu |
| <code>/bin/bash^M: bad interpreter</code> | CR trong đường dẫn interpreter | Kiểm tra byte cuối shebang |
| <code>line 1: ... command not found</code> với ký tự ẩn trước <code>#!</code> | UTF-8 BOM không được bỏ qua khi parse | Ba byte đầu <code>ef bb bf</code> |
| <code>Exec format error</code> | Kernel không nhận diện định dạng/script hợp lệ | Byte đầu, shebang, định dạng executable |
| <code>$'\r': command not found</code> | CR trong nội dung Bash đã parse | Kiểm tra CRLF toàn file |
| <code>syntax error near unexpected token</code> | CR đính cuối từ khóa hoặc cú pháp shell không phù hợp | Byte, syntax check và interpreter |
| <code>Permission denied</code> | Execute bit, thư mục, ACL, noexec | Quyền file và mount |
| <code>command not found</code> khi gõ tên script không có slash | PATH không chứa thư mục script | Dùng đường dẫn rõ, kiểm tra PATH |
| Tiếng Việt hiển thị sai khi PowerShell 5.1 parse <code>.ps1</code> | Encoding/BOM của source | Kiểm tra byte và PowerShell version |
| Script PowerShell bị chặn bởi execution policy | Chính sách PowerShell, không phải CRLF | <code>Get-ExecutionPolicy -List</code> |
| Script chạy được nhưng xuất dữ liệu có ký tự lạ | Encoding của stdout/stdin hoặc file output | Kiểm tra nội dung byte và encoding từng luồng |
| CI báo success dù bước đầu lỗi | Mã thoát bị che bởi lệnh sau hoặc pipeline | Lưu status ngay, kiểm tra từng chặng |

Không có một câu lệnh chuyển đổi duy nhất xử lý đúng tất cả triệu chứng trên. Đầu tiên xác định nó là **lỗi byte**, **lỗi quyền**, **lỗi interpreter** hay **lỗi logic script**.

## 20. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Đọc byte của hai file

File A bắt đầu:

~~~text
23 21 2f 62 69 6e 2f 62 61 73 68 0a
~~~

File B bắt đầu:

~~~text
ef bb bf 23 21 2f 62 69 6e 2f 62 61 73 68 0a
~~~

**Câu hỏi:** file nào có shebang ở byte đầu? Khi chạy trực tiếp trên Unix, file B có rủi ro gì?

**Đáp án:** A bắt đầu bằng <code>23 21</code> nên shebang nằm đúng vị trí. B có BOM <code>EF BB BF</code> trước <code>#!</code>; kernel Unix thường không nhận shebang, có thể gây lỗi thực thi hoặc fallback parse sai.

### Bài 2. Phân biệt CRLF với UTF-8 BOM

Giả sử file bắt đầu bằng:

~~~text
ef bb bf 23 21 2f 75 73 72 ... 62 61 73 68 0d 0a
~~~

**Câu hỏi:** file có những vấn đề nào nếu cần chạy trực tiếp bằng shebang Unix?

**Đáp án:** có **hai vấn đề riêng**: BOM đứng trước <code>#!</code>, và CRLF cuối shebang có thể làm tham số interpreter chứa CR. Phải xử lý cả hai khi đã xác minh đây là Bash script UTF-8.

### Bài 3. Gọi Bash tường minh

~~~bash
bash './job.sh'
~~~

**Câu hỏi:** khi file thiếu execute bit, lệnh này có thể chạy không? Khi file có CRLF, nó tự sửa byte không?

**Đáp án:** file vẫn có thể chạy nếu Bash đọc được và được phép mở file; execute bit của script không phải điều kiện giống chạy trực tiếp. Nhưng Bash **không tự chuyển CRLF**, nên mã nguồn có thể bị parse sai.

### Bài 4. Mô tả nguyên nhân bad interpreter

~~~text
./job.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

**Câu hỏi:** có nên cài lại Bash trước không?

**Đáp án:** không vội. <code>^M</code> thường biểu diễn CR; hãy kiểm tra shebang byte <code>0D 0A</code>. Nếu Bash tồn tại ở <code>/bin/bash</code> nhưng không tồn tại đường dẫn có CR, sửa line ending mới đúng nguyên nhân.

### Bài 5. Phân biệt Windows PowerShell 5.1 và PowerShell 7

Một file <code>.ps1</code> có chữ tiếng Việt, lưu UTF-8 không BOM, chạy đúng ở PowerShell 7 nhưng bị lỗi ký tự ở Windows PowerShell 5.1.

**Câu hỏi:** giả thuyết nào cần kiểm tra trước? Có nên chuyển mọi file thành UTF-8 BOM không?

**Đáp án:** kiểm tra encoding source và PowerShell version. Với Windows PowerShell 5.1, BOM giúp nhận diện UTF-8; tuy vậy không nên chuyển toàn repository vì Bash/Unix shebang sẽ gặp vấn đề nếu BOM đứng trước <code>#!</code>.

### Bài 6. Chọn công cụ kiểm tra

Bạn cần xác định liệu <code>script.sh</code> bắt đầu bằng <code>EF BB BF</code> hay không, nhưng script có thể chứa thao tác nguy hiểm.

**Câu hỏi:** nên dùng <code>./script.sh</code>, <code>bash -n script.sh</code>, <code>od</code> hay <code>grep</code> trước?

**Đáp án:** dùng công cụ đọc byte như <code>od</code> trước. Không cần thực thi nội dung chỉ để kiểm tra BOM.

### Bài 7. Sửa CRLF nhưng giữ BOM

Bạn dùng một công cụ chỉ thay <code>\r\n</code> bằng <code>\n</code>, file chạy trực tiếp vẫn lỗi tại shebang.

**Câu hỏi:** có thể còn thiếu bước nào?

**Đáp án:** kiểm tra ba byte đầu file; nếu BOM <code>EF BB BF</code> còn đó, kernel vẫn không thấy <code>#!</code> ở byte đầu. Ngoài ra cần xem quyền và interpreter.

### Bài 8. Chẩn đoán CI

Một job có lệnh:

~~~bash
./scripts/check.sh
printf 'Job finished\n'
~~~

Đầu vào <code>check.sh</code> có CRLF và lệnh đầu thất bại, nhưng log cuối vẫn in <code>Job finished</code>.

**Câu hỏi:** có thể kết luận job thành công không? Nên thay đổi gì?

**Đáp án:** không. Dòng <code>printf</code> có thể chạy sau lỗi và trả 0, làm mã cuối bị che. Cần lưu/kiểm tra exit status của <code>check.sh</code> ngay, sửa CRLF đúng file và định nghĩa điều kiện fail CI.

### Bài 9. Chuyển đổi file đáng tin

Một file Bash UTF-8 có BOM và CRLF. Bạn muốn chuẩn bị cho Linux.

**Yêu cầu:** mô tả một quy trình an toàn.

**Đáp án định hướng:** xác minh file/encoding → backup → xem byte → chuyển BOM và CRLF trên file text phù hợp → xem lại byte <code>23 21</code>, không còn CR cuối shebang → syntax check Bash → kiểm tra interpreter/execute bit → chạy thử trong môi trường được kiểm soát → đọc mã thoát.

## 21. Checklist trước khi đưa script vào repository hoặc CI

1. **Đúng loại script chưa?** Bash, POSIX sh, PowerShell 5.1 hay PowerShell 7+?
2. **Encoding đã được xác nhận?** UTF-8 không BOM, UTF-8 BOM, UTF-16 hoặc code page khác?
3. **Line ending đúng mục tiêu?** LF, CRLF hoặc quy ước riêng cho file dữ liệu?
4. **Unix shebang thật sự nằm ở byte 0?** Không có BOM/whitespace đứng trước <code>#!</code>.
5. **Cuối dòng shebang có CR không?** Kiểm tra byte <code>0D 0A</code> khi xuất hiện lỗi interpreter.
6. **Interpreter có tồn tại và đúng phiên bản?** Kiểm tra <code>/bin/bash</code>, <code>env</code>, <code>pwsh</code>, PATH.
7. **Quyền file/thư mục có cho phép thực thi?** Execute bit, ACL, mount và chính sách OS.
8. **Đang chạy trực tiếp hay qua interpreter tường minh?** Hai đường đi không kiểm tra cùng điều kiện.
9. **Có tránh parse file không tin cậy không?** Ưu tiên xem byte/metadata trước.
10. **Có backup trước khi biến đổi?** Tránh chuyển file binary hoặc CRLF có chủ đích.
11. **Editor và Git đã có quy tắc phù hợp?** Không để tự động đổi EOL/BOM ngoài ý định.
12. **Có xét riêng Windows PowerShell 5.1?** Nguồn Unicode không BOM có thể bị đọc sai.
13. **Có kiểm tra stdout, stderr và exit status?** Đừng coi output có chữ là bằng chứng chạy thành công.
14. **Có thử trên hệ đích?** CI runner, scheduler, container, Windows và Linux có thể khác nhau.
15. **Đã kiểm tra trường hợp ranh giới?** File rỗng, BOM+CRLF cùng lúc, LF hỗn hợp, path có dấu cách, interpreter thiếu.

---

**Ghi nhớ:** **LF/CRLF mô tả byte kết thúc dòng; BOM mô tả dấu nhận diện encoding; shebang xác định interpreter khi Unix chạy script trực tiếp.** Các khái niệm này độc lập nhưng có thể cùng tạo lỗi. Với Bash script cần chạy trực tiếp trên Unix, **UTF-8 không BOM + LF**, shebang ở byte đầu và quyền execute phù hợp thường là lựa chọn đáng tin cậy. Trên Windows PowerShell 5.1, UTF-8 có BOM có thể cần thiết cho mã nguồn Unicode, trong khi PowerShell 7 phổ biến với UTF-8 không BOM. Hãy kiểm tra byte trước khi sửa, chuyển đổi đúng file/encoding, xác nhận interpreter và mã thoát sau khi chạy; đừng sửa PATH, quyền hoặc execution policy để che lỗi encoding và line ending.


