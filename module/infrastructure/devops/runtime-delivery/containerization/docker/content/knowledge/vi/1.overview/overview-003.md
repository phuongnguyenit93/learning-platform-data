# Image, container, Dockerfile và registry liên hệ với nhau như thế nào?

Trong Docker, **Dockerfile mô tả cách tạo image**, **image là gói phần mềm để triển khai**, **container là một phiên bản đang được tạo/chạy từ image**, còn **registry là nơi lưu trữ và phân phối image**. Bốn khái niệm kết nối thành một quy trình xuyên suốt: viết cấu hình đóng gói, build, phân phối, rồi triển khai ứng dụng.

Bài này thuộc phần **Tổng quan** của Docker trong mảng DevOps Runtime Delivery và Containerization. Nắm được mối liên hệ này là nền tảng để học Docker Engine, BuildKit, Docker Compose, mạng, volume, tối ưu bản dựng, bảo mật chuỗi cung ứng và xử lý sự cố vận hành.

## 1. Phân biệt bốn thành phần

| Thành phần | Bản chất | Vai trò chính | Ví dụ |
| --- | --- | --- | --- |
| **Dockerfile** | Tệp văn bản chứa các chỉ thị build | Định nghĩa cách tạo image từ base image, mã nguồn và các bước cài đặt | `FROM nginx:stable-alpine`, `COPY index.html ...` |
| **Image** | Tập hợp layer filesystem và metadata cấu hình, được xác định theo nội dung | Gói ứng dụng và môi trường cần thiết để tạo container | `demo-web:1.0`, `nginx:stable-alpine` |
| **Container** | Một instance được tạo từ image, có trạng thái, lớp ghi riêng và cấu hình runtime | Chạy tiến trình của ứng dụng trong môi trường cách ly | Container tên `web-1` đang phục vụ HTTP |
| **Registry** | Dịch vụ lưu trữ và phân phối image | Cho phép push/pull image giữa môi trường build và triển khai | Docker Hub, GitHub Container Registry, registry riêng |

Có thể hình dung **Dockerfile như công thức**, **image như sản phẩm đã đóng gói**, **container như một lần sử dụng sản phẩm**, còn **registry như kho phân phối**. Phép so sánh chỉ để dễ nhớ: container thực tế là một tập hợp tiến trình được Docker Engine quản lý và cách ly bằng những cơ chế của hệ điều hành.

Hai ý cần phân biệt ngay từ đầu:

- **Dockerfile không phải container**: nó được dùng lúc build. Một image đã tồn tại có thể chạy trên máy khác mà không cần chuyển Dockerfile theo.
- **Image không phải container**: một image có thể tạo ra nhiều container độc lập. Xóa một container không mặc nhiên xóa image; sửa tệp bên trong container cũng không sửa image gốc.

## 2. Luồng liên hệ từ mã nguồn đến ứng dụng đang chạy

```mermaid
flowchart LR
    A["Mã nguồn + Dockerfile<br/>+ build context"] -->|docker build| B["Builder / BuildKit"]
    R[("Registry")] -->|"pull base image<br/>khi cần"| B
    B --> C["Image trên máy build"]
    C -->|"docker tag + docker push"| R
    R -->|"docker pull"| D["Image trên máy triển khai"]
    C -->|"docker run"| E["Container cục bộ"]
    D -->|"docker run"| F["Container triển khai"]
```

Quy trình thường diễn ra theo các bước:

1. **Tác giả viết Dockerfile** và chuẩn bị mã nguồn, dependency, cấu hình cần thiết trong *build context*.
2. **Builder** (thường sử dụng BuildKit trong Docker hiện đại) đọc Dockerfile, tải base image nếu cần, thực thi các bước build và tạo **image**. Docker CLI gửi yêu cầu qua Docker Engine hoặc builder phù hợp.
3. **Image nhận tên và tag**, chẳng hạn `demo-web:1.0`. Image có thể nằm ở kho image cục bộ của máy build.
4. **Người triển khai push image lên registry** để hệ thống CI/CD hoặc máy khác có thể lấy về. Registry lưu các manifest và blob cấu thành image.
5. **Máy triển khai pull image** từ registry, sau đó tạo và khởi động container bằng `docker run`, Docker Compose hoặc một hệ thống điều phối.
6. **Docker Engine quản lý container**: filesystem, tiến trình, mạng, giới hạn tài nguyên, mount và vòng đời. Khi ứng dụng được nâng cấp, thường tạo container mới từ image phiên bản mới.

Registry cũng có thể đóng vai trò **nguồn base image** ở bước build: chỉ thị `FROM` có thể yêu cầu Docker tải image nền từ registry. Nếu chạy `docker run` với image chưa có cục bộ, Docker thường tự pull image đó theo pull policy đang dùng.

> **Quy tắc cốt lõi:** build tạo **image**; push/pull chuyển **image**; run tạo **container** từ **image**. Registry phân phối image, bản thân registry không thực thi ứng dụng.

## 3. Dockerfile biến đầu vào thành image ra sao?

Dockerfile là tập hợp các chỉ thị được xử lý theo thứ tự. Một số chỉ thị thường gặp:

| Chỉ thị | Tác dụng |
| --- | --- |
| `FROM` | Chọn base image hoặc stage trước đó; là điểm khởi đầu của stage build |
| `WORKDIR` | Đặt thư mục làm việc cho các chỉ thị liên quan và mặc định của container |
| `COPY` | Sao chép tệp từ build context hoặc stage khác vào image |
| `RUN` | Chạy lệnh trong quá trình **build** để tạo filesystem/layer kết quả |
| `ENV` | Khai báo biến môi trường trong image và mặc định cho container |
| `CMD` | Cung cấp lệnh/đối số mặc định khi **container chạy**; có thể bị ghi đè |
| `ENTRYPOINT` | Khai báo chương trình khởi chạy chính của container |
| `EXPOSE` | Ghi nhận cổng mà ứng dụng dự kiến lắng nghe; **không tự publish cổng ra host** |

Không phải mỗi chỉ thị đều tạo layer filesystem mới. Docker image gồm các lớp filesystem bất biến cùng với metadata như environment, working directory và lệnh chạy mặc định. Các lớp chia sẻ được giúp cache build, tái sử dụng dữ liệu và giảm lượng dữ liệu phải truyền khi push/pull. Khi dùng multi-stage build, chỉ nội dung được đưa vào stage cuối mới đi vào image kết quả.

**Build context** là tập tệp mà builder được phép truy cập từ vị trí truyền vào lệnh build, ví dụ dấu `.` trong `docker build -t demo-web:1.0 .`. Tệp `.dockerignore` giúp loại bỏ nội dung không cần thiết, như `.git`, log hoặc thư mục cache, khỏi context; điều này thường làm build nhanh hơn và hạn chế rò rỉ dữ liệu không cần thiết. Không đưa mật khẩu, token hoặc khóa riêng vào image qua `COPY`, `ARG` hoặc `ENV` như một cách truyền bí mật.

### Ví dụ: đóng gói một trang HTML bằng Nginx

Giả sử thư mục dự án có hai tệp:

```text
demo-web/
├── Dockerfile
└── index.html
```

Nội dung `index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Docker Demo</title></head>
  <body><h1>Xin chào từ Docker!</h1></body>
</html>
```

Nội dung `Dockerfile`:

```dockerfile
FROM nginx:stable-alpine
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 80
```

Giải thích:

- `FROM` lấy nền Nginx có sẵn, bao gồm web server và cấu hình khởi chạy của image đó.
- `COPY` thêm trang HTML của ứng dụng vào thư mục Nginx phục vụ mặc định.
- `EXPOSE 80` mô tả cổng HTTP trong container; việc ánh xạ cổng ra máy chủ diễn ra ở lệnh `docker run -p`.

Trong thư mục `demo-web`, chạy:

```bash
docker build -t demo-web:1.0 .
docker image ls
```

Lệnh đầu yêu cầu build từ Dockerfile trong context hiện tại và gắn tên/tag `demo-web:1.0` cho image. Lệnh thứ hai liệt kê image có trên máy. Nếu bản base image đã có sẵn và cache còn hợp lệ, builder có thể tái sử dụng kết quả thay vì tải/build lại.

Tiếp theo, tạo container:

```bash
docker run -d --name demo-web -p 8080:80 demo-web:1.0
docker ps
docker logs demo-web
```

- `-d`: chạy ở chế độ detached.
- `--name demo-web`: đặt tên container dễ tham chiếu.
- `-p 8080:80`: ánh xạ cổng **8080 của host** đến cổng **80 của container**.
- `demo-web:1.0`: image dùng làm mẫu để tạo container.

Truy cập `http://localhost:8080` bằng trình duyệt, hoặc thử `curl http://localhost:8080` nếu hệ thống có curl. Trang sẽ trả về dòng **“Xin chào từ Docker!”**, với điều kiện Docker Engine đang hoạt động và cổng 8080 chưa bị chiếm.

Dừng và xóa container sau khi thực hành:

```bash
docker stop demo-web
docker rm demo-web
```

Hai lệnh này **không xóa image** `demo-web:1.0`; có thể dùng lại image để tạo container khác. Khi cần xóa image và không còn container tham chiếu đến nó, dùng `docker image rm demo-web:1.0`.

## 4. Một image tạo được nhiều container như thế nào?

Khi Docker tạo container, các lớp filesystem của image được dùng làm nền **chỉ đọc**; container thường có thêm lớp filesystem **có thể ghi** riêng. Docker đồng thời cấu hình tiến trình, namespace, cgroups, network, mount và các tùy chọn runtime. Cơ chế lưu trữ thực tế phụ thuộc storage driver hoặc snapshotter đang dùng.

Có thể chạy hai container từ cùng một image:

```bash
docker run -d --name web-a -p 8081:80 demo-web:1.0
docker run -d --name web-b -p 8082:80 demo-web:1.0
```

Cả hai dùng chung dữ liệu image nền nhưng có tiến trình, trạng thái, địa chỉ mạng và lớp ghi riêng. Host không thể ánh xạ hai container đến **cùng một cổng host** 8081 nếu không có thêm cơ chế định tuyến hoặc thay đổi cấu hình; vì thế ví dụ dùng 8081 và 8082.

Nếu bạn sửa tệp trong `web-a`, thay đổi đó không tự xuất hiện trong `web-b` và cũng không cập nhật image `demo-web:1.0`. Những thay đổi chỉ nằm ở lớp ghi của container sẽ mất khi container bị xóa. Dữ liệu cần tồn tại lâu dài, chẳng hạn database hoặc nội dung tải lên, nên đặt trong **Docker volume** hoặc bind mount có thiết kế quyền truy cập phù hợp.

Khi sửa Dockerfile hoặc mã nguồn, cần **build lại image** để tạo kết quả mới. Container đang chạy không tự chuyển sang image mới chỉ vì tag `demo-web:1.0` được build lại; thường phải dừng và tái tạo container từ image mong muốn. Đây là cơ sở của các chiến lược triển khai lặp lại và thay thế instance trong DevOps.

Dọn hai container thử nghiệm:

```bash
docker stop web-a web-b
docker rm web-a web-b
```

## 5. Registry lưu gì, và image được xác định bằng gì?

Một image có thể được tham chiếu bởi tên có dạng:

```text
[registry-host[:port]/][namespace/]repository[:tag]
```

Ví dụ:

- `nginx:stable-alpine`: Docker mặc định tìm trên Docker Hub với namespace ngầm định phù hợp.
- `ghcr.io/YOUR_NAMESPACE/demo-web:1.0`: một image trong GitHub Container Registry.
- `registry.example.com/team/demo-web:1.0`: một registry riêng (địa chỉ minh họa).

**Repository** nhóm các phiên bản image có cùng tên logic. **Tag** là nhãn thuận tiện như `1.0`, `2026-11-30` hoặc `stable`, nhưng nhãn **có thể được trỏ sang nội dung khác** khi nhà phát hành push lại. Vì thế, tag không bảo đảm mã nguồn và dependency bất biến qua thời gian.

**Digest** (thường ở dạng `sha256:...`) là định danh dựa trên nội dung của manifest hoặc image index được tham chiếu. Pull theo `repository@sha256:...` giúp chọn đúng đối tượng đã phát hành, có ích cho tái lập triển khai và kiểm soát chuỗi cung ứng. Cần lưu ý image nhiều kiến trúc CPU có thể dùng một image index trỏ đến các manifest con khác nhau, nên digest của index và digest của manifest theo nền tảng không nhất thiết giống nhau; image ID cục bộ cũng không mặc nhiên bằng registry digest.

Quá trình `docker push` thường chỉ tải các blob/layer còn thiếu lên registry; `docker pull` cũng tận dụng layer có sẵn trên máy. Quy trình này tận dụng tính định danh theo nội dung, tránh truyền lại toàn bộ image trong mọi lần phát hành.

### Đưa image của ví dụ lên registry

Giả sử bạn có quyền push đến repository `ghcr.io/YOUR_NAMESPACE/demo-web` (thay `YOUR_NAMESPACE` bằng namespace thật), thực hiện:

```bash
docker tag demo-web:1.0 ghcr.io/YOUR_NAMESPACE/demo-web:1.0
docker login ghcr.io
docker push ghcr.io/YOUR_NAMESPACE/demo-web:1.0
```

- `docker tag` thêm một **tên tham chiếu** cho image có sẵn, không build lại hoặc tạo bản sao đầy đủ.
- `docker login` xác thực với registry theo phương thức nhà cung cấp hỗ trợ; tài khoản phải có quyền push.
- `docker push` xuất bản image để nơi khác có thể pull, theo quyền truy cập của repository.

Trên một máy đã cài Docker và có quyền pull:

```bash
docker pull ghcr.io/YOUR_NAMESPACE/demo-web:1.0
docker run -d --name deployed-web -p 8080:80 ghcr.io/YOUR_NAMESPACE/demo-web:1.0
```

Máy nhận **không cần Dockerfile hoặc mã nguồn** để tạo container từ image đã phát hành. Với repository private, máy nhận cần xác thực và quyền pull phù hợp. Một image có thể chạy trên nhiều host nếu kiến trúc CPU, hệ điều hành và các yêu cầu runtime tương thích. Cần kiểm tra các cấu hình môi trường, secret, mạng và volume vì image không tự cung cấp mọi dữ liệu của môi trường vận hành.

## 6. Tag, image, container và registry trong một lần cập nhật ứng dụng

Giả sử trang demo được sửa. Một luồng phát hành nên dùng tag gắn với bản build cụ thể:

```bash
docker build -t demo-web:1.1 .
docker tag demo-web:1.1 ghcr.io/YOUR_NAMESPACE/demo-web:1.1
docker push ghcr.io/YOUR_NAMESPACE/demo-web:1.1
```

Ở môi trường triển khai, pull image `1.1` rồi **tạo container mới** từ nó. Container `1.0` đang chạy vẫn giữ filesystem và tiến trình của instance cũ cho đến khi bị thay thế. Việc cập nhật image trong registry, thay tag hoặc pull bản mới **không tự thay tiến trình bên trong container cũ**.

Trong CI/CD, pipeline thường build → test/scan → gắn tag/digest → push → triển khai và kiểm tra sức khỏe ứng dụng. Docker Compose có thể mô tả nhiều service và hỗ trợ `build:` (build image) hoặc `image:` (chọn image), nhưng Compose cũng dựa trên cùng nguyên tắc: **container được tạo từ image**.

Để tăng khả năng truy vết và bảo mật khi phát hành:

- Ưu tiên tag theo phiên bản/commit và lưu **digest đã triển khai**; cân nhắc triển khai theo digest khi cần khóa chính xác artifact.
- Cập nhật và kiểm tra lỗ hổng của base image/dependency; image cũ vẫn có thể chứa lỗ hổng dù container chạy bình thường.
- Dùng multi-stage build và `.dockerignore` để giảm nội dung không cần thiết trong image.
- Không đóng gói secret vào image; truyền secret bằng cơ chế phù hợp ở build/runtime, hạn chế quyền của container và registry.
- Phân biệt **artifact image** với **cấu hình runtime** (biến môi trường, cổng, volume, giới hạn CPU/RAM, quyền, network) để điều tra đúng lớp khi có sự cố.

## 7. Những nhầm lẫn thường gặp và cách kiểm tra

| Hiện tượng / nhận định | Giải thích chính xác | Kiểm tra gợi ý |
| --- | --- | --- |
| “Có Dockerfile thì ứng dụng đang chạy.” | Dockerfile chỉ mô tả build; phải có image và tạo/khởi động container. | `docker image ls`, `docker ps -a` |
| “Đổi tag nghĩa là tạo image mới.” | `docker tag` tạo thêm tham chiếu cho image đã có. | `docker image inspect` hai tag và so sánh ID |
| “Push image sẽ khởi chạy ứng dụng trên registry.” | Registry lưu và phân phối image; runtime trên host mới chạy container. | `docker push`, sau đó kiểm tra `docker ps` trên host triển khai |
| “Sửa source thì container đang chạy tự đổi.” | Source thay đổi cần build và tái tạo container theo phiên bản mới. | Kiểm tra image/tag mà container tham chiếu với `docker inspect` |
| “Xóa container làm mất luôn image.” | Container có vòng đời riêng; image thường vẫn tồn tại. | `docker ps -a` và `docker image ls` |
| “Dữ liệu ghi trong container luôn tồn tại.” | Lớp ghi của container gắn với vòng đời container; volume có vòng đời riêng. | `docker inspect` phần mounts |
| “EXPOSE 80 mở cổng 80 trên host.” | `EXPOSE` chỉ khai báo metadata; `-p` mới publish cổng. | `docker port demo-web` hoặc `docker ps` |
| “Tag stable luôn giống hệt qua mọi lần pull.” | Tag có thể bị cập nhật để trỏ sang manifest khác. | Kiểm tra digest khi pull/triển khai |

Một số lệnh hỗ trợ chẩn đoán:

```bash
docker image ls
docker image inspect demo-web:1.0
docker history demo-web:1.0
docker ps -a
docker inspect demo-web
docker logs demo-web
```

Trong đó `docker image inspect` cho biết metadata image, `docker history` giúp nhìn các bước/layer lịch sử build, còn `docker inspect` đối với container cung cấp thông tin image tham chiếu, cấu hình mạng, mount và runtime. Lệnh `docker logs` hiển thị output được thu thập qua logging driver phù hợp; không thay thế các hệ thống quan sát chuyên sâu.

## 8. Tự kiểm tra hiểu biết

1. Một nhóm build image `api:2.0`, push lên registry, sau đó triển khai trên ba máy. Máy triển khai có cần giữ Dockerfile không? **Không**, nếu đã có quyền lấy image tương thích và cấu hình runtime cần thiết.
2. Hai container cùng khởi tạo từ `api:2.0` có dùng chung toàn bộ trạng thái? **Không**. Chúng có thể dùng chung các layer image nền, nhưng tiến trình và lớp ghi riêng; chỉ dữ liệu được chủ động chia sẻ qua mount, network hay dịch vụ ngoài mới được chia sẻ.
3. Nếu `api:latest` bị push lại, container đang chạy từ lần pull trước có lập tức đổi mã ứng dụng? **Không**. Cần triển khai lại từ image mới.
4. Khi cần biết chính xác mã đã chạy trong production, nên chỉ lưu `api:latest` hay ghi lại digest? **Ghi lại digest** (và metadata build/commit tương ứng) để truy vết đúng artifact.

**Mô hình ghi nhớ:** **Dockerfile + build context** → **build bằng Docker/BuildKit** → **image** → **push/pull qua registry** → **run bằng Docker Engine** → **container**. Phân biệt rõ artifact khi build, nơi phân phối và instance khi chạy sẽ giúp bạn thiết kế pipeline, tối ưu dung lượng image và xử lý lỗi triển khai Docker nhất quán.
