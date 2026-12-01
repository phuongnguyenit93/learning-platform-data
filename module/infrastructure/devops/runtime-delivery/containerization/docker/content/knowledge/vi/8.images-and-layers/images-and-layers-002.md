# Layer, metadata cấu hình và lịch sử tạo image

Docker image không chỉ là một thư mục chứa mã ứng dụng. Một image là tập hợp **nội dung filesystem theo các lớp (layers)**, **metadata cấu hình** và những mô tả cần thiết để runtime tạo container. Trong quá trình build, Dockerfile/BuildKit tạo ra các kết quả trung gian; sau khi build, image được xác định bằng những digest và có thể được phân phối qua registry. Hiểu cách các phần này liên kết với nhau giúp giải thích vì sao hai image dùng chung nhiều layer, vì sao sửa một `LABEL` có thể đổi image ID dù file không đổi, và vì sao `docker history` không phải bản sao của Dockerfile gốc.

Bài này thuộc chương **Image và layer** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nền tảng về Docker Engine, image, container, Dockerfile, BuildKit và Compose hỗ trợ tối ưu kích thước, cải thiện cache, kiểm soát tài nguyên khi chạy, truy vết artifact trong chuỗi cung ứng và khắc phục lỗi triển khai. Trọng tâm là cấu trúc image theo mô hình Docker/OCI thông dụng, cách quan sát bằng Docker CLI và ý nghĩa thực tế của layer, config và history.

## 1. Mô hình tổng thể của một Docker image

Một image thường bao gồm các thành phần sau:

1. **Manifest:** mô tả image cho một nền tảng cụ thể, tham chiếu đến đối tượng **config** và danh sách **filesystem layer blob**. Mỗi descriptor có thông tin như media type, digest và kích thước.
2. **Image config:** dữ liệu JSON mô tả cấu hình mặc định của container (`Cmd`, `Entrypoint`, `Env`, `User`, `WorkingDir`, `Labels`, ...) và thông tin root filesystem/historical build (`rootfs`, `history`, ...).
3. **Filesystem layers:** các thay đổi filesystem được phân lớp theo thứ tự. Khi áp dụng từ lớp nền đến lớp trên cùng, chúng tạo thành một góc nhìn filesystem.
4. **Image index / manifest list (nếu có):** chỉ tới các manifest dành cho nhiều kiến trúc/hệ điều hành, ví dụ Linux `amd64` và Linux `arm64`.

```mermaid
flowchart TB
    REF["Tham chiếu image: registry.example/app:1.2"] --> IDX{"Image index\n(nếu đa nền tảng)"}
    IDX --> M1["Manifest linux/amd64"]
    IDX --> M2["Manifest linux/arm64"]
    M1 --> CFG1["Config JSON: ENV, CMD, LABEL, rootfs, history"]
    M1 --> L1["Layer blob nền"]
    M1 --> L2["Layer blob ứng dụng"]
    M2 --> CFG2["Config JSON cho arm64"]
    M2 --> L3["Các layer cho arm64"]
```

Với image chỉ có một manifest, tham chiếu registry có thể trỏ trực tiếp tới manifest đó mà không đi qua image index. Docker/OCI sử dụng các media type và định dạng tương thích; chi tiết như nén layer, attestation hoặc cách builder xuất artifact có thể thay đổi theo công cụ và registry.

**Phân biệt quan trọng:** manifest và config là **metadata của artifact**, không phải những thư mục người dùng sẽ nhìn thấy trong `/` khi chạy container. Nội dung mà ứng dụng nhìn thấy được kết hợp từ các filesystem layer và những mount được áp dụng khi container chạy.

## 2. Filesystem layer là gì?

Một **filesystem layer** biểu diễn một tập thay đổi so với trạng thái filesystem ở lớp dưới: thêm file, thay nội dung file, đổi metadata file, hoặc đánh dấu xóa một file đã có. Layer **không nhất thiết là bản sao đầy đủ** của cây thư mục.

Ví dụ giả định:

| Lớp | Thay đổi ở lớp đó | Góc nhìn kết quả khi chồng lớp |
| --- | --- | --- |
| Lớp A (nền) | Có `/bin/sh`, `/etc/os-release` | Người dùng nhìn thấy các file hệ thống cơ bản |
| Lớp B | Thêm `/app/config.txt` | Cây file nền + `/app/config.txt` |
| Lớp C | Thay `/app/config.txt`, thêm `/app/main` | Nội dung config mới che nội dung cũ, có thêm chương trình |
| Lớp D | Đánh dấu xóa `/app/config.txt` | File không còn xuất hiện trong góc nhìn hợp nhất |

Trong nhiều triển khai Linux, Docker sử dụng một dạng filesystem dạng chồng lớp/copy-on-write, chẳng hạn overlayfs, để biểu diễn các tầng khi chạy. Tuy nhiên **cơ chế lưu layer cụ thể** phụ thuộc snapshotter/storage driver và nền tảng Docker Engine; không nên coi tên một driver là định nghĩa duy nhất của image.

### Thêm, ghi đè và xóa không đồng nghĩa sửa layer cũ

Filesystem layer của image được sử dụng theo mô hình **bất biến về nội dung**. Khi một lớp sau ghi đè file, nó tạo khác biệt ở lớp trên chứ không sửa dữ liệu trong blob của lớp trước. Khi xóa một file của lớp nền trong lớp sau, định dạng layer có cách biểu diễn việc xóa, thường qua **whiteout** hoặc thông tin xóa tương đương. File bị ẩn khỏi góc nhìn cuối nhưng dữ liệu trong lớp cũ **có thể vẫn còn trong image**.

```dockerfile
FROM alpine:3.21
RUN printf 'temporary data\n' > /tmp/generated.txt
RUN rm /tmp/generated.txt
```

Ví dụ này tạo file ở một bước rồi xóa ở bước sau. Dù sau khi build có thể không thấy `/tmp/generated.txt`, nội dung từng được ghi vào lớp trước vẫn có thể hiện diện trong artifact. Vì vậy, **không đưa secret vào một layer rồi xóa ở layer kế tiếp**; xóa file sau đó không bảo đảm xóa dấu vết khỏi image.

Nếu tạo và xóa dữ liệu tạm **trong cùng một bước `RUN`**, dữ liệu tạm có thể không xuất hiện trong filesystem diff cuối cùng của bước đó; nhưng vẫn phải tránh ghi secret vào log, build cache, metadata hay output khác. Đối với build secret, sử dụng cơ chế cấp secret tạm thời của BuildKit.

### Layer dùng chung tiết kiệm điều gì?

Hai image cùng dựa trên một base image và có các filesystem layer giống hệt có thể **tái sử dụng nội dung** theo digest trong cache/local image store và khi phân phối qua registry hỗ trợ deduplication. Nhờ đó có thể giảm dữ liệu cần lưu hoặc tải lại.

Tuy nhiên, dung lượng Docker hiển thị có thể khác nhau giữa:

- Kích thước **blob đã nén** để phân phối qua registry;
- Kích thước **filesystem diff chưa nén** khi unpack;
- Kích thước tổng hợp/ảo của image mà công cụ báo;
- Phần dung lượng **chia sẻ** giữa nhiều image;
- Lớp **ghi được** của container và dữ liệu volume/bind mount.

Không cộng kích thước các image trong `docker image ls` rồi kết luận đó là dung lượng vật lý riêng biệt mà chúng chiếm trên đĩa.

## 3. Image config: metadata có thể dùng khi tạo container

**Image config** cung cấp cấu hình mặc định và một phần thông tin về quá trình tạo image. Đây là phần khác với những thay đổi filesystem.

| Dockerfile / cấu hình | Trường thường quan sát trong image config | Vai trò khi chạy |
| --- | --- | --- |
| `CMD [...]` | `Config.Cmd` | Lệnh mặc định khi không bị ghi đè |
| `ENTRYPOINT [...]` | `Config.Entrypoint` | Chương trình khởi đầu mặc định |
| `ENV KEY=value` | `Config.Env` | Biến môi trường mặc định |
| `LABEL key=value` | `Config.Labels` | Metadata mô tả image |
| `USER ...` | `Config.User` | Người dùng mặc định của tiến trình |
| `WORKDIR ...` | `Config.WorkingDir` | Thư mục làm việc mặc định |
| `EXPOSE ...` | `Config.ExposedPorts` | Khai báo cổng dự kiến, không tự publish |
| `VOLUME ...` | `Config.Volumes` | Khai báo điểm mount volume mặc định |
| `STOPSIGNAL ...` | `Config.StopSignal` | Signal dùng khi dừng container nếu không ghi đè |
| `HEALTHCHECK ...` | `Config.Healthcheck` | Chỉ dẫn kiểm tra sức khỏe mặc định |

Ví dụ:

```dockerfile
FROM alpine:3.21

ENV APP_MODE=production
LABEL org.opencontainers.image.title="example-service"
EXPOSE 8080
USER 10001:10001
CMD ["sh", "-c", "echo mode=$APP_MODE"]
```

Các chỉ thị như `ENV`, `LABEL`, `CMD`, `ENTRYPOINT`, `USER`, `EXPOSE`, `STOPSIGNAL` chủ yếu thay **metadata config**, thông thường không tạo một filesystem layer chứa file mới. Nhưng **không được khái quát rằng mọi chỉ thị cấu hình đều không ảnh hưởng filesystem**: chẳng hạn `WORKDIR` có thể tạo thư mục khi chưa tồn tại, và các tùy chọn khác tùy builder có hành vi riêng. Cần dựa vào kết quả image thực tế.

`EXPOSE 8080` không làm host lắng nghe cổng 8080 và không thay `docker run -p` hoặc cấu hình mạng Compose. `VOLUME` không tự chứa dữ liệu bền vững trong image; việc mount volume xảy ra khi container chạy.

### Xem image config bằng CLI

```bash
docker image inspect alpine:3.21
```

Kết quả dạng JSON có các trường Engine cung cấp, có thể gồm `Id`, `RepoTags`, `RepoDigests`, `Config`, `RootFS`, kích thước và thông tin nền tảng. Truy vấn những trường cần thiết thay vì đọc một JSON dài:

```bash
docker image inspect --format '{{json .Config}}' alpine:3.21

docker image inspect --format \
  'id={{.Id}} architecture={{.Architecture}} os={{.Os}}' \
  alpine:3.21

docker image inspect --format '{{json .Config.Env}}' alpine:3.21
docker image inspect --format '{{json .Config.Labels}}' alpine:3.21
```

Có thể áp dụng các mẫu tương tự cho image do bạn tự build. Giá trị một trường có thể rỗng hoặc không tồn tại tùy image và phiên bản Engine; `docker image inspect` là **ảnh chụp metadata của image cụ thể ở local Engine**, không nhất thiết trình bày toàn bộ manifest đa kiến trúc từ registry.

### Image config không phải container config

Lúc tạo container, Docker lấy các mặc định từ image rồi áp dụng những ghi đè từ `docker run`/Compose: command, environment, user, hostname, mount, network, resource limit, label và các tùy chọn runtime khác. Do đó:

```bash
# Metadata gốc trong image
docker image inspect --format '{{json .Config.Env}}' alpine:3.21

# Metadata của container đã được tạo
docker container inspect --format '{{json .Config.Env}}' demo-container
```

Lệnh thứ hai yêu cầu container `demo-container` tồn tại. Hai danh sách có thể khác nhau vì biến môi trường ở container được cấu hình thêm hoặc ghi đè. Tương tự, các giới hạn CPU/RAM thường thuộc cấu hình chạy của container/cgroups, **không phải nội dung các filesystem layer**.

## 4. Lịch sử tạo image: `docker history` phản ánh điều gì?

Lịch sử build là một danh sách bản ghi mô tả các bước tạo image hoặc metadata gắn với chúng. Trong CLI:

```bash
docker image history alpine:3.21
```

Có thể xem đầy đủ thông tin lệnh được giữ lại:

```bash
docker image history --no-trunc alpine:3.21
```

Các cột thường có:

| Trường hiển thị | Cách diễn giải |
| --- | --- |
| `IMAGE` | ID lớp/trung gian như CLI trình bày; có thể là `<missing>` ở các dòng |
| `CREATED` | Thông tin thời gian tạo ghi trong metadata |
| `CREATED BY` | Mô tả lệnh hoặc bước builder đã dùng, có thể không giống nguyên văn Dockerfile |
| `SIZE` | Kích thước gắn với thay đổi của bước, không phải luôn là dung lượng đĩa riêng biệt |
| `COMMENT` | Ghi chú do công cụ build tạo khi có |

Docker history thường được hiển thị **theo chiều từ bước mới nhất ở trên xuống các bước cũ hơn**. Nó giúp nhận biết build đã tạo ra những thay đổi gì và vị trí nào có khả năng tăng kích thước, nhưng cần hiểu rõ giới hạn.

**History entry không đồng nghĩa filesystem layer.** Một bước `ENV` hoặc `LABEL` có thể tạo bản ghi lịch sử nhưng không có layer filesystem tương ứng (`empty_layer` trong metadata OCI/Docker). `RUN`, `COPY`, `ADD` thường liên quan đến thay đổi filesystem, nhưng builder có thể hợp nhất, tối ưu hoặc tạo kết quả trống tùy trường hợp. Không nên dùng **số dòng history** làm **số filesystem layer**.

Ngoài ra, `CREATED BY` là mô tả từ builder, **không phải bản sao tin cậy của Dockerfile gốc**. BuildKit có thể trình bày lệnh với tiền tố/thông tin bổ sung; image được import, squash, build nhiều stage hoặc tạo bằng công cụ khác có thể có lịch sử khác mong đợi.

### History hỗ trợ nhưng không chứng minh nguồn gốc

Lịch sử có thể hữu ích để rà soát những lệnh đáng chú ý như cài package hoặc tải dependency. Nhưng một image có `CREATED BY` trông hợp lý **không chứng minh nguồn gốc an toàn**; thông tin này có thể thiếu, bị biến đổi hoặc do công cụ tạo image ghi.

Để truy vết chuỗi cung ứng, cần kết hợp digest, nguồn registry, commit/revision, SBOM, provenance/attestation, chữ ký và chính sách xác minh phù hợp. Không suy ra image là an toàn chỉ vì `docker history` không chứa lệnh đáng ngờ.

## 5. Image ID, tag, manifest digest và layer digest

Có nhiều định danh liên quan đến một image; việc nhầm chúng làm phức tạp phát hành và chẩn đoán.

| Thuật ngữ | Dạng minh họa | Thực chất |
| --- | --- | --- |
| **Tên và tag** | `my-api:1.2` | Tham chiếu con người dùng; tag có thể được trỏ lại tới artifact khác |
| **Image ID cục bộ** | `sha256:<digest>` | Thông thường là digest của image **config JSON** mà local Engine đang quản lý |
| **RepoDigest** | `registry.example/my-api@sha256:<digest>` | Tham chiếu content-addressed tại registry, thường là digest của manifest hoặc index |
| **Manifest digest** | `sha256:<digest>` | Digest của **manifest**, khác config digest |
| **Layer digest trong manifest** | `sha256:<digest>` | Digest của blob layer khi phân phối, thường là nội dung đã nén |
| **DiffID** | `sha256:<digest>` | Digest của filesystem layer ở dạng **chưa nén** |

**Không nên mặc định `image ID = RepoDigest = layer digest`.** Chúng có thể có cùng tiền tố `sha256:` nhưng băm **những đối tượng khác nhau**.

Đối với các image OCI/Docker thông dụng:

- Manifest tham chiếu đến **config digest** và danh sách **layer blob digest**.
- Image config chứa `rootfs.diff_ids`: các digest **chưa nén** của các filesystem diff theo thứ tự.
- Lịch sử (`history`) có thể có nhiều bản ghi hơn số `diff_ids` vì một số bước chỉ thay đổi metadata.
- Layer có thể được nén bằng gzip, zstd hoặc định dạng khác tùy media type/builder/registry; digest của blob nén **không nhất thiết** bằng DiffID sau giải nén.
- Một image index có thể tham chiếu nhiều manifest nền tảng; digest của **index** khác digest của từng manifest/config thành viên.

### Ví dụ kiểm tra những trường local

```bash
docker image inspect --format 'id={{.Id}}' alpine:3.21
docker image inspect --format 'tags={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'repo_digests={{json .RepoDigests}}' alpine:3.21
docker image inspect --format 'diff_ids={{json .RootFS.Layers}}' alpine:3.21
```

`.RootFS.Layers` thường hiển thị dãy DiffID trong biểu diễn của Docker Engine. `.RepoDigests` có thể **rỗng** với image build hoàn toàn cục bộ chưa được pull/push theo cách tạo digest tham chiếu registry; không được coi mảng rỗng là image hỏng.

Để quan sát index/manifest trong registry mà không nhầm với image đã chọn nền tảng ở local Engine, có thể dùng công cụ hỗ trợ registry như:

```bash
# Cần kết nối registry và phiên bản Docker Buildx hỗ trợ lệnh này
docker buildx imagetools inspect nginx:alpine
```

Thông tin trả về phụ thuộc image/registry và công cụ. `docker image inspect` cùng `docker buildx imagetools inspect` phục vụ **hai góc nhìn khác nhau**: local image đã có và artifact/manifest trên registry.

### Vì sao pin digest giúp kiểm soát phiên bản?

Nếu chỉ dùng `image: my-api:latest`, tag `latest` có thể thay đổi theo lần push. Dùng tham chiếu theo digest như:

```text
registry.example/team/my-api@sha256:<digest-thuc-te>
```

giúp chỉ định nội dung artifact do registry cung cấp theo digest đã chọn. Chuỗi `<digest-thuc-te>` ở đây là placeholder, không phải digest có thể chạy ngay.

Tuy nhiên **pin digest không thay thế việc tin cậy nguồn**. Một artifact độc hại cũng có digest bất biến. Cần xác minh provenance, chữ ký nếu quy trình yêu cầu, chính sách nguồn và các bản cập nhật bảo mật. Với image đa nền tảng, phải hiểu digest đang pin **index** hay **manifest của một nền tảng**.

## 6. Phân biệt các loại lớp khi container chạy

Khi tạo container từ image, Docker không sửa trực tiếp các filesystem layer bất biến của image. Một cách triển khai phổ biến tạo thêm **lớp ghi được** cho container và kết hợp với các lớp image.

```mermaid
flowchart TB
    B["Image base layers: read-only"] --> C["Image application layers: read-only"]
    C --> W["Container writable layer: copy-on-write"]
    W --> V["Filesystem hợp nhất mà tiến trình nhìn thấy"]
    VOL["Named volume hoặc bind mount"] -. "Gắn tại đường dẫn được chọn" .-> V
```

Khi container viết vào một file có nguồn từ image, cơ chế copy-on-write có thể tạo bản sao/đổi trạng thái ở lớp ghi. Khi container bị xóa, **lớp ghi của container** thường bị xóa cùng nó. Ngược lại, named volume/bind mount là tài nguyên lưu trữ độc lập theo chính sách của Docker và host.

| Thao tác | Hệ quả chính |
| --- | --- |
| `docker restart CONTAINER` | Dùng lại cùng đối tượng container, không tự tạo image mới |
| `docker rm CONTAINER` | Xóa đối tượng container và lớp ghi của nó |
| `docker run IMAGE` | Tạo container khác với lớp ghi riêng |
| Bind mount một thư mục host | Tạo góc nhìn dữ liệu ở host tại đường dẫn mount của container |
| Named volume | Dữ liệu có vòng đời riêng, có thể dùng lại cho container khác |
| Build lại cùng tag image | Có thể tạo image/config/layer mới; container cũ không tự chuyển phiên bản |

Image filesystem layers **không phải nơi thích hợp để giữ database hoặc dữ liệu nghiệp vụ thay đổi liên tục**. Dockerfile nên tạo artifact ứng dụng ổn định; dữ liệu bền vững cần có thiết kế volume hoặc dịch vụ lưu trữ tương ứng.

## 7. Thực hành: quan sát layer, metadata và lịch sử

Phần này dùng một Dockerfile nhỏ và ba phiên bản build để chứng minh:

- Sửa **metadata** (`LABEL`) có thể đổi image ID nhưng giữ nguyên dãy DiffID của filesystem.
- Sửa **nội dung file được `COPY`** làm thay đổi nội dung filesystem.
- `docker image history` có thể có dòng metadata không tương ứng với một filesystem diff mới.

**Điều kiện:** có Docker Engine hoặc Docker Desktop chạy Linux containers, Docker CLI có quyền build image, truy cập được `alpine:3.21`, và có thư mục thực hành riêng trên máy chạy CLI. Lệnh ví dụ dùng cú pháp Bash/sh; nếu làm trong PowerShell, có thể tạo hai file bằng editor và chạy các lệnh Docker giống tương ứng.

### Bước 1. Tạo file đầu vào

Tạo `message.txt`:

```text
Hello from image layer v1
```

Tạo `Dockerfile` cùng thư mục:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY message.txt /app/message.txt
RUN printf 'generated at build\n' > /app/build-info.txt

ENV APP_MODE=demo
LABEL org.opencontainers.image.title="layer-lab" \
      org.opencontainers.image.version="1.0"

CMD ["sh", "-c", "cat /app/message.txt && cat /app/build-info.txt && echo mode=$APP_MODE"]
```

**Phân tích trước khi build:**

- `FROM` chọn base image; các layer của base có thể được tái sử dụng.
- `WORKDIR /app` thiết lập thư mục làm việc và có thể tạo thư mục khi nó chưa tồn tại.
- `COPY` đưa file vào filesystem image; nội dung file thuộc một filesystem diff.
- `RUN` thực thi lúc build và tạo file `build-info.txt` trong filesystem image.
- `ENV` và `LABEL` ghi metadata config; chúng không tạo file `APP_MODE` hay file label trong `/app`.
- `CMD` ghi lệnh chạy mặc định; nó **không được thực thi khi build**.

### Bước 2. Build image phiên bản 1

```bash
docker build -t layer-lab:v1 .

docker image ls layer-lab
docker image history layer-lab:v1
docker image history --no-trunc layer-lab:v1
```

Quan sát các dòng `COPY`, `RUN`, `ENV`, `LABEL` và `CMD` hoặc biểu diễn tương ứng do builder tạo. Không kỳ vọng mỗi dòng của Dockerfile trở thành đúng một filesystem layer có kích thước lớn hơn 0.

Kiểm tra config và DiffID:

```bash
docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  layer-lab:v1

docker image inspect --format \
  'env={{json .Config.Env}} cmd={{json .Config.Cmd}}' \
  layer-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' \
  layer-lab:v1
```

Có thể chạy container ngắn hạn để nhìn góc nhìn filesystem sau khi áp dụng các layer:

```bash
docker run --rm layer-lab:v1
```

Kết quả dự kiến gồm nội dung `message.txt`, dòng `generated at build` và `mode=demo`.

### Bước 3. Chỉ đổi metadata rồi build phiên bản 2

Trong `Dockerfile`, **chỉ thay**:

```dockerfile
org.opencontainers.image.version="1.0"
```

thành:

```dockerfile
org.opencontainers.image.version="1.1"
```

Sau đó:

```bash
docker build -t layer-lab:v2 .

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v1

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v2
```

Trong điều kiện ví dụ và đầu vào filesystem không đổi, **ID config của hai image dự kiến khác nhau** vì giá trị label khác, trong khi **dãy filesystem DiffID dự kiến giống nhau**. Đây là minh họa cốt lõi cho sự khác nhau giữa **metadata image** và **nội dung layer**.

Nếu kết quả khác kỳ vọng, hãy kiểm tra xem đầu vào build, phiên bản base image, platform, builder, nội dung `RUN` hoặc những yếu tố không xác định đã thay đổi hay chưa. Một build không hoàn toàn tái lập có thể thay đổi layer ngay cả khi Dockerfile trông tương tự.

### Bước 4. Đổi nội dung file rồi build phiên bản 3

Sửa `message.txt` thành:

```text
Hello from image layer v3 - content changed
```

Build:

```bash
docker build -t layer-lab:v3 .

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v2

docker image inspect --format \
  'id={{.Id}} diff_ids={{json .RootFS.Layers}}' \
  layer-lab:v3

docker image history layer-lab:v3
docker run --rm layer-lab:v3
```

Dãy DiffID **dự kiến khác** vì file được `COPY` thay nội dung. Một số bước sau `COPY` có thể được build lại do cache của chúng phụ thuộc vào kết quả lớp trước, dù đầu ra filesystem riêng của một bước có thể tình cờ giống trước. Không kết luận mọi DiffID phía trên nhất thiết đều đổi nếu không kiểm tra nội dung thực tế.

### Bước 5. Tag là tham chiếu, không phải sao chép layer

```bash
docker tag layer-lab:v1 layer-lab:alias

docker image inspect --format \
  'id={{.Id}} tags={{json .RepoTags}}' \
  layer-lab:v1

docker image inspect --format \
  'id={{.Id}} tags={{json .RepoTags}}' \
  layer-lab:alias
```

Hai tham chiếu này cùng chỉ vào **một image ID** khi vừa gắn tag. `docker tag` không build lại image và không tự tạo filesystem layer mới. Điều đó khác hẳn việc thay `LABEL` rồi build một image có config mới.

### Bước 6. Dọn dẹp image thử nghiệm

```bash
docker image rm \
  layer-lab:alias \
  layer-lab:v1 \
  layer-lab:v2 \
  layer-lab:v3
```

Chỉ xóa những image tag **do bài tập tạo ra**. Nếu image đang được container khác sử dụng, Docker có thể từ chối xóa; hãy kiểm tra container liên quan, không tự thêm `-f` để ép xóa. Xóa tag không đồng nghĩa xóa mọi blob vẫn được image/cache khác tham chiếu.

## 8. Build cache, thứ tự lệnh và tác động đến layer

BuildKit có thể tái sử dụng kết quả những bước build trước nếu đầu vào liên quan không đổi. Khi cache hit, builder không cần chạy lại bước đó theo cùng cách như cache miss. Thiết kế Dockerfile nên giúp các bước ít đổi được dùng lại mà vẫn tạo artifact đúng.

Ví dụ Node.js:

```dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/

CMD ["node", "src/server.js"]
```

Ví dụ minh họa (giả định có `package-lock.json` và thư mục `src/` hợp lệ): việc tách `COPY` manifest dependency và `npm ci` trước khi `COPY src/` giúp thay đổi source code thông thường không tự làm thay đổi đầu vào của bước cài dependency. Nếu đặt `COPY . .` trước `RUN npm ci`, các thay đổi không liên quan có thể khiến bước cài dependency bị mất cache.

**Tuy nhiên cache key không đơn giản bằng “hash của dòng Dockerfile”.** BuildKit xét instruction và các đầu vào liên quan như filesystem context, mount, platform, build args và dữ liệu dependency tùy loại thao tác. Thời điểm, nguồn mạng hoặc command không xác định có thể ảnh hưởng tính tái lập ngay cả khi một số cache key không đổi.

### `RUN` và lớp filesystem

Mỗi bước `RUN` có thể tạo filesystem diff; gộp những thao tác phụ thuộc nhau trong cùng `RUN` có thể tránh để lại dữ liệu tạm ở layer trước, ví dụ:

```dockerfile
RUN apk add --no-cache ca-certificates \
    && update-ca-certificates
```

Không nên gộp mọi lệnh vào một `RUN` cực dài chỉ để “ít layer”: điều đó có thể làm cache kém hiệu quả, khó kiểm tra và khó bảo trì. Tối ưu phải cân bằng **tính tái lập, độ nhỏ artifact, cache và tính rõ ràng**. Gói `apk add` trong ví dụ chỉ mang tính minh họa cho base Alpine; với base khác, dùng package manager phù hợp.

### `RUN --mount` của BuildKit không nhất thiết tạo nội dung image

BuildKit có các mount chuyên dụng khi build:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=cache,target=/var/cache/apk \
    echo "Build step with a cache mount"
```

Mount loại `cache` tạo vùng dữ liệu được builder quản lý để tái sử dụng giữa các build; **nội dung cache mount không tự trở thành filesystem layer cuối**. Tương tự, `RUN --mount=type=secret` cấp dữ liệu bí mật tạm thời cho một bước build theo cấu hình của builder; dữ liệu secret không được tự động sao chép vào layer image, nhưng script vẫn có thể cố ý ghi ra output nếu lập trình sai.

Đừng nhầm **cache của BuildKit** với **các layer được đẩy lên registry** hoặc **lớp ghi của container**. Các cơ chế có vòng đời và mục đích khác nhau.

## 9. Lịch sử, metadata và bảo mật chuỗi cung ứng

Vì config, history và layer được phân phối cùng image theo cơ chế tương ứng, người có quyền truy cập artifact có thể xem nhiều thông tin mà tác giả Dockerfile không ngờ tới.

### Điều không được đưa vào image

- **Password, token, private key hoặc chứng chỉ private** trong `COPY`, `ADD`, `RUN`, `ENV` hoặc `LABEL`.
- Dữ liệu nhạy cảm được download ở một layer rồi `rm` ở layer tiếp theo.
- Secret được truyền qua build arg mà sau đó vô tình xuất hiện trong history, config, provenance hoặc log build.
- File `.env`, `.ssh`, cache credential hoặc tài liệu nội bộ nằm trong build context không cần thiết.

`ARG` không tự động là cơ chế lưu secret an toàn. Mặc dù một build arg không nhất thiết còn như biến môi trường của container, giá trị của nó vẫn có thể lộ qua lệnh, history, cache hoặc metadata build tùy cách sử dụng và builder.

Cách thực hành tốt:

1. **Dùng `.dockerignore`** để giảm build context và loại file không cần đưa vào build.
2. **Dùng BuildKit secrets/SSH mounts** để cấp credential ở thời điểm build, và bảo đảm lệnh không ghi chúng vào artifact.
3. **Dùng multi-stage build** để chỉ đưa binary/artifact cần thiết vào image cuối thay vì toàn bộ compiler, source và thư mục tạm.
4. **Kiểm tra image cuối** bằng `docker image inspect`, `docker image history --no-trunc` và công cụ scan phù hợp; khi cần, kiểm tra nội dung layers theo quy trình được phê duyệt.
5. **Gắn metadata nguồn gốc** có kiểm soát như revision, source repo và build version, nhưng không coi label tự khai báo là bằng chứng tin cậy.
6. **Pin và xác minh artifact** bằng digest cùng chữ ký, provenance/attestation, SBOM và chính sách nguồn khi yêu cầu.

`docker image history --no-trunc` có thể làm lộ những giá trị đã được nhúng trong lệnh build; vì thế khi chia sẻ kết quả chẩn đoán, phải rà soát và che thông tin nhạy cảm trước khi dán vào issue, chat hoặc log.

### Image đa kiến trúc cần được kiểm tra theo nền tảng

Một tag như `nginx:alpine` có thể tham chiếu image index chứa nhiều manifest. Hai máy khác kiến trúc có thể pull **hai cấu hình/layer khác nhau** từ cùng tag hoặc digest của index. Khi so sánh kết quả `docker image inspect`, cần ghi lại OS/architecture/variant và manifest tương ứng.

Thao tác build multi-platform qua Buildx có thể tạo thêm artifact như attestation tùy cấu hình và output; những artifact đó không nên bị hiểu nhầm là filesystem layer mà container sẽ mount.

## 10. Chẩn đoán vấn đề liên quan đến layer và history

| Triệu chứng | Nguyên nhân có thể | Cách tiếp cận |
| --- | --- | --- |
| Sửa `LABEL` nhưng image ID đổi dù file vẫn như cũ | Config JSON thay đổi, filesystem DiffID có thể giữ nguyên | So sánh `.Id`, `.Config.Labels`, `.RootFS.Layers` |
| `docker history` có nhiều dòng hơn số layer | Metadata-only history entries không có filesystem diff | Phân biệt `.RootFS.Layers` với history |
| Build sau chậm dù chỉ sửa vài file | Cache bị invalidated do thứ tự `COPY`/`RUN`, context thay đổi hoặc cấu hình build | Kiểm tra Dockerfile và log BuildKit, tối ưu các bước phụ thuộc |
| Xóa file ở bước sau nhưng image vẫn lớn | Nội dung tồn tại trong layer trước và chỉ bị whiteout che đi | Tránh sinh file lớn ở layer trước; dùng multi-stage hoặc cleanup trong cùng bước |
| `docker image ls` cộng dồn lớn hơn dung lượng đĩa thực | Nhiều image dùng chung layer, cách tính kích thước khác | Kiểm tra `docker system df -v`, driver/snapshotter và filesystem |
| Image ID giống nhưng RepoTags khác nhau | Nhiều tag trỏ tới cùng config/image | Xem `.RepoTags` và quy trình gắn tag |
| `RepoDigests` rỗng với image tự build | Artifact chưa có tham chiếu digest registry được local Engine ghi nhận | Xác minh cách build/push/pull, không coi đó là lỗi image |
| Cùng tag nhưng máy khác có layer khác | Tag thay đổi, khác platform, khác registry/mirror hoặc builder | So sánh digest, OS/arch và nguồn registry |
| `docker restart` vẫn chạy file ứng dụng cũ | Container giữ rootfs/image đã dùng khi được tạo | Triển khai container mới từ image mới, giữ dữ liệu ở volume |
| Label cho biết version đúng nhưng binary không khớp | Metadata khai báo không phản ánh đúng nội dung thực | Đối chiếu binary/file, digest, source, attestation và pipeline |
| Có secret trong `docker history` hoặc layer | Secret đã được lưu vào artifact hoặc metadata build | Thu hồi/rotate secret, sửa build, tạo và phát hành image sạch; không chỉ xóa tag |
| Kết quả `docker history` thiếu Dockerfile gốc | History do builder tạo, có thể rút gọn hoặc biến đổi | Dựa thêm vào repository/source/provenance đáng tin cậy |

Để kiểm tra nhanh mà không mở shell trong container:

```bash
docker image inspect IMAGE
docker image history --no-trunc IMAGE
docker image ls
docker system df -v
```

Thay `IMAGE` bằng tham chiếu thực. `docker system df -v` báo dung lượng từ góc nhìn Docker Engine và cache mà Engine quản lý, không thay thế đo đạc toàn bộ filesystem của host. Khi làm trên nhiều máy, dùng `docker context show` để xác nhận Engine được CLI kết nối.

## 11. Quy trình thực tế khi phát hành một image

Giả sử nhóm triển khai muốn phát hành `orders-api` từ `1.0` lên `1.1`. Thay vì chỉ build rồi gắn tag `latest`, một quy trình có thể là:

1. **Xác định đầu vào:** Dockerfile, base image, package lockfile, source revision và nền tảng đích.
2. **Build có kiểm soát:** dùng BuildKit, `.dockerignore`, multi-stage và các cơ chế cấp secret an toàn.
3. **Quan sát artifact:** kiểm tra `Config`, `RootFS.Layers`, history, image size và các dấu hiệu dữ liệu không mong muốn.
4. **Kiểm tra ứng dụng:** tạo container thử nghiệm và xác minh hành vi; lưu ý thay `CMD`/`ENV` chỉ ảnh hưởng cấu hình mặc định, có thể bị ghi đè khi chạy.
5. **Quét và xác minh:** thực hiện scan, SBOM, provenance/chữ ký theo yêu cầu chính sách.
6. **Xuất bản và ghi digest:** ghi lại digest của manifest hoặc image index từ registry, kèm nền tảng và thông tin build cần truy vết.
7. **Triển khai image đã chọn:** dùng digest khi phù hợp, tạo container mới thay vì chỉ `docker restart` container cũ.
8. **Quan sát sau triển khai:** đối chiếu image ID/digest, container ID, log, healthcheck, giới hạn tài nguyên và kết quả truy cập.

Quy trình này cho thấy **layer**, **metadata**, **history**, **runtime config** và **registry digest** là những mắt xích khác nhau. Sự nhất quán giữa chúng cần được kiểm chứng thay vì suy diễn từ tên tag hoặc một dòng history.

## 12. Tự kiểm tra kiến thức

1. Docker image thường gồm những thành phần nào? Image manifest khác image config ở đâu?
2. Filesystem layer biểu diễn toàn bộ thư mục hay phần thay đổi so với lớp dưới?
3. Vì sao tạo secret trong một lớp rồi xóa ở lớp sau không bảo đảm secret biến mất khỏi image?
4. `LABEL` và `ENV` khác `COPY` và `RUN` ở tác động đối với metadata và filesystem như thế nào?
5. Một history entry có luôn tương ứng với đúng một filesystem layer không? Vì sao?
6. `docker image inspect --format '{{json .RootFS.Layers}}' ...` cho thấy loại digest nào theo cách biểu diễn thông dụng?
7. Image ID, `RepoDigest` và layer blob digest có phải ba tên cho cùng một giá trị `sha256` không?
8. Tại sao `RepoDigests` có thể rỗng đối với image build tại máy?
9. Sửa một `LABEL` rồi build lại có thể làm image ID đổi trong khi DiffID giữ nguyên không?
10. Khi sửa nội dung file `COPY`, điều gì có thể xảy ra với cache của những bước build phía sau?
11. Vì sao `docker tag` không giống `docker build`?
12. Dữ liệu ở writable layer của container khác dữ liệu trong image layer hoặc named volume ra sao?
13. Vì sao `docker history --no-trunc` hữu ích nhưng không chứng minh tính an toàn hoặc nguồn gốc của image?
14. Vì sao một tag đa kiến trúc có thể tạo ra image config và layer khác nhau trên hai host?
15. BuildKit cache mount có phải một lớp filesystem mặc định nằm trong image được push không?
16. Những bằng chứng nào cần có ngoài image tag/label để triển khai và xác minh chuỗi cung ứng an toàn?

**Ghi nhớ:** **Filesystem layers** mô tả những thay đổi file có thể chồng lên nhau; **image config** lưu các mặc định chạy và metadata; **history** mô tả các bước tạo image nhưng không trùng một-một với layer. **Image ID, manifest digest, blob digest và DiffID** băm các đối tượng khác nhau; **tag** chỉ là tên tham chiếu có thể thay đổi. Khi tối ưu hoặc khắc phục lỗi Docker image, hãy kiểm tra cả cấu hình, lịch sử, dãy layer, nền tảng và nguồn artifact trước khi triển khai.
