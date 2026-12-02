# Sử dụng cache để tăng tốc và nhận diện khi cần build lại trong Docker Compose

Khi xây dựng ứng dụng bằng Docker Compose, lập trình viên thường lặp lại chu trình **sửa mã nguồn → build image → chạy container → kiểm thử**. Nếu mỗi lần sửa một dòng code mà phải tải lại toàn bộ thư viện, quá trình phản hồi sẽ chậm. Ngược lại, nếu Docker dùng lại một kết quả cũ không đúng lúc, container có thể vẫn chạy phiên bản ứng dụng trước đó.

Docker giải quyết phần lớn chi phí build bằng **build cache**. Compose cung cấp cách khai báo `build:` và gọi builder, còn Docker/BuildKit quyết định bước nào có thể dùng lại cache. Bài học thuộc chương **Xây dựng image** của module **DEVOPS_DOCKER_COMPOSE**, tập trung trả lời ba câu hỏi:

1. Docker cache những gì và vì sao thứ tự trong Dockerfile ảnh hưởng tốc độ?
2. Khi thay mã nguồn, dependencies, base image hoặc biến cấu hình, **có cần build lại** không?
3. Sau khi build lại, cần làm gì để **container đang chạy thực sự dùng image mới**?

Hiểu đúng ba câu hỏi này giúp thiết kế stack phát triển và kiểm thử tích hợp có thể tái tạo, phối hợp build với healthcheck, network, volume, biến môi trường và secrets mà không lãng phí thời gian.

## 1. Phân biệt build image, cache build và container đang chạy

Một service Compose có thể dùng image đã tồn tại hoặc tự build image:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: example-api:dev
```

Trong ví dụ:

- `services.api`: cấu hình **service** của Compose.
- `build.context`: đường dẫn **build context** (nguồn file builder được phép sử dụng).
- `build.dockerfile`: tệp chỉ dẫn cách tạo image, tính theo build context trong cách khai báo này.
- `image`: tên/tag gán cho image kết quả; khi có cả `build` và `image`, cách Compose quyết định kéo hoặc build cũng liên quan đến chính sách lấy image và lệnh đang gọi.
- **Build cache**: các kết quả trung gian có thể được builder dùng lại ở lần build tiếp theo.
- **Container đang chạy**: thực thể được tạo từ một image tại thời điểm khởi chạy; nó **không tự thay đổi** chỉ vì một image mới đã được build.

Vòng đời có thể hình dung như sau:

```mermaid
flowchart LR
    S["Mã nguồn + Dockerfile + context"] --> B["BuildKit: kiểm tra cache và build"]
    K[("Build cache")] <--> B
    B --> I["Image mới hoặc được tái sử dụng"]
    I --> U["docker compose up"]
    U --> C["Container đang chạy"]
    C --> H["HTTP / healthcheck / logs"]
```

**Cần tách hai hành động:** `docker compose build api` cập nhật image được build cho service; `docker compose up -d api` tạo hoặc cập nhật container theo cấu hình và image hiện có. Build xong không có nghĩa tiến trình trong container cũ đã nhận mã nguồn mới.

### Ba loại “cache” dễ nhầm

| Loại | Được dùng ở giai đoạn nào? | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| **Build cache của Docker/BuildKit** | Xây dựng image | Kết quả của `COPY`, `RUN pip install` | Giảm công việc trong lần build sau |
| **Cache mount trong lệnh build** | Khi một lệnh `RUN` thật sự phải chạy | Thư mục tải gói `/root/.cache/pip` | Giảm tải lại dependencies; không đồng nghĩa cache cả layer |
| **Dữ liệu chạy ứng dụng** | Khi container hoạt động | Named volume PostgreSQL, bind mount thư mục mã nguồn | Không phải build cache; `--no-cache` không xóa dữ liệu trong volume |

Còn có image đã được lưu trong Docker host và cache riêng của trình quản lý gói; chúng có thể ảnh hưởng thời gian build, nhưng không được đồng nhất với việc container đang chạy đã đổi phiên bản.

## 2. Dockerfile được cache theo bước như thế nào?

Giả sử Dockerfile đơn giản:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY app.py ./
CMD ["python", "app.py"]
```

Builder xử lý từng chỉ dẫn theo thứ tự. Khi build lại, nó tìm kết quả đã có phù hợp với **chỉ dẫn hiện tại và những đầu vào liên quan**. Nếu khớp, bước có thể hiện `CACHED` hoặc trạng thái tái sử dụng tương đương trong log BuildKit; nếu không, bước được chạy lại và các bước phụ thuộc phía sau thường cần xây dựng lại.

```mermaid
flowchart TD
    F["FROM python:3.12-slim"] --> W["WORKDIR /app"]
    W --> R["COPY requirements.txt"]
    R --> P["RUN pip install"]
    P --> A["COPY app.py"]
    A --> C["CMD python app.py"]
    X["Sửa app.py"] -.->|"Mất cache ở bước này"| A
    Y["Sửa requirements.txt"] -.->|"Mất cache từ bước COPY deps"| R
```

### 2.1. Cache hit: bước được dùng lại

Nếu Dockerfile và các đầu vào liên quan không thay đổi, builder thường dùng lại kết quả có sẵn cho các bước phù hợp. Nhờ vậy, build thứ hai nhanh hơn build đầu tiên: không phải chạy lại `pip install` chỉ để tạo một image y hệt.

### 2.2. Cache miss: bước nào phải chạy lại?

Quy tắc thực tế:

- `COPY`/`ADD` dùng thông tin file nguồn để kiểm tra thay đổi. **Nội dung hoặc metadata liên quan** thay đổi có thể làm mất cache; **chỉ đổi thời gian sửa file (mtime)** không tự làm mất cache của `COPY`.
- `RUN` thường dựa trên lệnh, tham số, môi trường build và trạng thái bước trước. Docker **không tự hỏi server gói xem có bản cập nhật hay chưa** để quyết định tái chạy một lệnh đã cache.
- Thay một chỉ dẫn hoặc đầu vào ở phần đầu Dockerfile có thể khiến các bước **phía sau** cần làm lại, kể cả nếu file mã nguồn ở cuối không đổi.
- Các yếu tố như base image mới, build argument được sử dụng, cấu hình build và nền tảng đích cũng có thể ảnh hưởng đến cache.

Ví dụ `RUN apt-get update` không tự chạy lại chỉ vì một tuần đã trôi qua. Một build dùng cache có thể tái sử dụng kết quả của lệnh đó. Khi cần cập nhật gói, phải chủ động điều chỉnh đầu vào/build policy và kiểm soát phiên bản. Tốc độ cache và độ mới của dependencies là **hai mục tiêu cần cân bằng**.

**Không nên coi cache hit là lỗi.** Nó là kết quả mong đợi nếu inputs không đổi. Chỉ điều tra cache cũ khi đã có bằng chứng rằng nguồn hoặc yêu cầu build thực sự thay đổi.

## 3. Thứ tự COPY là chìa khóa tăng tốc

Hai Dockerfile sau cùng có thể tạo ứng dụng chạy được, nhưng hiệu năng build khác nhau.

### Cách dễ làm mất cache

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN python -m pip install -r requirements.txt
CMD ["python", "app.py"]
```

Lệnh `COPY . .` đưa toàn bộ file thuộc context (sau khi áp dụng `.dockerignore`) vào image **trước** bước cài dependencies. Khi `app.py` thay đổi, bước `COPY . .` có thể mất cache và kéo theo việc chạy lại `pip install`, dù `requirements.txt` vẫn nguyên.

### Cách thường tái sử dụng cache tốt hơn

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY app.py ./
CMD ["python", "app.py"]
```

Đặt **file mô tả dependencies trước**, cài thư viện, rồi mới copy mã nguồn thường xuyên thay đổi:

1. Chỉ sửa `app.py`: các bước xử lý `requirements.txt` và `RUN pip install` có khả năng được cache.
2. Sửa `requirements.txt`: bước cài dependencies cần được xét lại, và các bước tiếp theo có thể chạy lại.
3. Sửa phần đầu Dockerfile hoặc base image: số bước bị ảnh hưởng thường nhiều hơn.

Mẫu tương tự áp dụng cho nhiều hệ sinh thái:

| Hệ sinh thái | File khai báo/khóa dependencies thường copy sớm | Lệnh cài đặt đi sau |
| --- | --- | --- |
| Node.js | `package.json`, `package-lock.json` | `npm ci` |
| Python | `requirements.txt` hoặc file lock của công cụ dùng | `pip install -r requirements.txt` |
| Java (Gradle/Maven) | File build và dependency metadata cần thiết | Lệnh resolve dependency, theo cấu trúc project |
| Go | `go.mod`, `go.sum` | `go mod download` |

Bảng thể hiện **nguyên tắc tổ chức layer**, không phải Dockerfile có thể chép nguyên cho mọi framework. Một số tool cần thêm file cấu hình hoặc source để xác định dependencies; hãy điều chỉnh theo cách build thật của dự án.

## 4. Build context và .dockerignore: bớt file, bớt rủi ro

Trong Compose:

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
```

`context: .` chọn thư mục gốc build tương đối với project directory trong cấu hình Compose thông thường. Tất cả file được builder dùng qua `COPY`/`ADD` phải thuộc build context (trừ cơ chế mount/named context nâng cao).

**`.dockerignore`** loại trừ những file không cần tham gia context. Ví dụ:

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
.cache/
dist/
node_modules/
```

Lợi ích:

- Giảm dữ liệu phải xử lý/truyền vào builder.
- Hạn chế thay đổi vô nghĩa từ file log, môi trường ảo, thư mục build làm ảnh hưởng bước `COPY . .`.
- Giảm nguy cơ đưa các file như `.env` chứa secrets vào build context hoặc image.

**Giới hạn:** `.dockerignore` không phải lớp bảo mật hoàn chỉnh. Không được đưa secrets thật vào Dockerfile, `ARG` hoặc lệnh ghi secrets vào image layer; khi build cần xác thực riêng tư, ưu tiên BuildKit secret/SSH mount phù hợp. Đồng thời, đừng vô tình ignore file thật sự cần để build, như `requirements.txt` hoặc mã nguồn.

Thay một file **ngoài context** hoặc bị ignore thường không ảnh hưởng các bước `COPY` sử dụng context. Nếu ứng dụng nhận file qua **bind mount khi chạy**, sửa file trên host có thể được phản ánh trực tiếp mà không cần build image, nhưng đó là hành vi runtime khác với copy file vào image.

## 5. Thực hành đầy đủ: đo build cache trong Compose

Ta tạo service web Python dùng Flask, để thay mã nguồn và dependencies trong các bước khác nhau của Dockerfile. Dự án cần Docker Engine/Docker Desktop đang chạy, Docker Compose plugin hiện đại với BuildKit, cổng TCP `8080` còn trống và có thể truy cập registry/package index khi chưa có cache.

### 5.1. Cấu trúc dự án

Tạo thư mục như sau:

```text
build-cache-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── requirements.txt
└── app.py
```

**Tệp `requirements.txt`:**

```text
Flask==3.1.1
```

Đây là một direct dependency được cố định phiên bản cho bài thực hành. Khi muốn tái tạo môi trường production/CI ở mức chặt chẽ hơn, cần khóa cả dependencies bắc cầu và kiểm soát nguồn gói/image theo quy trình dự án.

**Tệp `app.py`:**

```python
import os
from flask import Flask

app = Flask(__name__)

@app.get("/")
def home():
    greeting = os.environ.get("GREETING", "Hello from Compose")
    return f"{greeting} | app v1\n"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
```

Ứng dụng chạy HTTP trên cổng `8080`. Biến `GREETING` sẽ được truyền **khi chạy container**, để ta phân biệt thay cấu hình runtime với việc build image.

**Tệp `Dockerfile`:**

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt

COPY app.py ./

EXPOSE 8080
CMD ["python", "app.py"]
```

Giải thích theo tầng:

| Chỉ dẫn | Mục đích | Khi nào thường mất cache? |
| --- | --- | --- |
| `FROM python:3.12-slim` | Lấy Python base image | Base image/digest được sử dụng thay đổi |
| `WORKDIR /app` | Chọn thư mục làm việc trong image | Khi bước liên quan phía trước thay đổi |
| `COPY requirements.txt ./` | Đưa manifest dependencies vào image | Nội dung/metadata liên quan của file thay đổi |
| `RUN --mount=type=cache,... pip install` | Cài dependencies, đồng thời giữ cache tải gói của pip bên ngoài layer | Khi bước trước/đầu vào liên quan thay đổi hoặc chủ động bỏ layer cache |
| `COPY app.py ./` | Đưa mã nguồn vào image | `app.py` thay đổi |
| `EXPOSE 8080` | Ghi metadata cổng ứng dụng dự kiến lắng nghe | Khi chỉ dẫn/chuỗi bước liên quan thay đổi |
| `CMD ["python", "app.py"]` | Chỉ định lệnh mặc định khi chạy container | Khi chỉ dẫn/chuỗi bước liên quan thay đổi |

`EXPOSE` chỉ là metadata image, **không tự công bố cổng ra host**. Compose sẽ thực hiện việc đó bằng `ports`.

Điểm quan trọng ở `RUN --mount=type=cache,target=/root/.cache/pip`: BuildKit có thể giữ **cache tải gói của pip** qua những lần chạy lại lệnh `pip install`, giúp giảm tải dữ liệu. Cache mount **không được đóng gói vào image cuối** và có thể bị builder dọn dẹp; build vẫn phải chạy đúng nếu cache mount rỗng. Cache này khác với **layer cache** của cả lệnh `RUN`.

**Tệp `.dockerignore`:**

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
.cache/
```

**Tệp `compose.yaml`:**

```yaml
name: build-cache-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: build-cache-lab-web:dev
    environment:
      GREETING: "Compose build cache"
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
```

Service `web` dùng image do chính Compose build từ context hiện tại; image được tag `build-cache-lab-web:dev`. Trình duyệt ở máy đang chạy Docker truy cập `http://localhost:8080` nhờ `ports`. Healthcheck dùng thư viện chuẩn Python trong container để kiểm tra HTTP nội bộ; nó không yêu cầu cài thêm `curl`.

Bài này chỉ cần **một service** để quan sát cache rõ ràng. Trong một stack nhiều container, API build từ mã nguồn có thể cùng network với PostgreSQL/Redis; các service database thường dùng image có sẵn và named volume để lưu dữ liệu. Build image mới cho API **không xóa dữ liệu trong named volume của database**, nhưng ứng dụng vẫn cần có migration và logic khởi động phù hợp.

### 5.2. Build lần đầu và chạy container

Trong terminal, chuyển vào thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose build web
docker compose up -d web
docker compose ps
```

Lệnh `docker compose build web` gọi builder. Ở lần đầu chưa có cache, Docker có thể cần lấy Python base image, tải Flask cùng dependencies và chạy các bước Dockerfile. `docker compose up -d web` tạo container theo image vừa build. Sau đó kiểm tra:

```bash
curl http://localhost:8080
docker compose logs --tail=30 web
```

Nếu dùng Windows PowerShell mà `curl` là alias, có thể dùng `curl.exe http://localhost:8080`. Kết quả HTTP mong đợi:

```text
Compose build cache | app v1
```

Nếu healthcheck chưa báo healthy ngay, xem `docker compose ps` sau vài giây và đọc log. Healthcheck không tự sửa lỗi ứng dụng; nó là tín hiệu quan sát trạng thái.

### 5.3. Build lại mà không sửa gì: nhận diện cache hit

Chạy lệnh build lần nữa:

```bash
docker compose build web
```

Với cùng builder, context và đầu vào, nhiều bước có thể hiển thị `CACHED` trong output BuildKit, ví dụ `COPY requirements.txt` và `RUN pip install`. Nếu lần đầu đã có cache từ bài khác, ngay cả build đầu cũng có thể tái sử dụng một số bước.

**Quan sát cần ghi lại:** ở lần hai, bước cài dependencies có chạy lại không? Có dòng `CACHED` không? Thời gian tương đối có giảm không? Những gì hiện trên màn hình còn phụ thuộc phiên bản Docker/BuildKit và cache có sẵn; không lấy số giây cụ thể làm điều kiện bài tập.

Build lại một image giống nhau **không bắt buộc** Compose tạo container mới. Chỉ khi image hoặc cấu hình có thay đổi đủ để cần tái tạo, `up` mới thực hiện thao tác tương ứng.

### 5.4. Chỉ sửa mã nguồn: nhận diện bước nào cần chạy lại

Trong `app.py`, đổi phần trả về thành:

```python
return f"{greeting} | app v2\n"
```

Giữ nguyên `requirements.txt` và `Dockerfile`. Chạy:

```bash
docker compose build web
docker compose up -d web
curl http://localhost:8080
```

Kết quả dự kiến:

```text
Compose build cache | app v2
```

Trong log build, các bước tải/cài dependencies **thường được cache**; `COPY app.py` có đầu vào đổi nên phải được xem xét và tạo kết quả mới. Sau khi `up -d web` áp dụng image mới, container chạy mã nguồn `v2`.

**Nếu chỉ chạy `docker compose restart web`** sau khi sửa file được `COPY` vào image, bạn vẫn có thể thấy `v1`: restart dùng lại image/container hiện tại và không build mã nguồn. Nếu vừa `build` xong nhưng chưa `up` để áp dụng image mới, container cũ cũng có thể tiếp tục phục vụ mã nguồn cũ.

Có thể gộp build và cập nhật container bằng:

```bash
docker compose up -d --build web
```

Tùy chọn `--build` yêu cầu Compose build image trước khi khởi chạy. Nó **không đồng nghĩa với bỏ toàn bộ build cache**: những bước còn hợp lệ vẫn có thể được tái sử dụng.

### 5.5. Sửa file dependencies: nhận diện cache miss từ tầng giữa

Thêm một dòng chú thích vào `requirements.txt`:

```text
Flask==3.1.1
# Update this file to illustrate dependency-layer invalidation.
```

Chạy lại:

```bash
docker compose build web
```

Dù phiên bản Flask không thay đổi, **nội dung `requirements.txt` đã đổi**. Bước `COPY requirements.txt` không còn khớp hoàn toàn với kết quả trước; bước `RUN pip install` phía sau vì thế cần được thực thi lại. Lệnh pip có thể vẫn tận dụng cache gói ở `/root/.cache/pip` để tải/cài nhanh hơn.

Đây là minh họa hai lớp cache độc lập:

- **Layer cache của `RUN`:** lần này không tái sử dụng toàn bộ kết quả cài package vì lớp đầu vào trước nó khác.
- **Pip cache mount:** khi `RUN` phải chạy lại, có thể giúp hạn chế tải gói từ Internet.

Khôi phục `requirements.txt` về chỉ một dòng `Flask==3.1.1` rồi build lại. Builder có thể dùng lại kết quả của một nhánh cache cũ nếu vẫn còn và đầu vào khớp; cache không nhất thiết là “chỉ giữ phiên build gần nhất”.

### 5.6. Chỉ đổi biến runtime: có cần build lại không?

Giữ nguyên Dockerfile và mã nguồn. Sửa trong `compose.yaml`:

```yaml
environment:
  GREETING: "Hello from environment"
```

Áp dụng cấu hình:

```bash
docker compose config --quiet
docker compose up -d web
curl http://localhost:8080
```

Kết quả dự kiến nếu `app.py` đang ở `v2`:

```text
Hello from environment | app v2
```

Ở đây `GREETING` được Compose truyền vào **container lúc chạy**. Không cần build lại image vì chương trình đã được viết để đọc biến runtime. Compose có thể tạo lại container để áp dụng thay đổi `environment`, nhưng phần image không đổi.

Phân biệt:

- `environment:` trong service: cấu hình **runtime** cho container.
- `build.args:` trong service: cung cấp **build arguments** cho Dockerfile; nếu Dockerfile dùng argument đó, thay giá trị có thể ảnh hưởng kết quả/cache build.
- `.env`: nguồn giá trị để Compose nội suy `${VARIABLE}` trong cấu hình; không tự đưa mọi biến từ file vào container.
- `secrets`: cơ chế riêng để cấp dữ liệu nhạy cảm; không dùng `ARG` hoặc `labels` để mang mật khẩu vào image.

**Cảnh báo:** `docker compose restart web` không áp dụng biến `environment` mới, vì nó chỉ restart container đã được tạo. `docker compose up -d web` mới cho Compose cơ hội cập nhật container theo cấu hình hiện tại.

## 6. Các lệnh build và khi nào dùng

| Lệnh | Điều Compose/Docker thực hiện | Tình huống |
| --- | --- | --- |
| `docker compose build web` | Build hoặc rebuild image của `web`; **vẫn dùng cache hợp lệ** | Sau khi sửa Dockerfile, mã nguồn hoặc dependency được đóng gói vào image |
| `docker compose up -d --build web` | Build trước, sau đó tạo/cập nhật container | Chu trình nhanh để sửa code rồi chạy thử |
| `docker compose build --no-cache web` | Yêu cầu builder **không dùng layer cache** cho build đó | Khi nghi cache sai/cần xây lại các bước Dockerfile |
| `docker compose build --pull web` | Cố lấy bản base image mới hơn trước khi build | Muốn xét cập nhật base image trên registry |
| `docker compose build --pull --no-cache web` | Cố cập nhật base image và buộc xây lại các bước | Khi kiểm tra trạng thái xây dựng từ đầu, chấp nhận tốn thời gian |
| `docker compose up -d web` | Tạo/cập nhật và chạy service theo image/cấu hình hiện có; **không nên mặc định nó phát hiện mọi đổi mã nguồn** | Sau khi đã build image hoặc chỉ đổi cấu hình runtime |
| `docker compose restart web` | Restart container hiện tại, **không build và không áp dụng config mới cần tái tạo** | Khi chỉ muốn khởi động lại cùng bản triển khai |
| `docker compose up -d --force-recreate web` | Buộc tạo lại container kể cả khi image/config không đổi | Cần tái tạo container, **không phải để buộc build image** |
| `docker compose up -d --no-build web` | Bỏ bước build dù bình thường có chính sách build | Khi chỉ muốn dùng image đã chuẩn bị và biết chắc nó phù hợp |

**Câu hỏi thực tế: “Đổi code rồi có nên chạy `up -d` luôn không?”** Nếu code được `COPY` vào image, cách rõ ràng là **`build` rồi `up`**, hoặc dùng **`up --build`**. Đừng phụ thuộc vào việc Compose tự đoán mọi thay đổi trong thư mục nguồn. Nếu code được gắn bằng bind mount, file thay đổi có thể xuất hiện trong container ngay, nhưng ứng dụng vẫn cần cơ chế reload hoặc restart tiến trình thích hợp để đọc lại.

### 6.1. --no-cache không đồng nghĩa xóa toàn bộ cache khỏi máy

`docker compose build --no-cache web` yêu cầu builder **không dùng kết quả layer đã cache** cho lần build đó; nó không mặc định xóa mọi build cache đang tồn tại và không xóa named volume/runtime data.

Nếu Dockerfile dùng `RUN --mount=type=cache`, thư mục cache mount **có thể vẫn còn nội dung** và hỗ trợ lệnh cài package chạy lại, ngay cả khi layer cache bị bỏ qua. Điều này không làm sai mục tiêu `--no-cache`: layer vẫn được thực thi lại.

Lệnh dọn cache như `docker builder prune` tác động đến tài nguyên cache của builder ngoài phạm vi một project Compose; không nên dùng như bước sửa lỗi đầu tiên hoặc chạy tùy tiện trên máy/CI runner dùng chung.

### 6.2. --pull và thẻ image

`FROM python:3.12-slim` là một **tag**, có thể được cập nhật về cùng một tên theo thời gian. Build không bảo đảm luôn lấy base mới nhất nếu dùng bản đã có trong cache/store. `docker compose build --pull web` giúp yêu cầu builder thử lấy base mới hơn, nhưng không nhất thiết phải rebuild toàn bộ nếu base vẫn cùng digest và cache hợp lệ.

Để tái tạo chính xác một build cho kiểm thử tích hợp/CI, cần xem xét khóa base image bằng **digest**, khóa dependency versions và quản lý đầu vào. Dùng image mới nhất bất kỳ lúc nào giúp lấy cập nhật nhưng làm giảm tính lặp lại; nên có quy trình cập nhật phụ thuộc/base chủ động, kiểm thử rồi phát hành.

## 7. Cache mount, cache_from và cache_to cho dự án lớn

Với BuildKit, `RUN --mount=type=cache` cho phép giữ các file tạm của trình quản lý gói qua các lần thực thi bước `RUN`:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
```

Với Node.js, nguyên tắc tương tự có thể dùng cache npm tại thư mục đúng của image/container build và cấu hình phù hợp. Cache mount chỉ tối ưu tốc độ; các lệnh cài dependencies vẫn phải cho ra kết quả đúng khi cache trống, đặc biệt ở CI runner mới.

### 7.1. Cache địa phương và CI runner mới

Build cache của builder địa phương không chắc có sẵn ở một CI runner khác. Vì vậy cùng một Dockerfile có thể nhanh trên laptop nhưng chậm ở mỗi job CI mới.

Compose Build Specification hỗ trợ cấu hình nguồn/đích cache qua `cache_from` và `cache_to` trong `build:`. Ví dụ minh họa cho hệ thống CI **đã có registry và quyền truy cập**:

```yaml
services:
  web:
    build:
      context: .
      cache_from:
        - type=registry,ref=registry.example.com/team/web:buildcache
      cache_to:
        - type=registry,ref=registry.example.com/team/web:buildcache,mode=max
    image: registry.example.com/team/web:dev
```

Các địa chỉ `registry.example.com` chỉ là **placeholder**, không thể dùng để push thật nếu chưa thay bằng registry của tổ chức. Cách export/import cache phụ thuộc builder/driver, hỗ trợ registry và thông tin xác thực; cần kiểm tra cấu hình Docker/CI cụ thể trước khi áp dụng.

**Không nên đồng nhất cache registry với image phát hành.** Cache dùng để tăng tốc build, còn image phát hành phải được kiểm chứng, gắn tag/digest và được kéo/chạy theo chính sách môi trường.

### 7.2. Build secrets không nên đi vào cache layer

Nếu cần cài dependency từ registry riêng:

- Dùng **BuildKit secret hoặc SSH mount** khi build, tránh chép token vào Dockerfile hoặc đưa trực tiếp vào `ARG`.
- Không ghi giá trị bí mật vào image hoặc log build.
- Nội dung của **build secret không tự làm mất build cache** khi đổi giá trị; nếu kết quả build thực sự phụ thuộc vào phiên bản gói/quyền truy cập, phải có cơ chế thay đổi đầu vào hoặc chủ động bỏ cache cho bước liên quan.
- Tách secrets được dùng **khi build** khỏi secrets được cấp cho **container khi chạy**. Chúng thuộc hai giai đoạn khác nhau.

Ví dụ cú pháp Dockerfile (chỉ minh họa, cần khai báo/cấp secret tương ứng khi thực thi build):

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token \
    sh -c 'test -s /run/secrets/package_token'
```

Lệnh trên chỉ kiểm tra secret có được cấp; thực tế phải dùng secret để xác thực theo phương thức an toàn của công cụ tải package. Không đưa secret ra `echo`, log hay lớp image.

## 8. Quyết định có cần build lại: bảng chẩn đoán

| Điều gì vừa thay đổi? | Có cần build image? | Có cần cập nhật container? | Vì sao? |
| --- | --- | --- | --- |
| Sửa `app.py` được Dockerfile `COPY` vào image | **Có** | **Có** | Mã nguồn nằm trong image, container cũ vẫn dùng bản trước |
| Sửa `requirements.txt` được dùng trong `RUN pip install` | **Có** | **Có** | Đầu vào của bước cài dependencies thay đổi |
| Sửa Dockerfile `RUN`/`COPY`/`CMD` | **Có** | Thường **có** nếu image mới khác | Cách xây image hoặc metadata chạy thay đổi |
| Cập nhật base image mong muốn | **Có**, xem xét `--pull` hoặc pin digest mới | Có nếu image kết quả khác | Cập nhật lớp nền có thể ảnh hưởng các lớp tiếp theo |
| Sửa `environment: GREETING` trong Compose | **Không** | **Có** để container nhận môi trường mới | Đây là cấu hình runtime |
| Đổi `ports:` hoặc `healthcheck:` trong Compose | **Không** nếu Dockerfile/source không đổi | **Có** | Đây là cấu hình container |
| Sửa file được **bind mount** lúc chạy | **Không** nếu file không được đóng gói trong image | Tùy ứng dụng có tự reload hay không | Container đọc file từ mount, không phải image đã copy |
| Sửa file không thuộc build context hoặc bị ignore | Thường **không** | Thường không | File không tham gia bước build đang dùng |
| Thêm dữ liệu vào named volume của DB | **Không** | Không vì lý do build | Dữ liệu runtime tách khỏi image |
| Đổi giá trị `build.args` được Dockerfile sử dụng | **Có** | Có nếu image kết quả thay đổi | Build-time inputs có thể ảnh hưởng cache/kết quả |
| Đổi nội dung build secret | Tùy mục đích, **không tự invalidates cache** | Tùy kết quả | Secret content không nằm trong cache key mặc định |
| Chỉ sửa comment trong file có bước `COPY` dùng tới | **Có thể** làm mất cache | Chỉ khi kết quả image cần cập nhật | Cache xem xét đầu vào file, không hiểu comment “vô hại” về mặt nghiệp vụ |

Quy trình quyết định ngắn:

```mermaid
flowchart TD
    X["Có thay đổi?"] --> Q{"Thay đổi nằm trong image build?"}
    Q -->|"Có: source, deps, Dockerfile"| B["Build lại bằng build hoặc up --build"]
    Q -->|"Không"| R{"Chỉ thay cấu hình container?"}
    R -->|"Có"| U["docker compose up -d"]
    R -->|"Không: file bind mount"| L["Kiểm tra cơ chế reload của ứng dụng"]
    B --> U
    U --> V["Kiểm tra ps, logs, HTTP/healthcheck"]
    L --> V
```

Sơ đồ là nguyên tắc cho trường hợp thông thường. Nếu CI thay builder, cache bị dọn, platform thay đổi hoặc quy trình build dùng dữ liệu bên ngoài, một số bước có thể chạy lại dù bạn chưa sửa file; ngược lại cache hợp lệ vẫn có thể khiến một bước không chạy dù ngoài Internet đã có phiên bản gói mới.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Sửa code nhưng HTTP vẫn trả `v1` | Chỉ `restart`, chưa build lại hoặc chưa cập nhật container | Chạy `docker compose up -d --build web`, xem `ps` và thử HTTP |
| Build mãi phải cài lại packages | `COPY . .` đứng trước bước cài deps, context thay đổi liên tục | Copy manifest/lockfile trước, cài deps, rồi copy code |
| `COPY` mất cache dù chỉ sửa một file không liên quan | File đó nằm trong context của `COPY . .` hoặc trong nguồn COPY rộng | Giảm phạm vi `COPY`, điều chỉnh `.dockerignore` |
| Dockerfile vẫn dùng dependencies cũ | `RUN` được cache; tag hoặc nguồn package có thể đã đổi bên ngoài | Đảm bảo pin/update phiên bản, dùng `--pull` hoặc `--no-cache` khi có chủ đích |
| `--no-cache` mà pip vẫn không tải lại toàn bộ | Cache mount của pip vẫn có dữ liệu | Đây là hai loại cache khác nhau; đánh giá kết quả package cài, không chỉ số lượt tải |
| Build thành công nhưng container cũ vẫn chạy | `docker compose build` không thay container đang chạy | Gọi `docker compose up -d web` sau build |
| Đổi `environment` nhưng giá trị trong container không đổi | Chỉ dùng `restart` | Dùng `up -d` để Compose tái tạo khi cần |
| Build ở CI luôn chậm hơn laptop | Runner mới không có local build cache | Dùng cache import/export phù hợp với runner/registry |
| Build fail sau khi thêm `.dockerignore` | Đã loại trừ file cần `COPY` | Kiểm tra pattern và đường dẫn file thực tế |
| `apt-get update` không nhận bản gói mới | Cache không tự hết hạn theo thời gian | Quản lý đầu vào base/gói và chủ động invalidation |
| Mất dữ liệu khi “dọn cache” | Nhầm build cache với volume, dùng lệnh xóa volume không phù hợp | Xác định đúng tài nguyên; không dùng `down -v` nếu cần giữ database |
| Nghi build cache cũ làm lộ secret | Đã đưa secret vào `ARG`/Dockerfile hoặc layer trước đó | Dừng dùng cách đó, thu hồi/đổi secret và xử lý image/cache theo quy trình an toàn |

### Bộ lệnh quan sát

```bash
docker compose config
docker compose build web
docker compose images
docker compose ps
docker compose logs --tail=50 web
```

Nếu cần xem builder tái sử dụng layer, tập trung vào output `docker compose build web` và các dòng `CACHED`/các bước thực thi. Nếu ứng dụng sai sau khi chạy, kiểm tra container thực tế với `ps`, `logs` và HTTP. **Cache build không phải lời giải cho lỗi network, healthcheck hay database**, dù chúng có thể xuất hiện cùng thời điểm triển khai image mới.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Dockerfile có `COPY . .` trước `RUN npm ci`. Vì sao chỉ sửa một file JavaScript cũng có thể chạy lại `npm ci`?

**Đáp án:** `COPY . .` phụ thuộc nhiều file trong context; khi code đổi, bước COPY có thể mất cache, khiến các bước phía sau gồm `RUN npm ci` phải xét lại. Sắp `COPY package.json package-lock.json ./` và `RUN npm ci` trước khi copy source giúp giữ cache cài thư viện lâu hơn.

**Câu 2.** Bạn sửa `app.py` được COPY vào image, rồi chạy `docker compose restart web`. Có chắc container dùng code mới không?

**Đáp án:** Không. `restart` không build image; cần chạy `docker compose build web` rồi `docker compose up -d web`, hoặc `docker compose up -d --build web`.

**Câu 3.** Bạn đổi `environment.GREETING` trong Compose, Dockerfile không đọc biến này khi build. Có phải build lại image không?

**Đáp án:** Không. Đây là thay đổi runtime; dùng `docker compose up -d web` để áp dụng cấu hình container. Chỉ restart container hiện hữu không áp dụng biến môi trường mới.

**Câu 4.** `docker compose build --no-cache web` có xóa dữ liệu PostgreSQL trong named volume không?

**Đáp án:** Không. Cờ này liên quan đến **layer cache khi build image**, không xóa volume chứa dữ liệu runtime. Dữ liệu volume có thể mất nếu dùng lệnh xóa volume như `docker compose down -v` trên project tương ứng.

**Câu 5.** Vì sao một `RUN pip install` phải chạy lại nhưng vẫn có thể tải gói rất nhanh?

**Đáp án:** Cache layer của `RUN` bị invalidated, nhưng cache mount BuildKit ở `/root/.cache/pip` có thể giữ gói đã tải. Đó là hai lớp cache độc lập.

**Câu 6.** Chỉ chạm thời gian sửa (mtime) của `requirements.txt`, không đổi nội dung. Có nhất thiết làm mất cache `COPY` không?

**Đáp án:** Không. Docker không lấy riêng `mtime` để tính checksum cache cho `COPY`. Những thay đổi nội dung hoặc metadata khác có liên quan mới có thể ảnh hưởng cache.

**Câu 7.** Vì sao `--pull` và `--no-cache` khác nhau?

**Đáp án:** `--pull` chủ động thử lấy base image mới hơn, còn `--no-cache` yêu cầu builder không dùng cache layer. Kết hợp hai cờ khi cần kiểm tra một build mới từ base hiện hành và chạy lại các bước; đổi lại chi phí build cao hơn.

**Câu 8.** Build image thành công nhưng browser vẫn hiện trang cũ. Cần kiểm tra những gì theo thứ tự?

**Đáp án:** Kiểm tra đã chạy `docker compose up -d web` để cập nhật container chưa; xem `docker compose ps`, log và URL/cổng; sau đó kiểm tra bind mount hoặc cache trình duyệt nếu có. Việc build image không tự thay đổi tiến trình trong container đang chạy.

## 11. Ghi nhớ và định hướng vận hành

- **Build cache** tăng tốc bằng cách tái sử dụng các bước phù hợp của Dockerfile; cache hit là hành vi mong đợi khi đầu vào không đổi.
- **Sắp thứ tự Dockerfile theo tần suất thay đổi**: file dependencies trước, mã nguồn thường xuyên sửa sau; dùng `.dockerignore` để giảm context.
- **BuildKit cache mount** tối ưu cache tải package khi một bước `RUN` phải chạy lại; nó khác với layer cache.
- **Sửa code đã COPY vào image → cần build lại và cập nhật container.** Sửa biến runtime hoặc cổng → thường chỉ cần Compose cập nhật container.
- **`docker compose build` không tự triển khai image mới vào container cũ**; dùng `docker compose up -d` sau build hoặc `up -d --build`.
- **`--no-cache` dùng khi có lý do xác định**, còn `--pull` dùng khi muốn kiểm tra cập nhật base image. Không coi `restart` hay `--force-recreate` là thay thế cho build.
- **Cache, image và volume là những tài nguyên khác nhau**. Dọn build cache không cần xóa dữ liệu bền vững của PostgreSQL; khi build image cho nhiều service, tiếp tục tách biệt network, volume, healthcheck và secrets theo chức năng.

### Tài liệu tham khảo chính thức

- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)

Nắm rõ cache và thời điểm rebuild cho phép bạn rút ngắn thời gian phản hồi khi phát triển, đồng thời biết chắc lần kiểm thử tiếp theo đã dùng đúng mã nguồn, đúng image và đúng cấu hình container. Đó là điều kiện quan trọng để mở rộng Compose từ một service demo thành stack nhiều container có thể tái tạo và vận hành đáng tin cậy.
