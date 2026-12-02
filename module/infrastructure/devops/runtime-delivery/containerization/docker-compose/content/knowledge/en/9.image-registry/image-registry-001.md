# Lựa chọn image theo tag hoặc digest và kiểm soát tính bất biến

## Mục tiêu và vấn đề thực tế

Trong chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**, bạn cần chọn image cho các service trong một stack phát triển hoặc kiểm thử tích hợp gồm ứng dụng web, Redis, cơ sở dữ liệu, network, volume và healthcheck. Một cấu hình có thể chạy tốt hôm nay nhưng tạo container với phiên bản image khác vào tháng sau, mặc dù tệp `compose.yaml` hoàn toàn không thay đổi.

Ví dụ:

~~~yaml
services:
  cache:
    image: redis:7-alpine
~~~

Chuỗi `redis:7-alpine` trông như một phiên bản, nhưng tag này có thể được nhà phát hành gán lại cho image mới. Trên máy khác hoặc sau lần `pull` tiếp theo, cùng một cấu hình có thể chạy mã và thư viện khác. Đối với kiểm thử có thể tái tạo, việc này gây khó xác định nguyên nhân thay đổi hành vi.

Sau bài học, bạn có thể:

- Giải thích image reference gồm **registry, repository, tag và digest**.
- Phân biệt **tag có thể thay đổi** với **digest định danh nội dung**, cũng như sự khác nhau giữa **image digest**, **image ID** và version của ứng dụng.
- Chọn chiến lược phù hợp cho dev, CI và môi trường cần triển khai có kiểm soát.
- Dùng `docker pull`, `docker image inspect`, `docker compose config`, `docker compose pull` và `docker compose up` để xác minh image thực tế.
- Pin một service Docker Compose bằng digest, ghi nhận nguồn gốc, cập nhật có chủ đích và kiểm tra tương thích nền tảng.
- Hiểu giới hạn của tính bất biến: pin digest **không đồng nghĩa** image an toàn, registry luôn còn giữ image hoặc dữ liệu trong volume bất biến.

**Ý chính:** tag giúp **chọn nhánh phiên bản dễ đọc**, còn digest giúp **chỉ định một hiện vật image cụ thể**. Chọn digest có nghĩa bạn chủ động quyết định **khi nào thay phiên bản**, thay vì để việc thay đổi tag từ registry quyết định ngầm.

## 1. Image reference được cấu thành như thế nào?

Dạng thường gặp:

~~~text
[registry[:port]/][namespace/]repository[:tag]
[registry[:port]/][namespace/]repository@sha256:<64-hex>
[registry[:port]/][namespace/]repository:tag@sha256:<64-hex>
~~~

Một số ví dụ:

| Image reference | Ý nghĩa |
| --- | --- |
| `nginx` | Repository `nginx` trên registry mặc định; nếu không ghi tag thì Docker thường dùng `latest` |
| `nginx:alpine` | Repository `nginx`, tag `alpine` |
| `redis:7-alpine` | Repository `redis`, tag chỉ dòng phát hành 7 trên nền Alpine |
| `docker.io/library/redis:7-alpine` | Cùng kiểu tham chiếu nhưng ghi rõ registry và namespace |
| `registry.example.com/team/api:1.4.2` | Image ứng dụng của một tổ chức, dùng tag dễ đọc |
| `registry.example.com/team/api@sha256:<digest>` | Chọn image theo digest của repository đó |
| `registry.example.com/team/api:1.4.2@sha256:<digest>` | Giữ tag làm ngữ cảnh con người, digest là nội dung được pin |

**Lưu ý:** `<digest>` trong các ví dụ là chỗ cần thay bằng chuỗi SHA-256 thực tế do registry cung cấp; không phải giá trị có thể chạy nguyên văn.

- **Registry** lưu và phân phối image; ví dụ Docker Hub hoặc registry riêng của doanh nghiệp.
- **Repository** là tên kho image bên trong registry; có thể có namespace/nhóm.
- **Tag** là tên tham chiếu con người dễ nhớ, do nhà phát hành quản lý.
- **Digest** thường có dạng `sha256:` theo sau bởi 64 ký tự hex, gắn với nội dung manifest hoặc image index trong registry.

Khi ghi `nginx` mà bỏ tag, Docker dùng `latest` theo quy tắc mặc định; chữ `latest` **không bảo đảm** đó là bản mới nhất theo số phiên bản, ổn định nhất hoặc an toàn nhất. Đây chỉ là **tên tag**, phụ thuộc cách nhà phát hành gắn nhãn.

## 2. Vì sao tag không mang tính bất biến?

Tag là một **tham chiếu có thể được gán lại**. Hôm nay `api:1.4` có thể trỏ đến digest A, ngày mai nhà phát hành sửa lỗi rồi xuất bản lại cùng tag trỏ đến digest B.

~~~mermaid
flowchart LR
    T["Tag api:1.4"] -->|"Ngày 1"| A["Manifest digest A"]
    T -->|"Ngày 15: tag được cập nhật"| B["Manifest digest B"]
    PA["compose.yaml<br/>image: api:1.4"] --> T
    PB["compose.yaml<br/>image: api@sha256:A"] --> A
~~~

Vì thế, **đặt số phiên bản trong tag không tự làm tag bất biến**. Các nhà cung cấp có thể dùng chiến lược tag khác nhau:

| Kiểu tag | Ưu điểm | Điều phải kiểm tra |
| --- | --- | --- |
| `latest` | Ngắn, thuận tiện cho thử nghiệm nhanh | Không mô tả phiên bản rõ ràng; có thể thay đổi ngoài dự kiến |
| `7` | Chọn dòng major | Có thể tự chuyển sang minor/patch mới trong dòng đó |
| `7-alpine` | Chọn dòng major và họ hệ điều hành | Vẫn có thể thay đổi base image, bản vá và gói |
| `7.4` | Thu hẹp đến dòng minor | Vẫn có thể được gán lại cho patch/build mới |
| `7.4.2` | Mô tả cụ thể hơn | Không có quy tắc chung buộc tag này bất biến |
| `build-4821` hoặc commit SHA | Hữu ích cho truy vết pipeline | Chỉ bất biến nếu quy trình push/registry thực sự cấm ghi đè |
| `@sha256:...` | Pin manifest/index theo nội dung | Cần quản lý cập nhật, nền tảng và khả năng truy xuất từ registry |

Một số registry có **chính sách immutable tag** để ngăn push đè tag đã tồn tại. Đây là một **cơ chế kiểm soát phía registry**, không phải tính chất vốn có của cú pháp `:tag`. Chính sách thường cần quản trị viên cấu hình và kiểm tra quyền xóa/tag retention riêng.

### Cùng tag nhưng hai môi trường có thể chạy image khác nhau

Giả sử máy Dev đã tải `redis:7-alpine` tuần trước, còn máy CI pull hôm nay sau khi tag được cập nhật. Nếu cả hai dùng image cache khác nhau hoặc pull policy khác nhau, phiên bản thực tế có thể không trùng nhau.

Ngược lại, chỉ sửa `compose.yaml` nhưng chưa pull image mới hoặc chưa tạo lại container thì container đang chạy vẫn có thể dùng image cũ. Muốn biết **cái gì đang chạy**, phải kiểm tra image và container thực tế; tên tag trong YAML chỉ là **đầu vào mong muốn**.

## 3. Digest: tham chiếu theo nội dung của manifest hoặc image index

Digest là dấu vân tay mật mã của một đối tượng trong registry: cùng nội dung đối tượng sẽ có cùng giá trị băm. Docker cho phép tham chiếu image bằng digest:

~~~yaml
services:
  cache:
    # Minh họa cú pháp: thay bằng digest thực từ registry trước khi chạy.
    image: redis@sha256:<digest-thuc-te>
~~~

Nếu registry gán lại tag `7-alpine` cho một bản Redis mới, tham chiếu **digest cũ không tự đổi**. Docker sẽ yêu cầu đúng hiện vật ứng với digest đã ghi, hoặc báo lỗi nếu không lấy được.

**Đừng nhầm ba thông tin sau:**

| Thông tin | Nó định danh gì? | Thường thấy ở đâu? |
| --- | --- | --- |
| `redis:7-alpine` | Tag tham chiếu trong registry; có thể được cập nhật | Compose YAML, `docker images` |
| `redis@sha256:...` | Manifest hoặc image index trong registry theo nội dung | Kết quả `docker pull`, `RepoDigests` |
| `sha256:...` của **image ID** | Image configuration cụ thể trong kho image cục bộ | `docker image inspect --format '{{.Id}}'` |

**Digest của image reference và image ID không nhất thiết giống nhau.** Manifest có metadata/layers và trỏ đến image config; image ID thường là digest của cấu hình image. Khi pin Compose, dùng **repository digest** lấy từ kết quả pull/registry, thay vì lấy `docker images -q` rồi coi đó là digest có thể dùng sau dấu `@`.

### Digest cố định nội dung, nhưng không đảm bảo mọi thứ

Pin digest **giúp**:

- Chạy lại đúng hiện vật image đã được tham chiếu, thay vì một image mới gắn lại cùng tag.
- Truy vết build/triển khai bằng giá trị cụ thể trong code review, log, manifest hoặc release record.
- Giảm sai khác do thay đổi tag ngoài ý muốn giữa máy Dev, CI và môi trường kiểm thử.

Pin digest **không tự bảo đảm**:

- Image không chứa lỗ hổng, mã độc hoặc cấu hình yếu; vẫn cần tin cậy nguồn, quét lỗ hổng và kiểm tra chữ ký/provenance khi phù hợp.
- Registry sẽ lưu giữ hiện vật mãi mãi; quyền truy cập, retention, xóa repository hoặc lỗi mạng vẫn có thể khiến pull thất bại.
- Ứng dụng chạy giống nhau nếu biến môi trường, volume, dữ liệu, secrets, kiến trúc CPU, Docker Engine hoặc dịch vụ phụ thuộc khác nhau.
- Image tự nhận bản vá bảo mật mới; muốn cập nhật bản vá phải **chọn digest mới**, kiểm thử và triển khai lại.

Tính bất biến ở đây áp dụng cho **đối tượng image đã định danh**; nó không làm cho container hoặc dữ liệu runtime trở thành bất biến.

## 4. Multi-platform: cùng một digest có thể chọn image khác nhau theo kiến trúc

Nhiều image công khai hỗ trợ `linux/amd64`, `linux/arm64` và những nền tảng khác. Registry có thể lưu một **image index/manifest list** trỏ đến nhiều manifest tương ứng từng nền tảng.

~~~mermaid
flowchart TB
    T["Tag redis:7-alpine"] --> IDX["Image index digest<br/>sha256:INDEX"]
    IDX --> A["linux/amd64 manifest<br/>sha256:AMD"]
    IDX --> B["linux/arm64 manifest<br/>sha256:ARM"]
    A --> LA["Layers + config amd64"]
    B --> LB["Layers + config arm64"]
~~~

Nếu pin **digest của index**, bạn đã cố định **tập biến thể nền tảng** được index tham chiếu. Khi máy AMD64 và ARM64 tải cùng index digest, Docker vẫn chọn **hai manifest con và bộ layer khác nhau** phù hợp từng kiến trúc.

Nếu yêu cầu kiểm thử cùng một binary/nền tảng, cần ghi nhận hoặc cố định `platform` khi phù hợp:

~~~yaml
services:
  worker:
    image: registry.example.com/team/worker@sha256:<index-digest-thuc-te>
    platform: linux/amd64
~~~

Cú pháp trên chỉ minh họa, phải thay digest thật. Không chọn `linux/amd64` một cách máy móc trên máy ARM: có thể cần giả lập, tốn tài nguyên hoặc không chạy được. Chọn nền tảng theo yêu cầu ứng dụng, image và môi trường chạy.

Có thể dùng công cụ Buildx nếu đã cài để kiểm tra manifest/index trên registry:

~~~bash
docker buildx imagetools inspect redis:7-alpine
~~~

Lệnh này hữu ích để xem digest cấp index, các manifest con và `Platform` mà registry công bố. Nếu chỉ có Docker CLI cơ bản, có thể xem `RepoDigests` sau khi `docker pull`, nhưng không nên suy đoán từ đó rằng mọi kiến trúc có cùng binary.

## 5. Chọn tag hay digest theo nhu cầu

| Nhu cầu | Gợi ý ban đầu | Lý do |
| --- | --- | --- |
| Thử nhanh image trong môi trường tạm | Tag có ngữ nghĩa, ví dụ `redis:7-alpine` | Dễ đọc và nhận phiên bản vá mới khi chủ động cập nhật |
| Dev dùng chung stack cần ổn định vài ngày/tuần | Tag đủ hẹp, có ghi nhận digest đang dùng | Cân bằng tiện dụng và truy vết |
| CI kiểm thử hồi quy cần cùng image giữa các lần chạy | **Digest đã duyệt**, hoặc release tag có bảo đảm immutable + bằng chứng digest | Giảm sai khác do registry cập nhật tag |
| Release/staging/production cần kiểm toán | Digest của image đã được build, quét và phê duyệt | Triển khai đúng hiện vật đã qua kiểm thử |
| Cần tự động nhận bản vá bảo mật | Quy trình cập nhật có lịch, PR thay digest, kiểm thử và phê duyệt | Tránh đóng băng image lỗi thời |
| Registry nội bộ có immutable tags | Tag theo build ID/commit, vẫn ghi nhận digest | Immutable tag có thể hỗ trợ quy trình; digest là bằng chứng nội dung |

**Không có một lựa chọn tối ưu cho mọi hoàn cảnh.** Với môi trường thực thi cần ổn định và truy vết, digest là cách mạnh để cố định hiện vật. Với môi trường dev muốn cập nhật thường xuyên, tag có thể tiện hơn, nhưng cần hiểu cơ chế pull và rủi ro thay đổi ngầm.

## 6. `pull_policy`: khi nào Compose kiểm tra registry?

Trường `pull_policy` điều khiển cách Compose lấy image cho service:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    pull_policy: missing
~~~

| Chính sách | Hành vi chính | Ứng dụng điển hình |
| --- | --- | --- |
| `missing` | Pull khi image cần thiết chưa có trong cache; tag `latest` là trường hợp đặc biệt vẫn được kiểm tra/pull | Dev, tiết kiệm thời gian và băng thông |
| `always` | Yêu cầu Compose pull image từ registry | Muốn kiểm tra/nhận bản mới của tag đang dùng |
| `never` | Không pull; cần image có sẵn ở local cache, nếu không sẽ lỗi | Kiểm thử offline hoặc dùng image đã được nạp sẵn và kiểm tra |
| `daily`, `weekly`, `every_12h` | Kiểm tra registry theo chu kỳ được hỗ trợ bởi Compose | Cập nhật định kỳ có kiểm soát hơn |

**Đặt `pull_policy: always` không làm tag bất biến.** Ngược lại, nếu tag đã được nhà phát hành cập nhật thì `always` có thể kéo về một image khác khi cấu hình Compose vẫn giữ nguyên.

**Đặt `pull_policy: never` không làm tag thành digest.** Nó chỉ tránh pull ngầm và sử dụng image đang nằm trong cache của host; hai máy có cache khác nhau vẫn có thể chạy image khác nhau. Nếu cần cùng hiện vật, hãy pin digest và bảo đảm hiện vật đó khả dụng trên các máy.

### Các lệnh CLI liên quan

~~~bash
# Tải/cập nhật image của service được khai báo, không khởi động container
docker compose pull cache

# Yêu cầu pull tất cả service images cần thiết trước khi chạy
docker compose up -d --pull always

# Chỉ dùng image đã có trong cache; thiếu sẽ báo lỗi
docker compose up -d --pull never

# Xem image mà Compose hiểu từ cấu hình
docker compose config --images
~~~

`docker compose pull` không tự thay image bên trong container **đang chạy**. Khi cần triển khai image mới, chạy `docker compose up -d` để Compose so sánh model/image và tạo lại container khi cần. `docker compose restart` chỉ khởi động lại container hiện có, **không tự chuyển sang image mới**.

Nếu cùng khai báo `build:` và `image:`, Compose còn có quy tắc ưu tiên build/pull; hãy đặt `pull_policy` tường minh, xác định image thực sự được tạo và đẩy lên registry, tránh mặc định rằng `up` luôn sử dụng bản build local mới nhất.

## 7. Xác định digest thực tế và tạo tham chiếu pin

Giả sử bạn cần cố định Redis đang dùng ở `redis:7-alpine`.

### Bước 1: Pull tag đã chọn

~~~bash
docker pull redis:7-alpine
~~~

Docker thường in dòng `Digest: sha256:...` trong kết quả. Đó là dữ liệu có thể ghi nhận cho lần pull hiện tại; **không chép một digest cũ từ bài hướng dẫn** rồi giả định nó vẫn là digest hiện hành.

### Bước 2: Xem repository digest và image ID

~~~bash
docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' redis:7-alpine
docker image inspect --format '{{.Id}}' redis:7-alpine
docker image ls --digests redis
~~~

Ví dụ cấu trúc kết quả (giá trị `...` chỉ để minh họa):

~~~text
docker.io/library/redis@sha256:...
sha256:...
~~~

Chọn **toàn bộ** tham chiếu `repository@sha256:digest` tương ứng registry/repository mà bạn thực sự định triển khai. Một image local có thể có nhiều `RepoDigests`; hãy xác định đúng tên repository, đừng tự động lấy phần tử đầu tiên khi có nhiều nguồn.

`RepoDigests` có thể trống nếu image chỉ được build ở local mà chưa có manifest từ registry. Trong trường hợp đó, cần push image vào registry trước hoặc dùng thông tin digest của manifest/index do pipeline publish cung cấp.

### Bước 3: Pin digest trong Compose

~~~yaml
services:
  cache:
    # Thay placeholder bằng repository digest thật từ lệnh inspect.
    image: docker.io/library/redis@sha256:<digest-thuc-te>
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Khi cấu hình đã pin đúng digest, việc người phát hành thay đổi tag `redis:7-alpine` **không tự đổi** image được yêu cầu cho service `cache`.

Để tài liệu dễ đọc, một số dự án ghi thêm tag dưới dạng chú thích hoặc dùng `repository:tag@sha256:digest`. Trong trường hợp có cả tag và digest, **digest** xác định hiện vật cần lấy; hãy bảo đảm tag chú thích vẫn mô tả đúng version để tránh đánh lừa người đọc.

## 8. Thực hành có thể tái tạo: chuyển Redis từ tag sang digest

Bài lab dùng hai service **Nginx** và **Redis** chạy trong cùng một Compose project. Nginx publish cổng host 18080; Redis có healthcheck và named volume để chứng minh đổi cách chọn image **không tự xóa dữ liệu runtime**.

**Điều kiện:** Docker Engine/Desktop đang chạy, `docker compose version` thành công, máy có quyền pull image từ registry và cổng TCP `18080` trên host đang trống. Tạo thư mục thực hành riêng; không dùng volume có dữ liệu quan trọng.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: digest-choice-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: "${CACHE_IMAGE:?Set CACHE_IMAGE in the selected env file}"
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  cache_data:
~~~

Ở đây `CACHE_IMAGE` được Compose **nội suy** để chọn image Redis; nó không phải biến do Redis tự dùng trong container. `web` phụ thuộc Redis healthy để minh họa điều phối startup; Nginx mặc định **chưa được cấu hình** truy vấn Redis, nên không suy đoán rằng việc `depends_on` chứng minh ứng dụng có kết nối cache.

### Bước 2: Tạo file `.env.tag` và chạy bằng tag

~~~dotenv
CACHE_IMAGE=redis:7-alpine
~~~

Chạy các lệnh sau trong cùng thư mục chứa `compose.yaml` và `.env.tag`:

~~~bash
docker compose --env-file .env.tag config --quiet
docker compose --env-file .env.tag config --images
docker compose --env-file .env.tag pull
docker compose --env-file .env.tag up -d
docker compose --env-file .env.tag ps

docker compose --env-file .env.tag exec cache redis-cli PING
docker compose --env-file .env.tag exec cache redis-cli SET lesson_data "du-lieu-can-giu"
docker compose --env-file .env.tag exec cache redis-cli GET lesson_data
~~~

Kết quả mong đợi: `PING` trả `PONG`, `SET` trả `OK` và `GET` trả `"du-lieu-can-giu"`. Nginx phục vụ ở `http://localhost:18080` (trên chính máy chạy Docker).

### Bước 3: Ghi lại digest Redis đã pull

~~~bash
docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' redis:7-alpine
docker image inspect --format '{{.Id}}' redis:7-alpine
~~~

Sao chép **một reference đầy đủ** có dạng:

~~~text
docker.io/library/redis@sha256:<64-ky-tu-hex-thuc-te>
~~~

Giá trị do chính Docker trả về mới là dữ liệu cần dùng. Nếu không có `RepoDigests`, xem lại cách image được pull hoặc kiểm tra digest được registry công bố. Không tự biến image ID thành repository digest.

### Bước 4: Tạo file `.env.digest` theo digest vừa ghi nhận

~~~dotenv
# DÁN DIGEST THỰC; dòng dưới chỉ là khuôn mẫu, chưa chạy nguyên văn được.
CACHE_IMAGE=docker.io/library/redis@sha256:<digest-thuc-te>
~~~

Sau khi thay `<digest-thuc-te>` bằng đúng chuỗi 64 ký tự hex, hãy so sánh hai cấu hình:

~~~bash
docker compose --env-file .env.tag config --images
docker compose --env-file .env.digest config --images
docker compose --env-file .env.digest config --quiet
~~~

Khác biệt của service `cache` bây giờ là **cách xác định image**: tag so với digest. Bản thân `docker compose config` chỉ kiểm tra cấu hình, không chứng minh registry có thể cung cấp digest đó.

### Bước 5: Kiểm chứng pull bằng digest và cập nhật service

~~~bash
docker compose --env-file .env.digest pull cache
docker compose --env-file .env.digest up -d
docker compose --env-file .env.digest ps
docker compose --env-file .env.digest exec cache redis-cli GET lesson_data
~~~

Dữ liệu Redis vẫn được giữ nhờ `cache_data` nếu volume của project chưa bị xóa và Redis vẫn dùng đường dẫn `/data`. Compose có thể tạo lại container khi image reference/cấu hình thay đổi; **đổi container không đồng nghĩa xóa named volume**.

Kiểm tra container đang chạy từ image nào bằng cách lấy container ID của service:

~~~bash
docker compose --env-file .env.digest ps -q cache
~~~

Với ID nhận được, dùng:

~~~bash
docker inspect --format '{{.Image}}' <container-id-thuc-te>
~~~

Giá trị `.Image` của container là ID image/config đã dùng để tạo container; nó có thể **khác repository digest** đã pin. Ghi nhận cả **reference trong Compose**, **repository digest** và **image ID thực tế** khi cần audit.

### Bước 6: Chứng minh cập nhật tag và cập nhật digest là hai quyết định khác nhau

Khi người phát hành có một build mới cho `redis:7-alpine`:

- `.env.tag` vẫn chỉ chứa `redis:7-alpine`. Nếu chạy `docker compose pull` hoặc `up --pull always`, tham chiếu đó có thể chuyển tới image mới.
- `.env.digest` chứa reference **cũ** `redis@sha256:...`. Dù pull lại, Docker vẫn yêu cầu hiện vật ở digest cũ, trừ khi chính bạn **sửa digest** trong cấu hình.
- Nếu registry không còn cung cấp digest cũ và máy không có image cache tương ứng, pull có thể **thất bại**. Tính bất biến không đồng nghĩa tính sẵn có vĩnh viễn.

Lab không yêu cầu chờ tag của Redis thay đổi thật; bạn có thể so sánh quy tắc tham chiếu và ghi nhận digest để chứng minh quyết định lựa chọn image đã được cố định.

### Bước 7: Dọn môi trường

~~~bash
docker compose --env-file .env.digest down
~~~

`down` gỡ container và network do project quản lý, nhưng **mặc định giữ named volume**. Chỉ khi bạn chắc chắn dữ liệu Redis của lab có thể xóa:

~~~bash
docker compose --env-file .env.digest down -v
~~~

Lệnh `-v` xóa cả named volume do Compose quản lý; không dùng với database có dữ liệu cần bảo tồn.

## 9. Chiến lược cập nhật digest có kiểm soát trong CI/CD

Pin digest giải quyết vấn đề **thay đổi ngầm**, nhưng có thể khiến image **không nhận bản vá mới** cho đến khi được cập nhật. Vì vậy cần một quy trình đổi digest minh bạch.

~~~mermaid
flowchart LR
    A["Phát hiện bản image mới<br/>từ registry/nhà phát hành"]
    B["Kiểm tra tag, digest,<br/>platform, nguồn gốc"]
    C["Quét lỗ hổng và kiểm thử<br/>trên image mới"]
    D["PR đổi digest<br/>trong Compose/lock config"]
    E["Code review và phê duyệt"]
    F["Triển khai, healthcheck,<br/>theo dõi và rollback"]
    A --> B --> C --> D --> E --> F
~~~

Một quy trình thực tế có thể gồm:

1. **Lựa chọn tag nguồn** theo chính sách: ví dụ `redis:7-alpine` hoặc tag release được nhóm đã duyệt.
2. **Xác định digest** sau pull/tra cứu registry. Ghi nhận repository, tag, digest, thời điểm và platform.
3. **Đánh giá nguồn và bảo mật**: xem release note, scan lỗ hổng, kiểm tra chữ ký/SBOM/provenance nếu có cơ chế hỗ trợ. Digest chỉ chỉ ra *nội dung nào*, không chứng minh *ai tin cậy nội dung ấy*.
4. **Chạy test**: cú pháp `docker compose config`, healthcheck, API/integration tests, tương thích dữ liệu và migration.
5. **Mở PR thay digest**: ghi rõ digest cũ → mới và lý do, giữ lại lịch sử review.
6. **Triển khai bằng cấu hình đã duyệt**: chạy `docker compose pull` và `docker compose up -d` theo chính xác project, `-f`, biến môi trường và image reference.
7. **Quan sát và khôi phục nếu cần**: lưu digest cũ để có thể chọn lại image cũ. Với database, rollback image có thể **không đảo ngược** thay đổi schema/dữ liệu; phải có kế hoạch migration/backup riêng.

Với image do nhóm tự build, CI có thể gắn tag theo commit/build, push lên registry, lấy **digest được registry xác nhận sau push**, rồi ghi giá trị đó vào cấu hình triển khai. Không lấy digest trước khi push rồi giả định luôn đồng nhất với manifest/index cuối cùng trên registry.

### Pin base image trong Dockerfile cũng quan trọng

Ngay cả khi Compose pin digest của image ứng dụng được triển khai, quá trình **build lại ứng dụng** vẫn có thể thay đổi nếu Dockerfile dùng base image mutable tag:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Để tái tạo build sát hơn, có thể pin base image bằng digest thực:

~~~dockerfile
# Minh họa; thay digest bằng giá trị thật của image đã kiểm tra.
FROM python:3.12-alpine@sha256:<digest-thuc-te>
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Pin base image không giải quyết hết mọi nguồn không xác định: `apk add`, `pip install`, `npm install`, tải file bên ngoài và bản thân mã nguồn vẫn có thể thay đổi nếu không cố định phiên bản/checksum. Cần kết hợp lockfile, nguồn phụ thuộc đáng tin và build provenance nếu yêu cầu tái tạo nghiêm ngặt.

## 10. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `manifest unknown` khi pull digest | Copy sai digest, sai repository hoặc registry đã xóa hiện vật | Xác minh `repository@sha256:...` với manifest/index thực tế; kiểm tra retention |
| `unauthorized` hoặc `denied` | Thiếu quyền pull, credential hết hạn hoặc sai registry | `docker login` vào đúng registry bằng tài khoản/credential phù hợp; kiểm tra quyền |
| `no matching manifest for linux/arm64` | Digest chỉ có manifest cho platform khác hoặc image không hỗ trợ kiến trúc | Kiểm tra image index, platform của host và cấu hình `platform:` |
| Dùng tag như cũ nhưng image trên CI khác Dev | Tag đã đổi hoặc cache/pull policy khác | So sánh `RepoDigests`, image ID, chính sách pull và thời điểm pull |
| Đã `docker compose pull` nhưng app vẫn phiên bản cũ | Container hiện tại chưa được tạo lại | Kiểm tra `docker compose ps`, `docker compose up -d`, rồi xác minh image ID container |
| `docker compose restart` không lên phiên bản mới | Restart không cập nhật container từ image mới | Chạy `docker compose up -d` sau khi pull/sửa reference |
| `pull_policy: never` chạy máy A nhưng lỗi máy B | Image có trong cache A, thiếu ở B | Nạp/pull trước đúng reference, hoặc chọn policy phù hợp |
| Pin digest lâu ngày nhưng scan có CVE mới | Image không tự nhận patch | Lập PR nâng digest qua test và phê duyệt |
| Dùng digest nhưng chạy khác trên AMD64 và ARM64 | Pin index nhiều nền tảng; mỗi host chọn manifest con riêng | Ghi nhận hoặc cố định platform khi bài toán đòi cùng biến thể |
| Thay digest mà Redis mất dữ liệu | Có thể đổi project name, volume name, mount path hoặc chương trình migration/khởi tạo khác | Kiểm tra `volumes`, `docker compose config`, mount và backup; không quy hết cho digest |
| `docker compose config` hợp lệ nhưng pull thất bại | Config không chứng minh registry có thể phục vụ reference | Chạy `docker compose pull`, kiểm tra network, quyền, digest và platform |

## 11. Checklist chọn image cho một service Compose

Trước khi commit một dòng `image:`, trả lời:

- **Nguồn:** image đến từ registry/repository nào, có được tin cậy và cập nhật thường xuyên không?
- **Chọn phiên bản:** dùng tag theo major/minor/patch hay digest? Ai được phép đổi tag ở registry?
- **Kiểm soát hiện vật:** có ghi nhận digest đầy đủ được registry công bố không? Có nhầm image ID với repository digest không?
- **Platform:** index có hỗ trợ các máy đang chạy không? Có yêu cầu khóa `platform` cụ thể không?
- **Pull policy:** máy Dev/CI có thể dùng cache khác nhau không? Có cần pull thường xuyên hay triển khai bằng digest đã duyệt?
- **Chất lượng:** image có qua kiểm thử, quét CVE, đánh giá provenance/chữ ký khi phù hợp không?
- **Bản vá:** ai theo dõi image lỗi thời và tạo PR cập nhật digest? Có lịch cập nhật an toàn không?
- **Runtime:** phiên bản image mới có tương thích với biến môi trường, network, volume, healthcheck, secrets và dữ liệu hiện có không?
- **Khôi phục:** có ghi lại reference trước khi đổi và có kế hoạch rollback/migration an toàn không?

Đừng coi việc chọn image là thao tác độc lập với Compose stack. Một image được pin vẫn có thể **không healthy** nếu healthcheck không hợp lệ, **không kết nối** service phụ thuộc do DNS/credentials sai, hoặc **không đọc được dữ liệu cũ** sau migration. Khi nâng digest, kiểm tra cả hệ thống nhiều container, không chỉ việc pull thành công.

## 12. Tự kiểm tra kiến thức

**Câu 1.** `image: redis:7-alpine` có đảm bảo hai lần pull cách nhau ba tháng cho ra cùng một image không?  
**Đáp án:** Không. Nhà phát hành có thể cập nhật tag sang digest mới.

**Câu 2.** Digest `sha256:...` và image ID từ `docker images -q` có luôn giống nhau không?  
**Đáp án:** Không. Repository digest thường định danh manifest/index; image ID thường định danh cấu hình image. Không thể thay thế tùy ý.

**Câu 3.** `image: redis@sha256:<digest>` có tự nhận bản vá bảo mật khi `redis:7-alpine` được cập nhật không?  
**Đáp án:** Không. Muốn cập nhật, phải chọn digest mới, kiểm thử rồi sửa cấu hình.

**Câu 4.** `pull_policy: always` và digest pin khác nhau thế nào?  
**Đáp án:** Policy quyết định *khi nào pull*; digest quyết định *hiện vật nào được yêu cầu*. Với tag mutable, `always` có thể lấy image mới; với digest đã pin, nó yêu cầu đúng digest đó.

**Câu 5.** Pin image index digest có đảm bảo máy AMD64 và ARM64 chạy cùng bytecode/binary không?  
**Đáp án:** Không nhất thiết. Một index có thể chứa nhiều manifest riêng theo platform; Docker chọn biến thể tương ứng.

**Câu 6.** Khi muốn kiểm chứng image đang chạy, chỉ đọc `compose.yaml` đã đủ chưa?  
**Đáp án:** Chưa. Cần đối chiếu image reference/digest và image ID của container thực tế sau `up`.

**Câu 7.** Vì sao dùng digest vẫn cần quét lỗ hổng và kiểm tra nguồn?  
**Đáp án:** Digest cố định danh tính nội dung, nhưng nội dung được cố định có thể vẫn không an toàn hoặc không được phát hành bởi nguồn đáng tin.

**Câu 8.** Dùng `down -v` để cập nhật image có cần thiết không?  
**Đáp án:** Không. `-v` xóa named/anonymous volume trong phạm vi được quản lý và có thể làm mất dữ liệu; thay image không yêu cầu xóa volume.

## Tài liệu tham khảo

- Docker Docs — [Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/): ý nghĩa tag/digest và cú pháp tham chiếu image.
- Docker Docs — [Compose container specification: `image`, `pull_policy`, `platform`](https://docs.docker.com/reference/compose-file/container-spec/): điều khiển image trong service.
- Docker Docs — [`docker compose pull`](https://docs.docker.com/reference/cli/docker/compose/pull/), [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): pull image và tạo lại container.
- Docker Docs — [Image listing and digests](https://docs.docker.com/reference/cli/docker/image/ls/): xem digest và image ID.
- Docker Docs — [Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): manifest list/index và image theo kiến trúc.
- Docker Docs — [Image digests and multi-platform manifests](https://docs.docker.com/dhi/explore/security-concepts/digests/): phân biệt digest của image index và manifest cho từng platform.
- Docker Docs — [Building best practices: Pin base image versions](https://docs.docker.com/build/building/best-practices/): tag mutable, pin digest và quy trình cập nhật.
- Docker Docs — [Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): tương tác giữa `build`, `image` và việc push image ứng dụng.
