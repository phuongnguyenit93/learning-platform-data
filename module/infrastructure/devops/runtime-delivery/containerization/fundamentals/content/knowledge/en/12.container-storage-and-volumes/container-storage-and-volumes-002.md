# Vòng đời dữ liệu khi dừng, xóa hoặc thay thế container

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, cần hiểu dữ liệu nằm ở đâu trước khi dừng, xóa hoặc tạo lại container. Một container có thể chứa dữ liệu trong writable layer của chính nó, trong named volume, anonymous volume, bind mount hoặc tmpfs. Mỗi loại lưu trữ có vòng đời khác nhau, vì vậy cùng một thao tác như `docker stop`, `docker rm` hay `docker compose down` có thể ảnh hưởng rất khác tới dữ liệu.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần biết cách đóng gói và vận hành ứng dụng cùng dữ liệu bền vững. Container có thể được thay thế thường xuyên trong quá trình triển khai, nhưng dữ liệu nghiệp vụ phải có vòng đời độc lập, được backup và phục hồi theo chính sách. Muốn tránh mất dữ liệu, hãy xác định rõ dữ liệu thuộc writable layer hay mount, thao tác nào đang được thực hiện và volume nào sẽ được gắn vào container mới.

## 1. Dữ liệu của container được lưu ở đâu?

Một container thường có filesystem hợp nhất từ image và writable layer riêng. Ngoài ra, runtime có thể gắn thêm volume, bind mount hoặc tmpfs vào các đường dẫn trong container.

### 1.1. Image layers và writable layer

Docker image được tạo từ các layer chỉ đọc. Khi tạo container, Docker bổ sung một writable layer cho container đó. Những thay đổi do tiến trình trong container tạo ra, chẳng hạn ghi file log, cập nhật cache hoặc sửa cấu hình, thường được lưu vào writable layer.

Có thể hình dung:

~~~text
Container
+-----------------------------------------+
| Writable layer của container            |
| - file mới                               |
| - file bị sửa                            |
| - thay đổi runtime                       |
+-----------------------------------------+
| Image layer 3 (read-only)                |
+-----------------------------------------+
| Image layer 2 (read-only)                |
+-----------------------------------------+
| Image layer 1 (read-only)                |
+-----------------------------------------+
~~~

Writable layer tồn tại cùng vòng đời của container. Khi chỉ dừng rồi khởi động lại chính container đó, layer vẫn còn. Khi xóa container, writable layer của nó bị xóa và những thay đổi chỉ nằm ở layer này không còn được giữ lại.

Vì vậy, writable layer phù hợp với dữ liệu tạm, file runtime hoặc dữ liệu có thể tạo lại. Không nên dùng nó làm nơi duy nhất lưu database, file upload hoặc dữ liệu nghiệp vụ cần tồn tại qua lần thay thế container.

### 1.2. Volume và bind mount nằm ngoài writable layer

Khi một volume hoặc bind mount được gắn vào một thư mục, dữ liệu tại đường dẫn đó được lưu ở nguồn mount. Nó có vòng đời độc lập với writable layer của container.

Ví dụ:

~~~bash
docker run -d \
  --name database \
  -v pgdata:/var/lib/postgresql/data \
  postgres:17
~~~

PostgreSQL ghi dữ liệu vào volume tên `pgdata`. Nếu container database bị xóa và một container mới được tạo với cùng volume, dữ liệu vẫn có thể được sử dụng.

Bind mount tương tự về mặt vòng đời nhưng nguồn dữ liệu là đường dẫn trên host:

~~~bash
docker run -d \
  --name api \
  -v /srv/catalog/uploads:/app/uploads \
  example/catalog-api:1.0
~~~

File trong `/srv/catalog/uploads` thuộc filesystem của host. Xóa container không xóa thư mục đó.

### 1.3. tmpfs là dữ liệu tạm trong bộ nhớ

tmpfs mount lưu dữ liệu trong bộ nhớ của host hoặc môi trường Linux chạy Docker. Dữ liệu không được giữ sau khi container dừng hoặc host khởi động lại.

Ví dụ:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/app-cache \
  alpine:3.20 \
  sh -c 'echo temporary > /run/app-cache/state.txt'
~~~

tmpfs phù hợp với file tạm, dữ liệu nhạy cảm cần tránh ghi xuống filesystem bền vững hoặc cache ngắn hạn. Nó không phù hợp với dữ liệu cần phục hồi sau khi container bị dừng.

## 2. Điều gì xảy ra khi dừng container?

Lệnh `docker stop` yêu cầu tiến trình chính của container kết thúc có kiểm soát. Docker thường gửi SIGTERM, chờ trong khoảng thời gian grace period rồi gửi SIGKILL nếu tiến trình chưa dừng.

~~~bash
docker stop database
~~~

Sau khi dừng:

- Container chuyển sang trạng thái exited.
- Writable layer vẫn được giữ vì container vẫn tồn tại.
- Named volume vẫn tồn tại.
- Anonymous volume vẫn gắn với container đã dừng.
- Bind mount vẫn là thư mục hoặc file trên host.
- tmpfs không còn là nơi lưu trữ bền vững; dữ liệu tmpfs mất khi container dừng.

Có thể khởi động lại chính container đó:

~~~bash
docker start database
~~~

Khi khởi động lại, container dùng lại writable layer và các mount đã được cấu hình từ lúc tạo. Nếu volume vẫn còn và không bị thay thế, ứng dụng tiếp tục nhìn thấy dữ liệu cũ.

### 2.1. Stop khác với remove

Hai lệnh có mục đích khác nhau:

~~~bash
docker stop database
docker rm database
~~~

`stop` dừng tiến trình nhưng giữ đối tượng container. `rm` xóa đối tượng container, bao gồm writable layer và metadata của container. Nếu dữ liệu chỉ nằm trong writable layer, dữ liệu đó mất sau khi remove.

Không nên dùng trạng thái exited để kết luận dữ liệu đã mất. Một container exited vẫn có thể giữ writable layer và các volume mount cho tới khi bị xóa.

### 2.2. Restart container

Lệnh:

~~~bash
docker restart database
~~~

thực hiện dừng rồi khởi động lại cùng một container. Nó không tạo container mới. Writable layer và các volume mount tiếp tục được giữ theo cấu hình của container.

Restart có thể hữu ích khi cần khởi động lại tiến trình, nhưng không thay thế backup. Nếu ứng dụng đã ghi dữ liệu sai hoặc filesystem đã hỏng, restart không tự khôi phục dữ liệu về trạng thái trước đó.

## 3. Điều gì xảy ra khi xóa container?

Lệnh xóa container loại bỏ container object và writable layer của nó:

~~~bash
docker rm database
~~~

Nếu container đang chạy, cần dừng trước hoặc dùng tùy chọn force:

~~~bash
docker rm -f database
~~~

Khi container bị xóa:

| Nơi lưu dữ liệu | Kết quả thông thường khi xóa container |
|---|---|
| Writable layer | Bị xóa cùng container |
| Image layers | Vẫn còn nếu image chưa bị xóa |
| Named volume | Vẫn còn |
| Anonymous volume | Vẫn còn nếu không yêu cầu xóa kèm; có thể bị xóa bằng tùy chọn phù hợp |
| Bind mount | Dữ liệu trên host vẫn còn |
| tmpfs | Dữ liệu tạm không được giữ |

Với `docker rm`, tùy chọn `-v` yêu cầu xóa anonymous volume gắn với container. Named volume không bị xóa bởi `docker rm -v`.

Ví dụ:

~~~bash
docker rm -v old-worker
~~~

Lệnh này xóa container và anonymous volume liên quan theo quy tắc của Docker. Nếu container dùng named volume, volume đó vẫn tồn tại.

Điểm quan trọng là lệnh xóa container không đồng nghĩa với lệnh xóa mọi nguồn dữ liệu mà container từng sử dụng. Cần xác định mount type trước khi thao tác.

## 4. Vòng đời của từng loại lưu trữ

### 4.1. Named volume

Named volume có tên do người dùng hoặc hệ thống khai báo. Docker quản lý vị trí lưu trữ và vòng đời volume.

Tạo volume:

~~~bash
docker volume create pgdata
~~~

Gắn volume vào container:

~~~bash
docker run -d \
  --name postgres-one \
  --mount type=volume,source=pgdata,target=/var/lib/postgresql/data \
  postgres:17
~~~

Dừng rồi xóa container:

~~~bash
docker stop postgres-one
docker rm postgres-one
~~~

Volume `pgdata` vẫn tồn tại. Tạo container khác và gắn lại:

~~~bash
docker run -d \
  --name postgres-two \
  --mount type=volume,source=pgdata,target=/var/lib/postgresql/data \
  postgres:17
~~~

Container mới nhìn thấy dữ liệu đã lưu trong volume. Đây là cách thường dùng cho database và dữ liệu ứng dụng cần tồn tại qua các lần triển khai.

Named volume chỉ mất khi bị xóa rõ ràng hoặc bị một thao tác quản lý volume có phạm vi phù hợp xóa đi. Ví dụ:

~~~bash
docker volume rm pgdata
~~~

Không thể xóa volume đang được container sử dụng. Hãy kiểm tra container đang tham chiếu volume trước khi xóa.

### 4.2. Anonymous volume

Anonymous volume được Docker tạo mà không có tên do người dùng chọn. Có thể tạo qua cú pháp volume không chỉ định tên:

~~~bash
docker run -d \
  --name worker \
  -v /var/lib/worker \
  example/worker:1.0
~~~

Docker tạo một volume với định danh ngẫu nhiên và gắn vào `/var/lib/worker`.

Anonymous volume có thể tồn tại sau khi container bị xóa nếu không dùng tùy chọn xóa volume đi kèm. Tuy nhiên, vì không có tên ổn định trong cấu hình, việc tìm và gắn lại đúng volume khi tạo container thay thế khó hơn. Các lệnh tạo lại container thường tạo một anonymous volume mới nếu không được cấu hình để tái sử dụng volume cũ.

Với dữ liệu cần giữ qua nhiều lần thay thế, named volume dễ quản lý và ít nhầm lẫn hơn.

### 4.3. Bind mount

Bind mount gắn một đường dẫn cụ thể trên host vào container:

~~~bash
docker run -d \
  --name web \
  --mount type=bind,source=/srv/web-content,target=/usr/share/nginx/html,readonly \
  nginx:alpine
~~~

Dữ liệu được giữ theo vòng đời của đường dẫn trên host. Xóa hoặc thay thế container không xóa nội dung của thư mục nguồn.

Bind mount phù hợp với:

- Mã nguồn trong môi trường phát triển.
- File cấu hình được quản lý trên host.
- Thư mục upload hoặc dữ liệu cần công cụ host truy cập.
- File cần chia sẻ với một tiến trình bên ngoài Docker.

Cần kiểm soát quyền đọc/ghi, chủ sở hữu file, đường dẫn tuyệt đối và quyền truy cập của tiến trình trong container. Bind mount cũng có thể làm container sửa dữ liệu trên host nếu không gắn ở chế độ chỉ đọc.

### 4.4. tmpfs

tmpfs chỉ lưu dữ liệu tạm trong bộ nhớ. Khi container dừng, dữ liệu tmpfs mất; khi container được tạo lại, mount mới bắt đầu rỗng.

Ví dụ:

~~~bash
docker run -d \
  --name api \
  --tmpfs /run/secrets-cache:rw,noexec,nosuid,size=64m \
  example/api:1.0
~~~

Các tùy chọn và giới hạn tmpfs cần phù hợp với nền tảng. tmpfs giúp tránh ghi dữ liệu tạm xuống storage bền vững, nhưng nội dung vẫn chiếm bộ nhớ và có thể ảnh hưởng tới giới hạn memory của workload.

## 5. Khi thay thế container, dữ liệu được giữ hay mất?

Thay thế container thường có nghĩa là xóa container cũ rồi tạo một container mới từ image hoặc cấu hình mới. Container mới có writable layer mới, nhưng có thể gắn lại những nguồn lưu trữ bền vững từ container cũ.

Ví dụ triển khai database với named volume:

~~~bash
docker run -d \
  --name db-v1 \
  -v catalog-data:/var/lib/postgresql/data \
  postgres:17
~~~

Sau khi dừng và xóa container cũ:

~~~bash
docker stop db-v1
docker rm db-v1
~~~

Tạo container thay thế:

~~~bash
docker run -d \
  --name db-v2 \
  -v catalog-data:/var/lib/postgresql/data \
  postgres:17
~~~

Dữ liệu trong volume `catalog-data` được giữ. Writable layer của db-v1 không được chuyển sang db-v2.

Nếu dữ liệu trước đó được ghi vào một đường dẫn không có mount, dữ liệu nằm trong writable layer sẽ không xuất hiện trong db-v2.

### 5.1. Bảng so sánh các thao tác

| Thao tác | Container object | Writable layer | Named volume | Bind mount | tmpfs |
|---|---|---|---|---|---|
| `docker stop` | Giữ lại | Giữ lại | Giữ lại | Giữ nguyên trên host | Mất khi container dừng |
| `docker start` cùng container | Dùng lại | Dùng lại | Gắn lại | Gắn lại | Tạo vùng tmpfs mới |
| `docker restart` | Dùng lại | Dùng lại | Giữ lại | Giữ nguyên | Dữ liệu tạm mất khi dừng |
| `docker rm` | Xóa | Xóa | Giữ lại | Giữ nguyên | Mất |
| Xóa với `docker rm -v` | Xóa | Xóa | Giữ lại | Giữ nguyên | Mất |
| Tạo container mới | Tạo mới | Layer mới | Chỉ có nếu gắn lại volume | Chỉ có nếu gắn lại mount | Vùng mới, rỗng |
| `docker volume rm` | Không xóa container | Không tác động layer | Xóa volume được chỉ định nếu không còn được dùng | Không tác động | Không tác động |

Bảng mô tả hành vi điển hình. Các lệnh Compose, tùy chọn tự xóa container và cấu hình mount có thể bổ sung hành vi khác; hãy đọc kỹ lệnh thực tế trước khi thao tác.

## 6. Dùng Docker Compose và vòng đời volume

Compose giúp khai báo volume cùng service để có thể tái sử dụng qua các lần tạo lại container.

Ví dụ:

~~~yaml
services:
  database:
    image: postgres:17
    volumes:
      - postgres-data:/var/lib/postgresql/data

  api:
    image: example/catalog-api:1.0
    depends_on:
      - database

volumes:
  postgres-data:
~~~

Compose tạo hoặc sử dụng named volume có tên gắn với project. Database ghi dữ liệu vào volume đó.

### 6.1. docker compose stop và start

~~~bash
docker compose stop
docker compose start
~~~

Các container được dừng rồi khởi động lại. Container object, writable layer và cấu hình mount được giữ. Named volume tiếp tục được gắn.

### 6.2. docker compose down

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do Compose quản lý. Named volume được khai báo trong file Compose được giữ lại mặc định. Bind mount vẫn giữ dữ liệu trên host.

Anonymous volume không bị xóa mặc định trong một số thao tác down, nhưng vì không có tên ổn định, lần `up` sau không tự động bảo đảm gắn lại đúng anonymous volume cũ. Với dữ liệu cần tái sử dụng, nên khai báo named volume rõ ràng.

Khởi động lại stack:

~~~bash
docker compose up -d
~~~

Compose tạo container mới nếu container cũ đã bị xóa. Named volume được gắn lại theo khai báo, do đó dữ liệu tiếp tục tồn tại.

### 6.3. docker compose down -v

Tùy chọn `-v` thay đổi đáng kể vòng đời dữ liệu:

~~~bash
docker compose down -v
~~~

Lệnh này xóa các named volume được khai báo trong phần `volumes` của Compose project và anonymous volume gắn với container. External volume không bị xóa bởi thao tác này.

Nếu volume chứa database hoặc file người dùng, dữ liệu có thể mất. Chỉ dùng `down -v` khi chủ đích xóa dữ liệu của môi trường, chẳng hạn reset lab hoặc môi trường kiểm thử dùng một lần.

Trước khi chạy, kiểm tra file Compose, project name, volume và môi trường hiện tại. Một lệnh đúng cú pháp nhưng chạy nhầm project có thể xóa dữ liệu ngoài dự kiến.

### 6.4. docker compose up --force-recreate

Có thể yêu cầu Compose tạo lại container:

~~~bash
docker compose up -d --force-recreate
~~~

Container object và writable layer được thay mới. Named volume được khai báo trong Compose tiếp tục được gắn, vì vậy dữ liệu trong volume được giữ. Bind mount tiếp tục trỏ tới đường dẫn host đã khai báo.

Nếu ứng dụng lưu dữ liệu quan trọng trong writable layer, dữ liệu đó sẽ không tự chuyển sang container mới. Đây là lý do cần đưa dữ liệu cần giữ vào volume hoặc bind mount.

## 7. Volume mount và dữ liệu có sẵn trong image

Khi gắn mount vào một thư mục trong container, mount che khuất nội dung vốn có tại đường dẫn đó trong image.

Ví dụ image có sẵn file:

~~~text
/app/config/default.yml
~~~

Nếu gắn một bind mount rỗng vào `/app/config`, nội dung thư mục trong image bị che khuất khi container chạy. Container chỉ nhìn thấy nội dung của thư mục host được mount.

Với named volume rỗng, Docker thường sao chép nội dung có sẵn tại điểm mount trong image vào volume lần đầu, trừ khi tắt hành vi copy bằng tùy chọn `volume-nocopy`. Điều này có thể khiến volume mới không rỗng như người dùng tưởng.

Ví dụ tắt copy:

~~~bash
docker run -d \
  --mount type=volume,source=app-config,target=/app/config,volume-nocopy \
  example/app:1.0
~~~

Cần hiểu hành vi khởi tạo volume khi thay đổi image. Nếu image mới chứa file mặc định khác, volume đã tồn tại vẫn giữ dữ liệu riêng và có thể che khuất file mới trong image. Việc nâng cấp cấu hình mặc định cần có quy trình migration hoặc đồng bộ rõ ràng.

## 8. --rm và vòng đời container tự xóa

Tùy chọn `--rm` yêu cầu Docker tự xóa container sau khi tiến trình chính kết thúc:

~~~bash
docker run --rm alpine:3.20 sh -c 'echo done'
~~~

Đây là lựa chọn tiện cho lệnh một lần, công cụ tạm hoặc job không cần giữ container để kiểm tra sau khi chạy.

Khi container tự xóa, writable layer của nó cũng mất. Anonymous volume gắn với container được xóa cùng container theo hành vi của `--rm`; named volume vẫn được giữ. Bind mount không bị xóa vì dữ liệu nằm trên host.

Không dùng `--rm` cho một container cần được giữ lại để điều tra trạng thái hoặc cần quản lý vòng đời lâu dài. Với job cần ghi kết quả, hãy mount volume hoặc bind mount cho thư mục output trước khi chạy.

Ví dụ:

~~~bash
docker run --rm \
  --mount type=volume,source=job-output,target=/output \
  example/report-job:1.0
~~~

Sau khi job kết thúc, container được xóa nhưng volume `job-output` vẫn có thể được gắn vào container khác để lấy kết quả.

## 9. Dữ liệu trong database cần quy trình riêng

Named volume giúp dữ liệu database tồn tại qua vòng đời container, nhưng không tự bảo đảm backup nhất quán hoặc tương thích giữa các phiên bản database.

Một số nguyên tắc:

- Dùng volume riêng cho data directory của database.
- Dừng database có kiểm soát trước khi tạo bản sao filesystem nếu công cụ backup yêu cầu database ngừng ghi.
- Ưu tiên công cụ backup logic hoặc cơ chế backup/snapshot được database hỗ trợ.
- Kiểm tra tương thích phiên bản trước khi gắn volume vào image database mới.
- Không cho hai instance database cùng ghi một data directory nếu hệ quản trị không hỗ trợ mô hình đó.
- Kiểm tra quyền sở hữu file và user chạy database trong container.
- Thực hiện thử nghiệm restore định kỳ, không chỉ xác nhận file backup tồn tại.

Không nên coi việc gắn lại volume vào container mới là backup. Nếu dữ liệu bị xóa nhầm, mã hóa bởi ransomware, hỏng filesystem hoặc ứng dụng ghi sai dữ liệu, volume đang hoạt động có thể chứa chính trạng thái lỗi đó.

### 9.1. Backup volume

Với dữ liệu file thông thường, có thể dùng một container tạm để archive volume. Ví dụ:

~~~bash
docker run --rm \
  --mount type=volume,source=uploads,target=/data,readonly \
  --mount type=bind,source=/srv/backups,target=/backup \
  alpine:3.20 \
  tar -czf /backup/uploads-backup.tar.gz -C /data .
~~~

Lệnh trên đọc nội dung volume `uploads` và ghi archive vào thư mục backup trên host. Cần bảo đảm thư mục backup tồn tại, có quyền ghi và dữ liệu không bị thay đổi theo cách làm snapshot không nhất quán trong lúc archive.

Đối với database đang chạy, không nên chỉ tar trực tiếp data directory rồi xem đó là backup hợp lệ. Hãy dùng công cụ backup của database hoặc snapshot có bảo đảm nhất quán phù hợp với hệ quản trị.

### 9.2. Restore volume

Có thể tạo volume mới và giải nén dữ liệu vào đó:

~~~bash
docker volume create uploads-restore

docker run --rm \
  --mount type=volume,source=uploads-restore,target=/data \
  --mount type=bind,source=/srv/backups,target=/backup,readonly \
  alpine:3.20 \
  tar -xzf /backup/uploads-backup.tar.gz -C /data
~~~

Sau khi phục hồi, kiểm tra quyền sở hữu, quyền truy cập, cấu trúc thư mục và nội dung trước khi gắn volume vào ứng dụng. Không ghi đè volume đang dùng bởi production nếu chưa có kế hoạch chuyển đổi và khả năng rollback.

## 10. Quy trình thay thế container an toàn

Khi cập nhật image hoặc cấu hình, có thể thay container mà vẫn giữ dữ liệu bằng các bước:

1. Xác định tất cả đường dẫn dữ liệu cần giữ.
2. Kiểm tra chúng đã được mount vào named volume hoặc bind mount chưa.
3. Xác nhận volume đúng tên và đúng project.
4. Backup dữ liệu theo cơ chế phù hợp với ứng dụng.
5. Dừng container cũ có kiểm soát.
6. Tạo container mới từ image và cấu hình mới, gắn lại đúng volume.
7. Kiểm tra quyền truy cập và trạng thái dữ liệu.
8. Kiểm tra health check, log và chức năng đọc/ghi.
9. Chỉ xóa tài nguyên cũ khi đã xác nhận triển khai mới hoạt động và chính sách rollback cho phép.

Với database, có thể cần migration schema trước hoặc sau khi chuyển container. Migration phải tương thích với chiến lược rollback và phiên bản ứng dụng. Không để hai container cũ và mới cùng ghi một volume nếu ứng dụng hoặc database không hỗ trợ chạy đồng thời.

### 10.1. Kiểm tra mount trước khi xóa

Dùng inspect:

~~~bash
docker inspect --format '{{json .Mounts}}' database
~~~

Có thể xem volume:

~~~bash
docker volume ls
docker volume inspect pgdata
~~~

Kiểm tra container nào đang sử dụng volume và xác nhận nguồn mount. Đừng dựa vào tên container để suy luận dữ liệu được lưu ở đâu; container có thể có nhiều mount và một số mount có tên tự sinh.

### 10.2. So sánh trước và sau khi thay thế

Sau khi tạo container mới, xác nhận:

~~~bash
docker inspect --format '{{json .Mounts}}' database-new
docker logs --tail 100 database-new
~~~

Với ứng dụng, thực hiện truy vấn đọc dữ liệu mẫu hoặc kiểm tra file đã lưu. Kiểm tra dung lượng volume, owner và permission nếu ứng dụng không đọc/ghi được.

## 11. Các tình huống mất dữ liệu thường gặp

| Tình huống | Nguyên nhân | Cách phòng tránh |
|---|---|---|
| Xóa container rồi tạo lại, file upload biến mất | File chỉ nằm trong writable layer | Dùng named volume hoặc bind mount |
| Database khởi động với data directory rỗng | Container mới không gắn lại volume cũ | Khai báo named volume ổn định |
| Chạy `docker compose down -v` làm mất database | Lệnh xóa volume của project | Kiểm tra và backup trước khi dùng -v |
| Job kết thúc, output biến mất | Dùng `--rm` nhưng không mount thư mục output | Mount volume hoặc bind mount cho output |
| Container mới không thấy file mặc định trong image | Mount che khuất nội dung tại target | Kiểm tra mount target và volume initialization |
| Anonymous volume không được tái sử dụng | Container mới tạo volume anonymous khác | Dùng named volume |
| tmpfs mất dữ liệu sau stop | tmpfs chỉ lưu dữ liệu tạm trong bộ nhớ | Chuyển dữ liệu cần giữ sang volume |
| Volume tồn tại nhưng ứng dụng không đọc được | UID/GID hoặc permission không phù hợp | Kiểm tra user và quyền filesystem |
| Restore làm hỏng dữ liệu hiện có | Giải nén sai volume hoặc thiếu kiểm tra | Restore vào volume mới và xác minh trước khi chuyển |
| Backup có file nhưng không khôi phục được database | Backup filesystem không nhất quán hoặc thiếu metadata | Dùng phương thức backup được database hỗ trợ và thử restore |

## 12. Những nhầm lẫn thường gặp

**Dừng container làm mất toàn bộ dữ liệu.** Dừng container không xóa writable layer hoặc volume. Dữ liệu tmpfs mất khi container dừng, còn các nguồn khác có vòng đời riêng.

**Xóa container luôn xóa volume.** Named volume vẫn tồn tại sau khi xóa container. Anonymous volume có thể được giữ lại hoặc xóa tùy tùy chọn và cách thao tác.

**Tạo container mới tự động dùng lại anonymous volume cũ.** Anonymous volume không có tên ổn định trong cấu hình. Hãy dùng named volume nếu cần tái sử dụng rõ ràng.

**docker compose down luôn xóa dữ liệu.** Mặc định, named volume của project được giữ. Tùy chọn `-v` yêu cầu xóa volume được Compose quản lý trong phạm vi lệnh.

**Volume là backup.** Volume chỉ là nơi lưu trữ bền vững hơn writable layer. Nó vẫn có thể bị xóa, hỏng hoặc chứa dữ liệu sai. Cần backup độc lập và thử restore.

**Mount volume không ảnh hưởng file trong image.** Mount che khuất nội dung tại đường dẫn đích; named volume rỗng có thể được khởi tạo bằng cách copy nội dung từ image.

**docker restart tạo container mới.** Restart dừng và khởi động lại cùng container object. Writable layer vẫn được giữ.

**Image mới tự cập nhật dữ liệu trong volume.** Volume hiện có giữ dữ liệu riêng. Thay đổi file mặc định trong image không tự ghi đè dữ liệu đã lưu trong volume.

**Có thể gắn một volume database vào nhiều container để tăng khả năng sẵn sàng.** Không được cho nhiều instance cùng ghi data directory nếu database không hỗ trợ. Cần kiến trúc replication hoặc storage phù hợp.

## 13. Bài thực hành: quan sát vòng đời dữ liệu

Bài thực hành dùng Alpine và named volume để phân biệt writable layer với dữ liệu được mount.

### 13.1. Tạo container và ghi hai loại dữ liệu

~~~bash
docker volume create lifecycle-data

docker run -d \
  --name lifecycle-one \
  --mount type=volume,source=lifecycle-data,target=/data \
  alpine:3.20 \
  sh -c 'echo persistent > /data/persistent.txt; echo ephemeral > /tmp/ephemeral.txt; sleep 3600'
~~~

Dữ liệu `persistent.txt` nằm trong volume. Dữ liệu `ephemeral.txt` nằm trong writable layer.

Kiểm tra:

~~~bash
docker exec lifecycle-one cat /data/persistent.txt
docker exec lifecycle-one cat /tmp/ephemeral.txt
~~~

### 13.2. Dừng và khởi động lại cùng container

~~~bash
docker stop lifecycle-one
docker start lifecycle-one

docker exec lifecycle-one cat /data/persistent.txt
docker exec lifecycle-one cat /tmp/ephemeral.txt
~~~

Cả hai file vẫn còn vì container object và writable layer được giữ khi chỉ stop/start.

### 13.3. Xóa container và tạo container mới

~~~bash
docker rm -f lifecycle-one

docker run --name lifecycle-two \
  --mount type=volume,source=lifecycle-data,target=/data \
  alpine:3.20 \
  cat /data/persistent.txt
~~~

File trong volume vẫn còn. File `/tmp/ephemeral.txt` không còn trong container mới vì writable layer của container cũ đã bị xóa.

### 13.4. Xóa volume sau khi kiểm tra

~~~bash
docker rm lifecycle-two
docker volume rm lifecycle-data
~~~

Chỉ xóa volume sau khi đã xác nhận không còn cần dữ liệu. Trong môi trường thật, phải có backup và phê duyệt phù hợp trước khi xóa volume chứa dữ liệu nghiệp vụ.

## 14. Checklist trước khi dừng, xóa hoặc thay thế container

- [ ] Đã xác định dữ liệu nằm trong writable layer, named volume, anonymous volume, bind mount hay tmpfs.
- [ ] Đã xác định thao tác là stop, restart, rm, compose down hay recreate.
- [ ] Đã kiểm tra container có mount nào qua docker inspect.
- [ ] Dữ liệu cần giữ được lưu trong nguồn có vòng đời độc lập với container.
- [ ] Named volume có tên ổn định và được khai báo trong cấu hình triển khai.
- [ ] Không nhầm host path, host port và container path.
- [ ] Đã kiểm tra tác động của `docker rm -v`, `docker compose down -v` và `--rm`.
- [ ] Đã backup dữ liệu theo cách phù hợp với ứng dụng.
- [ ] Đã kiểm tra khả năng restore, quyền sở hữu và quyền truy cập.
- [ ] Container mới được gắn đúng volume và mount target.
- [ ] Đã kiểm tra ứng dụng đọc/ghi dữ liệu sau khi thay thế.
- [ ] Không để nhiều instance cùng ghi một data directory khi hệ thống không hỗ trợ.
- [ ] Có chính sách retention và dọn dẹp volume không còn sử dụng.

## 15. Kết luận

Vòng đời dữ liệu phụ thuộc vào nơi dữ liệu được lưu. Writable layer thuộc container và mất khi container bị xóa; named volume và bind mount tồn tại độc lập với container; anonymous volume cần được quản lý cẩn thận vì không có tên ổn định; tmpfs chỉ giữ dữ liệu tạm trong bộ nhớ và mất khi container dừng.

Dừng hoặc restart cùng container thường giữ writable layer và mount. Xóa rồi tạo container mới tạo writable layer mới, nhưng dữ liệu trong volume hoặc bind mount có thể tiếp tục được sử dụng nếu gắn lại đúng nguồn. Các lệnh như `docker rm -v`, `docker compose down -v` và `docker run --rm` có thể xóa tài nguyên theo phạm vi riêng. Trước khi thay thế container, hãy kiểm tra mount, backup, quyền truy cập và khả năng restore. Khi dữ liệu có vòng đời độc lập, container có thể được cập nhật và thay thế thường xuyên mà không làm mất trạng thái nghiệp vụ.
