# Phân biệt chưa khai báo, giá trị rỗng và giá trị mặc định

> **Chương:** Biến và phạm vi
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi một script đọc biến `APP_PORT`, có ít nhất ba tình huống cần phân biệt: biến **chưa được gán**, biến **được gán nhưng có giá trị rỗng**, hoặc biến **chứa một giá trị cụ thể**. Script còn có thể quy định một **giá trị mặc định** để dùng khi không nhận được cấu hình phù hợp. Nếu gộp tất cả tình huống thành “biến không có giá trị”, chương trình dễ chọn sai cấu hình, bỏ qua dữ liệu người dùng cố ý để trống hoặc che giấu lỗi vận hành.

Bài học trình bày các trạng thái biến, quy tắc đặt mặc định và cách kiểm tra theo từng shell, tập trung vào **Bash** và **PowerShell**. Các ví dụ chỉ thao tác với biến thử nghiệm trong phiên hiện tại hoặc tiến trình con.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt biến chưa được gán (*unset*), chuỗi rỗng (*empty string*), chuỗi có nội dung và giá trị mặc định (*default/fallback*).
2. Sử dụng các toán tử mở rộng tham số trong Bash: `-`, `:-`, `=`, `:=`, `?`, `:?`, `+` và `:+`.
3. Kiểm tra sự tồn tại của biến mà không đánh đồng biến rỗng với biến chưa được gán.
4. Hiểu cách `set -u`, `export` và phạm vi tiến trình ảnh hưởng tới việc đọc biến.
5. Phân biệt biến không tồn tại, giá trị `$null` và chuỗi rỗng trong PowerShell; chọn cách dùng giá trị mặc định phù hợp.
6. Viết các bước cấu hình script rõ nghĩa, có kiểm tra lỗi và tương thích với shell mục tiêu.

## 2. Ba trạng thái cơ bản và “mặc định” nghĩa là gì?

Xem biến tên `MODE` trong một phiên Bash:

| Tình huống | Câu lệnh minh họa | Diễn giải |
| --- | --- | --- |
| **Chưa được gán** (*unset*) | `unset MODE` | Không có giá trị của `MODE` để mở rộng trong shell theo cách thông thường. |
| **Đã gán chuỗi rỗng** (*set but empty*) | `MODE=''` | Biến có tồn tại với giá trị là chuỗi dài 0 ký tự. |
| **Đã gán giá trị khác rỗng** | `MODE='production'` | Biến chứa chuỗi `production`. |

**Giá trị mặc định không phải một trạng thái vốn có của biến.** Nó là **quy tắc mà script hoặc ứng dụng áp dụng** khi dữ liệu đầu vào đáp ứng một điều kiện nhất định. Ví dụ:

- “Nếu chưa gán `MODE`, hãy dùng `development`.”
- “Nếu `MODE` chưa gán **hoặc** rỗng, hãy dùng `development`.”
- “Nếu `MODE` thiếu hoặc rỗng, báo lỗi vì đây là cấu hình bắt buộc.”

Ba quy tắc trên có kết quả khác nhau. Người viết script cần quyết định loại nào phản ánh đúng yêu cầu, thay vì tự động chọn một cú pháp quen tay.

### Những giá trị dễ bị hiểu nhầm

```text
MODE chưa được gán      -> unset
MODE=''                 -> rỗng (0 ký tự)
MODE=' '                -> một dấu cách, không rỗng
MODE='0'                -> một ký tự "0", không rỗng
MODE='false'            -> chuỗi "false", không rỗng
MODE='development'      -> chuỗi cụ thể
```

Shell không tự suy ra chuỗi `false` có nghĩa Boolean `false` cho mọi chương trình. Khi giá trị được lấy từ biến môi trường, nó thường là **chuỗi** và ứng dụng cần quy định cách diễn giải giá trị đó.

## 3. Bash: kiểm tra biến chưa gán và biến rỗng

Trong Bash, `unset NAME` loại bỏ giá trị của biến, còn `NAME=''` gán một chuỗi rỗng. Để kiểm tra, không nên chỉ in biến ra màn hình: cả hai tình huống đều có thể hiển thị một dòng trắng.

```bash
# Ví dụ an toàn: chỉ dùng tên biến của bài thực hành.
unset DEMO_VALUE
if [[ -v DEMO_VALUE ]]; then
    printf 'DEMO_VALUE da co gia tri duoc gan\n'
else
    printf 'DEMO_VALUE chua duoc gan\n'
fi

DEMO_VALUE=''
if [[ -v DEMO_VALUE ]]; then
    printf 'DEMO_VALUE da duoc gan, co the rong\n'
fi

if [[ -z "$DEMO_VALUE" ]]; then
    printf 'Do dai chuoi la 0\n'
fi

DEMO_VALUE='ready'
if [[ -n "$DEMO_VALUE" ]]; then
    printf 'Chuoi khac rong: %s\n' "$DEMO_VALUE"
fi
```

Ở đây:

- `[[ -v DEMO_VALUE ]]` kiểm tra biến Bash có giá trị đã được gán hay chưa; với biến scalar thông thường, đây là cách phân biệt `unset` với chuỗi rỗng.
- `[[ -z "$DEMO_VALUE" ]]` kiểm tra **độ dài chuỗi bằng 0**; nếu chưa gán biến và không bật chế độ lỗi biến thiếu, nó cũng thường trả đúng.
- `[[ -n "$DEMO_VALUE" ]]` kiểm tra **độ dài chuỗi lớn hơn 0**.

Đừng dùng riêng `-z` nếu yêu cầu nghiệp vụ là “biến có được người dùng cung cấp hay không”. Dưới chế độ `set -u`, việc đọc trực tiếp `"$DEMO_VALUE"` khi biến chưa gán có thể làm script dừng do lỗi *unbound variable*; phần tiếp theo trình bày cách kiểm tra an toàn.

### Cách nhận biết biến có được gán bằng parameter expansion

Bash hỗ trợ toán tử `+` trong cú pháp mở rộng biến:

```bash
unset DEMO_VALUE
printf 'Unset marker: <%s>\n' "${DEMO_VALUE+x}"

DEMO_VALUE=''
printf 'Empty marker: <%s>\n' "${DEMO_VALUE+x}"

DEMO_VALUE='ready'
printf 'Nonempty marker: <%s>\n' "${DEMO_VALUE+x}"
```

Kết quả lần lượt là `<>`, `<x>` và `<x>`. Dấu `x` chỉ là **giá trị đánh dấu do người viết chọn**: nó xuất hiện khi tham số đã được gán, kể cả khi chuỗi thực tế rỗng.

```mermaid
flowchart TD
    A["Đọc cấu hình MODE"] --> B{"Biến đã được gán?"}
    B -->|Không| C["Trạng thái: unset"]
    B -->|Có| D{"Chuỗi có độ dài 0?"}
    D -->|Có| E["Trạng thái: empty"]
    D -->|Không| F["Trạng thái: nonempty"]
    C --> G["Áp dụng chính sách cấu hình"]
    E --> G
    F --> G
```

## 4. Bash: hai toán tử mặc định dễ nhầm nhất

Bash cho phép cung cấp giá trị dự phòng **chỉ khi biến chưa được gán**, hoặc **khi biến chưa được gán hoặc rỗng**.

```bash
# Dùng fallback khi MODE chưa được gán.
printf '%s\n' "${MODE-development}"

# Dùng fallback khi MODE chưa được gán HOẶC có chuỗi rỗng.
printf '%s\n' "${MODE:-development}"
```

Khác biệt nằm ở dấu hai chấm `:`:

| Trạng thái của `MODE` | `${MODE-development}` | `${MODE:-development}` |
| --- | --- | --- |
| Chưa gán / `unset MODE` | `development` | `development` |
| `MODE=''` | Chuỗi rỗng | `development` |
| `MODE='production'` | `production` | `production` |

**Không có dấu hai chấm**: xét trường hợp biến **chưa được gán**. **Có dấu hai chấm**: xét trường hợp **chưa gán hoặc gán chuỗi rỗng**.

Cả hai biểu thức trên chỉ trả về chuỗi mở rộng; chúng **không tự đặt giá trị mới cho `MODE`**.

### Thí nghiệm kiểm tra đủ ba trạng thái

```bash
#!/usr/bin/env bash

show() {
    printf 'No colon: <%s> | With colon: <%s>\n' \
        "${MODE-development}" "${MODE:-development}"
}

unset MODE
show

MODE=''
show

MODE='production'
show
```

Kết quả dự kiến:

```text
No colon: <development> | With colon: <development>
No colon: <> | With colon: <development>
No colon: <production> | With colon: <production>
```

> **Lưu ý:** Biểu thức `${MODE:-development}` không phải cú pháp PowerShell; hãy xác định đúng shell trước khi dùng.

## 5. Bash: toàn bộ nhóm toán tử liên quan

Với biến scalar `X` và chuỗi mẫu `fallback` hoặc `alternative`, Bash có các biến thể sau:

| Cú pháp | Khi nào áp dụng phần sau toán tử? | Có gán lại `X`? |
| --- | --- | --- |
| `${X-fallback}` | Chỉ khi `X` chưa được gán. | Không. |
| `${X:-fallback}` | Khi `X` chưa gán **hoặc** rỗng. | Không. |
| `${X=fallback}` | Chỉ khi `X` chưa được gán. | **Có**, gán `fallback` cho `X`. |
| `${X:=fallback}` | Khi `X` chưa gán **hoặc** rỗng. | **Có**, gán `fallback` cho `X`. |
| `${X?message}` | Báo lỗi khi `X` chưa được gán. | Không. |
| `${X:?message}` | Báo lỗi khi `X` chưa gán **hoặc** rỗng. | Không. |
| `${X+alternative}` | Xuất `alternative` nếu `X` đã được gán (kể cả rỗng). | Không. |
| `${X:+alternative}` | Xuất `alternative` nếu `X` đã gán **và không rỗng**. | Không. |

Với một số loại tham số đặc biệt (chẳng hạn tham số vị trí), cú pháp gán `=`/`:=` không được dùng theo cách gán biến thường. Bảng tập trung vào **biến scalar có thể gán** trong Bash.

### Bảng kết quả khi không có và có dấu hai chấm

Để dễ nhớ hai toán tử `+` và `:+`:

| Trạng thái `X` | `${X+yes}` | `${X:+yes}` |
| --- | --- | --- |
| Chưa gán | Rỗng | Rỗng |
| `X=''` | `yes` | Rỗng |
| `X='abc'` | `yes` | `yes` |

Và hai toán tử `?`, `:?` phục vụ kiểm tra dữ liệu bắt buộc:

| Trạng thái `X` | `${X?required}` | `${X:?required}` |
| --- | --- | --- |
| Chưa gán | Báo lỗi | Báo lỗi |
| `X=''` | Hợp lệ, trả chuỗi rỗng | Báo lỗi |
| `X='abc'` | Trả `abc` | Trả `abc` |

Với Bash chạy script không tương tác, lỗi mở rộng tham số kiểu này thường làm script dừng. Trong phiên tương tác, shell có thể tiếp tục nhận lệnh sau khi thông báo lỗi; không nên suy từ đó rằng script tự động hóa sẽ chạy tiếp.

## 6. Giá trị mặc định chỉ dùng tạm hay lưu vào biến?

So sánh:

```bash
unset RETRIES

# Chỉ sử dụng giá trị fallback ở lệnh này.
printf 'Gia tri hien thi: %s\n' "${RETRIES:-3}"
if [[ -v RETRIES ]]; then
    printf 'RETRIES da co gia tri\n'
else
    printf 'RETRIES van chua duoc gan\n'
fi

# Gán vào biến nếu chưa gán hoặc rỗng.
: "${RETRIES:=3}"
printf 'RETRIES sau phep gan mac dinh: %s\n' "$RETRIES"
```

Dấu hai chấm đứng đầu lệnh `:` là **lệnh builtin không thực hiện tác vụ hữu hình**, nhưng các biểu thức mở rộng đối số vẫn được Bash xử lý trước khi chạy. Vì vậy `: "${RETRIES:=3}"` là cách phổ biến để đảm bảo biến đã được gán giá trị mặc định.

Phân biệt hai nhu cầu:

- **Dùng fallback cho một phép tính:** `${RETRIES:-3}` giúp giữ nguyên giá trị gốc, thích hợp nếu không muốn thay đổi trạng thái phiên.
- **Chuẩn hóa biến cho các bước phía sau:** `${RETRIES:=3}` ghi lại giá trị, giúp các lệnh tiếp theo sử dụng một giá trị đã xác định.

**Đừng tự gán mặc định cho mọi biến.** Có những tham số như đường dẫn triển khai hoặc tên môi trường production cần yêu cầu cung cấp rõ ràng, vì chọn một giá trị mặc định sai có thể khiến script thao tác nhầm nơi.

### Bắt buộc người dùng cung cấp cấu hình

```bash
#!/usr/bin/env bash

# Không in nội dung nhạy cảm; chỉ yêu cầu biến tồn tại và không rỗng.
: "${DEPLOY_TARGET:?Can thiet lap DEPLOY_TARGET va khong de rong}"

printf 'Da nhan duoc ten dich trien khai\n'
```

Khi biến không hợp lệ, Bash hiển thị thông báo lỗi và script không tương tác dừng trước khi đi đến câu lệnh tiếp theo. Ví dụ chỉ in xác nhận, chưa triển khai gì. Với tham số cần **cho phép rỗng nhưng không được thiếu**, hãy cân nhắc biến thể `${DEPLOY_TARGET?message}` hoặc kiểm tra tường minh.

## 7. Biến chưa gán và `set -u` trong Bash

`set -u` (hay `set -o nounset`) làm Bash báo lỗi khi mở rộng nhiều biến chưa được gán bằng cách đọc trực tiếp. Chế độ này giúp phát hiện lỗi gõ sai tên biến trong script, nhưng cũng đòi hỏi xử lý biến tùy chọn cẩn thận.

```bash
#!/usr/bin/env bash
set -u

unset OPTIONAL_LABEL

# Đọc trực tiếp "$OPTIONAL_LABEL" sẽ lỗi khi chưa được gán.
# Thay vào đó, cung cấp fallback tường minh:
printf 'Label: <%s>\n' "${OPTIONAL_LABEL-}"

if [[ -v OPTIONAL_LABEL ]]; then
    printf 'Bien co duoc gan\n'
else
    printf 'Bien chua duoc gan\n'
fi

# Chỉ dùng giá trị mặc định khi chưa gán hoặc rỗng.
printf 'Label de hien thi: <%s>\n' "${OPTIONAL_LABEL:-none}"
```

Lưu ý `set -u` là cơ chế của **Bash** và các shell hỗ trợ tùy chọn tương ứng, không phải cú pháp chung của PowerShell. Dưới `nounset`, dùng `${VAR-}` hoặc `${VAR:-}` cho biến tùy chọn, thay vì tắt kiểm tra lỗi trên toàn script chỉ vì một biến có thể thiếu.

### Truyền đối số vị trí cũng gặp tình huống tương tự

Với script Bash, `$1` là đối số vị trí thứ nhất. Nếu script không có đối số đó, việc đọc `"$1"` dưới `set -u` có thể gây lỗi. Có thể viết:

```bash
#!/usr/bin/env bash
set -u

# Không có đối số hoặc đối số đầu tiên rỗng đều dùng guest.
name="${1:-guest}"

# Dấu '-' không kèm ':' chỉ fallback khi thiếu đối số.
first_arg="${1-guest}"

printf 'Name=%s | First=%s\n' "$name" "$first_arg"
```

Nếu chạy `bash demo.sh ""`, đối số thứ nhất **có mặt nhưng rỗng**: `name` là `guest`, còn `first_arg` là chuỗi rỗng.

## 8. Phạm vi biến shell và biến môi trường

Một biến trong Bash không tự động trở thành biến môi trường của tiến trình con. Muốn chương trình con nhận giá trị, thường cần `export` hoặc gán môi trường cho đúng lệnh gọi.

```bash
#!/usr/bin/env bash

unset DEMO_FLAG

# Dòng sau kiểm tra trong Bash con: biến chưa được truyền.
bash -c 'printf "Child before export: <%s>\n" "${DEMO_FLAG-unset}"'

DEMO_FLAG=''
export DEMO_FLAG

# Biến có trong môi trường nhưng chứa chuỗi rỗng.
bash -c '
    if [[ -v DEMO_FLAG ]]; then
        printf "Child after export: set, value=<%s>\n" "$DEMO_FLAG"
    else
        printf "Child after export: unset\n"
    fi
'

unset DEMO_FLAG

bash -c 'printf "Child after unset: <%s>\n" "${DEMO_FLAG-unset}"'
```

Kết quả dự kiến:

```text
Child before export: <unset>
Child after export: set, value=<>
Child after unset: <unset>
```

**Điểm khác biệt:** `export DEMO_FLAG=''` cung cấp biến môi trường **có tên và giá trị rỗng** cho Bash con, còn `unset DEMO_FLAG` loại bỏ biến đó khỏi môi trường được truyền trong tình huống thông thường.

Một ứng dụng đọc biến môi trường có thể xử lý hai trường hợp này khác nhau. Ví dụ, cấu hình “biến không tồn tại thì dùng giá trị hệ thống” khác cấu hình “người dùng cố tình đặt rỗng để vô hiệu hóa tính năng”. Do đó phải kiểm tra hợp đồng cấu hình của ứng dụng, không suy rằng rỗng và thiếu luôn tương đương.

### Phạm vi theo tiến trình

```mermaid
flowchart TD
    P["Bash cha: APP_MODE='' đã export"] -->|Tạo tiến trình con| C["Bash con nhận APP_MODE=''"]
    C -->|Đổi APP_MODE='debug'| M["Giá trị trong tiến trình con thay đổi"]
    M -.-> N["Bash cha vẫn giữ APP_MODE=''"]
    P -->|unset APP_MODE sau đó| U["Chỉ thay đổi môi trường của Bash cha và tiến trình con tạo sau này"]
```

Mỗi tiến trình có môi trường riêng tại thời điểm tạo, có thể được thay đổi trong tiến trình đó. Tiến trình con thông thường **không sửa ngược** biến trong shell cha. Ngoài ra, Bash còn có biến `local` trong function và các quy tắc phạm vi riêng; đây là một khía cạnh khác với việc biến có được `export` sang tiến trình con hay không.

### Đừng thử với biến điều khiển hệ thống nếu không cần

Khi thực hành, hãy dùng `DEMO_*` hoặc tên riêng, **không tự đặt rỗng** các biến như `PATH`, `HOME` hay những biến chứa thông tin bí mật. Ví dụ, `PATH=''` có thể làm shell không tìm được chương trình bên ngoài theo tên. Việc in trực tiếp mật khẩu hoặc token qua `printf` cũng có thể làm lộ chúng trong terminal hoặc log CI.

## 9. PowerShell: chưa tồn tại, `$null` và chuỗi rỗng

PowerShell khác Bash ở điểm quan trọng: biến có thể mang đối tượng và giá trị đặc biệt **`$null`**. Cần tách ba câu hỏi:

1. **Biến đã được tạo trong phạm vi đang xét chưa?**
2. **Nếu có, giá trị của biến có phải `$null` không?**
3. **Nếu là chuỗi, chuỗi đó có độ dài bằng 0 không?**

Một biến PowerShell **chưa tồn tại** thường cho ra `$null` khi đọc trong chế độ thông thường, nhưng một biến **đã tồn tại và được gán `$null`** cũng cho ra giá trị đó. Do vậy, chỉ kiểm tra `$null -eq $value` là **chưa đủ** để kết luận biến chưa được khai báo.

### Quan sát bằng `Get-Variable`

```powershell
# Ví dụ trong cùng phạm vi PowerShell, chỉ dùng biến thử nghiệm.
Remove-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue

$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "Ban dau co bien? $($null -ne $found)"

$DemoValue = ''
$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "Sau khi gan rong, co bien? $($null -ne $found)"
Write-Output "La chuoi rong? $($DemoValue -ceq '')"

$DemoValue = $null
$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "Sau khi gan null, co bien? $($null -ne $found)"
Write-Output "Gia tri la null? $($null -eq $DemoValue)"
```

Kết quả logic:

| Tình huống PowerShell | `Get-Variable -Scope Local` tìm thấy? | Giá trị so với `$null` | So sánh với `''` |
| --- | --- | --- | --- |
| Chưa tạo biến `DemoValue` | Không | Đọc biến vắng mặt thường cho `$null` trong chế độ thông thường. | Không dùng kết quả so sánh này để kết luận biến có tồn tại. |
| `$DemoValue = ''` | Có | Khác `$null`. | Bằng chuỗi rỗng. |
| `$DemoValue = $null` | Có | Bằng `$null`. | Không đồng nghĩa với chuỗi rỗng. |
| `$DemoValue = 'ready'` | Có | Khác `$null`. | Khác chuỗi rỗng. |

Trong PowerShell, `Get-Variable` có thể tìm biến ở nhiều phạm vi; `-Scope Local` ở ví dụ giúp kiểm tra **phạm vi hiện tại**. Nếu cố ý muốn nhận biến được thừa hưởng từ phạm vi cha, cần thiết kế phạm vi truy vấn phù hợp.

**Chế độ nghiêm ngặt:** Khi bật `Set-StrictMode`, việc đọc biến chưa được khởi tạo có thể báo lỗi thay vì trả `$null`. Dùng `Get-Variable ... -ErrorAction SilentlyContinue` để kiểm tra sự tồn tại khi cần, tránh dựa vào đọc trực tiếp biến chưa chắc đã có.

### Không dùng Boolean để đoán “chưa có giá trị”

```powershell
$value = 0

if (-not $value) {
    Write-Output 'False-like value'
}
```

Điều kiện trên đúng với số `0`, nhưng `0` vẫn là **giá trị hợp lệ**. `$false` cũng vậy. Khi thiết kế cấu hình, “giá trị chuyển thành Boolean false” khác với “biến chưa được cung cấp” và khác với “chuỗi rỗng”.

## 10. PowerShell: cách dùng giá trị mặc định

### 10.1. Toán tử `??`: chỉ dự phòng khi `$null`

PowerShell 7 trở lên hỗ trợ toán tử *null-coalescing*:

```powershell
$name = $null
$displayName = $name ?? 'guest'
Write-Output $displayName   # guest

$name = ''
$displayName = $name ?? 'guest'
Write-Output "[$displayName]"  # [] (chuỗi rỗng được giữ nguyên)

$name = 'An'
$displayName = $name ?? 'guest'
Write-Output $displayName   # An
```

`??` dùng giá trị bên phải **khi giá trị bên trái là `$null`**. Nó không coi chuỗi rỗng là `$null`. Với biến chưa được tạo, việc đọc biến bên trái còn chịu ảnh hưởng của chế độ StrictMode, vì thế nếu cần phân biệt **được khai báo hay chưa**, hãy kiểm tra sự tồn tại trước.

PowerShell 7 cũng có `??=` để gán mặc định khi giá trị bên trái là `$null`:

```powershell
$retries = $null
$retries ??= 3
Write-Output $retries  # 3

$retries = 0
$retries ??= 3
Write-Output $retries  # 0, vì 0 không phải null
```

**Tương thích:** Windows PowerShell 5.1 **không hỗ trợ** `??` và `??=`. Khi script phải chạy trên PowerShell 5.1, có thể dùng điều kiện `if` thông thường.

### 10.2. Khi cả `$null` và chuỗi rỗng đều cần dự phòng

Với cấu hình được định nghĩa là chuỗi, dùng các hàm chuỗi của .NET:

```powershell
$name = ''

if ([string]::IsNullOrEmpty($name)) {
    $displayName = 'guest'
} else {
    $displayName = $name
}

Write-Output $displayName
```

Hàm `IsNullOrEmpty` trả đúng với `$null` hoặc chuỗi `''`. Nếu quy tắc nghiệp vụ coi chuỗi chỉ gồm khoảng trắng là không hợp lệ, có thể dùng `[string]::IsNullOrWhiteSpace($name)`.

Ví dụ:

| Giá trị `$name` | `$name ?? 'guest'` trên PowerShell 7+ | `IsNullOrEmpty` |
| --- | --- | --- |
| `$null` | `guest` | `True` |
| `''` | Rỗng | `True` |
| `' '` | Một dấu cách | `False` |
| `'0'` | `0` | `False` |

Lựa chọn kiểm tra nào là đúng phụ thuộc **ý nghĩa của trường cấu hình**, không chỉ cú pháp.

### 10.3. Giá trị mặc định của tham số và việc người gọi có truyền hay không

Trong PowerShell, một function có thể khai báo giá trị mặc định cho tham số:

```powershell
function Show-Mode {
    param(
        [AllowEmptyString()]
        [string] $Mode = 'development'
    )

    if ($PSBoundParameters.ContainsKey('Mode')) {
        Write-Output "Nguoi goi da truyen Mode=[$Mode]"
    } else {
        Write-Output "Nguoi goi khong truyen Mode; dang dung [$Mode]"
    }
}

Show-Mode
Show-Mode -Mode ''
Show-Mode -Mode 'production'
```

Ở đây `$PSBoundParameters.ContainsKey('Mode')` cho biết người gọi **có cung cấp đối số cho tham số** trong lời gọi function hay không. Đây là một câu hỏi khác với kiểm tra giá trị `$null` hoặc chuỗi rỗng. Thuộc tính `[AllowEmptyString()]` trong ví dụ thể hiện rõ rằng chuỗi rỗng là một đầu vào có chủ đích.

## 11. Biến môi trường trong PowerShell: phiên bản và hệ điều hành có ảnh hưởng

Biến PowerShell thông thường như `$DemoValue` không giống biến môi trường `$env:DEMO_VALUE`:

```powershell
# Biến PowerShell thông thường
$DemoValue = 'local'

# Biến môi trường của tiến trình
$env:DEMO_VALUE = 'environment'

Write-Output $DemoValue
Write-Output $env:DEMO_VALUE
```

Giá trị trong `$env:DEMO_VALUE` có thể được tiến trình con kế thừa khi PowerShell tạo tiến trình, còn `$DemoValue` thông thường không được chuyển qua cơ chế biến môi trường.

Để kiểm tra mục biến môi trường tồn tại trong provider `Env:` hay không, có thể dùng:

```powershell
if (Test-Path -LiteralPath 'Env:DEMO_VALUE') {
    Write-Output 'Co muc DEMO_VALUE trong provider Env:'
} else {
    Write-Output 'Khong tim thay muc DEMO_VALUE trong provider Env:'
}

# Chỉ xem thông tin thử nghiệm, không in secret.
Get-Item -LiteralPath 'Env:DEMO_VALUE' -ErrorAction SilentlyContinue
```

**Lưu ý về chuỗi rỗng:** Hành vi lưu một biến môi trường có giá trị `''` so với **xóa biến khỏi môi trường** có khác biệt giữa các phiên bản PowerShell và nền tảng; không nên giả định `$env:DEMO_VALUE = ''` luôn có cùng ngữ nghĩa trên Windows PowerShell 5.1 và PowerShell hiện đại. Nếu ứng dụng cần phân biệt “thiếu” và “rỗng” ở cấp tiến trình, hãy kiểm tra bằng `Test-Path Env:...` và thử nghiệm trên đúng phiên bản/nền tảng triển khai.

Trên Windows, môi trường tiến trình có thể khác môi trường đã lưu ở phạm vi người dùng hoặc máy. Thay một biến tại phiên PowerShell hiện tại không đồng nghĩa đã cập nhật biến môi trường vĩnh viễn cho các phiên khác.

## 12. Ghi chú khi dùng CMD và tệp batch trên Windows

CMD có cú pháp khác cả Bash lẫn PowerShell:

```bat
@echo off
set "DEMO_MODE=production"
echo %DEMO_MODE%

set "DEMO_MODE="
if defined DEMO_MODE (
    echo DEMO_MODE defined
) else (
    echo DEMO_MODE not defined
)
```

Trong CMD, câu lệnh `set "DEMO_MODE="` thường **xóa biến**, không tạo một biến môi trường có giá trị rỗng theo cùng cách ví dụ Bash. `if defined` kiểm tra biến có được định nghĩa trong môi trường CMD hay không. Biểu thức `%DEMO_MODE%` chịu quy tắc mở rộng biến theo thời điểm parse câu lệnh; bên trong các khối lệnh và vòng lặp, kết quả có thể khiến người mới hiểu sai nếu không xét *delayed expansion*.

Vì vậy, không nên chép bảng toán tử `${X:-default}` của Bash hay `??` của PowerShell sang batch script. Khi viết quy trình cho Windows, xác định rõ script thuộc **CMD/batch** hay **PowerShell**.

## 13. Mẫu cấu hình thực tế: khi nào giữ rỗng, khi nào dùng mặc định?

Giả sử ứng dụng dòng lệnh nhận ba biến:

| Biến | Ý nghĩa | Quy tắc mong muốn |
| --- | --- | --- |
| `APP_LABEL` | Nhãn hiển thị trong báo cáo. | Không được cung cấp thì dùng `service`; cung cấp rỗng thì **giữ rỗng** để không hiện nhãn. |
| `APP_PORT` | Cổng chạy thử, dạng chuỗi số. | Thiếu hoặc rỗng thì dùng `8080`; giá trị cụ thể cần được kiểm tra hợp lệ. |
| `DEPLOY_TARGET` | Tên môi trường triển khai. | **Bắt buộc** được cung cấp và không rỗng; không tự chọn mục tiêu triển khai. |

Script Bash minh họa cách biểu đạt ba chính sách:

```bash
#!/usr/bin/env bash
set -u

# APP_LABEL='' là lựa chọn hợp lệ và được giữ lại.
app_label="${APP_LABEL-service}"

# Thiếu hoặc rỗng đều dùng giá trị mặc định.
app_port="${APP_PORT:-8080}"

# Một tham số bắt buộc; lỗi rõ ràng nếu thiếu hoặc rỗng.
: "${DEPLOY_TARGET:?Phai cung cap DEPLOY_TARGET khong rong}"

# Kiểm tra APP_PORT chỉ chứa chữ số và nằm trong khoảng hợp lệ.
if [[ ! "$app_port" =~ ^[0-9]+$ ]]; then
    printf 'APP_PORT phai la chuoi so nguyen duong\n' >&2
    exit 2
fi

# Chuyển sang số theo hệ 10 để kiểm tra khoảng, tránh cách hiểu đặc biệt.
if (( 10#$app_port < 1 || 10#$app_port > 65535 )); then
    printf 'APP_PORT phai trong khoang 1..65535\n' >&2
    exit 2
fi

printf 'Label=<%s>, port=%s\n' "$app_label" "$app_port"
printf 'Da xac nhan ten dich trien khai khong rong\n'
```

Các lệnh minh họa **chỉ kiểm tra và in cấu hình không nhạy cảm**, không mở cổng hoặc triển khai ứng dụng. Để tránh việc đầu vào bị hiểu sai, kiểm tra chữ số xảy ra trước khi dùng phép toán số. Với những giá trị rất dài, biểu thức số học của Bash có giới hạn biểu diễn số nguyên; trong hệ thống thực tế nên giới hạn độ dài đầu vào trước khi chuyển kiểu số.

**Ghi chú về khoảng trắng:** `DEPLOY_TARGET='   '` là chuỗi **khác rỗng**, nên không bị `:?` từ chối. Nếu quy tắc yêu cầu ít nhất một ký tự không phải khoảng trắng, cần thêm kiểm tra riêng thay vì cho rằng “khác rỗng” luôn tương đương “hợp lệ”.

### Hai lỗi điển hình khi sử dụng fallback

**Lỗi 1 — Ghi đè rỗng có chủ ý**

```bash
APP_LABEL=''
label="${APP_LABEL:-service}"
# label = 'service', dù người dùng đã cố ý gửi chuỗi rỗng.
```

Nếu đặc tả cho phép rỗng để ẩn nhãn, cần dùng `${APP_LABEL-service}`.

**Lỗi 2 — Che giấu cấu hình bắt buộc bị thiếu**

```bash
unset DEPLOY_TARGET
target="${DEPLOY_TARGET:-production}"
# Script có thể âm thầm chọn production dù chưa được người dùng xác nhận.
```

Nếu đích triển khai là dữ liệu bắt buộc, cách phù hợp hơn là **báo lỗi** bằng `${DEPLOY_TARGET:?message}` và yêu cầu quy trình cung cấp rõ đích đến.

## 14. Các lỗi thường gặp khi đọc và so sánh biến

| Sai lầm | Vì sao nguy hiểm/sai lệch? | Hướng xử lý |
| --- | --- | --- |
| Chỉ `echo "$X"` rồi cho rằng biến tồn tại nếu không có lỗi. | Biến chưa gán và chuỗi rỗng đều có thể in trắng. | Dùng `[[ -v X ]]` hoặc `${X+x}` trong Bash khi cần kiểm tra đã gán. |
| Dùng `${X:-default}` cho mọi biến tùy chọn. | Cũng ghi đè **rỗng có chủ ý** trong biểu thức kết quả. | Chọn `-` nếu chỉ muốn fallback khi thiếu. |
| Dùng `${X-default}` với biến bắt buộc phải khác rỗng. | Biến `X=''` sẽ đi qua mà không báo lỗi. | Dùng `${X:?message}` nếu thiếu/rỗng đều không hợp lệ. |
| Đọc `"$X"` dưới `set -u` trước khi biết biến tồn tại. | Bash có thể dừng vì *unbound variable*. | Dùng `${X-}`, `${X:-...}` hoặc kiểm tra `[[ -v X ]]`. |
| Tưởng `${X:-default}` đã gán giá trị mới cho `X`. | Biểu thức không thay đổi biến. | Dùng `${X:=default}` khi muốn gán thật. |
| Tưởng `$null -eq $X` trong PowerShell chứng minh chưa khai báo. | Biến tồn tại nhưng gán `$null` cũng cho kết quả đúng. | Kiểm tra `Get-Variable` đúng phạm vi để biết sự tồn tại. |
| Dùng `if (-not $X)` cho cấu hình số hoặc Boolean. | `0` và `$false` có thể là giá trị hợp lệ. | Kiểm tra đúng `$null`, kiểu dữ liệu hoặc tham số có được cung cấp. |
| Gán giá trị rỗng vào `PATH` để thử fallback. | Có thể khiến shell không tìm chương trình và ảnh hưởng phiên hiện tại. | Dùng tên biến thử nghiệm không điều khiển hệ thống. |
| In mọi biến môi trường để gỡ lỗi. | Log có thể chứa token, mật khẩu hoặc thông tin riêng. | Chỉ in tên/trạng thái tồn tại và giá trị giả dùng để học. |

## 15. Bài tập tự kiểm tra

### Bài 1 — Điền kết quả trong Bash

Cho:

```bash
unset X
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
X=''
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
X='ok'
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
```

**Hỏi:** Ba dòng kết quả là gì?

**Đáp án gợi ý:** Lần lượt là `<default>|<default>`, `<>|<default>`, và `<ok>|<ok>`.

### Bài 2 — Phân biệt có gán và không gán

Cho `unset COUNT` và hai biểu thức:

```bash
printf '%s\n' "${COUNT:-5}"
: "${COUNT:=5}"
```

**Hỏi:** Biểu thức nào làm `COUNT` tồn tại để lệnh sau đọc được? Nếu `COUNT=''` trước khi chạy, điều gì xảy ra?

**Đáp án gợi ý:** `${COUNT:-5}` chỉ xuất ra giá trị dự phòng; `${COUNT:=5}` gán giá trị `5` cho biến khi unset hoặc rỗng. Nếu `COUNT=''`, cả hai biểu thức đều dùng `5`, nhưng chỉ biểu thức `:=` gán `5` vào biến.

### Bài 3 — Dùng `nounset`

Script dùng `set -u`, một biến `OPTIONAL_COLOR` có thể không được cung cấp.

**Hỏi:** Cách nào an toàn hơn nếu muốn giữ chuỗi rỗng khi chưa gán: `"$OPTIONAL_COLOR"` hay `"${OPTIONAL_COLOR-}"`?

**Đáp án gợi ý:** `"${OPTIONAL_COLOR-}"` an toàn với biến chưa được gán dưới `set -u`; đọc trực tiếp `"$OPTIONAL_COLOR"` có thể gây lỗi.

### Bài 4 — PowerShell: đã tạo nhưng bằng `$null`

Cho:

```powershell
$Demo = $null
Write-Output ($null -eq $Demo)
```

**Hỏi:** Kết quả `True` chứng minh `Demo` chưa được khai báo chưa?

**Đáp án gợi ý:** Không. Biến đã được tạo rồi gán `$null`; phải dùng `Get-Variable` với phạm vi phù hợp nếu cần phân biệt biến tồn tại và biến chưa tồn tại.

### Bài 5 — Một giá trị hợp lệ bằng `0`

Cho cấu hình retry count là số `0`, có nghĩa “không thử lại”. Trong PowerShell:

```powershell
$retries = 0
if (-not $retries) {
    $retries = 3
}
```

**Hỏi:** Vì sao cách viết này sai về mặt nghiệp vụ? Nên thay đổi ra sao?

**Đáp án gợi ý:** `-not 0` đúng theo quy tắc Boolean, khiến `0` bị ghi đè dù hợp lệ. Nếu chỉ dùng mặc định khi giá trị là `$null`, hãy dùng `if ($null -eq $retries) { $retries = 3 }` hoặc `??=` trên PowerShell 7+.

### Bài 6 — Thiết kế cấu hình

Một biến `REPORT_PREFIX` có ba ý nghĩa: chưa gán thì dùng `daily-`; rỗng thì không có tiền tố; khác rỗng thì sử dụng nguyên giá trị đã cung cấp.

**Hỏi:** Chọn `${REPORT_PREFIX-daily-}` hay `${REPORT_PREFIX:-daily-}` trong Bash?

**Đáp án gợi ý:** `${REPORT_PREFIX-daily-}` vì cần phân biệt **chưa gán** với **rỗng có chủ ý**.

## 16. Ghi nhớ

Trong Bash, `unset` và `X=''` là hai trạng thái khác nhau: một trạng thái **chưa được gán**, trạng thái còn lại **đã gán nhưng chuỗi rỗng**. `${X-default}` chỉ fallback khi chưa gán; `${X:-default}` fallback cả khi chưa gán hoặc rỗng; `${X:=default}` còn **gán lại biến**. Các biến bắt buộc thường nên được kiểm tra rõ ràng thay vì nhận fallback ngầm.

Trong PowerShell, phải phân biệt **biến tồn tại**, **giá trị `$null`**, và **chuỗi `''`**. `??` (PowerShell 7+) dự phòng khi `$null`, còn `[string]::IsNullOrEmpty` xử lý cả null lẫn rỗng. Khi tự động hóa, lựa chọn quy tắc dựa trên ý nghĩa cấu hình, kết hợp phạm vi biến, cách export sang tiến trình con, quoting và kiểm tra mã thoát để tránh lỗi khó phát hiện.
