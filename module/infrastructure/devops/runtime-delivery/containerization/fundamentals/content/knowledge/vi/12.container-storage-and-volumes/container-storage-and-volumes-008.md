# Cơ chế khởi tạo volume mới từ nội dung trong image

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi một volume rỗng được gắn vào thư mục đã có nội dung trong image, Docker mặc định có thể sao chép nội dung ban đầu từ image vào volume. Cơ chế này thường được gọi là **volume copy-up** hoặc copy-up initialization.

Copy-up giúp image cung cấp dữ liệu khởi tạo như cấu trúc thư mục, file mặc định hoặc dữ liệu mẫu cho một volume mới. Sau khi volume đã có dữ liệu, nội dung trong volume sẽ che khuất nội dung tại mount point của image. Những lần tạo container tiếp theo sử dụng cùng volume sẽ tiếp tục nhìn thấy dữ liệu đã lưu trong volume, thay vì tự động thay thế bằng dữ liệu mới từ image.

Hiểu rõ điều kiện copy-up, hành vi của volume đã có dữ liệu và cách tắt copy-up giúp tránh ghi đè dữ liệu người dùng, xử lý đúng quyền truy cập và thiết kế quy trình khởi tạo dữ liệu có thể lặp lại.

## 1. Volume và mount point trong filesystem container

Image chứa các layer filesystem chỉ đọc. Khi tạo container, Docker bổ sung writable layer cho container. Nếu một volume được gắn vào một đường dẫn trong container, mount sẽ che khuất nội dung nằm bên dưới đường dẫn đó và thay thế góc nhìn filesystem tại vị trí mount bằng nội dung của volume.

Ví dụ image có thư mục `/var/lib/demo` chứa file mặc định:

```text
Image filesystem
└── var/
    └── lib/
        └── demo/
            ├── defaults.yml
            └── schema/
                └── initial.sql
```

Khi volume được gắn vào `/var/lib/demo`, ứng dụng nhìn thấy nội dung từ volume tại đường dẫn đó. Nếu volume mới và rỗng, Docker mặc định sao chép nội dung hiện có của mount point trong image vào volume trước khi container sử dụng nó.

```mermaid
flowchart TD
    A[Image có /var/lib/demo với file mẫu] --> B[Tạo container]
    V[Volume mới, rỗng] --> C{Gắn volume vào /var/lib/demo}
    B --> C
    C --> D[Copy-up nội dung từ image vào volume]
    D --> E[Ứng dụng nhìn thấy nội dung volume]
    E --> F[Ứng dụng đọc/ghi dữ liệu trên volume]
```

Volume không phải một layer mới của image. Nó là vùng lưu trữ độc lập được mount vào container. Vì vậy, dữ liệu được ghi trong volume không trở thành một phần của image khi container bị commit hoặc khi image được push.

## 2. Điều kiện để Docker thực hiện copy-up

Trong trường hợp volume mount thông thường, Docker có thể copy-up khi đáp ứng các điều kiện chính:

1. Mount là **volume** do Docker quản lý hoặc volume driver cung cấp.
2. Volume tại thời điểm mount đang **rỗng**.
3. Đường dẫn đích trong container đã có nội dung trong filesystem image.
4. Mount không yêu cầu tắt hành vi copy-up bằng tùy chọn `volume-nocopy`.

Ví dụ Dockerfile chuẩn bị nội dung trước khi khai báo volume:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/demo/schema \
    && printf 'mode: safe\n' > /var/lib/demo/defaults.yml \
    && printf 'CREATE TABLE example (id INTEGER);\n' \
       > /var/lib/demo/schema/initial.sql

VOLUME ["/var/lib/demo"]

CMD ["sh", "-c", "find /var/lib/demo -type f -print"]
```

Khi tạo container từ image này và gắn một volume rỗng vào `/var/lib/demo`, Docker mặc định sao chép `defaults.yml` và thư mục `schema` cùng file `initial.sql` vào volume. Ứng dụng sau đó đọc dữ liệu từ volume.

### Volume mới có thể được tạo tự động

Nếu image khai báo `VOLUME` nhưng lệnh chạy không cung cấp mount cụ thể tại đường dẫn đó, Docker tạo một anonymous volume cho mount point. Với volume mới rỗng, nội dung có sẵn tại đường dẫn trong image thường được copy-up vào volume.

```bash
docker run --name demo-auto demo-image:1.0
```

Nếu image có `VOLUME ["/var/lib/demo"]`, lệnh trên sẽ nhận một anonymous volume cho `/var/lib/demo`. Có thể xem mount thực tế:

```bash
docker inspect demo-auto --format '{{json .Mounts}}'
docker volume ls
```

Anonymous volume có tên do Docker sinh tự động. Khi cần tái sử dụng dữ liệu qua các lần thay container, named volume thường dễ quản lý hơn.

### Named volume rỗng cũng có thể được copy-up

Có thể tạo named volume trước:

```bash
docker volume create demo-data
```

Sau đó gắn volume vào container:

```bash
docker run --rm \
  --mount type=volume,src=demo-data,dst=/var/lib/demo \
  demo-image:1.0
```

Nếu `demo-data` đang rỗng và không dùng `volume-nocopy`, Docker mặc định có thể copy-up nội dung từ `/var/lib/demo` trong image. Việc volume được tạo trước bằng `docker volume create` không tự làm mất hành vi copy-up; điều quyết định là volume có rỗng khi được mount hay không.

## 3. Volume đã có dữ liệu sẽ không bị nội dung image ghi đè

Nếu named volume đã chứa dữ liệu, Docker gắn volume và giữ nguyên nội dung hiện có. Nội dung của image tại mount point bị che khuất. Docker không tự hợp nhất hai cây thư mục và cũng không tự cập nhật file trong volume theo image mới.

Ví dụ:

1. Image phiên bản `1.0` có `defaults.yml` với `mode: safe`.
2. Lần chạy đầu tạo volume rỗng; Docker copy-up file `defaults.yml` vào volume.
3. Ứng dụng thay đổi file trong volume thành `mode: custom`.
4. Image phiên bản `1.1` được build với `defaults.yml` mới là `mode: strict`.
5. Khi chạy image `1.1` với cùng volume, ứng dụng vẫn nhìn thấy `mode: custom` từ volume.

```mermaid
flowchart TD
    A[Image v1: defaults.yml = safe] --> B[Volume rỗng được mount]
    B --> C[Copy-up: volume có defaults.yml]
    C --> D[Ứng dụng sửa file thành custom]
    E[Image v2: defaults.yml = strict] --> F[Mount lại volume cũ]
    D --> F
    F --> G[Ứng dụng vẫn thấy custom từ volume]
```

Đây là hành vi cần thiết để bảo vệ dữ liệu đã được tạo trong quá trình vận hành. Nó cũng có nghĩa thay đổi file mặc định trong image không tự động cập nhật dữ liệu cũ. Nếu cần cập nhật schema hoặc dữ liệu khởi tạo, phải dùng migration hoặc quy trình nâng cấp riêng.

## 4. Copy-up khác với bind mount và tmpfs

Copy-up là hành vi mặc định của volume rỗng khi được mount vào thư mục có nội dung. Không nên áp dụng quy tắc này cho mọi loại mount.

| Kiểu mount | Nguồn dữ liệu | Hành vi với nội dung có sẵn trong image |
| --- | --- | --- |
| Named volume rỗng | Docker volume store/driver | Mặc định copy-up nội dung tại mount point |
| Anonymous volume mới | Docker tự tạo | Mặc định copy-up nội dung tại mount point |
| Volume đã có dữ liệu | Docker volume store/driver | Giữ dữ liệu volume; nội dung image bị che khuất |
| Volume với `volume-nocopy` | Docker volume store/driver | Không copy-up nội dung image |
| Bind mount | Đường dẫn cụ thể trên host | Không copy-up; nội dung host che khuất nội dung image |
| tmpfs | Bộ nhớ tạm của host/kernel | Không copy-up; mount che khuất nội dung image và mất khi mount/container kết thúc |

### Bind mount không tự sao chép dữ liệu từ image

Ví dụ:

```bash
mkdir -p ./empty-data

docker run --rm \
  --mount type=bind,src="$(pwd)/empty-data",dst=/var/lib/demo \
  demo-image:1.0
```

Thư mục `empty-data` trên host rỗng sẽ che khuất nội dung `/var/lib/demo` trong image. Docker không copy file mẫu từ image vào thư mục host. Nếu cần dữ liệu khởi tạo, người vận hành phải tự sao chép file vào host path hoặc dùng một quy trình seed riêng.

Với cú pháp `--mount`, Docker thường báo lỗi nếu source path của bind mount không tồn tại. Điều này giúp phát hiện sai đường dẫn sớm hơn. Cú pháp `-v` có thể tự tạo thư mục nguồn trong một số trường hợp, nhưng thư mục được tạo vẫn rỗng và không được copy-up từ image.

### tmpfs không giữ dữ liệu sau vòng đời mount

```bash
docker run --rm \
  --mount type=tmpfs,dst=/var/lib/demo \
  demo-image:1.0
```

tmpfs cung cấp filesystem tạm trong bộ nhớ. Nội dung image tại `/var/lib/demo` bị che khuất; dữ liệu trong tmpfs không được giữ như named volume sau khi container kết thúc. Không dùng tmpfs cho dữ liệu cần tồn tại qua lần restart hoặc recreate.

## 5. Tắt copy-up bằng `volume-nocopy`

Khi muốn gắn volume rỗng mà không sao chép nội dung mặc định trong image, dùng tùy chọn `volume-nocopy` với cú pháp `--mount`:

```bash
docker volume create demo-empty

docker run --rm \
  --mount type=volume,src=demo-empty,dst=/var/lib/demo,volume-nocopy \
  demo-image:1.0
```

Trong ví dụ này, Docker gắn volume `demo-empty` vào `/var/lib/demo` mà không copy-up các file có sẵn trong image. Nếu ứng dụng cần file mặc định, nó phải tạo file đó hoặc lấy từ một đường dẫn seed khác.

`volume-nocopy` không có nghĩa Docker bỏ qua dữ liệu đã tồn tại trong volume. Nếu volume đã có file, ứng dụng vẫn nhìn thấy file đó. Tùy chọn chỉ tắt việc sao chép nội dung từ image vào volume khi mount.

### Khi nào nên dùng `volume-nocopy`?

- Ứng dụng tự tạo cấu trúc dữ liệu trong lần khởi chạy đầu.
- Volume phải bắt đầu rỗng để một quy trình bootstrap chuyên biệt kiểm soát.
- Nội dung trong image chỉ là file mẫu tham khảo và không nên được tự động đưa vào dữ liệu thật.
- Muốn tránh copy các file lớn hoặc không cần thiết vào volume mới.
- Quy trình seed dữ liệu được thực hiện bởi init container, job hoặc công cụ migration riêng.

Không dùng `volume-nocopy` chỉ để tránh copy-up mà không xác định ứng dụng cần gì tại mount point. Nếu ứng dụng trông đợi file cấu hình hoặc thư mục mặc định trong image, mount rỗng không có copy-up có thể khiến ứng dụng khởi động thất bại.

## 6. Vị trí chỉ thị `VOLUME` trong Dockerfile

Dockerfile có thể khai báo `VOLUME` để đánh dấu mount point:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/demo \
    && printf 'mode: safe\n' > /var/lib/demo/defaults.yml \
    && chown -R 10001:10001 /var/lib/demo

VOLUME ["/var/lib/demo"]

USER 10001:10001
CMD ["sh", "-c", "cat /var/lib/demo/defaults.yml"]
```

Nội dung và quyền được chuẩn bị trước `VOLUME` để chúng nằm trong filesystem image. Khi container tạo volume rỗng tại mount point, Docker có thể copy-up nội dung đó.

Không đặt bước `RUN` sửa đổi dữ liệu trong mount point sau chỉ thị `VOLUME` với kỳ vọng thay đổi sẽ được đóng gói vào image:

```dockerfile
FROM alpine:3.20
VOLUME ["/var/lib/demo"]

# Không dựa vào bước này để đưa file vào image volume path.
RUN echo 'new data' > /var/lib/demo/defaults.yml
```

Theo ngữ nghĩa Dockerfile, thay đổi được thực hiện trong volume path sau khi khai báo `VOLUME` sẽ không được giữ như nội dung image theo cách thông thường. Hãy tạo dữ liệu mặc định và đặt quyền trước chỉ thị `VOLUME`.

### Không nhầm `VOLUME` với lệnh tạo volume

`VOLUME ["/var/lib/demo"]` ghi metadata mount point trong image. Nó không đặt tên volume, không chỉ định host path và không thực hiện backup. Volume cụ thể được tạo hoặc gắn khi container được tạo. Có thể bỏ khai báo `VOLUME` trong Dockerfile và vẫn gắn named volume tại runtime; quyết định khai báo hay không phụ thuộc cách thiết kế image và yêu cầu của người dùng image.

## 7. Quan sát nội dung được copy-up

Có thể kiểm chứng hành vi copy-up bằng một image lab nhỏ.

Dockerfile:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/seed-demo/subdir \
    && printf 'created by image\n' > /var/lib/seed-demo/default.txt \
    && printf 'schema v1\n' > /var/lib/seed-demo/subdir/schema.txt

VOLUME ["/var/lib/seed-demo"]

CMD ["sh", "-c", "find /var/lib/seed-demo -type f -maxdepth 3 -print"]
```

Build image:

```bash
docker build -t seed-demo:1.0 .
```

Tạo volume mới và chạy container:

```bash
docker volume create seed-demo-data

docker run --name seed-demo-first \
  --mount type=volume,src=seed-demo-data,dst=/var/lib/seed-demo \
  seed-demo:1.0
```

Kiểm tra nội dung volume bằng container helper:

```bash
docker run --rm \
  --mount type=volume,src=seed-demo-data,dst=/data,readonly \
  alpine:3.20 \
  find /data -maxdepth 3 -type f -print
```

Kết quả dự kiến có `default.txt` và `subdir/schema.txt`. Đây là dữ liệu đã được copy-up từ mount point trong image vào volume mới rỗng.

## 8. Kiểm tra volume đã có dữ liệu có được giữ nguyên không

Ghi thêm file vào volume:

```bash
docker run --rm \
  --mount type=volume,src=seed-demo-data,dst=/data \
  alpine:3.20 \
  sh -c "printf 'created at runtime\n' > /data/runtime.txt"
```

Build image mới có nội dung mặc định khác:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/seed-demo \
    && printf 'new image default\n' > /var/lib/seed-demo/default.txt \
    && printf 'new image file\n' > /var/lib/seed-demo/new-file.txt

VOLUME ["/var/lib/seed-demo"]
CMD ["cat", "/var/lib/seed-demo/default.txt"]
```

Sau khi build image mới thành `seed-demo:2.0`, chạy với cùng volume:

```bash
docker run --rm \
  --mount type=volume,src=seed-demo-data,dst=/var/lib/seed-demo \
  seed-demo:2.0
```

Ứng dụng vẫn thấy `default.txt` và `runtime.txt` từ volume cũ. File `new-file.txt` mới có trong image nhưng bị che khuất vì volume đã có dữ liệu. Docker không hợp nhất file mới từ image vào volume đang dùng.

Để so sánh, chạy image mới không gắn volume:

```bash
docker run --rm seed-demo:2.0
```

Lệnh này vẫn chịu ảnh hưởng của `VOLUME` trong image và Docker có thể tạo anonymous volume mới rồi copy-up dữ liệu từ image. Nếu muốn xem trực tiếp filesystem image bên dưới mount point, có thể tạo container với cách kiểm tra phù hợp mà không để volume mount che khuất đường dẫn.

## 9. Quyền sở hữu file sau copy-up

Copy-up mang nội dung có sẵn tại mount point vào volume mới. Ownership và permission của dữ liệu khởi tạo có ảnh hưởng tới khả năng đọc/ghi của tiến trình trong container.

Ví dụ image chạy ứng dụng bằng UID/GID `10001:10001`:

```dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app \
    && mkdir -p /var/lib/app \
    && printf 'initial\n' > /var/lib/app/state.txt \
    && chown -R 10001:10001 /var/lib/app

VOLUME ["/var/lib/app"]
USER 10001:10001
CMD ["sh", "-c", "echo runtime >> /var/lib/app/state.txt && cat /var/lib/app/state.txt"]
```

Khi volume mới nhận nội dung từ image, file được chuẩn bị với owner và mode phù hợp. Tiến trình UID 10001 có thể ghi nếu quyền thư mục cho phép.

Kiểm tra quyền trong container:

```bash
docker run --rm \
  --mount type=volume,src=app-state,dst=/var/lib/app \
  app-state:1.0 \
  sh -c 'id && ls -ln /var/lib/app && cat /var/lib/app/state.txt'
```

Nếu volume đã tồn tại và được tạo bởi một container khác với quyền khác, không giả định copy-up sẽ chạy lại để sửa ownership. Kiểm tra `ls -ln`, UID/GID của tiến trình và quyền thư mục. Có thể cần một bước migration hoặc init có kiểm soát để điều chỉnh quyền.

Trên Linux có user namespace remapping hoặc rootless Docker, UID/GID nhìn thấy trong container có thể được ánh xạ sang UID/GID khác trên host. Volume driver và nền tảng lưu trữ cũng có thể có quy tắc ownership riêng. Hãy kiểm thử trên môi trường thực tế.

## 10. Copy-up và dữ liệu mặc định khi nâng cấp image

Copy-up là thao tác khởi tạo volume mới, không phải cơ chế đồng bộ dữ liệu image với volume. Khi image thay đổi từ phiên bản `1.0` sang `1.1`, volume đã được tạo và sử dụng không tự nhận file mặc định mới.

Ví dụ:

| Thời điểm | Image | Volume | Kết quả ứng dụng nhìn thấy |
| --- | --- | --- | --- |
| Lần chạy đầu | `1.0` có `default.yml` v1 | Volume rỗng | Copy-up v1 vào volume |
| Runtime | `1.0` | Volume chứa v1 và dữ liệu người dùng | Dữ liệu runtime được giữ |
| Nâng cấp | `1.1` có `default.yml` v2 | Cùng volume đã có dữ liệu | Volume cũ tiếp tục che khuất file v2 |
| Tạo volume mới | `1.1` | Volume rỗng mới | Copy-up v2 vào volume mới |

Đây là lý do không nên dùng copy-up để cập nhật schema database hoặc ghi đè cấu hình người dùng. Với dữ liệu cần thay đổi theo phiên bản ứng dụng, hãy thiết kế migration có phiên bản, kiểm tra trước khi áp dụng và có backup/rollback.

### Khi nào tạo volume mới?

Tạo volume mới có thể hữu ích khi cần thử dữ liệu seed của image mới hoặc thực hiện migration song song. Tuy nhiên, volume mới không chứa dữ liệu runtime cũ trừ khi có bước sao chép/restore riêng. Không xóa volume cũ trước khi xác minh dữ liệu mới và khả năng rollback.

### Khi nào cần migration?

Migration phù hợp khi cấu trúc dữ liệu thay đổi, ví dụ thêm cột database, chuyển định dạng file hoặc thay schema chỉ mục. Migration nên:

- Có thể xác định phiên bản schema hiện tại.
- Chỉ chạy khi cần và có kiểm soát concurrency.
- Có log kết quả và trạng thái thất bại rõ ràng.
- Có backup hoặc chiến lược phục hồi phù hợp.
- Không ghi đè dữ liệu người dùng bằng file mặc định mới.

## 11. Seed dữ liệu bằng entrypoint khi cần logic phức tạp

Copy-up phù hợp với việc sao chép nguyên trạng nội dung thư mục image vào volume rỗng. Nếu cần điều kiện, kiểm tra phiên bản, tạo user, import dữ liệu hoặc chạy migration, nên dùng quy trình khởi tạo ở tầng ứng dụng hoặc init job.

Ví dụ image lưu file seed ở đường dẫn riêng và entrypoint dùng `rsync --ignore-existing` để chỉ bổ sung file chưa có:

```sh
#!/bin/sh
set -eu

DATA_DIR=${APP_DATA_DIR:-/var/lib/app}
SEED_DIR=/usr/share/app/seed

mkdir -p "$DATA_DIR"

if [ -d "$SEED_DIR" ]; then
  rsync -a --ignore-existing "$SEED_DIR/" "$DATA_DIR/"
fi

exec "$@"
```

Dockerfile tương ứng cần cài `rsync`, chuẩn bị thư mục dữ liệu và seed, rồi cấu hình entrypoint:

```dockerfile
FROM alpine:3.20

RUN apk add --no-cache rsync \
    && mkdir -p /usr/share/app/seed /var/lib/app \
    && printf 'mode: safe\n' > /usr/share/app/seed/defaults.yml

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENV APP_DATA_DIR=/var/lib/app
VOLUME ["/var/lib/app"]
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["sh", "-c", "find /var/lib/app -maxdepth 2 -type f -print"]
```

Script minh họa chỉ bổ sung file chưa tồn tại, không ghi đè file người dùng đã sửa. Trong production, cần kiểm tra user chạy entrypoint có quyền ghi volume và `rsync` được cài trong image. Nếu seed cần được cập nhật theo phiên bản, nên có manifest/version marker và logic migration rõ ràng thay vì chỉ copy file.

Nếu image đã khai báo `VOLUME` và volume mới tự động copy-up từ cùng đường dẫn, không cần thêm entrypoint chỉ để thực hiện lại thao tác copy đơn giản. Chỉ thêm logic init khi ứng dụng có yêu cầu vượt quá copy-up mặc định.

## 12. Init container hoặc job chuyên biệt

Trong hệ thống điều phối như Kubernetes, có thể dùng init container để chuẩn bị volume trước khi container ứng dụng khởi chạy. Init container và ứng dụng mount cùng một PersistentVolumeClaim hoặc `emptyDir` phù hợp.

Ví dụ khái niệm:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-seed
spec:
  volumes:
    - name: app-data
      persistentVolumeClaim:
        claimName: app-data-pvc
  initContainers:
    - name: seed-data
      image: registry.example.com/team/app-seed:1.0
      command: ["sh", "-c", "cp -an /seed/. /data/"]
      volumeMounts:
        - name: app-data
          mountPath: /data
  containers:
    - name: app
      image: registry.example.com/team/app:1.0
      volumeMounts:
        - name: app-data
          mountPath: /var/lib/app
```

Đây là ví dụ minh họa; lệnh `cp -an` và công cụ có sẵn phụ thuộc image seed. Init container chạy trước container ứng dụng, nhưng cần thiết kế idempotent để lần khởi động lại không ghi đè dữ liệu hiện có. Với nhiều replica cùng mount một volume, cần tránh nhiều init container đồng thời sửa cùng một cấu trúc dữ liệu nếu storage không hỗ trợ hoặc ứng dụng không có cơ chế locking.

Trong Kubernetes, cơ chế copy-up của Docker Engine không nên được giả định áp dụng cho mọi volume plugin hoặc runtime theo cùng cách. Hãy dùng hành vi được hỗ trợ bởi CSI driver và init container/job nếu cần seed dữ liệu có kiểm soát.

## 13. Sao lưu và kiểm tra volume sau copy-up

Sau khi volume được khởi tạo, cần kiểm tra dữ liệu đã được sao chép và quyền truy cập đúng như mong đợi.

Liệt kê volume:

```bash
docker volume ls
docker volume inspect seed-demo-data
```

Đọc nội dung volume bằng helper container ở chế độ chỉ đọc:

```bash
docker run --rm \
  --mount type=volume,src=seed-demo-data,dst=/data,readonly \
  alpine:3.20 \
  find /data -maxdepth 4 -type f -print
```

Kiểm tra file và checksum nếu cần xác nhận nội dung:

```bash
docker run --rm \
  --mount type=volume,src=seed-demo-data,dst=/data,readonly \
  alpine:3.20 \
  sh -c 'find /data -type f -exec sha256sum {} \\;'
```

Với dữ liệu quan trọng, backup volume riêng. Copy-up không phải backup và không bảo vệ dữ liệu khỏi lỗi storage, xóa nhầm hoặc ứng dụng ghi sai. Khi restore, nên thử vào volume mới rồi xác minh ứng dụng đọc được dữ liệu trước khi chuyển traffic.

## 14. Các lỗi thường gặp khi khởi tạo volume

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Volume mới rỗng dù image có file mẫu | Đã dùng `volume-nocopy`, mount không phải volume, hoặc đường dẫn nguồn trong image rỗng | Kiểm tra loại mount, `target` và nội dung image trước mount |
| File trong image biến mất sau khi mount | Mount che khuất nội dung bên dưới | Kiểm tra volume/bind source; xác định copy-up có được thực hiện không |
| Image mới có file mặc định nhưng container vẫn thấy file cũ | Volume đã có dữ liệu và che khuất nội dung image | Dùng migration hoặc volume mới có kiểm soát |
| Ứng dụng không ghi được sau copy-up | Owner/mode của dữ liệu seed không phù hợp UID/GID runtime | Chuẩn bị quyền trước VOLUME hoặc chạy init có kiểm soát |
| File được tạo trong `RUN` sau `VOLUME` không có trong image | Dockerfile bỏ thay đổi trong volume path sau khai báo | Tạo nội dung trước `VOLUME` |
| Bind mount thư mục rỗng làm ứng dụng mất file mẫu | Bind mount không copy-up | Seed host directory hoặc dùng named volume phù hợp |
| Volume bị khởi tạo lặp và ghi đè dữ liệu | Entrypoint seed không idempotent | Chỉ bổ sung file thiếu, dùng marker/version và migration |
| Anonymous volume tích tụ | Mỗi container tạo volume mới từ VOLUME mặc định | Dùng named volume khi cần tái sử dụng và dọn volume sau khi kiểm tra |

Khi điều tra, xác minh lần lượt:

1. Image có chứa file tại đúng mount point trước khi khai báo `VOLUME` hay không.
2. Container thực tế gắn loại mount nào và source volume nào.
3. Volume có rỗng trước lần mount đầu hay đã chứa dữ liệu.
4. Có tùy chọn `volume-nocopy` hay không.
5. Mount có che khuất đường dẫn khác với dự định hay không.
6. UID/GID và permission có cho phép ứng dụng đọc/ghi hay không.

Các lệnh hữu ích:

```bash
docker inspect app --format '{{json .Mounts}}'
docker volume inspect app-data
docker image inspect app:1.0
docker exec app id
docker exec app ls -lan /var/lib/app
```

## 15. Những ngộ nhận thường gặp

**“Docker luôn copy file từ image vào mọi loại mount.”** Copy-up mặc định áp dụng cho volume rỗng trong điều kiện phù hợp. Bind mount và tmpfs không tự copy nội dung image.

**“Chỉ volume được Docker tạo tự động mới copy-up.”** Named volume rỗng được tạo trước cũng có thể nhận nội dung copy-up khi lần đầu mount vào đường dẫn có dữ liệu trong image.

**“Volume đã có dữ liệu sẽ được merge với file mới trong image.”** Docker giữ nội dung volume và mount che khuất nội dung image. Cập nhật dữ liệu cần migration riêng.

**“`volume-nocopy` xóa nội dung volume.”** Tùy chọn chỉ ngăn copy-up từ image. Dữ liệu đã có trong volume vẫn được giữ.

**“`VOLUME` là cách cập nhật dữ liệu khi build.”** `VOLUME` khai báo mount point. Nội dung mặc định cần được tạo trước chỉ thị này; thay đổi sau `VOLUME` trong volume path không được giữ như nội dung image theo cách thông thường.

**“Copy-up bảo đảm quyền runtime luôn đúng.”** Quyền được chuẩn bị trong image có thể được copy cùng dữ liệu, nhưng UID/GID runtime, user namespace và volume driver vẫn ảnh hưởng quyền thực tế.

**“Copy-up là cơ chế migration.”** Copy-up chỉ khởi tạo volume rỗng. Nó không cập nhật schema hoặc dữ liệu của volume đang sử dụng.

## 16. Checklist thiết kế dữ liệu khởi tạo

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Đường dẫn mount point có nội dung trong image không? | Kiểm tra filesystem image trước khi khai báo VOLUME |
| Nội dung được tạo trước `VOLUME` chưa? | Đặt `RUN`, `COPY` và quyền trước chỉ thị VOLUME |
| Mount là named/anonymous volume hay bind/tmpfs? | Xác định đúng loại mount vì hành vi khác nhau |
| Volume có rỗng khi mount lần đầu không? | Volume rỗng mới có thể copy-up; volume có dữ liệu sẽ được giữ |
| Có cần copy-up không? | Dùng `volume-nocopy` nếu seed cần được kiểm soát riêng |
| Quyền UID/GID đã phù hợp chưa? | Kiểm tra owner/mode và user chạy ứng dụng |
| Seed có ghi đè dữ liệu người dùng không? | Dùng logic idempotent và không ghi đè file đã tồn tại |
| Nâng cấp image cần migration không? | Không trông đợi copy-up cập nhật volume cũ |
| Có backup và rollback không? | Sao lưu trước thay đổi dữ liệu quan trọng |
| Đã kiểm tra nội dung volume chưa? | Dùng helper container, checksum và thử khởi chạy ứng dụng |

## Kết luận

Docker mặc định copy-up nội dung từ image vào một volume mới, rỗng khi volume được gắn vào đường dẫn đã có dữ liệu. Hành vi này áp dụng cho anonymous hoặc named volume rỗng nếu không tắt bằng `volume-nocopy`. Volume đã có dữ liệu được giữ nguyên và che khuất nội dung image; bind mount và tmpfs cũng che khuất mount point nhưng không tự copy file từ image.

Để sử dụng copy-up đúng cách, hãy tạo file mặc định và thiết lập ownership trước chỉ thị `VOLUME`, chọn mount phù hợp khi chạy container và kiểm tra nội dung volume sau lần khởi tạo. Nếu cần seed có điều kiện hoặc migration theo phiên bản, dùng entrypoint idempotent, init container hoặc job chuyên biệt. Không dựa vào copy-up để cập nhật dữ liệu đang sử dụng; hãy quản lý migration, backup và rollback như một phần của vòng đời dữ liệu.
