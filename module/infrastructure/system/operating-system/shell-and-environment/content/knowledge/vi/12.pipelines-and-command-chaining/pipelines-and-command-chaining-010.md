# Nhóm lệnh trong phiên hiện tại và môi trường con

Trong Bash, hai đoạn mã dưới đây nhìn rất giống nhau:

~~~bash
count=0
{ count=1; }
printf 'count=%s\n' "$count"
~~~

~~~bash
count=0
( count=1 )
printf 'count=%s\n' "$count"
~~~

Nhưng đoạn thứ nhất in `count=1`, còn đoạn thứ hai in `count=0`. Dấu ngoặc nhọn `{ ...; }` nhóm các lệnh trong **môi trường shell hiện tại**; dấu ngoặc tròn `( ... )` tạo một **môi trường subshell** để các thay đổi bên trong không quay lại shell cha.

Đó là một trong những khác biệt quan trọng nhất khi viết script: cùng là “nhóm nhiều lệnh lại”, nhưng **biến, thư mục làm việc, tùy chọn shell, mã thoát và cách xử lý pipeline** có thể khác. Hiểu nhầm sự khác biệt khiến script tự động hóa hoạt động được khi thử từng lệnh nhưng sai khi đặt trong pipeline, hàm, subshell hoặc job chạy nền.

Bài thuộc chương **Pipeline và ghép lệnh** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Ngoài cú pháp Bash, bài còn làm rõ phạm vi tiến trình, biến môi trường, redirection, vòng lặp qua pipeline, kiểm tra exit status và cách tổ chức tương đương — nhưng không đồng nhất — trong PowerShell.

> **Phạm vi:** Các ví dụ chính dành cho Bash trên hệ Unix-like. `{ list; }` và `( list )` cũng là cấu trúc thuộc POSIX shell, nhưng những tính năng như `BASH_SUBSHELL`, `BASHPID`, `[[ ... ]]`, mảng và `lastpipe` là của Bash. Các ví dụ PowerShell và `cmd.exe` sử dụng quy tắc riêng, không phải bản dịch ký tự một-một từ Bash.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **nhóm lệnh thực thi trong shell hiện tại** `{ list; }` với **nhóm thực thi trong subshell environment** `( list )`.
- Giải thích tại sao gán biến, `cd`, `umask` hoặc bật/tắt shell option bên trong hai nhóm có ảnh hưởng khác nhau đến shell bao ngoài.
- Hiểu rằng **subshell environment** không đồng nghĩa với việc “khởi chạy thêm một cửa sổ terminal”, cũng không phải lúc nào cần suy luận từ PID để xác định ngữ nghĩa.
- Nhóm nhiều lệnh dưới **một redirection**, một pipeline, hoặc một điều kiện `if`/`&&`/`||`.
- Đọc đúng **exit status** của nhóm lệnh, xử lý lỗi sớm mà không vô tình che lỗi của bước trước.
- Nhận biết vì sao vòng `while read` trong pipeline có thể làm mất thay đổi biến ở shell cha, và những lựa chọn khắc phục.
- Phân biệt biến shell, thuộc tính `export` và môi trường của **tiến trình ngoài**.
- So sánh với PowerShell: `& { ... }` (child scope cùng tiến trình), `. { ... }` (current scope), job/child process; và `setlocal/endlocal` trong batch Windows.
- Tổ chức lệnh nhiều bước an toàn với đường dẫn chứa khoảng trắng, tệp log và tài nguyên tạm.

## 2. “Nhóm lệnh” khác gì “mở một tiến trình”?

Một **nhóm lệnh** là cấu trúc cú pháp khiến shell xem nhiều câu lệnh như **một compound command** khi áp dụng redirection, điều kiện hoặc pipeline.

Ví dụ:

~~~bash
{ printf '%s\n' alpha; printf '%s\n' beta; } | wc -l
~~~

Phía trái dấu `|` là **một nhóm lệnh**; cả hai lệnh `printf` cùng ghi vào stdout được nối với `wc -l`. `wc` nhận hai dòng và thường in `2`.

Nhưng việc hai lệnh ở cùng một nhóm **không có nghĩa** tất cả chạy trong một tiến trình duy nhất:

- `{ ...; }` bản thân nó **không yêu cầu tạo subshell chỉ để nhóm lệnh**.
- Một lệnh **external** bên trong nhóm vẫn có thể tạo tiến trình riêng, chẳng hạn `sort` hoặc `git`.
- Nếu nhóm nằm trong **pipeline**, chạy ở nền, hoặc ngữ cảnh shell khác yêu cầu subshell, Bash có thể dùng một subshell environment ngay cả khi cú pháp nhóm là `{ ...; }`.
- `( ... )` quy định **ngữ nghĩa subshell environment**: những thay đổi môi trường bên trong không quay lại shell cha.
- Ngữ nghĩa subshell không phải cam kết rằng mỗi môi trường POSIX luôn phải có một PID riêng trong mọi cách tối ưu hóa của shell.

Hình dung:

~~~mermaid
flowchart TD
    A["Nhóm lệnh trong Bash"] --> B{"Cú pháp nhóm?"}
    B -->|" { list; } "| C["Không tự yêu cầu subshell để nhóm"]
    B -->|" ( list ) "| D["Thực hiện trong subshell environment"]
    C --> E["Lệnh builtin có thể sửa shell hiện tại"]
    D --> F["Thay đổi biến/cwd/option không quay lại cha"]
    E --> G["Nếu ở pipeline/background, ngữ cảnh có thể tạo subshell"]
~~~

**Điểm cốt lõi:** Hãy phân biệt **cú pháp nhóm**, **scope của shell**, và **tiến trình hệ điều hành** thay vì dùng một từ “subprocess” cho mọi trường hợp.

## 3. Nhóm bằng ngoặc nhọn: `{ list; }`

Dạng cơ bản trong Bash:

~~~bash
{
  printf '%s\n' 'Bước 1'
  printf '%s\n' 'Bước 2'
}
~~~

Hoặc viết một dòng:

~~~bash
{ printf '%s\n' 'Bước 1'; printf '%s\n' 'Bước 2'; }
~~~

Dấu `{` và `}` là **reserved words** trong ngữ pháp shell, không phải dấu phân nhóm tùy ý có thể đặt sát chữ. Những yêu cầu cú pháp thường gặp:

1. Có **khoảng trắng hoặc dấu phân cách hợp lệ** trước/sau dấu ngoặc nhọn để shell nhận ra reserved word.
2. Danh sách lệnh phải được **kết thúc đúng cách trước dấu `}`**: bằng dấu `;` hoặc newline phù hợp.
3. Có thể để nhiều dòng bên trong; không cần thêm `;` sau từng dòng khi newline đã ngăn cách lệnh.
4. Dấu ngoặc nhọn dùng cho grouping **không giống** dấu ngoặc nhọn trong `${variable}` hoặc `{a,b}`.

Bảng ví dụ:

| Cách viết | Ý nghĩa |
| --- | --- |
| `{ echo one; echo two; }` | Hợp lệ: một nhóm hai lệnh |
| `{ echo one; }` | Hợp lệ: một lệnh trong nhóm |
| `{ echo one; echo two }` | Thường **sai cú pháp**, thiếu dấu phân cách trước `}` |
| `{echo one;}` | Không phải cách viết nhóm chuẩn: reserved words không tách đúng |
| `{ echo one;` rồi newline `}` | Hợp lệ: phần kết nhóm ở dòng sau |
| `${name}` | Parameter expansion, **không phải** nhóm lệnh |
| `{one,two}` | Brace expansion khi đúng ngữ cảnh, **không phải** grouping |

### Không có subshell chỉ vì dùng ngoặc nhọn

~~~bash
color='blue'

{
  color='green'
  printf 'Trong nhóm: %s\n' "$color"
}

printf 'Sau nhóm: %s\n' "$color"
~~~

Kết quả:

~~~text
Trong nhóm: green
Sau nhóm: green
~~~

Phép gán bên trong nhóm làm thay đổi **biến của shell đang chạy**. Ngoặc nhọn chỉ nhóm câu lệnh; nó **không tạo một phạm vi biến cục bộ kiểu hàm**.

## 4. Nhóm bằng ngoặc tròn: `( list )`

Dạng này được Bash xử lý trong **subshell environment**:

~~~bash
(
  printf '%s\n' 'Bước 1'
  printf '%s\n' 'Bước 2'
)
~~~

Hoặc:

~~~bash
( printf '%s\n' 'Bước 1'; printf '%s\n' 'Bước 2' )
~~~

Trong ví dụ một dòng, không cần dấu `;` ngay trước `)` nếu ngữ pháp đã phân định rõ danh sách. Dấu `(` và `)` là toán tử cú pháp và có quy tắc tách token khác dấu ngoặc nhọn.

### Thay đổi biến không quay về shell cha

~~~bash
color='blue'

(
  color='green'
  printf 'Trong subshell: %s\n' "$color"
)

printf 'Sau subshell: %s\n' "$color"
~~~

Kết quả:

~~~text
Trong subshell: green
Sau subshell: blue
~~~

Subshell **nhận trạng thái ban đầu của shell cha** đủ để thực thi mã trong nhóm; nhưng những phép gán bên trong chỉ thay đổi **môi trường subshell**.

Lưu ý: trạng thái ban đầu bao gồm cả các **biến shell chưa export**, không chỉ những biến môi trường mà chương trình ngoài có thể nhìn thấy. Đây là một khác biệt quan trọng giữa “fork một môi trường shell” và “khởi chạy một chương trình ngoài chỉ với environment được export”.

### Ngoặc tròn không phải phép toán số học

Phân biệt:

~~~bash
( printf '%s\n' 'subshell group' )

value=$((2 + 3))
printf '%s\n' "$value"
~~~

`( list )` là nhóm trong subshell. `$((expression))` là **arithmetic expansion** và trả về giá trị phép tính. Không nhầm hai loại ngoặc vì hình thức gần giống.

## 5. So sánh nhanh: nhóm hiện tại và subshell

| Tính chất | `{ list; }` | `( list )` |
| --- | --- | --- |
| Mục đích | Nhóm lệnh trong ngữ cảnh hiện tại | Nhóm lệnh trong subshell environment |
| Tự tạo ngữ nghĩa môi trường mới? | **Không** | **Có** |
| Gán biến shell | Có thể ảnh hưởng shell bao ngoài | Không quay lại shell bao ngoài |
| `cd` đổi thư mục làm việc | Có thể thay đổi shell bao ngoài | Chỉ thay đổi trong subshell |
| `export` / `unset` | Thay đổi trạng thái shell bao ngoài | Chỉ thay đổi môi trường subshell |
| `umask` / shell options | Có thể còn hiệu lực sau nhóm | Thường không quay lại shell cha |
| Áp dụng redirection cho toàn nhóm | Có | Có |
| Là thành phần của pipeline | Có | Có |
| Exit status bình thường | Trạng thái lệnh cuối thực thi trong nhóm | Trạng thái lệnh cuối thực thi trong subshell |
| Mức độ portable cho POSIX `sh` | Có | Có |
| Có tự cô lập tác dụng lên tệp/network? | Không | **Không** — chỉ cô lập trạng thái shell, không đảo ngược tác dụng phụ |

Dòng cuối đặc biệt quan trọng: **subshell không phải sandbox**. Xóa file, ghi log, gọi mạng hay tạo tài nguyên trong subshell vẫn có thể gây tác động thật ra bên ngoài.

## 6. Phạm vi biến: giá trị, export và chương trình ngoài

Thử với hai loại biến:

~~~bash
local_text='from-parent'
export APP_MODE='staging'

(
  printf 'Biến shell: %s\n' "$local_text"
  printf 'Biến export: %s\n' "$APP_MODE"
)
~~~

Trong Bash, subshell có thể đọc cả `local_text` (chưa export) và `APP_MODE` (đã export), vì nó được tạo từ trạng thái của shell cha.

Nhưng một **chương trình ngoài được khởi chạy bằng environment thông thường** chỉ thấy các biến được đưa vào environment. Ví dụ:

~~~bash
unset DEMO_ONLY
DEMO_ONLY='private-shell-value'

bash -c 'printf "Child Bash env: <%s>\n" "${DEMO_ONLY-}"'
# Child Bash env: <>

export DEMO_ONLY
bash -c 'printf "Child Bash env: <%s>\n" "${DEMO_ONLY-}"'
# Child Bash env: <private-shell-value>
~~~

Lần thứ nhất `DEMO_ONLY` là biến **nội bộ của shell cha** và không được export nên một tiến trình `bash -c` mới không nhận nó qua environment. Lần thứ hai `export` đưa biến vào environment của tiến trình con.

### Kết hợp subshell và export để cô lập cấu hình tạm

~~~bash
APP_MODE='development'

(
  export APP_MODE='test'
  bash -c 'printf "Con trong subshell: %s\n" "$APP_MODE"'
)

printf 'Bash cha: %s\n' "$APP_MODE"
~~~

Đầu ra:

~~~text
Con trong subshell: test
Bash cha: development
~~~

Subshell cho phép cấp môi trường riêng cho các tiến trình được khởi chạy **bên trong nó**, mà không giữ phép thay đổi `APP_MODE` ở shell cha.

**Ghi nhớ:** `export` không tự tạo tiến trình. Nó đánh dấu biến để các chương trình con sau đó nhận được giá trị môi trường.

## 7. Thư mục làm việc: `cd` là phép thử dễ nhìn nhất

`cd` là shell builtin, vì cần thay đổi **thư mục làm việc của shell gọi lệnh**. So sánh:

~~~bash
start_dir=$PWD

{
  cd /tmp || exit 1
  printf 'Trong nhóm ngoặc nhọn: %s\n' "$PWD"
}

printf 'Sau nhóm: %s\n' "$PWD"
~~~

Trên hệ có `/tmp`, `PWD` của shell **đã đổi sang `/tmp`** sau nhóm. Nếu chạy thử trong phiên tương tác, bạn cần tự quay lại `"$start_dir"`; để không ảnh hưởng phiên quan trọng, hãy dùng nhóm ngoặc nhọn **bên trong một subshell thử nghiệm** như ví dụ tiếp theo.

Cùng thao tác với ngoặc tròn:

~~~bash
start_dir=$PWD

(
  cd /tmp || exit 1
  printf 'Trong subshell: %s\n' "$PWD"
)

printf 'Sau subshell: %s\n' "$PWD"
~~~

Kết quả:

~~~text
Trong subshell: /tmp
Sau subshell: <thư mục ban đầu>
~~~

### Mẫu an toàn khi cần chạy nhiều thao tác trong một thư mục khác

~~~bash
project_dir='/home/lan/My Project'

(
  cd -- "$project_dir" || exit 1
  printf 'Đang xử lý tại: %s\n' "$PWD"
  git status --short
)
status=$?

printf 'Nhóm con exit=%s; shell cha tại %s\n' "$status" "$PWD"
~~~

Đường dẫn và lệnh Git chỉ mang tính minh họa: phải thay bằng repository thật. Đặc điểm hữu ích:

- Quoting `"$project_dir"` bảo vệ đường dẫn có khoảng trắng.
- `cd -- "$project_dir" || exit 1` đảm bảo **không thực hiện Git ở sai thư mục** nếu `cd` thất bại.
- `exit 1` chỉ kết thúc subshell của ngoặc tròn, **không buộc terminal cha thoát**.
- `$?` sau nhóm phản ánh exit status của subshell, không chỉ giá trị in trên màn hình.

### Cẩn thận với `exit` trong ngoặc nhọn

Dòng dưới chỉ là **ví dụ cần tránh trong shell tương tác**:

~~~bash
# Không chạy trực tiếp trong terminal nếu không muốn thoát shell:
# { cd /invalid-path || exit 1; printf 'never\n'; }
~~~

Vì `{ ...; }` không tạo subshell chỉ để nhóm, `exit` có thể **thoát chính shell đang chạy**. Khi viết hàm, cân nhắc dùng `return`; khi muốn cô lập, dùng `( ... )` và kiểm tra mã trả về.

## 8. `umask`, shell options, `IFS` và trạng thái shell khác

Không chỉ biến và `cd`: nhiều thay đổi trạng thái của shell cũng có thể bị giữ lại hoặc cô lập.

### `umask`

`umask` ảnh hưởng quyền mặc định của những tệp/thư mục được tạo bởi shell và các tiến trình con theo quy tắc hệ thống.

~~~bash
before=$(umask)

(
  umask 077
  printf 'Umask trong subshell: %s\n' "$(umask)"
)

printf 'Umask sau subshell: %s\n' "$(umask)"
~~~

Giá trị sau subshell vẫn theo cấu hình của shell cha. Nhưng nếu dùng ngoặc nhọn:

~~~bash
# Thử bên trong một subshell ngoài để không đổi phiên thật.
(
  {
    umask 077
    printf 'Umask sau nhóm ngoặc nhọn: %s\n' "$(umask)"
  }
  printf 'Còn trong cùng subshell ngoài: %s\n' "$(umask)"
)
~~~

thì phép thay đổi `umask 077` vẫn có hiệu lực **trong subshell ngoài** sau nhóm ngoặc nhọn.

### Shell options

~~~bash
(
  set -u
  printf 'Tùy chọn nounset đang bật trong subshell\n'
)

# Shell cha không tự được bật nounset bởi nhóm con.
~~~

Trong ngoặc nhọn, `set -u`, `set -e` hoặc `set -o pipefail` có thể tiếp tục ảnh hưởng đến các lệnh chạy **sau dấu `}`** trong shell hiện tại. Khi dùng nhóm ngoặc nhọn để “thử một tùy chọn”, hãy nhớ khôi phục trạng thái nếu cần, hoặc đặt toàn bộ thử nghiệm bên trong `( ... )`.

### `IFS` và biến điều khiển hành vi shell

`IFS` có thể ảnh hưởng việc phân tách từ và xử lý input trong Bash. Thay đổi nó trong `{ ...; }` có thể làm hỏng các lệnh phía sau nếu không khôi phục. Trong `( ... )`, thay đổi đó được cô lập trong subshell.

**Lưu ý:** Dù môi trường shell được cô lập, các file được tạo, mạng đã gọi hay chương trình ngoài đã khởi chạy không tự bị “hoàn tác”.

## 9. Một redirection cho nhiều lệnh

Đây là một trong những ứng dụng thực tế nhất của grouping.

### Ghi stdout của cả nhóm vào một file

~~~bash
{
  printf 'Timestamp: %s\n' "$(date -u)"
  printf 'Mode: %s\n' "${APP_MODE-development}"
  printf 'Done\n'
} > report.txt
~~~

Cả ba lệnh ghi stdout vào **cùng đích `report.txt`**. Không cần gắn `> report.txt` ở từng lệnh.

Mặc định `> report.txt` có thể **tạo hoặc ghi đè** nội dung tệp đích. Nếu muốn nối thêm, dùng:

~~~bash
{
  printf 'Bắt đầu\n'
  printf 'Kết thúc\n'
} >> report.txt
~~~

### Redirection không tạo subshell

~~~bash
flag='before'

{
  flag='after'
  printf 'Flag trong nhóm: %s\n' "$flag"
} > /dev/null

printf 'Flag sau nhóm: %s\n' "$flag"
~~~

Kết quả in cuối là `Flag sau nhóm: after`. Việc gắn `> /dev/null` chỉ đổi stdout của nhóm trong thời gian thực thi, **không thay đổi tính chất phạm vi biến** của `{ ...; }`.

### Chuyển riêng stderr

~~~bash
{
  printf 'DATA\n'
  printf 'ERROR\n' >&2
} > output.log 2> error.log
~~~

- Stdout của nhóm được đưa vào `output.log`.
- Stderr của nhóm được đưa vào `error.log`.
- Hai file có thể được ghi ngay cả nếu một bước thất bại; cần kiểm tra trạng thái riêng.

Cú pháp trên dùng cùng quy tắc redirection từ trái sang phải như các lệnh đơn. Nếu bạn cần lưu stderr để chẩn đoán, **đừng vô tình gộp stderr vào dữ liệu CSV/JSON ở stdout**.

## 10. Nhóm lệnh làm một phía của pipeline

Một ví dụ:

~~~bash
{
  printf '%s\n' 'info: start'
  printf '%s\n' 'error: broken'
  printf '%s\n' 'info: done'
} | grep -F 'error:'
~~~

Output:

~~~text
error: broken
~~~

Dấu `|` nối stdout của **cả nhóm** vào stdin của `grep`. Nhưng đây là tình huống đặc biệt: **nhóm ngoặc nhọn hiện đang là một phần tử của pipeline**.

Trong Bash thông thường, mỗi phần tử của một pipeline gồm nhiều lệnh chạy trong **môi trường subshell** (có các ngoại lệ đối với phần tử cuối khi bật `lastpipe` và đáp ứng điều kiện của nó). Do đó:

~~~bash
flag='before'

{ flag='after'; printf '%s\n' "data"; } | cat

printf 'Flag sau pipeline: %s\n' "$flag"
~~~

Thông thường:

~~~text
data
Flag sau pipeline: before
~~~

Dù cú pháp phía trái là `{ ...; }`, nhóm đã chạy ở **ngữ cảnh pipeline** có subshell environment; phép gán `flag='after'` không quay lại shell cha.

**Kết luận quan trọng:** Nói “ngoặc nhọn không tạo subshell” là đúng **về bản thân cú pháp grouping**, nhưng **không được bỏ qua ngữ cảnh xung quanh** như pipeline hoặc background job.

## 11. Vòng `while read` ở cuối pipeline và biến đếm

Đây là lỗi điển hình trong Bash:

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf 'count=%s\n' "$count"
~~~

Trên Bash với cách vận hành mặc định thông thường, kết quả cuối là `count=0`. Vòng `while` là **phần tử cuối pipeline**, nhưng thường chạy trong subshell environment. Biến `count` bên ngoài không đổi.

### Bọc vòng lặp trong ngoặc nhọn có khắc phục không?

~~~bash
count=0

printf '%s\n' alpha beta | {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf 'count=%s\n' "$count"
~~~

Thông thường **vẫn là `count=0`**. Dấu ngoặc nhọn không loại bỏ cơ chế subshell của pipeline.

### Cách 1: Bash process substitution

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

Kết quả thông thường: `count=2`. Vòng `while` chạy trong ngữ cảnh shell hiện tại, còn producer tạo luồng cho `<(...)`.

**Giới hạn:** Exit status của producer bên trong process substitution **không tự được tổng hợp** vào exit status của vòng lặp. Nếu bắt buộc xác nhận producer thành công, cần thiết kế kiểm tra riêng.

### Cách 2: Lấy kết quả bằng stdout thay vì sửa biến cha

~~~bash
count=$(
  printf '%s\n' alpha beta |
    wc -l
)
printf 'count=%s\n' "$count"
~~~

Với dữ liệu minh họa, `wc -l` in `2` và command substitution trả kết quả để gán. Phương án này thường đơn giản nếu mục tiêu chỉ là **đếm dòng**. Nếu là pipeline sản xuất, hãy cân nhắc `pipefail` và kiểm tra lỗi thành phần.

### Cách 3: `lastpipe` của Bash — không mặc định portable

Bash hỗ trợ:

~~~bash
shopt -s lastpipe
~~~

Trong các điều kiện thích hợp, khi job control không hoạt động, phần tử **cuối** của pipeline có thể chạy trong **shell hiện tại**. Điều đó có thể khiến `count` thay đổi như mong đợi.

Nhưng:

- `lastpipe` là Bash-specific, không phải POSIX `sh`.
- Phụ thuộc cấu hình job control/ngữ cảnh shell.
- Chỉ liên quan phần tử cuối, không biến mọi pipeline thành cùng một scope.
- Script tự động hóa không nên dựa ngầm vào việc máy đã bật tùy chọn này.

Khi cần kết quả dự đoán được trên nhiều môi trường, ưu tiên một cơ chế rõ ràng thay vì dựa vào shell option ẩn.

## 12. Command substitution `$(...)` cũng có môi trường riêng

Command substitution cho phép lấy stdout của một nhóm lệnh làm **giá trị văn bản**:

~~~bash
current_dir=$(
  cd /tmp || exit 1
  pwd
)

printf 'Đã tính được: %s\n' "$current_dir"
printf 'Shell hiện tại vẫn ở: %s\n' "$PWD"
~~~

Bash thực thi nội dung `$(...)` trong **subshell environment**. Dù `cd` bên trong đổi thư mục cho những lệnh trong substitution, nó không đổi thư mục làm việc của shell cha.

Ngoài ra:

- `$(...)` thay bằng **stdout** của lệnh/nhóm lệnh.
- Các ký tự newline **cuối** trong output bị loại theo quy tắc command substitution Bash.
- Nếu mở rộng kết quả **không quote**, nó có thể chịu word splitting và pathname expansion.
- Mã thoát của substitution có thể được quan sát trong những ngữ cảnh như một phép gán riêng, nhưng dễ bị che nếu trộn thêm lệnh hoặc khai báo biến vào cùng một câu lệnh.

Ví dụ:

~~~bash
if output=$(printf '%s\n' alpha beta); then
  printf 'Output: <%s>\n' "$output"
else
  printf 'Không lấy được output\n' >&2
fi
~~~

Lưu ý đối với `set -e`: Bash có các quy tắc đặc biệt khi thực thi command substitution và trong những chế độ nhất định có thể thay đổi việc kế thừa `errexit`. Không dựa vào `set -e` như một bảo đảm rằng mọi lỗi bên trong `$(...)` sẽ tự làm toàn bộ script thoát.

## 13. Background job và `&`: đừng nhầm với nhóm hiện tại

Trong Bash:

~~~bash
( sleep 1; printf 'Job finished\n' ) &
job_pid=$!

wait "$job_pid"
status=$?
printf 'Background job status=%s\n' "$status"
~~~

Cặp `( ... )` đặt nhiều lệnh vào một subshell environment; dấu `&` yêu cầu chạy nhóm **ở nền**. `$!` thường cho biết PID liên quan job background vừa khởi chạy, và `wait` cho phép chờ rồi lấy trạng thái.

Ngay cả khi dùng nhóm ngoặc nhọn:

~~~bash
flag='parent'

{ flag='background'; printf 'Background work\n'; } &
wait "$!"

printf 'Flag after background group: %s\n' "$flag"
~~~

thì `flag` ở shell cha vẫn thường là `parent`. Vì **background execution** đặt nhóm vào một ngữ cảnh không có đường cập nhật trực tiếp các biến của shell cha.

### Background không có nghĩa lỗi tự được báo về

Nếu không gọi `wait` hoặc không thu trạng thái đúng cách, script có thể tiếp tục khi job còn chạy hoặc bỏ sót lỗi của nó. Các job và process substitution có quy tắc PID khác nhau; không tự giả định `$!` là một cơ chế theo dõi tổng quát mọi tiến trình phụ.

**Đừng nhầm** `&` ở cuối lệnh với ký hiệu `&>` (redirect stdout và stderr trong Bash), hay ký hiệu `|&` (ghép stdout/stderr vào pipeline).

## 14. Nhóm lệnh trong `if`, `&&` và `||`

Một nhóm có **exit status** giống các compound command khác: khi hoàn thành bình thường, trạng thái thường là **mã thoát của lệnh cuối cùng được thực thi trong nhóm**.

~~~bash
{ false; true; }
printf 'status=%s\n' "$?"
~~~

Kết quả:

~~~text
status=0
~~~

Lệnh `false` thất bại nhưng `true` thành công, nên trạng thái của nhóm là 0. Điều này cũng đúng với subshell:

~~~bash
( false; true )
printf 'status=%s\n' "$?"
~~~

Điểm cần nhớ: **grouping không tự bảo đảm mọi lệnh trong nhóm phải thành công**.

### Dùng `&&` để yêu cầu tất cả các bước cần thiết thành công

~~~bash
if {
  test -r ./input.txt &&
  grep -F 'READY' ./input.txt > /dev/null
}; then
  printf 'Đầu vào hợp lệ và có READY\n'
else
  printf 'Thiếu file, không đọc được hoặc không có READY\n' >&2
fi
~~~

Vì chuỗi `test ... && grep ...` chỉ cho trạng thái 0 khi **cả hai điều kiện** thành công, `if` phản ánh đúng hợp đồng ví dụ. Nếu file tồn tại nhưng `grep` không thấy `READY`, điều đó có thể là điều kiện nghiệp vụ “không khớp” chứ không nhất thiết là lỗi hệ thống.

### `set -e` có nhiều ngoại lệ

~~~bash
set -e
~~~

`errexit` có thể khiến shell thoát khi lệnh thất bại, nhưng **không áp dụng đồng nhất** trong mọi ngữ cảnh như điều kiện `if`, danh sách `&&`/`||` và pipeline. Không nên suy rằng:

~~~bash
{ step1; step2; step3; }
~~~

tự động kiểm tra thành công của cả ba bước chỉ vì đang dùng ngoặc nhọn hoặc `set -e`. Nếu kết quả quan trọng, hãy dùng **điều kiện tường minh**, ghi lại trạng thái và xử lý lỗi ngay tại bước có ý nghĩa nghiệp vụ.

## 15. `return` và `exit` không có cùng tác dụng

Trong Bash:

- `exit N` kết thúc **shell đang thực thi nó** (hoặc subshell nếu đang ở subshell).
- `return N` kết thúc **hàm** hoặc nội dung đang được **source** khi dùng ở ngữ cảnh hợp lệ.
- `break`/`continue` điều khiển **vòng lặp**, không phải “thoát riêng một nhóm ngoặc nhọn” theo mặc định.

### Trong hàm

~~~bash
check_project() {
  {
    [[ -d "$1" ]] || return 2
    printf 'Đã tìm thấy thư mục: %s\n' "$1"
  }
}

if check_project /tmp; then
  printf 'Kiểm tra thành công\n'
else
  printf 'Kiểm tra không thành công\n' >&2
fi
~~~

`return 2` bên trong nhóm ngoặc nhọn đang nằm trong **hàm** nên trả về khỏi hàm, không tiếp tục tới `printf` phía sau trong nhóm. Nếu thay nhóm bằng `( ... )`, phạm vi thực thi và cách xử lý `return`/exit phải được xét theo ngữ cảnh riêng; không dùng `return` như lệnh thoát subshell phổ quát.

### Không dùng `exit` trong nhóm hiện tại chỉ để “bỏ qua các bước sau”

Nếu bạn chạy `exit 1` trong `{ ...; }` ở shell tương tác, có thể làm **đóng chính phiên terminal**. Với tác vụ tạm thời và cần cô lập lỗi, dùng `( ... )` hoặc một **hàm** có mã trả về rõ ràng.

## 16. Grouping không tạo “local variables” kiểu hàm

Các tên gọi dễ lẫn:

- **Group**: `{ ...; }` chỉ gom lệnh, không tạo scope biến cục bộ.
- **Subshell**: `( ... )` tạo môi trường có bản trạng thái riêng.
- **Function**: một hàm Bash có thể dùng `local` để khai báo biến cục bộ theo ngữ nghĩa hàm.
- **Environment variable**: biến được `export` để chương trình ngoài nhận qua environment.
- **Process**: thực thể thực thi của hệ điều hành, có PID và các tài nguyên riêng.

Ví dụ biến cục bộ trong hàm:

~~~bash
value='outer'

demo() {
  local value='inner'
  {
    value='updated-inner'
  }
  printf 'Trong hàm: %s\n' "$value"
}

demo
printf 'Ngoài hàm: %s\n' "$value"
~~~

Kết quả:

~~~text
Trong hàm: updated-inner
Ngoài hàm: outer
~~~

Trong ví dụ, **`local` mới tạo ranh giới biến của hàm**; nhóm ngoặc nhọn chỉ thao tác trên biến local đã có. Từ khóa `local` là cơ chế của Bash và một số shell khác, **không được POSIX `sh` bảo đảm**.

Nếu cần dữ liệu được trả về từ hàm hoặc subshell, hãy chọn cách truyền rõ ràng: stdout, biến được gán trong cùng scope, hoặc một cơ chế giao tiếp khác. Đừng trông chờ biến ở tiến trình con thay đổi trực tiếp biến của cha.

## 17. Quan sát subshell bằng `BASHPID`, `$$` và `BASH_SUBSHELL`

Bash có các biến đặc biệt giúp quan sát môi trường thực thi:

~~~bash
printf 'Parent: $$=%s, BASHPID=%s, BASH_SUBSHELL=%s\n' \
  "$$" "$BASHPID" "$BASH_SUBSHELL"

(
  printf 'Child:  $$=%s, BASHPID=%s, BASH_SUBSHELL=%s\n' \
    "$$" "$BASHPID" "$BASH_SUBSHELL"
)
~~~

Trong Bash thường gặp:

- `$$` có thể giữ **PID của shell gốc** ngay cả khi code đang chạy trong `( ... )`.
- `BASHPID` biểu thị PID của **tiến trình Bash đang thực thi** và có thể khác `$$` ở subshell.
- `BASH_SUBSHELL` cho biết mức lồng nhau của subshell environment theo cách Bash theo dõi; nó thường tăng bên trong `( ... )` và những ngữ cảnh liên quan.

**Đừng dùng `$$` đơn độc để kết luận “không có subshell”**: nó có thể giữ cùng giá trị trong cha và con. Đồng thời, các cơ chế tối ưu hóa, phiên bản Bash và ngữ cảnh lệnh có thể ảnh hưởng chi tiết PID. Với lập luận đúng/sai của script, hãy ưu tiên **ngữ nghĩa cô lập biến/cwd** hơn là phỏng đoán dựa trên một con số PID.

### Subshell khác cửa sổ terminal mới

Chạy `( ... )` **không tự mở một terminal**. Nó là cơ chế thực thi shell dành cho việc cô lập môi trường lệnh. Muốn mở một terminal riêng là một tác vụ ứng dụng giao diện người dùng, không phải chức năng tự có của dấu ngoặc tròn.

## 18. Traps, xử lý tín hiệu và cleanup

Bash cho phép dùng `trap` để định nghĩa handler cho tín hiệu hoặc sự kiện như `EXIT`:

~~~bash
(
  tmpdir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$tmpdir"' EXIT

  printf 'Working in %s\n' "$tmpdir"
  printf 'example\n' > "$tmpdir/output.txt"
)
~~~

Mẫu trên chỉ tạo và dọn **thư mục tạm do chính subshell tạo**. Trong script thật, hãy bảo đảm `tmpdir` được tạo thành công và không bị ghi đè trước khi dùng lệnh xóa. Không copy mẫu `rm -rf` sang đường dẫn tùy ý hoặc đường dẫn lấy từ nguồn không tin cậy mà chưa xác minh.

**Lý do đăng ký trap bên trong subshell:** quy tắc kế thừa/reset trap handler qua subshell có nhiều chi tiết tùy loại trap, phiên bản và ngữ cảnh Bash. Nếu một job con chịu trách nhiệm tạo tài nguyên riêng, nên thiết lập **cleanup ngay trong phạm vi thực thi chịu trách nhiệm tài nguyên đó**, thay vì giả định một trap của shell cha luôn xử lý đúng thay cho con.

### Khi nào không nên dùng subshell để “rollback”?

Subshell chỉ cách ly trạng thái shell như biến hoặc thư mục hiện tại; nó **không đảo ngược** việc ghi/xóa tệp, gửi HTTP request, thay đổi cơ sở dữ liệu hay chạy chương trình có tác dụng phụ. Nếu quy trình cần rollback thực sự, hãy thiết kế cơ chế transaction/compensation ở tầng ứng dụng.

## 19. Bash so với POSIX `sh`: phần nào portable?

Hai cấu trúc chính là POSIX shell syntax:

~~~sh
{ printf '%s\n' one; printf '%s\n' two; }

( cd /tmp || exit 1; pwd )
~~~

Các điểm portable cơ bản:

- `{ list; }` dùng một nhóm lệnh, không tự yêu cầu subshell.
- `( list )` dùng subshell environment.
- Có thể gắn redirection cho một nhóm.
- Cả hai có thể là thành phần pipeline hoặc điều kiện.

Nhưng **không được giả định** tất cả Bash-specific đều portable:

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `{ list; }` | Có | Có |
| `( list )` | Có | Có |
| `NAME=value`, `export`, `cd` | Có | Có theo POSIX |
| `[[ ... ]]` | Có | Không được bảo đảm |
| Mảng indexed Bash | Có | Không được bảo đảm |
| `BASH_SUBSHELL`, `BASHPID` | Có | Không |
| `lastpipe` | Có | Không |
| `PIPESTATUS` | Có | Không |
| `< <(producer)` | Có trong Bash | Không |
| `local` bên trong hàm | Có | Không được bảo đảm |

Nếu script dùng Bash-specific, khai báo rõ interpreter:

~~~bash
#!/usr/bin/env bash
~~~

Trên hệ Unix-like, chạy bằng `bash ./script.sh` hoặc gọi trực tiếp tệp có quyền thực thi. Nếu dùng `sh ./script.sh`, bạn đang yêu cầu **`sh` diễn giải mã**, không tự chuyển sang Bash chỉ vì shebang.

### POSIX subshell environment không đồng nghĩa bảo đảm PID mới

Chuẩn chủ yếu quy định **tác động trạng thái shell**, không phải cách triển khai tạo bao nhiêu tiến trình trong mọi tình huống. Khi đánh giá portability, quan tâm **biến/cwd/option có bị thay đổi ở cha không** hơn là số lần hệ điều hành thực hiện `fork`.

## 20. PowerShell: `& { }` và `. { }` không tương đương hoàn toàn

Trong PowerShell, `{ ... }` tạo một **script block**. Khi gọi một script block, cách gọi quyết định **scope**.

### Call operator `&`: child scope trong cùng tiến trình PowerShell

~~~powershell
$value = 'outer'

& {
    $value = 'inner'
    Write-Output "Inside: $value"
}

Write-Output "After: $value"
~~~

Thông thường:

~~~text
Inside: inner
After: outer
~~~

`& { ... }` thực thi script block trong **child scope**, nên phép gán biến thường không sửa biến ở scope cha. Nhưng đây **không nhất thiết tạo một tiến trình PowerShell mới**, và cũng **không tương đương hoàn toàn với `( ... )` của Bash**.

### Dot-sourcing `. { }`: current scope

~~~powershell
$value = 'outer'

. {
    $value = 'inner'
    Write-Output "Inside: $value"
}

Write-Output "After: $value"
~~~

Thông thường:

~~~text
Inside: inner
After: inner
~~~

Dấu chấm có khoảng trắng `. { ... }` yêu cầu thực thi script block trong **scope hiện tại**. Đây gần với ý tưởng **phép gán có tác động ra ngoài** của Bash `{ ...; }`, nhưng các quy tắc toàn diện của PowerShell không giống Bash.

### Quan trọng: child scope không cách ly `$env:...`

Trong PowerShell, `$env:NAME` thuộc **môi trường của tiến trình PowerShell**. Vì thế thay đổi environment có thể vẫn tồn tại sau khi `& { ... }` kết thúc, dù phép gán biến PowerShell thông thường không quay về scope cha.

~~~powershell
$previous = [Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE', 'Process'
)

try {
    & {
        $env:DEMO_SCOPE = 'inside-scriptblock'
    }

    Write-Output "After scriptblock: $env:DEMO_SCOPE"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_SCOPE', $previous, 'Process'
    )
}
~~~

Đoạn này chủ động khôi phục giá trị environment sau thử nghiệm. Nó minh họa **child scope ≠ child process**: `& { ... }` tạo scope biến PowerShell, không phải một bản sao môi trường hệ điều hành như subshell của Bash.

### PowerShell `( ... )` không phải subshell Bash

Trong PowerShell, ngoặc tròn chủ yếu dùng cho **grouping biểu thức**:

~~~powershell
$result = (2 + 3) * 4
Write-Output $result
~~~

Không dùng `( ... )` của PowerShell như một bản sao cú pháp `( list )` của Bash để cô lập biến và `cd`. Nếu cần child scope, dùng script block với `&`; nếu cần **môi trường tiến trình riêng**, phải khởi chạy tiến trình khác bằng cơ chế phù hợp.

## 21. PowerShell: child scope, child process và job

Bảng phân biệt:

| Cơ chế PowerShell | Scope biến | Có phải tiến trình mới? | Tác động `$env:NAME` lên PowerShell cha? |
| --- | --- | --- | --- |
| `& { ... }` | Child scope | **Không** tự yêu cầu tiến trình mới | Có thể thay đổi, vì cùng tiến trình |
| `. { ... }` | Current scope | **Không** | Có |
| `Start-Job -ScriptBlock { ... }` | Job có môi trường thực thi riêng | Thường dùng tiến trình PowerShell riêng với process job thông dụng | Không tự sửa environment của cha |
| `Start-Process ...` | Chương trình được khởi chạy ngoài PowerShell hiện tại | Có | Không tự sửa environment của cha |
| `& git ...` | Gọi native executable | Chạy chương trình native theo runtime | Chương trình native không tự sửa environment của cha |

`Start-Job` có chi tiết môi trường, phiên bản và cơ chế serialization kết quả riêng. Không trông chờ thay đổi biến trong job tự xuất hiện ở script đã gọi. Muốn nhận dữ liệu từ job, sử dụng `Receive-Job` hoặc giao thức được thiết kế cho job.

### Ví dụ job có kết quả trả về

~~~powershell
$job = Start-Job -ScriptBlock {
    $number = 21
    $number * 2
}

try {
    Wait-Job $job | Out-Null
    Receive-Job $job
}
finally {
    Remove-Job $job -Force
}
~~~

Kết quả thường là `42`. Đây là **trả dữ liệu qua output của job**, không phải biến `$number` của job được gán vào scope caller.

### Không lẫn PowerShell pipeline với Bash subshell

Pipeline giữa các cmdlet PowerShell thường truyền **đối tượng** và có hành vi scope khác pipeline Bash. Đừng suy rằng vì Bash `cmd | while` có thể chạy subshell nên PowerShell `Get-Content | ForEach-Object` cũng phải dùng một tiến trình con theo cùng cơ chế. Hãy kiểm tra scope/runtime của cmdlet PowerShell cụ thể.

## 22. Windows Command Prompt: ngoặc tròn nhóm lệnh nhưng không tự tạo scope

Trong `cmd.exe`, một khối lệnh:

~~~bat
@echo off
set "MODE=outer"

(
    set "MODE=inner"
)

echo MODE=%MODE%
~~~

thường dẫn đến `MODE=inner`, vì **ngoặc tròn trong batch không tự cô lập environment**. Nó giống ý tưởng grouping thực thi trong ngữ cảnh hiện tại hơn là subshell `( ... )` của Bash.

Để cô lập thay đổi môi trường **trong batch**, dùng `setlocal` và `endlocal`:

~~~bat
@echo off
set "MODE=outer"

setlocal
set "MODE=inner"
echo In local environment: %MODE%
endlocal

echo After endlocal: %MODE%
~~~

Kết quả thông thường:

~~~text
In local environment: inner
After endlocal: outer
~~~

**Lưu ý với khối ngoặc của cmd.exe:** `%MODE%` trong một khối ngoặc có thể được mở rộng **khi toàn khối được parse**, trước khi các lệnh bên trong cập nhật biến. Nếu cần đọc giá trị mới theo từng lệnh trong khối, hãy hiểu *delayed expansion* `!MODE!` và những rủi ro của ký tự `!` trong dữ liệu.

`setlocal/endlocal` là cơ chế của **batch/cmd.exe**, không giống cú pháp Bash `local` trong hàm hoặc subshell `( ... )`.

## 23. Cú pháp nhóm trong pipeline và thứ tự toán tử

Các toán tử Bash cần được phân tích theo **cấu trúc cú pháp**, không chỉ đọc từ trái sang phải như văn bản.

### Một nhóm sinh dữ liệu cho pipeline

~~~bash
{ printf '%s\n' first; printf '%s\n' second; } | sort
~~~

Cả hai lệnh đều được nối đến `sort`.

### Chỉ lệnh cuối ghi vào pipeline nếu không nhóm đúng

~~~bash
printf '%s\n' first
printf '%s\n' second | sort
~~~

`sort` chỉ nhận stdout của lệnh thứ hai. Dòng `first` đi trực tiếp đến stdout của shell/terminal; nó không là dữ liệu đầu vào của `sort`.

### Nhóm nhiều bước thành một điều kiện

~~~bash
if (
  printf '%s\n' 'phase: start'
  test -r ./config.txt
); then
  printf 'Configuration available\n'
else
  printf 'Configuration unavailable\n' >&2
fi
~~~

`test -r` là lệnh cuối của subshell group, nên mã thoát của nó quyết định nhánh `if`. Dòng `phase: start` vẫn in ra stdout, nhưng bản thân việc in thành công không quyết định nhánh điều kiện.

Nếu cần **tất cả** các bước thành công, dùng `&&` hoặc điều kiện riêng; đừng lấy trạng thái của lệnh cuối như bằng chứng mọi bước trước đều thành công.

## 24. Mẫu thực tế: báo cáo CLI mà không đổi môi trường cha

Ví dụ một script Bash cần làm việc trong thư mục dự án, đặt biến môi trường tạm, chạy hai lệnh kiểm tra, lưu chung stdout/stderr và báo trạng thái về shell cha.

~~~bash
#!/usr/bin/env bash
set -u

project_dir="${1:?Cần thư mục dự án}"
report_file="${2:?Cần đường dẫn báo cáo}"

if (
  cd -- "$project_dir" || exit 2
  export APP_MODE='diagnostic'

  printf 'PWD=%s\n' "$PWD"
  printf 'APP_MODE=%s\n' "$APP_MODE"

  git status --short || exit 3
  git rev-parse --show-toplevel || exit 4
) > "$report_file" 2>&1; then
  printf 'Report thành công: %s\n' "$report_file"
else
  status=$?
  printf 'Report thất bại với mã %s; xem %s\n' \
    "$status" "$report_file" >&2
  exit "$status"
fi
~~~

Giải thích:

1. `project_dir` và `report_file` được đọc từ tham số positional và yêu cầu không rỗng.
2. `( ... )` cô lập `cd` và `APP_MODE` khỏi shell đã gọi script **ở bên trong quá trình thực thi script**. Nếu script được `source` vào shell hiện tại, nó cũng giúp không để lại thay đổi từ nhóm.
3. `cd ... || exit 2` ngăn các lệnh Git chạy ở sai thư mục.
4. `git ... || exit N` kiểm tra từng thao tác; không chỉ tin vào trạng thái lệnh cuối.
5. `> "$report_file" 2>&1` áp dụng cho **toàn subshell group**, giúp gom stdout và stderr vào một tệp.
6. `if (...) ; then ... else ...` lấy exit status của nhóm để in thông báo rõ ràng.
7. Dấu nháy quanh đường dẫn bảo toàn khoảng trắng khi truyền cho `cd` hoặc redirection.

**Giới hạn cần chú ý:** Redirection mở `report_file` trước khi nhóm chạy và có thể **ghi đè tệp cũ**, kể cả khi nhóm thất bại. Nếu dữ liệu báo cáo quan trọng, nên dùng tệp tạm rồi đổi tên sau khi hoàn tất thành công. Không đặt `report_file` trùng tệp nguồn hoặc file quan trọng trong repository.

**Bảo mật:** Không ghi biến môi trường chứa token/mật khẩu vào báo cáo. Chế độ diagnostic có thể in thông tin nhạy cảm; chọn đường dẫn và quyền truy cập log phù hợp.

## 25. Mẫu dùng nhóm ngoặc nhọn: ghi log trong phiên hiện tại

Khi bạn **muốn phép gán tiếp tục có hiệu lực**, nhưng muốn chuyển output của nhiều lệnh cùng một đích:

~~~bash
last_stage='not-started'

{
  last_stage='prepare'
  printf 'Stage: %s\n' "$last_stage"

  last_stage='complete'
  printf 'Stage: %s\n' "$last_stage"
} >> progress.log

printf 'Stage cuối trong shell hiện tại: %s\n' "$last_stage"
~~~

Giá trị cuối là `complete` vì nhóm ngoặc nhọn không tự cô lập biến. Dùng mẫu này khi việc giữ trạng thái ở shell **là ý định**, không phải khi bạn cần thử một thay đổi tạm.

Trong script sản xuất, nếu có thể thất bại giữa `prepare` và `complete`, cần định nghĩa chính sách về trạng thái và exit code; việc ghi log không tự đảm bảo transaction hoàn tất.

## 26. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Biến thay đổi sau `{ ...; }` | Ngoặc nhọn dùng shell hiện tại | Dùng `( ... )` nếu muốn cô lập; hoặc đặt biến `local` trong hàm |
| Biến **không đổi** sau `( ... )` | Subshell có bản trạng thái riêng | Trả dữ liệu qua stdout/file hoặc thiết kế khác |
| Biến vẫn không đổi dù dùng ngoặc nhọn trong pipeline | Pipeline có thể chạy nhóm trong subshell | Xem `lastpipe`; dùng process substitution hoặc trả kết quả |
| `cd` làm terminal ở thư mục mới ngoài ý muốn | Dùng `{ cd ...; }` trong phiên hiện tại | Bọc thao tác tạm trong `( cd ...; ... )` |
| Terminal bị đóng sau lỗi | `exit` trong nhóm ngoặc nhọn ở shell tương tác | Dùng subshell/hàm/`return` đúng ngữ cảnh |
| Nhóm báo thành công dù bước đầu lỗi | Exit status bình thường là của lệnh cuối | Kiểm tra mỗi bước, dùng `&&`/`if` |
| Grouping bị lỗi cú pháp ở `}` | Thiếu `;`/newline hoặc dấu cách tách reserved word | Viết `{ command; }` |
| `source` một script làm thay đổi môi trường hiện tại | Source chạy trong shell hiện tại | Kiểm tra hợp đồng; dùng subshell hoặc chạy script như tiến trình riêng |
| `& { ... }` PowerShell vẫn đổi biến môi trường | Child scope PowerShell cùng tiến trình | Khôi phục `$env:...` hoặc dùng child process thực sự |
| `( ... )` trong PowerShell không cô lập biến như Bash | Ngoặc tròn là grouping biểu thức | Dùng `& { ... }` hoặc tiến trình riêng tùy mục tiêu |
| `cmd.exe` khối `(...)` vẫn giữ thay đổi `set` | Parentheses không tự cô lập environment | Dùng `setlocal/endlocal` |
| Batch đọc giá trị cũ trong khối ngoặc | `%var%` được mở rộng khi parse cả block | Tìm hiểu delayed expansion và quoting tương ứng |
| Group trong pipeline mất thông tin lỗi | Status tổng hợp của pipeline không bao gồm mọi lỗi mặc định | Bash `pipefail`/`PIPESTATUS` hoặc kiểm tra từng bước |
| Subshell đã chạy nhưng tệp vẫn bị thay đổi | Subshell không phải sandbox | Thiết kế rollback/atomic write nếu cần |

### Quy trình chẩn đoán nhanh

1. Xác định **shell** đang chạy: Bash, POSIX `sh`, PowerShell hay `cmd.exe`.
2. Xác định cấu trúc nhóm: `{ ...; }`, `( ... )`, hàm, script block hay batch block.
3. Kiểm tra nhóm có nằm trong **pipeline**, **background**, **command substitution** hoặc **function** không.
4. Xác định thứ cần cô lập: **biến**, **cwd**, **umask**, **shell option**, **environment**, hay **tác dụng phụ ra tệp/network**.
5. Ghi nhận trạng thái trước/sau bằng `printf` nhưng **không in secrets**.
6. Kiểm tra **exit status** ngay sau nhóm và trạng thái từng bước quan trọng.
7. Xem redirection có **ghi đè file** hay làm stderr bị trộn vào dữ liệu hay không.
8. Kiểm tra portability nếu script được chạy bằng interpreter khác.

## 27. Bài thực hành có đáp án

### Bài 1 — Thay đổi biến

Dự đoán kết quả:

~~~bash
value=1
{ value=2; }
( value=3 )
printf '%s\n' "$value"
~~~

**Đáp án:** `2`. Nhóm ngoặc nhọn đổi giá trị ở shell hiện tại. Nhóm ngoặc tròn nhận trạng thái `value=2` nhưng thay đổi thành `3` không được đưa về cha.

### Bài 2 — Tác động của `cd`

~~~bash
base=$PWD

(
  cd /tmp || exit 1
  printf '%s\n' "$PWD"
)

printf '%s\n' "$PWD"
~~~

**Đáp án:** Dòng đầu thường là `/tmp` (nếu có). Dòng thứ hai là thư mục ban đầu lưu trong `base`, không bị đổi bởi subshell.

### Bài 3 — Ngữ nghĩa exit status

~~~bash
{ false; true; }
printf '%s\n' "$?"

( false; true )
printf '%s\n' "$?"
~~~

**Đáp án:** Thông thường cả hai lần đều in `0` vì lệnh cuối thực thi trong mỗi nhóm là `true`. Grouping không tổng hợp mọi lỗi của từng lệnh.

### Bài 4 — Pipeline và biến

~~~bash
flag=old
{ flag=new; printf '%s\n' data; } | cat
printf '%s\n' "$flag"
~~~

**Đáp án:** Thông thường in `data` rồi `old`. Nhóm ngoặc nhọn là phần tử của pipeline và chạy trong subshell environment theo cơ chế Bash thông thường.

### Bài 5 — Redirection của cả nhóm

Điều gì được ghi vào `report.txt`?

~~~bash
{
  printf '%s\n' A
  printf '%s\n' B
} > report.txt
~~~

**Đáp án:** Hai dòng `A` và `B`. Một redirection sau dấu `}` áp dụng cho stdout của toàn compound command.

### Bài 6 — Khác biệt giữa `local` và `( ... )`

Một hàm:

~~~bash
name=outer

f() {
  local name=inner
  printf '%s\n' "$name"
}

f
printf '%s\n' "$name"
~~~

**Đáp án:** In `inner` rồi `outer`. `local` tạo scope biến của hàm Bash; đây **không** phải một subshell chỉ vì có biến cục bộ.

### Bài 7 — PowerShell child scope

~~~powershell
$x = 10
& { $x = 20 }
Write-Output $x
~~~

**Đáp án:** Thông thường in `10`. Call operator chạy script block trong child scope. Thay bằng `. { $x = 20 }` sẽ sửa `$x` trong current scope và in `20`.

### Bài 8 — PowerShell environment

**Câu hỏi:** Tại sao `& { $env:TEST_MODE = 'on' }` có thể khiến `$env:TEST_MODE` của caller vẫn bằng `on` dù `& { $x = ... }` không đổi biến `$x` của caller?

**Đáp án:** `& { ... }` tạo **child scope của biến PowerShell** nhưng vẫn ở **cùng tiến trình**. `$env:TEST_MODE` truy cập môi trường tiến trình, không thuộc scope biến script block theo cách tương tự. Phải khôi phục biến môi trường hoặc dùng tiến trình riêng nếu muốn cách ly environment.

### Bài 9 — Batch Windows

~~~bat
@echo off
set "X=outer"
(
    set "X=inner"
)
echo %X%
~~~

**Đáp án:** Thông thường in `inner`. Ngoặc tròn trong batch nhóm lệnh nhưng không tự cô lập môi trường. Để khôi phục trạng thái, dùng `setlocal/endlocal`.

### Bài 10 — Chọn cấu trúc theo yêu cầu

Chọn một cách viết phù hợp cho từng mục tiêu:

1. Chạy hai lệnh và lưu toàn bộ stdout vào cùng một file **nhưng vẫn giữ phép gán ở shell hiện tại**.
2. Tạm `cd` sang thư mục khác, chạy Git, rồi trở về thư mục cũ mà không tự viết lệnh `cd` quay lại.
3. Truyền stdout của hai lệnh theo thứ tự vào một chương trình nhận một stdin.
4. Chạy một nhóm ở nền rồi đợi trạng thái hoàn thành.

**Đáp án gợi ý:** (1) `{ ...; } > file`; (2) `( cd dir && git ... )`; (3) `{ producer1; producer2; } | consumer`; (4) `( ... ) & pid=$!; wait "$pid"`. Với mọi mẫu, cần xử lý mã thoát, quoting và giới hạn tác dụng phụ theo công việc thực tế.

## 28. Checklist khi viết script tự động hóa

Trước khi đưa một nhóm lệnh vào CI, script đăng nhập hoặc tác vụ quản trị, hãy xác nhận:

- **Tác động mong muốn:** biến, `PWD`, `umask` hay shell option bên trong nhóm có cần còn hiệu lực bên ngoài không?
- **Cú pháp:** ngoặc nhọn có khoảng trắng/dấu phân cách và dấu `;` trước `}` hay chưa?
- **Ngữ cảnh:** nhóm có ở phần tử pipeline, chạy nền, command substitution hoặc hàm không?
- **Môi trường con:** biến cần cho chương trình ngoài đã được `export` chưa?
- **Lỗi:** exit status của nhóm có thật sự phản ánh các bước bắt buộc thành công không?
- **Đầu ra:** redirection của nhóm có ghi đè file hay trộn stderr vào dữ liệu cấu trúc không?
- **Tài nguyên:** có tệp tạm, lock, socket hoặc thao tác mạng nào cần cleanup riêng không?
- **Quoting:** mọi đường dẫn và đối số động đã được bảo vệ đúng không?
- **Tương thích:** interpreter có thật sự là Bash nếu dùng `lastpipe`, `[[ ... ]]`, mảng hoặc process substitution không?
- **Bảo mật:** log/tracing có thể làm lộ biến môi trường nhạy cảm hay không?

Checklist này giúp việc chọn nhóm hiện tại hay subshell trở thành **quyết định thiết kế**, không chỉ là lựa chọn dấu ngoặc.

## 29. Ghi nhớ

Trong Bash, **`{ list; }` nhóm nhiều lệnh trong môi trường shell hiện tại**, nên gán biến, `cd`, `export` hay thay đổi shell option có thể còn hiệu lực sau nhóm. **`( list )` tạo subshell environment**, nên những thay đổi trạng thái shell bên trong **không quay lại** shell cha. Cả hai đều có thể nhận redirection và tham gia pipeline; **exit status bình thường là của lệnh cuối trong nhóm**, không phải bằng chứng rằng mọi bước đều thành công.

Quan trọng hơn, **ngữ cảnh quyết định hành vi thực tế**: một nhóm ngoặc nhọn trong pipeline hoặc chạy nền vẫn có thể ở subshell environment. Subshell không phải sandbox và không đảo ngược tác dụng phụ lên tệp, mạng hay hệ thống. Khi script cần trả dữ liệu về cha, hãy dùng stdout, kiểm tra exit status hoặc một giao thức rõ ràng, thay vì mong biến ở con tự thay đổi biến của cha.

Với PowerShell, `& { ... }` tạo **child scope** và `. { ... }` chạy trong **current scope**, nhưng cả hai vẫn có thể nằm trong **cùng tiến trình**; thay đổi `$env:NAME` vì vậy cần được xử lý riêng. Trong `cmd.exe`, ngoặc tròn không tự cô lập environment; `setlocal/endlocal` mới hỗ trợ cách ly thay đổi trong batch.

Làm chủ ranh giới giữa **nhóm lệnh**, **phạm vi shell**, **môi trường tiến trình**, **luồng I/O** và **mã thoát** giúp bạn ghép lệnh an toàn, dự đoán đúng trạng thái và viết Bash/PowerShell tự động hóa dễ kiểm tra.
