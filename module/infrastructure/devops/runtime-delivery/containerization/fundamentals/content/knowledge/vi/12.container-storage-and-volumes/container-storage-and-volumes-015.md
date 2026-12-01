# Thực hành thay container ứng dụng mà vẫn bảo toàn dữ liệu trên volume

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, container là đơn vị chạy có thể được tạo mới, dừng hoặc thay thế trong quá trình phát hành. Dữ liệu nghiệp vụ cần tồn tại qua những lần thay đổi đó phải được lưu ở một nơi có vòng đời độc lập với container. Named volume là một lựa chọn phổ biến: image cung cấp chương trình, container cung cấp tiến trình và cấu hình chạy, còn volume giữ dữ liệu.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học hướng dẫn thay container ứng dụng bằng image mới trong khi tiếp tục sử dụng volume cũ, xác minh dữ liệu sau khi thay thế, sao lưu và khôi phục volume, cũng như tránh các thao tác có thể xóa dữ liệu ngoài ý muốn.

Sau bài học, người học có thể:

- Phân biệt vòng đời của image, container và volume.
- Tạo named volume và gắn volume vào đúng đường dẫn dữ liệu của ứng dụng.
- Dừng, xóa và tạo lại container mà vẫn giữ dữ liệu trên named volume.
- Cập nhật image hoặc cấu hình container mà không tạo nhầm volume mới.
- Thực hiện quy trình tương ứng bằng Docker CLI và Docker Compose.
- Sao lưu, khôi phục và xác minh dữ liệu trong volume.
- Lập kế hoạch migration schema, rollback và bảo trì dữ liệu khi phát hành phiên bản mới.
- Nhận biết các lệnh có thể xóa volume và dữ liệu bên trong.

## 1. Tách image, container và volume

Image, container và volume có vòng đời khác nhau:

- **Image** chứa filesystem nền, layer và metadata cần để tạo container. Image thường được thay khi phát hành phiên bản ứng dụng mới.
- **Container** là một instance được tạo từ image, có cấu hình runtime và writable layer riêng. Container có thể bị dừng, xóa và tạo lại.
- **Volume** lưu dữ liệu bên ngoài writable layer của container. Named volume có thể tiếp tục được gắn vào container mới sau khi container cũ bị xóa.

~~~mermaid
flowchart TD
    I1["Image phiên bản 1"] --> C1["Container phiên bản 1"]
    I2["Image phiên bản 2"] --> C2["Container phiên bản 2"]
    V["Named volume: dữ liệu ứng dụng"]
    C1 <--> V
    C2 <--> V
    C1 -. "dừng và xóa" .-> X["Container cũ được loại bỏ"]
~~~

Khi container phiên bản 1 được thay bằng container phiên bản 2, hai container có thể lần lượt gắn cùng một named volume. Dữ liệu vẫn ở volume trong khi writable layer của container cũ không còn được sử dụng.

Điều này chỉ đúng với dữ liệu thực sự được ghi vào volume. Nếu ứng dụng ghi dữ liệu vào một thư mục không được mount, dữ liệu đó nằm trong writable layer và sẽ mất khi container bị xóa.

## 2. Chọn đường dẫn lưu dữ liệu trong ứng dụng

Trước khi thay container, cần xác định ứng dụng ghi dữ liệu ở đâu. Ví dụ:

| Loại dữ liệu | Đường dẫn ví dụ | Cách lưu trữ |
|---|---|---|
| Database file | /var/lib/myapp | Named volume hoặc storage chuyên dụng |
| File người dùng tải lên | /srv/myapp/uploads | Named volume hoặc object storage |
| File tạm | /tmp/myapp | tmpfs hoặc vùng tạm có thể tái tạo |
| Cache | /var/cache/myapp | Cache có thể tái tạo, volume nếu cần |
| Log | stdout/stderr hoặc /var/log/myapp | Logging driver hoặc volume/log service |
| Cấu hình môi trường | /etc/myapp | Config mount hoặc cấu hình triển khai |

Không nên coi mọi thư mục ghi được là dữ liệu cần bảo toàn. Cache và file tạm có thể tạo lại; database và file người dùng cần quy trình lưu trữ, backup và phục hồi riêng.

Giả sử ứng dụng ghi dữ liệu nghiệp vụ vào /var/lib/myapp. Đây sẽ là mount point của named volume. Khi container mới được tạo, Docker gắn lại volume vào đúng đường dẫn đó để ứng dụng đọc dữ liệu cũ và tiếp tục ghi dữ liệu mới.

## 3. Named volume khác writable layer như thế nào?

Nếu không khai báo mount, dữ liệu ứng dụng ghi vào filesystem của container sẽ nằm trong writable layer:

~~~bash
docker run -d --name app-no-volume myapp:1.0
~~~

Nếu ứng dụng ghi vào /var/lib/myapp nhưng đường dẫn này không được mount, dữ liệu nằm trong writable layer. Xóa container sẽ loại bỏ layer đó.

Với named volume:

~~~bash
docker volume create myapp-data

docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Docker quản lý volume có tên myapp-data. Khi container bị xóa, volume vẫn tồn tại cho tới khi có thao tác xóa volume riêng. Container khác có thể mount lại cùng volume.

Nên dùng cú pháp --mount khi muốn thể hiện rõ loại mount, source và destination. Cú pháp -v myapp-data:/var/lib/myapp cũng hợp lệ cho named volume, nhưng cần phân biệt rõ tên volume với đường dẫn bind mount.

## 4. Tạo named volume và kiểm tra trước khi dùng

Tạo volume:

~~~bash
docker volume create myapp-data
~~~

Liệt kê volume:

~~~bash
docker volume ls
~~~

Xem thông tin chi tiết:

~~~bash
docker volume inspect myapp-data
~~~

Thông tin inspect có thể cho biết driver, tên volume, mountpoint mà Docker quản lý và labels. Trên Docker Desktop, mountpoint thực tế có thể nằm trong môi trường Linux do Desktop quản lý, không nhất thiết là một đường dẫn có thể thao tác trực tiếp từ host.

Trước khi gắn volume, xác định:

- Tên volume sẽ được tái sử dụng ở các lần triển khai.
- Đường dẫn destination mà ứng dụng thực sự dùng.
- User và group chạy ứng dụng.
- Volume mới hay volume đã có dữ liệu.
- Quyền truy cập và chính sách backup.

Nếu tên volume bị thay đổi, container mới có thể nhận một volume rỗng khác. Vì vậy, tên volume là một phần quan trọng của cấu hình triển khai.

## 5. Thực hành thay container bằng Docker CLI

Ví dụ sau mô phỏng hai phiên bản ứng dụng dùng cùng một named volume. Image Alpine được dùng làm tiến trình minh họa để tập trung vào vòng đời container và volume.

### Bước 1: Tạo volume

~~~bash
docker volume create app-data
~~~

### Bước 2: Tạo container phiên bản đầu và ghi dữ liệu

~~~bash
docker run -d \
  --name app-v1 \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.20 \
  sh -c 'printf "record created by version 1\n" > /data/record.txt; exec sleep 3600'
~~~

Lệnh tạo container nền, mount app-data vào /data, ghi một dòng vào file rồi giữ tiến trình chạy. Trong ứng dụng thực tế, thao tác ghi này do ứng dụng thực hiện.

Đọc dữ liệu:

~~~bash
docker exec app-v1 cat /data/record.txt
~~~

### Bước 3: Dừng và xóa container cũ

~~~bash
docker stop app-v1
docker rm app-v1
~~~

Lệnh docker rm ở đây không có tùy chọn -v. Named volume app-data vẫn tồn tại. Writable layer của container app-v1 bị loại bỏ, nhưng file record.txt nằm trong volume.

### Bước 4: Tạo container phiên bản mới với cùng volume

~~~bash
docker run --rm \
  --name app-v2 \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 \
  cat /data/record.txt
~~~

Container phiên bản mới đọc được file do phiên bản trước tạo ra. Image đã thay đổi từ Alpine 3.20 sang 3.21, còn named volume vẫn là app-data.

### Bước 5: Kiểm tra volume sau khi thay container

~~~bash
docker volume inspect app-data
docker volume ls
~~~

Có thể tạo thêm một container kiểm tra tạm thời để đọc nội dung:

~~~bash
docker run --rm \
  --mount type=volume,src=app-data,dst=/data,readonly \
  alpine:3.21 \
  cat /data/record.txt
~~~

Mount ở chế độ chỉ đọc giúp xác minh dữ liệu mà không cho container kiểm tra sửa nội dung volume.

## 6. Vì sao không được nhầm named volume với anonymous volume?

Named volume có tên do người triển khai chỉ định:

~~~bash
docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Anonymous volume được tạo mà không đặt tên rõ ràng:

~~~bash
docker run -d \
  --name app \
  -v /var/lib/myapp \
  myapp:1.0
~~~

Docker cấp một tên định danh cho anonymous volume. Nếu không ghi nhận tên đó, việc tìm và gắn lại đúng volume ở lần triển khai sau sẽ khó hơn.

Với named volume, có thể tham chiếu ổn định bằng tên myapp-data. Đây là lựa chọn phù hợp cho dữ liệu cần giữ qua các lần thay container.

Một số lệnh có hành vi khác nhau đối với named và anonymous volume:

- docker rm container xóa container nhưng không xóa named volume.
- docker rm -v container yêu cầu xóa anonymous volume gắn với container; named volume không bị xóa theo cách này.
- docker run --rm tự dọn container và các anonymous volume gắn với nó khi container kết thúc; không dùng anonymous volume cho dữ liệu cần giữ lâu dài nếu chưa có quy trình quản lý rõ ràng.

Đối với dữ liệu quan trọng, hãy dùng named volume và quản lý vòng đời của nó như một tài nguyên độc lập.

## 7. Thay container bằng image mới nhưng giữ nguyên volume

Trong một đợt phát hành, có thể thay đổi:

- Image tag hoặc digest.
- Biến môi trường.
- Command và entrypoint.
- Resource limits.
- Network, port mapping và health check.
- Secret/config mount.

Named volume vẫn được giữ nếu cấu hình mới gắn đúng volume cũ.

Ví dụ:

~~~bash
docker stop myapp
docker rm myapp

docker run -d \
  --name myapp \
  --restart unless-stopped \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  -p 8080:8080 \
  myapp:2.0
~~~

Trong quy trình thật, cần lưu lại cấu hình cũ và kiểm tra image mới trước khi chuyển traffic. Không nên thay container khi ứng dụng vẫn đang ghi dữ liệu nếu thao tác dừng không bảo đảm trạng thái dữ liệu nhất quán.

Nếu cần giảm downtime, có thể tạo container mới trên một cổng hoặc network riêng, kiểm tra readiness, sau đó chuyển traffic. Tuy nhiên, hai phiên bản không nên đồng thời ghi cùng một volume nếu ứng dụng hoặc database không hỗ trợ truy cập đồng thời và tương thích dữ liệu.

## 8. Thay container bằng Docker Compose

Compose giúp mô tả service và named volume trong cùng một file cấu hình.

Ví dụ compose.yaml:

~~~yaml
services:
  app:
    image: myapp:1.0
    container_name: myapp
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/myapp
    restart: unless-stopped

volumes:
  app-data:
~~~

Compose tạo named volume theo project name và volume key. Nếu project có tên demo, tên thực tế thường là demo_app-data. Dùng cùng project name và cấu hình volume giúp các lần triển khai tham chiếu lại cùng volume.

Khởi động:

~~~bash
docker compose up -d
~~~

Kiểm tra:

~~~bash
docker compose ps
docker volume ls
docker inspect myapp
~~~

### Cập nhật image

Thay tag image trong Compose:

~~~yaml
services:
  app:
    image: myapp:2.0
    container_name: myapp
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/myapp
    restart: unless-stopped

volumes:
  app-data:
~~~

Sau khi image myapp:2.0 đã có trên máy hoặc registry sẵn sàng truy cập, chạy:

~~~bash
docker compose up -d
~~~

Compose nhận biết thay đổi cấu hình/image và tạo lại container khi cần. Volume được giữ nếu service vẫn mount cùng volume trong cùng project.

Nếu image được build lại tại chỗ nhưng tag không đổi, Compose có thể cần build/pull lại image hoặc ép tạo lại container theo mục tiêu triển khai:

~~~bash
docker compose build app
docker compose up -d --force-recreate app
~~~

--force-recreate buộc tạo lại container; nó không có nghĩa là xóa named volume. Cần xác minh cấu hình volume trước khi chạy lệnh.

### Dừng stack và giữ dữ liệu

~~~bash
docker compose down
~~~

Lệnh này xóa container và network do Compose quản lý nhưng giữ named volume mặc định. Có thể chạy docker compose up -d sau đó để tạo lại container và gắn volume.

Không dùng lệnh sau nếu muốn giữ dữ liệu:

~~~bash
docker compose down -v
~~~

Tùy chọn -v yêu cầu Compose xóa các named volume được khai báo trong cấu hình cùng anonymous volume gắn với container. Volume ngoài được khai báo external có quy tắc vòng đời riêng. Trước khi chạy lệnh cleanup, phải xác minh chính xác volume nào sẽ bị xóa.

## 9. Giữ ổn định tên volume giữa các lần triển khai Compose

Compose thường thêm project name vào trước volume name. Vì vậy, hai thư mục hoặc hai project name khác nhau có thể tạo hai volume khác nhau dù cùng khai báo key app-data.

Có thể xem tên volume thực tế:

~~~bash
docker compose config
docker volume ls
~~~

Nếu cần dùng tên volume cố định giữa nhiều lần triển khai, có thể khai báo tên rõ ràng:

~~~yaml
volumes:
  app-data:
    name: myapp-production-data
~~~

Hoặc khai báo volume đã được quản lý bên ngoài Compose:

~~~yaml
volumes:
  app-data:
    external: true
    name: myapp-production-data
~~~

Trong trường hợp external, volume phải được tạo trước:

~~~bash
docker volume create myapp-production-data
~~~

Compose sẽ dùng volume có sẵn và không quản lý việc tạo/xóa nó như volume nội bộ thông thường. Cách này hữu ích khi dữ liệu có vòng đời độc lập với stack, nhưng cần quản lý quyền và backup riêng.

## 10. Volume mới, volume cũ và hành vi copy-up

Khi mount một named volume rỗng vào một thư mục đã có dữ liệu trong image, Docker mặc định có thể sao chép nội dung ban đầu của thư mục image vào volume. Đây là cơ chế copy-up.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /var/lib/myapp \
    && printf "initial seed\n" > /var/lib/myapp/seed.txt
~~~

Nếu volume mới được gắn vào /var/lib/myapp, file seed.txt có thể được sao chép vào volume. Nhưng khi volume đã có dữ liệu, nội dung trong image không tự động ghi đè dữ liệu volume.

Điều này quan trọng khi thay image:

- Image mới có thể chứa file mặc định hoặc cấu trúc thư mục mới.
- Volume cũ tiếp tục cung cấp nội dung tại mount point.
- Nội dung trong image ở đúng mount point bị che khuất bởi volume.
- Việc thay đổi file seed trong image không tự động cập nhật file đã có trong volume.

Nếu cần cập nhật dữ liệu khởi tạo hoặc schema, hãy dùng migration có chủ đích thay vì kỳ vọng copy-up chạy lại trên volume đã tồn tại.

## 11. Sao lưu volume trước khi thay container

Trước khi nâng cấp ứng dụng hoặc database, nên có bản backup có thể khôi phục. Với ứng dụng ghi liên tục, cần bảo đảm dữ liệu nhất quán.

Các lựa chọn:

- Dừng ứng dụng trước khi sao lưu.
- Dùng chế độ maintenance hoặc snapshot nhất quán của storage driver.
- Dùng công cụ backup riêng của database, ví dụ dump hoặc physical backup theo tài liệu database.
- Sao lưu volume khi ứng dụng đã flush dữ liệu và không còn ghi.

Không phải mọi filesystem archive đều tạo ra backup nhất quán của database đang hoạt động. Với database, ưu tiên cơ chế backup được database hỗ trợ.

### Backup volume bằng container helper

Ví dụ dưới đây giả định ứng dụng đã dừng ghi và named volume tên myapp-data:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=myapp-data,dst=/data,readonly \
  --mount type=bind,src="$PWD",dst=/backup \
  alpine:3.21 \
  tar -czpf /backup/myapp-data-backup.tar.gz -C /data .
~~~

Container helper mount volume ở chế độ chỉ đọc và ghi archive vào thư mục hiện tại của host. Tùy chọn -p của tar giữ permission; chạy helper bằng root hỗ trợ bảo toàn owner/group trong archive trên Linux.

Tính checksum:

~~~bash
sha256sum myapp-data-backup.tar.gz > myapp-data-backup.tar.gz.sha256
sha256sum -c myapp-data-backup.tar.gz.sha256
~~~

Lưu backup ở vị trí khác với máy/container đang vận hành nếu yêu cầu khôi phục sau sự cố host. Một bản archive nằm trên cùng ổ đĩa không bảo vệ khỏi hỏng ổ hoặc mất máy.

### Khôi phục volume

Chỉ khôi phục vào volume đích đã được xác định rõ. Ví dụ tạo volume mới:

~~~bash
docker volume create myapp-data-restore
~~~

Giải nén backup vào volume mới:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=myapp-data-restore,dst=/data \
  --mount type=bind,src="$PWD",dst=/backup,readonly \
  alpine:3.21 \
  tar -xzpf /backup/myapp-data-backup.tar.gz -C /data
~~~

Kiểm tra file và owner trong volume khôi phục trước khi gắn vào ứng dụng:

~~~bash
docker run --rm \
  --mount type=volume,src=myapp-data-restore,dst=/data,readonly \
  alpine:3.21 \
  ls -lan /data
~~~

Không giải nén backup vào volume production đang được ứng dụng sử dụng. Khôi phục có thể ghi đè hoặc trộn dữ liệu cũ/mới. Hãy dùng volume đích riêng, xác minh xong rồi mới chuyển ứng dụng sang volume đó.

## 12. Quyền truy cập volume sau khi thay container

Container mới có thể chạy bằng UID/GID khác phiên bản cũ. Khi đó, volume vẫn giữ owner/mode hiện tại và ứng dụng mới có thể gặp lỗi permission denied.

Ví dụ:

~~~dockerfile
USER 10001:10001
~~~

Nếu volume có thư mục gốc thuộc UID 1000 với mode 0750, user 10001 có thể không ghi được. Trước khi triển khai, cần:

- Xác định UID/GID của ứng dụng mới.
- Kiểm tra owner/group và mode trong volume.
- Kiểm tra supplementary groups, ACL và user namespace mapping.
- Chuẩn bị migration quyền nếu UID/GID thay đổi.
- Thử đọc/ghi bằng đúng user của ứng dụng.

Không chạy chown -R trên volume production một cách tự động ở mọi lần khởi động. Thao tác này có thể tốn thời gian, gây I/O lớn, thay đổi quyền dữ liệu không liên quan hoặc thất bại trên một số loại storage.

## 13. Migration dữ liệu và tương thích giữa các phiên bản

Giữ nguyên volume không có nghĩa image mới luôn đọc được dữ liệu cũ. Ứng dụng có thể thay đổi schema, định dạng file hoặc cấu trúc thư mục.

Trước khi thay container, cần xác định:

- Phiên bản mới có tự chạy migration khi khởi động không?
- Migration có thể chạy lại an toàn không?
- Có cần dừng toàn bộ writer trước migration không?
- Schema mới có tương thích với phiên bản cũ không?
- Có thể rollback binary mà không rollback dữ liệu không?
- Có backup đã được kiểm tra khả năng restore không?

### Migration tương thích ngược

Một chiến lược an toàn hơn là mở rộng schema trước, phát hành ứng dụng tương thích với cả cấu trúc cũ và mới, chuyển dữ liệu, rồi mới loại bỏ cấu trúc cũ ở một release sau. Cách này giúp giảm rủi ro khi phải quay lại phiên bản ứng dụng trước.

### Rollback không chỉ là quay lại image cũ

Nếu image mới đã thay đổi schema theo hướng không tương thích ngược, chạy lại image cũ trên cùng volume có thể thất bại hoặc làm hỏng dữ liệu. Rollback cần bao gồm cả quyết định về dữ liệu:

- Khôi phục backup trước migration.
- Chạy migration ngược nếu ứng dụng hỗ trợ và đã được kiểm chứng.
- Giữ image cũ tương thích với schema mới.
- Dùng chiến lược expand/contract để tránh thay đổi phá vỡ tương thích ngay lập tức.

Không xóa volume khi rollback. Volume là dữ liệu cần được bảo vệ trong suốt quy trình.

## 14. Dừng ứng dụng an toàn trước khi thay container

Khi container bị dừng đột ngột, ứng dụng có thể chưa flush buffer hoặc hoàn tất transaction. Cần cấu hình thời gian shutdown và xử lý tín hiệu phù hợp.

Docker gửi tín hiệu dừng tới tiến trình chính của container. Ứng dụng nên xử lý SIGTERM để:

- Ngừng nhận request hoặc job mới.
- Hoàn tất hoặc hủy an toàn công việc đang chạy.
- Commit/rollback transaction.
- Flush dữ liệu và đóng file.
- Đóng kết nối database và message broker.

Có thể cấu hình thời gian chờ:

~~~bash
docker stop --time 30 myapp
~~~

Sau thời gian chờ, Docker có thể gửi SIGKILL nếu tiến trình chưa kết thúc. Thời gian phù hợp phụ thuộc ứng dụng và workload. Nếu entrypoint dùng shell wrapper, cần bảo đảm tín hiệu được chuyển tiếp tới tiến trình ứng dụng, thường bằng exec.

Không nên dùng docker kill như bước mặc định khi triển khai ứng dụng có dữ liệu đang ghi.

## 15. Những lệnh cần cẩn trọng vì có thể xóa dữ liệu

| Lệnh | Tác động | Cần kiểm tra |
|---|---|---|
| docker rm app | Xóa container; named volume vẫn giữ | Container có ghi dữ liệu ngoài volume không |
| docker rm -v app | Yêu cầu xóa anonymous volume gắn với container | Volume có phải anonymous và có dữ liệu cần giữ không |
| docker volume rm myapp-data | Xóa named volume được chỉ định | Đã backup và xác định đúng volume chưa |
| docker compose down | Xóa container và network của project; giữ named volume mặc định | Cấu hình project và volume đang dùng |
| docker compose down -v | Xóa volume được Compose quản lý trong phạm vi lệnh | Có chắc chắn muốn xóa dữ liệu không |
| docker volume prune | Xóa volume không được container sử dụng theo phạm vi prune | Có volume tạm thời đang chờ tái sử dụng không |

Đặc biệt, không dùng docker compose down -v hoặc docker volume prune như bước cleanup mặc định trong pipeline phát hành. Một volume đang không được gắn vào container có thể vẫn chứa dữ liệu cần cho lần triển khai tiếp theo hoặc phục hồi.

## 16. Thực hành: thay phiên bản ứng dụng bằng Compose

Giả sử ứng dụng ghi dữ liệu vào /var/lib/myapp. Tạo file compose.yaml:

~~~yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo version-1 >> /var/lib/myapp/releases.txt; exec sleep 3600"]
    volumes:
      - app-data:/var/lib/myapp

volumes:
  app-data:
~~~

Khởi chạy:

~~~bash
docker compose up -d
docker compose exec app cat /var/lib/myapp/releases.txt
~~~

Ghi nhận tên volume thực tế:

~~~bash
docker volume ls
~~~

Thay image và command thành phiên bản 2:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo version-2 >> /var/lib/myapp/releases.txt; exec sleep 3600"]
    volumes:
      - app-data:/var/lib/myapp

volumes:
  app-data:
~~~

Tạo lại container:

~~~bash
docker compose up -d --force-recreate
docker compose exec app cat /var/lib/myapp/releases.txt
~~~

File phải có cả dòng version-1 và version-2, vì container mới dùng lại named volume cũ. Kiểm tra mount:

~~~bash
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q app)"
~~~

Cuối bài thực hành, có thể dừng stack:

~~~bash
docker compose down
~~~

Named volume vẫn còn. Có thể khởi động lại bằng docker compose up -d và kiểm tra dữ liệu lần nữa. Không thêm -v nếu mục tiêu là giữ dữ liệu.

## 17. Xác minh sau khi thay container

Không chỉ kiểm tra container mới ở trạng thái running. Cần xác minh dữ liệu và khả năng ứng dụng sử dụng dữ liệu.

Checklist xác minh:

1. Container mới dùng đúng image tag/digest đã dự kiến.
2. Mount source là đúng named volume cũ.
3. Destination trùng với đường dẫn dữ liệu của ứng dụng.
4. Owner, group và permission phù hợp với UID/GID mới.
5. Ứng dụng đọc được dữ liệu đã tồn tại.
6. Một thao tác ghi thử hoặc giao dịch kiểm thử hoàn tất thành công.
7. Dữ liệu mới vẫn còn sau khi container được tạo lại lần nữa.
8. Log không có lỗi migration, permission hoặc corruption.
9. Backup gần nhất có thể đọc và quy trình restore đã được kiểm tra.

Có thể dùng các lệnh:

~~~bash
docker compose ps
docker compose logs --tail=100 app
docker volume inspect myapp-data
docker inspect --format '{{json .Mounts}}' myapp
~~~

Nếu dùng tên volume do Compose tự tạo, hãy lấy tên thực tế từ docker volume ls hoặc cấu hình đã resolve bằng docker compose config.

## 18. Những nhầm lẫn thường gặp

**“Xóa container sẽ xóa named volume.”** Xóa container không tự xóa named volume. Volume có vòng đời riêng và vẫn tồn tại cho tới khi được xóa bằng thao tác quản lý volume.

**“Restart container là thay container.”** Restart dừng và khởi động lại cùng container, giữ nguyên writable layer. Recreate tạo container mới, thường từ image/cấu hình mới.

**“Chỉ cần dùng cùng mount destination là sẽ dùng lại dữ liệu.”** Cần mount đúng source volume. Hai volume khác nhau gắn vào cùng destination vẫn chứa dữ liệu khác nhau.

**“Volume mới luôn rỗng.”** Docker có thể copy-up nội dung thư mục trong image vào volume mới rỗng. Volume đã có dữ liệu không tự bị image mới ghi đè.

**“Compose down luôn xóa volume.”** docker compose down giữ named volume mặc định. Tùy chọn -v mới yêu cầu xóa các volume do Compose quản lý trong phạm vi lệnh.

**“Dữ liệu đã nằm trong volume thì không cần backup.”** Volume vẫn có thể bị xóa, hỏng, ghi sai hoặc bị migration làm thay đổi. Cần backup và kiểm tra restore.

**“Rollback chỉ cần đổi image về tag cũ.”** Image cũ có thể không tương thích schema đã được phiên bản mới thay đổi. Rollback phải tính cả trạng thái dữ liệu.

**“Volume được gắn đúng thì ứng dụng chắc chắn ghi được.”** UID/GID, owner, mode, ACL và chính sách bảo mật vẫn có thể chặn truy cập.

## 19. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Container phiên bản 1 ghi file vào /var/lib/app, đường dẫn này được mount bằng named volume app-data. Sau khi xóa container và tạo container phiên bản 2 với cùng volume, vì sao file vẫn còn?
2. Điều gì xảy ra nếu container mới mount nhầm một volume khác vào cùng destination?
3. Phân biệt docker stop/docker start với docker rm rồi docker run khi thay image.
4. Vì sao docker compose down giữ dữ liệu nhưng docker compose down -v có thể xóa dữ liệu?
5. Một volume cũ có owner 1000:1000, còn image mới chạy UID 10001. Cần làm gì trước khi chuyển traffic?
6. Vì sao không nên backup file database bằng cách tar volume trong khi database vẫn đang ghi nếu không có cơ chế snapshot nhất quán?
7. Image mới thực hiện migration không tương thích ngược. Vì sao chỉ quay lại image cũ có thể không khôi phục ứng dụng?
8. Làm thế nào xác minh volume mới vẫn chứa dữ liệu cũ sau khi Compose recreate service?
9. Khi nào cần dùng init service để chuẩn hóa quyền volume và vì sao không nên chạy chown -R ở mọi lần khởi động?
10. Vì sao named volume nên được đặt tên và quản lý ổn định qua các lần triển khai?

## 20. Ghi nhớ

- Image, container và volume có vòng đời riêng. Thay container không làm mất named volume nếu không xóa volume.
- Gắn cùng named volume vào đúng destination giúp container mới tiếp tục sử dụng dữ liệu của container cũ.
- Dữ liệu nằm trong writable layer không được bảo toàn khi container bị xóa; chỉ dữ liệu đã ghi vào volume hoặc storage độc lập mới có vòng đời riêng.
- Dùng docker rm không kèm -v để xóa container mà giữ named volume; quản lý volume bằng lệnh riêng.
- Trong Compose, docker compose down giữ named volume mặc định; docker compose down -v có thể xóa volume do Compose quản lý.
- Backup phải nhất quán với ứng dụng, có checksum hoặc metadata phù hợp và cần thử restore.
- Kiểm tra UID/GID, owner và permission khi phiên bản mới thay đổi user chạy ứng dụng.
- Migration schema và rollback phải xem xét cả image lẫn dữ liệu; đổi lại image không tự đảo ngược thay đổi trong volume.
- Xác minh source volume, destination, dữ liệu đọc/ghi và log sau mỗi lần recreate.
