# Phân biệt đường dẫn Dockerfile với phạm vi tệp được gửi vào build

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt **đường dẫn đến Dockerfile** và **build context** khi Docker Compose dựng image.
- Giải thích chính xác cách Compose diễn giải `build.context`, `build.dockerfile` và dạng ngắn `build: ./path`.
- Dự đoán tệp nào được phép dùng trong `COPY`/`ADD`, kể cả khi Dockerfile nằm ngoài thư mục build context.
- Dùng `.dockerignore` và file ignore riêng cho từng Dockerfile để giới hạn đầu vào của build, tránh gửi dữ liệu thừa hoặc nhạy cảm.
- Tự tạo hai cấu hình build thành công và một tình huống thất bại có chủ đích, sau đó chẩn đoán bằng `docker compose config`, `docker compose build` và log BuildKit.
- Áp dụng nguyên tắc tương tự trong project nhiều service, máy phát triển, CI và build từ repository Git.

Bài thuộc chương **Xây dựng image** của module **DEVOPS_DOCKER_COMPOSE**. Module dùng Docker Compose để khai báo và vận hành nhiều container với service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và lỗi vận hành. Muốn tái tạo được stack, người học phải biết **Docker đã lấy những tệp nào để tạo image**. Đây là bước nằm giữa source code và container chạy thực tế.

## 1. Hai khái niệm không thể thay thế cho nhau

Khi build image, Docker cần hai đầu vào có vai trò khác nhau:

1. **Dockerfile**: văn bản chứa chỉ dẫn tạo image như `FROM`, `RUN`, `COPY`, `WORKDIR`, `CMD`. Nó chỉ rõ **phải làm gì**.
2. **Build context**: tập tệp và thư mục mà builder được phép tham chiếu khi thực hiện các thao tác lấy nguồn từ filesystem như `COPY`, `ADD`. Nó xác định **có thể lấy dữ liệu từ đâu**.

Một sơ đồ đơn giản:

```text
Thư mục repository
|
+-- compose.yaml  ------> build.context: .
|                          |          |
+-- docker/                |          +--> Tập tệp builder có thể dùng từ context
|   +-- app.Dockerfile ----+----> build.dockerfile: docker/app.Dockerfile
|
+-- app/
    +-- message.txt ------> COPY app/message.txt /opt/demo/message.txt
```

Điều quan trọng: **Dockerfile có thể nằm trong thư mục con hoặc thậm chí ở ngoài build context**, nhưng đường dẫn tệp nguồn cho `COPY`/`ADD` vẫn được giải quyết từ **gốc build context**, không phải từ thư mục chứa Dockerfile.

| Câu hỏi | Thành phần trả lời | Ví dụ |
| --- | --- | --- |
| Đọc các lệnh `FROM`, `COPY`, `RUN` ở file nào? | `build.dockerfile` | `docker/app.Dockerfile` |
| Được tham chiếu những tệp nội bộ nào trong build? | `build.context` | `.`, tức thư mục project |
| Lệnh `COPY app/message.txt ...` tìm source ở đâu? | Gốc build context | `<context>/app/message.txt` |
| Những tệp nào bị loại khỏi context? | `.dockerignore` có hiệu lực | `**/node_modules`, `**/.env` |
| Thư mục nào là nơi `RUN` hoặc `COPY` ghi file trong image? | `WORKDIR` và đường dẫn đích trong Dockerfile | `/opt/demo` |

**Sai lầm cốt lõi:** suy luận “Dockerfile ở `docker/` nên `COPY ./app` sẽ tìm `docker/app`”. Điều này sai nếu `build.context` là gốc repository; `COPY` sẽ tìm `<repository>/app`.

## 2. Cú pháp `build` trong Docker Compose

Compose Build Specification hỗ trợ dạng rút gọn và dạng đầy đủ.

### 2.1. Dạng rút gọn: `build: ./app`

```yaml
services:
  api:
    build: ./app
    image: local/api:dev
```

Ở đây:

- `./app` là **build context**, tính tương đối từ thư mục chứa tệp Compose trong trường hợp một tệp bình thường.
- Vì không chọn Dockerfile khác, builder tìm tệp có tên mặc định `Dockerfile` ở **gốc context** `./app/Dockerfile`.
- `image: local/api:dev` là tên/tag gắn cho image được build; nó **không** quyết định phạm vi nguồn có thể `COPY`.

Nếu `./app/Dockerfile` không tồn tại, lệnh build sẽ thất bại dù trong repository có Dockerfile ở nơi khác.

### 2.2. Dạng chi tiết: chọn context và Dockerfile độc lập

```yaml
services:
  api:
    image: local/api:dev
    build:
      context: .
      dockerfile: docker/api.Dockerfile
```

Giả sử `compose.yaml` nằm ở gốc repository:

- `context: .` chỉ toàn bộ thư mục repository làm **gốc context**.
- `dockerfile: docker/api.Dockerfile` chọn file tại `<repository>/docker/api.Dockerfile`.
- Trong Dockerfile, `COPY app/src/ /opt/app/src/` đọc thư mục `<repository>/app/src`, **không** đọc `<repository>/docker/app/src`.

Một cách viết khác cũng hợp lệ:

```yaml
services:
  api:
    build:
      context: ./app
      dockerfile: ../docker/api.Dockerfile
```

Trong ví dụ này:

- Context đã thu hẹp về `<repository>/app`.
- `../docker/api.Dockerfile` được tìm **tương đối từ context** (`<repository>/app`), nên có thể trỏ tới Dockerfile ở `<repository>/docker`.
- `COPY src/ /opt/app/src/` lúc này đọc `<repository>/app/src`.
- `COPY app/src/ /opt/app/src/` lại thường sai vì nó tìm `<repository>/app/app/src`.

**Không có mâu thuẫn:** Dockerfile được cấp riêng làm định nghĩa build dù nó ở ngoài context. Điều đó **không mở quyền** cho `COPY` truy cập toàn bộ các thư mục xung quanh Dockerfile.

Nguồn: [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/).

### 2.3. Quy tắc đường dẫn tương đối

| Trường hoặc lệnh | Đường dẫn tương đối được tính từ đâu? |
| --- | --- |
| `build: ./app` | Thư mục chứa Compose file, hoặc thư mục cơ sở của project theo các tùy chọn ghép file. |
| `build.context: ./app` | Thư mục Compose/project tương ứng. |
| `build.dockerfile: ../docker/api.Dockerfile` | **Thư mục build context**, không phải mặc định từ thư mục chứa `compose.yaml`. |
| `COPY src/file.txt /app/file.txt` trong Dockerfile | **Gốc build context**, không phải thư mục chứa Dockerfile. |
| `RUN cd /app && ...` | Filesystem **bên trong bước build**, chịu ảnh hưởng `WORKDIR`/shell; không thay đổi cách tìm nguồn `COPY` ở host. |
| `docker build -f docker/api.Dockerfile .` | `-f` chọn Dockerfile; dấu `.` cuối lệnh chọn context. |

Nếu Compose dùng **nhiều file qua `-f`**, đường dẫn tương đối của mô hình ghép được giải quyết theo **tệp Compose đầu tiên** (trừ khi điều chỉnh project directory một cách chủ động). Việc đặt một override trong thư mục `deploy/` không khiến `build.context: ./app` tự chuyển sang `deploy/app`.

Ví dụ:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

Với base ở gốc repository, `build.context: ./app` trong override vẫn quy chiếu theo gốc repository trong mô hình được merge. Hãy dùng `docker compose ... config` để xác minh đường dẫn hiệu lực.

Tài liệu: [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/).

## 3. `COPY`/`ADD` nhìn thấy gì?

### 3.1. Nguồn trong Dockerfile được tính từ context

Giả sử:

```text
demo/
├── compose.yaml
├── docker/
│   └── Dockerfile
└── app/
    ├── main.py
    └── requirements.txt
```

Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
```

Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /opt/app
COPY app/requirements.txt ./requirements.txt
COPY app/main.py ./main.py
CMD ["python", "main.py"]
```

Vì context là `demo/`, `COPY app/main.py` tham chiếu `demo/app/main.py` dù Dockerfile nằm trong `demo/docker/`. `WORKDIR /opt/app` chỉ quyết định **đường dẫn đích** bên trong image cho các lệnh dùng đường dẫn đích tương đối.

### 3.2. Không thể dùng `COPY ../` để lấy tệp bên ngoài context

Xét:

```text
workspace/
├── shared/
│   └── settings.json
└── api/
    ├── Dockerfile
    └── main.py
```

Nếu context là `workspace/api` và Dockerfile viết:

```dockerfile
COPY ../shared/settings.json /opt/app/settings.json
```

thì việc viết `../` **không cấp quyền vượt khỏi context**. Với BuildKit hiện đại, các thành phần `../` đi ra khỏi gốc context có thể bị loại bỏ khi chuẩn hóa source path; nó sẽ cố tìm đường dẫn còn lại **bên trong context** và thường báo thiếu file. Builder cũ có thể báo `forbidden path outside the build context`. Cả hai trường hợp đều không có nghĩa builder được đọc `workspace/shared/settings.json`.

Cách sửa phụ thuộc kiến trúc dự án:

- **Mở rộng context** lên `workspace/` rồi dùng `COPY shared/settings.json ...`, đồng thời đặt `.dockerignore` phù hợp.
- Hoặc dùng **named additional build context** để cấp riêng `shared/` cho builder có hỗ trợ tính năng đó, không mở rộng toàn bộ context chính.
- Nếu dữ liệu là secret, **không** đưa secret vào image qua `COPY`; dùng cơ chế BuildKit build secrets/secret mount khi build cần thông tin nhạy cảm.

### 3.3. Đừng nhầm `COPY --from` với nguồn trong context chính

Trong multi-stage Dockerfile:

```dockerfile
FROM alpine:3.20 AS prepare
RUN mkdir -p /artifact && echo ready > /artifact/status.txt

FROM alpine:3.20
COPY --from=prepare /artifact/status.txt /status.txt
CMD ["cat", "/status.txt"]
```

`COPY --from=prepare` lấy từ **stage `prepare`** (filesystem của stage build), không phải từ thư mục host nằm trong context chính. Với named additional contexts, `COPY --from=<name>` có thể lấy từ context được cấp thêm; cả hai đều cần phân biệt với `COPY source ...` thông thường.

## 4. `.dockerignore`: giới hạn nội dung context

Nếu build context là gốc repository, thư mục có thể chứa source code, cache dependency, logs, tệp `.env` hoặc dữ liệu không được phép đưa vào image. **`.dockerignore`** là cơ chế loại các đường dẫn khớp mẫu khỏi **build context được gửi/được builder sử dụng**.

Một ví dụ nằm tại **gốc build context**:

```text
repo/
├── .dockerignore
├── compose.yaml
├── docker/
│   └── api.Dockerfile
├── app/
│   └── src/
├── .git/
└── tmp/
```

Nội dung `.dockerignore`:

```dockerignore
# Metadata repository, cache và tệp sinh ra
.git
**/node_modules
**/__pycache__
**/*.pyc
**/*.log
tmp/

# Không đưa nguồn secret vào build context
**/.env
**/.env.*
**/secrets/
```

Tác dụng:

- Giảm tập tệp gửi hoặc cho phép builder truy cập; đặc biệt hữu ích với remote builder và repository lớn.
- Tránh `COPY . .` vô tình đưa cache, tệp phát triển hoặc dữ liệu nhạy cảm vào layer image.
- Giúp cache và kết quả build ít bị ảnh hưởng bởi những file không cần thiết.

**Tuy nhiên, `.dockerignore` không biến một secret đã lộ thành an toàn.** Nếu đã từng thêm secret vào layer image hoặc log build, cần xử lý việc lộ secret riêng. Với thông tin nhạy cảm cần thiết lúc build, ưu tiên secret mount; với thông tin cần khi container chạy, dùng Compose `secrets` hoặc hệ thống quản lý bí mật phù hợp.

### 4.1. `.dockerignore` được tìm từ context, không phải Compose file

Nếu đổi từ:

```yaml
build:
  context: .
  dockerfile: docker/api.Dockerfile
```

sang:

```yaml
build:
  context: ./app
  dockerfile: ../docker/api.Dockerfile
```

thì file ignore mặc định được tìm tại **`app/.dockerignore`**, không còn mặc định dùng `repo/.dockerignore`. Đổi context có thể làm thay đổi cả phạm vi file có thể `COPY` **và** bộ quy tắc loại tệp. Vì vậy trước khi thu hẹp hoặc mở rộng context, hãy kiểm tra vị trí tệp ignore.

### 4.2. Ignore riêng cho Dockerfile

Docker hỗ trợ tệp ignore **cùng thư mục với Dockerfile**, đặt theo quy ước:

```text
repo/
├── .dockerignore
└── docker/
    ├── api.Dockerfile
    ├── api.Dockerfile.dockerignore
    ├── test.Dockerfile
    └── test.Dockerfile.dockerignore
```

Nếu build dùng `docker/api.Dockerfile` thì file ignore riêng là `docker/api.Dockerfile.dockerignore`. **Khi tồn tại cả tệp riêng cho Dockerfile và `.dockerignore` tại gốc context, tệp riêng có ưu tiên cao hơn.** Đừng mặc định hai tập quy tắc sẽ được cộng lại: hãy lặp các mẫu bảo vệ cần thiết trong file riêng.

Ví dụ `docker/api.Dockerfile.dockerignore`:

```dockerignore
.git
**/node_modules
**/.env
**/.env.*
**/secrets/
**/*.log
```

Điều này đặc biệt hữu ích khi cùng context repository nhưng build các Dockerfile dành cho phát triển, test và production, mỗi loại cần bộ file riêng.

### 4.3. `.dockerignore` không phải `.gitignore`

- `.gitignore` quyết định Git mặc định bỏ qua tệp nào khi theo dõi thay đổi; nó **không tự động** khiến Docker bỏ tệp ấy khỏi build context.
- `.dockerignore` quyết định đường dẫn nào bị loại khỏi tập đầu vào của Docker build; nó **không tự động** làm Git bỏ qua tệp.
- Cần thiết lập **cả hai** phù hợp với quy trình. Không commit secrets, và không để chúng lọt vào context build.

Các mẫu trong `.dockerignore` có thể dùng wildcard `*`, `**` và quy tắc loại trừ ngược bắt đầu bằng `!`. Thứ tự các quy tắc quan trọng: dòng cuối cùng khớp với một đường dẫn có thể quyết định đường dẫn đó được giữ hay bị loại. Ví dụ:

```dockerignore
**/*.md
!README.md
```

sẽ loại file Markdown theo mẫu, nhưng giữ lại `README.md` phù hợp với quy tắc ngoại lệ. Khi dùng các mẫu phức tạp, cần kiểm tra bằng build thật để chắc rằng tệp cần thiết không bị vô tình loại bỏ.

Nguồn: [Docker Docs — Build context, phần .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files).

## 5. Bài thực hành: Dockerfile ở chỗ khác nhưng `COPY` vẫn theo context

Bài lab này tạo một image cực nhỏ, chỉ đọc file văn bản. Bạn có thể thực hiện trong một thư mục riêng, không cần mạng hay database khi container chạy; lần build đầu có thể phải tải image Alpine từ registry.

### 5.1. Chuẩn bị cấu trúc thư mục

Tạo thư mục `compose-context-lab`:

```text
compose-context-lab/
├── compose.yaml
├── .dockerignore
├── app/
│   └── message.txt
└── docker/
    └── demo.Dockerfile
```

Tệp `app/message.txt`:

```text
Xin chao tu build context!
```

Tệp `docker/demo.Dockerfile`:

```dockerfile
FROM alpine:3.20
WORKDIR /opt/demo
COPY app/message.txt ./message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

Tệp `.dockerignore` ở **gốc repository**:

```dockerignore
.git
**/.env
**/.env.*
**/node_modules
**/*.log
```

Tệp `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: .
      dockerfile: docker/demo.Dockerfile
```

**Đọc cấu hình:**

- `build.context: .` = `compose-context-lab/`, nên file `app/message.txt` nằm trong context.
- `build.dockerfile: docker/demo.Dockerfile` chỉ vị trí Dockerfile.
- `COPY app/message.txt` tìm tại `compose-context-lab/app/message.txt` và thành công.
- `WORKDIR /opt/demo` là vị trí trong image; nó không làm Docker tìm `COPY` ở `docker/` hay `/opt/demo` trên máy host.

### 5.2. Kiểm tra trước khi build

Mở terminal trong thư mục `compose-context-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config
```

`config --quiet` chỉ kiểm tra cú pháp và khả năng Compose xử lý mô hình; **nó không kiểm tra mọi file mà lệnh `COPY` cần**, vì các chỉ dẫn Dockerfile chỉ được thực thi trong bước build. `config` có thể giúp xem đường dẫn build context sau khi Compose chuẩn hóa; tránh đưa kết quả chứa biến bí mật đã nội suy vào log công khai.

### 5.3. Build và chạy thành công

```bash
docker compose build demo
docker compose run --rm demo
```

Kỳ vọng container in:

```text
Xin chao tu build context!
```

`docker compose build demo` dùng cấu hình build của service `demo` và tạo image được tag `local/context-lab:dev`. `docker compose run --rm demo` tạo container thực hiện `CMD` rồi xóa container đó sau khi kết thúc; image đã build vẫn có thể tồn tại trên máy.

Tùy phiên bản Compose, muốn xem rõ các bước BuildKit có thể dùng:

```bash
docker compose --progress plain build demo
```

Bạn sẽ thấy quá trình đọc Dockerfile, áp dụng ignore, tải base image và thực hiện `COPY`. Log build ở các phiên bản BuildKit khác nhau có thể hiển thị lượng context theo cách tối ưu khác nhau; **không nên lấy riêng số byte trong log làm bằng chứng đầy đủ về tất cả file có quyền được `COPY`**.

### 5.4. Cố ý thu hẹp context để quan sát lỗi

Giữ nguyên nội dung `docker/demo.Dockerfile`, chỉ sửa `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: ./app
      dockerfile: ../docker/demo.Dockerfile
```

Bây giờ:

- Gốc context là `compose-context-lab/app/`.
- Dockerfile vẫn ở `compose-context-lab/docker/demo.Dockerfile` vì `../docker/demo.Dockerfile` được tìm **từ gốc context**.
- Nhưng `COPY app/message.txt ...` tìm **`app/app/message.txt`** theo context mới, nơi không có tệp.

Chạy:

```bash
docker compose config --quiet
docker compose build demo
```

Dự kiến `config --quiet` vẫn có thể thành công vì YAML hợp lệ, nhưng **`build` thất bại** ở bước `COPY`. Thông báo cụ thể tùy phiên bản Docker/BuildKit, có thể chứa `not found`, `failed to compute cache key` hoặc `failed to calculate checksum`.

**Bài học:** Dockerfile vẫn được đọc dù nằm ngoài context, nhưng chính tệp cần `COPY` lại không thuộc đường dẫn mà Dockerfile đang yêu cầu trong context hiện tại. Đây là lỗi **phạm vi nguồn**, không phải lỗi “không tìm thấy Dockerfile”.

### 5.5. Sửa lỗi mà vẫn giữ context hẹp

Thêm tệp Dockerfile mới: `docker/demo-from-app.Dockerfile`.

```dockerfile
FROM alpine:3.20
WORKDIR /opt/demo
COPY message.txt ./message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

Cập nhật `compose.yaml`:

```yaml
name: context-lab

services:
  demo:
    image: local/context-lab:dev
    build:
      context: ./app
      dockerfile: ../docker/demo-from-app.Dockerfile
```

Chạy:

```bash
docker compose build demo
docker compose run --rm demo
```

Lần này `COPY message.txt` tìm **`compose-context-lab/app/message.txt`** và thành công vì đó là file **ở gốc của context `./app`**.

Sau khi thu hẹp context, nếu bạn cần loại thêm file nhạy cảm hoặc cache trong `app/`, tạo `app/.dockerignore` với quy tắc phù hợp; file `.dockerignore` ở gốc `compose-context-lab` không còn là ignore mặc định cho context này.

### 5.6. Bài kiểm tra thêm: tệp có trong thư mục nhưng bị ignore

Quay về cấu hình ban đầu (`context: .`, `dockerfile: docker/demo.Dockerfile`). Thêm file `app/debug.log` và viết quy tắc `**/*.log` trong `.dockerignore`.

Nếu tạm thêm dòng:

```dockerfile
COPY app/debug.log /opt/demo/debug.log
```

vào `docker/demo.Dockerfile`, build có thể thất bại ở `COPY` mặc dù `app/debug.log` **tồn tại trên ổ đĩa**. Nguyên nhân là `.dockerignore` đã loại nó khỏi context.

Khôi phục Dockerfile sau thử nghiệm. Kết luận: **một file được phép dùng trong `COPY` chỉ khi nằm trong phạm vi context và không bị loại bởi quy tắc ignore có hiệu lực**.

### 5.7. Dọn tài nguyên thử nghiệm

```bash
docker compose down
```

Lệnh này dọn container/network thuộc project đang sử dụng nhưng thường **không xóa image đã build**. `docker compose run --rm` đã tự xóa container chạy một lần. Bài lab không khai báo named volume, nên không có dữ liệu bền vững cần dọn bằng `down -v`. Nếu muốn xóa image thử nghiệm, xác minh nó không được project khác dùng trước khi chủ động xóa.

## 6. Dùng lệnh Docker build trực tiếp để đối chiếu

Compose vẫn sử dụng các khái niệm build của Docker. Trong thư mục `compose-context-lab` **trước khi thu hẹp context**, lệnh tương đương về hai đầu vào chính là:

```bash
docker build -f docker/demo.Dockerfile -t local/context-lab:dev .
```

Phân tích:

- `-f docker/demo.Dockerfile` chỉ đường dẫn Dockerfile.
- `-t local/context-lab:dev` đặt tag image, không thay đổi context.
- Dấu `.` **ở cuối** là vị trí build context.

Một ví dụ khác:

```bash
docker build \
  -f docker/demo-from-app.Dockerfile \
  -t local/context-lab:app \
  ./app
```

Context bây giờ là `./app`, nên Dockerfile mới dùng `COPY message.txt ...`.

**Lưu ý đường dẫn `-f` khác với Compose `build.dockerfile`:** khi chạy `docker build -f ... ./app`, đường dẫn `-f` là đường dẫn file được chỉ định theo cách diễn giải của Docker CLI từ working directory; còn `build.dockerfile` của Compose được giải quyết **tương đối từ build context** theo Compose Build Specification. Đừng sao chép giá trị `../docker/...` từ YAML sang cờ `-f` rồi giả định chúng được giải quyết giống nhau.

Đường dẫn `./app` trong ví dụ là một **filesystem build context**. Docker cũng có thể nhận Git URL, archive hoặc dữ liệu từ stdin làm context; mỗi loại có phạm vi file truy cập khác nhau. Đừng suy rằng một Dockerfile được truyền qua stdin đồng nghĩa luôn có đầy đủ file local.

## 7. Nâng cao: chia sẻ mã nguồn mà không mở rộng toàn bộ context

Ở dự án nhiều service, đôi khi backend và frontend dùng chung một thư mục `shared/`:

```text
repo/
├── compose.yaml
├── api/
│   └── Dockerfile
├── web/
│   └── Dockerfile
└── shared/
    └── build-info.txt
```

Có hai hướng phổ biến:

**Hướng 1: chọn gốc repository làm context.**

```yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile

  web:
    build:
      context: .
      dockerfile: web/Dockerfile
```

Trong mỗi Dockerfile, `COPY shared/build-info.txt ...` có thể truy cập nguồn chung. Nhược điểm là context rộng hơn; cần `.dockerignore` phù hợp và không để tài nguyên nhạy cảm không cần thiết trong tập đầu vào.

**Hướng 2: dùng `additional_contexts` với builder hỗ trợ.**

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      additional_contexts:
        common: ./shared
```

Dockerfile `api/Dockerfile` có thể dùng:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
COPY --from=common /build-info.txt /etc/app/build-info.txt
CMD ["cat", "/etc/app/build-info.txt"]
```

`common` là **named build context**, khác với thư mục `./api`. `COPY --from=common` đọc từ context được chỉ định, không phải `../shared` trong context chính. Docker Compose hỗ trợ khai báo `additional_contexts`, nhưng việc xử lý cụ thể còn phụ thuộc phiên bản builder/BuildKit; hãy xác minh `docker compose build` trên môi trường thực tế. Nếu builder không hỗ trợ, Compose có thể cảnh báo các context bổ sung không được dùng.

Không dùng `additional_contexts` làm cách đưa mật khẩu, token hay khóa riêng vào image. Với nhu cầu build truy cập private registry hoặc tải dependency bằng credential, hãy tìm hiểu [Build secrets](https://docs.docker.com/build/building/secrets/) và chính sách bảo mật của CI.

Nguồn: [Compose Build Specification — additional_contexts](https://docs.docker.com/reference/compose-file/build/#additional_contexts).

## 8. Các yếu tố về bảo mật, hiệu năng và khả năng tái tạo

### 8.1. Context càng lớn càng khó kiểm soát

Một repository có thể chứa `.git`, dependency cache, test fixtures, build output, báo cáo, tệp `.env` và dữ liệu không cần cho image. Chọn `context: .` đơn giản nhưng có thể làm tăng số tệp builder được phép truy cập, gây chậm và tăng rủi ro vô tình đưa file nhạy cảm vào image qua `COPY . .`.

Làm tốt hơn bằng cách:

1. Chọn **context nhỏ nhất** nhưng vẫn chứa mọi file cần cho build.
2. Tách Dockerfile tùy mục đích nếu có nhiều loại image.
3. Khai báo `.dockerignore` hoặc Dockerfile-specific ignore rõ ràng.
4. Chỉ `COPY` những đường dẫn cần thiết, thay vì luôn `COPY . .`.
5. Kiểm tra image và log build trước khi phát hành.

BuildKit có thể tối ưu việc truyền và cache dữ liệu; lượng byte hiển thị trong log không luôn phản ánh một bản sao đầy đủ của mọi file host, nhưng **ranh giới truy cập** vẫn do context và ignore có hiệu lực quyết định.

### 8.2. Không đặt secret vào image qua `COPY`

Ví dụ không nên làm:

```dockerfile
FROM alpine:3.20
COPY .env /app/.env
```

Nếu `.env` chứa credential, giá trị có nguy cơ tồn tại trong layer image, registry hoặc các bản cache. Việc xóa file ở layer Dockerfile sau đó không đảm bảo bí mật biến mất khỏi lịch sử image.

Phân biệt:

- **Build time**: nếu cần secret để tải dependency/private registry, dùng cơ chế build secret được hỗ trợ, không hardcode qua `ARG`/`ENV`.
- **Runtime**: service dùng mật khẩu database hoặc API token thì cân nhắc `secrets` của Compose hoặc secret store của môi trường triển khai.
- **Source repository**: không commit secret thật; `.gitignore` và `.dockerignore` là hai lớp kiểm soát đầu vào khác nhau, không thay thế quản lý secret.

### 8.3. Context và cache

Khi `COPY` một tập file lớn, thay đổi của một file bất kỳ trong tập đó có thể làm vô hiệu cache của bước `COPY` và các bước phụ thuộc. Ví dụ tốt với Python/Node thường tách việc copy manifest dependency và cài dependencies trước khi copy phần source còn lại.

```dockerfile
# Ví dụ minh họa nguyên tắc; cần có requirements.txt trong context
FROM python:3.13-slim
WORKDIR /opt/app
COPY app/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
```

Với `context: .`, mọi source trong `COPY` ở trên tính từ gốc repository. Nếu `context: ./app`, hai dòng `COPY` cần đổi tương ứng. Việc tách các bước build giúp cache ổn định hơn khi chỉ sửa code mà không đổi dependency.

### 8.4. CI và tệp Compose override

Với:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml build api
```

hãy xác minh **thư mục làm việc**, **file Compose đầu tiên**, `build.context` cuối cùng sau merge và `dockerfile` hiệu lực. Nếu chạy trong runner khác OS/kiến trúc, cần thêm bước kiểm tra image platform và công cụ builder. Cùng một Dockerfile nhưng khác context hoặc ignore có thể cho kết quả build khác nhau.

Một kiểm tra tĩnh thường dùng:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config --quiet
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

`config` giúp xem cấu hình đã hợp nhất, nhưng **chỉ build thực tế** mới phát hiện nguồn `COPY` không tồn tại, bị ignore, sai tên phân biệt chữ hoa/thường hoặc lỗi trong chỉ dẫn Dockerfile.

## 9. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra, khắc phục |
| --- | --- | --- |
| `failed to read dockerfile` / `no such file or directory` | `build.dockerfile` trỏ sai file hoặc tính sai điểm gốc. | Tính đường dẫn Dockerfile **từ context**, kiểm tra file tồn tại và đúng chữ hoa/thường. |
| `failed to compute cache key` hoặc `failed to calculate checksum` cho file `COPY` | File nguồn không nằm trong context, không tồn tại hoặc bị `.dockerignore` loại. | Xác định context thật, tìm source theo context root, kiểm tra ignore có hiệu lực. |
| `COPY ../shared/...` thất bại | Nguồn nằm ngoài context; `../` không cấp quyền vượt ranh giới. | Mở rộng context hợp lý hoặc dùng `additional_contexts` được builder hỗ trợ. |
| `COPY src/ ...` chỉ hoạt động trên máy người viết | Working directory/Compose base/đường dẫn context khác giữa các môi trường, hoặc case-sensitive khác. | Ghi rõ `-f` và project directory; kiểm tra tên file đúng chính tả, chạy build trên CI. |
| `docker compose config` thành công nhưng `build` lỗi | Cấu hình Compose hợp lệ nhưng Dockerfile/source path hoặc quyền file build sai. | Xem log BuildKit tại bước Dockerfile cụ thể; `config` không thay thế build. |
| Đổi Dockerfile sang thư mục `docker/` làm `COPY` hỏng | Người viết nhầm `COPY` tương đối theo vị trí Dockerfile. | Giữ nguyên `COPY` nếu context không đổi; nếu context đổi thì sửa source path. |
| `.dockerignore` dường như không được áp dụng | File ignore đặt tại thư mục Compose/Dockerfile thay vì context root; hoặc có file Dockerfile-specific có ưu tiên. | Xác định context, kiểm tra `<context>/.dockerignore` và `<Dockerfile>.dockerignore`. |
| Dockerfile đọc thiếu file dù file tồn tại ở host | File bị ignore; khác chữ hoa/thường; hoặc source thật nằm ngoài context. | Kiểm tra cả ba điều kiện trước khi sửa Dockerfile. |
| Build chậm khi dùng `context: .` | Context chứa nhiều dependency cache, log, build output hoặc file không cần. | Thu hẹp context và thêm ignore; điều chỉnh chiến lược `COPY`/cache. |
| Secret xuất hiện trong image hoặc log | Dùng `COPY`, `ARG` hoặc `ENV` để đưa secret vào build không an toàn. | Gỡ bí mật khỏi quy trình build, xoay vòng credential nếu đã lộ, dùng build secrets. |
| `docker compose build` không phản ánh thay đổi mới | Chỉnh file ngoài context hoặc file bị ignore; cache/build target không như dự kiến. | Xác minh context, Dockerfile, ignore và file nguồn; thử kiểm tra cache có kiểm soát khi cần. |

## 10. Bài tập tự đánh giá

### Câu 1 — Tìm đúng file được `COPY`

Repository:

```text
workspace/
├── compose.yaml
├── deploy/
│   └── Dockerfile
└── backend/
    ├── requirements.txt
    └── app.py
```

Compose:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: deploy/Dockerfile
```

Dockerfile có `COPY backend/app.py /opt/app/app.py`.

**Câu hỏi:** Dockerfile được đọc ở đâu? `app.py` được lấy ở đâu?

**Đáp án:** Dockerfile ở `workspace/deploy/Dockerfile`. `COPY` lấy `workspace/backend/app.py` vì `context: .` đặt gốc context tại `workspace/`.

### Câu 2 — Đổi context và sửa `COPY`

Giữ repository trên, đổi:

```yaml
build:
  context: ./backend
  dockerfile: ../deploy/Dockerfile
```

**Câu hỏi:** Dockerfile có còn đọc được không? Dòng `COPY backend/app.py ...` còn đúng không?

**Đáp án:** Dockerfile vẫn đọc được vì `../deploy/Dockerfile` được tính từ `workspace/backend`. Nhưng source `backend/app.py` trong `COPY` không còn đúng: context mới đã là `backend` nên cần `COPY app.py /opt/app/app.py`.

### Câu 3 — File bị ignore

Context chứa `backend/app.py` và `backend/debug.log`; `.dockerignore` có `**/*.log`. Dockerfile viết `COPY backend/debug.log /opt/log/debug.log`.

**Câu hỏi:** Vì sao build lỗi dù file nằm trên host?

**Đáp án:** File đã bị loại khỏi build context bởi `.dockerignore`. Muốn đưa vào image phải thay đổi chính sách ignore một cách có chủ đích hoặc thiết kế build không cần file đó; không giải quyết bằng cách chuyển Dockerfile sang thư mục khác.

### Câu 4 — Hai Dockerfile chia sẻ cùng context

Cùng `context: .`, dùng `docker/api.Dockerfile` và `docker/test.Dockerfile`. Chỉ Dockerfile test được phép nhìn một số fixture.

**Câu hỏi:** Làm cách nào có quy tắc ignore khác nhau?

**Đáp án:** Có thể tạo `docker/api.Dockerfile.dockerignore` và `docker/test.Dockerfile.dockerignore`. Mỗi file có ưu tiên so với `.dockerignore` gốc khi Dockerfile tương ứng được chọn; nhớ đưa những quy tắc bảo vệ chung vào cả hai file cần thiết.

### Câu 5 — Thiết kế một stack có thể tái tạo

Bạn có `services.api.build.context: ./api`, `services.worker.build.context: ./worker`, cùng cần một tệp tại `shared/build-info.txt`. CI không nên build với toàn bộ dữ liệu ngoài `api`/`worker`.

**Yêu cầu:** Đề xuất hai cách tổ chức, nêu ưu/nhược điểm và các bước xác minh.

**Gợi ý:** (1) Dùng context ở gốc repository với Dockerfile riêng và ignore cẩn thận; (2) dùng context hẹp và named `additional_contexts` nếu builder hỗ trợ. Cả hai cần kiểm tra `docker compose config --quiet`, build thực tế và không đưa secret vào image.

### Checklist hoàn thành

- Tôi không nhầm **đường dẫn Dockerfile** với **phạm vi build context**.
- Tôi biết `build.dockerfile` được tính từ context, còn nguồn `COPY`/`ADD` được tính từ gốc context.
- Tôi chứng minh được một Dockerfile ở ngoài context vẫn được đọc, nhưng không thể tùy ý `COPY` file ngoài context.
- Tôi biết phải đặt `.dockerignore` ở context root, kiểm tra Dockerfile-specific ignore và sự khác nhau với `.gitignore`.
- Tôi phân biệt thành công của `docker compose config` với thành công của `docker compose build`.
- Tôi có thể chọn context đủ hẹp, giúp giảm dữ liệu thừa, bảo vệ tệp nhạy cảm và giữ build nhất quán giữa dev/CI.

## Tài liệu tham khảo

- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/) — `build.context`, `build.dockerfile`, `additional_contexts` và các thuộc tính build.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/) — phạm vi context, local/remote context, `.dockerignore` và Dockerfile-specific ignore.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `COPY`, `ADD`, `WORKDIR`, `COPY --from` và cơ chế tìm nguồn.
- [docker image build](https://docs.docker.com/reference/cli/docker/image/build/) — lệnh `docker build`, chọn Dockerfile bằng `-f` và build context.
- [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — xử lý đường dẫn tương đối khi Compose dùng nhiều `-f`.
- [docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) và [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra build và cấu hình.
- [Build secrets](https://docs.docker.com/build/building/secrets/) — cấp thông tin bí mật cho BuildKit mà không đóng gói bí mật vào layer image.
