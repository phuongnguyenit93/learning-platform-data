# Vai trò của Dockerfile và thư mục ngữ cảnh bản dựng

Muốn triển khai cùng một ứng dụng từ laptop lên máy kiểm thử hoặc máy chủ, nhóm phát triển cần mô tả **image được tạo như thế nào** và **những tệp nào được phép tham gia quá trình build**. Docker giải quyết hai phần việc này bằng **Dockerfile** và **build context (ngữ cảnh bản dựng)**. Dockerfile mô tả các bước tạo image; build context cung cấp tập dữ liệu đầu vào để những bước như `COPY` hoặc `ADD` có thể đọc. Nhầm lẫn hai khái niệm này là nguyên nhân phổ biến của lỗi “không tìm thấy file”, build chậm, cache bị phá vỡ và vô tình đưa dữ liệu nhạy cảm vào image.

Bài học thuộc chương **Dockerfile** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nắm chắc mối quan hệ giữa Dockerfile, context và Docker Engine/BuildKit là nền tảng để đóng gói image, chạy container, triển khai bằng Compose, tối ưu bản dựng và quản lý bảo mật chuỗi cung ứng. Các ví dụ sử dụng Docker CLI và môi trường Linux containers; trên Windows, cách nhập lệnh shell có thể khác nhưng nguyên tắc build context vẫn tương tự.

## 1. Dockerfile là gì và giải quyết vấn đề nào?

**Dockerfile** là một tệp văn bản chứa những chỉ thị để công cụ build tạo **container image**. Thay vì cấu hình thủ công một máy rồi ghi nhớ các thao tác, nhóm phát triển mô tả đầu vào, bước xây dựng và cấu hình chạy mặc định dưới dạng có thể lưu phiên bản cùng mã nguồn.

Ví dụ một Dockerfile rất nhỏ:

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Ý nghĩa:

- `FROM` chọn image nền làm điểm bắt đầu.
- `WORKDIR` thiết lập thư mục làm việc cho các bước tiếp theo và mặc định khi container chạy.
- `COPY` đưa `message.txt` **từ build context** vào filesystem của image.
- `CMD` đặt lệnh mặc định khi tạo/chạy container từ image.

Dockerfile này không tự tạo image chỉ vì nó tồn tại. Cần yêu cầu builder thực thi:

```bash
docker build -t message-demo:1.0 .
```

Sau đó mới dùng image để tạo container:

```bash
docker run --rm message-demo:1.0
```

Kết quả mong đợi là nội dung của `message.txt`, với điều kiện file đó tồn tại trong build context và không bị loại trừ.

### Dockerfile không phải những thứ sau

| Thành phần | Vai trò | Không nên nhầm với Dockerfile vì |
| --- | --- | --- |
| **Dockerfile** | Công thức build image | Không phải bản thân image hoặc chương trình đang chạy |
| **Build context** | Tập file/nguồn dữ liệu mà builder có thể truy cập để build | Không phải danh sách chỉ thị tạo image |
| **Image** | Artifact được build, có các layer và metadata | Không tự thay đổi khi bạn sửa Dockerfile |
| **Container** | Instance được tạo và chạy từ image | Không tự đọc lại Dockerfile khi `restart` |
| **Compose file** | Mô tả nhiều service, build/run options, mạng và volume | Có thể tham chiếu Dockerfile nhưng không thay chức năng tạo image của Dockerfile |
| **Docker Engine** | Hệ thống quản lý image/container, cung cấp API | Có thể dùng BuildKit để build; việc chạy image là giai đoạn khác |

Một Dockerfile tốt tạo image có thể được quản lý, kiểm thử và tái lập trong điều kiện đầu vào được kiểm soát. **Chỉ có Dockerfile không bảo đảm build tái lập tuyệt đối**: base tag có thể thay đổi, dependency được tải từ mạng có thể đổi, timestamp hoặc script build có thể không xác định. Độ tái lập còn phụ thuộc cách khóa phiên bản, dependency, platform, builder và quy trình phát hành.

## 2. Dockerfile mô tả hai nhóm tác động khác nhau

Khi đọc Dockerfile, nên phân biệt các chỉ thị tác động lên **filesystem image** với chỉ thị chủ yếu tác động lên **metadata cấu hình**.

| Chỉ thị | Ý nghĩa chính | Khi nào phát huy tác dụng? |
| --- | --- | --- |
| `FROM` | Chọn image nền hoặc stage nền | Khi build |
| `RUN` | Chạy lệnh trong môi trường build và lưu các thay đổi filesystem phù hợp | Khi build |
| `COPY` | Sao chép file từ context, stage hoặc nguồn được builder hỗ trợ vào image | Khi build |
| `ADD` | Thêm nguồn được hỗ trợ; có các khả năng như xử lý tar cục bộ/URL tùy cú pháp | Khi build |
| `WORKDIR` | Đặt thư mục làm việc; có thể tạo thư mục khi chưa có | Khi build và ảnh hưởng mặc định chạy |
| `ENV` | Đặt biến môi trường mặc định trong image | Khi build và khi container chạy, trừ khi ghi đè |
| `ARG` | Khai báo biến dùng trong build | Chủ yếu khi build |
| `CMD` | Lệnh/tham số mặc định cho container | Khi chạy container |
| `ENTRYPOINT` | Lệnh khởi đầu mặc định của container | Khi chạy container |
| `EXPOSE` | Ghi metadata về cổng mà ứng dụng dự kiến sử dụng | Metadata image; **không tự mở port trên host** |
| `USER` | Đặt người dùng mặc định cho bước phù hợp và container | Trong các bước liên quan và khi chạy |
| `LABEL` | Gắn metadata mô tả image | Khi build |
| `HEALTHCHECK` | Khai báo cách kiểm tra sức khỏe container | Khi container chạy và Engine thực hiện healthcheck |

Nhiều chỉ thị trong bảng là kiến thức sẽ được đào sâu ở các bài Dockerfile tiếp theo. Trong bài này, điểm then chốt là **`RUN` chạy trong môi trường build**, còn **`CMD` và `ENTRYPOINT` xác định lệnh chạy mặc định ở giai đoạn container runtime**. Ví dụ:

```dockerfile
FROM alpine:3.21

# Thực thi khi build, kết quả được lưu trong image:
RUN printf 'built\n' > /app-info.txt

# Không chạy khi build; chỉ là cấu hình mặc định của container:
CMD ["cat", "/app-info.txt"]
```

Không nên dùng `RUN service ... start` với kỳ vọng service đó sẽ tiếp tục chạy khi container được tạo từ image. Tiến trình phát sinh trong một bước build không phải tiến trình dịch vụ sống lâu dài của container.

## 3. Build context: thư mục ngữ cảnh bản dựng là gì?

**Build context** là tập dữ liệu đầu vào mà client/builder cung cấp cho quá trình build. Khi dùng đường dẫn thư mục cục bộ, context là **cây file bắt đầu từ thư mục được chỉ định**, sau khi áp dụng quy tắc loại trừ liên quan.

Cú pháp thông dụng:

```bash
docker build [OPTIONS] PATH | URL | -
```

Trong câu lệnh:

```bash
docker build -t app:dev .
```

dấu chấm cuối cùng (`.`) là **đường dẫn context**, nghĩa là thư mục làm việc hiện tại. Nó không phải tên Dockerfile, cũng không phải dấu kết thúc câu lệnh.

Giả sử cấu trúc dự án:

```text
my-app/
├── Dockerfile
├── .dockerignore
├── src/
│   └── app.py
├── requirements.txt
├── docs/
│   └── architecture.md
└── .env.local
```

Nếu chạy từ `my-app/`:

```bash
docker build -t my-app:dev .
```

thì **gốc context** là `my-app/`. `COPY src/app.py /app/app.py` đọc `my-app/src/app.py`. Những file thuộc dự án có được gửi hoặc được builder yêu cầu hay không còn phụ thuộc `.dockerignore` và cách BuildKit truyền dữ liệu.

```mermaid
flowchart LR
    DIR["Thư mục context: my-app/"] --> IG["Áp dụng .dockerignore"]
    IG --> DATA["Tệp đầu vào hợp lệ"]
    DF["Dockerfile: các chỉ thị build"] --> BK["BuildKit / builder"]
    DATA --> BK
    BK --> IMG["Image: layers + metadata"]
    IMG --> RUN["docker run: container"]
```

**Dockerfile là kế hoạch; context là nguyên liệu.** Một Dockerfile có thể giống nhau nhưng dùng hai context khác nhau sẽ thấy những file khác nhau. Ngược lại, một context có thể được build bằng các Dockerfile khác nhau, tạo các image khác nhau.

### Context không đồng nhất với toàn bộ ổ đĩa của host

Các lệnh `COPY` thông thường không thể tự ý lấy file nằm ngoài gốc context cục bộ. Ví dụ:

```text
workspace/
├── shared/
│   └── secret.txt
└── app/
    ├── Dockerfile
    └── src/
```

Nếu context là `workspace/app`, Dockerfile không thể coi `../shared/secret.txt` là một nguồn cục bộ hợp lệ để lấy ra ngoài context. Cách builder báo lỗi hoặc chuẩn hóa đường dẫn có thể khác nhau, nhưng **không được dựa vào `../` để thoát khỏi ranh giới context**.

Nếu thật sự cần một file ở thư mục cha, hãy chủ động chọn gốc context phù hợp (và bảo vệ bằng `.dockerignore`) hoặc dùng **named build context** của BuildKit. Không mở rộng context lên toàn bộ home directory chỉ để sửa nhanh lỗi `COPY`.

## 4. Dockerfile được tìm ở đâu? Phân biệt `-f` với context

Theo quy ước, Docker tìm file tên `Dockerfile` ở **gốc context cục bộ** khi chạy lệnh thông thường:

```bash
docker build -t demo:1.0 .
```

Có thể chỉ định một Dockerfile khác bằng `--file`/`-f`:

```bash
docker build -f docker/Dockerfile -t demo:1.0 .
```

Trong ví dụ:

- `docker/Dockerfile` là **đường dẫn tới tệp chứa chỉ thị build**.
- `.` là **đường dẫn gốc context**.
- Các nguồn cục bộ của `COPY` được diễn giải **từ context**, không phải tự động từ thư mục chứa Dockerfile.

Ví dụ:

```text
repo/
├── docker/
│   ├── Dockerfile
│   └── Dockerfile.dockerignore
├── src/
│   └── server.py
└── .dockerignore
```

Nội dung `repo/docker/Dockerfile`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY src/server.py ./server.py
CMD ["python", "server.py"]
```

Chạy từ `repo/`:

```bash
docker build -f docker/Dockerfile -t repo-app:dev .
```

`COPY src/server.py ./server.py` đọc `repo/src/server.py` vì context là `repo/`. Nếu thay câu lệnh thành:

```bash
docker build -f docker/Dockerfile -t repo-app:dev docker/
```

thì context thành `repo/docker/`; lúc này `src/server.py` bên ngoài context sẽ không sẵn có để `COPY` và build có thể thất bại.

**Quy tắc thực hành:** luôn đọc `docker build` theo hai vị trí độc lập: **Dockerfile nào được dùng?** và **gốc context nào được cấp?**

### Build context trong Compose

Compose cũng cho phép xác định `build.context` và `build.dockerfile`:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile
    image: repo-app:dev
```

Trong Compose, đường dẫn context tương đối được giải quyết theo cấu hình Compose/project tương ứng, còn đường dẫn Dockerfile tương đối trong khối `build` được hiểu **từ build context**. Vì vậy phải xem cấu hình được Compose xử lý:

```bash
docker compose config
docker compose build api
```

Không nhầm `build.context` với `volumes` khi container chạy: context cung cấp **đầu vào lúc build**, còn mount cung cấp **filesystem được gắn lúc runtime**. Nếu chỉ sửa file trên host, image đã build không tự thay đổi cho đến khi build lại và triển khai container mới nếu cần.

## 5. `.dockerignore`: kiểm soát file nào được đưa vào context

Một context có thể chứa `.git`, file cache, thư mục dependencies, log, test data hoặc secret ở máy người phát triển. Không phải tất cả đều nên tham gia build. Tệp **`.dockerignore`** đặt tại **gốc context** giúp loại trừ những đường dẫn không cần thiết.

Ví dụ `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
secrets
dist
```

Tác dụng:

- Giảm tập file đầu vào phải xem xét/truyền cho builder.
- Tránh các file thay đổi liên tục làm invalid cache khi Dockerfile dùng `COPY . .`.
- Hạn chế vô tình đưa local credential, log và artifact không liên quan vào image.
- Làm nội dung bản dựng nhất quán hơn giữa máy cá nhân và CI.

**Đừng coi `.dockerignore` là cơ chế quản lý secret đầy đủ.** Người có quyền chỉnh Dockerfile hoặc cấu hình build có thể làm lộ dữ liệu theo cách khác. Một file bị ignore không được bảo đảm “an toàn” nếu đã nằm trong image cũ, log, artifact khác hoặc nguồn phân phối khác. Secret build nên được cấp qua cơ chế chuyên dụng của BuildKit.

### Cách các pattern hoạt động

`.dockerignore` hỗ trợ các mẫu đường dẫn, dấu `*`, `?`, các dạng `**` cho trường hợp nhiều mức thư mục, và dấu `!` để đưa một đường dẫn trở lại context theo quy tắc. Quy tắc **khớp sau cùng** liên quan đến đường dẫn thường quyết định kết quả.

Ví dụ:

```dockerignore
*.md
!README.md
```

Trong trường hợp đơn giản, các file Markdown khớp mẫu sẽ bị loại trừ, nhưng `README.md` được đưa trở lại. Mẫu và đường dẫn có thể tương tác với thư mục cha bị loại trừ; với quy tắc phức tạp, hãy kiểm chứng bằng build thực tế thay vì đoán.

Nếu Dockerfile dùng:

```dockerfile
COPY config.yaml /app/config.yaml
```

nhưng `.dockerignore` đã loại `config.yaml`, builder không thể lấy file đó từ context như trước. Lỗi thường báo không tính được checksum hoặc không tìm thấy nguồn, tùy backend và phiên bản.

### Dockerfile-specific ignore

Với nhiều Dockerfile cùng dự án, Docker hỗ trợ file ignore riêng gắn với tên Dockerfile, ví dụ:

```text
repo/
├── .dockerignore
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── test.Dockerfile
    └── test.Dockerfile.dockerignore
```

Khi dùng `-f docker/build.Dockerfile`, tệp ignore tương ứng `docker/build.Dockerfile.dockerignore` có **mức ưu tiên cao hơn** `.dockerignore` ở gốc context. Đây là cách giảm tệp cho từng mục đích build, nhưng cần kiểm tra đúng quy tắc áp dụng thay vì cho rằng mọi ignore file luôn được hợp nhất.

Ngay cả khi `.dockerignore` loại `Dockerfile` hoặc `.dockerignore` khỏi context để sao chép vào image, builder vẫn cần nhận các file phục vụ phân tích bản dựng. Điều đó **không có nghĩa** chúng được phép `COPY` như file ứng dụng nếu đã bị loại. Chi tiết cách truyền có thể khác giữa legacy builder và BuildKit.

### Vì sao `COPY . .` cần cân nhắc?

```dockerfile
WORKDIR /app
COPY . .
```

Cách này tiện nhưng có thể đưa quá nhiều file vào image và khiến một thay đổi nhỏ làm invalid cache ở các bước sau. Với ứng dụng có cấu trúc rõ, có thể sao chép chính xác những gì cần thiết:

```dockerfile
WORKDIR /app
COPY requirements.txt ./requirements.txt
COPY src/ ./src/
```

Đây không phải quy tắc tuyệt đối: một số framework/build tool cần nhiều file trong context. Mục tiêu là **đưa đúng đầu vào, đúng lúc**, để có thể kiểm soát layer, cache và dữ liệu nhạy cảm.

## 6. Điều gì xảy ra khi chạy `docker build`?

Quá trình build hiện đại thường được thực hiện bởi **BuildKit** hoặc builder tương thích. Có thể hình dung các bước:

1. **Docker CLI xác định nguồn:** Dockerfile (mặc định hoặc qua `-f`), context (thư mục/URL/đầu vào khác), tag và build options.
2. **Áp dụng quy tắc ignore:** đối với context cục bộ, xác định những file nào được phép tham gia.
3. **Builder đọc Dockerfile:** phân tích chỉ thị, xác định stage, nguồn cần thiết, biến và dependency.
4. **Cung cấp dữ liệu cho builder:** BuildKit có thể truyền file context **theo nhu cầu**, không nhất thiết tải toàn bộ file ngay từ đầu; builder cũ có thể đóng gói và gửi context theo cách khác.
5. **Thực thi và tái sử dụng cache:** bước nào có đủ cache phù hợp có thể tái sử dụng; bước khác được thực thi.
6. **Tạo artifact:** image gồm nội dung filesystem theo layer và metadata cấu hình, được gắn tag hoặc xuất ra output theo cấu hình.
7. **Sử dụng image:** Docker Engine có thể tạo container hoặc CI/CD đẩy image lên registry.

```mermaid
sequenceDiagram
    participant Dev as Người dùng / Docker CLI
    participant Builder as BuildKit
    participant Source as Dockerfile và context
    participant Out as Image store / registry
    Dev->>Builder: docker build -f ... -t ... CONTEXT
    Builder->>Source: Đọc Dockerfile và nguồn cần thiết
    Source-->>Builder: Các file không bị ignore / nguồn khác
    Builder->>Builder: Giải quyết dependency, cache, RUN, COPY
    Builder->>Out: Xuất image layers + config
    Out-->>Dev: Image có thể được tham chiếu bằng tag/digest
```

Không nên coi build là hành động sửa một container hiện đang chạy. Build có thể tạo image mới nhưng **container cũ vẫn gắn với image đã dùng khi tạo**. `docker restart` container cũ không tự chuyển sang image mới; cần quy trình tạo lại container hoặc `docker compose up` phù hợp.

### Context truyền tới đâu?

Docker CLI có thể chạy trên máy cá nhân, trong khi builder/daemon ở một máy khác (qua Docker context, Buildx builder hoặc môi trường CI). Khi đó, context cục bộ có thể được cung cấp **qua mạng** cho builder. Hãy coi tập file context là dữ liệu có khả năng đi tới môi trường build và chọn builder đáng tin cậy.

Với Docker Desktop, Docker Engine/BuildKit thường nằm trong môi trường Linux do Desktop quản lý; không suy luận rằng đường dẫn tuyệt đối trong `COPY` được giải quyết theo filesystem macOS/Windows của máy host. Nguồn của `COPY` trong build context được giải quyết theo phạm vi context mà builder nhận.

## 7. Thực hành: đóng gói một HTTP service bằng Dockerfile

Ví dụ này tự chứa, dùng **Python standard library** nên không cần cài package qua mạng trong Dockerfile. Mục tiêu chính là nhìn rõ Dockerfile, context và `.dockerignore`, không phải xây một web framework phức tạp.

**Điều kiện:** Docker Engine/Docker Desktop đang chạy Linux containers, có quyền build và pull `python:3.12-slim`. Tạo một thư mục thực hành mới, ví dụ `dockerfile-lab/`, với ba file sau.

### 7.1. Tạo `app.py`

```python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"Hello from Dockerfile build context!\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Ứng dụng lắng nghe trên `0.0.0.0:8080` **bên trong container**, trả về một chuỗi văn bản cho HTTP request. `0.0.0.0` giúp service lắng nghe trên các interface của container thay vì chỉ loopback nội bộ.

### 7.2. Tạo `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080

# Demo chạy tiến trình dưới UID/GID không phải root.
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

Giải thích:

- `FROM python:3.12-slim` dùng base image có Python; đây là tag có thể thay đổi theo cập nhật. Production nên kiểm soát phiên bản/digest theo chính sách.
- `WORKDIR /app` tạo/chọn thư mục làm việc.
- `COPY app.py ./app.py` đọc file từ **gốc context** và đưa vào `/app/app.py` trong image.
- `ENV PYTHONDONTWRITEBYTECODE=1` tránh ghi bytecode `.pyc` trong ví dụ.
- `EXPOSE 8080` là metadata mô tả cổng, **không tự publish lên host**.
- `USER 65532:65532` chọn UID/GID không phải root; file ứng dụng cần có quyền đọc cho UID đó.
- `CMD` dùng exec form để Python là chương trình chính, tạo điều kiện quản lý tín hiệu chính xác hơn so với một shell trung gian không cần thiết.

Đây là service thực hành. Nếu dùng production, cần bổ sung handling signal/shutdown, healthcheck, kiểm soát tài nguyên, TLS/reverse proxy, cập nhật dependency, quan sát, kiểm thử và chính sách image.

### 7.3. Tạo `.dockerignore`

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
secrets
```

Bài thực hành không cần những file này trong build context. Đặt `.dockerignore` **cùng cấp với `Dockerfile` và `app.py`** vì sẽ dùng context `.`.

Cấu trúc cuối:

```text
dockerfile-lab/
├── Dockerfile
├── .dockerignore
└── app.py
```

### 7.4. Build từ thư mục context

Chuyển terminal vào thư mục `dockerfile-lab/` rồi chạy:

```bash
docker build -t dockerfile-lab:v1 .
```

Tùy phiên bản CLI/builder, có thể muốn xem log chi tiết hơn:

```bash
docker build --progress=plain -t dockerfile-lab:v1 .
```

Quan sát các bước `FROM`, `WORKDIR`, `COPY`, `ENV`, `USER`, `CMD`. BuildKit có thể hiển thị các bước dưới dạng đồ thị, cache hit hoặc gộp một số thao tác; không nên mặc định mỗi dòng Dockerfile sinh một filesystem layer lớn.

### 7.5. Kiểm tra image và chạy container

```bash
docker image inspect --format \
  'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  dockerfile-lab:v1

docker run -d --rm \
  --name dockerfile-lab \
  -p 127.0.0.1:8080:8080 \
  dockerfile-lab:v1
```

Từ máy đang truy cập Engine và có cổng host tương ứng (trong ví dụ là Engine cục bộ):

```bash
curl http://127.0.0.1:8080/
docker logs dockerfile-lab
```

Kết quả HTTP dự kiến là:

```text
Hello from Dockerfile build context!
```

`-p 127.0.0.1:8080:8080` publish cổng **chỉ tới loopback host** trong cấu hình hỗ trợ, tránh vô tình mở rộng ra tất cả interface. Nếu host port 8080 đã được sử dụng, chọn cổng host khác, ví dụ `18080:8080`, và sửa URL thử nghiệm. Nếu Docker CLI đang kết nối Engine **từ xa**, cổng publish thuộc **host chạy Engine**, không tự mở trên laptop.

Dừng container thử nghiệm:

```bash
docker stop dockerfile-lab
```

Do container được tạo với `--rm`, Docker sẽ tự xóa đối tượng container khi nó kết thúc theo cơ chế thông thường. Image `dockerfile-lab:v1` vẫn tồn tại cho đến khi bạn xóa theo chủ đích.

### 7.6. Thử nghiệm sai context và cách sửa

Giả sử terminal đứng ở **thư mục cha** của `dockerfile-lab/` và chạy:

```bash
docker build -f dockerfile-lab/Dockerfile \
  -t dockerfile-lab:parent .
```

Lúc này context là **thư mục cha**. `COPY app.py ./app.py` tìm `app.py` ở gốc context cha, không phải tự động bên cạnh Dockerfile; build có thể thất bại hoặc tệ hơn là lấy một file `app.py` khác tình cờ tồn tại ở thư mục cha.

Cách đúng khi đứng tại thư mục cha:

```bash
docker build -f dockerfile-lab/Dockerfile \
  -t dockerfile-lab:correct dockerfile-lab/
```

Bây giờ gốc context là `dockerfile-lab/`, và `COPY app.py` trỏ tới đúng file. Kết luận: **`-f` chọn nơi đọc Dockerfile; tham số context cuối lệnh chọn nơi đọc file nguồn cho `COPY`**.

Để dọn dẹp image thực hành khi không cần:

```bash
docker image rm dockerfile-lab:v1 dockerfile-lab:correct
```

Chỉ xóa tag đã thật sự được tạo; nếu lệnh build thử thất bại và tag không tồn tại, không cần ép xóa.

## 8. Dockerfile, context và cơ chế cache của BuildKit

Một mục tiêu quan trọng khi thiết kế Dockerfile là **giảm lượng dữ liệu cần gửi** và **giảm số bước phải chạy lại** khi code thay đổi.

Giả sử ứng dụng Node.js có `package-lock.json`. Dockerfile sau được tổ chức theo mức độ thay đổi của đầu vào:

```dockerfile
FROM node:22-alpine
WORKDIR /app

# Dependencies thường ít thay đổi hơn mã nguồn:
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Chỉ đưa phần mã ứng dụng cần thiết sau khi cài dependencies:
COPY src/ ./src/

CMD ["node", "src/server.js"]
```

Nếu chỉ sửa `src/server.js`, bước `COPY package.json package-lock.json` và `RUN npm ci` có thể được lấy từ cache, trong điều kiện cache key và các dependency liên quan không đổi. Nếu đặt `COPY . .` trước `RUN npm ci`, nhiều file không liên quan có thể khiến bước cài package phải chạy lại.

`.dockerignore` giúp bảo vệ cache khỏi file rác như `.git`, log, test outputs hoặc thư mục `node_modules` của máy phát triển. Tuy nhiên **cache BuildKit không chỉ phụ thuộc nội dung dòng lệnh**: builder còn xem xét dữ liệu đầu vào và các tùy chọn build liên quan; nguồn mạng không ổn định, tag mutable hoặc script sinh timestamp vẫn có thể khiến kết quả khó tái lập.

### Layer của image khác thư mục context

Lúc `COPY src/ ./src/` hoàn tất, nội dung sao chép trở thành một phần của filesystem image do builder tạo. Những tệp **không được `COPY`/`ADD` hoặc không được sử dụng để tạo output** không tự động trở thành file trong image chỉ vì chúng có mặt ở build context.

Điều ngược lại cũng quan trọng: chỉ vì một file không xuất hiện trong filesystem cuối không có nghĩa nó chưa từng được ghi vào một layer trước. Ví dụ tạo secret ở một `RUN` rồi `rm` ở `RUN` tiếp theo vẫn có nguy cơ giữ dấu vết trong layer trước. Thiết kế build phải bảo vệ cả **context, lệnh build, cache và artifact cuối**, không chỉ cây thư mục của container đang chạy.

### Build context không phải build cache

| Khái niệm | Chức năng | Vòng đời |
| --- | --- | --- |
| **Build context** | Dữ liệu đầu vào cho một lần build | Do nguồn context và ignore quyết định |
| **Build cache** | Kết quả trung gian có thể tái sử dụng giữa các lần build | Do BuildKit/builder quản lý |
| **Image layers** | Thay đổi filesystem cấu thành image | Tồn tại theo tham chiếu artifact trong store/registry |
| **Container writable layer** | Những thay đổi filesystem của một container đang/đã chạy | Thường bị xóa cùng container |
| **Named volume / bind mount** | Dữ liệu runtime ngoài lớp ghi mặc định | Có vòng đời riêng theo Docker/host |

Không nên dùng `docker builder prune` hoặc `docker system prune` như cách “sửa nhanh” lỗi context. Các lệnh đó có thể dọn nhiều dữ liệu cache/tài nguyên chung; trước hết hãy xác định root context, ignore rule và đường dẫn nguồn.

## 9. Không phải mọi context đều là một thư mục cục bộ

Thông thường dùng `docker build .`, nhưng Docker/BuildKit cũng hỗ trợ những nguồn context khác nhau tùy builder và phiên bản.

### 9.1. Git repository làm context

Một ví dụ URL Git công khai:

```bash
docker build -t app-from-git:dev \
  https://github.com/example/example-repo.git
```

Địa chỉ trên chỉ mang tính minh họa; không phải một repository được bảo đảm tồn tại. Builder lấy nội dung nguồn Git làm context theo cơ chế hỗ trợ, có thể chọn ref/subdirectory bằng cú pháp tương thích. Với repository private, cần cơ chế xác thực Git phù hợp (thường là SSH agent/token được truyền qua cơ chế an toàn), không đưa credential vào URL đã commit hoặc `ARG` thông thường.

Với Git context, cách xử lý `.git` và metadata Git có thể khác context thư mục cục bộ. Một số cơ chế BuildKit không giữ thư mục `.git` trong build context mặc định; đừng mặc định có thể `COPY .git` vào image chỉ vì nguồn là Git.

### 9.2. Remote tarball hoặc tar từ stdin

Builder cũng có thể hỗ trợ tar archive từ URL làm context. Ở chế độ này, nguồn dữ liệu có thể được tải hoặc giải nén ở **máy builder**, không phải theo đúng cách CLI đọc thư mục cục bộ.

Với một tar archive được cấp qua stdin, lệnh có dạng:

```bash
docker build -t from-tar:dev - < context.tar.gz
```

Lệnh trên minh họa cú pháp redirect trong shell kiểu Bash; PowerShell 5.1 có cách xử lý stdin khác. Archive phải chứa Dockerfile và các nguồn cần thiết theo cấu trúc phù hợp với build. Không được cung cấp tar từ nguồn không tin cậy rồi mặc nhiên tin các bước `RUN` bên trong.

### 9.3. Dockerfile từ stdin nhưng không có filesystem context

Một Dockerfile dạng văn bản được cung cấp qua stdin có thể build theo chế độ **không có filesystem context**:

```bash
docker build -t no-context:demo - < Dockerfile
```

Khi chỉ có Dockerfile dạng text mà không cấp directory/tar context, `COPY local-file ...` không thể đọc file cục bộ của dự án. Chỉ những nguồn được builder hỗ trợ riêng (chẳng hạn `COPY --from` từ stage hoặc một named context được khai báo) mới dùng được phù hợp.

Vì vậy, khi thấy `COPY` bị lỗi trong một bản dựng dùng `-` làm context, trước hết phải hỏi **builder có thật sự được cấp filesystem context chứa file đó hay không?**

### 9.4. Named build contexts

Với BuildKit/Buildx hỗ trợ, có thể cấp nhiều nguồn dữ liệu có tên:

```bash
docker buildx build \
  --build-context shared=./shared \
  -f app/Dockerfile \
  -t multi-context:dev \
  ./app
```

Dockerfile có thể tham chiếu đến named context, ví dụ:

```dockerfile
FROM alpine:3.21
COPY --from=shared /config/app.conf /etc/app.conf
```

Ví dụ trên giả định file `./shared/config/app.conf` có thật trong named context `shared`. Đây là **cơ chế cho phép khai báo thêm nguồn build rõ ràng**, không phải đường vòng để `COPY ../` tùy ý đọc filesystem ngoài context. Hãy thiết kế quyền và `.dockerignore`/quy tắc đầu vào phù hợp cho từng nguồn.

## 10. Build context và bảo mật chuỗi cung ứng

Lựa chọn context là một quyết định **bảo mật và hiệu năng**, không chỉ là cú pháp Docker CLI.

### Không để lộ thông tin nhạy cảm

Các loại file thường cần loại khỏi context hoặc bảo vệ bằng quy trình khác:

- `.env`, file cấu hình chứa mật khẩu, token, private key hoặc credential của developer.
- `.git` cùng các lịch sử/metadata không cần thiết cho artifact.
- `.ssh`, dữ liệu kubeconfig, cloud credentials hoặc file xác thực registry.
- Log, crash dump, database export, backup và dữ liệu khách hàng.
- Thư mục dependencies hoặc output build của host không cần đưa vào image.

`.dockerignore` giúp giảm rủi ro, nhưng không phải cơ chế kiểm soát truy cập độc lập. Nếu một secret đã bị `COPY` vào image, việc `RUN rm ...` ở lớp sau không bảo đảm nó biến mất khỏi các layer đã được ghi. Cần **thu hồi/rotate** secret bị lộ và phát hành image sạch.

### Dùng BuildKit secrets thay vì nhúng token vào build

Ví dụ cú pháp BuildKit cho một bước cần secret:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Một cách truyền secret từ máy có quyền build:

```bash
docker build \
  --secret id=build_token,src=/secure/path/token.txt \
  -t secret-check:demo .
```

Đây là ví dụ **cơ chế cung cấp secret**, không phải khuyến nghị thực thi trực tiếp với đường dẫn placeholder `/secure/path/token.txt`. Secret mount được cung cấp tạm cho bước `RUN` và không được tự động đưa vào image layer; tuy nhiên lệnh build vẫn có thể làm lộ giá trị nếu cố ý ghi secret ra file, log hoặc network không tin cậy.

`ARG` và `ENV` không được thiết kế làm nơi cất secret an toàn. Dùng named context/remote builder cũng không thay thế việc kiểm soát credential và sự tin cậy của máy build.

### Đảm bảo nguồn image và dependency

Bên cạnh kiểm soát context, pipeline nên:

1. Dùng base image từ registry/nguồn được phê duyệt, quản lý update và cân nhắc pin digest.
2. Khóa phiên bản dependency bằng lockfile hoặc cơ chế tương đương.
3. Dùng `.dockerignore` và chỉ `COPY` nguồn cần thiết.
4. Dùng multi-stage build khi cần tách toolchain khỏi image runtime cuối.
5. Quét image, tạo SBOM/provenance và xác minh chữ ký theo chính sách.
6. Ghi lại Dockerfile revision, builder, platform và image digest đã xuất bản.
7. Kiểm tra image được chạy thực sự khớp artifact đã duyệt, không chỉ trùng một tag mutable.

Điều này nối trực tiếp Dockerfile/build context với mục tiêu bảo mật chuỗi cung ứng của module: kết quả build cần **truy vết được đầu vào**, **hạn chế dữ liệu dư thừa** và **xác minh được image đã triển khai**.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh/khắc phục |
| --- | --- | --- |
| `COPY ...` báo không tìm thấy file hoặc không tính được checksum | File nằm ngoài context, đường dẫn sai hoặc bị `.dockerignore` loại | Xem tham số cuối của `docker build`, `-f`, cây thư mục và ignore rules |
| `COPY src/ ...` hoạt động ở laptop nhưng thất bại trong CI | CI đứng ở thư mục khác, checkout khác hoặc thiếu file | In đường dẫn làm việc/context có chủ đích; kiểm tra source checkout |
| `COPY ../shared/...` không lấy được file | Nguồn ngoài gốc context cục bộ | Chọn context rộng hơn có kiểm soát hoặc named context |
| Build rất chậm ở bước nạp context | Context quá lớn hoặc nhiều file không liên quan | Xem build log, thêm `.dockerignore`, thu gọn context |
| Sửa một file nhỏ khiến `RUN npm ci` chạy lại | Thứ tự `COPY` làm thay đổi đầu vào/cache | Tách copy lockfile/dependency trước, code sau |
| Image lớn bất thường | `COPY . .` đưa file rác vào image, hoặc nhiều layer chứa dữ liệu tạm | Kiểm tra `.dockerignore`, `docker history`, image contents |
| Build thành công nhưng ứng dụng không chạy | `RUN`/`CMD` nhầm thời điểm, lệnh runtime sai hoặc thiếu dependency | `docker run`, `docker logs`, inspect `Config.Cmd`/`Entrypoint` |
| Đã sửa Dockerfile nhưng container vẫn dùng logic cũ | Chưa build image mới hoặc chưa tạo lại container | So sánh image ID, rebuild, recreate service/container |
| Port 8080 không truy cập được từ host | `EXPOSE` không publish port, sai bind/listener, firewall hoặc Docker context từ xa | Kiểm tra `-p`, `docker port`, network, endpoint |
| `.dockerignore` không chặn file như kỳ vọng | Pattern/negation hoặc Dockerfile-specific ignore khác gốc | Kiểm tra tên file ignore và các quy tắc áp dụng |
| Build Git context không tìm thấy `.git` | BuildKit có thể không giữ metadata Git mặc định | Dùng cơ chế truyền revision/provenance được hỗ trợ |
| Image hoạt động ở máy này nhưng lỗi kiến trúc ở máy khác | Base/build target platform hoặc dependency khác | Ghi rõ OS/architecture, sử dụng multi-platform build khi phù hợp |
| Build cần token nhưng bị lỗi hoặc lộ secret | Nhúng qua `ARG`/`ENV`, `COPY` hoặc builder chưa nhận secret | Dùng BuildKit secret/SSH mount và quy trình thu hồi nếu đã lộ |
| `docker build -f ... .` tạo image sai | Tưởng context là thư mục chứa Dockerfile | Xác nhận hai đường dẫn riêng: `-f` và context cuối lệnh |

### Quy trình chẩn đoán theo thứ tự

Khi Docker build báo lỗi về file nguồn, hãy đặt bốn câu hỏi:

1. **Tôi đã chạy lệnh từ thư mục nào?** Dấu `.` hiện trỏ tới đâu?
2. **Tệp Dockerfile được đọc ở đâu?** Có dùng `-f` hay config Compose không?
3. **Tập file context chứa gì?** File cần `COPY` có nằm dưới gốc context và có bị ignore không?
4. **Builder đang dùng dữ liệu nào?** Có phải BuildKit từ xa, Git context, tar context hay named context không?

Chỉ sau khi xác minh đủ bốn câu hỏi mới nên thay đổi đường dẫn `COPY` hoặc mở rộng context. Không sửa lỗi bằng cách xóa `.dockerignore` và đưa cả repository/home directory vào build một cách tùy tiện.

## 12. Checklist thực hành tốt

| Kiểm tra | Lý do |
| --- | --- |
| Xác định rõ gốc context cho mỗi lệnh `docker build`/Compose service | Tránh `COPY` nhầm nguồn |
| Chọn Dockerfile bằng `-f` hoặc `build.dockerfile` khi có nhiều biến thể | Giữ cấu hình build minh bạch |
| Đặt `.dockerignore` đúng vị trí và kiểm tra Dockerfile-specific ignore nếu có | Giảm context và tránh lộ file |
| Ưu tiên `COPY` những phần cần thiết | Giữ image gọn và cache ổn định |
| Phân biệt build-time `RUN` với runtime `CMD`/`ENTRYPOINT` | Tránh kỳ vọng sai về tiến trình chạy |
| Không dùng `ARG`, `ENV`, `COPY` để lưu credential | Giảm lộ secret trong layers/metadata |
| Pin/check phiên bản base và dependency, ghi digest lúc phát hành | Tăng khả năng tái lập và truy vết |
| Build và thử run image trong môi trường phù hợp | Phát hiện lỗi chỉ xuất hiện ở runtime |
| Dùng user không phải root và runtime controls phù hợp | Giảm quyền cho workload |
| Quan sát cache, image size và nội dung artifact cuối | Phát hiện file rác hoặc bước build thừa |
| Xác nhận Docker context/Engine/builder khi làm qua remote | Tránh gửi dữ liệu tới builder hoặc triển khai nhầm môi trường |
| Triển khai lại container sau khi image/config thay đổi | Container cũ không tự dùng image mới |

## 13. Câu hỏi tự kiểm tra

1. Dockerfile giải quyết nhu cầu gì, và tại sao nó không đồng nghĩa với image hoặc container?
2. Dấu `.` trong `docker build -t app:dev .` có ý nghĩa gì?
3. Khi chạy `docker build -f docker/Dockerfile .`, lệnh `COPY src/app.py /app/` đọc từ đâu?
4. Vì sao `COPY ../secret.txt /app/` không phải cách hợp lệ để lấy file tùy ý ngoài context?
5. `.dockerignore` hỗ trợ hiệu năng/cache và giảm rủi ro bảo mật bằng cách nào?
6. Nếu `.dockerignore` đã loại `config.yaml`, điều gì có thể xảy ra khi Dockerfile dùng `COPY config.yaml`?
7. `RUN` và `CMD` khác nhau ở thời điểm thực thi như thế nào?
8. Vì sao `EXPOSE 8080` không đủ để trình duyệt trên host truy cập ứng dụng?
9. Tại sao chỉ sửa Dockerfile rồi `docker restart` container cũ có thể không áp dụng thay đổi?
10. Đưa lockfile vào một bước `COPY` riêng trước khi copy source code giúp cache như thế nào?
11. BuildKit có nhất thiết gửi toàn bộ context vào builder trước mọi bước build không?
12. File trong context có tự xuất hiện trong filesystem cuối của image nếu Dockerfile không dùng tới nó không?
13. `.dockerignore` đã đủ để quản lý secret trong quá trình build chưa? Khi nào cần BuildKit secrets?
14. Khi một Compose service dùng `build.context` và `build.dockerfile`, hai trường này mang ý nghĩa gì?
15. Thế nào là build context từ Git, tar archive hoặc stdin? Khi nào `COPY` file cục bộ không hoạt động?
16. Named build context giải quyết tình huống gì mà không cần phụ thuộc vào đường dẫn `../`?
17. Những đầu vào nào ngoài Dockerfile khiến cùng một công thức có thể cho ra image khác nhau?
18. Trước khi deploy image tới production, cần kiểm tra điều gì về nguồn, digest, platform và secrets?

**Ghi nhớ:** **Dockerfile mô tả cách tạo image; build context xác định nguồn file/dữ liệu mà builder được phép sử dụng.** `-f` chọn Dockerfile, còn đường dẫn/URL cuối lệnh `docker build` chọn context. `COPY` cục bộ lấy nguồn theo **gốc context**, không theo vị trí Dockerfile; `.dockerignore` giới hạn dữ liệu đầu vào; BuildKit có thể tối ưu truyền dữ liệu và cache nhưng không thay thế việc thiết kế đầu vào an toàn. Hiểu đúng các ranh giới này giúp build nhanh hơn, tái lập tốt hơn và giảm rủi ro khi triển khai Docker.
