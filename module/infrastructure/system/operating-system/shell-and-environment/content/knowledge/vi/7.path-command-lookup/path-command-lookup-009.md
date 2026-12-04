# Mục rỗng, mục trùng và thư mục không còn tồn tại

Một chương trình có thể chạy được trong terminal cá nhân nhưng báo `command not found` trên CI. Ngược lại, một lệnh như `python` có thể chạy **nhầm phiên bản** dù bạn đã cài bản mới. Trong nhiều trường hợp, nguồn gốc không nằm ở câu lệnh, mà ở biến môi trường **`PATH`**: có mục rỗng, mục lặp lại, thư mục đã bị xóa hoặc thư mục được sắp theo thứ tự không mong muốn.

Trong chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào ba tình trạng **mục rỗng, mục trùng và thư mục không còn tồn tại**, cách chúng ảnh hưởng đến việc tìm chương trình ngoài trên Bash, PowerShell và CMD, cùng cách kiểm tra và khắc phục mà không làm hỏng môi trường đang dùng. Những thao tác này bổ trợ trực tiếp cho việc viết shell script, quản lý tiến trình, cấu hình `PATH`, kiểm tra mã thoát và tự động hóa dễ tái hiện.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả cách `PATH` chứa **một danh sách thư mục** và vì sao **thứ tự** các thư mục quyết định chương trình nào được ưu tiên.
- Nhận diện **mục rỗng**, **mục trùng**, **thư mục không tồn tại** và **thư mục không còn truy cập được** trong `PATH`.
- Giải thích rủi ro đặc biệt của một **mục rỗng trong PATH của shell Unix**, vốn có thể khiến thư mục làm việc hiện tại tham gia quá trình tìm lệnh.
- Phân biệt cách viết `PATH` trên Unix (`:`) và Windows (`;`), cũng như sự khác biệt giữa Bash, PowerShell và CMD.
- Kiểm tra một tên lệnh thực sự trỏ đến đâu bằng `type`, `command -v`, `Get-Command` hoặc `where.exe`.
- Làm sạch `PATH` theo nguyên tắc có chủ đích, giữ nguyên thứ tự hữu ích, và xác minh bằng một phiên con trước khi áp dụng lâu dài.

## 2. `PATH` là gì và được dùng khi nào?

`PATH` là biến môi trường chứa các thư mục để **tìm chương trình được gọi bằng tên mà không chỉ rõ đường dẫn**. Ví dụ, khi gõ `git --version`, shell có thể phải tìm tệp thực thi `git`/`git.exe` trong các thư mục theo quy tắc của nền tảng.

Trên nhiều máy Linux, giá trị có dạng:

```text
/usr/local/bin:/usr/bin:/bin
```

Trên Windows, thường có dạng:

```text
C:\Tools\bin;C:\Windows\System32;C:\Windows
```

Khi cùng một tên chương trình xuất hiện ở nhiều thư mục, **thứ tự tìm kiếm** rất quan trọng:

```text
Yêu cầu: chạy tool
       │
       ▼
Kiểm tra cú pháp, alias, hàm, builtin/cmdlet
theo quy tắc của shell đang dùng
       │
       ▼ (nếu cần tìm chương trình ngoài)
PATH = thư_mục_A : thư_mục_B : thư_mục_C
            │            │           │
            ▼            ▼           ▼
      tìm tại A      tìm tại B    tìm tại C
            │
    gặp tệp phù hợp trước
            ▼
      chạy chương trình
```

Đây chỉ là **mô hình đơn giản**. Bash có thể nhớ đường dẫn lệnh từng gọi trong bảng hash; PowerShell ưu tiên alias, function và cmdlet trước chương trình ngoài; Windows có quy tắc tìm tệp và phần mở rộng riêng, trong đó `PATHEXT` có thể tham gia. Vì vậy, **`PATH` không phải toàn bộ cơ chế phân giải lệnh**.

Một đường dẫn đã có dấu `/` trong Bash, ví dụ `./tool` hoặc `/opt/bin/tool`, **không cần tra thư mục trong `PATH`** để tìm chính tệp đó. Trong PowerShell, dùng `./tool` hoặc `.\tool.exe` nếu cố ý gọi tệp trong thư mục hiện tại. Gọi bằng đường dẫn rõ ràng giúp tránh một số xung đột tên.

## 3. Ba vấn đề cần phân biệt

| Tình trạng | Ví dụ Unix | Ý nghĩa chính | Hệ quả thường gặp |
| --- | --- | --- | --- |
| **Mục rỗng** | `:/usr/bin`, `/usr/bin:`, `/bin::/usr/bin` | Có một thành phần thư mục không chứa ký tự | Trên nhiều shell Unix, thành phần rỗng chỉ **thư mục hiện tại**; đây là rủi ro khi chạy lệnh bằng tên |
| **Mục trùng** | `/usr/bin:/bin:/usr/bin` | Một thư mục xuất hiện nhiều lần | Thường dư thừa, khó đọc, có thể lãng phí lượt tìm |
| **Mục không tồn tại** | `/opt/old-tool/bin:/usr/bin` | Giá trị trỏ tới thư mục đã xóa, di chuyển hoặc chưa được gắn mount | Không tìm thấy chương trình ở đó; công cụ từng cài có thể trở nên không gọi được |

Ba vấn đề có thể tồn tại đồng thời:

```text
PATH=/opt/old/bin::/usr/bin:/usr/bin:
     └── mất   └ rỗng └──┬───┘
                         └ trùng
                                 └ rỗng cuối chuỗi
```

Lưu ý: một **thư mục không tồn tại** khác với một **thư mục tồn tại nhưng không chứa lệnh cần tìm**, và cũng khác với một **tệp thực thi có mặt nhưng không đủ quyền chạy**. Ba trường hợp cần phép kiểm tra và cách sửa khác nhau.

## 4. Mục rỗng trong `PATH`: vì sao cần đặc biệt chú ý trên Unix?

Trên Bash và nhiều môi trường Unix/POSIX, **một thành phần rỗng** khi phân tách `PATH` được hiểu như **thư mục làm việc hiện tại** trong quá trình tìm chương trình ngoài.

Ví dụ:

```bash
# Dấu : ở đầu tạo mục rỗng đầu tiên
PATH=':/usr/bin:/bin'

# Hai dấu : liền nhau tạo mục rỗng ở giữa
PATH='/usr/bin::/bin'

# Dấu : ở cuối tạo mục rỗng cuối cùng
PATH='/usr/bin:/bin:'
```

Trong các ví dụ trên, mục rỗng không có nghĩa là “bỏ qua vị trí này” theo cách đơn giản. Nó có thể làm shell xem thư mục hiện tại là **một nơi tìm chương trình**. Vị trí mục rỗng cũng có ý nghĩa: đầu chuỗi có thể khiến tên chương trình tại thư mục hiện tại được thử **trước** những thư mục hệ thống.

**Rủi ro:** nếu bạn đứng trong thư mục không đáng tin cậy và gõ một tên lệnh thông dụng, một tệp có cùng tên trong thư mục đó có thể được chọn theo thứ tự `PATH` và điều kiện thực thi. Cơ chế tìm lệnh theo `PATH` là một phần lý do script nên dùng giá trị `PATH` được chọn rõ ràng khi chạy tác vụ nhạy cảm.

Không phải cứ có mục rỗng thì chắc chắn chạy nhầm: alias/builtin có thể được ưu tiên, quyền thực thi vẫn được xét và cách tra lệnh còn phụ thuộc shell. Nhưng **không nên tạo mục rỗng ngoài ý muốn**, nhất là trong môi trường tự động hóa.

### 4.1. Dấu `.` cũng đưa thư mục hiện tại vào `PATH`

```bash
PATH='.:/usr/bin:/bin'
```

Mục `.` không rỗng, nhưng cũng biểu thị **thư mục làm việc hiện tại**. Vì thế, chỉ tìm mục rỗng chưa đủ để kết luận `PATH` không chứa điểm tìm kiếm phụ thuộc thư mục hiện tại.

Các mục tương đối như `bin` hoặc `../tools` cũng có thể thay đổi đích tìm khi tiến trình chuyển thư mục. Đối với script cần hành vi tái hiện, nên ưu tiên **đường dẫn tuyệt đối được kiểm tra**.

### 4.2. Thử nghiệm an toàn bằng phiên Bash con

Không thay đổi `PATH` của terminal đang làm việc chỉ để thử. Dùng một phiên Bash con không tương tác:

```bash
# Xác định trước tệp Bash từ môi trường hiện tại, tránh tra lại tên
# chương trình với PATH thử nghiệm có mục rỗng ở đầu.
bash_path=$(type -P bash) || exit 1

# PATH được đặt chỉ cho phiên Bash con
PATH=':/usr/bin:/bin' "$bash_path" --noprofile --norc -c '
  printf "PATH con: <%s>\n" "$PATH"
  printf "Thư mục hiện tại: %s\n" "$PWD"
'
```

Ví dụ này **chỉ in thông tin** và gọi tệp Bash qua đường dẫn đã xác định **trước** khi thử `PATH` có mục rỗng. `type -P bash` tìm tệp Bash theo `PATH` ban đầu; khi dùng một công cụ quan trọng trong tự động hóa, hãy xác minh đường dẫn thực và chọn executable từ vị trí tin cậy.

**Quan trọng:** dấu nháy đơn quanh đoạn script giúp shell cha không mở rộng `$PATH` và `$PWD` trước; chúng được đánh giá **bên trong Bash con**. Không dùng `eval` hoặc nối chuỗi đầu vào lạ để xây dựng câu lệnh thử nghiệm.

## 5. Windows: dấu `;`, thư mục hiện tại và `PATHEXT`

Trên Windows, các thư mục trong `PATH` thường được ngăn bằng dấu **chấm phẩy `;`**, ví dụ:

```text
C:\Tools\bin;;C:\Windows\System32;
```

Chuỗi này có hai **thành phần rỗng**, nhưng **không được áp nguyên xi cách hiểu “mục rỗng = thư mục hiện tại” của Bash Unix cho mọi công cụ Windows**. CMD, PowerShell, API tìm chương trình của Windows và ứng dụng riêng có thể xử lý việc tra lệnh khác nhau. CMD/Windows còn có những quy tắc tìm kiếm thư mục hiện tại **ngoài** các mục `PATH` thông thường.

Vì vậy, hãy xem mục rỗng trong Windows `PATH` là **cấu hình đáng kiểm tra và dọn dẹp nếu không chủ ý**, nhưng đừng chỉ dựa vào nó để kết luận thứ tự tìm kiếm chính xác của `cmd.exe` hoặc PowerShell.

Ngoài `PATH`, trên Windows còn có **`PATHEXT`**, liệt kê các phần mở rộng có thể được dùng khi gọi chương trình bằng tên ngắn, ví dụ `.COM`, `.EXE`, `.BAT`, `.CMD`:

```powershell
$env:PATH
$env:PATHEXT
```

Nếu hai thư mục có các tệp cùng tên khác đuôi, việc công cụ nào được chọn có thể phụ thuộc cả thứ tự đường dẫn, phần mở rộng, cách gọi và quy tắc của shell. Không đồng nhất kết quả của `where.exe`, `Get-Command` và một shell Bash trong WSL.

**Trong PowerShell**, thư mục hiện tại không mặc nhiên được chạy chỉ bằng tên tệp như `mytool.exe`; thông thường cần dùng `.\mytool.exe` để gọi tệp trong thư mục hiện tại. Đây là một biện pháp giảm tình huống vô tình chạy tệp trùng tên ở working directory.

## 6. Mục trùng: dễ nhận biết nhưng không phải lúc nào cũng là cùng một thư mục

Ví dụ:

```text
/usr/local/bin:/usr/bin:/usr/local/bin:/bin
```

Mục `/usr/local/bin` xuất hiện hai lần nguyên văn. Nếu việc tra tìm đã chọn chương trình ở vị trí xuất hiện trước, thêm đúng thư mục đó lần nữa **không tạo một ưu tiên mới**.

Tuy nhiên, có ít nhất ba khái niệm “trùng”:

| Kiểu trùng | Ví dụ | Cần xem xét |
| --- | --- | --- |
| **Trùng nguyên văn** | `/usr/bin` và `/usr/bin` | Dễ phát hiện, thường có thể loại lần lặp sau |
| **Khác cách viết nhưng có thể cùng vị trí** | `/usr/bin` và `/usr//bin` | Cần chuẩn hóa đường dẫn để xác nhận |
| **Hai đường dẫn khác nhau cùng trỏ tới nơi chung** | Một đường dẫn thật và symlink tới nó | Phải giải quyết symlink/mount để biết cùng vị trí vật lý |

Trên Windows, `C:\Tools\bin` và `c:\tools\BIN` thường cùng chỉ một nơi trên filesystem NTFS thông thường, nhưng có ngoại lệ theo cấu hình và filesystem. **Không tự chuyển mọi đường dẫn thành chữ thường trên mọi nền tảng**, vì có hệ thống tệp phân biệt hoa/thường.

### 6.1. Mục trùng không nhất thiết làm sai kết quả

Lặp thư mục có thể chỉ khiến `PATH` dài và khó đọc. Trong nhiều trường hợp, người dùng **không nhận ra lỗi** vì chương trình vẫn tìm thấy ở lần xuất hiện đầu tiên. Tuy nhiên, có những hệ quả cần quan tâm:

- Các lần thêm `PATH` từ profile/script có thể tạo ngày càng nhiều mục lặp.
- Lịch sử cấu hình khó theo dõi, nhất là khi một mục cũ được thêm ở đầu còn một mục mới ở cuối.
- Nếu logic xử lý `PATH` của một ứng dụng không giống shell, danh sách trùng làm việc gỡ lỗi phức tạp hơn.
- Khi `PATH` quá dài trên những môi trường có giới hạn, thao tác khởi chạy hoặc cập nhật biến có thể gặp vấn đề.

Trong một bản sửa an toàn, nên **giữ lần xuất hiện đầu tiên** của mỗi mục trùng đã xác minh, vì việc tự sắp xếp hoặc đảo thứ tự có thể đổi chương trình được ưu tiên.

## 7. Mục không tồn tại: khi cấu hình đi trước hoặc ở lại sau cài đặt

Ví dụ thường gặp:

```text
/opt/old-sdk/bin:/usr/local/bin:/usr/bin
```

Nếu `/opt/old-sdk/bin` đã bị xóa, mục đó không còn cung cấp chương trình nào. Nguyên nhân có thể là:

- Đã gỡ hoặc nâng cấp SDK/compiler và đường dẫn cài đặt thay đổi.
- Dùng đường dẫn thuộc ổ mạng, WSL mount, ổ USB hoặc thư mục chỉ xuất hiện khi một dịch vụ đang chạy.
- Script profile thêm một thư mục được dự định **sẽ tạo ra sau** nhưng hiện chưa tồn tại.
- Chép cấu hình `PATH` từ máy khác với layout thư mục khác.
- Quyền truy cập thư mục đã thay đổi, khiến thư mục có tồn tại nhưng người dùng hiện tại không duyệt được.

**Không mặc định xóa mọi mục không tồn tại ngay lập tức.** Một mục có thể cố tình tham chiếu thư mục công cụ sẽ được tạo ở bước sau, hoặc ổ mạng chỉ gắn khi cần. Hãy tìm nguồn cấu hình và xác định mục đích trước khi sửa vĩnh viễn.

### 7.1. Thư mục tồn tại nhưng không dùng được

Một mục có thể vượt qua phép kiểm tra “có thư mục” nhưng vẫn **không chứa lệnh cần tìm**, hoặc thiếu quyền truy cập. Trên Unix:

```bash
directory='/opt/example/bin'

if [ -d "$directory" ]; then
  printf 'Thư mục có tồn tại: %s\n' "$directory"
else
  printf 'Không phải thư mục đang tồn tại: %s\n' "$directory"
fi
```

`-d` kiểm tra đường dẫn có được nhìn nhận là thư mục. Nó **không chứng minh mọi tệp trong đó thực thi được**, cũng không phân biệt hết các nguyên nhân như quyền hạn, mount hoặc symlink hỏng. Cần xem tiếp quyền và lệnh thực tế khi chẩn đoán.

## 8. Đọc `PATH` trong Bash mà không làm mất mục rỗng

Muốn phát hiện mục rỗng đầu, giữa và cuối, **đừng viết parser chỉ tách theo dấu cách**. Các thư mục có thể chứa khoảng trắng; `PATH` dùng dấu `:` để phân cách trên Unix.

Một cách audit với Bash (không sửa biến) như sau:

```bash
# Duyệt từng thành phần PATH, giữ cả mục rỗng ở cuối
rest=$PATH
index=0

while :; do
  case "$rest" in
    *:*)
      entry=${rest%%:*}
      rest=${rest#*:}
      has_more=yes
      ;;
    *)
      entry=$rest
      has_more=no
      ;;
  esac

  index=$((index + 1))

  if [[ -z $entry ]]; then
    printf '[%02d] MỤC RỖNG: tìm trong thư mục hiện tại\n' "$index"
  elif [[ -d $entry ]]; then
    printf '[%02d] Có thư mục: %q\n' "$index" "$entry"
  else
    printf '[%02d] Thiếu/không truy cập được: %q\n' "$index" "$entry"
  fi

  [[ $has_more == yes ]] || break
done
```

Các điểm cần hiểu:

1. `${rest%%:*}` lấy phần trước dấu `:` đầu tiên; `${rest#*:}` bỏ phần đó và dấu phân cách.
2. Nếu chuỗi kết thúc bằng `:`, vòng lặp vẫn thực hiện lần nữa để ghi nhận **mục rỗng cuối**.
3. `[[ -d $entry ]]` kiểm tra thư mục; biểu thức kiểm tra trong `[[ ... ]]` không bị word splitting như lệnh thông thường.
4. `%q` của builtin `printf` trong Bash hiển thị đường dẫn theo dạng escape, giúp nhìn ra khoảng trắng/ký tự khó thấy.
5. Nếu `PATH` bị unset hoặc rỗng, script vẫn ghi nhận một thành phần rỗng; đây là một cách **biểu diễn để audit chuỗi**, còn hành vi thực tế cần xét shell và ngữ cảnh.

Mã trên dùng cú pháp **Bash**, không phải POSIX `sh` thuần túy. Chạy trong Bash khi muốn sử dụng `[[ ... ]]` và `%q`.

### 8.1. Dò mục trùng nguyên văn bằng Bash

Trong Bash, có thể dùng mảng để giữ nguyên cả những mục rỗng và dấu cách. Đoạn sau vừa tách chuỗi vừa ghi nhận những mục xuất hiện **lần thứ hai trở đi**:

```bash
entries=()
rest=$PATH

while :; do
  case "$rest" in
    *:*) entry=${rest%%:*}; rest=${rest#*:}; more=yes ;;
    *)   entry=$rest;      more=no ;;
  esac
  entries+=("$entry")
  [[ $more == yes ]] || break
done

for ((i = 0; i < ${#entries[@]}; i++)); do
  for ((j = 0; j < i; j++)); do
    if [[ ${entries[i]} == "${entries[j]}" ]]; then
      printf 'Mục %d trùng nguyên văn mục %d: %q\n' \
        "$((i + 1))" "$((j + 1))" "${entries[i]}"
      break
    fi
  done
done
```

Kết quả này chỉ xác nhận **trùng chuỗi**, không tự xem symlink, cách viết hoa/thường hay các đường dẫn tương đối dẫn đến cùng thư mục. Nó phù hợp để rà nhanh cấu hình trước khi xem các trường hợp phức tạp hơn.

### 8.2. Những phép kiểm tra Bash nên biết

```bash
# Xem PATH đang dùng mà không sửa giá trị
printf 'PATH=%s\n' "$PATH"

# Xem tất cả định nghĩa Bash nhận ra cho tên git
type -a git

# Xem loại lệnh Bash được ưu tiên (nếu có)
type -t git

# Tìm đường dẫn tệp thực thi bên ngoài theo PATH trong Bash
type -P git

# Tra cứu theo shell; có thể trả tên builtin/function/alias chứ không chỉ file
command -v git
```

`type -a`/`type -P` hữu ích khi nghi một phiên bản chương trình bị che khuất bởi phiên bản khác. `which git` không luôn phản ánh alias hoặc function của shell, vì `which` thường là chương trình riêng có quy tắc tra cứu khác.

Một số phiên Bash nhớ vị trí chương trình trong **bảng hash** để tăng tốc tìm kiếm. Có thể kiểm tra bằng `hash` hoặc làm mới bằng `hash -r` khi cần chẩn đoán thay đổi `PATH`/vị trí tệp. Trong Bash, việc gán lại `PATH` thường xóa bảng nhớ này; vì vậy đừng quy mọi lỗi tìm lệnh cho cache trước khi kiểm tra `PATH` và file thật.

## 9. PowerShell: kiểm tra PATH theo đúng nền tảng

PowerShell có thể chạy trên Windows, Linux hoặc macOS. Dấu phân cách đường dẫn nên lấy từ API nền tảng:

```powershell
[IO.Path]::PathSeparator
$env:PATH
```

Thông thường, kết quả là `;` trên Windows và `:` trên Unix. Dùng `Test-Path -LiteralPath` để kiểm tra **đường dẫn cụ thể**, tránh vô tình diễn giải ký tự wildcard.

### 9.1. Liệt kê mục rỗng, trùng và không còn tồn tại

Ví dụ sau chỉ đọc giá trị `PATH` của **tiến trình PowerShell hiện tại**:

```powershell
$rawPath = [Environment]::GetEnvironmentVariable('PATH', 'Process')
if ($null -eq $rawPath) { $rawPath = '' }

$separator = [IO.Path]::PathSeparator
$entries = $rawPath.Split(
    [char[]]@($separator),
    [StringSplitOptions]::None
)

$onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$comparer = if ($onWindows) {
    [StringComparer]::OrdinalIgnoreCase
} else {
    [StringComparer]::Ordinal
}
$seen = [System.Collections.Generic.HashSet[string]]::new($comparer)

$report = for ($index = 0; $index -lt $entries.Count; $index++) {
    $entry = $entries[$index]
    $isEmpty = $entry.Length -eq 0
    $isDuplicate = -not $seen.Add($entry)
    $exists = (-not $isEmpty) -and (Test-Path -LiteralPath $entry -PathType Container)

    [pscustomobject]@{
        Position  = $index + 1
        Directory = if ($isEmpty) { '<mục rỗng>' } else { $entry }
        Empty     = $isEmpty
        Duplicate = $isDuplicate
        Exists    = $exists
    }
}

$report | Format-Table -AutoSize
```

Ý nghĩa kết quả:

- `Empty=True`: thành phần không có nội dung, kể cả ở đầu hoặc cuối chuỗi.
- `Duplicate=True`: thành phần trùng chuỗi theo comparer được chọn; ví dụ dùng so sánh không phân biệt hoa/thường trên Windows và phân biệt trên Unix.
- `Exists=True`: đường dẫn được kiểm tra là thư mục ở ngữ cảnh hiện tại.

Đây là **báo cáo kiểm tra**, không phải thuật toán tự động sửa mọi môi trường. Windows có thể có filesystem case-sensitive ở một số thư mục; ngay cả comparer theo nền tảng cũng không chứng minh hai đường dẫn vật lý giống nhau. Các mục chứa biến chưa được mở rộng, đường dẫn tương đối hoặc liên kết tượng trưng cần xem xét riêng.

### 9.2. Một tên lệnh được PowerShell chọn như thế nào?

```powershell
# Xem mọi loại lệnh trùng tên, kể cả alias/function/cmdlet/application
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

# Chỉ xem chương trình ngoài mà PowerShell tìm thấy
Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# Trên Windows: where.exe tìm file, không thay cho Get-Command
where.exe git
```

`where.exe` là chương trình Windows; có thể không tồn tại trong PowerShell trên Unix. Trong PowerShell, gõ `where` thường là alias của `Where-Object`, không phải lệnh tìm executable. Hãy dùng `Get-Command` để đối chiếu **lệnh thực sự được shell phân giải**.

### 9.3. Thử `PATH` mới mà không sửa phiên PowerShell lâu dài

Nếu muốn thử thay đổi `PATH` trong **cùng tiến trình PowerShell**, cần lưu giá trị cũ và hoàn nguyên trong `finally`:

```powershell
$oldPath = $env:PATH
try {
    # Đây chỉ là ví dụ: trên Windows, đường dẫn này cần tồn tại.
    $env:PATH = 'C:\Windows\System32;C:\Windows'
    Get-Command -Name where.exe -ErrorAction SilentlyContinue
}
finally {
    $env:PATH = $oldPath
}
```

Ví dụ này dành cho Windows; nó làm thay đổi `PATH` **trong khoảng thực thi khối `try`**. Trong một pipeline tự động, phương án chặt chẽ hơn là tạo **tiến trình con có biến môi trường riêng** thay vì chỉnh môi trường của shell đang phục vụ những công việc khác.

Nếu cần truyền `PATH` ngắn cho một tiến trình PowerShell con, có thể cấu hình `System.Diagnostics.ProcessStartInfo` và môi trường con; bước này không thay đổi môi trường của cha. Không coi việc đổi `$env:PATH` là phép thay đổi profile vĩnh viễn.

## 10. CMD: đọc PATH và đối chiếu kết quả `where.exe`

Trong Command Prompt (CMD) trên Windows:

```bat
echo %PATH%
where.exe git
echo %PATHEXT%
```

`where.exe` cho biết tệp phù hợp mà tiện ích đó tìm thấy trên các đường dẫn áp dụng; **không liệt kê các lệnh nội bộ CMD** như `cd`, `dir` hay `set`. Nếu `where.exe git` cho nhiều kết quả, thứ tự và tên file giúp điều tra xung đột chương trình ngoài.

Trong file `.bat` hoặc `.cmd`, có thể tạm thay đổi biến rồi trả về trạng thái cũ bằng:

```bat
@echo off
setlocal
set "PATH=C:\Windows\System32;C:\Windows"

echo PATH đang thử: %PATH%
where.exe where.exe

endlocal
```

Đoạn này dành cho Windows có các thư mục thông thường; `setlocal` chỉ giới hạn thay đổi **trong phiên batch**, không tự động xóa mọi biến môi trường cũ.

Chú ý: CMD mở rộng `%PATH%` ở thời điểm phân tích lệnh. Trong các khối lệnh `(...)`, giá trị `%PATH%` có thể bị chụp **trước khi các lệnh bên trong chạy**; cơ chế này khác với việc `PATH` được hệ điều hành tra ở thời điểm khởi chạy chương trình. Khi cần xem biến cập nhật theo từng lượt trong khối, tìm hiểu `EnableDelayedExpansion` và `!PATH!`, nhưng cẩn thận với dữ liệu chứa dấu `!`.

## 11. Làm sạch PATH: sửa theo mục tiêu, giữ đúng thứ tự

Một quy trình an toàn gồm bốn giai đoạn:

1. **Quan sát:** ghi lại `PATH` hiện tại và nơi tên lệnh đang trỏ tới; đánh dấu mục rỗng, mục trùng, thư mục thiếu.
2. **Xác minh:** tìm nguồn thêm mục (cấu hình shell, profile, trình cài đặt, service hoặc CI); xác định mục có thể chỉ tạm thời chưa tồn tại.
3. **Thử trên phiên con hoặc trong khối có phục hồi:** lập danh sách thư mục được chọn; tránh mục rỗng, kiểm tra lệnh quan trọng.
4. **Chỉ cập nhật nguồn cấu hình sau khi thử nghiệm đạt:** giữ bản cấu hình trước để có thể hoàn nguyên và khởi tạo phiên mới để kiểm tra.

Khi loại mục trùng, nên **giữ mục xuất hiện sớm nhất** nếu hai mục được xác minh thật sự tương đương. Đừng tự sắp xếp các thư mục theo chữ cái; thứ tự là một phần của chính sách chọn chương trình.

### 11.1. Ví dụ Bash: xây PATH đã chọn cho duy nhất một lệnh

```bash
# Thử trong một subshell; không sửa PATH của Bash cha
(
  PATH='/usr/local/bin:/usr/bin:/bin'
  export PATH

  printf 'PATH thử nghiệm: %s\n' "$PATH"
  type -a git || printf 'Không tìm thấy git trong PATH thử nghiệm\n'
)
```

Các đường dẫn này là ví dụ Unix phổ biến, có thể khác trên máy của bạn. Đừng sao chép nguyên giá trị vào profile nếu các thư mục không phù hợp với công cụ đang dùng.

**Nếu cần loại đúng những mục rỗng**, hãy nhớ hai cấu hình khác nhau sau không tương đương:

```text
# Có mục rỗng ở đầu
:/usr/bin:/bin

# Không có mục rỗng
/usr/bin:/bin
```

Lệnh biến đổi mù quáng như `PATH="${PATH//::/:}"` có thể bỏ một số mục rỗng giữa chuỗi nhưng **không xử lý đầy đủ** mục rỗng đầu và cuối; đồng thời có thể bỏ qua vấn đề mục trùng hoặc thư mục không còn tồn tại. Hãy dựa vào kết quả audit từng thành phần và dùng danh sách thư mục có chủ đích.

### 11.2. Không tự động xóa những mục cần cho công cụ hệ thống

Một bản `PATH` quá ngắn có thể làm mất khả năng gọi `git`, `python`, trình biên dịch hoặc tiện ích hệ thống bằng tên. Windows thường cần các thư mục hệ thống để chạy tiện ích chuẩn; shell Unix có thể cần `/usr/bin` và `/bin` (tùy bố trí).

Đừng xóa mục `PATH` chỉ vì lệnh kiểm tra một lần trả về không tồn tại, nếu đó là mount có chủ đích được khởi tạo khi cần. Cũng đừng dựa vào một mẫu `PATH` “chuẩn” duy nhất cho tất cả Windows, macOS, Linux, WSL hoặc container.

## 12. Lỗi do nhiều phiên bản chương trình cùng tồn tại

Giả sử hai thư mục chứa cùng một chương trình:

```text
/opt/tool-v1/bin:/opt/tool-v2/bin:/usr/bin
```

Khi gọi `tool`, shell thường có xu hướng tìm bản ở `/opt/tool-v1/bin` trước, dù người dùng nghĩ mình đang dùng v2. **Đổi thứ tự** sẽ làm thay đổi hành vi; việc xóa một mục trùng nguyên văn của v1 chưa chắc giải quyết được nếu v1 vẫn đứng đầu danh sách.

Để chẩn đoán:

**Bash:**

```bash
type -a tool
type -P tool
```

**PowerShell:**

```powershell
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Sau khi biết bản nào đang được chọn, kiểm tra **phiên bản chính chương trình đó** theo cú pháp của nó (ví dụ `git --version`), rồi sửa nguồn cấu hình đúng chỗ. Lưu ý một công cụ quản lý phiên bản có thể dùng **shim** (tệp trung gian) trong `PATH`; khi ấy đường dẫn tìm được là shim, còn chương trình cuối cùng được chọn bởi logic khác.

## 13. PATH trong WSL, container và CI

Mỗi môi trường có thể có `PATH` khác nhau:

- **WSL:** Bash trong Linux nhìn `PATH` theo dạng dấu `:`; một số phiên WSL có thể nhận các mục đường dẫn Windows đã được chuyển đổi. Mục Windows không tồn tại hoặc mount không khả dụng sẽ không tự biến thành thư mục Linux hợp lệ.
- **Container:** `PATH` có thể được cấu hình trong image, Dockerfile, entrypoint hoặc runtime. Một thư mục `PATH` trên host không nhất thiết tồn tại trong container.
- **CI:** Runner, job và từng step có thể đặt `PATH` riêng. Công cụ cài ở step trước có thể yêu cầu export đường dẫn qua cơ chế của runner; không nên giả định mọi step thừa hưởng mọi thay đổi từ shell trước.
- **SSH:** Sau khi vào máy từ xa, profile/login shell và hệ điều hành máy từ xa quyết định `PATH` của phiên đó; không thể dùng `PATH` ở laptop để suy ra `PATH` trên server.

Lỗi `command not found` cần được chẩn đoán **tại chính nơi lệnh thất bại**, không chỉ ở terminal phát triển. Nếu có thể, in một báo cáo giới hạn gồm các mục `PATH` và kết quả tra lệnh cần thiết; tránh in toàn bộ môi trường của job vì có thể chứa giá trị nhạy cảm.

## 14. Bảng chẩn đoán nhanh

| Hiện tượng | Khả năng | Bước kiểm tra ưu tiên |
| --- | --- | --- |
| Lệnh chạy nhầm bản cũ | Thư mục cũ đứng trước thư mục mới trong `PATH` | `type -a`, `Get-Command -All`, đối chiếu phiên bản |
| `PATH` bắt đầu/kết thúc bằng dấu `:` trên Unix | Có mục rỗng, có thể tìm tại thư mục hiện tại | Audit thành phần, loại mục rỗng ngoài ý muốn |
| `PATH` có `::` trên Unix | Có mục rỗng ở giữa | Tách chính xác từng mục; không dùng tách theo dấu cách |
| `PATH` có `;;` trên Windows | Có mục rỗng giữa các dấu `;` | Dò theo dấu phân cách Windows; xem quy tắc tra lệnh của shell |
| Cùng thư mục xuất hiện nhiều lần | Profile, installer hoặc script thêm lặp | So lần xuất hiện đầu, tìm nguồn cấu hình |
| Có đường dẫn SDK đã gỡ cài đặt | Mục tồn tại trong cấu hình cũ nhưng thư mục không còn | Kiểm tra tệp/thư mục và mục đích của SDK |
| Lệnh chạy trong terminal nhưng không chạy trong CI | `PATH` của job khác hoặc bước cài đặt chưa cập nhật PATH | In `PATH`/tra lệnh ngay ở job lỗi |
| `where.exe` có kết quả nhưng PowerShell gọi khác | Alias, function, cmdlet hoặc quy tắc ưu tiên | Dùng `Get-Command -All` |
| `command -v` có kết quả nhưng không hiện đường dẫn tệp | Tên là builtin, function hoặc alias | Dùng `type -a` / `type -P` trong Bash |
| Thư mục có tồn tại nhưng vẫn không chạy được lệnh | Không có tệp phù hợp, quyền truy cập, tên viết sai hoặc thiếu phần mở rộng | Kiểm tra file thật, quyền, `PATHEXT`/shell |
| Sau khi đổi thư mục, cùng tên lệnh có thể được chọn khác | `PATH` chứa mục rỗng, `.`, hoặc đường dẫn tương đối | Xem các mục phụ thuộc working directory |

## 15. Bài tập có lời giải

### Bài 1 — Đếm mục rỗng trên Unix

Cho:

```text
PATH=:/usr/bin::/bin:
```

**Câu hỏi:** Có bao nhiêu mục, bao nhiêu mục rỗng và chúng ở vị trí nào?

**Đáp án:** Có **5 mục**: vị trí 1 rỗng, vị trí 2 là `/usr/bin`, vị trí 3 rỗng, vị trí 4 là `/bin`, vị trí 5 rỗng. Trên Bash/Unix, các mục rỗng này có thể đưa thư mục hiện tại vào đường tìm kiếm.

### Bài 2 — Phân biệt trùng và khác thứ tự

Cho:

```text
PATH=/opt/sdk/bin:/usr/bin:/opt/sdk/bin:/usr/local/bin
```

**Câu hỏi:** Nếu loại bỏ một mục trùng nguyên văn mà vẫn giữ ưu tiên ban đầu, PATH mới là gì?

**Đáp án:**

```text
/opt/sdk/bin:/usr/bin:/usr/local/bin
```

Giữ lần đầu của `/opt/sdk/bin`, bỏ lần xuất hiện thứ hai. Chưa thể kết luận `/opt/sdk/bin` có tồn tại hay còn phù hợp nếu chưa kiểm tra filesystem thực tế.

### Bài 3 — Mục không tồn tại có luôn phải xóa không?

`PATH` chứa `/mnt/company-tools/bin`, nhưng tại thời điểm kiểm tra `-d` trả về `false`.

**Câu hỏi:** Có nên tự động xóa mục này khỏi profile?

**Đáp án:** Không đủ cơ sở. Đây có thể là mount mạng chỉ xuất hiện khi kết nối VPN hoặc trong một công đoạn triển khai. Cần xác minh **nguồn và mục đích cấu hình**; nếu thư mục đã bị loại bỏ vĩnh viễn, mới sửa ở nguồn cấu hình thích hợp.

### Bài 4 — Vì sao `which` chưa đủ?

Trong Bash, người dùng có một function tên `git` gọi script wrapper, nhưng `which git` chỉ trả về `/usr/bin/git`.

**Câu hỏi:** Lệnh nào giúp biết `git` hiện đang gọi gì?

**Đáp án:** Chạy `type -a git` để liệt kê function cùng các định nghĩa/tệp ngoài được Bash nhận diện; dùng `type -t git` để biết loại ưu tiên. `which` dạng chương trình riêng không nhất thiết biết function của shell hiện tại.

### Bài 5 — Mục rỗng và thư mục hiện tại

Cho `PATH=':/usr/bin:/bin'` trên Bash Unix. Bạn chuyển từ thư mục project tin cậy sang thư mục tệp tải về.

**Câu hỏi:** Điều gì thay đổi dù bản thân giá trị `PATH` không đổi?

**Đáp án:** **Thư mục đang được coi là mục rỗng đầu tiên thay đổi cùng working directory**. Vì vậy, một chương trình trùng tên trong thư mục mới có thể được xét trước các thư mục hệ thống. Để giảm rủi ro, loại mục rỗng không mong muốn và dùng đường dẫn rõ ràng cho công cụ quan trọng.

### Bài 6 — Bash và PowerShell có dùng cùng dấu phân cách PATH không?

Trên một máy Windows đang chạy PowerShell và một phiên WSL Bash, người dùng muốn phân tách `PATH`.

**Câu hỏi:** Có nên lấy `-split ':'` áp dụng nguyên cho PowerShell Windows không?

**Đáp án:** Không. Windows dùng `;` làm dấu phân cách PATH trong môi trường tiến trình thông thường; WSL/Bash Linux thường dùng `:`. Trong PowerShell, dùng `[IO.Path]::PathSeparator` để chọn dấu phù hợp với nền tảng đang chạy.

### Bài 7 — Kiểm tra việc sửa cấu hình

Bạn loại các mục trùng nguyên văn và một mục rỗng khỏi bản `PATH` thử nghiệm. Sau đó `git --version` vẫn chạy được.

**Câu hỏi:** Đã đủ để khẳng định không có tác dụng phụ chưa?

**Đáp án:** Chưa. Cần kiểm tra **tập lệnh thực sự quan trọng** trong workflow, đường dẫn được chọn bằng `type`/`Get-Command`, các script gọi công cụ phụ và môi trường CI/production. Một lệnh hoạt động chưa chứng minh tất cả chương trình cần thiết vẫn được tìm thấy.

## 16. Ghi nhớ

- **Mục rỗng** có thể xuất hiện ở đầu, giữa hoặc cuối `PATH`; trên Bash/Unix, nó thường khiến **thư mục làm việc hiện tại** tham gia tra lệnh, nên cần loại bỏ khi không chủ ý.
- **Mục trùng** thường dư thừa; nếu muốn bỏ trùng, hãy giữ **thứ tự và lần xuất hiện đầu tiên**. So sánh chuỗi không đủ chứng minh hai đường dẫn tương đương vật lý.
- **Mục không tồn tại** có thể là cấu hình cũ hoặc mount tạm thời. Xác minh nguồn trước khi xóa lâu dài; phân biệt không tồn tại với không có quyền hoặc không chứa chương trình.
- **Bash, PowerShell và CMD có quy tắc tìm lệnh riêng**; `PATH` sử dụng `:` trên Unix, `;` trên Windows. Kiểm tra bằng `type -a`, `type -P`, `Get-Command -All` hoặc `where.exe` theo đúng shell.
- Khi sửa `PATH`, **thử trong môi trường con, kiểm tra chương trình được chọn, bảo toàn thứ tự cần thiết**, rồi mới thay nguồn cấu hình để script an toàn và dễ tái hiện.
