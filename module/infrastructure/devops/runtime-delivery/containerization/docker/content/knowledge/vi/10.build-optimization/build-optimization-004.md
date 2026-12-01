# Tách cài phụ thuộc khỏi sao chép phần mã thường thay đổi

Trong một dự án Node.js, Python, Go hay Java, mỗi lần sửa một dòng mã ứng dụng có thể khiến Docker tải lại toàn bộ dependency nếu Dockerfile sắp xếp các bước không hợp lý. Với dự án lớn hoặc CI chạy liên tục, việc đó làm tăng thời gian build, lưu lượng mạng và chi phí vận hành. Kỹ thuật quan trọng là **sao chép các file khai báo phụ thuộc trước, cài phụ thuộc, sau đó mới sao chép mã nguồn thường thay đổi**.

Bài này thuộc chương **Tối ưu bản dựng** của mô-đun Docker. Nội dung tập trung vào Dockerfile, cơ chế cache của Docker/BuildKit, file lock, `.dockerignore`, cache mount và các ví dụ thực hành. Mục tiêu là giảm công việc build lặp lại trong khi vẫn kiểm soát tính tái lập và bảo mật chuỗi cung ứng. Tối ưu cache phải dựa vào **đầu vào của từng bước build**, không chỉ vào số lượng dòng trong Dockerfile.

## 1. Bài toán: tại sao sửa mã nguồn lại cài lại dependency?

Giả sử dự án có cấu trúc:

```text
shop-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── server.js
└── src/
    ├── products.js
    └── orders.js
```

Một Dockerfile đơn giản thường được viết như sau:

```dockerfile
FROM node:24-alpine
WORKDIR /app

COPY . .
RUN npm ci --omit=dev

CMD ["node", "server.js"]
```

Nếu `server.js` thay đổi, bước `COPY . .` nhận đầu vào khác. Kết quả của bước này không còn trùng với cache trước đó, nên bước `RUN npm ci --omit=dev` phía sau cũng cần được thực hiện lại. Điều này xảy ra ngay cả khi `package.json` và `package-lock.json` không đổi, tức **tập dependency mong muốn vẫn như cũ**.

Tổ chức lại:

```dockerfile
FROM node:24-alpine
WORKDIR /app

# Chỉ sao chép thông tin dependency trước.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Mã nguồn ứng dụng được sao chép sau bước cài dependency.
COPY . .

CMD ["node", "server.js"]
```

Khi chỉ sửa `server.js` hoặc `src/orders.js`, Docker vẫn có thể **tái sử dụng kết quả cài dependency** vì các đầu vào của `COPY package.json package-lock.json ./` và `RUN npm ci --omit=dev` không đổi. Bước `COPY . .` sau đó cùng các bước phụ thuộc vào mã nguồn sẽ chạy lại.

Hai Dockerfile có thể tạo ứng dụng có hành vi tương đương, nhưng thời gian build khi sửa mã khác nhau rõ rệt.

## 2. Cơ chế cache: vì sao thứ tự chỉ thị ảnh hưởng đến tốc độ?

BuildKit tạo đồ thị các bước build, theo dõi đầu vào và có thể tái sử dụng kết quả đã tính trước. Với một chuỗi Dockerfile tuyến tính, kết quả của bước trước là đầu vào của bước sau. Khi một bước thay đổi, các bước phụ thuộc phía sau có thể bị mất cache.

```mermaid
flowchart TD
    subgraph BAD["Thứ tự chưa tối ưu"]
        B1["FROM base image"] --> B2["COPY toàn bộ mã + manifest"]
        B2 --> B3["RUN cài dependency"]
        B3 --> B4["RUN build ứng dụng"]
    end
    subgraph GOOD["Thứ tự tối ưu"]
        G1["FROM base image"] --> G2["COPY manifest + lockfile"]
        G2 --> G3["RUN cài dependency"]
        G3 --> G4["COPY mã ứng dụng"]
        G4 --> G5["RUN build ứng dụng"]
    end
    C["Sửa một file mã nguồn"] -.-> B2
    C -.-> G4
```

### Cache key được xác định từ những gì?

Có thể hình dung BuildKit cần kiểm tra kết quả của **chỉ thị**, **cấu hình build**, **đầu vào trực tiếp** và **các bước phụ thuộc** trước đó. Một số điểm thực tế:

| Chỉ thị hoặc đầu vào | Tác động thường gặp đối với cache |
| --- | --- |
| `FROM node:24-alpine` | Base image quyết định các lớp nền; base được cập nhật có thể thay đổi kết quả của các bước sau |
| `COPY package.json package-lock.json ./` | Nội dung/metadata liên quan của những file được sao chép tham gia xác định cache; sửa lockfile thường làm mất cache tại bước này |
| `RUN npm ci --omit=dev` | Có thể dùng lại kết quả khi lệnh và trạng thái đầu vào tương ứng còn khớp |
| `COPY . .` | Có thể mất cache khi một file trong build context được sao chép thay đổi |
| `RUN npm run build` | Phụ thuộc vào mã nguồn và các bước trước; khi mã thay đổi, thông thường phải build ứng dụng lại |
| `ARG`, `ENV`, cấu hình platform | Giá trị được sử dụng và phạm vi ảnh hưởng có thể thay đổi cache của những bước phụ thuộc |
| `.dockerignore` | Giảm tập file được gửi và đưa vào `COPY`, tránh thay đổi không liên quan làm mất cache |

**Không nên diễn giải quy tắc cache thành “mỗi lệnh Dockerfile chắc chắn tạo một layer”**. Một số chỉ thị thay đổi metadata, BuildKit có thể tối ưu đồ thị build, và cache của các thao tác như mount/bind có chi tiết riêng. Điều cốt lõi là **đầu vào của bước cài dependency phải được tách khỏi mã nguồn thay đổi thường xuyên**.

Docker cũng không kiểm tra máy chủ npm/PyPI/Maven theo thời gian thực mỗi khi tìm cache cho một `RUN`. Nếu cache của `RUN npm ci` còn hợp lệ, bước đó có thể được tái sử dụng dù registry đã có gói mới. Việc cập nhật dependency phải được quản lý bằng lockfile, chính sách cập nhật base image và quy trình rebuild có chủ đích.

### Mtime có phải yếu tố quyết định?

Với kiểm tra cache cho `ADD`/`COPY` thông thường, **chỉ thay đổi thời gian sửa file (mtime) không nhất thiết làm cache bị vô hiệu hóa**; BuildKit quan tâm đến dữ liệu và metadata có liên quan của đầu vào. Vì vậy nên kiểm thử bằng **thay đổi thực sự về nội dung**, không dùng `touch` đơn thuần làm phép thử chính để chứng minh cache hoạt động.

## 3. Quy tắc sắp xếp Dockerfile

Một thứ tự thường hữu ích:

1. **Chọn base image phù hợp** và đặt những thiết lập ít thay đổi.
2. **Sao chép file khai báo dependency và lockfile**, cùng các file cấu hình thực sự ảnh hưởng tới việc cài dependency.
3. **Chạy lệnh cài dependency**; có thể dùng BuildKit cache mount để lưu cache tải gói.
4. **Sao chép mã nguồn ứng dụng và asset** thay đổi thường xuyên.
5. **Compile/build/test** các artifact phụ thuộc mã nguồn.
6. **Đóng gói runtime image** với đúng artifact và dependency cần thiết, nếu dùng multi-stage build.

Đây là nguyên tắc **đưa các bước ổn định lên trước các bước thay đổi thường xuyên**, miễn là thứ tự đó vẫn đúng về mặt dependency.

Ví dụ với Node:

```text
package.json + package-lock.json  ──► npm ci ──► node_modules
                                                        │
server.js + src/ + assets/  ────────────────────────────┼──► build/run
```

Nếu file cấu hình build hay mã sinh code là đầu vào cần thiết của bước cài dependency, phải đưa đúng file đó vào trước `RUN`. Mục tiêu không phải “cố giữ cache bằng mọi giá”, mà là **cache hợp lệ** khi đầu vào thực sự không đổi.

## 4. Lab thực hành Node.js: quan sát cache trước và sau khi sửa mã

Phòng lab dùng Node.js và Express để thể hiện cài package từ npm. Cần Docker Engine hỗ trợ BuildKit và khả năng truy cập npm registry. Để chạy các lệnh tạo dự án phía dưới, máy phát triển cần có Node.js/npm; nếu không có, có thể tạo file dự án trong container Node và chép kết quả ra host bằng cơ chế phù hợp.

### Bước 1. Tạo dự án và lockfile

Trong một thư mục mới tên `cache-lab`:

```bash
mkdir cache-lab
cd cache-lab
npm init -y
npm install express@5 --save-exact
```

Lệnh `npm install` tạo/cập nhật `package.json` và `package-lock.json`. **Giữ cả hai file** trong repository. File lock ghi các phiên bản đã được phân giải, giúp `npm ci` cài một tập phụ thuộc nhất quán khi các điều kiện thực thi phù hợp.

Tạo `server.js`:

```javascript
const express = require("express");
const app = express();

app.get("/healthz", (req, res) => {
  res.json({ status: "ok", version: "v1" });
});

app.listen(3000, "0.0.0.0", () => {
  console.log("listening on port 3000");
});
```

Đây là một HTTP API tối giản. Phần dependency là Express, còn `server.js` là mã ứng dụng mà ta sẽ thay đổi để kiểm tra hành vi cache.

### Bước 2. Tạo `.dockerignore`

```dockerignore
node_modules
.git
.env
.env.*
.npmrc
coverage
dist
tmp
*.log
npm-debug.log*
```

Lý do:

- `node_modules` trên máy phát triển có thể khác OS/CPU với image đang build. Nó còn làm context lớn, đưa package không mong muốn vào image và làm cache `COPY . .` thay đổi vì hoạt động của npm ở host.
- `.git`, log, coverage và file build tạm thường **không phải đầu vào** của runtime image trong ví dụ này.
- `.env` có thể chứa bí mật. Không nên đưa secret vào image bằng `COPY`; dùng cơ chế secret/config phù hợp khi triển khai.

Không đặt `package-lock.json` vào `.dockerignore` trong lab này, vì Dockerfile cần file đó để chạy `npm ci`.

### Bước 3. Viết Dockerfile với cache dependency

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app

# Khi package manifest/lock không đổi, có thể tái sử dụng bước cài.
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

# Mã nguồn thay đổi thường xuyên chỉ vào sau dependency.
COPY . .

EXPOSE 3000
USER node
CMD ["node", "server.js"]
```

Trong lab đơn giản, Express là runtime dependency nên `npm ci --omit=dev` là phù hợp. Với dự án cần TypeScript, bundler hoặc công cụ build trong `devDependencies`, bước **build stage** phải cài các dependency cần cho build; không nên áp dụng `--omit=dev` một cách máy móc rồi mong lệnh `npm run build` hoạt động.

`RUN --mount=type=cache,target=/root/.npm` dùng **BuildKit cache mount** để tái sử dụng nội dung npm tải về. Nó bổ sung cho cache kết quả `RUN`, không thay thế cơ chế tách dependency layer. Chúng ta sẽ phân biệt hai loại cache ở phần sau.

### Bước 4. Build lần đầu

```bash
docker build --progress=plain -t cache-lab:1.0 .
```

Lần build đầu tiên thông thường phải tải base image (nếu chưa có), gửi những file không bị ignore, chạy `npm ci` và lưu kết quả. Thời gian cụ thể phụ thuộc tốc độ mạng, tình trạng cache, kiến trúc CPU và số dependency.

Chạy thử:

```bash
docker run --rm -p 127.0.0.1:18080:3000 cache-lab:1.0
```

Trong terminal khác:

```bash
curl http://127.0.0.1:18080/healthz
```

Kết quả ví dụ:

```json
{"status":"ok","version":"v1"}
```

Để tiếp tục, dừng container thử bằng `Ctrl+C` tại terminal đang chạy.

### Bước 5. Chỉ sửa mã ứng dụng và build lại

Trong `server.js`, đổi `version: "v1"` thành `version: "v2"`; **không sửa `package.json` hoặc `package-lock.json`**.

Chạy lại:

```bash
docker build --progress=plain -t cache-lab:1.0 .
```

Khi cache còn tồn tại và các đầu vào liên quan không đổi, trong log BuildKit có thể thấy:

```text
... COPY package.json package-lock.json ./
... CACHED
... RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
... CACHED
... COPY . .
... DONE
```

Đây là **hình dạng log minh họa**, không phải output cố định theo số thứ tự hoặc phiên bản Docker. Điểm cần xác nhận là bước **cài dependency không chạy lại**, trong khi bước sao chép mã nguồn có kết quả mới.

Chạy thử lại image mới để thấy `version` đã đổi:

```bash
docker run --rm -p 127.0.0.1:18080:3000 cache-lab:1.0
```

Gọi endpoint ở terminal khác rồi dừng container khi kiểm tra xong.

### Bước 6. Đổi dependency và quan sát mất cache đúng chỗ

Khi **cố ý cập nhật dependency**:

```bash
# Ví dụ thêm middleware vào dependency của dự án:
npm install cors@2 --save-exact
docker build --progress=plain -t cache-lab:1.0 .
```

Lúc này `package.json` và `package-lock.json` thay đổi. Bước `COPY` hai file đó bị vô hiệu hóa cache; `RUN npm ci --omit=dev` **phải thực hiện lại** để cập nhật `node_modules`. Đây là mất cache **đúng**, vì đầu vào dependency đã đổi.

Nếu đã dùng BuildKit cache mount, npm có thể tái sử dụng package tarball từng tải; công việc cài và tạo `node_modules` vẫn phải chạy lại. Không xem `CACHED` là mục tiêu bất biến: **cache phải bị vô hiệu hóa khi cần**.

### Bước 7. Dọn đối tượng của lab khi không cần

```bash
# Chỉ xóa image do chính bài thực hành tạo:
docker image rm cache-lab:1.0
```

Lệnh chỉ nên chạy khi không còn container tham chiếu đến image này và bạn không cần giữ artifact. Không cần xóa toàn bộ BuildKit cache hoặc sử dụng `docker system prune` để hoàn thành lab.

## 5. Hai loại cache phải phân biệt: instruction/layer cache và cache mount

Đây là điểm cốt lõi khi dùng BuildKit:

| Khía cạnh | Cache kết quả của bước build | Cache mount `RUN --mount=type=cache` |
| --- | --- | --- |
| Đối tượng tái sử dụng | Kết quả của một bước build khi đầu vào/command còn phù hợp | Dữ liệu lưu bên trong thư mục cache giữa các lần thực thi lệnh |
| Ví dụ | `RUN npm ci` được báo `CACHED`, không thực thi lại | Npm chạy lại nhưng tìm được gói đã tải trong `/root/.npm` |
| Khi mã nguồn đổi sau dependency | Thường tái sử dụng bước cài nếu manifest/lock không đổi | Không nhất thiết cần vì `RUN` không chạy lại |
| Khi lockfile đổi | Bước cài cần thực thi lại | Có thể giảm tải mạng bằng những gói còn trong cache download |
| Có phải nội dung runtime image? | Kết quả file được ghi vào layer của stage tương ứng | **Không** tự trở thành nội dung image chỉ vì tồn tại trong cache mount |
| Có đảm bảo luôn tồn tại? | Không; có thể bị GC, prune hoặc không được chia sẻ giữa builder | Không; nội dung có thể bị dọn, không được coi là nguồn dữ liệu bắt buộc |

Ví dụ:

```dockerfile
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

Khi lệnh **phải chạy lại**, cache mount tăng cơ hội tái sử dụng các gói đã tải. Nhưng nếu mọi đầu vào vẫn khớp và cache bước build được giữ lại, BuildKit có thể bỏ qua hoàn toàn lệnh `npm ci`.

**Không dùng cache mount như nơi lưu artifact duy nhất.** Nếu ứng dụng cần một thư viện lúc chạy, thư viện phải được cài vào filesystem của stage và được đưa tới runtime image đúng cách; nội dung trong `/root/.npm` chỉ là cache của trình quản lý gói.

### Chọn đúng đích cache cho công cụ

| Công cụ | Vị trí cache mount thường dùng | Điều vẫn phải đưa vào image |
| --- | --- | --- |
| npm | `/root/.npm` khi cài dưới root ở build stage | `node_modules` hoặc artifact được build |
| pip | `/root/.cache/pip` khi pip dùng cache này | Package đã cài vào môi trường Python/runtime |
| Go | `/go/pkg/mod` cho module download; `/root/.cache/go-build` cho build cache | Binary build cuối cùng |
| Maven | `/root/.m2` | JAR/WAR hoặc artifact build cần chạy |
| Gradle | `/root/.gradle` | Artifact đã build và runtime dependency cần thiết |

Các đường dẫn phụ thuộc image, user và cấu hình package manager; nếu chuyển sang user khác ở build stage, cần điều chỉnh ownership/quyền và vị trí cache tương ứng.

## 6. `.dockerignore`: giảm context và tránh invalidation không liên quan

Build context là tập file được gửi/cung cấp cho builder theo cách gọi build. Với `COPY . .`, một file log mới, file cache ở máy phát triển hoặc thư mục `node_modules` thay đổi có thể khiến bước `COPY` phải tạo lại kết quả dù mã nguồn ứng dụng không đổi.

Một `.dockerignore` hợp lý giúp:

- Loại file không tham gia build, rút gọn build context và thời gian truyền tới remote builder.
- Tránh cache bị vô hiệu hóa vì file tạm, log, kết quả test hoặc thư mục dependency của host thay đổi.
- Giảm nguy cơ vô tình sao chép `.env`, file khóa riêng hoặc dữ liệu nhạy cảm vào image khi dùng `COPY . .`.
- Tránh lấy nhầm artifact OS/CPU từ host, nhất là các thư viện native nằm trong `node_modules`.

Ví dụ cấu hình cho Node:

```dockerignore
.git
node_modules
coverage
dist
*.log
.env
.env.*
.npmrc
.npm
tmp
```

Tuy nhiên, `.dockerignore` **không phải công cụ thay thế việc kiểm soát secret**. Nếu một bước build thật sự cần token để tải package private, dùng BuildKit secret mount/SSH mount với phạm vi truy cập phù hợp, thay vì `ARG SECRET=...` hoặc `COPY .npmrc` chứa token vào image.

**Cẩn thận với ignore quá rộng:** nếu bạn ignore `package-lock.json`, `COPY package.json package-lock.json ./` có thể thất bại vì thiếu file. Nếu ignore thư mục chứa file cấu hình cần cho build, image cũng có thể thiếu nội dung. Quy tắc ignore phải khớp đúng đầu vào của Dockerfile.

### Thêm file mới có làm dependency layer mất cache?

Với Dockerfile đã tối ưu:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
```

Thêm `src/new-feature.js` hoặc đổi `README.md` (nếu không bị ignore) có thể làm `COPY . .` mất cache, nhưng **không làm các bước trước đó mất cache**, miễn là input/cache khác không thay đổi. Nếu `README.md` không cần thiết trong image, hãy ignore nó hoặc sao chép có chọn lọc để tránh gây build lại các bước phía sau.

## 7. Pattern tương ứng trong Python, Go và Java

Nguyên lý giống nhau nhưng **file khai báo phụ thuộc và lệnh cài** thay đổi theo hệ sinh thái.

| Hệ sinh thái | File đầu vào dependency thường gặp | Bước chuẩn bị/cài dependency | Mã sao chép sau |
| --- | --- | --- | --- |
| Node.js/npm | `package.json`, `package-lock.json` | `npm ci` | `server.js`, `src/`, `public/` |
| Python/pip | `requirements.txt` hoặc manifest/lock tương ứng | `pip install -r requirements.txt` | `src/`, `app/` |
| Go | `go.mod`, `go.sum` | `go mod download` | `cmd/`, `internal/`, `pkg/` |
| Java/Maven | `pom.xml` và POM của module liên quan | `mvn dependency:go-offline` (khi phù hợp) | `src/` |
| Java/Gradle | `settings.gradle*`, `build.gradle*`, version catalog, lockfile | Bước resolve dependency phù hợp dự án | `src/` |

Không sao chép thiếu file chỉ để giữ cache. Một monorepo có nhiều package, lockfile, workspace hoặc project reference có thể cần thêm **manifest của từng package** trước khi cài dependency. Bước cài chỉ được cache hợp lệ nếu các file ảnh hưởng tới đồ thị dependency được xem là đầu vào.

### 7.1. Python với `requirements.txt`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-input -r requirements.txt

COPY src/ ./src/
CMD ["python", "src/app.py"]
```

Khi chỉ sửa `src/app.py`, bước `pip install` thường vẫn được cache. Khi `requirements.txt` đổi, bước đó chạy lại và cache tải gói có thể giúp giảm thời gian.

Điều kiện thực tế:

- `requirements.txt` cần được quản lý phiên bản; chỉ ghi tên gói không pin phiên bản khiến khả năng tái lập kém hơn lockfile chuẩn.
- Nếu dùng công cụ như Poetry/uv/pip-tools, hãy sao chép **cả manifest lẫn lockfile và file cấu hình resolve liên quan**.
- Với Python package local hoặc dependency khai báo từ mã nguồn của dự án, việc cài package có thể **thực sự phụ thuộc mã ứng dụng**. Khi đó phải điều chỉnh Dockerfile để đúng dependency graph, thay vì cố định bước cài ở trước mọi `COPY`.
- Không ghép `pip install --no-cache-dir` với cache mount nếu mục tiêu là tận dụng cache tải gói của pip; `--no-cache-dir` vô hiệu hóa cơ chế cache nội bộ đó.

### 7.2. Go với `go.mod` và `go.sum`

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build

WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

`go mod download` có thể được cache khi chỉ sửa mã trong `cmd/`, `internal/`. Build cache của Go giúp tái sử dụng kết quả biên dịch không thay đổi. Để ra image runtime hoàn chỉnh, dự án cần thêm final stage và những runtime asset/thư viện phù hợp.

Nếu dự án dùng `go.work`, local `replace`, module trong monorepo hoặc file generate code có ảnh hưởng đến dependency, cần sao chép đủ thông tin cấu hình trước bước resolve. Một ví dụ một module không thể tự động áp dụng nguyên xi cho mọi Go workspace.

### 7.3. Maven với `pom.xml`

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /project

COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B dependency:go-offline

COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -DskipTests package
```

Pattern giúp Maven cố gắng tải dependency/plugin theo thông tin trong POM trước khi mã nguồn thay đổi. Tuy nhiên, `dependency:go-offline` **không bảo đảm 100% tất cả dependency động, plugin và artifact phát sinh khi chạy goal đều đã tải**. Multi-module project có thể cần POM của các module con và các file cấu hình khác; cài đặt offline cũng có thể thất bại nếu dependency chưa được resolve.

Với Gradle, các file như `settings.gradle`, `build.gradle`, `gradle/libs.versions.toml`, lockfile và cấu hình plugin có thể cùng quyết định dependency; hãy xác định đúng input theo project thật. Không nên thiết kế bước “download dependency” chỉ để tạo layer nếu bước đó vô tình chạy cả tác vụ build hoặc yêu cầu mã nguồn chưa được COPY.

## 8. Multi-stage build: giữ cache build và giữ runtime image gọn

Khi ứng dụng cần compiler, TypeScript, bundler hoặc công cụ test chỉ lúc build, **multi-stage build** giúp tách dependency cần cho build khỏi dependency cần cho runtime.

Ví dụ dưới là **mẫu cho dự án Node có `npm run build` tạo ra `dist/server.js`**, khác với phòng lab Express `server.js` trực tiếp ở mục 4:

```dockerfile
# syntax=docker/dockerfile:1

# Stage build: cần cả devDependencies cho compiler/bundler.
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

# Stage riêng: chỉ cài dependency cần khi chạy.
FROM node:24-alpine AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

# Stage runtime: chỉ mang artifact và runtime dependency.
FROM node:24-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps --chown=node:node /app/node_modules/ ./node_modules/
COPY --from=build --chown=node:node /app/dist/ ./dist/
COPY --chown=node:node package.json ./
USER node
CMD ["node", "dist/server.js"]
```

Các đặc điểm:

- Stage `build` chỉ mất cache của bước cài khi manifest/lockfile hoặc các đầu vào trước nó thay đổi; khi chỉ đổi `src/`, bước `COPY . .` và `npm run build` cần chạy lại.
- Stage `prod-deps` chỉ quan tâm dependency đầu vào và có thể tiếp tục được tái sử dụng khi mã nguồn đổi.
- Stage `runtime` không mang compiler, devDependencies và toàn bộ mã nguồn build nếu không cần thiết.
- Dùng cùng hệ nền tảng Node/Alpine giữa những stage giúp tránh một số lỗi với native modules. Với native dependency, còn cần xét ABI, kiến trúc CPU, môi trường build và runtime thực tế.
- Cần sao chép thêm runtime assets, migrations hoặc file cấu hình cần thiết nếu ứng dụng sử dụng chúng; ví dụ chỉ minh họa core pattern.

**Không mặc định multi-stage sẽ nhanh hơn mọi build**. Nó thường giúp kiểm soát kích thước và nội dung runtime image; thời gian build vẫn phụ thuộc số stage, cache hit, khối lượng compile và khả năng chia sẻ dữ liệu giữa các stage.

## 9. Cache BuildKit trong CI và remote builder

Cache local của một máy phát triển có thể tồn tại giữa nhiều lần build. Nhưng runner CI mới được tạo cho mỗi job thường **không có cache từ job trước**; Dockerfile đã tách dependency đúng vẫn có thể phải cài lại từ đầu nếu không mang cache sang.

Với Buildx và registry hỗ trợ, có thể dùng **external cache**:

```bash
# Thay toàn bộ tên registry/repository bằng nơi bạn có quyền push.
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:1.0 \
  --push .
```

Ý nghĩa:

- `--cache-from`: cố gắng nhập cache từng lưu ở registry.
- `--cache-to`: xuất cache mới sau build để job sau có thể tái sử dụng.
- `mode=max`: có thể lưu thêm cache của các stage trung gian, hữu ích với multi-stage build nhưng cũng cần cân nhắc dung lượng và quyền truy cập.

Ví dụ yêu cầu Buildx builder/driver hỗ trợ registry cache exporter, quyền push/pull, kết nối registry và cấu hình xác thực phù hợp. Lần chạy đầu khi chưa có cache vẫn phải build; cache được phát huy ở những lần chạy tiếp theo.

**Bảo mật CI:** remote cache có thể chứa kết quả build hoặc thông tin nhạy cảm nếu Dockerfile từng đưa secret vào layer. Hãy dùng BuildKit secret mounts cho thông tin xác thực, hạn chế những người có thể đọc cache và đừng xuất cache private lên registry công khai. Cache export không phải cơ chế phân phối secret an toàn.

### Chỉ định BuildKit secret đúng cách

Nếu cần `.npmrc` chứa token để tải private package, mẫu minh họa:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Build:

```bash
# .npmrc được cấp qua secret mount, không COPY vào image.
docker buildx build \
  --secret id=npmrc,src=.npmrc \
  -t private-app:local \
  --load .
```

Trong `.dockerignore` vẫn nên ignore `.npmrc` chứa secret để tránh `COPY . .` sao chép nó. Nên dùng token có quyền tối thiểu, xử lý log cẩn thận và nhớ rằng nội dung secret **không tự trở thành yếu tố vô hiệu hóa cache**; khi quyền/trạng thái gói thay đổi, cần có kế hoạch cập nhật cache phù hợp.

## 10. Những trường hợp tách dependency không đơn giản

Không phải dự án nào cũng chỉ có một file lock ở root:

| Trường hợp | Điều ảnh hưởng cache và dependency | Cách xử lý |
| --- | --- | --- |
| **Monorepo Node workspaces** | Lockfile root, `package.json` từng workspace, cấu hình package manager | COPY đủ các manifest trước bước install; dùng công cụ prune/deploy workspace khi phù hợp |
| **Private package** | Registry credentials, cấu hình `.npmrc`/pip index/Maven settings | Cấp secrets qua BuildKit; xác định file cấu hình cần tham gia cache |
| **Package local/file dependency** | Package tham chiếu mã nguồn/thư mục nội bộ | COPY các package local cần thiết trước lệnh cài, chấp nhận invalidation hợp lệ |
| **Generated code/schema** | Plugin hoặc file sinh mã có thể được dùng khi resolve/build | Đặt bước generate và input đúng vị trí, không giả định chỉ lockfile ảnh hưởng |
| **Native dependencies** | Node/Python wheel/Go CGO phụ thuộc CPU/OS/libc | Build và lưu cache theo nền tảng tương ứng; kiểm thử runtime binary |
| **Thay đổi base image** | ABI, package manager, security patches và cache của layer nền | Rebuild/kiểm thử có chủ đích; không giữ cache cũ bằng cách bỏ qua bản vá |
| **Build ARG tác động install** | Registry URL, proxy, feature flag, env cần cho dependency | Đặt ARG/ENV sát nơi dùng và xem chúng là đầu vào thật |
| **Nguồn dependency thay đổi mà lock không đổi** | Registry/proxy hoặc artifact từ URL không bất biến | Kiểm soát checksum/digest và nguồn; có kế hoạch ép rebuild khi cần |

Ví dụ Node workspace có `packages/web/package.json` và `packages/shared/package.json`. Nếu chỉ COPY root `package.json` và root lockfile trước `npm ci`, có thể thiếu manifest của workspace hoặc làm kết quả install không đúng. Khi đó nên bố trí cấu trúc COPY theo dependency của workspace, chẳng hạn:

```dockerfile
# Sơ đồ minh họa; cần điều chỉnh theo cấu trúc monorepo thực tế.
COPY package.json package-lock.json ./
COPY packages/web/package.json ./packages/web/package.json
COPY packages/shared/package.json ./packages/shared/package.json
RUN npm ci
COPY . .
```

Không nên tự động sao chép **tất cả** thư mục workspace trước khi install vì điều đó lại đưa mã thường xuyên thay đổi vào cache key. Nhưng nếu package manager thực sự yêu cầu code hoặc build script của package local trong giai đoạn install, phải cung cấp input đó để build đúng.

## 11. Chẩn đoán cache miss theo từng bước

Khi `npm ci`, `pip install` hoặc `go mod download` bị chạy lại ngoài dự kiến, kiểm tra theo thứ tự:

1. **Đọc log BuildKit:** build với `--progress=plain` để xem bước nào được báo `CACHED`, bước nào thực thi.
2. **So sánh Dockerfile:** `COPY . .` có nằm trước lệnh cài dependency không? Có `ARG`, `ENV`, `RUN` hoặc bước khác làm thay đổi đầu vào trước install không?
3. **Kiểm tra manifest và lockfile:** có file nào bị cập nhật tự động khi build hoặc khi cài ở host không? Có thay đổi phiên bản package manager không?
4. **Kiểm tra build context và `.dockerignore`:** có file tạm, log, node_modules hoặc artifact sinh trong quá trình build bị COPY vào không?
5. **Kiểm tra builder/cache:** có đổi builder, xóa cache, chạy trên CI runner mới, dùng `--no-cache` hoặc không nhập external cache không?
6. **Kiểm tra base image và platform:** có bật `--pull`, đổi digest, đổi kiến trúc CPU, Dockerfile syntax/frontend hoặc dependency platform không?
7. **Kiểm tra cache mount:** nếu RUN phải chạy lại, package manager có tận dụng thư mục cache đúng quyền và đúng đường dẫn không?

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Sửa một file JS là `npm ci` chạy lại | `COPY . .` đặt trước bước install | COPY manifest/lockfile trước RUN; COPY mã sau |
| Chỉ thêm log ở host mà build phải compile lại | `COPY . .` bao gồm file log | Bổ sung `.dockerignore` hoặc COPY có chọn lọc |
| Docker báo không có `package-lock.json` | File chưa tạo, nằm sai context hoặc bị ignore | Dùng đúng build context, commit lockfile, sửa ignore |
| `npm ci` báo lockfile không đồng bộ | `package.json` và `package-lock.json` lệch | Cập nhật lockfile bằng công cụ quản lý gói rồi commit |
| Local build nhanh, CI luôn cài lại | Runner/cache bị tạo mới mỗi job | Cấu hình external cache phù hợp CI |
| Có cache mount nhưng `npm ci` vẫn chạy | Cache mount **không** thay instruction cache | Kiểm tra vì sao COPY/RUN bị invalidated; cache mount chỉ giúp tải gói |
| npm tải lại package dù có cache mount | Cache dir/user khác, cache bị GC, thay builder hoặc cấu hình registry | Xem cache path/quyền, builder, mạng và khả năng giữ cache |
| Đổi dependency nhưng build vẫn `CACHED` | Lockfile/manifests chưa phản ánh thay đổi hoặc bước không phụ thuộc file thực | Xác minh input Dockerfile và cách cập nhật dependency |
| Build dùng package cũ dù registry đã có bản mới | Cache hợp lệ và/hoặc lockfile cố định phiên bản cũ | Cập nhật lockfile/base image theo quy trình, rebuild có kiểm soát |
| Image nhỏ nhưng build vẫn chậm | Bước test/compile nặng, cache không được chia sẻ hoặc context quá lớn | Đo từng bước, cấu hình cache tương ứng, tối ưu dependency graph |
| Build chạy sai trên ARM64 | Native dependency/cache được tạo cho AMD64, hoặc image thiếu platform phù hợp | Build/test theo platform, dùng image multi-platform phù hợp |

### Đọc log để phân biệt mất cache đúng và mất cache sai

Giả sử hai lần build có các sự kiện:

| Thay đổi | `COPY manifest + lock` | `RUN install` | `COPY src` | `RUN compile` |
| --- | --- | --- | --- | --- |
| Không thay đổi đầu vào | Cache hit | Cache hit | Cache hit | Cache hit |
| Sửa `src/handler.js` | Cache hit | Cache hit | Cache miss | Cache miss |
| Đổi `package-lock.json` | Cache miss | Cache miss | Có thể chạy lại do phụ thuộc layer trước | Có thể chạy lại |
| Đổi base image digest | Có thể phải tính lại | Có thể chạy lại | Có thể chạy lại | Có thể chạy lại |

Bảng là **mô hình suy luận với một Dockerfile tuyến tính và cache có sẵn**, không phải lời hứa cứng cho mọi BuildKit build. Multi-stage và tối ưu đồ thị build có thể tái sử dụng một số nhánh độc lập.

## 12. Đánh giá hiệu quả: đo thay vì phỏng đoán

Một thay đổi Dockerfile có ích khi nó giảm thời gian build **trong kịch bản thường xảy ra**, chứ không chỉ làm log đẹp.

Thiết kế phép đo:

1. **Build lần đầu với cache lạnh** trên builder đã xác định; ghi nhận thời gian, kết quả và các bước nặng.
2. **Build lại không đổi file**; xác nhận các bước có thể cache được.
3. **Chỉ thay đổi một file mã nguồn** và build lại; kiểm tra bước install có bị chạy lại không.
4. **Chỉ thay đổi lockfile một cách hợp lệ**; bảo đảm bước install thực sự cập nhật.
5. **Chạy cùng kịch bản trong CI**; nếu runner mới, xác minh external cache được nhập/xuất chính xác.
6. **Kiểm tra image runtime** về kích thước, nội dung, user, secret và hành vi ứng dụng; tốc độ build không phải tiêu chí duy nhất.

Gợi ý công cụ:

```bash
docker build --progress=plain -t cache-lab:1.0 .

# Nếu Buildx builder đang dùng có hỗ trợ:
docker buildx du

# Quan sát lịch sử image đã build:
docker image history cache-lab:1.0
```

`docker buildx du` giúp quan sát dung lượng cache của builder (tùy phiên bản/driver), còn `docker image history` cho thấy lịch sử image. **Không lệnh nào tự chứng minh ứng dụng chạy đúng**; vẫn cần smoke test và kiểm tra nghiệp vụ.

### Cần thận trọng với `--no-cache`

```bash
docker build --no-cache --progress=plain -t cache-lab:1.0 .
```

`--no-cache` buộc các bước build phải tính lại thay vì sử dụng instruction cache thông thường. Nó hữu ích khi muốn xác minh khả năng build sạch hoặc buộc tái thực thi các bước, nhưng không phải cách tối ưu thời gian build hằng ngày. Ngoài ra, cần phân biệt việc bỏ qua instruction cache với trạng thái cache mount, local registry data và việc cập nhật base image (có thể cần `--pull` để yêu cầu kiểm tra base mới).

Trong CI/CD, nên có lịch cập nhật dependency và base image theo chính sách bảo mật thay vì **giữ cache lâu vô hạn** nhằm tiết kiệm vài phút.

## 13. Những điểm phải giữ đúng khi tối ưu

| Mục tiêu | Làm đúng | Tránh |
| --- | --- | --- |
| **Build nhanh** | Tách manifest/lockfile khỏi mã nguồn, đặt bước ổn định trước | `COPY . .` trước install khi không cần |
| **Cache đúng** | Xác định tất cả input ảnh hưởng dependency | Cố giấu file đầu vào khỏi cache key |
| **Tái lập** | Commit lockfile, dùng lệnh install có tính xác định, ghi nhận image digest | Phụ thuộc phiên bản trôi nổi, chỉ dùng tag `latest` cho phát hành quan trọng |
| **Image gọn** | Multi-stage, copy artifact/runtime dependency cần thiết | Mang compiler và dev tools vào runtime image không cần thiết |
| **Bảo mật** | Ignore file nhạy cảm, dùng secret mount, kiểm soát quyền remote cache | Dùng `ARG` hoặc `COPY` để nhúng token vào layer |
| **Tương thích** | Build/test theo OS/CPU, quản lý native dependency | Tái sử dụng artifact sai platform |
| **Vận hành CI** | Import/export cache giữa những runner khi phù hợp | Giả định runner mới luôn có cache máy trước |
| **Chất lượng** | Đo build + test, cập nhật dependency theo lịch | Đánh đổi việc nhận bản vá bảo mật lấy một cache hit |

Các file lock rất quan trọng nhưng không tự bảo đảm build có thể tái lập hoàn toàn: còn phụ thuộc base image, registry, package manager, môi trường, build args, các nguồn artifact và cách truy cập dependency. Ghim phiên bản cần được kết hợp với quy trình kiểm thử và cập nhật an toàn.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao Dockerfile có `COPY . .` trước `RUN npm ci` thường khiến bước cài dependency chạy lại sau mỗi lần sửa `server.js`?

**Câu 2.** Hãy sắp xếp bốn bước `COPY . .`, `RUN npm ci`, `COPY package.json package-lock.json ./` và `RUN npm run build` theo thứ tự giúp cache dependency tốt hơn.

**Câu 3.** Dự án cập nhật `package-lock.json` nhưng không sửa mã nguồn. Có nên tái sử dụng layer `npm ci` cũ không? Vì sao?

**Câu 4.** Hai khái niệm cache bước `RUN` và cache mount `/root/.npm` khác nhau thế nào?

**Câu 5.** Vì sao nên ignore `node_modules` từ host khi build image Linux trên máy phát triển?

**Câu 6.** Một dự án Python có `requirements.txt` và `src/app.py`. Hãy viết thứ tự COPY/RUN để chỉ sửa `app.py` không buộc cài lại package.

**Câu 7.** Đội CI dùng runner mới mỗi job. Dockerfile đã tối ưu nhưng không có cache hit giữa các pipeline. Hướng xử lý nào khả thi?

**Câu 8.** Trong Node multi-stage build, khi nào cần `npm ci` với devDependencies, khi nào chỉ cần production dependencies?

**Câu 9.** Vì sao `--no-cache` không nên được bật mặc định cho mọi build nếu mục tiêu là tối ưu tốc độ? Khi nào nó vẫn hữu ích?

**Câu 10.** Ứng dụng dùng private npm package. Có nên `COPY .npmrc` chứa token vào image để tăng tốc cài package không? Cách nào phù hợp hơn?

**Câu 11.** Một monorepo có lockfile root và hai workspace `web`, `shared`. Chỉ COPY lockfile root trước `npm ci` có luôn đủ không?

**Câu 12.** Làm thế nào kiểm tra thực nghiệm rằng sửa mã nguồn không làm cài lại dependency?

### Gợi ý đáp án

1. `COPY . .` phụ thuộc nội dung nhiều file; khi mã nguồn đổi, kết quả bước COPY đổi và `RUN` phía sau không còn khớp cache.
2. `COPY package.json package-lock.json ./` → `RUN npm ci` → `COPY . .` → `RUN npm run build` (đồng thời chuẩn bị `WORKDIR` và base image).
3. **Không**, vì lockfile là đầu vào xác định phiên bản dependency; phải cài lại theo lockfile mới.
4. Instruction cache có thể bỏ qua hoàn toàn `RUN` khi đầu vào khớp; cache mount chỉ lưu dữ liệu tải/gói hỗ trợ **khi `RUN` thực thi**.
5. Host `node_modules` có thể sai OS/CPU, chứa artifact hoặc file tạm không liên quan, tăng context và làm invalidation không cần thiết.
6. `COPY requirements.txt ./` → `RUN pip install -r requirements.txt` → `COPY src/ ./src/`, kèm cache mount và pin dependency khi thích hợp.
7. Thiết lập cache export/import (registry, CI backend hoặc cơ chế phù hợp) để chia sẻ kết quả giữa runner, đồng thời kiểm tra quyền truy cập.
8. Build stage cần devDependencies khi compiler/bundler nằm ở đó; runtime stage thường chỉ cần production dependencies và artifact đã build.
9. `--no-cache` bỏ qua lợi ích tái sử dụng bước build; dùng khi kiểm tra clean build hoặc cần tái thực thi có chủ đích.
10. Không nhúng token vào layer. Dùng BuildKit `--secret`/secret mount, ignore file nhạy cảm, giới hạn quyền truy cập.
11. Không luôn đủ; còn phụ thuộc `package.json` các workspace và các file ảnh hưởng resolve/install.
12. Build `--progress=plain`, sửa đúng một file mã, build lại rồi xác minh bước COPY manifest và RUN install được cache trong khi bước copy/build mã chạy lại.

## Tài liệu tham khảo chính thức

- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): thứ tự layer, cache mount, build context và external cache.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cách cache key thay đổi theo `COPY`, `ADD`, `RUN` và secret.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): lựa chọn lưu và chia sẻ cache giữa các builder.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): cú pháp `COPY`, `RUN --mount`, `ARG`, multi-stage.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): tổ chức Dockerfile, chọn base image và duy trì image.
- [Docker Docs — Dockerfile .dockerignore](https://docs.docker.com/build/building/context/#dockerignore-files): loại file khỏi build context.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): cấp credentials tạm thời vào bước build mà không sao chép trực tiếp vào image.
- [npm Docs — npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci): cài dependency theo lockfile cho môi trường tự động/CI.

**Điểm cần ghi nhớ:** hãy để **file khai báo phụ thuộc và lockfile** là đầu vào của bước cài dependency, rồi mới sao chép **mã nguồn đổi thường xuyên**. Khi chỉ sửa code, Docker/BuildKit có thể tái sử dụng kết quả cài package. Khi dependency thực sự đổi, cache phải bị vô hiệu hóa đúng chỗ. Kết hợp `.dockerignore`, cache mount, multi-stage và external cache giúp tối ưu build từ laptop đến CI mà vẫn duy trì tính tái lập và bảo mật.
