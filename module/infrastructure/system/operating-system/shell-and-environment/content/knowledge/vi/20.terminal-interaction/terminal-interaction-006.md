# Hoàn thành lệnh và tra cứu trợ giúp

Khi làm việc trong terminal, người dùng thường biết **mục tiêu** nhưng chưa nhớ đầy đủ tên lệnh, tham số hoặc đường dẫn. Thay vì gõ thử nhiều lần hay sao chép một lệnh chưa hiểu từ Internet, hãy tận dụng hai nhóm công cụ có sẵn trong môi trường dòng lệnh:

1. **Hoàn thành lệnh (command-line completion):** shell hoặc chương trình chỉnh sửa dòng lệnh đề xuất phần còn thiếu khi bạn đang gõ.
2. **Tra cứu trợ giúp (command discovery and help):** tìm đúng lệnh đang được phân giải, đọc cú pháp, ý nghĩa tham số, ví dụ và điều kiện sử dụng trước khi thực thi.

Trong **Bash**, thao tác quen thuộc là nhấn `Tab`, dùng `type`, `help`, `man`, `info`, `apropos` và `--help`. Trong **PowerShell**, mô hình tương ứng có `Get-Command`, `Get-Help`, `Get-Member` và khả năng completion của host/PSReadLine. Trong **Windows CMD**, có cơ chế hoàn thành tên file theo cấu hình, cùng `help`, `/?` và `where`.

Bài thuộc chương **Tương tác terminal** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm không phải học thuộc mọi phím tắt, mà là xây dựng thói quen **tìm đúng lệnh – kiểm tra cú pháp – hiểu cách shell phân giải – hoàn thành đối số an toàn – rồi mới chạy**, đặc biệt khi thao tác với đường dẫn, quoting, biến môi trường, pipeline và script.

## 1. Hai bước hỗ trợ nhau, nhưng không giống nhau

**Completion** trả lời: “Với những ký tự tôi đã gõ, hiện có những khả năng điền tiếp nào?”

**Help** trả lời: “Lệnh này làm gì, nhận tham số nào, trạng thái lỗi ra sao và ví dụ nào phù hợp?”

| Tình huống | Dùng completion để | Dùng help để |
| --- | --- | --- |
| Không nhớ chính xác tên executable | Đề xuất tên bắt đầu bằng chuỗi đã gõ. | Kiểm tra executable thực nằm ở đâu và công dụng. |
| Đường dẫn dài, có dấu cách | Điền phần path phù hợp ngữ cảnh. | Xác minh quy tắc pathname/option của lệnh đích. |
| Không nhớ option | Một số completer gợi ý tên option. | Xem option có nghĩa gì, giá trị hợp lệ và tác dụng phụ. |
| Dùng alias hoặc function | Có thể hoàn thành tên đã biết. | Xem alias/function có che lệnh thật hay không. |
| Lệnh native và shell builtin trùng tên | Có thể hiện tên giống nhau. | Phân biệt phiên bản thực sự sẽ chạy. |
| Chạy script trong CI | Ít hoặc không sử dụng completion tương tác. | Dùng help và tài liệu để viết lệnh có tham số rõ ràng. |

**Completion không phải bộ kiểm định.** Một đề xuất hiện ra không khẳng định lệnh sẽ chạy thành công, an toàn, tương thích phiên bản, có quyền truy cập hoặc không làm mất dữ liệu.

```mermaid
flowchart TD
    A["Có mục tiêu thao tác"] --> B["Xác định shell đang dùng"]
    B --> C["Tìm tên lệnh và vị trí phân giải"]
    C --> D["Đọc help / syntax / ví dụ"]
    D --> E["Dùng completion để giảm lỗi gõ"]
    E --> F["Kiểm tra quoting, path và tác dụng phụ"]
    F --> G["Chạy với đầu vào thử hoặc có kiểm soát"]
    G --> H["Kiểm tra stdout, stderr và exit status"]
```

## 2. Completion là chức năng của ai?

Khi bạn nhấn một phím trong terminal, nhiều lớp phần mềm tham gia:

- **Terminal emulator:** nhận phím và gửi ký tự hoặc chuỗi điều khiển tới chương trình đang chạy.
- **Shell tương tác:** Bash, PowerShell, CMD hoặc shell khác xử lý dòng lệnh.
- **Bộ chỉnh sửa dòng lệnh:** Bash thường dùng **Readline**; PowerShell có thể dùng **PSReadLine**; CMD có cơ chế dòng lệnh riêng.
- **Completion engine / script completion:** quyết định đề xuất từ lệnh, biến, path, tham số hoặc dữ liệu động.

Trong một script chạy không tương tác như `bash script.sh`, thường không có người gõ `Tab`; **completion là hỗ trợ soạn lệnh**, không phải thành phần tự động hóa bắt buộc.

### 2.1. Điều kiện để phím tắt hoạt động

Hành vi của `Tab`, `Ctrl+Space`, `Ctrl+R` hay phím mũi tên tùy thuộc:

1. Shell và phiên bản.
2. Chế độ tương tác, cấu hình shell.
3. Readline, PSReadLine hoặc công cụ line editor.
4. Terminal/IDE/SSH client có chiếm phím hay không.
5. Completion script và phần mềm đích đã được cài đặt chưa.

Ví dụ Bash tương tác có thể kiểm tra cờ `i` trong biến `$-`:

```bash
case $- in
  *i*) printf 'Bash dang o che do interactive\n' ;;
  *)   printf 'Bash khong o che do interactive\n' ;;
esac
```

Đây là mẫu **dành cho Bash**; `$-` là chuỗi các shell flags hiện hành, không phải danh sách job. Cách này giúp giải thích vì sao cùng một lệnh có Tab completion trong terminal nhưng không có khi chạy qua một script CI.

## 3. Bash: hoàn thành tên lệnh bằng `Tab`

Trong một phiên **Bash tương tác**, thử gõ một phần tên lệnh, ví dụ:

```text
pri
```

Rồi nhấn **`Tab`**. Tùy những lệnh có trong môi trường, shell có thể điền tên còn thiếu, hoặc không tự chọn nếu có nhiều ứng viên. Ở nhiều cấu hình Readline/Bash, nhấn `Tab` lần nữa sẽ hiển thị các ứng viên; một số cấu hình cần thao tác phím khác hoặc hiển thị danh sách ngay.

**Không nhấn Enter khi chưa kiểm tra câu lệnh vừa hoàn thành.** Completion chỉ sửa dòng đang nhập; Enter mới thực sự yêu cầu shell phân tích và thực thi nó.

### 3.1. Những loại tên thường được hoàn thành

Bash có thể đề xuất:

- **Tên lệnh:** executable được tìm qua `PATH`, shell builtin, alias/function theo ngữ cảnh.
- **Đường dẫn:** tệp và thư mục từ phần path đang gõ.
- **Tên biến:** trong một số ngữ cảnh như sau dấu `$`.
- **Tên người dùng:** với những cơ chế completion phù hợp khi gõ `~user`.
- **Option và subcommand:** nếu có bộ **programmable completion** cho công cụ đích.
- **Tên host hoặc đối tượng khác:** phụ thuộc cấu hình và trình hoàn thành đã đăng ký.

Không phải máy nào cũng hỗ trợ tất cả các nhóm trên. **Completion mặc định cho path** và **completion có lập trình cho ứng dụng** là hai lớp khác nhau.

### 3.2. Vì sao một phần tên lệnh có thể không ra đúng kết quả?

Giả sử bạn muốn chạy `git` nhưng gõ `gi<Tab>`. Nếu trong `PATH` có nhiều executable bắt đầu bằng `gi`, hệ thống không thể biết chắc bạn muốn cái nào. Tương tự, một alias/function trùng tên với chương trình ngoài có thể làm cách phân giải tên khác dự kiến.

Kiểm tra bằng các lệnh Bash:

```bash
type -a git
command -v git
```

- `type -a` cho biết các dạng phân giải mà Bash nhìn thấy, có thể bao gồm alias, function, builtin và executable trong `PATH`.
- `command -v` in thông tin vị trí/tên lệnh theo quy tắc của shell; không phải lúc nào cũng là **đường dẫn tuyệt đối đến một executable**.
- Nếu `git` chưa cài, các lệnh trên có thể báo không tìm thấy. Đó là tình huống bình thường cần xử lý, không phải lỗi do `Tab`.

**`PATH` quyết định một phần danh sách lệnh tìm được.** Nếu một thư mục trên `PATH` do người khác có thể ghi, bạn có thể nhìn thấy hoặc thực thi một lệnh giả mạo tên quen thuộc. Completion không làm lệnh đó đáng tin hơn.

## 4. Bash: hoàn thành đường dẫn, khoảng trắng và ký tự đặc biệt

Đây là ứng dụng completion thường xuyên nhất. Một đường dẫn có thể dài, chứa dấu cách, dấu nháy hoặc ký tự shell đặc biệt. `Tab` giúp giảm gõ sai, nhưng **bạn vẫn phải hiểu quoting và word splitting**.

Giả sử có thư mục:

```text
project data/
```

Khi nhập:

```text
cd pro
```

và nhấn `Tab`, Bash/Readline có thể đề xuất hoặc điền đường dẫn tương ứng. Tùy ngữ cảnh và cấu hình, chuỗi hoàn thành có thể được escape hoặc đặt trong dấu nháy. Các dạng hợp lệ trong Bash có thể gồm:

```bash
cd 'project data'
cd "project data"
cd project\ data
```

Đây là **ba cách biểu diễn cùng một đối số đường dẫn** trong trường hợp văn bản thông thường. Dấu cách phải thuộc về **một đối số**, không được vô tình tách thành hai phần.

### 4.1. Completion không thay thế quoting

Lệnh:

```bash
cd project data
```

bị shell chia thành hai đối số `project` và `data` trước khi `cd` xử lý, và có thể thất bại. Completion có thể giúp tạo một dòng đúng cú pháp, nhưng khi bạn **sửa tay** phần đã hoàn thành, vẫn phải bảo toàn quoting.

Các ký tự cần chú ý khi viết script hoặc copy/paste command:

| Ký tự / cấu trúc | Nguy cơ trong Bash nếu để không được quote |
| --- | --- |
| Dấu cách, tab, newline | Phân tách từ theo ngữ cảnh shell. |
| `*`, `?`, `[...]` | Mở rộng mẫu pathname (*glob*). |
| `$`, `$(...)` | Mở rộng biến hoặc chạy command substitution. |
| `;`, `&`, `|` | Ký hiệu điều khiển danh sách lệnh/pipeline. |
| `>`, `<` | Redirection. |
| Dấu nháy đơn/kép | Thay đổi cách shell đọc các ký tự tiếp theo. |

Không ghép đường dẫn hoặc tham số chưa tin cậy thành một chuỗi rồi gọi `eval`. **Completion giúp soạn**, không bảo vệ khỏi command injection.

### 4.2. Hoàn thành pathname không bảo đảm tệp còn tồn tại

Giữa lúc completion liệt kê path và lúc Enter:

- File có thể bị xóa, đổi tên hoặc thay thế.
- Quyền đọc/ghi có thể đổi.
- Symlink có thể trỏ tới mục tiêu khác.
- Working directory có thể thay đổi.
- Path do chương trình completion trả về có thể không phản ánh chính sách an toàn của ứng dụng.

Với thao tác ghi hoặc xóa dữ liệu, phải **kiểm tra lại đường dẫn và quyền ngay khi thực hiện**, không xem việc `Tab` tìm được tên là xác nhận hợp lệ.

### 4.3. Tên tệp có newline hoặc byte đặc biệt

Bash và các công cụ Unix-like có thể gặp pathname chứa tab/newline. Danh sách ứng viên completion hiển thị **theo dòng** dễ gây nhầm ranh giới. Trong script xử lý nhiều pathname, không dùng đầu ra `compgen -f` hoặc `ls` rồi chia theo newline làm giao thức dữ liệu.

Khi cần xử lý tên file bất kỳ, dùng cơ chế pathname an toàn như `find -exec`, `find -print0` kết hợp công cụ hỗ trợ NUL, hoặc API file thích hợp. Completion chỉ là công cụ **tương tác để chọn một path**, không phải serializer dữ liệu.

## 5. Bash: programmable completion và `bash-completion`

Một số chương trình có subcommand/option phức tạp. Người dùng gõ:

```text
tool --mo
```

rồi `Tab` có thể thấy tham số như `--mode`. Kết quả đó **không nhất thiết do Bash tự biết giao diện của chương trình**. Nó có thể đến từ **completion function/script** do ứng dụng, bản phân phối Linux hoặc gói như `bash-completion` cung cấp.

Tính năng Bash gọi là **programmable completion**. Nó cho phép đăng ký cách sinh ứng viên cho một command name cụ thể.

### 5.1. Kiểm tra có completion cho lệnh hay chưa

Trong một Bash có tính năng programmable completion:

```bash
help complete
help compgen

complete -p
```

`complete -p` liệt kê các completion specification đã đăng ký trong Bash hiện tại. Kết quả có thể dài hoặc rỗng tùy cấu hình. Muốn hỏi riêng về một lệnh:

```bash
complete -p git
```

Nếu không có specification cho `git`, lệnh có thể trả lỗi; điều này **không chứng minh chương trình `git` không được cài**. Hai câu hỏi khác nhau:

- `type -a git`: Bash có phân giải được tên lệnh không?
- `complete -p git`: Bash hiện tại có đăng ký bộ hoàn thành riêng cho tên đó không?

### 5.2. Khả năng mặc định và khả năng của plugin

| Nguồn ứng viên | Ví dụ | Phụ thuộc |
| --- | --- | --- |
| Tên file/thư mục | `./reports/` | Filesystem và shell/Readline. |
| Tên command | `git`, `grep`, function | `PATH`, builtin, function, alias và cấu hình. |
| Tên option/subcommand | `git --...`, `tool subcommand` | Completion script của công cụ hoặc quy tắc Bash đã đăng ký. |
| Dữ liệu từ ứng dụng | Tên branch, container, cluster | Hoạt động của completer; có thể cần chạy subprocess, đọc config hoặc truy cập mạng. |

**Đừng tự động nạp completion script lạ.** Một Bash completion function có thể là **mã thực thi trong môi trường shell đang tương tác**. Nhấn `Tab` có thể khiến completion engine chạy hàm hoặc lệnh bên ngoài để lấy danh sách. Do đó, nguồn file completion và những gì nó làm cần được xem xét như mọi đoạn shell code khác.

### 5.3. Chẩn đoán khi Tab không gợi ý option

Kiểm tra lần lượt:

1. Bạn có đang dùng Bash tương tác không?
2. Lệnh đích đã cài và phân giải được chưa?
3. Tên lệnh có đang bị alias/function khác che không?
4. Có programmable completion được đăng ký không?
5. Gói completion có được cài và nạp trong phiên hiện tại không?
6. Phiên shell và ứng dụng có cùng phiên bản mà completion script hỗ trợ không?
7. Terminal/IDE có bắt phím `Tab` cho chức năng khác không?

Không kết luận công cụ bị hỏng chỉ vì Tab không điền một option. `--help`, manual hoặc tài liệu chính thức vẫn là cách đáng tin để tìm cú pháp.

## 6. Khám phá cơ chế completion trong Bash bằng `compgen`

`compgen` là builtin Bash có thể **liệt kê các ứng viên** theo tiêu chí, hữu ích khi muốn hiểu Bash gợi ý dựa vào đâu.

Ví dụ không cần sửa cấu hình:

```bash
compgen -c 'pri'
```

Tùy môi trường, lệnh in các tên command bắt đầu bằng `pri`. Kết quả có thể lặp vì một tên xuất hiện ở nhiều nguồn, và có thể không có gì nếu không tìm được.

Các ví dụ khác:

```bash
# Ten bien shell bat dau bang HOM
compgen -v 'HOM'

# Ten file thuong duoc Bash xem xet theo tien to
compgen -f './rep'

# Ung vien tu danh sach tu chon co dinh
compgen -W 'dev test prod' 't'
```

`compgen -W` ở đây không làm thay đổi biến hay đăng ký completion; nó liệt kê từ bắt đầu với tiền tố. Kết quả từ `compgen -f` phụ thuộc CWD và file thực, không được coi là định dạng lưu trữ đáng tin cho pathname bất kỳ.

### 6.1. `compgen` khác `complete`

| Builtin Bash | Chức năng |
| --- | --- |
| `compgen` | **Sinh/liệt kê** ứng viên dựa vào một quy tắc được yêu cầu. |
| `complete` | **Đăng ký/xem/xóa** quy tắc hoàn thành cho một tên lệnh. |
| `compopt` | Điều chỉnh một số tùy chọn completion theo ngữ cảnh. |
| `bind` | Xem/thay đổi key binding của Readline trong môi trường phù hợp. |

Có thể tra cú pháp:

```bash
help compgen
help complete
help compopt
help bind
```

Đây là builtin của Bash; POSIX `sh` không bắt buộc hỗ trợ chúng. Dùng `bash -c 'compgen ...'` không bảo đảm có cùng bộ completion đã được nạp trong terminal tương tác của người dùng.

## 7. Ví dụ đăng ký completion cho một lệnh giả định

Giả sử dự án có chương trình `democtl` nhận một trong ba giá trị `dev`, `test`, `prod`. Chúng ta chỉ muốn Bash **đề xuất các giá trị hợp lệ**. Ví dụ này dành cho một Bash **tương tác**, không tự tạo executable hay sửa file cấu hình shell.

```bash
_democtl_complete() {
  local current=${COMP_WORDS[COMP_CWORD]}

  # Vi du dung tu co dinh, khong chua dau cach.
  COMPREPLY=( $(compgen -W 'dev test prod' -- "$current") )
}

complete -F _democtl_complete democtl
```

Sau đó, nếu `democtl` thực sự được cài, khi gõ:

```text
democtl te<Tab>
```

Bash có thể đề xuất `test`. Lệnh `complete -F` **chỉ đăng ký cách hoàn thành trong Bash hiện tại**, không cài hay tạo chương trình `democtl`.

Giải thích:

- `COMP_WORDS`: mảng các từ của dòng đang được hoàn thành theo ngữ cảnh Bash.
- `COMP_CWORD`: chỉ số từ hiện tại trong `COMP_WORDS`.
- `COMPREPLY`: mảng mà completion function đặt các ứng viên.
- `compgen -W 'dev test prod'`: tạo ứng viên từ tập cố định.
- `complete -F ... democtl`: gắn completion function với command name `democtl`.

**Giới hạn quan trọng:** dạng `COMPREPLY=( $(compgen ...) )` dùng word splitting sau command substitution, nên **chỉ phù hợp ở ví dụ tập từ đơn giản, không có dấu cách và không có ký tự đặc biệt**. Không áp dụng nguyên xi cho pathname, bản ghi bất kỳ hoặc dữ liệu không tin cậy. Với một completer sản xuất, cần xử lý escaping, quotation, các đối số trước, phiên bản Bash và chính sách nguồn ứng viên phù hợp.

### 7.1. Xem và gỡ completion thử nghiệm

Trong chính phiên Bash đã đăng ký:

```bash
complete -p democtl
complete -r democtl
unset -f _democtl_complete
```

- `complete -p` hiển thị quy tắc.
- `complete -r` xóa quy tắc cho tên lệnh tương ứng.
- `unset -f` xóa định nghĩa function.

Các lệnh trên **chỉ dùng để gỡ quy tắc thử nghiệm mà bạn vừa tạo**; đừng xóa completion của phần mềm khác khi không biết ai quản lý. Thay đổi trong phiên hiện tại không nhất thiết được lưu sau khi mở terminal mới, trừ khi bạn chủ động sửa file cấu hình shell — bài này **không yêu cầu** làm điều đó.

### 7.2. Vì sao không viết completer chạy thao tác có tác động?

Một script completion **có thể được gọi chỉ vì người dùng nhấn `Tab`**. Vì vậy, không thiết kế completer mà mỗi lần gợi ý lại:

- Ghi đè file hoặc chạy deployment.
- Gọi API tạo/xóa tài nguyên.
- Đọc secret rồi in ra terminal.
- Truy vấn mạng tốn kém, không timeout hoặc làm lộ credential.
- Chạy mã tải về từ nguồn chưa được xác minh.

Ứng viên completion nên được sinh từ dữ liệu **đọc-only, có giới hạn**, có cache/timeout khi cần và không có side effect vượt quá mức được người dùng dự kiến.

## 8. Bash Readline: kiểm tra phím tắt, không giả định cấu hình

Bash tương tác thường dùng thư viện **Readline** để chỉnh sửa dòng lệnh. Ngoài `Tab`, các thao tác thường gặp ở cấu hình Emacs-like mặc định gồm:

| Thao tác | Tác dụng thông dụng | Lưu ý |
| --- | --- | --- |
| `Tab` | Yêu cầu completion. | Cách hiện menu phụ thuộc cấu hình. |
| `Ctrl+A` | Về đầu dòng đang nhập. | Có thể bị terminal/ứng dụng chặn. |
| `Ctrl+E` | Đến cuối dòng đang nhập. | Không chạy lệnh. |
| `Ctrl+R` | Tìm lệnh trong history theo hướng ngược. | History có thể chứa dữ liệu nhạy cảm. |
| Mũi tên lên/xuống | Duyệt lệnh trước đó. | Không đảm bảo mọi terminal giống nhau. |
| `Ctrl+C` | Thường ngắt dòng lệnh hiện tại hoặc tác vụ foreground. | Không phải phím completion; có thể gửi `SIGINT`. |

Có thể tra các binding hiện hành ở Bash:

```bash
bind -P
```

Kết quả phụ thuộc Readline, chế độ chỉnh sửa và cấu hình hiện tại. `bind` của Bash không phải API của PowerShell/CMD. Không thay đổi hàng loạt key binding trong một terminal đang có workflow quan trọng chỉ để thử một phím tắt.

### 8.1. History search không phải help

`Ctrl+R` giúp tìm **lệnh bạn đã dùng**, nhưng một lệnh trước đó có thể sai hoặc không phù hợp ở thư mục/máy hiện tại. Đừng tự động chạy lại câu lệnh có `rm`, `mv`, `sudo`, chuyển hướng `>` hoặc thao tác mạng mà chưa đọc toàn bộ dòng.

History còn có thể chứa token hoặc đường dẫn nhạy cảm. Không dán hoặc chia sẻ toàn bộ history như một cách nhờ người khác tra cứu lệnh.

## 9. Trước khi hỏi “lệnh này dùng thế nào?”, hãy tìm đúng lệnh

Tên `test`, `printf`, `echo`, `pwd` hoặc `time` có thể liên quan tới **shell builtin**, **keyword**, **alias**, **function** hoặc **external executable**. Tài liệu của một bản không nhất thiết khớp bản sẽ chạy.

Bash:

```bash
type -a printf
type -a pwd
type -a test
type -a ls
```

Tùy hệ, kết quả có thể cho thấy builtin cùng executable riêng, hoặc một alias/function đã được định nghĩa.

Ví dụ khác:

```bash
command -v printf
type printf
```

`command -v` và `type` hữu ích để **khám phá cách shell phân giải tên**. Chúng không tự chứng minh tệp trong `PATH` an toàn hoặc bản chương trình được cài có đúng option bạn thấy trên một website.

### 9.1. Vì sao `which` không luôn là câu trả lời đầy đủ?

Trên nhiều hệ có tiện ích `which`, người dùng quen chạy:

```bash
which grep
```

Nó có thể hữu ích để tìm executable trong `PATH`, nhưng hành vi khác giữa hệ và thường **không phản ánh đầy đủ alias, function, builtin** của Bash gọi. Một số shell cung cấp `which` dạng function hoặc builtin riêng.

Khi muốn biết **Bash hiện tại sẽ hiểu tên nào**, ưu tiên `type -a` hoặc `command -v`; khi muốn danh sách executable ở `PATH`, dùng công cụ phù hợp và kiểm tra kết quả.

## 10. `help`: tài liệu cho builtin và cú pháp Bash

`help` là builtin của Bash, dùng để xem trợ giúp về những lệnh builtin, keyword và cấu trúc được hỗ trợ.

```bash
help
help cd
help read
help test
help printf
help for
help [[
```

Các ví dụ thường cung cấp cách dùng và giải thích cú pháp tương ứng. Chẳng hạn, `help read` có thể mô tả các tùy chọn như `-r`, `-a`, `-p` tùy bản Bash; cần đọc **đúng bản Bash đang chạy**.

### 10.1. `help` và `--help` không thay thế nhau

| Ví dụ | Ai cung cấp tài liệu? |
| --- | --- |
| `help cd` | Bash builtin help cho `cd`. |
| `help read` | Bash builtin help cho `read`. |
| `bash --help` | Trình thực thi Bash in phần trợ giúp CLI của chính nó. |
| `grep --help` | Chương trình `grep` nếu bản đó hỗ trợ `--help`. |
| `git --help` | Cơ chế trợ giúp của `git` nếu có. |

Không nên chạy:

```bash
cd --help
```

rồi mặc định đó sẽ hoạt động như GNU `grep --help`: `cd` là builtin với giao diện riêng và `--help` **không phải option chuẩn bắt buộc của mọi lệnh**. Cũng không nên dùng `help grep` rồi kết luận `grep` không tồn tại nếu Bash báo không có chủ đề trợ giúp: `grep` thường là chương trình ngoài.

### 10.2. Giới hạn của các ví dụ in từ help

Một tài liệu có thể bao gồm:

- Tên và dạng cú pháp option.
- Điều kiện shell hỗ trợ.
- Kiểu và số lượng đối số.
- Exit status.
- Ví dụ theo giả định về filesystem/permission.

**Đọc help không cấp quyền truy cập**. Một ví dụ như `command --force` hoặc redirect ghi đè vẫn có thể phá dữ liệu khi áp dụng không kiểm soát. Đừng nhầm “đây là cú pháp hợp lệ” với “đây là lựa chọn an toàn cho dữ liệu đang có”.

## 11. `man`: manual page và cách đọc có mục tiêu

Trên nhiều hệ Unix-like, `man` mở **manual page** được cài đặt cho chương trình hoặc chủ đề:

```bash
man ls
man grep
man bash
```

Nếu `man` chưa cài hoặc thiếu manual page, lệnh có thể thất bại. Máy/container tối giản không nhất thiết có database manual đầy đủ.

### 11.1. Những phần nên đọc trong manual

| Mục thường gặp | Cần tìm |
| --- | --- |
| `NAME` | Lệnh làm gì ở mức ngắn. |
| `SYNOPSIS` | Cú pháp, option và vị trí đối số. |
| `DESCRIPTION` | Hành vi chi tiết, điều kiện. |
| `OPTIONS` | Ý nghĩa cờ, giá trị, xung đột. |
| `EXAMPLES` | Cách dùng trong bối cảnh cụ thể nếu có. |
| `EXIT STATUS` | Mã thành công, lỗi và trường hợp đặc biệt. |
| `ENVIRONMENT` | Biến môi trường ảnh hưởng hành vi. |
| `FILES` | File cấu hình và vị trí liên quan. |
| `SEE ALSO` | Lệnh/tài liệu bổ trợ. |

Không phải manual page nào cũng có đủ các mục. Với script tự động, mục **EXIT STATUS** và **ENVIRONMENT** thường quan trọng không kém ví dụ option.

### 11.2. Điều hướng trong trình xem manual

Trên nhiều hệ `man` dùng pager như `less`. Các phím thường gặp:

- `Space` hoặc Page Down: đi tiếp.
- `b` hoặc Page Up: quay lại, tùy pager.
- `/pattern`: tìm từ khóa trong trang.
- `n`: tới kết quả tìm kiếm kế tiếp.
- `q`: thoát pager.

Các phím trên **phụ thuộc pager thật**. Không nên dùng những phím có tác dụng khác khi terminal được cấu hình dùng một viewer riêng. Nếu terminal bị kẹt ở màn hình manual, thử `q` trước thay vì đóng cả phiên làm việc.

### 11.3. Manual có nhiều section

Trong các hệ Unix có hệ thống manual phân section, các số thường gặp:

| Section thường gặp | Nội dung |
| --- | --- |
| `1` | Lệnh người dùng/executable. |
| `2` | System calls. |
| `3` | Library functions. |
| `4` | Tệp thiết bị/giao diện đặc biệt. |
| `5` | File format và cấu hình. |
| `7` | Quy ước, tổng quan và chủ đề hỗn hợp. |
| `8` | Công cụ quản trị hệ thống. |

Ví dụ:

```bash
man 1 printf
man 5 passwd
```

Manual trong section `1` cho một executable không tự là cùng tài liệu với **builtin `printf` của Bash**; muốn hỏi builtin, dùng `help printf`. Tên trang và section cụ thể phụ thuộc gói tài liệu có trên máy.

### 11.4. Tìm trong manual khi chưa biết tên lệnh

Hai công cụ thông dụng:

```bash
man -k archive
apropos archive
whatis grep
```

- `man -k` hoặc `apropos` thường tìm trong **mô tả ngắn của manual page** bằng keyword/pattern.
- `whatis` thường tra mô tả một dòng theo tên.
- Kết quả phụ thuộc **database manual** đã được xây dựng/cập nhật và ngôn ngữ của tài liệu cài đặt.

Nếu kết quả rỗng, có thể thiếu trang manual hoặc database, **không có nghĩa hệ thống không có công cụ phù hợp**.

## 12. `info` và trợ giúp dạng liên kết chủ đề

Một số dự án GNU cung cấp tài liệu **Info**, có thể chi tiết hoặc tổ chức thành các node liên kết:

```bash
info
info bash
info coreutils
```

Những topic cụ thể và cách mở node khác nhau theo bản `info` và gói tài liệu. Trong trình xem Info dạng terminal, có thể dùng `?` để xem help của chính viewer và `q` để thoát; các phím di chuyển còn lại phụ thuộc viewer.

**Không giả định `info` luôn được cài** hoặc mọi chương trình đều có Info manual. Khi thiếu, chuyển sang `man`, `--help`, tài liệu cài đặt đi kèm hoặc nguồn chính thức của công cụ.

### 12.1. Chọn nguồn trợ giúp theo câu hỏi

| Bạn cần biết | Nguồn nên thử trước |
| --- | --- |
| Cú pháp `cd`, `read`, `set` trong Bash | `help cd`, `help read`, `help set`. |
| Options của executable `grep` | `grep --help`, `man grep`. |
| Hành vi của Bash/Readline | `man bash`, `info bash` nếu có. |
| Tìm công cụ theo chức năng khi chưa biết tên | `apropos`, `man -k`. |
| Tên lệnh hiện phân giải đến đâu | `type -a`, `command -v`. |
| Phần hướng dẫn dài/giải thích nền tảng | Full manual, Info hoặc tài liệu được cài đặt và xác minh phiên bản. |

Không có “một nguồn luôn đúng nhất” cho mọi công cụ. Trợ giúp đi cùng executable **phải được đối chiếu với chính executable đang chạy**, còn tài liệu trên mạng có thể mô tả một phiên bản khác.

## 13. Cách đọc cú pháp lệnh trong tài liệu

Ví dụ tài liệu mô tả:

```text
tool [-v] [-o OUTPUT] INPUT...
```

Theo quy ước thường gặp (không phải quy tắc bắt buộc cho mọi tác giả tài liệu):

- `tool`: tên chương trình.
- `[-v]`: option **có thể có hoặc không**.
- `[-o OUTPUT]`: option và giá trị đi kèm.
- `INPUT...`: một hoặc nhiều đầu vào, tùy cách chương trình định nghĩa.
- Chữ viết hoa như `OUTPUT`, `INPUT`: **placeholder**, không nhất thiết phải gõ nguyên văn.
- Dấu `|` trong khối SYNOPSIS thường là cách mô tả **lựa chọn**, không nhất thiết là toán tử pipe của shell.

Khi tài liệu có:

```text
[-a | -b]
```

nó thường ngụ ý chọn một trong hai option theo quy ước tài liệu. Nhưng **không sao chép nguyên ngoặc vuông hoặc dấu `|` vào shell** nếu chúng chỉ là ký hiệu mô tả.

### 13.1. Dấu `--` và đối số bắt đầu bằng `-`

Nhiều executable Unix-like hỗ trợ dấu `--` để kết thúc option:

```bash
grep -F -- 'ERROR' './-strange-file.txt'
```

`grep` sẽ coi các thành phần sau `--` là dữ liệu/đối số, tránh nhầm chuỗi bắt đầu bằng `-` thành option. **Tuy nhiên `--` không được mọi chương trình hỗ trợ**, nên phải đọc help của đúng lệnh trước khi dùng.

### 13.2. Quoting và completion cần phối hợp

Ví dụ:

```bash
grep -F -- 'ERROR:' "$log_file"
```

- `-F` tìm literal.
- `'ERROR:'` là pattern cố định.
- `"$log_file"` giữ pathname trong **một đối số**.
- `$?` hoặc `if grep ...; then` được dùng để diễn giải status.

Ngay cả khi Tab điền path chính xác, người viết script vẫn phải **quote biến path khi mở rộng**, vì shell có thể thực hiện word splitting hoặc pathname expansion ở ngữ cảnh không quote.

## 14. Không biến lệnh trợ giúp thành hành động nguy hiểm

Để đọc help, bạn thường **không cần sửa dữ liệu**. Nhưng một số tiện ích không hỗ trợ `--help` hoặc hiểu tham số khác với mong đợi, nên việc thử bừa một option trên một command có tác động vẫn có rủi ro.

Các nguyên tắc:

1. **Ưu tiên lệnh trợ giúp đã được tài liệu hóa** (`help`, `man`, `Get-Help`, `/?`) thay vì gọi thao tác thật.
2. **Kiểm tra command resolution trước.** Một alias/function trùng tên có thể chạy mã khác.
3. **Đọc toàn bộ lệnh mẫu** trước khi Enter, nhất là `sudo`, `rm`, `mv`, `chmod`, redirection `>` và những công cụ deployment.
4. **Không chạy lệnh được completion đề xuất chỉ vì nó hiện ra.** Completer không kiểm tra quyền và tính đúng của đối số.
5. **Không source completion script chưa được kiểm toán** hoặc chép code vào `.bashrc` chỉ vì một hướng dẫn trên mạng bảo làm vậy.
6. **Không dùng `eval`** với tên lệnh hoặc output completion từ nguồn chưa tin cậy.
7. **Chú ý phiên bản.** Option có thể thay đổi giữa GNU/BSD, Linux/macOS hoặc phiên bản ứng dụng.
8. **Phân biệt xem tài liệu và tải tài liệu.** Cập nhật help/tra cứu online có thể cần mạng, quyền và chính sách doanh nghiệp.
9. **Bảo vệ dữ liệu nhạy cảm.** History, command line, output của help/completer có thể chứa đường dẫn hoặc tên tài nguyên riêng tư.

## 15. PowerShell: completion theo command, parameter, path và đối tượng

PowerShell có hệ thống command discovery và help mang tính **đối tượng** hơn shell Unix truyền thống. Trong một host hỗ trợ tương tác, nhấn `Tab` có thể hoàn thành tên cmdlet, function, alias, parameter, đường dẫn và một số giá trị tham số.

**PSReadLine** (khi được cài và nạp) bổ sung chức năng chỉnh sửa dòng lệnh, history và các kiểu completion/menu. Tuy nhiên, key binding thay đổi theo host, phiên bản và cấu hình người dùng.

### 15.1. Xem môi trường hiện tại

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
Get-Module PSReadLine
Get-PSReadLineKeyHandler
```

Nếu module/command PSReadLine không có trong phiên hiện tại, lệnh thứ ba có thể không tồn tại. Khi đó cần xem host đang dùng và module có được cài/nạp không; **không giả định `Ctrl+Space` hoặc `Tab` có cùng cách hiện menu trên mọi máy**.

### 15.2. Tìm cmdlet và tên lệnh bằng `Get-Command`

```powershell
Get-Command Get-ChildItem
Get-Command Get-ChildItem -Syntax
Get-Command -Name '*Item*'
```

- `Get-Command` tìm thông tin command có sẵn trong PowerShell: cmdlet, function, alias, application, script tùy ngữ cảnh.
- `-Syntax` đưa cú pháp parameter set theo thông tin command.
- Pattern `*Item*` là wildcard để tìm tên phù hợp, không phải regex.
- Kết quả có thể phụ thuộc các module được cài và cách autoload module.

Khi có tên trùng hoặc alias:

```powershell
Get-Command ls -All
Get-Alias ls
```

Trên nhiều cấu hình PowerShell, `ls` là alias tới `Get-ChildItem`; nhưng aliases có thể bị sửa, và trên môi trường khác có thể có executable tên `ls`. **Kiểm tra thực tế**, không suy diễn từ một hệ điều hành khác.

### 15.3. Tra cứu help của cmdlet

```powershell
Get-Help Get-ChildItem
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Full
Get-Help Get-ChildItem -Parameter LiteralPath
```

- `Get-Help` hiển thị thông tin trợ giúp của command hoặc topic.
- `-Examples` tập trung vào tình huống sử dụng.
- `-Full` cho nội dung đầy đủ hơn nếu tài liệu cài đặt có.
- `-Parameter` tra ý nghĩa một parameter cụ thể.
- `-Online` (nếu command có URL trợ giúp) thường mở trang web; cần kết nối và không phải môi trường nào cũng hỗ trợ.

Trong một số bản PowerShell, nội dung help mặc định chỉ có phần tóm tắt. Có thể xem cơ chế `Update-Help` để tải dữ liệu được module hỗ trợ, nhưng nó **có thể yêu cầu mạng và quyền ghi**; không chạy cập nhật hàng loạt nếu chưa được phép theo môi trường tổ chức.

### 15.4. Tìm topic dạng `about_*`

```powershell
Get-Help about_Quoting_Rules
Get-Help about_Parameters
Get-Help about_Pipelines
```

Các topic `about_*` giải thích cú pháp/ngữ nghĩa của PowerShell, rất hữu ích khi một lệnh không hỏng do cmdlet mà do **quoting, variable expansion hoặc pipeline**. Danh sách topic sẵn có phụ thuộc phiên bản và help files.

### 15.5. Xem object với `Get-Member`

PowerShell thường chuyển **object** qua pipeline chứ không chỉ byte stream. Khi không biết object có property nào:

```powershell
Get-Item -LiteralPath . | Get-Member
```

`Get-Member` cho biết kiểu dữ liệu, property và method của object đã nhận. Nó giúp bạn viết pipeline kiểu:

```powershell
Get-ChildItem -LiteralPath . |
    Where-Object { -not $_.PSIsContainer } |
    Select-Object Name, Length
```

Ví dụ này liệt kê tệp theo thuộc tính mà không phải parse các cột văn bản như từ `ls -l` rồi tách theo dấu cách. **Không mặc định mọi object đều có `Length` hữu ích**; kiểm tra kiểu và property với `Get-Member` khi cần.

### 15.6. Khi muốn xem command nào thực sự chạy

Trong PowerShell:

```powershell
Get-Command -Name where -All
Get-Command -Name where.exe -All
```

Trên Windows PowerShell, `where` thường là alias của `Where-Object`, trong khi `where.exe` là chương trình Windows dùng tìm executable/path. **Một tên không kèm extension có thể mang nghĩa khác Bash hoặc CMD.**

Đây là lý do `Get-Command` và `Get-Alias` nên được dùng **trước khi** lấy một ví dụ từ CMD rồi chạy nguyên trong PowerShell.

## 16. PowerShell: phím hoàn thành và cấu hình PSReadLine

Phím `Tab` thường hỗ trợ hoàn thành tên command, parameter hoặc path. Ở những cấu hình PSReadLine, các chức năng như **MenuComplete** có thể hiển thị danh sách để lựa chọn. Nhưng phím kích hoạt thực tế không giống nhau trên mọi terminal.

Có thể xem các key binding hiện tại:

```powershell
Get-PSReadLineKeyHandler
```

Ví dụ thiết lập trong **phiên hiện tại** nếu bạn chủ động muốn `Tab` gọi menu completion:

```powershell
Set-PSReadLineKeyHandler -Key Tab -Function MenuComplete
```

Lệnh trên **thay đổi trải nghiệm nhập lệnh của phiên PowerShell hiện tại**, không phải chỉ in help. Để sửa cấu hình lâu dài, cần quản lý profile; bài này không yêu cầu chỉnh profile. Nếu `PSReadLine` vắng mặt, lệnh không dùng được.

### 16.1. Native program completion không tự động biết mọi option

PowerShell có thể hoàn thành tên executable và path, nhưng không mặc định hiểu **toàn bộ option của mọi native CLI**. Một số công cụ cài `ArgumentCompleter` hoặc script tích hợp riêng. Khi Tab không gợi ý subcommand của một ứng dụng, vẫn phải tra **help chính ứng dụng**:

```powershell
git --help
```

nếu `git` đã cài, hoặc đọc tài liệu phù hợp của công cụ thật. Không dùng việc có completion làm bằng chứng option đó tương thích phiên bản đang chạy.

### 16.2. Tránh trộn help PowerShell với help của executable

`Get-Help Get-ChildItem` nói về **cmdlet PowerShell**. Còn `git --help` được chính **Git** xử lý theo giao diện CLI của Git. Với lệnh native, `$LASTEXITCODE` phản ánh status chương trình theo ngữ cảnh; với cmdlet, PowerShell có lỗi terminating/non-terminating và `ErrorAction`.

Không dịch máy móc `help cd` của Bash sang PowerShell: `cd` ở PowerShell thường là alias của `Set-Location`. Dùng `Get-Command cd`, rồi `Get-Help Set-Location` để tra giao diện thật.

## 17. Windows CMD: hoàn thành tên file và xem trợ giúp

**Command Prompt (`cmd.exe`)** có cơ chế hoàn thành tên file/thư mục tùy cấu hình, phiên bản Windows và chế độ kích hoạt. Không giả định `Tab` trong CMD hoạt động giống Bash, cũng không giả định CMD có programmable completion của Bash.

### 17.1. Bật/chẩn đoán completion trong CMD

Cơ chế completion của CMD liên quan tùy chọn như `/F:ON` và các ký tự hoàn thành tên file/thư mục. Có thể tra trước:

```bat
cmd /?
```

Trên những cấu hình CMD hỗ trợ, `cmd /F:ON` khởi động một instance CMD với file/directory name completion được bật; các phím điều khiển điển hình được mô tả trong help là **Ctrl+D cho tên thư mục** và **Ctrl+F cho tên file**, nhưng thiết lập có thể khác theo cấu hình hoặc terminal. Một số máy cho phép dùng `Tab` hoặc phím khác cho việc hoàn thành; hãy quan sát **trên đúng máy**.

Không bật/tắt các tùy chọn completion toàn hệ thống hoặc chỉnh Registry chỉ để làm một bài thử. Cơ chế CMD không cung cấp cùng tập completion có lập trình cho parameter/subcommand như Bash và PowerShell.

### 17.2. Trợ giúp của CMD

CMD thường có:

```bat
help
help dir
dir /?
copy /?
for /?
```

- `help` liệt kê hoặc mô tả những command được hỗ trợ.
- `command /?` là dạng trợ giúp phổ biến của cả lệnh nội bộ và nhiều executable Windows, **nhưng không phải mọi chương trình thứ ba đều bắt buộc hỗ trợ**.
- `for /?` rất có ích khi viết vòng lặp batch với các dạng `for /F`, `for /L`.
- Đọc help của đúng command trước khi dùng option `/S`, `/Q`, `/F` có khả năng xóa/ghi đè dữ liệu.

### 17.3. Tìm executable qua `where`

Trong CMD trên Windows:

```bat
where cmd
where notepad
echo %PATH%
echo %PATHEXT%
```

`where` tìm tên file/executable trong các vị trí theo quy tắc chương trình, thường liên quan `PATH` và phần mở rộng trong `PATHEXT`. Kết quả có thể rỗng nếu file không có, và không chứng minh executable đáng tin.

Trong **PowerShell**, dùng `where.exe` để gọi đúng tiện ích Windows khi cần, vì `where` có thể là alias `Where-Object`. Trong **Bash**, dùng `type -a` hoặc `command -v` để xem phân giải tên theo Bash. Không đổi qua lại ba môi trường mà giữ nguyên câu lệnh tìm command.

## 18. Bảng đối chiếu nhanh Bash, PowerShell và CMD

| Nhu cầu | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Hoàn thành tên lệnh/path | `Tab` trong shell tương tác, Readline. | `Tab`/PSReadLine theo host. | File/directory completion theo `cmd /F`, cấu hình phím. |
| Hoàn thành option/subcommand | Programmable completion (`complete`, `compgen`), gói completion. | Argument completion/PSReadLine, cơ chế cmdlet và tiện ích mở rộng. | Hạn chế; không cùng cơ chế tổng quát. |
| Xem lệnh đang phân giải | `type -a`, `command -v`. | `Get-Command -All`, `Get-Alias`. | `where` cho executable/path; internal command qua help. |
| Help của shell builtin | `help cd`, `help read`. | `Get-Help Set-Location`. | `help dir`, `dir /?`. |
| Help của native executable | `--help`, `man`, `info` khi hỗ trợ. | CLI help riêng (`--help`, `/?` tùy executable). | `/?` hoặc tùy cú pháp executable. |
| Tìm tài liệu theo keyword | `apropos`, `man -k`. | `Get-Help` với pattern/topic. | `help` và tài liệu ứng dụng; không có tương đương trực tiếp mọi mặt. |
| Khám phá cấu trúc output | Đọc tài liệu định dạng stdout/exit status; công cụ text. | `Get-Member`, `Get-Help`, object pipeline. | Thường văn bản; cần đọc help/output format. |
| Xác nhận lỗi | `$?`, `PIPESTATUS`/`pipefail` trong Bash phù hợp. | Cmdlet errors và `$LASTEXITCODE` của native. | `ERRORLEVEL`. |

**Không xem bảng là bộ lệnh chuyển đổi 1–1.** Ví dụ `help read` trong Bash có nghĩa khác `Get-Help` PowerShell hay `help` CMD. Mỗi môi trường có parser, phạm vi biến, command lookup và thông báo lỗi khác nhau.

## 19. Cách làm thực tế: tìm đúng lệnh trước khi viết pipeline

Giả sử yêu cầu là: **đếm số dòng có chuỗi `ERROR` trong một file log, nhưng không làm thay đổi file**. Trước khi viết script, hãy xác định shell và tra help.

### 19.1. Trong Bash

Bước khám phá:

```bash
type -a grep
type -a wc
grep --help
wc --help
```

Các lệnh trợ giúp của executable có thể in nhiều dòng; nếu cần chi tiết, dùng `man grep` và `man wc` khi có tài liệu.

Sau khi hiểu option, có thể kiểm tra một tệp đã tồn tại:

```bash
log_file='./app.log'

if [[ ! -r $log_file ]]; then
  printf 'Cannot read log: %s\n' "$log_file" >&2
  exit 2
fi

if count=$(grep -Fc -- 'ERROR' "$log_file"); then
  printf 'Matching lines: %s\n' "$count"
else
  status=$?
  case $status in
    1)
      # grep -c in so 0 khi khong co match.
      printf 'Matching lines: %s\n' "${count:-0}"
      ;;
    *)
      printf 'grep failed with status %s\n' "$status" >&2
      exit "$status"
      ;;
  esac
fi
```

**Lưu ý quan trọng:** một số bản `grep` khi dùng `-c` vẫn trả mã `1` nếu không có dòng khớp và in `0`, nên `if` cần phân biệt “không match” với lỗi thật. Nhưng `grep` có thể trả mã khác do lỗi I/O hoặc cú pháp; không thể hiểu mọi nonzero là “0 dòng”. Với yêu cầu phải chứng minh đã đọc toàn bộ file không lỗi, cần cơ chế kiểm tra nghiêm ngặt hơn, đặc biệt khi dùng các tùy chọn dừng sớm.

Ví dụ trên dùng `grep -F` để tìm **chuỗi literal**, `-c` để đếm **dòng khớp**; mỗi dòng có nhiều lần `ERROR` vẫn được tính **một dòng**. Path được quote. Ví dụ không ghi vào file log. Nếu script chạy dưới Bash khác phiên bản, luôn xác minh option có hỗ trợ.

### 19.2. Trong PowerShell

Khám phá trước:

```powershell
Get-Command Select-String -Syntax
Get-Help Select-String -Examples
Get-Help Select-String -Parameter SimpleMatch
```

Sau đó có thể dùng `Select-String` cho các trường hợp văn bản phù hợp. Nhưng phải đọc help để biết cách đếm **dòng khớp** chứ không mặc định object count bằng số lần xuất hiện chuỗi trong mọi trường hợp. `Select-String` có thể phát object chứa thông tin match, filename và line number; dùng `Get-Member` khi cần xác định property.

### 19.3. Trong CMD

Tra help của công cụ Windows thực:

```bat
findstr /?
find /?
```

Hai lệnh có khả năng và quy tắc tìm khác nhau; không tự giả định option của Unix `grep` như `-F`, `-c` sẽ dùng được trong CMD. Nếu nhiệm vụ đòi parse output phức tạp, cân nhắc PowerShell với dữ liệu dạng đối tượng thay vì cố mô phỏng mọi option Unix trong batch.

## 20. Khi nào nên dùng trang trợ giúp chính thức trên mạng?

Không phải công cụ nào cũng có manual cài sẵn. Có thể cần tài liệu nhà phát triển, nhưng hãy kiểm tra:

1. **Đúng sản phẩm và nhà phát hành:** tránh tài liệu không rõ nguồn.
2. **Đúng phiên bản:** option của bản mới chưa chắc có trên bản đang dùng.
3. **Đúng hệ điều hành/shell:** GNU/Linux, macOS/BSD, Windows PowerShell, PowerShell 7+ có khác biệt.
4. **Đúng nhóm lệnh:** alias, builtin, function hay native executable?
5. **Đúng mục tiêu và rủi ro:** ví dụ `--delete`, `--force`, `--recursive` phải được hiểu trước khi áp dụng.
6. **Dữ liệu riêng tư:** không gửi log, path nội bộ, token hoặc full command history tới nguồn ngoài chỉ để hỏi help.

Nếu tài liệu chính thức và help tại máy mâu thuẫn, **ưu tiên xác minh executable thực**, đọc changelog/version và thử trong môi trường an toàn. Không tự cập nhật gói, thực thi script cài đặt hoặc sửa shell profile chỉ vì website đề xuất.

## 21. Checklist chẩn đoán khi completion hoặc help không hoạt động

1. **Đúng shell chưa?** `bash`, `sh`, PowerShell, CMD hay terminal của IDE?
2. **Có tương tác không?** Tab completion thường không hoạt động trong batch/noninteractive shell.
3. **Phím có bị terminal giữ lại không?** Kiểm tra host/key bindings.
4. **Command có tồn tại và phân giải đúng không?** Bash `type -a`, PowerShell `Get-Command`, CMD `where`.
5. **Bạn đang hỏi builtin hay executable?** Dùng `help` hay manual phù hợp.
6. **`PATH`/`PATHEXT` có đúng không?** Đừng tự thêm thư mục không tin cậy.
7. **Completion có được cài/nạp không?** `complete -p` hoặc cơ chế của shell tương ứng.
8. **Option có thực sự được hỗ trợ không?** Kiểm tra `--help`, `/?`, `Get-Help`, version.
9. **File/đường dẫn có dấu cách không?** Dùng quote hoặc escaping phù hợp.
10. **Bạn có đang dùng nguồn dữ liệu chứa newline/NUL không?** Completion không phải parser pathname cho script.
11. **Trang manual/help có được cài đầy đủ không?** `man`/`info` có thể thiếu trên container tối giản; PowerShell help có thể chưa cập nhật.
12. **Có cần quyền hoặc kết nối mạng để cập nhật help không?** Không tự vượt chính sách.
13. **Một command lạ có thể đang che command thật không?** Alias, function hoặc executable giả ở đầu PATH.
14. **Có completer động không?** Nhấn Tab có thể chạy code phụ trợ, tạo truy vấn hoặc đọc tài nguyên.
15. **Tác vụ có nguy cơ ghi/xóa không?** Đọc toàn bộ lệnh sau completion trước khi Enter.

## 22. Bài thực hành

### Bài A — Hoàn thành tên lệnh trong Bash

Trong Bash tương tác, gõ một phần tên lệnh bạn đã biết (ví dụ `pri`) rồi nhấn `Tab`, quan sát danh sách ứng viên. **Không Enter ngay**. Dùng `type -a` để kiểm tra tên được chọn là builtin, alias, function hay executable.

Câu hỏi: vì sao cùng tiền tố trên hai máy có thể cho kết quả khác nhau? `PATH` và các completion scripts ảnh hưởng ra sao?

### Bài B — Hoàn thành path chứa dấu cách

Giả sử tên thư mục là `project data`. Viết ba dạng Bash hợp lệ để `cd` vào thư mục đó. Giải thích vì sao `cd project data` sai và vì sao việc Tab đề xuất path không bảo đảm file vẫn tồn tại khi command được chạy.

Không tạo/sửa tệp thật chỉ để làm bài nếu không có thư mục thử nghiệm.

### Bài C — Tìm lệnh thật

Trong Bash:

```bash
type -a printf
command -v printf
help printf
```

So sánh thông tin với `man 1 printf` nếu có. Tại sao manual của một executable cùng tên không nhất thiết là tài liệu của builtin Bash?

### Bài D — Khi `Tab` không gợi ý option

Giả sử gõ `git --<Tab>` nhưng không có danh sách option. Lập checklist ít nhất năm nguyên nhân khả dĩ: command chưa cài, Bash không tương tác, completion script chưa được nạp, version khác, terminal giữ phím hoặc quy tắc completion không hỗ trợ vị trí đó.

Bạn sẽ tra help bằng cách nào nếu Tab không hoạt động?

### Bài E — `compgen` và `complete`

Trong Bash:

```bash
compgen -W 'dev test prod' 't'
help compgen
complete -p
```

Dự đoán ứng viên của `compgen -W`. Phân biệt **sinh một danh sách ứng viên** với **đăng ký quy tắc** cho một tên lệnh.

Sau đó, nếu đang ở phiên thử nghiệm riêng, đăng ký completion `democtl` theo phần 7 và gỡ bằng `complete -r democtl`. Vì sao code ví dụ không thích hợp để sinh pathname bất kỳ chứa dấu cách?

### Bài F — Đọc manual đúng section

Dùng `man 1 printf` và `help printf` trên một hệ có manual tương ứng. Ghi lại khác biệt giữa executable và builtin. Nếu không có manual page, tìm bằng `whatis`, `apropos` hoặc nguồn khác có sẵn.

Tại sao tên command giống nhau vẫn có thể nhận các option khác nhau?

### Bài G — Đọc `SYNOPSIS`

Một trang help có:

```text
reporter [-v] [-o OUTPUT] INPUT...
```

Hãy giải thích dấu ngoặc vuông, chữ hoa và dấu ba chấm. Viết một ví dụ giả định truyền một file tên `input data.txt` mà vẫn giữ nguyên một đối số. Vì sao không được gõ nguyên dấu ngoặc vuông vào shell khi chúng chỉ là ký hiệu tài liệu?

### Bài H — PowerShell: khám phá, cú pháp, help

Trong PowerShell:

```powershell
Get-Command Get-ChildItem -Syntax
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Parameter LiteralPath
Get-Item -LiteralPath . | Get-Member
```

Phân biệt việc tìm **parameter**, tìm **ví dụ** và tìm **property/method của object**. Nếu `Get-Help` chỉ hiển thị tóm tắt, nên kiểm tra điều kiện nào trước khi chọn `Update-Help`?

### Bài I — Phân biệt `where` của PowerShell và CMD

Trong PowerShell, thử:

```powershell
Get-Command where -All
Get-Command where.exe -All
```

Trong CMD, xem `where /?`. Giải thích vì sao gõ `where something` có thể mang ý nghĩa khác nhau giữa hai shell và vì sao không sao chép máy móc một dòng CMD sang PowerShell.

### Bài J — Trợ giúp CMD và completion

Trong CMD:

```bat
cmd /?
help dir
dir /?
where cmd
```

Tìm trong `cmd /?` thông tin về `/F:ON`, các phím hoàn thành filename/directory trên phiên bản đang dùng. Tại sao không thể mặc định CMD có cùng programmable completion cho subcommand như Bash?

### Bài K — Đọc help trước khi chạy pipeline

Yêu cầu: đếm **số dòng có chuỗi literal `ERROR`** trong log văn bản. Chọn Bash hoặc PowerShell, rồi:

1. Xác định command thật và phiên bản.
2. Tra help về tìm literal và cách đếm dòng.
3. Xác định kết quả khi không có match khác lỗi I/O thế nào.
4. Viết lệnh có quoting cho path chứa dấu cách.
5. Đảm bảo **chỉ đọc** log, không truncate hoặc ghi đè.
6. Giải thích cách xem exit status và stderr.

Vì sao việc hoàn thành được tên `grep` hoặc `Select-String` chưa đủ để biết **tổng số dòng khớp** và chính sách lỗi?

### Bài L — Bảo mật completion

Một repository yêu cầu chạy:

```bash
source ./scripts/custom-completion.sh
```

mà bạn chưa xem nội dung file. Hãy giải thích rủi ro của việc source script này vào terminal tương tác, điều gì có thể xảy ra chỉ từ lần nhấn `Tab`, và quy trình review/giới hạn quyền trước khi cài completion vào profile.

**Kết quả cần đạt:** người học biết dùng **completion** để soạn lệnh nhanh hơn nhưng không nhầm nó với kiểm tra tính đúng; biết **tra đúng loại tài liệu cho đúng lệnh đang chạy**, đọc `SYNOPSIS`, option, exit status và phạm vi đường dẫn; thành thạo các đường tra cứu Bash (`type`, `help`, `man`, `info`, `apropos`), PowerShell (`Get-Command`, `Get-Help`, `Get-Member`) và CMD (`help`, `/?`, `where`), đồng thời hiểu rủi ro khi nạp programmable completion hoặc chạy lệnh chưa xác minh.
