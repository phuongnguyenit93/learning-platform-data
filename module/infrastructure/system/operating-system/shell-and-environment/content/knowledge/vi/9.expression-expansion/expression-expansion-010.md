# Khi mẫu không khớp tệp và tùy chọn của từng shell

Khi gõ `ls *.log` trong thư mục không có tệp `.log`, Bash thường chuyển nguyên chuỗi `*.log` cho `ls`; Zsh mặc định có thể báo lỗi **no matches found**, còn Bash bật `nullglob` sẽ **bỏ mẫu không khớp khỏi danh sách đối số**. Cùng một lệnh có thể có ba hành vi: giữ mẫu, bỏ mẫu hoặc lỗi ngay ở bước mở rộng.

Trong chương **Mở rộng biểu thức** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào trường hợp **pathname glob không khớp tệp**, tùy chọn của Bash/POSIX `sh`/Zsh/Fish, cách PowerShell và CMD xử lý wildcard, và phương pháp viết script tự động hóa an toàn, dễ kiểm tra trong CI/CD. Kiến thức liên quan trực tiếp đến quoting, đường dẫn, mã thoát và phân biệt Bash với PowerShell.

> **Quy tắc then chốt:** Đừng mặc định `*.log` cho danh sách rỗng khi không tìm thấy tệp. Kết quả phụ thuộc shell, quoting và các tùy chọn glob hiện hành.

## 1. Glob là gì và ai mở rộng mẫu?

Các ký tự pathname glob thường gặp:

| Ký tự | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| `*` | Khớp một dãy ký tự trong thành phần đường dẫn | `*.log` |
| `?` | Khớp một ký tự | `file?.txt` |
| `[abc]` | Khớp một ký tự trong tập | `file[12].txt` |
| `[a-z]` | Khớp một ký tự trong khoảng, phụ thuộc locale | `name[a-z].txt` |

Glob **khác regex**. `*.log` trong glob thường là “tên kết thúc bằng `.log`”, không phải cú pháp regex của `grep`.

Giả sử thư mục chứa:

```text
workspace/
├── app.log
├── error.log
├── notes.txt
└── .hidden.log
```

Trong Bash mặc định:

```bash
printf '<%s>\n' *.log
```

Bash thường mở rộng thành `app.log` và `error.log`. `.hidden.log` không được `*` thông thường chọn vì tên bắt đầu bằng dấu chấm có quy tắc riêng.

```text
Dòng lệnh:     printf '<%s>\n' *.log
                                   |
                                   v
Bash globbing:              app.log error.log
                                   |
                                   v
printf nhận argv:            hai tên tệp
```

Ở đây **Bash** xử lý glob trước, `printf` nhận đối số sau. PowerShell hoặc CMD có thể dùng **cmdlet/provider/ứng dụng đích** xử lý wildcard thay vì mở rộng ở bước giống Bash.

### 1.1. Quoting tác động tới glob

```bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
```

Dòng đầu cho phép globbing. Hai dòng sau truyền literal `*.log` vì dấu `*` đã được quote. Điều này cần thiết khi muốn **chương trình khác** nhận pattern để tự xử lý:

```bash
find . -name '*.log' -print
```

`find` nhận `*.log` rồi dùng logic khớp tên riêng; nếu bỏ nháy, Bash có thể mở rộng trước khi `find` được gọi.

## 2. Bash mặc định: mẫu không khớp được giữ nguyên

Trong cấu hình Bash thông thường, pathname glob không khớp file nào thường được **giữ lại nguyên văn bản**:

```bash
# Giả sử không có tệp mang đuôi hiếm:
printf '<%s>\n' *.unlikely-lesson-xyz
```

Kết quả điển hình:

```text
<*.unlikely-lesson-xyz>
```

Điều đó **không chứng minh có tệp** tên `*.unlikely-lesson-xyz`. Bash thử mở rộng, không tìm được tệp, rồi chuyển literal mẫu vào chương trình.

```bash
ls *.unlikely-lesson-xyz
```

Bash có thể chuyển literal này vào `ls`, để `ls` báo lỗi không mở được đường dẫn. Lỗi xuất hiện ở **chương trình nhận đối số**, chứ không phải ở bước glob expansion.

### 2.1. Cả mảng và vòng lặp cũng có thể bị đánh lừa

```bash
files=( *.unlikely-lesson-xyz )
printf 'count=%d\n' "${#files[@]}"
```

Nếu không có match và Bash mặc định, `count` thường bằng **1** vì mảng chứa **một chuỗi literal** là mẫu, không phải tệp.

```bash
for file in *.unlikely-lesson-xyz; do
  printf 'Would process: %s\n' "$file"
done
```

Vòng lặp có thể chạy một lần với giá trị `*.unlikely-lesson-xyz`, thay vì chạy 0 lần. Trong tự động hóa, đừng coi số lần lặp là bằng chứng file có tồn tại khi chưa kiểm soát chế độ unmatched glob.

## 3. Bash `nullglob`: bỏ mẫu không khớp

Bash có builtin `shopt` để bật tùy chọn:

```bash
shopt -s nullglob
```

Khi `nullglob` bật, glob không tìm thấy tệp sẽ **không tạo đối số**. Ví dụ chạy trong subshell để không làm thay đổi tùy chọn phiên chính:

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.unlikely-lesson-xyz )
  printf 'matched count=%d\n' "${#files[@]}"
)
```

Kết quả dự kiến:

```text
matched count=0
```

`shopt -u failglob` vô hiệu hóa `failglob` nếu nó được bật trước, nhằm tránh cơ chế lỗi của `failglob` chiếm ưu tiên.

| Trường hợp với `*.log` | Bash mặc định | Bash có `nullglob` |
| --- | --- | --- |
| Có `a.log` và `b.log` | Hai tên tệp | Hai tên tệp |
| Không có tên khớp | Một chuỗi literal `*.log` | Không tạo từ nào từ mẫu |
| Mẫu `'*.log'` đã quote | Một chuỗi literal | Một chuỗi literal |
| Cần 0 match thành lỗi | Phải kiểm tra thêm | Phải kiểm tra thêm |

**`nullglob` không tự biến 0 match thành lỗi.** Nó chỉ làm mẫu biến mất, nên chương trình được gọi có thể nhận ít đối số hơn dự kiến.

### 3.1. Thu thập match vào mảng và kiểm tra số lượng

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.log )

  if (( ${#files[@]} == 0 )); then
    printf 'No matching files; skip processing\n'
  else
    printf 'Matching entries: %d\n' "${#files[@]}"
    for file in "${files[@]}"; do
      printf 'File: %s\n' "$file"
    done
  fi
)
```

`"${files[@]}"` giữ nguyên ranh giới tên tệp, kể cả tên có khoảng trắng. Dùng `"${#files[@]}"` để biết số match, **không đếm số dòng từ `printf '%s\n' "${files[@]}"`**: Bash `printf` có thể in một dòng rỗng nếu format có `%s` nhưng không có đối số.

## 4. Bash `failglob`: không có match là lỗi mở rộng

Khi `failglob` được bật:

```bash
shopt -s failglob
```

Bash báo lỗi **ngay trong quá trình pathname expansion** nếu mẫu không khớp. Nó không chuyển literal mẫu đến chương trình và cũng không âm thầm bỏ mẫu như `nullglob`.

Thử bằng một **Bash con** để không ảnh hưởng tùy chọn shell hiện tại:

```bash
bash -c 'shopt -s failglob; printf "%s\n" *.unlikely-lesson-xyz'
printf 'child exit code=%s\n' "$?"
```

Khi không có tệp khớp, Bash con thường in thông báo lỗi expansion và trả mã thoát khác `0`. Câu lệnh `printf` trong Bash con không được thực thi với đối số glob không khớp.

| Chế độ Bash | Kết quả với mẫu `*.log` không khớp |
| --- | --- |
| Mặc định | Giữ nguyên chuỗi `*.log` |
| `nullglob` | Bỏ chuỗi glob khỏi danh sách đối số |
| `failglob` | Báo lỗi expansion, không chạy câu lệnh đích theo cách thông thường |

### 4.1. `failglob` và `nullglob` cùng bật?

Nếu cả hai tùy chọn đều được bật, **`failglob` có ưu tiên** với mẫu không khớp: Bash báo lỗi, không bỏ mẫu. Để thu thập mảng cho phép rỗng một cách có chủ đích, tắt `failglob` rồi bật `nullglob`:

```bash
(
  shopt -u failglob
  shopt -s nullglob
  matches=( *.log )
  printf 'count=%d\n' "${#matches[@]}"
)
```

**Lưu ý về xử lý lỗi:** lỗi expansion xảy ra **trước khi lệnh đích chạy**, khác lỗi do `ls` nhận một tên file literal rồi trả mã lỗi. Khi cần tự kiểm tra có hay không có match mà không muốn cắt ngang luồng thực thi, mảng và `nullglob` thường dễ kiểm soát hơn để triển khai logic `if`.

## 5. Bash/POSIX `set -f`: tắt hoàn toàn pathname expansion

`set -f` (còn gọi là `noglob`) không phải là chế độ “cho 0 match”, mà là **tắt pathname expansion** trong shell:

```bash
(
  set -f
  printf '<%s>\n' *.log
)
```

Dù thư mục có bao nhiêu tệp `.log`, `*.log` được truyền **literal** vì globbing đã tắt.

```bash
(
  set -f
  printf 'literal=<%s>\n' *.log
  set +f
)
```

`set +f` bật lại pathname expansion. `set -f` có trong các shell POSIX, còn `nullglob`/`failglob` cùng builtin `shopt` là đặc tính của **Bash**.

**Chọn cách hợp lý:** nếu chỉ muốn truyền một mẫu như văn bản cho một công cụ, thường chỉ cần `'*.log'`, không cần bật/tắt trạng thái globbing của cả shell.

## 6. Các tùy chọn Bash có thể thay đổi việc “có match hay không”

Một mẫu chỉ trở thành “không khớp” trong tương quan với **các quy tắc tìm tệp đang áp dụng**. Ngoài `nullglob`/`failglob`, Bash còn có:

| Tùy chọn | Vai trò | Ví dụ tác động |
| --- | --- | --- |
| `dotglob` | Cho phép glob thông thường khớp tên bắt đầu bằng `.` | `*.log` có thể khớp `.hidden.log` |
| `globstar` | Cho `**` khả năng tìm đệ quy trong thành phần đường dẫn | `**/*.log` có thể khớp ở nhiều cấp |
| `nocaseglob` | Tên glob được so khớp không phân biệt hoa/thường theo môi trường | `*.log` có thể khớp `APP.LOG` |
| `extglob` | Bật mẫu mở rộng như `@(a\|b)` | Thay đổi cú pháp pattern mà Bash nhận |
| `nullglob` | Bỏ pattern khi 0 match | Mảng kết quả có thể rỗng |
| `failglob` | Phát lỗi khi 0 match | Phù hợp với điều kiện match bắt buộc |

Xem trạng thái tùy chọn:

```bash
shopt nullglob failglob dotglob globstar nocaseglob extglob
```

Thử bao gồm tên ẩn trong **subshell**:

```bash
(
  shopt -u failglob
  shopt -s nullglob dotglob
  logs=( *.log )
  printf 'Number of matching entries including dotfiles: %d\n' "${#logs[@]}"
)
```

Không nên mặc định `**` luôn đệ quy: **trong Bash phải bật `globstar`**. Khi quét toàn cây thư mục, cân nhắc hiệu năng, quyền và khả năng có nhiều tệp.

### 6.1. Sự hiện diện của file ẩn ảnh hưởng kết quả

Giả sử thư mục **chỉ có** `.hidden.log`:

- Bash mặc định thường xem `*.log` là **không có match** và giữ literal.
- Bash bật `dotglob` có thể thấy `.hidden.log` là một match.
- Bash bật cả `dotglob` và `nullglob` có thể thu được một phần tử, không phải 0.

Khi script cần xử lý file ẩn, phải thiết kế rõ yêu cầu này; **không lấy kết quả mặc định của shell làm hợp đồng nghiệp vụ**.

### 6.2. Tránh phụ thuộc cấu hình glob từ terminal của người dùng

Phiên Bash tương tác có thể bật `nullglob`, `failglob`, `dotglob`, hoặc cấu hình như `GLOBIGNORE` làm thay đổi tập match. CI runner có thể dùng Bash không tương tác, `sh`, Zsh hoặc container có thiết lập khác.

Trong script cần hành vi xác định, hãy:

1. Chỉ định rõ interpreter phù hợp, ví dụ `#!/usr/bin/env bash` khi dùng tính năng Bash.
2. Đặt tùy chọn glob cần thiết trong **phạm vi được kiểm soát**, chẳng hạn subshell.
3. Kiểm tra kết quả thực tế trước khi gọi công cụ có tác động lên tệp.
4. Không dựa vào alias, profile hoặc tùy chọn đã bật thủ công ở một terminal khác.

## 7. POSIX `sh`: không có `nullglob`/`failglob` như Bash

Trong shell POSIX, pathname glob không khớp thường **được giữ nguyên literal**. Không thể đặt `shopt -s nullglob` trong một script `#!/bin/sh` rồi mặc định nó có sẵn.

Một mẫu vòng lặp **tương thích POSIX** khi chỉ xử lý **tệp thông thường**:

```sh
#!/bin/sh

directory=${1:-.}

if [ ! -d "$directory" ]; then
  printf 'ERROR: directory not found: %s\n' "$directory" >&2
  exit 2
fi

found=0
for file in "$directory"/*.log; do
  [ -f "$file" ] || continue
  found=1
  printf 'File: %s\n' "$file"
done

if [ "$found" -eq 0 ]; then
  printf 'No regular .log files found\n'
fi
```

`"$directory"` bảo vệ phần đường dẫn nhập vào, trong khi `/*.log` ở cuối **không được quote** nên shell vẫn có thể glob. Nếu glob không khớp, vòng lặp có thể nhận literal như `./*.log`, nhưng `[ -f "$file" ]` bỏ qua vì không trỏ tới tệp thông thường.

Mẫu này có **giới hạn có chủ đích**:

- Nó bỏ qua **thư mục** kết thúc bằng `.log`, vì chỉ xử lý `-f`.
- Với liên kết tượng trưng dẫn đến tệp thông thường, `-f` có thể thành công; liên kết hỏng không được tính là tệp thường.
- Nó không tự bao gồm dotfile trong POSIX `sh`.
- Nếu muốn xử lý **mọi loại entry** chứ không chỉ file thường, cần chọn phép kiểm tra tồn tại và loại entry theo yêu cầu.

**Đặc tính quan trọng:** cách viết thuần POSIX có thể bỏ qua unmatched glob bằng việc **kiểm tra ứng viên**, thay vì dựa vào tùy chọn Bash không tồn tại trên shell đích.

## 8. Zsh: `NOMATCH`, `NULL_GLOB` và `NONOMATCH`

Zsh là một shell khác Bash, có những quy tắc và tùy chọn riêng cho pathname glob. Trong cấu hình Zsh thông thường, **`NOMATCH` được bật**: nếu mẫu không khớp, Zsh báo lỗi như:

```text
zsh: no matches found: *.unlikely-lesson-xyz
```

Đây là **lỗi của chính shell khi mở rộng glob**, không phải chương trình đích nhận literal rồi báo lỗi như Bash mặc định.

| Thiết lập Zsh | Nếu `*.log` không khớp |
| --- | --- |
| `NOMATCH` (thường là mặc định) | Báo lỗi không có kết quả |
| `setopt NULL_GLOB` | Bỏ pattern, không tạo đối số |
| `setopt NONOMATCH` hoặc `unsetopt NOMATCH` | Giữ mẫu literal |
| Hậu tố qualifier `(N)` của Zsh | Cho phép **riêng pattern đó** không khớp mà không phát lỗi |

Ví dụ chỉ quan sát kết quả trong **tiến trình Zsh con**, nếu máy có `zsh`:

```zsh
zsh -fc 'setopt NULL_GLOB; files=( *.unlikely-lesson-xyz ); print -r -- "count=${#files}"'
```

Với pattern không có match, kết quả mong đợi là `count=0`.

Dùng qualifier riêng cho một glob của Zsh:

```zsh
files=( *.log(N) )
print -r -- "count=${#files}"
```

Trong Zsh, qualifier `(N)` là cách yêu cầu pattern đó cho **0 kết quả thay vì báo lỗi**, không cần thay đổi `NULL_GLOB` cho toàn bộ phiên. Đây **không phải cú pháp Bash**: Bash có thể hiểu các ký tự `(`, `)` theo cách khác hoặc báo lỗi.

### 8.1. Chọn tùy chọn phù hợp với mục đích

Nếu mục tiêu là **bắt buộc phải có tệp**, `NOMATCH` phù hợp vì phát hiện sớm lỗi. Nếu mục tiêu là **xử lý danh sách có thể rỗng**, `(N)` trên pattern hoặc `NULL_GLOB` trong phạm vi phù hợp thường dễ diễn đạt hơn.

Nếu cần chuyển một script Bash sang Zsh, đừng chỉ thay shebang rồi giữ nguyên giả định glob unmatched. Hãy đọc và viết rõ chính sách 0 match cho từng đoạn xử lý, hoặc chọn shell cụ thể để bảo đảm hành vi nhất quán.

## 9. Fish: không khớp thường gây lỗi, nhưng có ngữ cảnh ngoại lệ

Fish có ngôn ngữ và cú pháp riêng, **không phải shell tương thích POSIX `sh` hoặc Bash**. Với một lệnh thông thường sử dụng wildcard không khớp, Fish thường báo lỗi mẫu không có kết quả thay vì chuyển nguyên literal.

Ví dụ minh họa trong Fish:

```fish
printf '<%s>\n' *.unlikely-lesson-xyz
```

Khi không có match, Fish thường thông báo không có wildcard nào khớp và không chạy lệnh theo cách nhận đối số glob literal như Bash mặc định.

Tuy nhiên, Fish có **ngoại lệ theo ngữ cảnh** cho những cấu trúc như `for`, `set` và `count`, nơi một glob có thể cho danh sách rỗng mà không biến thao tác đó thành lỗi.

Một vòng lặp Fish quen thuộc:

```fish
for file in *.log
    printf 'File: %s\n' "$file"
end
```

Nếu không có tệp khớp, vòng lặp này có thể **không thực hiện lần lặp nào**. Không dùng cú pháp vòng lặp này trong Bash; trong Bash cần `do` và `done`.

**Điểm khác biệt:** đừng giả định Fish có `shopt -s nullglob` hoặc `setopt NULL_GLOB`. Cách xử lý 0 match được thiết kế theo cơ chế của Fish và ngữ cảnh lệnh. Khi mục tiêu là tự động hóa đa shell, nên chạy script bằng **interpreter được chỉ định rõ**, thay vì phụ thuộc shell mặc định của người đang dùng.

## 10. PowerShell: wildcard của provider/cmdlet không giống Bash globbing

PowerShell **không mặc định mở rộng `*.log` thành danh sách đường dẫn để truyền cho mọi native executable** như Bash. Nhiều lệnh PowerShell tự xử lý wildcard qua **provider**, chẳng hạn FileSystem provider của `Get-ChildItem`.

Ví dụ:

```powershell
Get-ChildItem -Path '.\*.log' -File
```

Nếu thư mục hiện tại có file khớp, cmdlet liệt kê những file đó. Nếu không có file khớp trong một thư mục tồn tại, nó thường cho **tập đầu ra rỗng**. Nhưng nếu chính phần đường dẫn gốc không tồn tại hoặc provider gặp lỗi, cmdlet có thể báo lỗi. Không suy rằng mọi tình huống 0 kết quả đều là “không có lỗi”.

### 10.1. Trong PowerShell, quote không tắt wildcard của tham số `-Path`

So sánh:

```powershell
Get-ChildItem -Path '*.log'
Get-ChildItem -LiteralPath '*.log'
```

- `-Path` **có thể diễn giải wildcard**, ngay cả khi chuỗi được đặt trong nháy đơn hoặc nháy kép của PowerShell.
- `-LiteralPath` yêu cầu xử lý chuỗi **nguyên văn**, không coi `*` hay `[`, `]` là wildcard.

Đây là khác biệt quan trọng với Bash: trong Bash, `'*.log'` thường **ngăn shell mở rộng glob**; trong PowerShell, `'*.log'` vẫn có thể được **cmdlet dùng làm mẫu** nếu truyền vào `-Path`.

Ví dụ tham số literal khi tên tệp chứa ký tự có ý nghĩa wildcard:

```powershell
$target = 'C:\Reports\plan[final].txt'
Test-Path -LiteralPath $target
```

`-LiteralPath` phù hợp khi biến đầu vào là **tên tệp cụ thể**, không phải mẫu tìm kiếm.

### 10.2. Thu tập kết quả thành mảng để biết chính xác 0 match

Khi đang xử lý file `.log` trong một thư mục rõ ràng:

```powershell
$directory = '.'

if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
    throw "Directory is missing: $directory"
}

$files = @(Get-ChildItem -LiteralPath $directory -Filter '*.log' -File -ErrorAction Stop)

if ($files.Count -eq 0) {
    Write-Output 'No .log files found'
}
else {
    foreach ($file in $files) {
        Write-Output ("File: {0}" -f $file.FullName)
    }
}
```

`@(...)` bọc đầu ra vào một **mảng**, để số phần tử luôn có ý nghĩa cả khi có 0, 1 hay nhiều tệp. `-Filter` là chức năng lọc của FileSystem provider, còn `-LiteralPath` xác định **thư mục nguồn chính xác**.

Một điểm khác nữa: PowerShell `Get-ChildItem` thông thường có thể bỏ qua mục bị đánh dấu ẩn nếu không dùng `-Force`; và `-like` thường so khớp không phân biệt hoa/thường theo quy tắc PowerShell mặc định, khác Bash thông thường. Vì vậy, số match trên cùng một cây thư mục không nhất thiết giống Bash.

### 10.3. Chương trình native nhận wildcard thế nào?

```powershell
& 'C:\Tools\reporter.exe' '*.log'
```

Ở đây, PowerShell chuyển một chuỗi đối số `*.log` cho native executable theo quy tắc truyền đối số của PowerShell. **Không có lời bảo đảm rằng PowerShell sẽ tự thay đối số đó bằng danh sách file theo phong cách Bash**. Chương trình native có thể tự phân tích wildcard, giữ literal hoặc không hỗ trợ mẫu; phải xem tài liệu ứng dụng đích.

**Phân biệt:** `Get-ChildItem -Path '*.log'` và `& $exe '*.log'` là **hai giao diện khác nhau**. Công cụ đầu là cmdlet xử lý wildcard qua provider, công cụ sau là lời gọi một executable native.

## 11. Command Prompt: wildcard thường do lệnh xử lý

Trong `cmd.exe`, ký tự `*` và `?` thường được **lệnh nội bộ hoặc ứng dụng ngoài** xử lý. Không nên giả định CMD thực hiện pathname expansion trước mọi native executable như Bash.

Ví dụ:

```bat
dir /b *.log
```

`dir` là lệnh nội bộ CMD có hỗ trợ wildcard. Khi không có match, `dir` có thể báo `File Not Found`. Đó không nhất thiết là thông báo cùng loại với `failglob` trong Bash: CMD và lệnh `dir` có quy tắc xử lý riêng.

Cách kiểm tra sự hiện diện của file khớp mà không parse thông báo localized của `dir`:

```bat
if exist "*.log" (
  echo Matching file or directory entry exists
) else (
  echo No matching entry found
)
```

Lệnh `if exist` của CMD hỗ trợ wildcard trong điều kiện tồn tại. Nếu yêu cầu **chỉ file thường** hay lọc loại tệp cụ thể, cần thêm bước kiểm tra thích hợp; chỉ `if exist` chưa thay thế toàn bộ phân loại file.

### 11.1. Vì sao không dùng hành vi Bash để suy về CMD?

- CMD không có các builtin `shopt`, `nullglob` hay `failglob` của Bash.
- Lệnh nội bộ `dir` có thể tự hiểu wildcard và trả thông báo khi không có file.
- Một executable Windows nhận `*.log` có thể tự mở rộng mẫu hoặc dùng nguyên literal, tùy chương trình/runtime.
- CMD có các quy tắc riêng về dấu `^`, dấu `%`, nháy và đường dẫn.

Khi cần **kết quả ổn định giữa các hệ**, hãy chọn shell rõ ràng và dùng cơ chế liệt kê/kiểm tra của shell đó, thay vì mong một cú pháp glob có kết quả đồng nhất trên Bash, PowerShell và CMD.

## 12. Bảng so sánh hành vi unmatched glob

Bảng này mô tả **ngữ cảnh minh họa**, không nói rằng mọi lệnh hoặc mọi nền tảng có cùng parser.

| Shell/công cụ | Trường hợp mẫu `*.log` không khớp | Cách điều chỉnh |
| --- | --- | --- |
| Bash mặc định, glob không quote | Giữ nguyên chuỗi literal | Bật `nullglob` hoặc `failglob` nếu cần |
| Bash với `nullglob` | Bỏ pattern, có thể tạo 0 đối số | Kiểm tra độ dài mảng |
| Bash với `failglob` | Lỗi expansion | Dùng khi 0 match phải là lỗi |
| Bash/POSIX `sh` với `set -f` | Không mở rộng glob; giữ literal | `set +f` hoặc quote tùy mục tiêu |
| POSIX `sh` thông thường | Không khớp thì giữ mẫu | Lặp và kiểm tra file theo loại mong muốn |
| Zsh thường với `NOMATCH` | Lỗi không có match | `NULL_GLOB`, `NONOMATCH` hoặc `(N)` |
| Fish, lệnh thông thường | Thường lỗi no matches | Dùng ngữ cảnh `for`/`set` khi cần 0 match |
| PowerShell `Get-ChildItem` với wildcard | Thường không trả item nào nếu thư mục tồn tại, hoặc lỗi khi path/provider không hợp lệ | `-Filter` và `@(...)` để lấy mảng; `-LiteralPath` cho tên literal |
| CMD `dir *.log` | Lệnh `dir` tự tra wildcard, có thể báo không tìm thấy | `if exist` để kiểm tra match |
| PowerShell gọi native executable | Wildcard thường được truyền làm đối số, ứng dụng tự quyết | Không giả định mở rộng kiểu Bash |

**Không đồng nhất cú pháp:** `nullglob` và `failglob` là tên tùy chọn Bash; `NULL_GLOB` và `NOMATCH` thuộc Zsh; `-Path`/`-LiteralPath` thuộc cmdlet PowerShell. Chuyển script sang một shell khác cần kiểm tra lại cả quoting và chế độ không có match.

## 13. Mẫu Bash an toàn khi danh sách file có thể rỗng

Ví dụ job chỉ xử lý file `.log` nếu có; không có file không phải lỗi:

```bash
#!/usr/bin/env bash

directory=${1:-.}

if [[ ! -d "$directory" ]]; then
  printf 'ERROR: directory unavailable: %s\n' "$directory" >&2
  exit 2
fi

(
  shopt -u failglob
  shopt -s nullglob

  logs=( "$directory"/*.log )

  if (( ${#logs[@]} == 0 )); then
    printf 'No .log files to process\n'
    exit 0
  fi

  for file in "${logs[@]}"; do
    [[ -f "$file" ]] || continue
    printf 'Would process: %s\n' "$file"
  done
)
```

Mẫu trên có các đặc điểm:

- Biến `directory` được quote để bảo vệ phần thư mục, còn `/*.log` không quote để Bash thực hiện glob.
- `nullglob` làm mảng có **0 phần tử** nếu không có match.
- Duyệt mảng có quote giúp giữ đúng từng tên tệp dù có khoảng trắng.
- `-f` bỏ qua thư mục trùng mẫu nếu chỉ muốn xử lý file thường.
- Subshell giữ thay đổi `shopt` bên trong phạm vi thử nghiệm.
- Dùng dòng **Would process** để mô phỏng, không xóa hoặc ghi đè dữ liệu.

### 13.1. Khi thiếu file phải báo lỗi

```bash
(
  shopt -u failglob
  shopt -s nullglob
  logs=( *.log )

  if (( ${#logs[@]} == 0 )); then
    printf 'ERROR: at least one .log entry is required\n' >&2
    exit 3
  fi

  printf 'Found %d matching entries\n' "${#logs[@]}"
)
```

Cách này chủ động quyết định thông báo và mã lỗi; `failglob` cũng có thể báo lỗi nhưng xảy ra **ngay tại bước expansion**. Nếu mục tiêu là ít nhất một **file thường**, cần lọc `-f` trước khi đếm vì thư mục tên `old.log` cũng có thể khớp glob.

### 13.2. Khi cần đúng một file

```bash
(
  shopt -u failglob
  shopt -s nullglob
  candidates=( *.config.json )

  if (( ${#candidates[@]} != 1 )); then
    printf 'ERROR: expected one config, found %d\n' "${#candidates[@]}" >&2
    exit 3
  fi

  printf 'Selected: %s\n' "${candidates[0]}"
)
```

Không lấy phần tử đầu tiên trước khi kiểm tra độ dài; với nhiều match, tự chọn file đầu tiên mà không có tiêu chí rõ có thể gây lỗi khó phát hiện.

## 14. Pattern trong biến: dữ liệu hay cú pháp shell?

Một biến có thể chứa pattern dạng văn bản:

```bash
pattern='*.log'
printf 'Literal pattern: %s\n' "$pattern"
```

Khi biến được quote, Bash truyền nguyên chuỗi thành **một đối số**. Nếu dùng `$pattern` không quote trong một ngữ cảnh đối số, Bash có thể tiếp tục **word splitting và pathname expansion** sau parameter expansion. Việc đó làm dữ liệu chứa dấu cách, dấu sao hoặc dấu hỏi bị tách theo cách khó kiểm soát.

Nếu ứng dụng có giao diện nhận pattern, hãy truyền pattern như **dữ liệu**:

```bash
pattern='*.log'
directory='.'
find "$directory" -type f -name "$pattern" -print
```

Bash không mở rộng `"$pattern"`, còn `find` tự áp dụng mẫu cho tên file. `find` tìm **đệ quy**, khác với glob `*.log` chỉ ở thư mục hiện tại. Phải chọn phạm vi theo yêu cầu.

**Tránh dùng `eval`** để “mở rộng lại glob trong chuỗi”: nó biến văn bản thành mã shell và tăng nguy cơ injection.

## 15. File ẩn, hoa/thường và loại entry

Một glob có thể tạo kết quả khác nhau dù cây thư mục không đổi vì:

1. **Tên bắt đầu bằng dấu chấm:** Bash thông thường không lấy `.hidden.log` với `*.log` trừ khi dùng tùy chọn phù hợp như `dotglob`.
2. **Hoa/thường:** Bash có `nocaseglob`; PowerShell `-like` thường không phân biệt hoa/thường theo mặc định.
3. **File hay thư mục:** wildcard có thể khớp thư mục, liên kết tượng trưng hoặc file thường. Nếu chỉ cần file, phải lọc riêng.
4. **Thứ tự:** không lấy file đầu tiên như mặc định nghiệp vụ mà chưa định nghĩa tiêu chí sắp xếp.
5. **Locale và filesystem:** pattern range như `[a-z]` có thể phụ thuộc locale, còn hệ thống tệp có thể xử lý hoa/thường khác nhau.

Nêu rõ yêu cầu nhận file ẩn, xử lý symlink, tìm đệ quy và phân biệt hoa/thường; chúng là các vấn đề **độc lập** với chính sách unmatched glob.

## 16. Cẩn trọng khi `nullglob` làm chương trình mất đối số

`nullglob` có thể biến lời gọi chương trình với danh sách tệp thành lời gọi **không có tệp nào**. Một số tiện ích sẽ lỗi; tiện ích khác có thể chuyển sang đọc stdin hoặc dùng hành vi mặc định.

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.unlikely-lesson-xyz )

  if (( ${#files[@]} > 0 )); then
    printf 'Ready for %d entries\n' "${#files[@]}"
  else
    printf 'Skip processing: empty list\n'
  fi
)
```

Nguyên tắc an toàn:

- **Kiểm tra số phần tử** trước khi dùng glob trong lệnh có khả năng xóa, ghi đè hoặc phát hành dữ liệu.
- Quote các phần tử mảng để bảo toàn ranh giới đối số và ký tự đặc biệt.
- Nếu tên file có thể bắt đầu bằng dấu `-`, dùng `--` trước toán hạng khi chương trình hỗ trợ, hoặc truyền đường dẫn có tiền tố thư mục rõ ràng.
- Đừng ghép chuỗi các tên file rồi thực thi bằng `eval`.
- Việc kiểm tra trước không loại trừ trường hợp tệp thay đổi giữa lúc kiểm tra và lúc xử lý (*race condition*).

## 17. Chẩn đoán khi kết quả glob khác dự kiến

Khi thấy lỗi hoặc số match không đúng, hãy kiểm tra theo thứ tự:

| Triệu chứng | Khả năng cần kiểm tra | Bước phù hợp |
| --- | --- | --- |
| Bash đưa nguyên `*.log` cho chương trình | Không có match; đang dùng hành vi mặc định | `shopt nullglob failglob`, kiểm tra mảng |
| Bash báo lỗi expansion no match | `failglob` đang bật | `shopt failglob` |
| Zsh báo `no matches found` | `NOMATCH` đang bật | Xem `setopt`, cân nhắc qualifier `(N)` |
| Fish báo wildcard không khớp | Glob được dùng trong lệnh thường | Xem ngữ cảnh `for`/`set` và cú pháp Fish |
| PowerShell trả không có file | Thư mục trống, sai `-Path` hoặc provider lỗi | Kiểm tra thư mục, `Test-Path` và Error stream |
| PowerShell thấy wildcard trong tên tệp | Dùng `-Path` thay vì `-LiteralPath` | Dùng tham số literal cho đường dẫn cụ thể |
| CMD `dir` báo File Not Found | Không có entry khớp mẫu ở thư mục đang xét | Kiểm tra `cd` và `if exist` |
| File ẩn không nằm trong kết quả | Quy tắc dotfile/hidden khác nhau | Kiểm tra `dotglob`, `-Force` hoặc điều kiện riêng |
| Glob ra nhiều kết quả hơn dự kiến | Mẫu quá rộng, đệ quy, không lọc loại entry | Thu hẹp thư mục, kiểm tra `globstar` và `-f` |

Trong Bash, có thể xem trạng thái mà không thay đổi nó:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
shopt nullglob failglob dotglob globstar nocaseglob
```

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
Get-Location
Test-Path -LiteralPath '.'
```

Không dùng mỗi biến `$SHELL` để kết luận shell đang **thực thi script**: nó có thể biểu thị shell đăng nhập, không phải tiến trình thực tế. Với tự động hóa, hãy chỉ định interpreter và thử trong đúng CI runner/container/shell đích.

## 18. Bài thực hành và kết quả mong đợi

### Bài A — Bash mặc định có bao nhiêu match?

Giả sử không có file đuôi `.lesson-no-match`:

```bash
files=( *.lesson-no-match )
printf '%d\n' "${#files[@]}"
```

**Đáp án:** trong Bash mặc định, thường là `1` vì mảng nhận một chuỗi **mẫu literal**, không phải tên file thật.

### Bài B — `nullglob` biến nó thành mảng rỗng

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.lesson-no-match )
  printf '%d\n' "${#files[@]}"
)
```

**Đáp án:** khi không có match, in `0`. Việc đổi `shopt` chỉ tồn tại trong subshell.

### Bài C — `failglob` khác như thế nào?

```bash
bash -c 'shopt -s failglob; printf "%s\n" *.lesson-no-match'
printf 'Child exit code: %s\n' "$?"
```

**Đáp án:** Bash con báo lỗi expansion và không chạy `printf` với pattern không khớp. Trạng thái Bash con khác `0`.

### Bài D — Quoting có làm glob biến mất không?

```bash
printf '<%s>\n' '*.log'
printf '<%s>\n' "*.log"
```

**Đáp án:** cả hai đều in `<*.log>`. Dấu `*` đã được quote nên pathname expansion không xảy ra, bất kể `nullglob`/`failglob`.

### Bài E — Vòng lặp POSIX `sh`

```sh
for file in ./*.log; do
  [ -f "$file" ] || continue
  printf 'File: %s\n' "$file"
done
```

**Đáp án:** nếu không có file thường khớp, không in gì; literal `./*.log` bị bỏ qua nhờ `-f`. Nếu cần xử lý thư mục hoặc symlink hỏng, phải thiết kế điều kiện riêng.

### Bài F — Zsh có cho một glob không khớp không?

```zsh
files=( *.log(N) )
print -r -- "count=${#files}"
```

**Đáp án:** qualifier `(N)` cho phép riêng pattern này sinh 0 match, thay vì báo lỗi `NOMATCH`. Chỉ dùng khi đang thực thi **Zsh**, không phải Bash.

### Bài G — PowerShell `-Path` và `-LiteralPath`

```powershell
Get-ChildItem -Path '*.log' -File

# Hỏi về đường dẫn literal, không phải wildcard:
Test-Path -LiteralPath '*.log'
```

**Đáp án:** `-Path` cho phép FileSystem provider xử lý wildcard; `-LiteralPath` hỏi liệu một tên literal có tồn tại không. Đặt chuỗi trong nháy đơn **không ngăn** wildcard của tham số `-Path` trong PowerShell.

### Bài H — CMD kiểm tra sự hiện diện

```bat
if exist "*.log" (
  echo At least one matching entry exists
) else (
  echo No matching entry
)
```

**Đáp án:** `if exist` kiểm tra wildcard trong CMD, thay vì parse thông báo của `dir`. Nó không tự phân biệt toàn bộ match là file thường hay thư mục.

### Bài I — Vì sao không đếm dòng `printf`?

```bash
(
  shopt -u failglob
  shopt -s nullglob
  files=( *.lesson-no-match )

  printf 'count=%d\n' "${#files[@]}"
  printf 'item=<%s>\n' "${files[@]}"
)
```

**Đáp án:** count có thể bằng `0`, nhưng `printf` thứ hai vẫn có thể in `item=<>` do cách Bash `printf` xử lý format không có đối số. Luôn dùng **độ dài mảng** nếu muốn đếm file.

## 19. Câu hỏi tự kiểm tra

1. **Bash mặc định làm gì nếu glob không khớp?** Thường giữ nguyên chuỗi pattern làm một từ/đối số.
2. **`nullglob` làm gì?** Bỏ pattern không khớp khỏi kết quả mở rộng.
3. **`failglob` làm gì?** Phát lỗi expansion khi pattern không khớp.
4. **Cùng bật `nullglob` và `failglob` thì sao?** `failglob` có ưu tiên.
5. **`set -f` có phải chế độ bỏ unmatched glob không?** Không, nó tắt pathname expansion.
6. **`'*.log'` có được Bash mở rộng không?** Không, vì dấu `*` đã được quote.
7. **Vì sao Bash có thể chạy `for` một lần dù không có file khớp?** Vì pattern được giữ nguyên literal.
8. **Vì sao `*.log` thường không khớp `.hidden.log` trong Bash mặc định?** Quy tắc dotfile; có thể đổi bằng `dotglob`.
9. **POSIX `sh` có hỗ trợ `shopt -s nullglob` không?** Không thể giả định; `shopt` là Bash-specific.
10. **Zsh mặc định thường báo gì nếu không có match?** Lỗi `NOMATCH`.
11. **`*.log(N)` trong Zsh có nghĩa gì?** Cho phép 0 match cho riêng pattern đó.
12. **Fish có luôn giữ nguyên unmatched glob như Bash không?** Không; lệnh thường có thể báo lỗi, còn `for` có ngoại lệ.
13. **PowerShell nháy đơn quanh `*.log` có tắt wildcard của `-Path` không?** Không, wildcard được cmdlet/provider xử lý.
14. **Khi PowerShell cần một đường dẫn nguyên văn nên dùng gì?** `-LiteralPath` nếu cmdlet hỗ trợ.
15. **CMD có tự glob mọi native executable trước khi chạy không?** Không; lệnh nội bộ hoặc ứng dụng đích thường tự xử lý.
16. **Cách biết chính xác 0 match trong Bash `nullglob`?** Thu kết quả vào mảng rồi kiểm tra số phần tử.
17. **Vì sao `"$directory"/*.log` vẫn glob phần `*.log`?** Biến thư mục được quote, còn dấu `*` nằm ngoài quote.
18. **Vì sao nên tránh `eval` với pattern động?** Nó biến dữ liệu thành mã shell và tăng nguy cơ injection.

## 20. Checklist trước khi đưa script vào CI

- [ ] Đã xác định shell đang thực thi và tính tương thích của tùy chọn glob?
- [ ] Đã chọn chính sách **0 match**: bỏ qua, báo lỗi, hay giữ literal?
- [ ] Đã kiểm soát `nullglob`/`failglob`/`set -f` hoặc cách tương ứng trong shell đích?
- [ ] Đã phân biệt pattern được quote với pattern cố ý cho shell mở rộng?
- [ ] Đã dùng mảng/collection và kiểm tra số match thay vì đếm dòng stdout?
- [ ] Đã quyết định có bao gồm file ẩn, thư mục, symlink, phân biệt hoa/thường hay đệ quy?
- [ ] Đã giữ ranh giới tên file có dấu cách, ký tự đặc biệt hoặc bắt đầu bằng dấu `-`?
- [ ] Đã kiểm tra thư mục nguồn để không nhầm lỗi đường dẫn với danh sách rỗng?
- [ ] Đã tránh gọi công cụ ghi/xóa khi danh sách file rỗng ngoài dự định?
- [ ] Đã thử trong Bash/Zsh/Fish/PowerShell/CMD và đúng CI runner mục tiêu?

**Ghi nhớ:** **không có match không có nghĩa giống nhau ở mọi shell**. Bash mặc định thường giữ pattern, `nullglob` bỏ pattern và `failglob` báo lỗi; Zsh có `NOMATCH` và `(N)`, Fish có quy tắc riêng, còn PowerShell/CMD thường giao việc matching cho cmdlet/provider hay lệnh đích. Hãy chỉ định interpreter, quote đúng phần cần bảo vệ, thu thập và kiểm tra danh sách trước khi thao tác, rồi trả mã thoát rõ ràng để script vận hành an toàn, ổn định và dễ kiểm tra.
