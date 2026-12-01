# Khác biệt đường dẫn, phân biệt hoa thường và quyền tệp giữa các host

Trong chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi phát triển và build container trên Windows, macOS và Linux, cùng một source tree có thể hoạt động trên máy này nhưng thất bại trên máy khác vì cách hệ thống xử lý đường dẫn, chữ hoa/chữ thường, ký tự Unicode, symlink, line ending và quyền truy cập tệp không giống nhau.

Container không xóa bỏ mọi khác biệt của host. Image Linux có filesystem và permission theo mô hình Linux, nhưng bind mount vẫn lấy dữ liệu từ filesystem của host thông qua lớp chia sẻ tệp của Docker Desktop, WSL hoặc runtime. Build context cũng được thu thập từ filesystem nơi chạy Docker CLI, sau đó được builder xử lý theo quy tắc của nền tảng build. Vì vậy, một dự án cần được thiết kế và kiểm thử với giả định môi trường triển khai có thể case-sensitive, phân biệt UID/GID, yêu cầu execute bit và dùng đường dẫn POSIX.

Bài này trình bày các khác biệt thường gây lỗi, cách nhận diện nguyên nhân và cách chuẩn hóa source tree, Dockerfile, Compose và CI để ứng dụng có thể chạy ổn định trên nhiều host.

## 1. Ba lớp đường dẫn cần phân biệt

Khi làm việc với container, có ít nhất ba không gian đường dẫn:

| Không gian | Ví dụ | Ai diễn giải đường dẫn? |
| --- | --- | --- |
| Đường dẫn trên host | C:\work\app, /home/dev/app | Windows, macOS hoặc Linux |
| Đường dẫn trong build context | src/main.py, config/app.yaml | Docker client và builder |
| Đường dẫn trong container | /app, /etc/app/config.yaml | Filesystem và process bên trong container |

Một đường dẫn host không nhất thiết có cùng cú pháp với đường dẫn trong container. Ví dụ, host Windows có thể lưu source ở C:\work\orders, nhưng container Linux nhìn thấy source được copy vào /src hoặc mount vào /workspace. Không nên đưa đường dẫn host như C:\work\orders vào lệnh Linux hoặc Dockerfile dành cho Linux.

~~~mermaid
flowchart TD
    H[Host filesystem<br/>Windows / macOS / Linux] --> C[Docker client tạo build context]
    C --> B[Builder xử lý COPY / ADD]
    B --> I[Image filesystem]
    H --> M[Bind mount qua Docker Engine/Desktop]
    M --> R[Đường dẫn target trong container]
    I --> R
    R --> P[Ứng dụng đọc và ghi file]
~~~

Hai thao tác thường bị nhầm:

- COPY trong Dockerfile lấy file từ build context và đưa vào image trong lúc build.
- Bind mount ánh xạ một đường dẫn host vào container lúc chạy; dữ liệu vẫn nằm trên host.

COPY không cần source path phải tồn tại trong container host theo cùng đường dẫn tuyệt đối. Ngược lại, bind mount cần Docker Engine/Desktop truy cập được source path trên host.

## 2. Cú pháp đường dẫn giữa Windows, macOS và Linux

### Linux và macOS

Đường dẫn POSIX dùng dấu gạch chéo xuôi:

~~~text
/home/dev/project
/var/lib/app/data
./config/app.yaml
../shared/library
~~~

Đường dẫn tuyệt đối bắt đầu bằng dấu /. Đường dẫn tương đối được diễn giải từ current working directory của process. Hai dấu chấm biểu thị thư mục cha; một dấu chấm biểu thị thư mục hiện tại.

### Windows

Windows thường dùng drive letter và dấu gạch chéo ngược:

~~~text
C:\work\project
D:\data\orders
.\config\app.yaml
..\shared\library
~~~

Một số API và công cụ Windows cũng chấp nhận dấu gạch chéo xuôi. Tuy vậy, không nên dựa vào việc mọi shell, ứng dụng hoặc YAML parser xử lý mọi cách viết giống nhau. Trong file cấu hình dùng chung, cần chọn cú pháp được công cụ đích hỗ trợ và quote giá trị có dấu hai chấm.

Đường dẫn UNC truy cập network share có dạng:

~~~text
\\server\share\folder
~~~

UNC path không phải đường dẫn POSIX và không thể đưa trực tiếp vào container Linux. Nếu cần dữ liệu từ network share, phải mount hoặc chia sẻ nó qua host/runtime theo cách được hỗ trợ rồi ánh xạ vào target path trong container.

### Drive letter và dấu hai chấm

Chuỗi C:\data\app có dấu hai chấm sau drive letter. Trong YAML, Compose hoặc shell, cần quote đường dẫn Windows khi cú pháp có thể hiểu nhầm dấu hai chấm là separator.

Ví dụ minh họa:

~~~yaml
services:
  app:
    volumes:
      - type: bind
        source: "C:/work/orders/config"
        target: /etc/orders
        read_only: true
~~~

Docker Desktop hỗ trợ bind mount từ đường dẫn host được chia sẻ. Khả năng truy cập còn phụ thuộc cấu hình file sharing, quyền Windows/macOS và môi trường Docker Engine. Với Linux host, source path thường là đường dẫn POSIX như /home/dev/orders/config.

### Không dùng host path trong Dockerfile

Dockerfile thường nên dùng đường dẫn đích POSIX nếu final image là Linux:

~~~dockerfile
WORKDIR /app
COPY ./src/ /app/src/
COPY ./config/app.yaml /etc/app/app.yaml
~~~

Không viết source của COPY theo đường dẫn tuyệt đối của máy developer như C:\work\orders\src. Build context là gốc của các source path trong COPY/ADD và Dockerfile không truy cập tùy ý filesystem host ngoài build context.

## 3. Đường dẫn tuyệt đối và tương đối trong Docker Compose

Compose có thể dùng bind mount để đưa thư mục từ host vào container. Cần phân biệt source và target:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/example
        read_only: true
~~~

- source là đường dẫn trên host hoặc nguồn được Compose resolve.
- target là đường dẫn bên trong container.
- read_only bảo vệ dữ liệu nguồn khỏi thao tác ghi từ container qua mount này.

Đường dẫn tương đối trong Compose được resolve theo quy tắc của Compose project và file Compose đang dùng. Khi dùng nhiều file Compose với tùy chọn merge, đường dẫn tương đối thường được resolve theo file Compose cơ sở đầu tiên; cần kiểm tra output đã render thay vì giả định mỗi file override tự đổi base directory.

Kiểm tra cấu hình đã resolve:

~~~bash
docker compose config
docker compose config --images
~~~

Lệnh config có thể hiển thị đường dẫn đã nội suy và các biến môi trường. Nếu cấu hình chứa giá trị nhạy cảm, không ghi toàn bộ output vào log CI công khai.

### Tạo thư mục source trước khi mount

Bind mount dạng short syntax có thể tạo thư mục source thiếu trong một số tình huống, làm ứng dụng nhận được thư mục rỗng thay vì file mong đợi. Long syntax với create_host_path false giúp tránh việc tạo nhầm source directory:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

Tính năng và cú pháp phụ thuộc phiên bản Compose. Hãy validate bằng docker compose config và kiểm thử trên đúng Docker Engine/Desktop được dùng để triển khai.

## 4. Phân biệt hoa thường trong tên tệp

Khác biệt case sensitivity là nguyên nhân phổ biến khiến ứng dụng chạy trên laptop nhưng lỗi trong Linux container hoặc CI.

Linux filesystem thường phân biệt chữ hoa và chữ thường:

~~~text
Config.yaml
config.yaml
CONFIG.yaml
~~~

Ba tên trên có thể là ba file khác nhau. Trong khi đó, nhiều filesystem Windows mặc định và nhiều volume macOS mặc định không phân biệt hoa thường. Trên các hệ thống này, việc tạo hai file chỉ khác chữ hoa/chữ thường có thể không được hỗ trợ hoặc có thể dẫn tới hành vi khó dự đoán.

Ví dụ source code:

~~~text
src/
└── services/
    └── UserService.java
~~~

Nếu code import hoặc COPY với cách viết:

~~~text
src/services/userservice.java
~~~

Build trên filesystem không phân biệt hoa thường có thể vẫn tìm được file, nhưng builder Linux sẽ báo không tìm thấy. Cần bảo đảm mọi tham chiếu khớp chính xác tên file thực tế.

### Các lỗi thường gặp

- Import module với sai chữ hoa/chữ thường.
- COPY file từ đường dẫn có tên sai case.
- Tên thư mục trong script khác với tên thực tế.
- Hai file khác nhau chỉ ở case không thể checkout trên một số host.
- Rename chỉ đổi case không được Git hoặc filesystem nhận ra đúng cách.
- Artifact được tạo trên host case-insensitive rồi được chạy trên Linux case-sensitive.

### Quy ước nên dùng

- Chọn một kiểu đặt tên nhất quán cho file và thư mục.
- Dùng chữ thường cho tên file cấu hình, script và asset nếu hệ sinh thái cho phép.
- Luôn giữ đúng case trong import, COPY, include và tham chiếu runtime.
- Không tạo hai file chỉ khác case nếu repository phải hỗ trợ Windows/macOS mặc định.
- Chạy test trên Linux filesystem trong CI để phát hiện lỗi sớm.

### Rename chỉ thay đổi chữ hoa/chữ thường trong Git

Trên filesystem case-insensitive, đổi tên từ UserService.java thành userservice.java có thể không được nhận diện như mong đợi. Có thể dùng tên trung gian:

~~~bash
git mv UserService.java UserService.tmp
git mv UserService.tmp userservice.java
git status --short
~~~

Sau đó kiểm tra thay đổi trong Git trước khi commit. Không tự sửa core.ignorecase chỉ để ép Git nhận một trạng thái filesystem không hỗ trợ.

## 5. Unicode normalization và tên file có dấu

Hai chuỗi Unicode nhìn giống nhau có thể có biểu diễn code point khác nhau. Ví dụ một ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một ký tự cơ sở cộng dấu kết hợp.

Một số filesystem hoặc công cụ có thể chuẩn hóa tên file theo quy tắc riêng. Hệ quả là tên file hiển thị giống nhau nhưng so sánh byte hoặc lookup có thể khác.

Để giảm vấn đề portability:

- Ưu tiên tên file ASCII đơn giản cho source code, script, Dockerfile và cấu hình triển khai.
- Tránh tên file chỉ khác dạng Unicode normalization.
- Nếu dự án cần tên file Unicode, chuẩn hóa quy tắc tạo tên và kiểm thử trên filesystem mục tiêu.
- Không tự đổi encoding hoặc normalization của repository mà không kiểm tra tác động tới import và tooling.

Tên hiển thị trên terminal không đủ để chứng minh hai đường dẫn có cùng byte representation. Khi nghi ngờ, dùng công cụ liệt kê code point/byte hoặc đổi tên về một dạng ASCII chuẩn.

## 6. Permission trên Linux: owner, group và mode bits

Linux filesystem thường lưu owner UID, group GID và permission bits. Ba nhóm quyền cơ bản:

- User: chủ sở hữu file.
- Group: nhóm sở hữu.
- Other: các user còn lại.

Mỗi nhóm có quyền read (r), write (w) và execute (x). Với thư mục, execute có nghĩa có thể traverse/search thư mục; read cho phép liệt kê tên entry; write cho phép tạo/xóa/đổi tên entry nếu các điều kiện khác cho phép.

Ví dụ:

~~~bash
-rw-r----- 1 10001 10001 1200 app.conf
-rwxr-xr-x 1 10001 10001 2400 start.sh
drwxr-x--- 2 10001 10001 4096 data
~~~

Các mode thường dùng:

| Mode | Ý nghĩa |
| --- | --- |
| 644 | Owner đọc/ghi; group và other chỉ đọc |
| 640 | Owner đọc/ghi; group chỉ đọc; other không có quyền |
| 600 | Chỉ owner đọc/ghi |
| 755 | Owner đọc/ghi/thực thi; group và other đọc/thực thi |
| 750 | Owner đầy đủ; group đọc/thực thi; other không có quyền |
| 700 | Chỉ owner đọc/ghi/thực thi |

Kiểm tra:

~~~bash
id
stat -c '%u:%g %a %n' /app/config.yaml
ls -ln /app
~~~

UID/GID dạng số hữu ích khi debug container vì username trong image có thể khác username trên host. Hai process có tên user giống nhau nhưng UID khác nhau vẫn có thể không truy cập được cùng file.

## 7. Quyền trên Windows và macOS

### Windows

NTFS dùng Access Control List (ACL) để mô tả quyền của user/group, thay vì chỉ dùng Unix mode bits. Các quyền có thể bao gồm đọc, ghi, sửa, xóa, traverse và kế thừa từ thư mục cha.

Một file có thể được phép ghi theo ACL Windows nhưng khi được chia sẻ vào Linux container, lớp chia sẻ file phải ánh xạ quyền đó sang mô hình mà container nhìn thấy. Mapping phụ thuộc Docker Desktop, WSL, filesystem và cấu hình.

### macOS

macOS hỗ trợ POSIX mode bits và ACL trên các filesystem phổ biến. Docker Desktop thường chạy Linux Engine trong VM và chia sẻ thư mục host qua cơ chế file sharing. Quyền nhìn thấy trong container có thể được ánh xạ, không nhất thiết giống hoàn toàn metadata mà một Linux filesystem native trả về.

### Linux host

Linux host thường giữ UID/GID và mode bits trực tiếp trên filesystem. Bind mount vào container có thể cho thấy cùng numeric UID/GID; user trong container cần có quyền tương ứng. SELinux hoặc AppArmor policy và mount labeling có thể chặn truy cập ngay cả khi mode bits trông có vẻ cho phép.

Không nên suy luận quyền trong container chỉ từ giao diện File Explorer hoặc Finder. Hãy kiểm tra từ bên trong container và từ host bằng công cụ tương ứng.

## 8. UID/GID trong container và quyền bind mount

Tên user trong container chỉ là mapping từ username sang UID/GID. Kernel kiểm tra quyền dựa trên numeric IDs.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001

CMD ["./server"]
~~~

Ứng dụng chạy với UID/GID 10001. Nếu bind mount một thư mục host vào /app/data, quyền của thư mục host quyết định process có ghi được hay không trên Linux native.

Ví dụ host directory thuộc UID/GID 1000:1000 với mode 755. Process UID 10001 không phải owner, group cũng không khớp, nên chỉ có quyền other là read/execute; process không thể ghi. Có thể cần chuẩn bị ownership/group/ACL phù hợp hoặc dùng storage được provision cho workload.

Kiểm tra trong container:

~~~bash
docker exec app id
docker exec app ls -ldn /app/data
docker exec app sh -c 'touch /app/data/write-test'
~~~

Lệnh touch là phép thử ghi thực tế; chỉ chạy trên thư mục thử nghiệm. Nếu image không có shell hoặc touch, dùng helper container phù hợp và gắn cùng volume.

### User namespace remapping và rootless Docker

Khi Docker dùng user namespace remapping hoặc rootless mode, UID/GID trong container có thể được ánh xạ sang dải ID khác trên host. UID 10001 trong container không nhất thiết là UID 10001 trên host.

Điều này tăng cô lập nhưng có thể gây lỗi quyền khi bind mount. Cần kiểm tra mapping và chuẩn bị ownership trên host theo cấu hình runtime. Không dùng chmod 777 như cách xử lý mặc định; nó che khuất vấn đề mapping và cấp quyền quá rộng.

## 9. Execute bit và script entrypoint

Trên Linux, script hoặc binary cần quyền execute nếu được gọi trực tiếp. Một script có nội dung đúng nhưng mode 644 có thể thất bại với permission denied.

Đặt quyền trong repository hoặc Dockerfile:

~~~bash
chmod +x scripts/entrypoint.sh
git update-index --chmod=+x scripts/entrypoint.sh
~~~

Hoặc trong Dockerfile:

~~~dockerfile
COPY --chmod=755 scripts/entrypoint.sh /usr/local/bin/entrypoint
ENTRYPOINT ["/usr/local/bin/entrypoint"]
~~~

COPY --chmod được hỗ trợ trong Dockerfile frontend/BuildKit tương ứng. Nếu cần tương thích builder cũ, có thể dùng RUN chmod sau COPY, nhưng cần cân nhắc layer và build cache.

Git chủ yếu ghi nhận file mode executable/non-executable cho file thông thường, không lưu toàn bộ owner, group và ACL của host. Kiểm tra index:

~~~bash
git ls-files --stage scripts/entrypoint.sh
git config --get core.filemode
~~~

Mode 100755 thể hiện file executable; 100644 thể hiện file thường không executable. Trên filesystem không hỗ trợ execute bit như Linux, Git có thể dùng core.filemode false và không phát hiện thay đổi mode tự động. Khi cần, cập nhật index bằng git update-index --chmod=+x.

Không nhầm execute bit với shebang. Script cần cả quyền thực thi và interpreter hợp lệ nếu được gọi trực tiếp:

~~~sh
#!/bin/sh
set -eu
exec /app/server "$@"
~~~

## 10. ACL, umask và quyền tạo file

Mode bits không phải toàn bộ mô hình quyền trên mọi filesystem. ACL có thể bổ sung quyền chi tiết cho user/group cụ thể. Khi debug, một file có mode 640 vẫn có thể có ACL mở rộng hoặc ACL mask làm thay đổi quyền hiệu lực.

Trên Linux:

~~~bash
getfacl /data
setfacl -m u:10001:rwx /data
~~~

Chỉ cấp ACL theo user/group thực tế và chính sách của host. Không dùng setfacl nếu filesystem hoặc mount không hỗ trợ.

Umask quyết định các permission bits bị loại bỏ khi process tạo file hoặc thư mục. Ví dụ umask 027 thường khiến file mới có mode tối đa 640 và thư mục mới có mode tối đa 750, tùy mode mà ứng dụng yêu cầu.

~~~bash
umask 027
touch app.log
mkdir app-data
stat -c '%a %n' app.log app-data
~~~

Ứng dụng có thể tự đặt mode sau khi tạo file; do đó cần quan sát file thực tế. Trong container, entrypoint có thể chạy dưới user khác với user mà developer dùng khi test.

Trên Windows, ACL inheritance từ parent directory có thể khiến quyền khác với dự kiến. Kiểm tra ACL bằng công cụ Windows như icacls thay vì suy ra từ Unix mode:

~~~powershell
icacls C:\work\orders
~~~

## 11. Symlink và khác biệt giữa filesystem

Symlink lưu đường dẫn tham chiếu tới file hoặc thư mục khác. Linux và macOS hỗ trợ symlink phổ biến; Windows hỗ trợ symlink nhưng việc tạo có thể phụ thuộc quyền, Developer Mode và chính sách hệ thống.

Các vấn đề thường gặp:

- Git checkout symlink thành file văn bản trên host không hỗ trợ symlink theo cách mong đợi.
- Symlink tương đối hợp lệ trên host nhưng trỏ ra ngoài build context.
- Symlink trỏ tới đường dẫn tuyệt đối chỉ tồn tại trên một máy.
- Bind mount che khuất đường dẫn mà symlink trỏ tới trong container.
- Symlink trỏ tới file không có trong final image.
- Case sensitivity của target path khác giữa host và container.

Kiểm tra symlink trên Linux:

~~~bash
ls -l
readlink -f path/to/link
stat path/to/link
~~~

Trong Dockerfile, không giả định symlink trong build context sẽ có cùng target path sau khi copy nếu cấu trúc thư mục bị thay đổi. Hãy kiểm tra link target và đảm bảo target nằm trong image hoặc mount tương ứng.

Đối với dữ liệu không tin cậy, cần tránh theo symlink ra ngoài thư mục được phép khi copy hoặc xử lý file. Các thao tác recursive trên host cần cân nhắc path traversal và symlink attack.

## 12. Line ending và encoding của file

Windows thường dùng CRLF; Linux và macOS thường dùng LF. Nhiều công cụ chấp nhận cả hai, nhưng shell script, shebang và một số parser có thể gặp lỗi khi file có CRLF.

Ví dụ script bắt đầu bằng shebang nhưng kết thúc dòng bằng CRLF có thể khiến interpreter path bị hiểu kèm ký tự carriage return. Khi đó lỗi có thể là bad interpreter hoặc no such file or directory.

Kiểm tra:

~~~bash
file scripts/entrypoint.sh
od -An -t x1 -N 32 scripts/entrypoint.sh
~~~

Chuẩn hóa line ending bằng Git:

~~~gitattributes
* text=auto
*.sh text eol=lf
Dockerfile text eol=lf
*.yaml text eol=lf
*.yml text eol=lf
~~~

Quy tắc .gitattributes cần được chọn theo loại file. Không ép mọi file binary thành text. Với script cần chạy trong Linux container, quy định LF rõ ràng là lựa chọn an toàn.

Encoding cũng có thể gây lỗi. Một số script hoặc config có BOM UTF-8 hoặc encoding legacy mà parser không mong đợi. Ưu tiên UTF-8 nhất quán và kiểm thử parser thực tế.

## 13. Độ dài đường dẫn và tên dành riêng

Một số host và filesystem giới hạn độ dài đường dẫn hoặc độ dài từng path component. Windows có giới hạn tương thích lịch sử trong một số API; hỗ trợ đường dẫn dài phụ thuộc cấu hình hệ điều hành và ứng dụng sử dụng API tương ứng. Linux cũng có giới hạn độ dài tên từng component và tổng path do filesystem/kernel đặt ra.

Windows còn có các tên thiết bị dành riêng như CON, PRN, AUX, NUL, COM1 hoặc LPT1 trong nhiều ngữ cảnh Win32. Tên file có dấu chấm hoặc dấu cách ở cuối cũng có thể bị chuẩn hóa hoặc không được xử lý giống trên POSIX.

Các thư mục dependency sâu có thể làm path dài, đặc biệt khi build trên Windows. Biện pháp:

- Giữ source root ngắn.
- Tránh lồng thư mục không cần thiết.
- Dùng cache/package store ở vị trí có đường dẫn ngắn.
- Tránh tên file trùng với reserved device names.
- Kiểm thử checkout và build trên host Windows thực tế nếu hỗ trợ Windows là yêu cầu.
- Không giả định một path hợp lệ trong Linux sẽ hợp lệ trong Win32.

## 14. Docker build context và COPY/ADD

Build context là tập file mà Docker client gửi cho builder. Đường dẫn source của COPY và ADD được tính tương đối với build context, không phải đường dẫn tuyệt đối tùy ý trên host.

Ví dụ:

~~~text
project/
├── Dockerfile
├── .dockerignore
├── src/
│   └── main.py
└── config/
    └── app.yaml
~~~

Dockerfile:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY src/ /app/src/
COPY config/app.yaml /etc/app/app.yaml
CMD ["python", "/app/src/main.py"]
~~~

Build từ project root:

~~~bash
docker build -t example/app:dev .
~~~

Nếu chạy docker build với context là thư mục con khác, các source path có thể không tồn tại. Không thể COPY một file nằm ngoài context chỉ bằng cách dùng ../.

### Case sensitivity trong build context

Host case-insensitive có thể che giấu lỗi viết sai case trong COPY. Builder Linux xử lý path theo semantics case-sensitive. Ví dụ file thực tế là config/App.yaml nhưng Dockerfile COPY config/app.yaml có thể thất bại trên Linux.

Hãy kiểm tra tên file thực tế và Dockerfile trong CI Linux. Không dựa vào việc build thành công trên máy developer Windows/macOS.

### .dockerignore

.dockerignore loại file khỏi build context. Pattern và đường dẫn được xử lý theo quy tắc Docker, không nên coi đây là bản sao hoàn toàn của .gitignore. Cần kiểm tra pattern trên builder thực tế.

Ví dụ:

~~~dockerignore
.git
node_modules
.env
secrets/
*.log
dist/
~~~

Không đưa secret hoặc file local không cần thiết vào build context. Việc file bị loại khỏi context cũng có nghĩa COPY không thể lấy nó. Nếu Dockerfile cần một file cấu hình mẫu, hãy quản lý file đó rõ ràng thay vì loại nhầm.

## 15. Bind mount và Docker Desktop

Trên Linux native, Docker Engine thường truy cập trực tiếp filesystem host. Trên macOS và Windows với Docker Desktop, Linux Engine chạy trong VM; file sharing layer ánh xạ thư mục host vào VM/container.

Điều này có thể ảnh hưởng:

- Performance của thao tác nhiều file nhỏ.
- File change notification/watchers.
- UID/GID và permission hiển thị trong container.
- Symlink và metadata.
- Case sensitivity của source filesystem.
- File locking và atomic rename behavior.

Một ứng dụng dùng watcher để theo dõi source code có thể hoạt động khác trên bind mount Docker Desktop so với Linux native. Một số chế độ mount consistency/caching có thể thay đổi hiệu năng và visibility; cần dùng tùy chọn được phiên bản Docker Desktop hỗ trợ và kiểm thử workload thực tế.

Nếu gặp vấn đề hiệu năng hoặc permission, thử so sánh:
1. Build image bằng COPY thay vì bind mount source.
2. Chạy source từ filesystem Linux native trong WSL2 hoặc Linux host.
3. Dùng named volume cho dữ liệu runtime thay vì bind mount thư mục nhiều file.
4. Kiểm tra file ownership/mode bên trong container.
5. Kiểm tra Docker Desktop file sharing settings.

Không suy ra rằng Docker container trên macOS chạy trực tiếp trên kernel macOS; Linux container thường chạy trong Linux VM.

## 16. WSL2 và filesystem Windows

WSL2 cung cấp Linux environment với filesystem Linux riêng và khả năng truy cập filesystem Windows qua mount như /mnt/c. Cách đặt source ảnh hưởng hiệu năng và permission.

Đối với dự án Linux container, lưu source trong filesystem Linux của WSL, ví dụ /home/dev/project, thường đem lại hành vi Linux tự nhiên hơn và hiệu năng tốt hơn cho workload có nhiều file nhỏ. Truy cập source qua /mnt/c có thể chịu overhead file sharing và metadata mapping.

Trên DrvFs, quyền Linux có thể được tổng hợp từ Windows ACL. Tùy cấu hình metadata, chmod/chown có thể không được lưu hoặc không có hiệu lực như trên ext4. Nếu bật metadata support, WSL có thể lưu metadata Linux bổ sung, nhưng cần hiểu cấu hình và giới hạn.

Kiểm tra:

~~~bash
pwd
mount | grep -E 'drvfs|/mnt/'
stat -c '%u:%g %a %n' .
~~~

Nếu script trong /mnt/c không chạy do execute permission, kiểm tra mount options, metadata support, shebang và line ending. Không mặc định chmod +x luôn giải quyết được khi filesystem không lưu execute bit theo cách Linux mong đợi.

## 17. Git và khả năng portability của source tree

Git không lưu mọi metadata của filesystem host. Với file thông thường, Git chủ yếu theo dõi nội dung và trạng thái executable; symlink được biểu diễn riêng. Owner, group, ACL, timestamp và nhiều thuộc tính khác không được lưu như một bản sao filesystem đầy đủ.

Các thiết lập liên quan:

- core.filemode: Git có kiểm tra thay đổi executable bit hay không.
- core.ignorecase: Git điều chỉnh xử lý tên path trên filesystem không phân biệt case.
- .gitattributes: quy định text/binary, line ending và một số quy tắc merge.
- File mode trong index: 100644, 100755 hoặc 120000 cho symlink.

Kiểm tra:

~~~bash
git config --get core.filemode
git config --get core.ignorecase
git ls-files --stage
~~~

Không đặt core.ignorecase false trên filesystem case-insensitive để cố tạo hai file khác nhau chỉ ở case. Cấu hình sai có thể làm working tree và Git index không nhất quán.

### Chuẩn hóa repository

Một repository dùng cho container build đa host nên có:

- .gitattributes quy định line ending cho script và file text.
- Tên file nhất quán về case.
- Script cần chạy có executable bit được lưu trong Git.
- Không có hai path chỉ khác case.
- Symlink chỉ dùng khi mọi host/toolchain hỗ trợ.
- Không phụ thuộc owner/ACL của máy developer.
- CI build trên Linux để kiểm tra semantics gần môi trường production.

## 18. Ví dụ Dockerfile portable hơn giữa các host

~~~dockerfile
FROM alpine:3.20

WORKDIR /app

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app

COPY --chown=10001:10001 src/ /app/src/
COPY --chown=10001:10001 config/app.yaml /etc/app/app.yaml
COPY --chmod=755 scripts/entrypoint.sh /usr/local/bin/entrypoint

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint"]
~~~

Các nguyên tắc trong ví dụ:

- Dùng path POSIX trong image Linux.
- COPY source tương đối với build context.
- Chỉ rõ ownership khi copy file.
- Đặt execute bit cho script.
- Chạy process bằng non-root user.
- Không tham chiếu đường dẫn tuyệt đối của host.
- Cấu hình được copy vào image; nếu cần thay đổi theo môi trường, có thể mount file cấu hình riêng ở runtime.

Đảm bảo thư mục source và tên file khớp case. Nếu dùng COPY --chmod, xác nhận Dockerfile frontend và builder hỗ trợ cú pháp đó.

## 19. Quy trình debug khi chỉ một host gặp lỗi

Khi ứng dụng build hoặc chạy trên một host nhưng thất bại trên host khác, thu thập dữ liệu theo cùng một thứ tự:

### Bước 1: Xác định filesystem và host

~~~bash
uname -a
pwd
df -T .
~~~

Trên Windows, dùng PowerShell:

~~~powershell
Get-Location
Get-Volume
Get-Item . | Format-List FullName,Attributes
~~~

Ghi nhận OS, filesystem, đường dẫn project và nơi chạy Docker Engine.

### Bước 2: Kiểm tra path và case

~~~bash
find . -maxdepth 3 -type f | sort
git ls-files
~~~

So sánh tên file thực tế với import, COPY, script và config reference. Trên host case-insensitive, dùng một môi trường Linux để xác nhận.

### Bước 3: Kiểm tra permission và owner

~~~bash
id
stat -c '%u:%g %a %n' scripts/entrypoint.sh data
getfacl data
~~~

Trên Windows, kiểm tra ACL:

~~~powershell
icacls .\data
~~~

Trong container, chạy id, stat và phép thử đọc/ghi bằng đúng user ứng dụng.

### Bước 4: Kiểm tra line ending và executable

~~~bash
file scripts/entrypoint.sh
git ls-files --stage scripts/entrypoint.sh
~~~

Xác nhận shebang, LF, executable bit và interpreter tồn tại trong image.

### Bước 5: Kiểm tra mount và path resolution

~~~bash
docker compose config
docker inspect app --format '{{json .Mounts}}'
docker exec app pwd
docker exec app ls -la /app
~~~

Xác nhận source bind mount đúng, target path đúng, file không bị mount rỗng che khuất nội dung trong image và user có quyền truy cập.

### Bước 6: Tái hiện trên CI Linux

Chạy build/test trên Linux runner với cùng commit và cấu hình. Nếu lỗi chỉ xuất hiện khi bind mount, thử image build bằng COPY để phân biệt vấn đề build context với file sharing runtime.

## 20. Checklist portability cho dự án container

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| Host path | Cấu hình có phụ thuộc drive letter hoặc đường dẫn tuyệt đối của developer không? |
| Container path | Image Linux có dùng đường dẫn POSIX nhất quán không? |
| Compose | Bind mount source và target có được phân biệt rõ không? |
| Relative path | Compose file được resolve từ đúng base directory không? |
| Case sensitivity | Import, COPY và config reference có khớp chính xác case không? |
| Duplicate case | Repository có hai file chỉ khác chữ hoa/chữ thường không? |
| Unicode | Tên file có phụ thuộc normalization hoặc encoding đặc biệt không? |
| UID/GID | Container user có numeric ID phù hợp với volume không? |
| Permissions | File và thư mục có mode tối thiểu đúng không? |
| ACL | Host ACL có chặn hoặc mở rộng quyền ngoài dự kiến không? |
| Execute bit | Script entrypoint có mode executable trong Git/image không? |
| Symlink | Target có tồn tại và nằm trong phạm vi được phép không? |
| Line ending | Script Linux có dùng LF và UTF-8 phù hợp không? |
| Path length | Tên/path có vượt giới hạn host hoặc toolchain không? |
| Build context | COPY/ADD chỉ tham chiếu file nằm trong context không? |
| .dockerignore | Pattern có loại nhầm file cần build hoặc đưa secret vào context không? |
| Docker Desktop/WSL | File sharing và permission mapping đã được kiểm thử chưa? |
| CI | Build/test có chạy trên Linux filesystem gần production không? |

## Những ngộ nhận thường gặp

**“Container làm cho mọi host filesystem giống Linux.”** Filesystem trong image có semantics Linux, nhưng bind mount và build context vẫn chịu ảnh hưởng filesystem host và lớp chia sẻ file.

**“Windows không phân biệt hoa thường nên COPY sai case vẫn luôn chạy.”** Builder có thể chạy trên Linux và xử lý path case-sensitive. Sai case có thể chỉ lộ ra trong CI hoặc production.

**“Tên user giống nhau nghĩa là quyền giống nhau.”** Kernel kiểm tra numeric UID/GID. Username trong container và host có thể ánh xạ tới ID khác nhau.

**“chmod 777 giải quyết mọi lỗi permission.”** ACL, user namespace, mount option, SELinux, filesystem mapping và read-only mount vẫn có thể chặn thao tác; đồng thời mode 777 mở quyền quá rộng.

**“Bind mount và COPY giống nhau.”** COPY đưa file vào image lúc build; bind mount lấy file từ host lúc chạy và có thể che nội dung có sẵn trong image tại target path.

**“Git lưu toàn bộ quyền của file.”** Git theo dõi executable bit và symlink mode nhưng không lưu owner, group, ACL hay toàn bộ metadata host.

**“Chỉ cần chmod +x là script chạy được.”** Cần cả shebang hợp lệ, interpreter tồn tại, line ending phù hợp và filesystem cho phép execute.

**“Một đường dẫn nhìn giống nhau thì luôn là cùng tên file.”** Unicode normalization, case sensitivity và reserved names có thể khiến lookup khác nhau giữa filesystem.

## Kết luận

Khả năng portability của container phụ thuộc cả image lẫn cách source và dữ liệu được đưa vào runtime. Đường dẫn host, build context, path trong container, case sensitivity, Unicode normalization, UID/GID, mode bits, ACL, symlink và line ending có thể khác giữa Windows, macOS và Linux. Những khác biệt này thường bị che khuất trên máy developer nhưng xuất hiện khi build trên Linux CI hoặc chạy bind mount trên host khác.

Hãy dùng path POSIX bên trong Linux image, giữ source path tương đối với build context, đặt tên file nhất quán về case, chuẩn hóa line ending, lưu executable bit trong Git và chạy container bằng UID/GID có quyền tối thiểu. Với bind mount, kiểm tra source trên host, target trong container và permission mapping thực tế. Kiểm thử trên Linux CI và các host được hỗ trợ giúp phát hiện sớm lỗi portability, tránh phụ thuộc vào cấu hình riêng của máy phát triển và làm cho quá trình build/deploy ổn định hơn.
