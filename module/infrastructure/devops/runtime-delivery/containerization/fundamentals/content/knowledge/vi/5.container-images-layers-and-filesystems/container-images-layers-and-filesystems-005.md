# Layer chỉ đọc và writable layer riêng của từng container

Trong chương **Cấu trúc image, layers và filesystem của container**, bài học này giải thích cách filesystem của image được ghép với một lớp ghi riêng khi tạo container. Image thường gồm nhiều layer chỉ đọc có thể dùng chung; mỗi container được tạo từ image có một writable layer riêng để lưu các thay đổi trong vòng đời của nó. Cơ chế này giúp tạo container nhanh, tiết kiệm dung lượng và giữ image gốc bất biến, nhưng cũng ảnh hưởng trực tiếp đến hiệu năng ghi và cách lưu dữ liệu lâu dài.

Đây là kiến thức nền tảng của module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`: người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành build, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Nắm được ranh giới giữa image layer, writable layer và volume giúp tránh mất dữ liệu khi thay thế container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt các layer chỉ đọc của image với writable layer của container.
- Giải thích cách cơ chế copy-on-write tạo thay đổi riêng cho từng container.
- Mô tả vai trò của OverlayFS và các khái niệm lowerdir, upperdir, workdir, merged view.
- Nhận biết hành vi copy-up, whiteout và ảnh hưởng của chúng đến dung lượng lưu trữ.
- Quan sát thay đổi filesystem bằng các lệnh Docker.
- Lựa chọn writable layer, named volume, bind mount hoặc tmpfs theo vòng đời dữ liệu.
- Giải thích vì sao writable layer phù hợp với thay đổi tạm thời nhưng không phải nơi lưu dữ liệu ứng dụng lâu dài.

## 1. Image được tạo từ các layer chỉ đọc

Container image là mẫu filesystem cùng metadata cần thiết để khởi chạy ứng dụng. Image thường được biểu diễn thành một chuỗi layer. Mỗi layer chứa một tập thay đổi filesystem so với trạng thái trước đó, chẳng hạn thêm file, thư mục hoặc metadata.

Ví dụ một image ứng dụng có thể gồm:

```text
Image: orders-api:1.0
┌────────────────────────────────────┐
│ Layer 4: ứng dụng và cấu hình      │  read-only
├────────────────────────────────────┤
│ Layer 3: thư viện ứng dụng         │  read-only
├────────────────────────────────────┤
│ Layer 2: runtime và package        │  read-only
├────────────────────────────────────┤
│ Layer 1: filesystem nền            │  read-only
└────────────────────────────────────┘
```

Khi build image, các bước build tạo ra filesystem state và metadata. Các layer đã phát hành trong image được runtime xem như nội dung bất biến. Khi tải image, engine hoặc snapshotter lưu các layer theo digest và có thể tái sử dụng layer đã có nếu nội dung trùng khớp.

Nhiều image có thể dùng chung layer nền. Ví dụ hai image được xây từ cùng một base image có thể tham chiếu cùng các layer của base. Nhờ vậy registry và máy host không cần lưu nhiều bản sao của cùng nội dung layer khi cơ chế lưu trữ hỗ trợ chia sẻ.

Các layer image không phải những ổ đĩa vật lý độc lập. Chúng là các thay đổi filesystem được lưu trữ và ghép lại theo thứ tự. Container runtime sử dụng storage driver hoặc snapshotter để trình bày một root filesystem thống nhất cho tiến trình.

## 2. Khi tạo container, runtime thêm một writable layer

Khi tạo container từ image, engine giữ nguyên các layer image chỉ đọc và thêm một writable layer dành riêng cho container đó. Ứng dụng nhìn thấy một cây thư mục hợp nhất, trong đó dữ liệu từ image xuất hiện như filesystem bình thường.

```text
Container A                         Container B
┌─────────────────────────┐         ┌─────────────────────────┐
│ Writable layer A        │         │ Writable layer B        │
│ thay đổi riêng của A    │         │ thay đổi riêng của B    │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 4 (RO)      │◄───────►│ Image layer 4 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 3 (RO)      │◄───────►│ Image layer 3 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 2 (RO)      │◄───────►│ Image layer 2 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 1 (RO)      │◄───────►│ Image layer 1 (RO)      │
└─────────────────────────┘         └─────────────────────────┘
```

Hai container A và B có thể chia sẻ các layer chỉ đọc của cùng image. Writable layer A và writable layer B độc lập. Nếu container A sửa một file vốn nằm trong image, thay đổi đó được lưu trong lớp ghi của A; container B vẫn nhìn thấy nội dung ban đầu từ image cho đến khi chính B thay đổi file đó.

Điểm quan trọng là writable layer thuộc về từng container, không thuộc về image và cũng không phải một lớp ghi dùng chung cho mọi container. Tạo container mới từ cùng image sẽ tạo một writable layer mới, ban đầu gần như rỗng.

## 3. Copy-on-write hoạt động như thế nào?

Nhiều storage driver sử dụng cơ chế copy-on-write (CoW). Khi tiến trình chỉ đọc file nằm trong layer chỉ đọc, runtime có thể đọc trực tiếp từ layer đó. Khi tiến trình cần sửa file, storage driver tạo bản sao có thể ghi trong writable layer rồi áp dụng thay đổi trên bản sao. Nội dung của image gốc không bị sửa.

Với OverlayFS, thao tác này thường được gọi là **copy-up**:

1. Ứng dụng mở một file nằm trong lower layer để đọc. Nội dung được đọc từ lower layer.
2. Ứng dụng yêu cầu ghi hoặc thay đổi file.
3. OverlayFS copy file từ lower layer lên upper layer nếu file chưa có ở upper.
4. Thay đổi được ghi vào bản ở upper layer.
5. Các lần truy cập sau nhìn thấy phiên bản ở upper layer thông qua merged view.

Ví dụ, image có file `/etc/app.conf` với nội dung mặc định. Container A sửa file này. Runtime tạo bản copy-up trong writable layer A và ghi cấu hình mới. Container B không bị ảnh hưởng vì writable layer của B độc lập.

```text
Trước khi sửa
Merged view: /etc/app.conf ─────► lower layer (RO)

Sau khi container A sửa file
Merged view của A: /etc/app.conf ─► upper layer A (RW)
Merged view của B: /etc/app.conf ─► lower layer (RO)
```

Copy-on-write tránh sao chép toàn bộ image khi tạo container. Tuy nhiên, lần ghi đầu tiên vào một file lớn có thể cần copy file lên writable layer, gây thêm I/O và dung lượng. Hiệu năng thực tế phụ thuộc storage driver, kích thước file, kiểu workload và thiết bị lưu trữ.

## 4. OverlayFS: lower, upper, work và merged

OverlayFS là một union filesystem thường được dùng để ghép các thư mục thành một góc nhìn filesystem duy nhất. Trong mô hình container, các thuật ngữ thường gặp là:

- **lowerdir:** một hoặc nhiều thư mục chứa các layer chỉ đọc của image.
- **upperdir:** thư mục chứa thay đổi có thể ghi của container.
- **workdir:** thư mục làm việc nội bộ OverlayFS dùng trong quá trình thao tác filesystem; cần nằm trên cùng filesystem với upperdir theo yêu cầu OverlayFS.
- **merged:** điểm mount cung cấp góc nhìn filesystem đã hợp nhất cho container.

```mermaid
flowchart TD
    A[Lower layers: image RO] --> M[Merged filesystem view]
    B[Upper layer: container RW] --> M
    W[Work directory: OverlayFS metadata] -. phuc vu thao tac .-> B
    M --> P[Container process reads and writes]
```

Khi đường dẫn tồn tại ở upperdir, phiên bản đó thường được ưu tiên trong merged view. Nếu không có ở upperdir, OverlayFS tìm trong các lowerdir theo thứ tự. Runtime có thể xếp nhiều lower layer theo thứ tự để tái tạo filesystem image.

Chi tiết triển khai của Docker phụ thuộc storage driver và phiên bản. Trên Linux, `overlay2` là một storage driver OverlayFS được dùng rộng rãi trong các cài đặt Docker cũ và hiện hành tùy cấu hình. Những phiên bản hoặc nền tảng khác có thể dùng snapshotter hay storage backend khác. Không nên giả định mọi engine đều có cấu trúc thư mục vật lý giống nhau.

## 5. Xóa file trong layer chỉ đọc: whiteout

Giả sử image có file `/etc/legacy.conf`, nhưng ứng dụng trong container muốn xóa file đó. Layer chỉ đọc không thể bị sửa trực tiếp. Storage driver cần biểu diễn việc xóa trong upper layer.

OverlayFS sử dụng **whiteout** để che file ở lower layer. Whiteout là một marker đặc biệt cho biết đường dẫn tương ứng không nên xuất hiện trong merged view. Nó không xóa byte của file gốc khỏi layer image.

```text
Lower layer (RO)                 Upper layer (RW)
/etc/legacy.conf                 whiteout: /etc/legacy.conf

Merged view
/etc/legacy.conf                 không xuất hiện
```

Nếu thư mục hoặc cây thư mục bị xóa, storage driver có thể dùng marker whiteout hoặc opaque directory để che nội dung lower tương ứng. Cách biểu diễn cụ thể phụ thuộc filesystem và định dạng layer.

Điều này giải thích vì sao xóa file trong container không làm image nhỏ đi. Dữ liệu vẫn còn trong layer chỉ đọc; writable layer chỉ lưu thông tin che khuất hoặc thay đổi cần thiết. Muốn loại bỏ dữ liệu khỏi image, cần sửa quy trình build và tạo image mới không chứa file đó trong các layer được phát hành.

## 6. Writable layer riêng bảo đảm thay đổi không lan sang container khác

Giả sử cùng một image `nginx:alpine` được dùng để tạo hai container. Container A ghi file `/tmp/marker`, còn container B không thực hiện thay đổi. Do mỗi container có writable layer riêng, file do A tạo không tự xuất hiện trong B.

Ví dụ:

```bash
# Tạo container A và ghi file vào writable layer A
docker run -d --name layer-a nginx:alpine \
  sh -c 'echo from-a > /tmp/marker; nginx -g "daemon off;"'

# Tạo container B từ cùng image
docker run -d --name layer-b nginx:alpine \
  sh -c 'nginx -g "daemon off;"'

# File chỉ tồn tại trong writable layer A
docker exec layer-a cat /tmp/marker
docker exec layer-b cat /tmp/marker
```

Trong ví dụ, lệnh đọc file ở B sẽ báo không tìm thấy file. Image nền được chia sẻ, nhưng thay đổi filesystem được lưu riêng theo container.

Có thể quan sát các thay đổi filesystem mà Docker ghi nhận trong writable layer:

```bash
docker diff layer-a
docker diff layer-b
```

`docker diff` thường hiển thị trạng thái thêm (A), thay đổi (C) hoặc xóa (D) đối với filesystem của container. Nội dung trong volume hoặc bind mount không được xem như thay đổi của writable layer theo cách tương tự.

Khi kết thúc container:

- `docker stop` chỉ dừng tiến trình; writable layer vẫn được giữ cùng container đã dừng.
- `docker start` khởi động lại chính container đó và giữ các thay đổi trong writable layer.
- `docker rm` xóa container và writable layer của nó; dữ liệu chỉ nằm trong lớp này sẽ mất.
- Tạo container mới từ cùng image sẽ có writable layer mới, không tự kế thừa các thay đổi của container cũ.

Đây là lý do không nên lưu dữ liệu nghiệp vụ cần tồn tại lâu dài chỉ trong writable layer.

## 7. Writable layer và volume/bind mount khác nhau thế nào?

Writable layer phù hợp với thay đổi tạm thời gắn với vòng đời container. Với dữ liệu cần tồn tại qua lần xóa và tạo lại container, nên dùng volume hoặc bind mount.

| Cách lưu trữ | Vị trí dữ liệu | Vòng đời điển hình | Trường hợp phù hợp |
|---|---|---|---|
| Image layer | Trong image, chỉ đọc khi chạy | Tồn tại theo image | Binary, thư viện, file mặc định |
| Writable layer | Lớp ghi riêng của container | Tồn tại khi container còn được giữ; mất khi xóa container | File tạm, cache nhỏ, thay đổi runtime không cần giữ |
| Named volume | Storage do engine quản lý | Độc lập vòng đời container | Database, upload, dữ liệu ứng dụng cần giữ |
| Bind mount | Đường dẫn trên host | Theo vòng đời dữ liệu trên host | Mã nguồn khi phát triển, thư mục host được chia sẻ có chủ đích |
| tmpfs mount | Bộ nhớ của host/kernel | Thường mất khi container dừng hoặc bị xóa | File tạm nhạy cảm hoặc dữ liệu tạm cần tránh ghi xuống đĩa |

Ví dụ dùng named volume cho dữ liệu PostgreSQL:

```bash
docker volume create pg-data

docker run -d --name db \
  -e POSTGRES_PASSWORD=change-me \
  -v pg-data:/var/lib/postgresql/data \
  postgres:16
```

Dữ liệu database được ghi vào volume `pg-data`, tách khỏi writable layer của container. Nếu container `db` bị xóa rồi tạo lại với cùng volume, dữ liệu trong volume vẫn có thể được gắn lại, miễn là volume không bị xóa và storage còn nguyên.

Ví dụ bind mount thư mục phát triển:

```bash
docker run --rm -it \
  --mount type=bind,source="$PWD",target=/workspace \
  -w /workspace \
  node:22-alpine sh
```

Bind mount chia sẻ một đường dẫn trên host với container. Quyền truy cập và nội dung phụ thuộc filesystem host. Khi daemon chạy từ xa, đường dẫn nguồn thường được diễn giải trên host của daemon; cần xác minh endpoint và đường dẫn trước khi dùng.

## 8. Writable layer có chi phí hiệu năng và dung lượng

Copy-on-write tiết kiệm thao tác tạo container vì không phải sao chép toàn bộ image, nhưng lớp ghi có một số đặc điểm cần hiểu:

- **Copy-up:** lần ghi đầu tiên vào file ở lower layer có thể cần sao chép file lên upper layer. Với file lớn, chi phí I/O có thể đáng kể.
- **Nhiều file nhỏ:** tạo hoặc thay đổi rất nhiều file có thể làm tăng metadata và số thao tác filesystem.
- **Dung lượng tăng dần:** log, cache, file tạm và dữ liệu ứng dụng có thể khiến writable layer lớn theo thời gian.
- **Khó quản lý dữ liệu:** writable layer gắn với container cụ thể, nên thay container có thể làm mất dữ liệu nếu không chuyển sang volume.
- **Khả năng backup:** dữ liệu trong writable layer không có vòng đời và quy trình backup độc lập như volume được quản lý riêng.

Với database, message broker hoặc workload ghi nhiều, nên đặt thư mục dữ liệu trên volume hoặc storage chuyên dụng. Không nên coi việc dùng writable layer là cách thay thế thiết kế persistent storage.

## 9. Quan sát kích thước và trạng thái writable layer

Docker cung cấp một số lệnh giúp kiểm tra thay đổi và dung lượng container:

```bash
# Hiển thị container cùng thông tin kích thước
docker ps -s

# Xem chi tiết dung lượng writable layer và root filesystem
docker inspect --size \
  --format '{{.Name}} writable={{.SizeRw}} rootfs={{.SizeRootFs}}' \
  layer-a

# Xem thay đổi filesystem
docker diff layer-a

# Tổng quan dung lượng image, container, volume và cache build
docker system df -v
```

`SizeRw` biểu thị dung lượng thay đổi ở writable layer theo cách Docker báo cáo; `SizeRootFs` là kích thước root filesystem của container theo cách tính của engine. Kết quả có thể thay đổi theo storage driver, snapshotter và phiên bản. Dung lượng dùng chung giữa các image layer cũng khiến tổng kích thước không đơn giản bằng phép cộng mọi giá trị hiển thị.

Không nên xóa thủ công thư mục storage driver để giảm dung lượng. Hãy dùng lệnh quản lý Docker, xác định container/image/volume nào đang chiếm chỗ và xóa tài nguyên theo vòng đời đã được xác nhận.

## 10. Tạo image mới từ thay đổi: vì sao nên sửa Dockerfile?

Một container có thể được commit thành image mới bằng `docker commit`, tạo một image layer chứa các thay đổi trong writable layer. Tuy nhiên, đây thường không phải cách tốt để quản lý image ứng dụng trong quy trình phát triển lâu dài.

Ví dụ:

```bash
docker commit layer-a debug-image:manual
```

Lệnh này tạo image từ trạng thái container theo cơ chế commit của Docker. Dữ liệu trong volume không được đóng gói theo cách này. Việc commit cũng không thay thế quy trình build có thể tái lập, review và kiểm tra.

Trong quy trình chuẩn, nên sửa Dockerfile/Containerfile rồi build lại image:

```dockerfile
FROM nginx:alpine
COPY ./site/ /usr/share/nginx/html/
COPY ./nginx.conf /etc/nginx/conf.d/default.conf
```

Sau đó build và gắn tag rõ ràng:

```bash
docker build -t registry.example.com/web/site:1.2.0 .
```

Dockerfile giúp mô tả các thay đổi một cách có thể review, tự động hóa và tái tạo. Các layer image được tạo trong build sẽ là nội dung chỉ đọc khi container chạy. Thay đổi runtime không chủ đích trong writable layer không tự động trở thành một phần của image gốc.

## 11. Lưu ý khi dùng storage driver khác nhau

Mô hình image layer chỉ đọc và writable layer riêng là khái niệm chung, nhưng cách triển khai lưu trữ phụ thuộc engine và storage backend:

- Docker trên Linux có thể dùng OverlayFS/overlay2 hoặc storage backend phù hợp với cấu hình.
- Podman có thể dùng OverlayFS thông qua containers/storage và các cấu hình storage khác.
- containerd sử dụng snapshotter; OverlayFS là một lựa chọn phổ biến, nhưng cũng có snapshotter khác.
- Một số nền tảng có filesystem hoặc storage driver riêng, không biểu diễn bằng chính xác các thư mục `lowerdir`/`upperdir` như OverlayFS.

Vì vậy, nên học các khái niệm layer, snapshot, writable diff và copy-on-write trước khi tìm hiểu đường dẫn nội bộ của một driver. Đường dẫn storage nội bộ có thể thay đổi theo phiên bản và cấu hình; ứng dụng không nên phụ thuộc vào chúng.

## 12. Những nhầm lẫn thường gặp

### Sửa file trong container làm thay đổi image gốc

Image layer là chỉ đọc. Thay đổi khi container chạy được lưu trong writable layer riêng. Image gốc không bị sửa.

### Các container từ cùng image chia sẻ một writable layer

Chúng có thể chia sẻ các layer chỉ đọc, nhưng mỗi container có writable layer riêng. Thay đổi của container này không tự xuất hiện trong container khác.

### Xóa container chỉ xóa tiến trình, mọi dữ liệu đều còn

Xóa container thường loại bỏ writable layer. Dữ liệu chỉ nằm trong lớp này sẽ mất; named volume và bind mount có vòng đời riêng.

### Volume là một layer khác của image

Volume là cơ chế lưu trữ được gắn vào container và có vòng đời độc lập. Nó không phải layer chỉ đọc của image hay writable layer mặc định.

### Xóa file trong container sẽ xóa file khỏi image

Storage driver dùng whiteout hoặc marker tương đương để che file trong merged view. Nội dung file vẫn có thể còn trong layer chỉ đọc của image.

### Writable layer luôn nhanh như volume

Copy-on-write và copy-up có thể làm tăng chi phí ghi. Với workload ghi nhiều hoặc dữ liệu cần lưu lâu dài, volume hoặc storage chuyên dụng thường phù hợp hơn.

## Tự kiểm tra

1. Vì sao hai container được tạo từ cùng một image có thể nhìn thấy nội dung khác nhau ở `/etc/app.conf`?
2. Copy-on-write và copy-up giải quyết vấn đề gì khi container sửa file ở image layer?
3. OverlayFS sử dụng lowerdir, upperdir, workdir và merged view như thế nào?
4. Whiteout biểu diễn thao tác xóa file trong lower layer ra sao?
5. Điều gì xảy ra với writable layer khi container được stop, start và remove?
6. Khi nào nên dùng named volume hoặc bind mount thay cho writable layer?
7. Vì sao `docker commit` không thay thế Dockerfile và quy trình build image có thể tái lập?

Khi phân biệt được layer chỉ đọc, writable layer riêng và volume, người học có thể dự đoán nơi dữ liệu được ghi, hiểu chi phí copy-on-write và chọn cách lưu trữ đúng với vòng đời của ứng dụng container.
