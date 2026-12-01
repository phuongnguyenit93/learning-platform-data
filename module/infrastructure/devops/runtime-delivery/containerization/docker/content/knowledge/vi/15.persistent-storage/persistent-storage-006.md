# Dùng lại volume khi tạo container mới

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

- Giải thích vì sao **xóa và tạo lại container** không nhất thiết làm mất dữ liệu, miễn là dữ liệu được lưu trên **volume bền vững** và volume đó vẫn tồn tại.
- Phân biệt **writable layer của container**, **named volume**, **anonymous volume**, **bind mount** và **tmpfs**; chọn cơ chế phù hợp với vòng đời dữ liệu.
- Tạo, gắn và dùng lại **cùng một named volume** bằng `docker volume create`, `docker run --mount`, `docker volume inspect` và `docker rm`.
- Xác minh dữ liệu sau khi **container thứ nhất bị xóa hoàn toàn** nhưng container thứ hai đọc được file cũ, sau đó có thể ghi bổ sung.
- Sử dụng named volume với **Docker Compose** khi tái tạo service; hiểu khác biệt giữa volume do Compose quản lý và `external: true`.
- Tránh các nguyên nhân gây cảm giác “mất dữ liệu” như **đổi volume name**, sai Docker context, dùng anonymous volume, ghi ngoài mount path hoặc chạy `down --volumes`.
- Xây dựng quy trình sao lưu, kiểm tra quyền, migration và xóa volume an toàn cho dữ liệu có giá trị.

## 1. Tình huống: thay container ứng dụng nhưng phải giữ dữ liệu

Giả sử một dịch vụ web lưu file người dùng hoặc một database ghi dữ liệu vào thư mục `/data`. Bạn sửa Dockerfile, build image mới và thay container cũ. Nếu dữ liệu chỉ nằm trong **writable layer của container**, khi xóa container, phần dữ liệu chưa nằm trên mount bền vững sẽ biến mất.

Giải pháp thông dụng là **tách dữ liệu ra khỏi vòng đời của container** bằng một Docker volume. Container mới vẫn có thể gắn **đúng volume cũ** vào đường dẫn mà ứng dụng cần.

~~~mermaid
flowchart TD
    I1["Image phiên bản 1"] --> C1["Container A<br/>ghi /data/message.txt"]
    C1 -->|"mount /data"| V[("Named volume<br/>reuse006-data")]
    C1 -. "docker rm: xóa container" .-> X["Container A không còn"]
    I2["Image phiên bản 2"] --> C2["Container B<br/>đọc /data/message.txt"]
    V -->|"gắn lại cùng tên volume"| C2
~~~

Ở sơ đồ, **container A có thể bị xóa nhưng volume vẫn còn**. Container B được tạo với một writable layer mới, tuy nhiên dữ liệu tại `/data` lấy từ volume cũ.

Đây là cơ sở cho nhiều quy trình Docker thực tế: thay image khi deploy, sửa lỗi và khởi động lại service, chạy công cụ backup/khôi phục, di chuyển giữa các phiên bản ứng dụng trên **cùng Docker Engine** và tổ chức dữ liệu qua Docker Compose.

**Không hiểu nhầm:** “Volume bền vững” không đồng nghĩa “đã được backup”, “không thể mất”, “có thể tự di chuyển sang máy khác” hoặc “có nhiều bản sao HA”. Docker volume chỉ tách cách quản lý dữ liệu khỏi container, còn mức bền vững thực tế phụ thuộc driver, host, storage và vận hành.

## 2. Phân biệt lớp ghi của container và volume

Khi chạy một Linux container, Docker kết hợp các layer image chỉ đọc với trạng thái có thể ghi phục vụ container. Với dữ liệu cần sống lâu hơn container, writable layer thường **không phải nơi lưu thích hợp**.

| Cơ chế | Dữ liệu nằm ở đâu? | Khi xóa container | Khi phù hợp |
| --- | --- | --- | --- |
| **Container writable layer** | Phần filesystem riêng của container, do storage driver quản lý. | Mất khi container bị xóa. | Dữ liệu tạm trong vòng đời container. |
| **Named volume** | Kho dữ liệu được Docker volume driver quản lý, có tên ổn định trong phạm vi Engine. | Thường **giữ nguyên**, trừ khi có hành động xóa volume. | Database, uploads, state cần dùng lại khi recreate. |
| **Anonymous volume** | Volume Docker quản lý nhưng có tên ngẫu nhiên, khó nhớ. | Có thể còn sau `docker rm` thông thường; `docker run --rm` và `docker rm -v` có thể xóa anonymous volume liên quan. | Các trường hợp tạm/được quản lý rõ, không phải lựa chọn đầu tiên cho dữ liệu cần tái gắn. |
| **Bind mount** | Đường dẫn xác định trên host của Docker daemon. | Dữ liệu trên host vẫn còn nếu không bị xóa riêng. | Dữ liệu cần truy cập trực tiếp từ host, source code khi phát triển. |
| **tmpfs** | Bộ nhớ do kernel cung cấp cho mount tạm. | Không dùng để giữ dữ liệu lâu dài. | Secret/dữ liệu tạm thời không cần ghi bền vững ra đĩa. |

Ví dụ dữ liệu chỉ nằm trong writable layer:

~~~bash
docker run --name state-without-volume alpine:3.21 \
  sh -c 'mkdir -p /data && echo hello > /data/message.txt'

docker rm state-without-volume
~~~

Sau khi xóa container này, không thể tạo container mới từ `alpine:3.21` rồi mặc định đọc lại `/data/message.txt`. File chỉ thuộc writable layer của container đã bị xóa.

Với **named volume**, hai container khác nhau có thể gắn cùng nguồn:

~~~text
container A: --mount type=volume,source=reuse006-data,target=/data
container B: --mount type=volume,source=reuse006-data,target=/data
~~~

**Phần bất biến của ví dụ là `source=reuse006-data`.** Tên container, image tag và nhiều tham số runtime có thể khác nhau; muốn đọc lại cùng dữ liệu, bạn phải mount chính **volume chứa dữ liệu cần giữ**.

## 3. Named volume có vòng đời độc lập với container

Docker volume là tài nguyên có thể quản lý bằng những lệnh riêng:

~~~bash
docker volume create reuse006-data
docker volume ls
docker volume inspect reuse006-data
~~~

Các thông tin thường gặp khi inspect:

~~~json
[
  {
    "CreatedAt": "2026-01-01T00:00:00Z",
    "Driver": "local",
    "Labels": {},
    "Mountpoint": "/var/lib/docker/volumes/reuse006-data/_data",
    "Name": "reuse006-data",
    "Options": {},
    "Scope": "local"
  }
]
~~~

Đây là **JSON minh họa**, không phải dữ liệu cố định. Mountpoint, timestamp, driver và nhiều trường có thể khác theo Docker Engine/volume driver. Trên Docker Desktop, daemon thường hoạt động trong Linux VM; `Mountpoint` không nhất thiết là đường dẫn mà Windows/macOS có thể mở trực tiếp.

Lệnh cần nhớ:

| Lệnh | Mục đích | Điều cần chú ý |
| --- | --- | --- |
| `docker volume create NAME` | Tạo named volume nếu chưa tồn tại. | Nếu đã tồn tại, **không được giả định đó là volume rỗng**. |
| `docker volume ls` | Liệt kê volume trên Docker Engine hiện tại. | Chỉ thấy volume của daemon được context chọn. |
| `docker volume inspect NAME` | Xem driver, mountpoint, labels, options. | Không tự cho biết toàn bộ file trong volume hay nội dung có hợp lệ. |
| `docker volume rm NAME` | Xóa volume khi không còn được container sử dụng. | **Hủy dữ liệu trong volume** nếu không có bản sao lưu. |
| `docker volume prune` | Dọn các volume không còn được sử dụng theo tiêu chí/tùy chọn CLI. | Phạm vi rộng; không dùng để xóa một volume lab nếu không cần. |

Volume của **local driver** nằm trong phạm vi một Docker Engine và không mặc nhiên được đồng bộ sang daemon khác. Có những volume plugin hoặc cấu hình storage bên ngoài hỗ trợ truy cập shared/remote, nhưng cần kiểm tra tính nhất quán, độ sẵn sàng và quyền trước khi dùng.

### Docker context là một phần của danh tính dữ liệu

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OSType={{.OSType}}'
docker volume ls
~~~

Hai Docker Engine độc lập có thể **cùng có volume tên `reuse006-data` nhưng chứa dữ liệu khác nhau**. Tên giống nhau không có nghĩa volume đó là một kho dùng chung trên mạng.

Với bài thực hành, chỉ dùng **một Docker Engine local/lab**. Không chạy các lệnh tạo, xóa hoặc dọn volume trên production hay một remote context chưa xác minh.

## 4. Hai cách khai báo volume khi tạo container

Docker hỗ trợ cú pháp đầy đủ `--mount` và dạng ngắn `-v`/`--volume`.

~~~bash
# Dạng tường minh: volume tên reuse006-data xuất hiện trong container tại /data
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 ls -la /data
~~~

~~~bash
# Dạng ngắn tương đương cho named volume
docker run --rm -v reuse006-data:/data alpine:3.21 ls -la /data
~~~

| Thành phần | Cách hiểu |
| --- | --- |
| `type=volume` | Yêu cầu Docker gắn một volume, không phải bind mount. |
| `source=reuse006-data` | Tên volume trong Docker Engine. |
| `target=/data` | Thư mục xuất hiện **bên trong container**. |
| `readonly` hoặc `-v NAME:/data:ro` | Gắn volume chỉ đọc cho container đó. |

`--mount` thường dễ đọc và mở rộng cờ hơn. `-v` ngắn gọn nhưng dễ nhầm khi viết đường dẫn trên host, nhất là trên Windows.

### Không có tên source thì không phải named volume chủ động

~~~bash
# Tạo anonymous volume vì không chỉ định source/name
docker run --rm -v /data alpine:3.21 sh -c 'echo demo > /data/temp.txt'
~~~

Trong ví dụ này, `-v /data` không phải mount thư mục `/data` của host. Docker tạo một **anonymous volume** cho đích `/data`; do dùng `--rm`, anonymous volume liên quan thường bị tự xóa khi container kết thúc. Đừng chọn cách này nếu muốn tái gắn một cách dễ dàng qua nhiều lần tạo container.

## 5. Lab chính: xóa container A, tạo container B và đọc lại dữ liệu

Bài thực hành dùng `alpine:3.21`, không cần database hay file dự án. Nó chỉ ghi một file văn bản để chứng minh vòng đời volume.

**Điều kiện:** Docker Engine dùng Linux containers, Docker CLI có quyền tạo container/volume, registry truy cập được nếu image Alpine chưa có, và bạn đang sử dụng **Docker context local/lab**. Các lệnh nhiều dòng dùng cách nối dòng Bash; trên PowerShell, có thể đặt mỗi lệnh `docker ...` thành một dòng.

### Bước 1 — Kiểm tra tên để tránh xóa nhầm tài nguyên cũ

~~~bash
docker context show
docker ps -a --filter name=reuse006-
docker volume ls --filter name=reuse006-data
~~~

Nếu đã có container hoặc volume tên tương tự, **kiểm tra chính xác tên, chủ sở hữu và dữ liệu**. Nếu không thuộc bài lab này, hãy đổi tiền tố `reuse006` trong **toàn bộ** câu lệnh sang tên mới. Không tự xóa tài nguyên đang tồn tại.

### Bước 2 — Tạo named volume cố định

~~~bash
docker volume create reuse006-data
docker volume inspect reuse006-data
~~~

Volume có thể đang rỗng, hoặc đã có dữ liệu nếu bạn cố tình thực hành tiếp cùng volume. Khi dùng lại tài nguyên có sẵn, tuyệt đối không giả định lệnh `create` sẽ xóa/reset dữ liệu.

### Bước 3 — Container A ghi file vào volume

~~~bash
docker run --name reuse006-writer \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 \
  sh -c 'printf "written-by-container-A\n" > /data/message.txt && cat /data/message.txt'
~~~

Kết quả mong đợi:

~~~text
written-by-container-A
~~~

Container A chạy một script ngắn rồi **thoát**. Vì không dùng `--rm`, đối tượng container còn trong danh sách `docker ps -a`, thuận tiện kiểm tra mount trước khi xóa.

Đọc metadata:

~~~bash
docker ps -a --filter name=reuse006-writer
docker inspect --format '{{json .Mounts}}' reuse006-writer
docker volume inspect reuse006-data
~~~

Trong `.Mounts`, tìm một đối tượng có `Type=volume`, `Name=reuse006-data` và `Destination=/data`. Đây là bằng chứng Docker đã gắn đúng volume. Chỉ việc một file xuất hiện trong container **chưa đủ** để biết file được lưu trên volume nếu không xác minh vị trí mount.

### Bước 4 — Xóa container A, không xóa volume

~~~bash
docker rm reuse006-writer
docker volume inspect reuse006-data
~~~

Sau `docker rm`, container A **không còn tồn tại**. Nhưng lệnh inspect volume vẫn thành công vì volume độc lập với container.

Không dùng `docker volume rm reuse006-data` ở bước này: đây chính là tài nguyên chứa file cần kiểm chứng.

### Bước 5 — Tạo container B từ image mới và đọc file cũ

~~~bash
docker run --rm --name reuse006-reader \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt && printf "appended-by-container-B\n" >> /data/message.txt'
~~~

Kết quả mong đợi có dòng:

~~~text
written-by-container-A
~~~

Container B đọc file mà A đã ghi, rồi **ghi thêm một dòng** vào cùng volume. Sau khi lệnh kết thúc, `--rm` tự xóa đối tượng container B, nhưng **named volume `reuse006-data` vẫn tồn tại**.

### Bước 6 — Tạo container C chỉ để xác minh dữ liệu

~~~bash
docker run --rm --name reuse006-verifier \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

Kết quả kỳ vọng:

~~~text
written-by-container-A
appended-by-container-B
~~~

Trong lần này, container C chỉ được cấp **mount chỉ đọc**, tránh ghi nhầm vào file đang kiểm tra. Đây là cách hữu ích khi cần chạy công cụ kiểm toán, sao lưu hoặc đối chiếu dữ liệu.

### Bước 7 — Ghi nhận kết luận

Thí nghiệm chứng minh ba điều khác nhau:

1. **Container A đã bị xóa** nhưng dữ liệu tại `/data` vẫn còn vì thuộc `reuse006-data`.
2. **Container B là thực thể mới**, dùng lại volume bằng đúng tên `source=reuse006-data` và đã đọc/ghi tiếp dữ liệu đó.
3. **Container C cũng mới**, có thể đọc cùng volume với mount `readonly`, trong khi vòng đời của nó không quyết định vòng đời volume.

Trọng tâm **không phải** Alpine hay tên container cụ thể; trọng tâm là **đúng volume + đúng mount target + đúng Docker Engine**.

### Bước 8 — Dọn lab có kiểm soát

~~~bash
docker ps -a --filter name=reuse006-
docker volume inspect reuse006-data
~~~

Vì B/C dùng `--rm` và A đã xóa, thường không còn container thuộc lab. **Nếu muốn giữ bằng chứng**, giữ nguyên volume. Chỉ khi chắc chắn volume này **do chính bài lab tạo, không chứa dữ liệu cần giữ và không còn container tham chiếu**, mới thực hiện:

~~~bash
docker volume rm reuse006-data
~~~

Xóa volume có thể làm mất vĩnh viễn nội dung nếu không có backup. Không dùng `docker volume prune` hoặc `docker system prune --volumes` để dọn một bài tập nhỏ.

## 6. Dùng lại volume khi đổi image hoặc cấu hình container

Trong lab, các container đều dùng cùng image để tránh yếu tố không liên quan. Nhưng khi thực tế nâng cấp ứng dụng, bạn có thể tạo container từ **image phiên bản mới** và vẫn gắn volume cũ.

Ví dụ logic triển khai:

~~~bash
# Container phiên bản cũ sử dụng volume app-state
docker run -d --name app-v1 \
  --mount type=volume,source=app-state,target=/srv/data \
  registry.example.org/team/app:1.0

# Khi đã sẵn sàng nâng cấp, dừng và xóa container cũ theo quy trình
docker stop app-v1
docker rm app-v1

# Container mới dùng image 2.0 nhưng vẫn trỏ tới CÙNG tên volume
docker run -d --name app-v2 \
  --mount type=volume,source=app-state,target=/srv/data \
  registry.example.org/team/app:2.0
~~~

**Đây là quy trình minh họa**. Các image/registry trên không tồn tại mặc định; cần có ứng dụng thật, credentials, backup, healthcheck, network và quy trình chuyển traffic. Lệnh `docker stop` không tự đảm bảo database đã flush thành công nếu ứng dụng không xử lý signal đúng.

### Ba điều kiện để dùng lại dữ liệu đúng

| Điều kiện | Cần giữ hoặc kiểm tra | Nếu sai |
| --- | --- | --- |
| **Nguồn dữ liệu** | Cùng named volume `app-state`. | Container mới gắn một volume khác, có thể thấy dữ liệu rỗng. |
| **Đường dẫn ứng dụng** | Mount target trùng nơi ứng dụng thực sự đọc/ghi, ví dụ `/srv/data`. | File được ghi vào writable layer hoặc một thư mục khác. |
| **Tương thích dữ liệu** | Image mới hiểu được cấu trúc/schema/file ownership của dữ liệu cũ. | Ứng dụng có thể crash hoặc tự migration làm thay đổi dữ liệu. |

Không nên nâng cấp image database và dùng cùng data volume mà bỏ qua **ma trận tương thích phiên bản, backup và migration plan**. Giữ được byte trên volume không có nghĩa ứng dụng phiên bản mới chắc chắn đọc được.

## 7. Anonymous volume khác named volume khi recreate ra sao?

Giả sử image hoặc lệnh run tạo anonymous volume:

~~~bash
docker run --name anon-v1 -v /data alpine:3.21 \
  sh -c 'echo test > /data/info.txt'
~~~

Docker gán một tên volume ngẫu nhiên. Nếu chỉ `docker rm anon-v1` mà không dùng tùy chọn xóa volume, anonymous volume **có thể vẫn còn** trong image/volume store, nhưng rất khó nhận biết để chủ động gắn lại.

Nếu tạo container khác bằng:

~~~bash
docker run --rm -v /data alpine:3.21 ls -la /data
~~~

Docker thường tạo **một anonymous volume khác**, nên không thấy `info.txt` của lần trước. Người học có thể kết luận nhầm rằng dữ liệu đã bị xóa, trong khi volume cũ còn nhưng không được gắn lại.

**Lựa chọn khuyến nghị:** Với dữ liệu cần giữ qua deploy/recreate, **dùng named volume có tên được quản lý**. Khi xóa/khôi phục data, phải biết chính xác volume ID/name và backup nào thuộc service.

### Cờ xóa container/volume cần nhớ

| Lệnh | Ảnh hưởng đến container | Ảnh hưởng đến volume |
| --- | --- | --- |
| `docker stop C` | Dừng tiến trình chính của C. | Không tự xóa named volume. |
| `docker rm C` | Xóa container C đã dừng. | Không xóa named volume; anonymous volume có thể còn. |
| `docker rm -v C` | Xóa container và các anonymous volume liên quan theo quy tắc Docker. | **Named volume không bị xóa chỉ bởi `-v`**. |
| `docker run --rm ...` | Tự xóa container khi lệnh kết thúc. | Anonymous volume liên quan có thể bị xóa; **named volume vẫn còn**. |
| `docker volume rm NAME` | Không xóa container. | Xóa **volume NAME** nếu không đang được sử dụng, đồng nghĩa xóa dữ liệu được quản lý. |

Lưu ý: Docker có thể từ chối xóa volume khi vẫn có container tham chiếu tới nó, kể cả container đã dừng. Cần kiểm tra đối tượng dùng volume trước khi dọn dẹp, không dùng force để bỏ qua cảnh báo.

## 8. Mount path có thể che dữ liệu có sẵn trong image

Gắn volume lên một thư mục **đã có file trong image** có hai hành vi quan trọng:

1. Nếu volume **rỗng** và gắn lần đầu vào một thư mục image đang có nội dung, Docker thường **copy dữ liệu có sẵn vào volume** theo quy tắc của volume mount.
2. Nếu volume **đã có dữ liệu**, nội dung ở mount target của image bị **che** bởi nội dung trong volume khi container chạy.

Vì vậy việc nâng cấp image có thêm file mặc định trong `/app/data` không đảm bảo file đó xuất hiện nếu một volume cũ đã được gắn lên `/app/data`.

~~~mermaid
flowchart TD
    A["Image v2 chứa /app/data/default.json"] --> B{"Volume gắn tại /app/data"}
    C["Volume rỗng khi gắn lần đầu"] --> D["Có thể được copy-up dữ liệu mặc định"]
    E["Volume cũ đã có data"] --> F["Dữ liệu volume che nội dung image tại mount target"]
    B --> C
    B --> E
~~~

### Điều này dễ gây lỗi cấu hình

Ví dụ image mới bổ sung `/app/data/schema.json`, nhưng người vận hành mount volume cũ vào `/app/data`. Nếu volume cũ không có file `schema.json`, chương trình có thể báo thiếu file dù inspect image thấy file đã được đóng gói.

**Hướng thiết kế tốt:** Phân tách file bất biến theo image (ví dụ `/app/config-defaults`) và dữ liệu runtime cần ghi (ví dụ `/var/lib/app`). Nếu cần seed dữ liệu, dùng một bước initialization/migration rõ ràng thay vì phụ thuộc ngầm vào copy-up khi lần đầu mount.

### Chặn copy-up khi thật sự cần

Docker hỗ trợ `volume-nocopy` với `--mount`:

~~~bash
docker run --rm \
  --mount type=volume,source=existing-data,target=/data,volume-nocopy \
  alpine:3.21 ls -la /data
~~~

`existing-data` là placeholder; với lệnh `--mount type=volume` Docker có thể tạo volume mới nếu chưa tồn tại. Chỉ dùng `volume-nocopy` khi bạn hiểu dữ liệu mặc định sẽ **không được copy từ image vào volume rỗng**. Cờ này không tự xóa nội dung volume đã có.

## 9. Docker Compose: giữ volume qua recreate của service

Compose thường giúp tái tạo container khi image/config thay đổi. Một named volume khai báo ở top-level `volumes` có tên được quản lý theo project, và **không bị xóa khi chỉ tái tạo container**.

Ví dụ Compose dùng volume do project quản lý:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - app_data:/data

volumes:
  app_data:
~~~

Lệnh:

~~~bash
docker compose -p vol006demo up -d
docker compose -p vol006demo exec app sh -c 'echo compose-data > /data/info.txt'
docker compose -p vol006demo up -d --force-recreate
docker compose -p vol006demo exec app cat /data/info.txt
docker compose -p vol006demo down
~~~

Khi các lệnh được thực hiện trong thư mục có file `compose.yaml` trên Docker Engine lab, tên volume do Compose tạo thường có dạng `vol006demo_app_data`. Container có thể được recreate, nhưng volume vẫn được gắn lại. `docker compose down` mặc định dừng/xóa container và network của project mà **không xóa named volume**.

**Cảnh báo quan trọng:** `docker compose down --volumes` (viết tắt `down -v`) yêu cầu xóa các named volume do project khai báo cùng anonymous volumes liên quan, trừ volume `external`. Không dùng cờ này với project có dữ liệu cần giữ.

### Vì sao project name quan trọng?

Nếu cùng file Compose được chạy dưới project name khác, volume name mặc định có thể đổi:

~~~text
project A: vol006demo_app_data
project B: anotherproject_app_data
~~~

Hai project có thể nhận **hai volume độc lập**, dẫn đến cảm giác “mất dữ liệu”. Vì vậy trong deployment hãy kiểm soát project name, các cấu hình đặt tên volume và môi trường Docker Engine.

## 10. Compose external volume: dùng lại volume có sẵn giữa các lần tạo

Nếu volume đã được tạo bằng Docker CLI hoặc được quản lý bởi một hệ thống ngoài Compose, hãy khai báo **external volume** để yêu cầu Compose gắn đúng tên thực tế, không tự tạo volume khác:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: persistent_data
        target: /data

volumes:
  persistent_data:
    external: true
    name: reuse006-data
~~~

Lưu nội dung trên thành `compose.yaml` trong một thư mục **riêng dành cho lab**. Đây là ví dụ tái sử dụng **chính volume `reuse006-data`** đã tạo trong mục 5. Nếu bạn đã xóa nó ở bước dọn lab, hãy tạo lại bằng `docker volume create reuse006-data`; dữ liệu cũ **không tự phục hồi** sau khi xóa volume.

### Các lệnh kiểm chứng

~~~bash
# Xác nhận volume đã tồn tại trên Engine hiện tại
docker volume inspect reuse006-data

# Xem cấu hình Compose trước khi tạo container
docker compose -p reuse006compose -f compose.yaml config

# Tạo service và thử đọc dữ liệu đã được ghi ở lab chính
docker compose -p reuse006compose -f compose.yaml up -d
docker compose -p reuse006compose -f compose.yaml exec reader cat /data/message.txt

# Buộc recreate service, nhưng vẫn dùng cùng external volume
docker compose -p reuse006compose -f compose.yaml up -d --force-recreate
docker compose -p reuse006compose -f compose.yaml exec reader cat /data/message.txt

# Dừng/xóa service và network; volume external vẫn được giữ
docker compose -p reuse006compose -f compose.yaml down
docker volume inspect reuse006-data
~~~

Khi bạn đã hoàn thành lab chính, file `message.txt` sẽ chứa dữ liệu từ container A và B. Nếu volume vừa mới tạo trống, hãy ghi dữ liệu thử trước khi gọi `cat`, hoặc quay lại thực hiện mục 5.

**Ngữ nghĩa `external: true`:**

- Compose **đòi volume đã tồn tại** trên Docker Engine; nếu không có, Compose sẽ báo lỗi thay vì âm thầm tạo một kho khác.
- `name: reuse006-data` là tên thực tế dùng để lookup, **không bị tự thêm project prefix**.
- Lifecycle do bên ngoài Compose quản lý. Volume external **không bị xóa bởi `docker compose down`**, kể cả khi gọi `down --volumes` theo quy tắc hiện hành.
- Khi `external: true`, ngoài thuộc tính `name` không nên khai báo các thuộc tính tạo volume như `driver` hoặc `driver_opts` trong cùng định nghĩa, vì Compose có thể coi cấu hình không hợp lệ.

Sự phân biệt này quan trọng trong các dự án cần thay toàn bộ container/service nhưng **không muốn pipeline deploy có quyền xóa dữ liệu**.

## 11. Cách xác minh container mới thực sự dùng đúng volume

Đừng chỉ nhìn thấy file và kết luận mount đúng. Hãy xác minh **hai phía**: container và volume.

~~~bash
# Container phải đang tồn tại để inspect; thay tên bằng container thực tế
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER

# Volume tồn tại trên daemon hiện tại?
docker volume inspect reuse006-data

# Chọn đúng Docker Engine?
docker context show
docker info --format 'Engine={{.Name}}'
~~~

Trong `Mounts`, chú ý:

| Trường | Điều mong đợi |
| --- | --- |
| `Type` | `volume`, không phải `bind`. |
| `Name` | Tên volume được mong đợi, ví dụ `reuse006-data`. |
| `Destination` | Đường dẫn trong container, ví dụ `/data`. |
| `RW` | `true` nếu ứng dụng cần ghi; `false` nếu chỉ đọc. |
| `Source` | Nguồn mount do Docker Engine quản lý; có thể là đường dẫn trong VM/host. |

Nếu bạn có thể đọc file trong container nhưng `Mounts` không chứa volume ở đúng path, ứng dụng có thể đang đọc **file từ image hoặc writable layer**, không phải dữ liệu bền vững.

### Một dấu hiệu sai thường gặp

Hai container được tạo bằng:

~~~text
Container cũ: source=appdata,target=/var/lib/app
Container mới: source=app-data,target=/var/lib/app
~~~

Chỉ một dấu gạch ngang khác nhau đã có thể tạo **hai volume khác nhau**. Lệnh `docker run --mount type=volume,source=...` có thể tự tạo volume nếu nguồn chưa tồn tại; vì vậy typo có thể biến thành một volume rỗng chứ không phải lỗi rõ ràng.

Để tránh điều này, trong quy trình triển khai nên **kiểm tra `docker volume inspect NAME` trước khi tạo container**, có manifest cấu hình được review và ghi nhận đúng resource name.

## 12. Dữ liệu không mất khi recreate, nhưng ứng dụng vẫn cần tương thích

Khi container mới mở volume chứa dữ liệu từ phiên bản trước, vấn đề chuyển từ **“byte còn không?”** sang **“phiên bản mới có hiểu byte đó không?”**.

Ví dụ các rủi ro:

- Database version mới yêu cầu migration schema hoặc thay đổi định dạng file.
- UID/GID của process thay đổi khiến không đọc/ghi được volume.
- Path dữ liệu của image mới khác image cũ.
- Ứng dụng mới tạo file cấu hình mặc định nhưng volume cũ che đường dẫn đó.
- Workload cũ chưa flush transaction trước khi bị `SIGKILL`.
- Hai instance đồng thời ghi một file/database mà không có cơ chế phối hợp.

### Quy trình nâng cấp có kiểm soát

1. **Xác định volume chính xác**, dữ liệu cần giữ và bản backup đã kiểm thử.
2. **Đọc tài liệu migration** của phiên bản ứng dụng/database cụ thể.
3. **Dừng nhận công việc mới**, chờ tiến trình ghi hoàn tất và dừng container cũ an toàn.
4. Chạy bước backup/migration theo công cụ của ứng dụng nếu cần.
5. Tạo container mới với **cùng volume** nhưng image/config mới.
6. Kiểm tra log, health, dữ liệu đại diện và khả năng ghi.
7. Nếu cần rollback, xem xét liệu migration có tương thích ngược; **không mặc định image cũ đọc được dữ liệu đã migrate**.

Đối với database có transaction, snapshot/tar một thư mục đang được ghi **không bảo đảm backup nhất quán**. Ưu tiên công cụ backup database, checkpoint hoặc snapshot lưu trữ với quy trình nhất quán ứng dụng.

## 13. Quyền truy cập: UID/GID thay đổi theo container

Named volume giữ dữ liệu, bao gồm thông tin ownership/permission theo filesystem/driver. Khi container mới chạy bằng user khác, việc mount thành công **không đồng nghĩa có quyền đọc/ghi**.

Ví dụ kiểm tra quyền với Alpine:

~~~bash
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 sh -c 'id; ls -ld /data; ls -l /data'
~~~

Giả sử container mới dùng:

~~~bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 sh -c 'id; cat /data/message.txt'
~~~

Việc `cat` có thành công không phụ thuộc quyền file/thư mục thực tế; nếu muốn ghi, process còn cần write permission. Không suy ra rằng UID 10001 trên hai image có cùng tên user hoặc cùng quyền đối với dữ liệu.

### Cách xử lý tốt hơn `chmod 777`

- Chuẩn bị ownership/group tại bước khởi tạo được phép và có kiểm soát.
- Đồng bộ UID/GID của ứng dụng giữa phiên bản cũ và mới nếu phù hợp.
- Dùng `USER`/`--user` và `--group-add` đúng nhu cầu; tránh chạy root thường xuyên chỉ để vượt permission.
- Kiểm tra rootless Docker, user namespace remapping, SELinux/AppArmor và loại storage backend nếu có.
- Với dữ liệu shared, thiết kế quyền và truy cập giữa các tiến trình thay vì mở quyền cho mọi người.

Không tự động chạy `chown -R` trên volume production lớn hoặc đang được sử dụng: thao tác có thể rất lâu, thay đổi metadata ngoài ý muốn và ảnh hưởng service đang chạy.

## 14. Có thể gắn cùng volume vào nhiều container không?

Docker cho phép mount cùng named volume vào nhiều container, thậm chí đồng thời, trong điều kiện driver/filesystem hỗ trợ.

~~~bash
# Chỉ đọc dữ liệu từ một container ngắn hạn
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

**Tuy nhiên khả năng mount đồng thời khác với an toàn ghi đồng thời.** Docker volume không tự tạo transaction, lock, leader election hoặc replication cho database. Hai container cùng ghi một file không có cơ chế phối hợp có thể làm dữ liệu bị ghi đè hoặc corrupt.

| Kiểu chia sẻ | Mức độ phù hợp | Điều kiện |
| --- | --- | --- |
| Một writer, nhiều reader chỉ đọc | Có thể phù hợp. | Quy trình đọc dữ liệu và cập nhật nhất quán, permission rõ. |
| Hai writer vào các file hoàn toàn tách biệt | Có thể phù hợp nếu ứng dụng thiết kế vậy. | Kiểm soát tên file, locking, flush và lỗi storage. |
| Hai database instance ghi cùng một data directory | **Không tự xem là an toàn.** | Chỉ theo tài liệu cơ chế cluster/shared storage của database đó. |
| Nhiều host cùng gắn volume local mặc định | Không được Docker tự cung cấp. | Phải có volume plugin/shared storage và semantics phù hợp. |

Một mẫu an toàn khi nâng cấp service trạng thái là **dừng writer cũ rồi mới khởi chạy writer mới** hoặc dùng chính cơ chế cluster/failover được ứng dụng hỗ trợ.

## 15. Volume ở Docker Desktop, host từ xa và nhiều môi trường

Đây là nguồn nhầm lẫn khi học Docker:

- **Docker Desktop:** volume thường do Docker Engine bên trong Linux VM quản lý. Không nên mở/sửa trực tiếp `Mountpoint` bằng File Explorer/Finder như thể đó là thư mục host bình thường.
- **Docker Engine remote:** `docker volume ls` liệt kê volume trên **remote daemon**. `docker run -v appdata:/data` tạo/gắn volume tại daemon đó, không tự đồng bộ dữ liệu về laptop.
- **Hai Docker context:** cùng tên `appdata` có thể chỉ tới hai kho dữ liệu khác nhau; chuyển context không phải chuyển volume.
- **Di chuyển host:** một named volume dùng driver local không tự đi theo image khi `docker save`/`docker load` hoặc push/pull registry. Cần backup/restore hoặc cơ chế storage migration riêng.

~~~mermaid
flowchart LR
    L["Docker Engine A"] --> VA[("volume appdata<br/>dữ liệu A")]
    R["Docker Engine B"] --> VB[("volume appdata<br/>dữ liệu B")]
    VA -. "Không tự đồng bộ" .-> VB
~~~

Vì vậy, khi thay container trên **cùng host/daemon**, chỉ cần gắn lại volume cũ. Khi thay cả **host/daemon**, cần kế hoạch chuyển dữ liệu và xác minh tính toàn vẹn; chỉ mang image sang host mới là chưa đủ.

## 16. Sao lưu và phục hồi volume trước khi thay container quan trọng

Named volume bảo vệ dữ liệu khỏi việc **xóa container**, nhưng không bảo vệ khỏi xóa volume, hỏng disk, lỗi ứng dụng hoặc thao tác ghi nhầm. Với dữ liệu quan trọng, phải có backup/restore được kiểm chứng.

### 16.1. Ví dụ sao lưu file tĩnh từ volume

Chỉ dùng mẫu này khi **ứng dụng đã dừng ghi** hoặc dữ liệu ở trạng thái nhất quán; **không dùng thay backup native của database đang hoạt động**.

Trên Linux/macOS hoặc WSL Bash, tại một thư mục bạn sở hữu:

~~~bash
mkdir -p backups

docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.21 \
  sh -c 'tar -czf /backup/reuse006-data.tar.gz -C /data .'
~~~

File `backups/reuse006-data.tar.gz` được ghi vào thư mục host đã chọn. Đối với Docker Desktop hay remote daemon, bind mount source được giải theo môi trường Docker Engine với cơ chế chia sẻ path tương ứng; ví dụ trên phù hợp nhất với Docker Engine local và thư mục đã được cho phép chia sẻ.

**Vì sao mount volume readonly?** Container backup không cần sửa dữ liệu gốc. Tuy nhiên, readonly mount **không ngăn ứng dụng khác đang ghi vào volume**; vẫn cần quiesce dữ liệu hoặc dùng công cụ snapshot/backup của ứng dụng.

### 16.2. Khôi phục vào một volume khác để kiểm thử

Không ghi đè dữ liệu production ngay ở bước thử nghiệm. Tạo một volume **mới**:

~~~bash
docker volume create reuse006-restore-test

docker run --rm \
  --mount type=volume,source=reuse006-restore-test,target=/data \
  --mount type=bind,source="$(pwd)/backups",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/reuse006-data.tar.gz -C /data'

docker run --rm \
  --mount type=volume,source=reuse006-restore-test,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

Kiểm tra kết quả và so sánh với dữ liệu gốc. Nếu archive đã chứa đường dẫn/file không tin cậy hoặc dữ liệu mật, phải có biện pháp bảo vệ phù hợp trước khi giải nén. Đối với database, cần kiểm thử phục hồi bằng công cụ và cơ chế kiểm tra nhất quán của chính database.

Chỉ xóa `reuse006-restore-test` khi chắc chắn không còn cần kết quả kiểm thử:

~~~bash
docker volume rm reuse006-restore-test
~~~

### Backup đạt yêu cầu khi nào?

Một file tar tồn tại chưa chứng minh backup dùng được. Cần có ít nhất: lịch tạo backup, lưu ở vùng độc lập với host chạy container khi cần, quyền truy cập/chính sách mã hóa, kiểm tra integrity, thử khôi phục định kỳ và mục tiêu **RPO/RTO** rõ ràng.

## 17. Lỗi thường gặp khi tạo container mới không thấy dữ liệu

| Hiện tượng | Giả thuyết đầu tiên | Cách xác minh |
| --- | --- | --- |
| Container mới nhìn thấy thư mục `/data` trống | Gắn nhầm một volume mới do sai `source`. | `docker inspect .Mounts` và `docker volume ls/inspect`. |
| Lần đầu đã có dữ liệu, lần sau không thấy | Container mới ghi/đọc ở đường dẫn khác. | So sánh application config với `Destination` của mount. |
| Volume tên giống hệt nhưng dữ liệu khác | Đã chuyển Docker context/daemon. | `docker context show`, `docker info`, volume inspect trên cả môi trường. |
| Sau `docker compose down -v` dữ liệu biến mất | Named volume do Compose quản lý có thể đã bị xóa. | Kiểm tra log command, volume ls, backup; không tự tạo lại trước khi đánh giá. |
| Sau `docker compose down`, volume vẫn còn | Đây thường là hành vi mặc định của Compose. | `docker volume ls`; kiểm tra tên project và cấu hình. |
| Recreate Compose tạo volume rỗng | Project name hoặc `volumes.name` đã thay đổi. | `docker compose config`, labels và tên volume thực tế. |
| `external: true` báo volume không tồn tại | Compose không tự tạo external volume. | `docker volume inspect NAME` trên đúng daemon; tạo/restore theo quy trình. |
| `Permission denied` trên file volume cũ | UID/GID/mode hoặc chính sách security khác. | `id`, `ls -l`, inspect user và driver/rootless/SELinux. |
| Image mới có file nhưng mount xong không thấy | Volume có dữ liệu che directory của image. | Kiểm tra image không mount và nội dung volume riêng; tách đường dẫn runtime. |
| File image được copy vào volume mới lần đầu | Hành vi copy-up khi volume rỗng. | Kiểm tra nội dung image, thời điểm mount đầu và `volume-nocopy`. |
| Xóa container rồi anonymous volume còn nhưng không biết tên | Volume được tạo ngẫu nhiên, không có tham chiếu ổn định cho recreate. | Inspect container cũ nếu còn; xem Docker volume list và metadata. |
| `docker volume rm` báo volume in use | Container đang chạy hoặc đã dừng còn tham chiếu. | Tìm và kiểm tra các container liên quan; không force xóa dữ liệu. |
| Database báo dữ liệu/schema không tương thích sau upgrade | Image version mới yêu cầu migration. | Xem tài liệu ứng dụng, backup, log, schema/version; không rollback mù quáng. |
| Container mới không có dữ liệu trên host thứ hai | Local volume không tự được di chuyển. | Kiểm tra storage driver, backup/restore, shared storage và vị trí daemon. |
| Backup đọc file đang thay đổi và khôi phục lỗi | Snapshot file thiếu tính nhất quán. | Dừng writer hoặc dùng backup native/snapshot nhất quán ứng dụng. |

### Trình tự điều tra từ “tưởng mất dữ liệu”

1. **Dừng thao tác ghi mới** nếu có nguy cơ đang ghi vào volume sai; hạn chế làm tình trạng tệ hơn.
2. Xác định **Docker context/Engine** và container ID thực tế.
3. Đọc `docker inspect .Mounts` để xem `Type`, `Name`, `Destination`.
4. Xác nhận volume mong đợi còn tồn tại bằng `docker volume inspect`.
5. So sánh mount target với **đường dẫn thực sự ứng dụng đọc/ghi**.
6. Kiểm tra permission, version schema và trạng thái ứng dụng.
7. Nếu volume gốc bị xóa, **không giả định tạo lại volume cùng tên là khôi phục dữ liệu**; dùng backup/storage recovery phù hợp.
8. Kiểm thử việc đọc/khôi phục trên môi trường tách biệt trước khi mở writer production trở lại.

Đừng dùng `docker system prune --volumes`, `docker compose down -v`, `docker rm -f` hoặc `chmod -R 777` như lệnh xử lý mặc định khi dữ liệu không xuất hiện.

## 18. Case study: nâng cấp image và mất dữ liệu “giả”

Một hệ thống lưu file upload dùng container `media-v1` và named volume `media_data`, mount tại `/srv/uploads`. Đội vận hành triển khai container `media-v2` với image mới, nhưng người dùng báo toàn bộ file upload “biến mất”.

**Dữ kiện thu thập:**

1. `docker volume ls` vẫn có `media_data`.
2. Container cũ mount `source=media_data,target=/srv/uploads`.
3. Container mới mount `source=media-data,target=/srv/uploads`.
4. Docker Engine đã tự tạo `media-data` vì nguồn mount chưa tồn tại.

**Nguyên nhân:** Một ký tự khác trong tên volume khiến container mới gắn vào volume rỗng. Dữ liệu gốc chưa chắc đã bị mất; nó có thể vẫn nằm trong `media_data`.

**Cách xử lý:**

- Ngăn ứng dụng mới tiếp tục ghi nếu dữ liệu đã bị chia tách sang volume mới.
- Kiểm tra dữ liệu volume cũ bằng mount **read-only** của một container kiểm tra.
- Lưu backup trước khi thay đổi, kể cả dữ liệu đã sinh thêm trong volume mới nếu cần hợp nhất.
- Sửa cấu hình để dùng `source=media_data` đúng và kiểm tra UID/GID.
- Khi cần gộp dữ liệu từ hai volume, xây phương án reconcile có kiểm soát, không mount cả hai rồi copy đè không xét trùng tên/file.
- Kiểm tra ứng dụng và log sau triển khai; gắn cảnh báo kiểm tra volume name trong pipeline.

**Bài học:** Khi container mới thấy dữ liệu rỗng, trước tiên hãy chứng minh **nó đang gắn đúng volume**, không vội kết luận dữ liệu đã bị Docker xóa.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** `docker rm app-old` có xóa named volume `app-data` mà container đó từng gắn không?

*Gợi ý:* Thông thường không. Volume có vòng đời độc lập; chỉ mất khi bị xóa hoặc storage gặp sự cố.

**Câu 2.** Vì sao `docker run --rm -v /data alpine ...` không phải cách tốt để giữ dữ liệu qua nhiều container?

*Gợi ý:* `-v /data` tạo anonymous volume; `--rm` có thể xóa anonymous volume khi container kết thúc.

**Câu 3.** Hai lệnh `docker run --mount type=volume,source=app-data,target=/data` trên hai máy Docker Engine khác nhau có tự chia sẻ dữ liệu không?

*Gợi ý:* Không. Local volumes có phạm vi daemon/driver; cần shared storage hoặc migration riêng.

**Câu 4.** Container mới đang chạy, file có ở `/data`, nhưng `docker inspect` không thấy volume mount ở `/data`. Có thể kết luận file bền vững không?

*Gợi ý:* Không. File có thể thuộc image/writable layer hoặc kiểu mount khác; phải kiểm tra nơi lưu thực tế.

**Câu 5.** Lần đầu gắn volume rỗng vào thư mục image đã có file, điều gì có thể xảy ra?

*Gợi ý:* Docker thường copy-up file sẵn có vào volume rỗng; `volume-nocopy` có thể tắt cơ chế này.

**Câu 6.** Vì sao `docker compose up -d --force-recreate` thường vẫn giữ dữ liệu của named volume?

*Gợi ý:* Nó thay container, không xóa volume được gắn lại theo cấu hình. Nhưng cần đúng project/name và không gọi thao tác xóa volume.

**Câu 7.** Trong Compose, `external: true` có ý nghĩa gì khi volume chưa tồn tại?

*Gợi ý:* Compose báo lỗi thay vì tạo mới; volume được quản lý ngoài vòng đời project.

**Câu 8.** Nếu image mới đổi user từ root sang UID 10001 nhưng volume cũ chỉ cho root đọc, mount có đủ không?

*Gợi ý:* Không. Cần kiểm tra quyền file và thiết kế ownership/permissions phù hợp.

**Câu 9.** Gắn một volume cho hai database instance có làm chúng tự trở thành cluster an toàn không?

*Gợi ý:* Không. Volume không tạo distributed lock, transaction hoặc replication; tuân theo thiết kế cluster/storage của database.

**Câu 10.** Tại sao tạo volume mới cùng tên sau khi volume cũ đã bị xóa không phải là khôi phục dữ liệu?

*Gợi ý:* Tên chỉ là tham chiếu. Không có dữ liệu gốc nếu blob/storage đã bị xóa; cần backup/restore.

## 20. Checklist trước khi thay container có dữ liệu

- [ ] Xác định **đúng Docker context/Engine** và các volume thuộc workload.
- [ ] Ghi tên volume, driver, mount target và container/app đang sử dụng.
- [ ] Xác định file nào thuộc volume, file nào thuộc writable layer hoặc image.
- [ ] Có backup/snapshot nhất quán được kiểm tra khả năng restore nếu dữ liệu quan trọng.
- [ ] Đã kiểm tra phiên bản mới tương thích schema, file format và migration.
- [ ] Đã kiểm tra UID/GID, quyền đọc/ghi và cấu hình bảo mật mount.
- [ ] Dừng writer cũ theo quy trình shutdown an toàn trước khi chuyển service stateful.
- [ ] Container mới dùng **chính volume name và mount target** được phê duyệt.
- [ ] Nếu dùng Compose, project name/`volumes.name` hoặc `external: true` đã rõ ràng.
- [ ] Không đưa `docker compose down -v`, `docker volume prune` hoặc lệnh dọn diện rộng vào deploy mặc định.
- [ ] Sau recreate, đã kiểm tra `docker inspect .Mounts`, dữ liệu đại diện, log và health.
- [ ] Có kế hoạch rollback kèm đánh giá tương thích dữ liệu sau migration.

## 21. Tổng kết

**Dùng lại volume khi tạo container mới** là cách Docker tách **dữ liệu cần giữ** khỏi **vòng đời container có thể bị thay thế**. Với named volume, bạn có thể ghi dữ liệu bằng container A, xóa A, tạo B từ một image khác và gắn lại đúng `source` tại đúng `target` để tiếp tục đọc/ghi dữ liệu cũ.

Điều kiện quan trọng nhất không phải giữ nguyên tên container hay image tag, mà là **đúng volume, đúng Docker Engine, đúng đường dẫn ứng dụng và đúng quyền dữ liệu**. Compose có thể tự quản lý named volume qua recreate; với dữ liệu quản lý độc lập, `external: true` giúp xác định rõ quyền sở hữu vòng đời. Khi nâng cấp ứng dụng stateful, phải bổ sung backup, migration, nhất quán ghi và kiểm thử runtime: volume không tự thay thế các trách nhiệm vận hành đó.

## Tài liệu tham khảo chính thức

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời named/anonymous volume, mount, copy-up, read-only và backup.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): tạo volume và tùy chọn driver.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): xem metadata volume.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `-v`, `--rm` và mount permissions.
- [Docker Docs — docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): xóa container và anonymous volume bằng `-v`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, `external` và `name`.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): tài nguyên bị xóa và tác động của `--volumes`.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): sự khác biệt giữa host bind mounts và Docker-managed volumes.
