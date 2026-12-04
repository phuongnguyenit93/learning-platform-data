# Ghép lệnh có điều kiện và ghép lệnh tuần tự

## 1. Mục tiêu và bài toán mở đầu

Một script tự động hóa thường cần nhiều bước: tạo thư mục, kiểm tra tệp, chạy chương trình, ghi kết quả rồi báo trạng thái. Nếu chọn sai toán tử nối lệnh, script có thể tiếp tục **dù bước trước thất bại**, hoặc bỏ qua lỗi của phần tử đầu pipeline.

Ví dụ, trong POSIX sh/Bash:

```sh
mkdir -p ./reports; printf 'Đã tới bước tiếp theo\n'
mkdir -p ./reports && printf 'Chỉ in khi mkdir thành công\n'
```

Dấu `;` biểu thị **ghép tuần tự**, còn `&&` biểu thị **ghép theo điều kiện thành công**. Chúng không thể thay thế tùy ý.

Bài học thuộc chương **Pipeline và ghép lệnh**, module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Kiến thức liên kết với shell, quoting, đường dẫn, biến môi trường, luồng vào/ra, pipeline, mã thoát, tiến trình và tự động hóa an toàn, dễ kiểm tra; phần lớn ví dụ dành cho POSIX sh/Bash, sau đó đối chiếu PowerShell và CMD.

Sau bài, bạn có thể phân biệt `;`, `&&`, `||`, `|` và `&`; hiểu mã thoát, short-circuit, thứ tự kết hợp, `pipefail`, `set -e`; đồng thời viết luồng xử lý lỗi rõ ràng thay vì ghép một chuỗi lệnh khó kiểm soát.

## 2. Các toán tử và cách nhìn tổng thể

| Cú pháp POSIX sh/Bash | Vai trò | B có chạy khi A thất bại? |
|---|---|---|
| `A; B` | Thực hiện A rồi xét thực hiện B | **Có**, nếu shell vẫn tiếp tục hoạt động |
| A rồi **xuống dòng** B | Hai lệnh tuần tự trong script | **Có**, trong chế độ shell bình thường |
| `A && B` | Chạy B chỉ khi A thành công | **Không** |
| `A || B` | Chạy B chỉ khi A thất bại | **Có**; không chạy nếu A thành công |
| `A | B` | Nối stdout của A sang stdin của B | Không phải toán tử ghép có điều kiện |
| `A &` | Bắt đầu A bất đồng bộ; shell không chờ A hoàn tất | Không phải toán tử kiểm tra kết quả |

**Điểm then chốt:** `&&` và `||` kiểm tra **exit status** của lệnh/pipeline bên trái, không kiểm tra stdout có rỗng hay không. Theo quy ước POSIX, mã **0** là thành công; mã **khác 0** thường cho biết thất bại hoặc tình trạng riêng của chương trình.

```mermaid
flowchart TD
    Start["Thực hiện A"] --> Test{"Mã thoát của A?"}
    Test -->|"0"| AndYes["A && B: chạy B"]
    Test -->|"khác 0"| AndNo["A && B: bỏ qua B"]
    Test -->|"0"| OrNo["A || B: bỏ qua B"]
    Test -->|"khác 0"| OrYes["A || B: chạy B"]
    Seq["A ; B"] --> Next["Xét thực hiện B sau A, không phụ thuộc exit status"]
```

Đây là mô hình của một danh sách lệnh thông thường. Trường hợp nhấn Ctrl+C, shell thoát, xảy ra lỗi cú pháp hoặc có tùy chọn tự dừng có thể khiến B không được thực thi ngay cả với `;`.

## 3. Ghép tuần tự: dấu `;` và xuống dòng

Với shell chưa bật `errexit`, hai đoạn sau đều tiếp tục sau `false`:

```sh
false
printf 'Vẫn chạy sau false\n'

false; printf 'Vẫn chạy sau dấu chấm phẩy\n'
```

`false` là một builtin/tiện ích trả trạng thái khác 0. Cả hai lệnh `printf` vẫn được gọi. Dấu `;` chỉ ngăn cách lệnh trong cùng danh sách, **không** có nghĩa “chỉ khi thành công”.

Ghép tuần tự phù hợp khi các bước độc lập:

```sh
pwd
date
```

Tuy nhiên, khi lệnh sau phụ thuộc vào lệnh trước, có thể rất nguy hiểm:

```sh
# KHÔNG chạy trên thư mục chứa dữ liệu thật
cd './workspace'; rm -f './temporary-output.txt'
```

Nếu `cd` thất bại, `rm` vẫn có thể xóa tệp ở **thư mục đang đứng ban đầu**. Có thể sửa bằng cách yêu cầu `cd` thành công trước:

```sh
cd './workspace' && printf 'Đã vào đúng workspace\n'
```

Hoặc kiểm tra tường minh trong **script**:

```sh
if ! cd './workspace'; then
    printf 'Không vào được workspace\n' >&2
    exit 1
fi
# Chỉ đặt thao tác phụ thuộc thư mục sau kiểm tra này.
```

`exit 1` kết thúc script/shell đang chạy; không vô tình nhập trực tiếp vào một phiên tương tác bạn muốn giữ mở.

## 4. Ghép khi thành công: `&&`

`A && B` thực hiện B **chỉ khi A trả 0** (*short-circuit*):

```sh
true && printf 'Có in dòng này\n'
false && printf 'Không in dòng này\n'
```

Thực hành với đường dẫn có dấu cách:

```sh
project='./demo project'
mkdir -p "$project" && cd "$project" && pwd
```

Nếu `mkdir` thất bại, `cd` và `pwd` không chạy trong danh sách đó. Nếu tạo thư mục thành công nhưng `cd` thất bại, `pwd` cũng bị bỏ qua. Quoting `"$project"` giữ đường dẫn thành một đối số.

`&&` **không kiểm tra** có bao nhiêu byte được in ra, cũng không kiểm tra dòng chữ “ERROR” trên stderr. Nó chỉ dựa trên **mã thoát**. Ứng dụng có thể in cảnh báo rồi trả 0, hoặc không in gì và trả mã khác 0.

## 5. Ghép khi thất bại: `||`

`A || B` chạy B **chỉ nếu A trả trạng thái khác 0**:

```sh
true || printf 'Không in\n'
false || printf 'Nhánh dự phòng được gọi\n'
```

Dùng để thông báo khi thiếu tệp:

```sh
test -f './config.env' || printf 'Thiếu config.env\n' >&2
```

Nhưng đây chỉ là **cảnh báo**. Nếu `printf` thành công, trạng thái của toàn danh sách có thể trở lại 0 dù cấu hình vẫn thiếu. Nếu thiếu tệp là lỗi buộc phải dừng, dùng:

```sh
if [ ! -f './config.env' ]; then
    printf 'Không tìm thấy config.env\n' >&2
    exit 1
fi
```

Với `grep -q`, trạng thái 0 nghĩa là có mẫu, 1 là không có mẫu, còn mã lớn hơn 1 thường biểu thị lỗi khác. Vì thế:

```sh
grep -q 'READY' './status.txt' || printf 'Không thấy READY hoặc không đọc được tệp\n' >&2
```

không phân biệt được “không khớp” với “lỗi truy cập”. Khi cần xử lý khác nhau, phải xem **mã thoát cụ thể** thay vì dùng một nhánh `||` chung.

## 6. Kết hợp `&&` và `||`: thứ tự không như AND/OR toán học

Trong POSIX sh/Bash, hai toán tử `&&` và `||` trong một danh sách AND-OR có **cùng mức ưu tiên** và liên kết **từ trái sang phải**. Điều này khác trực giác “AND luôn ưu tiên hơn OR” trong nhiều ngôn ngữ khác.

```sh
# Cách nhóm về mặt logic: (A && B) || C
A && B || C

# Cách nhóm về mặt logic: (A || B) && C
A || B && C
```

Ba tên `A`, `B`, `C` chỉ là **ký hiệu mô tả**, không phải tên chương trình cần chạy. Hãy thử với builtin có sẵn:

```sh
# true khiến nhánh || đầu không chạy, nhưng && vẫn được xét.
true || printf 'Nhánh dự phòng\n' && printf 'Bước cuối\n'

# false khiến nhánh && đầu bỏ qua, rồi || gọi phương án dự phòng.
false && printf 'Không được in\n' || printf 'Đã chạy nhánh dự phòng\n'
```

Kết quả:

```text
Bước cuối
Đã chạy nhánh dự phòng
```

### 6.1. Vì sao `A && B || C` không phải một `if/else` đầy đủ?

Xét:

```sh
true && false || printf 'C vẫn chạy\n'
```

A thành công, B **thất bại**, C vẫn chạy. Nhưng với cấu trúc:

```sh
if true; then
    false
else
    printf 'C không chạy trong ví dụ này\n'
fi
```

nhánh `else` không chạy khi điều kiện A thành công, dù lệnh trong nhánh `then` thất bại. **Hai cấu trúc không tương đương.**

| A | B (nếu chạy) | `A && B || C` có chạy C? |
|---|---|---|
| Thành công | Thành công | Không |
| Thành công | Thất bại | **Có** |
| Thất bại | Không chạy | **Có** |

Nếu ý nghĩa thực sự là “nếu điều kiện thì làm việc B, nếu không thì C”, hãy dùng `if/then/else`:

```sh
if [ -r './input.txt' ]; then
    printf 'Có quyền đọc tại thời điểm kiểm tra\n'
else
    printf 'Không đọc được tệp\n' >&2
fi
```

Kiểm tra quyền ở một thời điểm không bảo đảm việc đọc thật về sau chắc chắn thành công. Luôn xử lý lỗi từ thao tác chính.

## 7. Nhóm lệnh bằng ngoặc: làm rõ phạm vi và mã thoát

Trong POSIX sh/Bash, dấu ngoặc tròn và ngoặc nhọn có **tác dụng khác nhau**:

| Cú pháp | Nơi thực thi | Hệ quả |
|---|---|---|
| `( list )` | Trong **subshell** | `cd`, biến shell, `IFS` thay đổi trong nhóm không thay shell cha |
| `{ list; }` | Trong **shell hiện tại** | Các phép gán và `cd` có thể tiếp tục ảnh hưởng về sau |

Ví dụ nhóm trong subshell:

```sh
(
    cd './demo project' || exit 1
    printf 'Bên trong: %s\n' "$PWD"
)
printf 'Bên ngoài: %s\n' "$PWD"
```

Việc `cd` bên trong subshell không chuyển thư mục làm việc của shell cha. Ngược lại, nhóm ngoặc nhọn có thể chuyển hướng chung:

```sh
if [ -d './logs' ]; then
    {
        printf 'Bắt đầu kiểm tra\n'
        printf 'Đã đến cuối kiểm tra\n'
    } > scan.log
fi
```

Dấu `{` và `}` cần nằm đúng vị trí cú pháp (có khoảng trắng/dấu kết thúc lệnh); cần `;` hoặc newline trước `}`. Redirection `> scan.log` áp dụng lên **cả nhóm** và vẫn có thể cắt tệp trước khi các lệnh nhóm thực thi.

### Mã thoát của nhóm không tự tổng hợp mọi lỗi

```sh
{ false; true; } && printf 'Nhóm báo thành công\n'
```

Thông báo vẫn xuất hiện: nhóm có trạng thái của **lệnh cuối được thực hiện**, tức `true`, bằng 0. Không có quy tắc mặc định rằng cứ một lệnh trong nhóm thất bại thì cả nhóm thất bại. Với các bước phụ thuộc nhau, nối `&&` hoặc kiểm tra trạng thái riêng.

Để nhóm lại các toán tử điều kiện:

```sh
# Chỉ gọi nhóm B/C nếu A thành công
A && (B || C)

# Gọi C nếu A hoặc B thất bại
(A && B) || C
```

Ở đây các chữ cái là **placeholder cú pháp**; thay bằng lệnh thật khi áp dụng. Khi logic dài, `if` dễ hiểu và ít nhầm hơn một chuỗi ngoặc và toán tử.

## 8. Mã thoát, `$?` và phủ định trạng thái

Trạng thái thoát của lệnh/pipeline gần nhất được giữ trong `$?` trên POSIX sh/Bash:

```sh
grep -q 'READY' './status.txt'
status=$?
printf 'Mã grep: %s\n' "$status"
```

**Lưu mã ngay sau lệnh cần kiểm tra**. Các thao tác tiếp theo như `printf`, `test` hay một phép gán là lệnh mới có thể thay đổi `$?`.

Xử lý riêng ba nhóm trạng thái của `grep`:

```sh
grep -q 'READY' './status.txt'
status=$?
case "$status" in
    0) printf 'Đã sẵn sàng\n' ;;
    1) printf 'Không có dòng READY\n' ;;
    *) printf 'Lỗi grep, mã %s\n' "$status" >&2; exit "$status" ;;
esac
```

Chính tiện ích đích quy định ý nghĩa mã thoát. `grep` dùng 1 cho “không có khớp”; `diff` thường dùng 1 cho “có khác biệt”, còn một số công cụ Windows dùng bitmask. Không áp một chính sách “khác 0 luôn nghiêm trọng” cho mọi chương trình.

Phủ định trạng thái bằng `!`:

```sh
if ! grep -q 'ERROR' './app.log'; then
    printf 'Không tìm thấy ERROR hoặc grep gặp lỗi\n'
fi
```

`!` đảo kết quả thành công/thất bại của pipeline, **không tự phân biệt loại lỗi**. Nó không hoàn tác tác dụng phụ đã xảy ra trong lệnh.

## 9. Pipeline và điều kiện: cần biết trạng thái đang được kiểm tra

Pipeline dùng dấu `|` để đưa stdout của A vào stdin của B:

```sh
printf 'one\ntwo\n' | wc -l
```

Hai phần tử có thể chạy **đồng thời**. `|` không có ý nghĩa “B chỉ chạy khi A thành công”, khác hoàn toàn `||`.

Theo POSIX sh và Bash **mặc định**, trạng thái của pipeline là trạng thái **lệnh cuối** (nếu không có phép phủ định `!`). Thử:

```sh
false | true
printf 'Mã pipeline mặc định: %s\n' "$?"

false | true && printf 'Pipeline được coi là thành công\n'
```

Mã pipeline thường là 0, vì `true` ở cuối thành công. Do đó vế sau `&&` vẫn chạy, dù `false` trước đó trả 1. Khi lệnh đầu pipeline chịu trách nhiệm tạo dữ liệu quan trọng, điều này có thể che giấu lỗi.

### 9.1. Bash `pipefail`

Bash có tùy chọn `pipefail`: trạng thái pipeline trở thành trạng thái của **lệnh thất bại nằm xa bên phải nhất**, hoặc 0 nếu không có phần tử nào thất bại.

```bash
(
    set -o pipefail
    false | true
    printf 'Mã khi bật pipefail: %s\n' "$?"
)
```

Kết quả là 1. Subshell giúp không thay cấu hình của phiên ngoài. **Không giả định `pipefail` có trên mọi `/bin/sh`**: đó không phải yêu cầu phổ quát của POSIX sh.

Trong Bash, mảng `PIPESTATUS` ghi trạng thái **từng phần tử** pipeline ngay sau khi hoàn thành:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'Mã từng phần tử: %s\n' "${codes[*]}"
```

Kết quả thông thường là `1 0`. Cần lưu `PIPESTATUS` **ngay lập tức**; lệnh khác có thể cập nhật mảng. Đây là tính năng riêng của Bash.

**Ngoại lệ quan trọng:** Một chương trình đọc rất ít dữ liệu rồi kết thúc sớm, chẳng hạn `grep -q`, có thể đóng đầu đọc pipe trước khi chương trình phát dữ liệu ghi xong. Phía ghi có thể nhận `SIGPIPE`; với `pipefail`, pipeline có thể bị xem là thất bại dù `grep -q` đã thấy mẫu. Phải hiểu ý nghĩa từng công cụ thay vì mặc định mọi lỗi pipeline đều tương đương lỗi dữ liệu.

### 9.2. Độ ưu tiên của pipeline so với danh sách điều kiện

```sh
# Về logic: (command1 | command2) && command3
command1 | command2 && command3
```

Những tên `command1`... chỉ để minh họa cú pháp. Pipeline được kết hợp trước khi danh sách AND-OR quyết định có chạy `command3` không; trạng thái pipeline chịu quy tắc của shell, không nhất thiết phản ánh mọi phần tử.

## 10. `set -e` không thay xử lý lỗi tường minh

`set -e` (hay `errexit`) có thể khiến shell thoát khi **một số** lệnh không thành công. Nhưng cơ chế có những **ngoại lệ**: lệnh nằm trong điều kiện `if`/`while`, nhiều vị trí trong danh sách `&&`/`||`, các phần tử không cuối pipeline và lệnh bị phủ định bằng `!`.

```bash
#!/usr/bin/env bash
set -euo pipefail

if grep -q 'READY' './status.txt'; then
    printf 'Đã sẵn sàng\n'
else
    printf 'Chưa sẵn sàng hoặc không đọc được tệp\n' >&2
fi
```

Lệnh `grep` trong điều kiện `if` có thể trả khác 0 mà không làm script dừng ngay bởi `errexit`; nhờ vậy nhánh `else` chạy. Vẫn cần phân biệt “không khớp” và “lỗi đọc” nếu ý nghĩa nghiệp vụ khác nhau.

Không dùng `set -euo pipefail` nguyên xi trong POSIX `#!/bin/sh`: `pipefail` có thể không được hỗ trợ, còn `set -u` đòi hỏi quản lý biến chưa đặt. Hành vi `errexit` cũng có chi tiết khó đoán khi có hàm, subshell hoặc command substitution. Với thao tác quan trọng, dùng `if`, `case` và kiểm tra mã thoát rõ ràng.

## 11. Thiết kế chuỗi công việc có kiểm soát lỗi

### 11.1. Các bước phụ thuộc nhau: dừng ở lỗi đầu tiên

Một chuỗi ngắn có thể dùng `&&`:

```sh
# Ví dụ khi máy đã cài Git và đang trong repository phù hợp
git diff --check && git status --short
```

`git status` chỉ chạy nếu `git diff --check` trả 0. Với nhiều bước, code tường minh dễ chẩn đoán hơn một dòng kéo dài:

```sh
#!/bin/sh

if ! command -v git >/dev/null 2>&1; then
    printf 'Thiếu Git trong PATH\n' >&2
    exit 1
fi

if ! git diff --check; then
    printf 'Kiểm tra khoảng trắng/diff thất bại\n' >&2
    exit 1
fi

if ! git status --short; then
    printf 'Không đọc được trạng thái repository\n' >&2
    exit 1
fi

printf 'Hoàn thành kiểm tra\n'
```

`command -v` dùng để kiểm tra công cụ có thể được tìm qua shell hay không; `>/dev/null 2>&1` ẩn stdout/stderr. Các thao tác Git trên chỉ có ý nghĩa khi chạy trong repository thực. `if ! ...` phù hợp nếu chỉ cần nhị phân thành công/thất bại; khi cần **mã chính xác**, không đặt `!` che mất trạng thái gốc.

### 11.2. Cần biết chính xác bước nào thất bại

```sh
command_a
code_a=$?
if [ "$code_a" -ne 0 ]; then
    printf 'Bước A lỗi với mã %s\n' "$code_a" >&2
    exit "$code_a"
fi

command_b
code_b=$?
if [ "$code_b" -ne 0 ]; then
    printf 'Bước B lỗi với mã %s\n' "$code_b" >&2
    exit "$code_b"
fi
```

Các tên `command_a`, `command_b` là **placeholder**, phải thay bằng chương trình thực. Lưu ý các mã thoát shell thường được biểu diễn trong phạm vi 0–255 trên hệ POSIX, nhưng ý nghĩa từng giá trị phụ thuộc chương trình; không suy từ riêng một số rằng lỗi chắc thuộc loại gì.

### 11.3. Một thao tác lỗi nhưng vẫn muốn tiếp tục

Việc tiếp tục cần là quyết định **có chủ ý**, không phải hệ quả vô tình của dấu `;`. Ví dụ bạn muốn dọn một tệp tạm **nếu có** rồi đi tiếp:

```sh
if [ -f './temp.txt' ]; then
    rm -- './temp.txt' || {
        printf 'Không xóa được temp.txt\n' >&2
        exit 1
    }
fi
printf 'Đi tiếp sau khi xử lý tệp tạm\n'
```

Mẫu minh họa dùng `rm --` trên các hệ có hỗ trợ dấu kết thúc tùy chọn; nếu cần POSIX tuyệt đối trên mọi bản tiện ích, sử dụng tên đường dẫn `./temp.txt` và kiểm tra hỗ trợ của công cụ. Phần quan trọng là lỗi xóa tệp **không bị nuốt** bởi một lệnh thông báo thành công chạy sau đó.

### 11.4. `|| true` có thể che khuất lỗi

```sh
some_tool || true
printf 'Tiếp tục\n'
```

Mẫu này cố tình chuyển một trạng thái thất bại thành thành công cho cả danh sách AND-OR, nhưng sẽ bỏ qua **mọi loại lỗi**, kể cả lỗi thật mà script cần biết. Nếu chỉ được phép bỏ qua “không có kết quả”, hãy bắt **đúng mã đó**:

```sh
grep -q 'READY' './status.txt'
rc=$?
case "$rc" in
    0) printf 'Có READY\n' ;;
    1) printf 'Không có READY (chấp nhận được)\n' ;;
    *) printf 'Lỗi grep: %s\n' "$rc" >&2; exit "$rc" ;;
esac
```

## 12. Ghép lệnh không phải cơ chế transaction hay chạy nền

### 12.1. `&&` không bảo đảm dữ liệu vẫn nguyên khi A lỗi

Chỉ thử trên tệp mới tạo trong thư mục demo:

```sh
printf 'BAN GOC\n' > demo.txt

# KHÔNG dùng trên dữ liệu quan trọng:
cat demo.txt > demo.txt && printf 'Đã hoàn tất\n'
```

Shell thường **mở và cắt tệp đích ở `> demo.txt` trước khi `cat` thực sự đọc nội dung**. `cat` có thể trả 0 vì nó đã đọc một tệp rỗng thành công, khiến thông báo “Đã hoàn tất” vẫn được in. `&&` kiểm tra trạng thái chương trình, không kiểm tra tính đúng đắn của nội dung.

Để biến đổi tệp đã có, dùng **tệp tạm khác đường dẫn**, kiểm tra đầu ra và chỉ thay thế sau khi thành công. Ví dụ Bash + GNU utilities:

```bash
#!/usr/bin/env bash
set -euo pipefail

source='./input.txt'
dir=$(dirname -- "$source")
temp=$(mktemp "$dir/.edit.XXXXXXXX")
trap 'rm -f -- "$temp"' EXIT

if sed 's/old/new/g' "$source" > "$temp" && test -s "$temp"; then
    mv -f -- "$temp" "$source"
    trap - EXIT
else
    printf 'Biến đổi thất bại hoặc kết quả rỗng\n' >&2
    exit 1
fi
```

Đây là ví dụ **kết quả không được rỗng**; nếu tệp rỗng là kết quả hợp lệ, thay `test -s` bằng tiêu chí khác. `mktemp` tạo tệp tạm duy nhất; `trap` dọn khi script thoát. Việc đổi tên trong cùng hệ thống tệp thường có thể thay thế nguyên tử theo tên tệp, nhưng không mặc nhiên giữ quyền sở hữu, ACL, symlink, hard link hoặc bảo đảm dữ liệu đã được đồng bộ xuống đĩa. Cần backup/lock nếu quy trình yêu cầu.

### 12.2. `&` trong sh/Bash tạo công việc bất đồng bộ

```sh
sleep 1 &
pid=$!
printf 'Công việc chạy nền có PID %s\n' "$pid"

if wait "$pid"; then
    printf 'Công việc nền hoàn thành thành công\n'
else
    printf 'Công việc nền thất bại\n' >&2
fi
```

`&` không phải `&&`; shell không đợi lệnh nền hoàn tất để quyết định một lệnh sau khi không có `wait`. `$!` là PID của công việc nền phù hợp, và `wait` trả trạng thái hoàn tất của công việc được chờ. Với nhiều công việc nền, cần xác định PID, kết quả và xử lý lỗi cho từng công việc.

**Đừng nhầm với CMD:** ký hiệu `&` trên CMD nối lệnh **tuần tự**, không có nghĩa chạy nền như trong POSIX sh. Trong PowerShell, `&` là **call operator**, dùng để thực thi biểu thức lệnh/đường dẫn; cũng không có cùng ý nghĩa “chạy nền”.

## 13. PowerShell: dấu chấm phẩy, pipeline và điều kiện

PowerShell phân biệt **cmdlet** (nhận/trả đối tượng) với **native executable** (đọc tham số và mã thoát theo quy tắc riêng). Cú pháp nối lệnh còn phụ thuộc **phiên bản**.

### 13.1. Dấu `;` và pipeline `|`

Trong cả Windows PowerShell 5.1 và PowerShell 7:

```powershell
Write-Output 'Bước thứ nhất'; Write-Output 'Bước thứ hai'

Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object -ExpandProperty Name
```

Dấu `;` nối các statement để thực hiện theo thứ tự; `|` chuyển **đối tượng PowerShell** từ cmdlet này sang cmdlet khác. Pipeline PowerShell không nhất thiết là chuỗi byte stdout → stdin như pipeline native trên Unix; PowerShell có cơ chế stream, chuyển đổi và binding riêng.

### 13.2. `&&` và `||` chỉ có từ PowerShell 7

**PowerShell 7 trở lên** hỗ trợ *pipeline chain operators* `&&` và `||`:

```powershell
# Ví dụ máy Windows có where.exe và notepad.exe
where.exe notepad.exe && 'Đã tìm thấy chương trình'

# Mẫu chương trình native cố ý trả mã 1
cmd.exe /d /c 'exit /b 1' || 'Nhánh dự phòng chạy vì exit code khác 0'
```

Các toán tử này dựa trên trạng thái thành công/thất bại của **pipeline PowerShell trước đó**, được phản ánh qua `$?`. Với chương trình native, mã thoát thường quyết định thành công (0) hoặc thất bại (khác 0); với cmdlet, cơ chế báo lỗi PowerShell quyết định trạng thái. Chúng **không kiểm tra nội dung đối tượng trả về có phải `$true` hay không**.

Một bẫy quan trọng:

```powershell
# Test-Path chạy thành công và TRẢ GIÁ TRỊ $false nếu file không tồn tại.
Test-Path -LiteralPath '.\missing-example.txt' && 'Vẫn có thể in dòng này'
```

Nếu `Test-Path` chỉ trả `$false` mà **không gặp lỗi**, trạng thái pipeline vẫn là thành công và `&&` vẫn chạy. Muốn kiểm tra Boolean kết quả, dùng `if (Test-Path ...)`:

```powershell
if (Test-Path -LiteralPath '.\config.json' -PathType Leaf) {
    'Có config.json'
} else {
    'Thiếu config.json'
}
```

Không dùng `&&`/`||` trong **Windows PowerShell 5.1**: parser của phiên bản đó không hỗ trợ các pipeline chain operators này.

### 13.3. `$?`, `$LASTEXITCODE` và lỗi cmdlet

`$?` là Boolean trạng thái thành công của thao tác PowerShell gần nhất, có thể bị lệnh tiếp theo cập nhật; `$LASTEXITCODE` giữ **mã thoát số của chương trình native gần nhất** (với một số ngoại lệ script PowerShell). Lưu mã native ngay sau lời gọi:

```powershell
git.exe --version
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Git không chạy thành công: $code"
}
```

Đoạn trên yêu cầu đã cài Git. Cmdlet có thể phát sinh lỗi **non-terminating**, nên với tác vụ quan trọng, đặt `-ErrorAction Stop` cho cmdlet hỗ trợ và dùng `try/catch`:

```powershell
try {
    Get-Content -LiteralPath '.\config.txt' -ErrorAction Stop |
        Set-Content -LiteralPath '.\config-copy.txt' -ErrorAction Stop
    'Đọc và ghi thành công'
}
catch {
    Write-Error "Không xử lý được config.txt: $($_.Exception.Message)"
}
```

Đoạn này dùng **tệp đích khác nguồn** để không đọc và ghi đè cùng một file. Nếu `Set-Content` đã tạo một tệp rồi mới gặp lỗi thì `catch` không tự hoàn tác tác dụng phụ. Khi cần cập nhật tệp quan trọng, dùng tệp tạm và thay thế sau khi xác minh thành công.

### 13.4. Windows PowerShell 5.1: dùng `if` thay pipeline chain

Trong 5.1, thay vì viết `A && B`, hãy dùng:

```powershell
& where.exe notepad.exe
$code = $LASTEXITCODE
if ($code -eq 0) {
    'Đã tìm thấy notepad.exe'
} else {
    'Không tìm thấy hoặc where.exe bị lỗi'
}
```

Lệnh này có thể chạy trong PowerShell 7. Dùng `$?` ngay sau một cmdlet khi chỉ cần kiểm tra thành công/thất bại, hoặc dùng `try/catch` và `-ErrorAction Stop` khi cần xử lý lỗi tường minh.

## 14. Windows CMD: `&`, `&&`, `||` và `ERRORLEVEL`

Command Prompt (**CMD**) cũng có toán tử ghép tuần tự và có điều kiện, nhưng **không dùng dấu `;` làm toán tử tách lệnh** như POSIX sh/Bash hoặc PowerShell:

| CMD | Ý nghĩa |
|---|---|
| `A & B` | Chạy A rồi xét chạy B **không phụ thuộc** kết quả A |
| `A && B` | Chạy B nếu A **thành công** theo trạng thái CMD |
| `A || B` | Chạy B nếu A **thất bại** theo trạng thái CMD |
| `A | B` | Dùng pipe cho dữ liệu/tiến trình, **không** phải điều kiện |
| `A ; B` | Không phải cú pháp ghép tuần tự chuẩn của CMD |

Thử trong **CMD**, không nhập nguyên các lệnh này như cú pháp Bash:

```bat
ver & echo CMD da tiep tuc
where.exe notepad.exe >nul 2>&1 && echo Tim thay Notepad
where.exe some_program_that_does_not_exist_987654 >nul 2>&1 || echo Khong tim thay
```

`ver` thường thành công và in phiên bản Windows. `where.exe` là ứng dụng native Windows tìm chương trình; `>nul 2>&1` ẩn stdout/stderr trong ví dụ. Nếu ứng dụng được tìm thấy và `where.exe` trả 0, nhánh `&&` chạy; nếu không tìm thấy và trả khác 0, nhánh `||` chạy.

### 14.1. Điều khiển trong batch file

Khi một tệp `.bat` hoặc `.cmd` gọi một batch khác và muốn quay lại bước sau, dùng `call`:

```bat
@echo off
call build.cmd
if errorlevel 1 (
    echo Build that bai 1>&2
    exit /b 1
)

call test.cmd
if errorlevel 1 (
    echo Test that bai 1>&2
    exit /b 1
)

echo Cac buoc da hoan tat
```

Trong ví dụ này, `build.cmd` và `test.cmd` chỉ là tên minh họa, cần thay bằng batch thực sự. `call` giúp điều khiển quay trở lại sau khi batch con kết thúc. `exit /b 1` kết thúc script batch hiện tại với mã 1 mà không cố ý đóng phiên CMD tương tác đang gọi nó.

**Quan trọng:** trong CMD, `if errorlevel N` có nghĩa là mức trạng thái **lớn hơn hoặc bằng N**, không phải “bằng chính xác N”. Với công cụ có mã âm, mã bitmask hoặc quy ước thành công khác 0, không nên dùng `if errorlevel 1` như quy tắc thành công/thất bại duy nhất; cần đối chiếu đặc tả chương trình.

### 14.2. Mở rộng biến và ngoặc trong CMD

`%ERRORLEVEL%` là dạng mở rộng biến của CMD, nhưng có điểm dễ gây sai: trong một khối lệnh ngoặc tròn, các biểu thức `%VAR%` có thể bị **mở rộng lúc CMD phân tích cả khối**, trước khi các lệnh bên trong thay đổi giá trị.

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo Gia tri co the van la: %COUNT%
)
```

Vì vậy, đừng sao chép cách dùng `$?` từ Bash sang `%ERRORLEVEL%` trong một khối CMD rồi giả định luôn nhận được kết quả mới nhất. Khi cần truy cập các giá trị thay đổi trong khối, có thể xem xét `EnableDelayedExpansion` và `!VAR!`, đồng thời phải hiểu cách dấu `!` ảnh hưởng dữ liệu literal. Với flow lỗi đơn giản, đặt `if errorlevel` ngay sau `call` như ví dụ ở trên thường rõ ràng hơn.

**Chú ý quoting:** dấu `&`, `|`, `(`, `)`, `>` và dấu `^` có ý nghĩa trong CMD. Tránh nối đầu vào người dùng thành chuỗi rồi gửi qua `cmd.exe /c`. Khi cần gọi một `.exe` từ PowerShell, thường nên gọi trực tiếp và truyền các đối số riêng thay vì chồng thêm parser CMD.

## 15. Cùng một ký hiệu, khác ngôn ngữ shell

| Mục đích | POSIX sh / Bash | PowerShell 7+ | Windows PowerShell 5.1 | CMD |
|---|---|---|---|---|
| Tuần tự | `;` hoặc xuống dòng | `;` hoặc xuống dòng | `;` hoặc xuống dòng | `&` hoặc lệnh ở dòng kế tiếp |
| Chạy tiếp khi trước thành công | `&&` | `&&` | `if ($?) { ... }` hoặc kiểm tra native exit code | `&&` |
| Chạy tiếp khi trước thất bại | `||` | `||` | `if (-not $?) { ... }` hoặc `try/catch` | `||` |
| Truyền đầu ra cho lệnh khác | `|` cho stdout → stdin | `|` thường qua pipeline đối tượng; native có hành vi stream riêng | Tương tự PowerShell qua pipeline đối tượng | `|` cho pipeline CMD |
| Mã trạng thái gần nhất | `$?` (số) | `$?` (Boolean); native: `$LASTEXITCODE` | Tương tự, có khác biệt phiên bản | `ERRORLEVEL` / `%ERRORLEVEL%` |
| Dấu `&` | Thực thi nền trong danh sách | Call operator `&` để gọi lệnh/biểu thức | Call operator `&` | Ghép lệnh tuần tự |
| Gộp logic nhiều nhánh | `if ...; then ...; else ...; fi` | `if (...) { ... } else { ... }` | Tương tự PowerShell | `if errorlevel`, `if ... (...) else (...)` |

Điểm dễ nhầm nhất: `&&` trông giống nhau trên Bash, PowerShell 7 và CMD, nhưng **định nghĩa thành công của lệnh đích**, cách pipeline gộp trạng thái và cách xử lý lỗi có thể khác nhau. **PowerShell 5.1 không hiểu cú pháp `&&`/`||`**, còn `&` trên ba họ shell mang **ba ý nghĩa khác nhau**.

## 16. Những lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân | Cách làm đúng hơn |
|---|---|---|
| Script chạy bước B dù A lỗi | Dùng `;` giữa hai bước phụ thuộc | Dùng `A && B` hoặc `if` với xử lý lỗi |
| Vế C chạy dù A đúng | Dùng `A && B || C` trong khi B lỗi | Dùng `if A; then B; else C; fi` |
| Lệnh đầu pipeline lỗi mà nhánh `&&` vẫn chạy | Pipeline mặc định chỉ trả trạng thái lệnh cuối | Bash `pipefail` khi phù hợp hoặc kiểm tra riêng từng bước |
| Nhánh `||` phân loại nhầm “không tìm thấy” thành lỗi hệ thống | Dựa duy nhất vào trạng thái 0/khác 0 | Đọc mã thoát riêng của chương trình |
| `set -e` không dừng khi lệnh trong `if` thất bại | Ngoại lệ của `errexit` | Xử lý nhánh điều kiện rõ ràng |
| Script thông báo thành công dù dữ liệu đã mất | `>` có thể cắt tệp trước khi lệnh chạy | Ghi tệp tạm, xác minh rồi thay thế |
| Dùng `A && B` trong PowerShell 5.1 báo lỗi cú pháp | Cú pháp chỉ có từ PowerShell 7 | Sử dụng `if`, `$?` hoặc mã native |
| `Test-Path` trả `$false` mà nhánh PowerShell `&&` vẫn chạy | Cmdlet chạy thành công; đối tượng Boolean false không phải trạng thái lỗi | `if (Test-Path ...)` |
| Viết `A; B` trên CMD không hoạt động như Bash | CMD dùng `&` để nối tuần tự | Dùng syntax của CMD hoặc chuyển sang PowerShell |
| Đếm sai mã thoát trong nhóm `(...)` của CMD | `%ERRORLEVEL%` có thể được mở rộng trước khi chạy lệnh bên trong | Kiểm tra `if errorlevel` ở vị trí phù hợp hoặc dùng delayed expansion có kiểm soát |
| Gọi `build.cmd` từ batch rồi không quay lại | Gọi batch con không qua `call` | Sử dụng `call build.cmd` nếu cần điều khiển trở về |

### Mẫu kiểm tra trước khi đưa vào tự động hóa

Với một chuỗi xử lý dữ liệu, hãy xác định:

1. Lệnh nào **bắt buộc thành công** trước khi bước tiếp theo được chạy?
2. Mã khác 0 nào là **lỗi thực sự**, mã nào chỉ báo “không có kết quả” hay “có khác biệt”?
3. Có pipeline không? Nếu có, **trạng thái phần tử nào** quyết định sự thành công của toàn bước?
4. Có lệnh nào **ghi hoặc cắt tệp đích** trước khi hoàn tất không? Cần tệp tạm/backup?
5. Môi trường thực thi là POSIX sh, Bash, PowerShell 5.1, PowerShell 7 hay CMD?
6. Đường dẫn, dấu nháy, biến môi trường và ký tự đặc biệt đã được xử lý đúng theo **shell thực tế** chưa?

## 17. Thực hành có hướng dẫn và đáp án

### Bài A — Dự đoán lệnh nào được thực thi

Chạy trong POSIX sh hoặc Bash:

```sh
false; printf 'A\n'
false && printf 'B\n'
false || printf 'C\n'
true || printf 'D\n' && printf 'E\n'
```

**Câu hỏi:** Những chữ nào được in và tại sao?

**Đáp án:** In `A`, `C`, `E`. A vẫn chạy vì `;` không kiểm tra mã trước; B bị bỏ qua do `false`; C chạy do nhánh `||`; D bị bỏ qua vì `true`, còn E vẫn chạy vì `&&` và `||` được kết hợp trái sang phải.

### Bài B — Khi nào `if` khác `&&`/`||`?

```sh
true && false || printf 'Fallback\n'

if true; then
    false
else
    printf 'Fallback\n'
fi
```

**Đáp án:** Dòng đầu **in Fallback** vì B (`false`) thất bại nên nhánh `||` chạy. Khối `if` **không in Fallback**: điều kiện đã đúng, nên nhánh `else` không được xét. Nếu muốn xử lý lỗi xảy ra **bên trong nhánh then**, viết một kiểm tra khác trong chính nhánh đó.

### Bài C — Pipeline thành công hay thất bại?

```sh
false | true
printf 'Mã mặc định: %s\n' "$?"
```

**Đáp án:** Trên POSIX sh/Bash với cấu hình mặc định, mã là `0` vì phần tử cuối `true` thành công. Trong Bash, nếu bật `set -o pipefail` trước pipeline, mã thường thành `1`. `pipefail` không phải tùy chọn POSIX phổ quát.

### Bài D — Kiểm tra điều kiện bằng dữ liệu thật

Chỉ tạo tệp trong thư mục demo:

```sh
mkdir -p './demo-chain'
printf 'READY\n' > './demo-chain/status.txt'

if grep -q 'READY' './demo-chain/status.txt'; then
    printf 'Có READY\n'
else
    printf 'Không có READY hoặc lỗi đọc\n' >&2
fi
```

**Đáp án:** Với tệp vừa tạo, dòng `Có READY` được in. Đổi mẫu thành `PENDING` để thấy nhánh `else`. Đổi đường dẫn thành một tệp không tồn tại sẽ cũng đi vào `else`; vì vậy khi cần phân biệt hai trường hợp, lưu `$?` và dùng `case` như mục 8.

### Bài E — PowerShell 7: giá trị Boolean không phải exit status

Chạy **chỉ trong PowerShell 7 trở lên**:

```powershell
Test-Path -LiteralPath '.\missing-chain-demo.txt' &&
    'Có thể vẫn in dòng này'
```

**Đáp án:** Nếu `Test-Path` trả `$false` nhưng bản thân cmdlet không gặp lỗi, `&&` vẫn có thể chạy nhánh bên phải. Để kiểm tra file thực sự tồn tại:

```powershell
if (Test-Path -LiteralPath '.\missing-chain-demo.txt') {
    'Tệp tồn tại'
} else {
    'Tệp không tồn tại'
}
```

**Windows PowerShell 5.1:** dùng khối `if` ở trên, không thử cú pháp `&&` vì phiên bản này không hỗ trợ.

### Bài F — CMD và sự khác biệt của `&`

Trong **Command Prompt**:

```bat
ver & echo Lenh thu hai da duoc thuc hien
where.exe notepad.exe >nul 2>&1 && echo Tim thay
where.exe no_such_application_98765 >nul 2>&1 || echo Khong tim thay
```

**Đáp án:** Dấu `&` nối tuần tự trên CMD; `&&` và `||` dựa vào trạng thái lệnh trước. Nếu nhập nguyên các lệnh CMD này vào Bash hay PowerShell mà không điều chỉnh cú pháp, kết quả có thể khác do `&`, `>nul` và cách gọi chương trình.

### Bài G — Tại sao `&&` không bảo vệ khỏi ghi đè tệp?

Hãy xem **mà không chạy trên tệp thật**:

```sh
sort records.txt > records.txt && printf 'Sắp xếp xong\n'
```

**Đáp án:** Shell có thể cắt nội dung `records.txt` trước khi `sort` đọc nguồn. Nếu `sort` đọc tệp rỗng rồi trả 0, thông báo còn được in. Giải pháp là `sort -o records.txt records.txt` **chỉ khi** công cụ hỗ trợ rõ ràng việc dùng một đường dẫn cho đầu vào/đầu ra (như GNU sort), hoặc dùng **tệp tạm khác nguồn**, kiểm tra rồi thay thế.

## 18. Ghi nhớ và tài liệu tra cứu

Ghép lệnh tuần tự và ghép có điều kiện chỉ khác vài ký tự nhưng dẫn đến các luồng thực thi rất khác nhau:

- `;` hoặc xuống dòng: **đi tiếp theo thứ tự**, không tự kiểm tra thành công.
- `&&`: **chạy bước sau nếu bước trước thành công**.
- `||`: **chạy bước sau nếu bước trước thất bại**.
- `|`: **truyền dữ liệu**, không phải toán tử điều kiện; trạng thái pipeline có quy tắc riêng.
- `A && B || C`: **không phải** cấu trúc `if/else` đầy đủ nếu B có thể thất bại.
- Bash `pipefail` và `set -e` có ích nhưng không thay việc hiểu mã thoát, kiểm tra lỗi và tránh tác dụng phụ.
- PowerShell 7 có `&&`/`||`, Windows PowerShell 5.1 không có; CMD dùng `&` cho ghép tuần tự, còn POSIX sh dùng `&` để chạy nền.

**Quy tắc thực hành:** Khi chuỗi lệnh ảnh hưởng đến dữ liệu, triển khai hoặc quyền hệ thống, ưu tiên code tường minh với `if`, kiểm tra mã thoát và log rõ bước thất bại. Không giả định thành công chỉ vì câu lệnh tiếp tục chạy, stdout có dữ liệu, hoặc tệp đầu ra đã được tạo.

### Nguồn kỹ thuật tham khảo

- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Lists, Pipelines, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Pipeline_Chain_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — CMD command-line reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — IF command reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
