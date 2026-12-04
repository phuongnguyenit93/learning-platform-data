# Vì sao thay đổi ở tiến trình con không tự sửa môi trường cha

> **Chương:** Biến môi trường
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Bạn mở Bash, đặt `APP_MODE=development`, rồi chạy một script có lệnh `export APP_MODE=production`. Bên trong script, giá trị có thể là `production`, nhưng khi script kết thúc và quay lại Bash ban đầu, `APP_MODE` vẫn là `development`. Điều tương tự xảy ra khi một tiến trình PowerShell gọi một tiến trình PowerShell khác: biến môi trường bị sửa trong tiến trình mới không tự cập nhật môi trường của tiến trình gọi nó.

Đây là một **quy tắc nền tảng về ranh giới tiến trình**. Hiểu đúng quy tắc này giúp bạn dự đoán kết quả của shell con, script, pipeline, command substitution, phiên SSH, công cụ build và CI/CD; đồng thời chọn cơ chế phù hợp để trả dữ liệu về shell cha.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích môi trường của **mỗi tiến trình** là gì và tại sao việc kế thừa môi trường không tạo ra một tập biến dùng chung hai chiều.
2. Quan sát một biến được truyền từ Bash cha sang Bash con, rồi xác nhận thay đổi ở Bash con không quay ngược về cha.
3. Phân biệt biến shell và biến môi trường, `export`, `unset`, việc gán biến cho một lệnh cụ thể và việc sửa `PATH`.
4. Phân biệt chạy script ở **tiến trình con** với `source`/`.` trong **shell hiện tại**; nhận biết subshell, nhóm lệnh, function và command substitution.
5. Áp dụng quy tắc tương đương trong PowerShell và CMD mà không nhầm **scope của ngôn ngữ** với **ranh giới tiến trình**.
6. Chọn cách nhận dữ liệu trả về một cách rõ ràng bằng stdout, mã thoát, tệp kết quả hoặc cơ chế giao tiếp tiến trình.
7. Chẩn đoán vì sao cấu hình không còn hiệu lực sau khi script, tác vụ CI hoặc phiên terminal kết thúc.

## 2. Môi trường thuộc về tiến trình nào?

**Biến môi trường** là các cặp tên–giá trị mà hệ điều hành hoặc cơ chế khởi chạy cung cấp cho một tiến trình. Chúng thường dùng để cấu hình chương trình, ví dụ `PATH` (đường dẫn tìm chương trình), `LANG` (môi trường ngôn ngữ), hay `APP_MODE` do ứng dụng tự quy định.

Không nên hình dung biến môi trường như “một bảng duy nhất của cả máy” mà mọi tiến trình đọc và sửa trực tiếp. Khi chương trình chạy, nó có **môi trường của chính nó**. Trong quy trình thông thường, môi trường của tiến trình con được **khởi tạo từ các giá trị mà tiến trình cha cung cấp** tại thời điểm tạo tiến trình.

Từ đó có ba hệ quả:

- **Cha → con:** Tiến trình cha có thể truyền giá trị cho con khi khởi chạy. Thông thường, con nhận một tập giá trị ban đầu có nội dung giống môi trường được truyền từ cha.
- **Con tự thay đổi:** Con có thể sửa hoặc xóa các biến trong **môi trường của nó**. Việc này không tự biến thành lệnh sửa môi trường của tiến trình cha.
- **Con → cha:** Muốn cha nhận một giá trị mới, hai bên phải dùng một **cơ chế trao đổi có chủ đích** như stdout, pipe, file, IPC; sau đó **chính tiến trình cha** thực hiện cập nhật môi trường của mình nếu cần.

Ví dụ với biến `APP_MODE`:

```mermaid
flowchart TD
    P["Bash cha (PID 100): APP_MODE=development"] -->|Khởi chạy Bash con| C["Bash con (PID 101): APP_MODE=development"]
    C -->|export APP_MODE=production| M["Môi trường Bash con: APP_MODE=production"]
    M -->|Kết thúc| X["Tiến trình con chấm dứt"]
    P --> A["Bash cha tiếp tục: APP_MODE=development"]
    X -.->|Không tự động gửi bản cập nhật| A
```

Các PID trong sơ đồ chỉ để minh họa; chúng không phải giá trị thực trên máy bạn.

> **Quy tắc chính:** Kế thừa môi trường là **cung cấp trạng thái ban đầu cho tiến trình được tạo**, không phải trao quyền để mọi tiến trình con cùng sửa một bảng biến môi trường của cha.

## 3. Tự kiểm chứng bằng Bash: tiến trình con thay đổi, cha giữ nguyên

Ví dụ dùng một biến riêng của bài học và không thay cấu hình hệ thống.

```bash
# Chạy từng dòng trong một phiên Bash.
export LESSON_MODE='development'
printf 'Parent before: %s\n' "$LESSON_MODE"

bash -c '
    printf "Child inherited: %s\n" "$LESSON_MODE"
    export LESSON_MODE="production"
    printf "Child changed: %s\n" "$LESSON_MODE"
'

printf 'Parent after: %s\n' "$LESSON_MODE"
```

Kết quả dự kiến:

```text
Parent before: development
Child inherited: development
Child changed: production
Parent after: development
```

Giải thích theo từng bước:

1. Lệnh `export LESSON_MODE='development'` làm Bash hiện tại có biến mang giá trị `development` và đánh dấu biến để truyền cho chương trình con.
2. Lệnh `bash -c '...'` chạy một **tiến trình Bash mới** để thực thi đoạn lệnh trong dấu nháy đơn.
3. Tiến trình con đọc giá trị được truyền vào và nhìn thấy `development`.
4. Câu lệnh `export LESSON_MODE="production"` chỉ sửa môi trường **của Bash con**.
5. Bash con kết thúc. Bash cha tiếp tục thực thi với giá trị `development` của chính nó.

Điều quan trọng không phải Bash “không biết” giá trị mới là gì. Giá trị mới nằm trong **một tiến trình khác** và không có cơ chế mặc định sao chép ngược nó sang Bash cha.

Để dọn biến thử nghiệm ở Bash hiện tại:

```bash
unset LESSON_MODE
```

### Nếu con xóa biến bằng `unset` thì sao?

```bash
export LESSON_MODE='parent'

bash -c '
    unset LESSON_MODE
    printf "Child sees: <%s>\n" "${LESSON_MODE-<unset>}"
'

printf 'Parent sees: <%s>\n' "$LESSON_MODE"
```

Kết quả dự kiến: con in `<unset>`, cha in `<parent>`. Việc **xóa** biến ở tiến trình con cũng không tự xóa biến của cha.

## 4. `export` tác động tới điều gì?

Trong Bash, cần phân biệt **biến của shell** và **biến được xuất sang môi trường của chương trình con**.

```bash
unset LESSON_LOCAL
LESSON_LOCAL='only-in-parent'

bash -c '
    printf "Child before export: <%s>\n" "${LESSON_LOCAL-<unset>}"
'

export LESSON_LOCAL
bash -c '
    printf "Child after export: <%s>\n" "${LESSON_LOCAL-<unset>}"
'
```

Kết quả dự kiến:

```text
Child before export: <<unset>>
Child after export: <only-in-parent>
```

Ở lần đầu, `LESSON_LOCAL` là biến của Bash cha nhưng chưa được xuất; Bash con không nhận giá trị này như một biến môi trường. Sau `export LESSON_LOCAL`, các tiến trình con **được tạo sau đó** có thể nhận nó.

**`export` không có nghĩa “global trên toàn hệ điều hành”.** Nó chỉ đánh dấu biến để được đưa vào môi trường của các lệnh/tiến trình con được khởi chạy phù hợp. Nếu một tiến trình con tự gọi `export`, điều đó không thay đổi cơ chế: tác dụng vẫn nằm trong tiến trình con và các tiến trình mà nó khởi chạy sau này.

### Gán biến chỉ cho một câu lệnh

```bash
unset LESSON_REGION

LESSON_REGION='test' bash -c '
    printf "Child region: %s\n" "$LESSON_REGION"
'

printf 'Parent region: <%s>\n' "${LESSON_REGION-<unset>}"
```

Kết quả dự kiến:

```text
Child region: test
Parent region: <<unset>>
```

Trong Bash, dạng `NAME=value command` truyền biến vào **môi trường của lệnh đó** mà không cần gán lâu dài trong shell gọi lệnh. Điều này tiện khi muốn chạy một lần với cấu hình khác.

Ví dụ, có thể dùng `APP_MODE=staging ./run-check.sh` khi script và quyền thực thi đã chuẩn bị sẵn. Tránh đặt mật khẩu hoặc token trực tiếp trong dòng lệnh nếu môi trường có lưu lịch sử shell hoặc log lệnh.

## 5. Điều gì diễn ra khi hệ điều hành tạo tiến trình?

Mô hình đơn giản ở mục trên phù hợp với các cơ chế thực thi phổ biến, dù cách triển khai khác nhau theo nền tảng.

### Trên hệ Unix-like

Một chương trình có thể tạo tiến trình con bằng cơ chế như `fork()`, rồi cho tiến trình đó thực thi chương trình khác bằng `execve()` (hoặc các API họ `exec`). `fork()` tạo tiến trình có trạng thái ban đầu được kế thừa; hệ điều hành có thể dùng cơ chế *copy-on-write* để tối ưu bộ nhớ. `execve()` thay chương trình trong tiến trình gọi nó và nhận tập biến môi trường do bên gọi cung cấp.

Các điểm cần hiểu:

- Hai tiến trình **không trở thành một vùng biến môi trường chung có thể sửa hai chiều** chỉ vì con khởi tạo từ cha.
- Tối ưu *copy-on-write* là chi tiết quản lý bộ nhớ: nó không biến `export` trong con thành phép sửa biến của cha.
- Chương trình có thể chỉ định một tập biến môi trường riêng khi thực thi tiến trình khác, không bắt buộc truyền lại mọi biến nó đang có.
- Lệnh `exec some-program` trong shell có thể **thay thế chính shell đang chạy** bằng chương trình khác. Nó không tạo cơ chế sửa môi trường của một shell cha khác.

### Trên Windows

Ứng dụng thường tạo tiến trình bằng API như `CreateProcess`. Tiến trình mới được cung cấp một **environment block**, có thể kế thừa từ tiến trình tạo nó hoặc được chỉ định riêng. Sau khi khởi tạo, thay đổi environment block trong tiến trình con không tự cập nhật environment block của cha.

Vì vậy, Bash trên Linux, PowerShell trên Windows và các chương trình Windows khác đều chia sẻ một nguyên tắc: **môi trường là trạng thái gắn với tiến trình**, còn cách tạo và truyền môi trường phải được thực hiện tường minh.

### Cha sửa môi trường sau khi con đã chạy

Một tiến trình con đang chạy cũng không tự cập nhật môi trường của nó khi cha thay đổi biến sau thời điểm tạo. Mỗi bên có trạng thái riêng. Nếu cần cập nhật cấu hình liên tục, ứng dụng phải dùng cơ chế giao tiếp riêng (ví dụ pipe, socket, sự kiện, file cấu hình được đọc lại), chứ không thể trông chờ các thay đổi `export` ở cha tự xuất hiện trong con đã chạy từ trước.

## 6. Chạy script như chương trình con khác với `source`

Đây là nguyên nhân thường gặp của lỗi: “Tại sao chạy script để đặt biến rồi quay về terminal, biến không thay đổi?”

Giả sử bạn có tệp `set-mode.sh` với nội dung:

```bash
# Nội dung tệp set-mode.sh
export LESSON_MODE='production'
printf 'Inside script: %s\n' "$LESSON_MODE"
```

Nếu từ Bash cha bạn chạy:

```bash
export LESSON_MODE='development'

bash ./set-mode.sh
printf 'Parent after bash script: %s\n' "$LESSON_MODE"
```

Script được thực thi trong **Bash con**, nên lệnh `export` của script không sửa biến trong Bash tương tác đang gọi nó. Giá trị ở dòng cuối vẫn là `development`.

Nhưng nếu chạy:

```bash
export LESSON_MODE='development'

source ./set-mode.sh
printf 'Parent after source: %s\n' "$LESSON_MODE"
```

Trong Bash, `source FILE` (hoặc `. FILE`) đọc và thực thi các câu lệnh trong **ngữ cảnh shell hiện tại**. Vì vậy, `LESSON_MODE` sau câu lệnh `source` có thể thành `production`.

| Cách gọi từ Bash | Thực thi ở đâu? | `export` bên trong có đổi biến của Bash đang gọi? |
| --- | --- | --- |
| `bash ./set-mode.sh` | Một tiến trình Bash mới. | Không. |
| `./set-mode.sh` với tệp thực thi và shebang phù hợp | Thường là chương trình/trình thông dịch riêng được khởi chạy. | Không. |
| `source ./set-mode.sh` | Chính Bash hiện tại. | Có. |
| `. ./set-mode.sh` | Chính Bash hiện tại. | Có. |

**Cảnh báo khi dùng `source`:** Nó thực thi **mọi lệnh** trong tệp với quyền của shell hiện tại. Không `source` tệp không tin cậy hoặc tệp chứa dữ liệu đầu vào tùy ý. Ngoài sửa biến, nó có thể đổi thư mục, function, tùy chọn shell và thậm chí gọi `exit` làm kết thúc phiên hiện tại.

### Tại sao gọi script bằng `bash` không mang thay đổi về cha?

Dòng `bash ./set-mode.sh` là yêu cầu **tạo một Bash khác để thực thi script**. Khi chương trình con kết thúc, shell cha chỉ nhận thông tin tiêu chuẩn như mã thoát và những dữ liệu được gửi qua luồng/tệp. Hệ điều hành không tự tìm các biến mà con đã sửa rồi ghi vào cha.

## 7. Bash: function, subshell và nhóm lệnh

Không phải dấu ngoặc hay việc gọi hàm nào cũng tạo tiến trình mới. Cần phân biệt **ngữ cảnh thực thi**.

### 7.1. Function Bash chạy trong shell hiện tại

```bash
LESSON_LEVEL='parent'

change_level() {
    LESSON_LEVEL='function'
}

change_level
printf 'After function: %s\n' "$LESSON_LEVEL"
```

Kết quả: `function`. Khi gọi function bình thường trong cùng Bash, việc gán cho biến shell (không khai báo `local`) có thể thay đổi biến của shell đang gọi. **Bash function thông thường không cần sinh một tiến trình shell mới**.

Trong function, `local LESSON_LEVEL` lại tạo một biến có phạm vi cục bộ của function; khi function trở về, biến cục bộ đó không ghi đè giá trị bên ngoài theo cách gán biến thông thường.

### 7.2. Dấu ngoặc tròn `(...)` tạo ngữ cảnh subshell

```bash
LESSON_LEVEL='parent'

(
    LESSON_LEVEL='subshell'
    printf 'Inside parentheses: %s\n' "$LESSON_LEVEL"
)

printf 'After parentheses: %s\n' "$LESSON_LEVEL"
```

Kết quả:

```text
Inside parentheses: subshell
After parentheses: parent
```

Trong Bash, nhóm lệnh trong `(...)` được chạy trong một **môi trường subshell**; thay đổi biến của nó không lan về shell cha. Nhiều trường hợp Bash dùng một tiến trình con cho subshell, nhưng điều cần ghi nhớ khi đọc script là **ranh giới ngữ cảnh và việc thay đổi không quay lại**.

### 7.3. Dấu ngoặc nhọn `{ ...; }` giữ ngữ cảnh shell

```bash
LESSON_LEVEL='parent'

{
    LESSON_LEVEL='group'
    printf 'Inside braces: %s\n' "$LESSON_LEVEL"
}

printf 'After braces: %s\n' "$LESSON_LEVEL"
```

Kết quả sau nhóm lệnh là `group`. Nhóm `{ ...; }` chạy trong shell hiện tại trong trường hợp thông thường; dấu `;` hoặc xuống dòng trước `}` là một phần cú pháp cần chú ý.

| Cấu trúc Bash | Ảnh hưởng đến biến ở shell gọi |
| --- | --- |
| Gán trực tiếp `X=value` | Thay đổi trong shell hiện tại. |
| Gọi function bình thường | Có thể thay đổi biến của shell hiện tại, tùy `local` và phạm vi. |
| Nhóm `{ X=value; }` | Có thể thay đổi biến của shell hiện tại. |
| Nhóm `( X=value )` | Không truyền thay đổi ngược về shell gọi. |
| `bash -c 'X=value'` | Không truyền thay đổi ngược về Bash cha. |
| `source ./script.sh` | Thực thi trong shell hiện tại; có thể thay đổi biến. |

## 8. Command substitution và pipeline có thể tạo ranh giới riêng

### Command substitution `$(...)`

```bash
LESSON_STATE='parent'

result="$(
    LESSON_STATE='child'
    printf 'computed'
)"

printf 'result: %s\n' "$result"
printf 'parent state: %s\n' "$LESSON_STATE"
```

Giá trị `result` là `computed`, còn `LESSON_STATE` của Bash cha vẫn là `parent`. Ở đây, **dữ liệu stdout** được đưa trở lại qua cơ chế command substitution; biến bị sửa trong ngữ cảnh thực thi con không được chuyển về theo cách đó.

Trong Bash, command substitution còn loại bỏ các ký tự xuống dòng ở cuối đầu ra thu được. Vì vậy không nên dùng cách này để vận chuyển dữ liệu nhị phân hoặc một định dạng mà xuống dòng cuối là bắt buộc.

### Pipeline `|`

Trong Bash, nhiều phần của pipeline được chạy trong môi trường subshell. Ví dụ:

```bash
LESSON_COUNT='before'

printf 'hello\n' | while IFS= read -r line; do
    LESSON_COUNT="$line"
done

printf 'After pipeline: %s\n' "$LESSON_COUNT"
```

Trong cấu hình Bash thông thường, kết quả cuối là `before` vì vòng `while` phía sau pipe thường chạy trong môi trường subshell. Tuy nhiên, Bash có tùy chọn `lastpipe` có thể thay đổi việc thực thi thành phần cuối pipeline trong những điều kiện nhất định; shell khác cũng có quy tắc riêng. Đừng biến nhận xét “mọi đoạn trong pipeline đều chạy ở tiến trình con” thành quy tắc tuyệt đối cho mọi shell.

Để cập nhật biến ngay trong Bash hiện tại, có thể tránh pipeline tạo subshell bằng cấu trúc phù hợp. Ví dụ với process substitution:

```bash
LESSON_COUNT='before'

while IFS= read -r line; do
    LESSON_COUNT="$line"
done < <(printf 'hello\n')

printf 'After loop: %s\n' "$LESSON_COUNT"
```

Trong Bash, vòng `while` ở ví dụ này chạy tại shell đang thực thi đoạn lệnh; `printf` cung cấp đầu vào qua process substitution. Kết quả thường là `hello`. Cú pháp `< <(...)` thuộc Bash và một số shell khác, **không phải cú pháp POSIX `sh` phổ quát**.

## 9. PowerShell: môi trường tiến trình và phạm vi biến là hai vấn đề

PowerShell có **biến PowerShell** như `$Mode` và **biến môi trường** như `$env:LESSON_MODE`. Hai loại này khác nhau:

- `$Mode` là biến do PowerShell quản lý theo các phạm vi như local, script, global.
- `$env:LESSON_MODE` là mục trong môi trường của **tiến trình PowerShell hiện tại**, có thể được truyền cho tiến trình con.
- Khi PowerShell tạo một tiến trình `pwsh` khác, tiến trình đó nhận môi trường ban đầu được truyền vào và có thể sửa môi trường của nó mà không sửa lại môi trường của PowerShell cha.

### Ví dụ với PowerShell 7+

Chạy trong phiên PowerShell có `pwsh`:

```powershell
$env:LESSON_MODE = 'development'
Write-Output "Parent before: $env:LESSON_MODE"

pwsh -NoProfile -Command '
    Write-Output "Child inherited: $env:LESSON_MODE"
    $env:LESSON_MODE = "production"
    Write-Output "Child changed: $env:LESSON_MODE"
'

Write-Output "Parent after: $env:LESSON_MODE"
```

Kết quả dự kiến:

```text
Parent before: development
Child inherited: development
Child changed: production
Parent after: development
```

Trên máy chỉ có **Windows PowerShell 5.1**, có thể thay lệnh gọi `pwsh` bằng `powershell.exe` để minh họa ranh giới tương tự. Đoạn script PowerShell con trong ví dụ sử dụng cú pháp phù hợp với cả hai phiên bản này.

### Nhưng gọi script block trong cùng PowerShell thì khác

```powershell
$env:LESSON_MODE = 'development'

& {
    $env:LESSON_MODE = 'production'
}

Write-Output "After script block: $env:LESSON_MODE"
```

Kết quả là `production`. Toán tử gọi `&` ở đây chạy một **script block trong tiến trình PowerShell hiện tại**, dù script block có phạm vi PowerShell riêng cho các biến thường. Biến `$env:...` là môi trường **của tiến trình**, nên thay đổi có thể quan sát được ngay sau script block.

Vì thế câu “thay đổi ở *scope con* không quay lại” và câu “thay đổi ở *process con* không quay lại” **không phải cùng một quy tắc**. Scope của biến ngôn ngữ và ranh giới tiến trình cần được xét riêng.

### Script PowerShell và dot sourcing

Khi gọi một tệp `.ps1` trong chính PowerShell bằng `& ./set-mode.ps1`, script chạy trong **cùng tiến trình PowerShell** nhưng có **script scope** riêng; các biến môi trường `$env:NAME` vẫn thuộc tiến trình đó. Vì vậy, việc gán `$env:LESSON_MODE` trong script có thể vẫn xuất hiện sau khi script kết thúc.

Khi gọi `pwsh -File ./set-mode.ps1`, đó là **tiến trình mới**, nên thay đổi `$env:LESSON_MODE` trong tiến trình con không cập nhật PowerShell cha.

Toán tử dot sourcing `. ./set-mode.ps1` chạy nội dung script trong **scope hiện tại**, chủ yếu ảnh hưởng cách các **biến PowerShell thông thường và function** được lưu sau khi script chạy. Không cần dot sourcing chỉ để thay đổi một biến môi trường trong cùng tiến trình PowerShell.

| Cách chạy từ PowerShell | Có tạo tiến trình PowerShell khác? | Tác động tới `$env:NAME` của tiến trình đang gọi |
| --- | --- | --- |
| `& { $env:NAME = 'x' }` | Không. | Có. |
| `& ./set-mode.ps1` | Không, khi gọi script PowerShell trong cùng host. | Có thể có. |
| `. ./set-mode.ps1` | Không. | Có thể có; đồng thời ảnh hưởng biến/function ở scope gọi. |
| `pwsh -File ./set-mode.ps1` | Có. | Không tự cập nhật. |
| `Start-Process pwsh ...` | Có. | Không tự cập nhật. |

Các câu lệnh thay đổi môi trường trong **script tin cậy** có tác dụng thật đối với tiến trình đang chạy; cần cân nhắc nếu script làm thay đổi `PATH` hoặc các biến quan trọng của phiên.

## 10. CMD và tệp batch trên Windows

CMD cũng làm việc với môi trường tiến trình, nhưng cú pháp của nó khác Bash và PowerShell.

Ví dụ từ cửa sổ `cmd.exe`:

```bat
@echo off
set "LESSON_MODE=development"
echo Parent before: %LESSON_MODE%

cmd /c "set LESSON_MODE=production && set LESSON_MODE"

echo Parent after: %LESSON_MODE%
```

Lệnh `cmd /c ...` chạy **một phiên CMD mới** rồi kết thúc. Trong phiên đó, biến được đổi thành `production`; khi quay về CMD cha, biến vẫn là `development`.

Nếu hai lệnh trên được viết trong một file batch và gọi như tệp batch trong **cùng tiến trình CMD**, thao tác `set` có thể thay đổi môi trường của CMD đang chạy batch, trừ khi bị giới hạn bởi các cơ chế như `setlocal`/`endlocal`. Đây là một khác biệt giữa việc gọi một batch script trong cùng CMD và việc tạo `cmd /c` mới.

```bat
@echo off
set "LESSON_MODE=parent"
setlocal
set "LESSON_MODE=temporary"
echo Inside setlocal: %LESSON_MODE%
endlocal
echo After endlocal: %LESSON_MODE%
```

`setlocal`/`endlocal` quản lý một **phạm vi môi trường trong phiên CMD**. Nó không biến CMD đang chạy thành một tiến trình riêng. Trong những khối lệnh có ngoặc và vòng lặp, việc mở rộng `%NAME%` của CMD diễn ra theo quy tắc parse, có thể dẫn tới đầu ra khác dự kiến; cần xét *delayed expansion* khi dùng các cấu trúc phức tạp.

## 11. Làm sao để con trả kết quả về cha?

Quy tắc “con không tự sửa môi trường cha” **không có nghĩa cha không thể nhận dữ liệu từ con**. Phải dùng một kênh trao đổi và để cha chủ động áp dụng kết quả.

### 11.1. Dùng stdout: cách đơn giản, rõ ràng

Ví dụ Bash cha lấy một giá trị do Bash con tính:

```bash
# Bên trong lệnh con, chỉ in giá trị ra stdout.
new_mode="$(bash -c 'printf "%s" "validated-staging"')"

# Chính Bash cha gán biến.
export LESSON_MODE="$new_mode"
printf 'Parent adopted: %s\n' "$LESSON_MODE"
```

Ở đây, giá trị đi từ con sang cha **qua stdout**, rồi **Bash cha** thực hiện lệnh `export`. Đó là lý do biến trong cha thay đổi; không có cập nhật môi trường ngược tự động.

Khi sử dụng command substitution trong script thực tế:

- Không trộn log với dữ liệu trả về trên stdout; có thể gửi log tới stderr.
- Kiểm tra mã thoát của lệnh con, nhất là khi kết quả có thể trống.
- Quoting giá trị khi gán và sử dụng; không diễn giải lại đầu ra như cú pháp shell bằng `eval`.
- Với dữ liệu nhiều trường, có thể dùng định dạng có cấu trúc và parser phù hợp thay vì chia chuỗi theo khoảng trắng.

### 11.2. Nhận dữ liệu trong PowerShell

```powershell
# Gọi một tiến trình mới, nhận đầu ra rồi chủ động gán trong cha.
$newMode = pwsh -NoProfile -Command 'Write-Output "validated-staging"'

if ($LASTEXITCODE -ne 0) {
    throw 'Child PowerShell failed'
}

$env:LESSON_MODE = $newMode
Write-Output "Parent adopted: $env:LESSON_MODE"
```

Ví dụ giả định đã cài PowerShell 7+ với lệnh `pwsh`. Nếu cần kết quả nhiều dòng, `$newMode` có thể là một tập giá trị; việc xác định schema đầu ra và kiểm tra kết quả là trách nhiệm của script cha.

### 11.3. Mã thoát, tệp kết quả và IPC

| Kênh kết quả | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| **Mã thoát** | Thành công/thất bại hoặc trạng thái nhỏ được quy ước. | Truyền thông tin ngắn, không phải cả tập biến. Trong Bash kiểm tra `$?`; trong PowerShell `$LASTEXITCODE` cho chương trình native gần nhất. |
| **stdout / pipe** | Trả chuỗi, dữ liệu có cấu trúc hoặc kết quả biến đổi. | Phải xác định định dạng và tách log khỏi dữ liệu. |
| **Tệp kết quả** | Trả nhiều giá trị hoặc dữ liệu lớn qua các bước xử lý. | Xác định đường dẫn, quyền, thời điểm đọc, dọn dữ liệu và bảo vệ thông tin nhạy cảm. |
| **Socket / IPC / API** | Tiến trình chạy lâu dài cần trao đổi hai chiều hoặc cập nhật theo thời gian thực. | Cần giao thức, xác thực và xử lý lỗi phù hợp. |
| **`source` script tin cậy trong Bash** | Muốn thay đổi trực tiếp trạng thái shell hiện tại. | Script chạy với đầy đủ quyền của shell hiện tại; không được coi là kênh nhận dữ liệu không tin cậy. |

Đối với kết quả do tiến trình con tạo, đừng tự động chạy `eval "$result"` hoặc `Invoke-Expression $result` để “nhập lại các lệnh export” từ đầu ra. Cách này biến dữ liệu thành mã lệnh và có thể thực thi nội dung không mong muốn.

## 12. Tình huống thực tế: script đặt PATH nhưng terminal không nhận

Bạn có tệp `setup-toolchain.sh`:

```bash
#!/usr/bin/env bash
export PATH="/opt/toolchain/bin:$PATH"
printf 'In setup script, PATH starts with: %s\n' "/opt/toolchain/bin"
```

Bạn chạy:

```bash
bash ./setup-toolchain.sh
command -v compiler
```

Nếu `compiler` chỉ nằm trong `/opt/toolchain/bin`, lệnh tìm chương trình ở Bash cha **chưa chắc tìm thấy**. Lý do: `PATH` được thêm trong **Bash con** đang chạy script, không được áp dụng cho Bash cha.

Nếu cần thay đổi phiên Bash hiện tại và tin cậy nội dung script, có thể chạy:

```bash
source ./setup-toolchain.sh
command -v compiler
```

Nhưng trước khi làm, hãy xác định thư mục `/opt/toolchain/bin` có tồn tại hay không, có đúng công cụ cần dùng hay không và có phù hợp với mục đích cấu hình phiên hiện tại không. `source` có thể gây tác động khác ngoài `PATH`.

**Phương án ít thay đổi trạng thái hơn:** Chạy trực tiếp một chương trình với `PATH` chỉ dành cho lần gọi đó:

```bash
PATH="/opt/toolchain/bin:$PATH" compiler --version
```

Ví dụ giả định `compiler` đã được cài ở nơi thích hợp. Cách này hữu ích khi bạn không muốn thay đổi `PATH` của cả phiên shell.

## 13. Terminal, SSH, CI/CD và container

### Phiên terminal và tệp khởi tạo

Nếu một terminal chạy Bash rồi mở thêm Bash con, giá trị được truyền khi tạo tiến trình có thể được Bash con nhận. Tuy nhiên, shell mới còn có thể đọc tệp khởi tạo tùy **login shell**, **interactive shell**, chế độ gọi và cấu hình. Điều đó có thể sửa giá trị trong **shell mới**, không có nghĩa shell cha tự được cập nhật.

Chỉnh `~/.bashrc`, `~/.profile` hoặc tệp cấu hình shell tương ứng chỉ tác động tới những phiên/kiểu khởi tạo có đọc tệp đó. Nó không tự thay đổi môi trường của mọi tiến trình đang chạy.

### SSH và máy từ xa

```bash
ssh example-host 'export LESSON_MODE=remote; printf "%s\n" "$LESSON_MODE"'
```

Đây là ví dụ cú pháp, yêu cầu máy đích và quyền SSH hợp lệ. Lệnh thực thi ở **môi trường từ xa**, không sửa biến trong terminal địa phương. Khi lệnh từ xa kết thúc, các thay đổi môi trường bên đó cũng không tự truyền trở về shell địa phương.

### CI/CD

Nhiều hệ thống CI chạy các **bước** hoặc **job** bằng những tiến trình/shell riêng. Ví dụ, lệnh `export LESSON_MODE=staging` ở một bước có thể không xuất hiện trong bước kế tiếp. Muốn truyền cấu hình giữa bước cần dùng cơ chế được nền tảng CI hỗ trợ, như biến đầu ra, tệp môi trường do hệ thống CI quy định hoặc artifact. Không suy rằng mọi câu lệnh trong cùng workflow có cùng một shell cha.

### Container

Môi trường được thiết lập khi tạo hoặc khởi chạy container ảnh hưởng tới những tiến trình được bắt đầu với cấu hình đó. Một tiến trình trong container gọi `export` chỉ sửa môi trường của nó và các tiến trình con mà nó khởi chạy sau này; không sửa ngược môi trường của máy chủ hoặc các tiến trình container khác.

## 14. Vì sao thay cấu hình hệ thống không đồng nghĩa sửa phiên hiện tại?

Trên Windows, một số công cụ có thể lưu biến môi trường ở **phạm vi người dùng hoặc máy** để các tiến trình được tạo trong tương lai sử dụng. Ví dụ, `setx` là công cụ thiết lập môi trường lâu dài theo quy tắc của Windows, nhưng **không sửa môi trường của cửa sổ CMD/PowerShell đang chạy**. Việc tiến trình mới có nhận giá trị đó ngay hay không còn phụ thuộc tiến trình khởi tạo nó và việc làm mới môi trường.

Trên Unix-like, sửa tệp cấu hình khởi động shell cũng không tự phát lệnh cập nhật tới các tiến trình đang sống. Mỗi tiến trình cần được tạo lại, tự đọc cấu hình mới hoặc được cập nhật qua cơ chế mà chương trình hỗ trợ.

Do đó phải phân biệt ba tầng:

1. **Giá trị trong tiến trình hiện tại** — đọc được ngay trong shell đang dùng.
2. **Giá trị mà tiến trình sẽ truyền cho con mới** — phụ thuộc trạng thái môi trường của tiến trình khởi chạy và cách nó tạo con.
3. **Giá trị lưu trong cấu hình lâu dài** — có thể ảnh hưởng phiên khác trong tương lai nhưng không tự thay đổi môi trường của các tiến trình đã chạy.

Nhầm lẫn ba tầng này dễ dẫn tới việc sửa `PATH` hoặc biến ứng dụng nhiều lần mà công cụ đang chạy vẫn giữ cấu hình cũ.

## 15. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`export` tạo biến toàn cục mà mọi tiến trình thấy ngay.” | `export` trong Bash đưa biến vào môi trường các lệnh/tiến trình con thích hợp, không phải bảng toàn cục của máy. |
| “Bash con sửa biến thì Bash cha sẽ lấy lại giá trị sau khi con kết thúc.” | Con thường không có kênh sửa ngược môi trường cha; cha phải chủ động nhận và gán. |
| “`source` và `bash script.sh` như nhau.” | `source` chạy trong shell hiện tại, còn `bash script.sh` tạo một Bash khác. |
| “Mọi lệnh bên trong PowerShell script đều chạy ở tiến trình con.” | Scriptblock và script `.ps1` thường chạy trong cùng tiến trình PowerShell; scope ngôn ngữ là vấn đề riêng. |
| “Biến PowerShell `$Mode` giống biến môi trường `$env:MODE`.” | `$Mode` là biến PowerShell theo scope; `$env:MODE` là môi trường tiến trình. |
| “Đổi `PATH` trong một script là đủ để shell tương tác tìm được công cụ.” | Điều này chỉ đúng nếu thay đổi xảy ra trong đúng shell/tiến trình cần sử dụng. |
| “Thay đổi `PATH` ở cha sẽ làm con đang chạy thay đổi ngay.” | Tiến trình con đã chạy có môi trường riêng; không tự nhận cập nhật sau khi được tạo. |
| “Muốn đưa biến từ con về thì chỉ cần `eval` đầu ra.” | `eval` có thể thực thi mã không tin cậy; dùng kênh dữ liệu với parser và gán biến tường minh. |

### Vấn đề bảo mật khi truyền biến

Không nên ghi token hoặc mật khẩu vào ví dụ học tập, stdout, nhật ký CI hay báo cáo chẩn đoán. Một số hệ thống có thể cho phép tiến trình hoặc tài khoản có quyền phù hợp quan sát một phần thông tin môi trường của tiến trình khác. Khi khởi chạy công cụ bên thứ ba, hãy cân nhắc giới hạn những biến nào được kế thừa; môi trường của tiến trình con không nên tự động nhận mọi bí mật nếu nó không cần dùng.

Đối với các lệnh nhận đường dẫn hoặc nội dung từ ngoài, dùng quoting đúng shell và truyền dữ liệu dưới dạng đối số thay vì xây dựng chuỗi lệnh rồi thực thi lại.

## 16. Bài tập thực hành

### Bài 1 — Dự đoán đầu ra của Bash

```bash
export X='one'
bash -c 'X=two; printf "child=%s\n" "$X"'
printf 'parent=%s\n' "$X"
```

**Hỏi:** Hai dòng kết quả là gì?

**Đáp án gợi ý:** `child=two` và `parent=one`. Tiến trình Bash con nhận `one` rồi sửa bản của nó thành `two`. Bash cha không thay đổi.

### Bài 2 — Phân biệt chưa `export` và đã `export`

```bash
unset LESSON_TEMP
LESSON_TEMP='visible-in-parent'
bash -c 'printf "child=<%s>\n" "${LESSON_TEMP-<unset>}"'
```

**Hỏi:** Vì sao con thường không in `visible-in-parent`? Sửa một bước để con nhận giá trị.

**Đáp án gợi ý:** Biến shell chưa được `export`, nên không có trong môi trường được truyền. Thêm `export LESSON_TEMP` trong Bash cha **trước** khi gọi Bash con.

### Bài 3 — `source` hay chương trình con?

Nội dung tệp `set-env.sh`:

```bash
export LESSON_PROJECT='demo'
```

**Hỏi:** Nếu muốn biến có trong Bash tương tác ngay sau khi tệp được chạy, chọn `bash ./set-env.sh` hay `source ./set-env.sh`?

**Đáp án gợi ý:** Chọn `source ./set-env.sh` nếu tệp **được kiểm tra và tin cậy**, vì nó chạy trong Bash hiện tại. `bash ./set-env.sh` chạy trong Bash con.

### Bài 4 — Subshell và nhóm lệnh

```bash
VALUE='start'
( VALUE='round' )
printf '%s\n' "$VALUE"
{ VALUE='brace'; }
printf '%s\n' "$VALUE"
```

**Hỏi:** Hai lần in là gì?

**Đáp án gợi ý:** `start` rồi `brace`. Nhóm ngoặc tròn tạo ngữ cảnh subshell, còn nhóm ngoặc nhọn chạy trong shell hiện tại trong ví dụ này.

### Bài 5 — Phân biệt PowerShell script scope và tiến trình con

Từ một PowerShell đang chạy, bạn gọi:

```powershell
$env:LESSON_MODE = 'development'
& { $env:LESSON_MODE = 'production' }
Write-Output $env:LESSON_MODE
```

**Hỏi:** Kết quả là gì? Nó có mâu thuẫn với nguyên tắc “con không sửa môi trường cha” không?

**Đáp án gợi ý:** `production`. Script block chạy trong **cùng tiến trình PowerShell**, vì vậy thay đổi `$env:...` có thể được quan sát sau lời gọi. Không có tiến trình con nào sửa ngược cha ở đây.

### Bài 6 — Trả kết quả về cha

Một chương trình con tính được tên nhánh phù hợp để build và in ra `release-test`. Bash cha muốn lưu vào `BUILD_BRANCH`.

**Hỏi:** Cách nào phù hợp hơn: (a) con gọi `export BUILD_BRANCH=release-test` và thoát, hay (b) cha lấy stdout từ con rồi tự gán `BUILD_BRANCH`?

**Đáp án gợi ý:** (b). Chương trình con chỉ cung cấp kết quả qua một kênh dữ liệu; Bash cha phải đọc, kiểm tra và tự gán giá trị, ví dụ `BUILD_BRANCH="$(command-that-prints-branch)"` rồi `export BUILD_BRANCH` nếu cần truyền cho tiến trình con tiếp theo.

## 17. Ghi nhớ

**Biến môi trường gắn với từng tiến trình.** Khi tạo tiến trình con, cha có thể truyền một tập biến làm môi trường ban đầu của con. Sau đó, `export`, `unset` hay gán biến trong con chỉ thay đổi trạng thái của con và những tiến trình con được tạo tiếp từ nó; **không tự sửa ngược môi trường cha**.

Trong Bash, `bash script.sh` khác với `source script.sh`; `(...)` khác `{ ...; }`. Trong PowerShell, cần phân biệt script scope với việc tạo tiến trình `pwsh` mới. Khi muốn nhận kết quả từ con, hãy để con xuất dữ liệu/mã thoát rõ ràng và để **cha chủ động cập nhật biến**. Đó là nền tảng giúp kiểm soát `PATH`, quoting, script, pipeline và mã thoát trong các quy trình tự động hóa an toàn.
