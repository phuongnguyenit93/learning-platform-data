# Ảnh hưởng của pipeline tới phạm vi biến

Trong Bash, đoạn lệnh `count=0; printf 'a\nb\n' | while read -r line; do ((count += 1)); done; echo "$count"` thường in **`0`**, không phải `2`. Vòng lặp đã đọc và xử lý hai dòng, nhưng thay đổi biến dường như “biến mất”. Đây là một trong những lỗi khó hiểu nhất khi chuyển từ lệnh đơn sang **pipeline** trong shell.

Trong chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích vì sao pipeline có thể thay đổi **phạm vi và môi trường thực thi của biến**, cách tránh mất trạng thái ở Bash, sự khác biệt giữa `|` và `&&`/`||`/`;`, và đối chiếu với PowerShell. Hiểu cơ chế này giúp viết script, kiểm soát tiến trình, xử lý luồng vào ra và mã thoát an toàn, dễ kiểm tra khi chạy trên Linux, macOS, Windows, IDE hoặc hệ thống CI.

Sau bài học, bạn có thể:

- Giải thích vì sao một vòng `while read` nằm **bên phải pipeline** thường không cập nhật biến của shell cha trong Bash.
- Phân biệt **subshell**, **tiến trình con**, **phạm vi biến của shell** và **môi trường được kế thừa**.
- Dùng chuyển hướng đầu vào, process substitution, here-string hoặc `mapfile` để giữ kết quả ở đúng phạm vi trong Bash.
- Hiểu giới hạn và điều kiện của tùy chọn `lastpipe`, sự khác nhau giữa Bash và POSIX `sh`/ksh.
- Phân biệt ảnh hưởng của pipeline `|` với ghép lệnh `;`, `&&`, `||`.
- Kiểm tra mã thoát từng thành phần bằng `PIPESTATUS` và `pipefail`, tránh nhầm mất biến với lỗi dữ liệu.
- Dự đoán hành vi trong PowerShell: pipeline đối tượng, `ForEach-Object` thông thường, `-Parallel` và job.

## 1. Phân biệt một giá trị biến với dữ liệu chảy qua pipe

Trong shell, **biến** là trạng thái mà môi trường shell đang giữ, còn **pipe** kết nối dữ liệu đầu ra của một lệnh với đầu vào của lệnh khác:

```bash
producer | consumer
```

Ví dụ:

```bash
printf '%s\n' 'alpha' 'beta' | wc -l
```

Kết quả là `2` vì `wc -l` đếm hai ký tự xuống dòng trong dữ liệu nó đọc. `wc` không cần thay đổi biến trong shell đang gọi.

Ngược lại, khi dùng vòng lặp để cập nhật `count`:

```bash
count=0

printf '%s\n' 'alpha' 'beta' |
while IFS= read -r line; do
  ((count += 1))
done

printf 'Số dòng ngoài pipeline: %s\n' "$count"
```

Trong **Bash mặc định trên nhiều hệ**, kết quả là:

```text
Số dòng ngoài pipeline: 0
```

Không có nghĩa vòng lặp không chạy. Nó đã tăng `count` trong **môi trường thực thi khác** rồi kết thúc; `count` của shell cha không được cập nhật.

## 2. Pipeline có thể tạo môi trường subshell cho các thành phần

Với pipeline của Bash, thông thường **mỗi thành phần** được thực hiện trong một môi trường subshell riêng. Một thành phần có thể là lệnh ngoài, builtin, nhóm lệnh hoặc cấu trúc `while`.

```mermaid
flowchart TD
    A["Bash cha: count=0"] --> B["Pipeline"]
    B --> C["Thành phần trái: printf"]
    B --> D["Thành phần phải: while read"]
    C -->|"stdout -> stdin"| D
    D --> E["count trong subshell: 0 -> 1 -> 2"]
    A --> F["Bash cha sau pipeline: count vẫn là 0"]
```

Trong Bash, **subshell environment** là một bối cảnh thực thi có trạng thái shell tách biệt, thường được thực hiện trong tiến trình con. Nó nhận các giá trị ban đầu từ shell gọi nhưng cập nhật biến thường **không truyền ngược**.

Không nên đồng nhất hai câu sau:

- “Lệnh con **đọc được** biến của shell cha” — điều này có thể đúng, tùy cách chạy lệnh, export và loại biến.
- “Lệnh con **thay đổi được** biến shell của cha” — điều này thường **không** đúng.

Trong ví dụ `while`, Bash dựng môi trường subshell cho thành phần pipeline ngay cả khi `while` vốn là cấu trúc của shell chứ không phải một tệp thực thi độc lập.

## 3. Kiểm chứng vòng lặp thật sự đã tăng biến

Hãy in biến ngay **bên trong** và **sau** vòng lặp:

```bash
count=0

printf 'A\nB\n' |
while IFS= read -r line; do
  ((count += 1))
  printf 'Trong vòng: line=%s count=%s\n' "$line" "$count"
done

printf 'Sau vòng: count=%s\n' "$count"
```

Trong Bash với cấu hình pipeline thông thường:

```text
Trong vòng: line=A count=1
Trong vòng: line=B count=2
Sau vòng: count=0
```

Điểm cần quan sát là **cùng một tên biến** nhưng nằm trong **hai bối cảnh**. Tên `count` không đại diện cho một vùng nhớ chia sẻ giữa tiến trình con và shell cha.

Không dùng `echo "$count"` ở ngoài để kết luận rằng pipeline không xử lý dòng nào; phải kiểm tra dữ liệu **và phạm vi biến** riêng biệt.

## 4. Subshell với dấu ngoặc tròn: cùng nguyên lý mất trạng thái

Không phải chỉ pipeline mới gây ra hiện tượng này. Trong Bash, nhóm lệnh đặt trong ngoặc tròn chạy trong môi trường subshell:

```bash
mode=parent

(
  mode=child
  printf 'Trong subshell: %s\n' "$mode"
)

printf 'Trong shell cha: %s\n' "$mode"
```

Kết quả:

```text
Trong subshell: child
Trong shell cha: parent
```

Ngoặc tròn `( ... )` khác nhóm lệnh bằng ngoặc nhọn `{ ...; }` khi nhóm ấy được chạy **độc lập**:

```bash
mode=parent

{
  mode=changed
  printf 'Trong nhóm: %s\n' "$mode"
}

printf 'Sau nhóm: %s\n' "$mode"
```

Hai lần in đều cho `changed`. Vì nhóm ngoặc nhọn chạy ở bối cảnh hiện tại trong ví dụ này, thay đổi biến được giữ.

**Nhưng ngoặc nhọn không tự giải quyết pipeline:** nếu đặt nhóm `{ ...; }` thành một thành phần của `producer | { ...; }`, Bash mặc định vẫn có thể thực hiện cả nhóm trong subshell. Phạm vi thực thi phụ thuộc **ngữ cảnh pipeline**, không chỉ dấu ngoặc.

## 5. Vì sao `producer | { ...; }` vẫn có thể không giữ biến?

Thử:

```bash
count=0

printf 'a\nb\n' | {
  while IFS= read -r line; do
    ((count += 1))
  done
  printf 'Trong nhóm pipeline: %s\n' "$count"
}

printf 'Ngoài pipeline: %s\n' "$count"
```

Trong Bash thông thường:

```text
Trong nhóm pipeline: 2
Ngoài pipeline: 0
```

Ngoặc nhọn chỉ gom các lệnh thành **một phần tử pipeline**; nó không bảo đảm phần tử ấy chạy trong shell cha.

Đây là lỗi thường gặp khi một người biết rằng `{ ...; }` không tự tạo subshell, rồi suy ra mọi nhóm ngoặc nhọn đều giữ biến ở shell cha. Điều quyết định còn là **nhóm có nằm trong pipeline hay không**.

## 6. Cách 1: đọc từ tệp bằng chuyển hướng đầu vào

Nếu nguồn dữ liệu đã nằm trong tệp, giải pháp đơn giản trong Bash là chuyển hướng stdin cho **toàn bộ vòng lặp**:

```bash
file='./records.txt'
count=0

while IFS= read -r line || [[ -n $line ]]; do
  ((count += 1))
done < "$file"

printf 'Đã đọc %s dòng\n' "$count"
```

Trong ví dụ này:

- `< "$file"` thay đổi stdin của vòng lặp **mà không đặt vòng lặp thành một phần tử pipeline**.
- `IFS=` giữ khoảng trắng đầu/cuối; `read -r` giữ backslash.
- Điều kiện `|| [[ -n $line ]]` giúp xử lý cả dòng cuối không kết thúc bằng newline khi nó có nội dung.
- Dấu nháy quanh `"$file"` bảo toàn đường dẫn có khoảng trắng.

Vòng lặp được thực hiện trong shell hiện tại và `count` giữ giá trị sau khi hoàn thành, **miễn là không có lớp subshell khác bao quanh nó**.

Khi sử dụng `set -e`, tránh tăng biến bằng `((count++))` trong vị trí lệnh độc lập: vì `((count++))` trả trạng thái thất bại khi giá trị cũ là `0`, nó có thể khiến script thoát ngoài dự kiến. Với bộ đếm bắt đầu bằng 0, `((count += 1))` đơn giản hơn.

## 7. Cách 2: process substitution cho nguồn dữ liệu là lệnh

Nếu dữ liệu đến từ một chương trình thay vì tệp, Bash hỗ trợ **process substitution**:

```bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf 'alpha\nbeta\n')

printf 'Sau vòng: %s\n' "$count"
```

Kết quả:

```text
Sau vòng: 2
```

`<(command)` tạo một nguồn dữ liệu để vòng lặp đọc như tệp/luồng. Phần `while` được thực thi **trong shell hiện tại** vì redirection áp dụng cho vòng lặp thay vì đặt vòng lặp sau dấu pipe.

Phân biệt hai cấu trúc:

| Cách viết | Vòng `while` chạy ở đâu trong Bash thông thường? | Biến `count` sau vòng |
| --- | --- | --- |
| `producer \| while ...; done` | Thành phần pipeline, thường là subshell | Không giữ thay đổi |
| `while ...; done < file` | Shell hiện tại | Giữ thay đổi |
| `while ...; done < <(producer)` | Shell hiện tại; producer chạy riêng | Giữ thay đổi của vòng |

**Lưu ý:** `<(...)` là tính năng của Bash và một số shell khác, **không thuộc POSIX `sh`**. Hơn nữa, **mã thoát của lệnh producer trong process substitution không tự trở thành mã thoát của vòng lặp**. Nếu producer có thể thất bại và bạn bắt buộc phải phát hiện lỗi đó, cần một chiến lược kiểm tra riêng.

## 8. Cách 3: here-string khi dữ liệu đã là một chuỗi

Nếu dữ liệu đã nằm trong biến Bash, có thể chuyển nội dung chuỗi vào stdin bằng here-string:

```bash
text=$'alpha\nbeta'
count=0

while IFS= read -r line; do
  ((count += 1))
done <<< "$text"

printf 'Số dòng: %s\n' "$count"
```

Vòng lặp chạy trong shell hiện tại nên `count` là `2` trong ví dụ.

Tuy nhiên, Bash here-string `<<<` **tự thêm một LF ở cuối** dữ liệu. Nếu `text` đã có LF cuối, có thể xuất hiện thêm một dòng trống khi đọc. Do đó đây là cách thuận tiện cho chuỗi ngắn nhưng không tự là phép cấp dữ liệu byte-for-byte.

Nếu cần xử lý **dữ liệu nhị phân** hoặc giữ nguyên mọi byte của tệp, hãy dùng luồng/tệp trực tiếp. Biến Bash không thể chứa byte NUL.

## 9. Cách 4: `mapfile` hoặc `readarray`

Bash có builtin `mapfile` (cũng có tên `readarray`) để đọc các dòng vào một **mảng**. Nếu stdin của lệnh đến từ redirection thay vì pipeline, mảng được tạo trong shell hiện tại:

```bash
mapfile -t records < './records.txt'

printf 'Số phần tử: %s\n' "${#records[@]}"
printf 'Dòng đầu: <%s>\n' "${records[0]-}"
```

`-t` loại bỏ dấu newline kết thúc mỗi dòng khi lưu các phần tử. Mỗi dòng là một phần tử mảng; phần tử có khoảng trắng không bị chia nhỏ như kết quả mở rộng biến không quote.

Khi dữ liệu đến từ chương trình:

```bash
mapfile -t records < <(printf 'alpha\nbeta\n')
printf 'Số phần tử: %s\n' "${#records[@]}"
```

`mapfile` chạy trong shell cha nên `records` vẫn có giá trị sau lệnh. Tuy nhiên, giống vòng `while ... < <(producer)`, **mã thoát của producer không tự được chuyển thành trạng thái của mapfile**.

Vì `mapfile` đọc dữ liệu vào bộ nhớ, với đầu ra quá lớn hoặc nguồn vô hạn, nên cân nhắc vòng lặp đọc luồng hoặc công cụ xử lý trực tuyến.

## 10. Cách 5: truyền kết quả ra ngoài bằng stdout thay vì sửa biến cha

Một hướng thiết kế khác là không yêu cầu một thành phần pipeline sửa biến của shell cha. Thay vào đó, thành phần ấy **xuất kết quả rõ ràng**:

```bash
count=$(
  printf 'alpha\nbeta\n' |
  awk 'END { print NR }'
)

printf 'Đã đọc %s dòng\n' "$count"
```

Trong ví dụ, `awk` tính số bản ghi và in `2`. Command substitution `$(...)` thu stdout để đặt vào biến `count` ở shell cha.

Ưu điểm:

- Tách **tính toán dữ liệu** khỏi **cập nhật trạng thái của shell cha**.
- Không phụ thuộc vào việc các thành phần pipeline được chạy trong subshell hay không.
- Có thể dễ thay `awk` bằng chương trình khác có hợp đồng đầu ra rõ ràng.

Nhược điểm cần biết: Bash command substitution **loại bỏ mọi ký tự LF cuối** của stdout. Phù hợp với một giá trị ngắn như số đếm, nhưng không phù hợp nếu muốn bảo toàn nguyên vẹn các dòng trống cuối của nội dung.

Nếu cần nhiều kết quả có cấu trúc, tránh cố nhét chúng thành một chuỗi rồi tách bằng dấu cách. Có thể dùng tệp tạm, định dạng dòng có quy ước rõ, hoặc công cụ/ngôn ngữ hỗ trợ cấu trúc dữ liệu phù hợp.

## 11. Tùy chọn Bash `lastpipe`: ngoại lệ cần biết

Bash có tùy chọn `lastpipe` cho phép **thành phần cuối cùng của pipeline** chạy trong shell hiện tại trong những điều kiện thích hợp, thay vì luôn chạy trong subshell.

Ví dụ nên thử trong **một script Bash riêng**, không dựa vào cấu hình terminal tương tác:

```bash
#!/usr/bin/env bash
set +m
shopt -s lastpipe

count=0

printf 'a\nb\n' |
while IFS= read -r line; do
  ((count += 1))
done

printf 'Kết quả: %s\n' "$count"
```

Trong Bash có hỗ trợ `lastpipe`, khi **job control không hoạt động** (chẳng hạn trong nhiều script không tương tác), kết quả là `2`. Tùy chọn này được giới thiệu ở Bash 4.2; không nên mặc định có trên mọi Bash cũ.

Những giới hạn quan trọng:

- `lastpipe` chỉ có thể ảnh hưởng **thành phần cuối**, không làm mọi phần tử pipeline chạy trong shell cha.
- Nó đòi hỏi **job control không hoạt động**; với terminal tương tác bật job control, kết quả có thể khác.
- Nó không phải tính năng POSIX `sh` bắt buộc.
- Việc chủ động `set +m` trong một phiên tương tác có thể thay đổi cách quản lý job; không nên thay đổi cấu hình phiên làm việc chỉ để một ví dụ hoạt động.

**Khuyến nghị khi cần tính di động:** dùng redirection `done < file` hoặc cách chuyển dữ liệu có hợp đồng rõ ràng, thay vì dựa vào `lastpipe`.

## 12. POSIX `sh`, Dash, ksh: không suy đoán cùng phạm vi

POSIX định nghĩa hành vi thực thi của pipeline với các quy tắc cho môi trường subshell; nhưng cho phép những triển khai shell thực hiện một số hoặc tất cả lệnh trong pipeline ở môi trường hiện tại như một mở rộng. Điều này tạo khác biệt giữa shell và phiên bản.

Ví dụ:

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done
printf '%s\n' "$count"
```

Với Dash hoặc Bash thông thường, kết quả thường là `0`. Một số biến thể ksh có thể thực hiện phần tử cuối pipeline trong shell hiện tại và cho kết quả khác.

Do đó, **đừng viết script POSIX `sh` phụ thuộc việc biến được cập nhật từ vế phải pipeline**.

Phương án dùng tệp đầu vào tương thích rộng:

```sh
count=0
while IFS= read -r line || [ -n "$line" ]; do
  count=$((count + 1))
done < "./records.txt"
printf '%s\n' "$count"
```

Cú pháp `[[ ... ]]`, `mapfile`, `<(...)` và `lastpipe` là đặc điểm của Bash hoặc các shell cụ thể; không tự mang chúng sang `#!/bin/sh`.

## 13. Pipeline khác với `;`, `&&` và `||`

Trong Bash, các toán tử ghép lệnh có ý nghĩa khác nhau:

| Toán tử | Chức năng | Có tự tạo pipeline/subshell cho toàn bộ chuỗi không? |
| --- | --- | --- |
| `|` | Nối stdout của lệnh trước vào stdin của lệnh sau | Thường tạo môi trường subshell cho các thành phần Bash |
| `;` | Chạy tuần tự, không phụ thuộc thành công/thất bại | Không phải pipeline |
| `&&` | Chạy lệnh sau nếu lệnh trước thành công | Không tự là pipeline |
| `||` | Chạy lệnh sau nếu lệnh trước thất bại | Không tự là pipeline |

Ví dụ:

```bash
count=0
count=$((count + 1)); printf 'count=%s\n' "$count"
```

Kết quả là `1` vì phép gán diễn ra ngay trong shell hiện tại; dấu `;` chỉ phân cách hai lệnh.

Ví dụ điều kiện:

```bash
count=0
true && count=$((count + 1))
false || count=$((count + 1))
printf 'count=%s\n' "$count"
```

Kết quả là `2`, vì hai phép gán đã được thực thi trong cùng shell.

**Tuy nhiên**, ghép lệnh vẫn có thể chạy trong subshell nếu bạn **đặt cả đoạn vào ngoặc tròn, command substitution hoặc thành phần pipeline**. Bản thân `&&`, `||` và `;` không bảo đảm mọi lệnh luôn dùng chung phạm vi trong mọi ngữ cảnh.

## 14. Mất thay đổi biến khác với việc mất dữ liệu đầu ra

Một thành phần pipeline chạy trong subshell vẫn có thể **đọc biến ban đầu**, xử lý dữ liệu và ghi stdout. Ví dụ:

```bash
prefix='REPORT'

printf 'alpha\nbeta\n' |
while IFS= read -r line; do
  printf '%s:%s\n' "$prefix" "$line"
done
```

Kết quả:

```text
REPORT:alpha
REPORT:beta
```

Vòng lặp **đọc được** `prefix` trong môi trường shell của nó. Việc đọc giá trị ban đầu khác với việc cập nhật biến của shell cha.

Tương tự, một tiến trình con có thể ghi tệp hoặc gửi yêu cầu mạng. **Subshell không cô lập mọi tác dụng phụ bên ngoài**; nó chủ yếu cô lập trạng thái shell như biến, CWD và một số thiết lập.

Ví dụ về thư mục làm việc:

```bash
printf 'CWD cha: %s\n' "$PWD"

(
  cd /tmp || exit 1
  printf 'CWD subshell: %s\n' "$PWD"
)

printf 'CWD cha sau đó: %s\n' "$PWD"
```

`cd` trong ngoặc tròn không đổi CWD của shell cha. Đừng suy luận rằng mọi tác động của tiến trình con đều biến mất giống trạng thái biến shell.

## 15. Dùng `BASHPID` và `BASH_SUBSHELL` để quan sát

Trong Bash:

- `BASHPID` cho biết PID của tiến trình Bash đang thực thi mã.
- `BASH_SUBSHELL` cho biết mức lồng môi trường subshell.
- `$$` thường giữ PID shell ban đầu ngay cả khi vào subshell, nên không nên dùng riêng `$$` để chứng minh hai bối cảnh giống nhau.

Ví dụ:

```bash
printf 'Cha: BASHPID=%s BASH_SUBSHELL=%s\n' \
  "$BASHPID" "$BASH_SUBSHELL"

printf 'one\n' |
while IFS= read -r line; do
  printf 'Trong pipe: BASHPID=%s BASH_SUBSHELL=%s\n' \
    "$BASHPID" "$BASH_SUBSHELL"
done
```

Khi phần tử cuối pipeline chạy trong subshell, `BASHPID` thường khác PID của shell cha và `BASH_SUBSHELL` tăng. Với `lastpipe` đủ điều kiện, kết quả có thể khác.

Những biến này **dành cho Bash**; không phải giao diện portable cho mọi shell. Hãy kiểm tra phiên bản, `lastpipe` và job control khi kết quả không như dự đoán.

## 16. Mã thoát pipeline là vấn đề riêng với phạm vi biến

Có hai hiện tượng khác nhau:

1. Vòng lặp xử lý được dữ liệu nhưng biến shell cha vẫn không đổi do **phạm vi**.
2. Lệnh sinh dữ liệu thất bại nhưng pipeline báo **thành công** do cách tính mã thoát.

Trong Bash mặc định, trạng thái pipeline thường là trạng thái **thành phần cuối**:

```bash
false | true
status=$?
printf 'Trạng thái pipeline: %s\n' "$status"
```

Kết quả là `0` vì `true` ở cuối thành công dù `false` bên trái thất bại.

Bash có tùy chọn `pipefail` để phát hiện thất bại trong pipeline:

```bash
set -o pipefail

if false | true; then
  printf 'Pipeline thành công\n'
else
  printf 'Pipeline thất bại\n'
fi
```

Khi bật `pipefail`, trạng thái pipeline là trạng thái của **thành phần thất bại ngoài cùng bên phải**, hoặc `0` nếu tất cả thành phần thành công.

**`pipefail` không truyền thay đổi biến từ subshell về shell cha.** Nó sửa cách tổng hợp **mã thoát**, không sửa **phạm vi biến**.

## 17. `PIPESTATUS`: quan sát trạng thái từng phần tử Bash

Mảng `PIPESTATUS` chứa mã thoát từng thành phần trong pipeline **gần nhất**, theo thứ tự trái sang phải:

```bash
false | true
statuses=("${PIPESTATUS[@]}")

printf 'Lệnh trái: %s\n' "${statuses[0]}"
printf 'Lệnh phải: %s\n' "${statuses[1]}"
```

Kết quả:

```text
Lệnh trái: 1
Lệnh phải: 0
```

**Lưu `PIPESTATUS` ngay sau pipeline**. Chỉ một lệnh tiếp theo, kể cả phép gán, cũng có thể cập nhật trạng thái được ghi nhớ.

Bạn có thể thấy mọi phần tử trong `PIPESTATUS` đều bằng `0` nhưng biến `count` của shell cha vẫn không đổi: đó là **thành công về thực thi** và **mất cập nhật do subshell**, không mâu thuẫn.

## 18. `set -e` và `pipefail` không tự chữa lỗi phạm vi

Nhiều script Bash bắt đầu bằng:

```bash
set -euo pipefail
```

Các lựa chọn có vai trò khác nhau:

- `-e` (*errexit*) có những ngoại lệ trong điều kiện `if`, `while`, `&&`/`||` và pipeline.
- `-u` giúp phát hiện những tham chiếu biến chưa đặt trong các ngữ cảnh áp dụng.
- `pipefail` điều chỉnh mã thoát của pipeline.

**Không có tùy chọn nào bảo đảm biến trong một thành phần pipeline Bash cập nhật được shell cha.**

Ví dụ dễ gây lỗi:

```bash
set -e
count=0
((count++))
printf 'Có thể không được chạy\n'
```

Trong Bash, `((count++))` trả trạng thái khác 0 khi biểu thức có giá trị cũ là `0`. Với `set -e`, script có thể thoát ngay tại đó. Với bộ đếm bắt đầu 0, nên dùng:

```bash
((count += 1))
```

Với những lệnh nguồn có thể thất bại, ưu tiên kiểm tra rõ `if command; then ... else ... fi` thay vì kỳ vọng `set -e` bắt hết mọi lỗi trong mọi vị trí cú pháp.

## 19. Process substitution có thể che lỗi của nguồn dữ liệu

Phương pháp:

```bash
while IFS= read -r line; do
  process_line "$line"
done < <(producer)
```

giúp vòng `while` chạy trong shell cha, nhưng **không tự chuyển mã thoát của `producer` thành trạng thái vòng lặp**. Producer có thể đã in một phần dữ liệu rồi thất bại; vòng lặp vẫn có thể kết thúc bình thường.

Khi chỉ được xử lý dữ liệu **sau khi nguồn thành công**, một cách dễ kiểm tra là dùng tệp tạm:

```bash
#!/usr/bin/env bash

tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

# Thay producer bằng nguồn thật.
if producer > "$tmp"; then
  count=0
  while IFS= read -r line || [[ -n $line ]]; do
    ((count += 1))
  done < "$tmp"
  printf 'Đã đọc %s dòng\n' "$count"
else
  status=$?
  printf 'Nguồn thất bại, mã %s\n' "$status" >&2
  exit "$status"
fi
```

Ví dụ kiểm tra trạng thái producer trước khi xử lý tệp tạm, đồng thời giữ biến ở shell cha. Phải kiểm soát dung lượng đĩa, quyền truy cập và việc dọn dẹp tệp tạm; `mktemp` có các chi tiết khác nhau giữa nền tảng.

Với nguồn rất lớn hoặc luồng thời gian thực, tệp tạm có thể không phù hợp. Khi đó cần thiết kế giao thức báo lỗi hoặc dùng công cụ có API quản lý riêng từng tiến trình và luồng.

## 20. PowerShell: pipeline không mặc định là subshell Bash

PowerShell cũng dùng dấu `|`, nhưng pipeline giữa các cmdlet thường truyền **đối tượng**, và `ForEach-Object` tuần tự không mặc định tạo một tiến trình con tương tự phần tử cuối pipeline trong Bash.

Ví dụ trong một phiên PowerShell:

```powershell
$count = 0

1..3 | ForEach-Object {
    $count += 1
}

Write-Output "Count: $count"
```

Kết quả thông thường:

```text
Count: 3
```

Ở đây scriptblock của `ForEach-Object` được thực hiện trong **phạm vi thích hợp của lời gọi hiện tại**, cho phép cập nhật `$count`. Không được chuyển quy tắc “vế phải pipe chạy trong subshell” của Bash sang PowerShell một cách máy móc.

Vòng lặp `foreach` thông thường trong PowerShell cũng cập nhật biến ở phạm vi hiện tại:

```powershell
$total = 0
foreach ($n in 1..4) {
    $total += $n
}
Write-Output $total
```

Kết quả là `10`. Tuy vậy, **function, scriptblock gọi bằng `&`, job và pipeline song song** có thể thiết lập phạm vi/bối cảnh khác. Phải xem cách code được gọi, không chỉ nhìn có dấu pipe hay không.

## 21. PowerShell có phạm vi riêng cho function và scriptblock

Ví dụ với một scriptblock được gọi bằng toán tử `&`:

```powershell
$state = 'parent'

& {
    $state = 'child'
    Write-Output "Trong scriptblock: $state"
}

Write-Output "Sau scriptblock: $state"
```

Trong trường hợp thông thường, toán tử `&` gọi scriptblock với phạm vi con. Phép gán `$state = 'child'` tạo hoặc cập nhật biến trong phạm vi con, nên biến của phạm vi cha vẫn là `parent`.

Ngược lại, **dot-sourcing** thực thi scriptblock trong phạm vi hiện tại:

```powershell
$state = 'parent'

. {
    $state = 'changed'
}

Write-Output "Sau dot-sourcing: $state"
```

Kết quả là `changed`. Nhưng dot-sourcing cũng cho phép mã ảnh hưởng trực tiếp tới các biến và định nghĩa trong phạm vi hiện tại; không nên dùng tràn lan chỉ để thay đổi bộ đếm.

Đối với function hoặc script phức tạp, một **giá trị trả về/đối tượng đầu ra rõ ràng** thường dễ kiểm thử hơn việc buộc đoạn mã sửa trực tiếp biến của nơi gọi.

## 22. PowerShell `ForEach-Object -Parallel` và job là trường hợp khác

PowerShell 7 trở lên có `ForEach-Object -Parallel` để chạy mã trong các **runspace khác**. Đừng nhầm với `ForEach-Object` tuần tự ở mục 20.

```powershell
$factor = 2

1..4 | ForEach-Object -Parallel {
    $_ * $using:factor
}
```

Các kết quả có thể là `2`, `4`, `6`, `8` nhưng **thứ tự hoàn tất không được bảo đảm**. `$using:factor` cho phép dùng một giá trị từ phía gọi theo cơ chế truyền dữ liệu của PowerShell; nó không có nghĩa có thể tự do cập nhật biến `$factor` thông thường trong phạm vi cha từ mọi runspace.

Hãy **thu kết quả** thay vì phụ thuộc một biến đếm chung:

```powershell
$results = 1..4 | ForEach-Object -Parallel {
    $_ * 2
}

Write-Output "Số kết quả: $($results.Count)"
```

PowerShell job (chẳng hạn `Start-Job`) có bối cảnh riêng; phép gán biến trong job không tự cập nhật biến thông thường của phiên gọi. Cần dùng cơ chế **nhận kết quả từ job** thay vì giả định các biến chia sẻ.

**Lưu ý về an toàn đồng thời:** phạm vi biến PowerShell, runspace và môi trường tiến trình không đồng nhất. Nếu nhiều runspace trong cùng một tiến trình sửa biến môi trường cấp tiến trình hoặc đối tượng chia sẻ, vẫn có khả năng xảy ra race condition. Đừng coi “biến thường không tự chia sẻ” là bảo đảm mọi loại trạng thái đều được cô lập.

## 23. PowerShell: tính kết quả từ pipeline thay vì sửa biến chung

Pipeline PowerShell thường thuận tiện để biến đổi và **tổng hợp đầu ra**:

```powershell
$sum = (1..4 | Measure-Object -Sum).Sum
Write-Output "Tổng: $sum"
```

Kết quả:

```text
Tổng: 10
```

Lọc và đếm:

```powershell
$numbers = 1..10
$countEven = ($numbers |
    Where-Object { $_ % 2 -eq 0 } |
    Measure-Object).Count

Write-Output "Số chẵn: $countEven"
```

Kết quả là `Số chẵn: 5`. Không cần duy trì biến `$count` trong một scriptblock có thể về sau được chuyển sang môi trường song song.

Cách thiết kế dựa trên đầu ra làm rõ **dữ liệu**, **phép biến đổi** và **kết quả**. Tuy nhiên, khi ứng dụng cần trạng thái tuần tự (ví dụ gán số thứ tự theo thứ tự nhập), một biến đếm cục bộ trong vòng lặp tuần tự vẫn hoàn toàn hợp lý.

## 24. Ghép lệnh trong PowerShell không đồng nghĩa pipeline

Trong PowerShell, `;` tách các lệnh. PowerShell 7 trở lên còn có các **pipeline chain operators** `&&` và `||` để điều khiển chạy tiếp dựa trên trạng thái thành công hoặc thất bại.

```powershell
$count = 0
$count += 1
Write-Output $count
```

Kết quả là `1`, không cần pipeline.

Trên PowerShell 7:

```powershell
Write-Output 'first' && Write-Output 'second'
```

PowerShell 5.1 không có cú pháp `&&`/`||` giống PowerShell 7; khi cần script hỗ trợ cả hai, sử dụng `if` hoặc cấu trúc điều kiện tương thích.

**Không suy luận phạm vi từ hình dạng của toán tử.** Cách scriptblock/function/job được gọi và cách pipeline xử lý đối tượng quyết định bối cảnh mà biến được cập nhật.

## 25. Bảng đối chiếu Bash và PowerShell

| Tình huống | Bash thông thường | PowerShell thông thường |
| --- | --- | --- |
| Vòng xử lý dữ liệu bên phải `|` | `while read` thường ở subshell, biến cha không đổi | `ForEach-Object` tuần tự thường cập nhật biến trong phạm vi gọi |
| Đọc tệp rồi giữ bộ đếm | `while ...; done < file` | `Get-Content file \| ForEach-Object { ... }` |
| Lệnh phát dữ liệu có thể ở process riêng | Có, như `producer | consumer` | Native program cũng là tiến trình ngoài |
| Thành phần cuối chạy trong shell cha | `lastpipe` là ngoại lệ có điều kiện | Không dùng cơ chế `lastpipe` của Bash |
| Cấp dữ liệu bằng process substitution | `<(producer)` có thể giữ vòng lặp ở shell cha | Không có cú pháp Bash tương đương trực tiếp |
| Song song/job | Tiến trình hoặc môi trường thực thi khác | Runspace/job có phạm vi hoặc tiến trình riêng |
| Trạng thái pipeline | `PIPESTATUS`, `pipefail`, `$?` | `$?`, lỗi cmdlet, mã thoát native theo cơ chế PowerShell |
| Thiết kế dễ kiểm chứng | Đọc trong shell cha hoặc xuất dữ liệu kết quả | Thu đầu ra đối tượng rồi tổng hợp |

Các mô tả là **hành vi điển hình**. Shell, phiên bản, chế độ job control và cách gọi lệnh có thể tạo ngoại lệ. Kiểm tra môi trường thực tế trước khi phụ thuộc vào một cách thực thi.

## 26. Case study: đếm dòng lỗi trong log

Giả sử tệp `app.log` chứa:

```text
INFO start
ERROR connection
INFO retry
ERROR timeout
```

Một cách Bash dễ sai:

```bash
errors=0
grep 'ERROR' './app.log' |
while IFS= read -r line; do
  ((errors += 1))
done

printf 'Errors: %s\n' "$errors"
```

Trong Bash thông thường, kết quả có thể là `Errors: 0` dù có hai dòng khớp.

**Cách A — đọc trực tiếp tệp trong shell hiện tại:**

```bash
errors=0

while IFS= read -r line || [[ -n $line ]]; do
  if [[ $line == *ERROR* ]]; then
    ((errors += 1))
  fi
done < './app.log'

printf 'Errors: %s\n' "$errors"
```

Kết quả là `Errors: 2`. Phù hợp khi cần xử lý logic phức tạp trên từng dòng.

**Cách B — công cụ tự tổng hợp và in kết quả:**

```bash
errors=$(awk '/ERROR/ { count += 1 } END { print count + 0 }' './app.log')
printf 'Errors: %s\n' "$errors"
```

`awk` tạo một giá trị đếm; command substitution chuyển nó vào biến của shell cha. Đây là cách ngắn gọn khi chỉ cần kết quả số đơn.

**Cách C — PowerShell đếm phần tử đã lọc:**

```powershell
$errors = (Get-Content -LiteralPath '.\app.log' |
    Where-Object { $_ -match 'ERROR' } |
    Measure-Object).Count

Write-Output "Errors: $errors"
```

PowerShell xử lý các đối tượng chuỗi trong pipeline, sau đó tính số phần tử khớp.

Nếu chỉ cần đếm dòng `ERROR` trên hệ có `grep`, `grep -c ERROR app.log` cũng là lựa chọn hợp lý. Case study dùng vòng lặp nhằm chỉ rõ **trạng thái shell cha** khác với **dữ liệu được chuyển qua pipe**.

## 27. Những lỗi hay bị nhầm

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/giải pháp |
| --- | --- | --- |
| `count` vẫn 0 sau `producer \| while read` | Vòng lặp chạy ở subshell Bash | In trong/ngoài vòng; dùng redirection nếu cần giữ biến |
| Đọc từ tệp thì giữ biến, đọc qua pipe lại mất | Thay đổi bối cảnh thực thi | So sánh `done < file` với `producer \| while` |
| Nhóm `{ ...; }` vẫn mất biến trong pipeline | Nhóm là thành phần pipeline, mặc định chạy subshell | Thử nhóm độc lập hoặc dùng redirection |
| Máy này giữ biến, máy kia không | Shell/`lastpipe`/job control khác nhau | Kiểm tra shebang, `shopt -p lastpipe` và phiên chạy |
| Dùng process substitution giữ biến nhưng không phát hiện lỗi nguồn | Mã thoát producer không tự thành mã thoát vòng lặp | Kiểm tra producer riêng hoặc dùng tệp tạm |
| Pipeline trả 0 dù lệnh trái thất bại | Lấy mã thoát lệnh cuối | `PIPESTATUS` hoặc `pipefail` |
| Script dừng tại `((count++))` | Giá trị biểu thức ban đầu 0 dẫn đến mã thoát khác 0 | Dùng `((count += 1))` với bộ đếm từ 0 |
| PowerShell `ForEach-Object` giữ biến nhưng `-Parallel` không | Runspace/phạm vi khác nhau | Thu kết quả, tránh dựa vào biến thường chung |
| PowerShell job không cập nhật biến cha | Job thực thi trong bối cảnh riêng | Nhận kết quả qua API job |
| Vòng `read` bỏ dòng cuối thiếu LF | `read` báo EOF | Dùng `read -r line || [[ -n $line ]]` nếu cần |

## 28. Quy trình chẩn đoán khi biến không đổi sau pipeline

1. **Xác định shell thật:** Bash, Dash, ksh, zsh hay PowerShell; đừng chỉ nhìn terminal.
2. **Tìm nơi gán biến:** trong function, vòng lặp, pipe, ngoặc tròn, command substitution, job hay runspace?
3. **In giá trị trước–trong–sau** bằng dữ liệu thử không nhạy cảm để biết biến đổi ở đâu.
4. **Với Bash, xác định subshell** bằng `BASHPID`, `BASH_SUBSHELL` hoặc so sánh cách chuyển hướng đầu vào.
5. **Kiểm tra `lastpipe` và job control** nếu hành vi khác máy.
6. **Xác minh nguồn dữ liệu** có thật sự in dòng, LF cuối có đủ không và `read` có bỏ sót không.
7. **Kiểm tra mã thoát và stderr** của các thành phần pipeline; phân biệt nguồn thất bại với mất phạm vi.
8. **Với PowerShell, phân biệt tuần tự, function/scriptblock và `-Parallel`/job.**
9. **Chọn thiết kế phù hợp:** đọc ở phạm vi cha, thu kết quả qua stdout hoặc tổng hợp đối tượng trong pipeline.
10. **Kiểm tra ở môi trường đích:** terminal tích hợp IDE, Run/Debug, CI và container có thể dùng shell/phiên bản khác.

Đừng vội dùng biến global để “sửa” mọi trường hợp. Một giao diện lệnh **trả kết quả rõ ràng** sẽ ít phụ thuộc bối cảnh thực thi hơn một thành phần pipeline cần bí mật cập nhật biến của bên gọi.

## 29. Bài tập thực hành

**Bài 1 — Dự đoán giá trị.** Trong Bash thông thường, `count=0; printf 'a\nb\n' | while read -r line; do ((count += 1)); done; printf '%s\n' "$count"` in gì? Giải thích cơ chế.

**Bài 2 — In trong/ngoài vòng.** Sửa ví dụ trên để in `count` sau mỗi dòng trong vòng và một lần sau pipeline. Vì sao giá trị khác nhau?

**Bài 3 — Nhóm lệnh.** Gán `mode=parent`, thay bằng `child` trong `( ... )` và `{ ...; }`. So sánh khi nhóm độc lập và khi là thành phần bên phải pipe.

**Bài 4 — Đọc tệp.** Tạo tệp thử ba dòng. Dùng `while IFS= read -r line || [[ -n $line ]]` với `done < file` để đếm ngay trong shell cha; kiểm tra dòng cuối thiếu LF.

**Bài 5 — Process substitution.** Viết `while ... done < <(printf 'a\nb\n')`. Vì sao giữ được biến nhưng chưa tự biết producer có thành công không?

**Bài 6 — Mảng.** Đọc tệp vào mảng bằng `mapfile -t`. So sánh số phần tử mảng với số dòng và giới hạn bộ nhớ.

**Bài 7 — lastpipe.** Trong script Bash hỗ trợ tùy chọn này, so sánh khi tắt/bật `lastpipe` và job control không hoạt động. Vì sao không nên phụ thuộc cơ chế này trong `#!/bin/sh`?

**Bài 8 — PIPESTATUS.** Chạy `false | true`, lưu `PIPESTATUS` ngay vào mảng và in hai mã thoát. Sau đó bật `pipefail` để so sánh trạng thái tổng thể.

**Bài 9 — Ghép lệnh.** Viết ví dụ thay đổi `count` bằng `;`, `&&` và `||`. Vì sao chúng không tự tạo pipeline?

**Bài 10 — PowerShell tuần tự.** Gán `$count = 0`, chạy `1..3 | ForEach-Object { $count += 1 }`, rồi in biến. So sánh với vòng `while` sau pipe trong Bash.

**Bài 11 — PowerShell song song.** Trên PowerShell 7 trở lên, dùng `ForEach-Object -Parallel` để nhân đôi bốn số và thu kết quả vào mảng. Vì sao không nên trông chờ thay đổi biến thường của phiên gọi từ từng runspace?

**Bài 12 — Đếm lỗi log.** Với bốn dòng trong mục 26, thực hiện ba cách: Bash đọc tệp trong shell cha, Bash dùng công cụ tổng hợp và PowerShell dùng `Where-Object`/`Measure-Object`.

**Bài 13 — Nguồn lỗi.** Một producer in hai dòng rồi trả mã khác 0. Giải thích tại sao vòng `while ... < <(producer)` có thể đếm 2 nhưng chưa chứng minh producer thành công.

**Bài 14 — Chọn thiết kế.** Khi nào nên đọc trực tiếp tệp, dùng process substitution, nhận kết quả qua command substitution hay tổng hợp pipeline đối tượng? So sánh tính di động và khả năng kiểm tra lỗi.

## 30. Ghi nhớ

- **Trong Bash thông thường, các thành phần pipeline chạy trong subshell**; biến thay đổi trong `producer | while read` thường không cập nhật shell cha.
- **Ngoặc nhọn không tự giải quyết pipeline**: nhóm `{ ...; }` sau pipe vẫn có thể chạy trong subshell.
- **Dùng `done < file` hoặc `done < <(producer)` để giữ vòng lặp ở shell cha** trong Bash, nhưng kiểm tra riêng lỗi producer của process substitution.
- **`mapfile -t` đọc dòng vào mảng trong shell cha; `$(command)` nhận kết quả ngắn qua stdout nhưng cắt LF cuối.**
- **`lastpipe` là ngoại lệ của Bash có điều kiện**, không phải quy tắc chung cho POSIX `sh`.
- **`;`, `&&` và `||` là toán tử ghép lệnh**, không đồng nghĩa với `|`.
- **`pipefail` và `PIPESTATUS` kiểm tra lỗi**, không chuyển trạng thái biến qua ranh giới subshell.
- **PowerShell `ForEach-Object` tuần tự khác pipeline Bash**, còn `-Parallel`/job và function/scriptblock có bối cảnh riêng.
- **Thiết kế bền vững là truyền dữ liệu và trả kết quả rõ ràng**, không phụ thuộc một phần tử pipeline sửa biến shell cha.

Hiểu đúng ảnh hưởng của **pipeline tới phạm vi biến** giúp bạn tránh lỗi đếm hoặc ghi trạng thái sai, kiểm tra mã thoát từng bước và viết script Bash–PowerShell ổn định trong terminal, IDE, container và CI/CD.
