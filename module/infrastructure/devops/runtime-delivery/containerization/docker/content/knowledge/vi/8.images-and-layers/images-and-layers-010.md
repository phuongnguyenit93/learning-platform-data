# Phân biệt docker save/load với docker export/import

Bạn cần chuyển một Docker image từ máy build sang máy chủ không có kết nối Internet. Đồng nghiệp đề xuất dùng `docker export` vì lệnh này cũng tạo ra tệp `.tar`. Sau khi đưa tệp sang máy khác và dùng `docker import`, image mới có thể chứa các tệp ứng dụng nhưng mất lệnh khởi động mặc định, cấu hình môi trường và lịch sử layer. Kết quả khác hẳn việc dùng `docker save` và `docker load`.

Hai cặp lệnh đều có thể trao đổi dữ liệu qua tệp tar, nhưng **chúng xử lý hai đối tượng khác nhau**:

- **`docker image save` / `docker image load`:** đóng gói và khôi phục **image**, gồm các lớp filesystem và metadata cần thiết để tái tạo image theo định dạng Docker archive.
- **`docker container export` / `docker image import`:** xuất **góc nhìn filesystem của một container** rồi tạo **image mới từ một root filesystem đã được làm phẳng**. Quá trình này không tái tạo đầy đủ cấu trúc và cấu hình của image nguồn.

Sự khác biệt liên quan trực tiếp đến cách Docker lưu image/layer, build bằng Dockerfile/BuildKit, quản lý dữ liệu container, chuyển giao bản phát hành và kiểm chứng hiện vật trong chuỗi cung ứng phần mềm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn đúng `save/load` khi cần sao lưu hoặc chuyển giao một hoặc nhiều image giữa các Docker daemon.
2. Chọn `export/import` khi cần lấy trạng thái filesystem của một container làm đầu vào tạo image mới, đồng thời hiểu các giới hạn của phương pháp này.
3. Phân biệt dữ liệu được giữ hoặc mất: **layer, history, tag, cấu hình `CMD`/`ENTRYPOINT`, biến môi trường, layer ghi của container, volume và log**.
4. Thực hiện thí nghiệm tạo hai tệp tar và chứng minh chúng không thể thay thế chức năng cho nhau.
5. Kiểm tra image sau khi nạp, xác định kiến trúc CPU/OS, quyền truy cập và những rủi ro trước khi triển khai.

## 1. Ôn lại ba đối tượng: image, container và root filesystem

Một **Docker image** chứa cấu hình chạy cùng tập các lớp filesystem chỉ đọc. Các lớp image có thể dùng chung giữa nhiều image và nhiều container. Image được nhận diện bằng ID/digest; tag là tên tham chiếu có thể được thay đổi.

Khi tạo một **container**, Docker sử dụng image đó làm nền, thêm một **lớp ghi riêng** (*writable container layer*) và các cấu hình lúc tạo như network, mount, biến môi trường và lệnh chạy. Tiến trình trong container thường nhìn thấy một **root filesystem hợp nhất**: file ở image và thay đổi riêng của container xuất hiện dưới cùng cây thư mục.

```mermaid
flowchart TB
    D["Dockerfile + BuildKit"] --> I["Image: cấu hình + các layer chỉ đọc"]
    I --> A["Container A: image + writable layer A"]
    I --> B["Container B: image + writable layer B"]
    I --> S["docker image save"]
    S --> T["Docker image archive (.tar)"]
    T --> L["docker image load"]
    L --> IR["Image được khôi phục"]
    A --> E["docker container export"]
    E --> F["Root filesystem archive (.tar)"]
    F --> M["docker image import"]
    M --> NI["Image mới: filesystem làm phẳng"]
```

**Điểm mấu chốt:** `save` đi từ **image** sang **image archive**. `export` đi từ **container** sang **filesystem archive**. Hai tệp cùng có phần mở rộng `.tar` không có nghĩa nội dung và metadata bên trong giống nhau.

## 2. Bảng so sánh nhanh

| Tiêu chí | `docker save` → `docker load` | `docker export` → `docker import` |
| --- | --- | --- |
| Đối tượng đầu vào | Một hoặc nhiều **image** | Một **container** đã tồn tại |
| Đầu ra trung gian | Docker image archive dạng tar | Tar của root filesystem mà container nhìn thấy |
| Đầu ra sau khi nhập | Image được nạp lại cùng các layer và cấu hình image | **Image mới** từ trạng thái filesystem đã xuất |
| Giữ cấu trúc layer gốc | **Có** | **Không**; dữ liệu được làm phẳng vào filesystem import |
| Giữ metadata mặc định của image (`CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, v.v.) | **Có** | **Không mặc định**; phải cấp lại metadata cần thiết bằng `--change` hoặc cách build khác |
| Giữ tag có trong archive | **Có**, nếu archive chứa tag tương ứng | Chỉ có tag mới được đặt khi import; tag image nguồn không tự giữ |
| Gồm thay đổi trong writable layer của container | **Không** | **Có**, trong filesystem được export, nếu không thuộc vùng mount bị loại trừ |
| Gồm dữ liệu named volume hoặc bind mount | **Không** | **Không** |
| Gồm lịch sử lệnh Dockerfile/layer của image gốc | Metadata/layer của image được giữ | Không khôi phục lịch sử build ban đầu |
| Gồm port publish, network attachment, restart policy lúc chạy | **Không** | **Không** |
| Gồm log, tiến trình đang chạy, bộ nhớ RAM | **Không** | **Không** |
| Mục đích phù hợp | Chuyển image offline, lưu image, phát hành qua máy khác | Lấy snapshot filesystem để thí nghiệm, chuyển một rootfs thành image |

Cả hai **không phải bản sao lưu đầy đủ** của một ứng dụng đang chạy cùng database, dữ liệu trong volume, secret, network và cấu hình Compose.

## 3. `docker save`: xuất hiện vật image cùng layer và metadata

Cú pháp chính:

```bash
docker image save [OPTIONS] IMAGE [IMAGE...]
```

Ví dụ tải một image nhỏ rồi lưu thành tệp:

```bash
docker pull alpine:3.21
docker image save --output alpine-image.tar alpine:3.21
```

Lệnh đầy đủ `docker image save` tương đương dạng quen thuộc `docker save`. Tùy chọn `-o` hoặc `--output` ghi archive ra tệp. Nếu không chỉ định đầu ra, Docker ghi dữ liệu tar vào **stdout**.

Archive được tạo chứa các thông tin cần thiết để Docker nạp lại image, gồm các layer của image, cấu hình image và các tag được đưa vào archive. Docker có thể giữ nhiều image/tag trong một tệp:

```bash
docker image save -o release-bundle.tar \
  team/api:1.0 team/worker:1.0
```

Lệnh minh họa trên chỉ chạy được khi hai image/tag đã tồn tại trong Docker daemon hiện hành. Điều này hữu ích khi chuyển nhiều service sang một môi trường kín mạng.

### Những thứ `save` không lấy theo

`docker save` đọc **image**, nên nó không tự đóng gói:

- File bạn đã chỉnh sửa trong writable layer của một container đang chạy hoặc đã dừng.
- Dữ liệu trong named volume, bind mount hoặc database ngoài container.
- Container ID, runtime network, port mapping, restart policy, trạng thái tiến trình và Docker logs.
- Nội dung build cache riêng chưa trở thành phần của image được lưu.

Nếu ứng dụng được đóng gói bằng Dockerfile, việc sửa mã nguồn hoặc chạy lệnh `docker exec` để thay file trong một container **không cập nhật image**. Vì vậy lần `docker save` sau vẫn ghi nội dung image cũ cho tới khi bạn build một image mới hoặc tạo hiện vật mới theo quy trình khác.

### Kiến trúc CPU và image đa nền tảng

Một tag có thể trỏ đến image đa nền tảng, trong khi daemon local chỉ có biến thể đã tải về, tùy image store và cấu hình. `docker save` chỉ có thể lưu những biến thể nền tảng thực sự có sẵn trong kho image mà lệnh truy cập.

Các phiên bản Docker Engine mới hỗ trợ tùy chọn `--platform` cho `docker image save` và `docker image load` để chọn biến thể cụ thể; mức hỗ trợ phụ thuộc phiên bản Docker API và image store. Không giả định tar tạo trên laptop ARM64 đương nhiên có image chạy được trên server AMD64.

Kiểm tra nền tảng của image local:

```bash
docker image inspect alpine:3.21 \
  --format '{{.Os}}/{{.Architecture}}'
```

Khi dùng cơ chế build đa kiến trúc bằng Buildx, cần kiểm tra manifest/image thực sự được tạo và phân phối trước khi chọn chiến lược export offline.

## 4. `docker load`: nạp lại image archive

Cú pháp:

```bash
docker image load [OPTIONS]
```

Nạp một tệp đã tạo bằng `save`:

```bash
docker image load --input alpine-image.tar
docker image ls alpine
docker image inspect alpine:3.21
```

Dạng viết tắt:

```bash
docker load -i alpine-image.tar
```

Khi archive hợp lệ, Docker nạp các layer, cấu hình và tag nằm trong archive. Nếu image/layer đã tồn tại, Docker có thể dùng lại nội dung thay vì tạo một bản sao độc lập cho từng lần load.

Việc `docker load` **không tạo ra một container đang chạy**: muốn chạy phải thực hiện `docker run` hoặc khai báo service bằng Compose. Tương tự, load không tự phục hồi volume, network hay biến môi trường được truyền khi tạo container trước đó.

### Chuyển giao image sang máy không có Internet

Một quy trình đơn giản:

1. Trên máy có quyền truy cập registry, chọn **image/tag chính xác**, kéo về và kiểm tra nền tảng.
2. Dùng `docker image save -o release.tar IMAGE`.
3. Chuyển tệp qua kênh được phép, kiểm tra checksum và nguồn tạo tệp.
4. Trên máy nhận, xác nhận Docker daemon đang dùng, sau đó `docker image load -i release.tar`.
5. Kiểm tra image sau khi load bằng `docker image inspect`, rồi tạo container với cấu hình chạy thích hợp.

Có thể tính checksum của tệp bằng công cụ sẵn có trên hệ điều hành, ví dụ trong môi trường Bash/Linux:

```bash
sha256sum release.tar
```

Checksum ở đây xác minh **tệp tar nhận được có cùng byte với tệp đã gửi**, không tự chứng minh image không có mã độc hoặc nguồn build đáng tin cậy. Nên gắn archive với thông tin commit, image digest, kết quả kiểm thử và chính sách xác minh hiện vật.

> **Lưu ý tag/digest:** khi load, Docker có thể phục hồi image ID, layer và tag từ archive. Đừng mặc định metadata `RepoDigests` của registry luôn xuất hiện giống hệt trước khi save hoặc thay checksum tệp tar cho digest manifest của registry. Hai loại checksum mô tả những đối tượng khác nhau.

### Nén tệp khi chuyển qua mạng

Image archive có thể lớn. Với Bash/WSL và công cụ nén, bạn có thể dùng luồng nhị phân:

```bash
docker image save alpine:3.21 | gzip > alpine-image.tar.gz
gzip -dc alpine-image.tar.gz | docker image load
```

Docker Engine hiện hành cũng có thể hỗ trợ đọc trực tiếp một số định dạng archive nén thông qua `docker image load -i`. Để tương thích với môi trường cũ, cách giải nén ra luồng tar như ví dụ giúp làm rõ định dạng được nạp.

**Trên Windows PowerShell 5.1**, đường ống văn bản có thể không giữ nguyên luồng byte nhị phân; ưu tiên `docker image save -o file.tar` và `docker image load -i file.tar` hoặc dùng công cụ có khả năng bảo toàn binary stream. Không truyền tar nhị phân qua một pipeline vốn chuyển thành chuỗi văn bản.

## 5. `docker export`: xuất filesystem của **container**

Cú pháp:

```bash
docker container export [OPTIONS] CONTAINER
```

Khác `save`, tham số bắt buộc là **tên hoặc ID container**. Container có thể đang chạy hoặc đã dừng; trong tình huống cần snapshot dữ liệu nhất quán, nên dừng hoặc đưa ứng dụng vào trạng thái phù hợp trước khi export.

Ví dụ:

```bash
docker run --name rootfs-demo alpine:3.21 \
  sh -c 'mkdir -p /opt/demo; printf "saved-at-runtime\n" > /opt/demo/note.txt'

docker container export --output rootfs-demo.tar rootfs-demo
```

Container `rootfs-demo` đã kết thúc sau khi ghi file. Tar xuất ra chứa filesystem mà container nhìn thấy, gồm file tạo ở lớp ghi `/opt/demo/note.txt` (nếu đường dẫn này không bị mount dữ liệu bên ngoài).

Dạng viết tắt:

```bash
docker export -o rootfs-demo.tar rootfs-demo
```

### Vì sao `export` được gọi là làm phẳng filesystem?

Khi một file đến từ base image và một file khác đến từ writable layer, `docker export` biểu diễn chúng như **những file trong một cây thư mục thống nhất**. Nó không lưu lại mối quan hệ lower layer / upper layer, lịch sử lệnh Dockerfile hay metadata image theo định dạng `docker save`.

Giả sử image có file `/etc/app.conf` chứa `mode=default` và container sửa thành `mode=debug`. Archive rootfs sẽ mang góc nhìn cuối cùng `mode=debug` tại đường dẫn đó. Nó không cung cấp thông tin về lớp image gốc nào đã tạo `mode=default`.

Tương tự, nếu container đã xóa một file từ image, archive rootfs thường không chứa file đã bị ẩn trong góc nhìn cuối. Điều này khác `docker save`: image archive vẫn có các layer gốc, kể cả nội dung từng xuất hiện ở layer trước rồi bị xóa ở layer sau.

**Không dùng export/import như phương pháp tin cậy để “xóa sạch dấu vết secret”**. Root filesystem được xuất vẫn có thể chứa secret ở các file còn hiển thị; cấu hình và log của hệ thống build, backup, volume hoặc các hiện vật khác có thể có dữ liệu nhạy cảm. Cần kiểm soát secret ngay từ quy trình build và chạy.

### Export không lấy dữ liệu volume/bind mount

Đây là giới hạn rất dễ gây mất dữ liệu nếu hiểu sai. `docker export` **không xuất dữ liệu của các volume được gắn vào container**. Nếu có volume gắn đè lên một đường dẫn chứa file có sẵn ở image, export có thể lấy nội dung filesystem **bên dưới mount**, thay vì nội dung đang nằm trong volume.

Ví dụ một database ghi vào `/var/lib/postgresql/data` thông qua named volume: việc export container database **không tạo bản backup database**. Dữ liệu cần được backup bằng cơ chế phù hợp với DB hoặc volume, bảo đảm nhất quán giao dịch và kiểm tra khôi phục.

Các thông tin khác **không nằm trong rootfs tar** gồm:

| Thông tin | Vì sao export không mang theo? |
| --- | --- |
| `CMD`, `ENTRYPOINT`, `HEALTHCHECK`, `EXPOSE`, `WORKDIR` mặc định | Chúng là image/container configuration, không phải nội dung file gốc |
| Env truyền ở lúc `docker run -e` | Biến môi trường của tiến trình không tự thành tệp trong rootfs |
| Network, IP, port publish, DNS | Thuộc cấu hình runtime của container |
| Named volume và bind mount | Nằm ngoài writable layer/rootfs được export |
| Log Docker và trạng thái tiến trình | Không thuộc một snapshot filesystem |
| History và các lớp image nguồn | Export làm phẳng góc nhìn filesystem |

## 6. `docker import`: tạo **image mới** từ root filesystem tar

Cú pháp:

```bash
docker image import [OPTIONS] FILE|URL|- [REPOSITORY[:TAG]]
```

Dùng kết quả export ở mục trên:

```bash
docker image import rootfs-demo.tar rootfs-demo:imported
docker image ls rootfs-demo
docker image history rootfs-demo:imported
```

Docker đọc rootfs tar và tạo **image mới**, thường có cấu trúc filesystem làm phẳng so với các layer gốc. Vì archive không chứa cấu hình image Docker đầy đủ, các thiết lập chạy của image nguồn **không tự xuất hiện** trong image mới.

Chạy bằng cách chỉ rõ lệnh:

```bash
docker run --rm rootfs-demo:imported \
  /bin/sh -c 'cat /opt/demo/note.txt'
```

Kết quả dự kiến:

```text
saved-at-runtime
```

Bây giờ thử xem lệnh chạy mặc định của image:

```bash
docker image inspect rootfs-demo:imported \
  --format '{{json .Config.Cmd}}'
```

Image import từ rootfs thuần thường không có `CMD` mặc định hữu ích. Nếu không chỉ định lệnh khi `docker run`, Docker có thể báo rằng không có command được cấu hình. **Có file thực thi trong filesystem không đồng nghĩa image đã biết phải chạy file đó bằng lệnh nào.**

### Dùng `--change` để thêm lại cấu hình quan trọng

`docker image import --change` hỗ trợ một tập chỉ dẫn metadata tương thích với Dockerfile, chẳng hạn `CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, `USER` và `EXPOSE`. Ví dụ tạo một image import có lệnh mặc định:

```bash
docker image import \
  --change 'CMD ["/bin/sh"]' \
  rootfs-demo.tar rootfs-demo:with-cmd

docker run --rm rootfs-demo:with-cmd \
  /bin/sh -c 'cat /opt/demo/note.txt'
```

Để kiểm chứng metadata vừa thêm:

```bash
docker image inspect rootfs-demo:with-cmd \
  --format '{{json .Config.Cmd}}'
```

Trong Bash, dấu nháy đơn giữ nguyên chuỗi JSON của `CMD`; khi dùng PowerShell hoặc shell khác, cú pháp quote có thể khác. Không sao chép một tập `--change` dài chỉ để đoán lại cấu hình bị mất: với ứng dụng production, tái tạo từ **Dockerfile và quy trình build đáng tin cậy** thường dễ kiểm chứng hơn.

### Import không tái tạo lịch sử build

Dù đặt `--change`, image mới vẫn không khôi phục được chuỗi layer/historical command gốc từ `docker export`. Một file tar rootfs không chứa thông tin trước đó về:

- Layer nào đến từ base image.
- Bước `RUN`/`COPY` nào tạo ra từng file.
- Các layer cũ có từng chứa file bị xóa hay không.
- Cache build và provenance của lần build ban đầu.

Vì vậy `docker import` phù hợp với việc biến một cây rootfs thành image hoặc làm bài lab, nhưng không phải một cách giữ nguyên danh tính, history và chuỗi cung ứng của image đã kiểm thử.

## 7. Thực hành đối chiếu hai tệp tar trên cùng môi trường

Thí nghiệm dưới đây thực hiện trên Docker Engine hoặc Docker Desktop chạy Linux container, dùng image `alpine:3.21`. Các lệnh dùng cú pháp Bash/WSL. Nếu trên PowerShell, đặt các lệnh dài lên một dòng hoặc điều chỉnh ký tự xuống dòng.

**Lưu ý:** dùng những tên `rootfs-demo`, `rootfs-demo:imported` và `rootfs-demo:with-cmd` dành riêng cho bài lab. Nếu máy đã có tài nguyên trùng tên cần giữ, đổi tên trước khi thực hiện.

### Bước 1 – Lưu image gốc

```bash
docker pull alpine:3.21
docker image save -o alpine-save.tar alpine:3.21
docker image inspect alpine:3.21 \
  --format 'image={{.Id}} cmd={{json .Config.Cmd}}'
```

`alpine-save.tar` có thể dùng với `docker image load` trên một Docker daemon khác. Nó chứa image gốc, không chứa tệp ứng dụng bạn sắp tạo ở runtime.

### Bước 2 – Tạo container và thay đổi filesystem

```bash
docker run --name rootfs-demo alpine:3.21 \
  sh -c 'mkdir -p /opt/demo; printf "saved-at-runtime\n" > /opt/demo/note.txt'

docker diff rootfs-demo
docker container export -o rootfs-demo.tar rootfs-demo
```

`docker diff` cho biết những đường dẫn được thêm/sửa/xóa trong filesystem container so với image. `rootfs-demo.tar` là ảnh chụp logic của root filesystem hiện tại, không phải một Docker image archive.

### Bước 3 – Import rootfs thành image mới

```bash
docker image import rootfs-demo.tar rootfs-demo:imported

docker image inspect rootfs-demo:imported \
  --format 'image={{.Id}} cmd={{json .Config.Cmd}}'

docker run --rm rootfs-demo:imported \
  cat /opt/demo/note.txt
```

Kết quả đọc file phải là `saved-at-runtime`: thay đổi ở lớp ghi đã đi vào filesystem được export rồi được import thành image mới.

### Bước 4 – Nạp lại image archive gốc

```bash
docker image load -i alpine-save.tar

docker run --rm alpine:3.21 \
  sh -c 'if [ -e /opt/demo/note.txt ]; then echo found; else echo absent; fi'
```

Kết quả dự kiến là `absent`. Bạn đang chạy từ image Alpine gốc, vốn không chứa thay đổi của container `rootfs-demo`. Vì `alpine:3.21` đã có trên daemon, việc load lại ở đây chủ yếu minh họa cú pháp; để kiểm chứng việc chuyển qua máy khác, dùng một Docker daemon/context khác có quyền nhận image.

### Bước 5 – So sánh cấu trúc image

```bash
docker image history alpine:3.21
docker image history rootfs-demo:imported

docker image inspect alpine:3.21 \
  --format '{{json .RootFS.Layers}}'

docker image inspect rootfs-demo:imported \
  --format '{{json .RootFS.Layers}}'
```

Image import là hiện vật mới được tạo từ rootfs làm phẳng. Đầu ra history/layers có thể khác nhau tùy Docker Engine, base image và cách quản lý image store. Điều cần chứng minh là **save/load giữ image**, còn **export/import tạo lại filesystem thành image khác**.

### Bước 6 – Dọn tài nguyên của bài lab

Sau khi chắc chắn không cần container thí nghiệm:

```bash
docker rm rootfs-demo
```

Có thể xóa các image thử nghiệm do import:

```bash
docker image rm rootfs-demo:imported rootfs-demo:with-cmd
```

Nếu `rootfs-demo:with-cmd` chưa từng được tạo, bỏ tên đó khỏi lệnh. Tệp `alpine-save.tar` và `rootfs-demo.tar` nằm tại thư mục bạn chạy lệnh; chỉ xóa chúng khi không cần giữ kết quả. Không xóa image Alpine đang phục vụ các container hoặc dự án khác chỉ để hoàn thành bài thực hành.

## 8. Hai tệp đều là tar: vì sao không thể đổi lệnh cho nhau?

Một tệp Docker image archive từ `docker save` có cấu trúc nhằm mô tả image, cấu hình và các layer. Một tệp rootfs tar từ `docker export` chỉ mô tả các file và thư mục của filesystem đã được làm phẳng.

Do đó:

- `docker image load -i rootfs-demo.tar` có thể lỗi vì không tìm được cấu trúc manifest/config mà Docker image loader mong đợi.
- `docker image import alpine-save.tar image:wrong` có thể tạo image mà filesystem gốc lại chứa **các file metadata và archive layer** của định dạng Docker save, thay vì filesystem ứng dụng mà bạn muốn chạy. Đây là thao tác **sai ngữ nghĩa** dù import có thể nhận tệp tar.
- `docker save rootfs-demo` là sai đối tượng nếu `rootfs-demo` chỉ là tên container; `save` cần một image. Tương tự, `docker export alpine:3.21` là sai nếu `alpine:3.21` chỉ là tên image.

Đừng chọn lệnh chỉ dựa vào đuôi `.tar`. Hãy luôn trả lời hai câu hỏi trước: **Đầu vào là image hay container? Đầu ra cần giữ nguyên image hay chỉ lấy root filesystem?**

## 9. Tình huống lựa chọn trong phát triển và vận hành

| Nhu cầu | Cách phù hợp | Giải thích |
| --- | --- | --- |
| Chuyển image đã build/kiểm thử sang máy chủ offline | **`save/load`** | Giữ các layer và cấu hình image cần thiết để chạy lại |
| Mang nhiều image của dự án qua môi trường lab kín mạng | **`save/load`** với nhiều image/tag | Có thể đóng gói nhiều hiện vật trong cùng archive |
| Lấy file đã được tạo bên trong container để kiểm tra | `docker cp` hoặc mount phù hợp | Không nhất thiết export toàn bộ rootfs khi chỉ cần một file |
| Đưa cả root filesystem hiện tại của container thành một image thí nghiệm | **`export/import`** | Chấp nhận mất layer history/metadata mặc định |
| Chuyển dữ liệu PostgreSQL đang nằm trong named volume | **Backup/restore dữ liệu hoặc volume**, không dùng hai cặp lệnh này | Volume không nằm trong rootfs export hoặc image save |
| Chuyển cấu hình Compose, network và secret runtime | Lưu manifest/cấu hình và quản lý secret theo quy trình riêng | Tar image/rootfs không phải snapshot môi trường triển khai |
| Tạo image production có thể tái lập và audit | **Dockerfile + BuildKit + registry** (hoặc save/load nếu phải offline) | Quản lý đầu vào build, cache, provenance và kết quả kiểm thử |
| Muốn lưu thay đổi đã làm thủ công trong container để điều tra | Cân nhắc `docker commit` hoặc export filesystem cho mục đích cụ thể | `commit` tạo image mới; volume vẫn phải xử lý riêng |

### `docker commit` khác gì `export/import`?

`docker commit CONTAINER REPOSITORY:TAG` tạo image mới từ thay đổi của filesystem container và cấu hình liên quan theo khả năng của lệnh, thay vì yêu cầu xuất rootfs tar rồi import. Nó vẫn **không đưa dữ liệu trong mounted volume vào image**.

`docker commit` có thể hữu ích trong thí nghiệm hoặc chụp hiện trạng phục vụ điều tra. Với sản phẩm phát hành, quy trình build từ Dockerfile thường minh bạch, dễ kiểm soát nguồn gốc, dễ tái lập và kiểm thử hơn việc lưu các thao tác thủ công.

### Image không phải backup ứng dụng đang chạy

Ngay cả khi dùng `save/load` đúng cách, để di chuyển một service stateful bạn còn phải chuẩn bị:

1. **Dữ liệu và tính nhất quán:** backup/restore database, volume, object storage và kiểm thử khôi phục.
2. **Cấu hình runtime:** env, secret, port, network, healthcheck, CPU/memory limits.
3. **Khả năng tương thích:** kiến trúc CPU, kernel, hệ điều hành, phụ thuộc ngoài và schema dữ liệu.
4. **Danh tính hiện vật:** image digest, tag, manifest triển khai, quyền truy cập và xác minh nguồn.

Một tệp tar đầy đủ các layer của image vẫn không thể thay thế các bước vận hành đó.

## 10. Bảo mật và tính toàn vẹn khi vận chuyển archive

Tar image và tar rootfs là dữ liệu có thể chứa mã thực thi, cấu hình và thông tin nhạy cảm. Một số nguyên tắc cần áp dụng khi dùng chúng ngoài môi trường thí nghiệm:

**Xác định nguồn gốc.** Lưu image digest, commit, thông tin build, kết quả kiểm thử và danh sách thành phần phần mềm (SBOM) nếu quy trình yêu cầu. `docker load` thành công chỉ có nghĩa Docker đọc được định dạng archive, không xác thực rằng nội dung có nguồn gốc đáng tin cậy.

**Kiểm tra file trước khi chuyển.** Sử dụng checksum và kênh truyền được kiểm soát để phát hiện tệp bị hỏng hoặc thay đổi. Nếu cần bảo đảm nguồn phát hành, áp dụng cơ chế chữ ký và xác minh hiện vật theo quy trình của tổ chức, không chỉ dựa vào tên tệp `release.tar`.

**Nhớ các layer cũ có thể chứa secret.** Image được `save` mang theo cả layer của image. Nếu một secret từng được `COPY` ở layer trước rồi `RUN rm` ở layer sau, nó vẫn có thể bị khôi phục từ layer cũ. Cần loại secret khỏi build context và dùng BuildKit secret mount khi cần truy cập secret lúc build.

**Không tin cậy tar rootfs không rõ nguồn.** Một image từ `import` có thể chứa binary độc hại, file hệ thống bất thường hoặc tài khoản/cấu hình rủi ro. Kiểm tra nội dung và hạn chế quyền chạy. Không khởi chạy image lạ bằng quyền đặc biệt, mount Docker socket hoặc cấp secret thật khi chưa kiểm chứng.

**Không coi flatten là chứng cứ của tính sạch.** `export/import` bỏ lịch sử layer nhưng cũng làm mất bối cảnh kiểm toán. Nó không chứng minh rằng filesystem mới không có lỗ hổng, không có secret hoặc được build bằng quy trình an toàn.

## 11. Lỗi thường gặp và hướng kiểm tra

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `docker save` báo không tìm thấy image | Đã truyền tên container hoặc image/tag không có trong daemon hiện hành | `docker image ls`, `docker context show`, xác nhận tag |
| `docker export` báo không tìm thấy container | Đã truyền tên image hoặc container bị xóa | `docker ps -a`, xác nhận container ID |
| `docker load` không đọc được tar | Tệp không phải Docker image archive, bị lỗi hoặc truyền sai đường dẫn | Kiểm tra nguồn tạo tar, checksum, định dạng nén |
| Image sau `docker import` chạy lỗi “no command specified” | Rootfs tar không mang theo `CMD`/`ENTRYPOINT` | Chỉ rõ lệnh chạy, thêm `--change` hoặc build lại đúng Dockerfile |
| Image import có file ứng dụng nhưng thiếu ENV/WORKDIR | Metadata image nguồn đã mất khi export | Bổ sung metadata cần thiết và kiểm chứng, ưu tiên Dockerfile |
| Export container database nhưng mất dữ liệu | Dữ liệu nằm trong volume/bind mount | Backup/restore volume hoặc DB bằng công cụ phù hợp |
| Nạp image trên máy đích nhưng chạy sai nền tảng | Archive không có biến thể OS/CPU phù hợp | Kiểm tra `.Os`/`.Architecture`; build/save đúng nền tảng |
| `load` thành công nhưng Compose không chạy được | Thiếu runtime env, secret, network, volume hoặc sai tag | Kiểm tra Compose config và tài nguyên phụ thuộc |
| Image lưu quá lớn | Archive giữ nhiều layer, gồm tệp dư đã xuất hiện ở layer trước | Tối ưu Dockerfile, multi-stage build, loại secret/tệp không cần |
| `docker run` ra nội dung cũ dù đã chỉnh file trong container khác | `save` chỉ lấy image, không lấy writable layer của container | Build image mới hoặc dùng phương pháp chuyển dữ liệu đúng mục đích |

Trước khi thay đổi hoặc xóa bất kỳ image/container nào, xác định daemon đích bằng `docker context show`. Một Docker CLI có thể đang điều khiển Docker Engine từ xa hoặc môi trường Docker Desktop khác với dự kiến.

## 12. Bài tập tự kiểm tra

**Bài 1 – Chuyển image offline.** Một nhóm đã kiểm thử `company/api:2.0` trên máy CI và muốn chuyển chính hiện vật đó sang server không truy cập registry. Bạn sẽ chọn cặp lệnh nào? Cần chuyển thêm những thông tin gì để vận hành chính xác?

**Bài 2 – File tạo khi chạy.** Một container được tạo từ `alpine:3.21`, sau đó có file `/opt/report.txt` được tạo bằng `docker exec`. Nếu dùng `docker save alpine:3.21` rồi `docker load` trên máy khác, file có xuất hiện không? Nếu dùng `docker export CONTAINER` rồi import thì sao?

**Bài 3 – Metadata bị mất.** Image ban đầu có `ENTRYPOINT ["node", "server.js"]`, `WORKDIR /app`, `ENV NODE_ENV=production`. Sau export/import, image mới chứa `server.js` nhưng chạy không đúng. Hãy giải thích nguyên nhân và đề xuất cách khắc phục.

**Bài 4 – Volume.** Container Postgres ghi dữ liệu vào named volume `pgdata`. Bạn tạo `postgres-rootfs.tar` bằng `docker export`. Nó có phải backup database đầy đủ không? Vì sao?

**Bài 5 – Layer và bảo mật.** Dockerfile `COPY` một credential vào image rồi `RUN rm` ở bước tiếp theo. Giữa `save/load` và `export/import`, phương pháp nào giữ lịch sử layer của image nguồn? Có thể dựa vào flatten để tuyên bố image đã an toàn không?

### Đáp án định hướng

1. **Bài 1:** Dùng `docker image save` trên CI và `docker image load` trên máy đích; kiểm tra nền tảng image, checksum, image digest, cấu hình runtime, secret, network, volume và quyền vận hành.
2. **Bài 2:** `save/load` không lấy writable layer của container. `export/import` có thể mang file này vào rootfs image mới nếu nó không nằm trong một mount bị loại trừ.
3. **Bài 3:** Export chỉ mang filesystem, không giữ metadata image theo định dạng archive; cấp lại cấu hình qua `--change` hoặc tạo image đúng bằng Dockerfile/BuildKit.
4. **Bài 4:** Không. `docker export` loại trừ dữ liệu trong mounted volume; phải backup/restore bằng cơ chế dữ liệu phù hợp với PostgreSQL.
5. **Bài 5:** `save/load` giữ các layer gốc. Flatten không bảo đảm loại bỏ mọi secret và làm mất thông tin provenance; phải ngăn secret đi vào image ngay từ build.

## Ghi nhớ

**`docker save/load` bảo toàn image; `docker export/import` làm phẳng root filesystem của một container rồi tạo image mới.** Hai định dạng tar được tạo ra phục vụ mục đích khác nhau và không nên hoán đổi.

- Nếu mục tiêu là **đưa image đã build và kiểm thử sang nơi khác**, dùng `save/load` hoặc phân phối qua registry theo quy trình phát hành.
- Nếu mục tiêu là **lấy trạng thái file hiện thấy trong một container**, có thể cân nhắc `export/import` sau khi hiểu các metadata/layer bị mất.
- Với **dữ liệu bền vững**, thực hiện backup/restore volume hoặc database riêng.
- Với **ứng dụng production**, quản lý Dockerfile/BuildKit, image digest, nền tảng, kiểm thử và nguồn gốc hiện vật thay vì phụ thuộc vào snapshot thủ công.

Phân biệt đúng bốn lệnh này giúp tránh mất lệnh khởi động, sai phiên bản image, bỏ sót dữ liệu và làm suy giảm khả năng truy vết khi triển khai hoặc khôi phục hệ thống.
