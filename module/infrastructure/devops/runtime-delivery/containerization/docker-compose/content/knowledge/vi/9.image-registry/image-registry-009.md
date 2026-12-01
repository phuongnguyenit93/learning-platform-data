# Phân biệt cập nhật tag từ registry với container đang chạy phiên bản cũ

Một service Docker Compose có thể khai báo `image: nginx:stable-alpine`. Hôm nay, tag này chỉ đến một bản Nginx; tuần sau, nhà phát hành có thể đưa bản image mới lên **cùng tag**. Tuy nhiên, điều đó **không tự cập nhật** container Nginx đang chạy trên máy của bạn. Ngay cả sau lệnh `docker compose pull`, container cũ vẫn có thể phục vụ mã cũ cho đến khi được **tạo lại từ image mới**.

Bài học thuộc chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là phân biệt chính xác **tag trên registry**, **image tại Docker host**, **image ID mà một container đang sử dụng** và **quy trình đưa bản image mới vào service**. Đây là nền tảng để cập nhật an toàn một stack nhiều container, kiểm tra healthcheck, giữ dữ liệu volume, quản lý secrets và triển khai có thể tái tạo.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích tại sao **tag là tên tham chiếu có thể thay đổi** trong khi một container đang chạy vẫn dựa trên image đã dùng khi tạo nó.
2. Phân biệt **registry tag**, **digest**, **local image ID** và **container ID**.
3. Biết chính xác lệnh `docker compose pull` làm gì và **không làm gì**; lựa chọn đúng giữa `pull`, `up`, `restart`, `build` và `--force-recreate`.
4. Dùng `docker inspect` và `docker image inspect` để phát hiện container có đang dùng image khác với tag hiện tại trên host hay không.
5. Thực hành một tình huống **tag `rolling` đã được đổi sang v2 nhưng container vẫn chạy v1** mà không phải chờ registry công bố phiên bản mới.
6. Thiết kế quy trình cập nhật image phù hợp cho ứng dụng Compose có nhiều service, network, healthcheck và dữ liệu bền vững.

**Điều kiện thực hành:** Có Docker Engine hoặc Docker Desktop, Docker Compose plugin, kết nối đến daemon và quyền sử dụng cổng TCP `8080` trên máy chạy Docker. Một số bước tải base image lần đầu cần mạng. Không thực hiện trên project production chứa dữ liệu thật.

## 2. Bốn đối tượng dễ bị đánh đồng

Xét cấu hình đơn giản:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Cùng một dòng `image:` liên quan đến nhiều đối tượng ở các thời điểm khác nhau.

| Đối tượng | Ví dụ | Thực chất | Khi nào có thể đổi? |
| --- | --- | --- | --- |
| **Repository + tag trên registry** | `nginx:stable-alpine` | Tên để registry tra cứu manifest/image | Nhà phát hành có thể gán lại tag cho bản khác |
| **Digest từ registry** | `nginx@sha256:<digest-thực>` | Tham chiếu theo nội dung manifest/image được công bố | Digest của nội dung cụ thể là cố định; manifest mới có digest khác |
| **Local image trên Docker host** | `nginx:stable-alpine` và image ID `sha256:...` | Các lớp và metadata image Docker đã tải về tại máy | Lệnh `pull` có thể cập nhật tag local để trỏ tới image mới |
| **Container đang chạy** | Container của service `web` | Một thực thể được **tạo từ image tại thời điểm tạo container** | Chạy `up` có thể tạo lại container dùng image khác; `restart` không thay image |

Ngoài ra, **container ID** là định danh của container, không phải image ID. Một image có thể được nhiều container sử dụng; nhiều tag có thể cùng tham chiếu một image; một tag cũng có thể được gán lại sang image khác qua thời gian.

### 2.1. Tag là con trỏ có thể thay đổi

Tên như `nginx:stable-alpine` hoặc `mycompany/api:1.0` là tham chiếu dạng **repository:tag**. Registry thường cho phép nhà xuất bản đẩy phiên bản image mới rồi cập nhật một tag đang tồn tại, tùy quy định và thiết lập tính bất biến tag tại registry.

Do đó:

- **Có tag cụ thể không đồng nghĩa image bất biến.** Ngay cả `1.0` có thể bị gán lại nếu registry cho phép.
- `latest` **không có cơ chế thần kỳ tự đồng bộ** container đang chạy. Nó chỉ là một tag theo quy ước.
- Nếu nhà phát hành dùng **immutable tags**, việc gán lại tag bị chặn hoặc kiểm soát; điều này cải thiện truy xuất phiên bản nhưng không thay đổi cơ chế container phải được tạo lại khi cần áp dụng image khác.

### 2.2. Digest là tham chiếu theo nội dung

Một image có thể được tham chiếu theo digest đã xác minh, ví dụ dạng minh họa:

```yaml
services:
  web:
    image: nginx@sha256:<digest-day-du-do-registry-cung-cap>
```

Dòng trên **chỉ minh họa cú pháp**, cần thay phần giữ chỗ bằng digest thật trước khi chạy. Ưu điểm là build/triển khai có thể trỏ tới đúng nội dung đã duyệt, thay vì tin rằng một tag sẽ không thay đổi. Đổi sang image mới là hành động **chủ động đổi digest** trong cấu hình và cập nhật container.

Một lưu ý kỹ thuật: registry có thể công bố **manifest list/image index đa kiến trúc** (ví dụ amd64 và arm64) cùng một tag. Digest của index, digest của manifest theo từng nền tảng và **local image ID** là các định danh ở những lớp khác nhau; **không so sánh chúng như chuỗi phải giống hệt**. Để nhận biết container nào đang dùng local image nào trên **cùng Docker host**, hãy so sánh image ID của container với image ID mà tag local hiện đang tham chiếu.

## 3. Dòng thời gian: registry thay đổi, container không đổi

Giả sử registry ban đầu gán tag `myorg/web:rolling` cho image **A**. Docker host kéo image A và tạo container **C1**.

Sau đó, nhà phát hành gán lại tag `rolling` sang image **B**:

```mermaid
sequenceDiagram
    participant Pub as Nhà phát hành
    participant Reg as Registry: rolling
    participant Host as Docker host: rolling
    participant C as Container đang chạy
    Pub->>Reg: Tag rolling trỏ image A
    Host->>Reg: docker pull
    Reg-->>Host: Image A
    Host->>C: Tạo container C1 từ A
    Pub->>Reg: Gán lại rolling sang image B
    Note over Host,C: Host vẫn có image A, C1 vẫn chạy A
    Host->>Reg: docker compose pull web
    Reg-->>Host: Tải/cập nhật tag local sang B
    Note over Host,C: Tag local trỏ B nhưng C1 vẫn chạy A
    Host->>C: docker compose up -d web
    Note over C: Compose tạo lại container nếu image thay đổi
    C-->>Host: Container mới chạy B
```

Điểm quan trọng ở **ba mốc**:

1. **Registry đổi tag:** Docker host không tự biết hoặc tự tải bản mới chỉ vì tag từ xa thay đổi.
2. **Host pull image:** Tag local có thể được cập nhật để trỏ sang B; **tiến trình C1 vẫn dùng bản A**.
3. **Compose tạo lại container:** Container mới được tạo từ image B; lúc này phần mềm đang chạy mới sử dụng bản đã cập nhật.

Việc pull và recreate có thể được gộp vào một quy trình Compose phù hợp, nhưng về **bản chất** đó vẫn là hai việc khác nhau. Nếu image ở registry chưa đổi, `pull` có thể chỉ xác nhận đang dùng bản hiện hành và không dẫn đến image ID mới.

## 4. Lệnh nào thay đổi image, lệnh nào thay đổi container?

| Lệnh hoặc thao tác | Có tải/chọn image mới? | Có tự thay container đang chạy? | Ghi nhớ |
| --- | --- | --- | --- |
| Nhà phát hành cập nhật tag ở registry | Thay nội dung được tham chiếu **ở registry** | **Không** | Host và container không tự cập nhật |
| `docker pull nginx:stable-alpine` | Có thể cập nhật **tag local** | **Không** | Lệnh Docker thuần tải image |
| `docker compose pull web` | Kéo image được tham chiếu bởi service `web` | **Không** | Không start hoặc recreate service |
| `docker compose up -d web` | Dùng image/cấu hình theo chính sách pull/build có hiệu lực | **Có nếu cần**; Compose thường recreate khi image/config đổi | Cách áp dụng image đã chuẩn bị vào service |
| `docker compose up -d --pull always web` | Yêu cầu kiểm tra/kéo image từ registry trước khi chạy | **Có nếu cần** | Phù hợp khi muốn buộc Compose xét tag từ xa |
| `docker compose up -d --force-recreate web` | **Không tự bảo đảm pull image mới** | **Có**, kể cả khi không phát hiện thay đổi | Buộc recreate không đồng nghĩa buộc cập nhật tag |
| `docker compose restart web` | **Không** | **Không tạo container mới** | Dừng/chạy lại cùng container và image |
| `docker compose stop web` rồi `start web` | **Không** | **Không** | Giữ container cũ |
| `docker compose build web` | Build image từ `build:` nếu service có cấu hình build | **Không** | Build khác với tải image từ registry |
| `docker compose down` rồi `up -d` | Tùy chính sách/lệnh `up` | **Có**, nhưng gỡ cả project trước | Thường **không cần** làm vậy chỉ để cập nhật một service |

**Lưu ý về `up`:** Compose có các chính sách pull khác nhau tùy cấu hình và tùy chọn CLI. Không được mặc định rằng `docker compose up -d web` **luôn kiểm tra registry để lấy tag mới nhất**. Quy trình rõ ràng khi cần lấy bản mới là `docker compose pull web` rồi `docker compose up -d web`, hoặc `docker compose up -d --pull always web` khi phù hợp với phiên bản Compose và chính sách triển khai.

### 4.1. Tại sao restart không đủ?

Container lưu tham chiếu đến image đã dùng khi **được tạo**. `restart` khởi động lại **tiến trình trong cùng container**, không chạy bước tạo container từ image local hiện hành.

Ngay cả khi:

```bash
docker compose pull web
docker compose restart web
```

Lệnh thứ hai có thể vẫn cho kết quả **ứng dụng cũ**. Để áp dụng image khác, cần thao tác tạo lại, thường là:

```bash
docker compose pull web
docker compose up -d web
```

Compose nhận biết image đã thay đổi và cập nhật container khi cần. Dùng `--force-recreate` chỉ khi thật sự muốn tái tạo dù Compose không nhận thấy thay đổi; không dùng nó thay thế bước `pull`.

### 4.2. Các service có quan hệ phụ thuộc thì sao?

Giả sử `api depends_on db`. Khi cập nhật riêng `api`, có thể muốn tránh Compose xử lý thêm database nếu nó đã sẵn sàng:

```bash
docker compose pull api
docker compose up -d --no-deps api
```

`--no-deps` giới hạn bước tự khởi động các service phụ thuộc. Nó **không làm API hết cần database**, không tự kiểm tra database healthy và không tự thay đổi volume của database. Phải xác nhận DB đang hoạt động trước khi chọn phạm vi cập nhật như vậy.

Ngược lại, muốn đồng bộ cả stack theo cấu hình đã kiểm thử, có thể kéo và cập nhật toàn bộ service phù hợp. Trên hệ thống sản xuất, cập nhật nhiều container cần chú ý thời gian gián đoạn, migration dữ liệu, thứ tự sẵn sàng và cơ chế rollback.

## 5. Quan sát đúng image của container bằng Docker CLI

Hai trường dễ gây hiểu nhầm trong `docker inspect` là:

- `.Config.Image`: **chuỗi tên image tham chiếu khi container được tạo**, ví dụ `nginx:stable-alpine`. Nếu tag local sau đó trỏ sang image khác, chuỗi này **có thể vẫn y hệt**.
- `.Image`: **image ID thực tế** mà container sử dụng khi được tạo, thường có dạng `sha256:...`.

Để so sánh với local tag:

```bash
docker image inspect nginx:stable-alpine --format '{{.Id}}'
```

Lệnh trên hiển thị image ID mà **tag local hiện tại** `nginx:stable-alpine` trỏ tới. Sau khi Compose tạo container, lấy ID của container:

```bash
docker compose ps -q web
```

Sao chép container ID được in và thay vào `<WEB_CONTAINER_ID>` dưới đây (đây là **ký hiệu giữ chỗ**, không nhập nguyên dấu `< >`):

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker inspect <WEB_CONTAINER_ID> --format '{{.Config.Image}}'
```

Nếu image ID ở `.Image` **khác** image ID của tag local, container vẫn đang dùng một image khác với bản tag local hiện có. Điều này thường xuất hiện sau khi pull hoặc retag local, **trước khi recreate**.

Nếu hai image ID **bằng nhau**, container sử dụng đúng image ID của tag local hiện tại. Nhưng điều đó **không chứng minh tag local là phiên bản mới nhất trên registry**: muốn biết registry đã đổi hay chưa cần kiểm tra/kéo từ registry hoặc truy vấn digest theo quy trình tin cậy.

Đừng dùng **container ID** để so sánh với image ID, cũng đừng coi **tên tag** là một định danh nội dung bất biến.

### 5.1. Lệnh quan sát bổ sung

```bash
docker compose ps
docker compose images
docker image inspect nginx:stable-alpine --format '{{json .RepoDigests}}'
```

`docker compose images` giúp nhận diện các image đang được container thuộc project sử dụng. `RepoDigests` phản ánh các tham chiếu digest mà Docker host biết từ những lần tương tác với registry; giá trị có thể khác dạng local image ID và không nhất thiết có đủ thông tin trong mọi tình huống. Với chẩn đoán **container cũ so với tag local mới**, cặp `container .Image` và `docker image inspect TAG .Id` trực tiếp và ít gây nhầm hơn.

Có thể xem image mà **những container khác cùng dùng** bằng `docker ps -a --filter ancestor=...`, nhưng hãy cẩn thận khi dọn các image cũ: một image có thể vẫn được container khác sử dụng hoặc cần để rollback.

## 6. Thực hành A: pull image thật từ registry và quan sát

Bài thực hành này cho thấy sự tách biệt giữa `pull` và `up` bằng image công khai. **Không bảo đảm registry đang có bản mới đúng lúc bạn học**, nên nếu digest/tag không đổi thì kết quả “không có gì phải recreate” là bình thường.

Tạo một thư mục riêng, ví dụ `registry-lab`, với tệp `compose.yaml`:

```yaml
name: registry-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Chạy trong thư mục chứa tệp:

```bash
docker compose config --quiet
docker compose pull web
docker compose up -d web
docker compose ps
```

Mở `http://localhost:8080` ở máy chạy Docker. Lấy container ID:

```bash
docker compose ps -q web
```

Thay ID thật vào phần giữ chỗ:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker image inspect nginx:stable-alpine --format '{{.Id}}'
```

Hai giá trị sẽ thường khớp sau khi service được dựng từ local tag vừa pull.

Sau đó thực hiện:

```bash
docker compose pull web
```

Nếu registry trả về cùng nội dung, local image ID không đổi; container không cần được cập nhật do image không thay đổi. Nếu **registry thật sự công bố image mới**, image ID của tag local có thể đổi, nhưng container vẫn đang chạy dùng ID cũ cho tới khi chạy:

```bash
docker compose up -d web
```

Sau khi `up`, lấy container ID **mới** bằng `docker compose ps -q web`, đối chiếu lại image ID và kiểm tra HTTP/healthcheck. Nếu image hoặc cấu hình thay đổi, Compose thường tạo lại container để áp dụng.

**Không dùng `docker compose down -v` để thử cập nhật image.** Bài Nginx này không có named volume, nhưng trong stack thật `-v` có thể xóa dữ liệu bền vững của database.

Dọn lab khi xong:

```bash
docker compose down
```

## 7. Thực hành B: mô phỏng tag đổi sang v2 nhưng container vẫn chạy v1

Để thấy **chắc chắn** tình huống “tag đã đổi nhưng container còn cũ” mà không phụ thuộc thời điểm registry cập nhật, ta mô phỏng việc gán lại một tag **trên Docker host**. Bài tập này minh họa cùng nguyên lý tham chiếu; nó **không phải thao tác push/pull một registry thật**.

Tạo thư mục thực hành mới, ví dụ `moving-tag-lab`:

```text
moving-tag-lab/
├── Dockerfile
└── compose.yaml
```

**Tệp `Dockerfile`:**

```dockerfile
FROM nginx:stable-alpine

ARG APP_VERSION=v1

RUN printf 'version=%s\n' "$APP_VERSION" > /usr/share/nginx/html/index.html
```

Dockerfile tạo nội dung HTML tối giản theo `APP_VERSION`. Mỗi bản build với giá trị khác nhau tạo image có nội dung trang khác nhau.

**Tệp `compose.yaml`:**

```yaml
name: moving-tag-lab

services:
  web:
    image: moving-tag-demo:rolling
    pull_policy: never
    ports:
      - "127.0.0.1:8080:80"
```

**Vì sao `pull_policy: never`?** Bài này dùng tag **cục bộ**, không xuất bản ở registry. Ta yêu cầu Compose sử dụng image đang có trên host, tránh việc cố tìm `moving-tag-demo:rolling` ở registry. Trong một quy trình **cập nhật image từ registry**, không sử dụng `never` nếu muốn Compose tự tải image mới; hãy đổi chính sách hoặc chủ động pull.

### 7.1. Tạo image v1 và khởi chạy

Từ thư mục `moving-tag-lab`, chạy:

```bash
docker build --build-arg APP_VERSION=v1 -t moving-tag-demo:v1 .
docker image tag moving-tag-demo:v1 moving-tag-demo:rolling

docker compose config --quiet
docker compose up -d
docker compose ps
curl http://localhost:8080
```

Nếu dùng PowerShell cũ, có thể dùng `curl.exe http://localhost:8080` thay cho `curl`. Nội dung mong đợi:

```text
version=v1
```

Lấy và ghi lại image ID của tag local:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker compose ps -q web
```

Sau đó điền container ID thật:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
```

**Lần đầu:** hai image ID được kỳ vọng trùng nhau, vì container vừa được tạo từ `rolling` đang trỏ đến v1.

### 7.2. Xây image v2 và chuyển tag rolling

Giữ container v1 **đang chạy**, chạy:

```bash
docker build --build-arg APP_VERSION=v2 -t moving-tag-demo:v2 .
docker image tag moving-tag-demo:v2 moving-tag-demo:rolling
```

Bây giờ `moving-tag-demo:rolling` trên host đã trỏ sang image v2. **Chưa chạy lại `up` và chưa sửa Compose.**

Kiểm tra:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker compose ps -q web
```

Thay lại container ID hiện có vào:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{.Image}}'
docker inspect <WEB_CONTAINER_ID> --format '{{.Config.Image}}'
```

Kết quả mong đợi:

- Local `moving-tag-demo:rolling` có **image ID v2**.
- Container đang chạy vẫn có **image ID v1**.
- `.Config.Image` có thể vẫn là **chuỗi `moving-tag-demo:rolling`**, dù image thực sự của container là v1.
- Truy cập lại `http://localhost:8080` vẫn trả `version=v1`.

Đây chính là trạng thái cần ghi nhớ. **Việc gán lại tên tag không biến đổi image của container đã tạo trước đó.**

Nếu muốn chứng minh thêm, thử:

```bash
docker compose restart web
curl http://localhost:8080
```

Kết quả vẫn là `version=v1`: restart không tạo container mới. Không cần chạy restart để hoàn thành bài; đây chỉ là phép kiểm tra phụ.

### 7.3. Tạo lại container để áp dụng image v2

Chạy:

```bash
docker compose up -d web
docker compose ps
curl http://localhost:8080
```

Kết quả mong đợi:

```text
version=v2
```

Lấy lại **container ID mới** với `docker compose ps -q web` rồi so sánh:

```bash
docker image inspect moving-tag-demo:rolling --format '{{.Id}}'
docker inspect <NEW_WEB_CONTAINER_ID> --format '{{.Image}}'
```

Lúc này image ID của container mới khớp với image ID hiện tại của tag `rolling`. Compose đã thấy image được tham chiếu thay đổi và tái tạo container cần thiết.

Nếu chưa thấy phiên bản mới, kiểm tra output `up` và `docker compose ps`, đối chiếu image ID; khi cần minh họa thao tác cưỡng bức, có thể dùng:

```bash
docker compose up -d --force-recreate web
```

Lệnh `--force-recreate` buộc tạo container lại **từ local image hiện tại**. Nó không tự pull từ registry và không sửa Dockerfile.

### 7.4. Rollback về v1 theo nguyên lý tương tự

Vì ta vẫn giữ tag `moving-tag-demo:v1` trên Docker host, có thể đưa tag `rolling` về v1:

```bash
docker image tag moving-tag-demo:v1 moving-tag-demo:rolling
docker compose up -d web
curl http://localhost:8080
```

Kết quả trở về `version=v1`. Đây là **rollback ở mức image trong môi trường lab**. Trong hệ thống có database, rollback code **không tự rollback schema hoặc dữ liệu**. Các bước migration, backup và tương thích dữ liệu phải được thiết kế riêng.

Dọn tài nguyên thực hành:

```bash
docker compose down
```

Có thể giữ các image đã build để so sánh hoặc chủ động xóa chúng bằng công cụ Docker sau khi chắc chắn không container khác sử dụng; không cần dùng lệnh dọn image để hiểu bài này.

### 7.5. Suy rộng từ mô phỏng sang registry thật

| Trong bài mô phỏng | Tình huống registry thật |
| --- | --- |
| `docker image tag ...:v2 ...:rolling` | Nhà phát hành gán lại tag `rolling` trên registry sang image v2 |
| Local tag `rolling` chuyển sang v2 | `docker compose pull web` cập nhật local tag theo registry |
| Container vẫn chạy v1 | Container đang chạy không đổi sau khi pull |
| `docker compose up -d web` | Recreate service dùng image mới khi phát hiện image thay đổi |
| Đổi tag local về v1 rồi `up` | Rollback bằng image/digest cũ đã xác minh, sau đó tái triển khai |

Điểm khác nhau lớn: với registry thật, host phải **có quyền truy cập và thực hiện pull** để biết tag từ xa hiện trỏ tới gì. Bài mô phỏng thay đổi trực tiếp tag local nên bỏ qua bước mạng, xác thực và tải manifest.

## 8. pull_policy và chính sách cập nhật image

Compose hỗ trợ thuộc tính `pull_policy` trong service. Các chính sách được hỗ trợ tùy phiên bản Compose; nhóm thường gặp là:

| Khai báo | Ý nghĩa khái quát | Trường hợp phù hợp |
| --- | --- | --- |
| `pull_policy: always` | Yêu cầu kiểm tra/pull image mỗi khi Compose thực hiện thao tác thuộc chính sách pull đó | Môi trường muốn xét thay đổi ở registry thường xuyên |
| `pull_policy: missing` | Dùng image có trên máy, pull khi image chưa có (có quy tắc đặc biệt với tag `latest`) | Môi trường phát triển ưu tiên image local |
| `pull_policy: never` | Không pull, yêu cầu image đã có local | Lab mô phỏng retag hoặc môi trường offline đã chuẩn bị image |
| `pull_policy: daily` / `weekly` | Kiểm tra theo chu kỳ nếu Compose phiên bản sử dụng hỗ trợ | Cân bằng tần suất cập nhật và lượt truy cập registry |
| `pull_policy: build` | Yêu cầu build image theo cấu hình `build:` | Service được xây từ source thay vì pull image có sẵn |

Ví dụ service chỉ dùng image registry:

```yaml
services:
  web:
    image: nginx:stable-alpine
    pull_policy: always
```

Tuy nhiên, **pull thành công không có nghĩa container tự cập nhật vô thời hạn**. Chính sách pull được áp dụng khi Compose thực hiện những thao tác tương ứng; Docker Compose không phải một controller luôn chạy nền để quan sát registry. Muốn cập nhật định kỳ cần quy trình triển khai hoặc automation rõ ràng, có kiểm tra và cách rollback.

Lệnh CLI có thể ghi đè cách xử lý pull ở một lần chạy, ví dụ:

```bash
docker compose up -d --pull always web
```

Dùng `always` hữu ích khi tag mutable và bạn chủ động muốn nhận bản mới; nhưng khi yêu cầu **tái tạo chính xác kết quả**, dùng digest bất biến và quy trình promotion phiên bản thường dễ kiểm soát hơn.

**Cần phân biệt** `build:` với `image:`: nếu service vừa có `build` vừa có `image`, hành vi dùng image có sẵn, pull hay build chịu ảnh hưởng bởi chính sách pull/build và lệnh được gọi. Muốn build code mới từ Dockerfile, hãy sử dụng `docker compose build` hoặc `docker compose up --build` theo ý định; không dùng `pull` như một cách build.

## 9. Quy trình cập nhật an toàn trong stack nhiều service

Giả sử stack có `api`, `db` và `redis`. API sử dụng image từ registry; PostgreSQL dùng named volume; một healthcheck giúp biết API có phản hồi hay không. Chỉ cần cập nhật API, không nhất thiết cập nhật database cùng lúc.

### Bước 1: Chọn phiên bản và xác minh nguồn

- Xác định tag/digest được phép triển khai theo pipeline CI hoặc bản phát hành.
- Kiểm tra nguồn image, chữ ký/attestation hoặc chính sách xác minh artifact nếu tổ chức có sử dụng.
- Tránh phụ thuộc vào một tag mutable không có lịch sử build và không xác định được cách quay lại bản trước.
- Nếu image private, bảo đảm Docker host/CI runner đã đăng nhập registry bằng cơ chế xác thực phù hợp. Không chép token hay mật khẩu vào `compose.yaml` hoặc log.

### Bước 2: Quan sát trước khi đổi

```bash
docker compose config
docker compose ps
docker compose logs --tail=50 api
docker compose ps -q api
```

Ghi image ID hiện tại từ container, cùng tag/digest đã triển khai. Đây là bằng chứng để xác nhận đã cập nhật và để điều tra nếu cần rollback.

### Bước 3: Pull đúng service

```bash
docker compose pull api
```

Lệnh kéo image được service `api` tham chiếu từ registry. **Chỉ kéo** không thay container đang chạy. Nếu đây là image có build context nhưng không có image registry phù hợp, phải dùng quy trình build, không giả định pull sẽ tạo bản mới.

### Bước 4: Áp dụng mà không cố ý đụng dependency đã ổn định

Khi database/cache đang sẵn sàng và phù hợp với bản API mới:

```bash
docker compose up -d --no-deps api
```

Compose sẽ cập nhật container API nếu image/config thay đổi. Nếu muốn Compose chủ động dựng dependency theo đồ thị, bỏ `--no-deps` và bảo đảm khai báo `depends_on`/healthcheck chính xác.

**Lưu ý:** `--no-deps` không bảo đảm API có kết nối DB; nó chỉ bỏ bước tự khởi động dependency ở lần lệnh này.

### Bước 5: Kiểm tra sau khi chạy

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose ps -q api
```

Lấy container ID mới rồi kiểm tra `.Image`, đối chiếu với image ID của tag local hoặc digest đã chọn; kiểm tra endpoint HTTP, healthcheck, kết nối database và bài kiểm thử smoke/integration phù hợp. **Healthcheck pass** chỉ có nghĩa phép thử được khai báo đã pass, không chứng minh mọi luồng nghiệp vụ đều thành công.

### Bước 6: Chuẩn bị rollback có kiểm soát

Để quay lại một bản đã biết tốt:

1. Cập nhật tham chiếu `image:` trong Compose về **digest hoặc tag bất biến của bản cũ** (với tag mutable, phải biết chính xác nội dung thực tế).
2. Pull image cũ nếu chưa có tại host.
3. Chạy `docker compose up -d --no-deps api` hoặc cách rollout phù hợp.
4. Kiểm tra healthcheck, log, dữ liệu và migration.

Đừng chỉ dùng `docker compose restart api` để rollback, vì nó không đổi image ID container. Với deployment đòi hỏi gần như không gián đoạn hoặc nhiều replica, Compose đơn thuần không thay thế hệ thống orchestration có chiến lược rolling update và kiểm tra sẵn sàng ở tầng traffic.

### Khi nào dữ liệu volume bị ảnh hưởng?

Compose thường giữ các mount volume khi tạo lại container do thay image/cấu hình. Ví dụ `db` sử dụng named volume `pgdata`, việc recreate container API riêng không tự xóa dữ liệu trong `pgdata`. Tuy nhiên:

- Thay image database lên major version mới có thể yêu cầu **nâng cấp dữ liệu có kế hoạch**.
- Script startup/migration của API có thể **thay đổi schema hoặc dữ liệu** dù volume không bị xóa.
- `docker compose down -v` có thể xóa named volume do Compose quản lý; không dùng như bước cập nhật image thông thường.
- Khi nâng cấp có rủi ro, cần backup và chiến lược khôi phục dữ liệu độc lập với rollback image.

## 10. Những lỗi thường gặp và cách xác minh

| Triệu chứng / hiểu nhầm | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| “Registry có tag mới mà app vẫn cũ” | Host chưa pull, hoặc đã pull nhưng container chưa recreate | Kiểm tra tag/digest, `docker compose pull` rồi `up -d` |
| `docker compose pull web` báo thành công nhưng HTTP vẫn bản cũ | Pull không thay container | So sánh `docker image inspect TAG .Id` với `docker inspect CONTAINER .Image`, chạy `up` |
| `docker compose restart web` không đổi phiên bản | Restart giữ nguyên container và image | Dùng `up -d` để áp dụng image khác |
| `--force-recreate` vẫn chạy bản cũ | Tag local chưa trỏ sang image mới hoặc chưa pull | Kiểm tra image ID local, chính sách pull và registry |
| `docker compose up -d web` không lấy được bản vừa được push | Chính sách pull dùng image local hoặc không buộc kiểm tra registry | `pull` trước, hoặc `up --pull always` |
| Tên image vẫn là `:rolling` sau khi cập nhật | `.Config.Image` lưu chuỗi tham chiếu ban đầu | So sánh **image ID**, không chỉ tên tag |
| Digest từ registry khác local image ID | Manifest/index và image ID là các định danh khác lớp | Dùng digest xác minh nội dung registry; so sánh local image ID khi kiểm container trên host |
| `pull` lỗi `unauthorized` hoặc `denied` | Thiếu quyền/đăng nhập registry hoặc sai repository | Kiểm tra địa chỉ registry, credential helper, quyền truy cập, token |
| `pull` lỗi `manifest unknown` | Tag/digest không tồn tại hoặc sai tên/kiến trúc | Kiểm tra tag chính xác và hỗ trợ platform, không đoán `latest` |
| Tải image thành công nhưng container lỗi ngay | Image mới không tương thích config, command, runtime, schema hoặc CPU architecture | Đọc `logs`, kiểm healthcheck, so sánh release notes, thử rollback |
| Tag trông giống nhau trên hai máy nhưng chạy bản khác | Tag mutable được pull ở thời điểm khác nhau | Pin theo digest, so sánh manifest/digest phù hợp nền tảng |
| Update API làm hỏng database | Migration/schema thay đổi, không phải vì pull tự xóa volume | Lập kế hoạch migration/backup và kiểm thử ngược |
| Dùng `down -v` để “làm mới image” | Nhầm tài nguyên container/image với named volume | Không xóa volume; dùng `pull` và `up` đúng phạm vi |

### Quy trình điều tra ngắn

1. **Registry:** tag có thực sự trỏ sang digest mới chưa?
2. **Docker host:** tag local có được cập nhật bằng pull chưa?
3. **Container:** `.Image` có bằng image ID của local tag hiện hành không?
4. **Compose:** lệnh gần nhất là `restart` hay `up`? Có chính sách pull, `--no-deps` hoặc profile cần chú ý không?
5. **Ứng dụng:** container mới có healthy, log sạch và giao tiếp network/volume/secrets đúng không?

Phân tách các lớp này giúp tránh giải quyết nhầm lỗi: tải image khác không sửa được thiếu secrets, sai hostname DB hoặc một migration lỗi; ngược lại restart container cũ không thể áp dụng bản image mới.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một registry vừa gán tag `myorg/web:rolling` từ image A sang B. Container đã chạy từ A có tự chuyển sang B không?

**Đáp án:** Không. Registry thay đổi không biến đổi container. Host cần có image B và container cần được tạo lại để dùng B.

**Câu 2.** Sau `docker compose pull web`, tại sao container vẫn có `.Image` là image ID cũ?

**Đáp án:** Pull chỉ cập nhật image được biết trên Docker host. Container đã được tạo từ image cũ vẫn tham chiếu nội dung cũ cho tới khi Compose recreate nó.

**Câu 3.** Vì sao chỉ nhìn `.Config.Image = nginx:stable-alpine` không đủ xác nhận container đã được cập nhật?

**Đáp án:** Trường này là **chuỗi tham chiếu**. Cả container cũ và mới có thể có cùng tên tag dù image ID khác. Cần so sánh `.Image` với local image ID của tag hiện hành.

**Câu 4.** `docker compose restart web` có giúp chạy image được pull mới không?

**Đáp án:** Không. Restart khởi động lại **cùng container**. Dùng `docker compose up -d web` sau pull hoặc một cách triển khai có recreate container.

**Câu 5.** Khi nào `docker compose up -d --force-recreate web` không giải quyết tình trạng dùng phiên bản cũ?

**Đáp án:** Khi local tag vẫn trỏ tới image cũ. Force recreate tạo container từ image đang có, không bảo đảm registry đã được pull.

**Câu 6.** Một tag `v1.2.3` có luôn bất biến hơn tag `latest` không?

**Đáp án:** Không nhất thiết. Cả hai đều có thể bị gán lại nếu registry cho phép. Muốn trỏ tới đúng nội dung đã phê duyệt, dùng digest hoặc chính sách tag bất biến có kiểm soát.

**Câu 7.** Trong bài thực hành, local `moving-tag-demo:rolling` đã trỏ sang v2 nhưng browser vẫn thấy `version=v1`. Đây có phải lỗi cache trình duyệt hay Docker build không?

**Đáp án:** Chưa cần kết luận như vậy. Container vẫn dùng image ID của v1 vì chưa recreate. Đối chiếu `docker inspect CONTAINER --format '{{.Image}}'` với `docker image inspect moving-tag-demo:rolling --format '{{.Id}}'`, sau đó chạy `docker compose up -d web`.

**Câu 8.** Sau khi cập nhật API, PostgreSQL trong named volume có tự động rollback dữ liệu khi quay lại image API cũ không?

**Đáp án:** Không. Image và dữ liệu bền vững là hai vòng đời riêng. Cần kế hoạch backup, migration tương thích và rollback dữ liệu khi cần.

## 12. Ghi nhớ

- **Tag trên registry là một tham chiếu, không phải bản nâng cấp đang tự chạy.** Registry có thể đổi nội dung của tag mà Docker host không tự đồng bộ.
- **Pull đổi image local, không đổi container đã tạo.** `docker compose pull` và `docker compose up` là hai bước khác nhau.
- **Restart không đồng nghĩa recreate.** Container dùng image cũ cho đến khi được tạo lại từ image mới.
- **So sánh image ID thực tế**: `docker inspect CONTAINER --format '{{.Image}}'` với `docker image inspect TAG --format '{{.Id}}'`, không chỉ so tên tag hoặc container ID.
- **Digest giúp giữ nguyên tham chiếu nội dung**; với các tag mutable cần chính sách pull rõ ràng và đường rollback xác minh được.
- **Cập nhật an toàn là một quy trình:** chọn phiên bản → pull → recreate đúng service → xác minh healthcheck/ứng dụng → rollback nếu cần.
- **Network, volume, biến môi trường, secrets và dependency có vòng đời riêng**; cập nhật image không tự bảo đảm mọi thành phần còn lại tương thích.

### Tài liệu chính thức để đối chiếu

- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

Khi hiểu rằng “tag đã cập nhật” và “container đang chạy đã cập nhật” là **hai trạng thái độc lập**, bạn có thể triển khai các service bằng Compose một cách chủ động, kiểm chứng được phiên bản đang phục vụ và giảm nguy cơ mất dữ liệu hoặc gián đoạn ngoài ý muốn.
