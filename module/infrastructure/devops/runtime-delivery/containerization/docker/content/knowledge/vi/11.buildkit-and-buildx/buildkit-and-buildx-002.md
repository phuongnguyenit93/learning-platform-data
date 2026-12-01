# Builder instance và quản lý bằng docker buildx

Khi mới học Docker, bạn thường chạy `docker build -t api:dev .` và thấy image xuất hiện ngay trong `docker image ls`. Sau đó bạn tạo một builder riêng bằng `docker buildx create --driver docker-container --use`, build lại thành công, nhưng `docker run api:dev` báo không tìm thấy image mới. Một lần khác, builder báo `CACHED` trên laptop nhưng runner CI lại build từ đầu.

Các tình huống này xuất phát từ việc **Docker CLI, Buildx, BuildKit, builder instance và Docker Engine image store không phải cùng một thành phần**. Một builder có môi trường thực thi và vùng cache riêng; cách kết quả build được xuất ra cũng phụ thuộc **driver** và tùy chọn output. Hiểu builder instance là bước nền tảng để tối ưu build, tạo image đa nền tảng, chuyển cache giữa các môi trường và vận hành CI/CD an toàn.

Bài học thuộc chương **BuildKit và Buildx** của module Docker, tập trung vào cách **tạo, chọn, kiểm tra, sử dụng, dừng và xóa builder bằng `docker buildx`**, đồng thời chỉ rõ hệ quả đối với image, cache và cấu hình vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **BuildKit (build engine)**, **Buildx (công cụ CLI)**, **builder instance**, **builder node**, **driver**, **Docker context** và **image store**.
2. Đọc `docker buildx ls` và `docker buildx inspect` để biết builder nào đang được chọn, sử dụng driver nào và có những node/platform nào.
3. Quản lý builder bằng `create`, `use`, `inspect --bootstrap`, `stop`, `rm` mà không làm nhầm với việc tạo hoặc xóa container ứng dụng.
4. Giải thích vì sao `docker buildx build` với driver `docker-container` có thể build thành công nhưng image không xuất hiện trong `docker image ls` nếu thiếu `--load`/`--push` hoặc cấu hình output phù hợp.
5. Chọn builder cho build local, CI, remote build, cache chia sẻ và đa kiến trúc `linux/amd64`/`linux/arm64`.
6. Xác định điểm cần kiểm tra khi gặp lỗi thiếu cache, builder không hoạt động, sai endpoint, lỗi registry/TLS hoặc image không load được.

## 1. BuildKit, Buildx và builder instance là gì?

**BuildKit** là hệ thống thực hiện quá trình xây dựng image: nhận định nghĩa thao tác từ Dockerfile frontend, tổ chức đồ thị công việc, tái sử dụng kết quả cache và tạo các output phù hợp. BuildKit có thể được Docker Engine tích hợp hoặc vận hành thành một dịch vụ `buildkitd` riêng.

**Buildx** là plugin dòng lệnh Docker cung cấp trải nghiệm xây dựng nâng cao trên BuildKit. Nó bổ sung nhóm lệnh `docker buildx ...` để chọn builder, build đa nền tảng, quản lý cache, kiểm tra builder và phân phối kết quả build.

**Builder instance** là cấu hình mà Buildx sử dụng để chỉ định **nơi và cách** một lệnh build được thực hiện. Mỗi instance có tên, driver, một hay nhiều node và endpoint tương ứng. Nó không đồng nghĩa với image được tạo ra hay với container ứng dụng của bạn.

```mermaid
flowchart TD
    U["Người dùng / CI"] --> CLI["Docker CLI + Buildx plugin"]
    CLI --> SEL["Builder instance đang chọn hoặc --builder"]
    SEL --> DRIVER["Driver: docker / docker-container / kubernetes / remote"]
    DRIVER --> N1["BuildKit node A"]
    DRIVER --> N2["BuildKit node B (tùy chọn)"]
    N1 --> CACHE["Build cache"]
    N2 --> CACHE2["Cache của node B"]
    N1 --> ART["Kết quả build"]
    N2 --> ART
    ART --> OUT{"Output đích"}
    OUT --> STORE["Docker image store (--load)"]
    OUT --> REG["Registry (--push)"]
    OUT --> FS["OCI/tar/local output hoặc cache"]
```

Sơ đồ là mô hình khái niệm. Không phải mọi driver hỗ trợ cùng số lượng node, cùng kiểu output hay cùng cache backend. **Một node có thể có cache riêng**, nên việc có nhiều node không đồng nghĩa chúng dùng chung một thư mục cache.

### Phân biệt những thuật ngữ thường bị trộn lẫn

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| Docker CLI | Gửi lệnh quản lý Docker | `docker run`, `docker image ls` |
| Buildx plugin | Điều khiển quá trình build và quản lý builder | `docker buildx build`, `docker buildx ls` |
| BuildKit / `buildkitd` | Thực thi các bước build và quản lý cache | Solver, worker, frontend, exporter |
| Builder instance | Đối tượng được đặt tên mà Buildx lựa chọn | `dev-builder`, `ci-builder` |
| Builder node | Endpoint hoặc môi trường BuildKit thuộc builder | `dev-builder0` |
| Driver | Cơ chế tạo/kết nối BuildKit | `docker`, `docker-container` |
| Docker context | Cấu hình endpoint Docker Engine mà CLI nói chuyện với | `default`, `desktop-linux`, context SSH |
| Image store | Kho image có thể được Docker daemon tương ứng dùng khi `docker run` | Các image thấy bởi `docker image ls` |

**Hãy nhớ:** tạo một builder mới không có nghĩa Docker đã tạo một image; chọn builder khác không tự di chuyển image giữa các Docker daemon; xóa builder không tự xóa các image ứng dụng đã được load hoặc push trước đó.

## 2. Driver quyết định builder được vận hành ở đâu

Buildx hỗ trợ nhiều driver. Driver là lựa chọn quan trọng vì nó ảnh hưởng sự cách ly, khả năng cấu hình, hỗ trợ cache, cách xuất image và nơi dữ liệu build được lưu.

| Driver | BuildKit chạy ở đâu? | Điểm mạnh | Điều cần lưu ý |
| --- | --- | --- | --- |
| `docker` | BuildKit tích hợp với Docker Engine hiện tại | Dễ dùng khi build local; kết quả image thường có ngay trong image store | Cấu hình BuildKit và exporter phụ thuộc phiên bản Engine/image store; không có cùng mức tùy biến như builder độc lập |
| `docker-container` | Một hoặc nhiều container BuildKit được Docker Engine quản lý | Tách biệt cache và cấu hình với builder mặc định, thuận tiện cho Buildx/multi-platform | Build thành công không mặc nhiên load image vào image store; có vòng đời builder container/cache riêng |
| `kubernetes` | Các pod BuildKit trong cụm Kubernetes | Dùng tài nguyên cluster và có thể mở rộng builder | Cần quyền, kubeconfig/namespace và cấu hình hạ tầng phù hợp |
| `remote` | Kết nối đến dịch vụ BuildKit đang chạy ở endpoint từ xa | Tận dụng builder chuyên dụng ngoài Docker host local | Phải tự vận hành và bảo vệ BuildKit endpoint, cache, registry credential |

### Driver `docker`: builder mặc định

Trong cấu hình thông thường, Buildx có builder `default` gắn với Docker context đang dùng. Nó sử dụng driver `docker` và BuildKit tích hợp trong Docker Engine. Đây thường là trải nghiệm của người dùng khi mới cài Docker và chạy `docker build`.

Builder mặc định không phải một container `buildkitd` riêng do Buildx tạo ra theo cơ chế `docker-container`. Bạn thường không cần chạy `docker buildx create` để build một Dockerfile đơn giản.

### Driver `docker-container`: builder riêng

Builder dùng `docker-container` chạy BuildKit trong container do Buildx quản lý. Nó có thể có version BuildKit, thiết lập resource, network, cấu hình registry và cache riêng với builder mặc định.

Ví dụ tạo builder mang tên `learning-builder`:

```bash
docker buildx create --name learning-builder --driver docker-container
```

Lệnh này tạo **cấu hình builder**. Việc tải image BuildKit, khởi động backend hoặc kiểm tra sẵn sàng có thể diễn ra ở bước `--bootstrap` hoặc lần build đầu tiên. Nếu không có Internet và image BuildKit chưa sẵn, bootstrap có thể thất bại; đó là vấn đề về môi trường builder, không nhất thiết do Dockerfile của ứng dụng.

**Lưu ý:** `docker-container` là **driver của quá trình build**, không liên quan trực tiếp đến việc dùng container runtime trong production. Một image do builder này xuất ra vẫn có thể chạy trên Docker Engine tương thích.

## 3. Builder instance, node và Docker context

Một **builder instance** có thể gồm một hay nhiều **node**. Mỗi node đại diện cho một BuildKit endpoint thực thi công việc. Khi cần build nhiều kiến trúc, bạn có thể dùng một node có khả năng build nhiều nền tảng hoặc nhiều node chạy trên những host có kiến trúc khác nhau.

```text
Buildx builder: team-builder
  |
  +-- Node: team-builder0
  |     endpoint: Docker context/host A
  |     BuildKit worker: linux/amd64
  |
  +-- Node: team-builder1
        endpoint: Docker context/host B
        BuildKit worker: linux/arm64
```

Một builder nhiều node có thể phân phối các nền tảng cho node thích hợp. Tuy nhiên, phải bảo đảm endpoint, quyền truy cập, driver và version tương thích. **Không nên giả định các node tự đồng bộ cache hoặc cùng được cấp quyền đến tất cả registry.**

### Docker context không phải builder instance

Xem Docker context:

```bash
docker context ls
docker context show
```

Xem builder:

```bash
docker buildx ls
```

Hai danh sách có thể liên quan nhưng không đồng nhất:

- **Docker context** chọn endpoint Docker Engine cho các lệnh Docker nói chung.
- **Buildx builder** chọn BuildKit backend cho các lệnh Buildx và có thể gắn với một hoặc nhiều endpoint, kể cả endpoint từ xa.
- `docker image ls` thường hỏi **Docker daemon theo context hiện tại**, trong khi một builder `docker-container` có cache kết quả riêng. Bởi vậy có trường hợp build thành công nhưng lệnh liệt kê image không thấy image mới.

Nếu team dùng Docker Desktop, Docker Engine Linux trực tiếp và máy CI từ xa, hãy kiểm tra **cả context lẫn builder** trước khi kết luận một image/cache bị mất.

## 4. Quan sát builder trước khi thay đổi

Các lệnh đọc trạng thái sau là điểm bắt đầu an toàn:

```bash
docker version
docker context show
docker buildx version
docker buildx ls
```

`docker buildx ls` thường có các cột cho builder, node, driver/endpoint, trạng thái, BuildKit version và các nền tảng được phát hiện. Dấu `*` biểu thị builder đang được Buildx chọn. Hình thức hiển thị có thể thay đổi theo phiên bản.

Ví dụ kết quả **minh họa**, không phải giá trị được bảo đảm trên mọi máy:

```text
NAME/NODE         DRIVER/ENDPOINT    STATUS     BUILDKIT      PLATFORMS
default *          docker
 \_ default         \_ default       running    v0.x.x        linux/amd64, ...
learning-builder   docker-container
 \_ learning-builder0 \_ default      inactive   v0.x.x        linux/amd64, ...
```

Không suy đoán rằng danh sách `PLATFORMS` tự bảo đảm mọi Dockerfile đều build thành công cho các nền tảng ấy. Nếu image chứa binary native, dependency hoặc bước biên dịch cho kiến trúc cụ thể, việc build còn phụ thuộc khả năng chạy chương trình đích, cross-compiler và nội dung image.

Kiểm tra chi tiết một builder:

```bash
docker buildx inspect default
```

Với một builder riêng đã tạo:

```bash
docker buildx inspect learning-builder
```

Lệnh `inspect` có thể hiển thị các node, endpoint, trạng thái, version và platform. Thêm `--bootstrap` sẽ chủ động khởi động các node cần thiết và chờ BuildKit sẵn sàng:

```bash
docker buildx inspect learning-builder --bootstrap
```

**Đây không còn chỉ là thao tác đọc:** bootstrap có thể kéo image, tạo/chạy container BuildKit hoặc kết nối tài nguyên backend; nên chỉ thực hiện khi bạn có quyền đối với môi trường đó.

## 5. Tạo, chọn và sử dụng builder

### 5.1. Tạo builder có tên và driver rõ ràng

Trên môi trường thực hành, tạo builder mới:

```bash
docker buildx create \
  --name learning-builder \
  --driver docker-container \
  --use
```

Ý nghĩa:

- `--name learning-builder`: đặt tên dễ nhận biết.
- `--driver docker-container`: yêu cầu dùng BuildKit tách biệt trong container.
- `--use`: chọn builder vừa tạo làm builder hiện hành của Buildx.

Nếu tên đã tồn tại, **không ghi đè hay xóa builder đang sử dụng** chỉ để chạy lại bài thực hành. Hãy kiểm tra `docker buildx ls` và dùng tên khác cho lab.

Khởi tạo backend và xem trạng thái:

```bash
docker buildx inspect learning-builder --bootstrap
docker buildx ls
```

### 5.2. Chuyển giữa các builder

```bash
docker buildx use default
docker buildx use learning-builder
docker buildx ls
```

Khi `use`, bạn đổi **builder được Buildx chọn**. Hành động này không tự chuyển Docker context, không load image của builder cũ và không copy cache.

Có thể chỉ định builder **cho một lệnh** mà không đổi lựa chọn mặc định:

```bash
docker buildx build --builder learning-builder --progress=plain -t demo:dev .
```

Nếu môi trường đã có nhiều builder cùng tên ở các cấu hình khác nhau, hãy kiểm tra endpoint cụ thể. Tên builder không phải bằng chứng bảo mật về máy đang thực hiện công việc.

### 5.3. `docker build` và `docker buildx build` có luôn dùng cùng builder?

Không nên mặc định như vậy.

- `docker buildx build` sử dụng builder được chọn bằng `docker buildx use` hoặc builder được chỉ định bằng `--builder`.
- `docker build` trong luồng sử dụng thông thường lấy **builder mặc định của Docker Engine/context**, kể cả khi Buildx đang chọn một builder tùy chỉnh, trừ khi bạn chỉ định builder phù hợp bằng tùy chọn được hỗ trợ hoặc cấu hình liên quan.
- Biến môi trường `BUILDX_BUILDER` có thể ảnh hưởng lựa chọn builder cho các thao tác Buildx; cần kiểm tra cả môi trường CI và tùy chọn dòng lệnh nếu kết quả không như dự kiến.

Để giảm nhầm lẫn trong một pipeline, ưu tiên ghi rõ:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load -t demo:dev .
```

Lệnh trên chỉ chạy được khi thư mục hiện tại có Dockerfile và build context hợp lệ. Phần thực hành kế tiếp cung cấp một ví dụ đầy đủ.

## 6. Thực hành: builder riêng với image đầu ra và cache

Bài thực hành sử dụng Linux container, image nhỏ và một Dockerfile không cần mã nguồn bên ngoài. Cần Docker CLI có Buildx plugin, Docker Engine hoặc Docker Desktop đã khởi động, quyền build và khả năng tải base image `alpine:3.21` nếu chưa có. Các ví dụ shell dùng cú pháp Bash/WSL; trên PowerShell có thể gõ cùng lệnh thành một dòng.

**Chỉ thực hiện trên môi trường thử nghiệm.** Các lệnh `create`, `stop` và `rm` tác động lên builder được nêu tên; hãy tránh dùng tên trùng builder phục vụ CI/nhóm.

### Bước 1 – Tạo thư mục lab và Dockerfile

Tạo thư mục riêng, ví dụ `buildx-lab`, với tệp `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG GREETING=hello
RUN printf '%s\n' "$GREETING" > /greeting.txt

CMD ["cat", "/greeting.txt"]
```

Image tạo ra sẽ in từ `/greeting.txt` khi chạy container. Không cần publish port, volume hoặc chạy daemon ứng dụng.

### Bước 2 – Ghi nhận builder trước khi thử

```bash
docker context show
docker buildx ls
```

Ghi lại builder đang có dấu `*`, đặc biệt nếu máy có nhiều Docker context. Điều này giúp khôi phục lựa chọn ban đầu sau bài lab.

### Bước 3 – Tạo builder chuyên dụng và bootstrap

```bash
docker buildx create --name learning-builder \
  --driver docker-container --use

docker buildx inspect learning-builder --bootstrap
docker buildx ls
```

Nếu `learning-builder` đã tồn tại từ lần thử trước, dùng tên khác hoặc dọn có kiểm soát sau khi xác định nó không chứa cache cần giữ. Bootstrap có thể cần kéo image BuildKit và tạo container backend.

### Bước 4 – Build và chủ động đưa image vào Docker Engine

```bash
docker buildx build \
  --builder learning-builder \
  --progress=plain \
  --load \
  -t buildx-lab:loaded \
  .

docker image ls buildx-lab
docker run --rm buildx-lab:loaded
```

Kết quả mong đợi của lệnh `docker run`:

```text
hello
```

**Vì sao dùng `--load`?** Driver `docker-container` không tự bảo đảm image được nạp vào image store Docker Engine sau mỗi build. `--load` yêu cầu xuất kết quả theo kiểu `docker` vào image store phù hợp, nên `docker run buildx-lab:loaded` có thể tìm thấy image.

### Bước 5 – Build mà không khai báo output

```bash
docker buildx build \
  --builder learning-builder \
  --progress=plain \
  -t buildx-lab:cache-only \
  .
```

Với cấu hình `docker-container` thông thường, lệnh build thành công nhưng kết quả image chỉ được giữ trong cache builder; bạn có thể thấy thông báo rằng kết quả không được tải vào image store. Kiểm tra:

```bash
docker image inspect buildx-lab:cache-only
```

Lệnh `inspect` được kỳ vọng **không tìm thấy tag mới** trong image store local. Nó không phải lỗi nếu bạn chủ đích chỉ cần kết quả cache.

**Ngoại lệ cần biết:** một số cấu hình Buildx/driver hỗ trợ tùy chọn tự load, chẳng hạn `default-load=true` ở những phiên bản phù hợp. Khi builder đã được thiết lập tự load hoặc có output khác, kết quả có thể khác ví dụ. Hãy xem driver options thực tế trước khi kết luận. Đối với bài lab, điều cần học là **output không mặc nhiên giống nhau giữa các driver**.

Nếu muốn dùng image đã build, build lại với `--load` (có thể tận dụng cache):

```bash
docker buildx build --builder learning-builder \
  --load -t buildx-lab:cache-only .
```

### Bước 6 – Quan sát cache

Chạy lại cùng bản dựng:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load -t buildx-lab:loaded .
```

Trong output của BuildKit, các bước phù hợp có thể được ghi là `CACHED`. Bạn cũng có thể xem mức dùng cache mà builder báo cáo:

```bash
docker buildx du --builder learning-builder
```

`docker buildx du` chỉ cung cấp góc nhìn cache của builder được chỉ định, không tương đương `docker system df` cho toàn bộ Docker Engine. Cache có thể bị loại theo chính sách dọn dữ liệu hoặc khác khi build trên một builder khác.

Thử thay tham số build để thấy bước phụ thuộc được thực hiện lại:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load \
  --build-arg GREETING=bonjour \
  -t buildx-lab:bonjour .

docker run --rm buildx-lab:bonjour
```

Kết quả dự kiến: `bonjour`. Giá trị `ARG` làm thay đổi nội dung `/greeting.txt` ở build time; ứng dụng runtime chỉ đọc file kết quả, không phụ thuộc biến `ARG` tự tồn tại khi chạy.

### Bước 7 – Khôi phục builder và dọn lab

Nếu bạn đã ghi nhận builder cũ và muốn quay về `default`:

```bash
docker buildx use default
```

Nếu ban đầu đang dùng builder khác, chọn lại **tên cũ** tương ứng thay vì mặc định ép về `default`. Chỉ xóa builder thử nghiệm khi chắc chắn nó không được job khác dùng:

```bash
docker buildx stop learning-builder
docker buildx rm learning-builder
```

`stop` dừng backend được builder quản lý mà không nhất thiết xóa builder config/cache; `rm` loại bỏ builder instance và có thể dọn tài nguyên/cache của backend tùy driver và các tùy chọn giữ trạng thái. **Đừng dùng `rm` trên builder đang phục vụ CI hoặc chứa cache mà team cần.**

Các image đã `--load` như `buildx-lab:loaded` vẫn là tài nguyên trong image store Docker Engine, không nhất thiết biến mất khi builder bị xóa. Có thể dọn riêng khi không còn cần:

```bash
docker image rm buildx-lab:loaded buildx-lab:cache-only buildx-lab:bonjour
```

Nếu một tag không được load hoặc đã bị xóa, bỏ nó khỏi lệnh dọn. Không xóa image có container khác đang dùng.

## 7. Quản lý vòng đời builder an toàn

Các lệnh quản lý chính có ý nghĩa khác nhau:

| Lệnh | Tác động | Nên dùng khi |
| --- | --- | --- |
| `docker buildx ls` | Liệt kê builder và node; đọc trạng thái | Muốn biết builder đang có và đang chọn |
| `docker buildx create` | Tạo cấu hình builder/nodes theo driver | Cần builder chuyên dụng cho local, CI hoặc remote |
| `docker buildx use NAME` | Chọn builder cho các lệnh Buildx | Đổi backend build đang dùng |
| `docker buildx inspect NAME` | Xem thông tin cấu hình và trạng thái | Chẩn đoán driver, endpoint, platform |
| `docker buildx inspect NAME --bootstrap` | Khởi động/kiểm tra backend BuildKit | Sau khi tạo builder hoặc khi node chưa chạy |
| `docker buildx stop NAME` | Dừng các node BuildKit thuộc builder khi driver hỗ trợ | Muốn ngừng sử dụng tài nguyên nhưng chưa xóa cấu hình |
| `docker buildx rm NAME` | Gỡ builder instance, tác động đến tài nguyên backend tùy driver | Builder không còn được sử dụng |
| `docker buildx du --builder NAME` | Xem mức sử dụng cache builder | Quan sát dung lượng cache |
| `docker buildx prune --builder NAME` | Dọn build cache của builder đích theo tùy chọn | Giải phóng dung lượng có chủ đích |
| `docker buildx build --builder NAME ...` | Chạy build bằng builder được chỉ rõ | Pipeline có nhiều builder, cần tránh mơ hồ |

Đọc trạng thái không đồng nghĩa tạo hoặc xóa tài nguyên. Đặc biệt, `--bootstrap`, `stop`, `rm` và `prune` có thể thay đổi tài nguyên thực tế.

### `prune` khác `rm`

`docker buildx prune` dọn **cache record** mà builder quản lý theo chính sách/tùy chọn lọc; nó không phải lệnh xóa builder. Ngược lại, `docker buildx rm` xóa định nghĩa builder và có thể dọn tài nguyên backend.

Trước khi dọn cache:

- Kiểm tra đúng builder bằng `docker buildx ls` và `docker buildx inspect`.
- Xác nhận có job nào đang build hoặc đang dựa vào warm cache không.
- Xem dung lượng bằng `docker buildx du --builder NAME`.
- Dự kiến rằng lần build sau có thể chậm hơn vì phải tạo cache lại.

Không chạy lệnh prune diện rộng chỉ vì đang chẩn đoán một lỗi Dockerfile. Nếu một image cần được giữ cho rollback, hãy bảo đảm nó đã được **xuất thành hiện vật** phù hợp và được lưu ở nơi quản lý chính thức; cache của builder không phải kho phát hành.

## 8. Output của builder: `--load`, `--push` và các dạng export

Một bản dựng có thể thành công nhưng **không sinh ra image có thể chạy trong Docker daemon local** nếu chưa chọn output phù hợp. Hãy tách hai việc:

1. Builder tạo được kết quả build.
2. Kết quả được **xuất** đến đích cần sử dụng.

```mermaid
flowchart TD
    B["docker buildx build"] --> K["BuildKit tạo kết quả"]
    K --> C["Kết quả/cache ở builder"]
    C --> A{"Chọn output"}
    A -->|"--load"| L["Image store Docker Engine"]
    A -->|"--push"| R["Container registry"]
    A -->|"--output ..."| O["Tar / OCI / local filesystem"]
    A -->|"Không output ở driver độc lập"| X["Kết quả có thể chỉ nằm trong cache"]
```

### `--load`

```bash
docker buildx build --builder learning-builder \
  --platform linux/amd64 --load -t app:local .
```

`--load` tương đương yêu cầu xuất qua exporter kiểu `docker` đến Docker Engine image store. Đây thường là lựa chọn thích hợp cho **một nền tảng** khi cần chạy image local ngay.

Việc nạp image đa nền tảng phụ thuộc driver và khả năng image store; image store truyền thống không hỗ trợ tải một multi-platform manifest list theo cách `--load` thông thường. Không coi `--load` là phương án phổ quát cho mọi tổ hợp nền tảng.

### `--push`

```bash
docker buildx build --builder learning-builder \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

Đây là ví dụ cú pháp với hostname giả định. Để chạy thật, bạn cần quyền registry và builder hỗ trợ build cả hai nền tảng. Kết quả multi-platform được đẩy đến registry, từ đó các host có thể kéo biến thể phù hợp với nền tảng của mình.

`--push` **không đồng nghĩa image tự được load vào local Docker Engine**. Kiểm tra manifest đã push bằng lệnh Buildx khi có quyền:

```bash
docker buildx imagetools inspect registry.example.com/team/app:1.0.0
```

### `--output`

Buildx còn có các exporter như `local`, `tar`, `oci` hoặc `image` tùy driver/config. Ví dụ xuất nội dung filesystem của stage cuối ra thư mục local:

```bash
docker buildx build --builder learning-builder \
  --output type=local,dest=./out .
```

Lệnh này có thể ghi artifact vào `./out` trên host chạy CLI theo cơ chế exporter, **không tạo container đang chạy**. Chỉ dùng sau khi chắc chắn đường dẫn output là nơi được phép ghi và không chứa file cần giữ vì kết quả có thể xung đột với nội dung có sẵn.

## 9. Builder và build đa nền tảng

Khi chọn:

```bash
docker buildx build --platform linux/amd64,linux/arm64 ...
```

builder phải có khả năng tạo kết quả đúng cho từng nền tảng. Các chiến lược phổ biến:

1. **QEMU/binfmt emulation:** một host chạy một số chương trình của kiến trúc khác qua giả lập; có thể chậm và không tương thích với mọi workload.
2. **Nhiều node native:** builder điều phối node AMD64 và ARM64, mỗi node build cho kiến trúc hỗ trợ.
3. **Cross-compilation:** Dockerfile/toolchain build binary đích từ một nền tảng khác; phải cấu hình platform args và target đúng.

BuildKit cung cấp các args tự động như `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS` và `TARGETARCH`. Muốn dùng trong lệnh `RUN` của stage, thường phải khai báo chúng với `ARG` trong stage đó.

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/app ./cmd/app
```

Ví dụ mô tả nguyên tắc và chỉ chạy được khi có dự án Go phù hợp. Nó minh họa cách **builder chọn platform** còn Dockerfile dùng **target args để biên dịch**. Với các dependency native đặc thù, cross-build có thể cần thư viện và công cụ bổ sung.

### Gắn node bổ sung vào builder

Buildx có thể tạo builder nhiều node bằng cơ chế `create --append` và endpoint được cấu hình phù hợp. Trong thực tế, quy trình có thể gắn các Docker context/endpoint có kiến trúc khác nhau vào một builder chung.

Không tự động sao chép các lệnh multi-node lên server production khi chưa biết TLS/SSH, quyền Docker API, kết nối giữa các node và địa chỉ registry. Với từng node, kiểm tra:

- Nền tảng có thực sự được worker hỗ trợ?
- Node có thể truy cập source, registry và cache backend cần thiết?
- Chứng chỉ CA, proxy, DNS và thông tin xác thực có được cung cấp đúng nơi?
- Tài nguyên CPU/RAM/disk và mức tải hiện tại có phù hợp?

Danh sách `PLATFORMS` trong `docker buildx ls` chỉ là điểm khởi đầu, không thay thế một lần build/kiểm thử thực tế trên platform đích.

## 10. Cache thuộc builder nào và có thể chia sẻ ra sao?

Một builder `docker-container` thường có cache riêng với builder mặc định. Khi builder bị xóa hoặc container BuildKit bị dọn, cache có thể bị mất. Một runner CI mới có thể bắt đầu bằng **cold cache** ngay cả khi cùng Dockerfile đã từng build nhanh trên máy khác.

Buildx cho phép khai báo cache exporter/importer. Ví dụ CI dùng registry cache:

```bash
docker buildx build \
  --builder learning-builder \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --platform linux/amd64 \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

Đây là mẫu cho registry đã có và builder hỗ trợ cache backend tương ứng. Nó đòi hỏi quyền push/pull, quản lý retention và cấu hình tin cậy. `mode=max` có thể cung cấp thêm cache của các stage trung gian nhưng dùng nhiều dung lượng hơn.

**Khác biệt quan trọng:**

| Dữ liệu | Dùng để làm gì? | Có nên coi là artifact phát hành? |
| --- | --- | --- |
| Build cache nội bộ của builder | Tránh chạy lại thao tác không đổi | **Không** |
| Remote cache (registry/local...) | Chia sẻ cache giữa runner/builder | **Không** |
| Image được `--load` | Chạy thử trên Docker Engine đã load | Có thể dùng local, nhưng cần quản lý tag/digest |
| Image được `--push` | Phân phối qua registry | **Có**, nếu qua quy trình kiểm thử, ký/xác minh và kiểm soát quyền |
| Output `local`/`tar`/`oci` | Xuất file hoặc image artifact theo định dạng riêng | Tùy mục đích và quy trình xác minh |

Không dùng “builder đã từng build image này” như bằng chứng nó đã được phát hành. Một lệnh build không có `--push` sẽ không tự tạo image trong registry, và một lần export cache không tương đương xuất image.

## 11. Tài nguyên, mạng và cấu hình của builder

Khi dùng driver `docker-container`, BuildKit có thể cần tài nguyên CPU, RAM, disk, cache và đường mạng riêng. Vấn đề hay gặp:

- **Builder bootstrap lỗi:** chưa tải được image BuildKit, daemon không chạy, thiếu quyền tạo container hoặc hết tài nguyên.
- **`FROM` bị timeout:** BuildKit worker không truy cập được registry/DNS/proxy/CA, dù một container khác hoặc terminal trên host truy cập được.
- **`RUN npm ci` lỗi:** bước build có môi trường mạng và cấu hình proxy/CA riêng so với thao tác pull base image.
- **Build bị OOM hoặc disk full:** worker BuildKit có giới hạn tài nguyên; cache và output có thể chiếm dung lượng lớn.
- **Remote/Kubernetes builder không thấy file hoặc credential:** endpoint nằm ngoài laptop, cơ chế gửi context và thông tin xác thực phải được thiết kế rõ ràng.

Với builder `docker-container`, một số thiết lập được truyền khi `docker buildx create`, chẳng hạn `--driver-opt` hoặc `--buildkitd-config`, tùy hỗ trợ của phiên bản Buildx. Thay vì sửa file ngẫu nhiên bên trong container BuildKit, hãy quản lý cấu hình thông qua cơ chế driver được hỗ trợ và ghi nhận thay đổi trong tài liệu vận hành.

### Bảo mật endpoint và cache

Quyền điều khiển Docker daemon hoặc BuildKit builder thường có khả năng rất lớn; không chia sẻ Docker socket hoặc BuildKit endpoint không xác thực trên mạng công cộng. Với remote builder, cần dùng kênh được bảo vệ và xác thực theo hạ tầng.

Không truyền password/token thật bằng `ARG` hoặc `ENV` chỉ vì builder đang chạy từ xa. BuildKit hỗ trợ `RUN --mount=type=secret` và `docker buildx build --secret` cho bí mật build-time. Nội dung bí mật có thể bị lộ nếu chính lệnh build in ra log hoặc ghi nó vào image; cần thiết kế bước build không làm điều đó.

Cache cũng là dữ liệu phải bảo vệ: nó có thể chứa kết quả trung gian, binary hoặc file được tạo trong các stage không đưa vào runtime image. Chỉ import cache từ nguồn được tin cậy; kiểm soát quyền ghi cache trong CI/CD.

## 12. Chẩn đoán lỗi khi làm việc với builder

```mermaid
flowchart TD
    A["Buildx build thất bại hoặc không thấy output"] --> B["docker context show + docker buildx ls"]
    B --> C{"Builder/node đã running?"}
    C -->|"Không"| D["docker buildx inspect NAME --bootstrap"]
    C -->|"Có"| E{"Build hoàn tất?"}
    D --> E
    E -->|"Không"| F["--progress=plain: bước nào lỗi?"]
    F --> G["Kiểm tra Dockerfile, registry, quyền, DNS, CA, proxy, tài nguyên"]
    E -->|"Có"| H{"Image có trong docker image ls?"}
    H -->|"Không"| I["Kiểm tra --load / --push / --output và driver"]
    H -->|"Có"| J["docker run hoặc docker image inspect"]
    I --> K["Xuất lại kết quả đến đúng đích"]
```

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `docker buildx` không nhận lệnh | Thiếu plugin, plugin lỗi hoặc Docker CLI quá cũ | `docker buildx version` và cơ chế cài đặt của hệ điều hành |
| `docker buildx build` chạy nhưng khác kết quả `docker build` | Hai lệnh chọn builder khác nhau | `docker buildx ls`, `docker context show`, tham số `--builder` |
| Builder mới có trạng thái `inactive` | Chưa bootstrap hoặc backend đã dừng | `docker buildx inspect NAME --bootstrap` |
| Build thành công nhưng image không xuất hiện local | Driver riêng không auto-load; dùng output khác hoặc chỉ giữ cache | Kiểm tra `--load`, `--push`, `--output` và driver |
| `--load` báo lỗi với multi-platform output | Image store/exporter không hỗ trợ cách load đã chọn | Dùng `--push` cho multi-platform hoặc chọn một platform phù hợp |
| Build được trên laptop nhưng CI luôn cold cache | Runner/builder/cache khác nhau | `docker buildx ls`, `docker buildx du`, cache-to/cache-from |
| Dockerfile đúng nhưng registry pull timeout | Network/proxy/DNS/CA của node BuildKit | Endpoint của builder, network, trust store, logs |
| Platform được liệt kê nhưng binary không chạy | Emulation/cross-compile hoặc dependency không tương thích | Build và test thật trên nền tảng đích |
| `docker buildx rm` làm lần build sau chậm | Cache của builder bị gỡ cùng backend | Dùng cache exporter/importer, quản lý vòng đời builder |
| `docker run` dùng image cũ | Tag local chưa được load lại hoặc context khác | `docker image inspect`, `--load`, `docker context show` |

### Bộ lệnh điều tra ngắn

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect learning-builder
docker buildx du --builder learning-builder
docker image ls
```

Thay `learning-builder` bằng tên builder thực tế. Chỉ thêm `--bootstrap` khi bạn định khởi động backend và có quyền thực hiện. Trong CI, ghi lại output `--progress=plain` có thể giúp nhận diện vấn đề ở pull base image, lệnh `RUN`, export image hay push registry.

## 13. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Builder và Docker context.** Laptop có context `default` và `desktop-linux`, đồng thời có builder `ci-builder` dùng driver `docker-container`. Nếu chạy `docker buildx use ci-builder`, các container ứng dụng ở `docker ps` có tự chuyển sang daemon của builder không? Vì sao?

**Bài 2 – Thiếu image sau build.** Lệnh `docker buildx build -t app:dev .` trên builder `docker-container` kết thúc thành công nhưng `docker image ls app` trống. Hãy xác định hai cách phân phối output phù hợp với môi trường chạy local và registry.

**Bài 3 – Cache ở runner khác.** Một build nhanh trên máy cá nhân nhưng rất chậm trên CI runner mới. Những thông tin nào cần đối chiếu giữa hai builder? Cache registry có thể giúp gì và rủi ro vận hành là gì?

**Bài 4 – Builder nhiều nền tảng.** Đội phát triển cần image cho `linux/amd64` và `linux/arm64`. Nêu ba chiến lược để builder thực hiện build đa nền tảng và lý do chỉ nhìn cột `PLATFORMS` chưa đủ.

**Bài 5 – Vòng đời builder.** Phân biệt `docker buildx stop`, `docker buildx rm` và `docker buildx prune` về đối tượng bị ảnh hưởng. Khi nào thao tác xóa có thể làm chậm pipeline lần sau?

**Bài 6 – Builder lỗi tải base image.** `docker pull alpine:3.21` ở Docker daemon mặc định chạy được nhưng `docker buildx build --builder ci-builder ...` lỗi x509 hoặc DNS khi thực hiện `FROM`. Nên kiểm tra môi trường nào?

**Bài 7 – `docker build` khác `docker buildx build`.** Sau `docker buildx use learning-builder`, bạn chạy hai lệnh build tương tự nhưng thấy cache/output khác nhau. Hãy nêu nguyên nhân có thể và cách chỉ định builder rõ ràng cho pipeline.

### Đáp án định hướng

1. Không. `buildx use` chọn BuildKit builder cho thao tác Buildx; Docker context/daemon dùng cho `docker ps` là cấu hình khác.
2. Build local có thể dùng `--load`; phân phối image đến registry có thể dùng `--push`. Kiểm tra driver và hình thức output thực tế.
3. So sánh driver, endpoint/node, BuildKit version, cache hiện có, platform và quyền registry. Remote cache giúp tái sử dụng kết quả nhưng phải bảo vệ nguồn cache, credential, chi phí mạng và retention.
4. Emulation, nhiều node native, hoặc cross-compilation. Năng lực thật phụ thuộc Dockerfile, toolchain, runner/architecture và test trên nền tảng đích.
5. `stop` dừng backend; `rm` gỡ builder instance/tài nguyên liên quan; `prune` dọn cache. Mất cache warm có thể khiến lần build sau phải chạy lại nhiều bước.
6. Kiểm tra BuildKit node của `ci-builder` (network, proxy, DNS, CA, credentials), không mặc định rằng mạng/trust của daemon mặc định đã áp dụng.
7. `docker build` thường dùng builder mặc định của Engine/context, còn `docker buildx build` dùng builder được Buildx chọn; ghi `--builder learning-builder` hoặc cấu hình builder rõ ràng.

## Kết luận

**Builder instance là đích thực hiện build được Buildx quản lý, không phải image hay container ứng dụng.** Nó có driver, node, endpoint, cache và chính sách output riêng. Với builder mặc định `docker`, trải nghiệm build thường gắn chặt với Docker Engine; với builder độc lập như `docker-container`, bạn cần quan tâm thêm vòng đời `buildkitd` và cách xuất kết quả bằng `--load`, `--push` hoặc `--output`.

Để quản lý builder an toàn, hãy bắt đầu bằng `docker buildx ls` và `docker buildx inspect`, chọn builder rõ ràng cho pipeline, khởi động backend bằng `--bootstrap` khi cần, và chỉ `stop`/`rm`/`prune` trên đúng đối tượng sau khi xác định tác động. Kết hợp cách quản lý đó với BuildKit cache, multi-platform, kiểm soát tài nguyên và bảo mật chuỗi cung ứng sẽ giúp bản dựng Docker có thể dự đoán, dễ chẩn đoán và vận hành nhất quán hơn.
