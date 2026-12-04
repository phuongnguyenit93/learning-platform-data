# Dữ liệu phân cách bằng ký tự NUL

Một chương trình duyệt tệp thường in mỗi tên tệp trên một dòng. Cách này dễ đọc nhưng **không đủ tin cậy để truyền danh sách đường dẫn giữa các chương trình**: trên các filesystem Unix-like, tên tệp có thể chứa dấu cách, tab và cả ký tự xuống dòng. Nếu dữ liệu được phân cách bằng newline, một tên tệp chứa newline có thể bị hiểu nhầm thành **hai tên khác nhau**.

**Ký tự NUL** (mã byte `0x00`) là giải pháp quan trọng trong xử lý danh sách tên tệp trên Unix-like. Các công cụ như `find -print0` và `xargs -0` dùng byte NUL làm ký hiệu kết thúc từng bản ghi. Vì NUL không thể xuất hiện bên trong tên tệp Unix hợp lệ, ranh giới tên được giữ nguyên, kể cả khi tên chứa khoảng trắng, tab, newline hoặc ký tự đặc biệt của shell.

Bài thuộc chương **Xử lý dữ liệu** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu dữ liệu phân cách bằng NUL, cách kết hợp shell quoting, biến, pipe và mã thoát; vận dụng `find -print0`, `xargs -0`, `read -d ''` và các công cụ tương thích; đồng thời biết giới hạn khi chuyển sang PowerShell, CMD hoặc môi trường CI để tự động hóa an toàn và dễ kiểm tra.

## 1. NUL là gì? Không phải chữ “NULL” và cũng không phải newline

NUL là một ký tự điều khiển có giá trị bằng **0** trong bảng mã ASCII, và là byte `00` trong UTF-8. Khi nói **NUL-delimited data**, ta đang nói đến một chuỗi các **bản ghi dạng byte** được ngăn cách hoặc kết thúc bởi byte `0x00`.

Ví dụ hai bản ghi `A` và `B`:

```text
Dạng văn bản mô tả:  A  [NUL]  B  [NUL]
Dạng byte hex:       41  00     42  00
```

Các ký hiệu `[NUL]` ở ví dụ chỉ để **minh họa**, không phải bốn hoặc năm ký tự có thật trong luồng. Tương tự, cách viết `\0` là **cú pháp biểu diễn** NUL trong một số ngôn ngữ/công cụ; chuỗi văn bản gồm dấu backslash và số `0` không tự động trở thành byte `0x00`.

So sánh các dấu phân cách:

| Ký hiệu | Giá trị byte thường gặp | Vai trò |
| --- | --- | --- |
| NUL | `0x00` | Dùng để kết thúc bản ghi tên tệp hoặc dữ liệu nhị phân theo giao thức có quy ước. |
| LF (newline) | `0x0A` | Kết thúc dòng trên Unix-like; có thể nằm trong tên tệp Unix. |
| CR | `0x0D` | Carriage return; thường kết hợp LF thành CRLF trong văn bản Windows. |
| Tab | `0x09` | Khoảng trắng theo cột; có thể nằm trong tên tệp Unix. |
| Dấu cách | `0x20` | Dễ gây lỗi nếu shell tách từ không đúng. |

Trong Bash/Linux, có thể quan sát **byte thật** bằng lệnh sau, không tạo file:

```bash
printf 'A\0B\0' | od -An -tx1
```

Kết quả hex có hai byte `00`:

```text
 41 00 42 00
```

Dùng `od` thay vì chỉ nhìn màn hình vì nhiều terminal **không hiển thị** ký tự NUL. Đừng kết luận luồng không có NUL chỉ vì không thấy dấu phân cách trên terminal.

### 1.1. Vì sao NUL phù hợp với tên tệp Unix?

Ở tầng pathname Unix/POSIX thông thường, một **thành phần tên tệp** không được chứa:

- Byte NUL (`0x00`) vì chuỗi pathname trong các API truyền thống kết thúc bằng NUL.
- Dấu gạch chéo `/` vì nó phân cách các thành phần đường dẫn.

Tùy filesystem và quyền, tên tệp **có thể chứa** dấu cách, tab, newline, dấu nháy, dấu `*`, dấu `?`, dấu gạch nối ở đầu và các byte không phải NUL khác. Vì NUL bị cấm bên trong tên, nó là dấu phân cách không nhập nhằng cho **các pathname Unix**.

**Không suy rộng** rằng NUL là dấu phân cách phù hợp cho mọi dữ liệu tùy ý. Nếu trường dữ liệu được phép chứa byte `0x00`, giao thức NUL-delimited sẽ không tự phân biệt được byte dữ liệu với dấu phân cách. Khi đó cần định dạng có độ dài bản ghi, escaping hoặc cấu trúc dữ liệu khác.

## 2. Vì sao danh sách tên tệp phân cách bằng newline dễ sai?

Giả sử một thư mục chứa ba tệp:

```text
normal.txt
name with spaces.txt
line
break.txt
```

Nhìn như có **bốn dòng**, nhưng `line` và `break.txt` có thể là **một tên tệp** chứa ký tự newline ở giữa.

Một lệnh như:

```bash
find . -type f -print
```

thường in mỗi pathname theo định dạng văn bản có newline cuối dòng. Khi đầu vào có pathname chứa newline, **không thể xác định ranh giới tên tệp một cách đáng tin cậy chỉ bằng cách tách theo dòng**.

Ngay cả nếu tên không chứa newline, cách sau cũng không an toàn:

```bash
# KHONG DUNG de duyet ten file tuy y
for file in $(find . -type f -print); do
  printf 'Found: %s\n' "$file"
done
```

Lý do:

1. `$(...)` dùng **command substitution**, kết quả được đưa về chuỗi.
2. Vì không quote, shell có thể **word splitting** theo `IFS`: dấu cách, tab, newline tách tên thành nhiều từ.
3. Sau word splitting, **pathname expansion** có thể xử lý `*`, `?`, `[` trong dữ liệu, tạo thêm tên ngoài ý muốn.
4. Command substitution loại bỏ các newline cuối kết quả, làm mất thêm thông tin về bản ghi.

Đặt nháy kép quanh toàn bộ command substitution cũng không giải quyết ranh giới danh sách:

```bash
# Van KHONG phai mot danh sach pathname dung
all_files="$(find . -type f -print)"
```

Kết quả là **một biến chuỗi**, không phải mảng gồm nhiều tên tệp. Nếu một pathname có newline, không có cách suy ra chắc chắn phần newline nào là dấu phân cách và phần nào thuộc tên tệp. Một khi ranh giới đã mất, việc thay newline bằng NUL **không thể khôi phục chính xác** trong trường hợp tổng quát.

## 3. Cặp công cụ cốt lõi: `find -print0` và `xargs -0`

Trên nhiều hệ Unix-like, `find` có tùy chọn **`-print0`** để in **mỗi pathname và một byte NUL** thay cho newline; `xargs` có **`-0`** để đọc các đối số phân cách bằng byte NUL.

```bash
find . -type f -print0 | xargs -0 ...
```

Hình thức `...` chỉ là chỗ giữ chỗ cho chương trình và các đối số của nó; không phải một lệnh đầy đủ. Hai phía phải thống nhất **cùng giao thức**:

```mermaid
flowchart LR
    A["find duyệt tệp"] -->|"pathname + 0x00"| B["Pipe byte"]
    B -->|"đọc đến NUL"| C["xargs -0"]
    C -->|"argv tách biệt"| D["Chương trình đích"]
```

`-print0` và `-0` giải quyết **ranh giới đối số**, không tự xác nhận rằng tệp an toàn, tồn tại mãi, hoặc người chạy có quyền xử lý.

### 3.1. Ví dụ an toàn với GNU `xargs`

Giả sử biến `root` trỏ đến thư mục tin cậy và bạn muốn tìm các tệp chứa chuỗi literal `ERROR`:

```bash
root=.
find "$root" -type f -name '*.log' -print0 |
  xargs -0 -r grep -Fl -- 'ERROR'
```

Giải thích:

- `find "$root"` duyệt từ thư mục đã được xác định, thay vì dựng câu lệnh từ chuỗi shell chưa kiểm soát.
- `-name '*.log'` chọn tên `.log`; **phải quote glob** để `find` nhận nguyên mẫu.
- `-print0` xuất các pathname NUL-delimited.
- `xargs -0` chuyển mỗi pathname thành **một đối số** dù có khoảng trắng hoặc newline.
- `-r` (*no-run-if-empty*) là tùy chọn của **GNU xargs**: không gọi `grep` nếu không có đầu vào. Hành vi và tùy chọn có thể khác trên BSD/macOS; cần kiểm tra bản `xargs` thật.
- `grep -F` tìm literal, `-l` chỉ in tên file khớp, `--` đánh dấu hết option nếu bản `grep` hỗ trợ.

**Lưu ý:** đầu ra từ `grep -l` mặc định có thể lại là **tên tệp phân cách bằng newline**. Pipeline trên an toàn ở đoạn **đưa đường dẫn vào `grep`**, nhưng nếu định **chuyển kết quả tên tệp của `grep` sang chương trình khác**, phải yêu cầu một định dạng đầu ra phân cách NUL phù hợp hoặc dùng cơ chế khác. Với GNU `grep`, `-Z` có thể in NUL sau mỗi tên file; cần phân biệt `-Z` và `-z` ở phần sau.

Cũng cần kiểm tra mã lỗi của `xargs` và `grep`: `grep` có thể trả `1` khi không tìm thấy bản ghi phù hợp; `xargs` có thể trả mã tổng hợp khác mã của lệnh con. Đừng coi “không in gì” là bằng chứng chắc chắn công cụ đã chạy thành công.

### 3.2. Dùng `find -exec` để tránh khâu serialize/parse

Khi chỉ cần chạy một chương trình trên các pathname tìm được, có thể không cần giao thức NUL:

```bash
find "$root" -type f -name '*.log' \
  -exec grep -Fl -- 'ERROR' {} +
```

`find -exec ... {} +` xây dựng **danh sách đối số thực** cho lệnh đích, không tạo danh sách text rồi tách lại theo khoảng trắng. Cú pháp này thường là lựa chọn di động, rõ ràng khi chương trình đích chấp nhận nhiều pathname. Cần xem cách `find` báo lỗi và trạng thái của các lời gọi `grep` trong từng hệ; không phải mọi mã thoát qua `-exec` đều hiển thị như khi gọi một `grep` duy nhất.

**Khi nào dùng cách nào?**

| Nhu cầu | Hướng tiếp cận |
| --- | --- |
| `find` tìm rồi gọi một chương trình trên các file | `find ... -exec program ... {} +` tránh thêm parser trung gian. |
| Truyền danh sách pathname qua stdin cho `xargs` | `find ... -print0 | xargs -0 ...`. |
| Bash cần kiểm tra từng tên trong vòng lặp | `find ... -print0 | while IFS= read -r -d '' ...`. |
| Cần lưu danh sách tên trong bộ nhớ Bash | `mapfile -d ''` (Bash phù hợp) hoặc mảng, cân nhắc bộ nhớ và lỗi producer. |
| Công cụ chỉ chấp nhận đầu vào theo dòng | Không thể coi nó an toàn cho mọi tên Unix; cần công cụ/API hỗ trợ ranh giới khác. |

## 4. Đọc từng bản ghi NUL trong Bash

Bash hỗ trợ `read -d delim` để chọn ký tự kết thúc bản ghi. Với `-d ''` (**chuỗi delimiter rỗng**), `read` của Bash đọc tới **NUL**. Dạng thường dùng:

```bash
find "$root" -type f -print0 |
  while IFS= read -r -d '' path; do
    printf 'Path: %q\n' "$path"
  done
```

Ba chi tiết không được bỏ:

1. **`IFS=`**: ngăn `read` loại bỏ hoặc xử lý khoảng trắng ở đầu/cuối tên theo cơ chế tách trường.
2. **`-r`**: giữ nguyên backslash trong đường dẫn; không diễn giải backslash làm escape của `read`.
3. **`-d ''`**: dừng ở byte NUL thay vì newline. Bản ghi có thể chứa newline mà vẫn là **một chuỗi pathname**.

`printf '%q'` là định dạng của **Bash printf** để hiển thị một biểu diễn được escape, giúp phân biệt các tên chứa khoảng trắng/newline khi debug. Đừng dùng văn bản hiển thị này như định dạng dữ liệu chung cho chương trình khác; ranh giới gốc vẫn được bảo toàn ở `path`.

### 4.1. Thực hành tạo tên tệp khó bằng thư mục tạm

Ví dụ sau dành cho Bash trên Unix-like có `mktemp`, `find` hỗ trợ `-print0`. Nó **chỉ tạo tệp thử trong một thư mục tạm riêng** và dọn khi subshell kết thúc:

```bash
(
  set -o pipefail
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  : > "$demo_dir/normal.txt"
  : > "$demo_dir/file with spaces.txt"
  : > "$demo_dir/"$'line\nbreak.txt'
  : > "$demo_dir/-leading-dash.txt"

  find "$demo_dir" -type f -print0 |
    while IFS= read -r -d '' path; do
      printf 'Found: %q\n' "$path"
    done
)
```

Đoạn trên cố ý tạo một pathname chứa **newline thật** bằng ANSI-C quoting `$'line\nbreak.txt'` của Bash. Khi duyệt bằng `read -d ''`, pathname ấy vẫn là **một đối số/chuỗi**, không bị tách thành hai.

- Lệnh `:` là builtin shell không tạo nội dung; redirection `>` mới tạo tệp rỗng.
- `mktemp -d` tạo thư mục thử độc lập; `trap` dọn thư mục đó khi subshell kết thúc trong trường hợp thông thường.
- `rm -rf -- "$demo_dir"` chỉ an toàn ở đây vì `demo_dir` được tạo bởi `mktemp` và được giữ trong phạm vi ví dụ. **Không dùng `rm -rf` trên đường dẫn từ người dùng hoặc biến chưa kiểm tra.**
- `set -o pipefail` giúp trạng thái tổng hợp phản ánh lỗi phía `find`, thay vì chỉ trạng thái vòng lặp; vẫn cần xử lý lỗi chủ động nếu ứng dụng yêu cầu chính xác từng trạng thái.
- `trap EXIT` không được bảo đảm chạy khi bị `SIGKILL`, mất điện hoặc sự cố hệ thống.

Để tự quan sát sự khác biệt, thay `-print0` bằng `-print` rồi đọc theo dòng trong một thử nghiệm **chỉ in dữ liệu**. Bạn sẽ thấy tên chứa newline bị chia sai; đừng dùng kết quả đó cho thao tác xóa hoặc ghi đè.

### 4.2. EOF không giống NUL; thiếu NUL cuối có ý nghĩa

`read -d ''` trả thành công khi tìm thấy delimiter NUL. Nếu nguồn kết thúc với **một đoạn dữ liệu chưa có byte NUL cuối**, `read` có thể trả trạng thái khác 0 vì gặp EOF trước delimiter, dù biến đã nhận phần dữ liệu cuối.

Do đó vòng lặp:

```bash
while IFS= read -r -d '' record; do
  printf '[%q]\n' "$record"
done
```

ngầm yêu cầu **mọi bản ghi đều kết thúc bằng NUL**. Điều này phù hợp với hợp đồng của `find -print0`. Nếu giao thức tùy chỉnh cho phép bản ghi cuối không có delimiter, cần thiết kế quy tắc rõ ràng (và xử lý trường hợp EOF riêng). Với dữ liệu cần tính toàn vẹn, một bản ghi thiếu NUL cuối có thể là **dấu hiệu luồng bị cắt**; không nên âm thầm coi như hợp lệ.

### 4.3. Vòng lặp phía sau pipe có thể ở subshell

Trong Bash, mỗi thành phần pipeline thường chạy trong một môi trường tiến trình/phân shell riêng (có ngoại lệ cấu hình như `lastpipe`). Do đó:

```bash
count=0

printf 'A\0B\0' |
  while IFS= read -r -d '' item; do
    count=$((count + 1))
  done

printf 'Count outside: %s\n' "$count"
```

`count` bên ngoài thường vẫn bằng `0`, vì cập nhật diễn ra trong phần vòng lặp thuộc pipeline. **Đây không phải lỗi của NUL**, mà là quy tắc phạm vi biến và pipeline.

Nếu cần giữ mảng/biến ở shell hiện tại, có thể dùng process substitution của Bash:

```bash
count=0
while IFS= read -r -d '' item; do
  count=$((count + 1))
done < <(printf 'A\0B\0')

printf 'Count: %s\n' "$count"
```

Dạng này giữ `count` trong shell gọi, nhưng **mã thoát của producer trong process substitution không tự trở thành mã thoát của vòng lặp**. Khi producer là `find` hoặc chương trình có thể thất bại, cần cơ chế riêng để theo dõi lỗi; không coi ví dụ trên là một giải pháp thu đầy đủ mọi trạng thái lỗi.

## 5. Vì sao không thể cất NUL trong biến chuỗi Bash?

Biến chuỗi Bash **không chứa được byte NUL** như một ký tự dữ liệu nội bộ theo cách các luồng byte có thể chứa. Hệ quả:

```bash
# KHONG DUNG: command substitution khong bao toan NUL
all_paths=$(find "$root" -type f -print0)
```

Không nên dùng cách trên. Bash có thể bỏ qua NUL và cảnh báo về **null byte trong command substitution**, khiến ranh giới bản ghi bị mất. Tự tách lại bằng dấu cách hoặc newline là không thể phục hồi các pathname tổng quát.

**Phân biệt quan trọng:**

- Mỗi **tên tệp riêng lẻ** không chứa NUL, nên có thể lưu trong một biến Bash như `path`.
- Một **luồng gồm nhiều tên có NUL phân cách** nên được giữ trong **pipe/tệp nhị phân** hoặc **chuyển thành một mảng phần tử** khi đọc, không chứa thẳng trong một biến chuỗi.
- Mảng Bash giữ **ranh giới phần tử** riêng, không cần lưu dấu phân cách NUL ở bên trong mỗi phần tử.

### 5.1. Dùng mảng Bash với `mapfile -d ''`

Trong Bash hỗ trợ tùy chọn delimiter của `mapfile` (ví dụ Bash 4.4 trở lên):

```bash
mapfile -d '' -t paths < <(find "$root" -type f -print0)

printf 'So file: %s\n' "${#paths[@]}"
for path in "${paths[@]}"; do
  printf 'Path: %q\n' "$path"
done
```

`mapfile -d ''` dùng NUL làm delimiter; `-t` bỏ delimiter khỏi từng phần tử. Mỗi tên tệp trở thành **một phần tử mảng** dù chứa khoảng trắng hoặc newline. Tuy nhiên:

- Mảng phải được cấp phát trong bộ nhớ; không phù hợp nếu có hàng triệu đường dẫn hoặc dữ liệu rất lớn.
- Dạng `< <(find ...)` dùng **process substitution**, không tự bảo đảm bạn đã phát hiện mọi lỗi của tiến trình `find`.
- Bash mặc định trên một số hệ macOS cũ (ví dụ Bash 3.2) không có đủ các tùy chọn này. Hãy kiểm tra phiên bản Bash trước khi dùng.

Nếu cần di động hơn giữa các bản Bash, có thể dùng `while IFS= read -r -d ''` và lưu phần tử vào mảng:

```bash
paths=()
while IFS= read -r -d '' path; do
  paths+=("$path")
done < <(find "$root" -type f -print0)
```

Đây vẫn là Bash, và vẫn có hạn chế về quan sát lỗi của **producer** qua process substitution. Nếu chỉ xử lý từng file rồi bỏ, ưu tiên **streaming** bằng vòng lặp thay vì giữ mọi pathname trong RAM.

## 6. Các công cụ có chế độ NUL-delimited không phải lúc nào cũng giống nhau

Nhiều tiện ích GNU có tùy chọn làm việc với bản ghi phân cách bằng NUL. Nhưng **không phải mọi phiên bản BSD/macOS/BusyBox đều có cùng cờ**, và có một số cờ cùng chữ nhưng ý nghĩa khác nhau.

| Công cụ/tùy chọn | Ý nghĩa thường gặp | Lưu ý |
| --- | --- | --- |
| `find ... -print0` | In pathname và byte NUL. | Có trên nhiều triển khai Unix-like; xác minh trên hệ đích. |
| `xargs -0` | Đọc đối số phân cách bằng NUL. | Thường có trên GNU/BSD, nhưng chi tiết và tùy chọn khác có thể khác. |
| `sort -z` | Đọc/ghi các bản ghi kết thúc bằng NUL. | Phổ biến trong GNU coreutils; không phải cú pháp POSIX cơ bản. |
| `uniq -z` | Xử lý bản ghi theo NUL thay vì newline. | Kiểm tra công cụ và phiên bản. |
| `grep -z` | Coi đầu vào có các bản ghi/dòng phân cách bằng NUL. | GNU grep và một số triển khai; ảnh hưởng ý nghĩa neo và đơn vị so khớp. |
| `grep -Z` | Dùng NUL **sau tên tệp** ở những chế độ đầu ra có tên file. | **Khác** `grep -z`. |
| `tr`, `od`, `xxd` | Xử lý/quan sát byte. | Không phải mọi thao tác lọc bằng các công cụ này đều giữ ranh giới NUL. |

### 6.1. `sort -z` và `uniq -z` với dữ liệu thật

Ví dụ **dành cho môi trường có GNU `sort`/`uniq`**:

```bash
printf 'pear\0apple\0pear\0' |
  LC_ALL=C sort -z |
  uniq -z |
  while IFS= read -r -d '' item; do
    printf 'Item: [%s]\n' "$item"
  done
```

Kết quả hiển thị hai bản ghi `apple` và `pear` theo thứ tự byte trong môi trường `LC_ALL=C`. Trong pipeline, mọi công đoạn trung gian trước `while` cần hỗ trợ NUL; nếu thay `sort -z` bằng `sort` theo dòng, dữ liệu bị hiểu sai từ bước đó.

Với tên tệp chứa newline, in `Item: [%s]` ra terminal có thể trở nên khó đọc, nhưng **biến `item` vẫn giữ nguyên một bản ghi**. Khi debug đường dẫn, dùng `printf '%q\n' "$item"` trong Bash để phân biệt newline literal với ranh giới bản ghi.

### 6.2. Phân biệt `grep -z` và `grep -Z`

Hai cờ có thể khiến người học nhầm lẫn:

- **`grep -z`** (trên GNU grep) thay đơn vị đầu vào/đầu ra từ **dòng phân cách newline** sang **bản ghi phân cách NUL**.
- **`grep -Z`** (*null*) làm đầu ra tên tệp kết thúc bằng **NUL** thay vì ký tự thường dùng sau tên tệp trong những chế độ như `-l`.

Ví dụ GNU:

```bash
printf 'red\0blue\0green\0' | grep -az 'blue' | od -An -tx1
```

`-z` khiến `grep` xử lý bản ghi NUL; `-a` yêu cầu xử lý như text trong ví dụ GNU và tránh một số nhánh xử lý binary của `grep`. Kết quả byte có thể chứa `62 6c 75 65 00` (tức `blue` và dấu NUL). Khi dùng trên dữ liệu tổng quát, cần xem phiên bản, chế độ binary, locale và yêu cầu đầu ra.

Nếu muốn **in danh sách tên file khớp** mà đường dẫn có thể chứa newline, dùng một chế độ hỗ trợ `-Z` tương ứng, ví dụ trên GNU grep:

```bash
find "$root" -type f -name '*.log' -print0 |
  xargs -0 -r grep -FlZ -- 'ERROR'
```

Trong trường hợp này, `grep -lZ` ghi pathname kết thúc bằng NUL; **stdout có thể truyền tiếp cho consumer NUL-aware**. Tuy nhiên, `xargs` có thể gọi `grep` nhiều lần và trả mã tổng hợp; khi không có file hoặc không có match, cần xác định rõ yêu cầu mã thoát.

### 6.3. `tr '\0' '\n'` chỉ phù hợp cho hiển thị có ràng buộc

Có người chuyển dữ liệu NUL thành newline bằng:

```bash
printf 'A\0B\0' | tr '\0' '\n'
```

Cách này hữu ích để **nhìn nhanh dữ liệu vô hại** trong trường hợp các bản ghi chắc chắn không chứa newline. Nhưng với danh sách pathname Unix tổng quát, kết quả lại trở thành **định dạng mơ hồ**, vì một pathname có newline sẽ trông như nhiều pathname.

**Không chuyển NUL sang newline ở giữa một pipeline rồi sau đó lại dùng newline để phân tích/điều khiển thao tác file**. Chỉ làm khi đã chấp nhận mất tính bảo toàn ranh giới hoặc khi dữ liệu có hợp đồng cấm newline nội bộ.

## 7. Binary safety, stdout và mã thoát của pipeline

Giao thức NUL-delimited là giao thức **theo byte**. Vì vậy, các thành phần trong pipeline phải giữ dữ liệu ở dạng byte và không vô tình chuyển mã hóa, tách dòng hoặc trộn log.

### 7.1. Không gộp stderr vào stdout dữ liệu NUL

Lệnh sau dễ làm hỏng giao thức:

```bash
# KHONG NEN: stderr text co the tro thanh byte rac trong luong ban ghi
find "$root" -type f -print0 2>&1 |
  xargs -0 -r some_program
```

Nếu `find` báo lỗi quyền truy cập bằng text trên stderr, `2>&1` trộn thông báo lỗi **không kết thúc bằng NUL** vào stdout chứa pathname NUL. `xargs -0` có thể hiểu thông báo lỗi đó thành **một tên/đối số**. Đây là lỗi cả về tính đúng đắn lẫn an toàn.

Hướng đúng là **giữ stderr riêng**:

```bash
find "$root" -type f -print0 |
  xargs -0 -r some_program
```

Ví dụ `some_program` chỉ là tên giữ chỗ, cần thay bằng chương trình thật đã kiểm tra. Nếu phải ghi log lỗi, chuyển stderr sang một tệp riêng hoặc kênh log riêng, **không trộn vào protocol stream**.

### 7.2. Dùng `pipefail` để phát hiện lỗi phía producer

Trong Bash, mã thoát pipeline mặc định thường là mã của **lệnh cuối**. `find` có thể thất bại nhưng vòng lặp phía sau vẫn kết thúc bình thường, khiến status tổng hợp bị che.

Ví dụ:

```bash
(
  set -o pipefail

  if find "$root" -type f -print0 |
     while IFS= read -r -d '' path; do
       printf 'Path: %q\n' "$path"
     done
  then
    printf 'Pipeline thanh cong\n'
  else
    status=$?
    printf 'Pipeline that bai, ma: %s\n' "$status" >&2
  fi
)
```

Cú pháp xuống dòng của `if ... | while ...` ở ví dụ là hợp lệ trong Bash: toàn bộ pipeline là điều kiện của `if`. `pipefail` làm status pipeline phản ánh lỗi của thành phần bên trái hoặc bên phải theo quy tắc Bash. Đây là trạng thái **tổng hợp**, không nhất thiết cho biết thành phần nào lỗi nếu nhiều thành phần cùng thất bại.

### 7.3. Tránh nhầm `xargs` exit code với exit code của chương trình đích

`xargs` có thể gộp nhiều lời gọi và ánh xạ lỗi thành mã riêng. Trên GNU xargs, ví dụ, mã `123` có thể thể hiện ít nhất một invocation của lệnh con trả trạng thái từ 1 đến 125; nó **không** có nghĩa chính chương trình con trả `123`.

Nếu cần báo cáo chính xác file nào lỗi và mã của từng file, hãy cân nhắc:

- Vòng lặp Bash NUL-aware gọi từng chương trình và thu mã sau mỗi lời gọi.
- `find -exec` với cơ chế báo lỗi theo triển khai.
- Một chương trình điều phối có API pathname/argument tách biệt và thu kết quả từng công việc.

Chạy nhiều file trong một `xargs` nhanh hơn trong một số tình huống, nhưng độ chi tiết của chẩn đoán có thể thấp hơn một vòng lặp tuần tự.

### 7.4. Dữ liệu lớn và backpressure

- Một pipe truyền byte theo bộ đệm giới hạn. Nếu consumer chậm, producer có thể **bị chặn khi ghi**; đây là backpressure, không phải lỗi của NUL.
- Mảng `mapfile` giữ toàn bộ danh sách trong RAM. Với cây thư mục lớn, streaming thường phù hợp hơn.
- Nếu downstream đóng sớm, producer có thể nhận `SIGPIPE`/`EPIPE`; với `pipefail`, pipeline có thể trả lỗi kể cả khi downstream đã thu đủ số bản ghi cần thiết.
- Nếu một tiến trình con giữ đầu ghi pipe mở, consumer có thể **chờ EOF**; phải quản lý vòng đời descriptor.
- Một file tên chứa newline có thể làm log hiển thị giả dòng; dùng biểu diễn escape khi báo cáo, nhưng giữ pathname nguyên bản cho thao tác file.

## 8. PowerShell: pipeline đối tượng không tương đương NUL stream

PowerShell có pipeline **đối tượng**. Thông thường:

```powershell
Get-ChildItem -LiteralPath . -File |
    ForEach-Object {
        "Path: $($_.FullName)"
    }
```

`Get-ChildItem` truyền **đối tượng `FileInfo`** sang lệnh sau. Không cần serialize danh sách pathname thành text rồi lại parse theo newline hay NUL để duyệt file trong cùng một pipeline PowerShell. Khi gọi một API nhận path, dùng **`-LiteralPath`** khi muốn tránh wildcard parsing.

Nếu PowerShell gọi ứng dụng native nhận/ghi NUL-delimited bytes, cần phân biệt:

- **Đối tượng PowerShell** không phải những byte thô của stdin/stdout Unix.
- PowerShell có thể **giải mã text, tách thành dòng, định dạng lại hoặc mã hóa lại** nội dung qua những lệnh và phiên bản khác nhau.
- Không mặc định rằng nối trực tiếp một pipeline PowerShell `native-tool | native-consumer` bảo toàn mọi byte NUL trong mọi phiên bản và cấu hình. Một số phiên bản PowerShell 7.4 trở lên cải tiến redirection byte stream, nhưng cần xác minh đúng thao tác và phiên bản.
- Nếu yêu cầu byte-for-byte, ưu tiên giao diện **byte stream** hoặc API tiến trình/luồng được kiểm thử, thay vì chuyển bytes qua biến chuỗi rồi `Write-Output`.

### 8.1. Quan sát NUL từ một mảng byte trong PowerShell

Ví dụ này **không phụ thuộc công cụ Unix** và không tạo file:

```powershell
$bytes = [byte[]](0x41, 0x00, 0x42, 0x00)

$text = [System.Text.Encoding]::UTF8.GetString($bytes)
$parts = $text.Split(
    [char[]]@([char]0),
    [System.StringSplitOptions]::RemoveEmptyEntries
)

$parts | ForEach-Object { "Record: [$_]" }
```

Kết quả là hai bản ghi `A` và `B`. Code chủ động **giải mã UTF-8** rồi tách theo ký tự NUL; vì payload chỉ gồm ASCII, việc giải mã hợp lệ.

**Giới hạn:** tên tệp Unix ở tầng byte có thể dùng chuỗi byte không hợp lệ theo UTF-8. Nếu giải mã bằng UTF-8 với chế độ thay thế ký tự sai, tên sẽ không còn nguyên byte. Do đó ví dụ trên minh họa ý tưởng **NUL-delimited text đã biết encoding**, **không** phải giải pháp duyệt mọi pathname Unix bất kể encoding.

### 8.2. Đọc file NUL-delimited dưới dạng byte

Với một file nhỏ đã biết là UTF-8 và phân cách NUL, có thể dùng .NET trong PowerShell:

```powershell
$bytes = [System.IO.File]::ReadAllBytes('C:\temp\records.bin')
$text = [System.Text.Encoding]::UTF8.GetString($bytes)
$records = $text.Split([char[]]@([char]0), [System.StringSplitOptions]::None)
```

Đường dẫn chỉ minh họa; file cần tồn tại. `ReadAllBytes` tải **toàn bộ file vào RAM**, không phù hợp cho dữ liệu lớn. Dùng `None` giữ cả phần tử rỗng nếu có; nếu giao thức yêu cầu NUL cuối, phải **kiểm tra byte cuối** để phân biệt phần tử rỗng do delimiter cuối với bản ghi thật rỗng. Khi cần tính toàn vẹn hoặc xử lý stream lớn, dùng parser byte-oriented và quy tắc xác thực dữ liệu rõ ràng.

**Không** dùng `Get-Content` chế độ văn bản theo dòng để thay thế một parser NUL nếu mục tiêu là giữ mọi ranh giới byte.

## 9. Windows CMD không có pipeline NUL-aware tương đương Bash

`cmd.exe` có pipe và chuyển hướng, nhưng `FOR /F` của CMD chủ yếu **phân tích văn bản theo dòng/token**, không phải một consumer bản ghi NUL kiểu `read -d ''` của Bash. Vì thế:

```bat
for /F "delims=" %%F in ('dir /b') do @echo %%F
```

là một mẫu xử lý văn bản theo dòng trong **file batch**, **không phải** phương pháp tổng quát để đọc byte NUL-delimited từ chương trình ngoài. CMD còn có quy tắc `%VAR%`, `!VAR!`, quoting, caret và delayed expansion riêng, khiến việc truyền dữ liệu có ký tự đặc biệt qua nhiều tầng parser dễ sai.

Ở Windows, nếu mục tiêu chỉ là duyệt file nội bộ, thường nên dùng **PowerShell object pipeline với `Get-ChildItem`** hoặc thư viện API đường dẫn thay vì xây dựng danh sách text rồi tách lại. Nếu đang dùng NUL-delimited output của một tiện ích Unix trong WSL/Git Bash, hãy **giữ xử lý trong môi trường công cụ hỗ trợ `-0`** hoặc chuyển bằng API byte stream đã kiểm thử.

Một bẫy khác: chế độ Unicode output của CMD (`cmd /U`) có thể xuất **UTF-16LE**, trong đó nhiều ký tự ASCII chứa byte `00` như **phần của mã hóa ký tự**. **Không** diễn giải mọi byte `00` trong UTF-16LE là dấu phân cách tên tệp; phải biết giao thức và encoding của luồng trước khi phân tích.

## 10. NUL và an toàn dữ liệu: quy tắc không được bỏ qua

NUL-delimited giải quyết **một loại lỗi**: ranh giới giữa các bản ghi có thể chứa newline. Nó **không** tự bảo vệ khỏi mọi rủi ro khi xử lý file.

| Rủi ro | Cách giảm thiểu |
| --- | --- |
| Tên có khoảng trắng, tab, newline | Dùng `-print0`, `-0`, `read -r -d ''` hoặc `find -exec`; quote `"$path"`. |
| Tên bắt đầu bằng dấu `-` | Dùng `--` nếu chương trình hỗ trợ, hoặc đường dẫn có tiền tố rõ ràng như `./name`. |
| Tên có glob/metacharacter | Không `eval` hoặc `sh -c` từ input; truyền từng argv đã quote. |
| Stderr lẫn vào danh sách NUL | Giữ stderr riêng, không `2>&1` vào protocol stream. |
| Producer thất bại nhưng consumer thành công | Bật `pipefail` trong Bash, thu mã thoát phù hợp. |
| Danh sách quá lớn | Xử lý streaming thay vì đọc toàn bộ vào mảng/bộ nhớ. |
| Path traversal/symlink | Giới hạn quyền và phạm vi tìm kiếm, kiểm tra tại thời điểm sử dụng, không coi NUL là sandbox. |
| Tên tệp chứa newline giả log | Khi debug, in dạng escaped, không tái phân tích log hiển thị như danh sách gốc. |
| Dữ liệu chứa NUL nội bộ | Chọn giao thức có độ dài/escaping khác; NUL không còn là dấu phân cách duy nhất. |
| File thay đổi trong lúc duyệt | Xử lý lỗi từng thao tác và lưu ý race/time-of-check-to-time-of-use. |

### 10.1. `-print0` không giải quyết command injection khi gọi shell thứ hai

Ví dụ sau **không nên dùng** cho danh sách file có nguồn không tin cậy:

```bash
# KHONG AN TOAN: shell con se phan tich lai chuoi du lieu
find "$root" -type f -print0 |
  xargs -0 -I{} sh -c 'some_program {}'
```

Tên chứa dấu nháy, dấu chấm phẩy, `$()` hoặc ký tự cú pháp có thể bị shell con **diễn giải thành lệnh**. Giải pháp là gọi chương trình trực tiếp bằng argv:

```bash
find "$root" -type f -print0 |
  xargs -0 -r some_program --
```

Ví dụ này chỉ hợp lệ nếu bản `xargs` hỗ trợ `-r` và `some_program` hỗ trợ `--`; cần thay placeholder bằng chương trình thật và đọc tài liệu CLI của nó. `-0` giữ đúng đối số, **không tự đảm bảo executable hay nội dung file đáng tin cậy**.

Nếu bắt buộc dùng shell con, phải truyền tên file qua **đối số vị trí**, không chèn nội dung tên vào mã shell. Nhưng với đa số tác vụ, gọi executable trực tiếp hoặc `find -exec` là cách giảm rủi ro tốt hơn.

### 10.2. Khả năng đọc và lưu lại không đồng nghĩa toàn vẹn

Một consumer có thể dừng sớm, pipeline lỗi hoặc file output hết dung lượng. Nếu bạn cần kiểm chứng danh sách đầy đủ, hãy xác định:

- Có đầy đủ dấu NUL cuối mỗi bản ghi không?
- Producer có trả mã thành công không?
- Consumer có thực sự xử lý hết mọi bản ghi không?
- Nếu cần tính toàn vẹn, có kiểm đếm, checksum hoặc định dạng dữ liệu hỗ trợ xác thực không?

`tee` kiểu Unix có thể sao chép byte từ một NUL stream tới file và stdout, nhưng không tự kiểm tra tính đầy đủ hoặc đảm bảo lưu bền dữ liệu. Không chuyển stream này qua một công cụ text line-oriented ở giữa nếu chưa kiểm tra hành vi.

## 11. Checklist chẩn đoán pipeline NUL-delimited

Nếu một script báo sai tên tệp hoặc mất file có dấu cách/newline, kiểm tra theo thứ tự:

1. **Kiểm tra nguồn:** producer đang xuất `-print`, `-print0` hay định dạng khác? Có một byte `00` sau **mỗi** record không?
2. **Xem hex đầu ra:** dùng `od -An -tx1` hoặc hex dumper đáng tin; terminal thường không hiện NUL.
3. **Kiểm tra consumer:** `xargs -0`, `read -d ''` hoặc parser tương ứng có đang bật không?
4. **Kiểm tra việc quote:** biến pathname đã được dùng như `"$path"`/`"${paths[@]}"` chưa?
5. **Tìm command substitution:** có `$(find ... -print0)` khiến Bash làm mất NUL không?
6. **Kiểm tra stderr:** có `2>&1` làm thông báo lỗi lẫn vào stream dữ liệu không?
7. **Kiểm tra mã pipeline:** có che lỗi producer vì chỉ lấy mã consumer không?
8. **Kiểm tra phạm vi biến:** vòng `while` trong pipeline chạy subshell hay dùng process substitution?
9. **Kiểm tra hỗ trợ công cụ:** `sort -z`, `grep -z`, `xargs -r` có tồn tại trên máy/runner thật không?
10. **Kiểm tra encoding:** có khâu nào chuyển bytes qua text UTF-8/UTF-16 hoặc PowerShell object pipeline không?
11. **Kiểm tra phần tử cuối:** stream có bị cắt và thiếu NUL kết thúc không?
12. **Trước khi sửa/xóa tệp:** in tên dạng escaped và kiểm tra đúng danh sách, không chạy lệnh ghi/xóa trên output bị tách nhầm.

## 12. Bài thực hành

### Bài A — Nhận diện NUL theo byte

Chạy trong Bash/Unix-like:

```bash
printf 'cat\0dog\0' | od -An -tx1
printf 'cat\ndog\n' | od -An -tx1
```

Hãy chỉ ra byte `00` và byte `0a` ở mỗi câu lệnh. Vì sao terminal có thể hiển thị hai lệnh gần giống nhau nhưng **không có cùng giao thức phân tách**?

### Bài B — Đọc hai record NUL

```bash
printf 'one\0two\0' |
  while IFS= read -r -d '' value; do
    printf 'Record: [%s]\n' "$value"
  done
```

Dự đoán số vòng lặp và đầu ra. Thử thay `-d ''` bằng `read -r` mặc định và quan sát tại sao EOF/newline làm hành vi khác.

### Bài C — Tên tệp có dấu cách và newline

Chạy ví dụ `mktemp` ở phần 4.1. Quan sát biểu diễn `%q` của pathname chứa dấu cách, newline và dấu gạch nối đầu. Sau đó thay `-print0` bằng `-print` **chỉ trong thử nghiệm in**; giải thích vì sao một tên file có thể trở thành nhiều “dòng kết quả” và vì sao không được dùng kết quả đó làm nguồn xóa file.

### Bài D — Phân biệt `xargs -0` với `xargs` thông thường

Giả sử producer xuất ba tên tệp: `a.txt`, `file with spaces.txt` và `line` + newline + `break.txt`, mỗi tên kết thúc bằng NUL. Mô tả cách `xargs -0` và `xargs` thông thường tạo argv khác nhau. Nếu dùng GNU xargs, giải thích ích lợi của `-r` khi không có record.

### Bài E — Bash variable và process substitution

Vì sao cách sau **không** bảo toàn ranh giới?

```bash
paths=$(printf 'a\0b\0')
```

Hãy thay bằng một vòng `while IFS= read -r -d ''` hoặc mảng `mapfile -d ''` (trên phiên bản Bash hỗ trợ). Giải thích sự khác nhau giữa biến chuỗi chứa **một pathname** và mảng gồm **nhiều pathname**; lưu ý việc lấy mã thoát producer trong process substitution.

### Bài F — GNU `sort -z`, `uniq -z` và kiểm tra hex

```bash
printf 'b\0a\0b\0' |
  LC_ALL=C sort -z |
  uniq -z |
  od -An -tx1
```

Hãy giải mã kết quả thành hai record `a` và `b` kết thúc bằng NUL. Nếu một công đoạn bỏ `-z`, kết quả có còn bảo toàn bản ghi không?

### Bài G — Pipeline CI bị lỗi do trộn stderr

Một script dùng:

```bash
find "$root" -type f -print0 2>&1 |
  xargs -0 -r some_program
```

Hãy xác định hai vấn đề độc lập: **thông báo lỗi text làm hỏng protocol** và **mã lỗi `find` có thể bị che**. Đề xuất cách giữ stderr riêng, bật `pipefail` trong Bash và chọn executable đáng tin. Không coi `some_program` là lệnh có sẵn: hãy thay bằng công cụ thật đã xác minh trước khi chạy.

### Bài H — PowerShell và CMD

Trong PowerShell, giải thích vì sao pipeline `Get-ChildItem | ForEach-Object` không cần tách danh sách pathname bằng NUL. Nếu phải đọc một file NUL-delimited bên ngoài, bạn sẽ dùng API bytes và encoding như thế nào? Trong CMD, vì sao `FOR /F` không thể thay thế parser NUL, và vì sao xuất UTF-16LE có chứa byte `00` không đồng nghĩa bản ghi phân cách NUL?

**Kết quả cần đạt:** người học hiểu NUL (`0x00`) là **dấu phân cách bản ghi an toàn cho pathname Unix**, biết giữ giao thức từ producer đến consumer bằng `-print0`/`-0`/`read -d ''`, xử lý quoting, phạm vi biến, mã thoát và stderr, đồng thời phân biệt các giới hạn của Bash strings, GNU utilities, PowerShell object pipeline và CMD trong tự động hóa.
