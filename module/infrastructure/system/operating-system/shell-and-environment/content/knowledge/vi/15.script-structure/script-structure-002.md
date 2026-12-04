# Shebang và cách hệ thống chọn chương trình chạy

Bạn viết một script Bash chứa mảng và vòng lặp. Chạy `bash report.sh` thì hoạt động, nhưng chạy `./report.sh` lại báo lỗi, còn `sh report.sh` báo *syntax error*. Hoặc script chạy trên laptop nhưng không chạy được trong container với thông báo `bad interpreter`. Những tình huống này thường bắt nguồn từ **cách hệ thống lựa chọn chương trình thông dịch**, không chỉ từ bản thân nội dung script.

Một dòng mở đầu rất quen thuộc:

```bash
#!/usr/bin/env bash
```

được gọi là **shebang**. Nó gợi ý cho cơ chế thực thi trên nhiều hệ Unix dùng chương trình nào để đọc và chạy phần còn lại của tệp. Tuy nhiên, shebang **không được áp dụng như nhau trong mọi cách gọi script**, không tự cấp quyền thực thi, không tự cài Bash và không bảo đảm `PATH` đang trỏ tới phiên bản Bash mà bạn mong muốn.

Trong chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích cách shell và hệ điều hành phối hợp chọn chương trình chạy, cách đọc shebang, sự khác biệt giữa `./script`, `bash script`, `sh script` và `source`, cùng cách làm việc an toàn trên Linux, macOS, WSL, PowerShell và CMD. Mục tiêu là giúp bạn thiết kế script dễ kiểm thử, đáng tin cậy khi tự động hóa và biết cách điều tra khi cùng một tệp chạy khác nhau giữa các môi trường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả shebang `#!` hoạt động ở đâu và khi nào: đường đi từ lời gọi thực thi tệp tới **interpreter**.
- Phân biệt bốn cách chạy `./script.sh`, `bash script.sh`, `sh script.sh`, `. script.sh` hoặc `source script.sh`.
- Chọn có chủ đích giữa `#!/bin/bash`, `#!/usr/bin/env bash` và `#!/bin/sh` theo yêu cầu tương thích.
- Giải thích vai trò của **đường dẫn tuyệt đối tới interpreter**, `PATH`, quyền thực thi, working directory và các trường hợp interpreter không tồn tại.
- Nhận diện giới hạn của shebang: một dòng, tùy chọn interpreter, không phải câu lệnh shell thông thường, khác nhau theo hệ điều hành.
- Chẩn đoán lỗi `Permission denied`, `bad interpreter`, `No such file or directory`, `Exec format error` và lỗi phát sinh từ CRLF hoặc BOM.
- Biết tại sao `.ps1`, `.bat`, `.cmd`, PowerShell và Windows không tuân cơ chế shebang Unix giống Bash.
- Viết, thử nghiệm và kiểm tra một script có shebang bằng dữ liệu không quan trọng trước khi dùng trong CI, container hoặc production.

## 2. Shebang là gì?

Shebang là **hai ký tự đầu tiên** của một tệp script:

```text
#!
```

Theo sau `#!` thường là **đường dẫn tới chương trình thông dịch** cần chạy tệp. Ví dụ:

```bash
#!/bin/sh
```

hoặc:

```bash
#!/usr/bin/env bash
```

Trong nhiều hệ Unix và Linux, khi một chương trình yêu cầu hệ điều hành **thực thi trực tiếp** một tệp có shebang hợp lệ, cơ chế tải chương trình có thể đọc dòng đầu và chuyển việc chạy tệp sang interpreter được chỉ định.

```text
Người dùng gõ ./build.sh
            │
            ▼
Shell tra đường dẫn ./build.sh
            │
            ▼
Yêu cầu hệ điều hành thực thi tệp
            │
            ▼
Hệ thống nhận ra #! ở đầu file
            │
            ▼
Mở chương trình thông dịch được chỉ định
            │
            ▼
Interpreter đọc và chạy nội dung build.sh
```

Ví dụ tệp:

```bash
#!/usr/bin/env bash
printf 'Đây là script Bash\n'
```

Khi chạy tệp **trực tiếp** theo cơ chế hỗ trợ shebang, hệ thống có thể gọi `/usr/bin/env` với yêu cầu tìm `bash`, rồi Bash mới đọc nội dung script. Trong Bash, dòng `#!...` trông giống một dòng chú thích bắt đầu bằng `#`, nhưng ý nghĩa lựa chọn interpreter của nó xuất hiện **trước khi Bash đọc script**.

### 2.1. Ai xử lý shebang?

Có hai góc nhìn:

1. **Trình gọi** (terminal shell, ứng dụng khởi chạy, CI runner...) quyết định gọi tệp theo cách nào.
2. **Cơ chế thực thi tệp của hệ điều hành hoặc launcher** quyết định có hiểu tiền tố `#!` để mở interpreter không.

Trên Linux, cơ chế thực thi chương trình của kernel hỗ trợ script có shebang. Trên các hệ Unix khác, hành vi và giới hạn chi tiết có thể khác nhau. **Shebang không được POSIX chuẩn hóa đầy đủ như một cú pháp shell phổ quát** và Windows cũng không dùng cùng cơ chế native.

Quan trọng hơn: **nếu bạn gọi trực tiếp `bash script.sh` thì Bash đã được chọn trước**, nên không cần hệ điều hành dựa vào shebang của script để chọn Bash nữa.

## 3. Bốn cách chạy cùng một tệp không tương đương

Giả sử bạn có `demo.sh` trong thư mục hiện tại, và tệp bắt đầu bằng:

```bash
#!/usr/bin/env bash
```

Hãy phân biệt:

| Cách gọi | Ai được chọn trước để xử lý nội dung? | Shebang có quyết định interpreter không? | Ghi chú |
| --- | --- | --- | --- |
| `./demo.sh` | Cơ chế thực thi tệp theo nền tảng | **Có**, nếu được hỗ trợ và tệp được thực thi trực tiếp | Thường cần quyền thực thi trên Unix |
| `bash demo.sh` | Chương trình `bash` mà shell tìm và chạy | **Không** | Bash đọc tệp như đầu vào script |
| `sh demo.sh` | Chương trình `sh` mà shell tìm và chạy | **Không** | Có thể không hiểu tính năng riêng của Bash |
| `source demo.sh` | **Shell hiện tại** (trong Bash) | **Không** | Chạy trong ngữ cảnh hiện tại, có thể đổi biến/cwd |
| `. ./demo.sh` | **Shell hiện tại** (cú pháp POSIX `.`) | **Không** | Cần chú ý đường dẫn và phạm vi biến |

Đây là điểm cốt lõi của bài: **sự hiện diện của shebang không ép người dùng phải chạy theo nó khi họ đã chọn interpreter bằng cách gọi tường minh**.

### 3.1. Trường hợp `./demo.sh`

```bash
./demo.sh
```

Dấu `./` là đường dẫn tương đối tới tệp trong thư mục làm việc hiện tại. Shell chuẩn bị khởi chạy **tệp đó**, không tìm tệp cùng tên qua danh sách thư mục `PATH`.

Nếu có shebang hợp lệ và cơ chế nền tảng hỗ trợ, interpreter được chỉ định sẽ thực thi script. Trên Unix, tệp thường phải được đánh dấu có **quyền thực thi** đối với người dùng hiện tại.

Ví dụ:

```bash
chmod +x -- demo.sh
./demo.sh
```

`chmod +x` thay đổi quyền tệp trên hệ thống hỗ trợ quyền Unix. Chỉ áp dụng cho **tệp script của chính bạn** hoặc tệp đã được phép thay đổi; không dùng `chmod` một cách máy móc với file hệ thống.

### 3.2. Trường hợp `bash demo.sh`

```bash
bash demo.sh
```

Shell gọi chương trình `bash` (nếu tên `bash` được tìm qua quy tắc tra lệnh của shell). **Bash sẽ tự mở và đọc** tệp `demo.sh` được chỉ định, nên thường chỉ cần tệp đọc được; quyền `+x` trên chính file script **không phải điều kiện bắt buộc** cho cách gọi này.

Đổi shebang đầu tệp thành `#!/bin/sh` **không làm** lời gọi `bash demo.sh` tự chuyển sang `sh`. Interpreter đã được chọn là Bash. Dòng đầu là một chú thích đối với Bash.

### 3.3. Trường hợp `sh demo.sh`

```bash
sh demo.sh
```

Cách gọi này chọn chương trình `sh`, **không quan tâm shebang yêu cầu Bash**. Trên một số Linux, `/bin/sh` trỏ đến Dash hoặc shell khác với Bash; ở hệ khác, `sh` có thể là Bash chạy chế độ tương thích POSIX hoặc một implementation riêng.

Nếu script dùng Bash array hoặc `[[ ... ]]`, lời gọi `sh demo.sh` **không portable và có thể lỗi**. Đừng dùng `sh script.sh` chỉ vì tệp có đuôi `.sh` nếu tác giả đã yêu cầu Bash.

### 3.4. Trường hợp `source demo.sh` hoặc `. ./demo.sh`

```bash
source ./demo.sh
# hoặc, khi shell hiện tại hỗ trợ cú pháp POSIX:
. ./demo.sh
```

`source` trong Bash và lệnh `.` của POSIX cho shell **đọc và thực thi nội dung trong ngữ cảnh shell hiện tại**, thay vì tạo một interpreter mới độc lập theo shebang.

Hệ quả cần nhớ:

- Script có thể **thay đổi biến**, hàm, shell options, `PATH`, working directory hoặc trap của phiên đang dùng.
- `exit` trong tệp được source có thể **kết thúc chính shell đang dùng**.
- Shebang không được dùng để chọn một shell khác khi source; nếu bạn source mã Bash vào một shell không hỗ trợ Bash syntax, nội dung vẫn có thể lỗi.

Vì vậy, chỉ `source` tệp **được thiết kế rõ ràng** để chạy trong phiên hiện tại, chẳng hạn tệp khai báo cấu hình/hàm mà bạn tin cậy. Không source một script bất kỳ như cách “sửa lỗi permission”.

## 4. Shebang dạng đường dẫn trực tiếp: `#!/bin/bash`

Một lựa chọn thường gặp:

```bash
#!/bin/bash
```

Nó yêu cầu interpreter tại **đường dẫn tuyệt đối** `/bin/bash`. Điều này có lợi nếu máy đích thực sự có Bash ở vị trí đó:

- Không phụ thuộc việc chọn tên `bash` trong `PATH` của tiến trình gọi.
- Có thể giảm rủi ro chạy nhầm interpreter do `PATH` bị đặt không phù hợp.
- Dễ xác định chương trình sẽ được gọi khi đường dẫn interpreter là cố định.

Tuy nhiên, **đường dẫn đó không tồn tại trên mọi máy**. Một số môi trường có Bash tại `/usr/bin/bash`; một số container tối giản không cài Bash; một số hệ Unix dùng shell khác làm shell mặc định.

Ví dụ:

```bash
#!/bin/bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
```

Khi kernel cố khởi chạy script có interpreter `/bin/bash` không tồn tại, câu lệnh trực tiếp có thể báo lỗi dù **tệp script chính vẫn đang tồn tại**. Điều cần sửa có thể là **interpreter path**, không phải đường dẫn file script.

### 4.1. Đường dẫn tuyệt đối không đồng nghĩa phiên bản cố định

Ngay cả khi `/bin/bash` tồn tại, file đó có thể thuộc phiên bản Bash khác với máy phát triển hoặc được cập nhật theo hệ điều hành. Nếu script cần tính năng chỉ có từ phiên bản nhất định, hãy kiểm tra yêu cầu phiên bản **ngay trong quá trình kiểm thử/khởi tạo** và công bố điều kiện chạy.

Ví dụ Bash:

```bash
#!/bin/bash

if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Script này cần Bash 4 trở lên\n' >&2
  exit 2
fi
```

Đây là ví dụ yêu cầu của **một script giả định**, không có nghĩa mọi bài Bash đều cần Bash 4. Một phần tính năng Bash 3.2 vẫn dùng tốt trên macOS; chọn giới hạn phiên bản theo **những tính năng thực sự dùng**.

## 5. Shebang dùng `env`: `#!/usr/bin/env bash`

Một lựa chọn khác:

```bash
#!/usr/bin/env bash
```

Trong mô hình này:

1. Cơ chế thực thi gọi **`/usr/bin/env`**.
2. `env` tìm chương trình có tên `bash` theo môi trường `PATH` áp dụng.
3. `env` chuyển quyền thực thi cho Bash đã tìm được và truyền tệp script để Bash chạy.

```text
./demo.sh
    |
    v
Đọc shebang: /usr/bin/env bash
    |
    v
/usr/bin/env
    |
    +--- đọc PATH: /opt/tools/bin:/usr/local/bin:/usr/bin:...
    |
    +--- tìm tên "bash" trong PATH
    |
    v
Bash được tìm thấy → đọc demo.sh
```

**Ưu điểm:** tránh viết cứng đường dẫn `bash` cụ thể khi muốn dùng Bash được cài ở vị trí khác nhau giữa môi trường. Đây là lựa chọn thông dụng trong dự án cần chạy trên nhiều Unix.

**Hạn chế cần kiểm soát:**

- Cần chương trình `env` tại **đúng `/usr/bin/env`**; đường dẫn này phổ biến nhưng không bảo đảm tuyệt đối.
- `PATH` phải tìm được Bash. Nếu Bash chưa cài hoặc `PATH` thiếu thư mục chứa Bash, shebang không giúp script chạy được.
- **Thứ tự `PATH` quyết định Bash được chọn**. Nếu thư mục không tin cậy đứng trước thư mục tin cậy, có rủi ro gọi nhầm executable cùng tên.
- `env` không tự bảo đảm phiên bản Bash, không tự tạo môi trường tối thiểu và không khóa phụ thuộc.

### 5.1. `PATH` trong `env` là môi trường của tiến trình, không phải hằng số

Thử quan sát trên Bash:

```bash
printf 'PATH=%s\n' "$PATH"
command -v bash
command -v env
```

`command -v` cho biết cách shell hiện tại nhận diện tên lệnh. Nó hữu ích để điều tra, nhưng **không chứng minh kernel sẽ dùng đúng các đường dẫn đó trong mọi dịch vụ/CI**, vì môi trường lúc chạy có thể khác.

Nếu wrapper hoặc service đặt `PATH` riêng, `#!/usr/bin/env bash` có thể chọn Bash khác với terminal của bạn. Khi cần hành vi được kiểm soát nghiêm ngặt, ưu tiên đường dẫn interpreter đã xác minh hoặc môi trường triển khai có PATH được quản trị rõ ràng.

### 5.2. `env` không phải là Bash

Trong:

```bash
#!/usr/bin/env bash
```

`env` là **chương trình ở vị trí interpreter của shebang**, còn `bash` là **tên chương trình mà `env` được yêu cầu chạy**. Không hiểu cú pháp này là kernel tự tìm Bash bằng PATH; chính `env` đảm nhiệm bước tìm kiếm đó.

Trong:

```bash
#!/bin/bash
```

kernel/cơ chế thực thi dùng đường dẫn `/bin/bash` trực tiếp, không cần `env` tìm `bash`.

## 6. `#!/bin/sh` và phạm vi cú pháp POSIX

Đối với script chủ đích tuân thủ cú pháp POSIX `sh`:

```sh
#!/bin/sh

name='world'
printf 'Hello, %s\n' "$name"
```

Tệp nên tránh tính năng chỉ có trong Bash, ví dụ:

```bash
items=('red' 'blue')         # Mảng Bash, không thuộc POSIX sh
[[ -f "$file" ]]             # Điều kiện [[...]] không thuộc POSIX sh
for ((i=0; i<3; i++)); do   # Vòng for số học kiểu Bash
  printf '%s\n' "$i"
done
```

Trong một script POSIX, có thể dùng:

```sh
#!/bin/sh

for item in red blue; do
  printf 'item=%s\n' "$item"
done
```

Lựa chọn interpreter và cú pháp phải **khớp nhau**. Nếu cần dùng Bash array, `[[ ... ]]`, `PIPESTATUS` hoặc `shopt`, hãy ghi rõ yêu cầu Bash; đừng để shebang `/bin/sh` rồi mong các cú pháp đó hoạt động trên mọi Unix.

### 6.1. `/bin/sh` không nhất thiết là Bash

Trên nhiều máy Linux, `/bin/sh` có thể là liên kết đến Dash hoặc một shell tương thích POSIX khác. Trên những hệ khác, nó có thể là Bash trong một chế độ nhất định.

Không có quy tắc “file kết thúc bằng `.sh` thì chắc chắn là Bash”. **Tên interpreter thực tế và cách gọi script** mới là yếu tố quan trọng.

### 6.2. Shebang và hành vi của shell đang dùng là hai vấn đề riêng

Nếu chạy:

```bash
bash ./posix-script.sh
```

thì Bash đọc file ngay cả khi dòng đầu là `#!/bin/sh`. Ngược lại:

```bash
sh ./bash-script.sh
```

không tự sử dụng Bash chỉ vì file ghi `#!/usr/bin/env bash`. Câu lệnh đầu đã chọn shell để đọc file.

## 7. Điều kiện để `./script` chạy trực tiếp trên Unix

Shebang đúng **chưa đủ**. Có ít nhất bốn lớp cần kiểm tra:

1. **Đúng đường dẫn tệp:** `./demo.sh` có tồn tại trong working directory không?
2. **Quyền thực thi:** người dùng hiện tại có được thực thi file theo quyền Unix/ACL không?
3. **Interpreter tồn tại và chạy được:** đường dẫn trong shebang có hợp lệ, executable có đủ quyền và đúng nền tảng không?
4. **Môi trường runtime phù hợp:** `PATH`, thư viện, lệnh phụ và quyền đọc tài nguyên có sẵn không?

Ví dụ kiểm tra:

```bash
ls -l -- ./demo.sh
test -r ./demo.sh && printf 'Tệp có thể đọc\n'
test -x ./demo.sh && printf 'Tệp có quyền thực thi phù hợp\n'
```

`test -x` kiểm tra quyền/khả năng truy cập theo quy tắc của môi trường, **không bảo đảm interpreter hoặc tất cả phụ thuộc bên trong sẽ chạy thành công**.

### 7.1. `chmod +x` chỉ cấp khả năng thực thi, không sửa shebang

```bash
chmod +x -- ./demo.sh
```

Nếu tệp có shebang dẫn tới một đường dẫn không tồn tại, lệnh trên không làm interpreter xuất hiện. Ngược lại, nếu file chưa có `+x` nhưng đọc được, bạn có thể chạy:

```bash
bash ./demo.sh
```

**nếu** nội dung thực sự tương thích Bash. Điều đó không có nghĩa là bạn đã sửa được quyền chạy trực tiếp; bạn chỉ **chọn phương pháp khác** để mở và đọc file.

### 7.2. `noexec` và chính sách filesystem

Một phân vùng hoặc mount có tùy chọn **`noexec`** có thể từ chối việc chạy tệp trực tiếp từ đó dù quyền file hiện `x`. Khi đó:

```bash
./demo.sh
```

có thể thất bại, còn:

```bash
bash ./demo.sh
```

có thể đọc được script nếu chính sách cho phép. Nhưng **không nên dùng cách gọi interpreter trực tiếp để vượt qua chính sách bảo mật** của một môi trường không được cấp quyền. Nếu cần triển khai hợp lệ, hãy làm theo chính sách mount và vị trí chạy được quản trị.

## 8. Tên tệp, phần mở rộng và `PATH` không quyết định shebang theo cùng cách

Trên Unix, phần mở rộng như `.sh`, `.bash` hoặc **không có đuôi** không phải tín hiệu bắt buộc để kernel chọn Bash.

```text
deploy             # Có thể là script với shebang Bash
build.sh           # Có thể là script POSIX sh, Bash hoặc file văn bản
report.py          # Có thể chạy trực tiếp nếu có shebang Python hợp lệ
```

Shebang **nằm trong nội dung tệp**, còn quyền thực thi và cách gọi quyết định liệu tệp có được khởi chạy trực tiếp không.

### 8.1. `./tool` khác `tool`

```bash
./tool
tool
```

`./tool` chỉ tệp **trong thư mục hiện tại**. Còn `tool` khi không có dấu `/` có thể được shell phân giải theo alias, function, builtin và tìm chương trình theo `PATH`.

```bash
type -a tool
command -v tool
```

Trong Bash, hai lệnh trên giúp xem cách shell đang nhận diện tên lệnh; `command -v` có thể trả alias/function/builtin, không phải lúc nào là đường dẫn tệp.

Vì vậy, khi cần chạy một script đã biết, ưu tiên **đường dẫn được xác định rõ**. Đừng mặc định tên lệnh trần sẽ chọn đúng file trong working directory.

### 8.2. File trùng tên và `PATH` không đáng tin cậy

Nếu script gọi các tiện ích khác bằng tên ngắn:

```bash
#!/usr/bin/env bash
grep 'ERROR' app.log
```

thì việc chọn **Bash ban đầu** và việc chọn **`grep` ở bên trong** đều có thể chịu ảnh hưởng của PATH (trong các bước khác nhau). Shebang không tạo một sandbox, không kiểm tra tính toàn vẹn phụ thuộc và không bảo vệ khỏi executable giả mạo ở thư mục ưu tiên cao.

Với script có quyền cao hoặc chạy trong CI, hãy kiểm soát `PATH`, nguồn tệp thực thi và quyền ghi vào thư mục chứa công cụ. Không chạy script không đáng tin chỉ vì nó có shebang trông hợp lệ.

## 9. Không có shebang: tại sao kết quả có thể khác?

Giả sử script có nội dung:

```sh
printf 'hello\n'
```

nhưng **không có dòng `#!` đầu tiên**. Kết quả khi chạy trực tiếp không được đảm bảo giống nhau trên mọi nền tảng và trình gọi:

- Cơ chế thực thi ở tầng thấp của Unix/Linux có thể trả lỗi dạng **`ENOEXEC` / `Exec format error`** vì file không có format executable được nhận diện.
- Một số **shell tương tác hoặc API mức cao** có thể có cơ chế fallback: thử đọc tệp như shell script hoặc gọi một shell phù hợp.
- Chương trình khác gọi thực thi bằng API trực tiếp có thể **không fallback** và trả lỗi ngay.

Do đó, không nên dựa vào việc `./script` tình cờ chạy được trên một terminal khi thiếu shebang. Nó có thể thất bại trên CI, service manager, cron hoặc khi được gọi bởi một ngôn ngữ lập trình khác.

### 9.1. Một file shell hợp lệ không đồng nghĩa executable hợp lệ

Hai phép kiểm tra trả lời câu hỏi khác nhau:

```bash
bash -n ./demo.sh
```

Kiểm tra cú pháp theo Bash (không thực thi thân script thông thường), nhưng **không chứng minh** file có shebang, `+x`, interpreter path đúng hoặc tài nguyên cần thiết.

```bash
./demo.sh
```

Là phép chạy thực tế nếu môi trường cho phép; **có thể gây tác dụng phụ** của nội dung script. Chỉ chạy khi đã xem nội dung và được phép thực thi.

## 10. Giới hạn của dòng shebang và tham số interpreter

Shebang không phải một câu lệnh shell thông thường. Trình xử lý `#!` của hệ thống thường có quy tắc tách interpreter và phần tham số riêng, **không áp dụng đầy đủ cú pháp quote, biến, redirection hoặc pipeline của Bash**.

Ví dụ:

```bash
#!/bin/bash -e
```

Trên những hệ hỗ trợ tùy chọn interpreter theo sau đường dẫn, `-e` có thể được chuyển như một tham số của Bash. Tuy nhiên, **số lượng và cách tách những tham số sau đường dẫn** khác nhau theo hệ điều hành/implementation.

### 10.1. Bẫy nhiều tham số với `/usr/bin/env`

Không nên giả định:

```bash
#!/usr/bin/env bash -e
```

là tương đương với gõ `env bash -e` trong shell. Trên Linux phổ biến, phần `bash -e` sau đường dẫn interpreter có thể được chuyển thành **một chuỗi đối số duy nhất** cho `env`. Khi đó `env` có thể cố tìm chương trình mang tên `bash -e` và báo không tồn tại.

Nếu `env` hỗ trợ **`-S` (split-string)**, có thể viết:

```bash
#!/usr/bin/env -S bash -e
```

để yêu cầu chính `env` tách chuỗi tham số theo quy tắc của `env -S`. Nhưng **`env -S` không có sẵn trên mọi hệ hoặc phiên bản**; không mặc định portable POSIX.

### 10.2. Cách dễ bảo trì: shebang đơn giản, cấu hình trong script

Trong script Bash:

```bash
#!/usr/bin/env bash

set -u
set -o pipefail

printf 'Bắt đầu công việc\n'
```

Shebang chỉ chọn **Bash**, còn các tùy chọn shell được đặt trong nội dung script theo yêu cầu. Khi dùng `set -e`, cần biết những ngoại lệ trong `if`, `while`, pipeline, hàm và command substitution; đừng bật chỉ vì thấy trong một mẫu có sẵn.

Đối với những tùy chọn phụ thuộc Bash, kiểm tra phiên bản Bash trên môi trường đích. Đừng áp `set -o pipefail` nguyên xi cho script `#!/bin/sh` nếu `sh` không hỗ trợ.

### 10.3. Không đặt biến, quote hoặc redirection tùy tiện trong shebang

Những dòng như:

```text
#!$HOME/bin/bash
#!/usr/local/bin/bash > /tmp/script.log
#!/path with spaces/bash
```

**không có nghĩa như một lệnh Bash tương ứng**. Kernel/launcher không mở rộng `$HOME`, không tự hiểu `>` là chuyển hướng stdout và không bắt buộc tôn trọng dấu nháy kiểu shell để giải đường dẫn có khoảng trắng.

Nếu cần cấu hình môi trường phức tạp, dùng wrapper đáng tin hoặc đặt logic trong phần thân script; không cố biến shebang thành một shell command mini.

### 10.4. Giới hạn chiều dài

Các cơ chế xử lý shebang thường giới hạn **số byte xét ở đầu tệp/độ dài dòng interpreter**. Giới hạn cụ thể phụ thuộc hệ điều hành và phiên bản, nên không ghi cứng một giá trị chung. Shebang ngắn, một interpreter với không quá vài tùy chọn, là lựa chọn dễ portable hơn.

## 11. CRLF, BOM và ký tự vô hình làm hỏng shebang

Một tệp có thể nhìn đúng trong trình soạn thảo nhưng chứa byte làm cơ chế thực thi không nhận được interpreter:

### 11.1. Shebang phải ở đầu tệp thực

Một dòng rỗng trước `#!` hoặc **UTF-8 BOM** (`EF BB BF`) ở đầu file có thể khiến những byte đầu **không còn đúng `#!`**, nên hệ thống không nhận diện shebang.

Đúng:

```text
byte 1: #   byte 2: !
```

Không đúng với cơ chế nhận diện `#!` ở đầu:

```text
UTF-8 BOM rồi mới đến #!
```

Khi hệ thống không nhận diện shebang, hành vi fallback có thể tùy trình gọi; vì thế cần kiểm tra **byte thực tế** chứ không chỉ nhìn dòng hiển thị trong editor.

### 11.2. Windows CRLF có thể làm interpreter bị thêm `\r`

Một tệp Unix shell script có dòng kết thúc kiểu **CRLF** có thể chứa shebang thực tế:

```text
#!/usr/bin/env bash\r\n
```

Trên một số hệ, phần **carriage return `\r`** có thể trở thành một phần tên hoặc đối số interpreter, dẫn tới lỗi như:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

Với `#!/bin/bash` có CRLF, thông báo có thể đề cập đường dẫn interpreter kết thúc bằng `^M`.

**Cách xử lý:** chuyển line endings của **script text** sang **LF** với editor hoặc công cụ chuyển đổi được phép, kiểm tra lại shebang và chạy thử. Không áp cách chuyển đổi văn bản mù quáng cho tệp nhị phân.

### 11.3. Kiểm tra dòng đầu và byte trên Unix

Khi nghi có ký tự vô hình:

```bash
# Hiển thị dòng đầu; cách escape ký tự điều khiển tùy implementation sed.
sed -n '1l' ./demo.sh

# Xem vài byte đầu ở dạng hex (nếu hệ có od).
od -An -tx1 -N 32 ./demo.sh
```

Shebang Bash đơn giản dạng LF có byte đầu là `23 21` (mã ASCII cho `#` và `!`). Nếu thấy `ef bb bf 23 21`, tệp có BOM ở đầu; nếu dòng đầu kết thúc `0d 0a`, đó là CRLF.

`sed` và `od` là ví dụ công cụ Unix; đầu ra cụ thể phụ thuộc phiên bản và locale. Trong Windows, có thể kiểm tra byte với PowerShell hoặc editor hiển thị encoding/line ending.

## 12. Phân biệt shebang với biến `$SHELL` và shell đang dùng

Ba câu hỏi thường bị đánh đồng:

1. **Người dùng đang mở shell tương tác nào?**
2. **Shell đăng nhập mặc định được ghi trong cấu hình người dùng là gì?**
3. **Interpreter đang chạy script này là chương trình nào?**

Chúng không nhất thiết có cùng đáp án.

Ví dụ trong một script Bash:

```bash
#!/usr/bin/env bash

printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'SHELL=%s\n' "${SHELL-}"
printf 'argv0=%s\n' "$0"
```

`BASH_VERSION` là biến đặc trưng của Bash khi đoạn mã đang chạy bằng Bash. Biến môi trường **`SHELL` thường mô tả shell đăng nhập hoặc giá trị do môi trường truyền vào**, không phải nguồn xác thực interpreter của tiến trình hiện tại. `"$0"` thường biểu thị tên/đường dẫn mà script được gọi trong một lệnh chạy thông thường, không phải mã định danh bất biến của interpreter.

### 12.1. Dùng `$0` và `BASH_SOURCE` đúng mục đích

Trong Bash, khi một tệp được **source**, `$0` thường tiếp tục mang giá trị của shell hoặc script cha, còn `${BASH_SOURCE[0]}` có thể được dùng để tham chiếu tệp Bash đang được đọc.

```bash
printf 'argv0: %s\n' "$0"
printf 'BASH_SOURCE: %s\n' "${BASH_SOURCE[0]}"
```

Đây là cú pháp **riêng của Bash**. Không dùng `${BASH_SOURCE[0]}` trong script `#!/bin/sh` cần portable.

Ngay cả `${BASH_SOURCE[0]}` cũng có thể là đường dẫn tương đối; nếu cần xác định thư mục script một cách an toàn còn phải xem các trường hợp symlink, working directory và cách script được gọi. **Shebang không tự cung cấp một đường dẫn thư mục dự án đã chuẩn hóa**.

### 12.2. Shebang không buộc Bash vào chế độ tương tác/login

Một script được chạy trực tiếp bằng interpreter Bash thường là **non-interactive**; nó không tự hoạt động như một terminal login chỉ vì shebang trỏ tới Bash.

Các tệp profile, `BASH_ENV`, aliases, shell options và function được nạp hoặc không nạp tùy **chế độ chạy thực tế**. Đừng dựa vào alias cá nhân trong `.bashrc` để script CI hoạt động. Hãy khai báo phụ thuộc cần thiết trong script hoặc môi trường chạy.

## 13. Windows, CMD và PowerShell chọn chương trình bằng cách khác

Trên Windows, việc chạy file `.exe`, `.bat`, `.cmd` hoặc `.ps1` có các cơ chế khác với shebang Unix:

| Môi trường | Ví dụ | Cách chọn chương trình chạy |
| --- | --- | --- |
| **Bash trên Unix/WSL** | `./demo.sh` | Cơ chế thực thi tệp có thể dùng shebang |
| **PowerShell trên Windows** | `.\demo.ps1` | PowerShell nhận script theo cú pháp/phần mở rộng và chính sách chạy |
| **PowerShell tường minh** | `pwsh -File .\demo.ps1` | `pwsh` được gọi trực tiếp để đọc file |
| **CMD trên Windows** | `demo.cmd` | `cmd.exe` xử lý batch/cmd theo cơ chế Windows |
| **Git Bash trên Windows** | `./demo.sh` | Tầng runtime/launcher của môi trường Git Bash; không suy giống kernel Linux |

**Không mặc định** Windows sẽ nhận `#!/usr/bin/env bash` ở đầu tệp `.sh` rồi tự chạy Bash theo cơ chế Linux. Nếu bạn đang ở Windows Terminal, cần biết **tab đang chạy CMD, PowerShell, Git Bash hay WSL Bash**.

### 13.1. PowerShell trên Windows

Tệp `demo.ps1`:

```powershell
param(
    [string]$Name = 'world'
)

Write-Output "Hello, $Name"
```

Có thể chạy tường minh:

```powershell
pwsh -File .\demo.ps1 -Name 'world'
```

Nếu máy chỉ có Windows PowerShell 5.1 mà chưa cài PowerShell 7+, chương trình tường minh thường là `powershell.exe` thay vì `pwsh`. Chạy `.\demo.ps1` trong phiên PowerShell còn chịu tác động của **execution policy trên Windows** và quyền hệ thống. Execution policy không phải sandbox bảo mật và không thể thay thế kiểm tra nguồn script.

Một dòng shebang Unix đặt trong tệp `.ps1` không làm Windows thay thế PowerShell bằng Bash trong lời gọi `.ps1` bình thường.

### 13.2. PowerShell trên Unix có thể dùng shebang

Trên hệ Unix đã cài PowerShell:

```powershell
#!/usr/bin/env pwsh
Write-Output 'Hello from PowerShell'
```

Nếu file có quyền thực thi và `pwsh` được tìm thấy qua PATH, cơ chế shebang Unix có thể khởi chạy PowerShell để đọc file. Nhưng ở Windows native, không được coi `#!` là cách chọn interpreter phổ quát.

Đừng suy rằng `.ps1` luôn chạy được trên mọi hệ chỉ cần có shebang: vẫn cần interpreter, quyền, cú pháp PowerShell thích hợp và môi trường đúng.

### 13.3. CMD và phần mở rộng `.bat` / `.cmd`

Một file `demo.cmd` có thể chứa:

```bat
@echo off
echo Hello from CMD
```

Chạy trong CMD theo cơ chế batch. Không thêm shebang Unix vào đầu file `.cmd` rồi mong CMD hiểu `#!`. Ở CMD/Windows, cách phân giải tên chương trình còn phụ thuộc đường dẫn, file extension, `PATHEXT` và ngữ cảnh khởi chạy.

### 13.4. WSL không phải “PowerShell chạy Bash”

Khi bạn mở WSL Bash, script ở filesystem Linux chịu các cơ chế Linux và shebang Unix. Khi bạn chạy `.ps1` bằng PowerShell trên Windows, script chịu cơ chế PowerShell/Windows. Một máy có cả hai môi trường, nhưng chúng **không chia sẻ mọi quy tắc executable, line endings, path và environment variables**.

## 14. Shebang trong CI, container, cron và service

Lỗi trên production thường không xuất phát từ dòng `#!` riêng lẻ mà từ **môi trường chạy khác laptop**.

### 14.1. Container tối giản có thể không cài Bash

Một image nhỏ có thể có `/bin/sh` nhưng không có `bash`. Với:

```bash
#!/usr/bin/env bash
```

nếu PATH không tìm được `bash`, script thất bại trước khi chạy phần thân. Có ba hướng giải quyết hợp lệ:

1. Viết lại script **thực sự tương thích POSIX `sh`** rồi dùng interpreter phù hợp.
2. Cài Bash như **phụ thuộc được khai báo rõ** của image.
3. Dùng một image/runtime đã được xác định có Bash và phiên bản phù hợp.

Không chỉ sửa shebang thành `/bin/sh` nếu script còn dùng mảng, `[[ ... ]]` hoặc tính năng đặc thù Bash.

### 14.2. CI có thể dùng shell khác với shebang

Một hệ CI có thể cấu hình:

```text
runner gọi: sh -c '<một đoạn lệnh>'
```

hoặc ghi nội dung step vào file tạm rồi chạy bằng shell mà runner đã lựa chọn. Khi shell được chỉ định tường minh theo cấu hình CI, **không được mặc định shebang trong một đoạn YAML/script inline sẽ thay thế lựa chọn đó**.

Ngược lại, khi CI gọi một tệp executable qua đường dẫn (`./script.sh`), shebang có thể tham gia lựa chọn interpreter. Hãy đọc cơ chế của runner đang dùng và thử trong **đúng image/OS**.

### 14.3. Cron/service và môi trường tối thiểu

Cron, service manager hoặc một daemon có thể đặt:

- `PATH` rất ngắn hoặc khác terminal.
- Working directory khác thư mục chứa script.
- User, quyền file và quyền đọc khác phiên phát triển.
- Không có alias/profile mà shell tương tác của bạn từng cung cấp.

Nếu dùng `#!/usr/bin/env bash`, PATH của chính môi trường đó phải tìm được Bash. Nếu dùng đường dẫn trực tiếp `/bin/bash`, interpreter phải tồn tại tại vị trí đó. **Shebang không tự cấu hình PATH cho lệnh khác bên trong script**.

### 14.4. Dùng interpreter được kiểm soát khi quyền cao

Với tác vụ quản trị hoặc môi trường có người dùng khác cùng truy cập, việc tìm interpreter và các công cụ từ **thư mục PATH cho phép ghi bởi người không tin cậy** là rủi ro. Quyền execute của script không biến nội dung script thành đáng tin. Đường dẫn tuyệt đối được kiểm soát, quản lý phiên bản và chính sách quyền file là những yếu tố phải kiểm tra ngoài shebang.

## 15. Thực hành an toàn: viết và chạy một script trong thư mục tạm

Đoạn thực hành dưới đây dành cho **Bash trên Unix** có `mktemp`, `chmod` và `/usr/bin/env`. Nó chỉ tạo script trong một thư mục tạm do chính bài thử nghiệm tạo, in kết quả, rồi dọn dẹp. Không chạm vào tệp hệ thống hoặc project.

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  script="$demo_dir/demo.sh"

  # Dấu nháy quanh 'SCRIPT' giữ nguyên $#, $0 và $BASH_VERSION
  # trong nội dung script tạo ra; shell cha không mở rộng trước.
  cat > "$script" <<'SCRIPT'
#!/usr/bin/env bash
printf 'Đang chạy bằng Bash: %s\n' "$BASH_VERSION"
printf 'Số đối số: %d\n' "$#"
printf 'argv0: %s\n' "$0"
for arg in "$@"; do
  printf 'arg=<%s>\n' "$arg"
done
SCRIPT

  printf '%s\n' '--- 1. Bash tường minh ---'
  bash "$script" 'một đối số' ''

  printf '%s\n' '--- 2. Chạy qua shebang ---'
  chmod +x -- "$script"
  "$script" 'một đối số' ''
)
```

Kết quả điển hình:

```text
--- 1. Bash tường minh ---
Đang chạy bằng Bash: 5.x...
Số đối số: 2
argv0: /tmp/.../demo.sh
arg=<một đối số>
arg=<>
--- 2. Chạy qua shebang ---
Đang chạy bằng Bash: 5.x...
Số đối số: 2
argv0: /tmp/.../demo.sh
arg=<một đối số>
arg=<>
```

Phiên bản Bash và đường dẫn tạm **phụ thuộc máy**. Hai cách gọi có thể in kết quả tương tự trong ví dụ, nhưng **đường quyết định interpreter khác nhau**:

- `bash "$script"`: Bash đã được chọn tường minh; shebang chỉ là dòng chú thích.
- `"$script"`: hệ thống dùng shebang để chọn interpreter; `/usr/bin/env` tìm Bash theo `PATH`.

`"$@"` trong script giữ nguyên **hai đối số**, trong đó đối số cuối là chuỗi rỗng. Dấu nháy trong here-document `<<'SCRIPT'` giúp shell tạo file không tự mở rộng biến trong nội dung; đây là ví dụ về quoting và luồng vào/ra kết hợp với cấu trúc script.

### 15.1. Vì sao thực hành dùng subshell?

`(...)` bao quanh toàn bộ demo là **subshell Bash**:

- Các biến `demo_dir` và `script` không thay đổi shell cha.
- Trap `EXIT` chỉ áp dụng trong ngữ cảnh demo đó.
- Việc xóa thư mục tạm chỉ xảy ra đối với giá trị `demo_dir` vừa được `mktemp -d` trả về sau khi tạo thành công.

Không sao chép `rm -r` ra ngoài ngữ cảnh thư mục tạm nếu chưa xác định và kiểm tra chính xác đường dẫn đích.

## 16. Quy trình chẩn đoán khi shebang không hoạt động

Khi script báo lỗi ngay lúc khởi chạy, hãy kiểm tra theo thứ tự:

1. **Bạn gọi script bằng cách nào?** `./script`, `bash script`, `sh script`, `source` hay qua CI? Shebang chỉ có thể chọn interpreter trong những đường gọi **dựa vào việc thực thi tệp trực tiếp**.
2. **Tệp có tồn tại ở đường dẫn đó không?** Kiểm tra working directory và phân biệt `./script` với tên lệnh tra qua `PATH`.
3. **Có quyền chạy trực tiếp không?** Xem quyền file và filesystem/mount; không tự chmod file không thuộc quyền quản lý.
4. **Dòng shebang có thật sự bắt đầu ở byte đầu?** Kiểm tra BOM, dòng rỗng, ký tự vô hình.
5. **Line ending có đúng không?** CRLF có thể đưa `\r` vào interpreter path/argument.
6. **Đường dẫn interpreter có tồn tại?** `/bin/bash` hay `/usr/bin/env` có sẵn trong runtime thật không?
7. **Nếu dùng `env`, PATH có tìm được chương trình?** Kiểm tra tên interpreter và thứ tự PATH trong **đúng môi trường lỗi**.
8. **Nội dung script có khớp interpreter?** Mảng Bash, `[[ ]]`, `shopt` không nên chạy bằng `sh` thiếu hỗ trợ.
9. **Có phụ thuộc bên ngoài không?** PATH, chương trình tiện ích, locale, quyền truy cập và thư viện có thể thiếu.
10. **Thu mã thoát và thông báo lỗi của cả launcher/interpreter.** Đừng để một lệnh debug ghi đè `$?` trước khi kiểm tra.

### 16.1. Những phép kiểm tra không làm thực thi thân script

Trong Unix/Bash:

```bash
# Kiểm tra quyền và kích thước
ls -l -- ./demo.sh

# Hiển thị đúng dòng đầu, chú ý CRLF/BOM
sed -n '1l' ./demo.sh

# Nếu muốn xem các byte đầu
od -An -tx1 -N 32 ./demo.sh

# Kiểm tra cú pháp theo Bash (không chạy thân script như lệnh thường)
bash -n ./demo.sh
```

`bash -n` kiểm tra cú pháp Bash, **không xác nhận script có đủ quyền chạy, interpreter có tồn tại hoặc cú pháp chính xác theo một shell khác**. Với script POSIX `sh`, sử dụng công cụ/`sh -n` phù hợp và test trên những shell đích.

### 16.2. Tra interpreter trong môi trường hiện tại

```bash
command -v bash
command -v sh
test -x /usr/bin/env && printf 'env executable có mặt\n'
```

Một `command -v bash` có kết quả trong terminal không có nghĩa cron/container cũng có cùng `PATH`. Khi điều tra lỗi thật, chạy kiểm tra **tại môi trường nơi script bị lỗi**, nếu được phép.

## 17. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `./script.sh: Permission denied` | Chưa có quyền `+x`, ACL hoặc filesystem `noexec` | Xem quyền và chính sách mount, chỉ thay đổi nếu được phép |
| `bad interpreter: No such file or directory` | Đường dẫn interpreter sai, interpreter chưa cài hoặc shebang có `\r` | Xem dòng đầu/byte và đường dẫn interpreter |
| `/usr/bin/env: bash: No such file or directory` | `env` chạy nhưng không tìm thấy `bash` trong PATH áp dụng | Kiểm tra PATH, cài interpreter đúng |
| `/usr/bin/env: 'bash\r': ...` | CRLF ở dòng shebang | Chuyển line ending sang LF, kiểm tra byte |
| `Exec format error` | File không có executable format/shebang được hỗ trợ, hoặc lỗi định dạng khác | Kiểm tra byte đầu, format và cách gọi |
| `bash script.sh` chạy, `./script.sh` không | Khác điều kiện: `+x`, interpreter path, shebang, `noexec` | So quyền, đường dẫn và môi trường |
| `./script.sh` chạy, `sh script.sh` lỗi | `sh` không hỗ trợ Bash-specific syntax | Dùng đúng interpreter hoặc viết lại POSIX |
| `source script.sh` thay `PATH`/cwd terminal | Source chạy trong shell hiện tại | Chỉ source tệp cấu hình đáng tin được thiết kế cho việc này |
| Script trong CI báo syntax error nhưng laptop chạy | CI dùng `sh` trong khi script cần Bash, hoặc Bash khác phiên bản | Xem cấu hình runner và phiên bản interpreter |
| Script trong container báo thiếu `bash` | Image không cài Bash hoặc PATH sai | Khai báo phụ thuộc/image hoặc viết POSIX sh |
| Script chạy đúng bằng tên đầy đủ nhưng sai khi gõ tên trần | Quy tắc alias/function/PATH chọn mục khác | Dùng đường dẫn cụ thể, tra `type -a` |
| Script có BOM ở đầu không chạy trực tiếp | Byte đầu không còn là `#!` | Lưu UTF-8 không BOM và LF |
| Dùng `#!/usr/bin/env bash -e` bị lỗi | `env` nhận phần còn lại như một tham số theo shebang parser | Dùng shebang đơn giản; nếu cần, `env -S` có kiểm tra hỗ trợ |
| PowerShell không chạy `.ps1` | Policy, quyền, cách gọi/phiên bản PowerShell | Kiểm tra `Get-Help about_Execution_Policies`, nguồn script và quyền |
| CMD không hiểu `#!/bin/sh` | CMD không triển khai shebang Unix | Dùng file batch đúng loại hoặc gọi interpreter đã cài |

## 18. Những ngộ nhận cần tránh

### “Có `#!/usr/bin/env bash` nghĩa là shell hiện tại đã chuyển thành Bash”

Không. Shebang dùng cho **đường khởi chạy file trực tiếp**; nó không biến một phiên `zsh`, `dash` hay PowerShell đang mở thành Bash. Script thường chạy trong một tiến trình/môi trường riêng khi thực thi như chương trình.

### “Đổi đuôi file thành `.sh` sẽ chạy được”

Không. Trên Unix, phần mở rộng không thay thế interpreter path, quyền thực thi và cơ chế shebang. Trên Windows, phần mở rộng có thể tham gia chọn công cụ/association nhưng không có nghĩa giống Unix.

### “Gọi `sh myscript.sh` là cách portable nhất cho mọi script”

Không. Cách gọi đó **bỏ qua yêu cầu Bash trong shebang** và có thể làm lỗi Bash-specific features. Portable nghĩa là mã script **tuân theo đúng chuẩn shell được chọn**, không phải ép mọi file qua `sh`.

### “`env` trong shebang làm script an toàn và cố định phiên bản”

Không. Nó chủ yếu **tìm một interpreter theo PATH**. PATH có thể khác giữa người dùng, service, CI và container, nên cần kiểm soát môi trường nếu muốn kết quả tái hiện.

### “Chạy bằng `bash file.sh` tức là hệ điều hành đã đọc shebang”

Không. Trong lời gọi này, Bash tự mở file; dòng `#!` được Bash đọc như một chú thích. Cơ chế shebang của hệ điều hành không chọn interpreter cho file script trong trường hợp đó.

### “Shebang là một câu lệnh shell, có thể dùng biến và dấu nháy thoải mái”

Không. Cú pháp `#!` có quy tắc phân tích interpreter riêng; không tự mở rộng `$HOME`, không dùng `>` để redirect và không bảo đảm quote như Bash.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Dự đoán interpreter theo cách gọi

Một tệp `test.sh` bắt đầu bằng `#!/usr/bin/env bash` và chứa Bash array.

**Câu hỏi:** Khi chạy `bash test.sh`, `sh test.sh` và `./test.sh`, cách nào dựa vào shebang?

**Đáp án:** `./test.sh` có thể dựa vào shebang trong cơ chế Unix khi file có quyền execute và interpreter khả dụng. `bash test.sh` đã chọn Bash tường minh; `sh test.sh` đã chọn `sh` tường minh và có thể lỗi nếu shell đó không hỗ trợ Bash array.

### Bài 2 — Thiếu `+x` có thể đọc file không?

Script `demo.sh` có nội dung hợp lệ và quyền đọc, nhưng chưa có quyền execute.

**Câu hỏi:** Vì sao `bash demo.sh` có thể chạy trong khi `./demo.sh` báo Permission denied?

**Đáp án:** `bash demo.sh` gọi Bash trước, rồi Bash **đọc tệp**; `./demo.sh` yêu cầu hệ điều hành **thực thi trực tiếp chính tệp script**, thường cần quyền `+x` trên Unix.

### Bài 3 — Hai dạng shebang có tương đương không?

```bash
#!/bin/bash
```

và:

```bash
#!/usr/bin/env bash
```

**Đáp án:** Không hoàn toàn. Dạng thứ nhất yêu cầu `/bin/bash` cụ thể; dạng thứ hai yêu cầu `/usr/bin/env` và để `env` tìm `bash` theo PATH. Cả hai đều cần interpreter có mặt; dạng dùng PATH có thêm điều kiện về thứ tự thư mục và nguy cơ chọn nhầm executable.

### Bài 4 — Shebang có tự sửa việc gọi `sh` không?

File viết:

```bash
#!/usr/bin/env bash
items=('a' 'b')
printf '%s\n' "${items[@]}"
```

**Câu hỏi:** Vì sao `sh file.sh` có thể lỗi?

**Đáp án:** Interpreter đã được gọi tường minh là `sh`, nên shebang không đổi lựa chọn đó. POSIX `sh` không hỗ trợ indexed array Bash; script cần được chạy bằng Bash hoặc viết lại theo POSIX.

### Bài 5 — `#!/usr/bin/env bash -e` có gì đáng ngờ?

**Đáp án:** Trong nhiều cơ chế shebang Unix, toàn bộ `bash -e` sau interpreter path có thể được truyền thành **một tham số** cho `env`. Nếu `env` không được yêu cầu tách chuỗi, nó có thể tìm nhầm tên executable. Ưu tiên shebang `#!/usr/bin/env bash` rồi đặt tùy chọn cần thiết bên trong script; `env -S` chỉ dùng khi môi trường hỗ trợ.

### Bài 6 — CRLF làm lỗi gì?

File có dòng đầu byte tương ứng `#!/bin/bash\r\n`.

**Câu hỏi:** Tại sao có thể báo “bad interpreter” dù `/bin/bash` tồn tại?

**Đáp án:** Ký tự `\r` có thể bị coi là một phần đường dẫn interpreter, khiến hệ thống tìm `/bin/bash\r` chứ không phải `/bin/bash`. Chuyển line endings của script text thành LF và kiểm tra byte đầu.

### Bài 7 — `source` có tác dụng lên phiên hiện tại không?

Một script chứa:

```bash
cd /tmp
export DEMO_MODE=test
```

**Câu hỏi:** Chạy `source ./script.sh` khác `bash ./script.sh` thế nào?

**Đáp án:** Trong Bash, `source` chạy trong ngữ cảnh hiện tại, nên `cd` và biến `DEMO_MODE` có thể thay đổi **phiên shell hiện tại**. Gọi `bash ./script.sh` chạy trong môi trường của tiến trình Bash riêng, nên thay đổi working directory/biến của script không trực tiếp sửa shell cha.

### Bài 8 — Vì sao `$SHELL` không phải phép kiểm tra đáng tin?

Một script đang chạy bằng Bash nhưng in `SHELL=/bin/zsh`.

**Đáp án:** `$SHELL` thường được truyền từ cấu hình shell đăng nhập của người dùng, không tự đổi để phản ánh interpreter thực sự đang chạy script. Khi đang chạy Bash, `BASH_VERSION` và cú pháp Bash được hỗ trợ là dấu hiệu phù hợp hơn; việc xác định binary path thực còn cần kiểm tra tiến trình/môi trường khi có yêu cầu.

### Bài 9 — Container không có Bash

Một container có `/bin/sh` nhưng không có `bash`. Script chứa `#!/usr/bin/env bash` và mảng Bash.

**Câu hỏi:** Có thể đổi shebang thành `/bin/sh` ngay không?

**Đáp án:** Không. Script dùng Bash-specific syntax, nên `/bin/sh` không bảo đảm chạy được. Cần cài Bash/đổi image có Bash, hoặc **viết lại toàn bộ script** cho POSIX `sh` rồi kiểm thử.

### Bài 10 — Script không có shebang và có `+x`

**Câu hỏi:** Có bảo đảm `./script` chạy trên CI vì nó chạy được trong terminal của bạn không?

**Đáp án:** Không. Trình gọi ở terminal có thể có fallback khi format không được nhận diện, còn một launcher trực tiếp có thể trả `Exec format error`. Ghi shebang đúng, chọn interpreter rõ và kiểm tra trong môi trường CI thực.

### Bài 11 — PowerShell trên Windows có dùng shebang Bash không?

**Yêu cầu:** Chạy một file `demo.ps1` có cú pháp PowerShell trên Windows.

**Đáp án gợi ý:**

```powershell
pwsh -File .\demo.ps1
```

Áp dụng khi PowerShell 7+ (`pwsh`) đã cài. Với Windows PowerShell 5.1, dùng chương trình `powershell.exe` thích hợp. Windows không tự dùng shebang Unix để chọn interpreter trong file `.ps1`.

### Bài 12 — Tại sao `demo.sh` hoạt động khác giữa laptop và cron?

**Đáp án:** Cron có thể có `PATH`, working directory, user, quyền hoặc bộ công cụ khác. Với `#!/usr/bin/env bash`, Bash được tìm theo PATH của chính môi trường cron; với `/bin/bash`, interpreter cần ở đúng đường dẫn đó. Kiểm tra tại môi trường lỗi, không chỉ trên terminal cá nhân.

## 20. Ghi nhớ

- **Shebang `#!` hướng cơ chế thực thi Unix chọn interpreter khi chạy tệp trực tiếp**; không phải lời gọi shell thông thường và không tự cài interpreter.
- **Cách gọi quan trọng hơn đuôi file**: `./script.sh` có thể dùng shebang; `bash script.sh` và `sh script.sh` chọn shell tường minh; `source` hoặc `.` đọc nội dung trong shell hiện tại.
- **`#!/bin/bash` chọn đường dẫn cụ thể**, còn **`#!/usr/bin/env bash` tìm Bash qua PATH**. Ưu tiên lựa chọn phù hợp môi trường và chính sách quản lý interpreter, không mặc định một dạng tốt nhất cho mọi máy.
- **Shebang, cú pháp script và runtime phải khớp nhau**: Bash-specific syntax không tự chạy được trên POSIX `sh`; `/bin/sh` không đồng nghĩa Bash.
- **Quyền `+x`, quyền truy cập, `noexec`, CRLF, BOM, interpreter path và `PATH`** đều có thể quyết định script chạy trực tiếp được hay không.
- **Windows PowerShell/CMD không thực thi shebang như Linux**; khi cần, gọi `pwsh -File`/`powershell.exe` hoặc dùng batch `.cmd`, đồng thời kiểm tra chính sách chạy và môi trường.
- **Để tự động hóa dễ kiểm tra**, chọn interpreter rõ ràng, giữ shebang ngắn, không nhét biến/quote phức tạp vào dòng `#!`, kiểm tra byte đầu và thử trong đúng CI/container/service trước khi đưa vào production.
