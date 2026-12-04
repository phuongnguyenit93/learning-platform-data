# Chạy script và nạp script vào phiên hiện tại

Hai câu lệnh Bash dưới đây cùng đọc một tệp `setup.sh`, nhưng **không có cùng tác động**:

```bash
bash ./setup.sh
source ./setup.sh
```

Ở dòng đầu, một **Bash khác** đọc và chạy script. Ở dòng sau, **Bash hiện tại** đọc rồi thực hiện các lệnh trong file như thể chúng được nhập vào phiên shell đó. Nếu `setup.sh` đặt biến, định nghĩa hàm, `cd` sang thư mục khác, đổi shell option hoặc gọi `exit`, kết quả của hai cách chạy có thể khác nhau đáng kể. Đây là khác biệt phải hiểu trước khi tự động hóa môi trường làm việc.

Bài thuộc chương **Cấu trúc script**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là phân biệt *thực thi script* với *nạp script vào phiên hiện tại*, hiểu shebang, quyền thực thi, phạm vi biến/hàm, biến môi trường, working directory, đối số, mã thoát và vòng đời tiến trình; sau đó đối chiếu với PowerShell và CMD để xây dựng script an toàn, dễ kiểm tra.

## 1. Ba khái niệm nền tảng: tiến trình, môi trường, phạm vi

**Tiến trình (process)** là thực thể chạy chương trình có trạng thái riêng: PID, bảng file descriptor/handle, biến môi trường và các tài nguyên khác. **Phiên shell** là một tiến trình shell (hoặc môi trường thực thi tương đương) đang nhận và xử lý lệnh. **Phạm vi (scope)** quyết định tên biến và hàm nào được nhìn thấy hoặc thay đổi.

Trong Bash trên hệ Unix-like:

- Một shell khởi chạy shell con bằng `bash ./file.sh` thường tạo **tiến trình Bash mới**.
- Một file được **source** bằng `source ./file.sh` hoặc `. ./file.sh` được thực thi **trong shell gọi**; không cần một Bash thứ hai để đọc file.
- Một shell con có thể nhận các **biến môi trường đã export** từ cha, nhưng không có đường tự động để gửi thay đổi môi trường trở lại cha.
- Chạy script là **thực thi mã**, không chỉ đọc dữ liệu. Cả script được gọi độc lập lẫn script được source đều có khả năng sửa file, chạy lệnh hoặc liên lạc qua mạng theo quyền tài khoản.

Sơ đồ:

```mermaid
flowchart LR
    A["Bash hiện tại<br/>PWD, biến, hàm"] -->|"bash ./tool.sh"| B["Bash con<br/>môi trường riêng"]
    A -->|"source ./tool.sh"| A
    B -->|"exit status"| A
```

Mũi tên quay lại Bash hiện tại biểu diễn rằng **source chạy trong chính môi trường của caller**, không phải một tiến trình riêng. Trong trường hợp thực thi độc lập, tiến trình con **trả mã thoát**; không chuyển ngược trực tiếp các thay đổi biến shell cho tiến trình cha.

## 2. Các cách gọi script trong Bash và Unix-like

Giả sử `demo.sh` là một tệp chứa mã Bash hợp lệ:

| Cách gọi | Ai phân tích mã? | Cần bit executable? | Tác động tới Bash đang gọi |
| --- | --- | --- | --- |
| `bash ./demo.sh` | Bash mới được gọi rõ ràng. | **Không**; cần đọc được tệp. | Biến, hàm và `cd` bên trong không tự thay đổi trạng thái Bash cha. |
| `./demo.sh` | Hệ điều hành và shell khởi chạy theo shebang/chế độ thực thi. | **Có** trong trường hợp thông thường. | Script chạy độc lập; thay đổi biến shell không quay về Bash cha. |
| `sh ./demo.sh` | Trình thông dịch `sh` được gọi rõ ràng. | **Không**; cần đọc được tệp. | Không thay đổi trực tiếp trạng thái Bash cha; dùng cú pháp của `sh`, không phải mặc nhiên Bash. |
| `source ./demo.sh` | **Bash hiện tại**. | **Không**; cần đọc được tệp. | Có thể đổi biến, hàm, thư mục, options, traps trong caller. |
| `. ./demo.sh` | **Shell hiện tại** theo cú pháp dấu chấm. | **Không**; cần đọc được tệp. | Gần tương đương `source` trong Bash; dấu chấm có trong POSIX shell. |
| `( . ./demo.sh )` | Shell/subshell bên trong cặp ngoặc. | **Không**. | Thay đổi thông thường bị cô lập trong subshell. |
| `exec ./demo.sh` | Thay thế shell hiện tại bằng chương trình đích nếu `exec` thành công. | Thường **có**, và cần file thực thi hợp lệ. | Không trở lại shell cũ sau khi chương trình thay thế kết thúc. |

**Điểm quan trọng:** các cách gọi trên **không đồng nghĩa**. Đặc biệt `bash file.sh` và `source file.sh` có thể giống nhau ở *đầu ra terminal* nhưng khác hoàn toàn ở *tác dụng kéo dài sau khi chạy*.

### 2.1. `bash file.sh` không cần quyền executable

Khi chạy:

```bash
bash ./demo.sh
```

bạn yêu cầu một chương trình `bash` mở file rồi giải thích nội dung. Tệp cần có quyền đọc phù hợp; **không cần** `chmod +x` để Bash đọc. Nếu đặt một shebang cho Python trong file rồi vẫn gọi `bash file.py`, Bash **không chuyển sang Python vì shebang**: trình thông dịch đã được chỉ định là Bash, nên file sẽ được phân tích như mã Bash.

Đối chiếu:

```bash
sh ./demo.sh
```

là chạy qua shell `sh`. Trên nhiều hệ, `/bin/sh` có thể là `dash`, `ash` hoặc Bash ở chế độ tương thích, nên những tính năng chỉ có trong Bash như mảng, `[[ ... ]]`, `source`, process substitution có thể **không chạy**. Không xem `sh file.sh` là một lối viết tắt chắc chắn tương đương `bash file.sh`.

### 2.2. `./demo.sh` dựa vào shebang và quyền thực thi

Một script Bash thường mở đầu:

```bash
#!/usr/bin/env bash

printf 'Hello from Bash\n'
```

Dòng `#!` ở **đầu file** là *shebang*: trên hệ có hỗ trợ, nó giúp cơ chế khởi chạy chọn interpreter cho tệp thực thi. Muốn gọi bằng đường dẫn:

```bash
chmod +x ./demo.sh
./demo.sh
```

- `chmod +x` thiết lập quyền thực thi; còn cần quyền thư mục, chính sách filesystem và các điều kiện khác.
- `./demo.sh` nêu rõ **đường dẫn trong thư mục hiện tại**, không cần thư mục hiện tại thuộc `PATH`.
- `#!/usr/bin/env bash` tìm Bash theo `PATH` của môi trường thực thi, thuận tiện khi vị trí Bash không cố định nhưng **phụ thuộc PATH đáng tin hay không**.
- `#!/bin/bash` có đường dẫn cố định hơn nhưng không bảo đảm tồn tại trên mọi máy.
- Nếu file dùng **CRLF** (đặc biệt khi sao chép từ Windows), một số hệ có thể diễn giải `\r` trong đường dẫn interpreter của shebang và báo lỗi khó hiểu; kiểm tra định dạng dòng.

Nếu không có shebang, phản ứng khi `./demo.sh` được gọi phụ thuộc shell và cơ chế fallback khi `exec` trả lỗi. **Không dựa vào fallback** để chạy script portable: khai báo shebang phù hợp hoặc gọi interpreter một cách tường minh.

### 2.3. Không tự động tìm script trong thư mục hiện tại

Gõ:

```bash
demo.sh
```

chỉ chạy được nếu command lookup tìm thấy lệnh ở những vị trí/định nghĩa thích hợp, thường qua `PATH`, function hoặc alias. Trên cấu hình Unix-like phổ biến, thư mục hiện tại **không** nằm trong `PATH`. Vì vậy, hãy dùng `./demo.sh` khi muốn chạy một file cụ thể tại CWD.

Không thêm `.` vào `PATH` một cách tùy tiện: một thư mục không tin cậy có thể chứa executable trùng tên với lệnh bạn định gọi. Kiểm tra phân giải lệnh trong Bash bằng:

```bash
type -a demo.sh
command -v bash
```

Nếu `demo.sh` không được tìm thấy, `type` báo lỗi là bình thường. Tên được tìm qua PATH không tự chứng minh file đích đáng tin cậy.

## 3. `source` và dấu chấm (`.`): nạp mã vào shell hiện tại

Cú pháp Bash:

```bash
source ./setup.sh
. ./setup.sh
```

Hai cách này thực hiện nội dung file **trong môi trường shell gọi**. `source` là builtin quen thuộc của Bash; `.` là cú pháp tương ứng có trong POSIX shell, dù một số chi tiết về tìm file, đối số và quy tắc lỗi khác nhau giữa shell.

Một tệp source không cần quyền executable; về cơ bản, nó cần được shell đọc và diễn giải được. **Shebang không khiến `source` tạo một interpreter khác:** nếu Bash source một file vốn viết cho PowerShell hay Python, nó vẫn cố diễn giải file theo cú pháp Bash và có thể lỗi.

### 3.1. Biến và hàm do `source` định nghĩa tồn tại sau khi file chạy xong

Giả sử file `helpers.sh` chứa:

```bash
# helpers.sh (danh cho Bash)
APP_STAGE='dev'

say_stage() {
  printf 'Stage: %s\n' "$APP_STAGE"
}
```

Trong Bash tương tác:

```bash
source ./helpers.sh
printf '%s\n' "$APP_STAGE"
say_stage
```

Sau khi `source`, `APP_STAGE` và `say_stage` có thể dùng trong **cùng phiên Bash**. Nếu chạy `bash ./helpers.sh` thay vì source, những định nghĩa ấy được tạo trong **Bash con** rồi biến mất khi tiến trình con kết thúc; chúng không xuất hiện trong Bash cha.

Cần nhớ:

- **Biến shell** không nhất thiết là **biến môi trường**. Chỉ khi `export APP_STAGE` (hoặc dùng cú pháp export tương ứng), tiến trình con mới nhận biến đó qua environment.
- **Hàm Bash** không tự được chương trình ngoài nhìn thấy; Bash có cơ chế export function riêng nhưng không phổ quát và có hệ quả bảo mật. Không dùng xuất hàm như giao diện chung giữa nhiều công cụ.
- **Biến cục bộ** khai báo bằng `local` bên trong hàm Bash có phạm vi riêng; source ở mức top-level không tự tạo scope cục bộ mới. Khi source trong một hàm, các quy tắc scope/dynamic scoping của Bash cần được xét cẩn thận.

### 3.2. Thư mục làm việc có thể đổi trong caller

Giả sử file `move.sh` chứa:

```bash
cd /tmp || return 1
```

Nếu source file ở Bash trên hệ Unix-like và `/tmp` khả dụng, **CWD của Bash hiện tại thay đổi**. Nếu gọi qua `bash ./move.sh`, chỉ CWD của Bash con thay đổi; Bash cha vẫn ở thư mục cũ.

Lưu ý đoạn `return` phù hợp khi file **được source**, nhưng **không** phải cách kết thúc một script top-level chạy độc lập. Một file sẽ được dùng cả hai chế độ nên tách rõ phần xử lý và cơ chế trả trạng thái thay vì lẫn `return`/`exit`.

Nếu muốn thử mà không thay đổi phiên chính, dùng một **subshell**:

```bash
(
  printf 'Before: %s\n' "$PWD"
  cd /tmp || exit 1
  printf 'Inside: %s\n' "$PWD"
)
printf 'Caller: %s\n' "$PWD"
```

Vì phần `cd` nằm trong `( ... )`, Bash cha không bị đổi CWD. `{ ...; }` **không** tạo subshell theo cách này; nhóm lệnh trong `{}` thường chạy ở shell hiện tại, tùy vị trí trong pipeline/ngữ cảnh.

### 3.3. `source` cũng thay đổi shell options và traps

Một file được source có thể chứa:

```bash
set -u
shopt -s nullglob
trap 'printf "Exiting\n"' EXIT
umask 077
```

Sau khi source trong Bash hiện tại, thay đổi này có thể **tiếp tục ảnh hưởng các lệnh chạy sau**, không chỉ những lệnh nằm trong file:

- `set -u` đổi cách tham chiếu biến chưa được đặt.
- `nullglob` đổi hành vi mở rộng glob không có kết quả.
- `trap` có thể thay hoặc cài handler tín hiệu/EXIT của shell gọi.
- `umask` đổi mode mặc định của tệp được tạo trong tiến trình và các tiến trình con thừa hưởng.

Vì vậy, **không source một script chỉ để “thử xem nó in gì”** khi script đó chưa được kiểm tra. Nó có thể `cd`, đổi cấu hình shell, chạy `exit`, mở file descriptor hoặc thao tác hệ thống theo quyền của bạn.

## 4. Thực nghiệm an toàn: chạy và source cùng một file

Ví dụ sau dành cho Bash trên hệ Unix-like có `mktemp`. Các thay đổi chỉ thực hiện **trong subshell của bài thử**, tránh ảnh hưởng terminal đang dùng. Nó tạo một file duy nhất trong thư mục tạm, rồi dọn ở bước kết thúc.

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  cat > "$demo_dir/define.sh" <<'SCRIPT'
DEMO_MARKER='loaded'

show_marker() {
  printf 'Marker: %s\n' "$DEMO_MARKER"
}
SCRIPT

  printf '%s\n' '--- Run in child Bash ---'
  bash "$demo_dir/define.sh"
  if [[ ${DEMO_MARKER+x} ]]; then
    printf 'Unexpected: marker exists\n'
  else
    printf 'Marker not present in caller\n'
  fi

  printf '%s\n' '--- Source in current Bash ---'
  source "$demo_dir/define.sh"
  printf 'Marker now: %s\n' "$DEMO_MARKER"
  show_marker
)
```

Dự đoán:

1. Sau `bash "$demo_dir/define.sh"`, **Bash gọi** chưa có `DEMO_MARKER` mới vì phép gán chỉ xảy ra ở Bash con.
2. Sau `source "$demo_dir/define.sh"`, Bash gọi trong subshell thử nghiệm có biến `DEMO_MARKER='loaded'` và hàm `show_marker`.
3. Khi khối `( ... )` kết thúc, biến/hàm trong khối **không được đưa trở lại terminal Bash cha**.

Trong bài thử, `mktemp -d` tạo thư mục tạm; `trap` xóa thư mục ấy khi subshell thoát thông thường. Chỉ dùng `rm -rf` với **đường dẫn tạm đã xác thực do chính chương trình tạo**, không dùng với đầu vào tùy ý. `SIGKILL`, mất điện hoặc sự cố hệ thống có thể ngăn trap chạy; vì vậy cleanup không có đảm bảo tuyệt đối.

### 4.1. Thử tác động lên biến môi trường

Bash phân biệt biến shell chưa export và biến đã export:

```bash
(
  INTERNAL_ONLY='private-to-this-shell'
  export SHARED_WITH_CHILD='visible'

  bash -c '
    printf "Internal: [%s]\n" "${INTERNAL_ONLY-}"
    printf "Shared: [%s]\n" "${SHARED_WITH_CHILD-}"
    SHARED_WITH_CHILD="changed-in-child"
  '

  printf 'Back in caller: %s\n' "$SHARED_WITH_CHILD"
)
```

`INTERNAL_ONLY` không được Bash con nhận qua environment trừ khi đã export theo cách thích hợp. `SHARED_WITH_CHILD` được truyền giá trị ban đầu, nhưng phép gán `changed-in-child` **không quay lại Bash cha**. Một tiến trình con có thể ghi file chung hoặc thực hiện tác động ngoài tiến trình; **cô lập môi trường không phải sandbox**.

## 5. Script được source nhận đối số và định danh như thế nào?

Một script chạy độc lập qua Bash nhận:

- `$0`: tên dùng để gọi script hoặc Bash theo ngữ cảnh.
- `$1`, `$2`, ...: các positional arguments.
- `$#`: số đối số.
- `"$@"`: từng đối số riêng biệt, giữ khoảng trắng.

Ví dụ:

```bash
bash ./worker.sh alpha 'two words'
```

Trong `worker.sh`, `$1` là `alpha`, `$2` là `two words`; `"$@"` bảo toàn hai đối số. Nếu chạy:

```bash
source ./worker.sh alpha 'two words'
```

**Bash** cũng hỗ trợ truyền đối số sau tên file được source. Trong thời gian thực hiện file, các đối số đó trở thành positional parameters tương ứng, rồi các positional parameters trước đó của caller được khôi phục theo quy tắc Bash khi file hoàn tất. **Đây là tính năng của Bash**: không mặc định mọi POSIX `sh` hoặc shell khác xử lý đối số với `.` giống hệt.

### 5.1. Nếu source không có đối số thì sao?

Khi source một tệp mà **không cung cấp đối số riêng**, file có thể thấy positional parameters hiện tại của caller. Một thư viện Bash nên tránh `shift`, `set --` hoặc dựa vào `$1` ở top-level trừ khi đó là **hợp đồng rõ ràng** với caller.

Mẫu tốt hơn là chỉ định nghĩa hàm trong file được nạp, rồi truyền đối số khi **gọi hàm**:

```bash
# helper-lib.sh
describe_args() {
  printf 'Count: %s\n' "$#"
  printf 'Arg: [%s]\n' "$@"
}
```

Sau khi source:

```bash
source ./helper-lib.sh
describe_args alpha 'two words'
```

Như vậy file thư viện không chiếm dụng positional parameters ở mức top-level, còn hàm nhận đối số rõ ràng ở thời điểm gọi.

### 5.2. `$0` không phải đường dẫn của tệp đang được source

Trong một Bash script chạy độc lập, `$0` thường phản ánh tên/đường dẫn dùng để khởi chạy script. Nhưng khi **source file**, `$0` vẫn biểu thị caller (ví dụ tên Bash đang chạy), không tự trở thành tên của file thư viện được nạp.

Trong Bash, có mảng đặc biệt **`BASH_SOURCE`** để xem các file nguồn của lời gọi hiện tại. Trong ngữ cảnh file đang chạy hoặc được source, `${BASH_SOURCE[0]}` thường là tên/đường dẫn mà Bash sử dụng để đọc chính file đó.

Một cách xác định thư mục chứa file Bash, độc lập với CWD của người gọi:

```bash
script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P
) || return 1
```

Dòng này là **mẫu cho file được source** (dùng `return` khi không xác định được thư mục). Nếu cần dùng trong script top-level chạy độc lập, phải thiết kế cách báo lỗi phù hợp (`exit` hoặc hàm `main` có `return`). Mẫu còn có giới hạn: symlink đến script, path resolution qua `PATH`, đường dẫn không còn tồn tại hoặc môi trường không có `dirname` có thể yêu cầu xử lý khác. Không coi nó là giải pháp chuẩn hóa đường dẫn có bảo đảm bảo mật tuyệt đối.

### 5.3. Không giả định CWD là thư mục script

Một file `/opt/app/scripts/run.sh` có thể được gọi từ `/home/user`, CI working directory hoặc một thư mục khác. Nếu bên trong viết:

```bash
source ./helpers.sh
```

Bash sẽ giải quyết `./helpers.sh` dựa trên **CWD của tiến trình**, không tự động dựa trên thư mục chứa `run.sh`. Muốn nạp một file nằm cạnh script, có thể dùng đường dẫn xuất phát từ `${BASH_SOURCE[0]}` với quy tắc kiểm soát phù hợp và quote đường dẫn.

Trong script dùng cho sản xuất, làm rõ đường dẫn tương đối dựa vào **CWD do người gọi chỉ định** hay **thư mục cài đặt script**. Đừng đổi `cd` toàn cục chỉ để tránh suy nghĩ về đường dẫn, vì source có thể vô tình làm đổi CWD của caller.

## 6. `return` và `exit`: khác biệt cực kỳ quan trọng

Hai từ khóa thường thấy:

| Từ khóa | Trong hàm Bash | Trong file Bash được source | Trong script Bash chạy độc lập |
| --- | --- | --- | --- |
| `return [n]` | Thoát khỏi hàm, trả status `n`. | Thoát khỏi file được source, trả quyền điều khiển cho caller. | Không hợp lệ ở top-level script không được source; có thể gây lỗi và hành vi tiếp tục ngoài ý định. |
| `exit [n]` | Kết thúc tiến trình shell hiện tại. | **Kết thúc shell đang source file** (có thể là terminal tương tác). | Kết thúc Bash đang chạy script, trả status cho shell cha. |

Đừng nhầm `return` với `exit` khi xây dựng thư viện shell. Một file cấu hình dùng `exit 1` có thể **đóng luôn phiên Bash** nếu ai đó nạp nó bằng `source`.

### 6.1. Nạp một file có `return` an toàn

Ví dụ dành cho Bash:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  cat > "$demo_dir/guard.sh" <<'SCRIPT'
printf 'Before return\n'
return 3
printf 'After return (unreachable)\n'
SCRIPT

  if source "$demo_dir/guard.sh"; then
    printf 'Sourced file returned success\n'
  else
    status=$?
    printf 'Sourced file returned: %s\n' "$status"
  fi

  printf 'Caller continues\n'
)
```

Kết quả: dòng `Before return` xuất hiện; `After return` không chạy; `source` trả status `3`; Bash gọi **tiếp tục** để xử lý nhánh `else` và in `Caller continues`.

Trong Bash, status của `source` thông thường là status của lệnh cuối được thực thi trong file, hoặc status được `return` chỉ định. Vì vậy, khi cần nhánh lỗi, hãy **kiểm tra kết quả source** như một lệnh thông thường.

### 6.2. Không thử `exit` bằng cách source trực tiếp vào terminal

Giả sử file có:

```bash
exit 7
```

Khi source vào Bash tương tác, lệnh này có thể **kết thúc phiên Bash đang dùng**, thay vì đơn giản “trả 7 về terminal”. Nếu muốn nghiên cứu mà không ảnh hưởng phiên chính, đặt toàn bộ thử nghiệm trong Bash con, ví dụ:

```bash
bash -c 'exit 7'
status=$?
printf 'Child status: %s\n' "$status"
```

Đây là ví dụ của **exit trong Bash con** chứ không yêu cầu source một file chứa `exit` vào phiên thật.

### 6.3. `set -e` vẫn có ngữ nghĩa riêng khi source

`source` thực hiện các lệnh ngay trong caller, nên các tùy chọn đang bật (`set -e`, `set -u`, `pipefail`) có thể tác động đến quá trình nạp. Ngược lại, file được source có thể **thay đổi chính các tùy chọn đó**. Nếu `source` xuất hiện trong `if`, `&&` hoặc `||`, những ngoại lệ của `errexit` trong Bash cũng có thể ảnh hưởng cách kiểm tra status **bên trong file**.

Một thư viện có hợp đồng lỗi tốt nên:

- Kiểm tra các bước có thể thất bại bằng `if`, `case`, `return` rõ ràng.
- Không dựa hoàn toàn vào `set -e` để dừng khi lỗi.
- Tránh bật/tắt option toàn cục ngoài ý muốn.
- Đừng che lỗi với một `printf` thành công ở cuối file sau lệnh quan trọng thất bại.
- Ghi tài liệu nếu file **được thiết kế để source** và có tác dụng phụ.

## 7. `exec`, subshell và command grouping không phải `source`

### 7.1. `exec script` thay thế tiến trình hiện tại

Ví dụ dùng Bash con để không ảnh hưởng shell đang tương tác:

```bash
(
  printf 'Before exec\n'
  exec bash -c 'printf "Child replacement\n"'
  printf 'After exec (unreachable)\n'
)
```

Với một lời gọi `exec` thành công, tiến trình shell thực thi lệnh `exec` **được thay thế** bằng chương trình đích. Dòng sau `exec` không chạy; ở ví dụ này `( ... )` giới hạn tác động vào một subshell, nên terminal Bash đang dùng vẫn tiếp tục. Điều cần ghi nhớ là **không có luồng điều khiển quay lại shell cũ** sau khi `exec` thành công.

Nếu vô tình dùng `exec ./script.sh` trong terminal đang dùng, phiên shell hiện tại có thể bị thay thế; khi chương trình mới kết thúc, phiên đó không được khôi phục như một lời gọi hàm. **Đừng dùng `exec` để “chạy file và nhận lại kết quả”** nếu caller cần tiếp tục.

### 7.2. `( ... )` cô lập thay đổi ở mức subshell

```bash
value=before

(
  value=inside
  printf 'Inside: %s\n' "$value"
)

printf 'Outside: %s\n' "$value"
```

Trong Bash, đầu ra tương ứng là `inside` và `before`. Subshell có một môi trường thực thi riêng, nên thay đổi biến trong đó không quay lại caller. Cặp ngoặc **không cần file script riêng**.

Ngược lại:

```bash
value=before

{
  value=inside
  printf 'Inside block: %s\n' "$value"
}

printf 'Outside block: %s\n' "$value"
```

Dạng `{ ...; }` thường chạy trong **cùng môi trường shell** nếu không nằm trong một cấu trúc buộc tạo subshell, nên `value` có thể vẫn là `inside`. Lưu ý Bash yêu cầu cú pháp dấu cách và ký tự ngắt lệnh thích hợp quanh `{`, `}`.

### 7.3. `bash -c 'source file'` vẫn chỉ source trong Bash con

```bash
bash -c 'source ./helpers.sh; say_stage'
```

Trong ví dụ này, `source` diễn ra **ở Bash do `bash -c` tạo**, không diễn ra trong terminal Bash đã gọi `bash -c`. Các hàm/biến được source vào Bash con không tự quay lại terminal cha. Từ khóa `source` **không tự quyết định phạm vi toàn bộ hệ thống**; phạm vi phụ thuộc shell nào thực thi nó.

## 8. Thiết kế file thư viện và script CLI cho rõ mục đích

Khi một file được thiết kế để **source**, nên coi nó là một **thư viện shell**. Khi file được thiết kế để **chạy độc lập**, nên coi nó là một **CLI/script entry point**. Hai loại có mục tiêu khác nhau:

| Đặc điểm | Thư viện được source | Script chạy độc lập |
| --- | --- | --- |
| Giao diện chính | Hàm, biến cấu hình, alias hoặc tiện ích Bash. | Đối số, options, stdin/stdout/stderr, mã thoát. |
| Phạm vi tác động | Cùng shell với caller; nguy cơ sửa trạng thái caller. | Thường ở tiến trình khác; thay đổi shell state không quay lại cha. |
| Kết thúc hợp lý | `return` hoặc hoàn tất file. | `exit` hoặc kết thúc với status xác định. |
| Xử lý đường dẫn | Cần biết file được source từ vị trí nào. | Cần biết script nằm ở đâu và caller CWD là gì. |
| Tính tái sử dụng | Tránh công việc nặng và side effect ở top-level. | Có thể chạy workflow chủ động dưới `main "$@"`. |
| Kiểm tra | Test hàm sau khi source trong shell thử nghiệm. | Test với argv, env và exit status trong tiến trình con. |

### 8.1. Thư viện tốt: chủ yếu định nghĩa hàm

Ví dụ `lib.sh`:

```bash
# Dung de source trong Bash; khong tu dong thuc hien cong viec
normalize_mode() {
  case $1 in
    dev|test|prod)
      printf '%s\n' "$1"
      ;;
    *)
      printf 'Invalid mode: %s\n' "$1" >&2
      return 2
      ;;
  esac
}
```

Caller:

```bash
source ./lib.sh

if mode=$(normalize_mode "${APP_MODE:-dev}"); then
  printf 'Mode: %s\n' "$mode"
else
  status=$?
  printf 'Mode error: %s\n' "$status" >&2
  exit "$status"
fi
```

Hàm có **hợp đồng**: stdout chỉ chứa giá trị khi hợp lệ, stderr chứa chẩn đoán khi lỗi, status khác `0` khi không hợp lệ. Khi gọi qua `$(...)`, kiểm tra status của phép gán **tường minh** bằng `if` thay vì tin vào `set -e`.

### 8.2. File vừa có thể source, vừa có thể chạy: `main` guard

Trong Bash, mẫu phổ biến là tách khai báo hàm khỏi entry point:

```bash
#!/usr/bin/env bash

say_hello() {
  local name=${1:-world}
  printf 'Hello, %s\n' "$name"
}

main() {
  if (( $# > 1 )); then
    printf 'Usage: %s [name]\n' "$0" >&2
    return 2
  fi

  say_hello "${1:-world}"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
  main "$@"
fi
```

- Khi file **chạy trực tiếp qua Bash** hoặc qua shebang Bash, điều kiện thường đúng, nên `main "$@"` chạy.
- Khi file **được source từ Bash khác**, `${BASH_SOURCE[0]}` thường là đường dẫn của file còn `$0` là caller, nên điều kiện thường sai; file chỉ định nghĩa hàm.
- `main` dùng `return` vì nó là một hàm; script top-level nhận status của lệnh điều kiện cuối trong những trường hợp phù hợp.

Đây là **quy ước tiện ích của Bash**, không phải phép kiểm tra danh tính không thể giả mạo. Với đường dẫn symlink, cách gọi không thông thường hoặc cấu trúc lồng nhau, hãy thử trên môi trường thật. Khi yêu cầu chính xác cao, có thể tách thành **hai file riêng**: một thư viện và một entry point.

### 8.3. Tránh xung đột tên khi source nhiều thư viện

Vì source đưa tên vào shell hiện tại, hai file có thể cùng khai báo biến `mode` hoặc hàm `log` rồi **ghi đè nhau**. Cần:

- Đặt tên hàm/biến có tiền tố theo dự án nếu dùng chung phiên.
- Dùng `local` cho biến làm việc trong hàm Bash.
- Giảm code thực thi ở top-level của thư viện.
- Xác định rõ file nào sở hữu shell options/trap và có được thay đổi chúng không.
- Không source cùng thư viện nhiều lần nếu việc lặp lại có side effect không idempotent.

Bash không có module isolation giống hệ module của nhiều ngôn ngữ lập trình; `source` là **nạp và thực thi mã** trong một không gian tên có thể chia sẻ.

## 9. Biến môi trường và những trường hợp nên source có chủ đích

Một số script cấu hình được thiết kế **cố ý thay đổi phiên shell**, ví dụ thiết lập `PATH`, `VIRTUAL_ENV`, biến đường dẫn toolchain hoặc định nghĩa hàm/alias. Nếu chạy chúng bằng Bash con, thay đổi thường **không quay lại phiên hiện tại**; người dùng sẽ nghĩ lệnh “không có tác dụng”.

Ví dụ file `env-setup.sh`:

```bash
# File nay duoc thiet ke de source tu Bash tin cay
export TOOL_HOME='/opt/example-tool'
export PATH="$TOOL_HOME/bin:$PATH"
```

Khi nạp:

```bash
source ./env-setup.sh
command -v example-tool
```

`TOOL_HOME` và `PATH` của **Bash hiện tại** có thể thay đổi; những lệnh chạy sau được phân giải theo `PATH` mới.

**Cảnh báo:**

- `/opt/example-tool` và `example-tool` chỉ là ví dụ, có thể không tồn tại.
- Nối vào đầu `PATH` làm thay đổi **thứ tự ưu tiên executable**, có thể chọn nhầm hoặc chọn một executable không tin cậy. Chỉ dùng đường dẫn được kiểm soát.
- Source file từ dự án hoặc internet mà bạn **chưa kiểm tra** có thể chạy mã không mong muốn với quyền của phiên hiện tại.
- Tệp `.env` có vẻ giống dữ liệu `KEY=value` nhưng source nó có nghĩa là **cho phép thực thi cú pháp shell** trong file. Nếu nguồn không tin cậy, dùng parser dữ liệu theo hợp đồng, không `source` mù quáng.

### 9.1. Vì sao chạy con không sửa biến môi trường của cha?

```bash
(
  export DEMO_FLAG=original

  bash -c '
    DEMO_FLAG=changed
    export NEW_FLAG=child_only
    printf "Child: %s\n" "$DEMO_FLAG"
  '

  printf 'Caller: %s\n' "$DEMO_FLAG"
  printf 'NEW_FLAG in caller: [%s]\n' "${NEW_FLAG-}"
)
```

Bash con nhận một **bản sao môi trường ban đầu**, nhưng nó không có API shell chung để gửi phép gán vào bảng biến của cha. Đầu ra của child, file, socket hay IPC có thể truyền **dữ liệu**, nhưng không tự biến thành phép gán trong parent. Muốn cập nhật biến của caller, caller phải **chủ động xử lý dữ liệu** hoặc nạp mã nguồn đáng tin trong chính môi trường của mình.

Đừng giải quyết bằng `eval "$(untrusted_command)"`: đó có thể biến đầu ra không tin cậy thành lệnh thực thi. Nếu cần trao đổi cấu hình, chọn định dạng dữ liệu cấu trúc hoặc cặp giá trị có parser an toàn.

## 10. PowerShell: call operator `&`, dot-sourcing và chạy process riêng

PowerShell có cú pháp khác Bash. Với file `helper.ps1`, ba cách thường gặp:

```powershell
.\helper.ps1
& .\helper.ps1
. .\helper.ps1
```

- `.\helper.ps1` và `& .\helper.ps1` đều chạy script PowerShell; `&` là **call operator**, hữu ích khi đường dẫn được lưu trong biến hoặc cần gọi một biểu thức. Script thường chạy trong **script scope riêng**.
- `. .\helper.ps1` là **dot-sourcing**: dấu chấm operator và đường dẫn được **phân cách bằng khoảng trắng**; các khai báo biến/hàm được thực hiện trong **scope hiện tại**.
- **Không có sự tương đương 1–1 về tiến trình** giữa `bash ./file.sh` và `& .\file.ps1`: call operator chạy `.ps1` trong **cùng tiến trình/runspace PowerShell** nhưng scope script khác, không mặc định tạo một tiến trình `pwsh` mới.

### 10.1. Dấu chấm trong PowerShell dễ nhầm

| Cách viết PowerShell | Ý nghĩa |
| --- | --- |
| `.\script.ps1` | Chạy file script theo đường dẫn tương đối từ CWD. |
| `& .\script.ps1` | Gọi file script thông qua call operator. |
| `& "$scriptPath"` | Gọi đường dẫn chứa trong biến bằng call operator. |
| `. .\script.ps1` | **Dot-source** file vào scope hiện tại. |
| `. "$scriptPath"` | Dot-source file theo đường dẫn trong biến. |
| `pwsh -NoProfile -File .\script.ps1` | Chạy trong **tiến trình PowerShell 7+ mới** nếu `pwsh` hiện diện. |
| `powershell.exe -NoProfile -File .\script.ps1` | Chạy trong **tiến trình Windows PowerShell mới** nếu chương trình đó hiện diện. |

Đừng nhầm `.\` (một phần của **đường dẫn**) với `. ` (toán tử **dot-sourcing**, có dấu cách sau nó).

### 10.2. Scope khác process: một ví dụ quan trọng

Giả sử `helper.ps1` chứa:

```powershell
$ModuleFlag = 'loaded'

function Show-ModuleFlag {
    "ModuleFlag=$ModuleFlag"
}
```

Nếu dùng:

```powershell
& .\helper.ps1
Get-Variable ModuleFlag -ErrorAction SilentlyContinue
```

biến `ModuleFlag` thường không tồn tại trong **scope của caller** vì được tạo trong script scope rồi không được export vào scope caller. Nếu dùng:

```powershell
. .\helper.ps1
Show-ModuleFlag
```

hàm và biến được định nghĩa trong **scope hiện tại**, nên có thể tiếp tục sử dụng sau khi dot-sourcing.

**Quan trọng:** PowerShell scope **không phải process isolation**. Script được gọi bằng `&` vẫn có thể đổi biến môi trường `$env:NAME` (environment của tiến trình), thao tác file, tài nguyên hệ thống hoặc một số trạng thái phiên như vị trí làm việc, preference và kết nối. Không coi `&` là sandbox và không hứa mọi side effect đều được cô lập khỏi caller. Nếu mục tiêu là tách **quá trình thực thi**, hãy khởi chạy một tiến trình `pwsh`/`powershell.exe` riêng với tham số phù hợp.

### 10.3. Gọi một tiến trình PowerShell mới

Trên hệ có PowerShell 7+:

```powershell
pwsh -NoProfile -File .\worker.ps1 -Mode test
$nativeCode = $LASTEXITCODE
"Worker exited: $nativeCode"
```

`pwsh` tạo **tiến trình riêng**; thay đổi biến/hàm trong tiến trình ấy không tự quay về PowerShell cha. `$LASTEXITCODE` lưu mã thoát của chương trình native gần nhất theo ngữ cảnh phù hợp; đọc ngay sau lời gọi nếu cần xử lý chính xác.

Việc thực thi script PowerShell có thể chịu chính sách thực thi (*execution policy*) và quyền truy cập file. **Execution policy không phải ranh giới bảo mật toàn diện**; không tùy tiện tắt/bypass nó khi chưa hiểu chính sách máy và tổ chức. Nếu script không chạy, kiểm tra đường dẫn, quyền, phiên bản PowerShell và chính sách được quản trị thay vì sửa hàng loạt thiết lập bảo mật.

### 10.4. PowerShell `return`, `exit` và truyền dữ liệu

Trong PowerShell, `return` trong function/script trả quyền điều khiển và có thể phát ra giá trị vào output pipeline; `exit` thay đổi luồng thực thi và có thể đặt exit code ở ngữ cảnh script/host. Quy tắc khác Bash và phụ thuộc cách script được gọi. Với file được **dot-source**, tránh `exit` hoặc thay đổi scope/phiên ngoài ý muốn; nếu muốn báo lỗi, thiết kế hàm có `throw`, kết quả hoặc trạng thái rõ ràng, và `try/catch` ở caller khi phù hợp.

Cần phân biệt **giá trị đưa vào pipeline PowerShell** với **biến caller**. Một script được gọi bằng `&` có thể trả đối tượng qua pipeline mà **không cần** để lại biến trong scope caller:

```powershell
$result = & .\worker.ps1
```

Ở đây `$result` giữ **output**; không phải chứng cứ mọi biến nội bộ của script đã chuyển qua scope caller. Nếu `worker.ps1` có chương trình native hoặc cmdlet gặp lỗi, kiểm tra mã thoát/exception đúng cơ chế, không chỉ nhìn `$result`.

## 11. Windows CMD: `call`, `cmd /c` và `setlocal`

CMD không có builtin `source` trực tiếp tương đương Bash, nhưng **file batch `.bat`/`.cmd` có thể chạy trong cùng command interpreter**, nên thay đổi môi trường từ batch có thể còn tác dụng trong phiên CMD nếu không được cô lập.

| Cách gọi trong CMD/batch | Ý nghĩa thường gặp |
| --- | --- |
| `helper.cmd` tại prompt CMD | Thực thi batch trong command interpreter đang dùng; khi kết thúc có thể trở lại prompt. |
| `call helper.cmd` **từ file batch khác** | Gọi batch con rồi **quay lại dòng sau `call`** của batch gọi. |
| `helper.cmd` **trực tiếp từ batch khác** | Có thể **chuyển quyền điều khiển** sang batch được gọi và không quay lại dòng sau trong batch gọi. |
| `cmd /d /c helper.cmd` | Chạy qua **một `cmd.exe` con**; sau khi hoàn tất, trở lại tiến trình CMD gọi. |
| `setlocal` / `endlocal` trong batch | Giới hạn thay đổi môi trường cho phạm vi batch được quản lý. |

Ví dụ trong batch gọi:

```bat
@echo off
call "%~dp0helper.cmd"
echo Returned from helper with ERRORLEVEL=%ERRORLEVEL%
```

`%~dp0` là thư mục chứa batch gọi theo cú pháp expansion của CMD; chuỗi đường dẫn được quote. Nếu bỏ `call` và viết trực tiếp tên một batch khác **bên trong batch**, code sau đó có thể không tiếp tục như người viết mong muốn.

### 11.1. `setlocal` giúp giới hạn biến môi trường CMD

Một batch mẫu:

```bat
@echo off
setlocal

set "TEMP_MODE=demo"
call "%~dp0helper.cmd"
set "RC=%ERRORLEVEL%"

endlocal & exit /b %RC%
```

Khi dùng `setlocal`, các thay đổi biến môi trường trong vùng đó được hoàn nguyên lúc `endlocal` (với những giới hạn và quy tắc CMD). Dòng `endlocal & exit /b %RC%` khai thác việc CMD mở rộng `%RC%` trên cùng dòng trước khi môi trường cục bộ kết thúc, nhằm trả mã của batch con.

**Cẩn thận:** `call` có thể gây thêm một lượt phân tích cú pháp CMD; đừng đưa các chuỗi chưa tin cậy chứa `%`, `!`, dấu nháy hay metacharacter vào một lệnh `call` ghép chuỗi. `setlocal` không tạo sandbox bảo mật và không rollback file/network đã bị sửa. Nếu `helper.cmd` dùng `exit` thay vì `exit /b`, nó có thể kết thúc interpreter theo cách không mong muốn.

### 11.2. `cmd /c` là mô hình process con rõ ràng hơn

Trên Windows:

```bat
cmd /d /c "echo Running in child CMD"
echo Back in parent CMD
```

Cờ `/c` thực thi chuỗi lệnh rồi kết thúc CMD con; `/d` tắt AutoRun của CMD cho lời gọi đó. Cách này giúp phân biệt biến môi trường của tiến trình con với tiến trình cha, nhưng **không** cô lập tác động file, mạng hoặc tài khoản. Quy tắc quoting của `cmd /c` phức tạp: tránh dựng lệnh từ dữ liệu người dùng chưa tin cậy.

## 12. Shell nào đang chạy? Tại sao script “đúng mà vẫn lỗi”?

Một script có thể hoạt động trong terminal Bash nhưng lỗi trong CI, IDE hoặc khi người khác chạy qua `sh`. Một số nguyên nhân điển hình:

1. **Interpreter không khớp cú pháp**: `[[ ... ]]`, mảng Bash hoặc `source` nhưng file chạy qua POSIX `sh`.
2. **Quyền thực thi thiếu**: `./script.sh` báo permission denied, trong khi `bash script.sh` đọc được nếu có quyền đọc.
3. **Shebang không hợp lệ**: interpreter không tồn tại, CRLF làm xuất hiện `\r` trong shebang, hoặc `env bash` phân giải nhầm PATH.
4. **CWD khác thư mục file**: `./config.sh` không phải tệp cạnh script như người viết tưởng.
5. **Biến chưa export**: shell cha có biến, script con không nhận vì đó chỉ là biến shell.
6. **Source nhầm trong shell khác**: `source` được gọi trong Bash con qua `bash -c`, nên không sửa terminal cha.
7. **Dữ liệu chứa dấu cách**: đường dẫn chưa quote khiến một đối số bị tách thành nhiều đối số.
8. **Mã thoát bị che**: script chạy bằng `source` có lệnh thành công ở cuối hoặc pipeline mặc định chỉ báo status lệnh cuối.
9. **Phạm vi PowerShell bị hiểu nhầm**: `& file.ps1` không để lại biến script-local, nhưng vẫn có thể đổi environment process.
10. **Batch không có `call`**: batch cha không quay về sau khi chuyển sang batch khác.
11. **Quyền/chính sách PowerShell**: file `.ps1` có thể bị chặn bởi thiết lập môi trường chứ không phải lỗi cú pháp.
12. **File không tin cậy được nạp**: `source` hoặc dot-sourcing thực thi lệnh ngay trong phiên caller.

### 12.1. Kiểm tra định danh tiến trình trong Bash

Trong Bash, biến `BASHPID` biểu thị PID của **Bash hiện tại**; `$$` là biến PID quen thuộc nhưng có đặc điểm kế thừa đặc biệt trong một số **subshell**. Vì vậy, nếu đang nghiên cứu sự khác nhau giữa shell cha và subshell, dùng `BASHPID` thường dễ diễn giải hơn là mặc định `$$` luôn khác.

Ví dụ Bash:

```bash
printf 'Caller BASHPID=%s\n' "$BASHPID"

(
  printf 'Subshell BASHPID=%s\n' "$BASHPID"
)

bash -c 'printf "Child Bash BASHPID=%s\n" "$BASHPID"'
```

Không suy ra `source` đã tạo process chỉ vì một công cụ con do file source gọi có PID riêng. `source` bản thân nó đọc file trong caller, **nhưng các lệnh bên trong file** vẫn có thể khởi chạy chương trình ngoài/tiến trình con.

### 12.2. Truyền trạng thái bằng `if` và `$?`

Dù chạy script riêng hay source, nên kiểm tra kết quả khi đó là bước quan trọng:

```bash
if bash ./worker.sh 'input with spaces'; then
  printf 'Worker succeeded\n'
else
  status=$?
  printf 'Worker failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Đối với source:

```bash
if source ./trusted-setup.sh; then
  printf 'Setup loaded\n'
else
  status=$?
  printf 'Setup failed: %s\n' "$status" >&2
fi
```

Hai file trong ví dụ chỉ là placeholder; cần tồn tại và đáng tin. Trong một Bash script có `set -e`, việc đặt `source` trong điều kiện `if` có thể ảnh hưởng các **ngoại lệ của `errexit` bên trong file được source**. Đừng xem `if source ...` là bảo đảm mọi lệnh con lỗi sẽ làm source trả nonzero; file phải có hợp đồng status rõ ràng.

## 13. Khi nào nên chọn cách nào?

| Nhu cầu | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Chạy tác vụ độc lập, cần exit code | `bash ./task.sh` hoặc `./task.sh` với shebang/permissions đúng. | Tách môi trường shell, caller nhận status và có thể tiếp tục. |
| Nạp hàm Bash dùng chung | `source ./trusted-lib.sh`. | Hàm/biến được định nghĩa trong phiên đang dùng. |
| Đặt PATH/toolchain cho phiên Bash hiện tại | `source ./trusted-env.sh` khi file được thiết kế cho việc đó. | Biến môi trường thay đổi trong caller. |
| Thử một file có side effect nhưng không đổi terminal | Chạy trong Bash con/subshell được kiểm soát. | Cô lập shell state; không phải sandbox hệ thống. |
| Chạy file script PowerShell mà không giữ biến local | `& .\task.ps1` hoặc `.\task.ps1`. | Có script scope riêng nhưng cùng process/runspace. |
| Nạp hàm PowerShell vào current scope | `. .\trusted-functions.ps1`. | Dot-sourcing đưa định nghĩa vào scope caller. |
| Cần process PowerShell độc lập | `pwsh -NoProfile -File ...`. | Tiến trình mới có environment riêng. |
| Gọi batch khác từ batch CMD rồi tiếp tục | `call helper.cmd`. | Trả quyền điều khiển về batch gọi. |
| Cần CMD process con | `cmd /d /c ...`. | Chạy command interpreter con. |

**Không có một quy tắc “source luôn tốt hơn” hoặc “chạy con luôn an toàn hơn”.** Quyết định phải dựa vào **có cần thay đổi shell/phiên gọi hay không**, **dữ liệu nào cần trao đổi**, **ai được phép chạy mã**, và **muốn quản lý lỗi/cleanup ở đâu**.

## 14. An toàn khi nạp và chạy script

### 14.1. `source` thực thi mã, không phải chỉ đọc cấu hình

Nếu một file chứa:

```bash
export API_ENDPOINT='https://example.invalid'
printf 'Config loaded\n'
```

nó không chỉ cung cấp cặp `KEY=value`; nó còn **chạy `printf`**. Tương tự, file có thể chứa `rm`, `curl`, `eval`, `exit`, chuyển hướng hoặc shell function tùy ý. Chỉ source file từ nguồn đáng tin, biết nội dung và hiểu tác động.

Đối với file cấu hình đến từ người dùng/CI/network, hãy dùng **parser dữ liệu** hoặc allowlist key/value theo định dạng được mô tả. Không dùng `source`, `eval "$(cat config)"`, hoặc PowerShell dot-sourcing để parse file dữ liệu không tin cậy.

### 14.2. Chạy process riêng không làm mã “vô hại”

Một script chạy bằng Bash con vẫn có quyền **đọc/ghi file, gọi mạng, tạo tiến trình, đọc environment đã export** theo tài khoản đang dùng. Cô lập shell state chỉ bảo vệ biến/hàm/CWD của shell cha ở mức thông thường, **không bảo vệ hệ thống khỏi mã độc**.

Khi cần hạn chế quyền thật sự, dùng tài khoản ít quyền, filesystem permissions, container/sandbox/chính sách hệ điều hành thích hợp và kiểm tra mã trước khi chạy.

### 14.3. Không tin vào PATH chưa kiểm soát

Các lệnh `bash`, `sh`, `pwsh`, `git` hoặc `tool` có thể được phân giải theo PATH; trên PowerShell còn có alias/function và trên Windows là PATHEXT. Dùng:

```bash
type -a bash
command -v bash
```

hoặc trong PowerShell:

```powershell
Get-Command pwsh -All
```

để chẩn đoán. Việc tìm thấy file không phải bằng chứng file đó đáng tin. Trong automation nhạy cảm, dùng executable đã xác minh và giới hạn các thư mục có thể ghi trên PATH.

### 14.4. Không tự động “đổi shell” bằng cú pháp mơ hồ

Một file có thể có shebang `#!/usr/bin/env bash`, nhưng khi gọi:

```bash
sh ./tool.sh
```

bạn đang **yêu cầu `sh` xử lý file**, không phải tự động “tôn trọng Bash trong shebang”. Tương tự, `source ./tool.sh` dùng **cú pháp của shell đang source**. Hãy ghi rõ yêu cầu interpreter trong tài liệu và entry point của dự án.

### 14.5. Dọn tài nguyên không được phá shell gọi

Một file được source có thể cài trap, mở FD bằng `exec` hoặc đổi CWD và không khôi phục. Nếu thiết kế thư viện shell cần tạo tài nguyên tạm:

- Xác định rõ **ai sở hữu và ai đóng** FD, file tạm, pipe.
- Hạn chế thay đổi trạng thái global; khôi phục `PWD`/shell options chỉ khi đã thiết kế và kiểm chứng.
- Dùng `return` khi lỗi ở file được source, không `exit` làm đóng caller.
- Không tự thay `trap EXIT` của phiên tương tác nếu không có sự đồng ý/chính sách phù hợp.
- Không mặc định `trap` chạy được sau mọi tín hiệu; `SIGKILL` và sự cố hệ thống có thể ngăn cleanup.

## 15. Checklist chẩn đoán nhanh

Khi chạy script không tạo ra hiệu ứng mong muốn:

1. **Mục đích là chạy tác vụ hay nạp định nghĩa?** Nếu cần biến/hàm xuất hiện trong shell hiện tại, xem `source`/dot-sourcing; nếu chỉ cần kết quả/exit code, chạy độc lập.
2. **Lệnh được gọi đúng shell chưa?** `bash`, `sh`, shebang, `pwsh`, `powershell.exe` hay CMD?
3. **Tệp có quyền phù hợp không?** `./file.sh` cần executable; `bash file.sh` cần readable.
4. **CWD là gì?** Kiểm tra `pwd`/`Get-Location` và đường dẫn script, không đoán đường dẫn tương đối.
5. **Đã quote đối số chưa?** Tên file có dấu cách phải là một đối số.
6. **Biến đã được export chưa?** Biến Bash thường không tự xuất sang process con.
7. **Source có làm thay đổi shell options/traps không?** Kiểm tra `set -e`, `set -u`, `nullglob`, `umask` hoặc `trap`.
8. **Có nhầm `$0` với `${BASH_SOURCE[0]}` không?** Trong file được source, `$0` thường là caller.
9. **Có `exit` trong file được source không?** Nó có thể đóng shell cha đang làm việc.
10. **PowerShell là scope hay process?** `&` không tự spawn `pwsh`; dot-sourcing khác `-File`.
11. **CMD từ batch cha có dùng `call` không?** Nếu không, lệnh sau có thể không được thực hiện.
12. **Đã kiểm tra mã thoát chưa?** Một dòng log thành công hoặc function được định nghĩa không chứng minh mọi bước trước đó đúng.
13. **Nội dung nguồn có đáng tin không?** Đọc, review và giới hạn quyền trước khi thực thi.
14. **Đã chạy thử trong môi trường không ảnh hưởng dữ liệu thật chưa?** Dùng file/thư mục tạm, process con, và kiểm soát cleanup.

## 16. Bài thực hành

### Bài A — Phân biệt thực thi và source

Dùng ví dụ `define.sh` trong phần 4. Dự đoán trong Bash của bài thử:

1. `DEMO_MARKER` và `show_marker` có xuất hiện sau `bash "$demo_dir/define.sh"` không?
2. Chúng có xuất hiện sau `source "$demo_dir/define.sh"` không?
3. Vì sao hai định nghĩa đó không còn trong terminal Bash cha sau khi thoát khỏi `( ... )`?

### Bài B — Shebang và quyền thực thi

Giả sử `demo.sh` bắt đầu bằng `#!/usr/bin/env bash` và có quyền đọc nhưng chưa có executable bit. Hãy giải thích tại sao `bash ./demo.sh` có thể chạy còn `./demo.sh` có thể thất bại. Sau `chmod +x`, thay đổi nào xảy ra? Nếu chạy `sh ./demo.sh`, trình thông dịch nào xử lý cú pháp Bash?

### Bài C — Biến shell và biến môi trường

```bash
(
  ONLY_LOCAL=one
  export EXPORTED=two

  bash -c 'printf "LOCAL=[%s] EXPORTED=[%s]\n" "${ONLY_LOCAL-}" "${EXPORTED-}"'
)
```

Dự đoán đầu ra. Nếu Bash con gán `EXPORTED=three`, tại sao Bash cha vẫn thấy `two`? Viết một ví dụ có `source` từ file đáng tin để cố ý cập nhật biến Bash hiện tại.

### Bài D — `return` và `exit`

Giả sử file `lib.sh` được thiết kế để source. Nó cần trả mã `2` khi kiểm tra điều kiện thất bại **nhưng không đóng phiên Bash của caller**. Nên dùng `return 2` hay `exit 2` ở top-level? Hãy thiết kế nhánh `if source ...; then ... else status=$?; ... fi` để thu mã và thông báo.

### Bài E — Đường dẫn của file đang source

Một caller đứng ở `/home/user` nhưng source `/opt/app/lib/helpers.sh`. Trong file đó, `source ./constants.sh` sẽ tra file ở đâu? Vì sao không nên giả định CWD là thư mục `helpers.sh`? Trình bày cách sử dụng `${BASH_SOURCE[0]}` và quote đường dẫn để giải quyết file cạnh thư viện, đồng thời nêu giới hạn với symlink.

### Bài F — PowerShell `&` và dot-sourcing

Giả sử `helper.ps1` định nghĩa `$ModuleFlag` và hàm `Show-ModuleFlag` như phần 10.2. So sánh:

```powershell
& .\helper.ps1
. .\helper.ps1
pwsh -NoProfile -File .\helper.ps1
```

Cách nào đặt biến/hàm trong **scope caller**, cách nào chạy ở **script scope**, cách nào tạo **process mới**? Vì sao `&` vẫn có thể làm thay đổi `$env:NAME` trong phiên PowerShell dù không để lại biến local của script?

### Bài G — Batch CMD có quay lại không?

Cho `parent.cmd` gọi `child.cmd` rồi có lệnh `echo Returned`. Giải thích khi nào cần `call child.cmd` và tác dụng của `setlocal`/`endlocal`. Nếu dùng `cmd /d /c child.cmd`, quan hệ tiến trình và sự thay đổi môi trường có khác ra sao?

### Bài H — Thiết kế file vừa được chạy vừa được nạp

Đọc mẫu `say_hello` và `main` guard trong phần 8.2. Hãy xác định những dòng nào chỉ định nghĩa hàm, những dòng nào chạy khi script được thực thi độc lập. Viết một kiểm tra số lượng tham số trả mã `2`, rồi thử nạp file bằng `source` để xác minh không tự in `Hello`. Nêu lý do nên tách hẳn thư viện và entry point khi yêu cầu cao về tính rõ ràng.

### Bài I — Chọn thiết kế CI không rò rỉ trạng thái

Một job CI cần (1) tải các hàm Bash dùng chung, (2) chạy tác vụ build độc lập, (3) giữ exit code và log để quyết định dừng. Hãy đề xuất cấu trúc:

```bash
source ./trusted-build-lib.sh

if bash ./build.sh 'input file.txt'; then
  printf 'Build OK\n'
else
  status=$?
  printf 'Build failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Giải thích vì sao `trusted-build-lib.sh` phải được review và có hợp đồng không đổi môi trường ngoài dự kiến, tại sao `build.sh` nên chạy độc lập, và vì sao status của build phải được kiểm tra trước khi in “Build OK”. Nếu thêm `tee`, bạn sẽ xử lý `pipefail` hoặc `PIPESTATUS` thế nào để log thành công không che lỗi build?

**Kết quả cần đạt:** người học phân biệt được **chạy script** và **nạp script vào phiên hiện tại**, hiểu ranh giới process/scope, shebang và executable permission, biết khi nào dùng `source`, `.`, `bash`, `exec`, `&`, PowerShell dot-sourcing và CMD `call`, đồng thời quản lý môi trường, đường dẫn, tác dụng phụ và mã thoát đúng mục đích để tự động hóa an toàn, dễ kiểm tra.
