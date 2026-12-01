# Khai báo VOLUME và tác động đến lưu trữ khi chạy image

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi viết Dockerfile, chỉ thị `VOLUME` đánh dấu một đường dẫn trong filesystem của image là nơi dành cho dữ liệu được quản lý bên ngoài lớp ghi của container.

`VOLUME` ảnh hưởng đến cách Docker tạo và gắn lưu trữ khi container được tạo. Nếu người vận hành không chỉ định mount cho đường dẫn đó, Docker thường tạo một anonymous volume. Nếu cấu hình chạy chỉ định named volume hoặc bind mount, mount được chỉ định sẽ được gắn vào đường dẫn tương ứng. Dữ liệu trong volume có vòng đời độc lập với writable layer của container, vì vậy có thể tồn tại sau khi container bị xóa.

Hiểu đúng `VOLUME` giúp thiết kế image biết nơi lưu dữ liệu, chọn cách mount phù hợp, tránh mất dữ liệu khi thay container và xây dựng quy trình backup/restore có thể kiểm chứng.

## 1. `VOLUME` làm gì trong Dockerfile?

`VOLUME` khai báo một hoặc nhiều đường dẫn làm mount point cho dữ liệu. Cú pháp dạng JSON thường được khuyến nghị:

```dockerfile
VOLUME ["/var/lib/app"]
```

Có thể khai báo nhiều đường dẫn:

```dockerfile
VOLUME ["/var/lib/app", "/var/log/app"]
```

Chỉ thị này ghi thông tin volume vào cấu hình image. Nó không chỉ định thư mục trên máy host, không đặt tên cho volume, không chọn volume driver và không tạo một bản backup. Những lựa chọn đó được xác định khi tạo hoặc chạy container bằng Docker CLI, Compose hoặc công cụ điều phối.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
RUN useradd --system --uid 10001 app \
    && mkdir -p /var/lib/orders \
    && chown -R app:app /var/lib/orders

COPY --chown=app:app orders-api.jar /app/app.jar

VOLUME ["/var/lib/orders"]

USER app
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Image này đánh dấu `/var/lib/orders` là mount point dành cho dữ liệu ứng dụng. Khi tạo container, người vận hành có thể gắn named volume, bind mount hoặc để Docker tự tạo anonymous volume.

### `VOLUME` không phải là lệnh mount lúc build

Dockerfile được xử lý trong quá trình build để tạo image. `VOLUME` khai báo mount point trong image metadata; volume thực tế được tạo hoặc gắn khi container được tạo. Chỉ thị này không mount một thư mục host vào image và không xác định nơi dữ liệu sẽ nằm trên host.

Vì vậy, không thể dùng cú pháp như `VOLUME /host/path:/container/path` để khai báo bind mount. Việc ánh xạ đường dẫn host phải thực hiện ở runtime, ví dụ:

```bash
docker run --mount type=bind,src="$(pwd)/data",dst=/var/lib/orders my-orders-api:1.0
```

### Lưu ý khi ghi dữ liệu trong quá trình build

Không nên dựa vào các bước `RUN` sau `VOLUME` để tạo dữ liệu mặc định trong mount point. Theo hành vi Dockerfile, thay đổi được thực hiện trong volume sau khi volume đã được khai báo có thể không được giữ trong image. Nếu image cần có nội dung mẫu để khởi tạo volume, hãy chuẩn bị nội dung đó trước chỉ thị `VOLUME` và kiểm tra hành vi copy-up khi container được tạo.

Ví dụ:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/app \
    && printf 'initial configuration\n' > /var/lib/app/default.txt

VOLUME ["/var/lib/app"]
```

Khi Docker tạo volume rỗng tại mount point này, nội dung có sẵn trong image ở đường dẫn đó thường được sao chép vào volume theo cơ chế copy-up mặc định. Có thể tắt việc sao chép nội dung ban đầu bằng tùy chọn `volume-nocopy` ở mount phù hợp.

## 2. Writable layer và volume khác nhau thế nào?

Container được tạo từ image có một writable layer riêng. Những thay đổi trong filesystem không được mount ra ngoài thường được ghi vào lớp này. Khi container bị xóa, writable layer cũng bị xóa. Volume là vùng lưu trữ do Docker quản lý, được gắn vào filesystem của container và tồn tại độc lập với writable layer.

```mermaid
flowchart TD
    A[Image: các layer chỉ đọc] --> D[Filesystem nhìn thấy trong container]
    B[Writable layer của container] --> D
    C[Volume gắn tại /var/lib/app] --> D
    D --> E[Ứng dụng đọc và ghi file]
    B --> F[Mất khi container bị xóa]
    C --> G[Tồn tại độc lập theo vòng đời volume]
```

| Tiêu chí | Writable layer | Volume |
| --- | --- | --- |
| Nơi lưu | Lớp ghi riêng của container | Vùng lưu trữ do engine hoặc volume driver quản lý |
| Vòng đời | Gắn với container | Độc lập với container |
| Dùng chung giữa container | Không phải mục đích thông thường | Có thể gắn vào nhiều container |
| Hiệu năng | Phụ thuộc storage driver và lớp ghi | Thường phù hợp hơn cho dữ liệu cần ghi thường xuyên |
| Backup | Thường khó tách riêng khỏi trạng thái container | Có thể backup volume bằng công cụ phù hợp |
| Dữ liệu sau khi xóa container | Bị xóa cùng container | Thường vẫn còn cho tới khi volume bị xóa |

Volume phù hợp cho dữ liệu cần tồn tại qua lần cập nhật hoặc thay thế container, chẳng hạn database, file upload, chỉ mục hoặc dữ liệu ứng dụng. Writable layer phù hợp với thay đổi tạm thời trong vòng đời container, như file cache có thể tạo lại hoặc dữ liệu thử nghiệm không cần giữ.

## 3. Điều gì xảy ra khi tạo container từ image có `VOLUME`?

Khi Docker tạo container từ image có `VOLUME` và người vận hành không chỉ định mount khác tại đường dẫn đó, Docker tạo một anonymous volume và gắn nó vào mount point. Mỗi container mới có thể nhận một anonymous volume riêng. Tên volume thường là một chuỗi định danh dài do Docker sinh tự động.

Nếu người vận hành chỉ định named volume hoặc bind mount tại cùng đường dẫn, mount được chỉ định sẽ được sử dụng. Điều này cho phép cùng một image được triển khai với các lựa chọn lưu trữ khác nhau tùy môi trường.

### Nội dung có sẵn tại mount point: copy-up

Khi một volume mới và rỗng được gắn vào thư mục trong container mà thư mục đó đã có nội dung trong image, Docker mặc định sao chép nội dung ban đầu từ image vào volume. Cơ chế này thường được gọi là copy-up. Sau khi mount, ứng dụng nhìn thấy nội dung từ volume; nội dung nằm bên dưới mount point trong image bị che khuất.

Ví dụ image có file `/var/lib/app/default.json`. Khi volume rỗng được gắn vào `/var/lib/app`, Docker có thể sao chép file đó vào volume trước khi tiến trình ứng dụng sử dụng. Các lần chạy tiếp theo với cùng named volume sẽ nhìn thấy dữ liệu đã có trong volume, kể cả khi image mới chứa file mặc định khác.

Nếu muốn gắn volume rỗng mà không sao chép nội dung từ image, có thể dùng `volume-nocopy`:

```bash
docker run -d \
  --name app-empty-data \
  --mount type=volume,src=app-data,dst=/var/lib/app,volume-nocopy \
  my-app:1.0
```

Tùy chọn này hữu ích khi ứng dụng tự khởi tạo thư mục dữ liệu và không muốn nội dung có sẵn trong image được sao chép vào volume. Cần kiểm tra ứng dụng có yêu cầu file hoặc thư mục mặc định hay không trước khi dùng.

### Mount che khuất nội dung tại đích

Khi mount một volume hoặc bind mount lên một đường dẫn, nội dung đã có ở đường dẫn đó trong container bị che khuất trong thời gian mount hoạt động. Dữ liệu bên dưới vẫn thuộc image hoặc writable layer nhưng ứng dụng không nhìn thấy qua mount point.

Điều này có thể gây nhầm lẫn khi mount một thư mục host rỗng vào `/usr/share/nginx/html`: trang web mẫu có trong image Nginx sẽ bị che khuất và server có thể trả về nội dung trống hoặc lỗi. Hãy kiểm tra nội dung nguồn trước khi mount.

## 4. Anonymous volume và named volume

Docker hỗ trợ hai loại volume thường gặp.

### Anonymous volume

Anonymous volume được Docker tạo tự động, không có tên do người dùng đặt. Nó thường được tạo khi image khai báo `VOLUME` nhưng container không được cung cấp volume cụ thể tại mount point đó.

Ví dụ:

```bash
docker run -d --name app-auto-volume my-app:1.0
```

Nếu image khai báo `VOLUME ["/var/lib/app"]`, Docker tạo volume ẩn danh và gắn vào đường dẫn đó. Có thể xem tên volume bằng:

```bash
docker inspect app-auto-volume --format '{{json .Mounts}}'
docker volume ls
```

Anonymous volume có thể tồn tại sau khi container bị xóa. Lệnh `docker rm` thông thường không tự xóa volume; `docker rm -v` xóa anonymous volume được gắn với container đó. Khi dùng `docker run --rm`, Docker tự dọn anonymous volume gắn với container khi container được xóa. Hãy xác minh hành vi của lệnh dọn dẹp trước khi áp dụng với dữ liệu cần giữ.

Anonymous volume hữu ích khi cần một mount point tự động hoặc dữ liệu tạm thời gắn với một lần chạy. Tuy nhiên, do tên được sinh tự động, việc tìm và tái sử dụng volume qua nhiều lần triển khai khó rõ ràng hơn.

### Named volume

Named volume có tên do người vận hành đặt, dễ tham chiếu trong lệnh và cấu hình triển khai. Tạo volume:

```bash
docker volume create orders-data
```

Gắn volume vào container:

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.0
```

Hoặc dùng cú pháp ngắn:

```bash
docker run -d \
  --name orders-api \
  -v orders-data:/var/lib/orders \
  my-orders-api:1.0
```

Nếu named volume chưa tồn tại, Docker có thể tạo nó khi container được tạo với cú pháp mount phù hợp. Dùng `docker volume create` trước giúp việc chuẩn bị và kiểm tra rõ ràng hơn.

Named volume phù hợp cho dữ liệu cần giữ qua các lần thay container, cần có tên ổn định và cần được quản lý độc lập. Tuy vậy, volume không tự động là bản backup; người vận hành vẫn phải có quy trình sao lưu, kiểm tra và phục hồi.

## 5. `VOLUME` và các kiểu mount khi chạy container

Chỉ thị `VOLUME` trong image đánh dấu mount point. Khi chạy container, người vận hành có thể lựa chọn named volume, anonymous volume hoặc bind mount.

| Kiểu mount | Ví dụ | Vị trí dữ liệu | Mục đích |
| --- | --- | --- | --- |
| Named volume | `orders-data:/var/lib/orders` | Docker volume store hoặc backend do driver quản lý | Dữ liệu bền vững, dễ quản lý bằng tên |
| Anonymous volume | Tự tạo từ `VOLUME` hoặc mount không chỉ định tên | Docker volume store | Mount tự động, không cần đặt tên |
| Bind mount | `./data:/var/lib/orders` | Đường dẫn cụ thể trên host | Chia sẻ file giữa host và container |
| tmpfs | `type=tmpfs` | Bộ nhớ của host/kernel, không lưu bền vững | Dữ liệu tạm thời cần tránh ghi xuống storage lâu dài |

### Named volume bằng `--mount`

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.0
```

`--mount` khai báo rõ loại mount, nguồn và đích. Với volume, có thể thêm các tùy chọn như `volume-nocopy` khi cần.

### Bind mount bằng `--mount`

```bash
mkdir -p ./local-orders-data

docker run -d \
  --name orders-api-dev \
  --mount type=bind,src="$(pwd)/local-orders-data",dst=/var/lib/orders \
  my-orders-api:1.0
```

Bind mount gắn trực tiếp đường dẫn host vào container. Nó hữu ích khi phát triển hoặc khi cần thao tác file từ host, nhưng phụ thuộc đường dẫn và quyền của host. Với cú pháp `--mount`, Docker thường báo lỗi nếu source path không tồn tại; cú pháp `-v` có thể tự tạo thư mục nguồn trong một số trường hợp, vì vậy `--mount` giúp phát hiện sai đường dẫn rõ hơn.

### Mount chỉ đọc

Nếu ứng dụng chỉ cần đọc dữ liệu, có thể gắn volume hoặc bind mount ở chế độ chỉ đọc:

```bash
docker run --rm \
  --mount type=volume,src=orders-data,dst=/var/lib/orders,readonly \
  my-report-tool:1.0
```

Chế độ chỉ đọc giúp giảm nguy cơ tiến trình ghi nhầm dữ liệu. Nó không thay thế phân quyền của hệ điều hành và không bảo vệ volume khỏi thao tác xóa hoặc thay đổi do quản trị viên thực hiện trên host.

## 6. `VOLUME` trong Compose

Docker Compose giúp khai báo mount và vòng đời volume cùng service. Ví dụ:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

Compose tạo hoặc sử dụng named volume `orders-data` và gắn vào `/var/lib/orders` trong container `api`. Volume được đặt trong project scope theo tên mặc định do Compose tạo, trừ khi cấu hình tên thực tế riêng.

Có thể khai báo bind mount cho source code hoặc file cấu hình:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - ./config:/app/config:ro
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

Trong ví dụ, `./config` là bind mount chỉ đọc; `orders-data` là named volume. Hai kiểu mount có vòng đời và vị trí lưu trữ khác nhau.

### External volume

Nếu volume đã được tạo và quản lý bên ngoài Compose project, có thể khai báo là external:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - shared-orders-data:/var/lib/orders

volumes:
  shared-orders-data:
    external: true
    name: orders-data
```

Compose sử dụng volume `orders-data` đã tồn tại và không tạo hoặc quản lý vòng đời xóa nó như volume nội bộ của project. Cần tạo volume trước bằng `docker volume create orders-data` và quản lý nó theo quy trình riêng.

### Dọn dẹp volume bằng Compose

```bash
# Dừng và xóa container/network của project, giữ named volumes
docker compose down

# Xóa cả named volumes được khai báo trong project
docker compose down -v
```

Tùy chọn `-v` có thể xóa dữ liệu bền vững. Không chạy lệnh này nếu volume còn chứa dữ liệu cần giữ. External volumes không bị Compose xóa theo vòng đời project.

## 7. Dữ liệu volume tồn tại qua vòng đời container

Một lợi ích chính của volume là tách dữ liệu khỏi container. Có thể xóa container cũ, tạo container mới từ image khác và gắn lại cùng volume.

```mermaid
flowchart LR
    A[Image v1] --> B[Container v1]
    V[(Named volume orders-data)] --> B
    B -->|Xóa container| C[Container v1 removed]
    V --> D[Volume vẫn tồn tại]
    E[Image v2] --> F[Container v2]
    D --> F
```

Ví dụ cập nhật ứng dụng:

```bash
docker stop orders-api
docker rm orders-api

docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.1
```

Container mới dùng image `1.1` nhưng tiếp tục nhìn thấy dữ liệu trong `orders-data`. Việc cập nhật schema hoặc định dạng dữ liệu vẫn cần quy trình migration tương thích với phiên bản ứng dụng mới. Volume tồn tại không có nghĩa dữ liệu tự động tương thích với mọi phiên bản.

### Chia sẻ volume giữa nhiều container

Một named volume có thể được gắn vào nhiều container. Điều này hữu ích khi một container tạo dữ liệu và container khác đọc hoặc xử lý dữ liệu đó. Tuy nhiên, nhiều tiến trình ghi đồng thời vào cùng thư mục có thể gây xung đột, hỏng file hoặc vi phạm giả định của ứng dụng.

Với database, không nên cho nhiều instance database cùng mở một data directory nếu hệ quản trị cơ sở dữ liệu không hỗ trợ cấu hình đó. Việc dùng chung volume không thay thế replication, locking hoặc cơ chế đồng bộ dữ liệu ở tầng ứng dụng.

## 8. Quyền truy cập và bảo mật dữ liệu volume

Tiến trình trong container có thể chạy bằng UID/GID khác người dùng host. Nếu user trong container không có quyền đọc hoặc ghi volume, ứng dụng có thể báo `Permission denied` khi khởi động hoặc lưu dữ liệu.

Ví dụ Dockerfile tạo user không đặc quyền và thư mục dữ liệu:

```dockerfile
FROM alpine:3.20

RUN addgroup -S app \
    && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown -R app:app /var/lib/app

VOLUME ["/var/lib/app"]
USER app
CMD ["sh", "-c", "while true; do sleep 3600; done"]
```

Nếu volume rỗng được tạo từ mount point có ownership phù hợp, dữ liệu khởi tạo có thể được sao chép cùng quyền tương ứng. Với volume đã tồn tại hoặc bind mount từ host, quyền hiện tại có thể khác. Hãy kiểm tra:

```bash
docker exec app id
docker exec app ls -ldn /var/lib/app
docker inspect app --format '{{json .Mounts}}'
```

Không giải quyết lỗi quyền bằng cách mặc định chạy container với root hoặc `chmod -R 777`. Hãy xác định UID/GID cần thiết, điều chỉnh quyền ở đúng thư mục và chỉ cấp quyền tối thiểu. Trên hệ thống có SELinux, có thể cần nhãn bảo mật phù hợp cho bind mount theo chính sách của host.

### Bảo vệ dữ liệu nhạy cảm

Volume có thể chứa file upload, dữ liệu người dùng, database hoặc secret. Cần giới hạn quyền truy cập host, quyền mount vào container và quyền backup. Không đưa dữ liệu thật nhạy cảm vào volume lab dùng chung; dùng dữ liệu giả lập khi học tập.

Một container có quyền ghi volume có thể sửa hoặc xóa dữ liệu trong volume. Mount chỉ đọc khi có thể, tách volume theo ứng dụng và không gắn các thư mục nhạy cảm của host nếu không cần thiết.

## 9. Backup và restore volume

Volume tách dữ liệu khỏi container nhưng không tự động sao lưu. Nếu volume bị xóa, storage bị lỗi hoặc ứng dụng ghi hỏng dữ liệu, nội dung có thể mất. Cần xác định RPO/RTO, lịch backup, thời gian lưu trữ và quy trình thử restore.

### Backup file volume bằng container helper

Với dữ liệu file đơn giản, có thể mount volume vào một container helper ở chế độ chỉ đọc rồi tạo tar archive ra thư mục backup trên host:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=orders-data,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/orders-data.tar.gz .
```

Lệnh này minh họa việc đóng gói nội dung volume thành file tar gzip. Cần bảo đảm ứng dụng không thay đổi dữ liệu trong lúc backup nếu yêu cầu bản sao nhất quán. Với database đang hoạt động, ưu tiên công cụ backup/dump native của hệ quản trị hoặc cơ chế snapshot nhất quán do storage backend hỗ trợ.

### Restore vào volume mới

```bash
docker volume create orders-data-restored

docker run --rm \
  --mount type=volume,src=orders-data-restored,dst=/target \
  --mount type=bind,src="$(pwd)/backups",dst=/backup,readonly \
  alpine:3.20 \
  tar -C /target -xzf /backup/orders-data.tar.gz
```

Sau khi restore, gắn `orders-data-restored` vào container ứng dụng, kiểm tra ownership, quyền truy cập và tính toàn vẹn dữ liệu. Với database, cần khôi phục bằng quy trình phù hợp với loại backup đã tạo.

### Backup không đồng nghĩa với export container

`docker export` xuất filesystem của container nhưng không đưa nội dung volume được mount vào archive. `docker commit` cũng không phải công cụ backup volume. Nếu dữ liệu nằm trong volume, phải backup volume riêng hoặc dùng công cụ của ứng dụng. Tương tự, `docker save` chỉ lưu image, không lưu dữ liệu runtime trong volume.

## 10. Kiểm tra volume và điều tra lỗi

Các lệnh thường dùng:

```bash
# Liệt kê volume
docker volume ls

# Xem thông tin một volume
docker volume inspect orders-data

# Xem container đang mount volume nào
docker inspect orders-api --format '{{json .Mounts}}'

# Xem dung lượng filesystem từ bên trong container
docker exec orders-api df -h /var/lib/orders
```

`docker volume inspect` hiển thị driver, mountpoint hoặc thông tin driver tùy nền tảng. Không nên chỉnh sửa trực tiếp file trong thư mục nội bộ của Docker volume store khi Docker đang quản lý volume; dùng container helper hoặc công cụ volume driver để truy cập dữ liệu.

### Các tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Dữ liệu biến mất sau khi tạo container mới | Dữ liệu trước đó nằm trong writable layer hoặc anonymous volume mới được tạo | Kiểm tra `.Mounts`; chuyển sang named volume và gắn lại cùng tên |
| Ứng dụng thấy thư mục trống | Mount rỗng che khuất nội dung trong image hoặc source bind mount rỗng | Kiểm tra source, mount destination và copy-up |
| Không ghi được dữ liệu | UID/GID, mode hoặc SELinux label không phù hợp | Kiểm tra `id`, ownership, mode và nhãn bảo mật |
| Có nhiều volume không rõ tên | Image khai báo `VOLUME` và container tự tạo anonymous volume | Dùng `docker inspect`, đặt named volume rõ ràng và dọn volume thừa sau khi xác minh |
| Volume mới có file mặc định từ image | Docker copy-up nội dung tại mount point | Kiểm tra dữ liệu ban đầu; dùng `volume-nocopy` nếu thực sự không cần copy |
| `docker export` không có dữ liệu ứng dụng | Dữ liệu được lưu trong volume | Backup volume riêng hoặc dùng backup native của ứng dụng |
| Compose xóa mất dữ liệu | Dùng `docker compose down -v` hoặc thao tác xóa volume | Khôi phục từ backup; điều chỉnh quy trình dọn dẹp |

### Dọn volume an toàn

Trước khi xóa volume, kiểm tra volume có đang được container nào sử dụng và dữ liệu có cần giữ hay không:

```bash
docker ps -a
docker volume inspect orders-data
docker volume ls
```

Docker không cho xóa volume đang được container sử dụng. Sau khi xác nhận dữ liệu không còn cần thiết và đã backup nếu cần, mới xóa:

```bash
docker volume rm orders-data
```

Lệnh `docker volume prune` có thể xóa nhiều volume không được sử dụng. Không dùng lệnh prune toàn cục trên máy có dữ liệu của dự án khác nếu chưa rà soát danh sách volume và chính sách lưu trữ.

## 11. Ví dụ tổng hợp: image có VOLUME và triển khai bằng named volume

Giả sử ứng dụng ghi file đơn hàng vào `/var/lib/orders`. Dockerfile:

```dockerfile
FROM alpine:3.20

RUN addgroup -S app \
    && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/orders \
    && chown -R app:app /var/lib/orders

WORKDIR /app
COPY --chown=app:app write-order.sh /app/write-order.sh
RUN chmod +x /app/write-order.sh

VOLUME ["/var/lib/orders"]
USER app
ENTRYPOINT ["/app/write-order.sh"]
```

Script `write-order.sh`:

```sh
#!/bin/sh
set -eu

printf '%s\n' "order created at $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  >> /var/lib/orders/orders.log

cat /var/lib/orders/orders.log
```

Build image và tạo named volume:

```bash
docker build -t order-writer:1.0 .
docker volume create orders-data
```

Chạy container với volume:

```bash
docker run --name order-writer-1 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  order-writer:1.0
```

Xóa container và tạo container mới dùng cùng volume:

```bash
docker rm order-writer-1

docker run --name order-writer-2 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  order-writer:1.0
```

Lần chạy thứ hai đọc được các dòng đã ghi trong lần chạy trước và thêm một dòng mới. Dữ liệu tồn tại vì được lưu trong named volume `orders-data`, không nằm trong writable layer của container.

## 12. Những ngộ nhận thường gặp

**“`VOLUME` lưu dữ liệu trực tiếp trong image.”** `VOLUME` chỉ đánh dấu mount point trong image metadata. Dữ liệu runtime được lưu trong volume hoặc mount do engine gắn vào khi tạo container.

**“Khai báo `VOLUME` tự chọn thư mục host.”** Dockerfile không chỉ định host path hay tên volume. Người vận hành chọn named volume hoặc bind mount lúc chạy container; nếu không chỉ định, Docker có thể tạo anonymous volume.

**“Xóa container luôn xóa volume.”** Volume có vòng đời riêng. Anonymous volume thường vẫn tồn tại khi xóa container bằng `docker rm` thông thường; cần hiểu rõ tùy chọn dọn dẹp và kiểm tra trước khi xóa.

**“Volume mới luôn trống.”** Nếu mount point trong image có nội dung, Docker mặc định có thể copy-up nội dung đó vào volume rỗng. Có thể dùng `volume-nocopy` khi cần tắt hành vi này.

**“Mount volume không ảnh hưởng file trong image.”** Mount che khuất nội dung bên dưới mount point trong khi mount hoạt động. Nếu source rỗng, ứng dụng có thể không còn nhìn thấy file mặc định của image.

**“Volume là bản backup.”** Volume chỉ là nơi lưu dữ liệu độc lập với container. Nó vẫn có thể bị xóa, hỏng hoặc bị ứng dụng ghi sai; cần backup và thử restore riêng.

**“`docker export` hoặc `docker save` sẽ sao lưu dữ liệu volume.”** `export` không xuất nội dung volume; `save` chỉ lưu image. Volume cần được backup bằng công cụ phù hợp.

## Kết luận

Chỉ thị `VOLUME` đánh dấu một mount point trong image và ảnh hưởng đến cách Docker tạo lưu trữ khi container chạy. Nếu không chỉ định mount, Docker có thể tạo anonymous volume; nếu chỉ định named volume hoặc bind mount, dữ liệu được gắn theo cấu hình runtime. Volume tách dữ liệu khỏi writable layer, cho phép giữ lại dữ liệu khi thay container, nhưng không tự tạo backup và không quản lý quyền truy cập thay cho người vận hành.

Khi thiết kế image, hãy khai báo `VOLUME` cho đường dẫn dữ liệu cần tách khỏi container, chuẩn bị nội dung mặc định trước chỉ thị này nếu cần copy-up và không dựa vào các bước build sau `VOLUME` để cập nhật dữ liệu. Khi triển khai, ưu tiên named volume cho dữ liệu bền vững, dùng bind mount khi cần chia sẻ đường dẫn host, kiểm tra quyền UID/GID và xác định rõ hành vi xóa volume. Một quy trình backup/restore riêng giúp bảo vệ dữ liệu qua các lần nâng cấp và thay thế container.
