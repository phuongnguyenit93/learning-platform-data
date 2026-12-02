# Tạo, gắn, kiểm tra và xóa named volume

## 1. Mục tiêu và phạm vi

Container thường có filesystem riêng được tạo từ image và writable layer. Khi container bị xóa, writable layer cũng mất theo. Dữ liệu cần tồn tại qua nhiều lần tạo lại container, chẳng hạn dữ liệu database, file upload, chỉ mục hoặc trạng thái ứng dụng, cần được lưu ở một vùng có vòng đời độc lập hơn.

Docker volume là cơ chế lưu trữ do Docker quản lý và gắn vào một đường dẫn trong container. **Named volume** có tên do người vận hành hoặc cấu hình triển khai đặt, vì vậy có thể được tham chiếu lại khi tạo container mới. Volume tồn tại độc lập với vòng đời của container sử dụng nó; xóa container không tự động xóa named volume.

Bài học thuộc chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Named volume là một cách lưu dữ liệu bền vững cho workload container và cần được quản lý như một tài nguyên riêng.

Sau bài học, người học có thể:

- Giải thích named volume và phân biệt nó với writable layer, anonymous volume, bind mount và tmpfs.
- Tạo, liệt kê, kiểm tra và gắn named volume vào container.
- Chọn chế độ read-write hoặc read-only và hiểu ảnh hưởng đến quyền truy cập.
- Chia sẻ volume giữa các container khi ứng dụng cho phép.
- Kiểm tra dữ liệu, backup, restore và quản lý quyền sở hữu file.
- Ngắt sử dụng và xóa volume an toàn, tránh xóa nhầm dữ liệu còn cần.

## 2. Named volume là gì?

Named volume là một vùng lưu trữ được Docker quản lý dưới một tên xác định. Docker tạo và theo dõi volume thông qua volume driver. Với driver `local` mặc định trên Docker Engine Linux, dữ liệu thường được lưu dưới thư mục quản lý của Docker trên host; người dùng container truy cập dữ liệu thông qua mount point bên trong container.

Ví dụ, volume tên `orders-data` có thể được gắn vào đường dẫn `/var/lib/orders`:

~~~bash
docker volume create orders-data

docker run -d \
  --name orders-api \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

Ứng dụng ghi vào `/var/lib/orders` sẽ ghi vào volume. Khi xóa container `orders-api` rồi tạo container mới và gắn lại `orders-data` vào đúng đường dẫn, dữ liệu vẫn còn.

### 2.1. Vòng đời volume độc lập với container

~~~mermaid
flowchart TD
    A["docker volume create orders-data"] --> B["Named volume tồn tại"]
    B --> C["Container A gắn volume"]
    C --> D["Ứng dụng ghi dữ liệu"]
    D --> E["Xóa container A"]
    E --> F["Volume vẫn tồn tại"]
    F --> G["Container B gắn lại volume"]
    G --> H["Ứng dụng đọc dữ liệu cũ"]
    H --> I["docker volume rm orders-data khi không còn sử dụng"]
~~~

Volume được tạo một lần và có thể được gắn vào các container ở những thời điểm khác nhau. Dữ liệu chỉ được xóa khi volume bị xóa hoặc dữ liệu bên trong bị ứng dụng hay thao tác quản trị thay đổi.

### 2.2. Named volume và anonymous volume

Named volume có tên do người dùng chỉ định:

~~~bash
docker volume create orders-data
docker run -d --name api --mount type=volume,source=orders-data,target=/data app:1.0
~~~

Anonymous volume không có tên do người dùng đặt; Docker tạo một định danh riêng khi khai báo volume mà không cung cấp source:

~~~bash
docker run -d --name api -v /data app:1.0
~~~

Anonymous volume hữu ích khi image cần một vùng lưu trữ nhưng người dùng không cần tham chiếu nó bằng tên. Với dữ liệu cần giữ và gắn lại có chủ đích, named volume dễ quản lý, backup và chia sẻ hơn.

### 2.3. So sánh các kiểu lưu trữ

| Kiểu lưu trữ | Nơi quản lý dữ liệu | Vòng đời điển hình | Trường hợp phù hợp |
|---|---|---|---|
| Writable layer | Layer ghi của container | Đi cùng container | File tạm hoặc thay đổi không cần giữ khi tạo lại container |
| Named volume | Docker volume driver | Độc lập với container | Database, upload, dữ liệu ứng dụng cần giữ |
| Anonymous volume | Docker volume driver, tên do Docker sinh | Độc lập nhưng khó tham chiếu hơn | Image cần vùng lưu trữ mặc định |
| Bind mount | Đường dẫn cụ thể trên host | Do host quản lý | Source code, file cấu hình hoặc thư mục host cần chia sẻ |
| tmpfs | Bộ nhớ trên host, hiển thị trong container | Tạm thời, mất khi container dừng/host khởi động lại | Cache hoặc dữ liệu tạm nhạy cảm không cần lưu bền vững |

Named volume không đồng nghĩa với backup. Nó giúp dữ liệu tách khỏi vòng đời container, nhưng vẫn cần chính sách sao lưu, phục hồi, retention và kiểm soát truy cập.

## 3. Tạo named volume

### 3.1. Tạo volume cơ bản

Dùng `docker volume create`:

~~~bash
docker volume create orders-data
~~~

Nếu không chỉ định driver, Docker dùng driver mặc định `local`. Nếu tên volume đã tồn tại, Docker trả về tên volume đó; lệnh không tạo một bản sao dữ liệu mới.

Có thể đặt label để ghi metadata phục vụ quản trị:

~~~bash
docker volume create \
  --label app=orders \
  --label environment=production \
  orders-data
~~~

Label giúp lọc và nhận diện tài nguyên. Không nên đưa secret hoặc dữ liệu nhạy cảm vào label vì metadata có thể hiển thị qua công cụ quản trị.

### 3.2. Tạo volume với driver cụ thể

~~~bash
docker volume create \
  --driver local \
  orders-data
~~~

Driver `local` là lựa chọn mặc định cho lưu trữ do Docker host quản lý. Docker còn hỗ trợ volume plugin và các driver khác để tích hợp lưu trữ ngoài, tùy môi trường cài đặt.

Ví dụ tạo volume với driver có tên do plugin cung cấp:

~~~bash
docker volume create \
  --driver example-storage-driver \
  orders-shared
~~~

Tên driver ở ví dụ là placeholder. Driver thực tế phải được cài, cấu hình và hỗ trợ bởi Docker Engine. Khi dùng storage ngoài, cần hiểu cơ chế xác thực, tính sẵn sàng, hiệu năng, quyền truy cập và hành vi khi node mất kết nối.

### 3.3. Tạo local volume với tùy chọn mount

Driver `local` có thể nhận các tùy chọn theo nền tảng, ví dụ mount một filesystem hoặc NFS. Cú pháp phụ thuộc hệ điều hành và cấu hình host. Một ví dụ minh họa trên Linux:

~~~bash
docker volume create \
  --driver local \
  --opt type=nfs \
  --opt o=addr=10.20.0.15,rw,nfsvers=4 \
  --opt device=:/exports/orders \
  orders-nfs
~~~

Ví dụ giả định host có quyền truy cập NFS server, đường dẫn export tồn tại và các tùy chọn được hỗ trợ. Không áp dụng nguyên lệnh này cho mọi môi trường. Với storage từ xa, cần phối hợp với quản trị hạ tầng để xác định mount option, network, credential và chính sách phục hồi.

## 4. Liệt kê và kiểm tra named volume

### 4.1. Liệt kê volume

~~~bash
docker volume ls
~~~

Có thể lọc theo driver hoặc label:

~~~bash
docker volume ls --filter driver=local
docker volume ls --filter label=app=orders
~~~

Danh sách cho biết tên và driver. Đây là bước đầu để xác nhận volume đã được tạo và phát hiện volume không còn gắn với workload nào.

### 4.2. Xem chi tiết bằng inspect

~~~bash
docker volume inspect orders-data
~~~

Kết quả thường có các trường:

- `Name`: tên volume.
- `Driver`: volume driver đang quản lý.
- `Mountpoint`: đường dẫn mount point mà Docker báo cáo trên host.
- `Scope`: phạm vi quản lý, thường là local với driver local.
- `Options`: tùy chọn driver nếu có.
- `Labels`: metadata gắn với volume.

Có thể chỉ xem một số trường:

~~~bash
docker volume inspect \
  --format '{{.Name}} {{.Driver}} {{.Mountpoint}}' \
  orders-data
~~~

`Mountpoint` là thông tin để nhận diện nơi driver quản lý dữ liệu. Không nên tự ý sửa, di chuyển hoặc xóa file trực tiếp tại đường dẫn này khi Docker đang quản lý volume. Với Docker Desktop, rootless mode hoặc driver từ xa, đường dẫn có thể nằm trong môi trường máy ảo hoặc không đại diện cho một thư mục host mà người dùng có thể thao tác trực tiếp.

### 4.3. Kiểm tra volume đang được container nào sử dụng

~~~bash
docker ps -a --filter volume=orders-data
~~~

Có thể inspect từng container để xem mount:

~~~bash
docker inspect orders-api
~~~

Trong kết quả, trường `Mounts` cho biết source, destination, type và chế độ read/write. Có thể truy vấn riêng:

~~~bash
docker inspect \
  --format '{{json .Mounts}}' \
  orders-api
~~~

Lệnh kiểm tra này giúp xác nhận container đang gắn đúng volume và đúng đường dẫn đích.

## 5. Gắn named volume vào container

### 5.1. Dùng tùy chọn --mount

Cách khai báo rõ ràng là `--mount`:

~~~bash
docker run -d \
  --name orders-api \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

Các tham số:

- `type=volume`: loại mount là Docker volume.
- `source=orders-data`: tên volume cần gắn.
- `target=/var/lib/orders`: đường dẫn bên trong container.

Nếu volume chưa tồn tại, Docker có thể tạo volume theo tên được chỉ định trong quá trình tạo container. Dù vậy, tạo trước bằng `docker volume create` giúp quản trị và kiểm tra tài nguyên rõ ràng hơn.

Có thể khai báo read-only:

~~~bash
docker run -d \
  --name report-reader \
  --mount type=volume,source=orders-data,target=/data,readonly \
  report-image:1.0
~~~

Container chỉ đọc được dữ liệu qua mount này; ứng dụng không thể ghi vào volume tại đường dẫn `/data` qua mount read-only. Điều này không ngăn một container khác đang gắn volume ở chế độ read-write thay đổi dữ liệu.

### 5.2. Dùng cú pháp -v

Cú pháp ngắn `-v` cũng có thể gắn named volume:

~~~bash
docker run -d \
  --name orders-api \
  -v orders-data:/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

Cú pháp read-only:

~~~bash
docker run -d \
  --name report-reader \
  -v orders-data:/data:ro \
  report-image:1.0
~~~

`-v` ngắn gọn và thường gặp trong ví dụ Docker. `--mount` tường minh hơn vì phân tách loại mount, source, target và các tùy chọn thành từng trường; nó cũng dễ đọc khi cấu hình phức tạp.

### 5.3. So sánh --mount và -v

| Tiêu chí | --mount | -v |
|---|---|---|
| Cách viết | Các trường key=value | source:target[:options] |
| Độ tường minh | Cao, dễ nhận diện type/source/target | Ngắn gọn |
| Read-only | readonly hoặc ro | Hậu tố :ro |
| Tùy chọn volume | Có thể biểu diễn rõ bằng các trường mount | Dùng cú pháp hậu tố |
| Khả năng đọc khi cấu hình phức tạp | Thường dễ đọc hơn | Chuỗi ngắn có thể khó phân tích hơn |

Cả hai đều có thể dùng named volume. Với cấu hình production cần review, `--mount` thường làm ý định rõ hơn.

### 5.4. Đường dẫn target và dữ liệu có sẵn trong image

Khi mount volume vào một đường dẫn đã có dữ liệu trong image, Docker thường khởi tạo một volume rỗng bằng cách copy dữ liệu hiện có ở đường dẫn đó vào volume. Cơ chế này giúp image có thể cung cấp dữ liệu mặc định cho volume lần đầu.

Ví dụ, image có thư mục `/var/lib/orders` chứa file khởi tạo. Khi gắn volume rỗng vào đường dẫn này, nội dung có sẵn có thể được copy vào volume. Các lần tạo container sau sẽ sử dụng dữ liệu đã có trong volume.

Nếu không muốn Docker copy nội dung từ image vào volume rỗng, có thể dùng tùy chọn `volume-nocopy` với `--mount`:

~~~bash
docker run -d \
  --name clean-reader \
  --mount type=volume,source=orders-data,target=/data,volume-nocopy \
  report-image:1.0
~~~

Hành vi copy-up và tùy chọn volume-nocopy cần được hiểu rõ khi image chứa dữ liệu mẫu hoặc thư mục đã có file. Mount volume cũng che khuất nội dung tại đường dẫn target trong container; dữ liệu gốc trong image không bị xóa khỏi image nhưng không còn nhìn thấy qua mount khi container chạy.

## 6. Kiểm tra dữ liệu trong volume

### 6.1. Dùng container ứng dụng

Nếu ứng dụng có lệnh kiểm tra dữ liệu, nên dùng chính ứng dụng để xác nhận volume đã được gắn và dữ liệu đọc/ghi đúng. Cách này phản ánh quyền và hành vi thực tế của runtime.

### 6.2. Dùng container tiện ích

Có thể tạo một container tạm để xem nội dung volume:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'ls -la /data'
~~~

Container tiện ích chỉ gắn volume ở chế độ read-only, tránh vô tình sửa dữ liệu. Image Alpine ở ví dụ cần có shell và lệnh ls; nếu dùng image tối giản, hãy chọn công cụ kiểm tra phù hợp.

Để tạo một file kiểm tra trên volume trong môi trường lab:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data \
  alpine:3.21 \
  sh -c 'date -u > /data/created-at.txt'
~~~

Sau đó đọc lại:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  alpine:3.21 \
  cat /data/created-at.txt
~~~

Nếu container thứ hai đọc được nội dung đã ghi, có thể xác nhận dữ liệu nằm trong volume và tồn tại ngoài writable layer của container đầu tiên.

### 6.3. Không thao tác trực tiếp trên Mountpoint

Docker quản lý mount point và có thể dùng namespace, filesystem hoặc storage driver khác nhau. Không nên dùng trình quản lý file hay lệnh host để sửa dữ liệu trực tiếp bên trong mount point khi volume đang được container sử dụng. Hãy thao tác qua container được gắn volume hoặc công cụ backup phù hợp với driver.

## 7. Quyền sở hữu và quyền truy cập

### 7.1. UID/GID của tiến trình

Ứng dụng trong container thường chạy bằng một UID/GID. Nếu volume chứa file thuộc UID khác hoặc thư mục không có quyền ghi, ứng dụng có thể gặp lỗi permission denied.

Có thể xem user của image:

~~~bash
docker image inspect \
  --format '{{.Config.User}}' \
  registry.example.com/team/orders-api:1.0
~~~

Có thể kiểm tra quyền file bằng một container chẩn đoán có công cụ `ls -ln` hoặc `stat`. Dùng UID/GID số giúp tránh nhầm lẫn giữa tên user trong các image khác nhau.

### 7.2. Khởi tạo quyền cho volume

Một số image database hoặc ứng dụng có entrypoint thực hiện khởi tạo thư mục dữ liệu. Nếu cần tạo quyền rõ ràng, có thể dùng container init chạy với quyền phù hợp, sau đó ứng dụng chạy non-root.

Ví dụ trong môi trường lab:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,source=orders-data,target=/data \
  alpine:3.21 \
  sh -c 'chown -R 10001:10001 /data && chmod 750 /data'
~~~

Sau đó ứng dụng chạy bằng UID/GID 10001 có thể ghi nếu quyền và cấu trúc thư mục cho phép. Không nên mặc định chạy ứng dụng bằng root để tránh xử lý vấn đề quyền. Với volume lớn, `chown -R` có thể tốn thời gian; nên thiết kế ownership lúc khởi tạo hoặc dùng cơ chế phù hợp với storage driver.

### 7.3. Read-only mount và quyền trong ứng dụng

Read-only mount ngăn ghi qua mount point đó, nhưng không thay thế quyền file ở filesystem hoặc quyền của ứng dụng trên các đường dẫn khác. Một container có thể có volume read-only nhưng vẫn ghi vào writable layer hoặc volume khác. Cần xác định rõ đường dẫn dữ liệu nào được phép thay đổi.

## 8. Chia sẻ named volume giữa nhiều container

Một named volume có thể được gắn vào nhiều container. Ví dụ:

~~~bash
docker run -d \
  --name writer \
  --mount type=volume,source=shared-data,target=/data \
  writer-image:1.0

docker run -d \
  --name reader \
  --mount type=volume,source=shared-data,target=/data,readonly \
  reader-image:1.0
~~~

Container writer ghi dữ liệu; reader chỉ đọc. Đây là mô hình có thể phù hợp khi một workload tạo artifact và workload khác tiêu thụ chúng.

Tuy nhiên, việc hai container cùng mount một volume read-write không tự bảo đảm dữ liệu an toàn. Cần xem xét:

- Ứng dụng có hỗ trợ nhiều tiến trình cùng ghi hay không.
- File locking, transaction và tính nhất quán.
- Quyền sở hữu UID/GID giữa các image.
- Cơ chế xử lý file đang ghi dở hoặc crash.
- Hiệu năng và giới hạn của filesystem hoặc volume driver.

Đối với database, không nên gắn cùng một data directory read-write vào nhiều instance database độc lập nếu hệ quản trị không hỗ trợ mô hình đó. Volume chỉ cung cấp nơi lưu byte; tính nhất quán dữ liệu do ứng dụng và storage system quyết định.

## 9. Backup và restore named volume

### 9.1. Backup bằng container tiện ích

Có thể dùng một container tạm với volume dữ liệu và bind mount thư mục backup trên host:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine:3.21 \
  sh -c 'tar czf /backup/orders-data.tgz -C /data .'
~~~

Lệnh trên đọc dữ liệu từ named volume và tạo file archive trong thư mục hiện tại của host. `source="$PWD"` là ví dụ cho shell Linux/macOS; trên Windows PowerShell, cần dùng đường dẫn tuyệt đối phù hợp với Docker Desktop và cú pháp shell đang sử dụng.

Backup dạng file-level cần bảo đảm dữ liệu nhất quán. Với database đang hoạt động, chỉ tar thư mục dữ liệu khi database vẫn ghi có thể tạo bản backup không nhất quán. Nên dùng công cụ dump/backup native của database hoặc dừng/quiesce workload theo quy trình hỗ trợ trước khi snapshot file.

### 9.2. Restore vào volume

Đảm bảo volume đích đã được tạo và dữ liệu cũ đã được xử lý theo kế hoạch. Ví dụ giải nén archive vào volume:

~~~bash
docker volume create orders-data-restore

docker run --rm \
  --mount type=volume,source=orders-data-restore,target=/data \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar xzf /backup/orders-data.tgz -C /data'
~~~

Sau restore, kiểm tra file, quyền sở hữu và khả năng đọc của ứng dụng. Nếu backup được tạo từ UID/GID khác, có thể cần điều chỉnh ownership theo user mà ứng dụng sử dụng.

### 9.3. Chính sách backup

Một kế hoạch backup cần xác định:

- Dữ liệu nào phải backup và tần suất bao lâu.
- Thời gian lưu bản backup và vị trí lưu độc lập với host nguồn.
- Mã hóa, quyền truy cập và quản lý khóa.
- Cách kiểm tra tính toàn vẹn của archive hoặc snapshot.
- Quy trình restore và thời gian phục hồi mục tiêu.
- Cách kiểm thử restore định kỳ.

Một volume tồn tại sau khi container bị xóa không có nghĩa dữ liệu đã an toàn trước lỗi đĩa, lỗi host, xóa nhầm volume hoặc lỗi ứng dụng.

## 10. Named volume trong Docker Compose

Compose cho phép khai báo volume ở cấp project và tham chiếu từ service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - orders-data:/var/lib/orders

  report:
    image: registry.example.com/team/report:1.0
    volumes:
      - orders-data:/data:ro

volumes:
  orders-data:
    name: orders-data
~~~

Trong ví dụ, cả hai service dùng cùng named volume. Service report gắn read-only. Khai báo top-level `volumes` giúp Compose quản lý tài nguyên volume; `name` chỉ định tên thực tế của volume thay vì tên được tạo theo project prefix.

Có thể dùng external volume đã được tạo bên ngoài Compose:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
    external: true
    name: orders-data
~~~

Với `external: true`, Compose mong volume đã tồn tại và không quản lý vòng đời tạo/xóa của volume đó như volume nội bộ project. Nếu volume không tồn tại, quá trình triển khai sẽ báo lỗi.

Các lệnh thường dùng:

~~~bash
docker compose up -d
docker compose ps
docker compose down
~~~

`docker compose down` mặc định xóa container và network do Compose tạo, nhưng giữ named volume khai báo trong project. `docker compose down -v` yêu cầu xóa các named volume do Compose quản lý trong project cùng anonymous volume gắn với container; external volume không bị Compose xóa. Cần xác nhận dữ liệu đã backup và volume không dùng chung trước khi dùng.

## 11. Xóa named volume an toàn

### 11.1. Xác nhận volume không còn được sử dụng

Trước khi xóa, kiểm tra volume và các container đang tham chiếu:

~~~bash
docker volume inspect orders-data
docker ps -a --filter volume=orders-data
~~~

Nếu còn container tham chiếu volume, hãy dừng và xóa hoặc cập nhật container theo kế hoạch. Container đã dừng vẫn có thể giữ tham chiếu đến volume; vì vậy, cần kiểm tra toàn bộ container chứ không chỉ container đang chạy.

### 11.2. Xóa volume cụ thể

~~~bash
docker volume rm orders-data
~~~

Lệnh chỉ thành công khi volume không còn được container sử dụng và driver cho phép xóa. Xóa named volume sẽ xóa dữ liệu mà volume quản lý. Không thể khôi phục dữ liệu chỉ bằng cách tạo lại volume cùng tên.

### 11.3. Xóa volume không còn được sử dụng

Có thể xem danh sách volume trước:

~~~bash
docker volume ls
~~~

Lệnh prune xóa các volume không được container tham chiếu. Tùy chọn `-a` có thể bao gồm cả named volume không sử dụng, trong khi hành vi mặc định của Docker CLI thường giới hạn ở anonymous volume không sử dụng:

~~~bash
docker volume prune
docker volume prune --all
~~~

`docker volume prune --all` có thể xóa named volume không còn container tham chiếu, kể cả volume vẫn được giữ để dự phòng hoặc rollback. Hãy xem danh sách, label và chính sách retention trước khi chạy. Volume không được gắn vào container tại thời điểm kiểm tra không nhất thiết là dữ liệu có thể xóa.

### 11.4. Xóa container không đồng nghĩa xóa named volume

~~~bash
docker rm orders-api
~~~

Lệnh xóa container nhưng giữ named volume. Tùy chọn `-v` trong `docker rm` có thể xóa anonymous volume được gắn với container; named volume không bị xóa chỉ vì container bị xóa. Dù vậy, cần kiểm tra lệnh và tài nguyên cụ thể trước khi dọn dẹp.

## 12. Volume driver và giới hạn lưu trữ

Driver `local` phù hợp với dữ liệu được lưu trên Docker host. Khi dùng nhiều host, volume local trên mỗi host là các vùng lưu trữ khác nhau; cùng một tên volume không tự làm dữ liệu được đồng bộ giữa các node.

Để dùng storage dùng chung hoặc storage chuyên biệt, có thể cần volume plugin hoặc giải pháp của nền tảng. Khi lựa chọn driver, cần xem:

- Volume có sẵn ở node nào và khi workload di chuyển thì dữ liệu được truy cập ra sao.
- Cơ chế mount/unmount và xử lý node mất kết nối.
- Hiệu năng, latency, throughput và giới hạn IOPS.
- Quyền truy cập, encryption và xác thực.
- Snapshot, backup, replication và retention.
- Khả năng phục hồi khi driver hoặc storage backend lỗi.

Named volume là giao diện quản lý mount, không tự cung cấp replication, backup hoặc high availability. Những tính năng này phụ thuộc driver và storage backend.

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Ứng dụng báo permission denied | UID/GID hoặc mode của volume không phù hợp | Kiểm tra user container và quyền thư mục |
| Volume rỗng dù image có dữ liệu mẫu | Mount volume che khuất nội dung target hoặc volume đã tồn tại | Kiểm tra volume và hành vi copy-up |
| Không xóa được volume | Có container đang tham chiếu volume | Dùng docker ps -a --filter volume=... |
| Container mới không thấy dữ liệu cũ | Gắn nhầm volume hoặc mount vào đường dẫn khác | Kiểm tra source/target bằng docker inspect |
| Hai container ghi đè dữ liệu nhau | Cùng mount read-write nhưng ứng dụng không hỗ trợ concurrent access | Thiết kế locking, transaction hoặc phân vùng dữ liệu |
| Volume không có trên node khác | Driver local chỉ lưu trên host hiện tại | Dùng shared storage hoặc scheduling đúng node |
| Restore xong ứng dụng không khởi động | Sai ownership, permission, format hoặc dữ liệu backup không nhất quán | Kiểm tra log, quyền và quy trình backup |
| docker compose down -v làm mất dữ liệu | Volume thuộc project bị yêu cầu xóa | Xác nhận backup và external volume trước khi chạy |

Khi điều tra, nên kiểm tra lần lượt:

1. Volume có tồn tại không?
2. Container đang gắn đúng tên volume và đúng target không?
3. Mount là read-write hay read-only?
4. User của tiến trình có quyền đọc/ghi không?
5. Volume driver và node có truy cập được storage không?
6. Dữ liệu có được khởi tạo, backup hoặc restore đúng không?
7. Ứng dụng có hỗ trợ cách chia sẻ volume hiện tại không?

## 14. Bài thực hành: tạo, gắn, kiểm tra và xóa named volume

Bài thực hành dùng một volume có tên `lab-data` và image Alpine để minh họa vòng đời dữ liệu.

### Bước 1: tạo và kiểm tra volume

~~~bash
docker volume create lab-data
docker volume ls
docker volume inspect lab-data
~~~

Xác nhận volume xuất hiện trong danh sách và driver là `local` nếu dùng Docker Engine mặc định.

### Bước 2: ghi dữ liệu vào volume

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data,target=/data \
  alpine:3.21 \
  sh -c 'echo "persistent container data" > /data/message.txt'
~~~

Container kết thúc sau lệnh, nhưng named volume vẫn tồn tại.

### Bước 3: tạo container khác và đọc lại

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data,target=/data,readonly \
  alpine:3.21 \
  cat /data/message.txt
~~~

Kết quả mong đợi là nội dung `persistent container data`. Việc đọc được dữ liệu từ container mới chứng minh dữ liệu nằm trong volume độc lập với container ghi ban đầu.

### Bước 4: kiểm tra mount

~~~bash
docker volume inspect lab-data
docker ps -a --filter volume=lab-data
~~~

Container dùng `--rm` đã được xóa sau khi kết thúc nên có thể không còn xuất hiện trong danh sách container. Volume vẫn tồn tại cho đến khi bị xóa.

### Bước 5: xóa volume

~~~bash
docker volume rm lab-data
~~~

Nếu volume vẫn được container khác tham chiếu, Docker từ chối xóa. Trong bài thực hành, xác nhận không còn container sử dụng trước khi thực hiện.

### Bước 6: xác minh đã xóa

~~~bash
docker volume ls
docker volume inspect lab-data
~~~

Volume không còn trong danh sách. Lệnh inspect sẽ báo không tìm thấy volume. Dữ liệu trong volume đã bị xóa; muốn sử dụng lại cần tạo volume mới và restore dữ liệu nếu có backup.

## 15. Checklist vận hành named volume

Trước khi đưa volume vào workload, hãy xác nhận:

- Tên volume phản ánh ứng dụng hoặc mục đích lưu trữ.
- Driver và storage backend phù hợp với môi trường chạy.
- Đường dẫn target trong container đúng với cấu hình ứng dụng.
- Mount mode read-write/read-only được chọn theo nhu cầu.
- UID/GID và quyền thư mục cho phép tiến trình hoạt động đúng.
- Đã xác định hành vi copy-up khi gắn volume rỗng vào thư mục có dữ liệu trong image.
- Không có nhiều writer nếu ứng dụng không hỗ trợ concurrent access.
- Backup có tính nhất quán và đã thử restore.
- Retention giữ dữ liệu cần thiết cho rollback và điều tra.
- Việc xóa volume có bước kiểm tra container đang tham chiếu.
- Các lệnh prune hoặc Compose down -v được dùng theo chính sách đã xác nhận.
- Với volume dùng chung nhiều host, driver và backend có cơ chế sẵn sàng phù hợp.

## 16. Kết luận

Named volume là vùng lưu trữ do Docker quản lý và có tên ổn định để container có thể gắn lại qua nhiều lần tạo mới. `docker volume create` tạo volume; `docker volume ls` và `docker volume inspect` giúp kiểm tra; `docker run --mount type=volume` hoặc `-v` gắn volume vào đường dẫn trong container. Có thể gắn read-only, chia sẻ giữa container hoặc dùng volume driver phù hợp với storage backend.

Named volume tồn tại sau khi container bị xóa, nhưng không tự tạo bản backup hoặc bảo đảm dữ liệu nhất quán khi nhiều tiến trình cùng ghi. Cần quản lý UID/GID, quyền truy cập, backup/restore và retention theo yêu cầu ứng dụng. Trước khi xóa, hãy xác nhận volume không còn được container tham chiếu và dữ liệu không còn cần; `docker volume rm`, `docker volume prune` và `docker compose down -v` có thể làm mất dữ liệu.

Quản lý named volume tốt giúp tách dữ liệu khỏi vòng đời container, hỗ trợ thay thế workload và duy trì trạng thái ứng dụng. Quy trình tạo, gắn, kiểm tra, backup và xóa cần được thực hiện có chủ đích để dữ liệu bền vững, truy cập đúng quyền và có thể phục hồi khi cần.
