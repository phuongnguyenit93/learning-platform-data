# Khác biệt giữa công cụ GNU và BSD

Bạn viết một script Bash trên Ubuntu:

```bash
sed -i 's/debug=false/debug=true/' settings.conf
stat -c '%s' settings.conf
date -d 'tomorrow' '+%Y-%m-%d'
```

Ba câu lệnh có thể hoạt động trên hệ có **GNU sed, GNU coreutils**. Nhưng khi đồng nghiệp chạy trên macOS, script có thể báo lỗi cách dùng `-i`, không hiểu định dạng `stat -c` và từ chối `date -d`. Nguyên nhân không hẳn là Bash hoặc file cấu hình: **những tiện ích cùng tên có các phiên bản GNU/BSD với tập tùy chọn khác nhau**.

Trong chương **Tính di động** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giúp bạn xây script có thể dự đoán được giữa Linux, macOS, FreeBSD, môi trường Windows qua WSL và CI. Nội dung kết hợp kiến thức shell, đường dẫn, quoting, biến môi trường, `PATH`, luồng stdin/stdout/stderr, pipeline và mã thoát. Khi dùng PowerShell trên Windows, cần nhớ những lệnh tên giống Unix có thể là **cmdlet hoặc alias**, không phải executable GNU/BSD.

**Sau bài học, bạn có thể:**

- Phân biệt **GNU userland**, **BSD userland**, **POSIX utilities**, shell và hệ điều hành.
- Xác định một script đang phụ thuộc vào **extension của implementation** thay vì tính năng chuẩn.
- Nhận diện khác biệt của `sed`, `grep`, `find`, `stat`, `date`, `readlink`, `sort`, `xargs`, `tar` và các utility thông dụng.
- Sử dụng **portable subset** khi hợp lý, hoặc kiểm tra capability và ghi rõ dependency GNU/BSD.
- Xử lý filename chứa dấu cách, newline, dấu gạch đầu, encoding, locale và exit code an toàn.
- Thiết kế **test matrix** để kiểm script trên hệ đích thay vì chỉ dựa vào tên OS.

> Các ví dụ thay file chỉ dành cho **file thử do bạn sở hữu**. Không sao chép lệnh `sed -i`, `rm`, `find -exec` hoặc lệnh ghi đè vào dữ liệu production trước khi đọc và kiểm soát tác dụng phụ.

## 1. GNU và BSD không phải hai tên gọi của Bash

**GNU** là dự án phát triển nhiều tiện ích và thư viện, bao gồm GNU coreutils, GNU sed, GNU grep, GNU findutils. **BSD** là họ hệ điều hành và hệ sinh thái mã nguồn với các triển khai tiện ích như `sed`, `grep`, `find`, `stat`, `date`. macOS dùng nhiều công cụ có nguồn gốc BSD, nhưng **không phải tất cả command có sẵn trên macOS đều là BSD**.

Một hệ Linux thường dùng GNU utilities, song không bắt buộc: container tối giản có thể dùng BusyBox; hệ Linux khác có thể cài toybox hoặc các implementation khác. Một máy macOS có thể cài **GNU coreutils** cạnh tiện ích hệ thống. Cùng một tên `sed` hoặc `date` có thể trỏ đến executable khác khi `PATH` thay đổi.

**Bash là shell**, còn `sed`/`find`/`date` thường là chương trình ngoài. Cài Bash mới hơn không tự cập nhật BSD `sed` thành GNU `sed`.

## 2. POSIX là hợp đồng tối thiểu, không phải tên một bộ tiện ích

POSIX mô tả giao diện và hành vi được chuẩn hóa cho một tập shell và utilities. Khi một tính năng được POSIX quy định, nó có cơ hội hoạt động trên nhiều hệ tương thích hơn. **GNU và BSD thường bổ sung options ngoài phần chuẩn**.

Một hướng tư duy:

| Cấp độ | Ví dụ | Tính di động |
| --- | --- | --- |
| Ngữ nghĩa utility thuộc chuẩn áp dụng | `grep -E`, `sort -n` | Thường tốt trên hệ hỗ trợ chuẩn tương ứng |
| Extension phổ biến của GNU/BSD | `find -print0` và `xargs -0` | Rất hữu dụng nhưng không thuộc mọi phiên bản POSIX lịch sử |
| Extension phụ thuộc implementation | GNU `find -printf` | Cần xác minh chương trình cụ thể |
| Shell-specific syntax | Bash arrays, `[[ ... ]]` | Không phải POSIX `sh` |
| OS-specific API | Linux `/proc`, Windows PowerShell cmdlets | Cần nhánh nền tảng |

Phiên bản POSIX và các công cụ mới có thể bổ sung tính năng theo thời gian. Vì vậy **đừng tuyên bố một flag “POSIX” chỉ vì thấy nó trên Linux và macOS**; cần xác định chuẩn/phiên bản hoặc kiểm tài liệu của hệ đích.

## 3. Tên hệ điều hành không đủ để xác định implementation

```mermaid
flowchart TD
    A["Script gọi sed / find / date"] --> B["Shell tra cứu tên qua PATH"]
    B --> C{"Executable thực tế?"}
    C --> D["GNU implementation"]
    C --> E["BSD implementation"]
    C --> F["BusyBox / Toybox / khác"]
    D --> G["Options, output, exit status"]
    E --> G
    F --> G
    G --> H["Kết quả của script"]
```

Ngay trên một máy Linux, `find` có thể là GNU findutils nhưng `awk` là mawk, `sh` là dash, còn `sed` đến từ BusyBox trong một container. Trên macOS có thể có `gsed` hoặc `gdate` do người dùng cài.

**Điểm quyết định là chương trình được shell thực sự tìm thấy tại thời điểm chạy.** Nói “máy này là macOS nên date chắc chắn BSD” là cách dự đoán yếu nếu môi trường đã tùy biến `PATH`.

## 4. Kiểm executable đang chạy trước khi đoán cú pháp

Trong Bash:

```bash
type -a sed
type -a grep
type -a find
command -v date
```

`type -a` là tiện ích/builtin của Bash cho phép xem nhiều kết quả trùng tên, alias, function hoặc executable. `command -v` là cách tra cứu command có tính di động tốt hơn, nhưng **đầu ra có thể là builtin/function/alias**, không phải luôn một absolute path.

Trong PowerShell:

```powershell
Get-Command sed, grep, find, date -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Windows PowerShell có thể có aliases/cmdlets tên giống một số lệnh Unix, trong khi `sed.exe` nếu tồn tại là native executable. Cần nhìn **CommandType** và **Source**, không suy đoán bằng tên.

Nếu script phải gọi đúng GNU implementation đã cài, hãy dùng path đáng tin hoặc tên riêng như `gsed` khi đã xác minh, thay vì âm thầm thay mọi `sed` trong `PATH` toàn máy.

## 5. `--version` là gợi ý GNU, không phải phép kiểm chuẩn chung

Một số GNU utilities hỗ trợ:

```bash
sed --version
sort --version
date --version
```

Nhưng những flags ấy **không phải giao diện bắt buộc cho BSD/POSIX utilities**. Một command BSD có thể báo illegal option; một wrapper có thể hỗ trợ `--version` khác GNU.

Một vài hệ dùng `-V`, `-v` hoặc `--help` nhưng ý nghĩa không thống nhất. **Đừng chạy cả chuỗi probes rồi parse text version bằng quy tắc tự suy đoán** trong workflow nhạy cảm.

Nếu cần quyết định chạy một tính năng, nên **thử đúng capability trên dữ liệu giả trong môi trường tạm** và kiểm exit code/output. Khi nhánh tương thích phức tạp, ghi rõ dependency, ví dụ “yêu cầu GNU sed ≥ phiên bản đã kiểm thử”, để việc fail sớm có thông điệp cụ thể.

## 6. So sánh GNU và BSD: bản đồ lỗi thường gặp

| Utility | Extension/điểm khác | Kết quả thường thấy |
| --- | --- | --- |
| `sed` | `-i` với/không có suffix backup | File thử không được sửa; parser báo thiếu argument |
| `grep` | `-P`, GNU-only flags ở một số phiên bản | Illegal option hoặc regex sai |
| `find` | `-printf`, `-maxdepth`/`-mindepth` | Predicate không hỗ trợ |
| `stat` | GNU `-c FORMAT` vs BSD `-f FORMAT` | Lỗi option hoặc output sai |
| `date` | GNU `-d` vs các lựa chọn BSD | Không parse ngày như dự định |
| `readlink` | `-f` canonicalization | Không có option trong một số BSD/macOS |
| `sort` | `-V`/`-h` và locale behavior | Thứ tự không tương thích |
| `xargs` | `-r`, handling empty input | Có thể gọi command dù input rỗng |
| `tar` | GNU tar vs bsdtar/libarchive extensions | Flag/format/extract khác |
| `ls` | GNU `--color` vs BSD `-G` | Lỗi option hoặc màu không hiện |
| `sha256sum` | Tên công cụ trên GNU vs BSD/macOS | `command not found` |

Đây là **mẫu khác biệt thường gặp**, không phải bảng cam kết mọi bản BSD có cùng tính năng. **Kiểm đúng implementation và version mục tiêu** trước khi đưa một extension vào script dùng chung.

## 7. Chiến lược chọn thiết kế: portable subset hay explicit dependency?

Có hai lựa chọn hợp lệ:

1. **Portable subset**: dùng cú pháp chuẩn chung, ví dụ thay `find -printf` bằng `find -exec ...` khi thỏa nhu cầu.
2. **Explicit dependency**: chủ đích dùng GNU `sed`, GNU `date` và yêu cầu môi trường có các công cụ đó, kiểm ngay lúc khởi động.

Không có lựa chọn nào luôn tốt hơn. Với script nhỏ chạy trên nhiều máy macOS/Linux không do bạn quản lý, portable subset thường phù hợp. Với hệ CI/container được đóng gói và kiểm soát hoàn toàn, dùng GNU extensions **có dependency được pin** có thể rõ ràng và đơn giản hơn.

Tránh cách thứ ba: **đoán xem hệ nào rồi dùng option khác theo cảm tính**, không thử đầu ra hoặc kiểm capability. Đây là nguyên nhân phổ biến khiến script chạy đúng trên laptop nhưng sai trên CI.

## 8. `sed -i`: khác biệt nổi bật nhất

Một ví dụ hay gặp trên GNU sed:

```bash
# Chỉ sử dụng với file thử, không chạy trên config quan trọng:
sed -i 's/old/new/g' ./example.txt
```

Trong GNU sed, `-i` thường có **suffix backup tùy chọn** được gắn trực tiếp với option. BSD sed trên macOS thường **đòi một argument suffix** sau `-i`, kể cả khi suffix là chuỗi rỗng.

| Cú pháp | GNU sed phổ biến | BSD sed của macOS phổ biến |
| --- | --- | --- |
| `sed -i 's/a/b/' file` | Sửa tại chỗ không tạo backup | Thường không hoạt động như dự kiến |
| `sed -i '' 's/a/b/' file` | Có thể hiểu `''` là tên file khác và báo lỗi | Sửa không backup |
| `sed -i.bak 's/a/b/' file` | Sửa và tạo file `.bak` | Thường cũng hỗ trợ |
| `sed 's/a/b/' file > output` | Đọc input, ghi stdout | Đọc input, ghi stdout |

**Hãy kiểm phiên bản thật và thử trên file giả** trước khi phụ thuộc vào bất cứ ô nào. `-i` không phải giải pháp portable cổ điển của POSIX sed, và hành vi với symlink, hard link, file metadata hay lỗi ghi có thể khác nhau.

## 9. `sed -i.bak`: điểm giao hữu ích nhưng không miễn kiểm thử

Một cách nhiều GNU/BSD sed cùng hỗ trợ là suffix backup **dính liền** với `-i`:

```bash
# Chuẩn bị file demo do bạn sở hữu; ghi file sẽ xảy ra:
printf 'mode=old\n' > ./demo-sed.txt
sed -i.bak 's/mode=old/mode=new/' ./demo-sed.txt
```

Sau đó có thể xuất hiện:

```text
demo-sed.txt       -> mode=new
demo-sed.txt.bak   -> mode=old
```

Nhưng cần xác nhận cả hai file và **không tự động xóa backup** cho đến khi nội dung mới được validate. Đây là một **cách dùng chung phổ biến**, không là lời hứa cho mọi BSD variant/phiên bản. Suffix backup tránh một số khác biệt cú pháp, nhưng **không giải quyết** quyền ghi, symlink, race condition, encoding và preserving metadata.

Đối với dữ liệu quan trọng, nên tạo backup có quản lý, thử trên bản copy và có rollback rõ ràng.

## 10. Khi cần cực kỳ portable: `sed` phát ra stdout

Một luồng thay thế dữ liệu có thể không dùng `-i`:

```bash
#!/bin/sh
set -eu

input=./demo-settings.conf
tmp=$(mktemp "./demo-settings.conf.XXXXXX") || exit 1
trap 'rm -f "$tmp"' EXIT HUP INT TERM

sed 's/^debug=false$/debug=true/' "$input" > "$tmp"
mv "$tmp" "$input"
trap - EXIT HUP INT TERM
```

Mẫu là **minh họa cho file thử**: `mktemp` không thuộc mọi môi trường POSIX cũ nhưng có trong nhiều hệ GNU/BSD hiện đại. Đặt file tạm **cùng thư mục** giúp giảm rủi ro rename khác filesystem. Tên file và đường dẫn bắt đầu `./` giảm nguy cơ bị hiểu nhầm là option.

**Giới hạn:** thay file bằng rename có thể đổi owner, mode, ACL, xattrs, hard-link relationships; trong tình huống bị signal, trap không thay thế giao dịch filesystem. Khi metadata/bảo đảm ghi quan trọng, dùng API có hỗ trợ atomic replace, preserving metadata và fsync theo policy. Đừng coi ví dụ là công cụ production hoàn chỉnh.

## 11. `sed -E` và `-r`: chọn cú pháp regex có chủ đích

GNU sed hỗ trợ `-r` và `-E` cho extended regular expressions; BSD sed thường hỗ trợ `-E` nhưng không nhất thiết hỗ trợ `-r`.

```bash
printf '%s\n' 'item-123' |
    sed -E 's/^item-([0-9]+)$/number=\1/'
```

Trong GNU/BSD hiện đại, `-E` là lựa chọn thực tế có độ tương thích cao. Tuy nhiên các bản sed cũ và các mức chuẩn POSIX khác nhau có thể không hỗ trợ giống nhau. Với script nhắm tới POSIX sh/utilities rất cũ, dùng **basic regular expressions (BRE)** khi đáp ứng bài toán, hoặc ghi rõ cần `sed -E`.

Trong replacement của sed, `\1` tham chiếu nhóm capture (khi regex/group syntax hỗ trợ), không phải cú pháp `$1` của Bash. Hai lớp cú pháp này khác nhau.

## 12. `sed` và xử lý newline, escape, pattern space

Ngay cả khi flag giống nhau, regex và escape cần kiểm:

```bash
printf '%s\n' 'a b' |
    sed 's/ /_/g'
```

Đây là substitution đơn giản thường ổn định. Nhưng các extension xử lý `\n` trong replacement, `\t`, GNU address `0,/regex/` hoặc `-z` có thể không có tương đương hoàn toàn ở BSD sed.

**Không mang một script sed phức tạp qua hai môi trường mà chỉ đổi `-i` rồi kết luận portable.** Hãy tạo fixtures có:

- Dòng đầu và dòng cuối không kết thúc newline.
- UTF-8 với ký tự tiếng Việt.
- Nhiều dòng, ký tự backslash và ampersand `&` trong replacement.
- File rỗng, file chỉ có một dòng và input lớn.

Trong sed replacement, `&` thường có nghĩa toàn bộ đoạn match; muốn ghi literal ampersand cần escape đúng. Cách shell quote regex và cách sed parse replacement là **hai tầng riêng**.

## 13. Lệnh `grep`: grep cơ bản, ERE và PCRE

`grep` có những chế độ cần phân biệt:

| Dạng | Ý nghĩa chung | Tính di động |
| --- | --- | --- |
| `grep 'regex'` | Basic regular expressions | Phổ biến |
| `grep -E 'regex'` | Extended regular expressions | Tương thích tốt trên GNU/BSD |
| `grep -F 'literal'` | Tìm chuỗi cố định | Tương thích tốt |
| `grep -P 'regex'` | Perl-compatible regular expression (nếu hỗ trợ) | **Không phổ quát**, cần kiểm |

Ví dụ đơn giản:

```bash
printf '%s\n' 'alpha-10' 'beta-20' |
    grep -E '^[[:alpha:]]+-[[:digit:]]+$'
```

Class `[[:alpha:]]` và `[[:digit:]]` có ngữ nghĩa theo locale/implementation; nếu cần xử lý ASCII ổn định, có thể chọn `LC_ALL=C` theo hợp đồng dữ liệu.

Trên một số BSD/macOS, `grep -P` không sẵn có. Nếu mẫu cần lookbehind/lookahead hoặc PCRE, hãy **yêu cầu và kiểm thư viện/tool hỗ trợ**, hoặc viết parser bằng ngôn ngữ phù hợp, thay vì giả định `grep` nào cũng hiểu.

## 14. `grep` exit code: 0, 1 và lỗi thực sự

`grep` thường dùng:

- `0`: có ít nhất một match.
- `1`: không có match (không nhất thiết lỗi).
- Giá trị lớn hơn `1`: lỗi theo implementation, thường là `2`.

Ví dụ:

```bash
if printf '%s\n' alpha beta | grep -Fq 'gamma'; then
    printf '%s\n' 'Found'
else
    rc=$?
    if [ "$rc" -eq 1 ]; then
        printf '%s\n' 'No match'
    else
        printf 'grep failed with status %s\n' "$rc" >&2
        exit "$rc"
    fi
fi
```

Trong script có `set -e`, việc `grep` không tìm thấy có thể khiến script dừng nếu đặt ở context không được miễn trừ. **Không tự đổi mọi exit code 1 thành lỗi nghiêm trọng**, cũng không nuốt mọi lỗi bằng `|| true` nếu script cần phân biệt file bị thiếu với không có match.

## 15. `grep -r`, `-R`, `--include` và filename đặc biệt

Recursive grep và cách theo symbolic links có những khác biệt giữa phiên bản/option. GNU grep có các extension như `--include`/`--exclude`/`--exclude-dir`; tính năng tương tự có thể tồn tại ở một số BSD grep nhưng **không đủ để coi là POSIX subset**.

Nếu chỉ cần xử lý một tập file đã biết, **đưa danh sách file tường minh** an toàn hơn việc grep qua mọi thư mục. Khi cần duyệt cây theo policy, hãy dùng `find` rồi `-exec` hoặc một script ngôn ngữ cao hơn để kiểm paths, symlink, errors và size.

Đừng parse output của `grep -r` bằng cách đơn giản cắt tại dấu `:` nếu filename có dấu `:`, newline hoặc dữ liệu chứa dấu phân cách. Với data pipeline, cần **record protocol** đáng tin cậy (null-delimited nếu tool hỗ trợ, hoặc API filesystem).

## 16. `find -printf` là một extension GNU thường gây lỗi trên BSD

Trong GNU find, mẫu sau có thể in đường dẫn và size:

```bash
# GNU findutils; không phải lệnh portable:
find ./demo-tree -type f -printf '%p %s bytes\n'
```

BSD find phổ biến không hỗ trợ `-printf`, nên script có thể dừng với lỗi predicate. Thay vì dùng cú pháp formatter của find, khi cần chỉ **liệt kê path**:

```bash
find ./demo-tree -type f -print
```

`-print` có độ tương thích rộng. Nhưng output dùng newline **không biểu diễn filename chứa newline một cách không nhập nhằng**. Để xử lý file thực sự, ưu tiên `-exec` hoặc null delimiter nếu cả hai utilities hỗ trợ.

Đối với mỗi file cần metadata nhiều trường, cân nhắc dùng một API filesystem của Python/Perl/ứng dụng thay vì ghép nhiều external commands và tự parse filename từ text.

## 17. `find -maxdepth` không phải điều kiện POSIX truyền thống

GNU find hỗ trợ `-maxdepth N` và `-mindepth N`. Các bản BSD hiện đại có thể cung cấp những khả năng tương tự nhưng không phải mọi BSD variant đều hỗ trợ y hệt; POSIX find không yêu cầu cách viết đó trong các chuẩn cũ.

Một ví dụ không portable tuyệt đối:

```bash
find ./project -maxdepth 1 -type f -print
```

Nếu cần chỉ xem files trực tiếp nằm trong thư mục, có thể thiết kế bằng glob shell khi filename/hidden files/empty directory được xử lý rõ, hoặc dùng:

```bash
find ./project ! -path './project' -prune -type f -print
```

**Quan trọng:** `-prune` ảnh hưởng traversal và evaluation order; ví dụ trên minh họa một mẫu giới hạn duyệt, nhưng cần kiểm các biểu thức thật và behavior với symlink, hidden files, subdirectories. Đối với logic phức tạp, hãy kiểm đúng cây fixture trên GNU/BSD thay vì đổi `-maxdepth` bằng cách suy đoán.

## 18. `find -exec ... {} +`: truyền file qua argv thay vì parse text

Một phương án có tính tương thích POSIX rộng:

```bash
find ./demo-tree -type f -exec wc -c {} +
```

`find` đưa pathname trực tiếp thành đối số của `wc`, xử lý được những tên chứa dấu cách, tab hoặc newline mà không cần tách bằng `IFS`. Dạng `+` có thể gom nhiều paths trong một lần gọi để giảm số process.

Những lưu ý:

- `{}` là placeholder của `find`, không phải shell variable.
- Dạng `-exec ... {} +` có quy tắc placement riêng; đừng thay tùy ý bằng chuỗi shell.
- `wc -c` in cả filename và byte count, không phải một format machine-readable lý tưởng khi filename chứa newline.
- Nếu một tool nhận path bắt đầu bằng `-` như option, bắt đầu root bằng `./` và kiểm tool có hỗ trợ `--` hay API phù hợp.

Khi thật sự cần xử lý file bất kỳ, script Python dùng `os.walk`/`pathlib` có thể giúp giữ path dưới dạng string thay vì parse output từ `ls`.

## 19. `-print0` và `xargs -0`: thực tế phổ biến nhưng cần kiểm dependency

Filename hợp lệ trên Unix có thể chứa space, tab và newline nhưng **không chứa byte NUL**. Vì vậy nhiều GNU/BSD find và xargs hỗ trợ format NUL-delimited:

```bash
# GNU/BSD hiện đại thường hỗ trợ; không coi là POSIX cổ điển:
find ./demo-tree -type f -print0 |
    xargs -0 -n 1 printf 'file=%s\n'
```

Trong pipeline này, `-0` yêu cầu `xargs` phân tách trên NUL, không dựa vào newline/whitespace. Nhưng output của `printf` vẫn có thể **khó parse** nếu filename chứa newline — chỉ cách **truyền argument** đã an toàn hơn.

Khi có thể, `find ... -exec tool {} +` giảm dependency vào `xargs -0`. Khi dùng `xargs` để gọi command có side effects, cần test **empty input behavior**, số arguments và xử lý nonzero status của command con.

## 20. `xargs -r`: không cùng ngữ nghĩa default giữa implementations

GNU xargs thường có option `-r` hoặc `--no-run-if-empty` để **không chạy command nếu stdin không có item**, và một số GNU behavior mặc định khác BSD. Các bản BSD có thể không hỗ trợ `-r` giống GNU; hành vi khi input rỗng cần kiểm riêng.

Nguy hiểm nếu code:

```bash
# KHÔNG chạy với danh sách delete thật:
# generate_paths | xargs rm -f
```

Nếu input rỗng và command được gọi không có operands, có thể có lỗi, hoặc với những CLI khác, **command không có arguments có tác dụng mặc định ngoài ý muốn**.

Phương án thường dễ hiểu hơn khi kết hợp `find`:

```bash
find ./demo-tree -type f -exec wc -c {} +
```

Hoặc dùng ngôn ngữ tạo process nhận **danh sách arguments rõ** và chỉ spawn khi danh sách không rỗng. Tránh dùng `xargs -r` như bằng chứng chương trình portable khi chưa kiểm tool đích.

## 21. `xargs` có thể tách input sai nếu không thiết kế framing

Ví dụ input:

```text
first file.txt
second file.txt
```

Với `xargs` mặc định, whitespace và quoting trong stdin có cú pháp riêng. Hai pathname có dấu cách có thể thành nhiều đối số — lỗi nghiêm trọng với lệnh xóa/di chuyển.

Không dùng:

```bash
# Không khuyến khích cho file bất kỳ:
# find . -type f | xargs some_tool
```

Thay bằng `-print0 | xargs -0` khi **đã xác minh hai tool** hỗ trợ, hoặc `find ... -exec ... {} +`. Không tách filename bằng `for f in $(find ...)` vì command substitution và word splitting cũng làm mất ranh giới pathname.

## 22. `stat`: GNU `-c` khác BSD `-f`

Để in số byte của file:

```bash
# GNU coreutils:
stat -c '%s' ./demo.txt

# BSD stat phổ biến:
stat -f '%z' ./demo.txt
```

Hai tùy chọn có **format directives khác nhau**, dù cùng mục đích. Trên GNU stat, `-f` lại có ý nghĩa liên quan filesystem, không đơn giản là “format file theo BSD”.

Một lựa chọn đơn giản để đếm byte của nội dung file:

```bash
wc -c < ./demo.txt
```

`wc -c` đếm bytes được đọc từ file; nó không thay mọi thông tin của `stat` như owner, permissions, inode hoặc timestamp. **Đừng thay `stat -c ...` bằng `wc -c` khi yêu cầu thật sự là metadata file hoặc filesystem**.

## 23. `stat` và format metadata không có một bảng placeholder chung

Một vài nhu cầu:

| Metadata | GNU stat thông dụng | BSD stat thông dụng |
| --- | --- | --- |
| Size bytes | `stat -c '%s'` | `stat -f '%z'` |
| Mode octal | GNU `%a` | BSD `%Lp` (phụ thuộc stat variant) |
| Modification time | GNU `%Y` (epoch) | BSD `%m` (epoch) |

Các định dạng ở bảng là **cách dùng thường gặp trên Linux coreutils/macOS/BSD**, phải kiểm theo công cụ thật. Không nhúng một chuỗi format trộn `%s`, `%z` và `%a` rồi giả định parser sẽ tự nhận.

Nếu cần metadata ở dạng ổn định cho automation, dùng **filesystem API của runtime** (ví dụ Python `pathlib.Path.stat()`) với kiểm tra kiểu dữ liệu/đơn vị, hoặc tạo wrapper chia nhánh theo capability được kiểm thử.

Trong môi trường có file đang thay đổi, số byte và thời gian modification có thể thay giữa hai lệnh. Một lệnh `stat` không cung cấp **snapshot nguyên tử của toàn bộ workflow**.

## 24. `date -d` của GNU khác các lựa chọn BSD

GNU date hỗ trợ parse chuỗi ngày giờ bằng `-d`:

```bash
# GNU date:
date -d 'tomorrow' '+%Y-%m-%d'
date -d '2024-05-20 12:00:00 UTC' '+%s'
```

BSD date phổ biến (như trên macOS) có thể dùng `-j`, `-f` hoặc `-v` cho những nhu cầu tương ứng:

```bash
# BSD date trên macOS (ví dụ phổ biến):
date -v+1d '+%Y-%m-%d'
date -j -f '%Y-%m-%d' '2024-05-20' '+%Y-%m-%d'
```

**Đừng coi `-d`, `-j -f` và `-v` là những option đồng nghĩa hoàn toàn**. Cách xử lý timezone, daylight saving time (DST), mốc không hợp lệ, dấu phân cách và natural-language parsing khác nhau. `tomorrow` và “cộng đúng 24 giờ” cũng không phải lúc nào giống nhau khi qua ngày có DST.

Với logic ngày giờ nghiệp vụ phức tạp, nên dùng **thư viện datetime có timezone rõ**, kiểm tra leap year/DST và chuyển timestamp sang dạng ISO 8601 thay vì parse text `date` ngoài phạm vi chuẩn.

## 25. `date -u` và định dạng timestamp đơn giản dễ di động hơn

Nếu chỉ cần timestamp hiện tại theo UTC:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

`-u` và những conversion cơ bản của `strftime` có mức tương thích rộng trên GNU/BSD. Kết quả thường có dạng:

```text
2026-12-04T03:25:10Z
```

Trong ví dụ, `Z` hợp lệ vì **đầu vào đã chọn UTC**. Không thêm `Z` vào chuỗi thời gian local hoặc giả định locale/timezone của CI giống máy cá nhân.

Không nên dùng output mặc định của `date` để parser machine-readable:

```bash
# Chỉ để con người xem, không dùng như format máy ổn định:
date
```

Output có thể khác locale, timezone và implementation. Nếu cần millisecond/nanosecond, kiểm khả năng hỗ trợ directive format riêng (`%N` của GNU không đồng nhất với BSD) hoặc dùng API runtime.

## 26. `readlink -f` và canonical path

GNU `readlink -f` thường giải symlinks và chuẩn hóa các thành phần đường dẫn. Trên những bản BSD/macOS, `readlink` có thể không hỗ trợ `-f` hoặc có behavior khác, tùy phiên bản.

```bash
# Không portable trên mọi BSD/macOS:
readlink -f ./relative/path
```

`readlink path` không có `-f` chủ yếu nhằm **đọc target của một symlink**, không tự làm toàn bộ path absolute/canonical.

Nếu cần canonicalization, lựa chọn:

- Kiểm utility `realpath` có sẵn và behavior cần dùng.
- Dùng API filesystem của ngôn ngữ đã biết (ví dụ Python `Path.resolve`).
- Chỉ dùng `pwd -P` cho trường hợp **directory tồn tại** phù hợp, không thay `realpath` của một file tùy ý.

**Security caveat:** việc canonicalize một path rồi sau đó sử dụng file không loại bỏ race giữa kiểm và sử dụng (TOCTOU). Không dùng kết quả `readlink -f` như giấy phép tự động vượt sandbox hoặc kiểm quyền.

## 27. `pwd -P` và `cd -P` không giải mọi loại path

`pwd -P` thường in physical working directory sau khi xử lý symlink trong đường đi:

```bash
pwd -P
```

Nhưng nó không trả lời:

- Path một file chưa tồn tại sẽ được canonicalize như thế nào?
- Symlink là một file hay directory? Link đích còn tồn tại không?
- Filesystem có thay đổi trong lúc ta kiểm không?
- Windows drive path có nghĩa gì trong Unix namespace?

Đừng tạo một hàm `realpath` “portable” bằng cách cắt string theo `/` rồi gọi `cd` trên mọi thành phần mà không kiểm symlink, missing file, permission và whitespace. Khi độ chính xác quan trọng, **chọn thư viện path hỗ trợ nền tảng và kiểm bằng fixture**, không chỉ dùng shell string manipulation.

## 28. `sort -V` và `sort -h` là các extension cần kiểm

GNU sort có:

```bash
# GNU sort: version-aware sorting:
printf '%s\n' 'v2' 'v10' 'v3' | sort -V

# GNU sort: human-readable numeric values:
printf '%s\n' '1K' '10M' '2K' | sort -h
```

Những flags này **không được đảm bảo trên mọi BSD sort** và không đồng nghĩa với numeric sort đơn giản.

Với số nguyên ở trường riêng:

```bash
printf '%s\n' '10' '2' '30' | LC_ALL=C sort -n
```

`-n` là một lựa chọn tương thích rộng. Nếu input là version semantic như `1.10.2` so với `1.9.9`, sắp xếp theo một con số đơn bằng `-n` **không tự thay thế thuật toán semver**; dùng parser/version comparator đúng đặc tả.

## 29. `sort` và locale: kết quả không nhất thiết giống nhau

Sắp xếp chuỗi có thể phụ thuộc locale và collation:

```bash
printf '%s\n' 'Z' 'a' 'ä' 'A' | sort
```

Kết quả trên máy có locale khác nhau có thể khác thứ tự. Nếu dữ liệu là ASCII machine identifiers và mục tiêu là kết quả tái lập:

```bash
printf '%s\n' 'Z' 'a' 'A' | LC_ALL=C sort
```

`LC_ALL=C` thường chọn thứ tự byte/locale C phù hợp với ASCII, nhưng **không có nghĩa nó sắp xếp văn bản tiếng Việt theo bảng chữ cái người dùng mong đợi**.

Với dữ liệu có nhiều ngôn ngữ, lựa chọn locale/collator theo mục tiêu nghiệp vụ và test trên đúng runtime; không vô điều kiện ép `C` cho mọi user-facing display.

## 30. `ls --color` và `ls -G` không cùng syntax

GNU ls thường hỗ trợ:

```bash
ls --color=auto
```

BSD ls trên macOS thường sử dụng:

```bash
ls -G
```

Một số phiên bản có thêm flags khác. Lệnh `ls` là **công cụ hiển thị cho con người**, không phải API thống nhất để đọc filename/permission từ script.

Không parse `ls -l` bằng `awk '{print $9}'`: tên chứa dấu cách, link targets, locale, định dạng timestamp hoặc cấu trúc file có thể làm sai cột. Hãy dùng `find`/filesystem API, `stat` đúng implementation, hoặc API trong ngôn ngữ.

Khi muốn liệt kê thư mục chỉ cho người đọc, chạy `ls` không kèm flags màu ngoài chuẩn là lựa chọn đơn giản hơn; đừng tự thêm escape màu vào log JSONL.

## 31. `cp`, `mv` và `rm`: giống tên không có nghĩa giống chính sách

Nhiều thao tác cơ bản như `cp`, `mv` và `rm` có những option trùng nhau trên GNU/BSD, nhưng các extension và behavior về **symlink, metadata, overwrite, hard links, sparse files và filesystem boundaries** có thể khác.

Ví dụ:

```bash
# Dạng dùng rộng rãi, chỉ thực hiện trên thư mục thử:
cp -R ./source-dir ./backup-dir
```

`-R` là lựa chọn phổ biến để copy một cây thư mục; nhưng muốn preserve ownership/timestamps/mode/ACL/xattrs thì cần hợp đồng **rõ ràng hơn**. GNU `cp -a` mang nghĩa archive-mode theo GNU; BSD `cp` có những options tương ứng nhưng không phải mọi hệ hỗ trợ `-a` với cùng tập metadata.

**Không mặc định `cp -R` là công cụ backup đầy đủ**. Với backup phục vụ phục hồi, xác định cần bảo toàn symlink, hard link, ACL, extended attributes và quyền sở hữu nào, rồi thử restore trên filesystem đích.

## 32. `install -D` là một ví dụ extension dễ bị bỏ sót

Trên nhiều Linux dùng GNU coreutils, người ta viết:

```bash
# GNU install: tạo parent directories nếu cần.
# Không chạy lên đường dẫn hệ thống:
# install -D -m 755 ./tool ./target/bin/tool
```

BSD `install` có thể có bộ tùy chọn khác hoặc hiểu `-D` theo nghĩa khác. **Không dùng option chỉ vì nó chạy trong Docker Linux**.

Để portable hơn, tách bước chuẩn bị thư mục và cài file:

```bash
# Chỉ dùng trong thư mục thử:
mkdir -p ./target/bin
install -m 755 ./tool ./target/bin/tool
```

Tuy vậy `install` bản thân cũng có những khác biệt nhỏ về mode/ownership. Nếu không có `install` hoặc đòi giữ ACL/symlinks, hãy chọn công cụ copy của runtime/OS và xác minh metadata cuối cùng.

## 33. GNU tar và bsdtar/libarchive

Một số macOS/FreeBSD dùng `bsdtar` dựa trên libarchive, còn Linux thường gặp GNU tar. Các lựa chọn tạo/xem/giải nén đơn giản thường trùng:

```bash
# Chỉ minh họa trên thư mục thử có sẵn:
tar -cf ./demo.tar -C ./demo-folder .
tar -tf ./demo.tar
```

Nhưng các flags cho:

- Transform path khi đóng gói/giải nén.
- Filtering/wildcards.
- Giữ owner, ACL, xattrs và sparse files.
- Compression algorithms.
- Archive formats và path rewriting.

có thể khác nhau. GNU `--transform` không phải một lựa chọn có thể chép nguyên cho mọi BSD tar; bsdtar có cú pháp `-s` trong những môi trường hỗ trợ.

**Không giải nén archive chưa tin cậy vào thư mục nhạy cảm** rồi tin flags giống nhau. Phải xem entries có path tuyệt đối, `..`, symlink/hardlink bất thường và kiểm sandbox/extraction policy của tool đích.

## 34. `sha256sum`, `shasum` và công cụ hash

GNU coreutils thường cung cấp:

```bash
sha256sum ./demo.txt
```

Trên macOS có thể gặp:

```bash
shasum -a 256 ./demo.txt
```

và trên một số hệ BSD có utility `sha256`. Không giả định một tên command tồn tại trên mọi nền tảng, và **output format** cũng có thể khác (hash + filename, nhãn thuật toán, dấu phân cách).

Nếu hash dùng cho xác minh artifact, xác định:

1. Thuật toán phải là **SHA-256** thật.
2. Cùng dữ liệu bytes/encoding/newline.
3. Output được parse theo contract của đúng utility.
4. So sánh checksum theo cách không phụ thuộc tên file in kèm.
5. Không dùng SHA-256 như **chữ ký xác thực nguồn gốc**: checksum công khai chỉ giúp đối chiếu tính toàn vẹn so với giá trị kỳ vọng đáng tin.

Khi một hệ có Python 3 đã được quản lý, `hashlib.sha256` có thể cho đầu ra đồng nhất hơn, nhưng thêm Python làm **dependency tường minh** của script.

## 35. `base64` và width của dòng đầu ra

GNU base64 thường hỗ trợ:

```bash
# GNU coreutils:
printf 'hello' | base64 -w 0
```

Tùy BSD/macOS, `-w` không được hỗ trợ hoặc mang nghĩa khác; một số phiên bản dùng tùy chọn điều khiển wrap riêng. Nếu input là ASCII đơn giản và cần chuỗi trên một dòng, một cách tương đối rộng:

```bash
printf 'hello' | base64 | tr -d '\n'
printf '\n'
```

Nhưng khi cần chuyển binary/multiline và dữ liệu machine-readable nghiêm ngặt, phải kiểm **line endings, encoding, padding và decoder** của công cụ thật. Cắt mọi `\r`/`\n` tùy tiện có thể không phải lựa chọn tốt cho những giao thức khác.

**Base64 chỉ là encoding, không phải encryption**; một API key sau base64 vẫn là secret và không được log công khai.

## 36. `du`, `df` và kích thước “dễ đọc” không phải API

Các lệnh:

```bash
du -sh ./demo-folder
df -h .
```

thường hỗ trợ trên GNU/BSD hiện đại và rất hữu ích để người vận hành quan sát. Tuy nhiên:

- `-h` hiển thị đơn vị human-readable, có thể khác làm tròn/đơn vị.
- `du` đếm disk usage, không nhất thiết bằng tổng logical file sizes.
- `df` phản ánh thông tin filesystem, không phải size của một file.
- Filesystem có sparse files, compression, snapshots và shared blocks làm việc so sánh thêm phức tạp.

**Không parse các chuỗi `1K`, `1KiB`, `1.0M` như số chuẩn của máy** nếu muốn cảnh báo ngưỡng chính xác. Dùng output số nguyên theo API/flag được bảo đảm, hoặc filesystem API của runtime.

Nếu script cần giới hạn dung lượng disk, hãy kiểm đơn vị và khả năng overflow, cùng những hành vi riêng của filesystem trên hệ đích.

## 37. `ps` và các process utilities cũng không giống nhau

Trên Linux, nhiều distro dùng `procps-ng ps` hoặc BusyBox `ps`; trên macOS/FreeBSD thường gặp BSD-style `ps`. Một số options kiểu BSD `aux` và kiểu POSIX `-ef` được hỗ trợ chồng lấp, nhưng **output columns, width và trường có sẵn không giống nhau**.

Ví dụ để quan sát:

```bash
ps -ef
```

Đừng parse cột từ `ps aux` theo vị trí cố định rồi kill process theo tên trùng. Output có thể bị truncate, command line chứa whitespace và PID được tái sử dụng.

Đối với process do ứng dụng tạo, hãy giữ **process handle/PID + lifecycle**, không tìm lại bằng tên trong `ps`. Với monitoring hệ thống, dùng API/agent theo OS hoặc kiểm `ps -o ...` với các field được hỗ trợ thật.

## 38. `mktemp` và thư mục tạm: không chỉ khác flags

GNU/BSD `mktemp` thường hỗ trợ template chứa các `X` cuối:

```bash
# Tạo một file tạm an toàn theo template trong thư mục tạm:
tmp=$(mktemp "${TMPDIR:-/tmp}/lesson.XXXXXX") || exit 1
printf 'Temporary file: %s\n' "$tmp"
rm -f "$tmp"
```

Tạo file tạm **nguyên tử** bằng utility được thiết kế cho mục đích này tốt hơn tự ghép `/tmp/file-$$` rồi mở file chưa được bảo vệ. Nhưng options `-t`, `-d`, template prefix/suffix và mặc định permission khác nhau theo bản triển khai.

Khi cần portable, dùng mẫu đã kiểm trên GNU/BSD, đặt `umask` phù hợp nếu cần và **lưu path chính xác trả về**. Đừng tự tìm/xóa file tạm bằng wildcard kiểu `rm -rf /tmp/lesson.*`.

Nếu script cần cleanup cả khi lỗi, dùng `trap` phù hợp và kiểm việc signal/exit có thể bỏ qua cleanup; không coi trap là giao dịch đảm bảo khi bị force kill.

## 39. Không trộn khác biệt shell với khác biệt utility

Ba ví dụ lỗi cần được tách:

| Lệnh | Nguồn không tương thích có thể là |
| --- | --- |
| `[[ -f file ]]` trong `/bin/sh` | **Shell syntax**: `[[ ... ]]` không là yêu cầu của POSIX sh |
| `sed -i 's/a/b/' file` trên macOS | **Utility implementation**: GNU vs BSD sed |
| `date -d tomorrow` trên macOS | **Utility implementation**: GNU vs BSD date |

Một file `#!/bin/sh` nên dùng cú pháp POSIX sh nếu muốn chạy dưới dash, ash hoặc sh khác. Cài GNU coreutils **không tự thêm Bash arrays/`[[ ]]` cho `/bin/sh`**.

Ngược lại, script `#!/usr/bin/env bash` được Bash parse vẫn có thể gọi **BSD sed** vì `sed` là external executable chọn bởi `PATH`. Đừng trộn hai vấn đề khi viết điều kiện hỗ trợ nền tảng.

## 40. Shebang: chọn đúng shell thay vì sửa utility flags

Ví dụ script POSIX sh:

```sh
#!/bin/sh
set -eu

file=./demo.txt
if [ -f "$file" ]; then
    wc -c < "$file"
fi
```

Ví dụ Bash-specific:

```bash
#!/usr/bin/env bash
set -u

files=(./alpha.txt ./beta.txt)
printf '%s\n' "${files[@]}"
```

**POSIX sh không có arrays kiểu Bash**. Việc script gọi GNU `wc` hay BSD `wc` là câu chuyện riêng.

Trên macOS, Bash mặc định do hệ điều hành phân phối có thể là phiên bản cũ so với Bash được cài thêm; không tự dùng những tính năng Bash mới mà chỉ ghi “Bash” chung chung. Khi cần `mapfile`/`wait -n` hoặc những phiên bản tính năng cụ thể, ghi **minimal Bash version** và kiểm.

## 41. GNU `make`, BSD `make` và Makefile syntax

GNU make hỗ trợ nhiều extensions như `$(shell ...)`, một số hàm/phép gán/conditional đặc thù. BSD make (thường được gọi là `bmake`) có syntax khác ở một số trường hợp, ví dụ conditional directives hoặc một số biến đặc biệt.

Ví dụ dependency **giới hạn ở GNU Make**:

```make
# Ví dụ GNU Make; không khẳng định tương thích bmake:
FILES := $(wildcard src/*.c)
all:
	@echo $(FILES)
```

Nếu muốn hỗ trợ BSD make, hãy dùng syntax chung được kiểm hoặc giữ **hai build descriptions rõ ràng**; dự án C/C++ quy mô lớn thường dùng tool sinh build như CMake/Meson khi phù hợp.

**Cảnh báo:** macOS có thể đi kèm **GNU make** ở tên `make` tùy bản hệ điều hành/công cụ cài đặt, không phải cứ macOS là BSD make. Kiểm chương trình thật bằng help/version/documentation, không suy ra từ tên OS.

## 42. `awk`: POSIX awk và extensions của gawk

`awk` là một ngôn ngữ nhỏ mạnh để xử lý bản ghi theo dòng. GNU awk (`gawk`), mawk, BSD awk và các implementation khác không hỗ trợ cùng mọi extension.

Mẫu cơ bản:

```bash
printf '%s\n' 'alice 10' 'bob 20' |
    awk '{ sum += $2 } END { print sum }'
```

thường có độ tương thích rộng. Nhưng những hàm như GNU `gensub()`, `asorti()` hoặc biến `PROCINFO` không phải một phần của mọi awk.

Nếu script phụ thuộc `gawk`, gọi đúng executable và kiểm dependency. Nếu cần xử lý CSV có quote/embedded newline, **đừng dùng `awk -F,` đơn giản** như parser CSV tổng quát; dùng thư viện CSV đúng định dạng.

## 43. `printf` nên được ưu tiên hơn `echo` khi format quan trọng

`echo` có thể khác giữa shell/utility về `-n` và escape sequences. Một command:

```bash
echo -e 'hello\nworld'
```

có thể được diễn giải khác nhau tùy shell/builtin/implementation. Để phát dữ liệu có kiểm soát, chọn:

```bash
printf '%s\n' 'hello\nworld'
printf '%s\n' "text with spaces"
```

Ở dòng đầu, `printf '%s\n' 'hello\nworld'` in backslash-n **như một phần của argument**, còn format `%s\n` làm kết thúc bằng newline. Nếu muốn nội dung nhiều dòng, dùng format phù hợp hoặc heredoc đã được quote có chủ đích.

**An toàn:** không dùng dữ liệu chưa tin cậy làm format string:

```bash
# Không nên:
# printf "$user_input"

# Nên:
printf '%s\n' "$user_input"
```

Đầu vào của `printf` là dữ liệu, không phải format được quyền điều khiển syntax.

## 44. Option parsing: `--` thường hữu ích nhưng không áp dụng cho mọi utility

Trong nhiều GNU/BSD tools, `--` biểu thị **kết thúc options**:

```bash
grep -F -- '-needle' ./demo.txt
```

Tuy nhiên `--` không được hỗ trợ giống nhau ở **mọi utility hoặc mọi phiên bản**. Với path, thêm `./` vào tên tương đối có thể giúp tránh nhận nhầm một file tên `-data` là option:

```bash
wc -c < ./-data
```

Đây chỉ đọc file `./-data` nếu nó tồn tại. Nếu filenames do input cung cấp, script cần tạo pathname đúng và **không dùng string concatenation không kiểm soát**. Với công cụ đặc thù không hỗ trợ `--`, cần đọc options parser của chính nó và cân nhắc API khác.

## 45. Regex, locale và encoding tạo khác biệt ngoài flags

Một regex `[A-Z]` hoặc `[[:alpha:]]` có thể match tập ký tự khác nhau theo locale/collation/implementation. Unicode normalization, case folding và input không hợp lệ càng làm tăng khác biệt.

Ví dụ:

```bash
printf '%s\n' 'abc' 'ÁBC' |
    LC_ALL=C grep -E '^[A-Z]+$'
```

Trong locale C, logic ASCII byte-oriented thường dễ dự đoán hơn; nhưng không phải lời giải xử lý tiếng Việt đầy đủ. Khi nghiệp vụ yêu cầu Unicode case-insensitive, normalize và collation đúng ngôn ngữ, hãy dùng **thư viện văn bản/Unicode phù hợp** thay vì regex một dòng được kỳ vọng giống nhau trên GNU và BSD.

Với dữ liệu máy đọc, định nghĩa rõ **UTF-8, newline, normalization, field format, locale và exit status**; đừng parse text UI của command line nếu có API có cấu trúc.

## 46. stdout, stderr và exit status là phần của portability

Khi chuyển script qua GNU/BSD, không chỉ syntax mà **output format và status codes** cũng đáng chú ý:

- `grep` không match thường trả `1`; script không nên biến đó thành lỗi hệ thống.
- `find` có thể vẫn in một phần kết quả rồi trả mã khác 0 nếu gặp thư mục không đọc được.
- `du`, `ls`, `stat`, `ps` có human-readable output khác nhau.
- Một utility có thể in cảnh báo lên stderr nhưng exit code vẫn thành công theo policy riêng.

Một wrapper đáng tin cần **thu exit status ngay sau lệnh**, phân biệt no-match, permission denied, timeout và option unsupported:

```bash
if grep -Fq 'needle' ./demo.txt; then
    printf '%s\n' 'found'
else
    rc=$?
    case $rc in
        1) printf '%s\n' 'not_found' ;;
        *) printf 'grep_failed exit=%s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

Nếu stdout là JSONL/CSV, **đừng nhập stderr vào stdout** bằng `2>&1` rồi parse như data. Log, lỗi và output người dùng phải có contract rõ, bất kể utility là GNU hay BSD.

## 47. Kiểm capability thay vì suy luận từ `uname`

Một script có thể bắt đầu bằng:

```bash
uname -s
```

`Darwin`, `Linux` hoặc `FreeBSD` giúp biết kernel/OS theo thông tin `uname`, nhưng **không cho biết utility `sed` thật sự đến từ đâu**. Nếu người dùng đã cài GNU sed trên macOS, branch “Darwin → BSD sed” có thể sai.

Một mẫu kiểm tính năng **trên dữ liệu thử**:

```bash
#!/bin/sh
set -eu

tmp=$(mktemp "${TMPDIR:-/tmp}/sed-probe.XXXXXX") || exit 1
trap 'rm -f "$tmp" "$tmp.bak"' EXIT HUP INT TERM
printf '%s\n' 'before' > "$tmp"

if sed -i.bak 's/before/after/' "$tmp" 2>/dev/null &&
   [ "$(cat "$tmp")" = 'after' ]; then
    printf '%s\n' 'sed_i_with_backup_supported'
else
    printf '%s\n' 'sed_i_with_backup_not_supported' >&2
    exit 1
fi
```

Ví dụ tạo đúng **một file tạm do script quản lý**, không sửa config dự án. Tính portable vẫn phụ thuộc `mktemp`, shell và những utilities được kiểm; hãy test trên các môi trường mục tiêu. Trong công việc thật, cần phân biệt lỗi option với lỗi quyền/ổ đĩa. **Không dò tính năng bằng cách thử lệnh phá hủy trên file thật**.

Nếu bài toán có nhiều features, làm rõ **requirements tại startup**, không viết hàng chục fallback im lặng và chỉ phát hiện sai khác sau khi đã thay đổi dữ liệu.

## 48. Một wrapper dùng subset chuẩn khi có thể

Ví dụ một script cần biết file bao nhiêu byte và có chứa từ khóa:

```sh
#!/bin/sh
set -eu

file=./demo.txt

if [ ! -f "$file" ]; then
    printf 'Missing file: %s\n' "$file" >&2
    exit 2
fi

bytes=$(wc -c < "$file")
printf 'bytes=%s\n' "$bytes"

if grep -Fq 'READY' "$file"; then
    printf '%s\n' 'status=ready'
else
    rc=$?
    case "$rc" in
        1) printf '%s\n' 'status=not_ready' ;;
        *) printf 'grep_error=%s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

Không dùng `stat -c`/`stat -f` vì chỉ cần kích thước byte, cũng không dùng PCRE nếu tìm literal. Script vẫn phải được test trên `/bin/sh`, toolchain và dữ liệu thật; ví dụ cố tình giả sử `demo.txt` là regular file mà script có quyền đọc.

**Điểm quan trọng:** mục tiêu là giảm dependency khi có phương án đơn giản, không cố biến mọi công việc thành shell script thuần. Nếu cần parser CSV, Unicode, JSON hoặc filesystem metadata phức tạp, một thư viện rõ version có thể **dễ kiểm thử và đáng tin hơn**.

## 49. Container và WSL cũng có thể chứa các implementation khác

Một container tối giản dùng BusyBox có thể cung cấp nhiều commands dưới dạng **cùng một multicall binary**, chứ không phải GNU coreutils. Một container Debian/Ubuntu có thể chứa GNU utilities, còn Alpine thường cung cấp nhiều applets BusyBox trừ khi image được bổ sung tool khác.

Trong WSL, distro Ubuntu có thể có GNU utilities, nhưng khi Bash WSL gọi một executable Windows hoặc một thư mục đã được thêm vào `PATH`, ngữ nghĩa có thể thay đổi ở ranh giới Windows–Linux.

Ví dụ:

```bash
type -a sed
type -a awk
type -a date
```

Đây là lệnh **Bash**, không phải syntax PowerShell. Với script chạy trong container, cần chạy chính kiểm tra này **bên trong image/container thực**, không lấy kết quả của host làm đại diện.

**Pin base image và tool versions**, tránh để việc nâng image hoặc thay `PATH` âm thầm đổi behavior của `sed`/`find`/`date` trong production.

## 50. PowerShell và Windows: trùng tên không có nghĩa trùng command

Trong PowerShell, một tên command có thể được chọn từ alias, function, cmdlet hoặc executable:

```powershell
Get-Command sort, find, where, cat -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Một số alias PowerShell như `sort` hoặc `where` có thể trỏ đến cmdlet xử lý **objects**, không phải GNU/BSD text utilities. Windows còn có `find.exe` và `where.exe` với hợp đồng riêng.

Ví dụ:

```powershell
# PowerShell object-based sorting:
3, 11, 2 | Sort-Object
```

khác với:

```bash
# GNU/BSD text sorting:
printf '%s\n' 3 11 2 | sort -n
```

Nếu muốn gọi native executable Windows, chọn tên `tool.exe`/đường dẫn đã xác minh; nếu muốn GNU tool trong WSL, gọi rõ `wsl.exe --exec ...` trong distro đã chọn. **Không thay command bằng alias cùng tên khi hợp đồng dữ liệu khác**.

## 51. Phân loại ba nguồn lỗi trước khi sửa

Giả sử script thất bại:

```text
illegal option -- i
```

Đừng ngay lập tức kết luận “sai macOS”. Kiểm theo thứ tự:

1. **Shell** nào parse lệnh: `sh`, Bash, zsh, PowerShell hay CMD?
2. **Executable** nào được gọi qua `PATH`: GNU sed, BSD sed, BusyBox applet hay function/alias?
3. **Option** nào không được implementation hỗ trợ?
4. **Input** có được quote và truyền thành argv đúng chưa?
5. **CWD/file permissions/locale** có làm phát sinh lỗi khác không?

Một công cụ có thể hỗ trợ option nhưng **vẫn thất bại vì quyền hoặc file không tồn tại**. Nếu chỉ nhìn chuỗi stderr hoặc chỉ nhìn `uname`, bạn dễ chữa nhầm chỗ.

Khi debug, ghi lại tool name/version **không nhạy cảm**, option name, mã thoát và tên tình huống thử; không in cả environment hoặc dữ liệu bí mật của script.

## 52. Case study: script sửa config chạy ở Ubuntu nhưng lỗi trên macOS

**Bối cảnh:** một script:

```bash
# Chỉ mô tả, không chạy trên file cấu hình thật:
# sed -i 's/^MODE=dev$/MODE=test/' ./settings.conf
```

hoạt động với GNU sed, nhưng macOS BSD sed có thể yêu cầu argument suffix cho `-i`.

**Phân tích:** shell Bash có thể đã parse argument đúng; chính **sed implementation** không nhận cú pháp này. Nếu đổi sang `sed -i ''`, code lại có thể thất bại với GNU sed do cách parse argument rỗng.

**Cách sửa:**

1. Xác minh executable và version: `type -a sed`, tài liệu help.
2. Tạo fixture `settings.conf` **trong thư mục thử**.
3. Khi GNU/BSD mục tiêu đều đã được test, cân nhắc `-i.bak` với backup có kiểm tra.
4. Nếu muốn tránh `-i`, dùng sed → temporary file → validate → replace, đồng thời chú ý metadata.
5. Kiểm file có UTF-8/LF, symlink, permission và behavior khi script bị hủy.

**Không sửa dữ liệu production ngay trong bước thử compatibility.**

## 53. Case study: `find -printf` hoạt động trong CI Linux nhưng macOS thất bại

**Bối cảnh:** dự án liệt kê đường dẫn + size:

```bash
# GNU find, không portable:
# find ./assets -type f -printf '%p %s\n'
```

Máy macOS báo `unknown primary or operator: -printf` hoặc lỗi tương tự. Vấn đề không phải file `./assets` có dấu cách mà là **BSD find không có cùng formatter**.

Các lựa chọn:

- Nếu chỉ cần path, dùng `find ./assets -type f -print` cho hiển thị.
- Nếu cần chạy command trên mỗi file, dùng `find ... -exec ... {} +` để tránh parse filenames.
- Nếu cần metadata structured và filenames bất kỳ, dùng filesystem API (Python/Perl/Rust/Go…) với serializer JSONL và dependency rõ.
- Nếu mục tiêu chỉ GNU, ghi rõ `GNU findutils required` và fail sớm.

**Lưu ý:** ghép `find -print | while read path` có thể vẫn làm sai file có backslash/newline; thay implementation không đủ nếu **record framing** sai.

## 54. Case study: lịch chạy lệch một ngày sau khi chuyển từ GNU date

**Bối cảnh:** một job dùng:

```bash
# GNU date, ví dụ:
# date -d 'tomorrow 00:00' '+%Y-%m-%dT%H:%M:%S'
```

Khi port sang BSD date, người viết thay bằng cộng `86400` giây rồi định dạng local time. Vào thời điểm đổi DST, “ngày lịch tiếp theo lúc 00:00” và “sau đúng 24 giờ” **không phải cùng bài toán**.

Để sửa đúng:

1. Xác định yêu cầu là **calendar day** hay **elapsed duration**.
2. Chọn timezone cụ thể; đừng mặc định UTC/local theo runtime.
3. Dùng thư viện datetime có timezone database phù hợp.
4. Test ở ngày có DST transition, leap day và cuối tháng/năm.
5. Log timestamp theo ISO 8601 kèm offset.

Đây là trường hợp thay utility flag đơn thuần **không bảo đảm giữ đúng semantics nghiệp vụ**.

## 55. Case study: thống kê file size bằng `stat` bị nhầm với disk usage

**Bối cảnh:** GNU script:

```bash
stat -c '%s' ./payload.bin
```

không chạy trên BSD stat, nên người khác đổi thành `du -h`. Kết quả lại hiển thị `4K` cho file có size logical nhỏ, hoặc khác vì sparse/compressed storage.

**Nguyên nhân:** `stat size` và `du disk usage` là **hai đại lượng khác nhau**. Với yêu cầu đếm bytes nội dung file, dùng:

```bash
wc -c < ./payload.bin
```

Nếu cần file metadata phức tạp, dùng BSD stat đúng format hoặc API filesystem. Nếu cần blocks allocated, sử dụng API/đơn vị đúng mục tiêu; **không đổi công cụ chỉ vì output trông giống số**.

## 56. Case study: `xargs` gọi command ngoài ý muốn khi không có kết quả

**Bối cảnh:** script có:

```bash
# Không chạy trên dữ liệu thật nếu chưa kiểm:
# find ./out -name '*.tmp' -print | xargs some_cleanup_tool
```

Rủi ro:

- Không có filename nhưng `xargs` implementation vẫn có thể **khởi chạy command** với 0 arguments.
- Filename chứa dấu cách/newline có thể bị split sai.
- Command nhận pathname bắt đầu bằng `-` có thể nhầm thành option.
- Một tên file rất dài hoặc nhiều file có thể tạo nhiều batch, ảnh hưởng exit status/side effects.

Với cây file thật, cân nhắc `find ... -exec some_tool {} +` hoặc null-delimited protocol với `xargs -0` khi đã kiểm availability. Nếu chỉ định xóa file, đặc biệt cần **đảm bảo root directory, ownership, dry-run/preview và ranh giới file**.

Không khắc phục bằng cách quote nguyên `$(find ...)`: command substitution vẫn không giữ nguyên danh sách pathname.

## 57. Case study: biểu thức `grep -P` hỏng dù Bash giống nhau

**Bối cảnh:** một script lọc log bằng PCRE lookbehind:

```bash
# GNU grep có PCRE ở những bản được xây hỗ trợ:
# grep -P '(?<=id=)[0-9]+' ./events.log
```

Trên macOS/BSD grep, `-P` có thể không tồn tại. Người sửa thay bằng `-E` nhưng giữ nguyên `(?<=...)`, khiến regex không match hoặc bị báo lỗi.

**Giải pháp:** xác định có thực sự cần PCRE không. Với dữ liệu cấu trúc, dùng **parser đúng format** (ví dụ JSON parser) thay vì regex lookbehind. Với regex đơn giản, viết lại theo POSIX ERE và xử lý field bằng `awk` hoặc code ứng dụng, **kiểm kết quả trên fixture**.

Đừng dùng `grep -P` để parse dữ liệu có secret rồi in toàn bộ match ra CI log; portability và data minimization là hai yêu cầu độc lập.

## 58. Case study: `tar` và `cp` khác metadata sau khi chuyển hệ

**Bối cảnh:** một artifact build được tạo bằng GNU tar trên Linux, rồi giải nén bằng bsdtar trên macOS. File có thể có owner/mode, symlink, xattrs hoặc permission không giống source theo policy/cờ đã dùng.

**Cần xác định:**

1. Archive format và những metadata thực sự được lưu.
2. Flags khi tạo/extract và mức hỗ trợ của GNU tar/bsdtar.
3. Quyền của user đang extract, filesystem đích và security controls.
4. Có symlink/absolute path/`..` trong archive chưa tin cậy không?
5. File executable có giữ bit chạy và line endings hợp lệ không?
6. Build/package metadata có cần deterministic archive và checksum không?

**Không mặc định `cp -a`, `tar --same-owner` hoặc tool-specific flags có cùng tác dụng khi chạy không elevated, trên Windows-mounted filesystem hay container.** Ưu tiên test restore thay vì chỉ test đóng gói thành công.

## 59. Case study: container chuyển sang BusyBox làm script lỗi hàng loạt

**Bối cảnh:** ứng dụng chuyển base image từ Ubuntu sang image tối giản. Trước đó script sử dụng:

```bash
# Các lựa chọn có thể không có trong BusyBox applets:
# find . -printf '%p\n'
# date -d yesterday
# sort -V
```

Mặc dù container vẫn là **Linux**, utility implementations và tập options đã thay đổi. Thêm `#!/usr/bin/env bash` cũng không giải quyết nếu Bash chưa được cài, hoặc có Bash nhưng GNU tools không có.

**Hướng xử lý:** kiểm dependency ở image build time, pin image/tool versions, dùng portable subset khi cần, hoặc cài đúng bộ công cụ có giấy phép/policy phù hợp. Test script **trong final runtime image**, không chỉ trên máy host hoặc builder stage có đầy đủ GNU utilities.

Một test chạy trên Ubuntu laptop **không đại diện** cho BusyBox container, dù kernel của hai môi trường đều là Linux.

## 60. Checklist làm script hoạt động trên GNU/BSD

Trước khi đánh dấu một script là portable, kiểm các nhóm:

1. **Phạm vi hỗ trợ:** Linux distribution nào, macOS version nào, FreeBSD nào, BusyBox/WSL/container nào?
2. **Shell interpreter:** shebang là `/bin/sh` hay Bash, minimal version là gì?
3. **Utility implementation:** `sed`, `find`, `date`, `stat`… đang trỏ tới executable nào?
4. **Dependency:** script cam kết dùng POSIX subset hay yêu cầu GNU extensions?
5. **Capability probes:** đã thử option trên dữ liệu giả và kiểm output/exit code chưa?
6. **`PATH`:** có alias/function, GNU tools cài thêm, gprefix (`gsed`, `gdate`) hoặc BusyBox applets không?
7. **`sed`:** có dùng `-i`, `-r`, `-z`, regex/replacement ngoài chuẩn không?
8. **`grep`:** có cần `-P`, recursive/long options ngoài chuẩn, và phân biệt exit 1/no match không?
9. **`find`:** có dùng `-printf`, `-maxdepth`, `-print0` và kiểm dependency chưa?
10. **Filenames:** có thể chứa space, tab, newline, dấu `-` hoặc Unicode không?
11. **`xargs`:** input rỗng có chạy command không, delimiter và error propagation đúng không?
12. **`stat`:** format GNU `-c` và BSD `-f` đã được tách, đơn vị metadata rõ chưa?
13. **`date`:** có dựa GNU `-d`, BSD `-v`, locale, DST hoặc nanoseconds ngoài chuẩn không?
14. **`readlink`:** có giả định `-f` luôn tồn tại hoặc symlink không đổi khi dùng không?
15. **`sort`:** có dùng `-V`/`-h`, locale và collation rõ chưa?
16. **`ls/ps/du/df`:** có parse output human-readable như dữ liệu máy không?
17. **`cp/mv/tar/install`:** mode, ownership, ACL, symlink, hard links và overwrite được định nghĩa chưa?
18. **Hash/encoding:** tool name SHA-256, Base64 wrapping, input bytes và newline có hợp đồng chưa?
19. **Shell expansion:** input được quote đúng; không dùng `eval` hoặc nối command string không tin cậy?
20. **Standard streams:** stdout là data, stderr là diagnostics; có giữ đúng mã thoát không?
21. **Locale/encoding:** UTF-8, `LC_ALL`, newline, normalization và output parser được kiểm chưa?
22. **Side effects:** lệnh thử có đang chạy trên file tạm và được rollback không?
23. **Permissions:** script có đòi quyền cao vô cớ hoặc thay ACL/umask không?
24. **CI matrix:** đã chạy **đúng toolchain thực** trên Linux GNU, macOS/BSD và container/BusyBox nếu cần?
25. **Reporting:** khi thiếu dependency/option, script fail sớm và nói rõ nguyên nhân thay vì chạy fallback sai?

**Đánh giá script portable bằng kết quả trên test matrix**, không bằng câu “hầu hết các flag này đều có trên laptop của tôi”. Nếu scope chỉ một môi trường được quản lý, ghi rõ **chủ ý không portable** là một lựa chọn kỹ thuật hợp lệ và dễ bảo trì hơn một tuyên bố tương thích không được kiểm chứng.

## 61. Bài tập thực hành

Chỉ sử dụng **file/thư mục giả do bạn sở hữu**. Các bài về sửa file, nén/giải nén và dọn cleanup không được áp dụng lên thư mục hệ thống hoặc dữ liệu người khác. Nếu chưa có máy GNU/BSD để so sánh, có thể viết expected behavior, test cases và giải thích thay vì cài công cụ không được phép.

**Bài 1 — Phân loại nền tảng.** Phân biệt Linux kernel, GNU coreutils, BSD utilities, BusyBox applets và Bash. Vì sao một máy Linux không bắt buộc có GNU `sed`?

**Bài 2 — POSIX.** Nêu ba tính năng thường thuộc portable subset và ba GNU/BSD extensions. Tại sao không nên coi một flag là POSIX chỉ vì có trên Linux và macOS?

**Bài 3 — PATH.** Dùng `type -a sed` và `command -v date` trong Bash ở môi trường thử. Phân biệt alias, builtin/function và executable thật.

**Bài 4 — Phát hiện implementation.** Vì sao `uname -s` chưa đủ để chọn GNU hay BSD `sed`? Thiết kế capability probe bằng dữ liệu giả.

**Bài 5 — `--version`.** Một bản BSD sed báo illegal option với `--version`. Đây có phải bằng chứng utility không được cài không? Cần kiểm những gì?

**Bài 6 — `sed -i`.** So sánh `sed -i 's/a/b/' file`, `sed -i '' 's/a/b/' file` và `sed -i.bak 's/a/b/' file` trên GNU/BSD sed thường gặp.

**Bài 7 — Backup.** Tạo file thử hai dòng, dùng `sed -i.bak` khi implementation đã được xác minh, kiểm nội dung file mới và file `.bak`. Điều gì phải kiểm trước khi xóa backup?

**Bài 8 — Không `-i`.** Thiết kế đường xử lý `sed input > temp` rồi validate và replace. Nêu nguy cơ mất mode/owner/ACL khi thay file bằng rename.

**Bài 9 — Regex mode.** So sánh `sed -E` với `sed -r` và basic regex. Vì sao không coi `-r` portable cho mọi BSD sed?

**Bài 10 — sed replacement.** Với chuỗi chứa `&` và backslash, giải thích vì sao `sed 's/.../.../'` có thể đưa ra output khác dự kiến khi replacement chưa escape đúng.

**Bài 11 — grep modes.** So sánh `grep -F`, `grep -E`, `grep -P`. Tình huống nào nên dùng regex PCRE và yêu cầu tool rõ ràng thay vì cố dùng `-E`?

**Bài 12 — grep status.** Dùng input giả để kiểm `grep` trả `0` khi match và `1` khi không match. Viết nhánh xử lý lỗi đọc file riêng.

**Bài 13 — find printf.** Chuyển một lệnh `find -printf` chỉ liệt kê filenames thành `find -print`, rồi giải thích hạn chế khi filename chứa newline.

**Bài 14 — find depth.** Viết test fixture có root/file/subdir/file. So sánh kết quả `find -maxdepth 1` với mẫu dùng `-prune` được kiểm thử.

**Bài 15 — find exec.** Dùng `find ./demo-tree -type f -exec wc -c {} +` trong thư mục thử. Giải thích vì sao không cần parse filename từ output `find` để truyền cho `wc`.

**Bài 16 — xargs null.** Tạo file giả có khoảng trắng trong tên; so sánh đường truyền `find -print | xargs` với `-print0 | xargs -0` khi hai utilities hỗ trợ.

**Bài 17 — Empty input.** Chứng minh `xargs` có thể có empty-input behavior khác nhau giữa implementations. Tại sao lệnh side-effect không nên mặc định được chạy khi không có file?

**Bài 18 — GNU/BSD stat.** Viết hai câu lệnh tương ứng để lấy file size bằng `stat -c '%s'` và `stat -f '%z'`; khi nào `wc -c < file` đáp ứng tốt hơn?

**Bài 19 — Metadata.** So sánh logical bytes, disk usage, owner, mode và modification time. Vì sao `du -h` không thể thay mọi nhu cầu `stat`?

**Bài 20 — GNU/BSD date.** So sánh `date -d 'tomorrow'`, BSD `date -v+1d` và timestamp UTC `date -u '+%Y-%m-%dT%H:%M:%SZ'`. Điều gì xảy ra khi qua DST transition?

**Bài 21 — Canonical path.** Nêu sự khác nhau giữa `readlink symlink`, `readlink -f path`, `realpath` và `pwd -P`. Khi nào cần thư viện filesystem API?

**Bài 22 — Sorting.** Sắp `2, 10, 3` bằng `sort -n`; so sánh với lexical sort. Vì sao `sort -V` không mặc nhiên có ở mọi BSD?

**Bài 23 — Locale.** Thử `LC_ALL=C sort` trên input ASCII giả, rồi phân tích vì sao collation của tiếng Việt không thể chỉ dùng locale C.

**Bài 24 — LS output.** So sánh `ls --color=auto` và `ls -G`. Vì sao không parse filename từ cột thứ chín của `ls -l`?

**Bài 25 — Backup metadata.** Dùng thư mục thử, so sánh `cp -R` và ý nghĩa GNU `cp -a`. Những loại metadata nào cần test để khẳng định backup có thể restore?

**Bài 26 — GNU/BSD tar.** Viết mẫu tạo/list archive bằng `tar -cf` và `tar -tf`. Giải thích vì sao `--transform`/`-s` và flags giữ owner không portable tự động.

**Bài 27 — SHA-256.** Xác minh một file ASCII giả bằng `sha256sum` hoặc `shasum -a 256` khi tool có sẵn. Tại sao phải so sánh digest/bytes thay vì parse nguyên human output?

**Bài 28 — Base64.** So sánh GNU `base64 -w 0` với encode rồi xử lý dòng theo công cụ có sẵn. Vì sao base64 không bảo vệ secret?

**Bài 29 — Temporary file.** Dùng `mktemp` với template `.XXXXXX` ở thư mục thử, giải thích tính an toàn so với tự ghép file name từ PID. Cleanup theo path đã trả về và kiểm race.

**Bài 30 — POSIX sh và Bash.** Một script có `#!/bin/sh` nhưng dùng Bash array `arr=(a b)`. Lỗi này thuộc shell hay GNU/BSD utility? Đề xuất hai hướng sửa.

**Bài 31 — awk/make.** Cho một script `awk` dùng `gensub()` và một Makefile dùng GNU `$(wildcard ...)`. Xác định implementation dependency và cách ghi rõ preflight.

**Bài 32 — PowerShell aliases.** Trong PowerShell, dùng `Get-Command sort, where, find -All`. Vì sao một command trùng tên không có nghĩa output và syntax giống GNU `sort`/`find`?

**Bài 33 — Container.** Một script dùng GNU `find -printf`, `date -d` và `sort -V`. Dự đoán vấn đề khi base image đổi sang BusyBox. Đề xuất pipeline check trong **final image**.

**Bài 34 — Chẩn đoán.** Một script lỗi `illegal option -- i` trên macOS nhưng `sed` có thể trỏ tới GNU `gsed` đã cài. Nêu quy trình kiểm shell, executable, argv, file và capability trước khi sửa.

**Bài 35 — Thiết kế tổng hợp.** Đặc tả một công cụ kiểm tra cây file chạy trên Ubuntu, macOS/FreeBSD và container BusyBox: định nghĩa OS/toolchain matrix, parser shell, handling filenames có dấu cách/newline/dấu gạch đầu, lệnh tìm file, đo bytes, lọc text, date UTC, SHA-256, output JSONL, exit-code contract, temp files/permissions, không log secrets, kiểm capability và negative tests. Phân biệt tính năng phải portable với dependency được ghi rõ; không sửa dữ liệu thật.

## 62. Ghi nhớ

- **GNU/BSD là các implementation của utilities, không phải hai phiên bản Bash.** Một script Bash có thể dùng BSD tools và một Linux container có thể chỉ có BusyBox.
- **POSIX định nghĩa một tập ngữ nghĩa chung**, còn `sed -i`, `find -printf`, `grep -P`, `sort -V`, GNU `date -d` và nhiều options khác có thể là extensions.
- **Công cụ thực tế được quyết định bởi `PATH`/alias/function và môi trường runtime**, không chỉ tên kernel từ `uname`.
- **GNU/BSD sed khác cách xử lý `-i`**. `-i.bak` là mẫu hỗ trợ phổ biến ở hai hệ nhưng vẫn cần backup, test và kiểm metadata; output-to-temp là phương án thay thế có giới hạn riêng.
- **`grep -E` và `grep -F` thường dễ di động hơn `-P`**. Exit `1` thường có nghĩa không match, không phải lỗi utility.
- **`find -printf` không phải predicate BSD phổ quát**; dùng `find -exec ... {} +` để truyền pathname nguyên vẹn thay vì parse text khi có thể.
- **Filename chứa newline và dấu cách cần framing đúng**. `find -print0 | xargs -0` phổ biến trên GNU/BSD nhưng không có nghĩa mọi environment hỗ trợ; phải kiểm empty-input behavior và lệnh có side effects.
- **`stat -c` vs `stat -f` dùng định dạng khác**, còn `wc -c` chỉ đáp ứng việc đếm bytes, không thay metadata đầy đủ.
- **GNU `date -d` và BSD date options khác nhau**; logic lịch/timezone/DST phải được kiểm bằng test, không thay phép cộng ngày với cộng số giây vô điều kiện.
- **`readlink -f`, `sort -V`, `ls --color`, `install -D` và tar-specific flags không phải lựa chọn có ở mọi BSD**.
- **`cp`/`tar` không tự bảo đảm giữ cùng owner/mode/ACL/symlink/xattrs trên mọi filesystem**. Phải kiểm artifact và restore thực tế.
- **`sha256sum` và `shasum -a 256` là các interface khác nhau**, còn Base64 là encoding không phải encryption.
- **Shell syntax có giới hạn độc lập với utility syntax**: Bash arrays/`[[ ]]` không phải POSIX `sh`, dù toolchain đã cài GNU coreutils.
- **Locale, encoding, UTF-8, timezone và output format ảnh hưởng tính di động** ngay cả khi options giống nhau.
- **PowerShell alias/cmdlet xử lý object không đồng nghĩa GNU/BSD text tools**, và chạy qua WSL/container có thể chọn process/toolchain khác.
- **Chọn chiến lược tường minh**: portable subset hoặc dependency GNU/BSD đã được quản lý. Kiểm capability bằng file thử, pin tool versions và test trong **đúng CI runtime**.
- **Mọi script có side effects cần dữ liệu thử, quyền tối thiểu, mã thoát rõ và rollback có kiểm soát** trước khi triển khai trên hệ thống thật.

Hiểu **khác biệt giữa công cụ GNU và BSD** giúp bạn không chữa sai lỗi “lệnh không chạy trên macOS” bằng cách đổi shell, thay OS hoặc cấp quyền cao không cần thiết. Trước một lệnh quan trọng, hãy kiểm **shell nào parse**, **executable nào được tìm**, **option nào được hỗ trợ**, và **output/exit status có đúng hợp đồng hay không**. Từ đó, script Bash/PowerShell và workflow CI có thể chạy một cách dự đoán được trên nhiều môi trường mà vẫn an toàn với đường dẫn, dữ liệu và tài nguyên của người dùng.
