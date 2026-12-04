# Kiểm thử đường dẫn có khoảng trắng, ký tự đặc biệt hoặc Unicode

Một script xử lý tốt `report.txt` có thể thất bại khi gặp `Báo cáo quý 1.txt`, `-draft.txt`, `[final].txt` hoặc một tên tệp có dấu xuống dòng. Lỗi có thể nằm ở **shell parsing**, **tách đối số**, **wildcard**, **mã hóa ký tự**, **quy tắc hệ thống tệp**, **working directory** hoặc **chương trình đích**, chứ không nhất thiết ở bản thân tệp. Để tránh sửa sai tầng, chúng ta cần kiểm thử **đường dẫn thực tế được truyền và sử dụng**, không chỉ thử vài chuỗi trông “đặc biệt”.

Bài **“Kiểm thử đường dẫn có khoảng trắng, ký tự đặc biệt hoặc Unicode”** thuộc chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này đi sâu vào thiết kế **test cases có thể lặp lại, có điều kiện theo hệ điều hành và không phá dữ liệu thật**.

**Mục tiêu học tập:**

- Tách biệt **path string**, **shell token**, **process argument**, **filesystem path** và **file identity**.
- Lập ma trận kiểm thử cho whitespace, dấu nháy, wildcard, dấu gạch ngang đầu tên, Unicode, đường dẫn tương đối/tuyệt đối và dấu phân cách.
- Biết cách giữ nguyên tên tệp trong **Bash**, POSIX `sh`, **PowerShell** và những giới hạn của **CMD/batch**.
- Phân biệt shell command injection, option confusion, wildcard matching, path traversal và Unicode normalization.
- Tạo fixture trong **thư mục tạm sở hữu riêng**, tránh xóa/ghi vào project hoặc production.
- Kiểm tra chính xác **số đối số**, **giá trị từng argument**, **nội dung file**, **kích thước**, **exit code**, **stdout/stderr** và các trường hợp lỗi.
- Hiểu POSIX filename bytes và Windows Unicode pathname semantics, các ký tự bị cấm và khác biệt filesystem.
- Viết test Python dùng `pathlib`, `tempfile`, `unittest` và `subprocess` mà không ghép command string vào shell.
- Thiết lập kiểm thử đa nền tảng trong CI với điều kiện skip minh bạch, không tuyên bố hỗ trợ nếu chưa chạy trên nền tảng đó.
- Đọc kết quả lỗi để xác định ranh giới bị mất dữ liệu và lựa chọn cách sửa bền vững.

> **Phạm vi an toàn:** Bài không yêu cầu quyền Administrator/root, không sửa PATH hệ thống và không xóa dữ liệu ngoài thư mục tạm do chính phép thử tạo. Các ví dụ có thể cần điều chỉnh theo shell/runtime đang dùng; không mặc định mọi filename hợp lệ trên mọi hệ.

## 1. Đường dẫn đi qua những tầng nào?

Khi script nhận `"Dữ liệu quý 1/report final.csv"`, giá trị này có thể đi qua nhiều lớp trước khi một file thật được mở:

~~~text
Nguồn input (CLI, env, API, config, stdin)
                 |
                 v
         Parser của shell
         quoting / expansion
                 |
                 v
     Argument list của process
      số lượng và bytes/ký tự
                 |
                 v
        Parser của chương trình
       flags / positional paths
                 |
                 v
          Filesystem API
     path, cwd, encoding, links
                 |
                 v
     File/dir cụ thể trên ổ đĩa
~~~

**Điểm kiểm tra:** một chuỗi hiển thị đúng trên console chưa chứng minh các tầng sau nhận đúng.

### 1.1. Path string chưa phải một file

Chuỗi `./reports/a b.txt` là một giá trị. Nó được diễn giải theo working directory, dấu phân cách, hệ điều hành, mount/drive, symlink và quyền của process ở thời điểm truy cập.

### 1.2. Shell token không đồng nghĩa process argument

Trong Bash, `"$file"` có thể tạo một đối số nguyên vẹn; `$file` không quote có thể bị word splitting và pathname expansion. Trong PowerShell, native argument passing còn phụ thuộc phiên bản. Một string nhìn trên màn hình không thể hiện rõ số lượng argv.

### 1.3. Process argument không đồng nghĩa file được phép dùng

Tên `-report.txt` có thể là **một** argument nhưng CLI parser coi như flag. Path `../private.txt` vẫn là một argument song có thể trỏ ngoài thư mục cho phép. Quoting không thay option parsing, authorization hoặc filesystem containment.

### 1.4. Cùng chuỗi path, khác process có thể trỏ khác tệp

Nếu working directory khác, `./data/report.csv` có thể trỏ khác nơi. Container, WSL, Windows PowerShell, Bash trong VM và remote SSH shell còn có filesystem view riêng.

### 1.5. Test cần chỉ rõ tầng định xác minh

Một test “script chạy thành công” chưa đủ để biết path được truyền chính xác. Nên có test cho từng tầng: inspect argv, kiểm tra file bằng API, kiểm tra nội dung, exit status và kết quả nghiệp vụ.

## 2. Ma trận đường dẫn bắt buộc trong kiểm thử

Không có một tên tệp “khó” đại diện cho tất cả lỗi. Thiết kế ma trận theo các **lớp rủi ro độc lập**.

| Nhóm | Giá trị minh họa | Điều cần kiểm tra |
| --- | --- | --- |
| Không dấu cách | `report.txt` | Trường hợp nền |
| Dấu cách trong tên | `Q1 Report.txt` | Word splitting và quoting |
| Dấu cách trong thư mục cha | `My Workspace/report.txt` | Quote toàn bộ path, không chỉ basename |
| Nhiều khoảng trắng liên tục | `a  b.txt` | Giữ nguyên hai dấu cách |
| Dấu cách đầu/cuối tên | ` report .txt` | Không tự trim dữ liệu |
| Tab trong tên | `a<TAB>b.txt` | Splitting, log hiển thị; không hợp lệ trên Windows thông dụng |
| Newline trong tên | `a<LF>b.txt` | Không parse danh sách filenames theo dòng; Windows không hỗ trợ thông dụng |
| Nháy đơn | `O'Brien.txt` | Quote Bash source/các lớp parser |
| Nháy đôi | `a"b.txt` | Native argv/Windows quoting; Windows không cho ký tự nháy đôi trong filename |
| Ký tự shell | `a;b&c.txt` | Không parse data thành command source |
| Wildcard-looking | `[draft]*?.txt` | Phân biệt glob/pattern và literal path |
| Bắt đầu dấu trừ | `-draft.txt` | CLI option parsing |
| Unicode có dấu | `Báo cáo.txt` | UTF-8/Unicode, locale/console |
| Ký tự CJK | `資料/報告.txt` | Encoding và font hiển thị |
| Emoji | `📁 Tệp thử.txt` | Supplementary code point, Unicode APIs |
| Precomposed/decomposed | `é.txt` và `e◌́.txt` | Unicode normalization/collisions |
| Mixed case | `Report.txt` / `report.txt` | Case sensitivity/collisions |
| Path sâu | `a/b/c/.../report.txt` | Độ dài và path components |
| Root-relative | `./reports/report.txt` | CWD và relative resolution |
| Parent traversal | `../reports/report.txt` | Path containment và quyền |
| Trailing separator | `reports/` | Directory vs file |
| Missing | `reports/missing.txt` | Lỗi ENOENT/FileNotFoundError |
| Không đủ quyền | Path bị ACL chặn | EACCES/permission; lab không tự chmod rộng |
| Symlink/reparse point | Link trỏ tệp khác | Real path, race, file identity |
| Windows drive/UNC | `C:\Work\file.txt` / `\\server\share\file.txt` | Drive/mount/network policy |

`<TAB>`, `<LF>` ở bảng là ký hiệu **mô tả**, không phải ký tự tab/newline literal trong chính bảng. Không cố tạo mọi trường hợp trên Windows: một số ký tự bị hệ thống tệp hoặc Win32 API cấm.

### 2.1. Phân nhóm theo kỳ vọng

Mỗi trường hợp nên thuộc một trong ba nhóm:

1. **Hợp lệ và phải xử lý nguyên vẹn** trên nền tảng hỗ trợ.
2. **Không được hỗ trợ trên nền tảng cụ thể** và phải được skip có lý do hoặc trả lỗi rõ.
3. **Không hợp lệ theo hợp đồng nghiệp vụ** (ví dụ tên bắt đầu `-` nếu ứng dụng quy định cấm) và phải bị từ chối nhất quán.

### 2.2. Đừng gọi “skip” là “pass”

Nếu test bị skip vì Windows cấm dấu `"` trong tên file, báo cáo phải nêu lý do **platform limitation**. Không đếm test đó là bằng chứng ứng dụng xử lý được tên tương ứng trên Windows.

### 2.3. Dùng dữ liệu có ký tự ngoài ASCII thật

Chỉ viết `"unicode_test"` không kiểm tra Unicode. Cần ký tự có dấu hoặc đa ngữ thực như `Đường dẫn Việt.txt` và `報告書.txt` trong các fixture nền tảng cho phép.

## 3. Windows và POSIX có miền filename khác nhau

Hai giá trị là đường dẫn hợp lệ ở một hệ có thể là bất hợp lệ ở hệ khác.

### 3.1. POSIX/Linux thông dụng

Trên nhiều filesystem Unix/Linux, mỗi **thành phần filename** là chuỗi byte không chứa NUL (`\0`) và dấu gạch chéo `/`. Vì vậy dấu nháy, dấu `*`, dấu `?`, colon, dấu xuống dòng hoặc backslash có thể xuất hiện dưới dạng ký tự trong tên; nhưng locale, filesystem và API của chương trình còn ảnh hưởng việc biểu diễn.

### 3.2. Windows pathname thông dụng

Windows qua các API Win32 thông thường có những quy tắc khác, bao gồm ý nghĩa riêng của `\` và dấu `:`, không chấp nhận một số ký tự như `< > : " / \ | ? *` trong tên thành phần; ký tự điều khiển và tên thiết bị như `CON`, `NUL`, `AUX`, `PRN`, `COM1` hay `LPT1` có quy tắc đặc biệt.

### 3.3. Quy tắc filesystem không chỉ phụ thuộc OS

NTFS có thể nhạy/không nhạy chữ hoa theo cấu hình directory/subsystem. macOS filesystem có behavior normalization/case sensitivity theo volume. Network shares/WSL/container mounts thêm một lớp. Đừng khẳng định “Windows luôn case-insensitive” hay “mọi macOS filesystem luôn normalize giống nhau”.

### 3.4. Separator chỉ là một phần của path syntax

Bash trên Linux dùng `/` để chia path components. Windows hỗ trợ backslash trong nhiều API và có drive/UNC syntax; một file có dấu backslash literal trên POSIX có thể không được biểu diễn cùng cách trên Windows. Không xây path đa nền tảng chỉ bằng nối separator thủ công; dùng filesystem API phù hợp.

### 3.5. Ký tự hợp lệ không đồng nghĩa file chắc tạo được

Vẫn có limits về độ dài một component, tổng path, filesystem encoding, permission, mount flags, quota và reserved device names. Phép thử nên bắt lỗi thật và báo **không hỗ trợ**, thay vì ném qua cho parser tiếp theo rồi mất dữ liệu im lặng.

## 4. Thiết kế fixture an toàn trước khi viết test

Một fixture là tập đường dẫn, nội dung tệp và kết quả dự kiến để test có thể lặp lại.

### 4.1. Chỉ thao tác trong sandbox do test sở hữu

Dùng thư mục tạm được tạo riêng cho **mỗi lần chạy**; không tạo test file trong `/etc`, thư mục user thật, repository production, system PATH hoặc shared mount. Với Python, `tempfile.TemporaryDirectory()` cung cấp cách tạo và dọn dẹp thư mục tạm đã tạo.

### 4.2. Mỗi trường hợp cần oracle rõ ràng

Test không chỉ cần “chạy không lỗi” mà phải xác minh:

- Đúng **path** đã mở hoặc đúng file ID trong sandbox.
- Nội dung đọc lại đúng **byte/text** đã ghi.
- Cả **số lượng argument** lẫn từng argument không bị tách/mất ký tự.
- Exit status phù hợp, stdout/stderr không xen lẫn dữ liệu.
- Không có file ngoài sandbox bị sửa, không mở file sai do glob hoặc traversal.

### 4.3. Không sử dụng dữ liệu thật để tạo trường hợp lỗi

Nếu muốn test “permission denied”, thay vì đổi ACL trên project user hoặc `chmod 000` một thư mục quan trọng, dùng **mock/stub** filesystem API trong unit test, hoặc một sandbox được phép thay permission với cleanup có kiểm soát. Trên tài khoản root hoặc Windows administrator, kết quả permissions có thể khác dự đoán.

### 4.4. Đặt tên test có thể mô tả tình huống

Ví dụ `test_whitespace_preserves_single_argument`, `test_leading_dash_is_positional`, `test_unicode_nfc_roundtrip`, `test_newline_filename_posix_only`, `test_windows_reserved_name_rejected`. Khi lỗi, người vận hành biết **thuộc tính nào** chưa được hỗ trợ.

### 4.5. Dùng nội dung phân biệt được hai file

Nếu nhiều tệp đều có text `hello`, chương trình có thể mở nhầm mà test vẫn pass. Ghi nội dung riêng có **case ID** và kiểm tra lại, ví dụ `id=space-file`, `id=unicode-nfc`; hạn chế dữ liệu nhỏ và không nhạy cảm.

### 4.6. Không tự khẳng định tất cả case hợp lệ

Test tạo file `a:b.txt` hợp lệ trên nhiều POSIX filesystems nhưng không hợp lệ theo Windows pathname thông dụng. Trước tiên kiểm tra hỗ trợ platform, ghi rõ skip hoặc expected failure. Không thay đổi input để “cho test pass” mà quên mất mục tiêu ban đầu.

### 4.7. Cleanup phải có phạm vi chắc chắn

Test harness nên giữ handle/thư mục tạm do chính nó tạo và dọn khi kết thúc, cả khi assertion thất bại. Không lấy user-provided path, nối với biến rỗng rồi chạy `rm -rf`/`Remove-Item -Recurse`. Khi test lỗi trong cleanup, ghi nhận thay vì bỏ qua mọi lỗi một cách im lặng.

## 5. Bash: giữ nguyên một đường dẫn trong một shell word

Trong Bash, `"$path"` thường là hình thức dùng với đường dẫn dữ liệu, giữ parameter expansion thành một argument và tránh word splitting/pathname expansion.

### 5.1. Lỗi kinh điển: mở rộng biến không quote

~~~bash
file='Báo cáo quý 1.csv'

# Sai nếu muốn truyền MỘT path:
# mytool --input $file

# Giữ thành một argument:
# mytool --input "$file"
~~~

Trong trường hợp đầu, shell có thể tách thành nhiều arguments. Trong trường hợp sau, dấu cách nằm trong một argument. Các dòng gọi `mytool` được comment để tránh chạy executable không xác minh.

### 5.2. Quote cả đường dẫn thư mục cha

~~~bash
root='/tmp/My Workspace'
name='Kết quả 1.txt'
file="$root/$name"

printf 'Path: %s\n' "$file"
~~~

Nếu chỉ quote `"$name"` nhưng viết `$root/"$name"`, expansion của `root` vẫn có thể bị splitting. Hãy tạo **giá trị path hoàn chỉnh** rồi quote nơi dùng.

### 5.3. Dấu nháy là cú pháp của shell, không phải ký tự phải thêm vào giá trị

~~~bash
file='Quarter One.txt'

# Đúng:
printf '%s\n' "$file"

# Không nên:
bad='"Quarter One.txt"'
printf '%s\n' "$bad"
~~~

Giá trị `bad` thực chứa các dấu `"`, chúng không được shell dùng như quotes lần nữa. Không bọc quote literal quanh dữ liệu để cố sửa việc tách đối số.

### 5.4. Phân biệt literal shell syntax và dữ liệu trong biến

~~~bash
file='report; $(date) *.txt'
printf '%s\n' "$file"
~~~

Bash **không chạy** `date` từ text trong biến khi expansion bình thường; dấu `;` không tự bị parse lại thành command separator. Lỗi chính khi quên quote là splitting/globbing; **injection thực thi command** có thể xảy ra nếu dùng `eval` hoặc xây source cho `bash -c`.

### 5.5. Tên tệp có dấu gạch ngang đầu tên

~~~bash
file='-draft.txt'

# Nhiều tiện ích nhận -- để kết thúc options:
# cat -- "$file"

# Khi dùng relative path bên trong cwd, có thể sử dụng:
# cat -- "./$file"
~~~

`"$file"` giữ một argument nhưng không tự ngăn parser của `cat` coi `-draft.txt` là option. `--` phụ thuộc chương trình đích; không phải mọi CLI đều hỗ trợ.

### 5.6. Path tuyệt đối và tương đối

~~~bash
file='./reports/Báo cáo 2026.txt'
printf '%s\n' "$file"
~~~

Giữ nguyên chuỗi chưa đảm bảo cwd đúng. Với script dùng trong CI hoặc được gọi từ nơi khác, xác định root theo project/launcher, không mặc định cwd trùng thư mục chứa script.

### 5.7. Dấu nháy đơn trong basename

~~~bash
file="O'Brien.txt"
printf '%s\n' "$file"
~~~

Biến được chứa trong double quotes ở bước dùng. Dấu nháy đơn nằm **trong dữ liệu** không tự trở thành shell quote delimiter; không cần bỏ dấu nháy trong tên file hợp lệ.

### 5.8. Kiểm tra số argument, không chỉ in command line

~~~bash
path='Folder One/A B.txt'

printf 'argv count=%d\n' "$#"
# Trong wrapper thực tế:
# trusted-inspector "$path"
~~~

`$#` trong ví dụ là số positional arguments của **shell/script hiện tại**, không phải tự động là số arguments của lời gọi `trusted-inspector`. Để chứng minh điều sau, cần tool inspector đọc `argv` hoặc một API kiểm thử thích hợp.

## 6. Bash arrays, glob và đường dẫn chứa ký tự đặc biệt

### 6.1. Array lưu nhiều path tách biệt

~~~bash
files=(
  'Report One.txt'
  'Báo cáo quý 2.txt'
  'O'\''Brien.txt'
  '-final.txt'
)

printf 'Count=%d\n' "${#files[@]}"
printf 'File: %s\n' "${files[@]}"
~~~

`"${files[@]}"` tạo một argument mỗi element; `${#files[@]}` là số element. Tên chứa apostrophe trong single-quoted Bash source cần biểu diễn chính xác, nhưng **một khi giá trị đã nằm trong biến**, không phải escape lại apostrophe để in/truyền qua `"$var"`.

### 6.2. Glob expansion là một thao tác chủ động

~~~bash
# Pattern trong source, chủ động mở rộng nếu có file khớp:
# for f in ./*.txt; do
#   ...
# done

# Path literal do người dùng cung cấp:
name='[draft]*?.txt'
printf '%s\n' "$name"
~~~

Nếu tên tệp thực chứa `[`, `*` và `?`, muốn mở đúng literal path thì quote. Nếu muốn glob, **khai báo tính năng glob rõ**, kiểm soát directory và trường hợp không khớp.

### 6.3. Globbing có hành vi khác khi không có match

Bash mặc định có thể giữ nguyên wildcard pattern khi không tìm được match; `nullglob` có thể cho mảng rỗng, `failglob` có thể gây lỗi. Script kiểm thử phải xác định shell options và ý nghĩa của “không thấy file”, không coi việc nhận được chuỗi `*.txt` là một file thật.

### 6.4. Tên bắt đầu dấu trừ trong vòng lặp

~~~bash
for f in '-start.txt' 'Báo cáo.txt'; do
    printf 'Path: %s\n' "$f"
done
~~~

Khi chuyển `"$f"` sang CLI có options, dùng `--` nếu được hỗ trợ, hoặc đường dẫn prefixed `./` phù hợp. Đừng tin rằng quote đã vô hiệu hóa option parsing của executable.

### 6.5. Không dùng eval để xử lý tên file khó

~~~bash
# KHÔNG dùng command string từ đường dẫn không tin cậy:
# eval "mytool --input $file"
~~~

`eval` yêu cầu Bash parse lại text như source code. Vấn đề whitespace cần được giải quyết bằng **quoted arguments/arrays**, không bằng thêm một parser.

### 6.6. Wildcard do người dùng nhập không tự là một glob pattern

~~~bash
user_filename='*.csv'

# Đọc một file tên literal "*.csv" nếu filesystem hỗ trợ:
# mytool --input "$user_filename"
~~~

Một application có thể **chủ động** hỗ trợ pattern search, nhưng phải phân biệt input type `FilePath` và `GlobPattern` trong API/schema; đừng đổi chức năng âm thầm do shell expansion.

### 6.7. Kết luận của test phải gồm nguyên vẹn argv

Nếu input là `-final.txt`, test phải xác nhận nó đến tool như **positional filename**, không phải flag. Một test chỉ kiểm tra exit 0 có thể bỏ sót việc tool đọc một file khác. Dùng inspector hoặc output oracle rõ.

## 7. Filename có newline, tab: không chia danh sách theo dòng

Trên nhiều POSIX filesystems, tab/newline là ký tự hợp lệ trong tên file, dù chúng khó nhìn và không được Windows pathname APIs thông dụng chấp nhận. Đây là phép thử tốt để phát hiện code **nhầm delimiter dữ liệu với delimiter bản ghi**.

### 7.1. Vì sao parse output của ls dễ làm sai tên file?

~~~bash
# Anti-pattern; KHÔNG dùng để xử lý danh sách tên tệp:
# for f in $(ls); do
#     mytool "$f"
# done
~~~

Command substitution thường loại trailing newlines và shell tiếp tục word splitting/globbing. Filename có space/tab/newline có thể bị cắt thành nhiều phần, khiến script xử lý sai file.

### 7.2. NUL là delimiter không mơ hồ cho POSIX filenames

Một component tên file POSIX không được chứa NUL, nên có thể sử dụng NUL để phân cách filenames. Một số công cụ hỗ trợ `find -print0` và `xargs -0` để giữ ranh giới byte-string.

### 7.3. Bash read có thể bảo toàn newline trong dữ liệu

~~~bash
# Chỉ in dữ liệu cố định, không đọc/xóa file.
while IFS= read -r -d '' file; do
    printf 'Length=%d\n' "${#file}"
    printf 'Escaped: %q\n' "$file"
done < <(printf '%s\0' 'a b.txt' $'line1\nline2.txt' '-draft.txt')
~~~

`IFS=` không trim whitespace, `read -r` giữ backslash và `-d ''` chọn NUL delimiter trong Bash. `%q` là định dạng Bash để hiển thị một representation có escape; **không dùng output này làm source cho eval**.

### 7.4. `-print0` và `-0` không phải POSIX portable tuyệt đối

~~~bash
# Mẫu trên môi trường có hỗ trợ, $root là sandbox đã xác minh:
# find "$root" -type f -print0 |
#   while IFS= read -r -d '' file; do
#       printf 'File: %q\n' "$file"
#   done
~~~

Xác minh hỗ trợ của `find`/Bash theo OS; nếu dùng plain POSIX `sh`, chọn filesystem API từ một ngôn ngữ lập trình để tránh mất newline boundaries.

### 7.5. Embedded NUL là trường hợp phải từ chối

Nếu input cố tạo filename chứa NUL, POSIX/Windows pathname API không nhận. Test đúng là assert lỗi rõ ràng, **không có file nào được tạo**; không đánh dấu đây là một filename hợp lệ cần hỗ trợ.

### 7.6. Không gom file list vào một string newline-delimited

`files=$(find ... )` không thể mang đủ ranh giới các tên file có newline. Dùng arrays, NUL streams hoặc APIs như `Path.iterdir`/`os.scandir` trả path objects.

### 7.7. Logging cũng cần escape

In thô filename có newline sẽ tạo nhiều dòng log. Dùng JSON serialization, `printf %q` trong Bash hoặc một encoding/repr được định nghĩa rõ để xem đúng tên khi điều tra.

## 8. Bash test: thay đổi một yếu tố mỗi lần

Để phân biệt lỗi shell parser với filesystem, nên bắt đầu bằng **chỉ in đối số**, sau đó mới tạo file sandbox và mở bằng API.

### 8.1. Ma trận một biến chứa nhiều ký tự

~~~bash
a='Q1 Report.txt'
b="O'Brien.txt"
c='[draft]*?.txt'
d='-draft.txt'
e='Báo cáo quý 1.txt'

printf 'A=%s\nB=%s\nC=%s\nD=%s\nE=%s\n' "$a" "$b" "$c" "$d" "$e"
~~~

Đoạn code chỉ in strings, không mở file. Nếu muốn chứng minh số lượng arguments ở process khác, dùng inspector thật đọc argv.

### 8.2. Giữ nguyên positional arguments trong wrapper

~~~bash
#!/usr/bin/env bash

# Nếu có inspector đáng tin được tạo trong sandbox:
# python3 ./inspect_argv.py "$@"
~~~

`"$@"` chuyển mỗi positional argument sang child như một argument riêng, kể cả chuỗi rỗng. Không ghép args thành một command string.

### 8.3. Executable path chứa dấu cách

~~~bash
# Khi executable có thật và đã được xác minh:
# "/opt/Approved Tools/report-cli" --version
~~~

Dấu nháy phải bao trùm toàn bộ executable path trong **source shell**. Không đặt dấu nháy literal vào một string variable rồi mong shell phân tích lại.

### 8.4. Sử dụng Bash array cho arguments

~~~bash
tool='/opt/Approved Tools/report-cli'
args=(--format json --input 'Báo cáo quý 1.csv')

# Không thực thi trong lab nếu binary không có thật:
# "$tool" "${args[@]}"
~~~

`"$tool"` chọn một executable path; `"${args[@]}"` giữ từng argument. Không cần và không nên dùng `eval`.

### 8.5. Exit status của chương trình phải được kiểm tra

~~~bash
# Demo chỉ dùng shell builtin, không thay file:
false
rc=$?
printf 'Exit status=%d\n' "$rc"
~~~

`$?` thay đổi sau mỗi command. Test đọc path có thể truyền đúng argv nhưng tool trả lỗi file không tồn tại; phải fail khi status khác hợp đồng.

### 8.6. Pipeline có thể che producer failure

~~~bash
# Demo không tác động file:
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

Trong Bash, chụp `PIPESTATUS` ngay sau pipeline. `set -o pipefail` thay cách tính status tổng; không là tính năng bắt buộc của POSIX `sh`.

### 8.7. Ghi case ID cùng thuộc tính cần so sánh

Bản ghi tốt có `case=unicode-nfc`, expected/actual argv count, tên file được JSON-escape, nội dung đọc lại, exit status và platform. Một dòng `FAIL: not found` chưa cho biết lỗi do PATH, quote hay cwd.

## 9. POSIX sh: giữ phạm vi portable rõ ràng

Một script `#!/bin/sh` không mặc định có Bash arrays, `[[...]]`, `read -d`, `printf %q` hoặc process substitution. Test phải khớp interpreter thực thi.

### 9.1. Quoting vẫn là quy tắc nền

~~~sh
#!/bin/sh
path='Dữ liệu 2026/report one.txt'
printf '%s\n' "$path"
~~~

`"$path"` giúp giữ một shell word với parameter expansion; không phụ thuộc Bash arrays.

### 9.2. `"$@"` là công cụ portable cho positional parameters

~~~sh
#!/bin/sh
# Giữ nguyên positional arguments khi gọi inspector có thật:
# exec /path/to/inspector "$@"
~~~

Dùng `"$@"` cho command wrapper, không dùng `"$*"` nếu cần tách các arguments.

### 9.3. `set --` tạo các arguments thử nghiệm

~~~sh
set -- 'Report One.txt' 'Báo cáo.txt' '-draft.txt' ''
printf 'Count=%s\n' "$#"
printf 'Argument=%s\n' "$@"
~~~

`$#` là 4. Một phần tử rỗng không đồng nghĩa missing argument; chương trình đích có thể phân biệt hai trạng thái.

### 9.4. Không dùng echo để kiểm tra path với backslash hay `-n`

`echo` có hành vi khác nhau với `-n` và backslash escapes. Dùng `printf '%s\n' "$value"` với format cố định, hoặc JSON serialization khi cần xem chính xác Unicode/newline.

### 9.5. Plain sh read thường phân tách theo dòng

Một POSIX `read` loop không phù hợp nếu filename có newline. Khi yêu cầu byte-arbitrary POSIX filenames, dùng tool có NUL support hoặc filesystem APIs của Python/Go/Java, thay vì cố xử lý tất cả với line-based text.

### 9.6. Command substitution không bảo toàn arbitrary filename list

~~~sh
# Không nên dùng làm danh sách file có delimiter chính xác:
# paths=$(find . -type f)
~~~

Command substitution và word splitting không duy trì ranh giới filename tùy ý. Với automation, chọn interface cấu trúc; đừng parse `ls` output.

## 10. PowerShell: `-LiteralPath` khác `-Path`

Trong PowerShell, nhiều cmdlets xử lý `-Path` như **wildcard pattern**. Nếu input là path cụ thể có `[`, `]`, `*` hoặc `?`, dùng `-LiteralPath` khi cmdlet hỗ trợ.

### 10.1. Tên file có dấu ngoặc vuông

~~~powershell
$path = '.\reports\[draft].txt'

# Có thể hiểu [draft] như wildcard:
# Get-Item -Path $path

# Giữ literal filename nếu file có thật và được phép xem:
# Get-Item -LiteralPath $path
~~~

`-LiteralPath` tránh wildcard matching ở parameter tương ứng, nhưng không tự đảm bảo file thuộc đúng workspace hoặc quyền của process hợp lệ.

### 10.2. Path là dữ liệu, không cần PowerShell eval

~~~powershell
$path = '.\Báo cáo quý 1.txt'
Write-Output $path
~~~

Lệnh này chỉ in string. Không dùng `Invoke-Expression` để “xử lý đường dẫn có dấu cách”: nó parse input thành PowerShell source.

### 10.3. Single quotes và double quotes

~~~powershell
$single = 'a $(Get-Date) b'
$double = "a $(Get-Date -Format yyyy-MM-dd) b"

Write-Output $single
Write-Output $double
~~~

`$single` chứa literal text; `$double` thực thi subexpression vì cú pháp nằm trong source. Một giá trị chứa `$(...)` được truyền như dữ liệu không tự thực thi code.

### 10.4. Các cmdlet có LiteralPath

Các cmdlet như `Get-Item`, `Test-Path`, `Get-Content`, `Set-Content` thường có `-LiteralPath`; xác minh help của đúng phiên bản. Không mặc định mọi PowerShell command đều có option đó.

### 10.5. LiteralPath không thay authorization

~~~powershell
# Chỉ dùng với path trong sandbox đã được phép:
# Get-Content -LiteralPath $path -Raw -Encoding UTF8
~~~

Path vẫn có thể trỏ qua symlink/reparse point ra ngoài root. Kiểm tra containment/permission ở filesystem layer.

### 10.6. Dùng nội dung file khác nhau để bắt lỗi glob

Nếu test muốn mở `report[1].txt`, mà `-Path` lại vô tình chọn `report1.txt`, test chỉ kiểm tra status sẽ có false positive. Ghi mỗi file nội dung riêng và assert đúng **file identity và content**.

### 10.7. Join-Path chỉ giúp nối path đúng cú pháp

~~~powershell
$root = 'C:\Lab Space'
$name = 'Báo cáo 2026.txt'
$full = Join-Path -Path $root -ChildPath $name
Write-Output $full
~~~

`Join-Path` hỗ trợ provider/path syntax, nhưng không tự ngăn `..` hoặc kiểm tra path nằm trong trusted root.

## 11. PowerShell: truyền path tới executable native

Cmdlets PowerShell và executable native có argument binding khác nhau. Khi test path có dấu cách, quotes hoặc chuỗi rỗng, nên kiểm tra **argument mà process đích thực nhận**.

### 11.1. Call operator và executable path có dấu cách

~~~powershell
$exe = 'C:\Approved Tools\report.exe'
$path = 'Q1 Report.csv'

# Chỉ gọi khi executable thực sự có và đã được xác minh:
# & $exe --input $path
~~~

`&` cho phép executable path được chứa trong biến. Nó không parse một string nhiều commands như `Invoke-Expression`, nhưng vẫn phải kiểm tra executable identity và CLI options.

### 11.2. Array arguments

~~~powershell
$values = @(
    'Report One.txt',
    'Báo cáo quý 1.txt',
    'a; b.txt',
    '-draft.txt'
)

# Chỉ khi có inspector đáng tin:
# & $exe @values
~~~

PowerShell hiện đại hỗ trợ argument arrays, nhưng native passing với empty strings/embedded quotes còn phụ thuộc phiên bản và executable đích.

### 11.3. `$PSNativeCommandArgumentPassing`

PowerShell 7.3+ có các chế độ truyền native arguments như `Standard`, `Windows` và `Legacy` (khi hỗ trợ). Với batch/cmd files, behavior có thể khác native exe và khác Windows PowerShell 5.1.

### 11.4. `Start-Process -ArgumentList` không bảo toàn tuyệt đối boundaries

~~~powershell
# Minh họa interface, không chạy:
# Start-Process -FilePath $exe -ArgumentList @('--input','Q1 Report.csv')
~~~

Không giả định mảng ở `-ArgumentList` luôn giữ một element thành một argv string độc lập; cách tạo Windows command line cần được xác minh bằng argv inspector.

### 11.5. `ProcessStartInfo.ArgumentList` trên .NET hiện đại

~~~powershell
# Chỉ khởi tạo object, không Start process.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Approved Tools\report.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Q1 Report.csv')
$psi.ArgumentList.Add('')
~~~

`ArgumentList` mô tả từng argument và để runtime xử lý escaping. API này không luôn sẵn có trên Windows PowerShell 5.1/.NET Framework; không dùng đồng thời `Arguments` string và `ArgumentList`.

### 11.6. Stop parsing token không là công cụ bảo mật chung

`--%` trên Windows có behavior riêng cho native command. Nó không phải quoting portable hay “lá chắn injection”, đặc biệt khi script được dùng trên PowerShell ở Linux/macOS.

### 11.7. Kiểm tra mã native command

~~~powershell
# Sau khi chạy một tool đã được phép:
# & $exe --input $path
# $rc = $LASTEXITCODE
~~~

`$LASTEXITCODE` là numeric exit code native command gần nhất đã cập nhật, trong khi `$?` là boolean. Một phép thử phải xác nhận cả status và output/file mong đợi.

## 12. CMD/batch: kiểm thử riêng parser của Windows

CMD có `%VAR%`, `!VAR!`, `^`, `&`, `|`, `>`, quotes và `CALL` với semantics khác Bash/PowerShell. Không áp hàm escape Bash cho dữ liệu qua `cmd /c`.

### 12.1. Path executable có dấu cách

~~~bat
@echo off
rem Minh họa; chỉ dùng với executable đã xác minh:
rem "C:\Approved Tools\report.exe" "Q1 Report.csv"
~~~

Dấu nháy ảnh hưởng grouping của CMD nhưng không bảo đảm mọi ký tự như `%`, `!` hoặc dấu nháy đôi trong dữ liệu được bảo toàn. Windows native exe tự parse command line theo runtime của nó.

### 12.2. Không ghép input thành command source

~~~bat
@echo off
rem Tránh dựng chuỗi như:
rem cmd /c "<program> <untrusted-filename>"
~~~

Nếu input được chèn vào CMD source, `&` hoặc `|` có thể trở thành syntax. Không cần chạy payload có tác động để chứng minh: dùng test argv-inspector an toàn.

### 12.3. Percent expansion trong block

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "P=First"
rem %P% trong block (...) thường được expand lúc parse block.
endlocal
~~~

`CALL` và delayed expansion có thể thêm bước diễn giải khác; không đánh đồng với việc một biến CMD bất kỳ tự trở thành command separator.

### 12.4. Delayed expansion với dấu chấm than

Với `EnableDelayedExpansion`, tên file chứa `!` có thể bị biến đổi khi đi qua batch source. `a!b.txt` là case đáng test trên Windows (tên thường hợp lệ), với phân biệt `DisableDelayedExpansion` và đường xử lý cụ thể.

### 12.5. Batch không giống executable .exe

`.bat` và `.cmd` được CMD diễn giải; một process launcher gọi file batch cũng có thể chịu CMD parsing. `shell=False` với `.cmd` không tạo bảo đảm y hệt native executable.

### 12.6. CMD echo không phải argument inspector

`echo` khó chứng minh trailing spaces/quotes/control characters hoặc ranh giới argv. Dùng native inspector có thể xuất JSON, rồi kiểm tra số arguments và từng giá trị.

### 12.7. Mã thoát và expansion

~~~bat
@echo off
setlocal DisableDelayedExpansion
rem Sau khi chạy tool, ghi nhận mã kết thúc ngay:
rem if errorlevel 1 echo Tool returned nonzero
endlocal
~~~

Trong CMD, `if errorlevel N` nghĩa là `>= N`; `%ERRORLEVEL%` có semantics đặc biệt trong block/biến environment. Cần tách tool failure với lỗi parse batch.

### 12.8. Windows Shell launch khác command lookup

File associations, Windows App Execution Aliases, ShellExecute và shortcuts có quy tắc riêng. Kết quả test gọi exe bằng absolute path không tự đại diện cho hành vi double-click file từ Explorer.

## 13. Thế nào là “ký tự đặc biệt” trong mỗi tầng?

Một ký tự không tự nguy hiểm; ý nghĩa phụ thuộc **parser nào đọc nó**.

| Ký tự / dạng | Bash | PowerShell | CMD | Filesystem |
| --- | --- | --- | --- | --- |
| Space | Word splitting nếu expansion không quote | Tokenization trong source/native passing | Grouping/quotes | Có thể hợp lệ trong tên |
| `*`, `?` | Globbing khi unquoted | Wildcards của nhiều cmdlets | File matching tùy command | Windows filename thường cấm literal |
| `[abc]` | Globbing character class | Wildcard pattern | Tùy command | Literal tên có thể hợp lệ |
| `'` | Single quote syntax | Single quote syntax | Thường literal | POSIX/Windows tên file thường cho phép |
| `"` | Double quote syntax | Double quote syntax | Quote/grouping | Windows thường cấm trong filename |
| `;` | Command separator trong source | Statement separator trong source | Thường không là separator chính | POSIX/Windows tên thường cho phép |
| `&` | Background/control trong source | Call operator ở vị trí cú pháp | Command separator trong source | Windows tên thường cho phép |
| `|` | Pipeline syntax | Pipeline syntax | Pipeline syntax | Windows thường cấm literal |
| `$` | Expansion syntax | Variable syntax | Thường literal | Có thể là ký tự dữ liệu |
| `%` | Thường literal | Thường literal | Percent expansion syntax | Có thể là ký tự dữ liệu |
| `!` | History expansion có điều kiện trong Bash tương tác | Thường literal | Delayed expansion syntax | Có thể là ký tự dữ liệu |
| `\` | Escape của Bash source | Thường literal trong string PowerShell | Path separator Windows | POSIX có thể là ký tự filename |
| `:` | PATH separator trên Unix | Drive/provider context khác | Drive syntax Windows | Windows cấm literal trong component |
| LF/newline | Command separator trong source | Statement boundary | Command source boundary | POSIX có thể nằm trong tên |

### 13.1. Hai lần parse là một ranh giới lớn

Khi một path trong biến đã được quote đúng, nó vẫn có thể bị đưa vào `eval`, `Invoke-Expression` hoặc `cmd /c` để parser phân tích lần nữa. Test phải mô tả từng lớp; “đã escape” ở lớp đầu không bảo đảm dữ liệu được giữ nguyên ở lớp sau.

### 13.2. Option injection khác shell injection

Một path `-draft.txt` được giữ thành đúng một argument có thể bị CLI hiểu là flag. Test nên có cả lời gọi positional `--` (nếu tool hỗ trợ) và behavior khi không có `--`.

### 13.3. Wildcard input có hai hợp đồng khác nhau

Nếu API yêu cầu `FilePath`, `*.txt` là một path literal hoặc bị từ chối theo policy; không tự glob. Nếu API yêu cầu `GlobPattern`, việc match nhiều file là hành vi có chủ đích và cần root/scope validation.

### 13.4. Format string cũng có parser

Tránh `printf "$user_path"` vì ký tự `%` và escape có thể thay đổi output. Dùng format cố định `printf '%s\n' "$user_path"`. Trong PowerShell, `-f` formatting và regex replacement có grammar riêng; đừng đưa path vào vị trí format/pattern vô ý.

### 13.5. Việc test đúng parser không cho phép bỏ qua file access

Một value Unicode hợp lệ vẫn có thể trỏ path traversal hoặc symlink, hoặc user không có quyền đọc. Kiểm thử tích hợp cần xác minh **file thực mở và quyền thực** sau khi argument được bảo toàn.

## 14. Python pathlib: kiểm thử file thật thay vì ghép command string

Trong Python, `pathlib.Path` biểu diễn đường dẫn và thao tác filesystem. Nếu không cần shell, hãy mở file trực tiếp bằng API, tránh biến path thành source code.

### 14.1. Nối các thành phần bằng Path

~~~python
from pathlib import Path

root = Path("/tmp/Example Workspace")
name = "Báo cáo quý 1.txt"
candidate = root / name

print(candidate)
~~~

Đây chỉ xây object path, **không tự tạo file**. Trên Windows, `Path` dùng semantics Windows; `PurePosixPath` và `PureWindowsPath` có thể dùng để phân tích cú pháp đường dẫn mà không truy cập filesystem.

### 14.2. Không tạo path bằng cách cộng chuỗi tùy tiện

~~~python
# Dễ sai separator/drive/relative behavior:
# candidate = base + "/" + user_name

# Tách cấu trúc:
# candidate = Path(base) / user_name
~~~

Sử dụng `Path` không tự ngăn tên `../private` thoát root. Parser đúng chỉ là một lớp, authorization và containment vẫn cần.

### 14.3. Ghi và đọc UTF-8 explicit

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="path-lab-") as root:
    path = Path(root) / "Báo cáo quý 1.txt"
    payload = "id=unicode-vi; nội dung tiếng Việt\n"
    path.write_text(payload, encoding="utf-8")
    observed = path.read_text(encoding="utf-8")
    assert observed == payload
~~~

Đoạn lab tạo một file **chỉ trong thư mục tạm do nó sở hữu**, sau đó cleanup khi thoát context. Nó không xóa đường dẫn bên ngoài do người dùng nhập.

### 14.4. Đọc lại text chưa đủ khi yêu cầu kiểm chứng bytes

Đối với ứng dụng cần bảo toàn encoding, thêm kiểm tra `path.read_bytes() == payload.encode("utf-8")`. Một decoder có thể dùng lỗi replacement hoặc newline handling trong vài chế độ; so sánh byte giúp xác minh chính xác serialization contract.

### 14.5. Phân biệt path tồn tại và có quyền mở

`path.exists()` không là lời hứa việc `open` sẽ thành công ngay sau đó. File có thể bị đổi, quyền có thể khác; test phải bắt lỗi tại **operation đọc/ghi thật**.

### 14.6. Đường dẫn tương đối phụ thuộc cwd

~~~python
from pathlib import Path

relative = Path("reports") / "Q1 Report.txt"
print(relative)
print(Path.cwd())
~~~

Hai process có cwd khác nhau có thể mở các file khác nhau dù cùng relative string. Trong test nên dùng root sandbox absolute hoặc kiểm soát `cwd` rõ, không ngầm dựa vào thư mục chạy test.

### 14.7. Không dùng string prefix để chứng minh nằm trong thư mục

~~~text
Allowed root: /srv/reports
Candidate:    /srv/reports-old/private.txt
~~~

Cả hai chia sẻ prefix text nhưng không cùng subtree. Dùng path-component-aware operations và xác minh symlinks/races theo threat model; không dựa chỉ vào `str(path).startswith(str(root))`.

## 15. Python subprocess: test đường dẫn khi gọi tool bên ngoài

Khi có một executable nhận file path, mục tiêu là truyền **từng argument riêng** và xác nhận target nhận đúng value, không tự thêm shell parser.

### 15.1. Dùng argument list với shell=False

~~~python
import subprocess

path = "Báo cáo quý 1.csv"

# Chỉ khi tool đáng tin có thật; không chạy trong lab lý thuyết:
# subprocess.run(
#     ["/opt/approved/bin/report-tool", "--input", path],
#     shell=False,
#     check=True,
# )
~~~

`path` là một argument. Không cần thêm dấu nháy literal vào string. Trên POSIX, runtime sẽ chuyển các arguments qua cơ chế `execve`; trên Windows, runtime xử lý encoding sang command line và parser đích có thể khác.

### 15.2. Chỉ in một command string không chứng minh argv

~~~python
path = "a  b.txt"

# Chỉ hiển thị text, KHÔNG chứng minh số args:
print("report-tool --input " + path)
~~~

Nếu app nhận `a` và `b.txt` thành hai arguments, output command line trông vẫn có thể hợp lý. Hãy dùng inspector đọc `sys.argv` ở process đích.

### 15.3. Tránh shell=True với path từ input ngoài

~~~python
name = "a; echo SECOND.txt"
cmd = "report-tool --input " + name

# Anti-pattern: KHÔNG thực thi:
# subprocess.run(cmd, shell=True)
~~~

Dấu `;` được chèn vào source string có thể bị shell hiểu thành separator khi chạy. Với `subprocess.run([exe, "--input", name], shell=False)`, nó là dữ liệu nhưng tool-specific option/path semantics vẫn cần test.

### 15.4. Tool-specific argument parsing vẫn còn

~~~python
name = "-draft.txt"

# Nếu tool có option parsing:
# subprocess.run([tool, "--", name], check=True)
~~~

Dấu `--` có thể kết thúc options với nhiều CLI, **không phải mọi** tool. Test cả tên `-draft.txt` và xem CLI có mở đúng file thay vì hiểu như flag.

### 15.5. Định rõ cwd và environment khi cần tái hiện

~~~python
from pathlib import Path
import subprocess

sandbox = Path("/tmp/Example Sandbox")
command = ["/path/to/approved/tool", "--input", "Q1 Report.txt"]

# Chỉ minh họa, không chạy:
# subprocess.run(command, cwd=sandbox, env=known_env, check=True)
~~~

Trong test thực, `sandbox` phải là thư mục tạm đã tạo, `known_env` có cấu hình tối thiểu cần thiết. Không giả định PATH/locale của CI runner trùng terminal local.

### 15.6. Windows batch file là ngoại lệ cần phân tích riêng

`.cmd`/`.bat` có thể được OS/runtime thực hiện qua CMD, kể cả khi ứng dụng không tự yêu cầu shell; không coi `shell=False` với batch giống native `.exe`. Ưu tiên native executable hoặc wrapper đã có contract input rõ, test đúng Windows version.

### 15.7. Capture output, timeout và status

~~~python
# Với inspector đáng tin đã được tạo bởi bài lab:
# result = subprocess.run(
#     [sys.executable, "inspect_argv.py", path],
#     capture_output=True, text=True, encoding="utf-8",
#     check=True, timeout=5,
# )
~~~

Phân biệt lỗi khởi tạo process với child trả nonzero; tránh coi mọi exception là sai path. Khi test kết thúc, parse JSON stdout, so sánh exact argument và kiểm tra stderr/status theo contract.

### 15.8. Không nhét dữ liệu binary dài hoặc NUL vào argv

Đối số process có giới hạn độ dài và ký tự NUL không thể truyền theo các API thông dụng. Nếu path/list quá dài hoặc payload có binary, cần chọn stdin, file hoặc IPC schema, không cố giải quyết bằng tăng quoting.

## 16. Unicode: ký tự trông giống nhau chưa chắc có cùng biểu diễn

Unicode là tập ký tự với nhiều cách biểu diễn. Một ký tự có dấu có thể được viết bằng **một code point dựng sẵn** hoặc chuỗi **ký tự gốc + combining mark**.

### 16.1. NFC và NFD minh họa

~~~python
import unicodedata

nfc = "\u00e9.txt"     # é.txt: U+00E9
nfd = "e\u0301.txt"    # e + COMBINING ACUTE ACCENT

print(nfc == nfd)
print(unicodedata.normalize("NFC", nfd) == nfc)
print([f"U+{ord(ch):04X}" for ch in nfc])
print([f"U+{ord(ch):04X}" for ch in nfd])
~~~

Kết quả so sánh string ban đầu là `False`: Python lưu hai chuỗi code points khác nhau. Sau khi normalize NFD sang NFC, chúng có thể bằng nhau theo Unicode canonical equivalence.

### 16.2. Không mặc định hai tên tệp tồn tại độc lập

Một filesystem có thể bảo toàn hoặc chuẩn hóa hình thức Unicode, có thể coi hai chuỗi tên là cùng một entry hoặc khác nhau, tùy OS, volume, mount và API. Test phải quan sát file IDs/names thực tế; **không assert cố định có hai files riêng** trên mọi nền tảng.

### 16.3. Case folding và normalization là hai phép khác nhau

`Report.txt` và `report.txt` liên quan case sensitivity; `é.txt` và `e + combining mark` liên quan normalization. Unicode `casefold()` không phải thay thế cho quy tắc so tên của mọi filesystem hoặc security policy.

### 16.4. Không normalize input âm thầm nếu hợp đồng không cho phép

Nếu một API dùng path literal do user chọn, tự chuyển `NFD → NFC` có thể làm lookup trỏ sang tệp khác trên filesystem bảo toàn hai tên khác nhau. Cần định nghĩa rõ contract tên/path, mục tiêu và khả năng tương thích trước khi sửa dữ liệu.

### 16.5. Test Unicode phải dùng nhiều bộ ký tự

Đề xuất tối thiểu: tiếng Việt có dấu (`Tài liệu_đã_duyệt.txt`), tiếng Nhật/CJK (`報告書.txt`), emoji (`📁-note.txt`), combining marks và tên hỗn hợp Latin/Unicode. Không cần dùng mọi code point; test đại diện cho các lớp encoding và normalization.

### 16.6. Unicode lookalikes và ký tự vô hình

Một path có thể chứa zero-width joiner, non-breaking space, soft hyphen hoặc các ký tự trông giống nhau nhưng codepoints khác. Khi debug, log một representation có escape và codepoint sequence **trong môi trường có quyền**, tránh chỉ dựa vào hình hiển thị của terminal.

### 16.7. Unicode path không phải bytes UTF-8 ở mọi nền tảng

Trên POSIX, filesystem filenames cơ bản là byte sequences; Python chuyển Unicode path theo filesystem encoding (thường UTF-8). Trên Windows, nhiều pathname APIs dùng UTF-16. Test nên kiểm tra **API và encoding của đúng OS**, không giả định một biểu diễn bytes áp dụng chung.

### 16.8. Unicode decoding errors phải rõ, không âm thầm thay dấu

Nếu chương trình tự `encode/decode` với `errors="replace"`, dữ liệu path có thể bị thay thành `�` khiến lookup sai. Kiểm thử nên yêu cầu strict conversion hoặc error reporting có kiểm soát, không xem output đã thay dấu là đúng tên gốc.

## 17. Locale, terminal encoding và hiển thị Unicode

Một tên có thể được truyền đúng tới filesystem nhưng **hiển thị sai trên terminal** do font, code page, locale hoặc encoding của stdout/stderr.

### 17.1. Tách lỗi hiển thị với lỗi filesystem

Nếu file `Báo cáo.txt` mở thành công bằng API nhưng console in `BÃ¡o cÃ¡o.txt`, có thể là **mojibake** do decode sai. Không đổi tên file hoặc sửa script quoting trước khi xác minh argument/file bytes thực.

### 17.2. Linux/Unix locale

Các biến như `LANG`, `LC_ALL`, `LC_CTYPE` ảnh hưởng locale behavior của một số command/libc operations. Một môi trường CI tối giản có thể dùng locale khác desktop. Không thay `LC_ALL` toàn hệ thống chỉ để sửa một bài test; cấu hình đúng scope process/test.

### 17.3. Python filesystem encoding và stdout encoding

~~~python
import sys

print("filesystem_encoding:", sys.getfilesystemencoding())
print("stdout_encoding:", sys.stdout.encoding)
~~~

Hai giá trị có thể khác, nhất là terminal/redirected output. Đây là **diagnostic nếu interpreter đã được phép chạy**, không đủ để chứng minh mọi filename byte trên POSIX đều map về Unicode thường.

### 17.4. POSIX undecodable filenames và surrogateescape

Python trên Unix có thể biểu diễn một số filename bytes không decode được qua cơ chế `surrogateescape` để round-trip với OS APIs. Một chương trình tự `encode("utf-8")` strict hoặc serialize JSON mà không xét behavior này có thể thất bại. Bài học: test **bytes/path API** theo contract, không tùy tiện thay decode errors.

### 17.5. Windows console và code page

Windows console, PowerShell, CMD và native tool có thể dùng các encoding khác nhau. Thay code page bằng `chcp 65001` có thể ảnh hưởng session nhưng **không bảo đảm** mọi tool nhận và in Unicode đúng. Với Windows native application, cần kiểm tra API Unicode và cách nó xử lý argv/stdout.

### 17.6. Redirect stdout có thể thay cách encode

Một script in ra terminal có thể khác lúc được redirect vào file hoặc CI log collector. Test nên lưu output theo UTF-8 encoding đã công bố và kiểm tra bytes/JSON parse, không chỉ nhìn glyph đẹp.

### 17.7. Font thiếu glyph không đồng nghĩa path lỗi

Emoji hoặc ký tự CJK hiện thành hộp vuông có thể do font fallback; hãy kiểm tra codepoints trong inspector/JSON output và file readback. Không dùng hình dạng console làm test oracle duy nhất.

### 17.8. Scripts có CRLF và shebang trên Unix

Một shell script được checkout với CRLF có thể làm shebang bị đọc thành interpreter path kèm `\r` trên một số Unix systems, gây thông báo kiểu “bad interpreter”. Đây là lỗi **line endings của script**, không nhất thiết là filename Unicode/quoting. CI nên kiểm tra line endings theo platform mà file được chạy.

### 17.9. Serialize log an toàn

JSON với escape sequences là một cách hữu ích để log paths Unicode và control characters; phải thống nhất encoding (ví dụ UTF-8), redaction và không nhúng input nguyên vào log format có thể tạo dòng giả.

## 18. Windows: drive, UNC, reserved names và đường dẫn dài

Trên Windows, việc một string trông như path không đảm bảo nó có cùng semantics với POSIX hoặc có thể tạo thành một file bình thường.

### 18.1. Drive-qualified, drive-relative và root-relative

~~~text
C:\Work\report.txt   -> path tuyệt đối trong drive C:
C:report.txt         -> drive-relative; phụ thuộc current directory của drive C:
\Work\report.txt     -> root-relative trên current drive
.\report.txt         -> relative với working directory
~~~

`C:report.txt` **không đồng nghĩa** `C:\report.txt`. Khi kiểm thử ứng dụng yêu cầu absolute path, cần xác minh kết quả `Path.is_absolute()`/Windows path resolver phù hợp, không dùng heuristic “có dấu hai chấm”.

### 18.2. UNC path là network path

~~~text
\\server\share\folder\Báo cáo.txt
~~~

Thành công phụ thuộc share tồn tại, user identity, connectivity, ACL, SMB behavior và latency. Đừng dùng share production trong lab; đây là **case mô phỏng/kiểm thử tích hợp được cấp phép**.

### 18.3. Extended-length path prefix

~~~text
\\?\C:\Work\Deep\report.txt
\\?\UNC\server\share\folder\report.txt
~~~

Prefix `\\?\` có semantics Windows API đặc biệt và không thể coi là giải pháp tự động cho mọi path dài. Khả năng xử lý long paths còn phụ thuộc OS, ứng dụng manifest, API và filesystem. Không đơn giản thêm prefix này vào mọi input.

### 18.4. Reserved device names

Các tên như `CON`, `PRN`, `AUX`, `NUL`, `COM1`, `LPT1` có thể không được phép dùng làm filename bình thường theo Win32 rules, ngay cả với extension trong những trường hợp. Test phải có expected rejection khi platform cấm, thay vì cố tạo file và làm cả suite thất bại.

### 18.5. Dấu chấm và khoảng trắng cuối tên

Win32 path normalization có thể xử lý hoặc cắt trailing periods/spaces trong một số đường đi API. Filesystem/back-end có thể có những trường hợp đặc biệt, nhưng test cross-platform không nên giả định `"name."` và `"name"` luôn độc lập trên Windows.

### 18.6. NTFS alternate data streams và dấu hai chấm

Trên NTFS, dấu `:` còn liên quan alternate data stream syntax khi dùng API cho phép. Không đưa input người dùng chứa colon vào path logic của Windows mà không kiểm soát mục đích và định dạng. Trên POSIX, colon có thể chỉ là ký tự filename bình thường.

### 18.7. Kiểu `PureWindowsPath` để kiểm tra cú pháp không mở file

~~~python
from pathlib import PureWindowsPath

path = PureWindowsPath(r"C:\Work Space\Báo cáo.txt")
print(path.drive)
print(path.parts)
~~~

`PureWindowsPath` xử lý cấu trúc path theo grammar Windows mà không cần Windows filesystem thật. Nó **không xác nhận** path đó có file, có quyền đọc, không trỏ reparse point hoặc không có reserved names.

### 18.8. Test phải nhận ra file và directory

Một path kết thúc bằng separator có thể ám chỉ directory; một path không tồn tại cũng có thể được tạo sau. Assert operation đúng loại (`is_file`/`is_dir` khi được phép), thay vì chỉ so sánh string.

### 18.9. Giới hạn độ dài phụ thuộc filesystem và API

Một component có giới hạn độ dài theo filesystem; path tổng cũng phụ thuộc OS/API/runtime. Đừng hard-code con số duy nhất cho Windows, Linux, macOS và SMB. Test case path dài nên **tự phát hiện giới hạn, skip/expected error có lý do** và không lặp tạo hàng nghìn directory.

## 19. Filesystem case, symlink, mount và identity

Một bộ test tốt cần phân biệt **đường dẫn text** với **đối tượng filesystem** mà nó trỏ tới.

### 19.1. Case sensitivity không đồng nhất theo OS

~~~text
Report.txt
report.txt
REPORT.txt
~~~

Các tên này có thể là ba files riêng ở filesystem case-sensitive; trên case-insensitive filesystem chúng có thể được coi là cùng một tên. Test phải xác định behavior của volume đang dùng trước khi khẳng định số files.

### 19.2. Không dùng lower-case mọi path làm normalization chung

`path.lower()` hoặc `casefold()` có thể phá tên trên filesystem case-sensitive và không giống hoàn toàn so sánh case của Windows/macOS. Chỉ dùng normalization được ghi trong **contract của ứng dụng và filesystem**.

### 19.3. Symlink có thể trỏ ra ngoài thư mục dự kiến

Một path `sandbox/output.txt` có thể là symlink tới path khác. Nếu ứng dụng có chức năng ghi dữ liệu, cần cơ chế hạn chế symlink traversal và kiểm tra quyền tại file descriptor/operation thật. Không dùng một test tạo symlink tới tài nguyên thật để “xem có sửa được không”.

### 19.4. Reparse point/junction trên Windows

Windows có junctions/reparse points với behavior khác symlink POSIX, quyền tạo và filesystem support có thể khác. Với test path-sensitive trên Windows, cần case riêng và skip khi không đủ quyền, không tự nâng quyền Administrator chỉ để pass.

### 19.5. Mount namespace và container context

Host và container có thể thấy cùng path string nhưng khác file do mounts. Nếu test nằm trong container, ghi rõ **đường dẫn trong container**, mount source và cwd; không suy host `/tmp` = container `/tmp`.

### 19.6. Chạy test song song có thể va chạm tên

Hai jobs cùng tạo `/tmp/test/report.txt` có thể ghi đè nhau. Dùng `TemporaryDirectory` với tên duy nhất theo lần chạy và tránh shared mutable fixtures. Khi cần test concurrency, đặt expected races/locks rõ ràng.

### 19.7. Tránh thay đổi object giữa check và use

Kiểm tra `Path.exists()` rồi một process khác thay file/symlink trước khi `open()` là một race (TOCTOU). Với môi trường có đối thủ, dùng file descriptors, directory handles và OS-specific secure-open primitives; test nên chứng minh behavior mà không tự tạo race tấn công trên dữ liệu thật.

### 19.8. So sánh nội dung hoặc file ID theo mục tiêu

Nếu chỉ cần đọc đúng nội dung, assert bytes/case ID. Nếu cần chứng minh cùng object, dùng file identity APIs phù hợp OS khi được phép; tên file hoặc `stat().st_size` một mình không đủ (hai files có thể cùng size).

## 20. Relative path, cwd và path traversal trong bài kiểm thử

Một path có dấu cách có thể được quote đúng nhưng vẫn thất bại vì process chạy trong cwd khác.

### 20.1. Không mặc định script directory bằng cwd

~~~text
Project:
  /workspace/project/scripts/run.sh
  /workspace/project/data/Report One.csv

Invocation:
  cd /tmp
  /workspace/project/scripts/run.sh
~~~

Trong tình huống đó, `./data/Report One.csv` được giải theo `/tmp` nếu script không đổi cwd hoặc không gắn path với project root; file không tồn tại ở đó không phải lỗi Unicode.

### 20.2. Cố định base directory khi thiết kế test

Trong Python, truyền path absolute tới file trong `TemporaryDirectory`. Khi test một CLI chấp nhận relative path, đặt `cwd` của child rõ và assert chương trình mở đúng file trong test sandbox.

### 20.3. Path traversal là lỗi khác quoting

~~~text
Allowed root: /sandbox/data
Input path:   ../secrets.txt
~~~

Input là một argv element hoàn chỉnh nhưng có thể trỏ khỏi root. Test expected rejection hoặc sandbox containment; không xây test ghi vào file bên ngoài sandbox.

### 20.4. Thư mục cha có khoảng trắng cũng cần test

Không đủ thử basename `"Q1 Report.txt"` trong cwd dễ. Đặt cả file dưới `"My Workspace/Báo cáo 2026.txt"` và gọi từ cwd khác để kiểm tra full path đã được quote/truyền đúng.

### 20.5. Absolute path chưa chắc bất biến

Symlink target, mount, network share hoặc file replacement có thể thay đổi thực thể theo cùng path. Với test chỉ kiểm tra round-trip, giữ sandbox riêng; với use case nhạy cảm, file identity/provenance cần kiểm soát hơn.

### 20.6. Separator cuối tên là test loại tài nguyên

`root/reports/` ám chỉ directory, còn `root/reports/file.txt` là file. Một CLI đọc file phải trả lỗi rõ khi nhận directory, không mặc định status 0 rồi phát dữ liệu trống.

### 20.7. Kiểm tra filename bắt đầu dấu trừ tại đúng tầng

Nếu app chỉ dùng `pathlib.Path.open`, `-draft.txt` là một basename bình thường. Nếu app đưa nó tới native CLI, cần xem CLI option parsing. Test phải nói **API nào** được gọi.

### 20.8. Không “sửa lỗi” bằng chdir toàn hệ thống

`os.chdir` thay cwd của **process**, ảnh hưởng code khác trong cùng process, đặc biệt khi đa luồng. Với subprocess, ưu tiên tham số `cwd=...`; với filesystem APIs, dùng absolute paths từ root cố định.

## 21. Lab tổng hợp: bộ kiểm thử Python dùng thư mục tạm

Bộ kiểm thử sau là **một file độc lập** dùng Python 3.10+ và thư viện chuẩn. Mỗi test case có một thư mục tạm do test sở hữu; dọn dẹp sau test kể cả khi assertion thất bại. Nó chỉ ghi/đọc file trong sandbox, không thay PATH hệ thống, không tải package và không xóa tệp ngoài sandbox.

### 21.1. Tạo file `test_special_paths.py`

~~~python
#!/usr/bin/env python3
"""Safe path and argv checks using a private temporary directory."""

import json
import os
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path


class PathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="path-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def assert_file_roundtrip(self, name: str, case: str):
        # These tests pass hard-coded fixture names, never external paths.
        target = self.root / name
        self.assertEqual(target.parent, self.root)
        payload = f"case={case}; tiếng Việt UTF-8\n"
        target.write_text(payload, encoding="utf-8")
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_text(encoding="utf-8"), payload)
        self.assertEqual(target.read_bytes(), payload.encode("utf-8"))

    def test_space(self):
        self.assert_file_roundtrip("Q1 Report.txt", "space")

    def test_multiple_spaces(self):
        self.assert_file_roundtrip("a  b.txt", "two-spaces")

    def test_apostrophe(self):
        self.assert_file_roundtrip("O'Brien.txt", "apostrophe")

    def test_brackets_literal(self):
        self.assert_file_roundtrip("[draft].txt", "brackets")

    def test_leading_dash(self):
        self.assert_file_roundtrip("-draft.txt", "leading-dash")

    def test_unicode_vietnamese(self):
        self.assert_file_roundtrip("Báo cáo đã duyệt.txt", "vi")

    def test_unicode_cjk(self):
        self.assert_file_roundtrip("報告書.txt", "cjk")

    def test_unicode_emoji(self):
        self.assert_file_roundtrip("📁-note.txt", "emoji")

    def test_parent_directory_with_space(self):
        folder = self.root / "My Workspace"
        folder.mkdir()
        target = folder / "Báo cáo cuối.txt"
        target.write_bytes(b"test-id=parent-space\n")
        self.assertEqual(target.read_bytes(), b"test-id=parent-space\n")

    def test_nfc_and_nfd_individually(self):
        # Separate subdirectories avoid assuming both names can coexist.
        names = [
            unicodedata.normalize("NFC", "e\u0301.txt"),
            unicodedata.normalize("NFD", "\u00e9.txt"),
        ]
        for index, name in enumerate(names):
            with self.subTest(index=index):
                folder = self.root / f"variant-{index}"
                folder.mkdir()
                target = folder / name
                target.write_text(str(index), encoding="utf-8")
                self.assertEqual(target.read_text(encoding="utf-8"), str(index))

    @unittest.skipIf(os.name == "nt", "Win32 control-character filename limits")
    def test_newline_in_name_posix(self):
        self.assert_file_roundtrip("line1\nline2.txt", "newline")

    @unittest.skipIf(os.name == "nt", "Win32 forbids literal ? and * in names")
    def test_literal_metacharacters_posix(self):
        self.assert_file_roundtrip("a;[b]*?.txt", "metacharacters")

    def test_argument_boundaries(self):
        inspector = self.root / "inspect_argv.py"
        inspector.write_text(
            "import json, sys\n"
            "print(json.dumps(sys.argv[1:], ensure_ascii=True))\n",
            encoding="utf-8",
        )
        values = [
            "Q1 Report.txt",
            "Báo cáo quý 1.txt",
            "-draft.txt",
            "a; echo SECOND",
            "$(date)",
            "",
        ]
        # Windows native argv parsers differ in handling embedded newlines.
        # Test newline argv only on POSIX here; separate Windows test is needed.
        if os.name != "nt":
            values.append("line1\nline2")
        result = subprocess.run(
            [sys.executable, str(inspector), *values],
            cwd=str(self.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="strict",
            check=True,
            timeout=5,
        )
        self.assertEqual(json.loads(result.stdout), values)
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
~~~

### 21.2. Cách thực hành

Lưu code dưới tên `test_special_paths.py` trong thư mục học tập không chứa dữ liệu nhạy cảm. Nếu Python interpreter đã được xác minh và được phép dùng, chạy bằng interpreter tương ứng:

~~~bash
# Trên Linux/macOS/WSL:
# python3 test_special_paths.py

# Windows PowerShell/CMD, nếu python đã được xác minh:
# python test_special_paths.py
~~~

Đây là hướng dẫn cho người học; bài này **không khẳng định đã thực thi suite trên máy người dùng**. Không cần cài module ngoài Python standard library.

### 21.3. Các test thực sự chứng minh gì?

- `test_space` và `test_multiple_spaces` kiểm tra việc filesystem API mở đúng tên có whitespace.
- `test_leading_dash` chứng minh tên bắt đầu `-` có thể là file bình thường khi dùng filesystem API, chưa kiểm tra một CLI ngoài có option parsing.
- `test_nfc_and_nfd_individually` không ép hai biến thể cùng tồn tại; mỗi biến thể được round-trip ở một thư mục riêng.
- `test_newline_in_name_posix` và `test_literal_metacharacters_posix` chỉ được thử trên non-Windows, vì Windows pathname thường không cho những literal characters đó.
- `test_argument_boundaries` chứng minh Python truyền chuỗi đúng từng argument tới inspector **không qua shell**.

### 21.4. Vì sao test không dùng một thư mục cố định?

`tempfile.TemporaryDirectory` tạo directory mới mỗi test, tránh đụng file có trước hoặc jobs đồng thời. Cleanup được đăng ký bằng `addCleanup` để không phụ thuộc từng test có thành công hay không.

### 21.5. Điều test này chưa chứng minh

Nó không chứng minh một native CLI khác có xử lý `--` đúng, không test mọi parser Windows/PowerShell/CMD, không giả lập quyền bị từ chối hoặc race symlink, không bảo đảm tất cả Unicode strings có thể tạo tên file trên mọi remote share.

### 21.6. Không nuốt toàn bộ lỗi để làm xanh suite

Nếu môi trường thật không hỗ trợ một case (ví dụ locale/filesystem không thể biểu diễn emoji), hãy báo **platform limitation kèm exception và thông tin OS/filesystem**, thay vì bắt mọi `OSError` rồi tự động pass. Chỉ skip những trường hợp đã nêu rõ lý do.

### 21.7. Assertion không thay thế bằng chứng khi code được optimize

Python có thể bỏ `assert` khi chạy với `-O`. Trong `unittest`, các lệnh `self.assertEqual`/`self.assertTrue` là checks được framework kiểm soát; khi viết suite nghiêm túc, ưu tiên chúng thay vì chỉ dựa vào `assert` trần.

### 21.8. Đọc lại byte giúp nhận ra mojibake

Nếu một chương trình sửa nội dung UTF-8 thành bytes khác mà text hiển thị giống nhau sau replacement, `read_bytes() == payload.encode("utf-8")` sẽ bắt được. Test path và test **file content encoding** là hai kiểm tra khác nhau nhưng nên đi cùng khi ứng dụng yêu cầu Unicode.

## 22. Test argument boundaries qua Bash và PowerShell

Bộ test Python trước đó kiểm tra `subprocess`. Muốn kiểm tra shell wrapper thật, cần **inspector đích** báo số lượng/từng argv và một caller viết đúng shell.

### 22.1. Inspector chỉ in JSON, không chạy input

~~~python
# inspect_argv.py - lưu trong thư mục lab do bạn kiểm soát.
import json
import sys

print(json.dumps({
    "count": len(sys.argv[1:]),
    "argv": sys.argv[1:],
}, ensure_ascii=True))
~~~

Chương trình chỉ xuất JSON, không mở path, không chạy text như shell source và không gọi network.

### 22.2. Bash caller với array

~~~bash
#!/usr/bin/env bash

values=(
    'Q1 Report.txt'
    "O'Brien.txt"
    '[draft].txt'
    '-draft.txt'
    'Báo cáo quý 1.txt'
    ''
)

# Chỉ chạy nếu Python/inspector được xác minh:
# python3 ./inspect_argv.py "${values[@]}"
~~~

Khi test thật, parse JSON và assert `count=6`, từng value được giữ nguyên. Không dùng `eval` hoặc chỉ in một command string để thay assertion.

### 22.3. PowerShell caller với array

~~~powershell
$values = @(
    'Q1 Report.txt',
    "O'Brien.txt",
    '[draft].txt',
    '-draft.txt',
    'Báo cáo quý 1.txt'
)

# Chỉ chạy nếu interpreter đã được xác minh:
# & $python .\inspect_argv.py @values
~~~

Khi test empty strings/quotes, phải ghi rõ PowerShell version/native argument passing mode. Windows PowerShell 5.1 có thể khác PowerShell 7.3+.

### 22.4. Dấu `--` thuộc parser nào?

Bash `--` là một word dữ liệu khi truyền đến tool; chính CLI parser đích có thể hiểu nó là “kết thúc options”. Dấu `--` ở tầng `kubectl exec --` không tự là dấu `--` của executable được chạy bên trong container.

### 22.5. So sánh JSON, không chỉ nhìn stdout

Inspector in `"a\\nb"` có thể được hiểu khác nhau nếu nhìn một dòng console. Test nên parse JSON, so lại string chứa newline và kiểm tra exact argument boundaries.

### 22.6. Path tới inspector phải là nguồn đáng tin

`./inspect_argv.py`/`.\inspect_argv.py` phụ thuộc cwd. Trong automation, resolve inspector từ trusted test root và tránh tình huống một script cùng tên ở cwd khác được chạy.

### 22.7. Chỉ dùng dữ liệu giả

Không đưa password, access token hoặc đường dẫn tài liệu nhạy cảm vào argv inspector/log. Đường dẫn và arguments có thể bị lưu qua telemetry/process listing.

## 23. Test âm tính: sai path phải thất bại đúng cách

Một bộ test chỉ có success cases dễ bỏ sót việc ứng dụng **mở file sai**, **âm thầm trim tên**, **nuốt lỗi** hoặc **làm thay dữ liệu ngoài dự kiến**.

### 23.1. File không tồn tại

Với path `sandbox/missing.txt`, ứng dụng nên trả lỗi rõ (`ENOENT`, `FileNotFoundError` hay exit code theo contract), không tự chọn `missing.txt` khác ở cwd.

### 23.2. Path là directory nhưng API cần file

Nếu đầu vào là directory `sandbox/reports/`, chương trình đọc file phải báo lỗi phù hợp, không coi directory thành nội dung file rỗng.

### 23.3. Whitespace đầu/cuối tên

Ở filesystem cho phép, test `" report.txt"` và `"report.txt "` cùng với `"report.txt"`, xác minh ứng dụng không tự trim dữ liệu. Windows có trailing-space/period normalization và API restrictions; ghi rõ limitation.

### 23.4. Empty, missing và null khác nhau

`path=""`, không có field `path`, và JSON `path:null` có semantics khác. Nếu empty path bị hiểu như cwd, có thể đọc sai tài nguyên. Schema nên định nghĩa expected error/default cho từng trường hợp.

### 23.5. Reserved Windows names

`CON.txt`, `NUL` hoặc `LPT1` là trường hợp Windows pathname có quy tắc đặc biệt. Test ứng dụng từ chối/diagnostic đúng theo nền tảng, không mặc định tạo file bình thường.

### 23.6. Input Unicode không biểu diễn được

Khi chuyển sang một legacy encoding, một số codepoints không encode được; tool nên báo lỗi hoặc sử dụng Unicode API, không âm thầm thay bằng `?` khiến lookup khác.

### 23.7. Path traversal

Input `../outside.txt` vẫn có thể là một argument hoàn chỉnh nhưng thoát sandbox root. Test phải kỳ vọng từ chối/containment; không tạo file bên ngoài sandbox để kiểm chứng.

### 23.8. Symlink/junction trỏ ngoài logical root

Nếu cần security test, tạo hai thư mục **cùng nằm dưới TemporaryDirectory**, một là allowed logical root, một là target bên ngoài logical root; chỉ dùng file giả và kiểm tra application từ chối link theo contract.

### 23.9. Permission denied

Dùng mock filesystem API hoặc sandbox riêng có cleanup; không chmod/chown tài liệu thật. Elevated accounts có thể truy cập tài nguyên mà standard user không được, nên không assert tất cả OS đều báo PermissionError với cùng metadata.

### 23.10. Component/path quá dài

Test độ dài phải tôn trọng giới hạn filesystem/API, tránh tạo hàng nghìn directories. Nếu vượt giới hạn, expected outcome là lỗi rõ ràng, không crash hoặc cắt path âm thầm.

### 23.11. Case conflict và Unicode normalization collision

Khi tạo `Report.txt`/`report.txt` hoặc `é.txt`/`e◌́.txt`, quan sát filesystem behavior trước khi đòi hai files độc lập. Không kết luận OS nào luôn có quy tắc duy nhất.

### 23.12. Tên tệp có newline trong log

Tool có thể mở file đúng nhưng in path thô thành nhiều dòng, khiến parser logs sai. Test output/log encoding riêng, không chỉ đọc file thành công.

### 23.13. Không chạy payload phá hoại để chứng minh injection

Dùng strings `a; echo SECOND` hoặc `$(date)` để quan sát argv; không cần commands xóa file, đổi quyền, gửi network hoặc truy cập secret. Mục tiêu test là chứng minh **không có lệnh ngoài hợp đồng được tạo từ dữ liệu**.

### 23.14. Không dùng blanket skip/pass

Tránh `except Exception: pass` hoặc skip mọi `OSError`. Lỗi do bug phải là failure; skip chỉ dành cho giới hạn platform đã nêu rõ và được báo cáo.

## 24. Ma trận chẩn đoán: lỗi phát sinh tại tầng nào?

Cùng triệu chứng “không tìm thấy file” có thể do shell, CLI parser, cwd, encoding hay filesystem. Mỗi lỗi nên có **giả thuyết có thể bị bác bỏ** và phép quan sát phù hợp.

| Triệu chứng | Tầng nghi vấn | Phép kiểm tra ưu tiên |
| --- | --- | --- |
| `Q1 Report.txt` bị tách | Bash word splitting hoặc native arguments | Inspector argv, quote `"$path"` |
| Tên `[draft].txt` chọn file khác | Wildcard interpretation | PowerShell `-LiteralPath`/file ID |
| `-draft.txt` bị báo unknown option | CLI parser | `--` nếu tool hỗ trợ, positional contract |
| `a; b.txt` làm xuất hiện command mới | Data bị reparse thành shell source | Tìm `eval`, `-c`, `Invoke-Expression` |
| Dấu `;` được in nguyên | Đang là data literal | Không gán nhầm là injection |
| `O'Brien.txt` lỗi ở script source | Quote parser | Dùng biến/argument list, không nối source |
| Tên có `*` được mở thành nhiều files | Pathname/glob expansion | Quote Bash, phân biệt GlobPattern vs FilePath |
| Tên chứa newline xuất hiện như hai records | Delimiter/logging | NUL streams, JSON serialization |
| Nhiều spaces bị thu về một space | Split/trim/normalization | Assert exact string/bytes |
| Text UTF-8 in mojibake | Encode/decode terminal/pipe | Inspect codepoints/bytes, stdout encoding |
| Emoji hiện ô vuông | Font/console rendering | Kiểm tra file readback/argv, không chỉ glyph |
| `é` và `e◌́` bị coi như một tên | Unicode normalization/filesystem | Quan sát behavior, không ép hai file |
| `Report` và `report` va chạm | Case sensitivity/volume | Test trên đúng filesystem |
| File tồn tại nhưng mở không được | ACL, mount, file type | Operation thật, identity, error |
| Path không tìm khi chạy CI | cwd/mount/runner environment | Ghi cwd, base root, PATH, OS |
| Windows tên `a?b.txt` không tạo được | Win32 filename rules | Expected reject/skip có lý do |
| Windows path `C:foo` trỏ nơi bất ngờ | Drive-relative grammar | Dùng absolute path và path resolver |
| UNC path chậm/không truy cập | Network/share policy | Endpoint, auth, timeout và ACL |
| Tool mở file có cùng size nhưng sai content | Nhầm path/glob | Case ID trong file, compare bytes |
| Inspector đúng argv nhưng app sai | CLI/file API/business layer | Kiểm tra file identity và tool contract |
| Bash pipeline trả 0 dù reader lỗi | Pipeline status | `PIPESTATUS`/`pipefail` |
| File biến mất sau preflight | Race/TOCTOU | Xử lý lỗi tại open thật |
| Script có CRLF và shebang lỗi | Line endings/interpreter | Verify line endings, shebang |
| Test pass Linux, fail Windows | Filename/API/encoding khác | Platform-specific cases/skip reason |
| Đọc thành công nhưng log bị giả dòng | Newline/control characters | Structured logging + escaping |

### 24.1. Bằng chứng không nên chỉ là screenshot console

Screenshot có thể bỏ qua trailing spaces, zero-width characters, Unicode normalization hoặc dòng xuống hàng. Với test khó, lấy **repr/JSON/codepoints**, length và exact bytes khi được phép.

### 24.2. Chứng minh đúng một path khác chứng minh đúng một argument

Inspector có thể cho một argv string đúng nhưng tool đích sau đó tự trim hoặc glob. Cần thêm file-content oracle/metadata để khẳng định thao tác đã dùng đúng file.

### 24.3. Một test xanh không chứng minh mọi nền tảng

Trên Linux, literal `a*b.txt` có thể là filename hợp lệ; Windows không nhận literal `*` trong file component thông thường. Thành công trên Linux **không** chứng minh tương đương trên Windows.

### 24.4. Báo lỗi phù hợp quan trọng hơn bỏ qua im lặng

Khi platform không hỗ trợ một tên file, application nên cho lỗi rõ và không có partial side effect. Test không nên chỉ chấp nhận một exception bất kỳ, bởi có thể đó là lỗi hoàn toàn khác.

## 25. Runbook điều tra lỗi đường dẫn khó

Quy trình sau ưu tiên **đọc trạng thái → tái hiện trong sandbox → so expected/actual → sửa đúng tầng → regression test**.

### 25.1. Giai đoạn A — Ghi đúng đầu vào và context

1. Ghi source của path: CLI, env, config, API, file scan hay stdin.
2. Ghi tên OS, filesystem/mount/backend, shell và phiên bản runtime khi biết.
3. Ghi cwd, root directory được phép và user/process identity.
4. Ghi input theo JSON/repr có escape, không chỉ screenshot glyph.
5. Ghi codepoints hoặc bytes nếu nghi Unicode normalization/encoding.
6. Không ghi secret path/token hoặc dữ liệu khách hàng vào output công khai.
7. Xác định điều kiện **hợp lệ**, **expected reject** và **platform-specific skip**.

### 25.2. Giai đoạn B — Xác định ranh giới parser

8. Kiểm tra shell source có quote đúng không (Bash `"$var"`, arrays, `"$@"`).
9. Kiểm tra có `eval`, `bash -c`, `Invoke-Expression` hoặc `cmd /c` dựng từ data không.
10. Kiểm tra PowerShell `-Path` có đang xử lý wildcard thay cho literal không.
11. Kiểm tra tên đầu `-` có bị CLI hiểu thành option không.
12. Kiểm tra filename list có được tách bằng newline/space không.
13. Xác định subprocess call có truyền argv list hay shell command string.
14. Kiểm tra batch/CMD percent/delayed expansion nếu chạy Windows.
15. Dùng inspector JSON để so **expected vs actual argv array**.

### 25.3. Giai đoạn C — Xác minh filesystem

16. Kiểm tra path được giải theo đúng cwd/root trong **đúng process** chưa.
17. Kiểm tra file/directory có thật, loại tài nguyên và permissions.
18. Đối chiếu path bị normalize/trim/casefold ngoài ý muốn không.
19. Kiểm tra symlink/junction/mount và trusted root containment.
20. Kiểm tra filename có ký tự không hợp lệ theo OS/API không.
21. Kiểm tra Unicode NFC/NFD, locale và đường encoding nếu nghi vấn.
22. So sánh bytes/nội dung test ID từ đúng file, không chỉ kích thước.
23. Nếu gặp network share, tách lỗi mạng/auth khỏi quoting.

### 25.4. Giai đoạn D — Đánh giá và sửa

24. Viết giả thuyết cụ thể có thể kiểm chứng: “split vì unquoted expansion”, không chỉ “Unicode lỗi”.
25. Đề xuất sửa tại tầng phù hợp: argument list, `-LiteralPath`, path resolver, JSON encoder, data schema hoặc CLI parsing.
26. Không thay PATH/cwd hệ thống, quyền ACL rộng hoặc đổi tên dữ liệu thật để che bug.
27. Viết regression test với case ID đã thất bại trong private sandbox.
28. Chạy lại test trong **đúng shell, OS, cwd, runner** có lỗi.
29. Kiểm tra exit code, stdout/stderr, content oracle và không có thao tác ngoài sandbox.
30. Ghi nguyên nhân, platform limitation, giải pháp, owner và kiểm tra tái hiện.

### 25.5. Mẫu biên bản lỗi đã redacted

~~~text
case_id: unicode-nfd-on-shared-volume
platform: <verified OS>
shell: <Bash/PowerShell/CMD/version>
filesystem: <verified type/mount, if permitted>
launcher: <local/SSH/CI/container>
path_source: <CLI/env/API/config>
path_repr: <escaped value; no secrets>
unicode_form: <NFC/NFD/mixed/unknown>
cwd: <trusted path or redacted>
expected_argv_count: <integer>
actual_argv_count: <integer>
expected_file_case_id: <identifier>
actual_file_case_id: <identifier/error>
exit_status: <actual status>
stdout_schema: <valid/invalid>
stderr_redacted: <message without secrets>
classification: <shell/CLI/filesystem/encoding/security>
fix: <reviewed change>
retest_platforms: <observed environments>
~~~

Không điền kết quả đoán trước vào biên bản. Trường nào chưa xác minh thì ghi `unknown` thay vì tạo bằng chứng giả.

## 26. Kiểm thử đa nền tảng trong CI

Một bản test pass trên laptop Linux không chứng minh path behavior trên Windows, macOS, WSL, network shares hoặc container. Khi ứng dụng thực sự hỗ trợ các nền tảng đó, CI nên có **ma trận môi trường** tương ứng.

### 26.1. Định nghĩa các trục trong test matrix

| Trục | Các tình huống cần xét |
| --- | --- |
| OS | Linux, Windows, macOS theo phạm vi hỗ trợ |
| Shell | Bash/POSIX sh, PowerShell 5.1/7+, CMD khi app dùng |
| Python runtime | Các phiên bản được ứng dụng cam kết |
| Filesystem | Case-sensitive/insensitive, normalization behavior |
| Locale/encoding | UTF-8, Windows console/native tool behavior |
| Path type | Absolute, relative, parent có space, symlink/UNC |
| Process launcher | Direct argv, shell wrapper, CI step, service/container |
| Input category | Whitespace, quotes, glob, dash prefix, Unicode |
| Expected result | Pass, expected reject, documented skip |

Không cần chạy mọi kết hợp nếu sản phẩm không hỗ trợ. Cần **nêu rõ phạm vi hỗ trợ** thay vì để green badge che các môi trường chưa kiểm thử.

### 26.2. Tạo một job rõ contract

Một job test có thể chạy:

~~~text
Step 1: checkout source into workspace path with spaces (if supported)
Step 2: identify shell/OS/locale/runtime
Step 3: run filesystem unit tests in per-test TemporaryDirectory
Step 4: run argument-inspector tests on supported native process APIs
Step 5: run application integration tests with real CLI contract
Step 6: collect structured test report (redacted)
Step 7: report failures, skips and unsupported cases separately
~~~

### 26.3. Tên workspace của CI cũng cần là fixture

Một project checkout vào `C:\CI Jobs\Dự án Demo\` hoặc `/tmp/CI Work/Báo cáo/` có thể phát hiện script đã quote **filename** nhưng quên quote **project root hoặc executable path**. Thư mục CI tự chọn có thể không chứa space; vì vậy cần setup workspace có kiểm soát trong phạm vi job.

### 26.4. Không thay PATHEXT/locale toàn máy cho test

Đặt environment theo process/job trong vùng CI được phép. Nếu test thay locale hoặc code page toàn hệ thống, jobs song song có thể ảnh hưởng lẫn nhau. Nên dùng runner cô lập và ghi lại changes trong job config.

### 26.5. Container không thay Windows test

Linux container trên Docker Desktop vẫn dùng Linux kernel/backend VM, có Linux filename semantics trong container. Nó **không thay thế** chạy native Windows process trên Windows filesystem/API.

### 26.6. WSL không giống toàn bộ Linux production

WSL trên drive mount có behavior khác WSL ext4 filesystem và khác Linux cloud VM. Nếu lỗi liên quan Windows/Linux interoperability hoặc file watching, xác minh đúng mount/backend thay vì chỉ ghi “đã chạy Linux”.

### 26.7. Ghi rõ skipped cases

~~~text
PASS: spaces-in-parent (Windows native)
PASS: Vietnamese NFC round-trip (Windows native)
SKIP: newline-filename (Win32 control character rules)
SKIP: literal-question-mark (Win32 filename rules)
FAIL: leading-dash through report-cli (CLI option parsing)
~~~

Đây là **ví dụ báo cáo giả định**, không phải kết quả chạy thực. Ký hiệu SKIP chỉ đúng khi giới hạn đã được xác minh; với regression trên tính năng được hỗ trợ, phải là FAIL.

### 26.8. Test lại process exit/status và artifact

CI chỉ kiểm tra exit code của command cuối pipeline có thể bỏ sót lỗi producer. Ngoài mã thoát, kiểm tra report JSON/JUnit được tạo đầy đủ, parse thành công và mỗi expected case thực sự được chạy hoặc skip có lý do.

### 26.9. Không để test sửa dữ liệu của job khác

Dùng `TemporaryDirectory`/sandbox per job, không dùng shared `/tmp/test`; không tạo các path rất dài, vô hạn hoặc chiếm nhiều disk. Khi job bị kill, runner cleanup và disk quota cần được theo dõi.

### 26.10. Reproducibility cần phiên bản công cụ

Ghi Python/PowerShell/shell version, OS image, runtime, filesystem mount, codepage/locale, ứng dụng/CLI version và package lockfile khi có. Một log ghi “Windows” hoặc “Linux” không đủ để tái hiện lỗi encoding/phân giải path.

## 27. Bảo mật và tính nguyên vẹn dữ liệu trong path tests

Tên tệp là **dữ liệu có thể đến từ bên ngoài**. Việc kiểm thử quoting đúng không đồng nghĩa mọi đường dẫn được phép đọc/ghi.

### 27.1. Chỉ ghi file dưới thư mục temp do mình tạo

Không thực hành `rm -rf "$path"`, `Remove-Item -Recurse` hoặc ghi đè file được người dùng cung cấp. Trong Python, context manager `TemporaryDirectory` tự quản lý cleanup cho root nó tạo.

### 27.2. Không dùng quyền Administrator/root để che lỗi

Nếu script chỉ chạy được khi có quyền cao, có thể lỗi thật là ACL/ownership/mount policy. Hãy kiểm tra quyền của process đúng và thiết kế test least privilege thay vì nâng quyền mặc định.

### 27.3. Escape không thay containment

Bash `"$path"` và PowerShell `-LiteralPath` giúp giữ literal value, **không bảo vệ** khỏi `../`, symlink, junction/reparse point hoặc path trong mount không được phép.

### 27.4. Ranh giới CLI parser và shell parser

`--` có thể ngăn một CLI hiểu `-draft.txt` là flag nếu hỗ trợ; nó không ngăn path trỏ tới file nhạy cảm. Không đưa user input vào `eval`, `Invoke-Expression` hoặc command string qua `cmd /c`.

### 27.5. Ký tự điều khiển trong logs

Filename có newline, tab, escape ANSI hoặc ký tự vô hình có thể gây log forging hoặc khiến report khó đọc. Dùng structured logs/JSON, giới hạn độ dài, escaping theo output format và redaction dữ liệu nhạy cảm.

### 27.6. Path có thể tiết lộ danh tính và topology

Full path thường chứa username, home directory, tên khách hàng, share server hoặc project nội bộ. Thu thập path metadata trong CI/security report theo least privilege; thay path bằng case ID hoặc redacted placeholder khi chia sẻ.

### 27.7. Test symlink an toàn trong sandbox

Nếu muốn kiểm tra traversal qua link, tạo target giả **vẫn bên trong TemporaryDirectory**, nhưng nằm ngoài logical allowed root. Không dựng link tới `/etc`, system registry, network share thật hoặc file production.

### 27.8. TOCTOU cần giải pháp API, không chỉ preflight

Một check `exists`/`resolve` trước khi mở file không ngăn đối thủ thay symlink giữa check và use. Với ứng dụng có threat model thực, dùng OS-specific file APIs/handles và operation-level access control.

### 27.9. Unicode confusables trong bảo mật

Hai tên file trông giống nhau có thể có codepoints khác nhau (ví dụ chữ Latin và ký tự tương tự ở bảng mã khác). Không dùng glyph hiển thị làm identity, authorization hoặc key duy nhất; khi cần, log Unicode codepoints/normalized form theo policy.

### 27.10. Không dùng payload phá hoại khi test injection

Các chuỗi `a; echo SECOND`, `$(date)` và `-draft.txt` đủ để kiểm tra argument boundaries và option parsing. Không cần thực thi lệnh xóa, tạo backdoor, upload secret hoặc đụng tài nguyên ngoài sandbox.

## 28. Mười hai tình huống kiểm thử thực tế

### 28.1. Case A — Báo cáo có dấu cách trong basename

**Bối cảnh:** Script Bash chạy được với `report.csv` nhưng không đọc được `Q1 Report.csv`.

**Phân tích:** Kiểm tra caller có dùng `"$path"` hoặc array không, chứ không đổi tên file. Test inspector phải thấy đúng **một argument** `Q1 Report.csv`, sau đó so content của file sandbox.

### 28.2. Case B — Dấu cách trong thư mục của executable

**Bối cảnh:** Windows script gọi `C:\Program Files\Approved Tool\tool.exe` và báo không tìm được command.

**Phân tích:** Kiểm tra executable path được quote trong CMD source hoặc dùng `& $exe` trong PowerShell. Không đưa cả path + arguments vào một string rồi `Invoke-Expression`. Test phải bắt được absolute executable path có spaces.

### 28.3. Case C — File PowerShell chứa ngoặc vuông

**Bối cảnh:** Có `report[1].txt` và `report1.txt`. `Get-Content -Path $file` đọc nội dung không như mong đợi.

**Phân tích:** `-Path` có thể hiểu `[1]` thành wildcard. Với một literal filename, dùng `-LiteralPath`, rồi assert file content có case ID khác nhau.

### 28.4. Case D — Tên bắt đầu bằng `-`

**Bối cảnh:** Filename `-draft.csv` được truyền như một argv element nhưng công cụ báo “unknown option”.

**Phân tích:** Quoting đã giữ đúng shell boundary; lỗi còn ở **CLI option parser**. Nếu tool hỗ trợ, dùng `--`; nếu không, dùng path/flag contract khác. Test cả file mở đúng và status.

### 28.5. Case E — Tiếng Việt in thành mojibake

**Bối cảnh:** App đọc file `Báo cáo.txt` thành công nhưng CI log hiển thị `BÃ¡o cÃ¡o.txt`.

**Phân tích:** Có thể lỗi encode/decode stdout chứ không phải filesystem path. Kiểm tra exact bytes/codepoints và JSON parse trước khi chỉnh tên hoặc locale toàn hệ thống.

### 28.6. Case F — Hai tên Unicode trông giống nhau

**Bối cảnh:** Người dùng nhập `é.txt` nhưng hệ tạo tên dạng `e + combining acute`.

**Phân tích:** So `unicodedata.normalize`, path repr/codepoints và behavior thực của volume. Không ép hai tên cùng tồn tại trên mọi filesystem; nêu rõ app normalization contract.

### 28.7. Case G — Newline làm mất file khi dùng find/ls

**Bối cảnh:** Script Bash dùng `for f in $(ls)` và xử lý sai tên file chứa newline.

**Phân tích:** Ranh giới filename mất do command substitution/splitting. Dùng filesystem API hoặc NUL-delimited tools như `find -print0` với Bash `read -d ''` trên hệ hỗ trợ. Test phải so số file và exact names.

### 28.8. Case H — Windows reserved filename

**Bối cảnh:** Unit test cố tạo `CON.txt` và thất bại trên Windows nhưng pass trên một Unix filesystem.

**Phân tích:** Đây là quy tắc path của nền tảng, không nhất thiết bug ứng dụng. Phân loại expected reject/skip có lý do, giữ coverage riêng cho Windows-specific error behavior.

### 28.9. Case I — CI cwd khác laptop

**Bối cảnh:** Script tìm `./data/My Report.csv` khi chạy local, nhưng CI báo file missing.

**Phân tích:** Xác định `cwd` trong đúng CI step và root project, không mặc định `./` là script directory. Dùng path absolute tính từ known workspace hoặc `cwd` của subprocess có kiểm soát.

### 28.10. Case J — Ảnh hưởng của case sensitivity

**Bối cảnh:** Test tạo `Report.txt` và `report.txt` trên Linux, nhưng số file khác trên Windows/macOS volume.

**Phân tích:** Ghi case-sensitivity behavior của filesystem cụ thể. Nếu ứng dụng cam kết quản lý names cross-platform, thêm policy chống collisions hoặc expected rejection; không ép mọi OS tách case giống nhau.

### 28.11. Case K — Đường dẫn có dấu hai chấm

**Bối cảnh:** Ứng dụng tạo file `a:b.txt` trên Linux nhưng thất bại trên Win32 path APIs.

**Phân tích:** Colon có semantics drive/stream trên Windows và có thể không là filename literal; trên POSIX nó thường hợp lệ. Thử đúng OS, report platform constraint, không “xóa colon” âm thầm rồi mở tên khác.

### 28.12. Case L — Quoting đúng nhưng file ngoài sandbox

**Bối cảnh:** CLI dùng argument list đúng, nhưng user path `../private/config` khiến app đọc ngoài allowed root.

**Phân tích:** Đây là path traversal/authorization, không phải lỗi shell quoting. Test containment và symlink rules bằng dữ liệu giả trong temp root, dùng OS permissions và logic ứng dụng phù hợp.

### 28.13. Cách viết kết luận một case

Một kết luận tốt nên theo mẫu:

~~~text
Case: leading-dash
Input: "-draft.txt"
OS/shell: verified from test environment
Expected: CLI reads the sandbox file as positional path
Observed: argv preserved, CLI parser treated it as an option
Root cause layer: target CLI option parsing
Fix: use documented end-of-options behavior or path API
Regression: same file ID and content checked, status verified
~~~

Ví dụ là giả định, **không phải kết quả thực nghiệm đã chạy**. Một test report cần thay bằng evidence thực và không chứa path/token nhạy cảm.

### 28.14. Không nhầm sửa workaround với sửa root cause

Đổi `Q1 Report.csv` thành `Q1_Report.csv` có thể làm một bản test xanh nhưng không chứng minh script xử lý spaces đúng. Đặt mục tiêu test theo **hợp đồng tên tệp được hỗ trợ**, sửa argument handling rồi giữ case gây lỗi trong regression suite.

## 29. Bài tập tự kiểm tra có đáp án

Các câu hỏi tập trung vào **tầng gây lỗi** và test oracle cụ thể. Không cần chạy chương trình thật trên production.

### Bài tập A — Vì sao cần tên có dấu cách?

**Hỏi:** Một script xử lý `report.txt` thành công có chứng minh xử lý `Q1 Report.txt` đúng không?

**Đáp án:** Không. Nếu Bash expansion không quote, tên có space có thể thành nhiều arguments. Thêm test exact argv count/value và file content trong sandbox.

### Bài tập B — Dấu cách trong parent directory

**Hỏi:** Đã quote basename nhưng parent path `My Workspace` vẫn không quote. Test nào cần thêm?

**Đáp án:** Kiểm tra **toàn bộ path** có space trong directory cha, không chỉ filename. Dùng một string path hoàn chỉnh và quote ở nơi dùng hoặc API `Path`.

### Bài tập C — Hai dấu cách liên tục

**Hỏi:** Input `a  b.txt` bị ghi thành `a b.txt`. Test nào sẽ phát hiện?

**Đáp án:** So exact string/argv hoặc filename thực nhận và nội dung, không chỉ xác minh tool trả mã 0.

### Bài tập D — Tên có apostrophe

**Hỏi:** Tên `O'Brien.txt` có phải luôn bị cấm trên Linux/Windows không?

**Đáp án:** Không. Nó thường hợp lệ như dữ liệu filename. Điều cần sửa là source quoting/parser nếu script dựng literal không đúng; dùng biến/argument list để bảo toàn.

### Bài tập E — Bash expansion dấu `;`

~~~bash
value='a; echo SECOND'
printf '%s\n' "$value"
~~~

**Đáp án:** In một string; `;` trong value không tự trở thành command separator. Rủi ro command injection xuất hiện khi tái parse data như source qua `eval`/`bash -c`.

### Bài tập F — Filename có `*`

**Hỏi:** App yêu cầu mở literal file `a*b.txt` trên Linux; người viết bỏ quote `$file`. Lỗi gì?

**Đáp án:** Có thể pathname expansion thành nhiều files; quote `"$file"` hoặc dùng filesystem API. Nếu app thực sự nhận glob pattern, đó là API contract khác.

### Bài tập G — PowerShell `[draft].txt`

**Hỏi:** `Get-Item -Path $file` chọn nhầm file khi `$file='[draft].txt'`. Chọn gì?

**Đáp án:** Với cmdlet hỗ trợ, `-LiteralPath` bảo toàn literal pathname; thêm content oracle để chứng minh file đúng.

### Bài tập H — Filename bắt đầu `-`

**Hỏi:** Bash dùng `"$file"` nhưng CLI vẫn coi `-draft.txt` là flag. Vì sao?

**Đáp án:** Shell đã giữ boundary; lỗi do **CLI option parser**. Dùng `--` nếu tool hỗ trợ hoặc phương thức truyền path có contract khác, test đúng CLI.

### Bài tập I — Filename có newline

**Hỏi:** Vì sao `for f in $(ls)` làm mất boundary?

**Đáp án:** Command substitution, newline/word splitting/globbing làm danh sách tên không thể tái dựng. Dùng filesystem API hoặc NUL-delimited stream trên platform hỗ trợ.

### Bài tập J — Filename chứa NUL

**Hỏi:** Có cần test tạo một file tên chứa byte NUL thành công trên Linux không?

**Đáp án:** Không; filename component POSIX không thể chứa NUL. Expected outcome là từ chối rõ, không có file tạo ngoài ý muốn.

### Bài tập K — Unicode NFC/NFD

**Hỏi:** Hai string `é.txt` (NFC) và `e + combining acute` (NFD) có chắc tạo hai files khác nhau không?

**Đáp án:** Không. Phụ thuộc filesystem normalization/equivalence. Kiểm tra riêng từng dạng và quan sát collision behavior nếu use case cần.

### Bài tập L — Unicode hiển thị lỗi

**Hỏi:** App đọc tệp đúng nhưng terminal in `BÃ¡o cÃ¡o`. Nên sửa path tên tệp ngay không?

**Đáp án:** Chưa. Có thể là lỗi encoding/decoding stdout. Kiểm tra codepoints/bytes và filesystem readback trước khi đụng path.

### Bài tập M — Trên Windows file `a?b.txt`

**Hỏi:** Tại sao một test tạo tên này có thể fail mặc dù Linux pass?

**Đáp án:** `?` là ký tự bị cấm trong Win32 filename component thông dụng; không đánh dấu đây là regression của Linux behavior. Đặt expected rejection/skip có lý do trên Windows.

### Bài tập N — Windows path `C:foo`

**Hỏi:** `C:foo.txt` có giống `C:\foo.txt` không?

**Đáp án:** Không. Dạng thứ nhất là drive-relative trong Windows path grammar; dạng thứ hai là path tuyệt đối trong root drive C. Dùng resolver/Path API và test đúng cwd/drive.

### Bài tập O — Windows UNC

**Hỏi:** Path `\\server\share\Báo cáo.txt` fail có chắc là lỗi quoting?

**Đáp án:** Không. Có thể lỗi DNS/network/share/ACL/credentials. Trước tiên xác minh correct escaped path và tool parser, rồi kiểm tra share access trong môi trường được phép.

### Bài tập P — Windows long path

**Hỏi:** Gắn `\\?\` vào mọi string path là giải pháp luôn đúng không?

**Đáp án:** Không. Prefix có semantics Windows riêng, ứng dụng/OS/filesystem còn điều kiện long-path support. Test đúng API và không tự thêm prefix vô điều kiện.

### Bài tập Q — File case conflict

**Hỏi:** `Report.txt` và `report.txt` có chắc độc lập trên macOS/Windows không?

**Đáp án:** Không. Tùy filesystem/volume/directory case sensitivity. Test behavior thực và thiết kế policy chống collision nếu cần cross-platform.

### Bài tập R — CWD trong CI

**Hỏi:** App nhận `./data/Q1 Report.csv`, chạy ở cwd khác thì mở file nào?

**Đáp án:** Relative path được giải theo cwd của process chạy app, không mặc định theo thư mục script. Test nên đặt cwd rõ hoặc dùng path absolute dưới sandbox.

### Bài tập S — PowerShell native args

**Hỏi:** `Start-Process -ArgumentList @('--input','Q1 Report.txt')` luôn bảo toàn exact argv?

**Đáp án:** Không thể coi là bảo đảm chung, vì phiên bản/API có thể ghép thành command-line string và target parse khác. Dùng argv inspector/ArgumentList API phù hợp.

### Bài tập T — CMD dấu chấm than

**Hỏi:** Filename `a!b.txt` có thể bị biến đổi ở batch nào?

**Đáp án:** Khi delayed expansion `!VAR!` được bật hoặc code CMD parse giá trị theo cách làm `!` có ý nghĩa. Test cụ thể khi `EnableDelayedExpansion`/`DisableDelayedExpansion`.

### Bài tập U — Dấu `--`

**Hỏi:** Dấu `--` có tự bảo vệ mọi file path trong mọi CLI không?

**Đáp án:** Không. Đây là quy ước của nhiều CLI parsers nhưng không phải mọi tool. Nó cũng không bảo vệ path traversal hoặc quyền filesystem.

### Bài tập V — TempDirectory

**Hỏi:** Vì sao test dùng `TemporaryDirectory` thay vì `/tmp/test` cố định?

**Đáp án:** Tạo vùng dữ liệu riêng, giảm collision và nguy cơ ghi/xóa file có trước; cleanup gắn với lifecycle của test. Vẫn cần giữ mọi filename input trong vùng được quản lý.

### Bài tập W — Tệp đọc nhầm nhưng size bằng nhau

**Hỏi:** App mở file A thay B, cả hai cùng 10 bytes. Test chỉ so `stat().st_size` có bắt lỗi không?

**Đáp án:** Không chắc. Ghi case-specific content, so bytes hoặc identity theo contract; không lấy size làm bằng chứng duy nhất.

### Bài tập X — Mã thoát của pipeline

**Hỏi:** Reader trả 7, formatter cuối pipeline trả 0; script dùng status pipeline mặc định rồi báo success.

**Đáp án:** Có thể mất lỗi reader. Trên Bash, chụp `PIPESTATUS` ngay sau pipeline hoặc dùng `pipefail` theo contract; kiểm tra file output/JSON hợp lệ.

### Bài tập Y — Skip toàn bộ lỗi OSError

**Hỏi:** Vì sao `except OSError: skipTest("unsupported")` trong mọi test filename là cách xấu?

**Đáp án:** Nó có thể che bug permission/path handling đáng sửa. Chỉ skip điều kiện không hỗ trợ đã xác định, còn lỗi ngoài dự kiến phải fail và được báo rõ.

### Bài tập Z — Test nào mới chứng minh end-to-end?

**Hỏi:** Inspector nhận đúng một argv Unicode, nhưng CLI chọn sai file. Test đã pass chưa?

**Đáp án:** Chưa. Inspector chỉ kiểm tra argument transport. End-to-end cần CLI option behavior, cwd/path resolution, file content/identity, mã thoát và side effects đúng phạm vi.

### 29.1. Bảng Đúng/Sai

| Nhận định | Đúng/Sai | Lý do |
| --- | --- | --- |
| “Bỏ quote biến Bash chỉ lỗi khi tên có space” | Sai | Còn globbing, tab/newline và nhiều case |
| “`"$path"` giúp giữ một word từ parameter expansion” | Đúng | Tránh splitting/globbing thông thường |
| “Dấu `;` từ Bash variable tự tạo command mới” | Sai | Không tự reparse thành syntax |
| “`eval` có thể biến dữ liệu thành code shell” | Đúng | Thêm tầng parse |
| “PowerShell `-Path` luôn xử lý literal filename” | Sai | Cmdlet có wildcard semantics |
| “`-LiteralPath` tự ngăn path traversal” | Sai | Không thay authorization |
| “File bắt đầu `-` có thể bị CLI hiểu là option” | Đúng | Option parser của tool |
| “Mọi CLI hỗ trợ `--`” | Sai | Phụ thuộc contract |
| “Tên file POSIX có thể chứa newline” | Đúng | Nếu filesystem/API hỗ trợ |
| “Tên file POSIX có thể chứa NUL” | Sai | NUL terminator không hợp lệ |
| “`ls` output là format filename list an toàn” | Sai | Newline/escaping ambiguity |
| “NUL separator phù hợp vì filename POSIX không chứa NUL” | Đúng | Giữ record boundary |
| “Windows thông dụng cho phép literal `?` trong filename” | Sai | Win32 pathname thường cấm |
| “`C:foo` và `C:\foo` giống nhau” | Sai | Drive-relative vs absolute |
| “Mọi Win32 path dài xử lý được bằng `\\?\`” | Sai | API/filesystem/app có điều kiện |
| “Một emoji hiển thị ô vuông chứng minh path hỏng” | Sai | Có thể do font |
| “UTF-8 bytes và Windows UTF-16 API là cùng một biểu diễn” | Sai | Encoding khác |
| “NFC/NFD luôn là hai filenames riêng trên mọi FS” | Sai | Normalization/case behavior tùy FS |
| “Case sensitivity phải được test trên volume thực” | Đúng | Không suy cứng từ tên OS |
| “Test path nên dùng sandbox riêng” | Đúng | Giảm collision và tác động ngoài |
| “File tồn tại khi check thì chắc mở được khi use” | Sai | Permission và TOCTOU |
| “Filename đọc đúng nhưng stdout encoding sai là có thể xảy ra” | Đúng | Tầng hiển thị khác tầng FS |
| “`shell=False` tự bảo đảm target CLI dùng path đúng” | Sai | CLI parser/cwd còn |
| “Process trả 0 tự chứng minh mở đúng file” | Sai | Cần content oracle |
| “SKIP vì platform limitation là bằng chứng test pass” | Sai | Là trường hợp chưa thử |
| “Đúng argv chỉ là một phần của kiểm thử end-to-end” | Đúng | Cần actual file và side effects |

## 30. Checklist kiểm thử đường dẫn khó trước khi triển khai

- [ ] Tôi đã xác định hệ điều hành, filesystem, runtime và shell được hỗ trợ?
- [ ] Tôi phân biệt **path string**, **shell word**, **process argument** và **file thực**?
- [ ] Tôi đã xác định nguồn path: CLI, config, env, request, directory scan hay stdin?
- [ ] Tôi hiểu quoting là theo parser của Bash/PowerShell/CMD chứ không có một escape chung?
- [ ] Tôi có ít nhất một case baseline `report.txt`?
- [ ] Tôi đã thử basename có space: `Q1 Report.txt`?
- [ ] Tôi đã thử parent directory có space: `My Workspace/Báo cáo.txt`?
- [ ] Tôi đã thử multiple spaces và leading/trailing spaces trong phạm vi OS cho phép?
- [ ] Tôi đã thử apostrophe trong tên file?
- [ ] Tôi đã thử double quotes với điều kiện platform hỗ trợ?
- [ ] Tôi đã thử tên có dấu `[`, `]`, `*`, `?` ở nơi hợp lệ?
- [ ] Tôi phân biệt input literal filename với glob pattern?
- [ ] Tôi đã thử filename bắt đầu `-` và CLI end-of-options behavior?
- [ ] Tôi đã thử dấu `;`, `&`, `$`, `%` và `!` theo parser relevant?
- [ ] Tôi hiểu text `$(...)` trong Bash variable không tự thực thi lệnh?
- [ ] Tôi không dùng `eval`, `Invoke-Expression` hoặc `cmd /c` để “sửa” quoting?
- [ ] Tôi đã kiểm tra Bash `"$var"` khi truyền path literal?
- [ ] Tôi đã kiểm tra Bash `"${args[@]}"` khi chuyển nhiều arguments?
- [ ] Tôi đã kiểm tra Bash `"$@"` khi viết wrapper?
- [ ] Tôi không parse danh sách filename từ `ls` output theo whitespace/newline?
- [ ] Khi cần xử lý filename có newline trên POSIX, tôi dùng NUL delimiter hoặc filesystem API?
- [ ] Tôi biết filename POSIX không chứa NUL?
- [ ] Tôi không áp dụng `read -d` hoặc Bash arrays cho mọi POSIX sh?
- [ ] Với PowerShell cmdlets, tôi kiểm tra `-LiteralPath` khi muốn pathname literal?
- [ ] Tôi phân biệt PowerShell cmdlet parameter binding với native argument passing?
- [ ] Tôi đã test empty arguments/embedded quotes trên đúng PowerShell version?
- [ ] Tôi không xem `Start-Process -ArgumentList` là đảm bảo tuyệt đối các argv boundaries?
- [ ] Tôi biết Windows batch/CMD có percent/delayed expansion khác Bash?
- [ ] Tôi đã thử filename chứa `!` khi batch dùng delayed expansion?
- [ ] Tôi không giả định `.cmd`/`.bat` là native executable không qua CMD?
- [ ] Tôi dùng executable path và arguments riêng, không ghép command source string?
- [ ] Tôi có argv inspector hoặc test oracle để đo đúng số lượng và từng argument?
- [ ] Tôi đã so exact values thay vì chỉ in command line đẹp mắt?
- [ ] Tôi đã thử empty string, missing field và null theo schema?
- [ ] Tôi đã kiểm tra CLI option parser khi tên file bắt đầu dấu `-`?
- [ ] Tôi đã dùng `Path`/filesystem API để ghép và mở path đúng OS?
- [ ] Tôi phân biệt relative path, absolute path, cwd và script directory?
- [ ] Tôi không giả định `C:foo` bằng `C:\foo` trên Windows?
- [ ] Tôi hiểu UNC paths cần network/share permissions, không chỉ quote?
- [ ] Tôi không tự thêm prefix `\\?\` vào mọi Windows path?
- [ ] Tôi đã test Windows reserved names và forbidden characters theo expected rejection?
- [ ] Tôi đã xét trailing period/space behavior trên Windows khi cần?
- [ ] Tôi đã xét tên file quá dài theo actual filesystem/API limit?
- [ ] Tôi đã thử tiếng Việt có dấu thật, CJK và emoji?
- [ ] Tôi đã kiểm tra NFC/NFD, không cho rằng hai dạng luôn độc lập trên mọi FS?
- [ ] Tôi đã thử mixed-case filenames trên volume hỗ trợ?
- [ ] Tôi không dùng `lower()`/`casefold()` như chuẩn so path duy nhất cho mọi OS?
- [ ] Tôi đã phân biệt lỗi encoding stdout với lỗi filesystem path?
- [ ] Tôi đã xem locale/console encoding khi ký tự Unicode hiện sai?
- [ ] Tôi không dựa vào hình glyph/font như test oracle duy nhất?
- [ ] Tôi đã kiểm tra text UTF-8 và bytes nếu ứng dụng yêu cầu giữ chính xác?
- [ ] Tôi dùng JSON/repr có escape để xem newline và các ký tự vô hình?
- [ ] Tôi biết `Path.exists()` không thay thế xử lý lỗi ở operation thật?
- [ ] Tôi đã xét symlink, Windows reparse points và mount namespace nếu liên quan?
- [ ] Tôi không dùng string prefix để chứng minh path nằm trong trusted root?
- [ ] Tôi đã test path traversal bằng dữ liệu giả trong sandbox, không đụng file thật?
- [ ] Tôi đã kiểm tra permissions của process mà không tự nâng quyền?
- [ ] Tôi có test file missing, directory thay file và permission failure khi phù hợp?
- [ ] Tôi đã đặt nội dung case ID khác nhau để phát hiện mở nhầm file?
- [ ] Tôi có assertion cho exit code, stdout/stderr và result schema?
- [ ] Tôi không để Bash pipeline status che mất lỗi producer?
- [ ] Tôi phân biệt FAIL thật với SKIP do nền tảng không hỗ trợ?
- [ ] Tôi không nuốt mọi `OSError` để làm xanh test?
- [ ] Tôi dùng `TemporaryDirectory` hoặc sandbox riêng do test sở hữu?
- [ ] Tôi không chạy `rm -rf`/`Remove-Item -Recurse` trên đường dẫn người dùng nhập?
- [ ] Tôi tránh dữ liệu nhạy cảm/secret trong argv, test filenames và CI logs?
- [ ] Tôi có ghi OS/runtime/filesystem/shell phiên bản để tái hiện?
- [ ] Tôi đã thử trong CI trên đúng OS/platform mà sản phẩm hỗ trợ?
- [ ] Tôi phân biệt Linux container test với native Windows filesystem test?
- [ ] Tôi đã kiểm tra test khi checkout project vào workspace path có spaces?
- [ ] Tôi có regression test riêng cho mỗi case từng thất bại?
- [ ] Tôi đã kiểm tra kết quả nghiệp vụ và không có side effects ngoài sandbox?
- [ ] Tôi có thể chỉ ra lỗi thuộc shell, argv, CLI parser, filesystem, encoding hay authorization?

### 30.1. Sơ đồ quyết định khi một path có ký tự khó bị lỗi

~~~text
Input path (Unicode / spaces / special characters)
                     |
                     v
           Path được phép theo schema?
                   /   \
                 No     Yes
                 |       |
           Reject rõ    v
              ràng    Shell/source có parse lại data?
                        /   \
                      Yes    No
                      |      |
               Sửa quoting/  v
               API boundary  Đúng argv ở process đích?
                               /  \
                             No    Yes
                             |      |
                      Fix caller    v
                                  CLI hiểu path là file hay option/glob?
                                         /  \
                                       Sai   Đúng
                                       |      |
                                  Fix CLI     v
                                  contract   Filesystem mở đúng object?
                                              /  \
                                            No    Yes
                                            |      |
                                   Fix cwd/OS/   v
                                   mount/path   Đúng bytes/content/status?
                                                  /  \
                                                No    Yes
                                                |      |
                                           Fix encoding  PASS trong scope
                                           /business     đã kiểm thử
~~~

### 30.2. Bảng điều kiện kết luận

| Kết luận | Điều tối thiểu phải chứng minh |
| --- | --- |
| **Đường dẫn được truyền nguyên vẹn** | Exact argv count/value, không mất space/Unicode |
| **Đường dẫn được diễn giải đúng** | CLI không nhầm option/glob, cwd/root đúng |
| **File đúng được mở** | File identity/case content, không bị mount/symlink redirect ngoài policy |
| **Ký tự được giữ đúng** | Text/bytes Unicode theo encoding contract |
| **Workflow thành công** | Exit status, output schema, không có side effects ngoài phạm vi |
| **Hỗ trợ cross-platform** | Test evidence trên từng platform đã công bố, skips rõ |

### 30.3. Quy tắc nhớ nhanh

1. **Giữ input là dữ liệu:** không ghép path thành code của shell rồi parse lại.
2. **Dùng giao diện có cấu trúc:** array/argv, `-LiteralPath` hoặc filesystem APIs.
3. **Đo kết quả thật:** không suy từ dòng lệnh hiển thị; kiểm tra argument, file content và mã thoát.
4. **Thừa nhận khác biệt hệ điều hành:** POSIX filenames, Windows reserved names, Unicode normalization và case behavior không hoàn toàn giống nhau.
5. **Test trong sandbox trước:** chỉ mở/ghi tệp tạm do phép thử sở hữu, cleanup có giới hạn, không cần quyền cao.

**Kết luận:** kiểm thử **đường dẫn có khoảng trắng, ký tự đặc biệt hoặc Unicode** là kiểm thử **ranh giới giữa shell, argument parser, filesystem và encoding**, không chỉ “thử đặt tên file lạ”. Bash cần quoted expansions, arrays và NUL-delimited filenames khi phù hợp; PowerShell cần phân biệt `-Path` với `-LiteralPath` và kiểm tra native arguments theo phiên bản; CMD/batch có quy tắc percent/delayed expansion riêng. Trong Python và các ngôn ngữ có process API, ưu tiên truyền **executable cùng từng argument** và dùng filesystem APIs để xác minh file thực. Một bộ test an toàn cần có ma trận các case hợp lệ/không hợp lệ theo OS, fixture trong `TemporaryDirectory`, phép so chính xác bytes/content, status/stdout/stderr, kiểm tra Unicode NFC/NFD và kết quả CI đa nền tảng. Khi lỗi xuất hiện, hãy chỉ ra **tầng mất ranh giới hoặc thay đổi nghĩa path**, sửa tại tầng đó và giữ regression test; đây là nền tảng để tự động hóa shell và môi trường hệ điều hành đáng tin cậy.
