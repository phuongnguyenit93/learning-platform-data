# Phân biệt docker save hoặc load với docker export hoặc import

Trong chương **Cấu trúc image, layers và filesystem của container**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi cần chuyển dữ liệu container giữa các máy hoặc tạo image từ một filesystem đã có, cần chọn đúng nhóm lệnh Docker.

Hai cặp lệnh có mục đích khác nhau:

- **`docker save` và `docker load`** đóng gói, chuyển và khôi phục **image**. Archive giữ cấu trúc image, các layer và metadata cần thiết để sử dụng image sau khi tải.
- **`docker export` và `docker import`** xuất filesystem của **container** thành tar archive rồi tạo một image mới từ filesystem đó. Quá trình này làm phẳng filesystem và không giữ đầy đủ lịch sử layer hay cấu hình image ban đầu.

Hãy nhớ đối tượng được xử lý: `save/load` làm việc với image; `export/import` làm việc với filesystem của container. Chọn đúng cặp lệnh giúp tránh mất metadata, nhầm định dạng archive hoặc bỏ sót dữ liệu được lưu trong volume.

## 1. Phân biệt image và container trước khi sao lưu

Image là bản mẫu bất biến gồm các lớp filesystem cùng cấu hình như command mặc định, environment, user, working directory và metadata khác. Container là một thực thể được tạo từ image, có lớp ghi riêng và có thể có volume hoặc bind mount gắn vào filesystem.

Khi container chạy, góc nhìn filesystem thường là kết quả ghép các lớp image chỉ đọc với lớp ghi của container. Volume hoặc bind mount có thể che phủ một thư mục bên trong góc nhìn đó và lưu dữ liệu ở nơi khác.

```mermaid
flowchart TD
    A[Image] --> B[Container]
    A --> C[Image layers + image config]
    B --> D[Writable layer]
    B --> E[Mounted volume / bind mount]
    C --> F[docker save / docker load]
    D --> G[docker export]
    E -. Không được đóng gói nội dung volume .-> G
    G --> H[Filesystem tar]
    H --> I[docker import]
    I --> J[Image mới]
```

| Đối tượng | Chứa gì? | Có thể được xử lý bằng |
| --- | --- | --- |
| Image | Các layer, config và metadata image | `docker save`, `docker load` |
| Container | Image nền, lớp ghi và trạng thái filesystem của container | `docker export` để xuất filesystem nhìn thấy |
| Volume/bind mount | Dữ liệu được gắn từ bên ngoài lớp ghi container | Sao lưu riêng bằng công cụ phù hợp; không dựa vào `docker export` |

## 2. `docker save`: đóng gói image thành archive

`docker save` tạo một archive chứa image để lưu trữ hoặc chuyển sang máy khác. Archive giữ nội dung image, các layer cần thiết và metadata image, bao gồm thông tin tag được lưu trong archive. Nếu chỉ định nhiều image, lệnh có thể đưa nhiều image vào cùng một archive.

Cú pháp cơ bản:

```bash
docker save -o images.tar nginx:alpine
```

Hoặc lưu nhiều image cùng lúc:

```bash
docker save -o lab-images.tar nginx:alpine redis:7-alpine
```

Trong đó:

- `-o` hoặc `--output` chỉ định file archive đầu ra.
- Các đối số phía sau là tên image hoặc tham chiếu image có trong local image store.
- Lệnh đóng gói image, không xuất filesystem đang thay đổi của một container cụ thể.

Nếu image có nhiều layer, archive chứa các layer cần thiết để tái tạo image. Các image dùng chung layer có thể tận dụng nội dung chung trong quá trình đóng gói. Khi tải archive vào một Docker Engine khác, engine có thể dùng các layer đã có sẵn và bổ sung những nội dung còn thiếu.

`docker save` phù hợp khi cần:

- Chuyển image đã build sang máy không có kết nối trực tiếp tới registry.
- Lưu một bản image để triển khai hoặc phục hồi sau này.
- Phân phối một bộ image cho lớp học, môi trường kiểm thử hoặc máy chủ trong mạng hạn chế.
- Giữ nguyên image config, layer và tag để tiếp tục chạy container trên máy khác.

## 3. `docker load`: khôi phục image từ archive

`docker load` đọc archive được tạo bởi `docker save` và nạp các image vào local image store của Docker Engine. Các tag được lưu trong archive cũng được khôi phục.

```bash
docker load -i images.tar
```

Hoặc dùng đường dẫn đầy đủ:

```bash
docker load --input ./lab-images.tar
```

Sau khi load, kiểm tra image:

```bash
docker image ls
docker image inspect nginx:alpine
```

Image được khôi phục có thể chạy như image đã pull từ registry:

```bash
docker run --rm -d \
  --name web-from-archive \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

`docker load` không khôi phục container đang chạy, lớp ghi của container, network, volume hay các đối tượng runtime khác. Nó chỉ nạp image vào image store. Muốn khôi phục ứng dụng hoàn chỉnh, cần tạo lại container bằng cấu hình triển khai và gắn lại volume hoặc dữ liệu đã sao lưu riêng.

## 4. `docker export`: xuất filesystem của một container

`docker export` tạo tar archive từ filesystem của container. Nội dung xuất ra là góc nhìn filesystem của container được làm phẳng, bao gồm nội dung từ các lớp image và thay đổi trong writable layer tại thời điểm xuất. Archive này không phải image archive do `docker save` tạo.

Cú pháp:

```bash
docker export -o container-rootfs.tar my-container
```

Có thể xuất một container đang chạy hoặc đã dừng. Nếu ứng dụng đang ghi file trong lúc export, nội dung có thể thay đổi trong quá trình thao tác; với dữ liệu cần tính nhất quán, hãy dừng hoặc đưa ứng dụng về trạng thái an toàn trước khi xuất. Đối với database, nên dùng cơ chế dump/backup riêng của database để bảo đảm tính nhất quán logic.

### Export không sao lưu nội dung volume

Một điểm rất quan trọng: `docker export` không xuất nội dung của volume được gắn vào container. Nếu một volume được mount lên thư mục vốn có file trong image, archive xuất ra thể hiện nội dung bên dưới điểm mount trong filesystem của container, không phải nội dung nằm trong volume.

Ví dụ, container có volume gắn tại `/var/lib/postgresql/data`. Dữ liệu database nằm trong volume đó sẽ không được đưa vào `container-rootfs.tar`. Vì vậy, `docker export` không phải cách sao lưu database hoặc dữ liệu persistent.

### Export có giữ layer và lịch sử build không?

Không. `docker export` tạo một filesystem tar đã làm phẳng. Nó không giữ ranh giới layer ban đầu, Dockerfile, build history, tag image, cấu hình image đầy đủ hoặc metadata của các layer. Thông tin runtime như network, port mapping, restart policy và volume declaration cũng không được đóng gói thành cấu hình triển khai.

## 5. `docker import`: tạo image mới từ filesystem tar

`docker import` đọc một tar archive chứa filesystem và tạo một image mới. Nguồn archive thường là file được tạo bởi `docker export`, nhưng có thể là tarball tương thích khác hoặc URL được hỗ trợ.

Cú pháp cơ bản:

```bash
docker import container-rootfs.tar local/web-rootfs:1.0
```

Sau đó kiểm tra image mới:

```bash
docker image inspect local/web-rootfs:1.0
docker image ls local/web-rootfs
```

Image được tạo từ `docker import` không tự khôi phục cấu hình ban đầu của image hoặc container. Những thông tin như `CMD`, `ENTRYPOINT`, `ENV`, `USER`, `WORKDIR`, `EXPOSE`, `VOLUME` và `HEALTHCHECK` có thể không còn như trước. Cần khai báo lại các thiết lập cần thiết khi import hoặc tạo image mới bằng Dockerfile.

Có thể dùng tùy chọn `--change` để áp dụng một số chỉ thị cấu hình khi tạo image:

```bash
docker import \
  --change 'WORKDIR /app' \
  --change 'ENV APP_MODE=lab' \
  --change 'CMD ["sh"]' \
  container-rootfs.tar \
  local/app-rootfs:1.0
```

Các chỉ thị được hỗ trợ bởi `--change` phụ thuộc Docker CLI; tham khảo trợ giúp của phiên bản đang dùng bằng `docker import --help`. Với một ứng dụng cần build có thể tái lập, Dockerfile thường là cách mô tả cấu hình rõ ràng và dễ review hơn việc import một filesystem đã có.

## 6. So sánh trực tiếp bốn lệnh

| Tiêu chí | `docker save` | `docker load` | `docker export` | `docker import` |
| --- | --- | --- | --- | --- |
| Đối tượng đầu vào | Image | Image archive | Container | Filesystem tar hoặc nguồn tương thích |
| Kết quả | Image archive | Image trong local store | Tar filesystem | Image mới |
| Giữ các image layer gốc | Có | Có, được khôi phục | Không, filesystem được làm phẳng | Không khôi phục layer gốc |
| Giữ image config và metadata | Có | Có | Không | Chỉ có cấu hình được thêm khi import |
| Giữ tag image ban đầu | Có trong archive | Khôi phục tag từ archive | Không | Có thể đặt repository:tag mới |
| Bao gồm writable layer của container | Không | Không | Có, trong filesystem xuất ra | Nội dung filesystem đã import trở thành nội dung image mới |
| Bao gồm dữ liệu volume | Không | Không | Không | Chỉ có nếu dữ liệu đã được đưa vào tar riêng |
| Mục đích điển hình | Chuyển image | Nạp image | Xuất filesystem container | Tạo image từ filesystem tar |

Hai cặp lệnh không thay thế trực tiếp cho nhau:

```mermaid
flowchart LR
    A[Image] -->|docker save| B[Image archive]
    B -->|docker load| C[Image]
    D[Container filesystem] -->|docker export| E[Rootfs tar]
    E -->|docker import| F[Image mới]
```

## 7. Quy trình chuyển image giữa hai máy bằng save/load

Giả sử máy build có image `team/catalog-api:2.1` và máy triển khai không thể pull trực tiếp từ registry.

**Trên máy build**, kiểm tra image rồi lưu archive:

```bash
docker image inspect team/catalog-api:2.1
docker save -o catalog-api-2.1.tar team/catalog-api:2.1
```

Có thể nén archive để giảm dung lượng truyền tải:

```bash
gzip -k catalog-api-2.1.tar
```

Lệnh `-k` giữ lại file tar gốc trong môi trường gzip hỗ trợ tùy chọn này. Nếu dùng PowerShell hoặc công cụ nén khác, hãy chọn định dạng mà máy đích có thể giải nén.

**Truyền file** `catalog-api-2.1.tar` hoặc bản nén sang máy đích bằng kênh phân phối được phép. Có thể tạo checksum để phát hiện lỗi truyền file:

```bash
sha256sum catalog-api-2.1.tar
```

Trên máy đích, xác minh checksum bằng giá trị đã truyền qua kênh tin cậy, sau đó load image:

```bash
docker load -i catalog-api-2.1.tar
docker image ls team/catalog-api
```

Cuối cùng, tạo container từ image đã load bằng cấu hình triển khai tương ứng. Nếu archive được nén gzip, giải nén trước hoặc dùng luồng giải nén vào `docker load` theo cách phù hợp với shell:

```bash
gzip -dc catalog-api-2.1.tar.gz | docker load
```

Checksum chỉ giúp phát hiện file bị thay đổi so với checksum tham chiếu; nó không tự xác thực người gửi. Với image quan trọng, hãy kết hợp kênh truyền tin cậy, chữ ký hoặc cơ chế xác minh nguồn gốc theo chính sách của tổ chức.

## 8. Quy trình export/import khi cần tạo image từ filesystem container

Đôi khi cần tạo image từ filesystem của một container đã được chỉnh sửa trực tiếp. Đây là trường hợp hiếm hơn so với build image từ Dockerfile, nhưng hữu ích để hiểu sự khác biệt giữa filesystem và image metadata.

Ví dụ tạo một container tạm từ Alpine, ghi thêm file vào writable layer, rồi export:

```bash
docker create --name rootfs-demo alpine:3.20
docker start rootfs-demo
docker exec rootfs-demo sh -c 'mkdir -p /opt/lab && echo "created in container" > /opt/lab/info.txt'

docker export -o rootfs-demo.tar rootfs-demo
```

Import filesystem thành image mới:

```bash
docker import \
  --change 'CMD ["sh"]' \
  rootfs-demo.tar \
  local/rootfs-demo:1.0
```

Chạy image mới và kiểm tra file:

```bash
docker run --rm local/rootfs-demo:1.0 \
  sh -c 'cat /opt/lab/info.txt'
```

File được tạo trong writable layer của container có trong filesystem tar nên xuất hiện trong image mới. Tuy nhiên, image mới không có đầy đủ config, layer history và metadata của `alpine:3.20`; ví dụ đã thêm `CMD` bằng `--change` để có command mặc định đơn giản.

Sau khi hoàn tất, dọn container tạm:

```bash
docker rm -f rootfs-demo
```

Không dùng ví dụ này để sao lưu database đang chạy hoặc dữ liệu trong volume. Với các trường hợp đó, cần backup volume hoặc dùng công cụ backup của ứng dụng.

## 9. Dữ liệu volume phải được sao lưu riêng

Vì `docker export` không bao gồm nội dung volume, hãy chọn cách backup dựa trên loại dữ liệu. Với một named volume có tên `db-data`, có thể tạo tar archive bằng container helper mount volume ở chế độ đọc:

```bash
docker run --rm \
  --mount source=db-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)",target=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/db-data.tar.gz .
```

Lệnh minh họa sao chép nội dung volume thành file nén trong thư mục hiện tại của host. Cần bảo đảm volume không thay đổi trong khi backup nếu yêu cầu tính nhất quán cao. Với database đang hoạt động, ưu tiên công cụ dump hoặc backup native của database, hoặc dừng/đóng băng ghi theo quy trình phù hợp.

Để phục hồi vào một named volume mới:

```bash
docker volume create db-data-restored

docker run --rm \
  --mount source=db-data-restored,target=/target \
  --mount type=bind,source="$(pwd)",target=/backup,readonly \
  alpine:3.20 \
  sh -c 'tar -C /target -xzf /backup/db-data.tar.gz'
```

Sau đó cấu hình container database sử dụng volume `db-data-restored` và kiểm tra quyền sở hữu file theo UID/GID mà image database yêu cầu. Không mount volume backup vào container đang chạy nếu chưa hiểu tác động của quyền và tính nhất quán dữ liệu.

## 10. Lựa chọn lệnh theo mục tiêu

| Mục tiêu | Cách phù hợp | Lý do |
| --- | --- | --- |
| Chuyển image từ máy build sang máy offline | `docker save` rồi `docker load` | Giữ layer, config và tag image |
| Lưu image để triển khai lại sau này | `docker save` | Archive chứa image có thể nạp lại |
| Xuất filesystem hiện tại của container để phân tích | `docker export` | Lấy filesystem đã làm phẳng, bao gồm thay đổi ở writable layer |
| Tạo image mới từ một root filesystem tar | `docker import` | Tạo image từ filesystem archive |
| Sao lưu database trong named volume | Backup native hoặc backup volume riêng | `export` không đưa dữ liệu volume vào tar |
| Chuyển một ứng dụng hoàn chỉnh giữa môi trường | Image archive + cấu hình triển khai + backup dữ liệu | Image không chứa container runtime state và persistent data |
| Duy trì lịch sử build và khả năng tái lập | Dockerfile và image registry; có thể lưu thêm image archive | `import` không giữ lịch sử build gốc |

Nếu mục tiêu là phân phối ứng dụng, nên ưu tiên build image có thể tái lập từ Dockerfile, lưu image trong registry và triển khai bằng tag/digest phù hợp. `save/load` hữu ích cho vận chuyển image khi cần file archive. `export/import` dành cho thao tác filesystem đặc thù, không phải quy trình phát hành image mặc định.

## 11. Những lỗi và nhầm lẫn thường gặp

**Dùng `docker load` với file tạo bởi `docker export`.** Hai file có cấu trúc archive khác nhau. `docker load` mong đợi image archive; file filesystem tar từ `docker export` cần được đưa vào `docker import`.

**Dùng `docker import` với archive tạo bởi `docker save`.** Archive image đã có cấu trúc và metadata image. Dùng `docker load` để khôi phục archive đó; `docker import` đọc filesystem tar và tạo image mới, không giải nén image archive theo đúng nghĩa.

**Cho rằng `docker export` là backup đầy đủ container.** Lệnh chỉ xuất filesystem và không bao gồm nội dung volume, cấu hình runtime, network, port mapping hoặc trạng thái tiến trình. Cần sao lưu từng loại tài nguyên theo mục đích.

**Cho rằng `docker save` lưu cả container đang chạy.** `save` chỉ đóng gói image. Những file mới được ghi vào writable layer của container sau khi image được tạo không tự động nằm trong image archive.

**Import image rồi mong command mặc định vẫn giống image cũ.** `import` không tự giữ cấu hình gốc như `CMD`, `ENTRYPOINT`, `ENV`, `USER` hoặc `WORKDIR`. Cần thêm cấu hình bằng `--change` hoặc tạo Dockerfile mới.

**Dùng export để backup database đang ghi dữ liệu.** Ngoài việc bỏ qua volume, export trong khi filesystem thay đổi có thể không tạo được bản sao nhất quán của ứng dụng. Dùng backup native hoặc dừng ghi theo quy trình phù hợp.

**Tin rằng archive đã truyền thành công là archive an toàn.** Kiểm tra checksum để phát hiện lỗi truyền, và xác minh chữ ký/nguồn gốc khi cần bảo đảm archive đến từ nhà phát hành tin cậy.

## Kết luận

`docker save` và `docker load` là cặp lệnh đóng gói, chuyển và khôi phục image, giữ cấu trúc layer, cấu hình và tag cần thiết. `docker export` và `docker import` là cặp lệnh xuất filesystem của container thành tar rồi tạo image mới từ filesystem đó; chúng làm phẳng nội dung và không bảo toàn đầy đủ metadata hoặc lịch sử image ban đầu.

Khi chuyển image giữa các máy, hãy dùng `save/load`. Khi cần lấy filesystem hiện tại của container hoặc tạo image từ rootfs tar trong một tình huống đặc thù, hãy dùng `export/import`. Luôn sao lưu volume riêng, đặc biệt với database, và ghi nhớ rằng archive image hay filesystem không thay thế cấu hình triển khai, backup dữ liệu và quy trình xác minh nguồn gốc.
