# Cấu trúc image, layers và filesystem của container

## Cơ chế hợp nhất filesystem và nguyên lý copy-on-write

Container image thường được lưu dưới dạng nhiều filesystem layer bất biến. Khi khởi chạy container, container engine cần trình bày các layer đó như một cây thư mục thống nhất để ứng dụng nhìn thấy một root filesystem quen thuộc. Trên Linux, một cách triển khai phổ biến là OverlayFS: filesystem hợp nhất nhiều thư mục thành một mount point duy nhất, trong đó các layer chỉ đọc nằm bên dưới và một lớp ghi riêng nằm phía trên.

OverlayFS sử dụng nguyên lý **copy-on-write (CoW)**. Dữ liệu ở các layer nền được dùng chung và không bị sửa trực tiếp. Khi tiến trình ghi vào một file chỉ có ở layer nền, hệ thống sao chép file đó lên lớp ghi rồi áp dụng thay đổi trên bản sao. Khi tiến trình xóa một file nền, lớp ghi lưu dấu đánh dấu để file đó không còn xuất hiện trong cây hợp nhất. Nhờ vậy, image gốc vẫn bất biến, nhiều container có thể dùng chung layer nền, còn mỗi container có vùng thay đổi riêng.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image đóng gói ứng dụng, cách runtime tạo container và cách filesystem, lưu trữ, tài nguyên cùng bảo mật tham gia vòng đời triển khai. Hiểu cơ chế hợp nhất filesystem và CoW giúp giải thích vì sao container khởi chạy từ cùng image nhưng có thể có nội dung file khác nhau, vì sao thao tác ghi đầu tiên có thể tốn thời gian hơn, và vì sao dữ liệu quan trọng cần được đặt trên volume hoặc storage độc lập với writable layer của container.

### 1. Từ image layers tới một root filesystem

Một image được cấu thành từ các layer filesystem xếp chồng. Mỗi layer thường mô tả phần thay đổi so với trạng thái trước đó: thêm file, thay nội dung file hoặc xóa đường dẫn. Manifest của image tham chiếu tới các layer và image configuration chứa metadata như lệnh khởi chạy, biến môi trường mặc định, working directory và thông tin cấu hình khác.

Ví dụ một image ứng dụng có thể được tạo qua các bước:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache ca-certificates
WORKDIR /app
COPY service /app/service
COPY config/default.yml /app/config/default.yml
ENTRYPOINT ["/app/service"]
```

Quá trình build có thể tạo các layer tương ứng với filesystem nền, gói chứng thư, binary và file cấu hình. Lệnh `WORKDIR` hoặc `ENTRYPOINT` chủ yếu cập nhật metadata image; không phải mọi chỉ thị Dockerfile đều tạo một filesystem layer. Khi container chạy, runtime kết hợp các layer filesystem để tạo góc nhìn `/` thống nhất.

Điều cần phân biệt:

- **Image layer:** phần filesystem bất biến được lưu trong image và có thể dùng chung giữa nhiều image/container.
- **Image configuration:** metadata mô tả cách chạy image; không đồng nhất với một filesystem layer.
- **Writable layer của container:** vùng ghi riêng được thêm khi tạo container, giữ các thay đổi của container đó.
- **Merged filesystem:** góc nhìn hợp nhất mà tiến trình container truy cập thông qua root filesystem.

```mermaid
flowchart TB
    P[Tiến trình container] --> M[merged: cây filesystem nhìn thấy]
    M --> U[upperdir: writable layer]
    M --> L1[lowerdir: image layer mới hơn]
    L1 --> L2[lowerdir: image layer cũ hơn]
    L2 --> L3[lowerdir: layer nền]
```

Sơ đồ biểu diễn mô hình tổng quát của OverlayFS. Thứ tự ưu tiên của các layer được xác định khi mount; đường dẫn có bản ghi ở lớp trên sẽ che đường dẫn tương ứng ở lớp dưới. Tùy engine và storage backend, cách tổ chức vật lý có thể khác nhau, nhưng nguyên tắc hợp nhất vẫn là cung cấp một cây filesystem duy nhất từ nhiều nguồn.

### 2. OverlayFS: lowerdir, upperdir, workdir và merged

OverlayFS là một union filesystem trong Linux. Nó kết hợp một hoặc nhiều thư mục chỉ đọc gọi là *lower layers* với tối đa một thư mục ghi gọi là *upper layer*. Thư mục hợp nhất được gắn tại *merged mount point*.

| Thành phần | Vai trò | Đặc điểm |
|---|---|---|
| `lowerdir` | Chứa các lớp filesystem nền | Có thể có nhiều lower layer; thường chỉ đọc và được chia sẻ |
| `upperdir` | Lưu file mới, file đã copy-up, metadata và dấu xóa | Là lớp ghi của container; thay đổi được lưu tại đây |
| `workdir` | Không gian làm việc nội bộ OverlayFS | Phải nằm trên cùng filesystem với upperdir; không phải thư mục dữ liệu ứng dụng |
| `merged` | Điểm mount hợp nhất các lớp | Tiến trình truy cập cây filesystem thông qua đây |

Một ví dụ minh họa cấu trúc thư mục:

```text
/var/lib/container-storage/demo/
├── lower/
│   ├── layer-base/
│   └── layer-app/
├── upper/
├── work/
└── merged/
```

Đây chỉ là sơ đồ khái niệm. Storage driver có thể quản lý layer bằng các thư mục, liên kết và metadata riêng; người vận hành không nên sửa trực tiếp nội dung trong thư mục dữ liệu nội bộ của engine.

Lệnh mount OverlayFS trên Linux có dạng minh họa:

```bash
mount -t overlay overlay \
  -o lowerdir=/srv/overlay/lower-a:/srv/overlay/lower-b,\
upperdir=/srv/overlay/upper,\
workdir=/srv/overlay/work \
  /srv/overlay/merged
```

Trong ví dụ, lower layer được liệt kê theo thứ tự ưu tiên mà OverlayFS sử dụng; khi một đường dẫn tồn tại ở nhiều lower layer, bản ở lớp được ưu tiên cao hơn sẽ được nhìn thấy. `upperdir` và `workdir` phải nằm trên cùng filesystem để OverlayFS thực hiện các thao tác copy-up và cập nhật metadata. `workdir` cần dành riêng cho mount này và đáp ứng yêu cầu của kernel.

Sau khi mount, người dùng đọc `/srv/overlay/merged` như một cây filesystem duy nhất. Một file có thể được cung cấp từ upperdir hoặc từ lowerdir mà người dùng không cần biết nguồn vật lý của nó.

### 3. Cách OverlayFS chọn file khi nhiều layer có cùng đường dẫn

OverlayFS tra cứu một đường dẫn theo thứ tự ưu tiên của các lớp. Nếu file tồn tại ở upperdir, bản ở upperdir được dùng. Nếu không, OverlayFS tìm trong các lower layer theo thứ tự. Một file hoặc thư mục ở lớp trên có thể che khuất nội dung cùng đường dẫn ở lớp dưới.

Ví dụ:

```text
lowerdir:
  /etc/app/settings.yml   -> port: 8080
  /etc/app/defaults.yml   -> mode: standard

upperdir:
  /etc/app/settings.yml   -> port: 9090

merged:
  /etc/app/settings.yml   -> port: 9090
  /etc/app/defaults.yml   -> mode: standard
```

Ứng dụng đọc `/etc/app/settings.yml` sẽ nhận nội dung từ upperdir; `defaults.yml` vẫn được lấy từ lowerdir. Việc ghi đè một file không buộc toàn bộ cây filesystem nền phải được sao chép.

Đối với thư mục, OverlayFS có thể kết hợp nội dung từ nhiều lớp. Nếu một thư mục ở upperdir có cùng tên với thư mục lower, các mục con từ hai phía có thể cùng xuất hiện trong merged view, trừ khi có metadata đánh dấu thư mục opaque hoặc một quy tắc che khuất khác. Vì vậy, việc thêm một file vào `/etc/app` không nhất thiết che toàn bộ các file còn lại của thư mục nền.

### 4. Copy-on-write: điều gì xảy ra khi container ghi file?

CoW trì hoãn việc sao chép cho đến khi có thao tác ghi. Khi file chỉ tồn tại ở lowerdir và tiến trình cần sửa file đó, OverlayFS thực hiện *copy-up*: tạo bản sao ở upperdir, giữ nội dung và metadata cần thiết theo ngữ nghĩa filesystem, sau đó thao tác ghi tiếp tục trên bản ở lớp trên.

Quy trình khái quát:

1. Ứng dụng mở file ở merged view để đọc. Nếu file chỉ có trong lowerdir, kernel đọc trực tiếp từ lower layer.
2. Ứng dụng mở file để ghi hoặc thực hiện thao tác cần thay đổi nội dung.
3. OverlayFS kiểm tra file đã có ở upperdir chưa.
4. Nếu chưa, OverlayFS copy-up file từ lowerdir lên upperdir và xử lý metadata cần thiết.
5. Thay đổi được ghi vào bản upperdir; lower layer vẫn giữ nguyên.
6. Những lần đọc/ghi tiếp theo nhìn thấy bản ở upperdir theo quy tắc ưu tiên.

```mermaid
flowchart TD
    A[Ứng dụng ghi file] --> B{File đã có ở upperdir?}
    B -->|Có| C[Ghi trực tiếp vào upperdir]
    B -->|Chưa| D[Copy-up từ lowerdir]
    D --> E[Tạo bản file ở upperdir]
    E --> C
    C --> F[Merged view hiển thị bản mới]
    F --> G[Lower layer không đổi]
```

Copy-up có thể sao chép toàn bộ nội dung file trước khi sửa, vì vậy một thay đổi nhỏ ở file lớn có thể gây I/O và dung lượng ghi đáng kể ở lần đầu. Sau khi file đã có trong upperdir, các lần cập nhật tiếp theo thường thao tác trên bản đó và không cần copy-up lại từ lowerdir.

Không phải mọi thao tác ghi đều tạo ra bản sao file theo cùng một cách. OverlayFS có thể thực hiện copy-up metadata, copy-up directory hoặc các tối ưu phụ thuộc kernel, mount options và tính năng filesystem. Cần hiểu CoW là nguyên lý chung; chi tiết chi phí phụ thuộc loại thao tác và cấu hình thực tế.

### 5. Xóa file và whiteout

Một lower layer là bất biến, nên OverlayFS không thể xóa trực tiếp file khỏi layer đó. Khi tiến trình xóa một file chỉ tồn tại ở lowerdir, OverlayFS tạo một đối tượng đặc biệt trong upperdir để che file đó khỏi merged view. Đối tượng này được gọi là *whiteout*.

Whiteout không phải file dữ liệu bình thường. Trên OverlayFS, nó có thể được biểu diễn bằng device node có major/minor bằng 0/0 hoặc một file rỗng với extended attribute phù hợp, tùy định dạng và cách lưu trữ. Khi hợp nhất, OverlayFS nhận diện whiteout và không hiển thị đường dẫn tương ứng từ lower layer.

Ví dụ khái niệm:

```text
lowerdir:
  /usr/share/app/banner.txt
  /usr/share/app/readme.txt

upperdir:
  /usr/share/app/.wh.banner.txt   # whiteout minh họa

merged:
  /usr/share/app/readme.txt
```

Tên `.wh.banner.txt` chỉ minh họa quy ước whiteout thường gặp trong định dạng layer của image; OverlayFS nội bộ có thể biểu diễn whiteout bằng metadata khác. Không tạo hoặc xóa thủ công các đối tượng whiteout trong thư mục storage của engine.

Khi một thư mục lower cần bị che toàn bộ nội dung, OverlayFS có thể sử dụng thuộc tính *opaque directory*. Thư mục opaque ở upperdir ngăn nội dung cùng đường dẫn từ lowerdir được hợp nhất vào thư mục đó. Cơ chế này quan trọng khi image layer biểu diễn việc thay thế hoặc xóa cây thư mục.

### 6. Copy-on-write trong quá trình build image

Dockerfile thường tạo image bằng cách thêm các filesystem layer. Mỗi layer lưu thay đổi so với trạng thái trước đó. Khi một lệnh ở layer sau xóa file đã được tạo trong layer trước, dung lượng của file ở layer cũ vẫn nằm trong image; layer mới chỉ lưu dấu xóa. Vì vậy, xóa file trong một lệnh `RUN` riêng sau khi file đã được thêm vào layer trước có thể không làm image nhỏ đi như mong đợi.

Ví dụ chưa tối ưu:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache build-base
COPY . /src
RUN make -C /src
RUN rm -rf /src /var/cache/apk/*
```

Nếu `/src` và dữ liệu build được tạo trong layer trước, lệnh `rm` ở layer sau chỉ che/xóa chúng trong merged view của image cuối; byte trong layer cũ vẫn có thể còn trong các blob đã phân phối.

Có thể gộp thao tác tạo và dọn dữ liệu tạm phát sinh trong cùng một `RUN`, chẳng hạn cache tải gói và file tạm được tạo trong lệnh đó. Việc xóa một thư mục đã được `COPY` ở layer trước vẫn chỉ tạo dấu che/xóa; dữ liệu nguồn vẫn nằm trong layer cũ.

```dockerfile
FROM alpine:3.20
COPY . /src
RUN apk add --no-cache --virtual .build-deps build-base \
    && make -C /src \
    && install -D /src/bin/service /usr/local/bin/service \
    && apk del .build-deps \
    && rm -rf /tmp/* /var/cache/apk/*
```

Trong dự án thực tế, build nhiều giai đoạn (multi-stage build) thường giúp tách toolchain và artifact trung gian khỏi image runtime:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/service /usr/local/bin/service
USER 10001
ENTRYPOINT ["/usr/local/bin/service"]
```

Ở đây, image cuối chỉ nhận binary cần chạy từ build stage. Toolchain, source và file trung gian không được đưa vào filesystem runtime trừ khi được sao chép rõ ràng. Điều này giảm kích thước image, bề mặt tấn công và lượng dữ liệu phải phân phối.

### 7. Writable layer của container có vòng đời như thế nào?

Khi tạo container từ image, engine thường tạo một writable layer riêng cho container. Các thay đổi đối với merged filesystem được ghi vào lớp này nếu đường dẫn không nằm trên một mount độc lập. Khi container dừng, writable layer vẫn tồn tại cùng container metadata để container có thể được khởi động lại. Khi container bị xóa, writable layer thường bị xóa theo.

| Thao tác | Image layers | Writable layer |
|---|---|---|
| Tạo container | Được dùng làm các lớp nền chỉ đọc | Được tạo riêng cho container |
| Ghi file trong rootfs | Không thay đổi | Copy-up hoặc tạo file mới tại đây |
| Xóa file nền | Không thay đổi | Lưu whiteout/metadata che file nền |
| Dừng container | Không thay đổi | Thường vẫn còn cùng container |
| Khởi động lại cùng container | Được dùng lại | Thay đổi trước đó vẫn có thể còn |
| Xóa container | Image vẫn tồn tại nếu còn được tham chiếu | Writable layer thường bị loại bỏ |
| Tạo container mới từ cùng image | Dùng chung image layers | Tạo writable layer mới, độc lập |

Vì writable layer gắn với vòng đời container, nó không phải nơi lưu dữ liệu lâu dài. Nếu container bị xóa và tạo lại, dữ liệu chỉ có trong writable layer sẽ mất. Dữ liệu cần tồn tại qua lần triển khai nên được lưu trong volume, bind mount hoặc dịch vụ lưu trữ ngoài container.

### 8. Volume và bind mount nằm ngoài writable layer

Khi một volume hoặc bind mount được gắn vào một đường dẫn trong container, nội dung tại đường dẫn đó đến từ mount riêng thay vì writable layer của container. Các thao tác ghi vào mount được chuyển tới storage nguồn. Điều này cho phép dữ liệu tồn tại qua việc xóa và tạo lại container, tùy vòng đời của volume hoặc thư mục host.

Ví dụ:

```bash
# Tạo volume do Docker quản lý
docker volume create app-data

# Gắn volume vào thư mục dữ liệu của ứng dụng
docker run -d --name app \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  my-app:1.0

# Xem volume
docker volume inspect app-data
```

Bind mount có thể dùng khi cần chia sẻ một thư mục cụ thể từ host:

```bash
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  my-app:1.0
```

Volume và bind mount không thực hiện copy-up theo cơ chế writable layer của rootfs tại đường dẫn mount. Chúng có cơ chế lưu trữ riêng. Tuy vậy, vẫn cần quản lý quyền sở hữu, quyền ghi, backup, consistency và bảo mật dữ liệu nguồn. Một mount ghi được có thể làm thay đổi dữ liệu trên host hoặc volume ngay lập tức.

### 9. Ảnh hưởng của CoW tới hiệu năng và dung lượng

CoW giúp tiết kiệm dung lượng khi nhiều container dùng chung các layer bất biến. Một image layer được lưu một lần và có thể được nhiều container tham chiếu. Container chỉ cần writable layer nhỏ cho các thay đổi của riêng nó.

Tuy nhiên, CoW cũng tạo chi phí:

- **Copy-up lần đầu:** ghi vào file lớn nằm ở lower layer có thể cần sao chép file lên upper layer trước khi cập nhật.
- **Metadata và tra cứu:** nhiều layer có thể làm tăng công việc tra cứu đường dẫn, metadata và quản lý whiteout.
- **Dung lượng ghi:** dữ liệu thay đổi ở upperdir chiếm thêm dung lượng; xóa file lower không nhất thiết giải phóng blob của image.
- **I/O và độ trễ:** workload ghi nhiều file nhỏ, sửa file lớn thường xuyên hoặc cần latency thấp có thể không phù hợp với writable layer union filesystem.
- **Giới hạn filesystem:** hiệu năng và tính năng phụ thuộc kernel, filesystem nền, storage driver, cấu hình mount và workload.

Các workload database hoặc xử lý file có trạng thái thường nên dùng volume hoặc storage được thiết kế cho ghi dữ liệu. Writable layer phù hợp hơn cho thay đổi tạm thời, file runtime nhỏ hoặc những trường hợp không cần giữ dữ liệu sau khi container bị xóa.

### 10. Các cách triển khai CoW khác nhau

OverlayFS là một triển khai union filesystem phổ biến trên Linux, nhưng không phải cơ chế lưu trữ duy nhất. Container engine và runtime có thể dùng các storage backend khác nhau:

| Công nghệ/backend | Cách tổ chức tổng quát | Đặc điểm cần hiểu |
|---|---|---|
| OverlayFS | Hợp nhất lower directories với upper directory | Copy-up file/metadata, whiteout và merged mount |
| Btrfs | Subvolume và snapshot dùng chung các extent theo CoW | Snapshot nhanh, chia sẻ block; cần quản lý dung lượng và fragmentation |
| ZFS | Dataset, snapshot và block-level CoW | Có checksum và snapshot; cấu hình pool, record size và memory ảnh hưởng vận hành |
| Device Mapper thin provisioning | Thin pool và snapshot block device | CoW ở mức block; cần giám sát dung lượng data/metadata của thin pool |
| `fuse-overlayfs` | Triển khai OverlayFS tương thích qua FUSE | Hữu ích trong một số môi trường rootless hoặc kernel không hỗ trợ tính năng cần thiết; hiệu năng và khả năng tương thích khác kernel OverlayFS |

Tên storage driver, khả năng hỗ trợ và trạng thái khuyến nghị thay đổi theo phiên bản engine, kernel và hệ điều hành. Không nên giả định mọi container đều dùng OverlayFS hoặc mọi CoW đều sao chép ở cấp file. Một số backend thực hiện CoW ở cấp block hoặc extent; cách đo dung lượng và chi phí ghi sẽ khác nhau.

### 11. Quan sát filesystem hợp nhất trong môi trường Docker

Một số lệnh hữu ích để kiểm tra storage backend và thay đổi của container:

```bash
# Xem storage driver và thông tin filesystem của daemon
docker info

# Xem thông tin cấu hình storage của container
docker inspect app

# Xem các đường dẫn thay đổi so với image nền
docker diff app

# Xem dung lượng image, container và volume
docker system df -v
```

`docker diff` thường hiển thị các mục được thêm (`A`), thay đổi (`C`) hoặc xóa (`D`) trong filesystem của container so với image nền. Lệnh này hữu ích để nhận diện file log, cache hoặc file tạm đang tích tụ trong writable layer. Nó không phải công cụ đo chính xác số byte đã copy-up và không hiển thị toàn bộ nội dung của volume/bind mount như thay đổi trong writable layer.

Trên host Linux, có thể xem mount liên quan tới OverlayFS:

```bash
# Tìm các mount overlay
findmnt -t overlay

# Xem mount table của tiến trình hiện tại
grep ' - overlay ' /proc/self/mountinfo
```

Các đường dẫn nội bộ của storage driver có thể thay đổi theo phiên bản và cấu hình. Tránh sửa trực tiếp `upperdir`, `lowerdir`, `workdir` hoặc dữ liệu quản lý của daemon khi daemon đang hoạt động. Hãy dùng API và công cụ quản trị chính thức để thao tác image, container và volume.

### 12. Thực hành: quan sát writable layer và volume

Thí nghiệm sau minh họa sự khác nhau giữa dữ liệu ghi vào writable layer và dữ liệu ghi vào volume:

```bash
# Tạo volume thử nghiệm
docker volume create cow-lab-data

# Chạy container có một thư mục ghi thuộc writable layer và một volume
docker run -d --name cow-lab \
  --mount type=volume,src=cow-lab-data,dst=/data \
  alpine sh -c 'echo layer-file > /layer-file; echo volume-file > /data/volume-file; sleep 300'

# Kiểm tra thay đổi trong writable layer
docker diff cow-lab

# Xóa container
docker rm -f cow-lab

# Tạo container mới gắn lại volume
docker run --rm \
  --mount type=volume,src=cow-lab-data,dst=/data \
  alpine sh -c 'test ! -e /layer-file && cat /data/volume-file'

# Dọn volume sau khi hoàn thành thí nghiệm
docker volume rm cow-lab-data
```

Sau khi xóa container đầu tiên, `/layer-file` thuộc writable layer không còn vì layer đó đi cùng container đã xóa. File `/data/volume-file` vẫn còn trong volume và được đọc bởi container mới. Lệnh xóa volume cuối cùng chỉ dùng cho volume thử nghiệm không chứa dữ liệu cần giữ.

### 13. Nguyên tắc thiết kế image và lưu trữ

- Giữ image layers bất biến và tái sử dụng; chọn image nền phù hợp và tránh đưa dữ liệu runtime thay đổi thường xuyên vào image.
- Gộp các thao tác tạo file tạm và dọn file trong cùng layer khi phù hợp; dùng multi-stage build để loại toolchain và artifact trung gian khỏi image cuối.
- Không ghi dữ liệu cần tồn tại lâu dài vào writable layer của container.
- Dùng volume hoặc bind mount cho dữ liệu cần giữ; chọn quyền đọc/ghi và chính sách backup phù hợp.
- Theo dõi dung lượng writable layer, image cache, volume và storage backend; dọn tài nguyên bằng công cụ quản trị thay vì sửa thư mục nội bộ.
- Kiểm thử workload ghi nhiều dữ liệu để đánh giá chi phí copy-up, I/O và độ trễ trên storage driver thực tế.
- Phân biệt OverlayFS file-level copy-up với CoW ở cấp block/extent của các backend khác.

Cơ chế hợp nhất filesystem cho phép nhiều image layer được trình bày thành một cây thư mục duy nhất. Copy-on-write giữ các layer nền bất biến và lưu thay đổi trong lớp ghi riêng, nhờ đó giảm trùng lặp dữ liệu và hỗ trợ tạo container nhanh. Khi hiểu cách upper/lower layer, whiteout, copy-up và volume phối hợp, người vận hành có thể thiết kế image gọn hơn, dự đoán chi phí I/O và chọn đúng nơi lưu dữ liệu theo vòng đời của ứng dụng.
