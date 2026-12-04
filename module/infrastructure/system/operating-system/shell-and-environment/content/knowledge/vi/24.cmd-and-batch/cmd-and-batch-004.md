# Mở rộng biến trong khối lệnh và delayed expansion

## 1. Hiện tượng: tăng biến trong vòng lặp nhưng lệnh echo vẫn in số cũ

Giả sử bạn viết file <code>counter.bat</code>:

~~~bat
@echo off
setlocal
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Luot %%I: %count%
)

echo Cuoi cung: %count%
endlocal
~~~

Bạn có thể ngạc nhiên khi nhận kết quả:

~~~text
Luot 1: 0
Luot 2: 0
Luot 3: 0
Cuoi cung: 3
~~~

Biến <code>count</code> **thực sự đã tăng**. Nhưng khi CMD xử lý một **khối lệnh trong ngoặc đơn** như thân <code>for (...)</code>, nhiều phép mở rộng dạng <code>%name%</code> đã xảy ra ở **giai đoạn phân tích cú pháp**, trước khi từng câu lệnh trong khối được chạy. Vì vậy ba lần <code>echo</code> sử dụng giá trị <code>0</code> được thay sẵn, dù <code>set /a</code> vẫn cập nhật biến.

Giải pháp thông dụng trong batch là **delayed environment variable expansion** (*mở rộng biến trì hoãn*):

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Luot %%I: !count!
)

echo Cuoi cung: !count!
endlocal
~~~

Kết quả thường là:

~~~text
Luot 1: 1
Luot 2: 2
Luot 3: 3
Cuoi cung: 3
~~~

Khác biệt mấu chốt: <code>%count%</code> thường được thay **sớm trong lần CMD phân tích khối**, còn <code>!count!</code> được đánh giá **muộn hơn khi lệnh tương ứng được thực thi** nếu delayed expansion đã bật.

Đây là bài học **“Mở rộng biến trong khối lệnh và delayed expansion”**, thuộc chương **CMD và batch** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module trang bị cách làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; luyện viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này tập trung vào **quy tắc đọc và thay biến của trình thông dịch CMD**, không nhầm với runtime của Bash hoặc PowerShell.

**Sau khi học xong, bạn có thể:**

1. Giải thích được vì sao <code>%VAR%</code> trong một khối <code>( ... )</code> có thể in giá trị cũ.
2. Sử dụng <code>setlocal EnableDelayedExpansion</code> và <code>!VAR!</code> đúng chỗ.
3. Phân biệt biến môi trường, biến vòng lặp <code>%%I</code> và những giá trị động như <code>%ERRORLEVEL%</code>.
4. Viết batch dùng <code>for</code>, <code>for /L</code>, <code>for /F</code>, <code>if</code> và các khối lồng nhau mà không nhầm thời điểm mở rộng.
5. Nhận biết tác dụng phụ khi dữ liệu chứa dấu chấm than <code>!</code>, dấu phần trăm <code>%</code>, dấu mũ <code>^</code> hoặc ký tự điều khiển của CMD.
6. Phân biệt <code>setlocal/endlocal</code> với việc truyền biến sang tiến trình con, và không trộn biến batch với scope PowerShell.
7. Chẩn đoán sai khác giữa chạy ở CMD tương tác và trong file <code>.bat</code>/<code>.cmd</code> bằng những thí nghiệm không sửa cấu hình máy.
8. Thiết kế mã batch rõ ràng và giảm nhu cầu phụ thuộc các thủ thuật mở rộng nhiều lượt.

## 2. Ba loại tên trông giống biến nhưng mang cơ chế khác nhau

Trong CMD, một số cú pháp dễ bị coi là đồng nghĩa:

| Cú pháp | Ví dụ | Nơi thường gặp | Ý nghĩa thực hành |
| --- | --- | --- | --- |
| <code>%NAME%</code> | <code>%PATH%</code>, <code>%count%</code> | CMD tương tác và batch | Mở rộng biến môi trường theo cơ chế percent expansion; có thể bị thay sớm khi đọc khối |
| <code>!NAME!</code> | <code>!count!</code> | Khi delayed expansion bật | Mở rộng biến môi trường ở giai đoạn thực thi muộn hơn |
| <code>%%I</code> | <code>for %%I in (...)</code> | **File batch** | Tham số/vòng lặp FOR; **không** phải biến môi trường <code>%I%</code> |
| <code>%I</code> | <code>for %I in (...) do ...</code> | Gõ trực tiếp trong CMD tương tác | Biến FOR ở chế độ lệnh tương tác |
| <code>%1</code>, <code>%2</code>, <code>%*</code> | Argument đầu vào batch | File batch hoặc lời gọi batch | Tham số batch, khác biến môi trường |
| <code>%~dp0</code> | Thư mục chứa script hiện tại | File batch | Phép biến đổi batch parameter <code>%0</code> |
| <code>!VAR:old=new!</code> | <code>!text: =_!</code> | Delayed expansion | Thay thế chuỗi trong giá trị khi mở rộng |

**Chú ý:** đây là nhiều loại quy tắc parser khác nhau. <code>%%I</code> trong <code>FOR</code> có thể đổi theo từng lượt, trong khi <code>%count%</code> trong cùng khối lại đang giữ giá trị đã mở rộng từ lúc CMD đọc khối. Đừng suy rằng mọi thứ có ký tự <code>%</code> đều được xử lý cùng thời điểm.

### 2.1. Định nghĩa và đọc biến môi trường trong CMD

~~~cmd
set "name=Lan"
echo %name%
set "name=Mai"
echo %name%
~~~

Khi gõ những dòng đó **từng lệnh riêng tại prompt**, CMD thường phân tích và chạy từng dòng; do đó hai lệnh <code>echo</code> lần lượt thấy <code>Lan</code> và <code>Mai</code>.

Nếu gom các lệnh vào **một khối ngoặc**:

~~~bat
@echo off
setlocal
set "name=Lan"

(
    echo Truoc khi doi: %name%
    set "name=Mai"
    echo Sau khi doi: %name%
)

echo Ngoai khoi: %name%
endlocal
~~~

kết quả thường là:

~~~text
Truoc khi doi: Lan
Sau khi doi: Lan
Ngoai khoi: Mai
~~~

Không phải biến chưa đổi; **chữ <code>Lan</code> đã được thế vào cả hai câu echo khi khối được parse**.

### 2.2. Lệnh set dùng mẫu có dấu nháy kép

Nên viết:

~~~cmd
set "PROJECT_MODE=debug"
~~~

thay vì:

~~~cmd
set PROJECT_MODE=debug
~~~

Mẫu <code>set "NAME=value"</code> giúp tránh đưa những **khoảng trắng vô tình ở cuối lệnh** vào giá trị, và dễ bao bọc phần gán khi có khoảng trắng hoặc ký tự đặc biệt.

Tuy nhiên, dấu nháy không phải bộ giải mã mọi dữ liệu tùy ý. Nếu giá trị đến từ file/người dùng và có ký tự <code>"</code>, <code>%</code>, <code>!</code>, <code>^</code> hoặc CMD metacharacters, phải xét **giai đoạn mở rộng và phân tích cú pháp** thích hợp. Không nội suy dữ liệu chưa tin cậy vào dòng lệnh rồi cho rằng chỉ thêm dấu nháy đã loại bỏ mọi nguy cơ.

## 3. CMD đọc khối lệnh lúc nào?

Một **compound command** được đặt trong ngoặc đơn có thể gồm nhiều dòng; CMD cần nhận biết cấu trúc của khối trước khi thực thi những câu lệnh bên trong.

~~~bat
(
    set "x=first"
    echo Value=%x%
)
~~~

Nếu trước khi vào khối <code>x=old</code>, <code>%x%</code> trong câu echo có thể đã thành chữ <code>old</code> **trước** khi dòng <code>set "x=first"</code> chạy.

Mô hình học tập:

~~~mermaid
flowchart TD
    A["CMD nhận đoạn lệnh hoặc khối (...)"] --> B["Phân tích cú pháp / percent expansion"]
    B --> C["%x% được thay bằng giá trị tại thời điểm parse"]
    C --> D["Bắt đầu thực thi các lệnh trong khối"]
    D --> E["set x=new cập nhật environment"]
    E --> F["echo đã chứa giá trị thay trước đó"]
    F --> G["Ra khỏi khối: lệnh mới có thể đọc x mới"]
~~~

**Giới hạn của mô hình:** Parser CMD có nhiều lượt xử lý riêng với quotes, caret, redirection, FOR variables, CALL, pipes và delayed expansion. Không thể tổng quát mọi dòng CMD thành đúng **một** bước parse và đúng **một** bước execute. Quy tắc trên là một mô hình hữu ích cho các khối <code>IF/FOR</code> thông dụng; trong ca phức tạp cần kiểm tra cụ thể.

### 3.1. Những dấu ngoặc thường tạo ra hiệu ứng này

- Thân <code>IF (...) ELSE (...)</code>.
- Thân <code>FOR %%I IN (...) DO (...)</code>.
- Một nhóm lệnh <code>( ... )</code> để redirection hoặc grouping.
- Các khối <code>IF</code>, <code>FOR</code> lồng nhau khi CMD phải phân tích đoạn lệnh nhiều dòng.

### 3.2. Vì sao echo sau khối thường thấy giá trị mới?

~~~bat
@echo off
setlocal
set "flag=old"

(
    set "flag=new"
    echo Trong khoi: %flag%
)

echo Sau khoi: %flag%
endlocal
~~~

CMD đọc khối một lần, thay <code>%flag%</code> trong khối thành giá trị có trước khối. Lệnh <code>echo</code> **sau dấu ngoặc đóng** được đọc như lệnh tiếp theo nên thường thấy giá trị mới. Đây không phải tính bất biến của biến mà là **khác thời điểm parse**.

### 3.3. Khối có nhiều câu lệnh vẫn thuộc một lần phân tích

~~~bat
@echo off
setlocal
set "status=before"

if "a"=="a" (
    set "status=inside"
    echo IF branch: %status%
) else (
    echo ELSE branch: %status%
)

echo Later: %status%
endlocal
~~~

Kết quả thường là <code>IF branch: before</code> và <code>Later: inside</code>. Nhánh ELSE không được thực thi, nhưng là **một phần của cấu trúc câu lệnh** mà CMD đọc để phân tích khối. Đừng dựa vào một biến vừa được đặt trong nhánh rồi dùng percent expansion trong chính khối đó để lấy giá trị mới.

## 4. Delayed expansion: yêu cầu CMD trì hoãn đọc giá trị

**Delayed expansion** cho phép dùng dạng <code>!NAME!</code> để mở rộng biến ở giai đoạn muộn hơn, khi mỗi lệnh phù hợp được thực thi. Nó thường giải quyết lỗi biến tăng trong loop hoặc biến được sửa trong một nhánh của compound command.

Bật trong **file batch**:

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "mode=before"

(
    echo Before: !mode!
    set "mode=after"
    echo After: !mode!
)

echo End: !mode!
endlocal
~~~

Kết quả:

~~~text
Before: before
After: after
End: after
~~~

### 4.1. setlocal EnableDelayedExpansion vừa bật chế độ vừa giới hạn environment

- <code>setlocal</code> tạo một **phạm vi lưu/khôi phục environment và một số trạng thái của CMD** trong batch.
- <code>EnableDelayedExpansion</code> bật việc đánh giá <code>!NAME!</code> khi thực thi.
- <code>endlocal</code> khôi phục environment và trạng thái được lưu theo các quy tắc <code>setlocal</code>.
- Trong file batch, nếu không gọi <code>endlocal</code> thủ công, các thay đổi local cũng được khôi phục khi kết thúc batch theo cơ chế CMD.

Đây là mô hình **scope environment của CMD**, không phải lexical scope như function trong PowerShell. Các child processes tạo khi scope local đang hoạt động có thể kế thừa environment hiện tại, nhưng thay đổi của chúng không tự quay ngược về CMD parent.

### 4.2. Một file batch hoàn chỉnh dễ quan sát

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "counter=0"
for /L %%I in (1,1,4) do (
    set /a counter+=1 >nul
    echo Item=%%I Count=!counter!
)

echo Total=!counter!
endlocal
~~~

Thông thường in bốn lần <code>Item=1..4</code>, mỗi lần <code>Count</code> tăng tương ứng. <code>EnableExtensions</code> yêu cầu bật command extensions cho các lệnh/tùy chọn dựa vào chúng; hỗ trợ cụ thể còn phụ thuộc CMD/runtime.

### 4.3. Không bật delayed expansion thì dấu chấm than ra sao?

Nếu delayed expansion **tắt**, chuỗi <code>!name!</code> có thể chỉ là chữ literal, không phải biến:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "animal=cat"
echo !animal!
endlocal
~~~

Lệnh thường in <code>!animal!</code>. Nếu delayed expansion bật và biến <code>animal</code> tồn tại, cú pháp này có thể in <code>cat</code>.

Do đó, khi đọc batch do người khác viết, không thể kết luận <code>!variable!</code> luôn là cú pháp mở rộng hoạt động; phải kiểm tra **trạng thái delayed expansion ở thời điểm thực thi**.

### 4.4. CMD có thể bật chế độ từ khi khởi chạy

Một số môi trường/lời gọi có thể bật delayed expansion thông qua tham số <code>cmd /V:ON</code> (hoặc cấu hình CMD tương ứng):

~~~cmd
cmd.exe /V:ON /C "set MY_MODE=ready & echo !MY_MODE!"
~~~

Cú pháp này có thể hữu ích khi kiểm thử tương tác, nhưng **quy tắc quoting và số lượt parse** của lời gọi <code>/C</code> có thể ảnh hưởng kết quả, đặc biệt nếu được gọi từ một shell khác như PowerShell. Đối với file batch được quản lý trong dự án, đặt <code>setlocal EnableDelayedExpansion</code> **ngay trong file** thường minh bạch và dễ tái lập hơn lệ thuộc cấu hình của CMD parent.

## 5. Cùng một khối: so sánh trực tiếp %VAR% với !VAR!

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "phase=one"

(
    echo 1. Percent before update: %phase%
    echo 2. Delayed before update: !phase!
    set "phase=two"
    echo 3. Percent after update: %phase%
    echo 4. Delayed after update: !phase!
)

echo 5. Percent outside block: %phase%
endlocal
~~~

Kỳ vọng:

~~~text
1. Percent before update: one
2. Delayed before update: one
3. Percent after update: one
4. Delayed after update: two
5. Percent outside block: two
~~~

Điểm quan trọng không phải rằng phần trăm **luôn** đọc biến cũ: ở dòng thứ năm nó lại đúng. Vấn đề là **giá trị tại thời điểm CMD đọc/parse từng đơn vị câu lệnh**.

### 5.1. Đừng thay tất cả % thành ! theo máy móc

Đây là một phép sửa sai thường gặp:

~~~bat
for /L %%I in (1,1,3) do (
    echo %%I
)
~~~

<code>%%I</code> là **FOR variable** trong batch, không phải <code>%I%</code>. Không được biến nó thành <code>!I!</code> chỉ vì muốn delayed expansion: <code>!I!</code> nói tới một **environment variable tên I**, thường không liên quan tới FOR parameter.

Tương tự, <code>%1</code> và <code>%~dp0</code> là batch parameters và modifiers, không phải environment variables có thể thay bằng <code>!1!</code> hoặc <code>!~dp0!</code> theo cùng ngữ nghĩa.

### 5.2. Cần delayed expansion khi nào?

- Biến môi trường được **gán lại trong cùng một block** rồi cần đọc giá trị mới.
- Bộ đếm được cập nhật theo mỗi lượt <code>for /L</code>.
- Một accumulator được thay đổi trong thân <code>for</code>.
- Một quyết định <code>if</code> trong cùng block dựa vào biến vừa đổi.
- Cần đọc các giá trị mới của environment **ngay trong cùng compound command**.

Không cần bật delayed expansion chỉ vì script có <code>for</code> hoặc <code>if</code>. Nếu chỉ đọc biến cố định đã được chuẩn bị trước, percent expansion có thể đủ và còn **tránh rủi ro mất ký tự ! trong dữ liệu**.

## 6. FOR /L và FOR variables: hai dòng thời gian khác nhau

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "sum=0"

for /L %%N in (1,1,4) do (
    set /a sum+=%%N >nul
    echo N=%%N, sumPercent=%sum%, sumDelayed=!sum!
)

echo Final=%sum%
endlocal
~~~

Kết quả thường là:

~~~text
N=1, sumPercent=0, sumDelayed=1
N=2, sumPercent=0, sumDelayed=3
N=3, sumPercent=0, sumDelayed=6
N=4, sumPercent=0, sumDelayed=10
Final=10
~~~

**Vì sao <code>%%N</code> đúng theo lượt còn <code>%sum%</code> không đổi?** Vì <code>%%N</code> là FOR replaceable parameter có cơ chế cập nhật theo từng lượt, trong khi <code>%sum%</code> trong thân block được parse/mở rộng sớm. <code>!sum!</code> đọc biến môi trường sau thao tác <code>set /a</code> phù hợp với mỗi lượt.

### 6.1. set /a là phép tính số nguyên của CMD

~~~bat
set /a sum+=3 >nul
~~~

<code>set /a</code> đánh giá biểu thức số học theo quy tắc CMD, có kiểu/giới hạn riêng và không phải số nguyên không giới hạn của Python. Với các tập dữ liệu lớn hay cần độ chính xác cao, nên dùng công cụ phù hợp hơn như PowerShell hoặc runtime xử lý dữ liệu.

Trong ví dụ, redirect <code>>nul</code> ngăn <code>set /a</code> in giá trị/chi tiết không cần thiết trong một số ngữ cảnh. Khi xây dựng script tự động, xem stdout/stderr và error level theo đúng hợp đồng, không mặc định một lệnh số học luôn thành công.

### 6.2. Đừng nhầm !VAR! là cách đọc một biến của PowerShell

Trong PowerShell, một phép gán như <code>$sum += 1</code> tuân theo PowerShell scope và script block semantics, **không** tuân theo parser CMD dạng <code>%%N</code>, <code>%sum%</code>, <code>!sum!</code>.

Khi gọi CMD từ PowerShell:

~~~powershell
cmd.exe /d /c 'echo %PATH%'
~~~

chuỗi single-quoted là **argument của PowerShell**; CMD con mới là nơi phân tích <code>%PATH%</code>. Nếu bạn tạo nhiều lớp <code>cmd /c</code>, quoting/phases sẽ phức tạp hơn. Đừng chép thẳng cú pháp CMD vào function PowerShell mà kỳ vọng cùng cách expand.

## 7. IF trong ngoặc: điều kiện chạy lúc nào, biến được thay lúc nào?

Một <code>IF</code> thường quyết định nhánh được chạy **khi thực thi**, nhưng giá trị <code>%var%</code> xuất hiện trong toàn bộ compound command đã có thể bị thay ở giai đoạn parse.

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "mode=before"

(
    set "mode=ready"

    if "%mode%"=="ready" (
        echo Percent comparison: ready
    ) else (
        echo Percent comparison: not-ready
    )

    if "!mode!"=="ready" (
        echo Delayed comparison: ready
    ) else (
        echo Delayed comparison: not-ready
    )
)

endlocal
~~~

Thông thường:

~~~text
Percent comparison: not-ready
Delayed comparison: ready
~~~

Giải thích:

1. Trước khi chạy khối, <code>%mode%</code> trong phép so sánh thứ nhất đã được thay bằng <code>before</code>.
2. Câu lệnh <code>set "mode=ready"</code> thực sự chạy, cập nhật environment.
3. Phép so sánh dùng <code>!mode!</code> mở rộng giá trị ở giai đoạn muộn hơn, vì delayed expansion đang bật.
4. <code>IF</code> không phải “nhớ điều kiện từ lúc parse”; **chuỗi/giá trị đầu vào cho điều kiện** mới có thể đã bị thay sớm.

### 7.1. Kiểm tra biến vừa tính trong cùng khối

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "total=0"

for /L %%N in (1,1,5) do (
    set /a total+=%%N >nul
    if !total! GEQ 6 (
        echo Dat nguong tai N=%%N, total=!total!
    )
)
endlocal
~~~

Kết quả thường in khi tổng lần lượt đạt <code>6</code>, <code>10</code>, <code>15</code>. Với các giá trị số do script kiểm soát, dạng <code>if !total! GEQ 6</code> phù hợp. Nếu biến có thể rỗng hoặc chứa dữ liệu chưa hợp lệ, lệnh <code>IF</code> có thể gặp lỗi cú pháp hoặc bị đổi nghĩa; phải validate đầu vào.

### 7.2. IF có thể so sánh chuỗi, nhưng quoting không thay thế validation

~~~bat
if /I "!mode!"=="READY" (
    echo Ready
)
~~~

Tùy chọn <code>/I</code> yêu cầu so sánh không phân biệt chữ hoa/chữ thường theo quy tắc <code>IF</code>. Dấu quote giúp chứa khoảng trắng trong chuỗi **được kiểm soát**, nhưng khi dữ liệu có dấu quote, dấu ngoặc hoặc metacharacters từ nguồn không tin cậy, bạn vẫn phải kiểm soát dữ liệu và parser.

**Đừng nội suy nguyên văn input người dùng vào câu <code>IF</code> phức tạp rồi kết luận mã an toàn chỉ vì có hai dấu quote**.

## 8. Khối lồng nhau: percent expansion có thể bị giữ “cũ” ở nhiều tầng

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "stage=0"

for /L %%I in (1,1,2) do (
    set "stage=%%I"

    if "!stage!"=="1" (
        set "result=first"
        echo FIRST: !result!
    ) else (
        set "result=second"
        echo SECOND: !result!
    )
)

echo Last result=!result!
endlocal
~~~

Trong ví dụ, <code>!stage!</code> và <code>!result!</code> phản ánh những thay đổi qua từng nhánh. Nếu dùng <code>%stage%</code> hoặc <code>%result%</code> bên trong một khối <code>FOR</code> đang được đọc như một compound command, bạn có thể nhận giá trị từ trước khi vòng lặp bắt đầu.

### 8.1. Khi nào không cần thêm một cặp ngoặc?

Đôi lúc việc chuyển một lệnh ra **ngoài khối** giúp percent expansion đúng vì CMD đọc lại lệnh sau khi khối đã hoàn tất. Tuy nhiên không phải lúc nào cũng làm được: thuật toán có thể cần đọc biến mới trong **mỗi lượt lặp**. Khi đó delayed expansion hoặc tách logic ra một subroutine được thiết kế hợp lý sẽ rõ hơn.

### 8.2. Lệnh nối bằng & hoặc && cũng có ngữ nghĩa parse

~~~cmd
set "x=old" & set "x=new" & echo %x%
~~~

Khi cả chuỗi được CMD nhận làm **một đoạn lệnh**, percent expansion có thể xảy ra trước khi <code>set "x=new"</code> được thực thi, nên <code>echo</code> chưa chắc in <code>new</code>. Lệnh <code>&</code> nối các command để thực hiện lần lượt; <code>&&</code> và <code>||</code> còn dựa vào success/failure status của command trước.

Trong batch phức tạp, dùng các lệnh trên nhiều dòng độc lập hoặc <code>!x!</code> khi đúng ngữ cảnh, thay vì dựa vào may mắn của từng lượt parse. Cũng đừng coi <code>&</code> trong **giá trị dữ liệu** là toán tử được phép tự do chèn vào script; cần bảo vệ against command injection.

## 9. FOR /F: đọc dữ liệu dòng và nguy cơ mất dấu chấm than

Một bài học khó hơn tăng biến là **đọc text từ file**. Với CMD, <code>FOR /F</code> hỗ trợ duyệt output hoặc các dòng file theo quy tắc riêng. Khi bật delayed expansion, **dữ liệu chứa dấu <code>!</code> có thể bị thay đổi ngay khi biến FOR được đưa vào câu lệnh**, trước cả khi script xử lý nó.

Ví dụ file dữ liệu giả định <code>sample.txt</code>:

~~~text
plain
hello!
a!b
literal!NAME!text
~~~

Nếu trong batch có:

~~~bat
@echo off
setlocal EnableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    echo(%%L
)

endlocal
~~~

bạn **không nên** mặc định output sẽ giữ nguyên mọi <code>!</code>. Khi <code>%%L</code> được thay bằng text có <code>!</code>, pha delayed expansion có thể diễn giải các dấu này thành cấu trúc đặc biệt, làm mất hoặc thay ký tự nếu chúng không còn là dữ liệu literal ở giai đoạn parser đó.

### 9.1. Vì sao đây là rủi ro thực?

- Tên file có thể chứa dấu chấm than.
- Dòng log có thể chứa <code>!</code> như dấu câu.
- Password/token có thể chứa <code>!</code> hoặc cặp <code>!NAME!</code>.
- Một dòng dữ liệu bất kỳ có thể vô tình trùng cú pháp biến của CMD.

Nếu dùng delayed expansion **vô điều kiện cho cả file**, bạn có thể làm biến đổi data mà không hề phát hiện.

### 9.2. Cách thường dùng: nhận dữ liệu khi delayed expansion tắt, rồi bật tạm khi cần

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    set "line=%%L"

    setlocal EnableDelayedExpansion
    echo(!line!
    endlocal
)

endlocal
~~~

Ở đây:

1. Khi <code>%%L</code> được đưa vào <code>set "line=%%L"</code>, delayed expansion đang **tắt**, giảm nguy cơ ký tự <code>!</code> bị diễn giải trong chính dữ liệu FOR.
2. Sau khi biến đã chứa dòng text, <code>setlocal EnableDelayedExpansion</code> tạo phạm vi tạm trong mỗi lượt.
3. <code>!line!</code> được mở rộng muộn để in giá trị. Dấu <code>!</code> nằm **trong giá trị đã được mở rộng ở giai đoạn này** thường không bị quét như cú pháp <code>!VAR!</code> một lần nữa cùng pha.
4. <code>endlocal</code> khôi phục môi trường/chế độ, để lượt đọc tiếp theo lại bắt đầu với delayed expansion tắt.

**Giới hạn quan trọng:** đây là *pattern* hữu ích cho **một lớp dữ liệu text có điều kiện**, không phải parser lossless cho mọi byte hoặc mọi dòng tùy ý. <code>FOR /F</code> có quy tắc bỏ dòng rỗng, xử lý <code>eol</code>, tokenization, giới hạn độ dài và code page; text có dấu quote/metacharacters trong những cách dựng command khác vẫn cần phân tích nguy cơ injection. Với dữ liệu tùy ý/binary/multi-line JSON, nên dùng PowerShell hoặc công cụ parser phù hợp.

### 9.3. FOR /F có những giới hạn riêng ngoài delayed expansion

| Yếu tố | Hành vi thường gặp |
| --- | --- |
| Dòng trống | <code>FOR /F</code> thường bỏ qua |
| <code>eol</code> mặc định | Một số dòng bắt đầu bằng ký tự chú thích mặc định như <code>;</code> có thể bị bỏ qua |
| <code>tokens</code>, <code>delims</code> | Có thể chia dòng thành trường, không mặc định giữ nguyên mọi khoảng trắng |
| File path trong <code>in (...)</code> | Cần quoting và <code>usebackq</code> cho đường dẫn file có dấu quote theo cú pháp cụ thể |
| Unicode/code page | Có thể ảnh hưởng ký tự và cách đọc text theo công cụ/console |
| Dữ liệu dài | <code>CMD</code>/<code>FOR /F</code> có giới hạn và behavior khác reader chuyên dụng |
| Input nhị phân | Không nên dùng <code>FOR /F</code> để bảo toàn mọi byte |

Khi bài toán yêu cầu bảo toàn **dòng rỗng, ký tự điều khiển, Unicode và nội dung chưa tin cậy**, chuyển sang reader có API rõ ràng (ví dụ PowerShell <code>Get-Content</code> và parser phù hợp) thay vì cố biến <code>FOR /F</code> thành hệ thống phân tích dữ liệu tổng quát.

## 10. Dấu ! nằm ngay trong giá trị của biến

Khi delayed expansion bật, nên phân biệt **dấu chấm than ở source code** và **dấu chấm than nằm trong giá trị đã lưu**.

### 10.1. Dữ liệu literal phải được tạo khi parser không làm hỏng nó

Một cách kiểm thử trong batch:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "message=Hello!World"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

endlocal
~~~

Nếu không có pha parser hoặc dữ liệu không tin cậy chen thêm vào, mẫu này thường bảo toàn dấu <code>!</code> trong giá trị và in <code>Hello!World</code>. Điểm cốt lõi: **gán giá trị literal lúc delayed expansion tắt**, sau đó đọc biến bằng delayed expansion khi cần.

### 10.2. Không suy rằng ! trong tên file luôn bị mất

Nếu bạn gán tên file từ một nguồn đáng tin vào biến khi delayed expansion tắt, việc gọi <code>!file!</code> trong ngữ cảnh thích hợp có thể giữ dấu <code>!</code> trong **giá trị đã lưu**. Lỗi phổ biến xảy ra khi source chứa <code>!</code> được chèn vào **câu lệnh chuẩn bị mở rộng** mà delayed expansion còn đang hoạt động.

Dù vậy, quote/escape vẫn cần cho ký tự <code>&</code>, <code>|</code>, <code><</code>, <code>></code>, <code>^</code>, dấu ngoặc và dấu quote. CMD không có một công thức quoting đơn giản đảm bảo an toàn tuyệt đối cho mọi chuỗi tùy ý qua nhiều lượt parse.

### 10.3. Bật/tắt delayed expansion theo đoạn có ranh giới rõ

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Doc hoac nhan du lieu literal o day.
set "message=Bang!Important!"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

rem Tro lai che do DisableDelayedExpansion.
endlocal
~~~

Trong thực tế, giá trị <code>Bang!Important!</code> chỉ là ví dụ đơn giản. Khi đọc file/batch arguments có characters đặc biệt, cần thêm xử lý riêng tùy giao thức. Mục tiêu của việc bật/tắt theo đoạn là **giảm số câu lệnh phải chịu pha delayed expansion**.

## 11. Các phép biến đổi chuỗi với %VAR% và !VAR!

CMD hỗ trợ các mẫu thay thế/substring trong environment variable expansion:

| Mẫu | Mục đích thường gặp |
| --- | --- |
| <code>%name%</code> | Giá trị tại lúc percent expansion |
| <code>!name!</code> | Giá trị delayed nếu chế độ bật |
| <code>%name:old=new%</code> | Thay chuỗi trong giá trị được mở rộng |
| <code>!name:old=new!</code> | Thay chuỗi qua delayed expansion |
| <code>%name:~0,3%</code> | Lấy substring từ vị trí 0, độ dài 3 |
| <code>!name:~0,3!</code> | Lấy substring qua delayed expansion |

### 11.1. Substring ngay trong vòng lặp

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "value=ABCDEF"

for /L %%N in (1,1,3) do (
    set "value=!value:~1!"
    echo After step %%N: !value!
)

endlocal
~~~

Kết quả thường:

~~~text
After step 1: BCDEF
After step 2: CDEF
After step 3: DEF
~~~

Nếu dùng <code>%value:~1%</code> trong cùng khối, phép mở rộng có thể dựa trên **giá trị ban đầu**, không phải kết quả của lượt trước.

### 11.2. Thay thế chuỗi cũng có thể bị “đóng băng”

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "item=red apple"

(
    set "item=green apple"
    echo Percent replace: %item:apple=fruit%
    echo Delayed replace: !item:apple=fruit!
)

endlocal
~~~

Thông thường <code>%item:apple=fruit%</code> dựa trên <code>red apple</code>, còn <code>!item:apple=fruit!</code> dựa trên <code>green apple</code>. Cơ chế replace **không tự thay đổi thời điểm mở rộng**; điều quan trọng vẫn là dấu phân cách percent hay exclamation.

### 11.3. Không dùng string expansion như sanitizer toàn diện

Các mẫu thay thế của CMD hữu ích cho các giá trị **đã biết định dạng**, nhưng không phải parser/encoder an toàn cho mọi dữ liệu người dùng. Một chuỗi chứa special characters có thể bị giải nghĩa ở pha khác của CMD. Với URL, JSON, XML, CSV hoặc dữ liệu chứa Unicode tùy ý, dùng công cụ chuyên dụng có API encode/parse rõ.

## 12. Kết hợp setlocal và endlocal: thay đổi nào được giữ?

<code>setlocal</code> giúp **cô lập những thay đổi environment** trong file batch. Ví dụ:

~~~bat
@echo off
set "color=outside"

setlocal EnableDelayedExpansion
set "color=inside"
echo Trong local: !color!
endlocal

echo Ngoai local: %color%
~~~

Kết quả thường:

~~~text
Trong local: inside
Ngoai local: outside
~~~

### 12.1. setlocal không tạo lexical scope giống PowerShell

- Trong CMD batch, <code>setlocal</code>/<code>endlocal</code> lưu và khôi phục environment cùng trạng thái command processor tương ứng.
- PowerShell <code>$local:</code>/<code>$script:</code> thuộc scope lookup của PowerShell session state.
- Bash <code>local</code> có ý nghĩa trong function Bash và <code>export</code> quyết định environment cho child.

Cùng từ “local” nhưng **không phải cùng cơ chế**. Đừng lấy cú pháp <code>setlocal</code> sang Bash hoặc PowerShell để thay scope.

### 12.2. Nếu muốn đưa một giá trị ra khỏi setlocal thì sao?

Đôi khi một batch subroutine cần tính kết quả trong scope local nhưng caller lại muốn dùng sau <code>endlocal</code>. Một mẫu lâu đời là sử dụng biến được mở rộng **trước** lúc <code>endlocal</code> hoàn tất:

~~~bat
@echo off
setlocal
set "result=old"

setlocal
set "result=new"
endlocal & set "result=%result%"

echo Exported result: %result%
endlocal
~~~

Trong trường hợp **giá trị đơn giản, được kiểm soát** như <code>new</code>, CMD phân tích một dòng <code>endlocal & set ...</code> khi <code>result</code> vẫn có giá trị inner, rồi thực thi <code>endlocal</code> khôi phục outer và thực hiện <code>set</code> với giá trị đã mở rộng.

**Cảnh báo quan trọng:** mẫu này không an toàn để chuyển **chuỗi tùy ý** chứa <code>&</code>, dấu quote, dấu mũ, dấu phần trăm hoặc ký tự đặc biệt khác qua nhiều lượt parser. Không lạm dụng <code>endlocal & set</code> với input chưa tin cậy. Cần dữ liệu phức tạp thì dùng output có cấu trúc, file tạm được quản lý hoặc chuyển tác vụ sang runtime có API truyền dữ liệu rõ hơn.

### 12.3. Biến setlocal có thể thay ERRORLEVEL

Trong CMD, <code>setlocal</code> có thể thay đổi <code>ERRORLEVEL</code> theo các quy tắc và tùy chọn được sử dụng, nên không nên chạy thêm <code>setlocal</code> **trước khi ghi lại mã lỗi của lệnh cần kiểm tra**.

Một lối viết đúng cho task đơn giản:

~~~bat
some-tool.exe
set "rc=%errorlevel%"
rem Khong goi cac lenh co the doi status truoc khi luu rc.

if not "%rc%"=="0" (
    echo Tool returned %rc%
)
~~~

Đây là đoạn **minh họa**: <code>some-tool.exe</code> chỉ là placeholder; cần cài chương trình thực và xác định hợp đồng mã thoát của nó. Khi gọi lệnh **bên trong block có delayed expansion**, hãy dùng <code>!errorlevel!</code> hoặc kiểm tra <code>if errorlevel N</code> đúng lúc, không dùng <code>%errorlevel%</code> đã mở rộng trước lúc gọi tool.
## 13. ERRORLEVEL và lệnh trả mã lỗi: kiểm tra ở đúng thời điểm

Trong CMD, mã thoát thường được dùng để quyết định bước tiếp theo trong automation. Tuy nhiên, nếu kiểm tra <code>%ERRORLEVEL%</code> ở bên trong một khối đã được parse từ trước, bạn có thể vô tình đọc **giá trị cũ**.

### 13.1. Một ví dụ nhỏ với command trả lỗi xác định

~~~bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd.exe /d /c exit /b 7
    echo Percent errorlevel: %ERRORLEVEL%
    echo Delayed errorlevel: !ERRORLEVEL!
)
endlocal
~~~

Trong môi trường CMD thông thường, <code>!ERRORLEVEL!</code> phản ánh status của lệnh <code>cmd.exe ... exit /b 7</code> gần hơn thời điểm kiểm tra, còn <code>%ERRORLEVEL%</code> trong khối có thể là giá trị **trước khi khối được thực thi**. Giá trị cụ thể của dòng percent phụ thuộc trạng thái ban đầu.

**Đặc biệt:** <code>ERRORLEVEL</code> có thể hoạt động như một **giá trị động được CMD cung cấp** khi không có biến environment thực tên <code>ERRORLEVEL</code> che khuất nó. Không tự tạo biến bằng <code>set "ERRORLEVEL=something"</code> rồi kỳ vọng các mẫu <code>%ERRORLEVEL%</code> hoặc <code>!ERRORLEVEL!</code> luôn mang nghĩa status runtime của CMD.

### 13.2. IF ERRORLEVEL N không phải phép so sánh bằng

~~~bat
@echo off
cmd.exe /d /c exit /b 7

if errorlevel 7 (
    echo Status >= 7
)

if errorlevel 1 (
    echo Nonzero positive status or higher threshold
)
~~~

Trong CMD, điều kiện <code>if errorlevel N</code> có nghĩa **mã ERRORLEVEL ít nhất là N**, không phải <code>== N</code>. Nếu cần phân biệt chính xác giá trị, hãy chụp status và so sánh số/chuỗi đúng cách.

Với status âm hoặc các quy ước của chương trình native, điều kiện <code>if errorlevel 1</code> không tương đương mọi loại thất bại. Nên dựa vào **hợp đồng mã thoát** của executable và capture code ngay sau khi lệnh chạy.

### 13.3. Chụp status ngay sau lệnh cần kiểm tra

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd.exe /d /c exit /b 7
    set "rc=!ERRORLEVEL!"

    if not "!rc!"=="0" (
        echo Command failed with code !rc!
    )
)

endlocal
~~~

Ưu điểm là bạn không cho các lệnh khác cơ hội thay mã thoát trước khi gán <code>rc</code>, và đọc <code>rc</code> qua delayed expansion trong cùng block.

Trong script thật, hãy quyết định rõ: lỗi đó có cần <code>exit /b !rc!</code> từ subroutine/script không? Nếu bạn chỉ echo rồi tiếp tục, **mã lỗi cuối của batch có thể không phản ánh lỗi đã xảy ra**.

### 13.4. Không đặt setlocal vào giữa command và chỗ chụp status

~~~bat
rem Mau de gay hieu nham:
some-tool.exe
setlocal EnableDelayedExpansion
echo !ERRORLEVEL!
~~~

<code>setlocal</code> có thể thay <code>ERRORLEVEL</code>, nên ví dụ trên không phải cách kiểm tra đáng tin status của <code>some-tool.exe</code>. Cần chụp mã thoát trước, hoặc dùng một cấu trúc ngay từ đầu script trong đó trạng thái delayed expansion đã được chọn trước khi gọi tool.

### 13.5. Những giá trị “động” khác cũng chịu thời điểm parse

CMD có những tên như <code>CD</code>, <code>DATE</code>, <code>TIME</code>, <code>RANDOM</code>, <code>CMDEXTVERSION</code>, <code>CMDCMDLINE</code> được trình thông dịch cung cấp trong điều kiện tương ứng, thường khi không bị environment variable thật trùng tên che khuất.

Ví dụ:

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    echo Percent time at block parse: %TIME%
    echo Delayed time when executed: !TIME!
)

endlocal
~~~

Hai giá trị có thể khác nhau nếu có thời gian trôi qua, nhưng **không bảo đảm** khác nhau ở một khối rất ngắn. Giá trị <code>TIME</code> còn có định dạng phụ thuộc locale/OS. Không dùng điều này làm nguồn timing chính xác cho performance benchmarks; dùng API đo thời gian thích hợp.

## 14. Tham số batch %1, %* và FOR %%I không đi theo quy tắc !NAME!

Ba thứ sau khác nhau:

~~~bat
echo Argument 1: %1
echo All arguments: %*
for %%I in (A B C) do echo Loop item: %%I
~~~

- <code>%1</code> là tham số vị trí thứ nhất của file batch/subroutine.
- <code>%*</code> biểu diễn tập arguments theo quy tắc batch.
- <code>%%I</code> là một FOR variable trong **batch source**.

Delayed expansion dành cho **environment variables** kiểu <code>!name!</code>. Nó không biến <code>!1!</code> thành tham số thứ nhất hay <code>!I!</code> thành FOR item chỉ vì cùng chữ.

### 14.1. Khi nào dùng %%I và khi nào dùng %I?

Trong file <code>.bat</code>/<code>.cmd</code>:

~~~bat
for %%I in (one two three) do echo %%I
~~~

Tại CMD prompt **tương tác**, cú pháp thường là:

~~~cmd
for %I in (one two three) do echo %I
~~~

Nếu chép nguyên <code>%%I</code> từ file batch vào command prompt và gặp lỗi, đây là **khác ngữ cảnh parser**, không phải delayed expansion bị tắt.

### 14.2. Argument chứa ! cũng cần cảnh giác

Một batch chạy với delayed expansion bật và dùng trực tiếp text từ <code>%1</code> hoặc <code>%%I</code> trong một dòng command có thể làm dữ liệu chứa <code>!</code> bị biến đổi ở những giai đoạn parse tiếp theo.

Hãy kiểm soát:

1. Dữ liệu nào là **literal/argument**, dữ liệu nào là **code**.
2. Đoạn nào delayed expansion đang bật.
3. Có phải text đầu vào được đưa vào câu lệnh CMD qua một lần mở rộng sớm không.
4. Có command chaining/parentheses/metacharacter làm parser thay cấu trúc không.

Không đưa argument chưa tin cậy vào <code>call</code>, <code>cmd /c</code> hay một dòng script tạo động rồi chỉ dựa vào quote để tin rằng không thể injection.

### 14.3. %~dp0 có vai trò riêng

Một pattern thường gặp:

~~~bat
@echo off
echo Batch directory: %~dp0
~~~

<code>%~dp0</code> mở rộng phần drive và path của tham số batch <code>%0</code> theo quy tắc modifier của CMD. Nó **không phải** một environment variable <code>~dp0</code> có thể đọc bằng <code>!~dp0!</code>.

Khi dùng làm đường dẫn tới file cùng thư mục, thường cần quote:

~~~bat
if exist "%~dp0config.ini" (
    echo Found config
)
~~~

Nếu path/script location không tin cậy hoặc cần so khớp symbolic links/junctions, cần các bước kiểm soát bổ sung; biến đổi đường dẫn không tự chứng minh file an toàn.

## 15. CALL và mở rộng nhiều lượt: vì sao mẹo %%VAR%% có giới hạn?

Trong CMD, <code>CALL</code> có thể gây ra **một lượt phân tích/mở rộng bổ sung** cho một số mẫu command, nên có các batch cũ dùng mẹo thay delayed expansion bằng <code>CALL</code>.

Ví dụ minh họa trên biến **có giá trị đơn giản, do script kiểm soát**:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "word=old"

(
    set "word=new"
    call echo %%word%%
)

endlocal
~~~

Trong một số hành vi parser CMD tương ứng, <code>call echo %%word%%</code> sẽ giúp lấy giá trị được đánh giá ở lượt xử lý sau thay vì dùng <code>%word%</code> đã đóng băng trước khối. Nhưng đây là một **thủ thuật phụ thuộc nhiều pha parse**, không phải sự thay thế nên ưu tiên cho <code>!word!</code> trong mọi trường hợp.

### 15.1. Vì sao CALL thường nguy hiểm với dữ liệu phức tạp?

- Một lượt parse khác có thể **mở rộng thêm biến hoặc diễn giải metacharacters**.
- Ký tự <code>^</code>, <code>%</code>, <code>&</code>, dấu ngoặc và quote cần số lần escape khác nhau.
- Lời gọi <code>call</code> trong vòng lặp lớn có thêm overhead so với expansion thông thường.
- Khi input do người dùng kiểm soát, một command được dựng bằng <code>call</code> có thể vô tình trở thành **đường chèn lệnh**.
- Một số mẫu hoạt động ở batch nhưng khác khi gõ trực tiếp tại prompt.

Trong code mới, với biến môi trường số/chuỗi **đã được quản lý**, ưu tiên <code>setlocal EnableDelayedExpansion</code> kết hợp <code>!VAR!</code>. Với dữ liệu cần bảo toàn literal <code>!</code> và nhiều ký tự đặc biệt, ưu tiên parser/logic rõ hơn thay vì tăng số lượt <code>CALL</code> để giải quyết.

### 15.2. CALL :label và thay đổi tham số subroutine

Batch subroutine có thể được gọi qua:

~~~bat
@echo off
setlocal
call :SayHello "Lan"
exit /b

:SayHello
echo Hello %~1
exit /b
~~~

Tại subroutine, <code>%1</code>/<code>%~1</code> gắn với arguments **của subroutine**. Chúng vẫn không phải <code>!1!</code>. Một subroutine được gọi trong vòng lặp sẽ có thêm ngữ nghĩa parse riêng: đừng dựa vào biến đọc qua <code>%VAR%</code> trong một block gọi subroutine để lấy kết quả mới **trong chính block đó**, trừ khi bạn đã kiểm soát thời điểm expansion.

### 15.3. Tránh dùng CALL làm parser dữ liệu không tin cậy

Không dùng <code>call echo %%untrusted%%</code>, <code>call set ...</code> hoặc <code>call %userInput%</code> như cách “escape” dữ liệu bất kỳ. Một khi parser được chạy thêm lượt, ý nghĩa ký tự đầu vào có thể thay đổi. Với logic cần nhận dữ liệu người dùng, hãy giới hạn input theo định dạng rồi xử lý dữ liệu bằng API/parser phù hợp.

## 16. Escaping: %, !, ^, &, |, >, < và dấu ngoặc

Trong CMD có nhiều ký tự làm thay đổi ý nghĩa của command line:

| Ký tự | Vai trò nổi bật | Nguy cơ khi không kiểm soát |
| --- | --- | --- |
| <code>%</code> | Percent expansion, batch params, FOR variables | Dữ liệu có thể bị thay trước lúc chạy |
| <code>!</code> | Delayed expansion khi bật | Dữ liệu có dấu ! có thể bị thay/mất |
| <code>^</code> | Escape character trong nhiều ngữ cảnh CMD | Mỗi lượt parse có thể cần escape khác nhau |
| <code>&</code> | Chaining command | Tách command nếu xuất hiện ở vị trí cú pháp |
| <code>|</code> | Pipe | Đổi cấu trúc process/luồng dữ liệu |
| <code>></code>, <code><</code> | Redirection | Có thể ghi/đọc file ngoài dự kiến |
| <code>(</code>, <code>)</code> | Grouping/block syntax | Có thể làm sai cấu trúc khối |
| <code>"</code> | Quoting (phụ thuộc lệnh/pha parser) | Có thể đóng/mở phần quote không như mong đợi |

### 16.1. Hai tình huống khác nhau cần hai cách xử lý khác nhau

**Tình huống A:** source batch chứa một literal dấu <code>!</code> do tác giả viết. Nếu delayed expansion bật, nó có thể bị parser xử lý; bạn có thể chọn **tắt delayed expansion** ở đoạn cần chứa literal thay vì cố đặt nhiều escape char qua các tầng.

**Tình huống B:** một biến đã lưu giá trị chứa <code>!</code>, và lệnh dùng <code>!var!</code> để mở rộng biến đó. Tùy pha parser, dấu <code>!</code> đến từ giá trị **đã được mở rộng** có thể được bảo toàn khác với dấu <code>!</code> xuất hiện trực tiếp trong source code.

Không gộp A và B thành câu “CMD luôn xóa mọi dấu chấm than”.

### 16.2. Escape qua một tầng chưa chắc đúng qua hai tầng

~~~text
PowerShell caller
    -> cmd.exe /c "..."
         -> batch file
              -> call :subroutine
                   -> for /F ('another command')
~~~

Trong hệ thống có nhiều lớp parser, một dấu <code>^</code> hoặc <code>%</code> có thể được xử lý nhiều lần. Mã được escape đúng ở tầng caller không tự an toàn ở tầng batch con.

**Nguyên tắc:** giữ executable và arguments **tách biệt**, tránh dựng một chuỗi command rồi cho CMD phân tích lại. Khi dữ liệu thực sự tùy ý (đặc biệt nội dung từ user/network), cân nhắc chuyển phần đọc/parse sang PowerShell hoặc runtime có API xử lý chuỗi/argv đáng tin cậy hơn.

### 16.3. echo( giúp hiển thị chuỗi rỗng, nhưng không giải quyết mọi vấn đề

~~~bat
echo(!message!
~~~

Mẫu <code>echo(</code> thường tránh một số vấn đề của <code>echo %var%</code> khi biến rỗng (có thể in trạng thái ECHO thay vì một dòng trống). Nhưng nó **không** làm an toàn dữ liệu tùy ý trước mọi metacharacters, nhiều lượt parser hoặc redirection.

Không xem một mẹo hiển thị text là cơ chế chuẩn hóa shell command.

## 17. Pipes và command group: đừng trông đợi biến được chia sẻ qua các chặng

Trong CMD, pipe truyền **byte stream** giữa commands. Tùy cấu trúc lệnh, các chặng của pipeline có thể được thực thi trong những command processor/process contexts riêng; **không có hợp đồng rằng biến môi trường được đặt ở chặng trái sẽ xuất hiện ở chặng phải hoặc chảy ngược về CMD parent**.

Một ví dụ về kỳ vọng sai:

~~~bat
@echo off
setlocal

(
    set "outcome=ready"
    echo result
) | findstr "result"

echo Outcome after pipe: %outcome%
endlocal
~~~

Ngay cả khi <code>findstr</code> in <code>result</code>, không có lý do để tin biến <code>outcome</code> do chặng trái đặt đã sửa environment của CMD đang thực thi dòng <code>echo</code> cuối. Các chặng pipe có thể chạy trong child contexts và chỉ giao tiếp bằng **stdout/stdin bytes**.

### 17.1. So với Bash và PowerShell

- **Bash/Unix:** các chặng pipeline thường là các process/subshell contexts; việc sửa biến trong một chặng không mặc nhiên sửa parent shell.
- **CMD:** pipe cũng không tạo một environment dùng chung cho mọi command group.
- **PowerShell:** pipeline của cmdlets thường truyền **objects trong cùng pipeline execution**; nhưng jobs/runspaces/remoting và native commands có boundaries riêng. Không suy rằng object pipeline khiến tất cả process chia sẻ environment.

Bài này không yêu cầu viết giải pháp IPC hay pipe orchestration; điểm cần nắm là **environment state** và **data stream** thuộc hai tầng khác nhau.

### 17.2. Khi cần truyền giá trị giữa hai command

Hãy chọn giao thức có chủ đích:

- Truyền kết quả dưới dạng **stdout** cho chặng tiếp theo đọc.
- Ghi output file tạm theo đường dẫn được quản lý, có cleanup và quyền phù hợp.
- Dùng arguments/config file/IPC nếu chương trình hỗ trợ.
- Nếu chỉ cần cập nhật biến trong cùng CMD batch, tránh đưa đoạn cập nhật vào một chặng pipeline.

Không dùng “mẹo lệnh trong pipe thay đổi biến parent” như nền tảng cho automation quan trọng.

## 18. COMMAND EXTENSIONS, DELAYED EXPANSION và phiên CMD được gọi

Delayed expansion không phải thiết lập duy nhất của CMD. Một số cú pháp/lệnh còn chịu ảnh hưởng của **command extensions**.

### 18.1. setlocal EnableExtensions EnableDelayedExpansion

Trong batch:

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem Code su dung IF/FOR /L, delayed expansion va cac features phu hop.

endlocal
~~~

Đây là cách tự khai báo dependency với command processor khi job cần các tính năng đó. Không có nghĩa mọi tính năng CMD đều luôn có mặt hoặc mọi behavior đều bất biến giữa Windows versions.

### 18.2. cmd.exe /V:ON và /E:ON ở launcher

Trong một launcher điều phối CMD, bạn có thể thấy các tùy chọn:

~~~cmd
cmd.exe /D /E:ON /V:ON /C "echo Ready"
~~~

Ở mức thực hành:

- <code>/V:ON</code> yêu cầu bật delayed expansion.
- <code>/E:ON</code> yêu cầu bật command extensions.
- <code>/D</code> tắt việc thực thi AutoRun commands từ Registry khi khởi động CMD (nếu áp dụng).
- <code>/C</code> thực hiện chuỗi command rồi thoát; <code>/K</code> giữ phiên sau khi chạy command.

Với automation cần tái lập, cân nhắc dùng <code>/D</code> khi tạo CMD con để tránh AutoRun side effects. Nhưng điều đó không thay thế các cơ chế bảo mật khác, và **không tự vô hiệu hóa mọi startup behavior của các chương trình khác**.

### 18.3. Không nhầm cờ /V:ON với scope cho mọi process

<code>/V:ON</code> bật cách mở rộng <code>!</code> trong **command processor được gọi**. Một process Python/Java/PowerShell được CMD khởi chạy **không** bắt đầu tự mở rộng <code>!VAR!</code> như parser CMD; ký tự đó trong text của native argument vẫn là dữ liệu theo parser/runtime riêng của chương trình nhận.

### 18.4. Nếu lệnh chạy khác giữa CMD tương tác và file batch

Hãy kiểm tra:

1. Đang gõ trực tiếp hay ở file <code>.bat</code>/<code>.cmd</code>?
2. Cú pháp FOR là <code>%I</code> hay <code>%%I</code>?
3. Delayed expansion đã bật thật chưa?
4. Command extensions có phù hợp không?
5. Lệnh có ở trong khối <code>(...)</code> mà CMD đọc một lần không?
6. Có thêm lượt parse qua <code>cmd /c</code>, <code>CALL</code> hay <code>FOR /F</code> không?
7. Có profile/AutoRun/launcher environment khác hoặc một process con mới không?
8. Có phải dữ liệu chứa <code>!</code>, <code>%</code>, <code>^</code>, dấu quote hoặc Unicode đặc biệt?

Đừng đổi nhiều biến cùng lúc trong khi debug. Hãy tạo **một batch tối thiểu**, giữ nguyên encoding và cách gọi command thực tế, rồi mở rộng từng bước.
## 19. Bảng chẩn đoán: triệu chứng nào nói lên điều gì?

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/giải pháp phù hợp |
| --- | --- | --- |
| <code>echo %count%</code> trong FOR luôn in 0 | Percent expansion khi parse toàn block | Bật delayed expansion và đọc <code>!count!</code> |
| <code>echo %count%</code> sau FOR in đúng | Lệnh sau khối được parse về sau | Đây không chứng minh biến trong khối chưa được cập nhật |
| <code>!count!</code> in nguyên chữ | Delayed expansion đang tắt | Xem <code>setlocal EnableDelayedExpansion</code> hoặc <code>cmd /V:ON</code> |
| <code>!NAME!</code> thành rỗng | Biến chưa tồn tại/giá trị rỗng, hoặc parser đã xử lý | Kiểm tra gán biến và trạng thái delayed expansion |
| Dòng file chứa <code>!</code> bị mất ký tự | FOR-variable content đi qua delayed expansion | Nhận dữ liệu khi delayed tắt, chỉ bật cục bộ khi cần |
| <code>%%I</code> báo lỗi ở CMD prompt | Dùng cú pháp batch tại prompt tương tác | Dùng <code>%I</code> ở prompt, <code>%%I</code> trong batch |
| <code>%I</code> không chạy như mong đợi trong file .bat | Dùng cú pháp prompt ở batch | Dùng <code>%%I</code> |
| <code>%1</code> có giá trị nhưng <code>!1!</code> rỗng | Batch parameter khác env variable | Dùng đúng cú pháp <code>%1</code>, <code>%~1</code> |
| Biến được gán trong IF nhưng so sánh vẫn dùng giá trị cũ | Percent expansion trước khi chạy nhánh | So sánh qua <code>!var!</code> nếu phải đọc giá trị mới |
| <code>if errorlevel 1</code> nhận cả code 7 | IF ERRORLEVEL là phép so sánh ngưỡng | Capture code nếu cần so bằng |
| <code>%ERRORLEVEL%</code> trong khối không phản ánh lệnh vừa chạy | Đã được thay trước khi lệnh lỗi chạy | Chụp <code>!ERRORLEVEL!</code> ngay sau lệnh |
| ERRORLEVEL đổi sau <code>setlocal</code> | setlocal có thể tự đặt status | Chụp status trước setlocal và các lệnh khác |
| <code>CALL</code> làm mất dấu mũ/phần trăm | Extra parsing/expansion | Tránh CALL để xử lý dữ liệu tùy ý |
| Escape đúng trong batch nhưng sai khi qua <code>cmd /c</code> | Có thêm một tầng parser | Vẽ lại luồng parser; giảm nesting |
| <code>setlocal</code> xong script cha không thấy biến | Environment local đã được khôi phục | Truyền output hoặc API rõ; không mặc định local leak |
| Biến trong vế trái pipe không có ở vế phải | Pipe truyền byte, process contexts độc lập | Truyền output/IPC, không dựa environment |
| Dữ liệu có <code>&</code> biến thành nhiều lệnh | Metacharacter bị parser diễn giải | Không dựng command từ text chưa tin; quote/validate đúng ngữ cảnh |
| <code>echo %var%</code> không in dòng rỗng như mong muốn | Echo có cú pháp điều khiển trạng thái | Dùng <code>echo(</code> cho ca hiển thị phù hợp |
| Delayed được bật ở parent nhưng script con khác hành vi | Process/cmd instance hoặc <code>setlocal</code> khác | Chọn mode rõ trong từng batch entrypoint |
| Batch chạy trong PowerShell bị lỗi quote | Hai shell dùng parser khác | Truyền arguments rõ, xác định nơi CMD parse |
| FOR/F mất dòng rỗng hoặc dòng <code>;</code> | Quy tắc của FOR/F, không chỉ delayed | Dùng reader khác nếu cần bảo toàn text |
| Lệnh PowerShell trong FOR/F làm sai Unicode | Output encoding/code page và parser FOR/F | Dùng pipeline công cụ có encoding rõ ràng |
| Dữ liệu chứa ngoặc gây lỗi cấu trúc | Text bị đưa lại vào cú pháp compound command | Giảm reparsing, không chèn raw text vào source |
| Batch trả 0 dù một lệnh đã lỗi | Mã thoát không được lưu/trả về | Capture status và <code>exit /b</code> theo contract |

### 19.1. Cách điều tra có hệ thống

1. **Xác định file được chạy ở CMD hay Bash/PowerShell.** Lệnh <code>%VAR%</code> có thể là literal hoặc syntax khác khi đứng ở shell khác.
2. **Xác định context:** file <code>.bat/.cmd</code>, command prompt trực tiếp hay chuỗi được truyền vào <code>cmd /c</code>?
3. **Khoanh khối lệnh CMD đang đọc:** dấu <code>( ... )</code> của IF/FOR/group, và những phần lệnh nối bằng <code>&</code>.
4. **Ghi rõ nguồn mỗi giá trị:** environment variable, FOR parameter hay batch argument?
5. **Xác định giai đoạn cần đọc:** trước block, sau một lệnh gán trong block hay sau một vòng lặp?
6. **Kiểm tra delayed expansion:** đang bật/tắt tại dòng có <code>!VAR!</code>?
7. **Kiểm tra dữ liệu đầu vào:** có <code>!</code>, <code>%</code>, <code>^</code>, quotes, metacharacters hay Unicode không?
8. **Xem có lượt parser bổ sung:** <code>CALL</code>, <code>cmd /c</code>, <code>FOR /F ('command')</code>, pipeline?
9. **Quan sát status:** capture <code>ERRORLEVEL</code> ngay sau lệnh cần biết, kiểm tra <code>IF ERRORLEVEL</code> theo ngưỡng.
10. **Giảm xuống một script thử nghiệm nhỏ**, không có network, không sửa PATH Machine/User, không xóa file quan trọng.
11. **Sửa một yếu tố mỗi lần** và so sánh output; tránh bật delayed trên toàn file chỉ vì một biến đếm.
12. **Nếu dữ liệu có định dạng phức tạp**, cân nhắc API/parser khác thay vì thêm lớp escaping cho CMD.

## 20. Các thí nghiệm nhỏ tự kiểm tra cú pháp

Những thí nghiệm sau dùng <code>setlocal</code> và các biến do bài học tạo. Khi thực hành, nên lưu thành những file <code>.cmd</code> riêng trong **thư mục thử nghiệm của bạn**, không chỉnh Registry/PATH và không sử dụng dữ liệu nhạy cảm.

### 20.1. Thí nghiệm A: khối đơn và percent expansion

~~~bat
@echo off
setlocal
set "value=A"

(
    echo Before=%value%
    set "value=B"
    echo After=%value%
)

echo Outside=%value%
endlocal
~~~

**Dự kiến:** <code>Before=A</code>, <code>After=A</code>, <code>Outside=B</code>. Nếu bạn nhận điều khác, hãy kiểm tra đang chạy đúng file, không phải copy từng dòng sang CMD prompt.

### 20.2. Thí nghiệm B: cùng khối với delayed expansion

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "value=A"

(
    echo Before=!value!
    set "value=B"
    echo After=!value!
)

echo Outside=!value!
endlocal
~~~

**Dự kiến:** <code>Before=A</code>, <code>After=B</code>, <code>Outside=B</code>. Đây là sửa đúng nguyên nhân gốc, không phải vì percent expansion ngừng hoạt động hoàn toàn.

### 20.3. Thí nghiệm C: đọc một ký tự ! trong giá trị

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "message=Ready!Go"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

endlocal
~~~

**Dự kiến:** <code>Ready!Go</code> ở trường hợp đơn giản này. Mục tiêu là **phân biệt literal ! trong giá trị** với cú pháp <code>!variable!</code> do parser thấy trong câu lệnh.

### 20.4. Thí nghiệm D: code khác nhau trong FOR variable và environment variable

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "I=environment"

for %%I in (one two) do (
    echo FOR=%%I, ENV=!I!
)

endlocal
~~~

**Dự kiến:**

~~~text
FOR=one, ENV=environment
FOR=two, ENV=environment
~~~

<code>%%I</code> thuộc FOR; <code>!I!</code> thuộc environment và tình cờ có tên trùng chữ cái. Không có quan hệ đồng bộ giữa chúng.

### 20.5. Thí nghiệm E: RETURN CODE đọc ở đúng chỗ

~~~bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd.exe /d /c exit /b 5
    set "saved_rc=!ERRORLEVEL!"
    echo Captured status=!saved_rc!
)
endlocal
~~~

**Dự kiến:** <code>Captured status=5</code> khi command chạy như thiết kế. Với code có side effects, không đặt thêm <code>setlocal</code> hay lệnh khác trước khi capture status.

### 20.6. Thí nghiệm F: giá trị không rò ra khỏi setlocal

~~~bat
@echo off
set "choice=outer"
setlocal
set "choice=inner"
echo Inner=%choice%
endlocal
echo Outer=%choice%
~~~

**Dự kiến:** <code>Inner=inner</code>, <code>Outer=outer</code>. Đây là environment localization của CMD, không phải thay đổi bền vững.

### 20.7. Thí nghiệm G: FOR/F dùng file text

Chuẩn bị file <code>sample.txt</code> **không chứa dữ liệu riêng tư**, với vài dòng văn bản. Dùng:

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    set "line=%%L"
    setlocal EnableDelayedExpansion
    echo(!line!
    endlocal
)

endlocal
~~~

Quan sát dòng nào xuất hiện và dòng nào bị bỏ qua. Bài tập này không tuyên bố rằng <code>FOR /F</code> lưu nguyên mọi dòng byte; hãy thử thêm dòng trống hoặc dòng bắt đầu <code>;</code> để thấy **parser-specific limitations**.

### 20.8. Thí nghiệm H: %% ở file và % ở prompt

Trong một file batch:

~~~bat
@echo off
for %%X in (A B) do echo %%X
~~~

Tại CMD prompt:

~~~cmd
for %X in (A B) do echo %X
~~~

So sánh cú pháp. Không giải thích khác biệt này bằng việc delayed expansion bật hay tắt; nó liên quan **hai chế độ đọc FOR syntax**.

## 21. Bài tập tự kiểm tra và đáp án định hướng

### Bài 1. Tại sao đếm ba lượt mà luôn in 0?

~~~bat
set "count=0"
for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo %count%
)
~~~

**Đáp án:** <code>%count%</code> thường đã được thay trước khi khối FOR chạy. Bật delayed và dùng <code>!count!</code> để đọc giá trị mỗi lượt.

### Bài 2. Kết quả của khối IF?

~~~bat
set "mode=off"
if "x"=="x" (
    set "mode=on"
    echo %mode%
)
echo %mode%
~~~

**Đáp án:** trong IF thường in <code>off</code>; ngoài IF in <code>on</code>. Phép gán vẫn có hiệu lực; khác thời điểm parser đọc biến.

### Bài 3. Dấu ! có tự kích hoạt delayed expansion không?

**Câu hỏi:** chỉ viết <code>echo !name!</code> có đủ để CMD hiểu biến không?

**Đáp án:** không. Cần bật delayed expansion qua <code>setlocal EnableDelayedExpansion</code> hoặc cơ chế launcher hỗ trợ như <code>cmd /V:ON</code>.

### Bài 4. FOR variable và environment variable

~~~bat
set "X=abc"
for %%X in (1 2) do echo %%X !X!
~~~

Giả sử delayed expansion bật. **Đáp án:** <code>%%X</code> thay thành <code>1</code>, <code>2</code> theo FOR; <code>!X!</code> đọc environment variable <code>X=abc</code>, không phải FOR parameter.

### Bài 5. Lệnh nào an toàn hơn cho giá trị chứa !?

**Câu hỏi:** tại sao đoạn nhận dữ liệu từ <code>FOR /F</code> đôi khi nên tắt delayed expansion lúc gán <code>%%L</code>?

**Đáp án:** vì dấu <code>!</code> trong dữ liệu được chèn vào command có thể bị parser delayed expansion diễn giải, khiến dữ liệu bị thay/mất. Tắt lúc nhận và bật cục bộ lúc đọc giúp giảm rủi ro nhưng không thay thế parser lossless cho mọi dữ liệu.

### Bài 6. %1 có thể đổi thành !1! không?

**Đáp án:** không. <code>%1</code> là batch argument, còn <code>!1!</code> (nếu delayed bật) được xem như một environment variable có tên <code>1</code> theo quy tắc riêng, không phải argument thứ nhất.

### Bài 7. Khác biệt giữa %I và %%I?

**Đáp án:** ở CMD prompt dùng <code>%I</code>, trong file batch dùng <code>%%I</code> cho FOR replaceable parameter; không phải lỗi escape của delayed expansion.

### Bài 8. IF ERRORLEVEL 2 có nghĩa bằng 2?

**Đáp án:** không. <code>if errorlevel 2</code> kiểm tra ERRORLEVEL **lớn hơn hoặc bằng 2**. Nếu cần bằng đúng 2, chụp giá trị rồi so sánh có chủ đích.

### Bài 9. Vì sao !ERRORLEVEL! thường phù hợp hơn %ERRORLEVEL% trong khối?

**Đáp án:** <code>!ERRORLEVEL!</code> được mở rộng ở giai đoạn muộn hơn, nên có thể thấy status của lệnh vừa thực thi trong khối, còn <code>%ERRORLEVEL%</code> có thể đã được thay trước đó. Cần tránh biến môi trường thật trùng tên <code>ERRORLEVEL</code> và chụp ngay sau lệnh.

### Bài 10. setlocal/endlocal có cập nhật Registry PATH không?

**Đáp án:** không. <code>setlocal/endlocal</code> giới hạn biến trong batch environment, không tự ghi cấu hình User/Machine bền vững.

### Bài 11. Dùng CALL để tránh delayed có luôn tốt?

**Đáp án:** không. <code>CALL</code> có thể tạo lượt expansion bổ sung, làm quoting/escaping và an toàn dữ liệu phức tạp hơn. Với code mới, ưu tiên delayed phù hợp và tránh lặp parser đối với input tùy ý.

### Bài 12. Vì sao <code>endlocal & set "x=%x%"</code> có thể mang giá trị ra ngoài?

**Đáp án:** CMD có thể percent-expand giá trị inner ở lúc parse câu lệnh đó, rồi thực thi <code>endlocal</code> và sau đó <code>set</code> bằng chuỗi đã được mở rộng. Mẫu chỉ nên dùng với dữ liệu được kiểm soát, không phải một giao thức an toàn cho mọi input.

### Bài 13. FOR /F có giữ mọi dòng trống không?

**Đáp án:** không. <code>FOR /F</code> là parser text có quy tắc bỏ dòng rỗng và xử lý <code>eol</code>/tokens/delimiters; không nên dùng để bảo toàn byte-for-byte.

### Bài 14. Substring trong block

~~~bat
set "v=ABCDE"
(
    set "v=VWXYZ"
    echo %v:~0,2%
    echo !v:~0,2!
)
~~~

Giả sử delayed bật. **Đáp án:** dòng percent có thể là <code>AB</code> từ giá trị trước khối; dòng delayed là <code>VW</code> sau khi gán trong khối.

### Bài 15. Pipe có truyền biến môi trường giữa hai vế?

**Đáp án:** không có bảo đảm. Pipe vận chuyển byte trên stream, còn process environments được sao chép/quản lý riêng. Muốn truyền data, dùng stdout/stdin, file hoặc IPC.

### Bài 16. Khi chạy từ PowerShell, ai mở rộng %PATH%?

~~~powershell
cmd.exe /d /c 'echo %PATH%'
~~~

**Đáp án:** PowerShell truyền chuỗi argument; CMD process nhận nó sẽ diễn giải <code>%PATH%</code> theo cú pháp CMD. Không nhầm với <code>$env:PATH</code> của PowerShell.

### Bài 17. Một dòng text có & có được tự động an toàn khi echo không?

**Đáp án:** không nên khẳng định vậy với input chưa tin. Nếu được chèn vào source qua nhiều lượt parsing, <code>&</code> có thể mang nghĩa phân tách lệnh. Dùng dữ liệu theo giao thức rõ, hạn chế tạo command string mới.

### Bài 18. Delayed expansion cần bật toàn bộ script?

**Đáp án:** không. Nếu phần lớn script đọc dữ liệu có dấu <code>!</code>, có thể hợp lý hơn khi delayed tắt mặc định và chỉ bật ở những đoạn thật cần đọc biến mới trong cùng block.

### Bài 19. ERRORLEVEL có phải tên biến nghiệp vụ nên đặt?

**Đáp án:** không. Đây là một tên có ý nghĩa đặc biệt trong CMD; tự đặt environment variable trùng tên có thể che khuất cơ chế mở rộng status. Chọn tên như <code>rc</code>, <code>tool_status</code> cho mã thoát đã chụp.

### Bài 20. Khi nào nên chuyển khỏi batch?

**Đáp án:** nếu công việc phải xử lý JSON/CSV nhiều dòng, Unicode phức tạp, dữ liệu người dùng chưa tin, escaping qua nhiều parser hoặc logic song song, PowerShell hay một runtime có parser/API rõ ràng thường phù hợp hơn việc tiếp tục ghép <code>CALL</code> và ký tự escape trong CMD.
## 22. Tình huống tổng hợp: một batch kiểm tra trạng thái nhiều bước

Một công cụ kiểm tra hệ thống đơn giản muốn:

- Duyệt một danh sách kết quả do script cung cấp.
- Đếm số bước gặp trạng thái lỗi.
- In số lỗi mới ngay sau mỗi lần cập nhật.
- Trả **mã thoát khác 0** nếu có lỗi.
- Không thay environment của CMD caller và không đụng PATH/Registry.
- Không phải xử lý dữ liệu tùy ý từ bên ngoài trong ví dụ ban đầu.

### 22.1. Phiên bản có lỗi percent expansion

~~~bat
@echo off
setlocal EnableExtensions
set "failures=0"

for %%S in (OK FAIL OK FAIL) do (
    if /I "%%S"=="FAIL" (
        set /a failures+=1 >nul
    )
    echo Status=%%S, failures=%failures%
)

echo Overall failures=%failures%
endlocal
~~~

Dòng <code>Overall failures</code> sau loop có thể in giá trị đúng <code>2</code>, nhưng các dòng trong loop thường in <code>failures=0</code> dù <code>set /a</code> vẫn cập nhật biến.

Đừng sửa bằng cách đưa dòng <code>set /a</code> ra ngoài FOR nếu nghiệp vụ cần **đếm đúng từng lượt**. Lỗi nằm ở thời điểm mở rộng của <code>%failures%</code> trong compound command.

### 22.2. Phiên bản dùng delayed expansion đúng chỗ

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "failures=0"

for %%S in (OK FAIL OK FAIL) do (
    if /I "%%S"=="FAIL" (
        set /a failures+=1 >nul
    )

    echo Status=%%S, failures=!failures!
)

echo Overall failures=!failures!

if !failures! GTR 0 (
    echo [ERROR] One or more checks failed 1>&2
    exit /b 2
)

echo [OK] All checks passed
exit /b 0
~~~

Trong danh sách minh họa, số lỗi tích lũy lần lượt là <code>0</code>, <code>1</code>, <code>1</code>, <code>2</code>. Batch kết thúc bằng <code>exit /b 2</code> khi có lỗi; trường hợp không lỗi có thể trả <code>0</code> bằng <code>exit /b 0</code>.

**Giới hạn của ví dụ:** <code>OK</code> và <code>FAIL</code> là dữ liệu do tác giả script kiểm soát. Đừng thay danh sách đó bằng những chuỗi lấy từ network/user mà không kiểm soát parser/quoting. Nếu trạng thái được lấy từ external executable, cần **chụp exit code ngay sau mỗi lời gọi**, rồi cập nhật bộ đếm theo đúng hợp đồng tool.

### 22.3. Nếu dữ liệu đến từ FOR /F thì phải điều chỉnh gì?

Với danh sách hardcoded, delayed expansion toàn khối tương đối dễ hiểu. Nhưng nếu <code>%%S</code> chứa text từ file và có dấu <code>!</code>, cách bật delayed expansion suốt FOR có thể khiến dữ liệu bị hỏng.

Khi cần xử lý dữ liệu text:

1. Tách **đọc raw data** khỏi **tính toán trạng thái**.
2. Cân nhắc tắt delayed expansion lúc đưa <code>FOR /F</code> item vào biến môi trường.
3. Bật delayed expansion cục bộ để đọc biến đã lưu và cập nhật bộ đếm.
4. Hạn chế <code>CALL</code> hoặc <code>cmd /c</code> lồng thêm parser.
5. Kiểm tra các trường hợp đặc biệt như <code>!</code>, dấu quote, dấu ngoặc, dòng rỗng, code page.
6. Nếu cần bảo toàn đầu vào phức tạp, chuyển phần parsing sang công cụ thích hợp hơn.

### 22.4. Trả mã lỗi khác 0 có ý nghĩa gì?

Trong automation, output “đã phát hiện 2 lỗi” chưa đủ. Scheduler, CI runner hoặc script cha thường cần biết **trạng thái thành công/thất bại** qua exit code.

- <code>exit /b 0</code> thường được hiểu là thành công.
- <code>exit /b N</code> với <code>N</code> khác 0 có thể báo lỗi theo hợp đồng được định nghĩa.
- Một lệnh <code>echo</code> cuối cùng không tự truyền đúng mã lỗi nghiệp vụ.
- Mã thoát của external command nên được capture ngay; đừng để <code>setlocal</code>, parser trick hoặc bước logging che kết quả.

**Không đưa mã lỗi tùy ý vào bảng phân loại nếu chưa biết hợp đồng của tool.** Một chương trình có thể dùng các mã khác nhau cho “không tìm thấy kết quả”, “không có dữ liệu”, “lỗi hệ thống”; automation cần phân biệt theo tài liệu của nó.

## 23. Ma trận chọn cách mở rộng và kiến trúc script

| Tình huống | Hướng tiếp cận thường nên dùng | Vì sao |
| --- | --- | --- |
| Đọc một biến đã được chuẩn bị trước, ngoài khối | <code>%VAR%</code> | Đơn giản, dễ đọc |
| Đọc một biến cố định trong khối mà không sửa nó | <code>%VAR%</code> có thể đủ | Giá trị từ lúc parse đúng nhu cầu |
| Tăng bộ đếm trong thân FOR rồi in từng lượt | <code>setlocal EnableDelayedExpansion</code> + <code>!VAR!</code> | Đọc giá trị cập nhật theo lượt |
| Gán biến trong IF rồi dùng ngay trong cùng khối | <code>!VAR!</code> nếu delayed bật | Tránh giá trị parse-time cũ |
| Lấy FOR parameter trong file batch | <code>%%I</code> | Không phải env var |
| Lấy FOR parameter ở CMD prompt | <code>%I</code> | Khác batch source |
| Lấy argument thứ nhất của batch | <code>%1</code>/<code>%~1</code> | Không thay bằng <code>!1!</code> |
| Đọc một file text có dấu ! | Tắt delayed khi nhận item, bật cục bộ nếu cần | Tránh pha parse làm mất dữ liệu |
| Dữ liệu phải giữ nguyên mọi dòng, Unicode, quotes | Reader/parser chuyên dụng | FOR/F không lossless |
| Lấy giá trị mới sau một khối đã kết thúc | Có thể dùng <code>%VAR%</code> ở lệnh riêng sau khối | Lệnh được parse lại sau khi khối chạy |
| Cần so status của lệnh vừa chạy trong khối | <code>!ERRORLEVEL!</code> được capture ngay hoặc <code>if errorlevel N</code> | Tránh %ERRORLEVEL% stale |
| Cần so status bằng đúng một giá trị | Capture status và so bằng | IF ERRORLEVEL là kiểm tra ngưỡng |
| Chỉ muốn cô lập môi trường batch | <code>setlocal/endlocal</code> | Tránh rò thay đổi ra caller |
| Muốn trả một kết quả ra khỏi setlocal | Giao thức output rõ; mẹo <code>endlocal & set</code> chỉ khi value đơn giản | Tránh reparsing dữ liệu tùy ý |
| Có nhiều tầng <code>CALL/cmd /c</code> | Giảm nesting, tách arguments/code | Mỗi pha parser làm quoting khó |
| Truyền giá trị qua pipe | stdout/stdin hoặc IPC | Pipe không chia sẻ environment |
| Job có dữ liệu người dùng chưa tin | Không dựng command CMD từ dữ liệu; dùng parser/API thích hợp | Chống lỗi quoting/injection |
| Toolchain/đường dẫn có khoảng trắng | Quote path đúng ngữ cảnh, truyền executable/argv rõ | Không nhầm path với chuỗi lệnh |
| Logic automation phức tạp/đa nền tảng | Cân nhắc PowerShell hoặc runtime phù hợp | Dễ quản lý scope, data, errors hơn |

### 23.1. Một sơ đồ quyết định nhanh

~~~mermaid
flowchart TD
    A["Cần đọc một giá trị trong CMD?"] --> B{"Đó là loại giá trị nào?"}
    B -->|FOR parameter| C["%%I trong batch hoặc %I ở prompt"]
    B -->|Batch argument| D["%1, %*, %~modifier"]
    B -->|Environment variable| E{"Giá trị có đổi trong cùng khối?"}
    E -->|Không| F["%VAR% thường đủ"]
    E -->|Có| G{"Dữ liệu có ! hoặc ký tự không tin cậy?"}
    G -->|Không / đã kiểm soát| H["EnableDelayedExpansion + !VAR!"]
    G -->|Có| I["Tách đoạn đọc dữ liệu; xét parser an toàn hơn"]
    H --> J["Kiểm tra exit status và scope setlocal"]
    I --> J
~~~

Sơ đồ nhằm giúp chọn hướng ban đầu, không phải validator bảo mật cho mọi input. Trong batch có nhiều lượt parser hoặc cần bảo toàn dữ liệu nguyên bản, phải kiểm tra từng command cụ thể.

## 24. Checklist triển khai CMD batch với delayed expansion

- **Xác định nơi script chạy:** CMD prompt, file <code>.bat/.cmd</code>, từ PowerShell hay thông qua một launcher khác?
- **Phân biệt %VAR%, !VAR!, %%I, %1:** mỗi loại có ngữ nghĩa riêng.
- **Vẽ ranh giới khối ngoặc** trước khi kết luận biến không cập nhật.
- **Biết percent expansion có thể diễn ra khi parse khối**, không phải lúc echo chạy.
- **Biết delayed expansion là cơ chế đọc muộn**, thường dùng cú pháp <code>!VAR!</code>.
- **Bật delayed một cách tường minh trong batch** nếu thật sự cần: <code>setlocal EnableDelayedExpansion</code>.
- **Không mặc định bật delayed trên toàn file** nếu phải giữ literal <code>!</code> trong dữ liệu.
- **Dùng <code>set "VAR=value"</code> cho gán biến** để hạn chế khoảng trắng không mong muốn.
- **Ghi nhận giới hạn của dấu nháy trong CMD**, nhất là với quotes và metacharacters đến từ input.
- **Dùng %%I trong batch và %I tại prompt**; không nhầm FOR variables với env vars.
- **Dùng batch parameter đúng cú pháp**: <code>%1</code>, <code>%*</code>, <code>%~dp0</code>.
- **Trong FOR/F, kiểm soát thời điểm nhận dữ liệu** khi delayed expansion có thể làm mất dấu chấm than.
- **Biết FOR/F có thể bỏ dòng trống/comment**, tách tokens và có giới hạn encoding/length.
- **Tắt delayed trước khi đưa dữ liệu literal chứa ! vào parser**, chỉ bật cục bộ nếu phù hợp.
- **Kiểm tra nested blocks, command chaining và pipes** vì parse/child contexts có thể khác.
- **Không dùng CALL như sanitizer hoặc giải pháp mặc định**; nó có thể gây lượt expansion thêm.
- **Không ghép command chưa tin cậy bằng chuỗi**, nhất là có <code>&</code>, <code>|</code>, redirection, <code>^</code>.
- **Hiểu IF ERRORLEVEL N là ngưỡng >=N**, không phải bằng N.
- **Chụp ERRORLEVEL ngay sau command cần biết**, tránh lệnh khác làm đổi status.
- **Không tạo biến environment tên ERRORLEVEL để chứa mã nghiệp vụ**.
- **Trả mã thoát có chủ đích bằng <code>exit /b</code>** khi script/subroutine cần báo lỗi.
- **Giữ các thay đổi environment trong setlocal/endlocal** khi không muốn ảnh hưởng caller.
- **Không áp mẹo <code>endlocal & set</code> với dữ liệu tùy ý** chưa được kiểm soát.
- **Không nhầm scope CMD với Bash/PowerShell**, và không suy dữ liệu pipe là environment chung.
- **Kiểm thử trong một batch nhỏ có output dự kiến**, trước khi đưa vào CI/script có side effects.
- **Không sửa PATH User/Machine hay Registry để thử delayed expansion**; đó là vấn đề khác.
- **Kiểm tra command lookup, đường dẫn, quoting và status riêng** khi tích hợp native tools.
- **Ưu tiên công cụ xử lý dữ liệu chuyên dụng** nếu bài toán đòi Unicode/JSON/CSV/binary hoặc input chưa tin.
- **Không coi đã ghi Markdown là đã QA học thuật/publish**; nội dung còn cần quy trình kiểm tra chuyên môn riêng của nền tảng.

---

**Ghi nhớ:** Trong CMD, <code>%VAR%</code> có thể được thay bằng giá trị **từ khi CMD phân tích toàn khối lệnh**, khiến <code>echo</code> trong <code>IF/FOR</code> tiếp tục thấy giá trị cũ dù <code>set</code> hoặc <code>set /a</code> đã cập nhật environment. <code>setlocal EnableDelayedExpansion</code> cho phép dùng <code>!VAR!</code> để đọc **giá trị muộn hơn trong khi thực thi**, phù hợp với bộ đếm và trạng thái được thay đổi trong block. Nhưng delayed expansion không phải thuốc chữa mọi lỗi: dữ liệu chứa **dấu <code>!</code>** có thể hỏng khi đi qua những pha parse, còn <code>CALL</code>, pipe, dấu mũ, quote và ký tự điều khiển có thể làm tăng số lượt diễn giải. Hãy phân biệt **environment variables, FOR parameters, batch arguments và ERRORLEVEL**, chụp mã lỗi đúng thời điểm, giới hạn thay đổi bằng <code>setlocal/endlocal</code>, và chọn parser/runtime phù hợp khi dữ liệu trở nên phức tạp hoặc không đáng tin.