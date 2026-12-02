# Các đối tượng Docker: image, container, network, volume và build cache

## 1. Mục tiêu và bối cảnh

Khi dùng Docker, người học thường bắt đầu với các lệnh như `docker build`, `docker run` và `docker compose up`. Đằng sau những lệnh này là các đối tượng có vòng đời khác nhau. Có đối tượng mô tả **phần mềm sẽ chạy** (image), có đối tượng là **lần chạy thực tế** (container), có đối tượng quản lý **kết nối** (network) hoặc **dữ liệu bền vững** (volume), và có dữ liệu trung gian giúp **tăng tốc độ dựng image** (build cache).

Trong module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, việc phân biệt năm loại đối tượng này là nền tảng để hiểu Docker Engine, Dockerfile, BuildKit, Compose; đồng thời hỗ trợ tối ưu bản dựng, kiểm soát tài nguyên, bảo vệ chuỗi cung ứng và xử lý sự cố triển khai.

Sau bài học, bạn có thể:

- Mô tả được vai trò, mối liên hệ và vòng đời của **image, container, network, volume, build cache**.
- Giải thích sự khác biệt giữa **image layer**, **lớp ghi của container**, **volume** và **build cache**.
- Dùng các lệnh Docker để tạo, liệt kê, kiểm tra và dọn dẹp từng loại đối tượng đúng phạm vi.
- Dự đoán dữ liệu nào còn lại khi dừng hoặc xóa container, xóa image hay dọn build cache.
- Nhận diện các lỗi về kết nối, dữ liệu và dung lượng đĩa phát sinh do nhầm lẫn giữa các đối tượng.

## 2. Mô hình quan hệ tổng thể

```mermaid
flowchart LR
    DF["Dockerfile + mã nguồn"] --> B["Builder / BuildKit"]
    B -->|"kết quả build"| I[("Image")]
    B <--> BC[("Build cache")]
    REG[("Container registry")] <-->|"pull / push"| I
    I -->|"create / run"| C["Container"]
    C -->|"lớp ghi tạm thời"| RW[("Writable layer")]
    C -->|"kết nối endpoint"| N[("Network")]
    C -->|"mount"| V[("Volume")]
    C -->|"thực thi tiến trình"| PROC["Tiến trình ứng dụng"]
```

Sơ đồ mô tả quan hệ logic; cách cài đặt lưu trữ và builder có thể thay đổi giữa các phiên bản hoặc cấu hình Docker.

1. **Dockerfile, mã nguồn và ngữ cảnh build** là đầu vào cho builder. BuildKit có thể tái sử dụng kết quả công việc trước đó trong **build cache**.
2. **Image** là đầu ra được dùng làm mẫu để tạo **container**. Image cũng có thể được kéo về từ hoặc đẩy lên **registry**.
3. **Container** là một thực thể của Docker Engine được tạo từ image, có cấu hình và trạng thái riêng. Khi chạy, nó chứa một hoặc nhiều tiến trình.
4. Container có thể được nối với một hoặc nhiều **network**, đồng thời gắn một hoặc nhiều **volume** để lưu dữ liệu.
5. **Build cache** phục vụ quá trình build. Nó không phải nơi lưu dữ liệu nghiệp vụ của ứng dụng đang chạy.

Các đối tượng tồn tại trong phạm vi **Docker Engine đích** mà CLI đang kết nối đến. Cùng một lệnh `docker image ls` có thể cho kết quả khác nhau nếu người vận hành chuyển Docker context sang một daemon khác. Cache còn phụ thuộc builder được chọn, nhất là khi sử dụng Buildx với nhiều builder.

### Bảng phân biệt nhanh

| Đối tượng | Dùng để làm gì? | Đặc điểm vòng đời | Lệnh xem thông tin |
| --- | --- | --- | --- |
| **Image** | Đóng gói filesystem, metadata, cấu hình khởi chạy của ứng dụng | Có thể dùng tạo nhiều container; nội dung image được định danh bằng digest, còn tag có thể đổi đích | `docker image ls`, `docker image inspect` |
| **Container** | Quản lý một lần chạy cụ thể của image và trạng thái của nó | Có thể ở trạng thái created, running, exited; xóa container sẽ xóa lớp ghi riêng của nó | `docker ps -a`, `docker inspect`, `docker logs` |
| **Network** | Kết nối container với nhau hoặc với mạng bên ngoài theo driver/cấu hình | Tồn tại độc lập ở cấp Engine; container có thể kết nối/ngắt kết nối | `docker network ls`, `docker network inspect` |
| **Volume** | Lưu dữ liệu ngoài lớp ghi container | Named volume thường tiếp tục tồn tại sau khi container bị xóa | `docker volume ls`, `docker volume inspect` |
| **Build cache** | Tái sử dụng công việc dựng image để rút ngắn các lần build | Có thể bị thu gom, prune hoặc thay đổi khi input/build configuration đổi | `docker system df`, `docker buildx du` (nếu có Buildx) |

## 3. Image: mẫu đóng gói ứng dụng

**Image** là tập nội dung và metadata dùng để tạo container. Một image thường được biểu diễn dưới dạng các lớp filesystem cùng cấu hình như lệnh khởi chạy mặc định, biến môi trường, thư mục làm việc và một số thông tin khác. Image không phải một tiến trình đang chạy.

Ví dụ:

```bash
docker image pull nginx:alpine
docker image ls
docker image inspect nginx:alpine
```

`docker image pull` lấy image về kho của Engine hiện được chọn; `docker image ls` liệt kê các image mà Engine biết; `docker image inspect` hiển thị metadata chi tiết. Trong máy dùng Engine từ xa, image được lưu ở phía **daemon đích**, không đương nhiên nằm trên máy có terminal.

### 3.1 Tag và digest khác nhau

- **Tên và tag**, ví dụ `nginx:alpine`, là cách đặt tham chiếu dễ đọc. Tag có thể được trỏ tới nội dung image khác ở những thời điểm khác nhau.
- **Digest**, thường ở dạng `sha256:...`, định danh nội dung theo hàm băm. Tham chiếu `repository@sha256:...` hỗ trợ cố định nội dung đã chọn, hữu ích cho triển khai tái lập và kiểm soát chuỗi cung ứng.
- Các image đa kiến trúc có thể dùng **manifest list/image index**; từ một tag hoặc digest của index, Docker chọn biến thể phù hợp với nền tảng. Vì vậy, khi đối chiếu digest cần biết đang nói về index hay manifest cụ thể của một nền tảng.

Không nên coi tag `latest` là bằng chứng image mới nhất theo thời gian hoặc đã được kiểm thử. Trong môi trường sản xuất, nên quản lý phiên bản rõ ràng và cân nhắc khóa digest sau khi xác thực nguồn image.

### 3.2 Image layer không phải dữ liệu ghi của container

Các lớp nội dung của image có tính **bất biến theo digest**. Khi nhiều container khởi tạo từ cùng một image, Engine có thể tái sử dụng dữ liệu image chung; mỗi container lại có trạng thái và lớp ghi riêng. Sửa file trong container đang chạy không tự làm thay đổi image gốc.

Ví dụ, hai container cùng dùng image `nginx:alpine` vẫn có tiến trình, trạng thái và lớp ghi khác nhau. Khi xóa một container, image có thể tiếp tục tồn tại và được sử dụng để tạo container khác.

### 3.3 Image được tạo và phân phối như thế nào?

```text
Mã nguồn + Dockerfile
       |
       v
Docker build / BuildKit ----> image tại builder hoặc image store được cấu hình
                                      |
                              push lên registry
                                      |
                              pull về Engine khác
                                      |
                              tạo container mới
```

Trong luồng triển khai, việc **build một image** khác với **chạy container từ image**. Image cần được đưa tới nơi chạy bằng cách phù hợp, chẳng hạn push lên registry rồi pull xuống Engine triển khai. Không nên mặc định rằng kết quả của một builder tách rời đã tự xuất hiện trong kho image của Engine đích.

## 4. Container: thực thể có trạng thái của image

**Container** là một đối tượng được tạo từ image, gồm cấu hình runtime, filesystem có lớp ghi và metadata về trạng thái thực thi. Khi container ở trạng thái running, ứng dụng bên trong chạy như các tiến trình được cách ly và quản lý tài nguyên bởi cơ chế của hệ điều hành và runtime.

```bash
docker run -d --name web-demo nginx:alpine
docker ps
docker ps -a
docker inspect web-demo
docker logs web-demo
```

- `docker run` là thao tác tiện lợi gộp việc **tạo** và **khởi động** container.
- `docker ps` mặc định chỉ hiển thị container đang chạy; `docker ps -a` bao gồm cả các container đã dừng.
- `docker inspect` cung cấp trạng thái, cấu hình mount, network và image tham chiếu.
- `docker logs` truy vấn đầu ra được Docker thu thập theo logging driver/cấu hình; không phải mọi ứng dụng đều ghi đầy đủ log ra stdout/stderr.

Các thao tác vòng đời:

```bash
docker stop web-demo
docker start web-demo
docker rm -f web-demo
```

`stop` yêu cầu tiến trình dừng một cách có kiểm soát rồi cưỡng bức nếu vượt thời hạn; `start` chạy lại container hiện có từ cấu hình và lớp ghi còn lại; `rm -f` cưỡng bức dừng và **xóa đối tượng container**. Sau `rm`, lớp ghi riêng của container mất; image và named volume không bị xóa chỉ vì container bị xóa.

### 4.1 Sự khác nhau giữa lớp ghi container và volume

Giả sử ứng dụng ghi file `/tmp/result.txt` trong container mà không mount volume. Dữ liệu đó nằm trong lớp ghi container. Khi **stop** rồi **start lại cùng container**, file thường vẫn còn. Khi xóa container và tạo container mới từ image, file đó không tự được chuyển sang container mới.

Ngược lại, nếu ứng dụng ghi vào đường dẫn đã mount một **named volume**, dữ liệu nằm ngoài lớp ghi container và có thể được gắn lại cho container khác. Vì thế, việc chọn đúng nơi lưu dữ liệu quan trọng hơn việc chỉ cấu hình restart policy.

> **Một container không đồng nghĩa với một máy ảo.** Container chia sẻ kernel của môi trường host Linux; nó dùng image, namespaces, cgroups và cơ chế filesystem/network để tổ chức tiến trình. Docker Desktop có thể chạy Docker Linux containers trong môi trường Linux được quản lý bởi Desktop.

## 5. Network: kết nối container và dịch vụ

**Docker network** là đối tượng biểu diễn miền kết nối mạng mà các container có thể tham gia. Khi một container gắn vào network, Engine thiết lập các endpoint và cấu hình mạng tương ứng theo driver.

Các kiểu thường gặp:

| Kiểu network | Đặc điểm chính | Ví dụ sử dụng |
| --- | --- | --- |
| **User-defined bridge** | Network bridge do người dùng tạo trên một Engine; các container cùng mạng thường có thể phân giải tên container qua DNS tích hợp | Nhiều dịch vụ cùng host, ví dụ web và API |
| **Default bridge** | Bridge mặc định khi không chỉ định network trên môi trường hỗ trợ | Thử nghiệm đơn giản; kém thuận tiện hơn user-defined bridge cho khám phá dịch vụ bằng tên |
| **Host** | Container dùng network namespace của host trong môi trường hỗ trợ; không dùng cơ chế publish port kiểu bridge | Ứng dụng yêu cầu mô hình mạng host và đã đánh giá đánh đổi cô lập |
| **None** | Không cấu hình kết nối mạng bên ngoài cho container | Chạy tác vụ cần hạn chế truy cập mạng |
| **Overlay** | Tạo kết nối giữa các host trong môi trường được điều phối/cấu hình phù hợp, chẳng hạn Docker Swarm | Dịch vụ phân tán qua nhiều node |

Thực hành tạo network và nối các container:

```bash
docker network create app-net
docker network ls
docker network inspect app-net
```

Khi chạy container với `--network app-net`, các container cùng user-defined bridge có thể giao tiếp bằng tên trong điều kiện mạng và chính sách cho phép. Ví dụ, một container ứng dụng có thể gọi `http://api:8080` nếu một container có tên hoặc network alias `api` đang phục vụ cổng 8080 trên mạng đó.

### 5.1 Container port và published port

Đây là hai góc nhìn khác nhau:

- **Cổng bên trong container** là nơi tiến trình ứng dụng lắng nghe.
- **Published port** ánh xạ từ địa chỉ/cổng ở **host chạy Engine** tới container, chẳng hạn `-p 127.0.0.1:8080:80`.

Một dịch vụ có thể được container khác trên cùng network gọi trực tiếp qua cổng nội bộ mà không cần publish ra host. Khi CLI điều khiển Engine từ xa, published port thuộc host của Engine, không đương nhiên thuộc `localhost` trên laptop chạy CLI.

Tạo network **không** có nghĩa các container được phép trao đổi không giới hạn: cần tính đến ứng dụng lắng nghe trên interface nào, firewall, cấu hình network driver và chính sách bảo mật.

## 6. Volume: dữ liệu nằm ngoài vòng đời lớp ghi container

**Docker volume** là đối tượng lưu trữ do Docker quản lý, dùng để giữ dữ liệu riêng biệt với lớp ghi của container. Volume đặc biệt phù hợp với dữ liệu cần tồn tại qua các lần tái tạo container, như file tải lên hoặc dữ liệu cần quản lý lâu dài. Đối với database, volume chỉ giải quyết nơi lưu dữ liệu; vẫn cần backup/restore và chiến lược đảm bảo tính nhất quán.

Một **named volume** được tạo rõ tên:

```bash
docker volume create app-data
docker volume ls
docker volume inspect app-data
```

Gắn volume vào container bằng `--mount`:

```bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c 'echo persisted > /data/example.txt'
```

Ví dụ nối dòng bằng dấu gạch chéo ngược (backslash) của shell Unix; trên PowerShell, có thể viết cùng lệnh trên **một dòng** (hoặc dùng ký tự nối dòng phù hợp PowerShell). Container dùng `--rm` được xóa sau khi thoát, nhưng named volume `app-data` vẫn tồn tại.

Đọc dữ liệu qua một container mới:

```bash
docker run --rm --mount type=volume,source=app-data,target=/data,readonly alpine:3.21 cat /data/example.txt
```

Kết quả dự kiến: `persisted`.

### 6.1 Volume, bind mount, tmpfs và lớp ghi container

| Cơ chế | Dữ liệu ở đâu? | Có còn sau khi xóa container? | Nhu cầu thường gặp |
| --- | --- | --- | --- |
| **Lớp ghi container** | Trong writable layer của container do storage driver quản lý | **Không** | Dữ liệu tạm gắn với đúng container đó |
| **Named volume** | Vị trí do Docker volume driver/Engine quản lý | **Thường có**, đến khi bị xóa rõ ràng hoặc quy trình khác quản lý vòng đời | Dữ liệu ứng dụng, tái tạo container |
| **Anonymous volume** | Do Docker tạo với tên/ID tự động | Có thể còn sau `docker rm`; với `docker run --rm`, anonymous volumes gắn theo container thường được tự dọn | Mount tách lớp ghi nhưng không chủ động quản lý tên |
| **Bind mount** | Đường dẫn thực trên **host chạy Engine** | Dữ liệu file trên host có thể còn | Phát triển, cấu hình, tích hợp thư mục host |
| **tmpfs mount** | Bộ nhớ của môi trường host hỗ trợ tính năng | Không giữ dữ liệu qua vòng đời mount/container | Dữ liệu tạm, tránh ghi xuống filesystem |

**Ba lưu ý dễ gây mất dữ liệu:**

1. `docker volume rm` xóa volume khi không còn được container sử dụng; nếu xóa thành công, dữ liệu trong volume đó bị xóa. Không xem volume là bản sao lưu.
2. Một mount tại đường dẫn của container sẽ che nội dung image ở đường dẫn đó khi mount đang hoạt động. Với **volume mới, rỗng**, Docker thường sao chép nội dung có sẵn ở thư mục đích trong image vào volume trong lần mount đầu tiên, trừ khi cấu hình ngăn hành vi này. Đừng nhầm hành vi khởi tạo đó với việc đồng bộ hai chiều về sau.
3. **Bind mount** phụ thuộc đường dẫn và quyền của **host chạy daemon**. Với daemon từ xa, đường dẫn của laptop không tự biến thành đường dẫn trên máy chủ đích.

### 6.2 Volume không thay thế backup

Việc container có thể được thay mới mà dữ liệu vẫn nằm trong volume hỗ trợ vận hành, nhưng không tự bảo vệ khỏi thao tác xóa nhầm, lỗi ứng dụng, ransomware hoặc hỏng đĩa. Với dữ liệu quan trọng cần kết hợp lịch backup, chính sách phân quyền, kiểm tra khả năng phục hồi và thiết kế storage phù hợp yêu cầu.

## 7. Build cache: tái sử dụng công việc dựng image

**Build cache** là dữ liệu giúp builder bỏ qua hoặc rút ngắn các bước build có kết quả vẫn hợp lệ. Với BuildKit, cache có thể gắn với nhiều loại thao tác và nguồn đầu vào, chứ không chỉ là danh sách layer của image cuối cùng.

Phân biệt ba khái niệm:

- **Image layer**: nội dung được tham chiếu bởi image đã tạo, dùng để dựng filesystem của container.
- **Build cache**: dữ liệu và metadata được builder giữ lại để tái sử dụng các bước build; có thể bao gồm kết quả trung gian không xuất hiện như image cuối cùng.
- **Cache mount của BuildKit**: vùng cache dành cho công cụ build, ví dụ thư mục cache tải package; được chia sẻ/tái sử dụng theo cấu hình BuildKit và nên xem là có thể bị xóa bất cứ lúc nào.

Một Dockerfile minh họa:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
WORKDIR /app

# Thay mã nguồn ứng dụng không nhất thiết làm vô hiệu bước cài dependency.
COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY . .
CMD ["python", "app.py"]
```

Đây là ví dụ về cấu trúc Dockerfile; để build được cần có `requirements.txt` và `app.py` phù hợp. Khi chỉ sửa `app.py`, bước `COPY requirements.txt` và cài thư viện **có thể** được tái sử dụng nếu đầu vào, môi trường và các khóa cache liên quan vẫn phù hợp. Việc một bước được cache không chứng minh nội dung của dependency vừa được kiểm tra cập nhật bảo mật.

### 7.1 Cache hit, cache miss và cache invalidation

BuildKit quyết định tái sử dụng cache dựa trên thao tác và các yếu tố đầu vào có liên quan. Một thay đổi ở Dockerfile, tệp được `COPY`, build argument hoặc trạng thái cache có thể khiến bước đó và các bước phụ thuộc cần chạy lại. Không nên hiểu đơn giản rằng Docker luôn kiểm tra thời gian sửa file theo cách của mọi hệ thống build truyền thống.

Ví dụ:

```text
COPY requirements.txt  ---> thay requirements.txt ---> có thể mất cache cài dependency
RUN pip install ...     ---> mất cache bước này  ---> xây lại các bước phụ thuộc
COPY . .                ---> chỉ sửa app.py      ---> thường chỉ ảnh hưởng các bước về sau
```

Sắp xếp Dockerfile theo thứ tự **phần ít thay đổi trước, phần hay thay đổi sau** có thể giảm thời gian build. Kết hợp `.dockerignore` để tránh đưa dữ liệu không cần thiết vào build context.

### 7.2 Cache thuộc builder nào?

Buildx có thể quản lý nhiều builder, chạy theo driver `docker`, `docker-container` hoặc các driver khác. Cache có thể nằm ở builder được chọn hoặc được xuất/nhập từ backend ngoài. Do đó:

- `docker image ls` không phải danh sách đầy đủ build cache.
- `docker system df` cho biết bức tranh sử dụng đĩa của Engine ở mức tổng quát, có thể gồm mục build cache.
- `docker buildx ls` cho biết các builder; `docker buildx du` (khi Buildx và builder hỗ trợ) xem mức dùng đĩa cache của builder đang chọn.
- `docker builder prune` hoặc `docker buildx prune` dọn cache theo phạm vi lệnh/builder; việc dọn cache có thể làm lần build sau chậm đi, và cần phân biệt với xóa image hoặc xóa dữ liệu volume.

Cache giúp tăng tốc và không phải nguồn dữ liệu bắt buộc để vận hành ứng dụng. Vì cache có thể bị thu gom, **không lưu khóa bí mật, trạng thái nghiệp vụ hoặc dữ liệu không thể tái tạo vào build cache**. Trong BuildKit, secrets phục vụ bước build nên được cấp qua cơ chế secret/SSH mount phù hợp thay vì đưa vào `ARG` hoặc `ENV` của Dockerfile.

## 8. Xem, quản lý và dọn dẹp đúng đối tượng

Các lệnh sau chủ yếu dùng để quan sát:

```bash
docker image ls
docker ps -a
docker network ls
docker volume ls
docker system df -v
docker buildx ls
```

Nếu cài Buildx và builder hỗ trợ, có thể xem cache bằng `docker buildx du`. Output và phạm vi dung lượng phụ thuộc môi trường, không phải mọi phần sử dụng đĩa của host đều được thể hiện như một Docker object.

| Hành động | Hệ quả quan trọng |
| --- | --- |
| `docker container rm <name>` | Xóa container đã dừng và lớp ghi của nó; không tự xóa named volume hoặc image được dùng |
| `docker image rm <image>` | Gỡ tham chiếu/image nếu đủ điều kiện; có thể chỉ gỡ tag nếu nội dung còn được tham chiếu |
| `docker network rm <network>` | Xóa network tự tạo nếu không còn endpoint/container sử dụng |
| `docker volume rm <volume>` | Xóa volume không còn được sử dụng và **dữ liệu trong volume** |
| `docker builder prune` | Dọn build cache không còn cần theo tiêu chí của builder/lệnh; build kế tiếp có thể tốn thời gian hơn |
| `docker system prune` | Dọn nhiều loại tài nguyên không dùng theo quy tắc của Docker; phải đọc kỹ danh sách và tùy chọn trước khi xác nhận |

Lưu ý `docker image rm` không nhất thiết xóa ngay các byte dữ liệu nếu những đối tượng khác còn tham chiếu đến nội dung đó. Tương tự, không nên đồng nhất `docker system df` với kết quả của một công cụ đo dung lượng toàn bộ filesystem host.

**Nguyên tắc dọn dẹp:** xác định đúng Engine/context → liệt kê đối tượng → xem quan hệ tham chiếu → chọn lệnh xóa **đúng loại đối tượng và đúng tên**. Tránh dùng lệnh prune phạm vi rộng chỉ để sửa một lỗi container đơn lẻ. Đặc biệt với volume, cần biết dữ liệu có còn được sử dụng hoặc cần sao lưu hay không.

## 9. Bài thực hành: lần theo cả năm loại đối tượng

Mục tiêu là quan sát một ứng dụng web dùng image, container, network và named volume; sau đó kiểm tra riêng build cache. Thí nghiệm sử dụng một số đối tượng đặt tên có tiền tố `arch010-` để giảm nhầm lẫn. Chạy trên Docker Engine thử nghiệm, có kết nối registry và cổng 8080 chưa bị chiếm dụng.

### Bước 1 — Kiểm tra Engine và tạo network, volume

```bash
docker context show
docker version
docker network create arch010-net
docker volume create arch010-data
```

Nếu hai đối tượng đã tồn tại, Docker có thể báo lỗi trùng tên; kiểm tra bằng `docker network ls` và `docker volume ls` trước khi chạy lại. Hai đối tượng này được quản lý ở Engine đích.

### Bước 2 — Ghi dữ liệu vào volume bằng container ngắn hạn

```bash
docker run --rm --mount type=volume,src=arch010-data,dst=/site alpine:3.21 sh -c 'echo Docker objects demo > /site/index.html'
```

Docker lấy image `alpine:3.21` nếu cần, tạo một container tạm, ghi `index.html` vào named volume rồi xóa container vì `--rm`. Nội dung volume vẫn còn.

### Bước 3 — Chạy Nginx và mount volume dạng chỉ đọc

```bash
docker run -d --name arch010-web --network arch010-net --mount type=volume,src=arch010-data,dst=/usr/share/nginx/html,readonly -p 127.0.0.1:8080:80 nginx:alpine
```

Lệnh tạo container `arch010-web` từ image Nginx, nối container vào network `arch010-net`, mount volume `arch010-data` vào document root dạng **readonly** và ánh xạ cổng host tới Nginx. Đường dẫn chứa dữ liệu được mount sẽ che nội dung có sẵn của image tại đó trong thời gian mount hoạt động.

### Bước 4 — Kiểm tra quan hệ bằng lệnh inspect

```bash
docker ps
docker image ls
docker network inspect arch010-net
docker volume inspect arch010-data
docker inspect arch010-web
docker system df
```

Trong `docker inspect arch010-web`, tìm các trường `Image`, `Mounts` và `NetworkSettings`. `Image` chỉ ra image mà container sử dụng; `Mounts` thể hiện volume và đường dẫn đích; `NetworkSettings` cho biết các endpoint mạng. `docker system df` giúp thấy các nhóm dữ liệu, bao gồm build cache nếu Engine có dữ liệu phù hợp.

Kiểm tra Nginx bằng tên container từ một container khác trên cùng network:

```bash
docker run --rm --network arch010-net alpine:3.21 wget -qO- http://arch010-web
```

Nếu thành công, phản hồi chứa `Docker objects demo`. Lệnh trên minh họa việc truy cập dịch vụ qua **tên container trên user-defined bridge** mà không cần publish cổng giữa hai container. Với Engine cục bộ có hỗ trợ port mapping phù hợp, cũng có thể truy cập `http://localhost:8080` từ host. Với Engine từ xa, `localhost` trên máy chạy CLI không mặc nhiên là host chạy container.

### Bước 5 — Xóa container, kiểm tra volume còn dữ liệu

```bash
docker rm -f arch010-web
docker run --rm --mount type=volume,src=arch010-data,dst=/site,readonly alpine:3.21 cat /site/index.html
```

Kết quả dự kiến vẫn là `Docker objects demo`. Container Nginx đã bị xóa, nhưng dữ liệu trong **named volume** vẫn có thể đọc qua container mới. Image có thể vẫn hiện trong `docker image ls`; network vẫn tồn tại cho tới khi được xóa riêng.

### Bước 6 — Phân biệt build cache và dọn tài nguyên thí nghiệm

```bash
docker buildx ls
docker buildx du
```

Hai lệnh trên cần Buildx; `docker buildx du` chỉ có ích khi builder hỗ trợ và có cache. Vì thí nghiệm chỉ **pull và run** image mà chưa chạy `docker build`, không bắt buộc xuất hiện cache mới tương ứng với các container vừa tạo. Để thấy build cache rõ hơn, hãy thử một Dockerfile tối giản trong thư mục riêng, build hai lần rồi so sánh kết quả trước khi thay một lệnh hoặc file đầu vào.

Nếu chỉ làm thí nghiệm này và đã xác nhận không cần dữ liệu nữa, có thể dọn hai đối tượng do thí nghiệm tạo ra:

```bash
docker network rm arch010-net
docker volume rm arch010-data
```

**Chú ý:** `docker volume rm arch010-data` xóa luôn tệp `index.html` trong volume. Không thực hiện nếu đã dùng volume này để chứa dữ liệu cần giữ lại. Các image đã pull không bị xóa bởi hai lệnh trên.

## 10. Tình huống vận hành và lỗi thường gặp

| Hiện tượng | Nhầm lẫn có thể xảy ra | Cách tìm nguyên nhân |
| --- | --- | --- |
| `docker ps` không thấy container sau khi chương trình thoát | Cho rằng container đã bị xóa | Dùng `docker ps -a`; kiểm tra `State`, `ExitCode`, `docker logs` và tùy chọn `--rm` |
| Chỉnh file trong container rồi tạo lại thì thay đổi biến mất | Nhầm writable layer với image hoặc volume | Kiểm tra `docker inspect ...` ở phần `Mounts`; xác định file nằm ở writable layer hay mount |
| Xóa container nhưng dung lượng volume không giảm | Tưởng vòng đời volume phụ thuộc container | Dùng `docker volume ls` và `docker system df -v`; đánh giá dữ liệu có cần giữ trước khi xóa volume |
| Container không gọi được API bằng tên dịch vụ | Nghĩ mọi container đều tự phân giải được tên nhau | Kiểm tra hai container có cùng user-defined network, alias, cổng nội bộ và ứng dụng có lắng nghe hay không |
| Mở `localhost:8080` trên laptop nhưng không thấy ứng dụng | CLI đang điều khiển Engine từ xa | Xem `docker context show`, network/port trên host của daemon và firewall/routing |
| Build lại quá lâu dù source ít đổi | Cache bị vô hiệu hoặc đã bị prune; Dockerfile sắp xếp đầu vào chưa tối ưu | Kiểm tra bước `COPY`, build argument, builder, `.dockerignore` và log build |
| Đĩa đầy nhưng xóa container không cải thiện đáng kể | Dữ liệu còn ở image, volume hoặc build cache | Xem `docker system df -v`, phân tích đối tượng lớn và chọn chính sách thu dọn theo loại |
| Image đã cập nhật trong registry nhưng container đang chạy vẫn dùng bản cũ | Nhầm tag với tiến trình/container đã tạo | Kiểm tra image digest, việc pull, chính sách triển khai và quá trình tạo lại container |

### Những câu hỏi nên đặt trước khi thao tác

1. CLI đang trỏ tới **Docker Engine nào**? Có đang nhầm môi trường dev, staging hoặc production?
2. Mình đang thao tác lên **image, container, network, volume hay cache**?
3. Đối tượng này đang được **đối tượng khác tham chiếu** hay không?
4. Dữ liệu cần giữ nằm ở **writable layer, volume, bind mount hay hệ thống bên ngoài**?
5. Lệnh được chạy sẽ làm thay đổi **trạng thái tiến trình, kết nối, dữ liệu, cache** hay nhiều thứ cùng lúc?

## 11. Ý nghĩa với tối ưu, bảo mật và triển khai

Sự phân biệt đối tượng không chỉ là chuyện đặt tên:

- **Tối ưu build:** đặt các bước ít thay đổi trước trong Dockerfile, dùng BuildKit cache có chủ đích và tránh cache bị vô hiệu do build context quá rộng. Cache có thể giảm thời gian CI nhưng cũng tiêu thụ dung lượng, cần chính sách thu gom.
- **Tái lập triển khai:** dùng image có nguồn tin cậy, quản lý tag/digest và phát hành image qua registry; đảm bảo builder xuất image đến nơi deployment thực sự sử dụng.
- **Lưu trữ bền vững:** dùng volume hoặc hệ thống lưu trữ ngoài cho dữ liệu cần giữ qua quá trình thay container; backup và khôi phục là trách nhiệm riêng.
- **Phân đoạn mạng:** lựa chọn đúng network, giới hạn published port và quyền truy cập giữa các dịch vụ. Không publish cổng chỉ vì các container cần gọi nhau trong cùng network.
- **Bảo mật runtime:** hạn chế quyền của container, mount chỉ đọc khi phù hợp, tránh mount Docker socket vào container tùy tiện vì có thể cấp quyền điều khiển Engine.
- **Bảo mật chuỗi cung ứng:** kiểm tra nguồn image, dependency, quá trình build và secret. Không chứa credentials trong image layer, build argument, lịch sử lệnh hay cache có thể chia sẻ; dùng cơ chế secret/SSH mount phù hợp của BuildKit.
- **Kiểm soát tài nguyên:** giới hạn CPU, bộ nhớ và dung lượng theo cơ chế được hỗ trợ; volume và build cache vẫn có thể chiếm đĩa dù ứng dụng không còn chạy.

## 12. Câu hỏi tự kiểm tra

1. **Một image tạo được mấy container?** Có thể tạo nhiều container từ cùng image; mỗi container có vòng đời, trạng thái và lớp ghi riêng.
2. **Dừng container có xóa file đã ghi vào lớp ghi của nó không?** Thông thường không; stop/start cùng container giữ lớp ghi. Xóa và tạo mới container sẽ không giữ lớp ghi cũ.
3. **Xóa container có xóa named volume không?** Không, trừ khi có thao tác quản lý vòng đời volume riêng. Named volume còn tồn tại cho đến khi bị xóa hoặc xử lý bởi cơ chế quản trị phù hợp.
4. **Vì sao hai container cùng network có thể gọi nhau mà không cần `-p`?** Vì chúng có kết nối trực tiếp theo network và có thể sử dụng tên/alias trong user-defined network; `-p` phục vụ việc publish cổng ra host.
5. **Build cache có phải nơi lưu trạng thái người dùng không?** Không. Đây là dữ liệu để tăng tốc build và có thể bị dọn. Dữ liệu nghiệp vụ cần cơ chế lưu trữ có vòng đời và backup phù hợp.
6. **Xóa build cache có làm image và container đang chạy biến mất không?** Việc prune cache bình thường nhằm thu gom dữ liệu build cache, không phải lệnh xóa container. Tuy nhiên nên đọc kỹ phạm vi lệnh và xem builder đang dùng trước khi thực hiện.
7. **`docker image ls` và `docker buildx du` trả lời cùng một câu hỏi không?** Không. Một lệnh xem image trong Engine, lệnh kia xem mức dùng cache theo builder hỗ trợ.

**Ghi nhớ:** **image** cung cấp nền để tạo container; **container** quản lý một lần chạy; **network** kết nối; **volume** giữ dữ liệu độc lập với lớp ghi của container; còn **build cache** hỗ trợ tạo image nhanh hơn. Khi có lỗi hoặc muốn giải phóng tài nguyên, hãy xác định đúng đối tượng và vòng đời của nó trước khi thay đổi hoặc xóa.
