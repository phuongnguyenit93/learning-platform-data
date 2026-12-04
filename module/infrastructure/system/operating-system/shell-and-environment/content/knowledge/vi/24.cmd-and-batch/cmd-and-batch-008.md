# Quy tắc dấu nháy và escape bằng dấu mũ

## 1. Khi gõ một lệnh CMD, ký tự nào là dữ liệu và ký tự nào điều khiển?

Giả sử trên Windows bạn muốn in câu **`A & B`**, mở một thư mục **`C:\Program Files\My Tool`**, hoặc truyền chuỗi **`x|y`** làm tham số. Nếu viết lệnh mà không hiểu cú pháp của `cmd.exe`, ký tự `&` có thể tách hai lệnh, `|` có thể tạo pipeline, dấu cách có thể làm tách đối số và `>` có thể chuyển hướng output sang tệp.

Vì vậy cần phân biệt **ba việc khác nhau**:

1. **Quoting (dùng dấu nháy):** yêu cầu trình phân tích lệnh giữ một đoạn văn bản trong ngữ cảnh phù hợp, đặc biệt với đường dẫn có dấu cách hoặc nhiều metacharacter.
2. **Escaping (thoát ký tự):** dùng dấu mũ `^` để yêu cầu một ký tự có ý nghĩa cú pháp được xử lý như dữ liệu trong những ngữ cảnh nhất định.
3. **Variable expansion (mở rộng biến):** biến `%NAME%` và đôi khi `!NAME!` được thay bằng nội dung của chúng ở **những giai đoạn phân tích khác nhau**. Dấu nháy kép **không mặc nhiên tắt** các giai đoạn ấy.

Đây là bài học của chương **CMD và batch**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh qua shell, quoting, đường dẫn, biến môi trường, luồng vào ra, pipeline và mã thoát, đồng thời phân biệt **CMD, Bash và PowerShell** để viết script an toàn, dễ kiểm tra. Phạm vi trực tiếp của bài là **cú pháp `cmd.exe` trên Windows và file `.bat`/`.cmd`**, không phải cú pháp tùy ý của ứng dụng được gọi.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích tại sao **`"`** có ý nghĩa quote trong CMD còn **`'`** thường không.
- Dùng `set "VAR=value"`, `"%VAR%"` và `"%~1"` đúng tình huống.
- Dùng dấu mũ `^` để in/truyền các ký tự đặc biệt như `&`, `|`, `<`, `>`, `(`, `)` và `^` khi thích hợp.
- Biết lúc nào **không cần** dấu mũ trong chuỗi đã được bao bằng dấu nháy kép.
- Phân biệt thoát ký tự `^` với mở rộng `%var%`, `!var!`, và ký tự phần trăm trong batch.
- Giải thích vì sao code trong nhóm ngoặc `( ... )` có thể thấy **giá trị biến cũ**.
- Nhận ra rủi ro khi dữ liệu chưa tin cậy được ghép thành lệnh, đặc biệt với `CALL`, `cmd /c`, pipeline và delayed expansion.
- Kiểm tra đường dẫn, tham số, redirection và mã thoát mà không vô tình tạo lệnh thứ hai.

### 1.2. Bảng ký tự cần ghi nhớ

| Ký tự/cấu trúc | Ý nghĩa thường gặp trong `cmd.exe` | Lưu ý |
| --- | --- | --- |
| `"text"` | Ngữ cảnh nháy kép | Bao đường dẫn/đối số có dấu cách; không ngăn `%VAR%` mở rộng |
| `'text'` | Nháy đơn thường là ký tự dữ liệu | **Không** tương đương single quote của Bash |
| `^` | Escape character của CMD | Có thể thoát một metacharacter; phụ thuộc ngữ cảnh/giai đoạn parse |
| `&` | Ghép lệnh bất kể kết quả (theo cú pháp) | Có thể cần `^&` khi muốn ký tự dữ liệu |
| `&&` | Chạy lệnh sau nếu lệnh trước thành công | Không đồng nghĩa dấu `&` đơn |
| Hai dấu ống đứng liên tiếp | Chạy lệnh sau nếu lệnh trước thất bại | Toán tử điều kiện của CMD |
| Một dấu ống đứng | Pipeline | Đặt dấu mũ trước nó khi muốn ký tự literal trong ngữ cảnh phù hợp |
| `<`, `>`, `>>` | Chuyển hướng stdin/stdout và nối tệp | Quote **đường dẫn đích**, hoặc escape dấu khi muốn in |
| `(`, `)` | Nhóm lệnh/khối trong `IF`/`FOR` | Có quy tắc parse toàn khối cần chú ý |
| `%VAR%` | Mở rộng biến môi trường kiểu CMD | Thời điểm mở rộng khác delayed expansion |
| `!VAR!` | Mở rộng biến khi delayed expansion bật | Có thể biến đổi dữ liệu chứa `!` |
| `%%A` trong batch `FOR` | Cú pháp biến lặp của batch | Prompt tương tác thường dùng `%A` |

Quy tắc trong bảng **không áp dụng nguyên xi cho mọi chương trình Windows**. `cmd.exe` phân tích dòng lệnh trước, nhưng một chương trình đích có thể có parser tham số khác, ví dụ cách hiểu dấu nháy kép của C runtime, PowerShell hoặc ứng dụng tự triển khai.

### 1.3. Sơ đồ cách tư duy

```mermaid
flowchart TD
    A["Dòng nhập CMD / file batch"] --> B["Mở rộng biến và phân tích cú pháp theo ngữ cảnh"]
    B --> C{"Ký tự điều khiển hay dữ liệu?"}
    C -->|"& | < > ( ) không được bảo vệ"| D["Ghép lệnh / pipe / redirect / grouping"]
    C -->|"Quote hoặc escape phù hợp"| E["Ký tự trong tên lệnh, đối số hay text"]
    D --> F["Lệnh hoặc các công đoạn được thực thi"]
    E --> F
    F --> G["Chương trình đích phân tích argv / input riêng"]
```

Thứ tự nội bộ thực tế của `cmd.exe` có nhiều pha và ngoại lệ (batch, `CALL`, `FOR`, pipe, delayed expansion). Sơ đồ là **mô hình khái niệm**, không phải thuật toán parser chính thức đầy đủ. Khi chạy lệnh có dữ liệu chưa tin cậy, không nên áp dụng một mẹo escape rồi giả định mọi pha parse đều an toàn.

## 2. Dấu nháy kép trong CMD: bao đường dẫn nhưng không tắt mọi cơ chế

### 2.1. Đường dẫn chứa khoảng trắng

Ví dụ muốn gọi một executable đã được cài ở:

```text
C:\Program Files\Example App\example.exe
```

Trong CMD, một mẫu thông dụng là:

```bat
"C:\Program Files\Example App\example.exe" --version
```

Dấu nháy kép giúp parser xử lý chuỗi đường dẫn có khoảng trắng như một phần cú pháp phù hợp. Đây là lệnh minh họa; chỉ chạy nếu executable **có thật và đáng tin** ở vị trí ấy.

Nếu một chương trình nhận tham số là đường dẫn file:

```bat
rem Minh hoa loi goi, khong can co file de doc bai:
"C:\Program Files\Example App\example.exe" "D:\My Documents\input.txt"
```

thì cả đường dẫn chương trình và đối số chứa khoảng trắng thường cần được quote.

### 2.2. Nháy đơn không phải quote của CMD

Trong Bash:

```bash
printf '%s\n' 'hello world'
```

Nháy đơn có vai trò quote. Nhưng trong `cmd.exe`:

```bat
echo 'hello world'
```

nháy đơn thường được **in như ký tự bình thường**. Ví dụ nguy hiểm về mặt hiểu cú pháp:

```text
echo 'A & B'
```

**Đừng chạy ví dụ text này**: trong CMD, `&` vẫn có thể tách các lệnh, vì cặp `'` không tạo quoted region tương đương Bash. Do đó **không chuyển trực tiếp script shell Unix sang batch bằng cách giữ nguyên nháy đơn**.

### 2.3. Dấu nháy kép trong `ECHO` có thể được giữ lại

```bat
echo "A & B"
```

Ở trường hợp thông thường, dấu `&` không tách lệnh vì nằm trong đoạn quoted, nhưng `echo` có thể in **cả hai dấu nháy kép**:

```text
"A & B"
```

Nếu bạn muốn in `A & B` mà **không có cặp nháy kép**, dùng:

```bat
echo A ^& B
```

Hai ví dụ không hoàn toàn đồng nghĩa về chuỗi được in. **Quoting** và **escaping** phải được chọn theo mục tiêu cuối cùng, không chỉ theo việc lệnh có chạy được hay không.

### 2.4. Nháy kép không chặn mở rộng phần trăm

```bat
@echo off
set "ITEM=example"
echo "%ITEM%"
```

Kết quả trong CMD thông thường là chuỗi có dấu quote:

```text
"example"
```

Vì `%ITEM%` vẫn được mở rộng **bên trong** dấu `"`. Nếu người quen Bash nghĩ `"text"` là một chế độ giống nháy đơn và chặn mọi loại expansion, họ có thể làm lộ dữ liệu hoặc khiến script nhận giá trị khác mong muốn.

### 2.5. Nháy kép không phải API escape mọi dữ liệu tùy ý

Nhiều chương trình Windows dùng quy tắc parse tham số liên quan dấu `"`, `\` và cách nhận command line khác nhau. CMD phân tích **metacharacter của chính nó** trước, rồi ứng dụng nhận chuỗi lệnh có thể tự parse tiếp.

Vì vậy, không thể khẳng định mọi chuỗi tùy ý từ người dùng đều được truyền an toàn qua `"%USER_INPUT%"`, nhất là khi dữ liệu chứa dấu `"`, dấu phần trăm, dấu `!` hoặc được đưa qua nhiều lớp `cmd /c`/`CALL`. Cần xác định hợp đồng input, ràng buộc dữ liệu và tránh ghép một câu lệnh mới từ text chưa tin cậy.

## 3. Dấu mũ `^`: escape character của `cmd.exe`

Trong CMD, **dấu mũ** có thể vô hiệu hóa ý nghĩa cú pháp của một ký tự theo sau trong một số ngữ cảnh. Đây là ký hiệu escape đặc trưng của `cmd.exe`, **không phải backslash `\`** như cách một số shell Unix sử dụng.

### 3.1. In dấu `&` mà không nối lệnh

```bat
echo Tea ^& Coffee
```

Kết quả thường là:

```text
Tea & Coffee
```

Không có dấu mũ:

```text
echo Tea & Coffee
```

**Đừng chạy dòng text này**: CMD có thể hiểu `&` là toán tử ghép lệnh, sau đó thử chạy `Coffee` như một lệnh khác. Trong môi trường thực, nếu `Coffee` trùng tên executable trên PATH thì nó có thể **thực sự bị thực thi**, thay vì chỉ báo “không tìm thấy lệnh”.

### 3.2. In các ký tự điều khiển khác

Các ví dụ sau phù hợp để chạy **riêng từng dòng** trong CMD thử nghiệm:

```bat
echo One ^| Two
echo ^<item^>
echo Price ^> Budget
echo ^(ready^)
echo The caret is ^^
```

Đối với các dòng `echo` này trong ngữ cảnh thông thường, kết quả kỳ vọng lần lượt chứa:

```text
One | Two
<item>
Price > Budget
(ready)
The caret is ^
```

Vì `^>` được xử lý như ký tự dữ liệu `>`, dòng `echo Price ^> Budget` **không phải lệnh ghi file tên Budget**. Còn `echo Price > Budget` thường chuyển hướng output của `echo` vào file `Budget` trong thư mục làm việc — một tác dụng phụ khác hẳn.

### 3.3. Bảng chuyển ký tự đặc biệt thành văn bản

| Muốn biểu diễn | Cú pháp CMD thường dùng khi không nằm trong quote | Vì sao |
| --- | --- | --- |
| Dấu `&` | `^&` | Không tách lệnh |
| Dấu ống đứng | Dấu mũ rồi dấu ống đứng | Không tạo pipeline |
| Dấu `<` | `^<` | Không tạo chuyển hướng input |
| Dấu `>` | `^>` | Không tạo chuyển hướng output |
| Dấu `(` | `^(` | Không mở nhóm lệnh |
| Dấu `)` | `^)` | Không đóng nhóm lệnh |
| Dấu `^` | `^^` | Hiển thị/đưa một dấu mũ qua pha escape thường gặp |

Bảng áp dụng cho **pha parse CMD thông thường khi ký tự đang ở ngoài quoted context**. Khi ở trong nháy kép, được đặt trong `FOR /F`, nằm trong khối ngoặc, đi qua `CALL`, `cmd /c` hoặc pipeline, cách xử lý có thể thay đổi. Một dấu mũ **không bảo đảm** giữ nguyên dữ liệu qua mọi số lần parse.

### 3.4. Dấu mũ không phải cách escape mọi ký tự trong mọi trường hợp

Ví dụ:

```bat
echo "Tea & Coffee"
```

Vì `&` đã nằm trong ngữ cảnh quoted, nhiều trường hợp **không cần thêm `^`**. Thậm chí, dấu mũ đặt trong quoted context có thể được giữ lại như ký tự literal tùy ngữ cảnh, làm ứng dụng nhận text khác mong muốn.

Một sai lầm phổ biến là thêm `^` vào mọi ký tự trông đặc biệt mà không xem **shell đang ở pha nào và string có quote hay không**. Hãy kiểm tra output thực của **đúng phiên CMD và đúng lời gọi**.

### 3.5. Dấu mũ không thay thế kiểm tra dữ liệu đầu vào

Giả sử người dùng đưa vào một giá trị chứa dấu nháy kép hoặc phần trăm:

```text
name"&other-command
```

Nếu bạn ghép nguyên dữ liệu này thành một command line rồi kỳ vọng `^` thêm vào một lần sẽ giải quyết mọi tình huống, bạn có thể tạo ra cú pháp mới sau **một giai đoạn mở rộng hoặc phân tích lại**.

Trong batch script nhận dữ liệu chưa tin cậy, ưu tiên **đường dẫn và tham số được kiểm tra**, thao tác qua API không phải shell khi thích hợp, và hạn chế tối đa `CALL`/`cmd /c` với chuỗi lệnh xây dựng động.

## 4. Phân biệt **được bảo vệ** với **được in ra**

Một ký tự có thể được parser bảo vệ nhưng vẫn xuất hiện trong output; một dấu quote có thể bảo vệ nội dung nhưng cũng được một lệnh builtin in ra. Ví dụ:

| Lệnh CMD | Kết quả quan trọng |
| --- | --- |
| `echo A ^& B` | In `A & B`, không tách lệnh |
| `echo "A & B"` | Thường in cả `"A & B"` |
| `echo` với ống đứng được escape | In một dấu ống đứng literal, không tạo pipeline |
| `echo A ^> B` | In `A > B`, không chuyển hướng |
| `echo A > B` | Ghi output vào file `B`, có thể ghi đè |
| `echo ^^` | Thường in `^` |

Quy tắc trên là bài tập quan sát **`echo` tại CMD prompt thông thường**. Đừng lấy kết quả trình bày của `echo` làm bằng chứng rằng một executable khác sẽ nhận cùng chuỗi ký tự ở `argv`: chương trình đích còn có parser riêng.

### 4.1. `echo` không phải công cụ an toàn tuyệt đối để hiển thị dữ liệu tùy ý

Một chuỗi biến có thể tạo tác dụng khác ý định nếu được đưa vào lệnh `echo %VALUE%` mà không kiểm soát cú pháp. Ký tự `&`, `|`, dấu quote hoặc delayed expansion có thể ảnh hưởng việc shell phân tích lệnh, còn dữ liệu trống có thể khiến `echo` hiển thị trạng thái ECHO on/off thay vì một dòng rỗng.

Trong batch, `echo(` thường được dùng để in chuỗi rỗng hoặc dữ liệu đầu dòng an toàn hơn trong những trường hợp phổ biến:

```bat
@echo off
echo(
```

Nhưng đó **không phải** cơ chế escape mọi chuỗi chưa tin cậy qua mọi giai đoạn parser. Cần phân biệt “in một dòng rỗng” với “xây dựng một command line từ dữ liệu bên ngoài”.

### 4.2. Quote ở phần tên file, không quote cả cú pháp chuyển hướng

Muốn lưu output vào thư mục có dấu cách:

```bat
echo Completed > "C:\Work Logs\run.log"
```

Đường dẫn sau dấu `>` được quote như **một đối số đường dẫn chuyển hướng**. Dấu `>` vẫn giữ vai trò redirection. Nếu viết:

```bat
echo Completed ^> "C:\Work Logs\run.log"
```

thì dấu `>` đã bị escape, nên không còn ý nghĩa chuyển hướng ở pha thông thường; `echo` chỉ in text. **Đừng chạy ví dụ ghi file thật** nếu không có quyền và chưa muốn ghi đè `run.log`.

## 5. Thói quen an toàn: `set "NAME=value"`

Trong batch, cú pháp gán biến thông thường là:

```bat
set "ROOT=C:\Work Files\Project"
set "MODE=development"
```

Hai dấu nháy kép bao quanh **toàn biểu thức gán** `NAME=value`. CMD hiểu chúng như cách bảo vệ lệnh `set` và không đưa cặp quote ngoài vào giá trị của biến.

### 5.1. Vì sao không viết `set NAME=value` tùy ý?

Ví dụ:

```text
set NAME=alice···
```

Ở minh họa này, ba dấu **`·`** tượng trưng cho **ba khoảng trắng thật ở cuối dòng**, không phải ký tự cần gõ vào CMD. Nếu người viết vô tình để khoảng trắng cuối dòng, các khoảng trắng đó có thể trở thành **một phần giá trị**. Khi dùng:

```bat
set "NAME=alice"
```

thì cặp quote ngoài giúp tránh khoảng trắng vô tình sau `"` được tính vào giá trị, khi viết đúng cú pháp `set "NAME=value"`.

### 5.2. Gán đường dẫn có dấu cách

```bat
@echo off
setlocal
set "DATA_DIR=C:\Work Files\Project"
echo("%DATA_DIR%"
endlocal
```

Biến được lưu **không có quote bên trong**: `C:\Work Files\Project`. Khi cần truyền như một tham số đường dẫn, người viết bổ sung quote ở **vị trí sử dụng**:

```bat
if exist "%DATA_DIR%\input.txt" (
    echo Found input file
)
```

Nếu người viết vô tình lưu quote vào chính giá trị biến rồi lại quote khi sử dụng, có thể tạo các cặp quote lồng khiến cú pháp khó đoán.

### 5.3. Quoting cho `set` không vô hiệu hóa `%VAR%`

```bat
@echo off
set "COLOR=blue"
set "LABEL=%COLOR%-folder"
echo(%LABEL%
```

Lệnh `set "LABEL=%COLOR%-folder"` vẫn mở rộng `%COLOR%` thành giá trị ở thời điểm CMD phân tích dòng. Dấu quote ngoài trong mẫu này chủ yếu giúp gán rõ ràng và giảm lỗi khoảng trắng, không phải chức năng “tắt biến”.

### 5.4. Không lưu bí mật trong lệnh batch nếu không có cơ chế bảo vệ

Gán token/password trực tiếp trong file `.cmd` rồi `echo` để kiểm tra có thể khiến bí mật xuất hiện trong log, commit hoặc lịch sử thao tác. `@echo off` chỉ giảm hiển thị lệnh khi chạy batch, **không mã hóa hay ngăn công cụ khác đọc file**. Hãy dùng cơ chế quản lý secret và phân quyền phù hợp.

## 6. Dấu mũ ở cuối dòng: tiếp tục lệnh sang dòng tiếp theo

Trong CMD, dấu `^` nằm ở **ngay cuối dòng vật lý** có thể escape newline và làm câu lệnh tiếp tục ở dòng kế tiếp:

```bat
@echo off
echo This is a long message ^
with a second part
```

Với cách sử dụng thông dụng, CMD xử lý như một lệnh `echo` nối từ hai dòng. Dấu khoảng trắng **trước** dấu mũ trên dòng đầu giúp tách từ; ký tự newline bị escape **không tự biến thành một dấu cách mới** trong mọi tình huống.

### 6.1. Khoảng trắng sau dấu mũ phá line continuation

Điều kiện quan trọng: **dấu mũ phải thực sự là ký tự cuối dòng**. Nếu có dấu cách/tab ẩn ở sau:

```text
echo first ^···
second
```

Ba dấu **`·`** đại diện khoảng trắng sau dấu mũ (không gõ dấu chấm khi thực hành). Khi đó dấu mũ có thể escape **dấu cách** thay vì newline. CMD sẽ không nối dòng theo ý bạn; dòng tiếp theo có thể bị hiểu là lệnh độc lập.

Vì Markdown có thể ẩn khoảng trắng cuối dòng, ví dụ trên chỉ để **giải thích lỗi**, không phải đoạn mã nên sao chép để chạy. Trong editor, bật chế độ hiển thị whitespace và dùng kiểm tra định dạng.

### 6.2. Lệnh nhiều tham số không cần nhét hết vào một dòng

Ví dụ cú pháp gọi một chương trình minh họa:

```bat
rem Chi chay khi tool.exe co that:
tool.exe ^
  --input "C:\Input Files\data.csv" ^
  --output "C:\Output Files\report.csv" ^
  --mode safe
```

Hãy kiểm tra dòng nào được nối và dấu cách có còn phù hợp. Không thêm dấu mũ sau **tham số cuối cùng** nếu không muốn nối sang dòng kế tiếp ngoài dự tính.

### 6.3. Hai dấu mũ gần newline có ý nghĩa khác một dấu

Trong một pha phân tích thông thường, `^^` biểu diễn **một dấu mũ literal**. Nếu muốn kết thúc dòng bằng một dấu mũ được in ra, phải phân biệt nó với **một dấu mũ đơn** đứng cuối dòng có thể nối dòng. Khi kết hợp nhiều tầng `CALL` hoặc `cmd /c`, số lượng dấu mũ cần bảo vệ còn có thể tăng; không dùng công thức nhân đôi tùy ý nếu chưa thử chính xác tầng parse.

### 6.4. Không dùng nối dòng để che việc tạo lệnh từ input ngoài

Việc chia một lệnh dài thành nhiều dòng không tăng độ an toàn của dữ liệu đã được mở rộng. Nếu một tham số lấy từ môi trường hoặc file ngoài chứa quote/metacharacter, CMD vẫn có thể phân tích dữ liệu đó theo quy tắc của pha liên quan.

## 7. Mở rộng `%VAR%`: thời điểm phân tích quyết định kết quả

Đây là điểm khiến nhiều batch script “đã quote đúng” nhưng vẫn chạy sai. CMD thường mở rộng biểu thức `%VAR%` trong lúc **phân tích câu lệnh**, có những trường hợp phân tích **toàn khối ngoặc trước khi thi hành từng dòng**.

### 7.1. Một block `( ... )` thấy giá trị cũ

Lưu đoạn sau thành tệp riêng `parse-demo.cmd` rồi chạy bằng CMD thử nghiệm:

```bat
@echo off
setlocal
set "NAME=Before"

(
    echo Inside first: %NAME%
    set "NAME=After"
    echo Inside second: %NAME%
)

echo Outside block: %NAME%
endlocal
```

Kết quả điển hình:

```text
Inside first: Before
Inside second: Before
Outside block: After
```

Lý do: cả hai lần `%NAME%` trong **cùng block ngoặc đã được parse** khi `NAME` còn là `Before`. Câu lệnh `set` ở giữa có thay giá trị trong môi trường của process, nhưng không làm CMD tự viết lại chuỗi `%NAME%` đã được mở rộng trong block.

### 7.2. Quoting không sửa được thời điểm mở rộng

Nếu dùng:

```bat
(
    set "NAME=After"
    echo "%NAME%"
)
```

thì dấu nháy kép có thể giữ một số metacharacter trong dữ liệu, **nhưng không làm `%NAME%` đợi tới lúc lệnh `echo` thực thi**. Kết quả vẫn có thể là giá trị cũ ở thời điểm parse block.

### 7.3. Với `IF` và `FOR`, phạm vi parse có thể lớn hơn một dòng

Một block:

```bat
if exist "input.txt" (
    set "STATE=ready"
    echo(%STATE%
)
```

được xử lý theo các quy tắc mở rộng của block. Nếu `STATE` được đặt **trong cùng block**, `%STATE%` ở đó có thể vẫn là giá trị trước khi khối được thực thi.

Điều này đặc biệt dễ thấy trong vòng lặp `FOR (...) DO (...)`, khi tác giả muốn cập nhật bộ đếm qua từng vòng mà dùng `%COUNT%`.

### 7.4. Không áp dụng một quy tắc “mở rộng trên mọi dòng” cho tất cả trường hợp

CMD có nhiều giai đoạn phân tích. Các điểm như `CALL`, pipeline, mở rộng tham số batch, redirection và delayed expansion có thể làm lệnh được phân tích thêm hoặc trong ngữ cảnh khác. Quy tắc “block sử dụng giá trị cũ” là mô hình làm việc quan trọng, nhưng **không thay thế việc hiểu mỗi pha** khi xử lý trường hợp phức tạp.

## 8. Delayed expansion `!VAR!`: lấy giá trị khi thực thi

Để đọc giá trị được cập nhật **trong cùng khối ngoặc**, CMD hỗ trợ **delayed environment variable expansion**. Khi bật tính năng này, `!NAME!` thường được mở rộng ở giai đoạn gần với việc thực thi từng lệnh hơn so với `%NAME%`.

### 8.1. Ví dụ giá trị cập nhật trong block

Lưu đoạn sau thành `delayed-demo.cmd` để chạy trong CMD thử nghiệm:

```bat
@echo off
setlocal EnableDelayedExpansion
set "NAME=Before"

(
    echo First: !NAME!
    set "NAME=After"
    echo Second: !NAME!
)

echo Outside: !NAME!
endlocal
```

Kết quả điển hình:

```text
First: Before
Second: After
Outside: After
```

Ở đây `setlocal EnableDelayedExpansion` bật delayed expansion cho phạm vi tương ứng, còn `endlocal` khôi phục môi trường và chế độ trước khi gọi `setlocal`.

### 8.2. Đếm vòng lặp không bị “kẹt” giá trị

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=0"

for %%N in (1 2 3) do (
    set /a "COUNT+=1" >nul
    echo Iteration %%N; count=!COUNT!
)

endlocal
```

Giá trị `!COUNT!` được đọc theo các vòng thực thi, nên có thể lần lượt là 1, 2, 3. Dòng `set /a ... >nul` cố ý loại bỏ output phụ của `set /a`; nếu có lỗi thực thì script vẫn phải kiểm tra theo hợp đồng, không được mặc định mọi phép cộng đều thành công.

### 8.3. Dấu chấm than trong dữ liệu có thể bị biến đổi

Khi delayed expansion bật, `!` không còn chỉ là một ký tự dữ liệu vô hại ở mọi pha parse. Chẳng hạn tên file:

```text
important!draft.txt
```

hoặc password chứa `!` có thể gặp lỗi mất/biến đổi ký tự nếu được đưa qua lệnh và pha mở rộng không phù hợp.

Ví dụ an toàn hơn khi **chỉ cần đọc tên file** là tắt delayed expansion:

```bat
@echo off
setlocal DisableDelayedExpansion

for %%F in (*.txt) do (
    echo(%%~nxF
)

endlocal
```

Đoạn này chỉ minh họa một kỹ thuật để tránh pha delayed expansion làm thay đổi tên file chứa `!` trong trường hợp thường gặp. `FOR` vẫn có quy tắc glob, newline, tên file đặc biệt và parse của riêng nó; **không** xem `echo(%%~nxF` là phương thức mã hóa mọi tên file tùy ý.

### 8.4. Đừng bật delayed expansion toàn hệ thống chỉ để sửa một vòng lặp

Ở batch, dùng `setlocal EnableDelayedExpansion` cho phần cần thiết rồi `endlocal`. Khi script xử lý dữ liệu bất kỳ từ file, người dùng hoặc lệnh khác, cân nhắc tắt delayed expansion tại những điểm truyền dữ liệu chứa `!`.

Một lỗi phổ biến là sửa việc dùng `%COUNT%` bằng cách bật `EnableDelayedExpansion` ở đầu file, rồi bất ngờ thấy tên tệp có `!` bị hỏng trong lệnh khác. Hãy xác định **phạm vi nhỏ nhất cần bật**.

### 8.5. Dấu nháy kép không làm `!NAME!` mất ý nghĩa

```bat
@echo off
setlocal EnableDelayedExpansion
set "NAME=After"
echo "!NAME!"
endlocal
```

Trong CMD thông thường, biểu thức có thể thành `"After"`. Cặp nháy kép không tắt delayed expansion; cũng như `"..."` không tắt `%NAME%`.

### 8.6. Phân biệt `setlocal` và một shell con

`setlocal` tạo một **phạm vi thay đổi environment trong quá trình batch**, không đồng nghĩa sinh process shell mới. Ngược lại, khi bạn gọi `cmd /c ...`, một process CMD khác có thể được tạo và kế thừa environment; các thay đổi trong process con không tự sửa environment của process cha.

## 9. Dấu `%` trong batch: biến môi trường, tham số và `FOR`

Quoting bằng dấu nháy hay escape bằng dấu mũ không thể được hiểu tách rời hệ thống ký hiệu phần trăm của batch.

### 9.1. Biến môi trường `%NAME%`

```bat
@echo off
set "MODE=test"
echo Mode: %MODE%
```

Trong câu lệnh CMD thông thường, `%MODE%` được thay bằng giá trị biến. Nếu biến không được đặt, kết quả có thể thành chuỗi rỗng; việc đó cần được kiểm tra trước khi dùng biến làm đường dẫn hoặc tên chương trình.

### 9.2. Tham số batch `%1`, `%2` và `%*`

Trong một tệp `show-args.cmd`:

```bat
@echo off
setlocal
echo Raw first arg: %1
echo Raw second arg: %2
echo All args: %*
endlocal
```

Các giá trị `%1`, `%2` tương ứng các tham số của batch. Nhưng việc `echo` trực tiếp **raw input chưa tin cậy** có thể bị ảnh hưởng bởi cách CMD phân tích lại quote/metacharacter; đoạn trên chỉ nên dùng khi **đối số do người thử chủ động kiểm soát**.

Để lấy tham số đầu và bỏ **cặp quote ngoài nếu có**:

```bat
@echo off
setlocal
if "%~1"=="" (
    echo Missing required input
    exit /b 2
)
echo Input path: "%~1"
endlocal
```

Trong nhiều trường hợp thông thường, `%~1` hữu ích khi muốn **tự thêm đúng một cặp quote tại nơi dùng**. Nhưng nó không chứng minh input không chứa quote bất thường hoặc metacharacter; với dữ liệu tùy ý, cần ràng buộc và parser theo ngữ cảnh.

### 9.3. Biến `FOR`: một dấu `%` ở prompt, hai dấu trong batch

Trong CMD tương tác, cú pháp thường là:

```bat
for %F in (*.txt) do @echo %F
```

Trong file `.bat`/`.cmd`, phải dùng:

```bat
@echo off
for %%F in (*.txt) do (
    echo(%%F
)
```

**`%F` và `%%F` không phải hai cách viết có thể thay nhau tùy ý.** Một đoạn trích từ file batch được dán thẳng vào prompt CMD có thể báo lỗi hoặc xử lý khác.

### 9.4. Dấu phần trăm literal trong batch

Trong nhiều ngữ cảnh batch thông dụng, viết `%%` để biểu diễn một dấu phần trăm literal:

```bat
@echo off
echo Progress: 100%%
```

Kết quả điển hình là `Progress: 100%`. Khi gõ trực tiếp tại prompt CMD, cú pháp phần trăm và hành vi mở rộng khác theo ngữ cảnh, nên không sao chép vô điều kiện cách escape của **batch file** vào **lệnh tương tác**.

**Không giả định `^%` luôn chặn được mọi mở rộng biến phần trăm**: `^` và `%` được xử lý ở những pha khác nhau, đặc biệt trong batch và khi lệnh được parse lại.

### 9.5. Các phép sửa đổi tham số `%~...` có mục đích riêng

Một số cách thường gặp trong batch:

| Cú pháp | Diễn giải |
| --- | --- |
| `%~1` | Bỏ dấu nháy kép bao ngoài của tham số số 1 nếu có |
| `%~f1` | Mở rộng tham số 1 thành đường dẫn đầy đủ trong ngữ cảnh hỗ trợ |
| `%~dp0` | Ổ đĩa và thư mục chứa chính batch script đang chạy |
| `%%~fF` | Với biến `FOR` trong batch, mở rộng thành đường dẫn đầy đủ |
| `%%~nxF` | Tên và phần mở rộng file theo biến `FOR` trong batch |

Ví dụ phổ biến:

```bat
@echo off
setlocal
echo Batch directory: "%~dp0"
endlocal
```

`%~dp0` có thể giúp tìm tài nguyên đặt cạnh script thay vì phụ thuộc vào working directory. Nhưng **không** xem nội dung đường dẫn ấy là một mảnh câu lệnh để nối vào `CALL`/`cmd /c` khi chưa quote và xác minh.

### 9.6. Dùng `FOR /F` với tên file có khoảng trắng

Một file batch đọc văn bản từ đường dẫn chứa dấu cách có thể dùng:

```bat
@echo off
setlocal DisableDelayedExpansion

for /f "usebackq delims=" %%L in ("C:\Input Files\items.txt") do (
    echo(%%L
)

endlocal
```

Ở đây:

- `usebackq` thay đổi cách `FOR /F` diễn giải dấu nháy trong mệnh đề `in`; tên file được bao bằng nháy kép.
- `delims=` không đặt ký tự delimiter thông thường nên phù hợp hơn khi muốn giữ nội dung dòng.
- `FOR /F` có quy tắc bỏ qua **dòng trống**, ký tự end-of-line/comment mặc định và cách đọc/encoding; **không** phải API đọc mọi loại văn bản byte-for-byte.
- `DisableDelayedExpansion` tránh một nhóm lỗi mất dấu `!` khi xử lý text trong ví dụ.

Nếu cần giữ nguyên dòng trống, encoding hoặc dữ liệu tùy ý, PowerShell hay công cụ đọc file với API rõ thường là lựa chọn đơn giản hơn `FOR /F`.

## 10. Ngoặc tròn `( ... )`, `IF` và `FOR`: nơi quote dễ gây bất ngờ

Dấu `(` và `)` có vai trò nhóm các lệnh trong batch. Với nhiều lệnh, CMD phải xác định **đâu là ranh giới của cả block**. Vì vậy một dấu `)` phát sinh ở vị trí không được bảo vệ có thể làm block kết thúc sớm hoặc gây lỗi cú pháp.

### 10.1. Nhóm nhiều câu lệnh trong `IF`

```bat
@echo off
setlocal
set "INPUT_FILE=C:\Input Files\data.csv"

if exist "%INPUT_FILE%" (
    echo Input exists
    echo Ready ^(input found^)
) else (
    echo Input missing
)

endlocal
```

Mẫu dùng quote quanh đường dẫn chứa dấu cách. Cặp `^(`/`^)` ở dòng `echo` diễn đạt rõ ý muốn **in dấu ngoặc** thay vì mở/đóng nhóm lệnh.

### 10.2. Ký tự ngoặc nằm trong dữ liệu do biến mở rộng

Giả sử biến chứa chuỗi `Status (ready)`. Dù dấu quote có thể bảo vệ một số trường hợp, cách CMD phân tích khối lệnh có thể nhạy cảm với dấu ngoặc phát sinh từ dữ liệu, nhất là khi dữ liệu đồng thời chứa dấu `"` hoặc lệnh bị parse lại.

Đừng thiết kế batch nhận chuỗi tùy ý rồi luôn viết:

```bat
rem Mau CHUA DUOC KIEM CHUNG voi du lieu tuy y:
rem (
rem     echo %UNTRUSTED_TEXT%
rem )
```

Thay vào đó, xác định rõ **kiểu dữ liệu được chấp nhận**, cách xuất log và chương trình thực sự xử lý chuỗi. Với dữ liệu từ bên ngoài có thể chứa mọi ký tự, nên chuyển thao tác xử lý qua API hoặc ngôn ngữ có cơ chế phân tách dữ liệu với cú pháp tốt hơn.

### 10.3. Dấu mũ trong block không phải “thêm một lần là xong”

Khi CMD đã phân tích một khối, các dấu `^` có thể bị tiêu thụ ở pha phân tích ban đầu. Nếu sau đó câu lệnh lại được parse bởi một CMD khác, dấu `^` ban đầu có thể không còn để bảo vệ metacharacter.

Đây là lý do khi một snippet hoạt động ở prompt nhưng lỗi trong `FOR (...) DO (...)`, bạn không nên chỉ tăng số dấu mũ từ 1 lên 4 rồi coi là giải pháp tổng quát. Cần xác định **có bao nhiêu pha parse** và hạn chế tạo lại chuỗi câu lệnh.

### 10.4. So sánh giá trị bằng `IF`

Mẫu cơ bản với giá trị do script tự kiểm soát:

```bat
@echo off
setlocal
set "MODE=production"
if /I "%MODE%"=="production" (
    echo Run production mode
) else (
    echo Run another mode
)
endlocal
```

`/I` yêu cầu so sánh không phân biệt hoa/thường ở các hình thức `IF` hỗ trợ. Cặp quote giúp xử lý giá trị rỗng hoặc chứa dấu cách trong trường hợp thông thường, nhưng không loại bỏ rủi ro nếu nội dung biến chứa dấu quote không được kiểm soát.

### 10.5. `IF ERRORLEVEL` không phải phép so bằng

```bat
if errorlevel 1 (
    echo Command reported a nonzero-or-higher errorlevel
)
```

Trong CMD, `if errorlevel N` có nghĩa **giá trị trạng thái >= N** trong ngữ nghĩa tương ứng, không phải chỉ bằng đúng N. Khi muốn xử lý kết quả của một lệnh bắt buộc, ưu tiên đọc trạng thái **ngay sau lệnh ấy** và không chen lệnh khác có thể thay nó; đây là vấn đề xử lý mã thoát, không chỉ quoting.

## 11. Toán tử `&`, `&&`, `||` và pipeline `|`

Mỗi toán tử có mục đích khác nhau:

| Cấu trúc | Công dụng thông thường trong CMD |
| --- | --- |
| `A & B` | Thực hiện A rồi B bất kể A báo lỗi hay không |
| `A && B` | Thực hiện B nếu A thành công theo trạng thái kiểm tra |
| A, hoặc B khi A lỗi | Thực hiện B nếu A thất bại theo trạng thái kiểm tra |
| Pipeline bằng một dấu ống đứng | Nối output của bên trái tới input của bên phải |

**Không** hiểu `&` là “chuỗi và”. Nó là toán tử nối lệnh, nên:

```bat
echo Left & echo Right
```

có thể in hai dòng từ **hai lệnh echo**. Nếu ý định chỉ là một dòng:

```bat
echo Left ^& Right
```

thì dấu mũ ngăn `&` đóng vai trò tách lệnh trong ngữ cảnh thông thường.

### 11.1. Chuỗi `&&` cũng cần được bảo vệ khi là dữ liệu

Khi một chuỗi văn bản chứa `&&` cần được in ra, bạn có thể bảo vệ **từng dấu `&`**:

```bat
echo A ^&^& B
```

Output kỳ vọng:

```text
A && B
```

Tương tự, muốn in hai dấu `||` thay vì dùng toán tử điều kiện, cần bảo vệ **cả hai dấu `|`** trong ngữ cảnh thích hợp:

```bat
echo A ^|^| B
```

### 11.2. Phân biệt toán tử điều kiện với dấu mũ

```bat
@echo off
setlocal
if exist "C:\Windows\System32" (
    echo System directory exists
) else (
    echo System directory not found
)
endlocal
```

Nếu muốn chạy bước tiếp theo **chỉ khi bước trước thành công**, có thể dùng `&&` phù hợp. Nhưng đừng cố sửa mọi lỗi logic thành ký tự `^&^&`: sau khi escape, bạn chỉ còn **dữ liệu văn bản**, không còn toán tử điều khiển luồng.

### 11.3. Pipeline có thể tạo thêm giai đoạn phân tích

```bat
echo alpha | findstr alpha
```

Đây là một pipeline đơn giản trong CMD: output từ `echo` được đưa vào đầu vào của `findstr`. Khi CMD thực thi các công đoạn pipeline, có thể phát sinh **ngữ cảnh CMD con hoặc bước phân tích riêng**, nhất là khi kết hợp lệnh nội bộ và nhóm lệnh.

Do đó, một cách escape `^` từng thành công khi chạy một lệnh đơn lẻ **không được bảo đảm giữ nguyên qua pipeline phức tạp**. Đặc biệt khi muốn in ký tự `|` rồi đưa vào một pipe khác, cần thử trên đúng cú pháp CMD đích và tránh lồng nhiều lớp parser nếu có giải pháp đơn giản hơn.

### 11.4. CMD pipe chủ yếu truyền văn bản, không truyền object như PowerShell

Trong CMD, pipeline thường nối **luồng byte/text** giữa các chương trình. Đó không phải kiểu pipeline object của PowerShell. Dùng `^|` để biến một dấu pipe thành text sẽ khiến nó **không làm nhiệm vụ nối dữ liệu** ở pha tương ứng.

Nếu chương trình cần dữ liệu phức tạp (JSON, CSV, nhiều field), nên dùng định dạng và parser rõ thay vì ghép lệnh CMD từ chuỗi có nhiều dấu `&`/`|`.

## 12. Chuyển hướng `<`/`>`/`>>`: khi nào quote, khi nào escape?

### 12.1. Dùng `>` đúng nghĩa ghi output

```bat
rem Chi chay trong thu muc bai tap, can biet file bi ghi de:
echo Finished > "result log.txt"
```

Dấu `>` ở đây là cú pháp **chuyển stdout tới file**; dấu quote dành cho đường dẫn `result log.txt` có khoảng trắng. Nếu file tồn tại, lệnh có thể **ghi đè**.

Muốn nối thêm:

```bat
echo Second line >> "result log.txt"
```

### 12.2. Dùng `^>` khi muốn in ký tự lớn hơn

```bat
echo Value ^> threshold
```

Mục đích là in chữ `Value > threshold`, không tạo file tên `threshold`.

### 12.3. Dùng `^<` để in markup

```bat
echo ^<status^>OK^</status^>
```

Đây là cách dùng caret để biểu diễn dấu `<`/`>` literal ở một dòng CMD thông thường. Lệnh không phải một XML writer hoàn chỉnh: dữ liệu tùy ý đưa vào bên trong vẫn cần **escape theo quy tắc XML** nếu bạn thực sự tạo tài liệu XML.

### 12.4. Redirection `2>&1` khác text literal

Ví dụ chuyển stderr sang cùng đích stdout:

```bat
rem Chi minh hoa, tool.exe phai ton tai:
tool.exe > "run.log" 2>&1
```

Ở cú pháp này:

- `> "run.log"` hướng **stdout (1)** tới file.
- `2>&1` hướng **stderr (2)** tới **đích hiện tại của stdout**.
- Thứ tự có ý nghĩa: cách gán lại handle theo thứ tự khác có thể cho kết quả khác.

Nếu muốn **in nguyên text** `2>&1` để giải thích, đừng để CMD hiểu nó như redirection:

```bat
echo Use 2^>^&1 to merge output streams
```

### 12.5. Một lệnh vừa có dữ liệu vừa có đường dẫn: không quote cả dòng

Sai lầm phổ biến là viết toàn bộ:

```text
"tool.exe --input C:\Input Files\data.csv > C:\Work Logs\run.log"
```

như một “chuỗi đã quote”, rồi mong CMD tự hiểu đó là **lệnh + nhiều tham số + redirection**. Trong CMD, phải phân biệt từng thành phần:

```bat
rem Cu phap minh hoa:
tool.exe --input "C:\Input Files\data.csv" > "C:\Work Logs\run.log"
```

Đường dẫn tham số và file log được quote **riêng**; toán tử `>` vẫn là cú pháp điều khiển. Điều này tránh việc parser thử tìm một executable có tên chứa toàn bộ câu lệnh.

## 13. `CALL` và `cmd /c`: một dòng lệnh có thể bị phân tích nhiều lần

Nhiều lỗi escape khó hiểu bắt đầu khi lệnh không chỉ đi qua một parser CMD. Các trường hợp như `CALL`, `cmd /c`, pipeline và một batch script gọi batch script khác có thể dẫn đến **giai đoạn parse bổ sung**.

### 13.1. Gọi một batch script khác

Trong file `parent.cmd`:

```bat
@echo off
setlocal

call "C:\Work Scripts\child.cmd" "argument with spaces"
set "CHILD_STATUS=%ERRORLEVEL%"

echo Child exit status: %CHILD_STATUS%
endlocal
```

Một file batch dùng `CALL` để gọi batch khác thường có thể **quay lại** sau khi child batch kết thúc. Nếu chạy batch khác bằng cách trực tiếp trong một batch mà không dùng `CALL`, quyền điều khiển có thể được chuyển sang batch kia theo quy tắc CMD, khiến tác giả không nhận được hành vi quay lại dự kiến.

Ví dụ trên chỉ thể hiện lời gọi; không chạy khi file `child.cmd` chưa tồn tại hoặc không đáng tin. `%ERRORLEVEL%` nên được lưu **ngay sau lời gọi** nếu cần mã trạng thái của child.

### 13.2. `CALL` không phải hàm escape dữ liệu

Trong một số kỹ thuật batch cũ, người viết dùng `CALL` để cho biến được mở rộng lại (một dạng **double expansion**) nhằm tránh lỗi giá trị cũ trong block. Nhưng kỹ thuật này có rủi ro:

- Text sau pha expansion thứ nhất có thể trở thành cú pháp được phân tích lại.
- Dấu `%`, `^` và `&` có thể bị tiêu thụ hoặc phát huy ý nghĩa ở những lượt khác nhau.
- Chuỗi dữ liệu chưa tin cậy có thể ảnh hưởng command line khi được đưa vào code động.

Nếu mục tiêu chỉ là lấy giá trị biến vừa thay trong một vòng lặp, hãy ưu tiên **delayed expansion có phạm vi kiểm soát**, hoặc đưa logic vào một subroutine rõ ràng. Không coi `CALL` là “mẹo an toàn” để ép dữ liệu thành lệnh.

### 13.3. Subroutine trong batch

Ví dụ subroutine nội bộ:

```bat
@echo off
setlocal

call :ShowMode "test"
set "STATUS=%ERRORLEVEL%"
echo Result: %STATUS%
endlocal
exit /b

:ShowMode
echo Mode: "%~1"
exit /b 0
```

- `call :ShowMode "test"` chuyển điều khiển vào subroutine được đánh dấu bằng nhãn.

- `exit /b 0` trong subroutine quay về caller với mã trạng thái 0.

- `exit /b` gần cuối phần chính tránh batch chạy xuyên xuống nhãn subroutine khi phần chính đã hoàn tất.

Ví dụ minh họa cho **tham số do chính tác giả kiểm soát**. Nếu `%~1` chứa dấu quote/metacharacter đặc biệt, việc dùng `echo` vẫn cần kiểm tra theo ngữ cảnh, không trở thành an toàn chỉ vì được bọc thêm quote.

### 13.4. `cmd /c` tạo một lớp CMD khác

Ví dụ:

```bat
cmd /c echo Hello
```

Một command processor con có thể phân tích câu lệnh được giao qua `/c`. Càng nhiều lớp quote/escape, càng khó đảm bảo text được giữ nguyên qua tất cả giai đoạn. Quy tắc quote của `cmd /c` còn có những trường hợp đặc biệt đối với cặp dấu nháy đầu/cuối và tùy chọn `/S`.

**Không viết một bộ biến đổi quote tổng quát chỉ dựa vào nguyên tắc “thêm một dấu `^` trước mỗi ký tự đặc biệt”**. Tốt hơn là:

1. Biết chính xác interpreter nào được gọi ở từng bước.
2. Tách tên executable khỏi danh sách tham số.
3. Tránh gọi `cmd /c` khi có API chạy executable trực tiếp.
4. Dùng đường dẫn tuyệt đối hoặc executable được xác minh.
5. Kiểm thử trên đúng phiên bản hệ thống và dữ liệu hợp lệ đã được ràng buộc.

### 13.5. Đường đi khi tạo process ngoài CMD

Một ứng dụng Windows có thể chạy executable trực tiếp qua API tiến trình mà không nhờ `cmd.exe` phân tích `&`/`|`. Việc này thường giúp giảm rủi ro **shell injection**, nhưng vẫn phải xử lý **quy tắc truyền tham số của executable đích**, encoding và quyền tệp.

Ví dụ minh họa PowerShell gọi executable bằng tên lệnh cố định:

```powershell
$inputPath = 'C:\Input Files\data.txt'
& 'C:\Tools\Reader\reader.exe' '--input' $inputPath
```

Khi PowerShell gọi executable trực tiếp, `$inputPath` là giá trị biến PowerShell, **không được phân tích lại như một đoạn mã CMD**. Tuy nhiên, parser native argument của PowerShell còn phụ thuộc phiên bản/kiểu đối số và chương trình đích, nên cần kiểm tra khi xử lý dấu quote hoặc chuỗi ký tự đặc biệt.

## 14. Trường hợp đặc biệt của `START`: cặp quote đầu là tiêu đề cửa sổ

Lệnh `start` của `cmd.exe` có quy tắc dễ gây nhầm: **đối số đặt trong cặp quote đầu tiên** có thể được xem là **window title**, không phải đường dẫn executable.

### 14.1. Ví dụ dễ hiểu sai

```bat
rem KHONG CHAY, vi chi la vi du giai thich:
rem start "C:\Program Files\Example App\example.exe"
```

Người mới có thể nghĩ đó là cách mở executable theo đường dẫn có dấu cách. Nhưng `start` có thể xem chuỗi đầu tiên đã quote là **tiêu đề cửa sổ**, dẫn tới không chạy chương trình mong muốn.

### 14.2. Mẫu thông dụng với tiêu đề rỗng

```bat
rem Chi chay khi chuong trinh co that va duoc phep:
start "" "C:\Program Files\Example App\example.exe" "--safe"
```

Ở đây:

- `""` là **window title rỗng**.
- Chuỗi tiếp theo là đường dẫn chương trình.
- Tham số `"--safe"` chỉ là ví dụ, phụ thuộc executable đích.

Đây là quy tắc của **builtin `start`**, không có nghĩa mọi lệnh CMD yêu cầu cặp quote rỗng trước executable. Đừng thêm `""` vô cớ vào `call`, `cd` hoặc lời gọi chương trình trực tiếp.

### 14.3. `start /wait` là điều khiển tiến trình, không phải escape

Khi muốn batch chờ chương trình được khởi chạy, có thể cần `start /wait` theo trường hợp. Nhưng việc chạy/chờ, mã thoát được trả và hành vi chương trình GUI/console là **hợp đồng tiến trình**, khác với quoting. Không suy rằng quote đúng thì batch sẽ tự chờ công việc hoàn tất.

## 15. Đường dẫn, thư mục làm việc và biến có dấu cách

### 15.1. `cd /d` với đường dẫn được quote

```bat
@echo off
setlocal
set "WORK_DIR=C:\Work Files\Project"

if not exist "%WORK_DIR%\" (
    echo Working directory does not exist
    exit /b 3
)

cd /d "%WORK_DIR%"
if errorlevel 1 (
    echo Could not change directory
    exit /b 4
)

echo Working directory changed
endlocal
```

Trong CMD, `cd /d` chuyển thư mục làm việc và có thể đổi ổ đĩa hiện hành. Cặp quote bao đường dẫn có dấu cách; `/d` không phải một ký tự escape mà là tùy chọn của lệnh `cd`.

### 15.2. `pushd`/`popd` thay vì tự nối chuỗi thư mục

```bat
@echo off
setlocal

pushd "C:\Work Files\Project"
if errorlevel 1 (
    echo Could not enter project
    exit /b 2
)

echo Running inside the project
popd
endlocal
```

- `pushd` thường lưu vị trí thư mục hiện tại trước khi chuyển; `popd` quay lại vị trí đã lưu.

- Trên Windows, `pushd` có hành vi đặc biệt đối với UNC path trong một số cấu hình (có thể cấp ổ đĩa tạm), nên không dùng nó như thao tác “chỉ chỉnh chuỗi” vô hại trong mọi trường hợp.

- Trong script có nhiều nhánh lỗi, phải đảm bảo `popd` được gọi ở các đường thoát phù hợp sau khi `pushd` thành công.

### 15.3. Đường dẫn tương đối không đồng nghĩa đường dẫn cạnh batch file

Một lệnh như `type "config.txt"` thường đọc file tương đối **working directory hiện tại**, không nhất thiết là thư mục chứa batch.

Trong batch, `%~dp0` là cách phổ biến để tham chiếu thư mục chứa script:

```bat
@echo off
setlocal
set "CONFIG_FILE=%~dp0config.txt"
if exist "%CONFIG_FILE%" (
    type "%CONFIG_FILE%"
) else (
    echo Configuration file not found
)
endlocal
```

Nếu file name được ghép từ input bên ngoài, cần kiểm soát path traversal, quyền đọc và đường dẫn đích. Quote chỉ bảo vệ một phần cú pháp CMD; nó **không tự giới hạn quyền truy cập tệp**.

### 15.4. Backslash `\` không phải escape character phổ quát của CMD

Trên Windows, dấu `\` thường là ký tự phân cách thành phần đường dẫn. Ví dụ:

```text
C:\Data Files\Report
```

Không viết `C:\Data\ Files\Report` theo thói quen Bash rồi mong CMD hiểu dấu `\` trước khoảng trắng là escape của CMD. Trong CMD, dùng:

```bat
dir "C:\Data Files\Report"
```

Tuy nhiên, **trình phân tích argument của chương trình native** trên Windows có thể dùng quy tắc backslash + quote riêng. Vì vậy phát biểu “backslash không escape trong CMD” áp dụng cho **ký hiệu escape của CMD**, không phải mọi thư viện parse command line của executable Windows.

## 16. So sánh quoting giữa CMD, Bash và PowerShell

Ba shell đều có cú pháp truyền lệnh và biến, nhưng **không thể dùng chung một công thức escape**. Một câu lệnh an toàn trong shell này có thể là cú pháp sai hoặc có ý nghĩa khác ở shell khác.

| Mục đích | CMD / batch | Bash | PowerShell |
| --- | --- | --- | --- |
| Dấu quote cơ bản cho đường dẫn có dấu cách | `"C:\Work Files"` | `"/tmp/work files"` | `'C:\Work Files'` hoặc `"..."` |
| Dấu nháy đơn | Thường là ký tự dữ liệu | Quote literal, không mở rộng `$VAR` | Quote literal cho string PowerShell |
| Escape đặc trưng của shell | Dấu mũ `^` | Backslash `\` ngoài nháy đơn | Backtick (dấu nháy ngược) trong nhiều ngữ cảnh |
| Biến môi trường | `%PATH%` | `$PATH` hoặc `${PATH}` | `$env:PATH` |
| Mở rộng biến trễ trong block | `!NAME!` khi bật delayed expansion | Không có cơ chế `!NAME!` tương ứng | Biểu thức được đánh giá khi lệnh thực thi theo PowerShell |
| Ghép lệnh điều kiện | Và khi thành công; hoặc khi thất bại | Và khi thành công; hoặc khi thất bại | Có trong PowerShell 7+, không phải cú pháp của Windows PowerShell 5.1 |
| Nhóm nhiều lệnh | `( ... )` | `( ... )` cho subshell, `{ ...; }` trong shell hiện tại | `& { ... }` hoặc scriptblock |
| Đường dẫn tới script hiện tại | `%~dp0` trong batch | `$0` nhưng cần xử lý đường dẫn | `$PSScriptRoot` trong script |

Trong PowerShell, dấu backtick **không phải** khuyến nghị escape mọi thứ theo thói quen. Khi có thể, ưu tiên **nháy đơn cho string literal** hoặc nháy kép đúng ngữ cảnh.

### 16.1. Cùng ý định in `A & B`

Trong CMD:

```bat
echo A ^& B
```

Trong Bash:

```bash
printf '%s\n' 'A & B'
```

Trong PowerShell:

```powershell
Write-Output 'A & B'
```

Thực hiện cùng mục đích “in dữ liệu”, nhưng ba cách bảo vệ dấu `&` khác nhau. Không lấy `^&` dán vào Bash hay PowerShell rồi giả định chúng đều coi `^` là escape.

### 16.2. Backslash trong đường dẫn là hai vấn đề khác nhau

Trong CMD, `C:\Work Files\output.txt` thường là đường dẫn Windows chứa khoảng trắng và dấu `\`. Trong Bash trên Unix, `\` có thể là ký tự escape trong một số ngữ cảnh, còn dấu phân tách thư mục thường là `/`. Trong PowerShell trên Windows, dấu `\` thuộc đường dẫn bình thường, nhưng **cách PowerShell truyền dấu quote cho native executable** lại có quy tắc riêng.

Đừng chuyển file batch sang Bash bằng cách chỉ đổi dấu mũ thành backslash. Cần chuyển cả **biến, lệnh, đường dẫn, chuyển hướng và mã thoát**.

### 16.3. PowerShell không dùng `%NAME%` để mở rộng biến

Trong PowerShell:

```powershell
$env:MODE = 'test'
Write-Output "Mode: $env:MODE"
```

Trong CMD:

```bat
set "MODE=test"
echo Mode: %MODE%
```

Người học nên xác nhận **interpreter thực tế** đang thực thi đoạn code. Windows Terminal là terminal emulator; một tab chạy `cmd.exe` khác một tab chạy `pwsh`.

### 16.4. CMD, Bash và PowerShell đều không nên phân tích lại input tùy ý thành mã

Bash có `eval`, PowerShell có các cách phân tích lại string thành mã, và CMD có `cmd /c`/`CALL`. Vấn đề chung là **chuyển data thành code**. Khi dữ liệu đến từ người dùng, file ngoài hoặc hệ thống khác, ưu tiên truyền tham số theo API thay vì nối các mảnh thành một command string phải parse lại.

## 17. Rủi ro lệnh bị chèn thêm do quoting và expansion sai

Việc thêm dấu mũ không chỉ là vấn đề “cho lệnh chạy được”: nếu một chuỗi chưa tin cậy có khả năng đóng quote, tạo operator hoặc đi qua parse lần nữa, nó có thể ảnh hưởng **tác vụ thực hiện**.

### 17.1. Một biến là dữ liệu, nhưng một command line là mã

Giả sử một script nhận tên file từ bên ngoài. Đặt input vào biến không làm biến ấy thành executable. Tuy nhiên, nếu script **dựng một dòng CMD** bằng cách ghép tên file và gọi `cmd /c`, nội dung dữ liệu có thể bị parser xem như cú pháp sau giai đoạn mở rộng.

Đặc biệt cần cảnh giác với:

- Dấu `"` có thể thay đổi đoạn đang được quote.
- Dấu `&`/`|` có thể tạo ghép lệnh/pipeline khi không được bảo vệ ở đúng pha.
- `<`/`>` có thể chuyển hướng file ngoài ý muốn.
- `%NAME%`/`!NAME!` có thể mở rộng hoặc biến đổi dữ liệu trong các giai đoạn khác nhau.
- `CALL`/`cmd /c` có thể tạo lần parse bổ sung.

Do đó, **không có lời hứa đơn giản** rằng thêm `^` vào một số metacharacter rồi đưa mọi dữ liệu vào `cmd /c` sẽ an toàn cho mọi chuỗi input, mọi tên file và mọi chương trình Windows.

### 17.2. Các bước phòng ngừa trong batch

1. **Không ghép command line từ input tùy ý** khi có lựa chọn API gọi executable trực tiếp hoặc một công cụ parser tốt hơn.
2. Dùng **đường dẫn chương trình cố định/đã xác minh** và truyền tham số qua cú pháp đơn giản nhất có thể.
3. Ràng buộc kiểu dữ liệu: nếu đầu vào là số, chỉ nhận số; nếu là tên cấu hình, giới hạn tập giá trị cho phép.
4. Quote **riêng từng đường dẫn** ở nơi sử dụng, không đưa cả command line vào một cặp quote.
5. Khi dùng `CALL` hoặc `cmd /c`, xem đó là **ranh giới parse mới** cần phân tích riêng.
6. Khi dùng delayed expansion, kiểm tra trường hợp có dấu `!` và hạn chế phạm vi bật.
7. Tách log, stdout/stderr và mã thoát; không dùng “không thấy lỗi đỏ” để đánh giá thành công.
8. Không tạo script tự động với quyền quản trị chỉ để vượt một lỗi quoting.

### 17.3. Không sửa lỗi quoting bằng cách chạy dưới quyền administrator

Nếu một đường dẫn nằm trong `C:\Program Files` hoặc một thư mục hệ thống, vấn đề có thể liên quan **quyền ghi**, không phải quoting. Đặt quote có thể sửa lỗi “không tìm thấy đường dẫn có dấu cách”, nhưng không cấp quyền truy cập mới.

Tương tự, dấu `^>` chỉ biến ký hiệu `>` thành dữ liệu trong ngữ cảnh thích hợp; nó không khắc phục lỗi không có quyền ghi vào thư mục log.

### 17.4. Dữ liệu có nhiều dấu đặc biệt không nên được “làm sạch” bằng thay thế mù

Thay toàn bộ dấu `&` bằng `^&` trong một chuỗi có thể làm hỏng tên file hợp lệ hoặc không còn đúng khi chuỗi đã nằm trong quote, hoặc sẽ đi qua một `cmd /c` khác. Thay toàn bộ dấu `%` bằng `%%` cũng có thể chỉ đúng trong **một ngữ cảnh batch cụ thể**.

Một cơ chế xử lý input đáng tin cần **biết rõ nguồn, định dạng, interpreter, số pha parse và đối tượng đích**. Đừng thay thế một bộ ký tự theo cảm tính rồi gọi đó là sanitization an toàn.

### 17.5. Đừng in toàn bộ biến môi trường khi debug

Biến môi trường có thể chứa token, cấu hình riêng tư hoặc tên đường dẫn nhạy cảm. Batch thường bật `@echo off` để tránh hiện lệnh, nhưng điều đó **không ngăn các lệnh `echo` tự in dữ liệu**.

Khi cần debug, chỉ in **trạng thái không nhạy cảm**: thư mục có tồn tại không, exit code là bao nhiêu, nhánh logic nào được chọn, và kiểu/độ dài đã được kiểm tra. Không ghi nguyên secret ra terminal hoặc file log.

## 18. Phòng thực hành: quan sát parser mà không sửa dữ liệu quan trọng

Bài thực hành dành cho **Command Prompt (cmd.exe)** trên Windows hoặc một tệp `.cmd` nhỏ do người học tạo trong thư mục thử nghiệm. Không chạy với quyền administrator, không thay PATH toàn hệ thống, không xóa thư mục ngoài vùng bài tập và không dùng tên executable do người khác đưa vào.

### 18.1. Bài thực hành A — ký tự literal

Tại prompt CMD tương tác, chạy riêng từng dòng:

```bat
echo Left ^& Right
echo X ^| Y
echo ^<start^>
echo ^(done^)
echo ^^
echo "Left & Right"
```

Quan sát:

1. Dấu mũ làm `&`/`|`/`<`/`>`/ngoặc/mũ trở thành text theo ngữ cảnh.
2. Lệnh `echo "Left & Right"` thường giữ **hai dấu quote** trong text được in.
3. Cách dùng nháy kép và dấu mũ **không cho cùng một chuỗi output** ở mọi lệnh.

Đừng thử một biến chưa tin cậy thay cho chữ `Left`/`Right` trong khi chưa hiểu các pha mở rộng.

### 18.2. Bài thực hành B — biến parse sớm và delayed expansion

Lưu thành `batch-expansion-lab.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "COLOR=red"

echo === percent expansion ===
(
    echo Before: %COLOR%
    set "COLOR=blue"
    echo After in block: %COLOR%
)
echo After block: %COLOR%

endlocal
setlocal EnableDelayedExpansion
set "COLOR=red"
echo === delayed expansion ===
(
    echo Before: !COLOR!
    set "COLOR=blue"
    echo After in block: !COLOR!
)
echo After block: !COLOR!
endlocal
```

Kết quả điển hình:

```text
=== percent expansion ===
Before: red
After in block: red
After block: blue
=== delayed expansion ===
Before: red
After in block: blue
After block: blue
```

Điều bạn cần quan sát là **thời điểm expansion**, không phải chỉ thuộc lòng cú pháp. Nếu chạy nội dung này bằng cách **dán từng dòng vào một prompt tương tác**, đặc biệt các block nhiều dòng, cách CMD nhận dòng có thể khác chạy dưới dạng file batch. Hãy so sánh trong đúng môi trường đề bài yêu cầu.

### 18.3. Bài thực hành C — quote một đường dẫn có dấu cách

Trong một Command Prompt thử nghiệm, không cần tạo file mới để kiểm tra đường dẫn:

```bat
if exist "C:\Program Files\" echo Directory exists
```

Nếu hệ thống đặt thư mục chương trình ở vị trí thông dụng đó, CMD sẽ in thông báo. Nếu máy dùng thư mục khác, điều kiện có thể False. Dấu nháy kép giúp CMD xem đường dẫn có dấu cách như một đường dẫn; việc thư mục tồn tại hay không là **một vấn đề riêng**.

Thử một tên thư mục giả không tồn tại:

```bat
if not exist "C:\This Folder Should Not Exist\demo.txt" echo Missing as expected
```

Không chạy lệnh tạo/xóa file chỉ để kiểm tra quoting; `if exist` là đủ để quan sát cú pháp đường dẫn.

### 18.4. Bài thực hành D — xem khác biệt prompt và batch của `FOR`

Trong **Command Prompt tương tác**:

```bat
for %N in (one two three) do @echo %N
```

Trong **một tệp batch `.cmd`**:

```bat
@echo off
for %%N in (one two three) do (
    echo(%%N
)
```

Mỗi đoạn dự kiến in `one`, `two`, `three`; khác biệt là ký hiệu `%N` so với `%%N` trong hai ngữ cảnh.

### 18.5. Bài thực hành E — kiểm soát mã lỗi

Trong một file batch thử nghiệm:

```bat
@echo off
setlocal

where.exe cmd.exe >nul 2>nul
set "CHECK_STATUS=%ERRORLEVEL%"
echo Lookup status: %CHECK_STATUS%

if not "%CHECK_STATUS%"=="0" (
    echo Lookup failed
    exit /b 3
)

echo Lookup succeeded
endlocal
```

Ví dụ dùng `where.exe`, thường có trên Windows hiện đại, để tìm executable `cmd.exe`. Chuyển hướng `>nul 2>nul` chỉ loại output của lệnh kiểm tra, rồi `%ERRORLEVEL%` được lưu **ngay sau lời gọi**. Nếu lệnh không tồn tại hoặc không tìm được, batch có thể đi vào nhánh lỗi.

Ở đây `nul` là thiết bị đặc biệt của Windows, không phải file thông thường cần xóa. Đừng gộp `>nul 2>nul` vào mọi lệnh sản xuất: làm vậy có thể che cảnh báo/lỗi cần kiểm tra.

### 18.6. Học bằng cách sửa một yếu tố mỗi lần

Nếu một ví dụ có lỗi, không sửa đồng thời cả quote, caret, delayed expansion và `CALL`. Thay đổi **một yếu tố**, ghi lại:

1. Shell đang chạy và phiên bản Windows.
2. Dòng lệnh nguyên gốc có ký tự đặc biệt nào.
3. Là prompt tương tác hay file `.cmd`.
4. Có block `( ... )`, `FOR`, delayed expansion hay không.
5. Output/stdout/stderr và errorlevel nhận được.

Nhờ vậy bạn phân biệt được lỗi quote, lỗi parser hai pha, lỗi executable không tồn tại và lỗi quyền tệp.

## 19. Bảng chẩn đoán lỗi CMD/batch

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra/sửa |
| --- | --- | --- |
| `'tool' is not recognized` khi dùng nháy đơn | Nháy đơn không quote tên lệnh trong CMD | Dùng dấu nháy kép ở đúng vị trí |
| Đường dẫn trong `Program Files` bị tách | Thiếu nháy kép quanh đối số có dấu cách | Quote từng đường dẫn, không quote cả command line |
| `&` làm chạy thêm một lệnh | Ký tự đang là operator | Dùng `^&` khi muốn literal, hoặc quote hợp lệ |
| Một dấu ống đứng làm chương trình đọc từ pipe | Dấu pipe đang là operator | Escape dấu ống đứng khi muốn in text thay vì tạo pipeline |
| `>` tạo/ghi đè một file | Chưa escape dấu `>` khi chỉ muốn in | Dùng `^>` cho text literal |
| `^>` không tạo file | Dấu mũ đã thoát operator chuyển hướng | Bỏ mũ nếu thực sự muốn redirect |
| `echo "hello"` in cả quote | `echo` có thể giữ cặp quote | Dùng `echo hello` hoặc escape metacharacters đúng mục đích |
| Dấu mũ cuối dòng không nối được | Có whitespace sau `^` hoặc đã escape sai | Hiện whitespace trong editor, đặt `^` cuối dòng |
| Biến trong block không cập nhật | `%VAR%` được mở rộng khi parse cả block | Dùng `!VAR!` với delayed expansion được giới hạn |
| Tên file có `!` bị biến đổi | Delayed expansion bật trong pha xử lý dữ liệu | Tạm tắt delayed expansion quanh dữ liệu ấy |
| Biến `FOR` không chạy trong file `.cmd` | Đang dùng `%F` thay `%%F` | Phân biệt prompt/batch |
| Ký tự `%` literal biến thành expansion | Dùng cú pháp escape sai theo ngữ cảnh | Với batch thông dụng dùng `%%`; kiểm tra nhiều pha parse |
| Khối `IF` báo “unexpected at this time” | Dấu ngoặc/quote/expansion làm hỏng cấu trúc | Kiểm tra block, dữ liệu biến và pha parse |
| `START` mở cửa sổ sai | Cặp quote đầu tiên được dùng làm title | Dùng `start "" "full\path\tool.exe"` |
| Batch không quay lại sau khi gọi batch khác | Quên `CALL` ở nơi cần | Dùng `call "child.cmd"` với đường dẫn đúng |
| Text thay đổi khi qua `CALL` | Lệnh được phân tích lại | Giảm tầng parse; không dùng CALL để escape input |
| Script hoạt động ở CMD nhưng lỗi ở PowerShell | Nhầm cú pháp `^`/`%VAR%`/`!VAR!` | Chạy đúng interpreter; chuyển cú pháp khi đổi shell |
| `if exist` đúng đường dẫn mà báo False | File không có, quyền khác hoặc biến trỏ sai | Xem đúng đường dẫn, working directory, quyền |
| Chuyển hướng tới file báo Access denied | Quyền ghi không đủ, không phải lỗi quote | Chọn thư mục cho phép ghi, không nâng quyền bừa |
| Log chứa bí mật dù `@echo off` | Chính lệnh `echo`/tool đã in secret | Bỏ log nhạy cảm, dùng secret handling đúng |

### 19.1. Câu hỏi kiểm tra trước khi thêm dấu mũ

Đối với một ký tự đang gây lỗi, hỏi:

- Nó là **operator** của CMD hay chỉ là dữ liệu truyền cho chương trình?
- Nó có nằm **ngoài** hay **trong** ngữ cảnh dấu nháy kép?
- Text có đi qua **một hay nhiều** trình phân tích lệnh?
- Ký tự xuất hiện trực tiếp trong source hay xuất hiện **sau khi mở rộng biến**?
- Script chạy ở **prompt**, **batch**, **block ngoặc** hay bên trong `FOR /F`?
- Nếu escape đúng, output và mã thoát có còn phản ánh điều người dùng muốn?

Nếu không trả lời được, tăng số dấu mũ có thể làm lệnh khó đọc hơn mà không sửa đúng nguyên nhân.

## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — In `A & B` mà không chạy lệnh B

**Câu hỏi:** viết một dòng CMD in đúng chuỗi `A & B` mà không thêm dấu nháy kép vào output.

**Đáp án:**

```bat
echo A ^& B
```

Dấu `^` bảo vệ `&` khỏi vai trò nối lệnh ở pha CMD thông thường. Nếu dùng `echo "A & B"`, output thường chứa **cả cặp nháy kép**.

### Bài tập B — Nháy đơn có bảo vệ `&` không?

Một người quen Bash muốn dùng câu lệnh **`echo 'A & B'`** trong CMD. Điều này có tương đương Bash không?

**Đáp án:** không. Trong CMD, **nháy đơn thường không tạo quoted region**; ký tự `&` có thể được parser hiểu là toán tử. Có thể dùng `echo A ^& B` hoặc một cú pháp khác được kiểm tra cho đúng mục đích.

### Bài tập C — In markup mà không chuyển hướng

**Câu hỏi:** viết lệnh CMD in `<status>OK</status>`.

**Đáp án:**

```bat
echo ^<status^>OK^</status^>
```

Dấu mũ escape các ký tự `<` và `>` ở ngữ cảnh này. Nếu tạo XML từ dữ liệu thực, còn phải escape theo **quy tắc XML**, không chỉ CMD.

### Bài tập D — `echo x > y` và `echo x ^> y`

**Đáp án:** dòng đầu thường **ghi stdout vào file `y`**, có thể ghi đè; dòng sau **in `x > y`** vì dấu `>` được escape. Không thử dòng đầu trong thư mục có dữ liệu quan trọng.

### Bài tập E — Dấu mũ cuối dòng có tác dụng gì?

Một file batch chứa:

```bat
echo Hello ^
world
```

**Đáp án:** `^` cuối dòng escape newline, khiến hai dòng được nối trong quá trình phân tích. Nếu có **dấu cách sau `^`**, nó có thể escape khoảng trắng thay vì newline. Không suy newline luôn tạo thêm một khoảng trắng.

### Bài tập F — Vì sao `set "VAR=value"` được khuyến nghị?

**Đáp án:** cặp nháy kép bao toàn biểu thức gán giúp tránh khoảng trắng cuối dòng vô tình trở thành một phần giá trị. Nó cũng giúp đường dẫn có dấu cách dễ quản lý. Tuy nhiên, nó **không tắt** việc mở rộng `%VAR%`.

### Bài tập G — Biến mở rộng trong nháy kép?

```bat
@echo off
set "NAME=Lin"
echo "%NAME%"
```

**Đáp án:** output thường là `"Lin"`, gồm cả dấu nháy do `echo` in. `%NAME%` vẫn được mở rộng bên trong `"..."`.

### Bài tập H — Hai lần `%COUNT%` trong cùng block

```bat
@echo off
setlocal
set "COUNT=1"
(
    echo First: %COUNT%
    set "COUNT=2"
    echo Second: %COUNT%
)
endlocal
```

**Đáp án:** trong cách parse block CMD thông thường, hai dòng có thể đều in **1** vì `%COUNT%` đã được mở rộng lúc parse toàn khối. Giá trị môi trường sau lệnh `set` thực ra đã thay đổi.

### Bài tập I — Dùng delayed expansion cho H

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=1"
(
    echo First: !COUNT!
    set "COUNT=2"
    echo Second: !COUNT!
)
endlocal
```

**Đáp án:** thường in **1** rồi **2**. Nhớ đánh giá các trường hợp input chứa `!` trước khi bật delayed expansion rộng khắp script.

### Bài tập J — Dấu chấm than trong tên file

Một vòng `FOR` xử lý file tên `important!draft.txt` khi delayed expansion bật. Kết quả tên file in ra bị sai.

**Đáp án:** cần xem lại pha `!VAR!` và ký tự `!` của dữ liệu. Có thể dùng `setlocal DisableDelayedExpansion` tại phạm vi xử lý filename, thay vì tự thêm dấu mũ một cách mù quáng.

### Bài tập K — `FOR` ở prompt và file batch

**Câu hỏi:** tại sao `for %F in (...) do ...` ở prompt tương tác thường cần đổi thành `for %%F in (...) do ...` trong `.cmd`?

**Đáp án:** cú pháp **biến FOR trong batch** dùng hai dấu phần trăm. Gõ trực tiếp tại prompt thường dùng một dấu. Phải thử đúng môi trường, không sao chép nguyên mọi snippet qua lại.

### Bài tập L — In `100%` trong batch

**Đáp án mẫu:**

```bat
@echo off
echo Progress: 100%%
```

Trong ngữ cảnh batch thông dụng, `%%` biểu diễn một dấu `%` literal. Không coi đây là công thức áp dụng vô điều kiện khi chuỗi đi qua `CALL`/`cmd /c` và các lượt parse khác.

### Bài tập M — Dùng `FOR /F` với file có khoảng trắng

Bạn muốn đọc file `C:\Input Files\items.txt` bằng `FOR /F` trong batch. Cần làm gì với dấu nháy?

**Đáp án mẫu:**

```bat
for /f "usebackq delims=" %%L in ("C:\Input Files\items.txt") do (
    echo(%%L
)
```

`usebackq` cho phép cú pháp tên file trong cặp nháy kép; `delims=` tránh tách theo delimiter mặc định. Nhớ rằng `FOR /F` **có thể bỏ qua dòng trống** hoặc chịu ảnh hưởng encoding/những ký tự đặc biệt.

### Bài tập N — Nhầm `START` với lời gọi executable trực tiếp

Một người dùng:

```text
start "C:\Program Files\Example App\example.exe"
```

để mở chương trình. Vì sao có thể không đúng?

**Đáp án:** với `start`, cặp quote đầu tiên thường là **window title**. Đường dẫn chương trình được đưa sau **một title rỗng**:

```bat
start "" "C:\Program Files\Example App\example.exe"
```

Chỉ chạy nếu chương trình tồn tại và việc khởi chạy đã được cho phép.

### Bài tập O — `CALL` có phải là cách escape chuỗi?

**Câu hỏi:** muốn đưa một chuỗi người dùng chứa `&`/`"` qua nhiều lần `cmd /c`, có thể cứ thêm `CALL` để “chữa” quoting không?

**Đáp án:** không. `CALL` có thể tạo **parse bổ sung**, nên càng có nguy cơ dữ liệu trở thành cú pháp. Không dùng CALL như công cụ sanitization; hãy tránh dựng command line động từ dữ liệu chưa tin cậy.

### Bài tập P — Quote chỗ nào khi redirect?

Muốn ghi text vào file `C:\Work Logs\result.txt`, đâu là cú pháp hợp lý?

**Đáp án:**

```bat
echo Finished > "C:\Work Logs\result.txt"
```

Dấu `>` vẫn là operator, còn quote bao **đường dẫn có dấu cách**. Nếu viết `^>`, bạn thường chỉ in dấu `>`, không tạo file. Mẫu có thể ghi đè file đích, vì vậy chỉ chạy với file thử nghiệm.

### Bài tập Q — Đường dẫn tương đối khác thư mục chứa batch

Một file `C:\Tasks\run.cmd` đọc `config.txt` bằng `type config.txt`. Khi chạy từ thư mục khác, nó báo không tìm thấy file.

**Đáp án:** `config.txt` tương đối với **working directory**, không nhất thiết tương đối với vị trí batch. Có thể tham chiếu tệp đặt cạnh batch bằng:

```bat
type "%~dp0config.txt"
```

Với dữ liệu chưa kiểm soát, vẫn phải xác minh đường dẫn thật và quyền đọc.

### Bài tập R — Nhầm CMD với PowerShell

Bạn dán `echo A ^& B` vào một phiên PowerShell rồi nhận kết quả khác CMD. Có phải PowerShell bị lỗi?

**Đáp án:** không. `^` là escape character của CMD, không phải quy tắc quoting PowerShell. Trong PowerShell có thể viết `Write-Output 'A & B'` để in text literal. Phải xác định interpreter trước khi chọn cú pháp escape.

### Bài tập S — Mã thoát của batch được lưu khi nào?

```bat
where.exe cmd.exe >nul 2>nul
echo Checked
echo Status: %ERRORLEVEL%
```

**Câu hỏi:** vì sao việc đọc `%ERRORLEVEL%` ở dòng cuối có thể không đại diện chắc chắn cho `where.exe`?

**Đáp án:** các lệnh chạy xen giữa có thể tác động trạng thái được quan sát, và batch còn có quy tắc mở rộng trong block. Lưu `set "STATUS=%ERRORLEVEL%"` **ngay sau lệnh cần kiểm tra**, rồi dùng biến đó; nếu đang ở cùng block có parse sớm, chọn chiến lược đọc trạng thái thích hợp (ví dụ delayed expansion có kiểm soát).

### Bài tập T — Tại sao không có “một cách escape an toàn cho mọi thứ”?

Một script ghép input không tin cậy vào một câu `cmd /c`, có `CALL` ở giữa và biến được mở rộng cả bằng `%...%` và `!...!`. Tác giả muốn viết một hàm thay tất cả `&` thành `^&`.

**Đáp án:** việc bảo vệ metacharacter phụ thuộc **ngữ cảnh quote và số lượt parser**. Dấu mũ có thể bị tiêu thụ trong một lượt, còn quote và expansion xảy ra ở những pha khác. Thay thế `&` không xử lý hết dấu quote, dấu mũ, phần trăm, chấm than và các ranh giới parse. Hướng đúng là **tránh tạo code từ data**, giới hạn kiểu đầu vào, gọi chương trình đích bằng API phù hợp và kiểm thử trên đúng interpreter.

## 21. Checklist dùng nháy kép và dấu mũ trong CMD/batch

- **Đúng shell:** lệnh sẽ chạy trong `cmd.exe`, file `.bat`/`.cmd` hay PowerShell/Bash?
- **Mục tiêu:** ký tự cần là dữ liệu hay cú pháp điều khiển (nối lệnh, pipeline, redirect, grouping)?
- **Dấu quote:** đường dẫn/đối số có dấu cách đã được quote **từng thành phần** chưa?
- **Nháy đơn:** đã tránh dùng `'... '` như thể đó là quote literal của CMD?
- **Dấu mũ:** nếu muốn `&`, `|`, `<`, `>`, `(`, `)` hoặc `^` literal ngoài quote, đã escape đúng ngữ cảnh?
- **Lệnh `echo`:** có nhớ quote có thể xuất hiện trong text được in và `echo` không phải parser dữ liệu tùy ý?
- **Biến gán:** có dùng `set "NAME=value"` để tránh khoảng trắng cuối giá trị không?
- **Expansion phần trăm:** có biết `%VAR%` được mở rộng khi parse, kể cả trong dấu nháy kép?
- **Khối ngoặc:** có tránh giả định `%VAR%` tự thay đổi giữa hai dòng của cùng một block?
- **Delayed expansion:** có giới hạn `EnableDelayedExpansion` và kiểm tra dữ liệu chứa dấu `!`?
- **FOR:** có dùng `%F` ở prompt và `%%F` trong batch?
- **FOR /F:** có dùng `usebackq` khi cần filename có khoảng trắng và hiểu cách nó bỏ qua dòng không?
- **Dấu phần trăm:** có kiểm tra `%%` trong đúng ngữ cảnh batch, không dùng `^%` như một quy luật chung?
- **Nối dòng:** dấu `^` thực sự nằm cuối dòng vật lý, không có whitespace theo sau?
- **CALL/cmd /c:** có nhận ra mỗi tầng phân tích lại là một nguy cơ cú pháp mới?
- **START:** đã dành `""` cho title khi gọi executable có đường dẫn trong dấu quote?
- **Đường dẫn script:** đã phân biệt working directory với `%~dp0` và kiểm tra file tồn tại?
- **Chuyển hướng:** `>` muốn ghi file hay chỉ muốn in, và file đích có thể bị ghi đè không?
- **Mã thoát:** đã thu `ERRORLEVEL` đúng thời điểm, không nhầm thành công của bước sau với bước trước?
- **An toàn:** có tránh ghép input chưa tin cậy vào dòng lệnh, đặc biệt khi chạy quyền cao?
- **So sánh shell:** đã chuyển cú pháp quoting và biến đúng khi chuyển sang Bash/PowerShell?
- **Kiểm thử:** đã thử trên prompt/batch và trong block phù hợp, với dấu cách, dấu quote, dấu `!`, dấu `%` và trường hợp lỗi?

### 21.1. Sơ đồ chọn dấu nháy hay escape

```mermaid
flowchart TD
    A["Có đường dẫn / text / operator trong CMD"] --> B{"Muốn làm cú pháp điều khiển?"}
    B -->|"Có"| C["Giữ operator: &, pipe, redirect, grouping"]
    B -->|"Không"| D{"Là đường dẫn hoặc một đối số có dấu cách?"}
    D -->|"Có"| E["Quote phần đường dẫn/đối số phù hợp"]
    D -->|"Không"| F{"Là metacharacter literal ngoài quote?"}
    F -->|"Có"| G["Xem xét dấu ^ ở pha parse hiện tại"]
    F -->|"Không"| H["Truyền dữ liệu theo cú pháp đích"]
    E --> I{"Có %VAR%, !VAR!, CALL hoặc cmd /c?"}
    G --> I
    H --> I
    I -->|"Có"| J["Xác định thời điểm expansion và số lượt parse"]
    I -->|"Không"| K["Chạy thử trên đúng cmd.exe"]
    J --> L["Tránh data -> code; kiểm soát input và kiểm thử"]
    L --> K
```

**Kết luận:** trong `cmd.exe`, **nháy kép** thường dùng để bao đường dẫn/đối số, còn **dấu mũ `^`** có thể biến các metacharacter thành ký tự dữ liệu khi cú pháp yêu cầu. Nhưng quoting **không tắt** `%VAR%`, và delayed expansion `!VAR!`, block ngoặc, `FOR`, `CALL` hay `cmd /c` có thể thêm những quy tắc phân tích khác. Viết batch đáng tin cậy không phải là “thêm càng nhiều dấu mũ càng an toàn”, mà là xác định **đúng interpreter, đúng mục tiêu dữ liệu/cú pháp, đúng phạm vi biến và đúng đường xử lý lỗi**. Với dữ liệu chưa tin cậy hoặc command line nhiều lớp, ưu tiên tách data khỏi code và dùng API thực thi chương trình phù hợp. Cách này giúp các script CMD/batch có thể phối hợp với Bash, PowerShell và công cụ tự động hóa **an toàn, dễ đọc và dễ kiểm tra**.
