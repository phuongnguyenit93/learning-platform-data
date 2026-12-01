# Chẩn đoán các lỗi container thường gặp

## Lỗi entrypoint do shebang, quyền thực thi hoặc ký tự xuống dòng CRLF

Một container có thể được tạo thành công nhưng thoát ngay khi khởi động vì Docker không thực thi được script entrypoint. Những nguyên nhân thường gặp gồm shebang chỉ tới interpreter không tồn tại, file không có quyền thực thi, thư mục trên đường dẫn không cho phép truy cập, filesystem được mount với tùy chọn noexec, hoặc script được lưu bằng kiểu xuống dòng CRLF của Windows. Các lỗi thường xuất hiện dưới dạng **exec format error**, **permission denied**, **no such file or directory**, **bad interpreter** hoặc thông báo có ký tự **^M**.

Thông báo lỗi đôi khi gây hiểu nhầm. File /app/entrypoint.sh có thể tồn tại nhưng kernel vẫn trả no such file or directory vì interpreter trong shebang, chẳng hạn /bin/bash, không có trong image. Tương tự, script có vẻ executable trên máy phát triển nhưng bị mất bit execute trong build context hoặc image. Cách chẩn đoán hiệu quả là kiểm tra nội dung byte đầu file, interpreter path, line ending, mode/owner, quyền thư mục cha, mount option và cấu hình ENTRYPOINT/CMD thực tế.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Lỗi entrypoint là ví dụ trực tiếp về cách image filesystem, quyền Linux và runtime phối hợp khi tạo tiến trình đầu tiên của container.

### 1. Entry point được thực thi như thế nào?

Khi Docker khởi động container, runtime tạo process từ cấu hình image và các tùy chọn lúc chạy. Image có thể khai báo ENTRYPOINT và CMD; hai trường này kết hợp thành executable cùng argument cho process chính của container.

~~~dockerfile
FROM alpine:3.20
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["serve"]
~~~

Runtime yêu cầu kernel thực thi file /usr/local/bin/entrypoint.sh với argument serve. Nếu file là script văn bản, kernel đọc dòng đầu bắt đầu bằng #! để tìm interpreter:

~~~sh
#!/bin/sh
echo "Starting application"
exec /app/server "$@"
~~~

Trong ví dụ, interpreter là /bin/sh. Kernel khởi chạy interpreter và truyền script cùng argument theo quy tắc shebang. Nếu interpreter không tồn tại, không executable hoặc không thể truy cập, việc tạo process thất bại trước khi phần thân script chạy.

Với ENTRYPOINT dạng exec, Docker yêu cầu thực thi file trực tiếp; script cần shebang hợp lệ và bit execute:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

Với shell form, Docker dùng shell mặc định của image để chạy command, thường là /bin/sh -c trên Linux:

~~~dockerfile
ENTRYPOINT /usr/local/bin/entrypoint.sh
~~~

Cách này phụ thuộc shell tồn tại trong image và có thể làm thay đổi cách truyền tín hiệu/argument. Với image tối giản hoặc distroless không có shell, shell form thường không phù hợp.

### 2. Nhận diện các thông báo lỗi thường gặp

| Thông báo | Nguyên nhân có thể có | Kiểm tra đầu tiên |
|---|---|---|
| exec format error | Script thiếu shebang, shebang sai định dạng, BOM trước #!, file không phải executable format phù hợp hoặc sai kiến trúc binary | Kiểm tra byte đầu file, shebang và loại file |
| permission denied | Thiếu bit execute, thiếu quyền traverse thư mục cha, mount noexec, ACL/LSM từ chối hoặc user không có quyền | Kiểm tra mode, owner, quyền thư mục và mount |
| no such file or directory dù script tồn tại | Interpreter trong shebang không tồn tại, đường dẫn sai hoặc CRLF làm thêm ký tự CR | Kiểm tra interpreter path và line ending |
| /bin/sh^M: bad interpreter | Dòng shebang kết thúc bằng CRLF; ký tự carriage return bị hiểu là một phần tên interpreter | Chuyển file sang LF |
| /usr/bin/env báo không tìm thấy bash kèm CR | Shebang dùng env nhưng tên interpreter có ký tự CR ở cuối | Chuyển file sang LF và xác nhận bash có trong image |
| bad interpreter: Permission denied | Interpreter tồn tại nhưng không thể thực thi hoặc đường dẫn bị chặn | Kiểm tra interpreter mode, thư mục cha, mount và policy |
| Container chạy rồi thoát ngay | Script thực thi được nhưng command bên trong lỗi, không dùng exec, hoặc process foreground kết thúc | Đọc exit code và log sau khi loại trừ lỗi exec |

Một thông báo không luôn chỉ có một nguyên nhân. Permission denied có thể xuất phát từ quyền file, quyền thư mục, noexec, SELinux/AppArmor hoặc chính sách runtime. Cần thu thập bằng chứng trước khi thay đổi permission rộng.

### 3. Shebang là gì?

Shebang là hai byte #! ở đầu file, theo sau là đường dẫn interpreter và có thể có một argument:

~~~sh
#!/bin/sh
~~~

hoặc:

~~~sh
#!/usr/bin/env bash
~~~

Các điểm cần bảo đảm:

- Hai ký tự #! phải nằm ở byte đầu tiên của file; không có dòng trống, khoảng trắng hay BOM UTF-8 đứng trước.
- Interpreter path phải là đường dẫn tuyệt đối và tồn tại trong filesystem container.
- Interpreter phải executable và mọi thư mục cha trên đường dẫn phải cho phép truy cập.
- Nếu dùng /usr/bin/env bash, image phải có /usr/bin/env và chương trình bash phải có trong PATH.
- Không giả định mọi image Linux đều có Bash; Alpine thường dùng BusyBox sh theo mặc định, còn distroless có thể không có shell.

Shebang chỉ định interpreter để kernel dùng khi thực thi script. Nó không tự cài interpreter vào image. Script có shebang /bin/bash vẫn không chạy được trên image chỉ có /bin/sh.

### 4. Chọn interpreter phù hợp với base image

| Base image hoặc môi trường | Interpreter thường có | Shebang phù hợp |
|---|---|---|
| Debian/Ubuntu đầy đủ | /bin/sh, thường có Bash nếu package đã cài | #!/bin/sh hoặc #!/bin/bash khi đã xác nhận Bash |
| Alpine mặc định | /bin/sh (BusyBox ash) | #!/bin/sh |
| Image chỉ cài BusyBox | /bin/sh | #!/bin/sh |
| Image có Python tại /usr/local/bin/python | Python ở path đó | #!/usr/local/bin/python |
| Distroless | Thường không có shell | Không dùng shell entrypoint; chạy binary trực tiếp hoặc chọn image có interpreter cần thiết |

Không nên đổi shebang từ Bash sang sh một cách máy móc. Script dùng cú pháp Bash như array, [[ ... ]], process substitution hoặc một số toán tử mở rộng có thể không chạy bằng POSIX sh. Có hai hướng sửa: cài interpreter mà script yêu cầu vào image, hoặc viết lại script theo cú pháp POSIX và dùng /bin/sh.

Kiểm tra interpreter trong image nếu image có shell:

~~~bash
docker run --rm --entrypoint /bin/sh my-app:debug -c 'command -v sh; command -v bash; command -v env'
~~~

Với image distroless, không giả định có thể chạy shell bên trong image. Dùng docker create và docker cp để kiểm tra file hoặc dùng quy trình debug image có cùng filesystem/application layer.

### 5. Lỗi shebang khi dùng /usr/bin/env

Shebang:

~~~sh
#!/usr/bin/env bash
~~~

cho kernel chạy /usr/bin/env, sau đó env tìm bash theo PATH. Cách này hữu ích khi vị trí interpreter thay đổi giữa các môi trường, nhưng có thêm phụ thuộc:

1. /usr/bin/env phải tồn tại và executable.
2. PATH lúc process khởi chạy phải chứa thư mục có Bash.
3. Bash phải được cài trong image.
4. Dòng shebang phải kết thúc bằng LF, không phải CRLF.

Nếu /usr/bin/env không tồn tại, kernel có thể báo no such file or directory. Nếu env tồn tại nhưng Bash không có trong PATH, env báo không tìm được chương trình bash. Với CRLF, env có thể tìm tên bash kèm ký tự CR thay vì bash.

Một số hệ thống hỗ trợ cú pháp env -S để phân tách nhiều argument trong shebang, nhưng hỗ trợ phụ thuộc phiên bản env và kernel. Tránh dựa vào cú pháp mở rộng nếu image đích không bảo đảm phiên bản tương thích.

### 6. CRLF và LF khác nhau như thế nào?

Windows thường dùng CRLF (\r\n) làm ký tự kết thúc dòng. Linux/Unix thường dùng LF (\n). Trong script shell, ký tự \r ở cuối dòng shebang có thể trở thành một phần của tên interpreter.

Ví dụ file có CRLF:

~~~text
#!/bin/sh\r\n
echo "hello"\r\n
~~~

Kernel có thể tìm interpreter tên /bin/sh kèm ký tự carriage return, một đường dẫn không tồn tại. Kết quả thường là lỗi bad interpreter hoặc no such file or directory, mặc dù /bin/sh thực sự có mặt.

CRLF cũng có thể ảnh hưởng các dòng lệnh phía sau. Shell có thể coi \r là ký tự thuộc token hoặc argument, khiến lệnh, biến hoặc đường dẫn có giá trị không như mong đợi. Vì vậy, cần chuyển toàn bộ script sang LF, không chỉ sửa dòng đầu.

### 7. Phát hiện CRLF, BOM và ký tự ẩn

Có thể kiểm tra file trên Linux:

~~~bash
file entrypoint.sh
sed -n '1,5l' entrypoint.sh
od -An -t x1 -N 32 entrypoint.sh
~~~

Ý nghĩa:

- file thường nhận diện loại line ending hoặc script text.
- sed -n 'l' hiển thị ký tự cuối dòng; CR có thể hiện thành \r hoặc \r$.
- od hiển thị byte đầu file. Shebang hợp lệ bắt đầu bằng 23 21 (hex cho # và !).
- UTF-8 BOM thường bắt đầu bằng ef bb bf; nếu ba byte này đứng trước #!, kernel không nhận diện shebang ở byte đầu.

Ví dụ byte đầu:

~~~text
23 21 2f 62 69 6e 2f 73 68 0a
~~~

Đây là #!/bin/sh kết thúc bằng LF. Nếu thấy:

~~~text
ef bb bf 23 21 2f 62 69 6e 2f 73 68
~~~

file có UTF-8 BOM trước shebang. Hãy lưu lại dưới dạng UTF-8 không BOM.

### 8. Chuyển script từ CRLF sang LF

Nếu có dos2unix:

~~~bash
dos2unix entrypoint.sh
~~~

Hoặc dùng sed trên Linux:

~~~bash
sed -i 's/\r$//' entrypoint.sh
~~~

Trong quy trình build thông thường nên sửa line ending ngay trong repository để mọi máy build nhận cùng nội dung. Sau khi chuyển, kiểm tra lại bằng file, sed -n 'l' hoặc od.

Không nên chỉ xóa byte CR ở một dòng rồi bỏ qua các dòng còn lại. Hãy bảo đảm tất cả dòng trong script dùng LF và file không còn BOM trước shebang.

### 9. Ngăn CRLF tái xuất hiện bằng Git

Trong repository, có thể dùng .gitattributes để quy định shell script luôn được checkout với LF:

~~~gitattributes
*.sh text eol=lf
Dockerfile text eol=lf
~~~

Sau khi thêm rule, chuẩn hóa các file hiện có theo quy trình của repository và kiểm tra diff. core.autocrlf trên máy developer có thể ảnh hưởng cách Git chuyển line ending khi checkout; .gitattributes giúp đặt quy tắc rõ ràng theo loại file.

Một quy trình an toàn:

1. Thêm rule LF cho script và file cấu hình cần thiết.
2. Chuyển các script hiện có sang LF.
3. Kiểm tra diff để tránh thay đổi nội dung ngoài ý muốn.
4. Commit file và .gitattributes.
5. Build image từ checkout sạch trong CI.
6. Kiểm tra byte đầu và line ending trong image build artifact.

Không dựa vào việc editor trên máy cá nhân hiển thị file trông bình thường; ký tự CR có thể không dễ nhận ra khi mở bằng editor không hiển thị whitespace.

### 10. Kiểm tra quyền thực thi của script

Để kernel thực thi trực tiếp script có shebang, file cần có bit execute đối với user chạy process. Kiểm tra:

~~~bash
ls -l entrypoint.sh
stat -c '%A %a %U:%G %n' entrypoint.sh
~~~

Ví dụ quyền:

~~~text
-rwxr-xr-x 755 app app entrypoint.sh
~~~

Bit x cho phép thực thi theo owner/group/other tùy mode và danh tính process. Nếu script chỉ có -rw-r--r-- (0644), việc gọi trực tiếp script thường bị từ chối dù nội dung và shebang đúng.

Có thể sửa quyền trong build:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

Hoặc dùng COPY --chmod:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

COPY --chmod giúp đặt mode ngay trong instruction copy, tránh thêm một layer chỉ để chmod. Hỗ trợ cú pháp phụ thuộc Dockerfile frontend/BuildKit; dùng syntax directive phù hợp với môi trường build.

### 11. Quyền thực thi không chỉ nằm ở file

Để thực thi file, process còn cần quyền truy cập các thành phần của đường dẫn:

- Mọi thư mục cha cần quyền x (traverse) đối với user/group phù hợp.
- File cần quyền execute nếu được gọi trực tiếp qua exec.
- Interpreter phải tồn tại, executable và có thể truy cập.
- Nếu script nằm trên bind mount hoặc volume, mode/owner thực tế của mount cần được kiểm tra.
- ACL, SELinux, AppArmor hoặc chính sách bảo mật khác có thể từ chối thao tác dù mode hiển thị có vẻ đúng.

Ví dụ file có mode 0755 nhưng thư mục /opt/app chỉ cho owner khác traverse, process vẫn có thể nhận permission denied. Kiểm tra từng thành phần:

~~~bash
namei -l /opt/app/entrypoint.sh
~~~

Nếu image không có namei, kiểm tra lần lượt bằng stat hoặc ls -ld trên từng thư mục. Không dùng chmod -R 777 để sửa nhanh; cách đó cấp quyền ghi rộng và làm suy yếu bảo mật.

### 12. Mount noexec và quyền thực thi

Filesystem có thể được mount với tùy chọn noexec, khiến kernel từ chối thực thi file trực tiếp từ filesystem đó dù file có bit execute. Kiểm tra mount:

~~~bash
findmnt -T /opt/app/entrypoint.sh -o TARGET,FSTYPE,OPTIONS
~~~

Nếu noexec xuất hiện, kiểm tra chính sách mount và nơi đặt script. Một số thư mục tạm hoặc volume bảo mật được cố ý mount noexec. Có thể đặt executable trong image filesystem phù hợp, thường là /usr/local/bin, thay vì nới mount option một cách không cần thiết.

noexec chặn thực thi file trực tiếp từ mount, nhưng một interpreter executable khác vẫn có thể đọc script như dữ liệu nếu quyền đọc cho phép, ví dụ /bin/sh /mounted/script.sh. Không nên coi việc gọi qua interpreter là cách vượt chính sách; hãy tôn trọng mục đích bảo mật của mount và đặt script đúng vị trí.

### 13. Kiểm tra owner và user runtime

Một script có thể executable với root nhưng không executable với user khác. Docker có thể chạy process bằng user khai báo trong Dockerfile hoặc override bằng --user/Compose user.

Kiểm tra user:

~~~bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' app
docker exec app id
~~~

Kiểm tra mode và owner trong container nếu có shell:

~~~bash
docker exec app ls -l /usr/local/bin/entrypoint.sh
~~~

Nếu container không start được nên không thể dùng docker exec, tạo container chưa chạy rồi copy file ra để kiểm tra:

~~~bash
docker create --name inspect-entrypoint my-app:debug
docker cp inspect-entrypoint:/usr/local/bin/entrypoint.sh ./entrypoint.from-image.sh
docker rm inspect-entrypoint
~~~

Sau đó kiểm tra mode/nội dung file được copy và đối chiếu với Dockerfile/build context. docker cp có thể tạo file ở host với metadata không hoàn toàn giống mọi khía cạnh runtime; inspect filesystem trong image vẫn là căn cứ về nội dung và mode được lưu.

### 14. File mode trong Git và Docker build context

Git lưu bit executable của file trong index. Có thể kiểm tra:

~~~bash
git ls-files --stage entrypoint.sh
~~~

Mode 100755 biểu thị executable; 100644 biểu thị file thông thường không executable. Nếu cần đặt bit execute:

~~~bash
git update-index --chmod=+x entrypoint.sh
~~~

Sau đó kiểm tra staged diff và commit. Trên Windows, filesystem và công cụ checkout có thể không thể hiện permission giống Linux, vì vậy việc lưu executable bit trong Git và đặt mode rõ ràng trong Dockerfile giúp build nhất quán hơn.

Docker build lấy file từ build context. Nếu .dockerignore loại script ra khỏi context, instruction COPY có thể thất bại hoặc copy nhầm file khác. Nếu build từ thư mục sai, script trong image có thể không phải bản vừa sửa. Kiểm tra build context, COPY source path và image digest khi điều tra.

### 15. Lỗi do interpreter không có trong image

Một trường hợp phổ biến:

~~~sh
#!/bin/bash
set -e
echo "starting"
~~~

Script được copy vào Alpine mặc định nhưng Bash chưa được cài. File có thể tồn tại và mode 0755, song kernel không tìm thấy /bin/bash, dẫn tới lỗi dạng no such file or directory.

Có hai hướng sửa:

**Hướng 1: cài Bash nếu script thật sự cần Bash.**

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache bash
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

**Hướng 2: viết lại script theo POSIX sh nếu không cần tính năng Bash.**

~~~sh
#!/bin/sh
set -eu
echo "starting"
exec /app/server
~~~

Không thay #!/bin/bash thành #!/bin/sh nếu script còn cú pháp riêng của Bash. Hãy kiểm tra cú pháp và thử trên đúng base image.

### 16. Lỗi do thiếu shebang hoặc BOM

Một file bắt đầu bằng lệnh shell nhưng không có shebang có thể chạy được khi người dùng gọi rõ interpreter:

~~~bash
/bin/sh entrypoint.sh
~~~

Nhưng nếu Docker gọi trực tiếp:

~~~bash
./entrypoint.sh
~~~

kernel cần nhận diện executable format. File text không có shebang có thể gây exec format error hoặc hành vi phụ thuộc cách gọi. Luôn thêm shebang rõ ràng cho script được gọi trực tiếp.

UTF-8 BOM trước #! khiến hai byte đầu file không còn là #!. Lưu script dưới dạng UTF-8 không BOM. Không chèn dòng trống, comment hoặc whitespace trước shebang.

### 17. Phân biệt lỗi exec với lỗi bên trong script

Nếu kernel không thể khởi chạy script hoặc interpreter, phần thân script chưa chạy. Nếu interpreter đã chạy, script có thể tiếp tục và sau đó thất bại vì lệnh bên trong.

| Dấu hiệu | Giai đoạn lỗi có khả năng |
|---|---|
| exec format error ngay khi tạo process | Kernel không nhận diện được executable/shebang phù hợp |
| no such file or directory khi đường dẫn script có thật | Interpreter hoặc một thành phần đường dẫn không tồn tại; có thể CRLF |
| permission denied trước khi có log từ script | Quyền thực thi/traverse, mount hoặc security policy |
| Log đầu script xuất hiện rồi mới exit non-zero | Interpreter đã chạy; lỗi nằm trong logic hoặc command của script |
| Container chạy rồi dừng với exit code của ứng dụng | Process đã được tạo; cần đọc log và exit code để chẩn đoán phần thân |

Có thể thêm một thông báo startup không nhạy cảm ở đầu script để xác nhận interpreter đã chạy:

~~~sh
#!/bin/sh
set -eu
echo "entrypoint: interpreter started"
exec /app/server
~~~

Không ghi secret hoặc toàn bộ environment vào log để chẩn đoán. Khi lỗi xảy ra trước dòng log đầu tiên, tập trung vào shebang, interpreter, mode và đường dẫn.

### 18. Dùng docker run --entrypoint để cô lập lỗi

Nếu image có shell, có thể override entrypoint để mở một shell debug:

~~~bash
docker run --rm --entrypoint /bin/sh my-app:debug -c '
  ls -l /usr/local/bin/entrypoint.sh
  file /usr/local/bin/entrypoint.sh
  sed -n "1,5l" /usr/local/bin/entrypoint.sh
  command -v sh
  command -v bash || true
'
~~~

Lệnh này bỏ qua entrypoint gốc và chạy shell thay thế. Nó hữu ích để kiểm tra file, nhưng chỉ hoạt động nếu /bin/sh có trong image. Với image distroless, dùng docker create + docker cp hoặc quy trình debug image có cùng filesystem/application layer.

Sau khi xác định nguyên nhân, thử lại entrypoint gốc:

~~~bash
docker run --rm my-app:debug
~~~

Không để cấu hình debug override entrypoint lọt vào deployment production.

### 19. Kiểm tra cấu hình ENTRYPOINT và CMD trong image

Đọc cấu hình image:

~~~bash
docker image inspect --format \
  'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}} WorkingDir={{.Config.WorkingDir}}' \
  my-app:debug
~~~

Đọc cấu hình container đã tạo:

~~~bash
docker inspect --format \
  'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}}' \
  my-app-container
~~~

Config.Entrypoint và Config.Cmd cho biết cấu hình image/container; Path và Args cho biết executable/argument mà Docker đã chuẩn bị cho container. Chúng giúp phát hiện việc override command, nhưng không chứng minh file executable tồn tại hoặc có quyền đúng trong filesystem.

### 20. Viết entrypoint an toàn và dễ chẩn đoán

Một entrypoint shell nên ngắn, rõ interpreter, xử lý lỗi và dùng exec để chuyển process thành tiến trình chính:

~~~sh
#!/bin/sh
set -eu

if [ ! -x /app/server ]; then
  echo "entrypoint: /app/server is missing or not executable" >&2
  exit 126
fi

exec /app/server "$@"
~~~

set -e làm shell dừng khi một lệnh thất bại trong các trường hợp áp dụng; set -u báo lỗi khi tham chiếu biến chưa được đặt. Cần hiểu quy tắc ngoại lệ của shell khi dùng trong conditional, pipeline hoặc function; không coi set -e là cơ chế xử lý lỗi đầy đủ.

exec thay thế shell bằng ứng dụng, giúp process chính nhận tín hiệu stop trực tiếp. Khi script cần chạy command mặc định hoặc argument từ CMD:

~~~sh
#!/bin/sh
set -eu

if [ "$#" -eq 0 ]; then
  set -- /app/server
fi

exec "$@"
~~~

Không dùng eval để ghép command từ chuỗi không tin cậy. Giữ argument thành các phần tử riêng để tránh lỗi quoting và injection.

### 21. Mẫu Dockerfile đặt quyền rõ ràng

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

WORKDIR /app
COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh
COPY --chmod=0755 server /app/server

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["serve"]
~~~

Trước khi build, bảo đảm entrypoint.sh dùng LF và interpreter /bin/sh tồn tại trong base image. User 10001 phải có quyền đọc script, traverse thư mục chứa script và thực thi binary. Nếu script hoặc binary cần file cấu hình/volume, đặt ownership và permission cụ thể thay vì mở rộng quyền cho mọi user.

Nếu dùng image distroless, cân nhắc chạy binary trực tiếp bằng ENTRYPOINT dạng exec thay vì thêm shell script:

~~~dockerfile
ENTRYPOINT ["/app/server"]
CMD ["serve"]
~~~

### 22. Chẩn đoán theo thứ tự để tránh sửa sai

Khi container báo lỗi entrypoint, đi theo thứ tự:

1. **Xác nhận đúng image và command:** kiểm tra image ID/digest, ENTRYPOINT, CMD và override lúc chạy.
2. **Xác nhận file tồn tại:** kiểm tra đường dẫn tuyệt đối trong image, không chỉ trên host.
3. **Kiểm tra byte đầu file:** #! phải là hai byte đầu, không có BOM.
4. **Kiểm tra interpreter:** path tồn tại, executable và đúng với base image.
5. **Kiểm tra line ending:** chuyển CRLF thành LF.
6. **Kiểm tra mode:** file có bit execute nếu được gọi trực tiếp.
7. **Kiểm tra quyền đường dẫn:** thư mục cha có quyền traverse; user runtime có quyền cần thiết.
8. **Kiểm tra mount:** file không nằm trên filesystem noexec ngoài ý muốn.
9. **Kiểm tra policy:** xem ACL, SELinux/AppArmor hoặc runtime policy nếu mode/path đều đúng.
10. **Phân biệt lỗi bên trong script:** nếu đã có log startup, đọc log và exit code của command tiếp theo.

Sửa một nguyên nhân tại một thời điểm và rebuild image. Không dùng chmod -R 777, chạy mọi container bằng root hoặc bật privileged như cách xử lý mặc định.

### 23. Bảng chẩn đoán nhanh

| Triệu chứng | Lệnh kiểm tra | Cách khắc phục thường gặp |
|---|---|---|
| exec format error | od -An -t x1 -N 16 entrypoint.sh; kiểm tra shebang | Thêm shebang hợp lệ, bỏ BOM, xác nhận đúng loại executable |
| bad interpreter có ^M | file entrypoint.sh; sed -n '1l' entrypoint.sh | Chuyển CRLF sang LF |
| no such file or directory dù script tồn tại | Kiểm tra interpreter bằng test -x /bin/sh; đọc byte shebang | Sửa path hoặc cài interpreter cần thiết |
| permission denied | stat, namei -l, findmnt -T | Sửa mode/owner/path hoặc đặt file trên mount cho phép execute |
| Chạy bằng root được nhưng non-root lỗi | id, stat, kiểm tra parent directory và UID/GID | Cấp quyền đọc/traverse/execute chính xác cho user runtime |
| Chạy trên host được nhưng image lỗi | docker image inspect, docker create, docker cp | Kiểm tra file thực sự được COPY, mode, interpreter và line ending trong image |
| Entrypoint chạy nhưng ứng dụng thoát | docker logs, docker inspect .State.ExitCode | Điều tra command, biến cấu hình, dependency và logic script |

### 24. Checklist phòng tránh

- [ ] Script có shebang ở đúng byte đầu file, không có BOM.
- [ ] Shebang trỏ tới interpreter tồn tại trong base image.
- [ ] Script dùng cú pháp tương thích với interpreter đã chọn.
- [ ] Tất cả shell script được lưu với line ending LF.
- [ ] Repository có .gitattributes quy định LF cho shell script.
- [ ] Bit execute được lưu trong Git hoặc đặt rõ bằng COPY --chmod.
- [ ] User runtime có quyền đọc script và traverse các thư mục cha.
- [ ] Interpreter và executable đều có quyền thực thi.
- [ ] Mount chứa entrypoint không bị noexec ngoài dự kiến.
- [ ] Không dùng chmod -R 777 hoặc chạy root chỉ để né permission.
- [ ] ENTRYPOINT/CMD dùng dạng exec khi cần kiểm soát process và tín hiệu.
- [ ] Image đã build được kiểm tra bằng đúng digest sẽ triển khai.
- [ ] Log startup chỉ chứa thông tin không nhạy cảm.

Lỗi entrypoint thường nằm ở ranh giới giữa file trong image, interpreter và quyền mà runtime sử dụng. Shebang phải bắt đầu ngay tại byte đầu và trỏ tới interpreter có thật; script cần line ending LF và quyền execute phù hợp; mọi thư mục cha và mount cũng phải cho phép truy cập. Kiểm tra byte file, mode, UID/GID, mount option và ENTRYPOINT/CMD trong image giúp phân biệt lỗi exec format error, no such file or directory và permission denied, từ đó sửa đúng build artifact thay vì nới quyền container một cách thiếu kiểm soát.
