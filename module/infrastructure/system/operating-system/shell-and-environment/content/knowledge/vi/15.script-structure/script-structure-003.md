# Chạy trực tiếp và chạy qua trình thông dịch

## 1. Một file script có hai cách chạy, nhưng không phải lúc nào cũng tương đương

Giả sử bạn có file <code>hello.sh</code> chứa:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

Trên Linux hoặc macOS, hai lệnh sau đều *có thể* in cùng một dòng:

~~~bash
./hello.sh
bash ./hello.sh
~~~

Tuy nhiên, chúng khác nhau ở **ai lựa chọn trình thông dịch**, **quyền nào được kiểm tra**, **cơ chế tìm chương trình**, và đôi khi **phiên bản shell** thực sự chạy file. Nếu file không có quyền thực thi, <code>bash ./hello.sh</code> vẫn có thể chạy được khi file đọc được, nhưng <code>./hello.sh</code> thường sẽ bị từ chối.

Trong PowerShell cũng có một sự phân biệt tương tự:

~~~powershell
& './hello.ps1'
pwsh -NoProfile -File './hello.ps1'
~~~

Dòng đầu yêu cầu **phiên PowerShell hiện tại** chạy script; dòng thứ hai khởi chạy **một tiến trình PowerShell khác** để chạy file. Mã thoát, scope, profile, phiên bản và chính sách thực thi có thể khác.

Bài học thuộc chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu cơ chế khởi chạy là nền tảng để kiểm soát đường dẫn, PATH, quoting, biến môi trường, luồng vào/ra, pipeline, tiến trình và mã thoát; từ đó viết script Bash và PowerShell có thể tự động hóa an toàn, dễ kiểm tra ở terminal, CI và scheduler.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **chạy trực tiếp** bằng đường dẫn file với **gọi trình thông dịch tường minh**.
- Giải thích vai trò của **shebang** (<code>#!</code>) và quyền thực thi trên Unix.
- Dự đoán sự khác nhau giữa <code>./script.sh</code>, <code>bash script.sh</code>, <code>sh script.sh</code> và <code>source script.sh</code>.
- Hiểu <code>PATH</code>, thư mục làm việc, <code>$0</code>, <code>"$@"</code>, biến môi trường và process boundary.
- Nhận diện lỗi <code>Permission denied</code>, <code>command not found</code>, <code>bad interpreter</code> và lỗi CRLF.
- Chọn cách chạy <code>.ps1</code> trong PowerShell hiện tại, qua <code>pwsh -File</code> hoặc <code>powershell.exe -File</code>.
- Thiết kế điểm vào script và truyền mã thoát đúng cho caller/CI.

## 2. Bốn khái niệm cần phân biệt ngay từ đầu

**Script file** là file chứa mã mà một trình thông dịch hiểu được. **Trình thông dịch** như Bash hay PowerShell đọc mã đó và thi hành. **Chương trình thực thi** có thể là binary native hoặc script được hệ điều hành/host nhận diện để khởi chạy.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Script | Nội dung mã nguồn | <code>build.sh</code>, <code>build.ps1</code> |
| Interpreter | Chương trình hiểu ngôn ngữ của file | <code>bash</code>, <code>sh</code>, <code>pwsh</code> |
| Shebang | Dòng đầu chỉ trình thông dịch trên các hệ Unix phù hợp | <code>#!/usr/bin/env bash</code> |
| Execution permission | Quyền hệ điều hành cho phép chạy file theo đường dẫn | <code>chmod u+x ./build.sh</code> |
| Command lookup | Quy tắc tìm tên lệnh theo PATH và loại lệnh của shell | <code>command -v bash</code>, <code>Get-Command pwsh</code> |
| Process | Đơn vị chạy có môi trường, stdin/stdout/stderr, PID và mã thoát | Bash con, tiến trình <code>pwsh</code> mới |

Đặc biệt cần tránh ba đồng nhất sai:

1. **Tên file kết thúc bằng <code>.sh</code> không buộc hệ điều hành phải dùng Bash.** Trên Unix, phần mở rộng không quyết định interpreter; shebang hoặc cách gọi mới là yếu tố chính.
2. **Cho phép đọc file không đồng nghĩa có quyền thực thi file.** Đó là hai điều kiện độc lập trên Unix.
3. **Chạy script không đồng nghĩa “đọc và dán các dòng vào shell hiện tại”.** Chạy bằng tiến trình con khác với sourcing vào chính shell hiện tại.

## 3. Tổng quan các đường đi khi khởi chạy

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu chạy script"] --> B{"Gọi bằng kiểu nào?"}
    B -->|"./script.sh"| C["Shell yêu cầu OS thực thi file"]
    B -->|"bash script.sh"| D["Shell tìm/chạy bash"]
    B -->|"source script.sh"| E["Shell hiện tại đọc file như mã shell"]
    C --> F["OS kiểm tra quyền thực thi và nhận diện shebang"]
    F --> G["Interpreter được shebang chỉ định"]
    D --> H["Bash mở file và diễn giải nội dung"]
    G --> I["Script chạy trong tiến trình/môi trường thích hợp"]
    H --> I
    E --> J["Script tác động lên shell hiện tại"]
~~~

Sơ đồ đơn giản hóa đường đi trong Unix và Bash. **Nếu file không có shebang hợp lệ**, một số shell có thể thử thực thi lại file như shell script sau khi OS trả lỗi định dạng thực thi; đó là hành vi phụ thuộc shell và hoàn cảnh, **không nên coi là hợp đồng ổn định**.

Bảng lựa chọn nhanh:

| Cách gọi | Ai quyết định ngôn ngữ? | Cần file script có quyền <code>+x</code>? | Môi trường chạy |
| --- | --- | --- | --- |
| <code>./job.sh</code> | Shebang, định dạng file, hoặc fallback của shell tùy hệ thống | Thường **có** trên Unix | Thường là tiến trình riêng |
| <code>bash ./job.sh</code> | **Bash được chỉ định tường minh** | **Không**; cần đọc file | Bash được gọi mới |
| <code>sh ./job.sh</code> | **Chương trình <code>sh</code> cụ thể** | Không; cần đọc file | Shell <code>sh</code> được gọi mới |
| <code>source ./job.sh</code> | **Shell Bash hiện tại** | Không; cần đọc file | **Cùng shell hiện tại** |
| <code>. ./job.sh</code> | **Shell hiện tại** (với dấu chấm builtin ở ngữ cảnh phù hợp) | Không; cần đọc file | **Cùng shell hiện tại** |

Với các ví dụ PowerShell, cần đọc tiếp mục 12–15 vì Windows không dùng quy tắc thực thi shebang giống Unix.

## 4. Chạy trực tiếp trên Unix: ./script.sh

Giả sử file chứa:

~~~bash
#!/usr/bin/env bash
printf 'Hello\n'
~~~

Tại thư mục chứa file:

~~~bash
chmod u+x ./hello.sh
./hello.sh
~~~

Từng bước ở mức khái quát:

1. Shell nhận một **đường dẫn chứa dấu <code>/</code>**: <code>./hello.sh</code>. Không cần tìm tên <code>hello.sh</code> qua PATH.
2. Shell yêu cầu hệ điều hành khởi chạy file.
3. Hệ điều hành kiểm tra quyền và định dạng thực thi; khi file script có shebang hợp lệ, nó dùng trình thông dịch được chỉ định.
4. Interpreter mở script, chạy các lệnh và trả trạng thái kết thúc cho caller.

Dòng shebang <code>#!/usr/bin/env bash</code> thường dùng chương trình <code>env</code> để tìm <code>bash</code> dựa vào PATH của môi trường khởi chạy. Đó **không phải** một cam kết Bash cụ thể phiên bản nào; nếu PATH khác, interpreter được tìm thấy cũng có thể khác.

### 4.1. Vì sao dùng ./ thay vì chỉ tên file?

~~~bash
./hello.sh
hello.sh
~~~

- <code>./hello.sh</code>: chỉ rõ đường dẫn tương đối đến file ở thư mục hiện tại.
- <code>hello.sh</code>: là **tên lệnh không kèm dấu slash**. Bash thực hiện command lookup theo các quy tắc như hàm, builtin và PATH; thư mục hiện tại **không tự nằm trong PATH** theo cấu hình phổ biến.

Nếu muốn gọi theo tên từ nhiều thư mục, nên cài script vào thư mục phù hợp có trong PATH, hoặc cung cấp đường dẫn tường minh. Không nên thêm <code>.</code> vào PATH chỉ để tiện chạy file trong thư mục hiện tại: điều đó có thể khiến một file lạ cùng tên trong thư mục không tin cậy được ưu tiên chạy.

### 4.2. Dấu ./ không thay đổi thư mục làm việc

Một nhầm lẫn thường gặp:

~~~bash
./scripts/build.sh
~~~

Dòng này **không tự chuyển current working directory sang <code>scripts/</code>**. Trừ khi script chủ động đổi thư mục, đường dẫn tương đối bên trong nó được tính từ **thư mục làm việc của tiến trình lúc chạy**, không từ thư mục chứa file.

Ví dụ nếu script mở <code>./config.json</code>, nó có thể tìm file đó ở thư mục mà bạn đang đứng, không phải luôn ở cạnh <code>build.sh</code>.

## 5. Chạy qua trình thông dịch: bash script.sh

Thay vì yêu cầu hệ điều hành chạy file script trực tiếp:

~~~bash
bash ./hello.sh
~~~

Ở đây shell tìm và chạy **chương trình Bash**. Bash được gọi sẽ tự đọc <code>./hello.sh</code> làm mã nguồn, theo quyền truy cập đọc file. Dòng shebang trong nội dung được Bash xem là dòng comment (vì bắt đầu bằng <code>#</code>); nó **không quyết định lại interpreter**.

### 5.1. Không cần quyền thực thi của file script

Ví dụ trên Unix:

~~~bash
chmod u-x ./hello.sh

bash ./hello.sh
./hello.sh
~~~

Nếu file vẫn đọc được, lệnh đầu chạy qua Bash thành công. Lệnh thứ hai thường thất bại vì file thiếu quyền thực thi. Thí nghiệm này **thay đổi quyền file**; chỉ chạy trên file bài tập do bạn kiểm soát, không dùng trên file quan trọng.

Lưu ý: quyền truy cập thư mục cha, ACL, mount options như <code>noexec</code>, chính sách bảo mật hệ điều hành và quyền người dùng vẫn có thể ảnh hưởng kết quả. <code>bash script.sh</code> không phải cách vượt qua quyền đọc hay chính sách bảo mật của hệ thống.

### 5.2. Interpreter tường minh bỏ qua shebang chọn ngôn ngữ

Giả sử file <code>demo.sh</code> có:

~~~bash
#!/bin/sh
printf 'Hello\n'
~~~

- <code>./demo.sh</code> trên Unix có shebang hợp lệ sẽ gọi <code>/bin/sh</code>.
- <code>bash ./demo.sh</code> gọi Bash, dù shebang ghi <code>/bin/sh</code>.
- <code>sh ./demo.sh</code> gọi chương trình <code>sh</code> ở PATH hoặc vị trí tương ứng.

Chương trình <code>sh</code> có thể là <code>dash</code>, Bash ở chế độ tương thích hoặc shell khác tùy OS. **Không dùng cú pháp Bash-only** rồi chạy bừa bằng <code>sh</code>; ví dụ arrays, <code>[[ ... ]]</code>, <code>source</code> và <code>set -o pipefail</code> không thuộc bộ cú pháp POSIX chung được đảm bảo.

### 5.3. Chọn Bash cụ thể nếu cần tính tái lập

~~~bash
command -v bash
bash --version
~~~

Đây là cách kiểm tra Bash nào hiện được tra qua PATH. Trên hệ có nhiều bản Bash (ví dụ Bash do package manager cài và Bash có sẵn của OS), script có thể gặp khác biệt về tùy chọn hoặc syntax.

Nếu môi trường cần Bash phiên bản nhất định, hãy **xác minh phiên bản lúc chạy**, cố định interpreter ở CI hoặc đường dẫn cấu hình đã biết. Đừng suy ra khả năng hỗ trợ chỉ vì file có đuôi <code>.sh</code>.

## 6. Shebang: điểm vào của script khi chạy trực tiếp

Shebang thường là **dòng đầu tiên** của script:

~~~bash
#!/usr/bin/env bash
~~~

Cấu trúc là ký tự <code>#!</code> rồi đường dẫn trình thông dịch (có thể kèm cách truyền đối số theo quy tắc OS). Khi hệ điều hành hỗ trợ shebang, việc chạy trực tiếp sẽ khởi động interpreter được ghi ở đó.

Các dạng thường gặp:

| Shebang | Ý nghĩa thực tế | Điểm cần cân nhắc |
| --- | --- | --- |
| <code>#!/bin/bash</code> | Chọn Bash ở đường dẫn tuyệt đối này | File phải tồn tại ở đó; phiên bản phụ thuộc máy |
| <code>#!/usr/bin/env bash</code> | Chạy <code>env</code> để tìm Bash qua PATH | Linh hoạt nhưng chịu ảnh hưởng PATH |
| <code>#!/bin/sh</code> | Chọn shell tương thích <code>sh</code> tại đường dẫn đó | Chỉ dùng cú pháp hợp đồng <code>sh</code> |
| <code>#!/usr/bin/env pwsh</code> | Trên Unix, gọi PowerShell 7 qua PATH nếu có hỗ trợ | Cần <code>pwsh</code>, quyền thực thi và môi trường phù hợp |

### 6.1. Shebang phải thật sự ở đầu file

Nếu file có BOM hoặc các byte khác đứng trước <code>#!</code>, hệ điều hành có thể không nhận diện nó là shebang hợp lệ. Một số interpreter có thể xử lý BOM khi được gọi tường minh, nhưng không nên dựa vào khả năng đó để đảm bảo chạy trực tiếp.

Đối với shell script Unix, lựa chọn dễ kiểm tra thường là **UTF-8 không BOM** và newline **LF**, nếu công cụ và dự án không có yêu cầu khác.

### 6.2. Tránh đưa nguyên một chuỗi tùy chọn dài vào shebang

Các hệ Unix có quy tắc khác nhau về độ dài shebang và cách truyền phần tham số phía sau interpreter. Ví dụ:

~~~bash
#!/usr/bin/env bash -e
~~~

không nên coi là portable: nhiều hệ thống sẽ chuyển phần <code>bash -e</code> thành **một đối số** cho <code>env</code>, khiến lệnh không tìm được chương trình có tên như vậy.

GNU <code>env</code> trên một số nền tảng hỗ trợ <code>-S</code> để tách chuỗi tham số, nhưng không phải mọi môi trường đều có. Với yêu cầu di động, hãy giữ shebang đơn giản và đặt tùy chọn Bash rõ ràng **trong script**, sau khi đánh giá tác động của chúng:

~~~bash
#!/usr/bin/env bash
set -o pipefail
~~~

Đây chỉ là ví dụ thiết lập <code>pipefail</code>; các tùy chọn như <code>set -e</code> hoặc <code>set -u</code> cần hiểu ngoại lệ và hợp đồng script trước khi dùng.

### 6.3. Không dùng shebang để cấp quyền cao hơn

Dòng <code>#!/bin/bash</code> không tự cấp quyền root, không tự kích hoạt môi trường ảo và không tự chạy trong container. Quyền của process vẫn dựa vào người dùng/nhóm, quyền filesystem và các chính sách hệ điều hành.

Tránh xem file có shebang là nguồn đáng tin cậy: nội dung script có thể thực thi thao tác gây hại như bất kỳ chương trình nào. Chỉ chạy script từ nguồn được xác minh.

## 7. Lỗi CRLF: cùng nội dung nhìn thấy nhưng chạy trực tiếp thất bại

Windows thường dùng cặp byte **CRLF** cho kết thúc dòng, còn Unix thường dùng **LF**. Khi một shell script có shebang được lưu với CRLF, byte carriage return có thể bị gắn vào tên interpreter hoặc đối số shebang ở một số hệ thống.

Ví dụ khi gọi trực tiếp có thể nhận lỗi tương tự:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

Trong khi đó:

~~~bash
bash ./script.sh
~~~

có thể tạo biểu hiện lỗi khác: Bash không còn dùng shebang làm cơ chế chọn interpreter, nhưng **CR** vẫn có thể tồn tại ở cuối các dòng mã và làm sai token, tên biến hoặc lệnh. Không có cơ sở để kết luận cứ gọi Bash tường minh là “sửa” được file CRLF.

### 7.1. Kiểm tra line ending ở cấp byte

Trên Unix có <code>od</code>:

~~~bash
od -An -tx1 -N 64 ./script.sh
~~~

Tại cuối dòng shebang, nếu thấy byte <code>0d 0a</code> thì đó là CRLF; <code>0a</code> đơn lẻ là LF. Hãy chuyển đổi file bằng editor hoặc công cụ phù hợp của dự án, rồi kiểm tra lại byte.

Không cần đổi mọi file trong repository chỉ vì một script gặp lỗi; chỉ sửa đúng script bị ảnh hưởng và giữ convention của codebase. Việc chuyển đổi encoding/line ending ngoài kế hoạch có thể tạo diff lớn không cần thiết.

## 8. PATH ảnh hưởng gì đến hai cách chạy?

So sánh:

~~~bash
./scripts/job.sh
bash ./scripts/job.sh
job.sh
~~~

- Lệnh thứ nhất dùng **đường dẫn file** cụ thể; Bash không phải tìm <code>job.sh</code> trong PATH. Tuy nhiên shebang <code>/usr/bin/env bash</code> có thể **tự tra Bash qua PATH** sau đó.
- Lệnh thứ hai tra **tên interpreter <code>bash</code> qua PATH**, rồi Bash đọc đường dẫn file được cung cấp.
- Lệnh thứ ba tra **<code>job.sh</code> như tên lệnh** theo command lookup và PATH; kết quả tùy cấu hình.

Vì vậy câu “chạy bằng <code>./</code> không dùng PATH” chỉ đúng khi nói về **lookup của tên file script**. Nếu shebang dùng <code>env</code> thì PATH vẫn có thể quyết định trình thông dịch.

### 8.1. Tác động của môi trường CI và scheduler

Trong terminal tương tác, shell có thể đã tải profile, alias, function và PATH từ file cấu hình người dùng. Trong CI, cron, systemd hoặc scheduled task, môi trường thường khác:

- PATH có thể ngắn hơn, khiến <code>bash</code>, <code>pwsh</code> hoặc tool không được tìm thấy.
- Thư mục làm việc có thể là thư mục khác.
- Các biến môi trường cần thiết chưa được export.
- Quyền file, mount, người dùng thực thi hoặc shell mặc định có thể khác.

Để giảm mơ hồ, hãy **ghi rõ interpreter, phiên bản và đường dẫn** khi cần; đừng phụ thuộc vào alias tương tác. Khi chẩn đoán Bash:

~~~bash
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v bash || true
~~~

Không ghi thẳng toàn bộ biến môi trường ra log vì có thể chứa bí mật. Chỉ log những trường được phép và thật sự cần cho chẩn đoán.

### 8.2. Dùng đường dẫn có dấu cách

~~~bash
bash "./scripts/build report.sh" "project A"
"./scripts/build report.sh" "project A"
~~~

Dấu quote bảo vệ **mỗi đường dẫn và đối số** khỏi word splitting và globbing. Quote không tự cấp quyền thực thi: lệnh gọi trực tiếp vẫn cần file cho phép chạy, còn lệnh qua Bash cần file đọc được.

## 9. Tham số script: $0, $# và "$@"

Hai cách khởi chạy một Bash script đều có thể nhận **đối số vị trí**:

~~~bash
./job.sh 'a b' '' '*.log'
bash ./job.sh 'a b' '' '*.log'
~~~

Trong script:

~~~bash
#!/usr/bin/env bash

printf 'script name: <%s>\n' "$0"
printf 'argument count: %s\n' "$#"
printf 'arg: <%s>\n' "$@"
~~~

Theo cách gọi trong ví dụ, script nhận ba đối số:

~~~text
arg: <a b>
arg: <>
arg: <*.log>
~~~

Dạng <code>"$@"</code> giữ từng đối số riêng biệt, kể cả chuỗi rỗng và dấu sao literal. Không dùng <code>$@</code> không quote để chuyển tiếp dữ liệu tùy ý: word splitting và pathname expansion có thể làm đổi ranh giới argv.

### 9.1. Giá trị $0 không phải đường dẫn tuyệt đối đáng tin

<code>$0</code> thường chứa tên hoặc đường dẫn mà script được gọi dưới dạng đó, ví dụ <code>./job.sh</code>; không bảo đảm nó là đường dẫn tuyệt đối đã canonicalize. Khi chạy qua symlink, tên trong <code>$0</code> có thể là đường dẫn symlink, không phải file đích.

Nếu cần xác định thư mục chứa file source trong Bash, biến <code>BASH_SOURCE</code> hữu ích:

~~~bash
script_source="${BASH_SOURCE[0]}"
printf 'Source path: %s\n' "$script_source"
~~~

Cách biến đường dẫn đó thành thư mục tuyệt đối còn phụ thuộc symlink, cwd và phần mềm có sẵn. Đừng ngầm coi <code>dirname "$0"</code> luôn là đường dẫn thư mục của file thực.

### 9.2. Chuyển tiếp argv chính xác

~~~bash
#!/usr/bin/env bash

if bash ./worker.sh "$@"; then
    printf 'Worker succeeded\n'
else
    rc=$?
    printf 'Worker failed: exit %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Ví dụ chỉ chạy khi <code>worker.sh</code> tồn tại. Lời gọi <code>bash ./worker.sh "$@"</code> tạo một Bash con khác và chuyển tiếp nguyên ranh giới các tham số; exit status được đọc ngay trong nhánh lỗi.

### 9.3. Không đưa dữ liệu vào một chuỗi command line rồi parse lại

~~~bash
# Khong nen:
# command_line="bash ./worker.sh $user_args"
# eval "$command_line"
~~~

Bằng cách ghép chuỗi rồi dùng <code>eval</code>, dữ liệu có thể bị diễn giải lại thành cú pháp shell (injection). Hãy dùng mảng Bash cho danh sách tham số:

~~~bash
args=('a b' '' '*.log')
bash ./worker.sh "${args[@]}"
~~~

Quoting và mảng là một phần của thiết kế ranh giới argv, bất kể script con được chạy trực tiếp hay qua interpreter.

## 10. Chạy trong tiến trình con khác với source vào shell hiện tại

Đây là khác biệt về **phạm vi tác động**, không chỉ khác một ký tự trong cú pháp.

### 10.1. Bash gọi script bằng đường dẫn hoặc interpreter

Giả sử file <code>change.sh</code> chứa:

~~~bash
#!/usr/bin/env bash
value='changed'
export CHILD_FLAG='visible'
printf 'Inside script: value=%s\n' "$value"
~~~

Khi chạy:

~~~bash
value='original'
bash ./change.sh
printf 'Parent value=%s\n' "$value"
printf 'Parent CHILD_FLAG=<%s>\n' "${CHILD_FLAG-}"
~~~

Thông thường, Bash con thay đổi biến **trong môi trường của chính nó**, không cập nhật biến của shell cha. Kết quả phía cha:

~~~text
Parent value=original
Parent CHILD_FLAG=<>
~~~

Nếu <code>CHILD_FLAG</code> đã được đặt trước đó ở shell cha, kết quả sẽ cần đối chiếu với giá trị cũ; ví dụ giả định biến này chưa tồn tại.

Điều đó cũng đúng về nguyên tắc khi bạn chạy file trực tiếp với shebang: script không có quyền tự động sửa biến shell cha chỉ vì cùng tên biến.

### 10.2. Source chạy mã trong chính shell hiện tại

Trong Bash, <code>source</code> và <code>.</code> là hai cách nạp file vào shell hiện tại:

~~~bash
value='original'
source ./change.sh
printf 'Parent value=%s\n' "$value"
printf 'Parent CHILD_FLAG=%s\n' "$CHILD_FLAG"
~~~

Lúc này <code>value</code> và <code>CHILD_FLAG</code> có thể đã thay đổi trong shell hiện tại vì file được **sourced**, không chạy trong tiến trình Bash riêng.

**Cẩn trọng:** sourcing một file có thể thay đổi <code>PATH</code>, biến, function, thư mục làm việc, các tùy chọn như <code>set -e</code> và trap của shell hiện tại. Một câu lệnh <code>exit</code> bên trong file sourced có thể kết thúc shell gọi. Chỉ source file đáng tin và hiểu rõ tác động.

### 10.3. Khi nào nên source?

| Mục đích | Cách tiếp cận |
| --- | --- |
| Chạy một tác vụ độc lập, không muốn sửa môi trường phiên hiện tại | Chạy trực tiếp hoặc gọi interpreter |
| Nạp hàm tiện ích dùng chung vào Bash hiện tại | <code>source ./lib.sh</code> khi thư viện đáng tin |
| Thiết lập biến môi trường cho shell hiện tại | Source file cấu hình được kiểm soát |
| Chạy một script CI có mã thoát tường minh | Thường dùng tiến trình script riêng |
| Chuyển dữ liệu từ script con cho caller | stdout/file hoặc giao thức IPC rõ ràng, không trông chờ biến con |

Ở shell POSIX <code>sh</code>, dấu chấm <code>.</code> là cách phổ biến để source, còn <code>source</code> không được POSIX đảm bảo. Nếu bài toán yêu cầu <code>sh</code> thuần, đừng phụ thuộc builtin Bash-only.

### 10.4. Dùng subshell có chủ đích để cách ly

Bạn có thể tạo một subshell cho nhóm lệnh Bash:

~~~bash
PWD_BEFORE=$PWD

(
  cd /tmp || exit 1
  printf 'Inside subshell: %s\n' "$PWD"
)

printf 'Outside subshell: %s\n' "$PWD"
~~~

Đây là ví dụ dành cho môi trường có thư mục <code>/tmp</code>. Dấu ngoặc đơn <code>( ... )</code> tạo ngữ cảnh subshell, nên thay đổi thư mục không truyền ngược ra shell cha.

Đừng nhầm dấu ngoặc nhóm này với dấu ngoặc nhọn <code>{ ...; }</code>: một nhóm lệnh trong braces thường chạy trong chính môi trường shell hiện tại trừ khi đặt trong một ngữ cảnh khác khiến nó tách tiến trình.

## 11. Biến môi trường, stdin/stdout/stderr và mã thoát xuyên qua ranh giới tiến trình

### 11.1. Chỉ những biến export phù hợp mới được kế thừa

~~~bash
private_value='not exported'
export PUBLIC_VALUE='exported'

bash -c '
  printf "PRIVATE=<%s>\n" "${private_value-}"
  printf "PUBLIC=<%s>\n" "$PUBLIC_VALUE"
'
~~~

Trên ví dụ này, Bash con thường không nhìn thấy <code>private_value</code> dưới dạng environment variable, trong khi có thể thấy <code>PUBLIC_VALUE</code>. Trong script thực tế, các biến có thể còn được tạo bởi startup files, option đặc biệt hoặc chính script; nên kiểm tra đúng ngữ cảnh.

Không ghi toàn bộ environment vào log vì biến môi trường có thể chứa thông tin nhạy cảm như token và mật khẩu.

### 11.2. Các luồng tiêu chuẩn vẫn có thể được nối/chuyển hướng

Dù chạy script trực tiếp hay qua Bash:

~~~bash
./job.sh > ./result.log 2> ./error.log
bash ./job.sh > ./result.log 2> ./error.log
~~~

Shell thiết lập chuyển hướng **stdout** và **stderr** cho lệnh được gọi. File script không tự thay đổi ý nghĩa <code>></code> và <code>2></code>. Các file bị ghi đè; chỉ chạy trên đường dẫn thử nghiệm.

Nếu một script phát sinh dữ liệu trên stdout và thông báo chẩn đoán trên stderr, hãy giữ hai kênh tách biệt khi chuyển dữ liệu vào pipeline:

~~~bash
bash ./job.sh | grep -F 'READY'
~~~

Chỉ stdout của <code>job.sh</code> được nối tới <code>grep</code> trong Bash thông thường. Điều đó cũng đúng về nguyên tắc khi thay <code>bash ./job.sh</code> bằng <code>./job.sh</code> mà script được chạy thành công.

### 11.3. Exit status phải được truyền có chủ đích

Trong Bash script:

~~~bash
#!/usr/bin/env bash

if [[ $# -ne 1 ]]; then
  printf 'Usage: %s NAME\n' "$0" >&2
  exit 2
fi

printf 'Hello, %s\n' "$1"
exit 0
~~~

Sau khi gọi:

~~~bash
bash ./greet.sh 'Lan Anh'
rc=$?
printf 'Exit status=%s\n' "$rc"
~~~

Thông thường <code>$?</code> nhận trạng thái của lệnh Bash vừa chạy. Hãy **lưu ngay** trước khi gọi thêm lệnh khác, vì <code>$?</code> bị cập nhật sau mỗi lệnh/pipeline.

Khi script không có <code>exit N</code> tường minh, trạng thái kết thúc thông thường là trạng thái của lệnh thích hợp cuối cùng đã thực thi. Điều này dễ gây lỗi nếu script làm một thao tác thất bại rồi in thông báo thành công bằng <code>printf</code>: trạng thái tổng có thể thành 0.

### 11.4. 126 và 127 chỉ là dấu hiệu khởi đầu

Trong các shell Unix phổ biến:

| Trạng thái | Khả năng thường gặp |
| --- | --- |
| <code>0</code> | Lệnh thành công theo hợp đồng |
| <code>126</code> | Tên lệnh được tìm thấy nhưng **không thể thực thi** |
| <code>127</code> | Không tìm thấy lệnh hoặc không thể tìm thành phần cần thiết cho exec |
| <code>128 + tín hiệu</code> | Shell có thể biểu diễn một tiến trình bị tín hiệu kết thúc |

Ví dụ:

~~~bash
./not-executable.sh
rc=$?
printf 'status=%s\n' "$rc"
~~~

Nếu file tồn tại nhưng thiếu quyền thực thi, Bash thường trả 126; tuy nhiên nguyên nhân chính xác còn phụ thuộc quyền thư mục, filesystem, interpreter trong shebang và môi trường.

**Đừng định nghĩa 126/127 là toàn bộ bộ mã lỗi của mọi script.** Một script có thể chủ động <code>exit 126</code>, hoặc Bash có thể trả mã tương tự khi interpreter của shebang không tồn tại. Hãy đọc cả chẩn đoán stderr và kiểm tra quyền/đường dẫn.

## 12. PowerShell: .ps1 được chạy trong phiên hiện tại như thế nào?

PowerShell có cơ chế thực thi script khác Bash trên Unix. Trên Windows, file <code>.ps1</code> thường được **PowerShell** nhận diện như script khi gọi trong phiên PowerShell, chứ không phải dựa vào shebang của kernel giống Unix.

Ví dụ file <code>hello.ps1</code>:

~~~powershell
param(
    [string]$Name = 'World'
)

Write-Output "Hello, $Name"
~~~

Chạy từ thư mục chứa file:

~~~powershell
./hello.ps1 -Name 'Lan Anh'
~~~

Trên Windows, bạn thường thấy đường dẫn theo quy ước:

~~~powershell
.\hello.ps1 -Name 'Lan Anh'
~~~

Hai ví dụ dùng đường dẫn tương đối, và trong PowerShell hợp lệ có thể gọi script qua ngữ nghĩa PowerShell. Tuy nhiên **execution policy trên Windows** hoặc chính sách tổ chức có thể từ chối chạy file; xem mục 15.

### 12.1. Call operator & để chạy đường dẫn trong biến

~~~powershell
$scriptPath = './hello.ps1'
& $scriptPath -Name 'Lan Anh'
~~~

<code>&amp;</code> gọi một lệnh/script được cung cấp dưới dạng giá trị. Dùng cách này khi đường dẫn được lưu trong biến hoặc chứa dấu cách:

~~~powershell
$scriptPath = './scripts/report generator.ps1'
& $scriptPath -Name 'Project A'
~~~

Đường dẫn chỉ minh họa; file phải tồn tại. **Không** tự đưa dấu nháy vào nội dung biến đường dẫn để “sửa khoảng trắng”, và không dùng <code>Invoke-Expression</code> để diễn giải lại một chuỗi ghép lệnh.

Một biểu thức chuỗi đơn thuần:

~~~powershell
'./hello.ps1'
~~~

chỉ tạo một **giá trị chuỗi**, không tự gọi script. Tương tự, một biến chuỗi chứa cả executable và tham số không tự được call operator tách thành nhiều đối số.

### 12.2. Phạm vi biến khi gọi .ps1 trực tiếp

Thông thường, PowerShell thực thi file script trong **script scope** tương ứng trong cùng tiến trình PowerShell. Biến thông thường tạo bên trong script không tự trở thành biến của caller, dù có thể có tác động ngoài scope thông qua cơ chế session/environment hoặc các API khác.

Để đưa dữ liệu trở lại caller, hãy cho script **xuất đối tượng**:

~~~powershell
# Noi dung file ./get-result.ps1
[pscustomobject]@{
    Status = 'OK'
    Count  = 3
}
~~~

Caller:

~~~powershell
$result = & './get-result.ps1'
Write-Output $result.Status
Write-Output $result.Count
~~~

Đây là một lợi thế của PowerShell: script có thể trả **đối tượng** qua success stream cho caller trong cùng host, không bắt buộc serialize thành một dòng text rồi phân tích lại.

Cách nhận object này **khác** việc gọi <code>pwsh -File</code> ở tiến trình mới; khi đi qua ranh giới native process, dữ liệu phải được chuyển thành các luồng có định dạng phù hợp.

### 12.3. Dot-sourcing PowerShell

Trong PowerShell, cú pháp dấu chấm rồi dấu cách:

~~~powershell
. './helpers.ps1'
~~~

là **dot-source**: nội dung file chạy trong scope hiện tại, thường dùng để nạp function hoặc biến cấu hình vào caller. Dấu cách giữa <code>.</code> và đường dẫn là thành phần cú pháp, không phải một cách viết đường dẫn <code>.\</code> của Windows.

So sánh:

| Cách viết | Ý nghĩa |
| --- | --- |
| <code>.\hello.ps1</code> | Gọi script theo đường dẫn trong PowerShell |
| <code>&amp; './hello.ps1'</code> | Gọi script bằng call operator |
| <code>. './hello.ps1'</code> | Dot-source file vào scope hiện tại |
| <code>pwsh -File './hello.ps1'</code> | Khởi động PowerShell khác để chạy script |

Dot-sourcing có thể thay đổi function, biến và trạng thái của caller. **Không dot-source file không tin cậy**. Nếu file chứa thao tác kết thúc shell hoặc thay đổi biến/global state, hậu quả có thể không giống khi chạy file như script độc lập.

## 13. PowerShell gọi interpreter mới: pwsh -File

Trong PowerShell 7:

~~~powershell
pwsh -NoProfile -File './hello.ps1' -Name 'Lan Anh'
$exitCode = $LASTEXITCODE
Write-Output "Child exit code: $exitCode"
~~~

Lệnh <code>pwsh</code> là chương trình PowerShell được khởi chạy **như một native process** từ phiên hiện tại. Nó đọc file <code>hello.ps1</code> trong tiến trình mới.

Các điểm khác với <code>&amp; './hello.ps1'</code>:

- **Phiên bản:** tiến trình con có thể chạy bản <code>pwsh</code> khác với phiên cha; kiểm tra thực tế.
- **Process boundary:** biến/function trong script con không tự xuất hiện ở session cha.
- **Kết quả:** stdout/stderr qua tiến trình, không phải object .NET sống nguyên vẹn như pipeline cmdlet cùng host.
- **Exit code:** caller dùng <code>$LASTEXITCODE</code> để lấy mã từ tiến trình native <code>pwsh</code>.
- **Profile:** <code>-NoProfile</code> chủ động không tải profile, giúp giảm phụ thuộc vào môi trường người dùng.
- **Thư mục làm việc:** tiến trình con thường kế thừa cwd, **không tự cd tới thư mục chứa script**.

Nếu file <code>hello.ps1</code> chỉ in thông điệp, cả hai cách có thể trông giống nhau. Khác biệt xuất hiện khi dùng scope, phiên bản, kết quả kiểu dữ liệu, profile, exit code hoặc biến môi trường.

### 13.1. Windows PowerShell 5.1 dùng chương trình nào?

Windows PowerShell 5.1 thường khởi chạy bằng:

~~~powershell
powershell.exe -NoProfile -File './hello.ps1' -Name 'Lan Anh'
$exitCode = $LASTEXITCODE
~~~

PowerShell 7 trở lên dùng <code>pwsh</code> (trên Windows là <code>pwsh.exe</code>). Hai tên **không mặc định trỏ đến cùng runtime**; cùng một file <code>.ps1</code> có thể phụ thuộc module/cmdlet hoặc cú pháp chỉ có ở một phiên bản.

Để biết shell hiện tại:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command powershell.exe -ErrorAction SilentlyContinue
~~~

Với script đa nền tảng, nên xác định rõ môi trường mục tiêu (Windows PowerShell 5.1 hay PowerShell 7.x) và thử trên các máy mục tiêu.

### 13.2. -File và -Command không tương đương

~~~powershell
pwsh -NoProfile -File './hello.ps1' -Name 'Lan Anh'
~~~

<code>-File</code> nhận đường dẫn file script và các tham số truyền cho nó theo giao diện khởi chạy của PowerShell.

~~~powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child"'
~~~

<code>-Command</code> yêu cầu shell con **parse một đoạn mã PowerShell**. Khi bạn ghép dữ liệu ngoài vào chuỗi mã rồi đưa qua <code>-Command</code>, một lớp phân tích cú pháp nữa xuất hiện, khiến quoting phức tạp và tăng nguy cơ injection.

Khi đã có file script với tham số rõ ràng, ưu tiên <code>-File</code> để giảm việc xây dựng mã động. Nếu cần truyền object phức tạp xuyên process, dùng JSON/CSV hoặc giao thức dữ liệu đã thỏa thuận, không giả định mọi object PowerShell sống nguyên qua native invocation.

### 13.3. Mã thoát từ PowerShell con phải rõ ràng

Bên trong một script dùng cho CI, có thể đặt:

~~~powershell
param([string]$Mode = 'ok')

if ($Mode -eq 'fail') {
    [Console]::Error.WriteLine('Requested failure')
    exit 7
}

Write-Output 'Completed'
exit 0
~~~

Khi gọi qua <code>pwsh -File</code> hoặc <code>powershell.exe -File</code> trong tiến trình con, các mã <code>exit 7</code> và <code>exit 0</code> cho caller một giao diện trạng thái rõ ràng. Không suy ra rằng một native tool con trả mã khác 0 sẽ tự động trở thành mã thoát của script PowerShell bao ngoài nếu bạn không kiểm tra và truyền lại trạng thái đó.

Bên ngoài:

~~~powershell
pwsh -NoProfile -File './job.ps1' -Mode fail
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Child PowerShell failed: exit code $rc"
}
~~~

Ví dụ yêu cầu file <code>job.ps1</code> đã được tạo đúng nội dung. Với một script được gọi trực tiếp **trong cùng host**, câu lệnh <code>exit</code> và ảnh hưởng lên phiên gọi có thể khác; đừng trộn lẫn hai mô hình khi viết wrapper tái sử dụng.

## 14. Script PowerShell chạy trực tiếp trên Linux/macOS

Với PowerShell 7 được cài trên một hệ Unix có hỗ trợ shebang, một file <code>hello.ps1</code> có thể bắt đầu:

~~~powershell
#!/usr/bin/env pwsh
param([string]$Name = 'World')

Write-Output "Hello, $Name"
~~~

Sau khi có quyền thực thi:

~~~bash
chmod u+x ./hello.ps1
./hello.ps1 'Lan Anh'
~~~

Trên hệ Unix phù hợp, shebang yêu cầu hệ điều hành chạy <code>env</code> để tìm <code>pwsh</code> trong PATH. Chương trình <code>pwsh</code> đọc file PowerShell và thực thi nội dung.

Bạn cũng có thể gọi interpreter tường minh:

~~~bash
pwsh -NoProfile -File ./hello.ps1 'Lan Anh'
~~~

Trong cách gọi này, PowerShell xử lý file, **không cần kernel đọc shebang của file để chọn interpreter**, và quyền thực thi của file script không phải điều kiện giống <code>./hello.ps1</code> (file vẫn phải đọc được).

**Chú ý khác biệt platform:** Trên Windows, <code>.\hello.ps1</code> trong PowerShell là lệnh của **PowerShell host** và thường còn chịu execution policy; không thể áp dụng máy móc quy tắc Unix về shebang, <code>chmod</code> và <code>execve</code> cho Windows.

## 15. Execution policy của PowerShell không phải quyền +x của Unix

Trên Windows, PowerShell có thể áp dụng **execution policy** khi chạy file <code>.ps1</code>. Đây là một cơ chế an toàn vận hành, định hướng kiểm soát cách script được tải và thực thi; nó **không phải security boundary hoàn chỉnh** và không thay thế quyền file, nguồn tin cậy hoặc chính sách tổ chức.

Kiểm tra chính sách đang áp dụng:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Các policy phổ biến có thể gồm <code>Restricted</code>, <code>RemoteSigned</code>, <code>AllSigned</code> và <code>Unrestricted</code>, tùy phiên bản/nền tảng. Một file được tải về có thể mang thông tin nguồn gốc như Mark of the Web, ảnh hưởng cách chính sách áp dụng.

**Không nên mặc định khắc phục lỗi bằng cách vô hiệu hóa execution policy.** Nếu môi trường doanh nghiệp có Group Policy, việc thay đổi ở scope người dùng hoặc tiến trình có thể không được phép hoặc không có hiệu lực. Hãy xác minh nguồn file, chữ ký, vùng nguồn gốc và quy định của hệ thống; yêu cầu quản trị viên hỗ trợ nếu cần.

Trên Linux/macOS, execution policy của PowerShell thường không được thực thi theo cách giống Windows; quyền Unix và cách gọi interpreter/shebang mới là phần liên quan trực tiếp tới khả năng chạy file. Đừng coi <code>Get-ExecutionPolicy</code> như một cách thay thế cho kiểm tra quyền filesystem trên Unix.

### 15.1. Trình thông dịch có được gọi tường minh thì luôn bỏ qua policy không?

**Không.** Với <code>pwsh -File</code> hoặc <code>powershell.exe -File</code> trên Windows, bạn vẫn đang yêu cầu PowerShell nạp/chạy file script. Không nên cho rằng chỉ cần chọn trình thông dịch tường minh là policy tổ chức hoặc cơ chế kiểm soát đã được bỏ qua.

Lỗi execution policy phải được chẩn đoán đúng với policy đang có và nguồn gốc của file. Hợp đồng triển khai nên ghi rõ file được ký/phê duyệt thế nào, thay vì thêm những tùy chọn bypass tùy tiện vào mọi lệnh.

## 16. Đối chiếu Bash và PowerShell theo từng mục tiêu

| Mục tiêu | Bash trên Unix | PowerShell |
| --- | --- | --- |
| Chạy file bằng đường dẫn | <code>./job.sh</code>, cần thực thi trực tiếp được | <code>.\job.ps1</code> hoặc <code>&amp; './job.ps1'</code> trong PowerShell |
| Chọn interpreter tường minh | <code>bash ./job.sh</code> | <code>pwsh -File ./job.ps1</code> hoặc <code>powershell.exe -File ...</code> |
| Chạy trong shell hiện tại và cho phép ảnh hưởng scope | <code>source ./job.sh</code> hoặc <code>. ./job.sh</code> | <code>. './job.ps1'</code> |
| Chạy script trong phạm vi riêng của host hiện tại | Thường gọi tiến trình Bash mới | <code>&amp; './job.ps1'</code> tạo script scope trong host hiện tại |
| Chọn interpreter khi chạy trực tiếp Unix | Shebang + quyền thực thi | Shebang <code>pwsh</code> + quyền thực thi trên Unix |
| Xác minh shell đang chạy | <code>bash --version</code>, <code>command -v bash</code> | <code>$PSVersionTable</code>, <code>Get-Command pwsh</code> |
| Mã thoát của tiến trình ngoài | <code>$?</code> ngay sau lệnh | <code>$LASTEXITCODE</code> ngay sau native process |
| Dữ liệu từ script tới caller | Byte stdout hoặc file; biến con không tự quay lại cha | Trong host hiện tại có thể trả object; qua process boundary cần định dạng stream |
| Đường dẫn tên lệnh | PATH, hoặc <code>./</code> để gọi file tại cwd | Command discovery, đường dẫn script, call operator |
| Chính sách/chế độ thực thi | Unix permissions, interpreter, mount/OS policy | Execution policy trên Windows; filesystem/host policy trên từng nền tảng |

**Chú ý:** các hàng mô tả mô hình thường gặp, không khẳng định mọi interpreter/script host trên mọi nền tảng đều giống nhau. Khi có wrapper, file association, profile hoặc scheduler, hãy xác định đúng **lớp đang khởi chạy file**.

## 17. Ví dụ hoàn chỉnh: một tác vụ nhỏ có hai cách chạy

### 17.1. Bash: greet.sh

Tạo file <code>greet.sh</code> với nội dung:

~~~bash
#!/usr/bin/env bash

# Hop dong: can dung mot doi so ten.
if [[ $# -ne 1 ]]; then
    printf 'Usage: %s NAME\n' "$0" >&2
    exit 2
fi

name=$1
printf 'Hello, %s\n' "$name"
exit 0
~~~

Cách 1: chạy trực tiếp (trên Unix):

~~~bash
chmod u+x ./greet.sh
./greet.sh 'Lan Anh'
~~~

Cách 2: chạy qua interpreter:

~~~bash
bash ./greet.sh 'Lan Anh'
~~~

Kết quả mong muốn trong cả hai trường hợp:

~~~text
Hello, Lan Anh
~~~

Kiểm tra trường hợp thiếu tham số:

~~~bash
if bash ./greet.sh; then
    printf 'Unexpected success\n'
else
    rc=$?
    printf 'Expected failure: %s\n' "$rc"
fi
~~~

Kết quả thường là mã **2** và một thông báo Usage trên stderr. Việc in thông báo vào stderr **không tự tạo mã lỗi**: script chủ động gọi <code>exit 2</code> để báo sai cách dùng.

### 17.2. PowerShell: greet.ps1

Tạo file <code>greet.ps1</code>:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name
)

Write-Output "Hello, $Name"
~~~

Cách 1: chạy trong host PowerShell hiện tại:

~~~powershell
& './greet.ps1' -Name 'Lan Anh'
~~~

Cách 2: khởi chạy một host PowerShell 7 mới:

~~~powershell
pwsh -NoProfile -File './greet.ps1' -Name 'Lan Anh'
$rc = $LASTEXITCODE
Write-Output "Child exit code: $rc"
~~~

Kết quả hiển thị mục tiêu là <code>Hello, Lan Anh</code>. Khác biệt nằm ở scope và ranh giới process, chứ không nhất thiết ở thông báo của script đơn giản này.

**Không mặc định hai cách giống nhau về error propagation.** Nếu muốn một script PowerShell chạy trong tiến trình con có mã trạng thái nghiệp vụ tường minh, hãy thiết kế <code>exit</code> hoặc wrapper kiểm tra lỗi thích hợp, rồi thử trên đúng phiên bản.

## 18. Xử lý lỗi phổ biến khi script không chạy

| Triệu chứng | Nguyên nhân đáng kiểm tra | Bước chẩn đoán |
| --- | --- | --- |
| <code>Permission denied</code> khi <code>./file.sh</code> | Thiếu execute bit, ACL, mount <code>noexec</code>, quyền thư mục | Kiểm tra quyền file/thư mục và mount; thử chạy bằng Bash nếu file được phép đọc |
| <code>command not found</code> khi chỉ gõ <code>file.sh</code> | Cwd không nằm trong PATH | Dùng <code>./file.sh</code> nếu file ở cwd hoặc cài đúng PATH |
| <code>bad interpreter</code> | Interpreter trong shebang không tồn tại hoặc sai đường dẫn | Kiểm tra dòng đầu, interpreter path, PATH nếu dùng env |
| <code>env: bash\r</code> | CRLF trong shebang Unix | Kiểm tra byte và chuyển script sang LF |
| <code>syntax error</code> khi gọi <code>sh file.sh</code> | File dùng Bash-only syntax | Dùng interpreter đúng với mã hoặc viết lại theo POSIX sh |
| <code>./file.sh</code> và <code>bash file.sh</code> khác hành vi | Khác interpreter, quyền, fallback hoặc môi trường | So sánh shebang, Bash version, PATH, stderr và exit status |
| Không tìm thấy input bằng đường dẫn tương đối | Cwd khác thư mục script | In cwd, thiết kế đường dẫn theo base có kiểm soát |
| Biến sau script không đổi | Script chạy ở tiến trình/scope riêng | Dùng output/IPC hoặc source khi thật sự cần sửa shell |
| PowerShell báo script bị chặn | Execution policy/nguồn file/chính sách tổ chức | <code>Get-ExecutionPolicy -List</code>, xác minh nguồn và quyền |
| <code>pwsh</code> không được nhận diện | Chưa cài hoặc không trên PATH | <code>Get-Command pwsh</code>, dùng đường dẫn đã biết hoặc cài đúng runtime |
| Script chạy đúng ở terminal nhưng sai trong CI | PATH, profile, cwd, quyền, version hoặc biến môi trường khác | Ghi thông tin môi trường không nhạy cảm và so sánh |
| Script báo thành công nhưng job trước đó lỗi | Exit code bị ghi đè bởi lệnh log hoặc che trong pipeline | Lưu status ngay, cân nhắc <code>pipefail</code> và kiểm tra từng chặng |

### 18.1. Phương pháp kiểm tra từng lớp

1. **Xác định câu lệnh thực tế:** chạy trực tiếp, interpreter tường minh hay sourcing?
2. **Xác định đường dẫn file:** tuyệt đối/tương đối, cwd và quyền truy cập.
3. **Đọc shebang nếu trên Unix:** interpreter có tồn tại, dòng đầu có LF và không có BOM cản trở nhận diện?
4. **Xác định runtime/phiên bản:** Bash, sh, PowerShell 5.1 hay pwsh 7.x?
5. **Kiểm tra PATH và environment:** chỉ các biến cần thiết, tránh làm lộ secrets.
6. **Kiểm tra argv:** đường dẫn có dấu cách, số tham số, chuỗi rỗng và quoting.
7. **Tách stdout và stderr:** đừng dựa vào chữ trên màn hình để đoán mã thoát.
8. **Đọc exit code ngay:** trong Bash là <code>$?</code>; với PowerShell native là <code>$LASTEXITCODE</code>.
9. **Thử một ca tối thiểu:** file nhỏ chỉ in interpreter, cwd và vài giá trị được phép.
10. **Sửa đúng lớp gây lỗi:** quyền file, shebang, PATH, script source hay logic xử lý mã thoát.

## 19. Bài tập thực hành có đáp án định hướng

### Bài 1. Dự đoán quyền thực thi trên Unix

Một file <code>sample.sh</code> đọc được nhưng **không có execute bit**, có shebang <code>#!/usr/bin/env bash</code>. Hai lệnh:

~~~bash
./sample.sh
bash ./sample.sh
~~~

**Câu hỏi:** lệnh nào thường bị từ chối, lệnh nào có thể chạy?

**Đáp án:** chạy trực tiếp thường bị từ chối vì không có quyền thực thi; Bash mở file để đọc có thể chạy được nếu có quyền đọc và môi trường cho phép.

### Bài 2. Xác định interpreter thực tế

File <code>job.sh</code> có shebang <code>#!/bin/sh</code> nhưng bên trong dùng <code>[[ ... ]]</code> và array Bash.

**Câu hỏi:** điều gì có thể xảy ra với <code>./job.sh</code>, <code>bash ./job.sh</code> và <code>sh ./job.sh</code>?

**Đáp án:** direct sẽ chọn <code>/bin/sh</code> theo shebang; <code>bash</code> tường minh sẽ dùng Bash; <code>sh</code> tường minh dùng shell <code>sh</code>. Nếu <code>sh</code> không hỗ trợ cú pháp Bash-only, script sẽ lỗi. Không dùng hậu tố file để suy luận interpreter.

### Bài 3. Trình bày phạm vi biến

Giả sử <code>set-value.sh</code> chỉ chứa:

~~~bash
value=updated
~~~

Chạy:

~~~bash
value=original
bash ./set-value.sh
printf '%s\n' "$value"
~~~

**Câu hỏi:** kết quả thường là gì? Nếu thay <code>bash ./set-value.sh</code> bằng <code>source ./set-value.sh</code> thì sao?

**Đáp án:** Bash con không thay đổi biến shell cha nên thường in <code>original</code>; khi source, file chạy trong shell hiện tại nên thường in <code>updated</code>.

### Bài 4. Giữ đối số rỗng và có dấu cách

Trong Bash:

~~~bash
bash ./greet.sh 'Lan Anh' '' '*.txt'
~~~

**Câu hỏi:** script nhận bao nhiêu đối số? Bên trong script nên dùng cú pháp nào để chuyển tiếp tất cả không làm đổi ranh giới?

**Đáp án:** ba đối số, trong đó có một chuỗi rỗng và một chuỗi chứa ký tự sao literal; dùng <code>"$@"</code>.

### Bài 5. Nhận diện lỗi CRLF

Một script trên Unix trả:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

**Câu hỏi:** vì sao thông báo có ký tự <code>\r</code>? Thay <code>./script.sh</code> bằng <code>bash ./script.sh</code> có giải quyết tận gốc không?

**Đáp án:** rất có thể shebang kết thúc bằng CRLF nên <code>env</code> nhận tên <code>bash</code> kèm carriage return. Cần sửa byte line ending; Bash tường minh có thể bỏ qua bước chọn interpreter qua shebang nhưng các CR khác vẫn có thể gây lỗi.

### Bài 6. PowerShell current host và tiến trình con

~~~powershell
& './greet.ps1' -Name 'Lan Anh'
pwsh -NoProfile -File './greet.ps1' -Name 'Lan Anh'
~~~

**Câu hỏi:** lời gọi nào tạo host PowerShell mới? Nếu script tạo một object trên success stream, hai cách gọi có khác nhau ở ranh giới dữ liệu không?

**Đáp án:** <code>pwsh -File</code> tạo tiến trình mới; <code>&amp;</code> chạy file trong host hiện tại theo scope script. Trong cùng host, PowerShell có thể truyền object; qua tiến trình native mới cần xử lý output dạng stream/serialization.

### Bài 7. Đường dẫn có dấu cách

Giả sử đường dẫn script PowerShell là <code>./my scripts/report.ps1</code>.

~~~powershell
$script = './my scripts/report.ps1'
& $script -Name 'Project A'
~~~

**Câu hỏi:** vì sao dùng call operator tốt hơn ghép đường dẫn và tham số vào một chuỗi rồi gọi <code>Invoke-Expression</code>?

**Đáp án:** đường dẫn và <code>-Name</code>/<code>Project A</code> được giữ thành các phần dữ liệu rõ ràng; việc ghép rồi parse lại mã có thể làm sai quoting và tạo nguy cơ injection.

### Bài 8. Trả mã lỗi cho CI

Viết một Bash script nhận đúng một tham số và trả mã 2 khi thiếu; đồng thời viết một script PowerShell chạy qua <code>pwsh -File</code> chủ động trả mã 7 trong trường hợp lỗi nghiệp vụ.

**Tiêu chí:**

- Stderr chứa thông báo hướng dẫn hữu ích.
- Exit status khớp hợp đồng, không phụ thuộc vào việc có ghi stderr hay không.
- Caller đọc status ngay sau lời gọi.
- Không nối input người dùng thành mã shell.
- Kiểm tra cả trường hợp có đường dẫn/giá trị chứa dấu cách.

### Bài 9. Lựa chọn cách chạy theo mục tiêu

Chọn phương án phù hợp cho từng yêu cầu:

| Yêu cầu | Lựa chọn hợp lý |
| --- | --- |
| Chạy một Bash script ở CI mà không yêu cầu execute bit của file | <code>bash ./job.sh</code> |
| Dùng shebang của script Unix để chọn interpreter | <code>./job.sh</code> sau khi có execute permission |
| Nạp function Bash vào shell tương tác đang dùng | <code>source ./helpers.sh</code> |
| Chạy PowerShell script trong host hiện tại, nhận object output | <code>&amp; './job.ps1'</code> |
| Chạy job PowerShell 7 trong process riêng và lấy exit code | <code>pwsh -NoProfile -File './job.ps1'</code> |

## 20. Checklist trước khi phát hành script

1. **Script viết cho ngôn ngữ nào?** Bash, POSIX sh hay PowerShell; không chọn interpreter dựa trên đuôi file.
2. **Cách chạy được tài liệu hóa chưa?** Direct, interpreter tường minh hay sourcing; mỗi cách có hợp đồng riêng.
3. **Shebang có đúng và ở dòng đầu không?** Trên Unix, kiểm tra đường dẫn và encoding/line ending.
4. **Quyền file đúng chưa?** Direct Unix cần execute permission; interpreter cần đọc được file.
5. **PATH có được kiểm soát?** Với <code>env</code> shebang hoặc tên lệnh không slash, PATH ảnh hưởng lựa chọn chương trình.
6. **Working directory có được xác định?** Script không tự chạy ở thư mục chứa nó.
7. **Tham số có được quote và chuyển tiếp đúng?** Dùng <code>"$@"</code>, mảng hoặc splatting phù hợp.
8. **Có trông chờ thay đổi biến shell cha không?** Tiến trình con không tự cập nhật biến cha; source có tác động rộng và cần tin cậy.
9. **Mã thoát có được thiết kế rõ?** Caller cần thấy đúng trạng thái cho các trường hợp thành công/thất bại.
10. **Có phân biệt stdout, stderr không?** Log chẩn đoán không nên tự trộn vào output máy cần xử lý.
11. **Có xét phiên bản và nền tảng?** Bash trên Unix, Windows PowerShell 5.1, PowerShell 7.x, Unix shebang pwsh.
12. **Có tôn trọng chính sách bảo mật?** Không tự tắt execution policy, tránh tải/chạy file không xác minh và không dùng <code>eval</code>/<code>Invoke-Expression</code> với dữ liệu ngoài.
13. **Đã thử trong môi trường thực?** CI/scheduler có thể khác terminal về PATH, cwd, quyền và profile.
14. **Đã thử ca biên?** Tên script có dấu cách, file không +x, CRLF, interpreter không tìm thấy, argv rỗng và lỗi ở bước đầu của pipeline.

---

**Ghi nhớ:** **Chạy trực tiếp** một script Unix bằng <code>./script.sh</code> thường yêu cầu file có quyền thực thi và dựa vào shebang/hệ điều hành để chọn trình thông dịch. **Chạy qua interpreter tường minh** như <code>bash ./script.sh</code> yêu cầu interpreter mở file để đọc, thường không cần execute bit của chính script và không bị shebang của file chọn lại shell. **Sourcing** là mô hình thứ ba: mã chạy trong shell hiện tại và có thể thay đổi trạng thái phiên gọi. Trong PowerShell, cần phân biệt **<code>&amp; './job.ps1'</code>** chạy trong host hiện tại với **<code>pwsh -File './job.ps1'</code>** chạy ở tiến trình riêng, và với **dot-sourcing** vào scope hiện tại. Hãy xác định đúng interpreter, quyền, PATH, cwd, argv và exit code trước khi đưa script vào automation.
