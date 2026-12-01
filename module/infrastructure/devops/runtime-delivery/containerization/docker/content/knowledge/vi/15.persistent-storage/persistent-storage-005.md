# Khởi tạo nội dung volume từ image và trường hợp thư mục bị che

Một image Docker có thể chứa sẵn cấu hình mẫu, nội dung website hoặc dữ liệu khởi tạo trong `/app/data`. Khi tạo container và gắn **Docker volume** vào chính đường dẫn đó, đôi khi các file mẫu xuất hiện trong volume; nhưng ở lần triển khai khác, chúng “biến mất” và ứng dụng báo thiếu file. Đây không nhất thiết là lỗi `COPY` hay việc Docker tự xóa dữ liệu: nguyên nhân thường nằm ở **cơ chế sao chép nội dung khi gắn volume rỗng** (*volume population/copy-up*) và **cơ chế mount che khuất thư mục gốc** (*mount obscuring*).

Bài học thuộc chương **Dữ liệu bền vững** của mô-đun Docker. Bạn sẽ xác định chính xác khi nào Docker sao chép dữ liệu sẵn có từ image vào volume, khi nào một volume hoặc bind mount che dữ liệu trong image, cách dùng `volume-nocopy`/`nocopy`, cách đối chiếu mount bằng `docker inspect`, và cách nâng cấp image mà không vô tình ghi đè dữ liệu đang tồn tại. Các ví dụ chủ yếu chạy trên Docker Engine dùng **Linux container**; hành vi/path/quyền trên Windows container và những volume driver đặc biệt cần kiểm chứng riêng.

## 1. Các vùng dữ liệu cần phân biệt trước khi gắn mount

Trong một container, các đường dẫn có thể trông giống một cây filesystem duy nhất nhưng thực tế thuộc những lớp có vòng đời khác nhau:

| Vùng dữ liệu | Nguồn | Khi container bị xóa | Có tự thay đổi image gốc không? |
| --- | --- | --- | --- |
| **Image layers** | Nội dung được tạo bởi `FROM`, `COPY`, `RUN` lúc build | Vẫn nằm trong image nếu image chưa bị xóa | Không; các layer image chỉ đọc |
| **Container writable layer** | File tạo/sửa/xóa tại runtime ngoài mount | Thông thường bị xóa cùng container | Không |
| **Docker volume** | Volume do Docker quản lý, thường dùng driver `local` | Có thể tồn tại sau khi container bị xóa | Không |
| **Bind mount** | File/thư mục từ filesystem của host/daemon | Độc lập với container | Không; việc ghi có thể sửa **file host** |
| **Tmpfs** | Mount tạm (chủ yếu Linux), thường lưu trong bộ nhớ | Mất khi tmpfs bị tháo | Không |

```mermaid
flowchart TB
    IMG["Image: /srv/app/data/seed.txt"] --> ROOT["Container root filesystem"]
    RW["Writable layer của container"] --> ROOT
    VOL["Named volume: ps005-seed"] -->|Mount vào /srv/app/data| ROOT
    ROOT --> VIEW["Ứng dụng nhìn thấy /srv/app/data"]
    IMG -.->|Bị che khi volume đã mount| HIDE["File từ image không còn hiện trực tiếp"]
    VOL -->|Dữ liệu được lưu riêng| PERSIST["Tồn tại qua việc xóa/tạo lại container"]
```

Tại **cùng một đường dẫn đích**, nội dung của mount được ưu tiên hiển thị so với nội dung filesystem bên dưới. Nếu có file `/srv/app/data/seed.txt` trong image và gắn volume lên `/srv/app/data`, ứng dụng sẽ thấy **nội dung volume tại điểm mount**, không phải một phép cộng tự động giữa các file volume và các file image.

Điểm đặc biệt của **Docker volume rỗng** là Docker có thể **sao chép nội dung đã có ở đường dẫn đích trong container vào volume trước khi mount được sử dụng**. Hành vi này tạo cảm giác “file image vẫn còn” trong lần chạy đầu, nhưng thực chất ứng dụng đã bắt đầu đọc **bản sao trong volume**.

## 2. Quy tắc quyết định: copy-up, che thư mục hay không sao chép?

Với volume thông thường do Docker Engine quản lý, hãy đọc bảng dưới trước khi chạy lệnh:

| Nguồn mount | Trạng thái nguồn | Đường dẫn đích đã có file trong image? | Điều xảy ra khi tạo container |
| --- | --- | --- | --- |
| **Named volume**, mặc định | **Rỗng** | Có | Docker thường **sao chép nội dung từ đường dẫn image vào volume**, rồi mount volume tại đó |
| **Named volume**, mặc định | **Đã có dữ liệu** | Có | **Không hợp nhất** dữ liệu; nội dung image bên dưới **bị che** |
| **Named volume**, dùng `volume-nocopy` | Rỗng | Có | **Không sao chép** dữ liệu image; mount rỗng che nội dung image |
| **Named volume**, mặc định | Rỗng | Không | Không có dữ liệu mẫu để sao chép; volume bắt đầu rỗng |
| **Bind mount** | Thư mục host có/không có file | Có | **Không có cơ chế copy-up từ image**; thư mục host được mount và che thư mục đích |
| **Tmpfs mount** | Vùng tạm mới | Có | Dữ liệu image bên dưới bị che; không có hành vi seed giống Docker volume |

**Quy tắc dựa trên việc volume có rỗng lúc được gắn hay không**, không dựa trực tiếp vào việc tên volume “mới” hay “cũ”. Một volume được tạo trước bằng `docker volume create` nhưng vẫn rỗng có thể nhận dữ liệu mẫu khi được gắn lần đầu vào đường dẫn đã có file. Một volume đã tồn tại nhưng bị xóa hết dữ liệu cũng có thể được xử lý như volume rỗng khi gắn ở thời điểm khác. Vì vậy không nên xem copy-up là cơ chế migration chạy **chính xác một lần trong suốt lịch sử**.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Gắn mount tại /srv/app/data"] --> T{"Loại mount?"}
    T -->|Bind / tmpfs| H["Che đường dẫn image, không copy-up"]
    T -->|Volume| E{"Volume có rỗng?"}
    E -->|Không| H2["Hiển thị dữ liệu volume; file image bị che"]
    E -->|Có| N{"Có volume-nocopy?"}
    N -->|Có| H3["Giữ volume rỗng; file image bị che"]
    N -->|Không| S{"Đường dẫn đích có nội dung?"}
    S -->|Có| C["Sao chép nội dung đích sang volume rồi sử dụng volume"]
    S -->|Không| R["Volume vẫn rỗng"]
```

### Sao chép không có nghĩa đồng bộ lâu dài

Docker **không duy trì liên kết đồng bộ** giữa nội dung image và volume sau bước population. Khi ứng dụng sửa file trong volume, image không đổi; khi xây image mới, những file mẫu mới của image cũng **không tự ghi đè** volume đang có dữ liệu.

Đây là một đặc điểm hữu ích cho dữ liệu bền vững, nhưng cũng là nguồn gốc của những lỗi “đã rebuild image mà cấu hình không cập nhật” hoặc “thư mục mặc định của ứng dụng bị che”.

## 3. Volume copy-up hoạt động vào lúc nào?

Khi Docker tạo container với một volume rỗng gắn vào đường dẫn có dữ liệu, nội dung có sẵn tại **đường dẫn đích trong filesystem image/container** được sao chép vào volume theo cơ chế mặc định của Docker Engine. Sau đó, hệ điều hành gắn volume vào đường dẫn đích, khiến ứng dụng thấy dữ liệu ở volume.

Điều này **không phải** lệnh `COPY` trong Dockerfile, không phải `docker cp` của CLI và không phải tiến trình ứng dụng tự chép file. Nó là hành vi chuẩn bị mount của container runtime/Engine.

### Phân biệt các thời điểm

1. **Build image:** Dockerfile có thể tạo `/srv/app/data/seed.txt` và `/srv/app/data/original.txt`. Nội dung này thuộc các layer image.
2. **Tạo volume:** `docker volume create ps005-seed` chỉ tạo volume; chưa tự biết nên lấy dữ liệu từ image nào.
3. **Tạo container và gắn volume:** Docker nhìn vị trí mount và trạng thái volume; nếu volume rỗng, đích có nội dung và không bật `volume-nocopy`, nội dung được đưa vào volume.
4. **Ứng dụng chạy:** chương trình đọc/ghi đường dẫn mount như filesystem thông thường; lúc này dữ liệu đang ở volume.
5. **Container bị xóa:** named volume thường vẫn tồn tại nếu không có lệnh xóa volume riêng.
6. **Container khác gắn lại cùng volume:** nếu volume còn dữ liệu, container mới nhìn thấy dữ liệu cũ thay vì file image dưới mount.

**Lưu ý về quyền:** file được sao chép có thể mang theo thông tin quyền/sở hữu từ nguồn, còn mount root và volume driver có hành vi quản lý riêng. Ứng dụng chạy bằng user không phải root có thể gặp `Permission denied` dù file đã được seed thành công. Phải xác minh UID/GID và quyền truy cập trên **volume thực tế**, không chỉ trên đường dẫn ở build stage.

### Volume population khác copy-on-write của storage driver

Trong bài, từ `copy-up` được dùng theo nghĩa phổ biến là **khởi tạo nội dung volume rỗng từ thư mục đích**. Đừng nhầm nó với thao tác **copy-up của OverlayFS/storage driver**: khi tiến trình sửa file thuộc layer chỉ đọc của image, driver có thể sao chép file đó lên **container writable layer** trước khi sửa. Hai cơ chế đều có thao tác sao chép nhưng **đích lưu, thời điểm thực hiện và vòng đời khác nhau**. Với volume population, bản sao đi vào **volume độc lập**; với copy-on-write, bản sao thường đi vào **writable layer của container**.

### Có cần khai báo `VOLUME` trong Dockerfile không?

**Không bắt buộc.** Bạn có thể tạo named volume khi chạy container bằng:

```bash
docker run --mount type=volume,src=ps005-seed,dst=/srv/app/data IMAGE
```

Dockerfile `VOLUME /srv/app/data` chỉ khai báo mount point và ảnh hưởng cách runtime tạo anonymous volume nếu không có mount do người dùng cung cấp; nó **không phải điều kiện để Docker tự seed một named volume**. Thực tế nhiều hệ thống ưu tiên khai báo volume rõ ở `docker run`/Compose để quản lý tên và vòng đời có chủ đích.

## 4. Lab 1 — Volume rỗng được khởi tạo từ image

Lab tạo một image có dữ liệu mẫu, sau đó dùng một **named volume mới/rỗng** để kiểm chứng copy-up. Cần Docker Engine chạy Linux image, quyền tạo container/volume và mạng để lấy Alpine. Các lệnh viết theo Bash/POSIX shell; người dùng PowerShell có thể viết một dòng hoặc đổi cú pháp nối dòng.

**An toàn trước khi làm:** các tên `ps005-seed`, `ps005-existing`, `ps005-nocopy` là tên thử nghiệm. Hãy kiểm tra chúng **chưa thuộc dữ liệu có giá trị** bằng `docker volume ls`/`docker ps -a`, tránh chạy lệnh xóa nhầm tài nguyên đã tồn tại.

### Bước 1. Tạo thư mục và Dockerfile

Trong thư mục thực hành trống, tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

ARG INITIAL_VERSION=v1

RUN mkdir -p /srv/app/data \
    && printf 'seed=%s\n' "$INITIAL_VERSION" > /srv/app/data/seed.txt \
    && printf 'image-owned\n' > /srv/app/data/original.txt \
    && printf 'outside-mount\n' > /srv/app/readme.txt

CMD ["sleep", "3600"]
```

Ở đây `/srv/app/data` **có hai file ngay từ lúc build**. File `/srv/app/readme.txt` nằm ngoài mount mà ta sắp tạo, dùng để chứng minh mount chỉ che nội dung **đúng đường dẫn được gắn**.

Build image:

```bash
docker build --build-arg INITIAL_VERSION=v1 \
  -t volume-seed-lab:v1 .

# Chứng minh nội dung mặc định nằm trong image, trước khi mount:
docker run --rm volume-seed-lab:v1 \
  sh -c 'ls -la /srv/app/data && cat /srv/app/data/seed.txt'
```

Kết quả cần thấy là `seed=v1` cùng file `original.txt`.

### Bước 2. Tạo named volume rỗng

```bash
docker volume create ps005-seed
docker volume inspect ps005-seed
```

`docker volume inspect` cho biết `Name`, `Driver`, `Mountpoint` và thông tin tùy driver. Với Docker Desktop, `Mountpoint` thường là đường dẫn nằm **trong VM/Linux backend**, không phải một thư mục tương đương có thể truy cập trực tiếp bằng File Explorer của Windows hoặc Finder của macOS.

Tạo volume **không tự sao chép dữ liệu image**. Tại thời điểm này, volume chưa được gắn vào container có thư mục `/srv/app/data`.

### Bước 3. Tạo container với volume

```bash
docker run -d \
  --name ps005-first \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data \
  volume-seed-lab:v1

docker exec ps005-first sh -c \
  'ls -la /srv/app/data && cat /srv/app/data/seed.txt'

docker exec ps005-first cat /srv/app/readme.txt
```

Kỳ vọng trong `/srv/app/data`:

```text
original.txt
seed.txt
```

Và file `seed.txt` chứa `seed=v1`. Những file mẫu này hiện được đọc **từ volume đã được khởi tạo**, không phải từ layer image trực tiếp dưới mount.

File `/srv/app/readme.txt` vẫn in `outside-mount` vì nó **không nằm trong phạm vi bị che**.

### Bước 4. Xác minh mount được sử dụng

```bash
docker inspect --format '{{json .Mounts}}' ps005-first
docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Destination .RW}}{{end}}' \
  ps005-first
```

Bạn cần nhận ra `Type=volume`, `Name=ps005-seed`, `Destination=/srv/app/data` và thuộc tính `RW`. Không nên kết luận “volume đã seed” chỉ từ metadata mount: kiểm tra **nội dung file trong volume** ở bước trước mới là bằng chứng thực tế.

### Bước 5. Ghi dữ liệu mới vào volume

```bash
docker exec ps005-first sh -c \
  'printf "runtime-data\n" > /srv/app/data/runtime.txt'

docker exec ps005-first sh -c \
  'cat /srv/app/data/seed.txt; cat /srv/app/data/runtime.txt'
```

File `runtime.txt` được ứng dụng/container tạo ra **sau khi mount đã hoạt động**. Nó được ghi vào named volume. Không nên coi file này là một layer của image hoặc dữ liệu chỉ thuộc container `ps005-first`.

## 5. Lab 2 — Xóa container, dùng lại volume và đổi image

Một lợi ích lớn của volume là dữ liệu vẫn có thể tồn tại sau khi container chứa ứng dụng bị xóa. Đồng thời, đó là lý do **nội dung mẫu mới của image không tự áp lên dữ liệu cũ**.

### Bước 1. Dừng và xóa container cũ, giữ volume

```bash
docker stop ps005-first
docker rm ps005-first

# Volume vẫn tồn tại độc lập:
docker volume inspect ps005-seed
```

Không chạy `docker volume rm ps005-seed` ở đây; chúng ta còn dùng dữ liệu đã tạo ở Lab 1.

### Bước 2. Tạo image phiên bản mới

Không sửa Dockerfile. Chỉ đổi build argument khi build:

```bash
docker build --build-arg INITIAL_VERSION=v2 \
  -t volume-seed-lab:v2 .
```

Kiểm tra image v2 **không gắn volume**:

```bash
docker run --rm volume-seed-lab:v2 \
  cat /srv/app/data/seed.txt
```

Kết quả: `seed=v2`. Image v2 đã chứa nội dung mặc định mới.

### Bước 3. Gắn lại volume có dữ liệu vào image mới

```bash
docker run -d \
  --name ps005-second \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data \
  volume-seed-lab:v2

docker exec ps005-second sh -c \
  'cat /srv/app/data/seed.txt; cat /srv/app/data/runtime.txt'
```

Kết quả dự kiến:

```text
seed=v1
runtime-data
```

Vì `ps005-seed` **đã có dữ liệu**, Docker không hợp nhất hay ghi đè bằng `seed.txt` v2 từ image mới. Volume **che** vị trí `/srv/app/data` của image v2, nên bạn vẫn thấy bản seed v1 cùng dữ liệu runtime.

### Bước 4. Đối chiếu hai góc nhìn

| Cách quan sát | Giá trị `/srv/app/data/seed.txt` | Lý do |
| --- | --- | --- |
| Container mới từ `volume-seed-lab:v2`, **không mount** | `seed=v2` | Thấy nội dung trong image v2 |
| Container `ps005-second` từ image v2, **mount `ps005-seed`** | `seed=v1` | Thấy nội dung cũ được giữ trong volume |
| Container từ image v1 nhưng mount một volume rỗng khác | `seed=v1` sau copy-up | Nội dung khởi tạo của image v1 tại lúc volume rỗng được gắn |

Đây là **hành vi đúng**, không phải `docker build` dùng nhầm cache khi đã xác nhận image mới có `seed=v2`. Nếu muốn **nâng cấp schema/dữ liệu** trong volume, phải có cơ chế migration có kiểm soát, không kỳ vọng Docker tự merge các file khi image đổi phiên bản.

### Bước 5. Kiểm tra file image có thật sự bị xóa không

```bash
# Không mount volume: file của image vẫn tồn tại.
docker run --rm volume-seed-lab:v2 \
  sh -c 'cat /srv/app/data/seed.txt; cat /srv/app/data/original.txt'

# Mount volume cũ: ưu tiên nội dung ở volume.
docker exec ps005-second \
  sh -c 'ls -la /srv/app/data'
```

Nếu nội dung volume khác nội dung image, không có nghĩa các layer image bị sửa hoặc bị xóa. **Mount che dữ liệu**, tương tự việc gắn ổ đĩa vào một thư mục trên Linux host. Với container đã được tạo và mount, cách dễ nhất để xem lại dữ liệu bên dưới là **tạo container khác từ image mà không gắn mount đó**.

## 6. Lab 3 — Volume đã có file sẽ che toàn bộ thư mục image tại điểm mount

Lab này tạo một volume **không rỗng nhưng không có các file seed của image**, rồi gắn vào đường dẫn `/srv/app/data` đã chứa file của image. Mục tiêu là phân biệt **che khuất** với **sao chép/merge**.

### Bước 1. Tạo volume và ghi sẵn dữ liệu khác

```bash
docker volume create ps005-existing

docker run --rm \
  --mount type=volume,src=ps005-existing,dst=/data \
  alpine:3.23 sh -c \
  'printf "only-in-existing-volume\n" > /data/volume-only.txt'
```

Đường dẫn `/data` trong Alpine của ví dụ không chứa file mẫu cần copy; lệnh tạo file `volume-only.txt` trực tiếp trên volume. Volume lúc này **không rỗng**.

### Bước 2. Gắn volume vào thư mục đã có file trong image

```bash
docker run -d \
  --name ps005-obscured \
  --mount type=volume,src=ps005-existing,dst=/srv/app/data \
  volume-seed-lab:v2

docker exec ps005-obscured sh -c \
  'ls -la /srv/app/data; cat /srv/app/data/volume-only.txt'
```

Trong đường dẫn mount, bạn sẽ thấy `volume-only.txt` mà **không thấy** `seed.txt`/`original.txt` vốn nằm trong image.

Có thể kiểm chứng bằng lệnh:

```bash
docker exec ps005-obscured sh -c \
  'test ! -e /srv/app/data/seed.txt && echo "image file obscured"'

docker run --rm volume-seed-lab:v2 \
  test -f /srv/app/data/seed.txt
```

Lệnh cuối thành công vì image v2 vẫn có file. Docker **không xóa hay trộn nội dung image**; nó hiển thị filesystem của volume tại điểm mount.

### Vì sao lệnh `docker exec` không thể dễ dàng “tháo volume”?

Các mount của container được thiết lập khi tạo container. Việc gọi `umount` thủ công từ bên trong container thường không được cấp quyền và không phải thao tác quản trị được khuyến nghị. Để đối chiếu nội dung image, **tạo container khác không gắn volume**; để thay đổi cấu hình mount, **tạo lại container** với khai báo mount mới.

Không dùng `docker cp` từ **container đang bị che bởi mount** rồi kỳ vọng lấy được file image bên dưới. `docker cp` quan sát đường dẫn mà container thấy, nên thông thường nó nhận dữ liệu của volume đang mount tại đường dẫn đó.

## 7. Lab 4 — Tắt việc copy-up bằng `volume-nocopy`

Có trường hợp image chứa dữ liệu ví dụ nhưng bạn muốn volume bắt đầu **hoàn toàn rỗng**, chẳng hạn ứng dụng sẽ tự tải database từ backup, chạy init job riêng hoặc tạo workspace mới. Tùy chọn `volume-nocopy` giải quyết nhu cầu này.

### Bước 1. Tạo volume rỗng

```bash
docker volume create ps005-nocopy
```

### Bước 2. Gắn vào thư mục có dữ liệu trong image nhưng tắt copy-up

```bash
docker run -d \
  --name ps005-no-seed \
  --mount type=volume,src=ps005-nocopy,dst=/srv/app/data,volume-nocopy \
  volume-seed-lab:v2

docker exec ps005-no-seed sh -c \
  'ls -la /srv/app/data; test ! -e /srv/app/data/seed.txt'
```

Kết quả: volume **không nhận** `seed.txt`/`original.txt` từ image, và thư mục đích nhìn thấy rỗng (trừ những entry hệ thống phù hợp như `.`/`..`). File vẫn còn trong layer image v2 nhưng **bị che**.

### Bước 3. Ghi dữ liệu mới vào volume

```bash
docker exec ps005-no-seed sh -c \
  'printf "independent\n" > /srv/app/data/created-by-app.txt'

docker exec ps005-no-seed cat /srv/app/data/created-by-app.txt
```

Tùy chọn `volume-nocopy` chỉ ngăn **sao chép nội dung image vào volume khi gắn**, **không biến volume thành chỉ đọc**. Nếu mount mặc định ở chế độ ghi và user có quyền, ứng dụng vẫn có thể tạo file trên volume.

### Cú pháp tương đương với `-v`

Docker CLI cũng hỗ trợ option cho named volume ở dạng `-v`:

```bash
# Chỉ minh họa cú pháp; không cần chạy thêm container.
docker run -v ps005-nocopy:/srv/app/data:volume-nocopy \
  volume-seed-lab:v2
```

Để khai báo rõ tên volume, điểm mount và tùy chọn, `--mount` thường dễ đọc trong tài liệu và script phức tạp. **`volume-nocopy` không áp dụng cho bind mount**: bind mount vốn không có bước population từ image.

## 8. Lab 5 — Bind mount luôn che thư mục, không seed dữ liệu từ image

Một **bind mount** làm thư mục host xuất hiện bên trong container. Nó **không** thực hiện việc tự copy file từ image như trường hợp volume rỗng. Đó là lý do không nên dùng hai thuật ngữ “volume” và “bind mount” thay thế nhau khi chẩn đoán việc file bị che.

### Bước 1. Tạo thư mục host có file

Trên Linux/macOS/WSL với Bash:

```bash
mkdir -p ./ps005-host-data
printf 'host-file\n' > ./ps005-host-data/host-only.txt
HOST_DATA="$(pwd)/ps005-host-data"
```

Thư mục host phải **tồn tại** trước khi dùng `--mount type=bind`. Với Docker Desktop, cần bảo đảm đường dẫn được chia sẻ/cho phép truy cập với Docker daemon theo cấu hình Desktop.

### Bước 2. Mount lên chính đường dẫn có file image

```bash
docker run --rm \
  --mount "type=bind,src=$HOST_DATA,dst=/srv/app/data,readonly" \
  volume-seed-lab:v2 \
  sh -c 'ls -la /srv/app/data; test ! -e /srv/app/data/seed.txt'
```

Bạn thấy `host-only.txt` thay vì `seed.txt` và `original.txt`; không có việc Docker sao chép file image vào `$HOST_DATA`. Tùy chọn `readonly` bảo vệ thư mục host khỏi các thao tác ghi thông thường từ container trong bài lab.

Sau đó có thể kiểm tra trên host:

```bash
ls -la "$HOST_DATA"
cat "$HOST_DATA/host-only.txt"
```

Không có file `seed.txt` mới được copy từ image. Nếu thay bind mount bằng **volume rỗng thông thường**, copy-up mặc định có thể tạo ra `seed.txt` ở volume; sự khác nhau chính là **loại mount**.

### Cảnh báo `-v` và `--mount` khi nguồn host không tồn tại

Với bind mount, dạng `--mount type=bind,src=...` thường yêu cầu source host tồn tại, còn dạng `-v host-path:container-path` có thể tự tạo một **thư mục** trên host nếu nguồn chưa có. Điều đó dễ che một đường dẫn image bằng thư mục host vừa được tạo rỗng, khiến ứng dụng tưởng mất file.

Ví dụ lỗi:

```bash
# KHÔNG CHẠY với đường dẫn dữ liệu quan trọng:
# Nếu ./config-host chưa tồn tại, dạng -v có thể tạo thư mục host.
docker run -v "$(pwd)/config-host:/srv/app/data" volume-seed-lab:v2
```

Để tránh hành vi bất ngờ, hãy kiểm tra source host trước, ưu tiên cú pháp `--mount` minh bạch và không gắn đè vào thư mục chứa dữ liệu trong image nếu không có kế hoạch rõ ràng.

## 9. Docker Compose: copy-up mặc định và `nocopy: true`

Compose cho phép khai báo named volume trong file cấu hình. Cơ chế population/che thư mục vẫn do Docker Engine thực hiện khi tạo container.

### 9.1. Named volume bình thường

Ví dụ `compose.yaml`:

```yaml
services:
  app:
    image: volume-seed-lab:v1
    command: ["sleep", "3600"]
    volumes:
      - app-data:/srv/app/data

volumes:
  app-data:
```

Chạy trong thư mục chứa file Compose và image đã build:

```bash
docker compose up -d
docker compose ps
docker compose exec app sh -c 'ls -la /srv/app/data'
docker compose config
```

Với Compose project mới và volume chưa tồn tại, Docker tạo named volume cho project, thường có tên gắn với tên project, rồi **có thể seed nội dung image vào volume rỗng**.

Nếu thay image `volume-seed-lab:v1` thành `volume-seed-lab:v2` và recreate service, volume **đã có nội dung** thường vẫn được sử dụng; Docker **không tự nâng cấp** `seed.txt` từ v1 lên v2.

### 9.2. Tắt copy-up trong Compose

Dạng dài của `services.*.volumes` có trường `volume.nocopy`:

```yaml
services:
  app:
    image: volume-seed-lab:v2
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app-data
        target: /srv/app/data
        volume:
          nocopy: true

volumes:
  app-data:
```

Hãy dùng **Compose project/volume trống khác** khi thử khác biệt của `nocopy: true`. Nếu dùng lại volume đã được populate ở mục 9.1, việc chuyển từ mặc định sang `nocopy: true` **không xóa dữ liệu cũ**; option chỉ ngăn copy-up khi volume cần được khởi tạo từ image.

### 9.3. Kiểm tra vòng đời với `down` và `down -v`

```bash
# Dừng và xóa container/network do Compose quản lý,
# thông thường KHÔNG xóa named volume:
docker compose down

# CẢNH BÁO: chỉ dành cho project lab có dữ liệu được phép xóa.
docker compose down -v
```

`docker compose down -v` có thể xóa các named volume được khai báo của project và các anonymous volume gắn với container; không dùng trên môi trường có dữ liệu cần giữ. Named volume khai báo `external: true` được quản lý ngoài project và không bị Compose xóa theo cơ chế thông thường.

**Đừng dùng việc “down rồi up” để kiểm thử copy-up lần đầu** nếu volume vẫn còn dữ liệu. Muốn thử trường hợp volume rỗng, phải chuẩn bị **một volume riêng biệt và thực sự rỗng**, không xóa volume production.

## 10. Named volume, anonymous volume và `VOLUME` trong Dockerfile

| Kiểu | Ví dụ | Cách nhận diện | Lưu ý vòng đời |
| --- | --- | --- | --- |
| **Named volume** | `--mount type=volume,src=ps005-seed,dst=/data` | Tên cố định, dùng lại được | Không mất chỉ vì xóa container; phải xóa volume riêng khi cần |
| **Anonymous volume** | `--mount type=volume,dst=/data` | Docker sinh tên ngẫu nhiên | Có thể còn sau khi xóa container thông thường; `--rm` có thể xóa anonymous volume của container |
| **Dockerfile `VOLUME`** | `VOLUME /data` | Khai báo mount point trong image | Khi tạo container, Docker có thể tạo anonymous volume cho mount point chưa được cung cấp mount khác |
| **Bind mount** | `--mount type=bind,src=/host/path,dst=/data` | Mount từ đường dẫn host | Không phải Docker volume; không có copy-up từ image |

Ví dụ:

```dockerfile
FROM alpine:3.23
RUN mkdir -p /data && printf 'default\n' > /data/example.txt
VOLUME /data
CMD ["sleep", "3600"]
```

Khi chạy một container từ image có `VOLUME /data` mà không chỉ định mount khác cho `/data`, Docker Engine có thể tạo **anonymous volume** tại đó. Nếu volume rỗng và không bật no-copy, dữ liệu mặc định của image có thể được populate. Tuy nhiên, mỗi container mới có thể nhận **một anonymous volume khác**, dẫn đến hiểu nhầm “dữ liệu bị reset” nếu bạn không gắn lại đúng volume cũ.

**Không nhầm `VOLUME` với lệnh `docker volume create`**: `VOLUME` là metadata/khai báo điểm mount trong image, không đặt sẵn tên volume có thể dự đoán cho tất cả các lần chạy.

### `--rm` và anonymous volumes

`docker run --rm` yêu cầu xóa container khi kết thúc, đồng thời có thể loại bỏ các **anonymous volume** gắn với container theo cơ chế Docker. **Named volume** được cung cấp rõ ràng không bị xóa chỉ vì `--rm`. Khi thử dữ liệu cần giữ, dùng named volume có chủ đích.

## 11. Khởi tạo database, cấu hình và nội dung web: những mẫu áp dụng đúng

Cơ chế population rất hữu ích nhưng không phù hợp như một hệ thống migration tự động. Hãy chọn mẫu theo bản chất dữ liệu:

| Dữ liệu | Mẫu phù hợp | Lý do |
| --- | --- | --- |
| **Static website mặc định** | Có thể seed volume rỗng từ image khi cần cho phép chỉnh nội dung | Copy-up giúp có file mẫu; cập nhật image sau đó không tự cập nhật volume |
| **Default configuration** | Thường giữ trong image hoặc đưa qua Config/Secret; nếu phải cho chỉnh, copy từ template có kiểm soát | Tránh cấu hình cũ che cấu hình mới khi upgrade |
| **Database data directory** | Named volume độc lập + cơ chế init/migration của database | Trạng thái bền vững và schema cần logic migration, backup và locking |
| **User uploads** | Volume hoặc storage bên ngoài được backup, không seed từ image | Dữ liệu do người dùng tạo, không thuộc artifact build |
| **Cache tạm** | Tmpfs/cache riêng tùy nhu cầu | Không cần bảo toàn vĩnh viễn trong image/writable layer |
| **Migrations SQL** | Thường nằm trong image ở đường dẫn **không bị mount che**, được chạy có kiểm soát | Nếu đặt chung thư mục bị volume che, script mới có thể không xuất hiện |

### Tình huống web server: file index mẫu và volume

Một web server có `/usr/share/nginx/html/index.html` trong image. Khi gắn volume **rỗng** tại `/usr/share/nginx/html`, file mẫu có thể được sao chép vào volume. Sau đó:

- Người vận hành sửa `index.html` trong volume.
- Image mới có phiên bản website khác.
- Container mới dùng **cùng volume cũ**.
- Nội dung người dùng nhìn thấy vẫn là bản từ volume, không tự thay bằng bản website mới.

Điều này đúng cho nội dung muốn **chỉnh sửa và giữ lại**; nhưng với website phát hành tĩnh, đôi khi tốt hơn **không mount volume lên thư mục static asset**, để nội dung đi theo mỗi lần deploy image mới.

### Mẫu init từ template khi volume cần trống

Nếu muốn điều kiện khởi tạo rõ ràng và có khả năng migration về sau, có thể đặt **template bên ngoài thư mục sẽ được mount**:

```text
Image filesystem:
  /opt/defaults/config.yml    # template ổn định theo image
  /data/                      # sẽ được mount volume
```

Entrypoint (chỉ minh họa logic):

```sh
#!/bin/sh
set -eu

if [ ! -e /data/config.yml ]; then
    cp /opt/defaults/config.yml /data/config.yml
fi

exec /usr/local/bin/app
```

Đây là cách **ứng dụng chủ động khởi tạo file**, khác cơ chế Docker copy-up. Nó có lợi vì template vẫn nhìn thấy ở `/opt/defaults` khi `/data` bị che. Tuy nhiên, kiểm tra `[ ! -e ... ]` rồi copy **không an toàn nếu nhiều replica chạy đồng thời**, không xử lý migration schema, và có thể ghi đè dữ liệu trong các tình huống race đặc biệt. Với hệ thống thật, cần cơ chế init idempotent/atomic, quyền truy cập/locking và backup thích hợp.

**Không tự copy mọi file mới từ image vào volume cũ trong mỗi lần startup.** Hành vi đó có thể ghi đè nội dung người dùng hoặc khiến database hỏng nếu không có migration chính thức.

## 12. Quyền file, user không đặc quyền và mount chỉ đọc

Population có thể khiến người học hiểu lầm rằng “có file trong volume” đồng nghĩa “ứng dụng được ghi file”. Trên Linux, quyền truy cập còn phụ thuộc **UID/GID, mode, ownership, ACL, mount options và chính sách bảo mật**.

Ví dụ ứng dụng trong image chạy với:

```dockerfile
USER 10001:10001
```

Nếu volume hoặc thư mục được seed thuộc root và chỉ root có quyền ghi, ứng dụng có thể gặp:

```text
Permission denied
```

Cần kiểm tra:

```bash
# Với container LAB còn chạy:
docker exec ps005-second id
docker exec ps005-second ls -ld /srv/app/data
docker exec ps005-second ls -l /srv/app/data
```

Lab này dùng Alpine mặc định root, nên kết quả không chứng minh cấu hình production non-root sẽ hoạt động. Khi dùng user không đặc quyền, nên thiết kế ownership phù hợp ở image, volume provisioning hoặc init job được phép thực hiện. Không tùy tiện dùng `chmod 777` hay khởi chạy privileged để chữa lỗi.

### Read-only volume khác root filesystem chỉ đọc

```bash
# Volume được mount chỉ đọc:
docker run --rm \
  --mount type=volume,src=ps005-seed,dst=/srv/app/data,readonly \
  volume-seed-lab:v2 \
  sh -c 'cat /srv/app/data/seed.txt'
```

`readonly`/`ro` giới hạn ghi vào mount đó. Ngược lại, `docker run --read-only` áp dụng cho **root filesystem** của container nhưng **không mặc định biến mọi volume thành chỉ đọc**. Với volume cần chỉ đọc, khai báo chế độ mount riêng.

Lưu ý rằng một volume rỗng được mount read-only vào đường dẫn có dữ liệu mẫu có những chi tiết population và quyền phụ thuộc runtime/driver; khi triển khai, hãy chủ động khởi tạo dữ liệu trong môi trường được phép ghi trước, rồi gắn volume `readonly` cho consumer để tránh dựa vào hành vi ngầm.

## 13. Kiểm tra mount và dữ liệu khi ứng dụng báo “mất file”

Thay vì chạy lại container nhiều lần hoặc xóa volume ngay, hãy điều tra theo thứ tự:

1. **Xác định container và image ID:** `docker ps -a`, `docker inspect`, xem image đang chạy là bản nào.
2. **Xem cấu hình mount:** `docker inspect --format '{{json .Mounts}}' CONTAINER` để biết `Type`, `Name`, `Source`, `Destination`, `RW`.
3. **Xác định thư mục bị che:** so sánh `Destination` với đường dẫn file ứng dụng cần. Một mount ở thư mục cha có thể che cả các file con.
4. **Xem dữ liệu volume/bind hiện tại:** nếu container còn chạy, dùng `docker exec` với công cụ phù hợp; nếu đã dừng, cân nhắc helper container mount volume với quyền đọc.
5. **So sánh với nội dung image gốc:** tạo container khác từ đúng image, **không mount đường dẫn nghi vấn**.
6. **Kiểm tra quyền và user:** mount có file nhưng user không đọc/ghi được là một vấn đề khác với copy-up.
7. **Xem lịch sử deploy:** volume đã tồn tại trước khi image đổi, hay Compose đã tạo volume mới do thay project name?
8. **Chỉ sau khi có chứng cứ mới quyết định** migration, restore từ backup, chỉnh cấu hình mount hoặc tạo volume mới.

Các lệnh dùng để đọc:

```bash
docker context show
docker ps -a
docker inspect --format '{{.Image}} {{.State.Status}}' CONTAINER
docker inspect --format '{{json .Mounts}}' CONTAINER
docker volume ls
docker volume inspect VOLUME_NAME
```

Nếu ứng dụng đã dừng nhưng volume còn tồn tại, có thể dùng một container helper để **đọc dữ liệu mà không ghi**:

```bash
# Thay VOLUME_NAME bằng tên volume thật, khi được phép truy cập.
docker run --rm \
  --mount type=volume,src=VOLUME_NAME,dst=/data,readonly \
  alpine:3.23 sh -c 'ls -la /data'
```

**Cảnh báo quan trọng:** nếu bạn gõ **sai tên một volume chưa tồn tại**, Docker có thể **tạo volume mới rỗng** thay vì báo lỗi, gây kết luận sai rằng “dữ liệu đã mất”. Vì vậy trước khi dùng helper container, luôn xác minh tên qua `docker volume inspect VOLUME_NAME` và đảm bảo volume thực sự tồn tại.

### Vì sao `docker diff` không giải quyết được mọi trường hợp?

`docker diff CONTAINER` hiển thị thay đổi trong filesystem của container/writable layer, **không liệt kê nội dung được sửa trực tiếp trên named volume hoặc bind mount** như một danh sách đầy đủ. Nếu `docker diff` không có `/srv/app/data`, điều đó không chứng minh dữ liệu volume chưa thay đổi.

Đối chiếu chính xác cần xem `.Mounts` và dữ liệu ở **nguồn lưu trữ thật**.

## 14. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Gắn volume rỗng và thấy file trong image xuất hiện | Docker **copy-up mặc định** từ đường dẫn đích | Kiểm tra volume và dữ liệu seed; đây thường là hành vi dự kiến |
| Gắn volume đã có dữ liệu nhưng thiếu file từ image | Volume **che** thư mục đích, không hợp nhất file | Xem `docker inspect .Mounts`; đối chiếu container không mount |
| Image mới chứa cấu hình v2 nhưng container vẫn thấy v1 | Volume cũ giữ nội dung v1, che file mới | Dùng migration/config management; không tự xóa dữ liệu |
| Volume vừa tạo nhưng rỗng dù image có file | Đã bật `volume-nocopy` hoặc gắn vào đường dẫn không có file | Kiểm tra cấu hình mount/đích; dùng volume mới thử |
| Bind mount không thấy file mặc định | Bind mount **không copy-up** và che directory | Kiểm tra source host và kiểu mount |
| Chạy với `-v` rồi mất file image | Source host chưa có, Docker có thể tạo thư mục rỗng | Kiểm tra đường dẫn host; dùng `--mount type=bind` và tạo thư mục rõ |
| `docker volume inspect` cho đường dẫn lạ trên Windows | Docker Desktop quản lý volume bên trong VM | Dùng CLI/helper container để xem volume, không sửa file trực tiếp |
| Recreate Compose làm dữ liệu “mất” | Đổi project name, volume name hoặc dùng volume mới | `docker volume ls`, `docker compose config`, kiểm tra tên volume |
| `docker compose down -v` xóa dữ liệu lab | Tùy chọn `-v` xóa named/anonymous volumes được Compose quản lý | Khôi phục từ backup; tránh dùng `down -v` trên production |
| Có file trong volume nhưng app `Permission denied` | UID/GID/mode/ACL không phù hợp | Kiểm tra `id`, `ls -l`, thiết kế quyền nhất quán |
| Named volume không xóa được | Vẫn đang được container tham chiếu | Kiểm tra container sử dụng; không force/remove khi dữ liệu cần giữ |
| Volume trống sau khi tạo lại container | Container dùng anonymous volume mới thay vì volume có tên cũ | Chỉ định named volume ổn định và xem `.Mounts` |
| File có trong image nhưng `docker cp` từ container không thấy | Đường dẫn đang bị mount che | Tạo container khác từ image không gắn mount |
| Dữ liệu do app ghi không thấy trong `docker diff` | App ghi vào mount, không phải writable layer | Đọc mount metadata và nguồn dữ liệu thực |
| File bị cập nhật sau restart mà không qua copy-up | Entrypoint/app có logic init/migration riêng | Kiểm tra entrypoint, log, script và chính sách deploy |

## 15. Vòng đời dữ liệu và bảo vệ khi nâng cấp ứng dụng

Volume tồn tại độc lập với container giúp hỗ trợ nâng cấp, nhưng **tồn tại bền vững không đồng nghĩa có backup**. Một volume vẫn có thể mất dữ liệu khi bị xóa có chủ đích, ổ đĩa hỏng, node bị mất hoặc hệ thống lưu trữ gặp sự cố.

### Năm nguyên tắc triển khai

1. **Tách code/config immutable khỏi dữ liệu mutable.** Mã nguồn và asset phát hành thường thuộc image; database, upload và state nằm ở volume/storage thích hợp.
2. **Không đặt script migration cần cập nhật trong chính thư mục bị volume che.** Đặt binary/script trong image ở đường dẫn riêng và cho phép truy cập volume khi chạy.
3. **Sao lưu trước migration.** Không dùng copy-up hay việc recreate container làm phương án chuyển đổi schema.
4. **Ghim đúng volume khi deploy.** Docker Compose có thể thay tên volume theo project; Kubernetes PVC và nhiều driver có vòng đời/quy tắc riêng, không giả định giống named volume local.
5. **Hạn chế quyền truy cập dữ liệu.** Mount read-only cho consumer, tách trách nhiệm writer/reader, dùng user không đặc quyền và backup được kiểm tra khả năng restore.

### Ví dụ sao lưu named volume của lab

Đây là **ví dụ dành cho dữ liệu thử nghiệm**. Với database thực, cần quiesce ứng dụng hoặc dùng công cụ backup nhất quán của database; `tar` khi ứng dụng đang ghi không đảm bảo snapshot giao dịch nhất quán.

```bash
mkdir -p ./ps005-backups
BACKUP_DIR="$(pwd)/ps005-backups"

docker run --rm \
  --mount type=volume,src=ps005-seed,dst=/data,readonly \
  --mount "type=bind,src=$BACKUP_DIR,dst=/backup" \
  alpine:3.23 sh -c \
  'tar -C /data -czf /backup/ps005-seed.tar.gz .'

ls -lh ./ps005-backups/ps005-seed.tar.gz
```

Backup cần được giữ ở storage khác, có kiểm soát truy cập, mã hóa và retention phù hợp nếu chứa dữ liệu quan trọng. Một file backup được tạo thành công chưa chứng minh có thể restore; cần kiểm thử khôi phục trên môi trường cách ly.

### Dọn tài nguyên lab có kiểm soát

**Chỉ sau khi đã làm xong tất cả bài lab, sao lưu dữ liệu muốn giữ và xác nhận các tên sau thực sự do bạn tạo**, có thể dọn những container và named volume của bài thực hành:

```bash
# Các container cụ thể được tạo bằng những bài lab ở trên:
docker rm -f ps005-second ps005-obscured ps005-no-seed

# CẢNH BÁO: lệnh dưới XÓA DỮ LIỆU trong ba named volume của lab.
docker volume rm ps005-seed ps005-existing ps005-nocopy

# Chỉ xóa image nếu không còn container tham chiếu và không cần dùng:
docker image rm volume-seed-lab:v1 volume-seed-lab:v2
```

Container `ps005-first` đã được xóa ở Lab 2. Nếu có lệnh nào báo đối tượng không tồn tại, kiểm tra tên hiện có bằng `docker ps -a`/`docker volume ls` trước khi tiếp tục; **không thay bằng prune toàn hệ thống**. Thư mục `ps005-host-data` và `ps005-backups` nằm trên host, không bị `docker volume rm` xóa; chỉ dọn chúng riêng khi chắc chắn không cần file đã tạo.

## 16. Checklist trước khi mount lên thư mục có dữ liệu

- **Đường dẫn trong image có file sẵn không?** Xem image bằng container không gắn mount.
- **Nguồn là Docker volume hay bind mount?** Cơ chế copy-up chỉ áp dụng cho volume theo điều kiện.
- **Volume đang rỗng hay đã có dữ liệu?** Dùng inspect và helper đọc, không đoán từ tên.
- **Có bật `volume-nocopy`/`nocopy: true` không?** Nếu có, đừng kỳ vọng dữ liệu seed.
- **Mount sẽ che thư mục nào?** Một mount ở thư mục cha có thể che nhiều file con.
- **Dữ liệu cần sống qua deploy không?** Nếu có, quản lý named volume rõ ràng và backup.
- **Image mới có file mẫu/schema mới không?** Cần migration có kiểm soát, không dựa vào copy-up.
- **Application user có quyền trên volume không?** Xem UID/GID và mount flags.
- **Container/Compose đang dùng đúng tên volume không?** Kiểm tra project name, `.Mounts`, volume name.
- **Có ai đang sử dụng volume không?** Không xóa/prune nếu chưa xác nhận ảnh hưởng.
- **Có cách đối chiếu image gốc không?** Tạo container không mount từ đúng image digest khi cần.
- **Đã có bản backup khôi phục thử được chưa?** Đặc biệt trước khi đổi schema, di chuyển hoặc xóa volume.

## 17. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Image có `/data/default.txt`. Bạn tạo named volume rỗng rồi gắn vào `/data`, không dùng `volume-nocopy`. File có thể xuất hiện trong volume không? Vì sao?

**Câu 2.** Volume đã có `/data/my.txt`, image có `/data/default.txt`. Khi mount volume lên `/data`, container nhìn thấy những file nào? Docker có hợp nhất hai thư mục không?

**Câu 3.** Image v2 có `seed=v2` nhưng container mới gắn volume cũ vẫn đọc `seed=v1`. Có phải image v2 bị build sai không? Bạn kiểm tra thế nào?

**Câu 4.** `--mount type=volume,src=data,dst=/data,volume-nocopy` thay đổi điều gì? Nó có biến mount thành read-only không?

**Câu 5.** Sự khác nhau giữa gắn **volume rỗng** và gắn **bind mount rỗng** vào thư mục image có file là gì?

**Câu 6.** Vì sao `docker volume create data` không lập tức sao chép nội dung image vào volume?

**Câu 7.** Lệnh `docker run --rm` tác động thế nào tới anonymous volume và named volume khi container thoát?

**Câu 8.** Một Dockerfile có `VOLUME /data`. Điều đó có tự đặt một tên volume cố định cho mọi container không?

**Câu 9.** Compose đang giữ volume dù đã `docker compose down`. Vì sao `up` với image mới vẫn thấy dữ liệu cũ?

**Câu 10.** Dự án cần chạy SQL migration mới trong image, nhưng toàn bộ thư mục `/app` đang bị volume che. Nên thay đổi cách tổ chức path thế nào?

**Câu 11.** Khi ứng dụng báo `Permission denied` trên file đã seed, bạn cần kiểm tra những thông tin nào?

**Câu 12.** Vì sao không thể kết luận volume không đổi chỉ vì `docker diff` không có entry tương ứng?

**Câu 13.** Khi muốn xem file gốc trong image đang bị volume che, vì sao nên tạo một container khác không mount?

**Câu 14.** Một startup script kiểm tra file không có rồi tự copy template vào volume. Tại sao logic đó cần cơ chế đồng bộ nếu nhiều replica cùng chạy?

**Câu 15.** Nếu muốn thử nghiệm `nocopy` mà không rủi ro dữ liệu đang dùng, bạn sẽ thiết kế lab như thế nào?

### Gợi ý đáp án

1. **Có.** Docker volume rỗng khi gắn vào đường dẫn đã có dữ liệu được populate từ filesystem image theo mặc định.
2. Container thấy dữ liệu volume, ví dụ `my.txt`; file image bên dưới bị che, **không có merge tự động**.
3. Không nhất thiết. Kiểm tra image v2 bằng container **không mount**, rồi xem mount metadata và dữ liệu volume cũ.
4. Ngăn copy-up khi volume rỗng; **không tự bật read-only**.
5. Volume rỗng có thể nhận bản sao từ image; bind mount **không copy-up** và che nội dung image.
6. Tại thời điểm tạo volume, Docker chưa biết thư mục nào trong image sẽ được gắn và dữ liệu nào cần populate.
7. `--rm` có thể xóa anonymous volumes gắn với container; named volumes được cung cấp rõ vẫn tồn tại.
8. Không. `VOLUME` khai báo mount point, còn anonymous volume do Docker đặt tên; muốn ổn định dùng named volume có tên do người vận hành khai báo.
9. Named volume thường **không bị xóa bởi `down`**, nên khi container mới mount lại vẫn thấy dữ liệu cũ.
10. Đặt migration/script trong đường dẫn image **không nằm dưới mount**, chỉ mount thư mục dữ liệu mutable.
11. Xem UID/GID ứng dụng, owner/mode/ACL của file, `.Mounts`, cờ read-only và chính sách bảo mật.
12. `docker diff` theo dõi writable layer, không phải lịch sử thay đổi đầy đủ của volume.
13. Container mới không mount sẽ thấy layer image gốc; tháo mount trực tiếp trong container đang chạy không phải cách vận hành thông thường.
14. Hai replica có thể cùng thấy file chưa tồn tại rồi cùng ghi, gây race/ghi đè; cần init idempotent và locking/atomic operation.
15. Tạo **volume thử nghiệm mới**, kiểm tra nó rỗng, chạy hai container/image thử nghiệm với option khác nhau và **không đụng volume production**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): quy tắc mount lên dữ liệu có sẵn, **copy-up với volume rỗng**, `volume-nocopy`, vòng đời volume.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mount che thư mục image và khác biệt với volume.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): phân biệt writable layer, volume, bind mount và tmpfs.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): khai báo named volumes và vòng đời với Compose.
- [Docker Docs — Compose service volumes](https://docs.docker.com/reference/compose-file/services/): dạng dài `type: volume`, `source`, `target` và `volume.nocopy`.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): tạo volume độc lập với container.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): xác định driver, mountpoint và metadata.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): cú pháp `--mount`, `-v` và `--rm`.
- [Docker Docs — Dockerfile reference, VOLUME](https://docs.docker.com/reference/dockerfile/#volume): khai báo mount point trong image.

**Điểm cần nhớ:** Docker **có thể sao chép nội dung thư mục image vào một volume rỗng** khi tạo container, trừ khi dùng `volume-nocopy`. Nhưng **volume đã có dữ liệu** hoặc **bind mount** tại cùng đường dẫn sẽ **che nội dung image** chứ không hợp nhất với nó. Khi nâng cấp image, đừng kỳ vọng file mẫu mới tự ghi đè volume cũ; hãy quản lý dữ liệu, quyền truy cập, migration và backup như các phần riêng của vòng đời ứng dụng.
