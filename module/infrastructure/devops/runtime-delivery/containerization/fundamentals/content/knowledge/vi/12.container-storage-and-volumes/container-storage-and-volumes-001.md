# Phân biệt writable layer, named volume, bind mount và tmpfs

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, bài học này giải thích bốn nơi thường được dùng để lưu dữ liệu của container: writable layer của container, named volume do Docker quản lý, bind mount trỏ đến đường dẫn trên host và tmpfs mount dùng vùng nhớ tạm. Mỗi loại có vòng đời, cách quản lý, hiệu năng và phạm vi truy cập khác nhau.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Khi triển khai ứng dụng, cần quyết định dữ liệu nào chỉ tồn tại trong một lần chạy, dữ liệu nào phải sống qua việc thay container, dữ liệu nào cần được chia sẻ với host và dữ liệu nào chỉ cần tồn tại tạm thời trong bộ nhớ.

## 1. Bốn nơi lưu dữ liệu trong container

Một container thường có filesystem được tạo từ các layer image chỉ đọc và một writable layer riêng cho container. Ngoài ra, Docker có thể gắn storage từ bên ngoài writable layer vào một đường dẫn trong container.

```mermaid
flowchart TB
    subgraph C[Container filesystem view]
        APP[Ứng dụng đọc/ghi tại /app hoặc /data]
        MNT[Mount point trong container]
        WL[Writable layer của container]
        APP --> MNT
        APP --> WL
    end
    IMG[Image layers chỉ đọc] --> WL
    VOL[Named volume do Docker quản lý] --> MNT
    BIND[Đường dẫn trên host] --> MNT
    TMP[tmpfs mount tạm thời] --> MNT
```

| Loại lưu trữ | Nơi dữ liệu được lưu | Có tồn tại sau khi xóa container? | Phù hợp với |
|---|---|---|---|
| Writable layer | Layer ghi riêng của container, nằm trên storage driver | Không; bị xóa cùng container | File tạm, thay đổi ngắn hạn, thử nghiệm |
| Named volume | Vùng lưu trữ được Docker quản lý độc lập với container | Có, cho đến khi volume bị xóa | Database, dữ liệu ứng dụng cần tồn tại lâu dài |
| Bind mount | Một đường dẫn cụ thể trên filesystem host | Có, vì dữ liệu nằm trên host | Source code, cấu hình, dữ liệu cần chia sẻ trực tiếp với host |
| tmpfs | Filesystem tạm trong bộ nhớ của host/kernel môi trường chạy | Không; dữ liệu mất khi container dừng hoặc mount bị tháo | Cache tạm, file trung gian, dữ liệu ngắn hạn |

Điểm quyết định là vòng đời dữ liệu. Writable layer và tmpfs gắn với container hoặc lần chạy. Named volume và bind mount tách dữ liệu khỏi vòng đời của container, nhưng cách quản lý và vị trí dữ liệu khác nhau.

## 2. Writable layer của container

### 2.1. Cách hoạt động

Image được tổ chức thành các layer chỉ đọc. Khi tạo container, Docker tạo một writable layer riêng nằm phía trên các layer image. Container nhìn thấy một filesystem hợp nhất; các thao tác ghi, sửa hoặc xóa được lưu trong writable layer theo cơ chế của storage driver.

Với các storage driver dùng cơ chế copy-on-write như OverlayFS, khi tiến trình sửa một file vốn nằm ở layer chỉ đọc, driver có thể sao chép file đó lên writable layer trước khi thay đổi. Thao tác này thường được gọi là copy-up. Việc xóa file ở layer dưới được biểu diễn bằng metadata như whiteout để file không còn xuất hiện trong góc nhìn filesystem của container.

```mermaid
flowchart TB
    VIEW[Filesystem hợp nhất mà ứng dụng nhìn thấy]
    W[Writable layer của container]
    L3[Image layer 3 - chỉ đọc]
    L2[Image layer 2 - chỉ đọc]
    L1[Image layer 1 - chỉ đọc]
    VIEW --> W
    W --> L3
    L3 --> L2
    L2 --> L1
```

Ứng dụng không cần biết file đến từ layer nào. Tuy nhiên, khi ghi dữ liệu, storage driver phải xử lý writable layer và có thể phát sinh copy-up. Vì vậy, writable layer thường không phải lựa chọn tối ưu cho workload ghi nhiều hoặc dữ liệu cần quản lý độc lập.

### 2.2. Vòng đời dữ liệu

Thay đổi trong writable layer còn tồn tại khi container được stop rồi start lại chính container đó. Nhưng khi container bị xóa, writable layer bị xóa theo. Tạo container mới từ cùng image sẽ tạo writable layer mới, không tự nhận các thay đổi của container cũ.

Ví dụ:

```bash
docker run -d --name temp-app alpine:3.21 sleep infinity
docker exec temp-app sh -c 'echo hello > /tmp/note.txt'
docker stop temp-app
docker start temp-app
docker exec temp-app cat /tmp/note.txt
```

File vẫn tồn tại vì container cũ chỉ bị dừng và khởi động lại. Sau khi xóa container:

```bash
docker rm -f temp-app
```

Writable layer và file `/tmp/note.txt` của container đó bị xóa. Tạo container mới từ `alpine:3.21` sẽ không có file này.

### 2.3. Khi nào dùng writable layer?

Writable layer phù hợp với dữ liệu tạm hoặc thay đổi không cần giữ lại sau khi container bị thay thế, ví dụ:

- File tạm trong quá trình xử lý một request.
- Cache nhỏ chỉ có ý nghĩa trong vòng đời instance.
- File được tạo ra trong thử nghiệm hoặc môi trường dùng một lần.
- Metadata tạm mà ứng dụng có thể tạo lại.

Không nên lưu database, upload của người dùng, file báo cáo cần giữ hoặc dữ liệu nghiệp vụ duy nhất trong writable layer. Nếu cần dữ liệu sống qua việc recreate container, hãy dùng volume hoặc bind mount phù hợp.

## 3. Named volume

### 3.1. Named volume là gì?

Named volume là vùng lưu trữ do Docker quản lý và được đặt tên. Volume có vòng đời độc lập với container. Docker quyết định vị trí lưu trữ vật lý và cách gắn volume vào container; ứng dụng chỉ làm việc với đường dẫn mount bên trong container.

Tạo volume:

```bash
docker volume create orders-data
```

Gắn volume vào container:

```bash
docker run -d \
  --name orders-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=orders-data,dst=/var/lib/postgresql/data \
  postgres:16
```

Trong ví dụ, PostgreSQL ghi dữ liệu vào `/var/lib/postgresql/data` bên trong container. Docker ánh xạ đường dẫn này đến named volume `orders-data`. Khi container bị xóa và tạo lại với cùng volume, dữ liệu vẫn có thể được sử dụng.

### 3.2. Vòng đời và quản lý

Volume không tự bị xóa khi container bị xóa bằng `docker rm`. Có thể liệt kê và kiểm tra volume:

```bash
docker volume ls
docker volume inspect orders-data
```

Xóa volume khi chắc chắn dữ liệu không còn cần thiết:

```bash
docker volume rm orders-data
```

Lệnh prune có thể xóa các volume không còn được container tham chiếu. Đây là thao tác có thể làm mất dữ liệu, nên cần kiểm tra danh sách và chính sách backup trước khi thực hiện.

### 3.3. Volume driver

Mặc định, Docker dùng local volume driver để quản lý dữ liệu trên host của Docker Engine. Có thể dùng volume driver hoặc plugin khác để tích hợp storage bên ngoài, tùy nền tảng và cấu hình. Ví dụ, một tổ chức có thể dùng storage mạng hoặc giải pháp lưu trữ được quản lý tập trung.

Named volume giúp tách ứng dụng khỏi đường dẫn vật lý cụ thể. Docker Desktop trên Windows/macOS chạy Linux container bên trong Linux VM; volume local thường được lưu trong môi trường lưu trữ do Docker Desktop quản lý trong VM, không nhất thiết xuất hiện như một thư mục dự án trực tiếp trên filesystem host.

### 3.4. Volume mới và dữ liệu có sẵn trong image

Khi gắn một named volume rỗng vào thư mục trong container image vốn đã có dữ liệu, Docker mặc định có thể sao chép nội dung hiện có của thư mục đó vào volume. Cơ chế này giúp volume mới khởi tạo từ dữ liệu mặc định của image.

Nếu muốn volume rỗng không nhận nội dung từ thư mục đích, có thể dùng tùy chọn `volume-nocopy` với cú pháp `--mount`:

```bash
docker run --rm \
  --mount type=volume,src=empty-data,dst=/app/data,volume-nocopy \
  alpine:3.21 ls -la /app/data
```

Tùy chọn này hữu ích khi ứng dụng cần tự khởi tạo volume hoặc khi không muốn nội dung image được sao chép vào volume. Cần nhớ rằng sau khi mount, nội dung tại mount point được cung cấp từ volume; ứng dụng sẽ nhìn thấy dữ liệu của volume thay cho nội dung nằm bên dưới mount point trong image.

## 4. Bind mount

### 4.1. Bind mount là gì?

Bind mount gắn một đường dẫn cụ thể từ filesystem host vào một đường dẫn trong container. Docker không quản lý vòng đời nội dung của đường dẫn nguồn; file thực sự nằm trên host.

Ví dụ, gắn thư mục `./config` của dự án vào `/app/config`:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/config",dst=/app/config,readonly \
  example/api:1.0
```

Đường dẫn nguồn cần là đường dẫn tuyệt đối. Ví dụ trên dùng cú pháp shell kiểu POSIX; trong PowerShell có thể dùng đường dẫn tuyệt đối tương ứng, chẳng hạn `${PWD}/config`.

### 4.2. Dữ liệu được chia sẻ trực tiếp

Nếu container ghi vào bind mount có quyền ghi, thay đổi xuất hiện trên filesystem host. Ngược lại, file được tạo hoặc sửa trên host cũng có thể nhìn thấy trong container.

Điều này hữu ích cho phát triển ứng dụng:

```bash
docker run --rm -it \
  --mount type=bind,src="$(pwd)",dst=/workspace \
  -w /workspace \
  node:22-alpine sh
```

Container có thể đọc source code từ host và chạy công cụ phát triển. Khi sửa file trên host, nội dung được mount có thể được cập nhật để container nhìn thấy thay đổi, tùy hệ điều hành và cơ chế chia sẻ file của Docker Desktop.

### 4.3. Read-only bind mount

Nếu container chỉ cần đọc file cấu hình, nên gắn read-only:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/config",dst=/app/config,readonly \
  example/api:1.0
```

Chế độ read-only giúp ngăn tiến trình container ghi qua mount đó. Nó không ngăn tiến trình có quyền ghi vào những vị trí khác trong filesystem container hoặc vào mount khác được cấu hình riêng.

### 4.4. Đường dẫn nguồn phải tồn tại

Với `--mount type=bind`, Docker thường báo lỗi nếu đường dẫn nguồn trên host không tồn tại. Cú pháp `-v /host/path:/container/path` có hành vi khác: nếu nguồn là thư mục chưa tồn tại, Docker có thể tự tạo thư mục trên host. Sự khác biệt này có thể làm phát sinh thư mục rỗng ngoài dự kiến khi gõ sai đường dẫn.

Ví dụ dùng `-v`:

```bash
docker run --rm \
  -v "$(pwd)/config:/app/config:ro" \
  example/api:1.0
```

Với cú pháp `--mount`, các trường được đặt tên rõ ràng nên dễ đọc và ít nhầm thứ tự hơn. Với `-v`, cần phân biệt chính xác `source:destination:options`.

## 5. tmpfs mount

### 5.1. tmpfs là gì?

tmpfs là filesystem tạm được lưu trong bộ nhớ của hệ thống. Docker có thể gắn tmpfs vào container để ứng dụng đọc/ghi dữ liệu tạm tại một đường dẫn mà không đưa dữ liệu đó vào writable layer của container hoặc named volume.

Ví dụ:

```bash
docker run --rm \
  --mount type=tmpfs,dst=/run/cache,tmpfs-size=64m,tmpfs-mode=1777 \
  alpine:3.21 sh -c 'echo temporary > /run/cache/item && cat /run/cache/item'
```

Tmpfs mount hữu ích cho cache tạm, file trung gian, socket hoặc dữ liệu chỉ cần trong thời gian container hoạt động. Khi container dừng và mount bị tháo, dữ liệu tmpfs không được giữ lại như named volume.

### 5.2. Giới hạn và tùy chọn

Có thể đặt giới hạn dung lượng và mode cho tmpfs. Ví dụ với tùy chọn `--tmpfs`:

```bash
docker run --rm \
  --tmpfs /run:rw,noexec,nosuid,size=64m \
  alpine:3.21 sh
```

Các tùy chọn thường dùng gồm:

- `size`: giới hạn dung lượng tối đa của mount.
- `mode`: quyền truy cập mặc định của thư mục mount.
- `ro` hoặc `rw`: chế độ chỉ đọc hoặc đọc/ghi nếu được hỗ trợ trong cấu hình.
- `noexec`: không cho thực thi file trên mount.
- `nosuid`: bỏ qua bit set-user-ID/set-group-ID trên mount.

Tmpfs sử dụng bộ nhớ của hệ thống và có thể chịu ảnh hưởng của áp lực memory. Trên Linux, dữ liệu tmpfs có thể được đưa vào swap tùy cấu hình host; vì vậy không nên xem tmpfs là bảo đảm tuyệt đối rằng bytes không bao giờ chạm đến thiết bị lưu trữ. Nếu cần bảo vệ bí mật, phải kết hợp quyền truy cập, mã hóa, quản lý secret và chính sách hệ thống.

Tmpfs mount của Docker được hỗ trợ cho Linux container. Trên Docker Desktop, Linux container chạy trong Linux VM; tài nguyên tmpfs thuộc môi trường Linux đó và vẫn tiêu thụ bộ nhớ được cấp cho VM.

## 6. Mount point che khuất nội dung có sẵn

Khi mount volume, bind mount hoặc tmpfs vào một đường dẫn, dữ liệu được cung cấp từ mount sẽ che khuất nội dung vốn nằm tại đường dẫn đó trong image. Nội dung bên dưới không bị xóa khỏi image; nó chỉ không hiển thị trong góc nhìn filesystem khi mount đang được gắn.

Ví dụ image có file `/app/config/default.yml`. Nếu bind mount thư mục host rỗng vào `/app/config`, ứng dụng sẽ không nhìn thấy file `default.yml` nằm trong image vì mount đã che khuất thư mục đó.

Với named volume rỗng, Docker có hành vi khởi tạo đặc biệt: mặc định có thể sao chép nội dung ban đầu tại mount point vào volume. Sau khi volume đã có nội dung, dữ liệu trong volume sẽ che khuất nội dung bên dưới. Có thể tắt thao tác sao chép ban đầu bằng `volume-nocopy`.

Khi ứng dụng đột nhiên không tìm thấy file cấu hình sau khi thêm mount, hãy kiểm tra mount point trước khi kết luận image thiếu file.

## 7. So sánh theo vòng đời, hiệu năng và cách quản lý

| Tiêu chí | Writable layer | Named volume | Bind mount | tmpfs |
|---|---|---|---|---|
| Ai quản lý vị trí dữ liệu? | Storage driver/container runtime | Docker hoặc volume driver | Người quản lý host | Kernel/runtime |
| Tồn tại khi stop/start cùng container? | Có | Có | Có | Khi mount còn tồn tại; dữ liệu mất khi container dừng/tháo mount |
| Tồn tại khi xóa container? | Không | Có, trừ khi volume bị xóa | Có, vì file nằm trên host | Không |
| Chia sẻ giữa nhiều container? | Không trực tiếp; mỗi container có writable layer riêng | Có thể gắn cùng volume vào nhiều container | Có thể mount cùng đường dẫn host vào nhiều container | Phạm vi mount gắn với container; cần cấu hình riêng nếu muốn chia sẻ |
| Host truy cập trực tiếp? | Không thuận tiện và phụ thuộc storage driver | Không nên truy cập trực tiếp vào thư mục nội bộ Docker | Có, vì nguồn là đường dẫn host | Không như một thư mục dữ liệu bền vững trên host |
| Hiệu năng | Có overhead của storage driver và copy-up tùy workload | Thường phù hợp cho dữ liệu ứng dụng; hiệu năng phụ thuộc driver/backend | Gần với filesystem host nhưng phụ thuộc nền tảng chia sẻ file | Tốc độ truy cập bộ nhớ nhanh, bị giới hạn bởi RAM |
| Dữ liệu phù hợp | Thay đổi tạm trong instance | Database và dữ liệu cần giữ | Source, cấu hình, file host cần chia sẻ | Cache, scratch data và file tạm |

Không có một loại mount tốt nhất cho mọi ứng dụng. Chọn theo nơi dữ liệu cần tồn tại, ai cần truy cập và cách backup/khôi phục được thiết kế.

## 8. Dùng named volume cho database

Database cần dữ liệu tồn tại qua việc container bị thay thế. Named volume là lựa chọn thường gặp vì Docker quản lý vị trí và tách dữ liệu khỏi writable layer.

```bash
docker volume create postgres-data

docker run -d \
  --name postgres-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=postgres-data,dst=/var/lib/postgresql/data \
  postgres:16
```

Sau khi database khởi động và tạo dữ liệu, có thể xóa container rồi tạo container mới với cùng volume:

```bash
docker rm -f postgres-db

docker run -d \
  --name postgres-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=postgres-data,dst=/var/lib/postgresql/data \
  postgres:16
```

Container mới sử dụng lại dữ liệu trong `postgres-data`. Điều này không thay thế backup. Nếu volume bị xóa, filesystem host bị hỏng hoặc dữ liệu bị ghi sai, volume có thể không đủ để phục hồi. Database cần backup nhất quán, kiểm thử restore và kế hoạch phục hồi riêng.

## 9. Dùng bind mount cho source và cấu hình

Bind mount thường hữu ích trong môi trường phát triển:

```bash
docker run --rm -it \
  --mount type=bind,src="$(pwd)/src",dst=/workspace/src,readonly \
  --mount type=bind,src="$(pwd)/config",dst=/workspace/config,readonly \
  -w /workspace \
  example/dev-tools:1.0 sh
```

Container có thể đọc source và cấu hình từ host mà không cần build lại image sau mỗi lần sửa file. Nếu công cụ cần ghi output, hãy mount một thư mục output riêng với quyền đọc/ghi thay vì mở quyền ghi toàn bộ source hoặc thư mục nhạy cảm.

Trên Docker Desktop, bind mount đi qua lớp chia sẻ filesystem giữa host Windows/macOS và Linux VM. Hiệu năng có thể khác với filesystem Linux nằm trực tiếp trong VM. Với dự án có nhiều file nhỏ hoặc build thường xuyên, nên đánh giá vị trí source và cơ chế chia sẻ file được Docker Desktop hỗ trợ.

## 10. Dùng tmpfs cho dữ liệu tạm

Một ứng dụng có thể cần thư mục tạm để xử lý file upload hoặc cache trung gian. Nếu dữ liệu không cần giữ sau khi container dừng, tmpfs có thể phù hợp:

```bash
docker run --rm \
  --tmpfs /tmp/work:rw,noexec,nosuid,size=128m \
  example/processor:1.0
```

Giới hạn size giúp kiểm soát mức sử dụng bộ nhớ. `noexec` và `nosuid` bổ sung một số ràng buộc cho mount, nhưng không thay thế các biện pháp bảo mật khác. Ứng dụng vẫn cần xử lý trường hợp hết dung lượng tmpfs hoặc bị giới hạn memory.

Không dùng tmpfs cho dữ liệu cần giữ sau khi container bị dừng, chẳng hạn file upload đã xác nhận, dữ liệu database hoặc báo cáo cần tải lại sau này.

## 11. Khai báo storage trong Docker Compose

Compose cho phép khai báo named volume ở cấp top-level và gắn vào service:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
      - type: volume
        source: api-data
        target: /var/lib/api
    tmpfs:
      - /run:rw,noexec,nosuid,size=64m

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  api-data:
  db-data:
```

Trong ví dụ:

- `./config` là bind mount từ thư mục dự án trên host, chỉ đọc trong container.
- `api-data` là named volume được Docker quản lý và gắn vào `/var/lib/api`.
- `/run` là tmpfs mount cho dữ liệu tạm.
- `db-data` lưu dữ liệu PostgreSQL độc lập với vòng đời container database.

Compose tạo và quản lý các volume được khai báo khi triển khai project. Tên vật lý thường được gắn thêm project name, trừ khi cấu hình tên hoặc external volume theo cách khác. Khi xóa stack, cần hiểu rõ lệnh và tùy chọn đang dùng: `docker compose down` thông thường giữ named volumes; `docker compose down -v` xóa các named volumes do Compose quản lý trong phạm vi project và có thể làm mất dữ liệu.

## 12. Backup, restore và vòng đời dữ liệu

Named volume tồn tại độc lập với container nhưng không tự động là bản backup. Bind mount nằm trên host nhưng cũng có thể mất khi host hỏng hoặc người dùng xóa file. Writable layer và tmpfs vốn không được thiết kế làm nơi lưu dữ liệu bền vững.

Một số nguyên tắc:

- Xác định dữ liệu nào là dữ liệu gốc và dữ liệu nào có thể tạo lại.
- Backup volume theo cơ chế nhất quán với ứng dụng; database thường cần công cụ backup ở cấp database hoặc snapshot nhất quán.
- Kiểm thử restore định kỳ, không chỉ kiểm tra rằng file backup tồn tại.
- Bảo vệ backup bằng quyền truy cập và mã hóa phù hợp.
- Ghi rõ volume nào thuộc ứng dụng nào và ai chịu trách nhiệm xóa.
- Không chạy `docker volume prune` hoặc `docker compose down -v` nếu chưa xác nhận dữ liệu có thể xóa.
- Khi di chuyển môi trường, xác định cách export/import hoặc dùng storage backend hỗ trợ chia sẻ dữ liệu.

Đối với local named volume, có thể dùng container tạm để đóng gói dữ liệu ra file backup, nhưng cần hiểu quyền file, tính nhất quán và vị trí file đích trên host. Ví dụ minh họa sao lưu một volume khi ứng dụng đã dừng hoặc dữ liệu ở trạng thái nhất quán:

```bash
docker run --rm \
  --mount type=volume,src=postgres-data,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backup",dst=/backup \
  alpine:3.21 \
  tar -czf /backup/postgres-data.tgz -C /source .
```

Đây là ví dụ sao chép file ở mức filesystem. Với database đang hoạt động, không nên coi việc tar trực tiếp volume là backup nhất quán nếu chưa có quy trình freeze/snapshot phù hợp. Hãy dùng công cụ backup native của database hoặc phương pháp snapshot được hỗ trợ.

## 13. Bảo mật khi mount dữ liệu

Mount có thể mở rộng đáng kể phạm vi dữ liệu container truy cập được. Cần áp dụng quyền tối thiểu:

- Ưu tiên bind mount read-only khi container chỉ cần đọc cấu hình hoặc source.
- Không mount thư mục nhạy cảm của host như thư mục home, SSH keys, Docker socket hoặc thư mục hệ thống nếu không có yêu cầu rõ ràng.
- Dùng named volume riêng cho từng ứng dụng hoặc từng loại dữ liệu để giảm chia sẻ không cần thiết.
- Chạy ứng dụng bằng user không đặc quyền và đặt ownership/permission phù hợp cho volume.
- Giới hạn kích thước tmpfs và các mount ghi được để tránh tiêu thụ tài nguyên ngoài dự kiến.
- Không lưu secret trong image layer hoặc file cấu hình được commit; dùng cơ chế secret phù hợp của nền tảng.
- Kiểm tra quyền truy cập backup và volume vì chúng có thể chứa dữ liệu nghiệp vụ nhạy cảm.

Read-only mount chỉ hạn chế ghi qua mount đó. Nó không biến container thành sandbox tuyệt đối và không thay thế kiểm soát user, capability, namespace hoặc quyền truy cập Docker daemon.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Dữ liệu biến mất sau khi recreate container | Dữ liệu được ghi vào writable layer | Chuyển dữ liệu cần giữ sang named volume hoặc bind mount |
| File trong image biến mất sau khi mount | Mount che khuất nội dung tại mount point | Kiểm tra destination path và nội dung volume/bind source |
| Named volume vẫn giữ dữ liệu sau khi xóa container | Volume có vòng đời độc lập | Kiểm tra `docker volume ls` và chỉ xóa volume khi đã xác nhận |
| Bind mount tạo thư mục rỗng ngoài dự kiến | Dùng `-v` với source path sai hoặc chưa tồn tại | Kiểm tra đường dẫn host; cân nhắc `--mount` để nhận lỗi khi source không tồn tại |
| Container không ghi được vào volume | UID/GID hoặc permission không phù hợp | Kiểm tra user chạy ứng dụng, ownership và mode của thư mục |
| Container nhìn thấy file host nhưng không cập nhật như mong đợi | Cơ chế chia sẻ file, cache hoặc watcher không phù hợp | Kiểm tra Docker Desktop file sharing và cách ứng dụng theo dõi file |
| tmpfs hết dung lượng | Size limit nhỏ hoặc ứng dụng ghi quá nhiều | Kiểm tra `df -h`, log ứng dụng và cấu hình size |
| Database không khởi động sau khi đổi volume | Dữ liệu volume không tương thích, permission sai hoặc cấu trúc dữ liệu không hợp lệ | Kiểm tra log database, version, ownership và backup trước khi sửa dữ liệu |
| Dữ liệu mất sau `compose down -v` | Tùy chọn `-v` xóa named volumes của project | Khôi phục từ backup; xác nhận chính sách xóa trước khi dùng `-v` |

Các lệnh kiểm tra hữu ích:

```bash
docker inspect app-container --format '{{json .Mounts}}'
docker volume ls
docker volume inspect app-data
docker exec app-container df -h
docker exec app-container mount
```

Nếu image không có `df`, `mount` hoặc shell, dùng container chẩn đoán phù hợp hoặc kiểm tra cấu hình mount từ Docker Engine bằng `docker inspect`.

## 15. Chọn loại lưu trữ theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Database cần giữ dữ liệu qua deploy | Named volume hoặc storage driver bền vững | Tách dữ liệu khỏi container instance |
| Source code trong môi trường phát triển | Bind mount | Chỉnh sửa trên host và thấy trong container |
| File cấu hình chỉ đọc | Bind mount read-only hoặc đưa vào image | Hạn chế container thay đổi cấu hình |
| Cache có thể tạo lại và cần truy cập nhanh | tmpfs hoặc cache service riêng | Dữ liệu tạm, không cần giữ sau khi dừng |
| File tạm khi xử lý request | tmpfs hoặc thư mục tạm trong writable layer tùy nhu cầu | Không cần lưu lâu dài |
| Artifact cần giữ qua việc thay container | Named volume hoặc object/storage service | Dữ liệu tồn tại độc lập với container |
| Thử nghiệm một lần, dữ liệu có thể bỏ | Writable layer | Đơn giản, không cần tạo storage riêng |

Trước khi chọn, hãy xác định: dữ liệu có cần tồn tại qua container removal không; host có cần truy cập trực tiếp không; nhiều container có cần chia sẻ không; dung lượng và hiệu năng ra sao; backup và quyền truy cập được quản lý thế nào.

## 16. Kết luận

Writable layer là nơi lưu thay đổi riêng của một container và bị xóa cùng container. Named volume do Docker quản lý, tách khỏi vòng đời container và phù hợp với dữ liệu ứng dụng cần giữ. Bind mount nối một đường dẫn cụ thể trên host vào container, phù hợp với source code và cấu hình được chia sẻ. tmpfs cung cấp filesystem tạm trong bộ nhớ cho dữ liệu không cần tồn tại sau khi container dừng.

Hiểu rõ vòng đời và cách mount che khuất nội dung giúp chọn đúng nơi lưu dữ liệu, tránh mất dữ liệu khi deploy, kiểm soát quyền truy cập và thiết kế backup/restore. Hãy dùng storage theo yêu cầu thực tế của dữ liệu thay vì mặc định ghi mọi thứ vào writable layer của container.
