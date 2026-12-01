# Thứ tự chỉ thị và điều kiện tái sử dụng layer

Bạn sửa một dòng JavaScript rồi chạy lại `docker build`. Docker lại cài toàn bộ thư viện bằng `npm ci`, tải nhiều gói từ mạng và mất thời gian gần như lần build đầu. Một đồng nghiệp chỉ đổi thứ tự vài dòng trong Dockerfile mà lần build tiếp theo nhanh hơn nhiều. Không có phép màu nào ở đây: **thứ tự các chỉ thị quyết định bước nào có thể dùng lại kết quả từ build cache và bước nào phải được thực hiện lại**.

Trong module Docker, tối ưu bản dựng không chỉ là giảm kích thước image mà còn là quản lý **đầu vào, quan hệ phụ thuộc và khả năng tái sử dụng** giữa các bước. Bài này đi từ cách Docker/BuildKit xác định cache hit đến quy tắc sắp xếp Dockerfile, rồi kiểm chứng bằng thí nghiệm có thể chạy được và áp dụng vào ứng dụng thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **image layer**, **build cache**, **cache mount** và **writable layer** của container.
- Diễn giải cache key dựa trên chỉ thị, các đầu vào liên quan và trạng thái build đi trước; dự đoán bước nào phải thực hiện lại khi một file hoặc tham số đổi.
- Sắp xếp `COPY`, `RUN`, `ARG`, `ENV` và các bước cài dependencies để thay đổi mã nguồn không vô tình vô hiệu hóa cache của phần ổn định.
- Nhận biết điều kiện tái sử dụng của `COPY`/`ADD`, `RUN`, `FROM` và các mount trong BuildKit.
- Sử dụng `.dockerignore`, cache mount và multi-stage build có chủ đích.
- Quan sát kết quả qua `docker build --progress=plain`, `--no-cache` và tùy chọn cache của Buildx; không nhầm cache hit với tính đúng đắn hoặc độ an toàn của hiện vật.

## 1. Ba loại dữ liệu dễ bị gọi nhầm là “layer”

Trước khi tối ưu, cần tách ba khái niệm:

| Khái niệm | Được tạo lúc nào? | Tác dụng | Vòng đời |
| --- | --- | --- | --- |
| **Filesystem layer của image** | Trong quá trình tạo image, khi một thao tác tạo thay đổi filesystem | Đóng gói nội dung chỉ đọc của image; có thể được nhiều image/container dùng chung | Tồn tại theo image và chính sách dọn dữ liệu |
| **Build cache** | Builder lưu kết quả những thao tác đã thực hiện | Tránh chạy lại thao tác nếu các đầu vào liên quan được xác định là tương đương | Phụ thuộc builder, cache backend và chính sách prune/GC |
| **Writable container layer** | Khi tạo container từ image | Giữ thay đổi runtime riêng của container, không cập nhật image | Thường mất khi xóa container |

Không phải mọi chỉ thị Dockerfile tạo một filesystem layer mới. Ví dụ `CMD` thường thay đổi **metadata image**, không thêm file vào filesystem. Với BuildKit, cách nhìn chính xác để phân tích hiệu năng là **chuỗi thao tác build có kết quả có thể cache**, chứ không đơn giản đếm số dòng `RUN` hoặc số layer cuối.

Khi chạy một container, thay đổi phát sinh trong writable layer **không được Docker tự đưa ngược trở lại build cache**. Lần build kế tiếp lấy đầu vào từ Dockerfile, build context, base image, các tham số và trạng thái builder, chứ không lấy file đã sửa thủ công bằng `docker exec` trong một container khác.

```mermaid
flowchart TD
    B["Dockerfile + build context + base image"] --> K["BuildKit / builder"]
    K --> O1["Bước 1: FROM"]
    O1 --> O2["Bước 2: COPY tập file ổn định"]
    O2 --> O3["Bước 3: RUN cài dependencies"]
    O3 --> O4["Bước 4: COPY mã nguồn"]
    O4 --> O5["Bước 5: RUN build ứng dụng"]
    O5 --> I["Image kết quả"]
    K <--> C["Build cache: kết quả từng thao tác"]
    I --> R["docker run"]
    R --> W["Writable layer riêng của container"]
```

**Mục tiêu của tối ưu:** giữ các thao tác **đắt và ít thay đổi** ở vị trí có đầu vào ổn định, còn thao tác **rẻ hoặc thay đổi thường xuyên** ở gần cuối chuỗi phụ thuộc.

## 2. Docker quyết định cache hit và cache miss như thế nào?

Trong cách nhìn khái quát, một bước có thể tái sử dụng cache nếu builder tìm được kết quả tương ứng với **toàn bộ đầu vào có liên quan** của bước đó.

Những đầu vào này có thể gồm:

1. **Định nghĩa thao tác:** ví dụ lệnh `RUN`, vị trí đích của `COPY`, biến môi trường được truyền cho thao tác, quyền user và các tùy chọn có ý nghĩa.
2. **Trạng thái đầu vào từ bước trước:** một bước xây trên filesystem/config do các bước trước tạo. Khi phần đầu vào kế thừa thay đổi, kết quả của bước phụ thuộc có thể không còn khớp.
3. **File tham gia build:** `COPY`/`ADD` dựa trên nội dung và metadata có liên quan của những file được chọn; `RUN --mount=type=bind` cũng có các đầu vào file để xem xét.
4. **Base image và nền tảng:** thay base image/digest, OS/CPU target hoặc một phụ thuộc upstream có thể đổi toàn bộ chuỗi kết quả liên quan.
5. **Trạng thái và phạm vi cache có sẵn:** cùng một Dockerfile có thể cache hit trên laptop nhưng cache miss trên CI mới nếu cache chưa được cung cấp cho builder đó.

Một cách hình dung:

```text
cache key bước N
    = hàm của (thao tác N,
                các đầu vào cần dùng,
                trạng thái build cha/đầu vào kết nối)
```

Đây là **mô hình khái niệm**, không phải công thức byte-level cố định của mọi phiên bản BuildKit. BuildKit có thể tổ chức build thành một đồ thị phụ thuộc, tái sử dụng một số kết quả độc lập thay vì coi toàn Dockerfile là một chuỗi tuyến tính đơn giản. Tuy nhiên, **nếu một thao tác phụ thuộc vào kết quả đã đổi, builder thường cần tính lại kết quả đó**.

### Cache hit không có nghĩa đã kiểm tra lại toàn thế giới

Docker/BuildKit **không tự chạy lại lệnh `RUN` để kiểm tra mọi dữ liệu bên ngoài có thay đổi hay không**.

Ví dụ:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
```

Nếu thao tác `RUN` và trạng thái đầu vào vẫn khớp cache, builder có thể tái sử dụng kết quả cũ dù repository package ngoài mạng đã có bản cập nhật. Một lần build có cache không phải lời hứa sẽ tải package mới nhất.

Tương tự:

```dockerfile
RUN curl -fsSL https://example.org/build-data.json -o /data.json
```

Nếu bạn cố tình lấy tài nguyên thay đổi theo thời gian từ URL, nội dung mới ở máy chủ không nhất thiết vô hiệu hóa cache của lệnh `RUN`. Để bảo đảm đúng phiên bản, hãy **khóa và xác minh đầu vào**; khi cần làm mới có kiểm soát, dùng quy trình rebuild có chính sách (và `--no-cache` hoặc cache-busting input khi thật sự cần), không chỉ dựa vào một URL không phiên bản.

## 3. Hai Dockerfile: cùng kết quả, khác khả năng cache

Xét một ứng dụng Node.js có `package.json`, `package-lock.json` và source code.

### 3.1. Cách sắp xếp kém hiệu quả

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY . .
RUN npm ci --omit=dev

CMD ["node", "src/server.js"]
```

`COPY . .` đưa gần như toàn bộ build context vào image trước khi chạy `npm ci`. Nếu chỉ đổi `src/server.js`, bước `COPY` đã có đầu vào khác. Kết quả upstream mà `RUN npm ci` dựa vào thay đổi, nên bước cài dependencies dễ bị cache miss và chạy lại dù lockfile không đổi.

### 3.2. Cách sắp xếp hợp lý hơn

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Ở đây builder nhìn thấy hai nhóm đầu vào:

- `package.json` và `package-lock.json`: quyết định dependency graph, thường thay đổi ít hơn mã nguồn.
- `src/`: nội dung ứng dụng thay đổi thường xuyên.

Khi chỉ đổi `src/server.js`, các bước `COPY package*.json` và `RUN npm ci` có thể dùng cache. Builder chỉ cần thực hiện những bước từ phần copy source có thay đổi và các bước phụ thuộc.

Khi đổi `package-lock.json`, bước copy manifest và cài dependencies phải được xem xét lại; các bước sử dụng kết quả đó ở phía sau cũng có thể cần thực hiện lại.

### Sơ đồ lan truyền thay đổi

```mermaid
flowchart TD
    L["package.json + package-lock.json"] --> D["COPY manifests"]
    D --> N["RUN npm ci"]
    N --> S["COPY src/"]
    A["src/"] --> S
    S --> T["RUN test/build nếu có"]
    T --> I["Image"]
    C1["Sửa src/"] -.->|"Ảnh hưởng từ COPY src/ trở đi"| S
    C2["Sửa lockfile"] -.->|"Ảnh hưởng chuỗi dependencies"| D
```

**Không nên chỉ ghi nhớ “đặt `COPY` xuống dưới”.** Cần tách **những tập đầu vào có nhịp thay đổi khác nhau**, rồi đặt mỗi tập vào trước bước thực sự cần nó. Nếu chạy `npm ci` cần thêm file config hoặc workspace manifests, phải copy cả những file đó trước `RUN` để cache vẫn đúng.

## 4. Thực hành tự chứa: nhìn thấy cache hit và cache miss

Bài lab không yêu cầu cài Node.js trên host và không cần package registry ngoài việc tải base image Alpine lần đầu. Cần Docker Engine/BuildKit hoặc Docker Desktop đã sẵn sàng.

Tạo thư mục làm việc `cache-lab` với ba file:

```text
cache-lab/
├── Dockerfile
├── deps.txt
└── src/
    └── message.txt
```

**File `deps.txt`:**

```text
dependency-set=v1
```

**File `src/message.txt`:**

```text
hello from source v1
```

**File `Dockerfile`:**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

WORKDIR /app

# Mô phỏng một tập dependency ít thay đổi.
COPY deps.txt ./deps.txt
RUN cp deps.txt dependency-snapshot.txt

# Source có nhịp thay đổi nhanh hơn.
COPY src/ ./src/
RUN cp src/message.txt message.txt

CMD ["sh", "-c", "cat dependency-snapshot.txt; cat message.txt"]
```

Dòng `RUN cp deps.txt ...` chỉ **mô phỏng** một bước phụ thuộc đắt như `npm ci`, không thực sự cài package. Nhờ đó thí nghiệm không bị ảnh hưởng bởi tốc độ registry ngoài Docker Hub. Mục tiêu là quan sát thứ tự cache, không phải đo thời gian cài thư viện.

### 4.1. Build lần đầu

Mở terminal trong thư mục `cache-lab` và chạy:

```bash
docker build --progress=plain -t cache-lab:first .
docker run --rm cache-lab:first
```

Kết quả container dự kiến:

```text
dependency-set=v1
hello from source v1
```

Lần build đầu với builder chưa có cache sẽ cần thực hiện các bước. Trong output `--progress=plain`, theo dõi các thao tác `COPY` và `RUN`.

### 4.2. Không đổi file: build lại

```bash
docker build --progress=plain -t cache-lab:repeat .
```

Với cùng builder, base image và đầu vào không đổi, bạn thường thấy nhiều bước được báo **`CACHED`**. Nếu cache đã bị dọn, builder thay đổi hoặc base image được cập nhật, có thể không nhận đúng kết quả như trên.

`CACHED` nghĩa builder tái sử dụng **kết quả của bước build tương ứng**, không phải Docker vừa chạy lại lệnh và đo rằng nó không cần thay đổi gì.

### 4.3. Chỉ đổi mã nguồn

Dùng editor sửa `src/message.txt` thành:

```text
hello from source v2
```

Sau đó:

```bash
docker build --progress=plain -t cache-lab:source-v2 .
docker run --rm cache-lab:source-v2
```

Quan sát mong đợi:

- `COPY deps.txt` và `RUN cp deps.txt ...` tiếp tục dùng cache.
- `COPY src/` cần xử lý nội dung mới.
- `RUN cp src/message.txt ...` cần tạo kết quả mới.

Chạy container để xác minh dependency snapshot vẫn là `v1` trong khi message thành `v2`.

### 4.4. Đổi dependency input

Sửa `deps.txt` thành:

```text
dependency-set=v2
```

Rồi chạy:

```bash
docker build --progress=plain -t cache-lab:deps-v2 .
docker run --rm cache-lab:deps-v2
```

Do `COPY deps.txt` có nội dung mới, bước đó và `RUN` ngay sau nó không còn khớp cache cũ. Các bước sau dựa trên trạng thái đã thay đổi cũng có thể cần được xử lý lại dù `src/message.txt` không đổi.

### 4.5. Thử “chạm thời gian” nhưng không đổi nội dung

Trên hệ thống có lệnh `touch` (ví dụ Linux/WSL), bạn có thể chạy:

```bash
touch src/message.txt
docker build --progress=plain -t cache-lab:touch .
```

Với checksum của file dùng trong `COPY`/`ADD`, Docker/BuildKit xét nội dung và metadata có liên quan, nhưng **thời gian sửa đổi file (`mtime`) không được dùng làm yếu tố làm mất hiệu lực cache** theo quy tắc cache của Docker. Nếu chỉ đổi `mtime` mà nội dung/quyền của file không đổi, bạn thường tiếp tục thấy cache hit.

Không suy luận rằng **mọi** metadata đều bị bỏ qua: quyền file, đường dẫn và những thuộc tính khác có thể là đầu vào của phép so khớp, tùy thao tác/builder.

### 4.6. So sánh kích thước và kết quả

```bash
docker image ls cache-lab
docker image history cache-lab:deps-v2
docker image inspect cache-lab:deps-v2 \
  --format '{{.Id}}'
```

Các image sau nhiều lần build có thể chia sẻ layer; tổng kích thước hiển thị trong danh sách image không đồng nghĩa dung lượng đĩa vật lý tăng tuyến tính theo số tag.

Sau khi đã kiểm tra, chỉ xóa những image lab không còn được container sử dụng nếu muốn giải phóng dung lượng. Không chạy lệnh dọn toàn cục khi máy còn chứa cache/image phục vụ dự án khác.

## 5. Điều kiện cache theo từng chỉ thị Dockerfile

| Chỉ thị / thao tác | Điều kiện tái sử dụng chính | Thay đổi nào đáng chú ý? |
| --- | --- | --- |
| `FROM` | Image nền/variant và nội dung tham chiếu được xác định | Base image/digest hoặc target platform khác |
| `WORKDIR`, `USER` và metadata có hiệu lực | Định nghĩa thao tác cùng trạng thái trước đó | Đổi thư mục, user hoặc tùy chọn ảnh hưởng bước sau |
| `COPY` / `ADD` từ build context | Tập nguồn được chọn cùng nội dung/metadata liên quan và trạng thái đích | Đổi nội dung file, đường dẫn, mode; file mới khớp mẫu nguồn |
| `RUN` thông thường | Định nghĩa lệnh và môi trường/đầu vào có liên quan từ bước trước | Đổi lệnh, ARG/ENV có hiệu lực hoặc filesystem upstream |
| `RUN --mount=type=bind` (BuildKit) | Định nghĩa mount và metadata/nội dung liên quan của file nguồn | Đổi file tham gia bind mount hoặc tùy chọn mount |
| `RUN --mount=type=cache` (BuildKit) | Cache key của thao tác và các đầu vào bình thường | Nội dung **cache mount** là dữ liệu tăng tốc, không phải một đầu vào có phiên bản đảm bảo tự invalidation |
| `ARG` | Phạm vi và giá trị sử dụng trong các thao tác phụ thuộc | Đổi giá trị ARG được tiêu thụ có thể gây cache miss |
| `ENV` | Giá trị metadata/môi trường của image build | Đổi ENV có thể ảnh hưởng những lệnh/phần phía sau |
| `CMD`, `ENTRYPOINT` | Metadata runtime của image | Đổi cấu hình có thể đổi image ID, không phải luôn tạo filesystem layer |

Điểm cần nhớ: **các bước chỉ bị ảnh hưởng khi thay đổi nằm trong đường phụ thuộc liên quan**. BuildKit có khả năng theo dõi đồ thị thao tác, nên khái niệm “mọi dòng phía dưới luôn chạy lại” là cách hiểu đơn giản cho Dockerfile tuyến tính, không phải quy tắc tuyệt đối của mọi đồ thị build.

### `RUN` và thay đổi dữ liệu bên ngoài

`RUN apt-get update`, `RUN npm install` hoặc `RUN curl URL` là lệnh có thể phụ thuộc Internet. Builder **không theo dõi tự động việc website, repository hoặc registry package đổi nội dung giữa hai lần build** chỉ vì nó đã cache kết quả lệnh `RUN` trước đó.

Điều này có hai hệ quả:

- Cache hit có thể **nhanh nhưng cũ** so với nguồn ngoài.
- Cache miss có thể cho kết quả **khác** ngay cả khi Dockerfile không đổi, nếu phụ thuộc ngoài chưa được khóa.

Để tăng tính dự đoán, dùng lockfile, version pinning, base image digest phù hợp, registry/mirror được quản trị, checksum và quy trình cập nhật dependency có kiểm soát. **Cache là cơ chế hiệu năng, không phải bằng chứng reproducibility hoặc supply-chain security.**

## 6. `.dockerignore`: không gửi những file không liên quan

Docker build có một **build context**. Với lệnh:

```bash
docker build -t myapp:dev .
```

dấu `.` là thư mục context. Những file không bị loại trừ có thể tham gia gửi context hoặc trở thành đầu vào của thao tác `COPY`. Nếu viết `COPY . .`, file log, thư mục dependency có sẵn, cache editor hoặc dữ liệu không cần thiết có thể vô tình đi vào image và làm bước copy thay đổi thường xuyên hơn.

Ví dụ `.dockerignore` cho một dự án Node.js:

```dockerignore
.git
node_modules
dist
coverage
*.log
.env
.env.*
*.tar
```

Tác dụng:

1. Giảm tập dữ liệu không cần thiết của build context.
2. Tránh đưa các tệp nhạy cảm hoặc dữ liệu tạm vào image do `COPY . .`.
3. Giảm những thay đổi vô nghĩa có thể ảnh hưởng cache của bước `COPY` lớn.
4. Làm rõ những đầu vào thực sự cần thiết cho bản dựng.

**Cẩn thận:** `.dockerignore` không phải biện pháp duy nhất chống lộ secret. Nếu chương trình thực sự cần file cụ thể ở build, hãy quyết định có nên dùng BuildKit secret mount thay vì copy. Nếu bạn exclude file cần thiết, `COPY` có thể lỗi hoặc image thiếu nội dung.

Các mẫu ignore có quy tắc khớp riêng của Docker; với dự án nhiều Dockerfile còn có thể có tệp ignore dành riêng cho từng Dockerfile. Không đoán rằng quy tắc luôn giống hoàn toàn `.gitignore`.

### Vì sao `COPY package*.json` thường tốt hơn `COPY . .`?

Với `COPY package.json package-lock.json ./`, chỉ tập manifest đó là đầu vào trực tiếp của bước copy. Một lần sửa `README.md` hoặc `src/server.js` không tự làm thay đổi checksum của tập manifest.

Ngược lại, nếu `COPY . .` đặt trước bước cài dependencies, nhiều file không liên quan cũng trở thành đầu vào của bước copy ấy, làm tăng khả năng cache miss và lan truyền đến lệnh cài package.

## 7. BuildKit cache mount: giữ dữ liệu tải xuống qua nhiều lần RUN

Layer cache giúp **bỏ qua cả thao tác** khi cache hit. Nhưng nếu có cache miss, một bước như `npm ci` vẫn phải chạy lại. Khi đó BuildKit hỗ trợ **cache mount** để giữ dữ liệu có thể tái sử dụng **bên trong chính thao tác chạy lại**.

Ví dụ Node.js:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Trong ví dụ:

- `package-lock.json` vẫn là cơ sở để `npm ci` cài đúng dependency graph đã khóa.
- Khi không có thay đổi đầu vào, **cache layer/thao tác `RUN`** có thể được dùng lại và `npm ci` không chạy.
- Khi lockfile thay đổi khiến `RUN` phải chạy lại, **cache mount** tại `/root/.npm` có thể giữ những gói npm đã tải để giảm tải mạng.
- Nội dung cache mount **không tự được đóng gói vào filesystem layer image cuối**. Dependency được cài vào `node_modules` theo hành vi của `npm ci` vẫn thuộc kết quả bước build thông thường.

Bản chất của cache mount là **dữ liệu dùng để tăng tốc, có thể bị xóa và không được bảo đảm tồn tại vĩnh viễn**. Bản dựng phải vẫn đúng khi cache mount trống. Không để cache mount là nguồn dữ liệu duy nhất cho một artifact cần phát hành.

### Cache mount khác named volume của container

`RUN --mount=type=cache` là cơ chế của **BuildKit lúc build**, không phải `docker volume create` hoặc `volumes` trong Compose để ứng dụng lưu dữ liệu runtime. Một container chạy từ image không tự được gắn lại cache mount của lệnh `RUN` trước đó.

Ngoài `type=cache`, BuildKit hỗ trợ những kiểu mount khác như `bind` để dùng đầu vào không cần lưu vào layer, và `secret` để cung cấp dữ liệu bí mật tạm thời. Không nên dùng cache mount làm nơi chứa secret.

### Tránh làm thay đổi đầu vào quá sớm

Trong một dự án thực tế, bước `npm ci` chỉ có thể tái sử dụng layer cache khi lockfile, package manifest và những đầu vào liên quan không thay đổi. Nếu bạn cài package bằng một lệnh phụ thuộc thêm config hoặc workspace file khác, hãy đưa những file đó vào tập được copy **trước** bước cài dependencies. “Tối ưu” bằng cách không copy file thực sự cần thiết có thể tạo ra bản dựng sai hoặc chỉ đúng trên laptop.

## 8. Multi-stage build và phạm vi cache

Một Dockerfile nhiều stage giúp tách:

- **Build stage:** công cụ biên dịch, compiler, test dependencies, artifact trung gian.
- **Runtime stage:** chỉ các thành phần cần để chạy ứng dụng.

Ví dụ ứng dụng Node.js đơn giản với dependencies production:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY --from=deps /app/node_modules ./node_modules
COPY --chown=node:node package.json ./
COPY --chown=node:node src/ ./src/

USER node
CMD ["node", "src/server.js"]
```

Mục tiêu của ví dụ:

1. Khi chỉ thay file trong `src/`, stage `deps` có cơ hội giữ cache, còn runtime stage phải copy source mới.
2. Khi đổi lockfile, stage dependencies được xây lại và runtime stage nhận nội dung `node_modules` tương ứng.
3. Cache mount tăng tốc những lần `npm ci` cần chạy, nhưng không mang npm cache vào image runtime.
4. Dùng stage runtime chỉ với dependency production giảm thành phần không cần thiết so với đưa toàn bộ toolchain build vào image cuối.

**Giới hạn:** nếu ứng dụng cần transpile TypeScript, build asset, native module hoặc các bước compile khác, phải thiết kế thêm builder stage và copy đúng artifact cuối. Không tự áp dụng mẫu `npm ci --omit=dev` cho dự án cần dev dependencies để biên dịch. Trong dự án monorepo, package workspace manifests hoặc các file cấu hình cần cho dependency resolution cũng phải được đưa vào đúng bước.

### Cache theo stage không phải một bộ nhớ vô hạn

Một lần build có thể dùng cache từ stage trước hoặc cache export của CI. Nhưng khi builder đổi, cache bị dọn hoặc tham số platform khác, cache hit sẽ khác. Việc khai báo nhiều stage **không tự bảo đảm** build nhanh hơn: cách chia stage phải phục vụ mục tiêu giảm đầu vào, tách dependencies và giảm image runtime.

## 9. `ARG`, `ENV` và `FROM` ảnh hưởng invalidation

Tham số build có thể làm cache miss nếu được dùng bởi thao tác liên quan. Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine

ARG BUILD_MODE=development
RUN echo "mode=$BUILD_MODE" > /build-mode.txt
```

Thay `NODE_VERSION` làm thay base image nên có thể ảnh hưởng toàn bộ build. Thay `BUILD_MODE` ảnh hưởng bước ghi `/build-mode.txt` và các thao tác phụ thuộc.

`ENV` cũng là một phần cấu hình image và môi trường của các bước sau. Đặt một ENV thường xuyên thay đổi ở quá sớm có thể khiến những bước phía sau phụ thuộc vào nó bị mất cache mà không cần thiết.

### Nên đặt ARG ở đâu?

- Khai báo ARG dùng cho `FROM` **trước `FROM`** khi cần chọn base image.
- Khai báo/tiêu thụ ARG trong stage **gần các bước thực sự cần nó** khi cấu trúc Dockerfile cho phép, tránh đưa đầu vào thường đổi lên trước các bước đắt không liên quan.
- Với multi-stage, hiểu rằng ARG có phạm vi stage; stage dựa trên stage cha có thể kế thừa ARG đã được khai báo/tiêu thụ, còn stage độc lập cần khai báo phù hợp.
- Không dùng `ARG CACHEBUST=<timestamp>` ở đầu Dockerfile mỗi build chỉ để bảo đảm “mới”: cách đó có thể phá phần lớn cache một cách không cần thiết.

**Bảo mật:** `ARG` và `ENV` không phải nơi chứa secret. Giá trị có thể xuất hiện trong history, image config, build provenance hoặc log. Dùng cơ chế secret tạm thời của BuildKit khi build cần credential, và quản lý secret runtime ở nền tảng triển khai.

## 10. Khi cache hit lại là điều bạn không muốn

Trong bảo trì và xử lý sự cố, đôi khi cần tạo lại kết quả thay vì dùng cache.

### 10.1. Rebuild không dùng instruction cache

```bash
docker build --no-cache --progress=plain -t myapp:rebuild .
```

`--no-cache` yêu cầu builder không tái sử dụng kết quả build cache thông thường của các bước. Nhưng **nó không tự đồng nghĩa luôn kéo base image mới nhất**.

Nếu muốn kiểm tra và cập nhật base image theo tag khi có thay đổi phù hợp:

```bash
docker build --pull --no-cache --progress=plain -t myapp:fresh .
```

`--pull` yêu cầu builder kiểm tra/tải base image mới hơn khi có; điều kiện thực tế còn phụ thuộc registry, quyền truy cập và tag. Trên môi trường production, nên chủ động cập nhật base digest và đánh giá thay đổi thay vì chỉ hy vọng tag động tự bảo đảm reproducibility.

### 10.2. Một số đầu vào không tự invalidation cache

| Tình huống | Vì sao builder có thể dùng cache cũ? | Giải pháp đúng hướng |
| --- | --- | --- |
| URL được gọi trong `RUN curl ...` đổi nội dung | Cache không theo dõi thời gian cập nhật của endpoint ngoài | Dùng URL/version/checksum được khóa và cơ chế cập nhật có kiểm soát |
| Package repository xuất bản bản mới | Lệnh `RUN` giống nhau và input upstream không đổi | Pin phiên bản, lockfile, lịch cập nhật và rebuild phù hợp |
| Secret được cung cấp cho `RUN --mount=type=secret` đổi | **Nội dung secret không tự tham gia cache key** | Không gắn correctness vào secret; khi cần, điều khiển invalidation bằng đầu vào không nhạy cảm |
| Một file chỉ đổi `mtime` | `mtime` không làm cache checksum của `COPY`/`ADD` đổi | Chỉ coi thay đổi nội dung/metadata có ý nghĩa là input; không dựa vào `touch` để bust cache |
| CI chạy trên builder trống | Không có cache để khớp, dù Dockerfile và file không đổi | Import cache từ nguồn được phép, hoặc chấp nhận cold build |

Với BuildKit secret mounts, các thuộc tính như ID/đường dẫn đích của mount có thể tham gia định nghĩa thao tác, nhưng **nội dung secret** không nên bị nhầm là input để cache tự invalidation. Nếu có yêu cầu thay cache khi secret đổi, có thể chủ động thay một ARG không nhạy cảm đại diện phiên bản credential; tuyệt đối không ghi secret trực tiếp vào ARG.

### 10.3. Xóa cache khác với sửa Dockerfile

Lệnh như `docker builder prune` hoặc `docker buildx prune` có thể dọn những kết quả build không còn được đánh dấu cần giữ. Điều này giúp thu hồi dung lượng nhưng sẽ làm những lần build sau chậm hơn cho tới khi tái tạo cache.

Không chạy `docker system prune -a`, `docker buildx prune -a` hoặc lệnh dọn toàn cục trên máy chung/CI quan trọng mà chưa xác định chính xác dữ liệu bị xóa và ai đang sử dụng. **Chẩn đoán bằng `--progress=plain` trước; dọn cache là quyết định quản trị tài nguyên, không phải bước bắt buộc để “sửa mọi lỗi build”.**

## 11. Cache trên CI và Buildx: chuyển cache giữa các builder

Một laptop chạy nhiều lần trên cùng builder có cache local. Trong CI, mỗi job có thể dùng một runner mới, khiến builder thiếu cache cũ. Buildx hỗ trợ cache import/export qua nhiều backend, tùy builder driver và cấu hình.

Ví dụ ý tưởng dùng **registry cache** của tổ chức:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:1.0.0 \
  --push .
```

Điều kiện trước khi chạy:

- Registry và repository có thật, tài khoản CI được cấp quyền push/pull phù hợp.
- Builder được chọn hỗ trợ cache exporter/importer đang dùng; khả năng phụ thuộc driver và chế độ image store.
- Pipeline kiểm soát quyền ghi cache và nguồn cache, tránh để một nguồn không đáng tin tác động vào bản dựng.
- Hệ thống quản lý retention, kích thước và quyền truy cập của cache artifact; không đưa secret vào những layer/cache có thể phát hành.

`mode=max` có thể xuất nhiều kết quả cache trung gian hơn `mode=min`, nên tăng khả năng tái sử dụng ở multi-stage nhưng cũng có thể tăng kích thước cache và thời gian truyền. Không mặc định rằng dùng remote cache luôn nhanh: với artifact nhỏ và mạng chậm, chi phí tải cache có thể lớn hơn lợi ích.

### Đo thời gian thay vì đoán

Một quy trình đánh giá nên so sánh:

1. **Cold build:** builder không có cache của project (ở môi trường thử nghiệm được kiểm soát).
2. **Warm build:** cùng đầu vào, cùng builder, cache còn sẵn.
3. **Source change:** chỉ đổi một file mã nguồn.
4. **Dependency change:** đổi lockfile hoặc manifest.
5. **CI build:** cache import/export qua mạng nếu pipeline thực sự dùng.

Ghi lại thời gian tổng, bước `CACHED`, lượng dữ liệu tải và image size. Không lấy chênh lệch một lần build làm kết luận tuyệt đối vì network, CPU, tải CI runner và package registry có thể biến động.

## 12. Cache tối ưu không đồng nghĩa image nhỏ hoặc bản dựng đúng

Có ba mục tiêu liên quan nhưng không giống nhau:

| Mục tiêu | Cần làm gì? | Chỉ dùng build cache có đủ không? |
| --- | --- | --- |
| **Build nhanh** | Giữ đầu vào ổn định, sắp xếp bước hợp lý, dùng cache mount và remote cache khi có ích | Cache là công cụ quan trọng |
| **Image nhỏ** | Dùng multi-stage, chọn runtime phù hợp, loại artifact không cần, tránh giữ tệp tạm trong layer | **Không** |
| **Kết quả có thể kiểm chứng/tái lập** | Khóa base image và dependencies, xác minh checksum/nguồn gốc, chạy kiểm thử, quản lý SBOM/provenance | **Không** |

Ví dụ không nên làm:

```dockerfile
FROM alpine:3.21
RUN wget -O /tmp/big.tar.gz https://example.org/big.tar.gz
RUN rm -f /tmp/big.tar.gz
```

Tệp được tạo trong layer trước vẫn có thể chiếm dung lượng image dù bị xóa ở layer sau. Nếu phải tải và xử lý dữ liệu tạm, cân nhắc gom thao tác tạo và dọn trong cùng `RUN`, dùng multi-stage build hoặc BuildKit mount phù hợp.

Nhưng **gộp mọi `RUN` thành một dòng duy nhất không phải quy tắc tối ưu tuyệt đối**. Một lệnh `RUN` quá lớn có thể khiến chỉnh sửa nhỏ làm mất cache của quá nhiều công việc. Cần cân bằng khả năng cache, độ rõ ràng, kết quả layer và kích thước image, thay vì chỉ đếm số lớp.

### Bảo mật và chuỗi cung ứng

Một cache hit có thể giúp build nhanh nhưng vẫn tái sử dụng kết quả chứa dependency lỗi thời. Quá trình cập nhật bảo mật cần có lịch và chính sách riêng: cập nhật digest base image, khóa và làm mới dependencies, chạy quét lỗ hổng và test trước khi phát hành.

Cần phân biệt **kết quả đã cache** với **kết quả đáng tin cậy**. Cache nên đến từ builder/registry có quyền được kiểm soát; việc build thành công hoặc thấy `CACHED` không tự chứng minh image đã sạch lỗ hổng hay chưa bị can thiệp.

## 13. Quy trình chẩn đoán build chậm

Khi “sửa một dòng nhưng cả project build lại”, hãy kiểm tra theo thứ tự:

```mermaid
flowchart TD
    A["Build chậm bất thường"] --> B["docker build --progress=plain"]
    B --> C{"Bước đắt có hiện CACHED?"}
    C -->|"Có"| D["Đo các bước khác: copy source, compile, export, push"]
    C -->|"Không"| E["Xác định bước đầu tiên cache miss"]
    E --> F{"COPY . . trước cài dependency?"}
    F -->|"Có"| G["Tách manifest/lockfile trước, source sau"]
    F -->|"Không"| H["Kiểm tra base, ARG/ENV, file input, builder/cache nguồn"]
    G --> I["Thử source-only và lockfile-only change"]
    H --> I
    I --> J["So sánh kết quả và thời gian"]
```

**Bảng kiểm điều tra:**

| Câu hỏi | Lệnh/cách kiểm tra | Điều cần kết luận |
| --- | --- | --- |
| Builder có đang dùng BuildKit và hiển thị bước rõ ràng? | `docker build --progress=plain ...` | Bước nào cache hit/miss và tốn thời gian |
| Build context có quá lớn? | Quan sát output build và `.dockerignore` | File nào không cần gửi/copy |
| Các manifest có được copy riêng không? | Đọc thứ tự `COPY`/`RUN` | Thay mã nguồn có kéo theo cài dependencies? |
| Có đầu vào không mong muốn? | Kiểm tra các file trong tập `COPY`, lockfile, config build | Input nào thay đổi khi không cần |
| Có thay base/platform/ARG? | Đối chiếu Dockerfile, CLI build và pipeline | Cache key có đang thay đổi từ bước đầu? |
| Cache có tồn tại ở builder đó không? | `docker buildx ls`, cấu hình cache CI | Có cold builder hoặc thiếu import cache? |
| Tác vụ tải package chạy lại vì lockfile đổi? | `--progress=plain`, cache mount và package manager | Cache layer miss nhưng cache mount có giúp không? |
| Build xong nhưng image quá lớn? | `docker image history`, `docker image ls` | Phải tối ưu layer/artifact khác với tốc độ build |

Khi không có cache hit, đừng chỉ thêm `--no-cache`. Tùy chọn đó chủ động **loại khả năng tái sử dụng** và thường khiến build chậm hơn. Dùng nó để chẩn đoán tính đúng đắn hoặc làm mới kết quả có chủ đích, không phải biện pháp tăng tốc.

## 14. Những hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Docker cache chỉ dựa vào nội dung Dockerfile.” | **Sai** | File build context, trạng thái upstream, base/platform và các input khác cũng quan trọng |
| “Đổi một file trong `src/` luôn phải cài lại dependencies.” | **Sai** | Có thể tách copy manifest trước để bước cài phụ thuộc giữ cache |
| “Nếu `RUN npm ci` hiện `CACHED` thì npm vừa kiểm tra registry và không thấy thay đổi.” | **Sai** | Lệnh có thể không được chạy |
| “Đổi nội dung file được `COPY` làm cache key thay đổi.” | **Thường đúng** | File thuộc input liên quan sẽ được xét trong checksum của bước |
| “Chỉ đổi mtime bằng `touch` chắc chắn bust cache.” | **Sai** | Mtime không nằm trong checksum của `COPY`/`ADD` theo quy tắc Docker |
| “Mỗi chỉ thị Dockerfile tạo đúng một filesystem layer.” | **Sai** | Một số chỉ thị tạo metadata, không tạo filesystem layer |
| “Cache mount npm tương đương volume runtime.” | **Sai** | Cache mount phục vụ build, không được tự mount lại khi container chạy |
| “`--no-cache` luôn tự kéo base image mới nhất.” | **Sai** | Cần xét thêm `--pull` và chính sách cập nhật image |
| “`COPY . .` trước `RUN npm ci` là tối ưu vì viết ít dòng.” | **Sai** | Thay nhiều file không liên quan có thể làm mất cache bước cài phụ thuộc |
| “Image build nhanh có nghĩa image nhỏ và an toàn.” | **Sai** | Đây là những mục tiêu cần kiểm tra độc lập |
| “Đổi nội dung secret mount sẽ tự vô hiệu hóa cache bước RUN.” | **Sai** | Nội dung secret không tự là thành phần của cache key |
| “Gộp mọi lệnh RUN luôn tốt hơn tách các bước.” | **Sai** | Cần cân bằng cache granularity, layer size, khả năng bảo trì |

## 15. Câu hỏi và bài tập

**Bài 1 – Dự đoán cache.** Cho Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
RUN node ./src/build.js
```

Nếu chỉ đổi `src/build.js`, bước nào có khả năng dùng cache? Nếu đổi `package-lock.json` thì sao? Giải thích bằng quan hệ phụ thuộc.

**Bài 2 – Sửa Dockerfile chưa tối ưu.** Một dự án có:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Hãy viết lại thứ tự chỉ thị để thay source không làm cài lại dependencies nếu manifest/lockfile không đổi, và cho biết `.dockerignore` nên loại những thư mục nào.

**Bài 3 – Cache hit nhưng dependency chưa mới.** Dockerfile chứa `RUN apk add --no-cache curl`; registry package đã cập nhật bản vá nhưng builder tiếp tục báo `CACHED`. Bạn sẽ thiết kế quy trình cập nhật thế nào để tránh lệ thuộc vào cache và vẫn kiểm chứng được phiên bản?

**Bài 4 – Cache mount.** `npm ci` phải chạy lại do lockfile thay đổi. Vì sao `RUN --mount=type=cache,target=/root/.npm npm ci` có thể nhanh hơn `RUN npm ci`? Cache mount có được đưa vào image cuối không?

**Bài 5 – CI runner mới.** Dockerfile không đổi, nhưng job CI mỗi lần tạo builder mới đều không thấy `CACHED`. Nêu hai hướng: điều chỉnh hạ tầng builder hoặc sử dụng external cache. Cần kiểm soát vấn đề bảo mật nào?

**Bài 6 – Secret.** BuildKit dùng `RUN --mount=type=secret,id=token ...`. Sau khi token đổi, bước RUN vẫn cache hit. Điều đó có sai với cơ chế cache không? Có được dùng `ARG TOKEN=...` để ép invalidation không?

### Đáp án định hướng

1. **Bài 1:** Đổi `src/build.js` thường cho phép `COPY package...`/`npm ci` dùng cache; từ `COPY src` và bước build phụ thuộc cần xem xét lại. Đổi lockfile làm nhánh dependency thay đổi và có thể ảnh hưởng các bước downstream.
2. **Bài 2:** Copy `package.json` và lockfile trước, chạy `npm ci`, sau đó copy phần source/build input và chạy `npm run build`. Exclude `node_modules`, `.git`, artifact build tạm, log và file nhạy cảm; nhớ các config thực sự cần cho build.
3. **Bài 3:** Khóa phiên bản base/dependency, định kỳ cập nhật có chủ đích, dùng `--pull`/`--no-cache` trong bước refresh khi thích hợp và xác minh phiên bản/kết quả test; không dựa vào “cập nhật ngoài mạng tự đánh thức cache”.
4. **Bài 4:** Cache mount giữ dữ liệu tải được dùng lại trong lần `npm ci` phải chạy; không tự được đóng vào image cuối. Bản dựng phải vẫn chạy đúng khi cache trống.
5. **Bài 5:** Dùng builder lâu dài có GC/retention phù hợp hoặc Buildx `--cache-to`/`--cache-from`. Kiểm soát nguồn cache, quyền registry, secret và quyền của CI runner.
6. **Bài 6:** Đó là hành vi thiết kế; nội dung secret không tự làm cache miss. Không đưa token thật vào ARG. Nếu cần invalidation chủ động, dùng biến phiên bản **không nhạy cảm** hoặc tái cấu trúc bước build cho đầu vào đáng tin cậy.

## Kết luận

**Thứ tự Dockerfile là thứ tự quan hệ phụ thuộc của bản dựng.** Những file/giá trị ít thay đổi nên được đưa vào trước những bước tốn nhiều tài nguyên mà chúng thật sự quyết định; những file thay đổi thường xuyên nên được copy và xử lý sau, để không làm mất cache của công việc không liên quan. `COPY`, `RUN`, `ARG`, `ENV` và `FROM` đều có thể ảnh hưởng cache theo đầu vào và bối cảnh của chúng.

BuildKit còn cung cấp cache mount, multi-stage và cơ chế chia sẻ cache cho CI, nhưng không có cơ chế cache nào thay thế lockfile, xác minh nguồn gốc image, kiểm thử và chính sách cập nhật bảo mật. Khi tối ưu, hãy đo bằng `--progress=plain`, thử riêng trường hợp đổi source và đổi dependency, rồi kết hợp kết quả về **thời gian build, kích thước image, tính đúng đắn và an toàn** trước khi chốt Dockerfile cho vận hành.
