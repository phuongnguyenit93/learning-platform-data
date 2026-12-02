# Khai báo volume, bind mount và bảo toàn dữ liệu khi dùng down

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, bài học này giải thích cách lưu dữ liệu bền vững cho ứng dụng Compose bằng named volume và bind mount, đồng thời làm rõ điều gì xảy ra với dữ liệu khi chạy các lệnh up, stop, rm và down. Việc chọn đúng loại mount và hiểu vòng đời volume giúp người vận hành cập nhật ứng dụng, tạo lại container hoặc dừng cả project mà không vô tình xóa dữ liệu cần giữ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Với ứng dụng nhiều container, Compose mô tả cách service dùng chung hoặc sở hữu dữ liệu; hiểu volume và bind mount là điều kiện để triển khai có thể lặp lại và phục hồi sau sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt writable layer của container, anonymous volume, named volume và bind mount.
- Khai báo volume ở cấp service và top-level trong Compose file.
- Chọn named volume cho dữ liệu ứng dụng cần tồn tại qua vòng đời container.
- Chọn bind mount cho file cấu hình, source code hoặc dữ liệu cần quản lý trực tiếp trên host.
- Hiểu cách Compose đặt tên volume theo project và cách dùng external volume.
- Dự đoán dữ liệu còn hay mất sau các lệnh compose stop, rm, down, down -v và up.
- Tránh xóa volume đang chứa dữ liệu cần thiết.
- Kiểm tra mount, volume metadata và dữ liệu sau khi tạo lại container.
- Lập quy trình backup, restore và kiểm tra khả năng phục hồi.

## 1. Vì sao dữ liệu cần nằm ngoài vòng đời container?

Container được tạo từ image và có writable layer riêng. Khi container bị xóa, writable layer của container cũng bị xóa. Vì vậy, dữ liệu ứng dụng ghi trực tiếp vào filesystem của container có thể mất khi container bị recreate hoặc remove.

Ví dụ, nếu database ghi file vào /var/lib/postgresql/data nhưng không có volume mount tại đường dẫn đó, dữ liệu nằm trong writable layer. Khi chạy docker compose down, container database bị xóa và dữ liệu trong layer cũng mất.

Volume tách dữ liệu khỏi vòng đời container:

~~~text
Compose project
    |
    +-- service: db
    |      |
    |      +-- container filesystem
    |      |
    |      +-- /var/lib/postgresql/data
    |                  |
    |                  +---- named volume: project_pgdata
    |
    +-- service: api
           |
           +-- container filesystem
~~~

Khi container database được tạo lại, Docker gắn lại named volume vào cùng mount target. Dữ liệu tiếp tục tồn tại dù container cũ đã bị xóa.

Cần phân biệt ba vòng đời:

- **Container:** vòng đời của tiến trình và writable layer.
- **Volume:** vòng đời lưu trữ do Docker quản lý hoặc do bên ngoài quản lý.
- **Compose project:** nhóm service, network và resource được Compose tạo, quản lý theo project name.

Dừng hoặc xóa container không đồng nghĩa xóa volume. Ngược lại, một lệnh có tùy chọn xóa volume có thể xóa dữ liệu dù container đã dừng.

## 2. Các loại lưu trữ thường gặp

Docker cung cấp nhiều cách đưa dữ liệu vào container. Các cách này khác nhau về nơi lưu, cách quản lý và vòng đời.

| Loại | Nguồn dữ liệu | Vòng đời điển hình | Trường hợp phù hợp |
|---|---|---|---|
| Writable layer | Lớp ghi của container | Gắn với container; mất khi container bị xóa | File tạm, cache có thể tái tạo |
| Anonymous volume | Volume Docker tạo tự động, không có tên ổn định do người dùng chọn | Tồn tại sau khi container bị xóa nếu chưa bị xóa riêng; khó tái sử dụng có chủ đích | Trường hợp image khai báo volume hoặc thử nghiệm |
| Named volume | Volume có tên do người dùng khai báo | Độc lập với container; có thể gắn lại cho container mới | Database, upload, dữ liệu ứng dụng cần giữ |
| Bind mount | Một file hoặc thư mục cụ thể trên host | Gắn với đường dẫn trên host | Source code, cấu hình, file được quản lý ngoài Docker |
| tmpfs mount | Bộ nhớ tạm trên host/kernel | Dữ liệu mất khi mount/container kết thúc | Dữ liệu tạm cần tránh ghi xuống disk |

Không phải mọi loại mount đều là backup. Named volume giúp dữ liệu sống qua việc recreate container, nhưng không bảo vệ khỏi xóa nhầm, hỏng disk, lỗi host hoặc thao tác xóa volume. Bind mount cũng phụ thuộc vào độ bền và backup của filesystem host.

## 3. Named volume là gì?

Named volume là vùng lưu trữ được Docker quản lý và tham chiếu bằng tên. Compose có thể tạo volume khi service khởi chạy lần đầu và gắn volume đó vào container tại mount target.

Ví dụ khai báo trong Compose:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

Trong ví dụ này:

- pgdata ở cấp service là source volume.
- /var/lib/postgresql/data là đường dẫn trong container.
- pgdata ở top-level khai báo volume mà Compose quản lý.
- Compose tạo volume nếu chưa tồn tại và gắn nó vào service db.

Docker thường tạo tên thực tế có project prefix, chẳng hạn myproject_pgdata. Project name giúp tránh xung đột khi nhiều Compose project cùng khai báo volume có tên pgdata.

Kiểm tra volume:

~~~bash
docker volume ls
docker volume inspect myproject_pgdata
~~~

Tên thực tế có thể khác tùy project name. Có thể dùng lệnh inspect container để xác định volume đang gắn:

~~~bash
docker inspect db-container
~~~

Hoặc xem riêng phần mount:

~~~bash
docker inspect --format '{{json .Mounts}}' db-container
~~~

Named volume phù hợp cho dữ liệu database, queue, file upload hoặc dữ liệu ứng dụng cần tồn tại qua các lần thay thế container.

## 4. Bind mount là gì?

Bind mount ánh xạ một file hoặc thư mục cụ thể trên host vào đường dẫn bên trong container. Docker không tạo vùng lưu trữ độc lập theo tên; nó sử dụng trực tiếp đường dẫn nguồn mà người vận hành chỉ định.

Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
~~~

Trong đó:

- ./site là thư mục trên host, tính tương đối theo vị trí Compose project/file.
- /usr/share/nginx/html là mount target trong container.
- :ro đặt mount ở chế độ chỉ đọc.
- ./nginx.conf là file cấu hình trên host.

Bind mount phù hợp khi người vận hành cần xem, chỉnh sửa hoặc quản lý file trực tiếp trên host. Ví dụ thường gặp là mount source code trong môi trường phát triển, cấu hình Nginx, chứng chỉ được quản lý ngoài container hoặc thư mục dữ liệu do một hệ thống khác tạo.

### Khai báo bind mount bằng long syntax

Compose hỗ trợ cú pháp dài để mô tả rõ source, target và tùy chọn:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

create_host_path: false yêu cầu source path phải tồn tại, giúp tránh trường hợp gõ sai đường dẫn nhưng Docker tự tạo một thư mục rỗng trên host. Khả năng hỗ trợ tùy thuộc phiên bản Compose; nên dùng phiên bản hiện đại và kiểm tra cấu hình trước khi triển khai.

Với short syntax, Compose có thể tạo thư mục host nếu đường dẫn bind source chưa tồn tại. Hành vi này tiện cho thử nghiệm nhưng có thể che giấu lỗi chính tả hoặc mount nhầm thư mục. Với dữ liệu quan trọng, long syntax và kiểm tra đường dẫn trước khi chạy giúp giảm rủi ro.

## 5. So sánh named volume và bind mount

| Tiêu chí | Named volume | Bind mount |
|---|---|---|
| Nguồn | Vùng lưu trữ Docker quản lý | Đường dẫn file/thư mục trên host |
| Khai báo | Tên volume | Đường dẫn host |
| Vị trí dữ liệu | Do Docker volume driver quản lý | Vị trí được chỉ định trên host |
| Khả năng di chuyển | Tương đối độc lập với cấu trúc thư mục project | Phụ thuộc đường dẫn và filesystem host |
| Quyền quản lý file | Chủ yếu qua volume và container/helper | Quản lý trực tiếp từ host |
| Phù hợp | Database, dữ liệu ứng dụng | Source code, cấu hình, file host-managed |
| Rủi ro thường gặp | Xóa nhầm volume, thiếu backup | Sai path, quyền host, phụ thuộc hệ điều hành |
| Hiệu năng | Thường phù hợp cho dữ liệu container; tùy driver/platform | Phụ thuộc filesystem sharing và nền tảng |

Không có lựa chọn duy nhất cho mọi dữ liệu. Với dữ liệu trạng thái của database, named volume thường là lựa chọn mặc định tốt. Với file cấu hình cần chỉnh sửa và quản lý từ host, bind mount phù hợp hơn. Tránh bind mount một thư mục rộng của host vào container nếu ứng dụng chỉ cần một vài file.

## 6. Khai báo nhiều volume trong một Compose project

Một service có thể dùng nhiều mount cùng lúc. Ví dụ một ứng dụng có dữ liệu database, file upload và cấu hình tĩnh:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

  api:
    image: orders-api:2.4.1
    volumes:
      - upload-data:/app/uploads
      - type: bind
        source: ./config
        target: /app/config
        read_only: true

volumes:
  db-data:
  upload-data:
~~~

Trong ví dụ:

- db-data lưu dữ liệu database.
- upload-data lưu file người dùng upload.
- ./config được mount read-only để ứng dụng đọc cấu hình.
- Hai named volume được khai báo ở top-level và có thể được Compose tạo tự động.

Nếu nhiều service cần truy cập cùng named volume, có thể khai báo cùng source trong từng service. Tuy nhiên, cần xem xét đồng thời quyền truy cập, khả năng ghi đồng thời và cách ứng dụng xử lý file. Không phải mọi filesystem hoặc database đều an toàn khi nhiều container ghi cùng một thư mục dữ liệu.

## 7. Volume name và project name của Compose

Compose thường gắn project name vào tên resource để cô lập các project. Nếu project tên shop, volume khai báo pgdata thường có tên thực tế là shop_pgdata.

Project name có thể được xác định qua:

- Tùy chọn -p khi chạy Compose.
- Biến môi trường COMPOSE_PROJECT_NAME.
- Thuộc tính name ở cấp project trong Compose file.
- Tên thư mục project theo quy tắc mặc định.

Ví dụ:

~~~bash
docker compose -p shop up -d
docker volume ls
~~~

Với cùng Compose file nhưng project name khác, Compose có thể tạo volume khác nhau. Điều này hữu ích khi chạy nhiều môi trường lab hoặc nhiều bản sao của cùng ứng dụng, nhưng cũng có thể khiến người vận hành tưởng dữ liệu cũ đã mất trong khi container mới đang dùng volume của project khác.

### Dùng tên volume cố định

Có thể đặt tên vật lý cụ thể:

~~~yaml
volumes:
  pgdata:
    name: shared-postgres-data
~~~

Khi đó Compose sử dụng đúng tên shared-postgres-data, không thêm project prefix. Cách này hữu ích khi volume cần được tham chiếu từ nhiều project, nhưng phải tránh hai project vô tình cùng ghi vào một vùng dữ liệu không được thiết kế cho truy cập đồng thời.

### Dùng external volume

Nếu volume đã được tạo và quản lý ngoài Compose:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
    external: true
    name: shared-postgres-data
~~~

Tạo volume trước:

~~~bash
docker volume create shared-postgres-data
~~~

Với external: true, Compose yêu cầu volume tồn tại. Compose không tạo volume này và không xóa nó khi chạy docker compose down -v. Việc quản lý vòng đời chuyển sang người vận hành hoặc hệ thống bên ngoài.

## 8. Anonymous volume và volume khai báo trong image

Anonymous volume là volume không được gắn với một tên ổn định do người dùng đặt. Nó có thể xuất hiện khi Dockerfile dùng chỉ thị VOLUME hoặc khi cấu hình mount chỉ nêu target mà không nêu source.

Ví dụ Dockerfile:

~~~dockerfile
FROM example/app:1.0
VOLUME /app/data
~~~

Khi tạo container, Docker có thể tạo anonymous volume cho /app/data. Dữ liệu trong đó tách khỏi writable layer, nhưng người vận hành khó nhận diện và tái sử dụng volume hơn named volume.

Anonymous volume có thể vẫn tồn tại sau khi container bị xóa nếu không được yêu cầu xóa. Tuy nhiên, không nên dựa vào tên tự sinh để quản lý dữ liệu quan trọng. Khi container được tạo lại sau một chu kỳ down rồi up, Compose không bảo đảm tự gắn lại anonymous volume cũ như cách named volume được tham chiếu rõ ràng.

Nếu dữ liệu cần giữ, hãy khai báo named volume trong Compose để có tên ổn định và quản lý vòng đời minh bạch.

## 9. Dữ liệu tồn tại thế nào qua các lệnh Compose?

Đây là phần quan trọng nhất khi vận hành project.

| Lệnh | Container | Named volume | Anonymous volume | Bind mount source |
|---|---|---|---|---|
| docker compose stop | Dừng, không xóa | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| docker compose start | Khởi động container đã có | Gắn lại như trước | Gắn lại như trước | Dùng lại đường dẫn |
| docker compose restart | Khởi động lại container | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| docker compose up -d | Tạo hoặc cập nhật container | Tạo nếu thiếu, dùng lại theo tên | Có thể phát sinh volume mới nếu container được tạo lại và source không được định danh | Dùng lại đường dẫn host |
| docker compose rm | Xóa container đã dừng | Thông thường giữ nguyên | Giữ lại trừ khi yêu cầu xóa volume | Dữ liệu host giữ nguyên |
| docker compose down | Xóa container và network của project | Giữ nguyên theo mặc định | Không tự xóa theo mặc định | Dữ liệu host giữ nguyên |
| docker compose down -v | Xóa container và network | Xóa named volume do Compose quản lý trong project | Xóa anonymous volume gắn với container | Không xóa dữ liệu bind mount trên host |

Bảng trên mô tả hành vi thông thường của Docker Compose. External volume không bị Compose xóa kể cả khi dùng down -v. Hãy kiểm tra tài liệu của phiên bản Compose đang triển khai nếu dùng plugin, driver hoặc cấu hình đặc biệt.

### Vì sao down mặc định giữ named volume?

docker compose down dừng và xóa container, network do Compose tạo cho project. Theo mặc định, lệnh này không xóa named volume. Vì vậy, lần docker compose up -d tiếp theo có thể tạo container mới và gắn lại named volume cũ.

Đây là cơ chế giúp dữ liệu database sống qua vòng đời container. Lệnh down không phải thao tác backup; nó chỉ xóa tài nguyên container/network theo phạm vi của project.

### Vì sao down -v nguy hiểm?

Tùy chọn -v yêu cầu Compose xóa named volume được khai báo trong Compose file và anonymous volume được gắn vào container. Nếu named volume đang chứa database hoặc file upload, dữ liệu có thể bị xóa vĩnh viễn nếu không có backup.

External volume được giữ lại vì Compose không sở hữu vòng đời của nó. Bind mount cũng không bị down -v xóa vì dữ liệu nằm ở đường dẫn trên host, ngoài volume store của Docker.

Không dùng docker compose down -v như lệnh dọn dẹp mặc định trên môi trường có dữ liệu cần giữ.

## 10. Thực hành: chứng minh named volume sống qua down/up

Tạo thư mục lab và Compose file:

~~~yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "mkdir -p /data && echo first-run >> /data/history.txt && sleep 3600"]
    volumes:
      - lab-data:/data

volumes:
  lab-data:
~~~

Khởi động project:

~~~bash
docker compose up -d
docker compose ps
~~~

Đọc dữ liệu trong container:

~~~bash
docker compose exec writer cat /data/history.txt
~~~

Dừng và xóa container/network của project:

~~~bash
docker compose down
~~~

Kiểm tra volume vẫn tồn tại:

~~~bash
docker volume ls
docker volume inspect <project-name>_lab-data
~~~

Khởi động lại:

~~~bash
docker compose up -d
~~~

Đọc file lần nữa:

~~~bash
docker compose exec writer cat /data/history.txt
~~~

Dòng first-run vẫn tồn tại vì named volume được tái sử dụng. Có thể ghi thêm một dòng rồi lặp lại chu trình để quan sát dữ liệu tiếp tục được giữ.

Khi đã hoàn tất lab và chắc chắn dữ liệu không còn cần, có thể xóa volume:

~~~bash
docker compose down -v
~~~

Chỉ chạy bước này trong project lab. Nếu đang dùng project có dữ liệu quan trọng, cần xác định volume và backup trước khi xóa.

## 11. Thực hành bind mount và quan sát dữ liệu trên host

Tạo thư mục:

~~~bash
mkdir -p ./site
printf 'Hello from host\n' > ./site/index.html
~~~

Compose file:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

Khởi động:

~~~bash
docker compose up -d
~~~

Kiểm tra nội dung từ host:

~~~bash
cat ./site/index.html
~~~

Kiểm tra HTTP:

~~~bash
curl http://localhost:8080/
~~~

Sửa file trên host:

~~~bash
printf 'Updated from host\n' > ./site/index.html
~~~

Gọi HTTP lại để quan sát thay đổi. Bind mount ánh xạ trực tiếp thư mục host nên container nhìn thấy nội dung mới theo cơ chế filesystem của nền tảng. Sau đó chạy:

~~~bash
docker compose down
~~~

File ./site/index.html vẫn nằm trên host. down -v cũng không xóa file này vì đây là bind mount chứ không phải named volume.

## 12. Volume mount có thể che nội dung có sẵn trong image

Khi mount volume hoặc bind mount vào một đường dẫn trong container, nội dung sẵn có ở đường dẫn đích trong image sẽ bị che khuất trong thời gian mount hoạt động.

Ví dụ image có file /app/config/default.yml, nhưng mount một thư mục host rỗng vào /app/config, container sẽ không nhìn thấy file default đó qua đường dẫn đã mount.

Với named volume mới, Docker thường sao chép nội dung sẵn có ở thư mục đích trong image vào volume khi khởi tạo volume lần đầu. Có thể tắt hành vi copy này bằng tùy chọn volume.nocopy khi phù hợp.

Ví dụ:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: volume
        source: app-data
        target: /app/data
        volume:
          nocopy: true

volumes:
  app-data:
~~~

Với bind mount, dữ liệu ở host che nội dung trong image tại target. Không có thao tác copy mặc định từ image sang thư mục host. Vì vậy, mount nhầm một thư mục rỗng có thể làm ứng dụng mất file cấu hình mặc định hoặc asset mà image đã đóng gói.

Trước khi mount, hãy xác định target có dữ liệu mặc định nào và có cần khởi tạo volume hay không.

## 13. Quyền sở hữu và quyền truy cập dữ liệu

Volume không tự giải quyết mọi vấn đề permission. Ứng dụng trong container thường chạy bằng UID/GID cụ thể. Nếu thư mục trong volume thuộc owner khác hoặc không có quyền ghi, ứng dụng có thể báo lỗi permission denied.

Kiểm tra user của container:

~~~bash
docker compose exec db id
~~~

Kiểm tra quyền thư mục mount:

~~~bash
docker compose exec db ls -ld /var/lib/postgresql/data
~~~

Kiểm tra thông tin mount trên host:

~~~bash
docker inspect <container-name>
docker volume inspect <volume-name>
~~~

Không nên tùy tiện chạy chmod -R 777 trên volume. Hãy xác định UID/GID mà image sử dụng, cách runtime ánh xạ user namespace và yêu cầu của ứng dụng. Với bind mount, quyền filesystem host trực tiếp ảnh hưởng quyền truy cập trong container.

Trên Linux có SELinux, bind mount có thể cần nhãn phù hợp. Trên Docker Desktop, file sharing và filesystem translation có thể ảnh hưởng quyền và hiệu năng. Hãy áp dụng tùy chọn theo đúng nền tảng và policy thay vì sao chép máy móc cấu hình từ host khác.

## 14. Dữ liệu database cần được backup theo cách nhất quán

Named volume bảo vệ dữ liệu khỏi việc xóa container thông thường, nhưng không bảo đảm database luôn có thể phục hồi. Nếu copy trực tiếp file dữ liệu khi database đang ghi, bản sao có thể không nhất quán.

Với database, ưu tiên công cụ backup ở cấp ứng dụng hoặc database engine:

~~~bash
mkdir -p backups
docker compose exec -T db pg_dump -U app appdb > backups/appdb.sql
~~~

Lệnh trên minh họa PostgreSQL dump logic. Tài khoản, database và cơ chế xác thực cần khớp với cấu hình thực tế. File backup cũng chứa dữ liệu có thể nhạy cảm nên cần quyền truy cập, mã hóa và retention phù hợp.

Khôi phục vào database đã được chuẩn bị:

~~~bash
cat backups/appdb.sql | docker compose exec -T db psql -U app appdb
~~~

Với file-based database hoặc dữ liệu không có công cụ dump phù hợp, cần dừng service hoặc dùng snapshot nhất quán trước khi copy volume. Không sao chép thư mục dữ liệu đang thay đổi rồi xem đó là bản backup đáng tin cậy.

### Backup volume bằng helper container

Với volume chứa file tĩnh hoặc đã được đưa về trạng thái nhất quán, có thể dùng container tạm để đóng gói dữ liệu. Ví dụ trên Linux shell:

~~~bash
mkdir -p backups
docker run --rm \
  --mount type=volume,source=myproject_lab-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/lab-data.tar.gz -C /source .
~~~

Thay myproject_lab-data bằng tên volume thực tế và bảo đảm volume không đang bị ứng dụng ghi theo cách làm bản sao thiếu nhất quán. Thư mục backup trên host phải tồn tại và có quyền ghi.

Không chỉnh sửa trực tiếp file trong thư mục lưu trữ nội bộ của Docker bằng đường dẫn host tìm được từ mountpoint nếu không hiểu driver và trạng thái volume. Dùng Docker volume API hoặc helper container giúp thao tác qua mount point rõ ràng hơn.

## 15. Khôi phục volume từ bản backup

Khôi phục cần thực hiện vào volume đích được xác định rõ. Nếu dữ liệu cũ còn quan trọng, không ghi đè ngay; hãy tạo volume mới hoặc giữ bản backup trước khi thay thế.

Ví dụ tạo volume mới:

~~~bash
docker volume create restored-lab-data
~~~

Giải nén archive vào volume mới:

~~~bash
docker run --rm \
  --mount type=volume,source=restored-lab-data,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  alpine:3.20 \
  tar -xzf /backup/lab-data.tar.gz -C /restore
~~~

Sau đó cấu hình service sử dụng volume đã khôi phục. Có thể khai báo external volume:

~~~yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "cat /data/history.txt && sleep 3600"]
    volumes:
      - restored-data:/data

volumes:
  restored-data:
    external: true
    name: restored-lab-data
~~~

Khởi động service và kiểm tra dữ liệu. Với database, cần tuân thủ quy trình restore riêng của database engine; không nên mặc định archive file của volume là phương thức khôi phục phù hợp cho mọi hệ quản trị.

Backup chỉ có giá trị khi restore được kiểm tra. Hãy thực hiện diễn tập restore định kỳ trong môi trường riêng và ghi nhận thời gian phục hồi, dữ liệu có thể mất và các bước cần thiết.

## 16. Các lệnh Compose liên quan đến vòng đời dữ liệu

| Lệnh | Tác dụng chính | Lưu ý dữ liệu |
|---|---|---|
| docker compose up -d | Tạo hoặc cập nhật service/container | Named volume cùng tên được tái sử dụng |
| docker compose stop | Dừng container | Không xóa container hay volume |
| docker compose start | Khởi động container đã dừng | Dùng lại mount hiện có |
| docker compose restart | Khởi động lại service/container | Không xóa volume |
| docker compose rm | Xóa container đã dừng | Cẩn trọng với tùy chọn -v cho anonymous volume |
| docker compose down | Xóa container và network của project | Giữ named volume theo mặc định |
| docker compose down -v | Xóa thêm named và anonymous volume thuộc phạm vi Compose quản lý | Có thể xóa dữ liệu |
| docker volume ls | Liệt kê volume | Dùng để xác định resource |
| docker volume inspect | Xem metadata volume | Không hiển thị backup hoặc bảo đảm dữ liệu |
| docker volume rm | Xóa volume được chỉ định | Thao tác xóa dữ liệu cần xác minh trước |

Trước lệnh xóa, xác định project name và volume thực tế:

~~~bash
docker compose ls
docker compose ps
docker volume ls
docker volume inspect <volume-name>
~~~

Không dựa vào tên volume do suy đoán. Project prefix, thuộc tính name và external volume có thể làm tên thực tế khác với tên viết trong service.

## 17. Các lỗi thường gặp khi dùng volume với Compose

### Dữ liệu biến mất sau khi recreate container

Kiểm tra service có mount named volume đúng vào đường dẫn dữ liệu của ứng dụng hay không. Nếu ứng dụng ghi vào một đường dẫn khác, dữ liệu vẫn nằm trong writable layer và mất khi container bị xóa.

### Chạy up nhưng không thấy dữ liệu cũ

Có thể Compose đang dùng project name khác và tạo một named volume mới. Kiểm tra docker compose ls, docker volume ls, project name và mount của container. Không vội xóa volume cũ vì dữ liệu có thể vẫn còn ở đó.

### down rồi up tạo dữ liệu rỗng

Nếu dùng anonymous volume hoặc bind mount trỏ đến thư mục host khác, container mới có thể không dùng lại dữ liệu cũ. Dùng named volume với source ổn định hoặc xác định rõ bind path.

### Vô tình xóa dữ liệu bằng down -v

Tùy chọn -v xóa named volume do Compose quản lý và anonymous volume gắn vào container trong phạm vi project. Dừng thao tác triển khai, xác định volume bị ảnh hưởng và phục hồi từ backup nếu có. Không tiếp tục ghi dữ liệu mới vào volume hoặc filesystem có thể còn khả năng khôi phục trước khi đánh giá sự cố.

### Bind mount tạo thư mục rỗng ngoài ý muốn

Short syntax có thể tạo thư mục source khi chưa tồn tại. Kiểm tra working directory, đường dẫn tương đối và quyền host. Dùng long syntax với create_host_path: false khi cần fail-fast nếu path thiếu.

### Ứng dụng báo permission denied

Kiểm tra UID/GID, mode, owner, parent directory và SELinux. Tránh mở quyền toàn bộ bằng 777; cấp đúng quyền cho user/group của ứng dụng.

### Mount che file có sẵn trong image

Kiểm tra nội dung source của bind mount hoặc volume. Một mount vào thư mục đã có file trong image sẽ che các file đó trong container. Với named volume mới, xem xét hành vi copy dữ liệu ban đầu và tùy chọn nocopy.

### Dung lượng volume đầy

Kiểm tra dung lượng filesystem hoặc backend volume, log database và dữ liệu tăng trưởng. Xóa dữ liệu theo chính sách ứng dụng, tăng dung lượng hoặc mở rộng storage backend. Không xóa file dữ liệu database trực tiếp để giải phóng dung lượng nếu chưa hiểu tác động.

## 18. Chọn mô hình lưu trữ theo loại dữ liệu

| Dữ liệu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Database files | Named volume hoặc storage backend chuyên dụng | Tách khỏi container và quản lý vòng đời rõ |
| File người dùng upload | Named volume hoặc object storage | Giữ dữ liệu qua recreate; object storage phù hợp khi cần chia sẻ/mở rộng |
| Source code khi phát triển | Bind mount | Sửa trên host và thấy thay đổi trong container |
| File cấu hình do vận hành quản lý | Bind mount read-only hoặc config mechanism | Kiểm soát nội dung từ host |
| File tạm | tmpfs hoặc writable layer | Có thể tái tạo, không cần lưu lâu |
| Cache | Named volume hoặc cache service | Tùy giá trị dữ liệu và chi phí tái tạo |
| Dữ liệu dùng chung nhiều host | Network storage/object storage hoặc dịch vụ dữ liệu | Local named volume không tự đồng bộ giữa các host |

Named volume trên một Docker host không tự động là storage phân tán. Nếu workload di chuyển sang host khác, volume local có thể không đi theo. Cần volume driver hoặc dịch vụ lưu trữ phù hợp nếu yêu cầu dữ liệu dùng chung hoặc di chuyển giữa các node.

## 19. Checklist trước khi chạy down hoặc thay đổi Compose

- [ ] Xác định service nào lưu dữ liệu và mount target chính xác.
- [ ] Xác định loại mount: writable layer, anonymous volume, named volume hay bind mount.
- [ ] Kiểm tra project name và tên volume thực tế.
- [ ] Xác minh dữ liệu quan trọng nằm trong named/external volume hoặc host path được bảo vệ.
- [ ] Kiểm tra backup mới nhất và khả năng restore.
- [ ] Phân biệt docker compose down với docker compose down -v.
- [ ] Không dùng -v nếu chưa chủ động xóa dữ liệu của project.
- [ ] Kiểm tra external volume và các project khác có dùng chung resource không.
- [ ] Kiểm tra UID/GID, mode, filesystem và dung lượng.
- [ ] Xác nhận ứng dụng đã dừng hoặc backup nhất quán trước khi copy file dữ liệu.
- [ ] Ghi nhận volume source và mount target trong tài liệu vận hành.
- [ ] Sau khi up lại, xác minh dữ liệu và health của ứng dụng.

## Những nhầm lẫn thường gặp

### down luôn xóa volume

docker compose down giữ named volume theo mặc định. Tùy chọn -v mới yêu cầu xóa named volume do Compose quản lý và anonymous volume gắn vào container.

### down -v xóa mọi dữ liệu liên quan đến project

Lệnh này không xóa dữ liệu bind mount trên host và không xóa external volume. Tuy vậy, nó có thể xóa named volume quan trọng do Compose quản lý.

### Named volume là backup

Named volume giúp dữ liệu tồn tại qua vòng đời container. Nó không bảo vệ khỏi xóa nhầm, hỏng host, ransomware hoặc lỗi storage. Vẫn cần backup độc lập và kiểm tra restore.

### Bind mount và named volume giống nhau

Bind mount trỏ đến đường dẫn host cụ thể; named volume do Docker quản lý bằng tên. Cách quản lý quyền, tính di động và vòng đời khác nhau.

### Container được recreate thì dữ liệu luôn còn

Dữ liệu trong writable layer bị xóa cùng container. Chỉ dữ liệu nằm ở mount hoặc hệ thống lưu trữ bên ngoài mới tồn tại độc lập.

### Anonymous volume là lựa chọn tốt cho dữ liệu quan trọng

Anonymous volume khó nhận diện và tái sử dụng có chủ đích. Dùng named volume để có tên ổn định và quản lý rõ ràng.

### External volume sẽ bị Compose xóa khi down -v

External volume được quản lý bên ngoài và Compose không xóa nó. Người vận hành chịu trách nhiệm về vòng đời và backup.

### Có volume nghĩa là có thể copy file database bất kỳ lúc nào

Copy file database đang hoạt động có thể tạo bản sao không nhất quán. Dùng công cụ backup của database hoặc snapshot nhất quán.

## Tự kiểm tra

1. Writable layer khác named volume ở điểm nào khi container bị xóa?
2. Khi nào nên dùng named volume và khi nào nên dùng bind mount?
3. Vì sao Compose thường thêm project prefix vào tên volume?
4. external: true thay đổi trách nhiệm quản lý volume như thế nào?
5. docker compose down và docker compose down -v khác nhau ra sao?
6. Dữ liệu bind mount có bị xóa bởi down -v không? Giải thích.
7. Vì sao anonymous volume khó quản lý hơn named volume?
8. Mount một thư mục host vào đường dẫn đã có file trong image có thể gây hiện tượng gì?
9. Làm thế nào chứng minh dữ liệu trong named volume còn sau down rồi up?
10. Vì sao backup file dữ liệu database đang chạy có thể không nhất quán?
11. Làm thế nào khôi phục volume vào một volume mới mà vẫn giữ bản cũ để đối chiếu?
12. Hãy thiết kế Compose project có database volume, thư mục upload và thư mục cấu hình read-only; mô tả dữ liệu nào được giữ sau down và dữ liệu nào có thể bị xóa bởi down -v.

Khi khai báo rõ named volume, bind mount và external volume, đồng thời hiểu chính xác hành vi của down và down -v, người học có thể thay thế container và triển khai lại Compose project mà vẫn kiểm soát được dữ liệu cần bảo toàn.

