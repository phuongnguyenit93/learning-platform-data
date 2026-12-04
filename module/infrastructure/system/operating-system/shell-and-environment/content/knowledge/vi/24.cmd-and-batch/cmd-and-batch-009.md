# Ghép lệnh, chuyển hướng và pipeline trong CMD

## 1. Vì sao phải phân biệt ghép lệnh với pipeline?

Trong Windows Command Prompt (`cmd.exe`), một dòng có thể chứa nhiều lệnh, điều kiện thực thi, chuyển hướng luồng và đường ống dữ liệu:

```bat
echo First & echo Second
where cmd.exe >nul 2>&1 && echo Found CMD
echo alpha | findstr /C:"alpha"
```

Ba dòng trông tương tự nhưng diễn tả **ba cơ chế khác nhau**:

1. `&` nối hai lệnh để chạy tuần tự, **không quan tâm** lệnh trước thành công hay thất bại.
2. `&&` chỉ chạy vế phải nếu vế trái báo thành công theo trạng thái mà CMD đánh giá; `>nul 2>&1` giấu output của lệnh kiểm tra.
3. `|` nối **stdout** của lệnh bên trái với **stdin** của lệnh bên phải. Nó truyền dữ liệu chứ không phải điều kiện `if`.

Việc hiểu nhầm có thể khiến một script tiếp tục khi bước quan trọng đã thất bại, mất log lỗi, ghi đè file hoặc chạy sai lệnh khi đường dẫn có khoảng trắng hay ký tự `&`, `|`, `>`.

Đây là bài thuộc chương **CMD và batch** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, tập trung vào môi trường dòng lệnh, quoting, biến môi trường, luồng I/O, pipeline, mã thoát và viết script an toàn. Nội dung đặt trọng tâm vào **CMD trên Windows**; các ví dụ Bash và PowerShell chỉ để phân biệt cú pháp, không đánh đồng hành vi.

Sau bài học, bạn sẽ biết:

- Phân biệt `&`, `&&`, `||`, `|` và ngoặc `( ... )`.
- Chuyển hướng stdin/stdout/stderr bằng `<`, `>`, `>>`, `2>`, `2>&1` và hiểu **thứ tự redirection**.
- Đọc trạng thái `ERRORLEVEL` chính xác, kể cả bẫy expansion trong block.
- Dự đoán hành vi pipeline CMD khi một stage chạy trong ngữ cảnh CMD riêng và không chuyển ngược biến môi trường.
- Thiết kế batch có log riêng, exit code có ý nghĩa, giữ đường dẫn an toàn và không tự nuốt lỗi.
- Kiểm thử các trường hợp success, failure, EOF, nhiều dòng, file output, lệnh có dấu cách và pipeline lỗi.

## 2. Mô hình: parser CMD, tiến trình và ba luồng chuẩn

Một lệnh trong CMD được **parser của CMD** xử lý trước khi gọi builtin hay tạo chương trình ngoài. Các ký hiệu điều khiển được hiểu ở tầng shell; chúng không phải tất cả đều được chuyển nguyên văn tới chương trình.

```mermaid
flowchart TD
    U["Dòng batch hoặc dòng nhập CMD"] --> P["CMD parser:<br/>quotes, expansion, metacharacters"]
    P --> A{"Cấu trúc?"}
    A -->|"&, &&, ||"| C["Điều phối thứ tự / điều kiện chạy lệnh"]
    A -->|"redirection"| R["Gắn fd 0, 1, 2 với tệp hoặc handle"]
    A -->|"pipe"| L["Tạo đường truyền stdout -> stdin"]
    C --> X["Builtin CMD / executable"]
    R --> X
    L --> X
    X --> S["Exit status / ERRORLEVEL quan sát bởi CMD"]
```

### 2.1. Ba luồng chuẩn

| Descriptor | Tên | Mục đích thường gặp | Ký hiệu CMD |
|---:|---|---|---|
| **0** | stdin | Dữ liệu chương trình đọc | `< file` |
| **1** | stdout | Kết quả bình thường | `> file`, `1> file`, `>> file` |
| **2** | stderr | Lỗi, chẩn đoán | `2> file`, `2>&1` |

Với lệnh chạy trực tiếp trong console, ba luồng thường gắn với terminal, nhưng có thể được nối riêng tới file, pipe hoặc thiết bị `NUL`. CMD quyết định các kết nối theo cú pháp redirection của **lời gọi cụ thể**.

### 2.2. Cách đọc một lệnh có cả ba cơ chế

```bat
dir "C:\Windows" > "listing.txt" 2> "errors.txt" && echo Listing complete
```

Đọc từ trái sang phải về ý định:

1. `dir` nhận đối số đường dẫn `C:\Windows`.
2. Stdout của `dir` ghi vào `listing.txt`, có thể **tạo mới hoặc cắt nội dung tệp cũ**.
3. Stderr của `dir` ghi vào `errors.txt`.
4. Nếu trạng thái của lệnh bên trái được CMD xem là thành công, chạy `echo Listing complete`.
5. Output của `echo` ở vế phải **không tự chuyển vào** `listing.txt`, vì redirection chỉ gắn với lệnh `dir`.

Chỉ chạy trong thư mục thực hành vì hai file output sẽ bị tạo/ghi đè. Nếu muốn redirect **cả một nhóm**, cần cú pháp ngoặc được trình bày ở mục 7.

## 3. Các toán tử ghép lệnh: `&`, `&&` và `||`

### 3.1. `&`: chạy tiếp bất kể kết quả

```bat
echo First & echo Second
cmd /d /c exit /b 7 & echo This still runs
```

`cmd /d /c exit /b 7` khởi chạy CMD con để trả mã 7. Dòng thứ hai vẫn thực thi `echo` sau dấu `&`. Đây là toán tử **nối tuần tự**, không có nghĩa background job như dấu `&` cuối lệnh trong Bash.

**Khi nên dùng:** các lệnh độc lập, và việc chạy lệnh sau là hợp lệ ngay cả khi lệnh trước lỗi. **Khi không nên dùng:** chuỗi bước mà công đoạn sau phụ thuộc dữ liệu/cấu hình được tạo thành công bởi bước trước.

### 3.2. `&&`: chỉ chạy vế sau nếu vế trước thành công

```bat
cmd /d /c exit /b 0 && echo Success branch
cmd /d /c exit /b 7 && echo This branch is skipped
```

Thông thường CMD đánh giá kết quả thành công qua status bằng 0 cho lệnh tương ứng; nhiều tiện ích dùng 0 cho thành công và nonzero cho lỗi, nhưng **một số lệnh định nghĩa các mã nonzero mang ý nghĩa nghiệp vụ**, chẳng hạn `findstr` không thấy bản ghi khớp. Đừng suy mọi nonzero đều cùng loại lỗi nghiêm trọng.

### 3.3. `||`: chỉ chạy vế sau khi vế trước thất bại

```bat
cmd /d /c exit /b 0 || echo This branch is skipped
cmd /d /c exit /b 7 || echo Recovery branch runs
```

`||` hữu ích cho nhánh dự phòng hoặc in lỗi, nhưng **không tự lưu mã của lệnh thất bại**. Nếu chạy một lệnh khác giữa lúc lỗi và lúc đọc `ERRORLEVEL`, kết quả có thể đã bị thay.

### 3.4. `A && B || C` không giống hoàn toàn `if A then B else C`

```bat
cmd /d /c exit /b 0 && cmd /d /c exit /b 9 || echo Fallback runs
```

Lệnh đầu thành công, nhưng **lệnh B thất bại**, nên nhánh sau `||` vẫn chạy. Do đó không dùng mẫu `A && B || C` như một cấu trúc `if/else` tuyệt đối nếu B có thể trả nonzero.

Nếu nghiệp vụ là “chỉ khi A thành công mới thử B; nếu A thất bại thì xử lý riêng”, dùng `if`/`else` hoặc các block có kiểm soát mã trả về, thay vì dựa trên một chuỗi điều kiện khó kiểm soát.

## 4. Trạng thái lệnh và `ERRORLEVEL`

Để dùng `&&`/`||` đúng, trước hết phải hiểu CMD đánh giá kết quả **lệnh vừa chạy**. Chương trình native thường trả một số nguyên exit code; nhiều builtin CMD cũng thiết lập trạng thái nhưng **không phải builtin nào cũng ghi lại giá trị 0 khi thành công**.

### 4.1. Tạo kết quả kiểm thử có thể dự đoán

```bat
@echo off
cmd /d /c exit /b 0
echo Code after success: %ERRORLEVEL%

cmd /d /c exit /b 7
echo Code after failure: %ERRORLEVEL%
```

Trong một batch đơn giản, giá trị thường là 0 rồi 7. Đọc `%ERRORLEVEL%` ở dòng tiếp theo có thể quan sát mã của lệnh vừa hoàn tất; nhưng lệnh trung gian có thể thay status. Không thiết kế kiểm tra bằng cách gọi nhiều lệnh chẩn đoán rồi mới nhìn status của một lệnh trước đó.

### 4.2. `if errorlevel N` là **lớn hơn hoặc bằng** N

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 7 echo Code is at least 7
if errorlevel 1 echo Code is at least 1
```

Hai điều kiện đều đúng với status 7. Cú pháp `if errorlevel 7` **không phải** phép so sánh bằng 7. Khi phân loại mã 0/1/2 của một công cụ, nếu dùng `if errorlevel`, hãy kiểm tra theo thứ tự từ mã lớn xuống mã nhỏ và hiểu những trường hợp mã âm/ngoại lệ của chương trình.

### 4.3. Lưu mã trước khi ghi log hoặc chạy bước khác

```bat
@echo off
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

echo Previous exit code: %rc%
exit /b %rc%
```

Trong ví dụ, `set "rc=%ERRORLEVEL%"` đứng **ngay sau lệnh cần kiểm tra**, không chen `echo`, `setlocal`, `findstr` hay một lệnh khác có thể làm status thay đổi. `exit /b %rc%` giúp batch trả lại mã cho người gọi.

**Lưu ý:** `%ERRORLEVEL%` được CMD mở rộng theo quy tắc biến môi trường/built-in dynamic variable. Một environment variable có tên `ERRORLEVEL` do ai đó tự định nghĩa có thể làm chuỗi `%ERRORLEVEL%` gây nhầm. Trong code production, tránh đặt biến tên `ERRORLEVEL` và hiểu nguồn status từ đúng chương trình.

### 4.4. Lỗi `%ERRORLEVEL%` trong khối `( ... )`

Đoạn sau minh họa **bẫy mở rộng sớm**:

```bat
@echo off
setlocal DisableDelayedExpansion
cmd /d /c exit /b 0

(
    cmd /d /c exit /b 9
    echo Inside block: %ERRORLEVEL%
)

endlocal
```

CMD có thể mở rộng `%ERRORLEVEL%` khi **phân tích toàn bộ khối trong ngoặc**, trước khi `cmd /d /c exit /b 9` chạy. Vì vậy dòng `echo` trong khối có thể in 0 (giá trị từ trước khối), dù lệnh trước nó trong quá trình thực thi đã trả 9.

Đây là **quy tắc parser của CMD**, không phải process con không trả exit code. Nếu cần đọc giá trị cập nhật *trong cùng khối*, có thể bật delayed expansion cho dữ liệu tin cậy:

```bat
@echo off
setlocal EnableDelayedExpansion
cmd /d /c exit /b 0

(
    cmd /d /c exit /b 9
    echo Current status in block: !ERRORLEVEL!
)

endlocal
```

Nhưng delayed expansion có thể làm biến đổi dữ liệu chứa ký tự `!`. Không bật nó tràn lan trên mọi đoạn xử lý tên file hay input không tin cậy. Khi có thể, **tách các lệnh kiểm tra status thành những dòng rõ ràng** hoặc dùng `if errorlevel` phù hợp trong flow, thay vì dựa vào expansion phức tạp.

### 4.5. `exit /b` và `cmd /c`

| Cú pháp | Ý nghĩa chủ yếu |
|---|---|
| `exit /b 0` | Thoát batch hiện hành/trả mã 0 về nơi gọi theo ngữ cảnh |
| `exit /b 5` | Báo thất bại có mã 5 |
| `cmd /d /c some-command` | Chạy command trong CMD con rồi kết thúc |
| `cmd /d /k some-command` | Chạy command và giữ CMD con, không thích hợp cho bước automation phải tự kết thúc |
| `call other.cmd` | Gọi batch khác và tiếp tục batch hiện tại khi script kia kết thúc |

Không dùng `exit` không có `/b` bên trong batch khi ý định chỉ là thoát riêng batch mà **không đóng cửa sổ CMD tương tác** của người dùng. Khi chạy qua service/CI, phải xác nhận exit code thật của process được launcher thu nhận.

## 5. Ghép có điều kiện đúng trong batch

### 5.1. Mẫu hai bước phụ thuộc nhau

Giả sử công cụ A cần thành công trước khi B chạy:

```bat
@echo off
cmd /d /c exit /b 0 && echo Step B may run
```

Đây là mẫu ngắn, hợp lý khi **vế B không cần xử lý lỗi riêng**. Trong script thực tế, nếu bước B cũng có thể thất bại, phải kiểm tra mã sau B chứ không dừng ở việc “B đã được khởi chạy”.

### 5.2. Khi cần phân biệt lỗi A và lỗi B

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Bước A chỉ minh họa; thay bằng một lệnh thực đã được kiểm soát.
cmd /d /c exit /b 0
if errorlevel 1 (
    1>&2 echo ERROR: Step A failed
    endlocal & exit /b 10
)

rem Bước B chỉ minh họa.
cmd /d /c exit /b 7
if errorlevel 1 (
    1>&2 echo ERROR: Step B failed
    endlocal & exit /b 20
)

echo Both steps passed
endlocal & exit /b 0
```

Với các mã **dương** minh họa, `if errorlevel 1` phát hiện failure. Nếu công cụ có thể trả mã âm hoặc định nghĩa 1 là “không khớp” chứ không phải lỗi, cần chính sách riêng. Trong block ở đây không đọc `%ERRORLEVEL%`, nên tránh bẫy expansion sớm.

Lệnh `endlocal & exit /b N` dùng để khôi phục scope rồi trả mã **hằng số** được lựa chọn cho từng nhánh, không phụ thuộc vào biến bị mất sau `endlocal`.

### 5.3. Lỗi của bước kiểm tra không phải lúc nào cũng là lỗi hệ thống

Một số công cụ dùng status làm **kết quả tìm kiếm**:

```bat
echo HELLO | findstr /C:"HELLO"
echo Match status: %ERRORLEVEL%
```

Với `findstr`, thường gặp: 0 nếu có dòng khớp, 1 nếu không thấy khớp, 2 khi gặp lỗi (theo ngữ cảnh lệnh). Khi một script đang **thăm dò** một điều kiện, mã 1 có thể mang nghĩa “không có dữ liệu mong muốn”, không phải sự cố nghiêm trọng; cần phân loại theo hợp đồng.

Đừng viết `something || echo failed` rồi coi tất cả nonzero giống nhau nếu nghiệp vụ cần biết “không có dữ liệu”, “file không tồn tại” và “công cụ không thể chạy”.

## 6. Chuyển hướng stdout: `>`, `>>` và `1>`

CMD có thể nối stdout của một lệnh vào tệp thay vì console:

```bat
echo Line one > "output-demo.txt"
echo Line two >> "output-demo.txt"
type "output-demo.txt"
```

Giải thích:

- `> "output-demo.txt"` mở tệp để **ghi đè/cắt nội dung cũ** (truncate) hoặc tạo mới.
- `>> "output-demo.txt"` mở tệp để **ghi nối tiếp** (append).
- `1>` là cách ghi tường minh descriptor stdout, tương đương `>` khi không ghi số.
- `type` ở dòng cuối chỉ đọc tệp rồi xuất nội dung ra stdout.

**An toàn:** bài thử này làm thay đổi `output-demo.txt`. Chỉ chạy trong thư mục thử nghiệm, không dùng tên file đã có dữ liệu quan trọng. Đừng nghĩ lệnh bị lỗi thì `>` sẽ không làm gì: redirection có thể **tạo/cắt tệp đích trước khi bản thân chương trình bắt đầu**.

### 6.1. Thêm số descriptor ở đâu?

```bat
echo Standard output 1> "out-demo.txt"
1> "out-demo2.txt" echo Another line
```

Cả hai dòng đều chuyển stdout vào tệp. Trong CMD, các toán tử redirect có thể xuất hiện trước hoặc sau command tùy cú pháp; đặt **sau lệnh** thường dễ đọc. **Dấu cách** giữa số descriptor và toán tử không phải cách viết an toàn để chỉ descriptor:

```bat
rem Muốn chỉ stderr, viết liền số 2 và ký hiệu >.
dir "C:\DefinitelyMissingLessonDir" 2> "error-demo.txt"
```

Ở đây `2>` được parse là chuyển fd 2; nếu viết `2 > file`, ký tự `2` có thể trở thành một **argument** của lệnh thay vì số descriptor theo cách mong muốn.

### 6.2. Redirection không áp dụng tự động cho mọi lệnh trong dòng

```bat
echo A > "first.txt" & echo B
```

Chỉ `echo A` có stdout chuyển sang `first.txt`. `echo B` thường vẫn in console nếu stdout của chính CMD chưa được redirect bởi launcher. Để áp cùng redirect cho nhiều lệnh, cần nhóm bằng `( ... )` rồi redirect **sau ngoặc đóng**.

### 6.3. Dấu `>` trong dữ liệu không phải lúc nào cũng là text

```bat
echo One ^> Two
```

Caret `^` dùng để escape ký tự điều khiển trong ngữ cảnh CMD phù hợp. Không viết `echo One > Two` nếu bạn muốn in dấu lớn hơn: CMD có thể hiểu đó là **redirect output** tới tệp có tên `Two`, khiến dữ liệu không xuất console và vô tình tạo/ghi đè file.

Khi dữ liệu đến từ biến hoặc người dùng và chứa các metacharacter, **chỉ thêm `^` vào chuỗi một cách ngẫu hứng không đủ đảm bảo an toàn** vì còn các vòng parse và expansion. Nếu cần in dữ liệu tùy ý, dùng API ghi text rõ ràng của PowerShell/.NET hoặc chương trình chuyên dụng thay vì nối chuỗi `echo` không kiểm soát.

## 7. Chuyển stderr riêng và gộp hai luồng

Một chương trình có thể ghi kết quả lên **stdout (1)** và lỗi lên **stderr (2)**. CMD cho phép chuyển hai luồng độc lập.

### 7.1. Ghi stdout và stderr vào hai tệp

```bat
dir "C:\DefinitelyMissingLessonDir" > "listing-demo.txt" 2> "errors-demo.txt"
```

Nếu đường dẫn không có thật, thông báo lỗi đi vào `errors-demo.txt` theo cơ chế CMD/program; stdout có thể rỗng hoặc chứa thông tin khác. **Không suy tệp lỗi có nội dung đồng nghĩa một mã exit nhất định**: thông điệp và status vẫn phải được kiểm tra độc lập.

### 7.2. Gộp stderr vào nơi stdout đang trỏ: `2>&1`

```bat
dir "C:\DefinitelyMissingLessonDir" > "combined-demo.txt" 2>&1
```

Thứ tự quan trọng:

1. `> "combined-demo.txt"`: stdout (fd 1) trở thành handle của file.
2. `2>&1`: stderr (fd 2) được **duplicate** về nơi stdout **đang trỏ tại thời điểm này**.
3. Kết quả: cả stdout và stderr của **lệnh đó** hướng về cùng file.

`2>&1` không có nghĩa “đưa stderr vào một biến tên 1”; đó là phép **nhân bản kết nối descriptor**.

### 7.3. Đổi thứ tự cho kết quả khác

```bat
dir "C:\DefinitelyMissingLessonDir" 2>&1 > "stdout-only-demo.txt"
```

Thứ tự lúc này:

1. `2>&1`: stderr trỏ về stdout **ban đầu** (thường console).
2. `> "stdout-only-demo.txt"`: chỉ stdout được chuyển sang file.
3. Stderr **vẫn** ở nơi stdout ban đầu, thường là console, chứ không tự “theo” fd 1 vừa đổi.

Đây là lý do hai lệnh sau **không tương đương**:

```bat
some_program > "all.log" 2>&1
some_program 2>&1 > "out.log"
```

`some_program` là tên minh họa, chỉ thay bằng công cụ có thật khi thực hành. Kết quả còn tùy luồng stdout/stderr ban đầu do launcher thiết lập.

### 7.4. Sơ đồ thứ tự redirect

```mermaid
flowchart TD
    A["stdout ban đầu -> console"] --> B["1> result.log"]
    B --> C["fd1 -> result.log"]
    C --> D["2>&1"]
    D --> E["fd1 + fd2 -> result.log"]
    F["stdout ban đầu -> console"] --> G["2>&1"]
    G --> H["fd2 -> console"]
    H --> I["1> result.log"]
    I --> J["fd1 -> result.log<br/>fd2 -> console"]
```

### 7.5. Gửi thông báo của batch tới stderr

```bat
@echo off
1>&2 echo ERROR: Input is missing
exit /b 3
```

`1>&2` nối stdout của **lệnh echo** tới stderr hiện tại; message không làm bẩn stdout dữ liệu của script. Nếu người gọi chạy:

```bat
call "error-demo.cmd" > "results.txt" 2> "diagnostics.txt"
```

thì lời nhắc/lỗi nói trên thường đi vào `diagnostics.txt`. Mã lỗi vẫn cần được bảo toàn qua `exit /b 3`. `error-demo.cmd` là tên file ví dụ, phải được tạo từ đoạn batch ở trên trước khi chạy.

### 7.6. Chuyển hướng cả hai luồng sang thiết bị NUL

```bat
where cmd.exe >nul 2>&1
```

`NUL` là thiết bị đặc biệt của Windows: ghi vào nó sẽ bị bỏ qua. Dùng `>nul 2>&1` khi **đã chủ động muốn lệnh chạy im lặng**, ví dụ một probe không cần in lỗi. Đừng dùng nó mặc định trên các bước quan trọng:

```bat
rem Khó chẩn đoán nếu công cụ cần báo lỗi:
important_tool >nul 2>&1
```

`important_tool` chỉ là placeholder, không phải lệnh thật. Nếu bỏ cả stdout/stderr mà cũng không kiểm tra ERRORLEVEL, script có thể lặng lẽ báo thành công dù thao tác thất bại.

## 8. Chuyển hướng input: `<` và công cụ đọc stdin

CMD cho phép một lệnh đọc stdin từ tệp thay vì bàn phím:

```bat
findstr /N /C:"READY" < "input-demo.txt"
```

Giả sử file `input-demo.txt` chứa:

```text
WAIT
READY
DONE
```

`findstr` đọc các dòng qua **fd 0**, không đợi người gõ bàn phím. `/N` thường yêu cầu in số dòng bên cạnh nội dung khớp.

### 8.1. File redirect so với pipe có producer trung gian

```bat
type "input-demo.txt" | findstr /N /C:"READY"
```

Ở đây `type` đọc tệp và ghi ra stdout; CMD nối stdout ấy tới stdin của `findstr`. Kết quả text có thể giống cách dùng `< file`, nhưng pipeline có **hai stage** cần quan sát trạng thái khác nhau, còn redirect input chỉ có một command tiêu thụ file.

### 8.2. `set /p` có thể đọc từ tệp

Trong file `first-line-demo.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "FIRST="
set /p "FIRST=" < "input-demo.txt"

if not defined FIRST (
    1>&2 echo ERROR: No nonempty first line was read
    endlocal & exit /b 3
)

echo A nonempty first line was read
endlocal & exit /b 0
```

`set /p` cố đọc một dòng từ stdin, ở đây đã bị redirect nên không phải bàn phím. Đặt `set "FIRST="` trước để tránh dùng giá trị cũ nếu không đọc được dữ liệu. Đoạn này chỉ **xác nhận có nội dung**, không in input thô để tránh các trường hợp chuỗi chứa metacharacter bị CMD parse lại. Với JSON, Unicode phức tạp, dòng rất dài hoặc dữ liệu nhị phân, hãy dùng parser thích hợp thay vì `set /p`.

### 8.3. Input file không tồn tại

```bat
findstr /C:"READY" < "missing-demo.txt"
```

Nếu tệp không mở được, redirection có thể làm lệnh không chạy như dự kiến. Kiểm tra **mã thoát và thông báo trên stderr**, đừng coi việc không nhìn thấy lỗi là thành công: stderr có thể đã được redirect hoặc tắt. Trong script tự động, cần xác minh dữ liệu nhận được đủ và đúng định dạng.

## 9. Nhóm lệnh bằng ngoặc `( ... )`

CMD có thể nhóm nhiều command:

```bat
(
    echo Line A
    echo Line B
    echo Line C
)
```

Đây là cấu trúc cú pháp. **Ngoặc không tự tạo process con** như một subshell Bash; lệnh `set` trong nhóm thông thường vẫn thay môi trường CMD hiện tại, trừ khi có một ngữ cảnh khác như pipeline (mục 11).

### 9.1. Redirect toàn nhóm

```bat
(
    echo Line A
    echo Line B
    echo Line C
) > "group-output.txt"
```

Toán tử `>` sau dấu ngoặc đóng áp cho **cả nhóm**, không chỉ `echo Line C`. File `group-output.txt` được tạo/ghi đè, vì vậy chỉ thử trong thư mục demo. Nếu cần append thay vì truncate, dùng `>>` theo chính sách log thích hợp.

### 9.2. Gộp cả stdout và stderr của nhóm

```bat
(
    echo START
    dir "C:\DefinitelyMissingLessonDir"
    echo END
) > "group-combined.txt" 2>&1
```

Thông thường stdout và stderr của mọi lệnh trong nhóm sẽ cùng đi vào `group-combined.txt`. Nhưng trạng thái cuối của nhóm **không chắc phản ánh một lỗi giữa chừng**: nếu `dir` thất bại nhưng batch vẫn chạy `echo END`, không được mặc định status quan sát lúc kết thúc nhóm còn là mã lỗi của `dir`.

Để báo lỗi đúng, kiểm tra status ngay sau lệnh quan trọng, lưu mã và thoát theo hợp đồng thay vì chỉ nhìn file log.

### 9.3. Bẫy `%VAR%` được mở rộng trước khi nhóm thực thi

```bat
@echo off
setlocal DisableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Percent expansion inside block: %MODE%
)
echo After block: %MODE%
endlocal
```

Trong khối ngoặc, `%MODE%` thường được CMD mở rộng **khi parser đọc toàn nhóm**; vì vậy echo trong nhóm có thể in `old` dù `set` đã đổi biến thành `new` lúc chạy. Echo ở dòng ngoài nhóm in `new`.

Để lấy giá trị tại lúc thực thi, CMD có delayed expansion:

```bat
@echo off
setlocal EnableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Delayed expansion: !MODE!
)
endlocal
```

Ví dụ này thường in `new`. Nhưng dữ liệu chứa `!` có thể bị biến đổi khi bật delayed expansion; vì vậy không bật tràn lan trong batch xử lý text/tên file không tin cậy.

### 9.4. Nhóm ngoặc, `setlocal` và child process khác nhau

```bat
@echo off
setlocal
set "LESSON_FLAG=before"
(
    set "LESSON_FLAG=after"
)
echo After group: %LESSON_FLAG%
endlocal
```

Sau nhóm, giá trị thường là `after`. Nó được khôi phục về môi trường trước vùng nhờ **`endlocal`**, không phải vì dấu ngoặc đóng.

| Cơ chế | Có nghĩa |
|---|---|
| `( ... )` | Gom command để kiểm soát thứ tự, điều kiện và redirect |
| `setlocal/endlocal` | Lưu/khôi phục environment và tùy chọn CMD của batch |
| `cmd /c` | Tạo CMD process riêng, môi trường được truyền khi khởi chạy |
| `A \| B` | Tạo pipeline; các stage nội bộ có thể chạy ở CMD context/process riêng |

Trong một block có biến chứa `(`, `)`, `&`, `|`, `<`, `>`, `%` hoặc `!`, parser CMD có thể diễn giải những ký tự đó theo ngữ cảnh. Không nối dữ liệu tùy ý vào cấu trúc batch rồi giả định tất cả được coi là ký tự thường.

## 10. Pipeline CMD: `|` nối stdout với stdin

Ký hiệu `|` tạo đường truyền stdout của command trước vào stdin của command sau:

```bat
echo READY | findstr /C:"READY"
```

```mermaid
flowchart LR
    A["Producer: echo READY"] -->|"stdout -> pipe"| B["Consumer: findstr"]
    A -.->|"stderr"| E["Console / error log"]
    B -->|"stdout"| O["Console / output file"]
    B -.->|"stderr"| E
```

Pipeline truyền **dữ liệu**, không có nghĩa “chỉ chạy bên phải nếu bên trái thành công”. CMD có thể cho các stage chạy đồng thời; consumer có thể chờ, đọc dần và đóng trước khi producer kết thúc.

### 10.1. Ba stage liên tiếp

```bat
type "input-demo.txt" | findstr /I /C:"ready" | findstr /N /C:"READY"
```

Stage đầu phát dữ liệu của file ra stdout, stage thứ hai lọc không phân biệt chữ hoa/thường, stage cuối lọc/đánh số dòng **của stream mà nó nhận**. Đừng đồng nhất số thứ tự sau lọc với số dòng gốc trong file.

### 10.2. Chỉ stdout được nối vào pipe theo mặc định

```bat
dir "C:\DefinitelyMissingLessonDir" | findstr /C:"File"
```

Thông báo lỗi của `dir` đi trên stderr thì **không mặc nhiên vào `findstr`**. Muốn đưa cả stderr vào consumer, phải gộp rõ ràng:

```bat
dir "C:\DefinitelyMissingLessonDir" 2>&1 | findstr /I /C:"cannot"
```

Việc gộp lỗi với dữ liệu **thay đổi giao thức**. Nếu consumer là parser CSV/JSON, một dòng lỗi có thể bị coi nhầm là bản ghi; tốt hơn là giữ stderr riêng và kiểm tra exit status khi cần sự chính xác.

### 10.3. Redirect riêng từng stage

```bat
type "input-demo.txt" 2> "producer-errors.txt" | findstr /C:"READY" > "matched-demo.txt"
```

Trong ví dụ: stdout của `type` vào pipe, stderr của nó vào `producer-errors.txt`, stdout của `findstr` vào `matched-demo.txt`, còn stderr của `findstr` có thể vẫn ở console. Hai file được tạo/ghi đè; chỉ chạy trong thư mục demo.

## 11. Pipeline CMD và hạn chế của trạng thái từng stage

### 11.1. CMD không có `PIPESTATUS` hay `pipefail` kiểu Bash

CMD không cung cấp sẵn một mảng exit status của từng stage giống `PIPESTATUS` của Bash, cũng không có `set -o pipefail`. Status của pipeline thông thường phản ánh **stage bên phải/cuối**, vì vậy một producer lỗi có thể bị che nếu consumer hoàn tất thành công.

```bat
cmd /d /c exit /b 7 | more
echo Pipeline status: %ERRORLEVEL%
```

Producer trả 7 nhưng không tạo output; `more` có thể nhận EOF rồi kết thúc bình thường. Không dùng status của pipeline này để kết luận producer đã thành công hoặc để thu mã 7. Với producer/consumer thực tế, hành vi và mã cần được **kiểm thử ở môi trường đích**.

### 11.2. Khi cần giữ mã producer, tách hai bước

```bat
@echo off
setlocal DisableDelayedExpansion

rem Chạy producer và ghi vào file thử nghiệm.
cmd /d /c echo READY > "producer-data-demo.txt"
if errorlevel 1 (
    1>&2 echo ERROR: Producer failed
    endlocal & exit /b 10
)

rem Chỉ phân tích output khi producer đã được kiểm tra.
findstr /C:"READY" < "producer-data-demo.txt" > "matched-data-demo.txt"
if errorlevel 1 (
    1>&2 echo ERROR: Consumer did not report success
    endlocal & exit /b 20
)

echo Both stages passed
endlocal & exit /b 0
```

Đây là bài thử **cố tình dùng tệp trung gian** để kiểm tra từng mã. Hai file được tạo/ghi đè trong thư mục thực hành. Trong production phải dùng workspace riêng an toàn, tên tệp tránh trùng, cleanup và chính sách ghi atomic nếu cần; không biến mọi pipeline thành tệp tạm một cách máy móc.

### 11.3. Consumer đóng sớm và broken pipe

Consumer có thể **đóng pipe trước khi đọc hết dữ liệu** vì đã nhận đủ hoặc gặp lỗi. Producer đang ghi có thể nhận lỗi broken pipe theo Windows. Do đó status producer khác 0 đôi khi là **hệ quả** của consumer dừng sớm, không nhất thiết nguyên nhân gốc. Ngược lại, không được nuốt mọi lỗi producer vì đoán “chắc do broken pipe”.

Hãy xác định hợp đồng: consumer được phép chỉ lấy tiền tố, hay bắt buộc phải nhận **toàn bộ bản ghi**? Khi cần đầy đủ, phải kiểm tra trạng thái từng công đoạn và hậu điều kiện (số bản ghi, checksum hoặc cấu trúc file).

### 11.4. Stage có thể chạy trong CMD context/process riêng

Với pipeline CMD, command nội bộ hoặc command group có thể được thực thi trong **một CMD process riêng cho stage**, không chạy trực tiếp trong environment của batch cha:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_PIPE=parent"

echo data | (
    set "LESSON_PIPE=inside-pipe"
    more
)

echo Parent value: %LESSON_PIPE%
endlocal
```

Đừng mong `set "LESSON_PIPE=inside-pipe"` trong stage bên phải truyền ngược về biến của batch cha. Pipeline nối **stdout/stdin**, không chia sẻ một environment map sống giữa các process. Đây là khác biệt quan trọng với một nhóm `( ... )` **không nằm trong pipe**.

Quy tắc tạo CMD child và việc mở rộng ký tự có thể phức tạp khi stage chứa ngoặc, batch hoặc ký tự escape. Không dựa vào side effect biến của stage để điều khiển lệnh tiếp theo.

### 11.5. Tránh đưa công việc quan trọng qua pipe chỉ để lọc log

```bat
rem Anti-pattern mang tính minh họa; important_tool không phải chương trình thật.
important_tool | findstr /C:"progress"
```

Nếu `important_tool` thất bại nhưng consumer vẫn xử lý được một phần output, status quan sát có thể chỉ phản ánh `findstr`. Khi cần ghi log và thu mã **của từng process**, dùng process manager có API đợi child phù hợp, hoặc tách bước và kiểm tra mỗi status trước khi tiêu thụ kết quả.

## 12. Quoting và escaping của CMD khi dùng toán tử đặc biệt

Trong CMD, các ký tự sau có ý nghĩa cú pháp tùy vị trí/ngữ cảnh:

| Ký tự | Ý nghĩa điển hình trong CMD | Cách xử lý khi muốn dữ liệu |
|---|---|---|
| `&` | Nối lệnh | Dùng quote/escape theo ngữ cảnh, tránh ghép command text |
| `&&` | Nối có điều kiện thành công | Không coi là hai ký tự dữ liệu nếu parser đang nhận command |
| `\|`, `\|\|` | Pipe và nối khi thất bại | Quote/escape đúng, không đặt vào cú pháp lệnh không tin cậy |
| `>`, `>>`, `<` | Redirection | `^>`, `^<` trong tình huống escape một lượt |
| `(`, `)` | Command group | Quote/escape, chú ý variable expansion trong ngoặc |
| `^` | Escape ký tự điều khiển | Có thể cần escape nhiều lượt khi có CMD parser lồng |
| `%NAME%` | Percent expansion | Không thay dữ liệu bằng chuỗi code rồi eval |
| `!NAME!` | Delayed expansion nếu bật | Dữ liệu chứa `!` dễ bị thay đổi |
| `"` | Quote trong một số ngữ cảnh | Không có một quy tắc quote duy nhất cho mọi parser |

### 12.1. Hiển thị metacharacter được escape

```bat
@echo off
echo A ^& B
echo Input ^| Output
echo One ^> Two
echo Three ^< Four
```

Trong một lượt phân tích thông thường, dấu caret `^` trước ký tự điều khiển cho phép lệnh `echo` in ký tự đó thay vì coi nó là toán tử. Không được suy “chỉ cần đặt caret một lần” sẽ đúng khi gọi qua `cmd /c`, `call`, trong nhóm ngoặc, trong `for /f` hoặc qua nhiều tầng interpreter.

### 12.2. Dấu nháy kép hữu ích cho đường dẫn, nhưng không bảo vệ mọi thứ

```bat
dir "C:\Program Files"
type "my report.txt"
```

Quote đường dẫn có khoảng trắng thường giúp parser đưa nguyên đường dẫn cho command. Với `type "my report.txt"`, file phải tồn tại. Nhưng các ký tự như `%` và `!` vẫn có quy tắc variable expansion riêng; thậm chí trong dấu nháy, một số bước mở rộng vẫn diễn ra. Không xem quote là cơ chế chống mọi dạng injection.

### 12.3. Không ghép input không tin cậy vào `cmd /c`

Anti-pattern:

```bat
rem CHỈ minh họa rủi ro, không chạy với dữ liệu không kiểm soát:
rem cmd /d /c "%USER_INPUT%"
```

Nếu `USER_INPUT` chứa một lệnh và những ký tự nối lệnh, CMD con có thể chạy thêm command ngoài ý định. Ngay cả khi giá trị được quote một phần, các quy tắc parse/delayed expansion có thể làm quote không còn bảo vệ được ở tầng kế tiếp.

Trong automation cần nhận **giá trị dữ liệu tùy ý**, dùng PowerShell cmdlet có tham số tường minh hoặc một native executable được khởi chạy bằng API với argument riêng; tránh dùng một command line string do user quyết định.

### 12.4. Dấu phần trăm trong batch khác prompt tương tác

Trong file batch, cú pháp `%%F` thường dùng cho biến lặp của `for`, còn khi viết `for` trực tiếp ở dấu nhắc CMD thường dùng `%F`. Lẫn hai dạng có thể gây lỗi parse:

```bat
@echo off
for %%F in (*.txt) do echo Found: "%%F"
```

Khi cần xử lý tên file có ký tự đặc biệt, đừng tự nối `%%F` vào một đoạn `cmd /c` mới. `for` cung cấp các biến có modifier như `%%~fF` để lấy đường dẫn đầy đủ trong tình huống phù hợp, nhưng output và cách dùng vẫn phải được quote đúng.

## 13. Parser CMD khi lệnh được gọi từ shell khác

### 13.1. PowerShell `&` khác CMD `&`

Trong PowerShell:

```powershell
& $env:ComSpec /d /c 'echo Hello'
```

`&` ở đầu là **call operator của PowerShell**, còn `cmd.exe` được gọi là native process rồi tự phân tích chuỗi `echo Hello`. Nếu chuyển một lệnh có `&`, `|`, dấu nháy hoặc `%VAR%` vào CMD, cần phân tích rõ **hai tầng parser**, không suy quy tắc PowerShell sẽ bảo vệ nguyên vẹn dữ liệu ở bên trong CMD.

### 13.2. Gọi CMD trong Bash/WSL không đổi cú pháp nội bộ CMD

Nếu một shell Bash trong WSL khởi chạy `cmd.exe` qua cơ chế interop được hỗ trợ, Bash phân tích câu lệnh Bash, sau đó CMD tiếp tục phân tích nội dung nhận được. `&&` của Bash được đánh giá **trước khi tạo command** nếu nằm ở tầng Bash, nhưng `&&` nằm trong một chuỗi lệnh CMD sẽ do CMD xử lý.

Đừng dùng `set -o pipefail` hoặc `$?` của Bash như thể chúng là builtin của CMD, và đừng dùng `2>&1` ở hai shell mà quên **vị trí operator được parser nào nhìn thấy**.

### 13.3. Tách trách nhiệm là cách giảm lỗi

Một thiết kế dễ chẩn đoán:

1. **Shell điều phối** quyết định công việc nào phải chạy và exit code nào là chấp nhận được.
2. **Ứng dụng xử lý dữ liệu** nhận arguments riêng, stdin/file rõ ràng và xuất stdout/stderr đúng hợp đồng.
3. **Layer chuyển đổi giữa shell** chỉ thực hiện khi cần, với quoting/escaping và kiểm thử theo đúng interpreter.
4. **Không biến đầu vào người dùng thành command text** trừ khi hệ thống được thiết kế là một shell tương tác có cơ chế sandbox/quyền kiểm soát phù hợp.

## 14. `for /f` và việc tiêu thụ output theo dòng

Trong CMD, `for /f` có thể đọc nội dung tệp hoặc output của một command rồi lặp qua các dòng văn bản. Nó **không phải** một API stream nhị phân và không mặc định bảo toàn mọi dòng/byte.

### 14.1. Đọc dòng từ tệp

Trong file batch `list-lines-demo.cmd`:

```bat
@echo off
setlocal DisableDelayedExpansion

for /f "usebackq delims=" %%L in ("input-demo.txt") do (
    echo A nonempty line was seen
)

endlocal
```

`usebackq` cho phép tên file trong dấu nháy kép được hiểu là **tên file**, kể cả khi có dấu cách. `delims=` bỏ các delimiter mặc định (space/tab) khi phân tích token.

**Giới hạn quan trọng:** `for /f` **bỏ qua dòng rỗng**, có quy tắc đặc biệt với ký tự đầu dòng dùng làm comment (mặc định thường là `;`) và phụ thuộc encoding/code page. Trong ví dụ, nội dung dòng không được đưa trực tiếp vào echo, tránh vấn đề ký tự đặc biệt. Nếu ứng dụng phải bảo toàn dòng rỗng, ký tự điều khiển hoặc dữ liệu binary, dùng parser khác có hợp đồng rõ.

### 14.2. Tiêu thụ output của một lệnh

```bat
@echo off
setlocal DisableDelayedExpansion

for /f "delims=" %%L in ('ver') do (
    echo Received a version-output line
)

endlocal
```

Dấu nháy đơn bao quanh `ver` yêu cầu `for /f` thực thi command và đọc stdout. Với các lệnh phức tạp, CMD có thể tạo **process CMD riêng** để chạy command này; environment/scope của nó và cách nó parse các dấu `&`, `|`, `>` không giống một dòng `set` trong batch cha.

`for /f` không tự cung cấp một `PIPESTATUS` hay biến đáng tin để thu exit code của mọi producer. Nếu command nguồn có thể lỗi, cần thiết kế cách kiểm tra riêng và không suy “vòng lặp chạy được” nghĩa nguồn thành công.

### 14.3. Không dùng `for /f` làm parser JSON/CSV tổng quát

Một lệnh:

```bat
for /f "tokens=1,2 delims=," %%A in ("alpha,beta") do echo Parsed
```

chỉ cho thấy cách tách token đơn giản theo dấu phẩy. Nó **không** là parser CSV đúng chuẩn: trường chứa dấu phẩy trong quote, trường rỗng, newline trong trường hay encoding có thể phá giả định. Với JSON, CSV nghiêm túc hoặc dữ liệu Unicode đa dạng, nên chọn PowerShell/.NET hoặc một công cụ parser phù hợp.

### 14.4. Lưu trữ dữ liệu thay vì truyền qua pipe có luôn tốt hơn?

Không hẳn. Tệp trung gian mang thêm rủi ro: ghi đè, để lại tệp nhạy cảm, race, quyền truy cập, xử lý file chưa hoàn tất. Dùng tệp khi cần replay, kiểm tra hậu điều kiện và thu exit code riêng; dùng pipe khi cần streaming. Cả hai cần **hợp đồng rõ** về mã thoát, stdout/stderr và dữ liệu đầu ra.

## 15. Phân loại mã trả về của một lệnh lọc

Đừng quy mọi status khác 0 của bộ lọc văn bản thành một loại lỗi:

```bat
@echo off
setlocal DisableDelayedExpansion

findstr /L /C:"READY" "input-demo.txt" > "matches-demo.txt" 2> "filter-errors-demo.txt"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Found matching lines
    endlocal & exit /b 0
)

if "%rc%"=="1" (
    1>&2 echo INFO: No matching lines found
    endlocal & exit /b 4
)

1>&2 echo ERROR: Filter failed or input unavailable
endlocal & exit /b 5
```

Các quy ước của ví dụ:

- `0`: có ít nhất một dòng khớp, output được ghi vào `matches-demo.txt`.
- `1`: `findstr` không thấy dòng khớp theo trạng thái thường dùng; script ánh xạ thành exit code 4 để caller biết tình huống này riêng.
- Mã khác: script ánh xạ thành exit code 5 và đưa thông báo trên stderr.

Hai file kết quả và log **sẽ bị tạo/ghi đè**; chỉ chạy trong thư mục thử nghiệm. Một tiện ích khác có thể định nghĩa các mã 0/1/2 khác `findstr`, vì vậy đừng sao chép bảng mã sang mọi chương trình.

**Vì sao lưu `rc` trước `if`?** Để status cần phân loại không bị một lệnh khác thay đổi trước lúc quan sát. Trong ví dụ, `rc` được gán trên dòng riêng **ngoài block ngoặc**, nên những `%rc%` trong các nhánh if được mở rộng khi bước kiểm tra chạy, sau khi giá trị đã được lưu.

## 16. Mẫu batch thực hành: kiểm tra file, lọc và trả mã lỗi rõ

Mẫu sau gộp các ý của bài: kiểm tra điều kiện trước, lưu mã của lệnh xử lý, chuyển stdout/stderr **tách biệt**, kết thúc batch bằng `exit /b` và chỉ in trạng thái có ý nghĩa.

**Chuẩn bị:** tạo một thư mục thử nghiệm riêng, lưu file `filter-lesson.cmd` và file `events-demo.txt` cùng thư mục:

```text
WAIT
READY
DONE
READY
```

**Nội dung `filter-lesson.cmd`:**

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chi la duong dan vi du trong thu muc chua batch.
set "src=%~dp0events-demo.txt"
set "out=%~dp0matches-demo.txt"
set "err=%~dp0filter-errors-demo.txt"

if not exist "%src%" (
    1>&2 echo ERROR: Input file does not exist
    endlocal & exit /b 3
)

rem Stage 1: producer / consumer logic cua findstr.
rem Stdout la ket qua loc, stderr la loi.
findstr /L /C:"READY" "%src%" 1>"%out%" 2>"%err%"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo MATCH_FOUND
    endlocal & exit /b 0
)

if "%rc%"=="1" (
    1>&2 echo INFO: Input had no matching line
    endlocal & exit /b 4
)

1>&2 echo ERROR: Filter operation failed
endlocal & exit /b 5
```

### 16.1. Hợp đồng của batch mẫu

| Trường hợp | Stdout của batch | Stderr của batch | Exit code |
|---|---|---|---:|
| File tồn tại và có dòng `READY` | Một dòng `MATCH_FOUND` | Thường rỗng | 0 |
| File tồn tại nhưng không có `READY` | Rỗng | Thông báo INFO | 4 |
| File input không tồn tại | Rỗng | Thông báo ERROR | 3 |
| Công cụ lọc không hoàn tất bình thường | Rỗng | Thông báo ERROR | 5 |

`matches-demo.txt` chứa dữ liệu lọc, `filter-errors-demo.txt` chứa stderr của `findstr`. **Hai file có thể bị cắt/ghi đè mỗi lần chạy**. Nếu pipeline bên ngoài cần nhận **chính dữ liệu lọc** trên stdout, nên đổi hợp đồng: cho dữ liệu đi trên stdout và gửi thông báo trạng thái ra stderr, không in `MATCH_FOUND` lẫn vào stream dữ liệu.

### 16.2. Vì sao không cho `findstr` đi qua `more` trong mẫu?

Ví dụ:

```bat
rem Không thay thế nguyên mẫu bằng đoạn này mà chưa sửa kiểm tra status:
findstr /C:"READY" "events-demo.txt" | more
```

Nếu làm vậy, `ERRORLEVEL` của pipeline có thể phản ánh `more` thay vì kết quả “có khớp/không khớp/lỗi” của `findstr`. Mẫu đã chọn giữ `findstr` là command được kiểm tra trực tiếp.

### 16.3. Nếu phải có log tổng hợp

Một phương án là chuyển hướng **toàn batch** từ caller:

```bat
call "filter-lesson.cmd" > "batch-out-demo.log" 2> "batch-error-demo.log"
echo Batch exit: %ERRORLEVEL%
```

`call` giúp một batch gọi batch khác rồi **tiếp tục** các lệnh sau khi batch kia kết thúc. Nếu gọi một `.cmd` khác trong batch mà không dùng `call`, CMD có cơ chế chuyển điều khiển khác và có thể không quay lại dòng tiếp theo theo mong đợi.

Redirection ở caller chỉ áp cho lời gọi `call` của batch; `echo Batch exit` ở dòng sau ra stdout caller hiện tại. Để bảo toàn mã đã đọc, nên đặt `set "rc=%ERRORLEVEL%"` ngay sau `call` và dùng `rc` cho các bước về sau.

### 16.4. Giới hạn an toàn của mẫu

- Tên tệp đầu vào/đầu ra được dựng từ `%~dp0` (thư mục batch), không nhận user path tùy ý; vẫn cần bảo vệ thư mục nếu chia sẻ quyền ghi.
- File input có thể thay đổi giữa kiểm tra `if exist` và lúc `findstr` mở tệp; đó là **race TOCTOU**. Status của thao tác thực là quan trọng nhất.
- Một lỗi do **không đủ quyền ghi output** có thể xảy ra trước khi công cụ lọc chạy; luôn kiểm tra stderr và hậu điều kiện thay vì chỉ tin file tồn tại.
- CMD batch không phải API transaction/atomic file replacement. Khi output quan trọng, dùng tệp tạm riêng, validate rồi thay thế theo công cụ có bảo đảm phù hợp.
- `findstr` là công cụ tìm chuỗi văn bản, không phải parser nhị phân/JSON/CSV hoàn chỉnh.
- Trong triển khai thật, nên ghi log nguồn input, thời điểm và exit status có chọn lọc, **không in dữ liệu bí mật hoặc toàn bộ environment**.

## 17. Ma trận kiểm thử cho CMD chaining, redirection và pipe

Không chỉ thử đường thành công. Một batch đáng tin cậy cần được kiểm tra với lệnh trả nonzero, đầu vào rỗng, file không tồn tại, output bị chuyển hướng và dữ liệu có ký tự đặc biệt.

| Tình huống | Cách tạo trong thư mục thử nghiệm | Điều cần kiểm tra |
|---|---|---|
| Nối tuần tự | `cmd /d /c exit /b 7 & echo NEXT` | `NEXT` vẫn chạy |
| Điều kiện thành công | `cmd /d /c exit /b 0 && echo OK` | `OK` chạy |
| Điều kiện thất bại | `cmd /d /c exit /b 7 && echo NEVER` | `NEVER` bị bỏ |
| Nhánh lỗi | `cmd /d /c exit /b 7 \|\| echo FAIL` | `FAIL` chạy |
| `A && B \|\| C` | A trả 0, B trả 7 | C vẫn chạy do B lỗi |
| Redirect overwrite | `echo A > out.txt` | Tạo/ghi đè file |
| Redirect append | `echo B >> out.txt` | Ghi nối tiếp |
| Stderr riêng | `dir "C:\DefinitelyMissingLessonDir" 2> error.txt` | Lỗi vào file |
| Gộp stdout/stderr | `... > all.txt 2>&1` | Cả hai luồng vào file |
| Đổi thứ tự redirect | `... 2>&1 > out.txt` | Stderr không tự theo stdout mới |
| Redirect cả nhóm | `(echo A & echo B) > group.txt` | Cả A và B trong file |
| Pipeline dữ liệu | `echo READY \| findstr /C:"READY"` | Consumer nhận stdout của producer |
| Producer thất bại | `cmd /d /c exit /b 7 \| more` | Không coi status của pipe là status producer |
| File input rỗng | `findstr /C:"READY" < empty.txt` | Không match/EOF được xử lý |
| Đường dẫn có dấu cách | File `my sample.txt` | Đường dẫn được quote đúng |
| Dòng input có metacharacter | Text chứa `&` hoặc `\|` | Không ghép thành command thực thi |

### 17.1. Tạo dữ liệu demo mà không sửa file của công việc thật

Trong một thư mục **mới dành riêng để thử**, có thể chạy:

```bat
echo WAIT > "input-demo.txt"
echo READY >> "input-demo.txt"
echo DONE >> "input-demo.txt"
type "input-demo.txt"
```

Các lệnh ghi `input-demo.txt` trong current directory, **ghi đè nếu file đã có**. Không chạy chúng trong thư mục chứa tài liệu thật. Nếu dùng `cd /d` để chuyển thư mục demo, kiểm tra đường dẫn trước khi chạy; `cd /d "C:\Some Folder"` dùng `/d` để đổi cả ổ đĩa và thư mục khi thích hợp.

### 17.2. Kiểm thử đúng cả stdout, stderr và exit code

Gọi file `filter-lesson.cmd` của mục 16 từ CMD:

```bat
call "filter-lesson.cmd" > "stdout-test.txt" 2> "stderr-test.txt"
set "rc=%ERRORLEVEL%"

echo Exit code: %rc%
type "stdout-test.txt"
type "stderr-test.txt"
```

Hãy xác nhận mã 0 nếu input có `READY`; stdout chứa đúng `MATCH_FOUND`; stderr thường rỗng. Sau đó chỉnh **tệp demo** để không có `READY` và kiểm tra mã 4. Cuối cùng **đổi tên tệp input demo** hoặc dùng thư mục thử nghiệm không có file để kiểm tra mã 3, rồi khôi phục file nếu cần. Không xóa file ngoài khu vực demo.

Đặc biệt, nếu việc redirect stdout được dùng để tạo file dữ liệu máy đọc, **đừng in thêm lời nhắc hoặc log trên stdout** sau khi command chạy thành công. Với thông báo xử lý, dùng stderr hoặc log riêng.

### 17.3. Kiểm tra redirection order bằng group không gây lỗi thật

Trong CMD ở thư mục demo:

```bat
(
    echo NORMAL_MESSAGE
    1>&2 echo ERROR_MESSAGE
) > "all-messages.txt" 2>&1

(
    echo NORMAL_MESSAGE
    1>&2 echo ERROR_MESSAGE
) 2>&1 > "only-normal.txt"
```

Kỳ vọng:

- `all-messages.txt`: có cả `NORMAL_MESSAGE` và `ERROR_MESSAGE`.
- `only-normal.txt`: chỉ có `NORMAL_MESSAGE`; `ERROR_MESSAGE` đi tới stdout **ban đầu** của caller (thường console).

Nếu caller cũng đã chuyển stdout của toàn CMD sang file/pipe từ trước, “stdout ban đầu” có thể **không phải console**. Hãy quan sát handle thực thay vì mặc định môi trường luôn là terminal.

### 17.4. Không kiểm thử pipeline bằng chương trình có tác dụng phá hủy

Một bài test pipeline nên chỉ dùng `echo`, `type`, `findstr`, `more` và các file demo do bạn tạo. Tránh dùng `del`, `format`, thao tác quyền hệ thống hay dừng process thật để “kiểm tra mã lỗi”.

Nếu mục tiêu là kiểm tra branch thất bại, dùng `cmd /d /c exit /b N` thay vì cố làm hỏng một thao tác quan trọng. Nếu cần kiểm tra tệp không tồn tại, dùng tên demo biết chắc không đụng dữ liệu thật.

## 18. Những khác biệt thiết yếu giữa CMD, Bash và PowerShell

Một số ký hiệu giống nhau trên nhiều shell nhưng parser và đối tượng được truyền khác nhau. Không dịch script bằng cách thay tên biến từng ký tự.

| Nhu cầu | CMD | POSIX sh/Bash | PowerShell |
|---|---|---|---|
| Chạy hai lệnh tuần tự | `A & B` | `A; B` | `A; B` |
| Chạy B nếu A thành công | `A && B` | `A && B` | PowerShell 7+: `A && B`; Windows PowerShell 5.1 không có pipeline chain operators này |
| Chạy B nếu A thất bại | `A \|\| B` | `A \|\| B` | PowerShell 7+: `A \|\| B`; Windows PowerShell 5.1 không hỗ trợ cú pháp đó |
| Đưa output A vào B | `A \| B` | `A \| B` | `A \| B` |
| Phần tử pipe truyền gì? | Dòng/byte qua stdin/stdout của lệnh OS, có lớp CMD xử lý | Byte qua fd chuẩn | Cmdlet truyền object; native có adapter/stream |
| Lưu mã lệnh cuối | `%ERRORLEVEL%` hoặc `if errorlevel N` | `$?` | Native: `$LASTEXITCODE`; trạng thái command gần nhất: `$?` Boolean |
| Nhận status từng stage | CMD không có builtin `PIPESTATUS` | POSIX sh không có chuẩn; Bash có `PIPESTATUS`/`pipefail` | Không có `PIPESTATUS` của Bash; cần phân biệt cmdlet/native |
| Chuyển stdout vào file | `> file` | `> file` | `> file` (PowerShell stream redirection, encoding tùy phiên bản) |
| Ghi nối tiếp stdout | `>> file` | `>> file` | `>> file` |
| Đưa stderr theo stdout | `2>&1` | `2>&1` | `2>&1` (Error stream có ngữ nghĩa object đặc thù) |
| Đọc stdin từ tệp | `command < file` | `command < file` | Không có tổng quát `< file` giống CMD/Bash; dùng cmdlet/API/pipeline |
| Gộp nhiều lệnh | `( A & B )` | `( A; B )` tạo subshell; `{ A; B; }` ở shell hiện tại | `& { A; B }` gọi script block; có scope riêng |
| Chạy nền | `start` hoặc cơ chế tạo process, không phải `&` ở cuối | `A &` | PowerShell 6+ hỗ trợ background operator `&` trong ngữ cảnh của nó |
| Escape điều khiển | Thường `^` và quote theo CMD | Backslash/quote theo shell | Backtick/quote/cú pháp biểu thức PowerShell |

### 18.1. `&&`/`||` trong PowerShell 7+ không đồng nghĩa mọi trường hợp CMD

PowerShell 7+ có **pipeline chain operators** `&&` và `||`, nhưng trạng thái một lệnh PowerShell có thể liên quan đến success/error stream và `$?`; native có `$LASTEXITCODE`. CMD chạy theo batch parser và ERRORLEVEL của lệnh/builtin. **Cùng ký hiệu không bảo đảm cùng hợp đồng lỗi**.

Không sao chép `Get-ChildItem ... && ...` từ PowerShell 7 sang Windows PowerShell 5.1 rồi nghĩ đó là cú pháp hợp lệ. Trên 5.1, dùng `if`, `try/catch` và kiểm tra trạng thái thích hợp.

### 18.2. Chuyển hướng output PowerShell khác output CMD

PowerShell thường có các stream riêng như **Success**, **Error**, **Warning**, **Verbose**, **Debug**, **Information**. `2>&1` của PowerShell có thể gộp Error stream object vào Success stream; trên CMD, `2>&1` ở tầng shell chủ yếu là nhân bản **handle stderr tới handle stdout** của process.

Với native executable chạy trong PowerShell, output stream và encoding còn phụ thuộc vào phiên bản; không suy rằng `Get-Content`, `Out-File` hay `> file` của PowerShell có cùng encoding byte với CMD `echo ... > file`.

### 18.3. Điều cần giữ khi chuyển script

Khi chuyển một workflow sang shell khác, ghi rõ:

1. **Điều kiện chạy bước tiếp theo**: dựa vào exit code hay kết quả tìm kiếm?
2. **Nguồn stdin và đích stdout/stderr**: có yêu cầu giữ byte chính xác không?
3. **Giới hạn input**: file text, JSON, Unicode, dữ liệu binary hoặc dòng lớn?
4. **Đường dẫn có dấu cách/ký tự đặc biệt**: parser nào xử lý nó?
5. **Mã lỗi của producer/consumer**: có bị pipeline che không?
6. **Tác dụng phụ**: file bị truncate, môi trường bị sửa, process được tạo?

Định nghĩa ý nghĩa trước, rồi viết lại bằng API/syntax đúng shell, thay vì tìm một toán tử trông giống nhau và giả định tương đương.

## 19. Giới hạn của CMD khi xử lý văn bản, Unicode và dữ liệu lớn

### 19.1. Pipe là byte channel nhưng builtin chủ yếu xử lý text

Windows pipe có thể vận chuyển các byte, nhưng `echo`, `type`, `for /f`, `findstr` và console code page thường **áp các quy tắc text** lên dữ liệu. Chương trình có thể sử dụng OEM/ANSI code page, UTF-8 hoặc Unicode theo phiên bản và cách được gọi.

Vì thế, một pipeline CMD:

```bat
type "unicode-demo.txt" | findstr /C:"READY"
```

không phải lời hứa bảo toàn **mọi byte** của một tệp Unicode hoặc nhị phân. Với file có NUL, BOM, dòng dài, dấu tiếng Việt hoặc ký tự đặc biệt, cần kiểm tra chương trình và encoding đích.

### 19.2. Không dùng pipeline text để sao chép file nhị phân

Đối với ảnh, archive, executable hay checksum-sensitive byte stream, không dùng `type file | some_text_filter` như một cách sao chép/tạo lại dữ liệu. Các công cụ text có thể cắt, thay hoặc diễn giải byte. Chọn API stream nhị phân hoặc công cụ copy có khả năng đảm bảo byte chính xác.

### 19.3. Giới hạn chiều dài lệnh và command parsing

CMD có giới hạn chiều dài command line trong những ngữ cảnh phổ biến; thêm biến PATH, nhiều tên file và một chuỗi ghép hàng nghìn argument có thể vượt giới hạn hoặc bị parse sai. Truyền danh sách lớn bằng **file cấu hình/manifest, stdin hoặc một API argument list** có hợp đồng rõ khi chương trình hỗ trợ, thay vì kéo dài `cmd /c` vô hạn.

### 19.4. Log nên có ranh giới và luồng riêng

Output của một batch có thể là dữ liệu được một chương trình khác tiêu thụ:

```bat
call "filter-lesson.cmd" | findstr /C:"MATCH_FOUND"
```

Trong tình huống này, mọi lời nhắc, progress hoặc debug được in vào stdout của batch sẽ đi vào consumer, làm giao thức khó kiểm soát. Gửi chẩn đoán qua stderr; với log cần bảo toàn, tách file log và xác định status nguồn vì CMD pipeline không có cách chuẩn lấy mọi mã từng stage.

## 20. Bài tập thực hành có đáp án

### Bài A — Dấu `&` trong CMD làm gì?

```bat
cmd /d /c exit /b 7 & echo AFTER
```

**Câu hỏi:** `AFTER` có được in không?

**Đáp án:** Có. `&` nối lệnh tuần tự **bất kể** vế trước trả 7. Nó không có nghĩa “chạy vế thứ hai dưới nền” như Bash `command &`.

### Bài B — Khi nào `&&` chạy vế phải?

```bat
cmd /d /c exit /b 0 && echo YES
cmd /d /c exit /b 7 && echo NO
```

**Đáp án:** Thông thường `YES` được in, `NO` bị bỏ. CMD dùng trạng thái thành công/thất bại của command đứng trước để quyết định nhánh.

### Bài C — Vì sao nhánh fallback chạy dù A thành công?

```bat
cmd /d /c exit /b 0 && cmd /d /c exit /b 9 || echo FALLBACK
```

**Đáp án:** A trả 0 nên B chạy. B trả 9 nên `||` kích hoạt nhánh `FALLBACK`. Cấu trúc `A && B || C` **không tương đương** một `if/else` tuyệt đối dựa riêng trên A.

### Bài D — `if errorlevel 3` kiểm tra bằng 3?

```bat
cmd /d /c exit /b 7
if errorlevel 3 echo MATCHED
```

**Đáp án:** Điều kiện đúng vì `if errorlevel 3` thường kiểm tra mã **lớn hơn hoặc bằng 3**, không phải bằng 3. Khi cần phân biệt 0, 1, 2, nên lưu mã rồi so sánh theo hợp đồng hoặc kiểm tra ngưỡng từ cao xuống thấp.

### Bài E — Tại sao mã trong block có thể là mã cũ?

```bat
@echo off
setlocal DisableDelayedExpansion
cmd /d /c exit /b 0
(
    cmd /d /c exit /b 5
    echo Code=%ERRORLEVEL%
)
endlocal
```

**Đáp án:** `%ERRORLEVEL%` trong nhóm thường bị mở rộng ở lúc CMD **đọc toàn nhóm** trước khi command trả 5 được thực thi, nên dòng echo có thể in 0. Dùng delayed expansion có kiểm soát hoặc kiểm tra status bên ngoài block khi cấu trúc cho phép.

### Bài F — `>` và `>>` khác gì?

```bat
echo A > "data-demo.txt"
echo B >> "data-demo.txt"
echo C > "data-demo.txt"
```

**Đáp án:** Dòng đầu ghi A vào file; dòng hai append B; dòng cuối **cắt nội dung cũ rồi ghi C**, nên sau ba lệnh file thường chỉ chứa C. Đây là bài thử **ghi đè file**, không dùng tên tệp quan trọng.

### Bài G — Stderr có tự đi vào file stdout không?

```bat
dir "C:\DefinitelyMissingLessonDir" > "out-demo.txt"
```

**Đáp án:** Không. `>` chỉ chuyển stdout; stderr thông thường còn đi tới console/stderr của caller. Muốn tách stderr, dùng `2> "err-demo.txt"`; muốn gộp cả hai, dùng `> "all-demo.txt" 2>&1`.

### Bài H — Hai thứ tự `2>&1` có tương đương?

```bat
dir "C:\DefinitelyMissingLessonDir" > "all.txt" 2>&1
dir "C:\DefinitelyMissingLessonDir" 2>&1 > "out.txt"
```

**Đáp án:** Không. Lệnh đầu redirect stdout vào `all.txt` rồi đưa stderr theo **đích mới của stdout**. Lệnh thứ hai nhân bản stderr tới **đích stdout ban đầu**, sau đó mới chuyển riêng stdout sang `out.txt`. Stderr thường còn ở console nếu stdout ban đầu là console.

### Bài I — Redirect một lệnh hay cả nhóm?

```bat
echo A > "one.txt" & echo B
(echo A & echo B) > "both.txt"
```

**Đáp án:** `one.txt` chỉ nhận output A, còn B ở console. `both.txt` nhận cả A và B vì redirection áp cho nhóm trong ngoặc. Cả hai file có thể bị tạo/ghi đè.

### Bài J — Stderr của producer có tự chảy vào pipe?

```bat
dir "C:\DefinitelyMissingLessonDir" | findstr /I /C:"cannot"
```

**Đáp án:** Stderr của producer **không mặc định** là stdin của consumer; pipe bình thường chỉ nối stdout của producer. Nếu cố ý cho consumer đọc cả lỗi, dùng `2>&1` ở producer trước `|`, nhưng khi đó dữ liệu và lỗi đã bị trộn.

### Bài K — Vì sao pipe có thể che lỗi của producer?

```bat
cmd /d /c exit /b 7 | more
```

**Đáp án:** CMD thường chỉ phản ánh trạng thái stage cuối của pipeline. `more` có thể xử lý EOF thành công dù stage đầu đã trả 7. CMD không có `PIPESTATUS` hoặc `pipefail` của Bash; phải kiểm tra producer riêng nếu nghiệp vụ yêu cầu.

### Bài L — Thay biến trong stage pipe có quay về batch cha không?

```bat
@echo off
setlocal
set "VALUE=parent"
echo data | (set "VALUE=child" & more)
echo %VALUE%
endlocal
```

**Đáp án:** Parent thường vẫn in `parent`. Stage pipeline có thể chạy trong CMD process/ngữ cảnh riêng, và việc thay biến trong stage không sửa environment của batch cha. Không dùng side effect của stage làm kênh giao tiếp giữa process.

### Bài M — In dấu lớn hơn mà không redirect

**Yêu cầu:** In đúng nội dung `A > B` từ một câu lệnh CMD đơn giản.

**Đáp án:**

```bat
echo A ^> B
```

Caret `^` escape ký tự `>` trong một lượt parse thông thường. Nếu đi qua nhiều tầng CMD hoặc dữ liệu phức tạp, không mặc định cách escape một lượt là đủ.

### Bài N — `for /f` có giữ dòng rỗng không?

```bat
for /f "usebackq delims=" %%L in ("input-demo.txt") do echo Line read
```

**Đáp án:** `for /f` thông thường bỏ qua dòng rỗng và có quy tắc xử lý dòng comment/encoding. Vì thế nó không phải parser bảo toàn mọi dòng, mọi byte của tệp. Cú pháp `%%L` dành cho file batch; viết trực tiếp trong prompt thường dùng `%L`.

### Bài O — Phân biệt “không khớp” với lỗi

```bat
findstr /L /C:"READY" "input-demo.txt"
set "rc=%ERRORLEVEL%"
```

**Đáp án:** Với `findstr`, thường dùng 0 cho có khớp, 1 cho không khớp và 2 cho lỗi. Cần tài liệu/kiểm thử theo công cụ đích; một mã nonzero có thể là kết quả nghiệp vụ “không tìm thấy” thay vì lỗi hệ thống.

### Bài P — Gửi diagnostic ra stderr

**Yêu cầu:** In một thông báo lỗi không làm bẩn stdout của batch.

**Đáp án:**

```bat
1>&2 echo ERROR: Missing input
exit /b 3
```

`1>&2` gắn stdout của lệnh `echo` vào stderr hiện tại. `exit /b 3` trả mã lỗi cụ thể cho caller.

### Bài Q — Có nên redirect tất cả về `NUL`?

```bat
important_tool >nul 2>&1
```

**Đáp án:** Chỉ nên dùng khi **đã cố ý bỏ cả output và diagnostic**, và vẫn kiểm tra mã thoát nếu kết quả quan trọng. `important_tool` trong ví dụ là placeholder, không phải lệnh có thật. Che mọi lỗi rồi cho batch tiếp tục có thể làm automation báo thành công giả.

### Bài R — Toán tử `&&` có chạy trên Windows PowerShell 5.1 không?

**Đáp án:** Không. CMD và Bash hỗ trợ `&&`/`||`, còn PowerShell 7+ mới hỗ trợ pipeline chain operators theo cú pháp này; Windows PowerShell 5.1 không hiểu theo cùng cách. Trên PowerShell 5.1 phải dùng cấu trúc điều kiện và kiểm tra lỗi thích hợp với cmdlet/native.

### Bài S — Cách đọc một pipeline có nhiều stage

```bat
type "input-demo.txt" | findstr /C:"READY" | more
```

**Đáp án:** `type` phát nội dung file, `findstr` lọc những dòng khớp, `more` nhận kết quả để hiển thị. Nếu `type` hoặc `findstr` lỗi, status pipeline có thể chỉ phản ánh stage cuối; kiểm tra output `more` không đủ chứng minh các bước phía trái đã thành công.

### Bài T — Chọn cấu trúc đúng cho một tác vụ

**Tình huống:** Cần thực thi A, chỉ khi A thành công mới thực thi B; nếu B lỗi thì trả mã lỗi riêng; stdout chứa **chỉ dữ liệu** còn log đi stderr.

**Đáp án:** Dùng `if errorlevel` hoặc lưu mã sau **từng lệnh**, không chỉ viết `A && B || echo fallback`. Redirect stdout/stderr theo hợp đồng, gửi log bằng `1>&2 echo ...`, và dùng `exit /b N` khi lỗi. Một batch có bước điều khiển rõ ràng như mục 5 và mục 16 giúp phân biệt lỗi A/B và giữ dữ liệu sạch.

## 21. Checklist vận hành và tổng kết

Trước khi đưa một file `.cmd`/`.bat` vào CI, Task Scheduler hoặc quy trình của nhóm, hãy rà soát:

1. **Dùng đúng toán tử:** `&` khi hai lệnh độc lập, `&&`/`||` khi thực sự dựa vào trạng thái, `|` khi cần truyền dữ liệu.
2. **Không biến `A && B || C` thành if/else máy móc:** nếu B thất bại, C cũng có thể chạy.
3. **Phân loại status của từng command quan trọng:** `if errorlevel N` là so sánh ngưỡng; mã 1 có thể là “không khớp”, không phải lỗi fatal.
4. **Lưu exit code ngay:** đặt `set "rc=%ERRORLEVEL%"` trên dòng riêng ngay sau công đoạn cần kiểm tra, trước log hoặc phép thử khác.
5. **Đừng đọc `%ERRORLEVEL%` trong block như giá trị vừa thay:** percent expansion có thể diễn ra trước khi block chạy; dùng delayed expansion cẩn thận hoặc tái cấu trúc flow.
6. **Tách stdout với stderr:** dữ liệu ở stdout, chẩn đoán ở stderr. Chỉ gộp `2>&1` nếu consumer/giao thức thực sự cho phép.
7. **Nhớ thứ tự redirection:** `> file 2>&1` khác `2>&1 > file`.
8. **Biết chính xác redirect áp cho command nào:** redirection sau nhóm `(...)` bao cả nhóm, redirection gắn một command chỉ tác động command đó.
9. **Không ghi đè file ngoài ý muốn:** `>` có thể cắt file trước khi lệnh chính hoạt động; `>>` append nhưng vẫn cần kiểm soát quyền/dung lượng.
10. **Đừng coi status pipeline là status producer:** CMD không có `PIPESTATUS`/`pipefail` như Bash.
11. **Không dựa vào biến được set trong stage pipeline:** stage nội bộ có thể chạy trong CMD process riêng, không cập nhật batch cha.
12. **Quote đường dẫn và kiểm tra input:** không ghép dữ liệu không tin cậy thành lệnh cho `cmd /c`; quan tâm `%`, `!`, `&`, `|`, `<`, `>` và ngoặc.
13. **Chọn parser dữ liệu phù hợp:** `for /f`, `set /p`, `type` và `findstr` là công cụ text có giới hạn với Unicode, dòng rỗng và binary.
14. **Kiểm tra ba kết quả độc lập:** nội dung stdout, nội dung stderr và mã thoát của batch hoặc native process.
15. **Test các nhánh lỗi bằng lệnh an toàn:** `cmd /d /c exit /b N` tốt hơn cố làm hỏng dữ liệu thật.
16. **Kết thúc batch có chủ đích:** dùng `exit /b N` theo hợp đồng, không vô ý đóng terminal người dùng hoặc báo thành công giả.

**Kết luận:** CMD có ba lớp phối hợp nhưng không thể hoán đổi: **ghép lệnh** quyết định thứ tự/điều kiện chạy, **redirection** quyết định đầu/đích của từng luồng chuẩn, còn **pipeline** nối dữ liệu giữa các command. Một batch đáng tin cậy phải hiểu cả ba, kiểm tra trạng thái đúng thời điểm và giữ luồng dữ liệu sạch. Đây cũng là cơ sở để đối chiếu với Bash và PowerShell khi tự động hóa công việc trên Windows.

### Tài liệu tham khảo kỹ thuật

- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — Using command redirection operators](https://learn.microsoft.com/en-us/troubleshoot/developer/visualstudio/cpp/language-compilers/redirecting-error-command-prompt).
- [Microsoft Learn — if](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
- [Microsoft Learn — exit](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/exit).
- [Microsoft Learn — call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call).
- [Microsoft Learn — set](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).
- [Microsoft Learn — for](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for).
- [Microsoft Learn — findstr](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/findstr).
- [Microsoft Learn — type](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/type).
- [Microsoft Learn — more](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/more).
- [Microsoft Learn — where](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where).
- [Microsoft Learn — about_Pipelines (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — about_Pipeline_Chain_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
