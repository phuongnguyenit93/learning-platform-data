# Phân biệt xử lý theo byte, dòng và đối tượng

## 1. Vì sao ba cách xử lý cùng một dữ liệu có thể cho kết quả khác nhau?

Giả sử một file chứa ba bản ghi:

~~~text
INFO startup
ERROR disk full
ERROR timeout
~~~

Bạn có thể đặt ba loại câu hỏi hoàn toàn khác nhau:

1. **Theo byte:** file có bao nhiêu byte, các byte cụ thể là gì, có bị thay đổi khi sao chép không?
2. **Theo dòng:** có bao nhiêu dòng bắt đầu bằng <code>ERROR</code>, thứ tự các dòng ra sao, dòng nào không kết thúc bằng newline?
3. **Theo đối tượng:** mỗi bản ghi có thuộc tính <code>Level</code>, <code>Message</code>, <code>Timestamp</code> nào, và có thể lọc/sắp xếp theo thuộc tính đó hay không?

Cả ba đều là “xử lý dữ liệu”, nhưng chúng dùng **đơn vị thông tin** khác nhau. Một pipeline có thể nối nhiều lệnh, song vẫn phải biết mỗi chặng hiểu dữ liệu đầu vào là byte, dòng văn bản hay đối tượng có kiểu.

Bài này thuộc chương **Xử lý dữ liệu** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Phân biệt ba cấp độ là nền tảng để làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline, mã thoát và sự khác nhau giữa Bash với PowerShell. Đây cũng là cách tránh mất dữ liệu nhị phân, hiểu sai ký tự Unicode hoặc làm hỏng cấu trúc khi tự động hóa công việc.

**Mục tiêu sau bài học:**

- Giải thích đơn vị xử lý ở cấp **byte**, **dòng** và **đối tượng**, cùng các giới hạn của mỗi cấp.
- Hiểu pipe trong hệ Unix truyền byte, còn chương trình như <code>grep</code> tự diễn giải ranh giới dòng.
- Phân biệt chuỗi đối tượng trong pipeline PowerShell với văn bản trên stdout của chương trình native.
- Chọn đúng công cụ cho file nhị phân, log, CSV, JSON và đối tượng PowerShell.
- Nhận diện ảnh hưởng của UTF-8, BOM, LF/CRLF, dấu NUL, buffering và dòng cuối không có newline.
- Thiết kế bước chuyển đổi giữa các cấp có kiểm tra lỗi, đúng quoting và không đánh mất dữ liệu.

## 2. Mô hình ba lớp: byte → văn bản/dòng → đối tượng

Một file văn bản thường bắt đầu từ **byte lưu trên đĩa**, được giải mã theo một **encoding**, chia thành **các dòng hoặc bản ghi**, rồi có thể được phân tích tiếp thành **đối tượng có thuộc tính**.

~~~mermaid
flowchart LR
    A["Byte: 45 52 52 4F 52 ..."] -->|"Giải mã encoding"| B["Ký tự / văn bản"]
    B -->|"Quy ước dấu phân tách"| C["Dòng: ERROR disk full"]
    C -->|"Parser / schema"| D["Đối tượng: Level=ERROR, Message=disk full"]
    D -->|"Serializer + encoding"| E["Byte để lưu / gửi đi"]
~~~

Các lớp này **không tự đồng nhất**:

- **Byte** không biết ký tự, dòng hay trường dữ liệu. Các byte <code>0D 0A</code> chỉ là hai giá trị số cho tới khi người đọc quy ước chúng là CRLF.
- **Dòng** là đơn vị dựa trên dấu phân tách. Một dòng có thể là văn bản bất kỳ; nó chưa chắc có các trường <code>Level</code> hoặc <code>Message</code>.
- **Đối tượng** có cấu trúc, kiểu và thuộc tính. Để ghi vào file hay gửi qua mạng, nó vẫn cần được **serialize** thành một định dạng như JSON/CSV, rồi mã hóa thành byte.

Quá trình chuyển đổi cũng không luôn đảo ngược chính xác. Ví dụ một cmdlet đọc file theo dòng có thể bỏ ký tự xuống dòng, khiến việc nối lại các dòng không đủ để khôi phục nguyên vẹn byte ban đầu. Một parser CSV có thể chuẩn hóa dấu nháy hoặc định dạng dữ liệu; xuất CSV lần nữa không chắc tạo file giống từng byte.

| Tiêu chí | Theo byte | Theo dòng | Theo đối tượng |
| --- | --- | --- | --- |
| Đơn vị | Giá trị byte 0–255 | Chuỗi giữa các dấu phân tách bản ghi | Đối tượng/thuộc tính/kiểu |
| Hiểu encoding? | Không bắt buộc | Thường cần khi xử lý văn bản | Cần tại bước parse hoặc serialize |
| Giữ được byte gốc? | Có thể, nếu không biến đổi | Không mặc nhiên | Không mặc nhiên |
| Truy vấn điển hình | Kích thước, checksum, magic bytes | Dòng khớp mẫu, số dòng | Thuộc tính, kiểu, nhóm, sắp xếp |
| Công cụ minh họa | <code>od</code>, <code>cmp</code>, <code>wc -c</code> | <code>grep</code>, <code>awk</code>, <code>sed</code> | <code>Get-Process</code>, <code>Where-Object</code>, <code>ConvertFrom-Json</code> |
| Rủi ro chính | Sai offset, mất byte | Newline/encoding, dữ liệu nhiều dòng | Mất kiểu, schema sai, serialization không tương thích |

## 3. Xử lý theo byte: làm việc với dữ liệu nguyên thủy

Một **byte** thường gồm 8 bit. Công cụ xử lý theo byte quan tâm đến giá trị và vị trí byte, không mặc nhiên coi chúng là chữ, số hay dấu xuống dòng.

Ở hệ Unix có các tiện ích phổ biến:

~~~bash
printf 'ABC' | wc -c
printf 'ABC' | od -An -tx1
~~~

Kết quả thường là:

~~~text
3
 41 42 43
~~~

<code>wc -c</code> đếm byte. <code>od -An -tx1</code> hiển thị byte dưới dạng số thập lục phân. Ba byte <code>41 42 43</code> là mã ASCII của <code>A</code>, <code>B</code>, <code>C</code>, nhưng bản thân pipe chỉ mang các byte.

### 3.1. Một ký tự Unicode không nhất thiết là một byte

Trong UTF-8, ký tự <code>é</code> thường được mã hóa thành hai byte <code>C3 A9</code>.

~~~bash
printf 'é\n' | od -An -tx1
printf 'é\n' | wc -c
~~~

Với file script được lưu bằng UTF-8 và môi trường truyền nguyên các byte tương ứng, kết quả là:

~~~text
 c3 a9 0a
3
~~~

Byte <code>0A</code> là LF (line feed). Vì vậy:

- **2 ký tự**: <code>é</code> và ký tự newline.
- **3 byte UTF-8**: <code>C3</code>, <code>A9</code>, <code>0A</code>.
- **1 dấu newline**: do chỉ có một byte LF.

Trên Unix, <code>wc -m</code> có thể đếm ký tự thay vì byte, nhưng kết quả phụ thuộc locale và encoding hợp lệ. Không dùng <code>wc -c</code> thay thế cho độ dài ký tự, và không mặc định “một ký tự người đọc nhìn thấy” luôn bằng một Unicode code point.

### 3.2. Byte nhị phân không phải văn bản

~~~bash
printf 'A\000B\n' | od -An -tx1
printf 'A\000B\n' | wc -c
~~~

Kết quả byte:

~~~text
 41 00 42 0a
4
~~~

Byte <code>00</code> là **NUL**, hợp lệ trong file nhị phân nhưng không phải ký tự thông thường để lưu trực tiếp trong biến Bash: biến shell và đối số tiến trình kiểu chuỗi C không chứa được NUL nhúng. Bash command substitution cũng không phải giao diện an toàn để lưu nguyên byte nhị phân.

Hãy xử lý file nhị phân bằng công cụ nhận **file descriptor, stdin/stdout byte hoặc API byte array**, thay vì nạp nó vào biến chuỗi rồi tự coi như văn bản.

### 3.3. Khi nào nên chọn mô hình byte?

Phù hợp với:

- Kiểm tra file bị thay đổi bằng **checksum/hash**.
- Sao chép ảnh, nén, executable, archive hoặc định dạng binary.
- Tìm dấu hiệu nhận dạng file (*magic bytes*), offset và cấu trúc header.
- Xác định chính xác CR, LF, BOM hoặc byte NUL.
- Đảm bảo truyền dữ liệu không làm đổi encoding hoặc ký tự xuống dòng.

Một pipeline như sau giữ mục tiêu ở lớp byte:

~~~bash
cat -- './sample.bin' | wc -c
~~~

Nó đếm byte đi qua stdout của <code>cat</code>, chứ không “đếm ký tự” hay “đếm dòng”. Đây là ví dụ dành cho Unix có file <code>sample.bin</code>; nếu cần kiểm tra một file hiện có, cũng có thể dùng <code>wc -c < './sample.bin'</code> để tránh một tiến trình <code>cat</code> không cần thiết.

## 4. Pipeline Bash truyền byte; ranh giới dòng do chương trình tự tạo

Trong Bash trên hệ Unix, pipe giữa các chương trình ngoài là cơ chế nối luồng byte:

~~~bash
producer | consumer
~~~

Shell nối **stdout** của <code>producer</code> với **stdin** của <code>consumer</code>. Hệ điều hành không tự gắn nhãn “đây là dòng đầu”, “đây là JSON object” cho các byte đó.

~~~mermaid
flowchart LR
    A["Producer ghi byte"] --> B["Pipe kernel: luồng byte có thứ tự"]
    B --> C["Consumer đọc từng block / từng dòng tùy chương trình"]
    C --> D["Kết quả / đối số / bản ghi"]
~~~

Một lần ghi <code>write()</code> có thể được đọc bằng nhiều lần <code>read()</code>, hoặc một lần đọc có thể thu dữ liệu từ nhiều lần ghi. Ranh giới **lời gọi đọc/ghi** không phải ranh giới bản ghi. Nếu chương trình cần “mỗi bản ghi một dòng”, nó phải tự tìm dấu newline.

### 4.1. Pipe không tự giải mã dữ liệu

Ví dụ:

~~~bash
printf 'INFO start\nERROR disk\n' | grep -F 'ERROR'
~~~

Bash nối byte, còn <code>grep</code> diễn giải đầu vào như dòng văn bản và kiểm tra chuỗi cố định <code>ERROR</code>. Đây là **xử lý theo dòng của grep**, không phải một tính năng “đối tượng dòng” sẵn có trong pipe hệ điều hành.

Một chương trình khác có thể đọc **cùng byte** dưới dạng dữ liệu nhị phân, ví dụ:

~~~bash
printf 'INFO start\nERROR disk\n' | od -An -tx1
~~~

Ở đây <code>od</code> hiển thị byte, không thực hiện tìm dòng chứa <code>ERROR</code>.

### 4.2. stdout và stderr là các kênh khác nhau

~~~bash
some_tool | grep -F 'ERROR'
~~~

Trong câu lệnh minh họa, chỉ stdout của <code>some_tool</code> được nối sang stdin của <code>grep</code>. Stderr thường vẫn đi riêng. Nếu chủ động muốn gửi cả stderr của chặng đầu vào pipe, trên Bash có thể:

~~~bash
some_tool 2>&1 | grep -F 'ERROR'
~~~

Nhưng cách này **trộn dữ liệu với chẩn đoán**, dễ làm hỏng file đầu ra hoặc cấu trúc dữ liệu máy cần xử lý. Chỉ dùng khi mục đích thật sự là phân tích cả hai luồng. Với job tự động hóa, thường nên ghi log lỗi riêng và giữ stdout là kênh dữ liệu.

## 5. Xử lý theo dòng: newline là dấu phân tách, không phải “dòng” có sẵn trong byte

Một công cụ xử lý theo dòng thường nhận một chuỗi byte, diễn giải theo encoding thích hợp rồi phân thành bản ghi bởi ký tự xuống dòng. Trên Unix, dấu kết thúc dòng phổ biến là **LF** (byte <code>0A</code>).

Ví dụ:

~~~bash
printf 'INFO start\nERROR disk\nERROR timeout\n' |
    grep -F 'ERROR'
~~~

Kết quả:

~~~text
ERROR disk
ERROR timeout
~~~

<code>grep</code> chọn dòng khớp; stdout của nó vẫn là **byte** biểu diễn các dòng kết quả.

### 5.1. wc -l đếm newline, không nhất thiết đếm dòng theo cảm nhận

~~~bash
printf 'one\ntwo\nthree' | wc -l
~~~

Kết quả thường là **2**, vì chỉ có hai ký tự LF. Người đọc nhìn thấy ba đoạn văn bản (<code>one</code>, <code>two</code>, <code>three</code>), nhưng đoạn cuối không kết thúc bằng newline.

So sánh:

~~~bash
printf 'one\ntwo\nthree\n' | wc -l
~~~

Lúc này kết quả là **3**. Quy tắc chung của <code>wc -l</code> là đếm ký tự xuống dòng, không phải đếm tất cả các bản ghi logic trong mọi định dạng.

### 5.2. Đọc từng dòng trong Bash mà không làm hỏng khoảng trắng hoặc backslash

Mẫu đọc dòng thông dụng:

~~~bash
while IFS= read -r line; do
    printf 'Line=<%s>\n' "$line"
done < './input.txt'
~~~

Ý nghĩa:

- <code>IFS=</code> ngăn <code>read</code> loại bỏ khoảng trắng đầu/cuối theo IFS mặc định.
- <code>read -r</code> giữ dấu gạch chéo ngược literal thay vì dùng nó làm escape cho thao tác đọc.
- <code>"$line"</code> giữ giá trị thành một đối số dù dòng chứa dấu cách hoặc dấu sao.
- Dùng <code>< './input.txt'</code> để đọc từ file mà không tạo thêm một chặng pipeline cho vòng <code>while</code>.

**Giới hạn:** mẫu trên có thể bỏ qua dòng cuối nếu file không kết thúc bằng newline. Khi cần giữ cả bản ghi cuối:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Line=<%s>\n' "$line"
done < './input.txt'
~~~

Điều kiện <code>|| [[ -n $line ]]</code> xử lý trường hợp <code>read</code> đã nhận byte nhưng trả trạng thái khác 0 do gặp EOF trước newline. Ví dụ vẫn là xử lý **dòng văn bản** và không xử lý byte NUL như một bản ghi byte nguyên vẹn.

### 5.3. Dấu xuống dòng bên trong dữ liệu là một vấn đề định dạng

Nếu một trường có thể chứa newline, quy tắc “mỗi dòng là một bản ghi” không còn đúng trừ khi định dạng đã quy định rõ cách escape hoặc quote newline.

Chẳng hạn CSV hợp lệ có thể chứa một trường có dấu phẩy hoặc newline ở trong cặp dấu nháy kép. Khi đó:

~~~bash
cut -d, -f2 './people.csv'
~~~

**không phải một parser CSV đầy đủ**. Lệnh <code>cut</code> chỉ tách theo ký tự dấu phẩy; nó không hiểu quy tắc CSV cho dấu nháy và dòng nhiều hàng vật lý. Với dữ liệu CSV thật, cần dùng parser CSV có khả năng tuân thủ định dạng.

## 6. PowerShell: pipeline giữa cmdlet thường truyền đối tượng

PowerShell có mô hình pipeline khác cách mọi chặng đều chỉ xem như bộ lọc byte. Giữa nhiều cmdlet PowerShell, pipeline có thể truyền **đối tượng .NET** với thuộc tính, phương thức và kiểu dữ liệu.

Ví dụ:

~~~powershell
Get-Process -Id $PID |
    Select-Object -Property ProcessName, Id
~~~

<code>Get-Process</code> tạo đối tượng mô tả tiến trình. <code>Select-Object</code> lấy các thuộc tính <code>ProcessName</code> và <code>Id</code> để tạo đối tượng kết quả. Không có bước bắt buộc “in một dòng văn bản chứa PID rồi đọc lại bằng cách tách dấu cách”.

### 6.1. Dùng Get-Member để thấy kiểu và thuộc tính

~~~powershell
Get-Process -Id $PID | Get-Member
~~~

Kết quả cho biết kiểu đối tượng và các thành viên mà PowerShell có thể truy cập. Bạn có thể sử dụng **kiểu dữ liệu** thay vì dựa vào cột in ra:

~~~powershell
Get-Process |
    Where-Object { $_.Id -eq $PID } |
    Select-Object -Property ProcessName, Id
~~~

Trong <code>Where-Object</code>, <code>$_</code> là đối tượng hiện tại. Biểu thức <code>$_.Id</code> truy cập thuộc tính, chứ không cắt một cột văn bản theo số ký tự.

### 6.2. Đối tượng không có nghĩa là không bao giờ thành text

Khi hiển thị lên terminal, PowerShell dùng cơ chế **formatting** để tạo bảng hoặc danh sách dễ đọc. Nhưng bảng hiển thị **không phải toàn bộ đối tượng nguồn**.

~~~powershell
Get-Process -Id $PID | Format-List ProcessName, Id
~~~

Đầu ra dễ đọc là bước trình bày cuối. Nếu định xử lý tiếp, ưu tiên thao tác thuộc tính trên đối tượng **trước** khi format:

~~~powershell
Get-Process -Id $PID |
    Select-Object -Property ProcessName, Id |
    ConvertTo-Json
~~~

<code>ConvertTo-Json</code> serialize dữ liệu thành chuỗi JSON. Lúc này dữ liệu có thể được lưu/truyền dưới dạng **văn bản**, không còn là đối tượng .NET trực tiếp ở đầu nhận ngoài PowerShell.

### 6.3. Dòng trong PowerShell vẫn là đối tượng String

~~~powershell
'alpha', 'beta' |
    ForEach-Object { "Value=<$_>; Type=$($_.GetType().Name)" }
~~~

Các giá trị là những **đối tượng chuỗi**. Vì vậy cần phân biệt:

- Pipeline PowerShell có thể truyền các đối tượng, **bao gồm** đối tượng chuỗi.
- Việc mỗi đối tượng là một chuỗi tương ứng với một dòng là **quy ước của cmdlet/nguồn dữ liệu**, không phải tính chất bắt buộc của pipeline đối tượng.
- Một đối tượng PowerShell có thể chứa hàng chục thuộc tính hoặc chứa một mảng, không bị giới hạn bởi một dòng văn bản.

## 7. PowerShell Get-Content: theo dòng, cả chuỗi hay theo byte?

Trong PowerShell hiện đại, cùng một file có thể được đọc theo các mô hình khác nhau tùy tham số cmdlet.

### 7.1. Mặc định: Get-Content thường phát ra từng dòng văn bản

~~~powershell
Get-Content -LiteralPath './app.log' |
    ForEach-Object { "Line=<$_>" }
~~~

Với file text có các dòng thông thường, <code>Get-Content</code> thường phát ra một chuỗi cho mỗi dòng, **không kèm ký tự kết thúc dòng** trong giá trị chuỗi đó.

Ví dụ:

~~~powershell
$lines = @(Get-Content -LiteralPath './app.log')
Write-Output "So chuoi dong: $($lines.Count)"
~~~

Khi muốn **đếm bản ghi theo cách Get-Content đã đọc**, số phần tử chuỗi có ý nghĩa khác với <code>wc -l</code> của Unix vốn đếm ký tự LF. Cũng cần lưu ý file rỗng, newline cuối và các dòng trống có thể ảnh hưởng cách đếm.

### 7.2. -Raw: lấy nội dung như một chuỗi lớn

~~~powershell
$text = Get-Content -LiteralPath './app.log' -Raw
Write-Output "So ky tu trong chuoi: $($text.Length)"
~~~

<code>-Raw</code> yêu cầu lấy nội dung thành một chuỗi lớn thay vì một đối tượng chuỗi cho từng dòng; các ký tự xuống dòng trong văn bản được giữ trong chuỗi theo cách đọc của cmdlet. <code>$text.Length</code> trong .NET là số **UTF-16 code units**, không phải số byte của file và không phải lúc nào bằng số ký tự người dùng nhìn thấy.

Với file lớn, cách đọc toàn bộ vào một chuỗi có thể tốn nhiều RAM hơn xử lý tuần tự từng dòng. Không chọn <code>-Raw</code> chỉ vì thấy cú pháp ngắn hơn nếu không cần toàn bộ văn bản.

### 7.3. -AsByteStream: đọc như byte trong PowerShell hiện đại

Trong PowerShell 7 có hỗ trợ <code>-AsByteStream</code>:

~~~powershell
[byte[]]$bytes = Get-Content -LiteralPath './sample.bin' -AsByteStream -Raw
Write-Output "So byte: $($bytes.Length)"
~~~

Kết quả là một mảng byte, không phải một chuỗi text đã qua giải mã. Có thể kiểm tra vài byte đầu bằng thao tác trên mảng:

~~~powershell
[byte[]]$bytes = Get-Content -LiteralPath './sample.bin' -AsByteStream -Raw

if ($bytes.Length -gt 0) {
    Write-Output "Byte dau: $($bytes[0])"
}
~~~

**Điều kiện phiên bản:** <code>-AsByteStream</code> không phải tham số có ở Windows PowerShell 5.1. Windows PowerShell cũ có cơ chế đọc byte khác (ví dụ <code>-Encoding Byte</code>), nhưng không nên sao chép lệnh <code>-AsByteStream</code> từ PowerShell 7 sang 5.1 rồi giả định chạy được.

Cũng cần phân biệt **mảng byte** với việc mảng này bị PowerShell tự liệt kê thành nhiều đối tượng khi gửi qua pipeline. Một biến kiểu <code>[byte[]]</code> có thể chứa đúng byte của file, nhưng khi truyền qua những cmdlet khác, hãy kiểm tra chúng có nhận nguyên mảng byte hay từng phần tử. Không tự suy luận rằng mọi pipeline đối tượng đều là kênh byte-transparent.

## 8. Độ dài, newline và encoding: số liệu nào đang được đếm?

Ba câu hỏi tưởng giống nhau thực ra có kết quả khác nhau.

| Câu hỏi | Công cụ/biểu thức minh họa | Đơn vị cần hiểu |
| --- | --- | --- |
| File có bao nhiêu byte? | <code>wc -c</code> hoặc <code>[byte[]].Length</code> | Byte |
| File có bao nhiêu LF? | <code>wc -l</code> | Ký tự xuống dòng LF trong luồng |
| Bộ đọc văn bản tạo bao nhiêu dòng? | <code>@(Get-Content ...).Count</code> | Số đối tượng chuỗi từ cmdlet |
| Chuỗi .NET dài bao nhiêu? | <code>$text.Length</code> | UTF-16 code units |
| Chuỗi mã hóa UTF-8 thành bao nhiêu byte? | <code>[Text.Encoding]::UTF8.GetByteCount($text)</code> | Byte của chuỗi sau mã hóa |

### 8.1. LF và CRLF thay đổi byte nhưng có thể không đổi số dòng logic

Trên hệ Unix, chạy:

~~~bash
printf 'A\nB\n' | od -An -tx1
printf 'A\r\nB\r\n' | od -An -tx1
~~~

Các chuỗi byte tương ứng:

~~~text
41 0a 42 0a
41 0d 0a 42 0d 0a
~~~

- LF là <code>0A</code>.
- CR là <code>0D</code>.
- CRLF là cặp <code>0D 0A</code>.

Cả hai trường hợp đều có thể được người dùng hiểu là **hai dòng**, nhưng kích thước lần lượt là 4 và 6 byte. Nếu một công cụ trên Unix chỉ tách theo LF, một ký tự CR ở cuối nội dung dòng có thể còn lại khi xử lý file CRLF. Một bộ đọc text của PowerShell có thể nhận diện CRLF như dấu kết thúc dòng và không trả cặp ký tự đó trong đối tượng dòng.

### 8.2. BOM và việc giải mã

Một số file UTF-8 có tiền tố BOM <code>EF BB BF</code>; một số không có. Các phiên bản PowerShell và công cụ khác nhau có **mặc định encoding** khác nhau, đặc biệt giữa Windows PowerShell 5.1 và PowerShell 7.

Vì vậy, “đọc được nội dung giống nhau” không chứng minh file có byte giống nhau. Khi việc khôi phục byte là yêu cầu, hãy dùng công cụ byte hoặc so sánh checksum. Khi việc xử lý văn bản là yêu cầu, hãy xác định encoding đúng và kiểm thử cả UTF-8, các dạng newline, ký tự tiếng Việt và BOM khi có liên quan.

### 8.3. Đếm byte và ký tự trong PowerShell không giống nhau

~~~powershell
$text = 'é'
Write-Output "UTF-16 code units: $($text.Length)"
Write-Output "UTF-8 bytes: $([Text.Encoding]::UTF8.GetByteCount($text))"
~~~

Đối với ký tự đơn <code>é</code> thông thường, <code>.Length</code> là 1 và số byte UTF-8 là 2. Với emoji hoặc ký tự tổ hợp, quan hệ giữa số grapheme, Unicode code point và UTF-16 code units còn phức tạp hơn.

## 9. Byte NUL và tên file có ký tự newline

### 9.1. Không nên coi tên file luôn là một dòng

Trên Unix, tên file có thể chứa dấu cách, tab và newline (ngoại trừ dấu <code>/</code> trong thành phần tên và byte NUL). Vì vậy:

~~~bash
find . -type f | while IFS= read -r file; do
    printf 'File: %s\n' "$file"
done
~~~

không phải phương án bảo toàn đầy đủ mọi tên file: tên có newline có thể bị chia thành nhiều bản ghi giả.

Nếu cả hai công cụ hỗ trợ giao thức NUL, dùng **NUL-delimited records**:

~~~bash
find . -type f -print0 |
    while IFS= read -r -d '' file; do
        printf 'File: %q\n' "$file"
    done
~~~

Trong Bash, <code>read -d ''</code> dùng NUL làm dấu kết thúc; <code>-r</code> giữ backslash. <code>printf '%q'</code> hiển thị đường dẫn theo dạng escape hữu ích cho việc quan sát ở Bash, không phải serializer tên file dành cho mọi chương trình.

Đây là ví dụ cho thấy **bản ghi không nhất thiết được phân tách bằng newline**. Một pipeline vẫn truyền byte; hai chương trình phải thỏa thuận dấu phân tách record.

Nếu chỉ muốn thao tác với từng file mà không phải tự parse tên file thành text, <code>find ... -exec command {} +</code> cũng là hướng tiếp cận phù hợp khi công cụ và nhiệm vụ cho phép.

### 9.2. Binary data chứa NUL cần công cụ byte

~~~bash
printf 'A\000B' | od -An -tx1
~~~

Dấu NUL xuất hiện trong **nội dung nhị phân** cũng không nên được chuyển qua biến shell để giữ nguyên byte. Quoting giúp bảo vệ từ/đối số, nhưng **không thể làm biến Bash lưu được NUL nhúng**.

Ngược lại, đối tượng <code>[byte[]]</code> trong PowerShell có thể chứa các phần tử bằng 0; điều cần kiểm tra là cách các cmdlet và luồng native nhận hoặc ghi mảng đó, không phải bản thân khả năng biểu diễn byte 0.

## 10. Dữ liệu có cấu trúc: CSV, JSON và ranh giới đối tượng

Không phải mọi file text đều là “một dòng tương ứng một đối tượng”. Mỗi định dạng có **quy tắc riêng** để biểu diễn trường, kiểu dữ liệu, dấu nháy và bản ghi.

### 10.1. CSV: cần parser, không chỉ cắt theo dấu phẩy

Ví dụ dữ liệu CSV:

~~~csv
Name,Department
"Lan, Anh",Engineering
Minh,"Research, Data"
~~~

Nếu dùng <code>cut -d, -f1</code>, kết quả cho trường <code>Name</code> ở dòng thứ hai sẽ bị cắt sai: dấu phẩy bên trong cặp dấu nháy là **một phần của giá trị**, không phải dấu phân tách cột.

Trong PowerShell:

~~~powershell
$rows = Import-Csv -LiteralPath './people.csv'
$rows | Where-Object { $_.Department -eq 'Engineering' } |
    Select-Object -Property Name, Department
~~~

<code>Import-Csv</code> phân tích cú pháp CSV thành các đối tượng có thuộc tính dựa trên header. Với dữ liệu mẫu, <code>Name</code> có thể là <code>Lan, Anh</code> thay vì bị cắt ở dấu phẩy đầu tiên.

**Giới hạn cần biết:** thuộc tính từ CSV thường được nhập dưới dạng **chuỗi**; một cột có nội dung <code>42</code> chưa chắc đã là giá trị số nguyên 42. Khi cần tính toán, hãy chuyển đổi và xác thực kiểu một cách có chủ đích.

Encoding, ký tự phân tách cột và dấu quote phải phù hợp với file thực tế. Không mặc định mọi CSV đều dùng dấu phẩy: một số nguồn dùng dấu chấm phẩy hoặc Tab và cần cấu hình bộ đọc tương ứng.

### 10.2. JSON: đối tượng không đồng nghĩa với từng dòng text

Ví dụ JSON:

~~~json
{
  "service": "api",
  "enabled": true,
  "retry": 3,
  "tags": ["internal", "stable"]
}
~~~

JSON có thể được trình bày trên nhiều dòng. Do đó, một pipeline chỉ thao tác “mỗi dòng một bản ghi” không tự hiểu một **đối tượng JSON** bắt đầu/kết thúc ở đâu.

Trong PowerShell:

~~~powershell
$data = Get-Content -LiteralPath './config.json' -Raw | ConvertFrom-Json
Write-Output "Service=$($data.service)"
Write-Output "Retry=$($data.retry)"
~~~

<code>Get-Content -Raw</code> tạo một chuỗi văn bản cho parser; <code>ConvertFrom-Json</code> giải mã chuỗi đó thành dữ liệu có cấu trúc. Các thuộc tính <code>service</code>, <code>retry</code> được truy cập bằng tên, không cần cắt vị trí ký tự.

Với Bash, có thể dùng công cụ JSON như <code>jq</code> nếu đã cài:

~~~bash
jq -r '.service' './config.json'
jq -r '.retry' './config.json'
~~~

Trong trường hợp này, shell và pipe vẫn làm việc với **byte**, nhưng chính <code>jq</code> thực hiện phân tích **ngữ nghĩa JSON**. Kết quả <code>jq -r</code> lại được xuất ra thành text; nó không tự biến thành đối tượng có kiểu trong Bash.

### 10.3. NDJSON: một bản ghi JSON trên mỗi dòng theo thỏa thuận

**NDJSON** (*newline-delimited JSON*) dùng quy tắc mỗi dòng là một giá trị JSON hoàn chỉnh, thường là một đối tượng. Ví dụ:

~~~json
{"level":"INFO","message":"start"}
{"level":"ERROR","message":"disk full"}
{"level":"ERROR","message":"timeout"}
~~~

Đây là ví dụ về **giao thức dòng có cấu trúc**: dấu newline tách các bản ghi, và mỗi bản ghi lại cần parser JSON. Các dấu newline nằm trong giá trị chuỗi JSON phải được biểu diễn bằng escape theo chuẩn JSON, chứ không phải newline vật lý làm đứt bản ghi.

Nếu có <code>jq</code>:

~~~bash
jq -c 'select(.level == "ERROR")' './events.ndjson'
~~~

<code>jq</code> phân tích từng giá trị JSON rồi áp điều kiện trên thuộc tính <code>level</code>. Đây là cách xử lý **ngữ nghĩa đối tượng bên trong một chương trình native**; đường ống giữa các tiến trình Unix vẫn truyền byte.

### 10.4. Xuất đối tượng không phải là in bảng cho máy khác parse

PowerShell:

~~~powershell
Get-Process -Id $PID |
    Select-Object ProcessName, Id |
    Export-Csv -LiteralPath './process.csv' -NoTypeInformation
~~~

Lúc đầu là đối tượng .NET; <code>Export-Csv</code> serialize thuộc tính thành CSV rồi ghi file. Với dữ liệu trao đổi giữa các chương trình, định dạng CSV/JSON phù hợp hơn việc cố parse văn bản hiển thị từ <code>Format-Table</code>.

Nhưng **serialize không bảo toàn toàn bộ đối tượng**: phương thức, nhiều kiểu đặc thù, thông tin runtime hoặc tham chiếu có thể bị mất hay đổi cách biểu diễn. Khi cần truyền dữ liệu có hợp đồng rõ ràng, hãy định nghĩa schema và kiểm tra bước import ở đầu nhận.

## 11. Cùng một nhiệm vụ ở ba cấp độ

Giả sử bạn có các dòng sau:

~~~text
INFO startup
ERROR disk full
ERROR timeout
~~~

### 11.1. Câu hỏi cấp byte: có bao nhiêu byte?

Trong Bash trên Unix:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' | wc -c
~~~

Kết quả là số byte UTF-8 được <code>printf</code> ghi ra; với các ký tự ASCII trong ví dụ, không có khác biệt giữa byte và số ký tự ASCII, nhưng newline vẫn chiếm byte.

Nếu cần xem chính xác phần cuối:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    od -An -tx1
~~~

Cách này giúp kiểm tra có LF cuối cùng hay không và liệu luồng có ký tự điều khiển nào.

### 11.2. Câu hỏi cấp dòng: có mấy dòng chứa ERROR?

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep -F 'ERROR' |
    wc -l
~~~

Kết quả dự kiến là **2**, vì hai dòng chứa chuỗi <code>ERROR</code>. Nếu nghiệp vụ muốn **bắt đầu bằng** <code>ERROR</code>, có thể dùng biểu thức dòng:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep '^ERROR ' |
    wc -l
~~~

Chặng <code>grep</code> phân tích dữ liệu theo dòng; <code>wc -l</code> lại đếm byte LF trên stdout của grep. Hai chặng có thể chạy chồng lấp theo thời gian, nhưng chúng vẫn trao đổi dữ liệu byte qua pipe.

### 11.3. Câu hỏi cấp đối tượng: Level bằng ERROR?

Trong PowerShell:

~~~powershell
$entries = @('INFO startup', 'ERROR disk full', 'ERROR timeout') |
    ForEach-Object {
        $parts = $_ -split ' ', 2
        [pscustomobject]@{
            Level   = $parts[0]
            Message = $parts[1]
        }
    }

$errors = @($entries | Where-Object { $_.Level -eq 'ERROR' })
Write-Output "So doi tuong loi: $($errors.Count)"
$errors | Select-Object Level, Message
~~~

Kết quả số đối tượng lỗi là **2**. Ở đây, <code>-split ' ', 2</code> là **quy ước của ví dụ**: mỗi bản ghi có Level ở trước dấu cách đầu tiên, phần còn lại là Message. Đừng dùng cách tách này thay parser khi đầu vào có định dạng phức tạp hoặc không tuân thủ hợp đồng.

Sau khi đã có đối tượng, ta có thể truy cập <code>$_.Level</code> trực tiếp. Nếu sau này dữ liệu có thêm <code>Timestamp</code> hoặc <code>Source</code>, có thể mở rộng schema và bộ lọc thay vì đếm cột theo vị trí hiển thị.

## 12. Chuyển từ cấp này sang cấp khác: bước nào có thể làm mất thông tin?

Khi thiết kế pipeline dữ liệu, hãy chú ý mọi **ranh giới chuyển đổi**:

~~~mermaid
flowchart TD
    A["Byte từ file / native stdout"] --> B{"Biết encoding chưa?"}
    B -->|Chưa| C["Giữ byte; không tự giải mã"]
    B -->|Rồi| D["Decode thành text"]
    D --> E{"Dấu phân tách bản ghi rõ ràng?"}
    E -->|Chưa| F["Giữ chuỗi / xác định framing"]
    E -->|Rồi| G["Tách các bản ghi hoặc dòng"]
    G --> H{"Có schema / parser hợp lệ?"}
    H -->|Có| I["Tạo đối tượng có thuộc tính"]
    H -->|Không| J["Chỉ xử lý như chuỗi dòng"]
    I --> K["Serialize để lưu / truyền sang hệ khác"]
~~~

Những lỗi dễ mắc:

1. **Đọc binary như text:** byte không hợp lệ theo encoding có thể bị thay bằng ký tự thay thế hoặc làm parser báo lỗi.
2. **Chuẩn hóa newline ngoài ý muốn:** CRLF thành LF, bỏ LF cuối hoặc thêm LF cuối.
3. **Tách sai bản ghi:** dùng newline với tên file Unix, CSV có trường nhiều dòng hoặc một giao thức không dùng newline.
4. **Mất kiểu:** số nguyên hoặc Boolean từ JSON bị chuyển thành chuỗi khi xuất CSV rồi nhập lại.
5. **Mất ranh giới đối số:** đưa text vào shell mà không quote, hoặc dùng chuỗi ghép lệnh qua <code>eval</code>.
6. **Mất cấu trúc đối tượng khi hiển thị:** dùng <code>Format-Table</code> rồi parse cột có chiều rộng tùy terminal.
7. **Tự tin quá mức vào pipe:** tưởng rằng mọi chặng hiểu encoding hoặc record format giống nhau chỉ vì nối được stdin/stdout.

### 12.1. Ghi log theo dòng không có nghĩa dòng luôn đến ngay

Các chương trình có thể **buffer stdout** khi nối với pipe, trong khi khi chạy tương tác trên terminal lại flush thường xuyên hơn. Một lệnh như <code>sort</code> thường cần thu thập nhiều đầu vào trước khi xuất kết quả.

Do đó, pipeline byte có thể **stream theo luồng** nhưng việc xuất **dòng** còn phụ thuộc cách chương trình flush hoặc xử lý. Trong PowerShell, pipeline đối tượng cũng có chặng stream từng object và chặng phải tích lũy như <code>Sort-Object</code>.

Đừng đồng nhất “các chặng pipeline có thể chạy chồng lấp” với “mỗi dòng hoặc mỗi đối tượng chắc chắn được xử lý tức thì”.

### 12.2. Chọn kích thước và cách đọc phù hợp

- Xử lý file nhị phân lớn: dùng **stream byte/block** và tránh nạp toàn bộ vào RAM nếu không cần.
- Xử lý log rất lớn: dùng **bộ đọc dòng tuần tự** thay vì <code>Get-Content -Raw</code> rồi giữ một chuỗi khổng lồ.
- Xử lý CSV/JSON: chọn **parser có khả năng streaming** nếu file lớn và công cụ có hỗ trợ; một parser đọc toàn bộ tài liệu có thể cần nhiều bộ nhớ.
- Xử lý đối tượng PowerShell: nhiều cmdlet có thể stream, nhưng các phép sắp xếp/nhóm/tổng hợp có thể phải giữ dữ liệu.
- Đo tốc độ: xem cả throughput, latency, memory và vị trí chặng chậm, không chỉ số lệnh trong pipeline.

## 13. Kiểm soát lỗi khi chuyển dữ liệu qua pipeline

### 13.1. Bash mặc định có thể che lỗi của chặng đầu

~~~bash
false | true
printf 'Trang thai mac dinh: %s\n' "$?"
~~~

Trong Bash thông thường, pipeline có thể trả **0** vì trạng thái mặc định lấy từ chặng cuối, dù chặng đầu trả mã khác 0.

Để kiểm tra trạng thái mỗi chặng:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Trang thai chang 1: %s\n' "${codes[0]}"
printf 'Trang thai chang 2: %s\n' "${codes[1]}"
~~~

Bash cung cấp mảng <code>PIPESTATUS</code> chứa trạng thái của pipeline vừa hoàn thành. Hãy **sao chép ngay** trước khi chạy lệnh khác, vì các lệnh tiếp theo có thể cập nhật giá trị đó.

Để phát hiện lỗi của chặng trước khi sử dụng trạng thái chung:

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'Voi pipefail: %s\n' "$rc"
)
~~~

Kết quả dự kiến là **1**. Tuy vậy, khi dùng <code>grep</code>, exit code **1** có thể chỉ nghĩa là *không tìm thấy dòng khớp*, chứ không nhất thiết là file hỏng. Hãy xác định điều gì được coi là “kết quả không có dữ liệu” và điều gì là lỗi thật.

### 13.2. PowerShell: phân biệt lỗi của cmdlet với exit code native

Với cmdlet đọc file, có thể yêu cầu lỗi đọc trở thành terminating error để xử lý:

~~~powershell
try {
    $lines = @(Get-Content -LiteralPath './app.log' -ErrorAction Stop)
    Write-Output "Da doc $($lines.Count) dong"
}
catch {
    Write-Error "Khong doc duoc file: $($_.Exception.Message)"
}
~~~

Với native executable, hãy kiểm tra mã thoát:

~~~powershell
git --version
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Git that bai voi exit code $exitCode"
}
~~~

Ví dụ native giả định Git đã được cài. <code>$LASTEXITCODE</code> là mã thoát của native process được gọi gần đây; <code>$?</code> chỉ mô tả trạng thái thành công gần nhất theo ngữ nghĩa PowerShell. Cơ chế lỗi native cũng có khác biệt giữa các phiên bản PowerShell, vì vậy script cần kiểm tra trên đúng phiên bản mục tiêu.

Đừng coi **stderr** luôn đồng nghĩa với mã lỗi khác 0, vì có chương trình viết cảnh báo hoặc tiến độ vào stderr dù hoàn thành thành công.

## 14. An toàn đường dẫn, quoting và dữ liệu người dùng

### 14.1. Trong Bash, giữ ranh giới đối số

~~~bash
query='error text'
file='./log archive/app 2026.log'

grep -F -- "$query" "$file"
~~~

- <code>"$query"</code> giữ giá trị tìm kiếm thành một đối số.
- <code>"$file"</code> giữ đường dẫn chứa dấu cách thành một đối số.
- <code>grep -F</code> tìm **chuỗi cố định**, không đọc đầu vào như biểu thức chính quy.
- <code>--</code> (nếu công cụ hỗ trợ) kết thúc phần tùy chọn, hữu ích khi giá trị có thể bắt đầu bằng dấu <code>-</code>.

Quoting bảo vệ **cú pháp shell và ranh giới argv**, nhưng không tự xác thực rằng đường dẫn nằm trong thư mục được phép, hoặc văn bản là CSV/JSON hợp lệ.

### 14.2. Trong PowerShell, phân biệt Path và LiteralPath

~~~powershell
$file = './log[backup].txt'
Get-Content -LiteralPath $file
~~~

Nhiều cmdlet PowerShell cho phép ký tự wildcard ở tham số <code>-Path</code>. <code>-LiteralPath</code> nói rõ rằng bạn đang truyền **tên file literal**. Việc đặt tên file trong dấu nháy không tự ngăn cmdlet diễn giải wildcard nếu tham số đó được thiết kế như pattern.

### 14.3. Đừng ghép dữ liệu thành mã shell

Không dùng <code>eval</code> trong Bash hoặc <code>Invoke-Expression</code> trong PowerShell chỉ để xử lý dấu cách/dấu nháy của dữ liệu. Chúng có thể làm dữ liệu không tin cậy được **phân tích lại thành mã**, tạo rủi ro command injection.

Hãy truyền tham số như các **giá trị độc lập**, và dùng parser/serializer cho đúng lớp dữ liệu đích. Với JSON, hãy dùng JSON library; với CSV, dùng CSV parser; với file nhị phân, dùng byte stream. Không có một cách escape chung dùng đúng cho cả shell, regex, JSON và CSV.

## 15. Bảng quyết định: khi nào chọn byte, dòng hay đối tượng?

| Mục tiêu thực tế | Đơn vị nên ưu tiên | Công cụ/cách tiếp cận |
| --- | --- | --- |
| Kiểm tra file ảnh nén có bị đổi byte không | Byte | Checksum/hash, so sánh byte |
| Xác định BOM, CRLF hoặc NUL | Byte | <code>od</code>, bộ đọc byte |
| Đếm LF của một file | Byte/newline | <code>wc -l</code> với ý nghĩa đếm LF |
| Lọc log “mỗi bản ghi một dòng” | Dòng | <code>grep</code>, <code>awk</code>, <code>Get-Content</code> |
| Trích thông tin CSV có trường chứa dấu phẩy | Đối tượng sau parse CSV | <code>Import-Csv</code> hoặc parser CSV tương ứng |
| Lọc cấu hình JSON theo tên thuộc tính | Đối tượng sau parse JSON | <code>ConvertFrom-Json</code>, <code>jq</code> |
| Lọc tiến trình theo PID | Đối tượng PowerShell | <code>Get-Process</code>, <code>Where-Object</code> |
| Truyền danh sách tên file Unix bất kỳ qua pipeline | Bản ghi byte phân tách NUL hoặc argv | <code>find -print0</code>, <code>read -d ''</code>, <code>find -exec</code> |
| Lưu lại bản báo cáo để hệ khác đọc | Định dạng có schema | CSV/JSON serializer, encoding quy định |
| Truyền file binary lớn giữa các chương trình | Byte stream | stdin/stdout byte, file descriptor |
| Hiển thị một bảng cho con người | Đối tượng → presentation | <code>Format-Table</code> tại bước cuối |

**Quy tắc chọn:** hãy bắt đầu từ **hợp đồng của dữ liệu**. Nếu dữ liệu là file PNG, đừng “xử lý theo dòng” chỉ vì có thể dùng <code>cat</code>. Nếu nguồn là đối tượng PowerShell, đừng serialize thành text rồi parse lại trừ khi cần giao tiếp với hệ thống khác. Nếu nguồn là log mỗi dòng một bản ghi, không nhất thiết phải dựng object nếu chỉ cần grep một chuỗi đơn giản.

## 16. Thực hành tự kiểm tra

### Bài 1. Byte khác số ký tự

Trên Unix với locale/file script UTF-8:

~~~bash
printf 'é\n' | wc -c
printf 'é\n' | od -An -tx1
~~~

**Câu hỏi:** Vì sao số byte là 3 dù chỉ có ký tự <code>é</code> và một lần xuống dòng?

**Đáp án:** UTF-8 dùng hai byte cho <code>é</code>, thêm LF một byte.

### Bài 2. Dòng cuối thiếu newline

~~~bash
printf 'alpha\nbeta\ngamma' | wc -l
printf 'alpha\nbeta\ngamma\n' | wc -l
~~~

**Kỳ vọng:** lần lượt là 2 và 3. Giải thích vì sao <code>wc -l</code> không phải bộ đếm bản ghi logic cho mọi file.

### Bài 3. Nhận diện CRLF bằng byte

~~~bash
printf 'A\r\nB\r\n' | od -An -tx1
~~~

**Kỳ vọng:** nhìn thấy <code>0d 0a</code> hai lần. Giải thích tại sao file hai dòng CRLF nhiều byte hơn bản LF.

### Bài 4. PowerShell: từng dòng và cả file

Giả sử có file <code>app.log</code> gồm nhiều dòng:

~~~powershell
$lines = @(Get-Content -LiteralPath './app.log')
$raw   = Get-Content -LiteralPath './app.log' -Raw

Write-Output "Line objects: $($lines.Count)"
Write-Output "Raw string units: $($raw.Length)"
~~~

**Câu hỏi:** Vì sao hai con số này không cùng đơn vị? <code>-Raw</code> có thể kém phù hợp khi file rất lớn như thế nào?

**Gợi ý:** một con số đếm đối tượng dòng, con số kia đếm UTF-16 code units trong chuỗi được giải mã; đọc toàn bộ có thể dùng nhiều RAM.

### Bài 5. Lọc và đếm theo dòng

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep '^ERROR ' |
    wc -l
~~~

**Kỳ vọng:** 2. Xác định chính xác bộ phận nào xử lý dòng và bộ phận nào đếm byte LF.

### Bài 6. Tạo đối tượng từ bản ghi đã có quy ước

~~~powershell
$record = 'ERROR disk full'
$parts = $record -split ' ', 2

$item = [pscustomobject]@{
    Level   = $parts[0]
    Message = $parts[1]
}

$item.Level
$item.Message
~~~

**Kỳ vọng:** <code>ERROR</code> và <code>disk full</code>. Giải thích vì sao cách split này chỉ dùng được khi dữ liệu tuân theo quy ước đã nêu, không thay parser CSV/JSON.

### Bài 7. CSV không phải chỉ là chuỗi có dấu phẩy

Cho bản ghi:

~~~csv
"Lan, Anh",Engineering
~~~

**Câu hỏi:** nếu tách theo mọi dấu phẩy mà không hiểu dấu quote, tên sẽ bị xử lý thế nào? Tại sao cần một parser CSV?

**Đáp án:** dấu phẩy trong tên không phải dấu phân cột. Parser CSV biết dấu quote đang bảo vệ dấu phân tách nội bộ.

### Bài 8. Byte NUL và ranh giới bản ghi

~~~bash
printf 'A\000B\n' | od -An -tx1
~~~

**Kỳ vọng:** <code>41 00 42 0a</code>. Giải thích vì sao không nên cất các byte này vào một biến Bash rồi mong khôi phục nguyên vẹn.

### Bài 9. Phát hiện lỗi chặng đầu trong pipeline

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s, Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Kỳ vọng:** <code>First=1, Last=0</code>. Thử thêm <code>set -o pipefail</code> trong một subshell và giải thích cách nó thay đổi trạng thái pipeline chung.

## 17. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| Dấu pipe trong Bash truyền “dòng” | Pipe của hệ điều hành truyền **byte**; chặng đọc quyết định cách chia dòng |
| Mỗi ký tự luôn bằng một byte | Encoding như UTF-8 có thể dùng nhiều byte cho một ký tự |
| <code>wc -l</code> đếm mọi dòng văn bản | Nó đếm **newline**, nên dòng cuối thiếu LF không được đếm như newline |
| Một dòng luôn là một bản ghi hoàn chỉnh | CSV có trường nhiều dòng; JSON có thể trải trên nhiều dòng |
| Lệnh native trong PowerShell tạo object có schema tự động | Native stdout thường đi qua ranh giới văn bản/byte; muốn object cần parser rõ ràng |
| <code>Get-Content -Raw</code> trả byte gốc | Nó trả **chuỗi văn bản** đã giải mã, không phải byte array |
| Đối tượng hiển thị dưới dạng bảng thì bản chất là bảng text | Formatting chỉ là cách trình bày; đối tượng vẫn có thuộc tính/kiểu |
| Xuất đối tượng thành CSV rồi nhập lại giữ nguyên kiểu .NET | Thường mất một số thông tin kiểu, đặc biệt các trường CSV được đọc lại như chuỗi |
| Quote tên file giải quyết mọi rủi ro | Quoting chỉ bảo vệ ranh giới/cú pháp shell; cần xác thực đường dẫn và định dạng riêng |
| Pipeline có nhiều chặng thì mọi thứ đều song song | Streaming/đồng thời không đồng nghĩa parallelism; buffering có thể chặn kết quả |
| Không có lỗi ở chặng cuối nghĩa là cả pipeline thành công | Bash mặc định có thể che lỗi chặng đầu; cần chính sách kiểm tra trạng thái |

## 18. Checklist khi xây dựng một pipeline xử lý dữ liệu

1. **Đơn vị dữ liệu là gì?** Byte, dòng, record phân tách NUL hay object có schema?
2. **Nguồn và đích dùng encoding nào?** UTF-8, BOM, ANSI/code page hoặc dữ liệu nhị phân?
3. **Ranh giới bản ghi là gì?** LF, CRLF, NUL, chiều dài cố định hay parser định dạng?
4. **Một record có thể chứa newline, dấu phẩy hoặc dấu nháy không?** Nếu có, bộ tách đơn giản có còn đúng?
5. **Có cần bảo toàn byte gốc không?** Nếu có, tránh tự động đọc/ghi lại qua text encoding.
6. **Có đang làm việc với đối tượng PowerShell không?** Dùng thuộc tính và kiểu trước khi format/export.
7. **Chặng nào phải serialize hoặc parse?** Xác định rõ bước CSV/JSON và hợp đồng schema.
8. **Dữ liệu có lớn không?** Chọn streaming, tránh vô tình giữ cả file trong RAM.
9. **Đã xử lý tên file có dấu cách hoặc ký tự đặc biệt chưa?** Quote đúng Bash, dùng <code>-LiteralPath</code> đúng PowerShell.
10. **Đã kiểm tra stdout, stderr và mã thoát chưa?** Đừng bỏ qua lỗi đọc file, parser hoặc chặng đầu.
11. **Có thử các ca ranh giới chưa?** File rỗng, dòng cuối thiếu LF, Unicode, CRLF, NUL và CSV có dấu phẩy trong giá trị.
12. **Đã thử với đúng shell/phiên bản chưa?** Bash, Windows PowerShell 5.1 và PowerShell 7 có thể khác nhau về encoding, native invocation và kiểu dữ liệu.

---

**Ghi nhớ:** Xử lý **theo byte** bảo toàn và thao tác trên dữ liệu nguyên thủy; xử lý **theo dòng** dùng một quy ước phân tách văn bản; còn xử lý **theo đối tượng** dựa vào cấu trúc, kiểu và thuộc tính. Trong Bash, pipeline giữa chương trình ngoài truyền byte, còn <code>grep</code>/<code>awk</code> tự tạo ý nghĩa dòng. Trong PowerShell, pipeline giữa cmdlet thường truyền đối tượng, nhưng khi đọc file hoặc giao tiếp với chương trình native vẫn tồn tại ranh giới text/byte và encoding. Chọn đúng cấp độ, xác định rõ lúc parse/serialize, bảo vệ đường dẫn và kiểm tra mã thoát sẽ giúp công việc tự động hóa chính xác, an toàn và dễ kiểm chứng.
