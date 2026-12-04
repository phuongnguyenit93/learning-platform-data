# Mở rộng ngoặc nhọn và phạm vi hỗ trợ

Khi nhập `printf '%s\n' report-{draft,final}.txt` vào **Bash**, bạn sẽ thấy hai tên `report-draft.txt` và `report-final.txt` dù chưa tạo bất kỳ tệp nào. Đây là **brace expansion** (*mở rộng ngoặc nhọn*): shell tạo nhiều từ từ một mẫu văn bản **trước khi** chương trình nhận đối số. Nhờ vậy, cùng một cú pháp có thể rút gọn lệnh tạo thư mục, lập danh sách tên hoặc lặp trên một dãy giá trị.

Tuy nhiên, `{a,b}`, `${name}`, `{ command; }` và `*.txt` **không phải cùng một cơ chế**. Mở rộng ngoặc nhọn cũng **không phải tính năng chung cho mọi shell**: cú pháp quen thuộc trong Bash có thể không được POSIX `sh`, PowerShell hay CMD thực hiện như bạn mong đợi.

Trong chương **Mở rộng biểu thức** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn hiểu cú pháp, thứ tự xử lý, phạm vi hỗ trợ và những giới hạn của brace expansion. Nội dung gắn với mục tiêu làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline và script tự động hóa an toàn, dễ kiểm tra; các ví dụ ưu tiên lệnh chỉ **in ra kết quả**, không sửa dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích brace expansion trong Bash là **mở rộng văn bản**, không phải tìm tệp hay thực thi lệnh.
- Tạo **danh sách**, **dãy số**, **dãy ký tự**, **bước nhảy** và **mẫu lồng nhau**.
- Dự đoán thứ tự kết quả và số lượng đối số khi kết hợp nhiều cặp ngoặc nhọn.
- Phân biệt brace expansion với **parameter expansion** `${var}`, **globbing** `*.txt` và **command grouping** `{ ...; }`.
- Nhận biết vai trò của dấu nháy và backslash; hiểu tại sao biến chứa `{1..5}` **không tự được mở rộng lần nữa**.
- Viết giải pháp thay thế trên POSIX `sh`, PowerShell và CMD, đồng thời tránh lạm dụng `eval`.
- Kiểm tra những điểm phụ thuộc phiên bản, chế độ shell, dung lượng đối số và hành vi thực tế trước khi đưa cú pháp vào script.

## 2. Brace expansion là thao tác tạo văn bản

Bash có thể thay một mẫu dạng `{lựa_chọn_1,lựa_chọn_2}` bằng **nhiều từ**, mỗi từ là một phương án:

```bash
printf '<%s>\n' file-{a,b}.txt
```

Kết quả:

```text
<file-a.txt>
<file-b.txt>
```

Ở đây, Bash hình thành hai đối số `file-a.txt` và `file-b.txt` rồi truyền tới `printf`. **Không có thao tác kiểm tra sự tồn tại của tệp**; cả hai tên vẫn được in dù máy không có các tệp đó.

Mô hình:

```text
Đầu vào Bash:  file-{a,b}.txt
                   │
                   ▼
              Brace expansion
                   │
             ┌─────┴─────┐
             ▼           ▼
       file-a.txt   file-b.txt
             │           │
             └─────┬─────┘
                   ▼
       Hai đối số của printf
```

Đây là điểm khác biệt quan trọng với **pathname expansion (globbing)**: mẫu `*.txt` thường được Bash đối chiếu với tên tệp thực tế trong thư mục, còn `{a,b}` chủ yếu là **mẫu văn bản**.

| Biểu thức Bash | Vai trò | Có cần tệp tồn tại? |
| --- | --- | --- |
| `config-{dev,prod}.yml` | Sinh hai chuỗi thay thế | **Không** |
| `config-{1..3}.yml` | Sinh ba chuỗi theo dãy số | **Không** |
| `config-*.yml` | Khớp tên tệp theo glob | **Có dữ liệu filesystem để khớp** |
| `"config-{dev,prod}.yml"` | Một chuỗi được quote, không brace-expand | Không |
| `"${name}.yml"` | Mở rộng giá trị biến `name` | Không tự kiểm tra file |

Nếu một mẫu glob không khớp tệp nào, Bash mặc định có thể giữ nguyên mẫu đó (trừ khi bật các tùy chọn như `nullglob`/`failglob`). Brace expansion thì không dựa vào kết quả tìm tệp, nên không có chuyện “mẫu brace không khớp file”.

## 3. Cú pháp danh sách: dấu phẩy bên trong ngoặc

Một mẫu danh sách thường có **ngoặc nhọn mở và đóng** cùng ít nhất một **dấu phẩy không được quote/escape**:

```bash
printf '%s\n' {dev,test,prod}
printf '%s\n' server-{east,west}.example.test
printf '%s\n' app.{log,json,yml}
```

Kết quả được tạo theo **thứ tự các phương án viết trong ngoặc**:

```text
dev
test
prod
server-east.example.test
server-west.example.test
app.log
app.json
app.yml
```

Phần trước ngoặc và phần sau ngoặc được giữ lại cho mỗi phương án:

```bash
printf '<%s>\n' "build-"{"debug","release"}".zip"
```

Mẫu trên sinh `build-debug.zip` và `build-release.zip`: các phần `"build-"`, `"debug"`, `"release"` và `".zip"` được quote để giữ giá trị như văn bản, còn **ngoặc và dấu phẩy dùng cho brace expansion nằm ngoài dấu nháy**.

### 3.1. Phương án rỗng hợp lệ

```bash
printf '[%s]\n' file{,.bak}
```

Kết quả:

```text
[file]
[file.bak]
```

`{,.bak}` có một phương án là **chuỗi rỗng**, cho phép tạo cả dạng có và không có phần đuôi. Tương tự:

```bash
printf '%s\n' prefix{,A,B}
```

Sinh `prefix`, `prefixA`, `prefixB`. Đây là **phương án rỗng bên trong mẫu**, không phải một thành phần rỗng trong biến `PATH` và cũng không phải trường hợp thiếu đối số.

### 3.2. Không phải mọi cặp `{}` đều được mở rộng

```bash
printf '<%s>\n' {only}
printf '<%s>\n' {a,b
```

Trong Bash, các ví dụ trên **không phải mẫu brace hợp lệ** để sinh nhiều lựa chọn: `{only}` không có dấu phẩy hoặc biểu thức dãy hợp lệ; `{a,b` thiếu ngoặc đóng. Shell có thể giữ văn bản nguyên dạng trong những ngữ cảnh này.

Trong danh sách, dấu phẩy mới là bộ phân tách; **không tự thêm dấu cách sau dấu phẩy** nếu bạn muốn tạo tên tệp liền nhau. Với khoảng trắng không quote, Bash có thể hình thành các từ riêng.

## 4. Cú pháp dãy số và dãy ký tự

Bash hỗ trợ dạng `{x..y}` cho một dãy số nguyên hoặc một dãy ký tự phù hợp:

```bash
printf '%s\n' {1..5}
printf '%s\n' {5..1}
printf '%s\n' {a..d}
printf '%s\n' {D..A}
```

Kết quả minh họa:

```text
1
2
3
4
5
5
4
3
2
1
a
b
c
d
D
C
B
A
```

Hai đầu dãy là **bao gồm** (*inclusive*). Nếu đầu lớn hơn cuối, Bash tạo dãy theo chiều giảm tương ứng. Với dãy ký tự, hãy ưu tiên **chữ cái ASCII đơn giản** khi cần script dễ dự đoán; cách xử lý ký tự không phải ASCII và hành vi cụ thể có thể phụ thuộc phiên bản shell/locale.

### 4.1. Bước nhảy

Dạng `{x..y..bước}` yêu cầu tăng hoặc giảm theo một độ lớn cho trước:

```bash
printf '%s\n' {1..9..2}
printf '%s\n' {10..2..2}
```

Kết quả:

```text
1
3
5
7
9
10
8
6
4
2
```

Ví dụ số đếm giảm dùng hai đầu giảm dần và **độ lớn bước nhảy dương**. Không cần dùng phép thay thế lệnh hoặc một công cụ `seq` chỉ để tạo danh sách cố định nhỏ.

**Chú ý:** cú pháp dãy có bước nhảy và một số đặc tính bổ sung của brace expansion có thể khác giữa các đời Bash. Nếu code phải chạy trên máy cũ, hãy kiểm tra `$BASH_VERSION` và chạy thử chính mẫu đó.

### 4.2. Giữ số 0 ở đầu

```bash
printf '%s\n' image-{01..05}.png
```

Kết quả dự kiến trên Bash hỗ trợ zero-padding:

```text
image-01.png
image-02.png
image-03.png
image-04.png
image-05.png
```

Khi một đầu dãy số có chữ số `0` đứng đầu, Bash hiện đại có thể **giữ độ rộng bằng cách thêm số 0** cho những số ngắn hơn. Hữu ích với mã tệp, nhưng nếu cần định dạng chuyên nghiệp/phức tạp hoặc script phải chạy trên nhiều shell/phiên bản, dùng `printf` với định dạng số một cách tường minh:

```bash
for ((i = 1; i <= 5; i++)); do
  printf 'image-%02d.png\n' "$i"
done
```

Trong Bash, brace expansion tạo ra **các đối số/từ riêng**; `printf '%02d'` chỉ định rõ quy tắc hiển thị số, nên có thể linh hoạt hơn khi số đếm đến từ biến.

## 5. Mẫu lồng nhau và tích Descartes

Một mẫu có thể chứa nhiều nhóm thay thế, tạo tất cả tổ hợp:

```bash
printf '%s\n' {api,worker}-{dev,prod}
```

Kết quả:

```text
api-dev
api-prod
worker-dev
worker-prod
```

Mô hình:

```text
{api,worker} × {dev,prod}
       │             │
       └──────┬──────┘
              ▼
    api-dev   api-prod
 worker-dev   worker-prod
```

Khi viết nhiều nhóm cạnh nhau, Bash thường tạo kết quả theo thứ tự **từ trái sang phải**, giữ thứ tự phương án ở mỗi nhóm.

Có thể lồng một lựa chọn bên trong lựa chọn khác:

```bash
printf '%s\n' app-{dev,{staging,prod}}.conf
```

Kết quả:

```text
app-dev.conf
app-staging.conf
app-prod.conf
```

Với số phương án lớn, số kết quả tăng theo **tích số lựa chọn**, ví dụ:

```bash
printf '%s\n' {red,green,blue}-{small,medium,large}-{one,two}
```

Mẫu này tạo `3 × 3 × 2 = 18` đối số. Khi đưa kết quả vào một lệnh ngoài, hãy quan tâm giới hạn độ dài danh sách đối số; đừng xây mẫu cực lớn rồi giả định nó có hiệu năng và bộ nhớ không giới hạn.

## 6. Brace expansion xảy ra trước những bước nào của Bash?

Theo trình tự khái quát của Bash, brace expansion diễn ra **trước** mở rộng dấu `~`, tham số/biến, thay thế lệnh, số học, tách từ, khớp tên tệp và loại bỏ ký tự quoting.

```text
Dòng lệnh Bash
    │
    ▼
Phân tích cú pháp / nhận diện quoting
    │
    ▼
Brace expansion: {a,b}, {1..3}
    │
    ▼
Tilde, biến, số học, command substitution
    │
    ▼
Word splitting (khi phù hợp)
    │
    ▼
Pathname expansion / glob (khi phù hợp)
    │
    ▼
Quote removal → các đối số cuối cùng
    │
    ▼
Gọi builtin, hàm hoặc chương trình ngoài
```

Ví dụ kết hợp **tiền tố biến và brace expansion**:

```bash
root='assets'
printf '<%s>\n' "$root"/{css,js}
```

Kết quả:

```text
<assets/css>
<assets/js>
```

Bash nhận ra `{css,js}` trong nguồn lệnh trước, tạo hai phương án, rồi mở rộng `"$root"` ở mỗi phương án. Dấu nháy kép bảo vệ nội dung của biến `root` khỏi tách từ; nó **không bọc** nhóm `{css,js}` nên brace expansion vẫn diễn ra.

### 6.1. Brace expansion không mở file và không gọi lệnh

```bash
printf '%s\n' no-such-file-{a,b,c}.txt
```

Ba tên được in ra ngay cả khi không có tệp tương ứng. Nếu thay `printf` bằng chương trình thao tác tệp, chương trình đó mới là bên **đọc/ghi/xóa tệp** theo các đối số đã nhận.

`{...}` dùng cho brace expansion cũng không tự tạo **vòng lặp**, không kiểm tra điều kiện và không chạy một tiến trình con. Nó chỉ sinh danh sách văn bản để lệnh hiện tại sử dụng.

### 6.2. Thứ tự tạo kết quả quan trọng với lệnh có tác dụng phụ

```bash
printf 'Lần lượt: %s\n' step-{build,test,deploy}
```

Kết quả theo thứ tự `step-build`, `step-test`, `step-deploy`. Nhưng khi truyền nhiều tên tới một chương trình, **thứ tự thao tác thực sự bên trong chương trình** còn phụ thuộc logic của chương trình đó. Đừng nhầm “thứ tự đối số” với bảo đảm một hệ thống bên ngoài sẽ thực hiện các tác vụ đúng thứ tự.

## 7. Quoting và escaping: khi nào ngoặc nhọn là ký tự nguyên văn?

Trong Bash, **dấu nháy bảo vệ ký tự** khỏi cơ chế brace expansion:

```bash
printf '<%s>\n' '{dev,prod}'
printf '<%s>\n' "{dev,prod}"
printf '<%s>\n' \{dev,prod\}
```

Cả ba lời gọi đều in **một chuỗi nguyên văn** `{dev,prod}`. Cách quote/escape có thể được chọn theo dữ liệu cần bảo vệ:

| Cách viết | Có brace-expand? | Kết quả |
| --- | --- | --- |
| `{a,b}` | Có | Hai đối số `a`, `b` |
| `'{a,b}'` | Không | Một đối số `{a,b}` |
| `"{a,b}"` | Không | Một đối số `{a,b}` |
| `\{a,b\}` | Không | Một đối số `{a,b}` |
| `"prefix"{a,b}` | Có | Hai đối số `prefixa`, `prefixb` |

Chẳng hạn một biểu thức chính quy dạng `a{1,3}` có thể bị hiểu như brace expansion nếu bạn đưa nó không quote vào câu lệnh Bash:

```bash
# Chỉ in ra để quan sát, không gọi trình xử lý regex
printf '<%s>\n' a{1,3}

# Giữ biểu thức regex dưới dạng một đối số nguyên văn
printf '<%s>\n' 'a{1,3}'
```

Lời gọi thứ nhất sinh hai chuỗi `a1` và `a3`, trong khi lời gọi thứ hai giữ đúng `a{1,3}`. Với JSON, regex, mẫu template hoặc đối số chương trình chứa ngoặc nhọn, **quote dữ liệu nguyên văn** thay vì để shell phân tích như cú pháp.

## 8. Biến chứa mẫu ngoặc nhọn không tự mở rộng lần nữa

Đây là bẫy phổ biến nhất khi muốn dùng phạm vi động:

```bash
pattern='file-{1..3}.txt'

printf '%s\n' "$pattern"
```

Kết quả chỉ là:

```text
file-{1..3}.txt
```

Vì **brace expansion được thực hiện trên cú pháp ban đầu**, văn bản có `{...}` vừa xuất hiện từ **giá trị biến** ở bước mở rộng sau không được Bash quay lại phân tích như một mẫu brace mới.

Điều tương tự xảy ra khi bạn thử đưa biến vào hai đầu dãy:

```bash
n=3
printf '%s\n' {1..$n}
```

Mẫu này **không tạo dãy 1, 2, 3**. Tại bước brace expansion, nội dung `{1..$n}` không có hai đầu số nguyên hợp lệ, nên Bash không tạo dãy. Sau bước mở rộng biến, bạn thường nhận một chuỗi `{1..3}` nguyên văn.

**Không dùng `eval` để ép shell phân tích lại dữ liệu từ biến.** `eval` có thể biến nội dung không đáng tin thành lệnh, chuyển hướng hoặc thao tác ngoài ý muốn. Nếu cần độ dài dãy từ một biến, hãy dùng một vòng lặp thực thụ.

### 8.1. Vòng lặp số học với giới hạn động

```bash
n=3
for ((i = 1; i <= n; i++)); do
  printf 'file-%d.txt\n' "$i"
done
```

Kết quả:

```text
file-1.txt
file-2.txt
file-3.txt
```

Khác `{1..3}`, giới hạn `n` được đọc trong lúc chạy vòng lặp. Với giá trị `n` đến từ input người dùng, **phải xác minh nó là số nguyên hợp lệ và đặt giới hạn hợp lý** để tránh vòng lặp vô hạn hoặc tạo quá nhiều thao tác. Nếu dự án chỉ dùng POSIX `sh`, có thể thay bằng `while` và `$((...))`.

### 8.2. Danh sách động phù hợp dùng mảng

```bash
environments=('dev' 'staging' 'prod')

for env_name in "${environments[@]}"; do
  printf 'config-%s.yml\n' "$env_name"
done
```

Mảng giữ ranh giới phần tử tốt hơn một chuỗi chứa dấu phẩy rồi tìm cách chèn vào `{...}`. Các phần tử có dấu cách, ký tự `*` hoặc ngoặc nhọn cũng không bị diễn giải lại nếu bạn dùng `"${environments[@]}"` đúng cách.

## 9. Khi nào nên dùng brace expansion để thao tác đường dẫn?

Mẫu brace thường dùng để **tạo danh sách đường dẫn cố định đã biết trước**. Ví dụ:

```bash
printf '%s\n' project/{src,tests,docs}
printf '%s\n' project/{dev,prod}/{config,logs}
```

Lời gọi thứ hai tạo bốn đường dẫn:

```text
project/dev/config
project/dev/logs
project/prod/config
project/prod/logs
```

Để tránh tạo file/thư mục ngoài ý muốn, hãy **in kết quả trước** rồi mới dùng với `mkdir`, `cp`, `mv` hoặc công cụ khác.

### 9.1. Thực hành tạo cấu trúc trong thư mục tạm riêng

Ví dụ sau tạo một thư mục tạm mới, chỉ thao tác bên trong nó rồi tự dọn dẹp:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  mkdir -p -- "$demo_dir"/{dev,prod}/{config,logs}

  printf 'Đã tạo các thư mục:\n'
  printf '%s\n' "$demo_dir"/{dev,prod}/{config,logs}
)
```

Giải thích:

1. `mktemp -d` tạo thư mục thử nghiệm riêng, tránh trùng tên thư mục project đang có.
2. `"$demo_dir"` giữ nguyên đường dẫn dù nó có dấu cách; `{dev,prod}/{config,logs}` vẫn được Bash mở rộng thành bốn tổ hợp.
3. `mkdir -p` tạo các thư mục cần thiết; đây là bước **thực sự ghi lên filesystem**, khác với `printf`.
4. `trap ... EXIT` chỉ xóa thư mục **do thử nghiệm vừa tạo**. Chạy trong subshell `(...)` để trap không được để lại trên terminal chính.

Mẫu tạo đường dẫn có ích với cấu trúc cố định, nhưng không thể tự xác định đường dẫn nào đã có hoặc đường dẫn nào cần tạo dựa trên điều kiện. Nếu số nhánh hoặc tên thư mục đến từ file cấu hình, nên dùng danh sách/mảng và vòng lặp với việc xác minh đường dẫn.

## 10. Phân biệt ba cách dùng dấu ngoặc nhọn trong Bash

Đừng nhầm ba cú pháp khác mục đích:

| Cú pháp | Tên cơ chế | Chức năng |
| --- | --- | --- |
| `file-{a,b}.txt` | **Brace expansion** | Tạo nhiều từ từ một mẫu |
| `"${name}"` | **Parameter expansion** | Lấy/biến đổi giá trị của biến |
| `{ command1; command2; }` | **Command grouping** | Nhóm nhiều câu lệnh để thực thi trong shell hiện tại |

Ví dụ:

```bash
name='Lan'

# Brace expansion: hai đối số
printf '%s\n' "hello-"{a,b}

# Parameter expansion: một giá trị biến
printf '%s\n' "${name}"

# Group command: chạy hai câu lệnh trong cùng một nhóm
{
  printf 'Một\n'
  printf 'Hai\n'
}
```

Ở **command grouping**, ngoặc nhọn là từ khóa/cú pháp điều khiển shell; chúng cần các dấu phân tách câu lệnh phù hợp (newline hoặc `;`) và khoảng trắng cần thiết. Chúng **không** sinh danh sách lựa chọn. Command grouping cũng khác subshell `( ... )`: nhóm `{ ...; }` thường thực thi trong **chính ngữ cảnh shell hiện tại**, còn `( ... )` thực thi trong môi trường subshell.

Ngoài ra, `${name:-default}`, `${name#prefix}` là các dạng **parameter expansion** có cú pháp riêng. Chúng không biến thành brace expansion chỉ vì cùng sử dụng cặp ký tự `{` và `}`.

## 11. Shell nào hỗ trợ brace expansion?

| Shell / môi trường | Cú pháp `{a,b}` | Ghi chú |
| --- | --- | --- |
| **Bash** | **Có**, thường bật mặc định | Hỗ trợ danh sách, dãy và mẫu lồng nhau; có tùy chọn `braceexpand` |
| **Zsh** | **Có**, với cú pháp gần gũi | Chi tiết và tùy chọn có thể khác Bash; hãy thử trên Zsh thực tế |
| **POSIX `sh`** | **Không được chuẩn POSIX yêu cầu** | Không dựa vào `{a,b}` trong script `#!/bin/sh` |
| **Dash/BusyBox ash theo chuẩn sh** | Không nên kỳ vọng cú pháp Bash | Dùng vòng lặp hoặc tham số vị trí |
| **PowerShell** | **Không**, không theo cơ chế Bash | `{ ... }` thường dùng cho script block; `@{...}` cho hashtable |
| **CMD trên Windows** | **Không**, không theo cơ chế Bash | Dùng `for` hoặc tham số batch |

**Điều quyết định là shell thực sự phân tích câu lệnh**, không phải ứng dụng terminal hoặc hệ điều hành. Windows Terminal có thể mở PowerShell, CMD, Git Bash hoặc WSL Bash; cùng một dòng có thể hoạt động khác nhau ở từng phiên.

### 11.1. Bash: kiểm tra tùy chọn `braceexpand`

```bash
printf 'Phiên bản Bash: %s\n' "$BASH_VERSION"

# Xem trạng thái của tùy chọn trong shell hiện tại
set -o | grep '^braceexpand'
```

Trong Bash, tùy chọn `braceexpand` (tương ứng `set -B` để bật, `set +B` để tắt) có thể thay đổi hành vi:

```bash
(
  set +B
  printf '<%s>\n' {a,b}   # Thường in một chuỗi {a,b}

  set -B
  printf '<%s>\n' {a,b}   # In hai chuỗi a và b
)
```

Dấu ngoặc tròn mở một subshell để thay đổi tùy chọn **không ảnh hưởng phiên làm việc chính**. Khi script phải chạy ổn định, ghi rõ interpreter và những tùy chọn shell dự kiến; đừng phỏng đoán theo cấu hình máy phát triển.

### 11.2. POSIX `sh`: dùng một danh sách tường minh hoặc vòng lặp

```sh
# Không dùng cú pháp Bash: {dev,prod}
for environment in dev prod; do
  printf 'config-%s.yml\n' "$environment"
done
```

Với dãy số động:

```sh
i=1
max=3
while [ "$i" -le "$max" ]; do
  printf 'file-%s.txt\n' "$i"
  i=$((i + 1))
done
```

Đây là cách chuyển đổi phù hợp cho script cần chạy bằng `/bin/sh` trên nhiều hệ thống. Một shell thực thi cụ thể có thể tình cờ hỗ trợ thêm cú pháp riêng, nhưng một script **portable POSIX** không được dựa vào phần mở rộng chưa chuẩn hóa đó.

### 11.3. PowerShell: dùng mảng và toán tử dãy

```powershell
# Các lựa chọn cố định
foreach ($name in @('dev', 'prod')) {
    "config-$name.yml"
}

# Dãy số
foreach ($i in 1..3) {
    "file-$i.txt"
}
```

`1..3` là **toán tử tạo dãy của PowerShell**, không phải cú pháp ngoặc nhọn. Không sao chép thẳng:

```bash
# Bash
printf '%s\n' file-{1..3}.txt
```

vào PowerShell rồi mong nó tạo ba đối số như trong Bash.

Trong PowerShell, `{ ... }` là cú pháp script block, còn `@{ Name = 'value' }` là hashtable. Khi làm việc với mẫu có ngoặc nhọn từ JSON, regex hoặc chương trình ngoài, cần dùng quy tắc quoting **của PowerShell**, không áp dụng escape của Bash.

### 11.4. CMD: vòng lặp số trong batch

```bat
@echo off
for /L %%i in (1,1,3) do echo file-%%i.txt
```

Đoạn này dành cho **tệp `.bat` hoặc `.cmd`**. Nếu gõ trực tiếp trong cửa sổ CMD tương tác, dùng `%i` thay vì `%%i`. CMD không tự chuyển `file-{1..3}.txt` thành ba tên.

## 12. Những giới hạn và bẫy thực tế

### 12.1. Không thể nội suy biến để định nghĩa dãy ở lượt sau

```bash
end=4
printf '%s\n' {1..$end}
```

Không tạo bốn kết quả như mong đợi, vì brace expansion thực hiện **trước** khi biến `end` được mở rộng. Dùng vòng lặp số học hoặc mảng cho phạm vi động.

### 12.2. Mở rộng quá lớn gây vấn đề hiệu năng

```bash
# Chỉ minh họa quy tắc, không cần chạy mẫu cực lớn:
printf '%s\n' {1..4}-{A,B}
```

Mẫu trên tạo `4 × 2 = 8` kết quả; nhưng nếu vô tình dùng các dãy hàng chục nghìn phần tử và nhiều nhóm lồng nhau, số đối số có thể tăng rất nhanh. Khi gọi một **chương trình ngoài**, hệ điều hành có giới hạn tổng kích thước đối số/môi trường (`ARG_MAX` trên nhiều hệ Unix); một câu lệnh quá lớn có thể thất bại với lỗi tương tự “Argument list too long”.

Với khối lượng lớn, hãy dùng **vòng lặp, xử lý theo lô hoặc luồng dữ liệu** thay vì sinh toàn bộ danh sách đối số trong một lần mở rộng.

### 12.3. Thứ tự và điều kiện kiểm tra không nằm trong mẫu brace

```bash
printf '%s\n' log-{yesterday,today}.txt
```

Brace expansion không biết tệp nào có sẵn. Nếu bạn muốn “chỉ xử lý file có tồn tại”, hãy kiểm tra riêng:

```bash
for file in log-{yesterday,today}.txt; do
  if [[ -f "$file" ]]; then
    printf 'Có tệp: %s\n' "$file"
  else
    printf 'Chưa có tệp: %s\n' "$file"
  fi
done
```

Sử dụng `-f "$file"` để hỏi về filesystem; chính vòng lặp và điều kiện mới quyết định hành vi, không phải brace expansion.

### 12.4. Quote toàn bộ mẫu sẽ tắt brace expansion

```bash
printf '%s\n' "report-{draft,final}.txt"    # Một chuỗi nguyên văn
printf '%s\n' report-{draft,final}.txt      # Hai chuỗi
```

Ngược lại, **cần quote dữ liệu** như chuỗi JSON và regex khi bạn muốn giữ nguyên dấu ngoặc nhọn. Sự an toàn của script không nằm ở quy tắc “luôn quote toàn bộ dòng lệnh”, mà ở việc xác định **đâu là cú pháp chủ động dùng, đâu là dữ liệu cần bảo toàn**.

### 12.5. Mẫu brace không phải ngôn ngữ tạo script từ dữ liệu đầu vào

```bash
user_value='{a,b}'
printf '%s\n' "$user_value"
```

Kết quả là một chuỗi nguyên văn, đúng với mục tiêu không đánh giá lại dữ liệu. Nếu muốn sinh danh sách từ dữ liệu người dùng, hãy **parse theo định dạng đã định nghĩa và kiểm tra** rồi đưa từng giá trị vào mảng hoặc vòng lặp; không dùng `eval "$user_value"` để tạo command mới.

## 13. Quy trình kiểm tra khi brace expansion “không chạy”

Nếu bạn kỳ vọng `{1..3}` thành ba giá trị nhưng chỉ thấy nguyên văn, hãy kiểm tra:

1. **Đang dùng shell nào?** Trong Bash, xem `printf '%s\n' "$BASH_VERSION"`; trong PowerShell, xem `$PSVersionTable.PSVersion`. Đừng suy ra chỉ từ tên ứng dụng terminal.
2. **Mẫu nằm trong dấu nháy không?** `"{a,b}"` và `'{a,b}'` không brace-expand như `{a,b}`.
3. **Cú pháp đủ điều kiện chưa?** `{one}` thiếu dấu phẩy; `{1..$n}` không có đầu dãy số hợp lệ tại thời điểm brace expansion.
4. **Tùy chọn Bash có bật không?** Kiểm tra `set -o | grep '^braceexpand'`; `set +B` tắt tùy chọn trong Bash.
5. **Có đang gọi `sh script.sh` không?** Nếu script cần Bash, khởi chạy bằng Bash hoặc shebang tương ứng; `sh` không được chuẩn hóa để hỗ trợ braces.
6. **Giá trị đến từ biến chứ không phải chữ nguồn lệnh?** Bash không phân tích lại `{a,b}` vừa xuất hiện từ `$pattern`.
7. **Có đang nhầm với glob không?** Brace expansion tạo tên ngay cả khi file không tồn tại, trong khi `*` đối chiếu filesystem.
8. **Chương trình đích có nhận nhiều đối số không?** Dùng `printf '<%s>\n' ...` để thấy từng kết quả trước khi gọi công cụ có tác dụng phụ.

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| In nguyên `{a,b}` trong Bash | Quote ngoặc hoặc tắt braceexpand | Đưa cú pháp brace ra ngoài quote khi chủ ý mở rộng; xem `set -B` |
| `file-{1..$n}` không thành nhiều tên | Biến mở rộng sau brace | Dùng `for ((...))` với giới hạn động |
| `sh` in `{1..3}` nguyên văn | `/bin/sh` không hỗ trợ tính năng Bash | Dùng Bash hoặc vòng lặp POSIX |
| PowerShell không tạo danh sách từ `{a,b}` | PowerShell không có brace expansion kiểu Bash | Dùng `@(...)`, `foreach` hoặc `1..3` |
| In đủ tên nhưng file chưa tồn tại | Brace expansion chỉ sinh văn bản | Chỉ thao tác tệp sau khi kiểm tra/thực sự gọi lệnh tạo file |
| Regex `a{1,3}` bị biến thành hai đối số | Dấu ngoặc nhọn không quote | Quote biểu thức regex nguyên vẹn |
| Mẫu rất lớn báo quá dài hoặc chậm | Quá nhiều tổ hợp/đối số | Chia nhỏ công việc, dùng vòng lặp hoặc pipeline |

## 14. Bài tập thực hành và lời giải

### Bài 1 — Dự đoán số lượng kết quả

```bash
printf '%s\n' test-{red,blue}-{1,2}
```

**Câu hỏi:** Có bao nhiêu dòng và theo thứ tự nào?

**Đáp án:** Bốn dòng: `test-red-1`, `test-red-2`, `test-blue-1`, `test-blue-2`. Hai nhóm có 2 lựa chọn mỗi nhóm, nên tạo `2 × 2 = 4` tổ hợp.

### Bài 2 — Có cần tạo tệp trước không?

```bash
printf '%s\n' missing-{a,b}.txt
```

**Câu hỏi:** Nếu thư mục trống thì in gì?

**Đáp án:** Vẫn in `missing-a.txt` và `missing-b.txt`. Brace expansion không hỏi filesystem nên không cần tệp tồn tại.

### Bài 3 — Tại sao biến không tạo dãy?

```bash
count=3
printf '%s\n' task-{1..$count}
```

**Câu hỏi:** Vì sao không in `task-1`, `task-2`, `task-3`?

**Đáp án:** Brace expansion diễn ra trước mở rộng biến, nên không nhìn thấy đầu cuối dãy số hợp lệ trong `{1..$count}`. Thay bằng:

```bash
for ((i = 1; i <= count; i++)); do
  printf 'task-%d\n' "$i"
done
```

### Bài 4 — So sánh quoting

```bash
printf '<%s>\n' '{dev,prod}'
printf '<%s>\n' {dev,prod}
```

**Câu hỏi:** Tổng cộng có bao nhiêu dòng?

**Đáp án:** Ba dòng. Dòng lệnh đầu in một chuỗi `<{dev,prod}>` vì dấu nháy bảo vệ ngoặc; dòng lệnh thứ hai in `<dev>` và `<prod>`.

### Bài 5 — Viết lại cho POSIX `sh`

Một script `#!/bin/sh` có dòng:

```sh
printf '%s\n' env-{dev,prod}.conf
```

**Câu hỏi:** Viết lại thế nào để không phụ thuộc brace expansion?

**Đáp án gợi ý:**

```sh
for name in dev prod; do
  printf 'env-%s.conf\n' "$name"
done
```

### Bài 6 — Phân biệt với parameter expansion

```bash
name='Lan'
printf '%s\n' "${name}"       # ?
printf '%s\n' letter-{a,b}   # ?
```

**Câu hỏi:** Hai dòng dùng cùng một cơ chế không?

**Đáp án:** Không. `"${name}"` là parameter expansion, lấy giá trị `Lan` tạo một đối số; `letter-{a,b}` là brace expansion tạo hai đối số `letter-a` và `letter-b`.

### Bài 7 — Chuyển sang PowerShell

**Yêu cầu:** Tạo các tên `file-1.txt`, `file-2.txt`, `file-3.txt` trong PowerShell mà không dùng cú pháp Bash.

**Đáp án:**

```powershell
foreach ($i in 1..3) {
    "file-$i.txt"
}
```

### Bài 8 — Xác định giới hạn an toàn

Một đồng nghiệp định chạy một lệnh ngoài với mẫu `{1..1000000}` để truyền một triệu tên trong một lần.

**Câu hỏi:** Vấn đề có thể xảy ra là gì và phương án thay thế?

**Đáp án:** Bash cần tạo rất nhiều kết quả, tiêu tốn tài nguyên, và hệ điều hành có thể từ chối tạo tiến trình ngoài nếu tổng đối số/môi trường vượt giới hạn. Hãy dùng vòng lặp theo từng mục, chia lô hoặc truyền dữ liệu qua stdin/giao thức phù hợp thay vì gom một triệu đối số trong một lần gọi.

## 15. Ghi nhớ

- **Brace expansion của Bash** là **mở rộng văn bản trước các bước mở rộng khác**, tạo nhiều từ bằng `{a,b}`, `{1..3}`, `{1..9..2}` hoặc mẫu lồng nhau; **không kiểm tra tệp tồn tại**.
- **Quoting quyết định cú pháp:** `'{a,b}'` và `"{a,b}"` giữ nguyên văn bản; `{a,b}` không quote mới được Bash mở rộng.
- **Giá trị biến không được brace-expand lại.** `pattern='{1..3}'` rồi dùng `"$pattern"` không tạo ba phần tử; dãy động nên dùng vòng lặp và dữ liệu động nên dùng mảng.
- **Phạm vi hỗ trợ tùy shell:** Bash và Zsh có brace expansion theo quy tắc riêng, còn POSIX `sh`, PowerShell và CMD không đảm bảo/không dùng cú pháp đó theo cách Bash.
- **Phân biệt với `${var}` và `{ command; }`**: cùng có ngoặc nhọn nhưng lần lượt là parameter expansion và command grouping.
- Trước khi dùng mẫu brace để thao tác file hoặc gọi chương trình ngoài, **in danh sách kết quả, kiểm tra số tổ hợp, phiên bản shell và quoting**. Đặc biệt thận trọng với mẫu rất lớn, dữ liệu người dùng và các lệnh có tác dụng phụ.
