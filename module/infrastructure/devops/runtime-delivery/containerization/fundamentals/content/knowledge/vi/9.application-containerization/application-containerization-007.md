# Xác định thư mục tạm và đường dẫn ứng dụng cần quyền ghi

Trong chương **Chuẩn bị ứng dụng để chạy đúng trong container**, ứng dụng cần được cấu hình để chỉ ghi dữ liệu vào những vị trí đã được xác định rõ. Khi container chạy với filesystem chỉ đọc, user không đặc quyền hoặc volume được mount riêng, các đường dẫn ghi không phù hợp có thể khiến ứng dụng khởi động thất bại, không tạo được cache hoặc mất dữ liệu khi container bị thay thế.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào việc phân loại thư mục tạm, dữ liệu ứng dụng cần lưu giữ và đường dẫn cần quyền ghi; sau đó ánh xạ chúng vào writable layer, tmpfs, bind mount hoặc volume.

Sau bài học, người học có thể:

- Phân biệt thư mục tạm, cache, log, dữ liệu trạng thái và file cấu hình.
- Xác định các đường dẫn ứng dụng có thể cần ghi khi chạy.
- Hiểu vai trò của TMPDIR, /tmp, /var/tmp, /run, /var/cache và thư mục dữ liệu ứng dụng.
- Thiết lập owner, group và permission phù hợp với UID/GID chạy ứng dụng.
- Chuẩn bị Dockerfile để tạo thư mục cần ghi và chạy bằng user không đặc quyền.
- Cấu hình --read-only, --tmpfs, bind mount và volume theo vòng đời dữ liệu.
- Kiểm tra lỗi permission và xác minh ứng dụng hoạt động khi root filesystem chỉ đọc.

## 1. Vì sao phải xác định đường dẫn ghi trước khi đóng gói?

Ứng dụng thường được phát triển trên máy cá nhân với quyền ghi rộng. Khi chạy trong container, filesystem, user và mount có thể khác môi trường phát triển:

- Image cung cấp các layer filesystem dùng chung ở chế độ chỉ đọc.
- Container thường có writable layer riêng, nhưng dữ liệu trong đó gắn với vòng đời container.
- Ứng dụng có thể chạy bằng UID/GID không phải root.
- Một số triển khai đặt root filesystem ở chế độ chỉ đọc.
- Thư mục cụ thể có thể được mount từ host, volume hoặc tmpfs và che khuất nội dung đã có trong image.

Nếu ứng dụng cố ghi vào một đường dẫn không có quyền, hệ điều hành trả lỗi như Permission denied hoặc Read-only file system. Lỗi có thể xuất hiện lúc khởi động, khi nhận request đầu tiên hoặc chỉ khi một chức năng hiếm được sử dụng.

Trước khi tạo image, cần trả lời ba câu hỏi:

1. Ứng dụng cần ghi những loại dữ liệu nào?
2. Mỗi loại dữ liệu cần tồn tại bao lâu và có cần giữ sau khi container bị xóa không?
3. Tiến trình chạy bằng UID/GID nào và mount nào cung cấp quyền ghi cho đường dẫn đó?

Việc phân loại đúng giúp tránh ghi dữ liệu bền vững vào vị trí tạm thời, đồng thời giảm quyền ghi trên filesystem của ứng dụng.

## 2. Phân loại dữ liệu theo vòng đời

Không phải mọi file do ứng dụng tạo ra đều có cùng yêu cầu lưu trữ. Có thể chia thành các nhóm sau:

| Loại dữ liệu | Ví dụ | Vòng đời phù hợp | Vị trí thường dùng |
|---|---|---|---|
| Tệp tạm | File upload đang xử lý, file trung gian | Ngắn, có thể xóa sau thao tác | /tmp, thư mục tạm riêng hoặc tmpfs |
| Runtime state | PID file, Unix socket, thông tin phiên runtime | Gắn với tiến trình hoặc lần chạy | /run hoặc thư mục runtime riêng |
| Cache | Cache package, cache tính toán | Có thể tái tạo | /var/cache hoặc cache mount |
| Log | Log ứng dụng, audit log | Cần thu thập theo chính sách | stdout/stderr hoặc volume/log service |
| Dữ liệu trạng thái | Database file, tệp người dùng, dữ liệu nghiệp vụ | Cần giữ qua lần thay container | Volume hoặc dịch vụ lưu trữ ngoài |
| Cấu hình | File cấu hình, chứng thư public | Thường đọc, có thể thay theo môi trường | Image hoặc read-only mount |
| Secret | Token, private key, password | Cấp theo môi trường và thu hồi được | Secret manager hoặc secret mount |

Một nguyên tắc hữu ích là: **dữ liệu có thể tái tạo nên được xem là tạm thời; dữ liệu nghiệp vụ cần tồn tại phải có nơi lưu trữ với vòng đời độc lập với container**.

Không nên ghi database, file người dùng hoặc dữ liệu quan trọng vào writable layer với kỳ vọng chúng sẽ tồn tại sau khi container được thay thế. Tương tự, không nên dùng volume lâu dài cho mọi file tạm vì điều đó có thể tích lũy dữ liệu không cần thiết.

## 3. Những thư mục tạm thường gặp trên Linux

### /tmp

/tmp là vị trí phổ biến cho file tạm. Ứng dụng, thư viện hoặc công cụ hệ thống có thể dùng nó để tạo file trung gian, socket hoặc nội dung chỉ cần trong thời gian ngắn.

Đặc điểm thường gặp:

- Nhiều user có thể cần tạo file trong thư mục này.
- Quyền thư mục thường là 1777: mọi user có quyền tạo file, còn sticky bit hạn chế việc user xóa hoặc đổi tên file của user khác.
- Dữ liệu có thể bị dọn theo chính sách của hệ điều hành hoặc môi trường runtime.
- Không nên giả định file trong /tmp được giữ qua lần khởi động hoặc lần tạo container tiếp theo.

Trong container, /tmp có thể nằm trên writable layer nếu không được mount riêng. Có thể mount tmpfs vào /tmp để dữ liệu tạm nằm trong bộ nhớ của host/VM và không được ghi vào writable layer theo cách thông thường.

### /var/tmp

/var/tmp thường dành cho file tạm có thể cần tồn tại lâu hơn /tmp. Tuy nhiên, chính sách dọn dẹp cụ thể phụ thuộc hệ điều hành và cách image được cấu hình.

Trong container, /var/tmp cũng không tự động trở thành vùng lưu trữ bền vững. Nếu thư mục nằm trên writable layer, dữ liệu vẫn mất khi container bị xóa. Nếu ứng dụng cần giữ file qua lần thay container, hãy mount volume hoặc dùng hệ thống lưu trữ phù hợp.

### /run

/run thường chứa dữ liệu runtime như PID file, Unix socket, trạng thái dịch vụ hoặc thông tin chỉ có ý nghĩa trong lần khởi động hiện tại. Trên nhiều hệ thống Linux, /run của host là filesystem tạm, nhưng bên trong container vị trí này phụ thuộc image và cấu hình mount của runtime.

Không nên mặc định /run trong mọi container đã được mount tmpfs. Hãy kiểm tra mount thực tế. Các file trong /run thường không phải dữ liệu nghiệp vụ cần sao lưu.

### /var/cache

/var/cache thường dành cho cache do ứng dụng hoặc package quản lý. Cache có thể giúp tăng tốc nhưng thường có thể tái tạo.

Nếu cache lớn, có thể đặt nó trên volume riêng có chính sách dọn dẹp hoặc dùng cache mount trong giai đoạn build. Không nên để cache tăng vô hạn trong writable layer của container.

### Thư mục tạm riêng của ứng dụng

Một ứng dụng có thể dùng thư mục riêng như /var/tmp/myapp, /tmp/myapp hoặc đường dẫn được cấu hình qua TMPDIR.

Ví dụ:

~~~dockerfile
ENV TMPDIR=/tmp/myapp
RUN install -d -o 10001 -g 10001 -m 0700 /tmp/myapp
~~~

Khi ứng dụng chạy bằng user không đặc quyền, cần bảo đảm user đó có quyền tạo file trong thư mục. Nếu thư mục chỉ phục vụ một user ứng dụng, mode 0700 có thể phù hợp hơn quyền mở rộng của /tmp.

## 4. Biến môi trường điều khiển thư mục tạm

Nhiều runtime và thư viện sử dụng biến môi trường để xác định nơi tạo file tạm:

- TMPDIR thường được nhiều chương trình Unix và thư viện sử dụng.
- TMP và TEMP thường gặp trong một số runtime hoặc công cụ đa nền tảng.
- Một số framework có cấu hình riêng cho upload temp, cache hoặc file trung gian.

Không phải mọi chương trình đều tuân theo cùng một biến môi trường. Cần kiểm tra runtime, framework và thư viện mà ứng dụng đang dùng.

Ví dụ Dockerfile:

~~~dockerfile
ENV TMPDIR=/tmp/app-tmp
RUN install -d -o 10001 -g 10001 -m 0700 /tmp/app-tmp
~~~

Nếu thư mục tạm được mount bằng tmpfs khi chạy, mount phải đúng đường dẫn /tmp/app-tmp. Nếu không, ứng dụng có thể tiếp tục ghi vào đường dẫn nằm trên writable layer.

Khi dùng tmpfs, cần chọn dung lượng đủ cho workload. Nếu file tạm vượt quá giới hạn, thao tác ghi có thể thất bại. Dữ liệu trong tmpfs cũng tiêu thụ tài nguyên bộ nhớ của môi trường container.

## 5. Xác định các đường dẫn ứng dụng cần ghi

Để tìm các đường dẫn cần quyền ghi, hãy kiểm tra ứng dụng theo từng chức năng thay vì chỉ nhìn Dockerfile.

Các vị trí thường cần xem:

- Thư mục upload hoặc export file.
- Thư mục cache của framework, runtime hoặc package.
- Thư mục tạo file tạm trong quá trình xử lý request.
- Thư mục log nếu ứng dụng ghi log ra file.
- Thư mục chứa database embedded hoặc dữ liệu trạng thái.
- Thư mục runtime chứa socket, PID file hoặc file khóa.
- Home directory nếu thư viện ghi cấu hình, cache hoặc credential vào đó.
- Thư mục làm việc hiện tại nếu ứng dụng dùng đường dẫn tương đối.

Có thể kiểm tra trong môi trường phát triển:

~~~bash
grep -R -nE '(/tmp|/var/tmp|/var/cache|/var/lib|/run|HOME|TMPDIR)' .
~~~

Lệnh tìm kiếm chỉ là gợi ý ban đầu; đường dẫn có thể được tạo động hoặc cấu hình từ biến môi trường. Hãy kiểm tra log, tài liệu runtime và chạy thử các chức năng có ghi file.

Một cách thực tế là chạy ứng dụng với filesystem chỉ đọc trong môi trường kiểm thử. Khi chức năng cố ghi vào vị trí chưa được cấp quyền, lỗi sẽ lộ ra rõ ràng. Sau đó bổ sung đúng mount hoặc điều chỉnh đường dẫn.

## 6. Quyền sở hữu và permission của thư mục

Linux kiểm soát quyền truy cập file dựa trên UID, GID, mode bits và các cơ chế bổ sung như ACL. Việc một thư mục tồn tại không có nghĩa tiến trình ứng dụng có thể ghi vào đó.

### UID và GID

Container có thể chạy tiến trình bằng user được khai báo trong Dockerfile:

~~~dockerfile
USER 10001:10001
~~~

UID 10001 và GID 10001 là ví dụ số nhận diện user/group. Image không nhất thiết phải có tên user tương ứng trong /etc/passwd để kernel áp dụng quyền file dựa trên UID/GID, nhưng một số ứng dụng cần tra cứu username hoặc home directory nên có thể yêu cầu tạo user/group trong image.

Quyền sở hữu thư mục phải khớp với user thực tế chạy tiến trình. Nếu thư mục thuộc root và chỉ có quyền ghi cho owner, tiến trình UID 10001 sẽ không thể tạo file.

### Mode bits

Các quyền cơ bản:

- r cho phép đọc.
- w cho phép ghi nội dung file; với thư mục, quyền ghi kết hợp quyền execute cho phép tạo, xóa hoặc đổi tên entry.
- x cho phép thực thi file; với thư mục, cho phép đi xuyên qua và truy cập entry khi có quyền phù hợp.

Một số mode thường dùng:

| Mode | Ý nghĩa thường gặp |
|---|---|
| 0755 | Owner đọc/ghi/thực thi; group và others đọc/thực thi |
| 0750 | Owner toàn quyền; group đọc/thực thi; others không có quyền |
| 0700 | Chỉ owner có quyền |
| 0770 | Owner và group có quyền |
| 1777 | Mọi user có thể tạo file; sticky bit hạn chế xóa file của user khác |

Không nên đặt 0777 cho mọi thư mục chỉ để tránh lỗi permission. Hãy cấp quyền tối thiểu theo user/group thực sự cần truy cập.

### Tạo thư mục với owner và mode rõ ràng

Có thể chuẩn bị thư mục trong Dockerfile:

~~~dockerfile
RUN install -d \
    -o 10001 \
    -g 10001 \
    -m 0750 \
    /var/lib/myapp \
    /var/log/myapp
~~~

Lệnh install -d tạo thư mục và đặt owner, group, mode. Cần bảo đảm lệnh được thực thi ở stage có quyền thay đổi owner, thường là trước khi chuyển sang user không đặc quyền.

Một cách khác là dùng mkdir và chown:

~~~dockerfile
RUN mkdir -p /var/lib/myapp /var/log/myapp \
    && chown -R 10001:10001 /var/lib/myapp /var/log/myapp \
    && chmod 0750 /var/lib/myapp /var/log/myapp
~~~

Tránh chown -R trên toàn bộ filesystem hoặc thư mục lớn không cần thiết. Chỉ thay đổi owner cho những đường dẫn ứng dụng cần ghi.

## 7. Thiết kế Dockerfile cho ứng dụng chạy bằng user không đặc quyền

Một Dockerfile có thể tạo thư mục cần ghi trước, sau đó chuyển sang user không đặc quyền:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0750 \
    /var/lib/myapp \
    /var/log/myapp \
    /tmp/myapp

ENV HOME=/home/myapp
ENV TMPDIR=/tmp/myapp

RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

Trong ví dụ:

- Mã ứng dụng trong /app thuộc root và không cần được sửa khi chạy.
- Dữ liệu trạng thái được ghi vào /var/lib/myapp.
- Log file, nếu ứng dụng thật sự cần ghi file, được đặt ở /var/log/myapp.
- File tạm của ứng dụng được đặt ở /tmp/myapp.
- Home directory được khai báo rõ ràng.
- Tiến trình chạy bằng UID/GID 10001.

Nếu ứng dụng ghi log ra stdout/stderr, có thể bỏ thư mục log riêng và để hệ thống thu thập log. Cấu hình cuối cùng phải dựa trên hành vi thực tế của ứng dụng.

### Dùng COPY --chown

COPY --chown đặt owner/group cho file được sao chép:

~~~dockerfile
COPY --chown=10001:10001 ./public /app/public
~~~

Điều này hữu ích khi ứng dụng cần đọc hoặc ghi một thư mục được copy vào image. Tuy nhiên, không nên cho ứng dụng quyền ghi toàn bộ mã nguồn nếu không cần. Mã ứng dụng và dữ liệu runtime nên được tách thành các đường dẫn riêng.

## 8. Chạy với root filesystem chỉ đọc

Tùy chọn --read-only khiến root filesystem của container ở chế độ chỉ đọc:

~~~bash
docker run -d \
  --name app \
  --read-only \
  myapp:1.0
~~~

Ứng dụng vẫn có thể cần ghi dữ liệu. Khi đó, cần cung cấp mount ghi được cho đúng đường dẫn.

Ví dụ:

~~~bash
docker run -d \
  --name app \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Trong ví dụ:

- Root filesystem của container chỉ đọc.
- /tmp là tmpfs có dung lượng giới hạn và quyền phù hợp cho thư mục tạm dùng chung.
- /var/lib/myapp là volume có thể giữ dữ liệu qua lần thay container.

Nếu ứng dụng cần ghi vào /run, /var/cache/myapp hoặc một đường dẫn khác, cần xác định rõ vòng đời rồi mount tmpfs hoặc volume phù hợp. Không nên mở quyền ghi toàn bộ root filesystem chỉ vì một thư viện cần tạo file tạm.

Read-only root filesystem giúp hạn chế thay đổi ngoài dự kiến và giảm khả năng ghi file trong các đường dẫn hệ thống. Nó không tự bảo vệ dữ liệu trên volume hoặc bind mount; những mount đó vẫn cần quyền và chính sách bảo mật riêng.

## 9. Chọn tmpfs, writable layer, bind mount hay volume

Mỗi loại lưu trữ có vòng đời và cách quản lý khác nhau:

| Cơ chế | Đặc điểm | Phù hợp với |
|---|---|---|
| Writable layer | Gắn với container; thay đổi mất khi xóa container | Thử nghiệm hoặc dữ liệu tạm không cần giữ |
| tmpfs | Lưu trong bộ nhớ của môi trường host/VM; không bền vững qua vòng đời phù hợp | File tạm, dữ liệu nhạy cảm ngắn hạn, runtime scratch |
| Bind mount | Ánh xạ đường dẫn cụ thể từ host vào container | Mã nguồn phát triển, file do host quản lý, dữ liệu có đường dẫn cố định |
| Named volume | Docker quản lý vòng đời và vị trí lưu trữ | Dữ liệu ứng dụng cần tồn tại qua lần thay container |

### Writable layer

Writable layer tiện lợi vì không cần khai báo mount. Tuy nhiên, dữ liệu gắn với container. Nếu container bị xóa và tạo lại từ image, những thay đổi trong layer cũ không tự chuyển sang container mới.

### tmpfs

tmpfs phù hợp với dữ liệu tạm thời. Dữ liệu thường được lưu trong bộ nhớ và không tồn tại như dữ liệu volume lâu dài. Dung lượng tmpfs cần được giới hạn; nếu ứng dụng tạo file lớn, cần tính đến mức tiêu thụ bộ nhớ và nguy cơ ghi đầy.

Ví dụ:

~~~bash
docker run --rm \
  --tmpfs /tmp/app-tmp:rw,nosuid,nodev,size=128m,uid=10001,gid=10001,mode=0700 \
  myapp:1.0
~~~

Đường dẫn mount phải khớp với cấu hình TMPDIR hoặc đường dẫn mà ứng dụng thực sự sử dụng. Nếu ứng dụng cần chạy file thực thi từ thư mục tạm, tùy chọn noexec có thể làm thao tác đó thất bại; chỉ thêm noexec khi tương thích với ứng dụng.

### Bind mount

Bind mount lấy đường dẫn từ host:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Tiến trình trong container truy cập dữ liệu tại /var/lib/myapp, nhưng dữ liệu thực tế nằm ở /srv/myapp-data trên host. UID/GID và permission trên host phải cho phép UID/GID của container truy cập.

Bind mount có thể che khuất nội dung đã có tại đường dẫn đích trong image. Nếu image tạo sẵn /var/lib/myapp với owner 10001 nhưng mount một thư mục host thuộc root vào đó, quyền ghi của ứng dụng có thể thay đổi. Cần chuẩn bị owner/mode của thư mục nguồn trên host.

### Named volume

Named volume có vòng đời độc lập với container:

~~~bash
docker volume create myapp-data
docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Volume thích hợp cho dữ liệu cần giữ qua lần thay container. Tuy nhiên, quyền sở hữu trong volume vẫn phải phù hợp với user chạy ứng dụng. Cần có kế hoạch backup, restore, migration và retention cho dữ liệu quan trọng.

## 10. Permission khi mount volume và bind mount

Một lỗi phổ biến là Dockerfile tạo thư mục với owner 10001, nhưng khi chạy lại mount một volume hoặc bind mount vào đúng đường dẫn đó. Mount có thể làm nội dung trong image tại đường dẫn đích không còn được nhìn thấy, và quyền truy cập phụ thuộc dữ liệu của mount.

Với bind mount:

- Kiểm tra owner/group của thư mục host.
- Đối chiếu UID/GID của tiến trình container.
- Kiểm tra mode bits, ACL và chính sách bảo mật của host.
- Không mặc định username bên trong container có cùng UID với username trên host.

Với named volume:

- Volume mới có thể được khởi tạo từ nội dung thư mục trong image tùy hành vi Docker và cấu hình mount.
- Volume đã có dữ liệu giữ lại owner/mode hiện tại.
- Không nên giả định mỗi lần mount volume Docker sẽ tự sửa quyền theo USER trong Dockerfile.
- Có thể cần quy trình khởi tạo quyền riêng, nhưng tránh chạy container với quyền root rộng hơn mức cần thiết chỉ để thay owner.

Trong môi trường rootless Docker hoặc user namespace remapping, UID/GID bên trong container có thể được ánh xạ sang UID/GID khác trên host. Khi điều tra permission, cần xem cả danh tính bên trong container và cách runtime ánh xạ ra host.

## 11. Home directory và các file cấu hình runtime

Nhiều thư viện ghi cache hoặc cấu hình vào home directory. Nếu Dockerfile chuyển sang user không đặc quyền nhưng không tạo home directory hoặc không đặt HOME, ứng dụng có thể:

- Không tìm thấy đường dẫn home.
- Không tạo được cache hoặc file cấu hình.
- Ghi vào vị trí mặc định không mong muốn.
- Thất bại khi thư viện cố tạo thư mục con.

Ví dụ:

~~~dockerfile
RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp
ENV HOME=/home/myapp
USER 10001:10001
~~~

Nếu ứng dụng không cần ghi vào home, có thể đặt home thành một vị trí chỉ đọc hoặc cấu hình cache vào thư mục riêng. Không nên cấp quyền ghi toàn bộ /home hoặc /root chỉ để giải quyết một lỗi thư viện.

Secret và credential cần được cấp bằng cơ chế phù hợp theo runtime hoặc nền tảng, không nên lưu trong home directory của image. Nếu ứng dụng cần file cấu hình nhạy cảm, dùng secret mount hoặc secret manager và kiểm soát quyền đọc.

## 12. Log và dữ liệu chẩn đoán

Trong container, cách đơn giản để thu thập log là ghi ra stdout và stderr. Docker logging driver hoặc nền tảng điều phối có thể thu thập các luồng này.

Nếu ứng dụng bắt buộc ghi log ra file:

- Chọn một thư mục log riêng.
- Cấp quyền ghi cho đúng UID/GID.
- Quy định cách rotate và giới hạn dung lượng.
- Mount volume hoặc dùng log collector nếu cần giữ file.
- Tránh ghi log vào thư mục mã nguồn hoặc root filesystem chỉ đọc.

File crash dump, profile hoặc trace cũng cần được phân loại. Một số file chỉ cần trong thời gian điều tra; một số khác phải được giữ để phân tích sau khi container kết thúc. Hãy chọn tmpfs, volume hoặc cơ chế thu thập artifact theo yêu cầu đó.

## 13. Thực hành: chạy ứng dụng với các đường dẫn ghi được kiểm soát

Giả sử ứng dụng cần:

- Đọc mã từ /app.
- Tạo file tạm trong /tmp/myapp.
- Ghi dữ liệu nghiệp vụ trong /var/lib/myapp.
- Chạy bằng UID/GID 10001.

Dockerfile minh họa:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0700 /tmp/myapp \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp

ENV TMPDIR=/tmp/myapp
ENV APP_DATA_DIR=/var/lib/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

Build image:

~~~bash
docker build -t myapp:1.0 .
~~~

Chạy với root filesystem chỉ đọc và mount dữ liệu:

~~~bash
docker volume create myapp-data
docker run -d \
  --name myapp \
  --read-only \
  --tmpfs /tmp/myapp:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Trong môi trường thực tế, cần bảo đảm volume myapp-data có quyền ghi phù hợp với UID/GID 10001. Nếu volume đã tồn tại và owner không đúng, cần xử lý dữ liệu và quyền theo quy trình an toàn trước khi chạy ứng dụng.

Kiểm tra user và các đường dẫn:

~~~bash
docker exec myapp id
docker exec myapp sh -c 'printf test > "$TMPDIR/probe"'
docker exec myapp sh -c 'printf test > "$APP_DATA_DIR/probe"'
~~~

Các lệnh kiểm tra cần shell trong image. Nếu image runtime không có shell, hãy dùng công cụ chẩn đoán riêng hoặc thêm một target debug có công cụ cần thiết. Không cần thêm shell vào image production chỉ để phục vụ một lần kiểm tra.

Kiểm tra dữ liệu có được giữ sau khi thay container:

~~~bash
docker rm -f myapp
docker run -d \
  --name myapp \
  --read-only \
  --tmpfs /tmp/myapp:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

File trong /var/lib/myapp nằm trên named volume nên có thể còn sau khi thay container. File trong /tmp/myapp thuộc tmpfs và không được xem là dữ liệu bền vững.

## 14. Phương pháp tìm lỗi permission

Khi ứng dụng báo Permission denied hoặc Read-only file system, hãy kiểm tra theo thứ tự:

1. Đọc log để xác định chính xác đường dẫn đang được ghi.
2. Xác định UID/GID thực tế của tiến trình.
3. Kiểm tra owner, group và mode của thư mục đích.
4. Kiểm tra đường dẫn có phải mount point không và mount là read-only hay read-write.
5. Xác định dữ liệu cần tạm thời hay cần giữ lâu dài.
6. Kiểm tra TMPDIR, HOME, working directory và cấu hình framework.
7. Kiểm tra user namespace, rootless mode, ACL hoặc chính sách bảo mật nếu permission thông thường có vẻ đúng.
8. Chạy lại đúng chức năng gây lỗi sau khi thay đổi cấu hình.

Một số lệnh chẩn đoán:

~~~bash
docker inspect --format '{{.Config.User}}' myapp
docker inspect --format '{{json .Mounts}}' myapp
docker exec myapp id
docker exec myapp ls -ld /tmp /tmp/myapp /var/lib/myapp
docker exec myapp printenv HOME TMPDIR APP_DATA_DIR
~~~

Các lệnh docker exec chỉ dùng được khi container đang chạy và image có các công cụ tương ứng. Nếu container đã dừng, dùng docker inspect, docker logs hoặc tạo môi trường debug phù hợp.

## 15. Những nhầm lẫn thường gặp

**“Container có writable layer nên ứng dụng có thể ghi ở mọi nơi.”** Quyền ghi còn phụ thuộc owner, permission, mount và trạng thái read-only của filesystem.

**“/tmp luôn được giữ qua lần restart.”** /tmp là nơi chứa dữ liệu tạm. Dữ liệu có thể bị dọn hoặc mất khi container bị xóa, đặc biệt khi mount tmpfs.

**“/var/tmp luôn là volume bền vững.”** Tên thư mục không quyết định vòng đời dữ liệu. Nếu nằm trong writable layer, dữ liệu vẫn gắn với container.

**“Đặt USER là đủ để ứng dụng chạy được.”** Cần chuẩn bị home directory, thư mục tạm và các đường dẫn ghi với owner/mode phù hợp trước khi chuyển user.

**“COPY --chown làm volume được mount sau đó có cùng owner.”** COPY --chown chỉ đặt owner cho file trong image. Bind mount hoặc volume có dữ liệu riêng và có thể che khuất nội dung tại đường dẫn đích.

**“Dùng chmod 777 giải quyết permission an toàn.”** Quyền mở rộng cho mọi user làm tăng rủi ro. Hãy cấp quyền cho UID/GID hoặc group cần thiết.

**“--read-only làm ứng dụng không thể ghi bất kỳ dữ liệu nào.”** Root filesystem chỉ đọc, nhưng các mount được cấu hình read-write như tmpfs hoặc volume vẫn có thể ghi.

**“tmpfs là nơi lưu dữ liệu lâu dài.”** tmpfs phù hợp với dữ liệu tạm và tiêu thụ tài nguyên bộ nhớ. Dữ liệu cần giữ phải được đặt trên volume hoặc hệ thống lưu trữ bền vững.

## 16. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Ứng dụng chạy bằng UID 10001 nhưng không tạo được file trong /var/lib/app. Cần kiểm tra những thuộc tính nào của thư mục?
2. Một ứng dụng ghi file upload tạm vào /tmp, sau đó chuyển file sang /var/lib/app. Nên mount hai đường dẫn này bằng cơ chế nào nếu file upload chỉ cần tồn tại trong thời gian xử lý còn dữ liệu cuối phải được giữ?
3. Dockerfile tạo /var/lib/app với owner 10001, nhưng khi chạy bind mount từ host vào cùng đường dẫn thì ứng dụng bị permission denied. Vì sao?
4. Vì sao TMPDIR cần khớp với đường dẫn tmpfs được mount?
5. Ứng dụng chạy tốt khi root filesystem ghi được nhưng lỗi với --read-only. Cách nào giúp xác định các đường dẫn còn cần ghi?
6. Một container bị xóa rồi tạo lại. Dữ liệu nào có thể còn trong named volume và dữ liệu nào mất nếu chỉ nằm trong writable layer hoặc tmpfs?
7. Khi dùng rootless Docker hoặc user namespace remapping, vì sao UID/GID hiển thị trong container có thể khác cách host nhìn thấy owner?
8. Vì sao không nên dùng chmod 777 cho toàn bộ thư mục ứng dụng để xử lý lỗi permission?

## 17. Ghi nhớ

- Phân loại file tạm, runtime state, cache, log và dữ liệu nghiệp vụ theo vòng đời trước khi chọn đường dẫn ghi.
- /tmp, /var/tmp, /run và /var/cache có mục đích khác nhau; tên thư mục không tự quyết định dữ liệu có bền vững hay không.
- Kiểm tra TMPDIR, HOME, working directory và cấu hình riêng của runtime/framework để xác định vị trí ứng dụng ghi file.
- UID/GID, owner, group, mode và mount options phải cho phép đúng user ứng dụng ghi vào đúng đường dẫn.
- Tạo thư mục và đặt owner/mode trong Dockerfile trước khi chuyển sang user không đặc quyền; chỉ cấp quyền ghi tối thiểu cần thiết.
- Dùng tmpfs cho dữ liệu tạm, volume cho dữ liệu cần giữ và bind mount khi host quản lý đường dẫn nguồn.
- --read-only khóa root filesystem nhưng các mount read-write vẫn có thể ghi; cần kiểm tra quyền và vòng đời dữ liệu của từng mount.
