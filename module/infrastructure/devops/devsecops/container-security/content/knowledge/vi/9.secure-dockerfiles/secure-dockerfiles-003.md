# Dùng .dockerignore để giới hạn build context

## 1. Vì sao Dockerfile an toàn phải bắt đầu từ build context?

Một Dockerfile có thể được viết rất cẩn thận: dùng base image đã xác minh, tách multi-stage, chạy non-root, bỏ capabilities thừa và không lưu mật khẩu bằng `ENV`. Tuy nhiên, khi lệnh build được gọi với một thư mục chứa cả source code, `.env`, private key, `.git`, file sao lưu và artifact cũ, **quá trình build đã có thể nhận nhiều dữ liệu hơn mức cần thiết**.

Đây là vai trò của **`.dockerignore`**: xác định những đường dẫn trong *build context* sẽ bị loại khỏi dữ liệu được cung cấp cho builder. Mục tiêu chính không chỉ là giảm số byte gửi qua Docker daemon/BuildKit mà còn **giảm khả năng vô tình đưa dữ liệu nhạy cảm hoặc dữ liệu không cần thiết vào image**.

Giả sử repository có cấu trúc:

~~~text
web-service/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   └── server.js
├── test-results/
│   └── report.html
├── node_modules/
│   └── ... hàng nghìn file
├── .env
├── credentials/
│   └── service-account.json
└── .git/
    └── ... Git metadata
~~~

Khi chạy:

~~~bash
docker build -t example/web-service:dev .
~~~

Dấu chấm cuối là **build context path**; ở đây context là thư mục hiện tại. Nếu Dockerfile chứa `COPY . /app` nhưng thiếu ignore rules, ứng dụng có nguy cơ sao chép cả những file không thuộc sản phẩm chạy production. Ngay cả khi Dockerfile chỉ sao chép một số file, context dư thừa vẫn làm tăng công việc xử lý/truyền dữ liệu của builder theo cách phụ thuộc công cụ và chế độ build.

Trong chương **Dockerfile an toàn** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học này tập trung vào cách thiết kế, kiểm thử và quản trị `.dockerignore` để thu hẹp phạm vi build. Đây là một phần của tư duy DevSecOps xuyên suốt **thiết kế image → build → quét lỗ hổng/SBOM → registry → chạy workload với đặc quyền tối thiểu → giám sát và xử lý sự cố**.

**Nguyên tắc cốt lõi:** *chỉ đưa vào context dữ liệu được phép trở thành đầu vào build*. Những file không cần thiết, đặc biệt là credential, cần được loại từ trước khi chúng có cơ hội xuất hiện trong `COPY`, build cache, layer, log hoặc artifact.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt build context, Dockerfile, image layer, builder cache và dữ liệu runtime.
2. Xác định đúng vị trí `.dockerignore` theo context root, kể cả khi dùng `-f`, Compose hoặc Dockerfile-specific ignore.
3. Viết và kiểm chứng các pattern thông dụng, `**`, phủ định `!` và ảnh hưởng của thứ tự rule.
4. Dùng chiến lược ignore theo ngôn ngữ và nhóm dữ liệu nhạy cảm mà không làm hỏng dependency/build.
5. Hiểu các giới hạn với `COPY`/`ADD`, named contexts, Git/remote contexts và BuildKit.
6. Thực hành kiểm tra file được bao gồm/loại trừ chỉ bằng **dữ liệu giả** trong thư mục lab.
7. Thiết kế các kiểm soát CI, secret scanning, build-context validation và ứng phó khi dữ liệu đã từng đi vào image.

## 2. Build context là gì và không phải là gì?

### 2.1. Phạm vi dữ liệu mà builder được cung cấp

Trong cách dùng phổ biến:

~~~bash
docker build -f docker/production.Dockerfile -t example/app:dev .
~~~

Lệnh này có:

- `docker/production.Dockerfile`: vị trí **Dockerfile** được chỉ định bằng `-f`.
- `.`: vị trí **build context**.
- `example/app:dev`: tag cho output image tại môi trường local.

**Chọn Dockerfile nằm trong thư mục `docker/` không tự khiến context root thành `docker/`.** Nếu tham số cuối vẫn là `.` ở root repository, context là toàn bộ repository (trừ những gì được loại bởi ignore rules tương ứng).

Sơ đồ logic:

~~~mermaid
flowchart LR
    C["Context root: repository/"] --> I[".dockerignore: chọn file cần gửi"]
    I --> B["Builder / BuildKit"]
    F["Dockerfile: các lệnh FROM/COPY/RUN"] --> B
    B --> L["Filesystem layers + image metadata"]
    L --> R["OCI artifact / registry"]
    X["Secrets runtime / PVC / host mount"] -.->|"Luồng dữ liệu riêng"| R
~~~

Một build context không phải:

- **Image cuối**: file trong context không nhất thiết được `COPY` vào image.
- **Một rootfs đang chạy**: container runtime có mount namespace, volumes, secrets và writable layer riêng.
- **Toàn bộ host filesystem**: với local directory context, phạm vi đầu vào mặc định xoay quanh directory context (trừ các nguồn bổ sung và cơ chế truy cập khác).
- **Ranh giới sandbox tuyệt đối**: một `RUN` có quyền mạng hoặc được cấp secret/SSH/extra context có thể tiếp cận nguồn dữ liệu khác ngoài local context.

### 2.2. Ba câu hỏi cần tách riêng

| Câu hỏi | Điều cần kiểm tra | Lý do |
|---|---|---|
| File có trong context không? | Context root, `.dockerignore` và các build contexts khác | Builder có thể nhận file làm input |
| File có vào image không? | `COPY`/`ADD`, `RUN`, multi-stage, image layers | Dữ liệu có thể tồn tại trong layer dù bị xóa ở layer sau |
| File có bị lộ cho bên khác không? | Builder/CI quyền, logs, cache, registry, remote artifacts | Image cuối sạch không chứng minh môi trường build sạch |

Ví dụ, một file `backup.sql` có trong context nhưng Dockerfile chỉ `COPY package.json` không tự động xuất hiện trong runtime layer. Tuy nhiên, với remote builder, việc giữ file dư thừa ở context vẫn là rủi ro dữ liệu và hiệu năng không đáng có. Chính sách nên **loại từ đầu**, không dựa vào việc một Dockerfile hiện tại chưa copy.

### 2.3. Vì sao build context là ranh giới tin cậy?

Builder có thể là daemon trên máy cá nhân, một BuildKit instance trong CI hoặc dịch vụ build từ xa. Tập input cần được xem như dữ liệu chuyển qua một **trust boundary**:

- Người quản trị builder có quyền gì đối với source/context?
- Những file nào có credential hoặc dữ liệu khách hàng?
- Cache có thể được chia sẻ giữa các team không?
- Builder có thể upload artifacts/cache lên registry nào?
- CI có ghi command/output chứa thông tin của context ra log không?

`.dockerignore` làm giảm dữ liệu đi qua đường context. **Nó không thể ngăn một người đã được cấp quyền truy cập source đọc source, hoặc ngăn mọi chương trình build tùy ý gửi file bằng đường khác.** Kết hợp với repo access control, bảo vệ builder và secret management.

## 3. File .dockerignore được tìm và áp dụng ở đâu?

### 3.1. Local directory context

Với:

~~~bash
cd /work/project
docker build -t example/app:dev .
~~~

Docker tìm file ignore phù hợp trong **root của build context**, tức `/work/project/.dockerignore` trong trường hợp phổ biến. File này là danh sách các pattern được Docker build tooling xử lý để loại file/directory không cần chuyển vào context.

Ví dụ:

~~~text
project/
├── .dockerignore         <-- ignore của context project/
├── Dockerfile
├── src/
├── .git/
└── secrets/
~~~

Nếu thay tham số context:

~~~bash
docker build -f Dockerfile -t example/app:dev ./src
~~~

Context chuyển thành `./src`; Dockerfile vẫn được chọn bằng `-f`, nhưng những lệnh `COPY` và phạm vi ignore phải được đánh giá theo **context mới**. Không mặc định root `.dockerignore` ở project vẫn áp dụng như cũ.

### 3.2. Dockerfile-specific ignore

Các phiên bản Docker/BuildKit hỗ trợ **Dockerfile-specific ignore file** được đặt cạnh Dockerfile, với tên `<Dockerfile-name>.dockerignore`.

Ví dụ:

~~~text
project/
├── .dockerignore
├── src/
├── test/
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── runtime.Dockerfile
    └── runtime.Dockerfile.dockerignore
~~~

Khi build bằng:

~~~bash
docker build -f docker/runtime.Dockerfile -t example/runtime:dev .
~~~

File `docker/runtime.Dockerfile.dockerignore` có **độ ưu tiên cao hơn** root `.dockerignore` cho Dockerfile đó. Hãy kiểm thử chính xác trên Docker/BuildKit version thực tế thay vì tự giả định hai file luôn được hợp nhất. Một ignore file dành cho Dockerfile có thể khác đáng kể với rule chung, làm lộ một file mà team tưởng root ignore đã loại.

**Rủi ro quản trị:** reviewer chỉ đọc `.dockerignore` ở root nhưng pipeline production lại dùng Dockerfile-specific rules. Danh sách cần review phải bao gồm **toàn bộ biến thể Dockerfile và ignore** của các build profiles.

### 3.3. Docker Compose có context và Dockerfile tách biệt

Ví dụ:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
~~~

`context` xác định nguồn files; `dockerfile` chọn công thức build. Có thể có `additional_contexts` hoặc options khác tùy Compose/Buildx. Vì thế:

1. Đọc `build.context` từ cấu hình Compose đã được resolve.
2. Xác định Dockerfile nào thực sự được dùng.
3. Xác định root ignore hoặc Dockerfile-specific ignore nào được áp.
4. Kiểm tra named/additional contexts riêng.

Không suy từ tên Dockerfile `api.Dockerfile` rằng build chỉ nhận directory `api/`.

### 3.4. Dockerfile và .dockerignore có trường hợp xử lý đặc biệt

Ngay cả khi pattern loại `Dockerfile` hoặc `.dockerignore` khỏi context thông thường, builder có thể vẫn cần chuyển **chính các file điều khiển build** này để thực hiện build. Theo hành vi được Docker ghi nhận, các file điều khiển vẫn có thể được gửi phục vụ build nhưng **không được phép dùng `COPY`/`ADD` hoặc bind mount để đưa chúng vào image** khi đã bị ignore.

Vì vậy đừng lấy tổng byte context làm bằng chứng rằng **không có thông tin nào từ Dockerfile/ignore** được builder tiếp nhận. Tuyệt đối không đặt secret vào hai file này.

## 4. Cú pháp căn bản của .dockerignore

Một `.dockerignore` là văn bản thuần, mỗi dòng thường diễn tả một pattern:

~~~dockerignore
# Dòng bắt đầu bằng # ở cột đầu là chú thích.
.git
node_modules
dist
*.log
**/*.pem
.env
.env.*
secrets/
~~~

### 4.1. Các ký hiệu cần nhớ

| Cú pháp | Vai trò | Ghi chú kiểm tra |
|---|---|---|
| `# ...` | Chú thích khi `#` đứng ở đầu dòng theo quy tắc parser | Không nhầm với rule match file tên chứa ký tự `#` |
| `*` | Wildcard cho chuỗi ký tự phù hợp trong một thành phần đường dẫn | Không mặc định đi qua dấu `/` như `**` |
| `?` | Match một ký tự trong phạm vi pattern | Có thể dùng trong tên file cụ thể |
| `[ab]`, `[0-9]` | Match tập ký tự/khoảng theo glob-style | Cần kiểm tra cú pháp hợp lệ |
| `**` | Extension cho pattern qua nhiều cấp directory, gồm cả 0 cấp theo trường hợp hỗ trợ | Phù hợp khi muốn match file lồng sâu |
| `!pattern` | Loại trừ khỏi nhóm bị ignore, tức cho phép giữ lại | Thứ tự rule quyết định hiệu lực cuối |
| `/` | Ký hiệu phân cấp đường dẫn | Đường dẫn được đối chiếu theo root của context |

Docker dùng các quy tắc matching dựa trên Go path matching và mở rộng riêng (như `**`), không phải mọi tính năng của `.gitignore`. **Không copy một file `.gitignore` phức tạp sang `.dockerignore` mà không chạy kiểm chứng.**

### 4.2. Dấu slash đầu/cuối

Với các pattern đơn giản, Docker chuẩn hóa bớt dấu `/` đầu/cuối theo quy tắc thực thi hiện hành. Chẳng hạn các dạng `/foo/bar`, `foo/bar`, `foo/bar/` có thể được xử lý tương đương trong các ví dụ tài liệu Docker.

Nhưng không nên dựa vào suy luận mơ hồ từ dấu slash để giải quyết toàn bộ đường dẫn lồng sâu. Với file quan trọng, viết rule minh bạch và kiểm tra cụ thể:

~~~dockerignore
# File ở root:
.env
# File có cùng tên trong các cấp thư mục:
**/.env
# Cả nhóm file nhạy cảm:
**/*.key
**/*.pem
~~~

**Đặc biệt:** match file ở root và nested directories là việc cần test khi triển khai, thay vì giả định một wildcard sẽ bao phủ mọi cấp directory.

### 4.3. Dòng trống, chuẩn hóa đường dẫn và dấu chấm

Docker có bước xử lý/chuẩn hóa patterns, trong đó blank lines không đóng vai trò rule; một pattern chỉ là `.` có ngoại lệ lịch sử và không nên được dùng làm policy để “chặn mọi file”.

Đừng nhầm với **tham số dấu chấm ở cuối lệnh `docker build .`**, vốn là đường dẫn context. Hai dấu chấm này không phải cùng một khái niệm.

### 4.4. Pattern file và pattern directory

Ví dụ:

~~~text
source/
├── README.md
├── debug.log
├── internal/
│   ├── key.pem
│   └── guide.md
└── nested/
    └── debug.log
~~~

Với ignore:

~~~dockerignore
**/*.log
**/*.pem
~~~

Mục tiêu là loại mọi log và PEM ở cả thư mục sâu, trong khi giữ README và guide. Khi dùng pattern rộng như `*.log`, phải kiểm tra phiên bản/semantics để chắc nested logs cũng bị loại như kỳ vọng. Chọn `**/*.log` để thể hiện ý định nhiều cấp rõ ràng hơn.

## 5. Thứ tự rule và phủ định bằng dấu !

### 5.1. Rule cuối cùng match quyết định

Với `.dockerignore`, thứ tự có ý nghĩa đặc biệt khi sử dụng `!`. Ví dụ:

~~~dockerignore
*.md
!README*.md
README-secret.md
~~~

Trong nhóm file Markdown được match:

- `notes.md` bị loại.
- `README.md` được đưa trở lại nhờ rule phủ định.
- `README-secret.md` lại bị loại vì rule cuối match nó.

Nếu đổi dòng `README-secret.md` lên trước `!README*.md`, kết quả có thể khác. **Đừng sắp xếp ignore rules theo alphabet tự động** nếu không kiểm thử phủ định.

### 5.2. Mô hình mặc định cho phép rồi loại trừ

Phần lớn repository dùng *denylist*:

~~~dockerignore
.git
**/.env
**/*.log
node_modules
test-results
~~~

Tất cả file không match sẽ còn trong context. Cách này đơn giản nhưng dễ bỏ sót loại file nhạy cảm mới. Do đó phải kết hợp `COPY` có chọn lọc, secret scanning, reviews và policy, không chỉ trông cậy denylist.

### 5.3. Mô hình cho phép rất hẹp

Với dự án nhỏ, có thể thiết kế allowlist bằng phủ định:

~~~dockerignore
# Ý tưởng: mặc định không đưa vào những gì không được giữ lại.
*
!package.json
!package-lock.json
!src
!src/**
~~~

Đây là **mẫu cần kiểm thử trên builder đang dùng**, nhất là việc re-include thư mục cha và nội dung lồng sâu. Một file mới như `src/config/private-token.json` có thể vô tình được giữ vì tất cả `src/**` được allow. Không nên xem allowlist tự thân là cơ chế bảo vệ tuyệt đối nếu toàn bộ source directory còn chứa secrets.

### 5.4. Phủ định nested directories dễ gây nhầm

Giả sử:

~~~dockerignore
data/
!data/public/config.json
~~~

Đừng tự kết luận file `data/public/config.json` chắc chắn trở lại context ở mọi môi trường: việc match, khôi phục đường dẫn và xử lý directory có những chi tiết cần kiểm chứng. Một phiên bản rõ ý định hơn có thể re-include directory cha theo nhu cầu, nhưng vẫn phải test kết quả với tập file mẫu.

**Quy tắc kiểm chứng thực tế:** tạo một lab context chứa file “phải được đưa vào” và “phải bị loại”, build thử qua `COPY` hoặc kiểm tra công cụ được phê duyệt. Không dựa vào việc đọc pattern bằng mắt.

## 6. Chọn nhóm file cần loại trừ theo rủi ro

### 6.1. Nhóm bí mật và định danh

Những file cần xem xét loại theo chính sách tổ chức:

| Nhóm | Ví dụ tên/đường dẫn | Vì sao nguy hiểm |
|---|---|---|
| Environment config có credential | `.env`, `.env.local`, `**/.env.*` | Có thể chứa API key, database password, endpoints nội bộ |
| Private keys | `*.pem`, `*.key`, `id_rsa`, `id_ed25519` | Có thể dùng để xác thực nếu key thật |
| Cloud/Kubernetes credentials | `.aws/`, `.kube/`, `service-account.json` | Có thể cấp quyền đọc/ghi hạ tầng |
| Package registry auth | `.npmrc`, `.pypirc`, `pip.conf`, `NuGet.Config` theo nội dung | Có thể chứa token phân phối package |
| TLS/private material | `*.p12`, `*.pfx`, `*.jks` | Có thể là keystore hoặc chứng chỉ/khoá |
| Dumps/backups | `*.sql`, `*.dump`, `*.bak`, `backups/` | Dữ liệu khách hàng hoặc thông tin hệ thống |
| Infrastructure state | `*.tfstate`, `*.tfstate.*` | Có thể chứa thông tin nhạy cảm do provider xuất ra |
| Debug output | `*.log`, core dumps, crash reports | Có thể chứa memory, request payload, secrets |

Danh sách này cần **điều chỉnh theo repo**. Không phải mọi file `.pem` đều là private key, và một số file cấu hình công khai có thể là input build hợp lệ. Nếu cần dùng certificate public, đưa vào đường dẫn có chủ đích, giải thích lý do và kiểm tra rule exception hẹp.

### 6.2. Nhóm không cần cho build

~~~dockerignore
# Git và công cụ phát triển:
.git
.idea
.vscode
**/.DS_Store

# Test artifacts và local logs:
coverage
test-results
**/*.log

# Dependency cache, có thể không cần nếu Dockerfile cài từ lockfile:
node_modules
.venv
venv
__pycache__
.pytest_cache
.mypy_cache

# Build artifacts local không nên copy nếu CI tự tạo:
dist
build
target
~~~

**Chú ý ngoại lệ:** `dist` có thể là artifact hợp lệ khi pipeline chủ động build trước Docker và image chỉ đóng gói output đã kiểm chứng. `target` có thể là đầu vào của một Dockerfile Java build từ binary. Không copy nguyên mẫu rồi khiến build lỗi; xác định rõ ai tạo artifact, dùng input nào và có cần rebuild trong container hay không.

### 6.3. Dữ liệu được phép copy phải được xác định từ Dockerfile

Lập bảng input:

| Lệnh Dockerfile | File context cần có | Có cần giữ file khác không? |
|---|---|---|
| `COPY package.json package-lock.json ./` | Hai file manifest/lock | Không cần `node_modules` từ developer nếu cài lại |
| `COPY src/ ./src/` | Source build phù hợp | Không cần coverage, .git, local secrets |
| `COPY requirements.txt ./` | Dependency manifest | Không cần `.venv` local |
| `COPY target/app.jar /app/app.jar` | JAR đã build trong pipeline | Cần bảo đảm JAR có provenance, không cần toàn bộ `target` |
| `COPY --from=build /out/app /app` | Không lấy từ local context ở bước này | Artifact nằm trong stage trước, vẫn cần review stage ấy |

Thiết kế ngược từ các `COPY` thực tế thường hiệu quả hơn việc chỉ thêm vài đuôi file vào ignore.

## 7. Phối hợp .dockerignore với COPY và ADD

### 7.1. COPY . . là nơi rủi ro tăng nhanh

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

**Đoạn trên chỉ minh họa rủi ro phạm vi copy**, không phải Dockerfile production khuyến nghị. Với `COPY . .`, mọi file còn lại trong build context phù hợp với nguồn COPY đều có khả năng xuất hiện trong một image layer. Nếu `.dockerignore` thiếu `.env` hoặc dump dữ liệu, việc xóa ở layer sau không bảo đảm xóa bytes khỏi layer cũ.

Nên ưu tiên Dockerfile tường minh:

~~~dockerfile
# TEMPLATE: phiên bản/digest thực phải được pin và xác minh theo policy.
FROM example.registry/approved/node:release@sha256:<VERIFIED_DIGEST>
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
~~~

Dockerfile này là **mẫu chưa build được** do placeholder digest. Nó diễn đạt ý định: chỉ copy dependency manifests và source ứng dụng. Trên dự án thật còn cần xử lý quyền sở hữu file, runtime image, TLS CA, health checks và kiểm thử security context.

### 7.2. .dockerignore và COPY giải quyết hai vấn đề khác nhau

| Biện pháp | Cấp độ bảo vệ | Giới hạn |
|---|---|---|
| `.dockerignore` | Loại file khỏi local context được chuẩn bị cho builder | Không tự bảo vệ remote downloads, named contexts hoặc runtime secrets |
| `COPY` chọn lọc | Chỉ đặt file cần thiết vào filesystem layer | File dư còn có thể được cung cấp trong context nếu không ignore |
| Multi-stage | Chỉ copy artifact cần thiết từ build stage sang final stage | Builder cache/logs vẫn có thể giữ dữ liệu |
| BuildKit secret mounts | Cấp secret tạm trong `RUN` mà không tự thêm vào layer | Lệnh bên trong `RUN` vẫn có thể copy/log/exfiltrate secret |
| Secret scan/CI policy | Phát hiện sai sót còn lại | Không có công cụ nào bảo đảm không có false negative |

**Không thay thế biện pháp này bằng biện pháp kia.** Chúng nên bổ sung theo nguyên tắc phòng thủ nhiều lớp.

### 7.3. ADD có thể nhận nguồn khác local context

`ADD` có những khả năng về nguồn và archive khác `COPY`, tùy Dockerfile frontend. `.dockerignore` chỉ kiểm soát phần **build context liên quan**; nó không phải tường lửa chặn mọi URL hay cơ chế xác minh remote artifact.

Nếu cần tải dependency từ xa, xác minh HTTPS/TLS, provenance, checksum/chữ ký, khóa version, network egress và cache policy. Tránh tải script từ nguồn không kiểm chứng rồi thực thi trong bước build.

### 7.4. Không dùng đường dẫn ngoài context làm lối tắt

Với local directory context `./service`, không nên viết Dockerfile dựa vào `COPY ../secrets ...` hoặc giả định builder có thể tự đọc các tệp ở thư mục cha. Cách xử lý path vượt context có thể khác theo builder/frontend, nhưng **không được coi đó là đường hợp lệ để đưa dữ liệu ngoài context vào image**. Chọn context root rõ ràng, thêm các nguồn hợp lệ bằng cơ chế được review.

## 8. Mẫu .dockerignore theo hệ sinh thái

Những mẫu dưới đây là **điểm khởi đầu để review, không phải chính sách dùng nguyên xi**. Dự án thực có thể yêu cầu build artifacts, fixtures hay source-generated files nằm trong một số đường dẫn bị gợi ý exclude.

### 8.1. Node.js / TypeScript

~~~dockerignore
.git
node_modules
coverage
.next/cache
.npm
**/*.log
.env
.env.*
**/.env
**/.env.*
**/.npmrc
secrets/
~~~

Nếu Next.js/React app được build trước ở pipeline và chỉ package `dist` hoặc `.next/standalone`, không tự ignore toàn bộ output cần thiết. Cần xác định một flow nhất quán: **build trong container** hay **đóng gói artifact được build ngoài**.

### 8.2. Python

~~~dockerignore
.git
.venv
venv
__pycache__
**/__pycache__
**/*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
htmlcov
**/*.log
.env
.env.*
**/.env
**/.env.*
secrets/
~~~

Tùy dự án, source-generated files, `wheels/` hoặc `dist/` có thể là input. Nếu Dockerfile dùng `pip install -r requirements.txt`, ưu tiên lock/digest dependency được kiểm soát, không copy `.venv` trên máy developer vào image.

### 8.3. Java / Gradle / Maven

~~~dockerignore
.git
.gradle
**/.gradle
**/*.log
.idea
.settings
.classpath
.project
.env
.env.*
**/.env
**/.env.*
secrets/
~~~

Không tự ignore `target/` hoặc `build/` nếu Dockerfile final image **thực sự copy JAR đã được CI build** từ đó. Nếu chọn multi-stage build Java trong Docker, có thể ignore local build output, chỉ giữ source + wrapper + build descriptors cần thiết.

### 8.4. Go / Rust / C/C++

~~~dockerignore
.git
**/*.log
.env
.env.*
**/.env
**/.env.*
secrets/
tmp/
coverage/
~~~

Không mặc định loại `vendor/`, `Cargo.lock`, `go.sum`, source-generated headers hoặc toolchain files; chúng có thể quyết định tính tái lập build. Xác định dependency strategy và kiểm tra file nào builder cần thật.

### 8.5. Thêm quy tắc theo chính sách secrets chung

Ví dụ cho repository đa ngôn ngữ:

~~~dockerignore
# Credentials và dữ liệu cá nhân không bao giờ cần vào context:
**/.env
**/.env.*
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.kube
**/.npmrc
**/*.tfstate
**/*.tfstate.*
**/*.p12
**/*.pfx

# Dữ liệu vận hành và công cụ developer:
.git
.idea
.vscode
**/*.log
test-results
coverage
backups
~~~

Nếu có file extension match false positive (ví dụ public certificate), tạo ngoại lệ **hẹp đã được review và test**, không mở lại cả directory. Với repository có symlinks hoặc generated files, test thêm đường dẫn thực được builder nhìn thấy.

## 9. BuildKit, named contexts và ranh giới của .dockerignore

### 9.1. Không phải mọi input đều đến từ context mặc định

BuildKit/buildx hỗ trợ những cách đưa input vào build ngoài context chính:

- Named build contexts truyền qua `--build-context`.
- Context là Git repository, URL hoặc tar archive.
- Bind mounts trong build stage theo Dockerfile frontend.
- Secret/SSH mounts phục vụ một lệnh build.
- Source/artifact lấy từ một build stage khác.

Mỗi nguồn có **phạm vi, quyền và chính sách tin cậy riêng**. Chỉnh `.dockerignore` của default context không mặc nhiên loại dữ liệu từ một **named context khác**.

Ví dụ về ý tưởng:

~~~bash
# Mẫu minh họa; build yêu cầu Dockerfile đã hỗ trợ named context.
docker buildx build \
  --build-context docs=./approved-docs \
  -f Dockerfile \
  -t example/app:lab \
  .
~~~

Build trên có default context `.` và named context `docs`. Khi Dockerfile dùng dữ liệu từ `docs`, phải đánh giá chính xác file trong `approved-docs` được cung cấp thế nào, ignore rules phù hợp và quyền builder. Không đánh đồng `.dockerignore` của default context với chính sách chung cho mọi input.

### 9.2. BuildKit không đồng nghĩa context được chuyển toàn bộ ngay từ đầu

BuildKit có thể tối ưu và chỉ truyền những file thực sự cần trong một số kịch bản. Điều đó làm cải thiện hiệu năng nhưng **không được dùng để thay chính sách ignore**:

- Đường dùng file có thể đổi khi Dockerfile được sửa.
- Một `COPY . .` mới có thể mở rộng dữ liệu được tiêu thụ.
- Remote builders, named contexts và cache behavior khác nhau theo phiên bản.
- “Hôm nay chưa thấy file trong log” không bảo đảm file không được phép gửi ngày mai.

Do đó, giữ `.dockerignore` và selective `COPY` như **hàng rào thiết kế**, không dựa hoàn toàn vào tối ưu của BuildKit.

### 9.3. BuildKit secret mount tách khỏi ignore

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token,required=true \
    test -s /run/secrets/package_token
~~~

Trong bước build được hỗ trợ, secret mount cấp file tạm cho `RUN` mà **không tự đưa secret file vào filesystem layer**. Nó phục vụ nhu cầu khác `.dockerignore`: ignore **ngăn file local không cần thiết vào context**, còn secret mount **cấp input nhạy cảm đúng thời điểm** qua kênh chuyên dụng.

Không yêu cầu copy secret vào context để BuildKit secret mount hoạt động. Trong CI, dùng secret store/credential delegation và đường dẫn nguồn được bảo vệ. Một lệnh build vẫn có thể cố tình echo/copy secret, nên cần thêm review, least privilege và network controls.

### 9.4. Remote caches không được xử lý bởi một rule ignore

Nếu một build trước đó đã chứa private file trong layer hoặc cache, cập nhật `.dockerignore` **không xóa dữ liệu ở cache cũ**. Cần quản lý cache retention, quyền truy cập và cleanup theo runbook. Với remote cache xuất vào registry, xác định object, account và các bản sao liên quan; không chạy prune toàn host/CI không kiểm soát.

## 10. Git, remote tar và những context không phải thư mục local

### 10.1. Build trực tiếp từ Git

Một số workflow sử dụng repository Git làm build context:

~~~bash
# Mẫu tham chiếu, cần thay URL và ref bằng nguồn đã được phê duyệt.
docker buildx build \
  -t example/app:lab \
  'https://git.example.org/team/app.git?branch=release'
~~~

Khi dùng remote Git context theo khả năng của BuildKit/Buildx, builder có thể là bên fetch repository thay vì máy của developer gửi toàn bộ thư mục local. Những câu hỏi bắt buộc:

1. Ref là nhánh mutable hay commit được khóa? Nội dung commit có được xác minh không?
2. `.dockerignore` nào nằm trong revision mà builder thực sự nhận?
3. Có file được tạo ở local nhưng chưa commit mà CI đang mong đợi không?
4. Build engine đã clone/fetch Git như thế nào; có credential SSH/HTTP không?
5. Repository có submodules, LFS, generated files hoặc Git metadata liên quan không?

Build context từ Git không tự giống context local. Ví dụ file chỉ nằm trong working tree, chưa commit, thường không xuất hiện trong remote Git context. Ngược lại, file secret đã commit vào repository có thể được fetch theo quyền Git dù `.dockerignore` loại nó khỏi context dùng cho `COPY`.

### 10.2. Thư mục .git và BuildKit

Với một số phiên bản BuildKit và Git context, metadata `.git` mặc định không được giữ trong context checkout theo cơ chế builder; có tùy chọn như `BUILDKIT_CONTEXT_KEEP_GIT_DIR=1` khi cần Git metadata trong bước build.

Không bật giữ `.git` chỉ vì một lệnh build muốn biết commit hash. Cân nhắc:

- Cấp commit ID từ CI metadata đã được xác minh.
- Ghi revision/provenance vào image labels/attestation mà không đóng gói lịch sử Git.
- Nếu cần Git metadata để build, giới hạn phạm vi, secrets và quyền.
- Kiểm tra `.dockerignore` cho các local directory contexts riêng.

Git history có thể chứa code đã xóa, URLs riêng hoặc credentials cũ; loại `.git` khỏi context local giúp giảm rủi ro nhưng **không xóa Git history trên server**.

### 10.3. Remote tar context

Khi builder nhận một tar archive hoặc context từ URL, **phía tạo archive** và **phía đọc archive** trở thành các thành phần trong threat model. Phải biết archive có những file nào, nguồn có tin cậy không và ignore rules nào thực sự được áp cho định dạng/workflow đó.

Không giả định root `.dockerignore` trên workstation kiểm soát được một tarball đã được tạo ở nơi khác. Nếu pipeline tự đóng gói context, cần kiểm thử nội dung tar **trước khi gửi** và bảo đảm dữ liệu riêng tư không bị đưa vào archive.

### 10.4. Build không có filesystem context

Docker/BuildKit hỗ trợ các trường hợp build từ Dockerfile gửi qua stdin hoặc context đặc biệt. Nếu build không có filesystem context thông thường, `COPY` từ đường dẫn local có thể không khả dụng theo cách bạn kỳ vọng. Không dùng `.dockerignore` như một cách “sửa” lỗi thiếu context; phải xác định đúng loại input build.

### 10.5. So sánh các nguồn

| Nguồn | Ai chọn file đầu vào? | Kiểm tra quan trọng |
|---|---|---|
| Local directory `.` | Docker/BuildKit dựa trên thư mục context và ignore rules | Directory root, ignore file, Dockerfile-specific precedence |
| Git URL | Builder/remote Git fetch theo ref/config | Commit trust, Git credentials, ignore trong revision, submodules |
| Tar archive | Bên tạo archive và builder xử lý archive | File thực trong tar, nguồn, chữ ký/checksum |
| Named build context | Build orchestration cung cấp nguồn bổ sung | Phạm vi riêng, quyền truy cập, ignore và `COPY --from`/mount |
| Empty context | Dockerfile không có nguồn local thông thường | Tải dependencies/remote input và build access policy |

Kết luận: **kiểm soát theo từng nguồn**. Không có một `.dockerignore` duy nhất bảo vệ mọi loại build.

## 11. .dockerignore và .gitignore không thay thế nhau

Hai file có mục đích khác nhau:

| File | Tác động chính | Không bảo đảm |
|---|---|---|
| `.gitignore` | Quy tắc giúp Git bỏ qua file untracked trong working tree | File đã được track không tự mất; không trực tiếp giới hạn Docker context |
| `.dockerignore` | Giới hạn các file trong context được Docker build tooling dùng | Không ngăn Git commit, không xóa source/local file hoặc Git history |

Một file `.env` có thể nằm trong `.gitignore` nhưng nếu file đó vẫn có trên disk và `.dockerignore` không loại, nó có thể là input build context. Ngược lại, một file `secrets/dev.json` đã được Git track vẫn có thể bị `.dockerignore` loại khỏi context local nhưng Git remote vẫn chứa nó.

### 11.1. Tối thiểu hai tuyến phòng thủ

~~~text
Trước commit:
  pre-commit/CI secret scanning + Git access controls

Trước build:
  .dockerignore + selective COPY + context verification

Trong build:
  restricted builder + secret mounts + cache policy

Trước push:
  layer/history secret scan + SBOM + provenance + signed artifact

Trước chạy:
  registry/admission policy + least-privilege runtime
~~~

Chúng giải quyết các điểm rò rỉ khác nhau. Một pipeline trưởng thành **không dùng pass của secret scan để bỏ qua ignore**; cũng không coi ignore là bằng chứng source chưa từng có credential.

## 12. Tránh loại trừ quá mức làm hỏng build hoặc tạo kết quả sai

### 12.1. Không ignore dependency lockfile

Ví dụ Node.js:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
~~~

Nếu `.dockerignore` có `*.json`, build có thể không tìm được `package.json` và `package-lock.json`. Team không nên bỏ qua lockfile để build cho “qua lỗi”; dependency determinism và supply-chain control sẽ yếu hơn.

Tương tự: `poetry.lock`, `Pipfile.lock`, `go.sum`, `Cargo.lock`, Maven/Gradle descriptors và checksums phải được giữ nếu workflow sử dụng.

### 12.2. Không loại artifact do CI chủ động đóng gói

Hai workflow hợp lệ có thể khác nhau:

**Workflow A — build trong Docker:**

~~~text
Context cần source, manifest/lock, wrapper và scripts được duyệt.
Không cần dist/ hoặc target/ sinh ra từ máy developer.
~~~

**Workflow B — đóng gói artifact đã build ngoài Docker:**

~~~text
Context cần một artifact được CI tạo, kiểm thử và xác minh provenance.
Không nhất thiết cần toàn bộ source.
~~~

Nếu ignore `dist/` một cách máy móc trong workflow B, Dockerfile `COPY dist/app /app` sẽ lỗi. Cách xử lý là sửa rule đúng theo contract giữa CI và Dockerfile, không nới thành `COPY . .`.

### 12.3. Exception phải cụ thể

Với một trường hợp cần certificate public:

~~~dockerignore
**/*.pem
!certificates/public-root-ca.pem
~~~

Đây là ý tưởng cho một ngoại lệ hẹp, **phải kiểm tra file thực sự có trong context** và không nhầm với private key. Nếu file nằm trong directory đã bị ignore bởi rule khác, cần xem lại chuỗi phủ định và thứ tự rule.

Không dùng:

~~~dockerignore
**/*.pem
!certificates/**
~~~

nếu directory `certificates/` chứa nhiều file không được review; rule sau có thể cho phép vượt quá phạm vi cần thiết.

### 12.4. Xem xét license, policy và provenance files

`LICENSE`, notices, attribution, trusted CA bundles, schema migrations hoặc version metadata có thể cần thiết về mặt pháp lý/vận hành. Việc loại chúng có thể không gây lỗi build nhưng gây thiếu thông tin khi phát hành. Review không chỉ chú trọng bảo mật mà còn tính đầy đủ của artifact.

## 13. Hiệu năng: ít context hơn có thể nhanh và ổn định hơn

### 13.1. Phạm vi lợi ích

Loại các thư mục lớn như `node_modules`, `.git`, test outputs hoặc local caches thường có thể:

- Giảm khối lượng file metadata phải duyệt/xử lý.
- Giảm dữ liệu truyền tới remote builder trong workflow liên quan.
- Giảm khả năng các file local thay đổi vô tình làm ảnh hưởng cache key.
- Làm `COPY . .` ít nguy hiểm hơn **nếu vẫn tồn tại**, dù selective `COPY` tốt hơn.
- Giảm kích thước artifact nếu trước đây đã copy nhầm file.

Tác động cụ thể tùy builder, BuildKit optimizations, local/remote cache, network và Dockerfile. Không suy rằng giảm 1 GB directory luôn làm build nhanh hơn đúng số giây nào đó.

### 13.2. Đo đạc trước/sau

Trong lab/CI được phép:

~~~bash
docker buildx build --progress=plain \
  -f Dockerfile \
  -t local/context-measure:lab \
  .
~~~

Đọc thông tin liên quan `load .dockerignore`, `load build context` và `transferring context` trong log BuildKit nếu được phát ra. Ghi:

- Docker/Buildx/BuildKit version.
- Build context path và ignore file được áp.
- Tổng số file/dung lượng context theo công cụ đo phù hợp.
- Tốc độ build tại cùng điều kiện cache.
- Kết quả kiểm tra file nhạy cảm/không cần thiết.

**Không lấy riêng `transferring context: 2B` làm bằng chứng không có secret**. BuildKit có thể tối ưu, cache hoặc chỉ truyền những file được sử dụng; còn nhiều nguồn ngoài context và bản build trước. Đây là chỉ số hiệu năng, không phải kết quả kiểm thử bảo mật.

### 13.3. Cache và tính tái lập

`.dockerignore` ảnh hưởng tập file được dùng làm đầu vào của một số bước build. Nhưng một rebuild tái lập còn phụ thuộc:

- Base image digest.
- Package registry/repository snapshot và dependency lockfile.
- Toolchain/build args.
- Source files được cung cấp ở những context khác.
- Remote fetches, build timestamp và ngẫu nhiên của toolchain.

Đừng tuyên bố “build reproducible” chỉ vì đã ignore `.git` và `node_modules`.

## 14. Thực hành A — Quan sát file nào còn trong build context

**Mục tiêu:** dùng file giả để chứng minh `.dockerignore` loại dữ liệu khỏi `COPY .`. Bài lab không dùng secret thật, không push image lên registry và không cần root/privileged container.

### 14.1. Điều kiện

Cần Docker Engine/BuildKit trong môi trường lab mà bạn được phép sử dụng. Image `alpine:3.20` chỉ để minh họa; tổ chức thật cần pin digest của image đã được approve. Nếu máy không có Docker, đọc các bước như bài phân tích tĩnh, không tự chuyển sang daemon rootful/`sudo` trên máy chung.

### 14.2. Tạo thư mục tạm và file giả

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
mkdir -p "$LAB_DIR/nested" "$LAB_DIR/secrets" "$LAB_DIR/.git"

printf 'PUBLIC_LAB_DATA\n' > "$LAB_DIR/public.txt"
printf 'FAKE_TOKEN_NOT_VALID\n' > "$LAB_DIR/secrets/token.txt"
printf 'TEST_LOG_ONLY\n' > "$LAB_DIR/nested/error.log"
printf 'FAKE_ENV_NOT_A_SECRET\n' > "$LAB_DIR/.env"
printf 'FAKE_GIT_METADATA\n' > "$LAB_DIR/.git/marker"
~~~

Không đổi `LAB_DIR` thành `$HOME` hoặc source repository thật. Mọi dữ liệu trong lab chỉ là marker được sinh phục vụ kiểm chứng.

### 14.3. Viết ignore file và Dockerfile thử nghiệm

~~~bash
cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
.git
.env
**/.env
**/*.log
secrets/
IGNORE

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /inspection
# COPY . chỉ dùng trong lab để kiểm tra filter context.
COPY . .
RUN test -f /inspection/public.txt \
 && test ! -e /inspection/.env \
 && test ! -e /inspection/secrets/token.txt \
 && test ! -e /inspection/nested/error.log \
 && test ! -e /inspection/.git/marker \
 && echo "CONTEXT_FILTER_PASS"
CMD ["sh", "-c", "echo lab-only"]
DOCKERFILE
~~~

**Lưu ý học thuật:** `COPY . .` trong lab giúp quan sát file lọt qua filter, không phải hướng dẫn dùng `COPY . .` cho Dockerfile production.

### 14.4. Build và đọc kết quả

~~~bash
docker build --progress=plain --no-cache \
  -t local/dockerignore-context-demo:lab "$LAB_DIR"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/dockerignore-context-demo:lab
~~~

Nếu build pass ở bước `RUN`, ta có bằng chứng trong **mẫu này**:

1. File `public.txt` đã được copy.
2. Các marker `.env`, `.git/marker`, log và `secrets/token.txt` không có trong đường dẫn được test trong image.

Điều này **không chứng minh** các file đã biến mất khỏi working tree, Git server, CI logs hay cache của bản build cũ. Và phép test không thể tìm ra các loại dữ liệu chưa được biểu diễn bằng fixture.

### 14.5. Bài tập thay một rule

Trên thư mục lab, tạm bỏ dòng `secrets/` khỏi `.dockerignore` rồi build lại. Nếu Dockerfile vẫn chứa lệnh `test ! -e /inspection/secrets/token.txt`, build phải thất bại khi file giả được copy, trong điều kiện builder đã áp context như dự kiến.

**Không tạo tình huống tương tự bằng token thật.** Mục đích là xác minh một rule thiếu có thể làm thay đổi đầu vào build.

### 14.6. Dọn lab

Chỉ sau khi kiểm tra `LAB_DIR` thật sự là thư mục tạm mới tạo và không chứa dữ liệu nào khác:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
docker image rm local/dockerignore-context-demo:lab

# Các đường dẫn dưới đây chỉ được dùng cho thư mục lab đã xác minh.
rm -f -- "$LAB_DIR/public.txt" "$LAB_DIR/.env"
rm -f -- "$LAB_DIR/nested/error.log"
rm -f -- "$LAB_DIR/secrets/token.txt"
rm -f -- "$LAB_DIR/.git/marker"
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore"
rmdir -- "$LAB_DIR/nested" "$LAB_DIR/secrets" "$LAB_DIR/.git" "$LAB_DIR"
~~~

Nếu biến bị mất/khác thư mục dự kiến, **không chạy phần dọn**. Không dùng `docker system prune` hoặc xóa thư mục ngoài phạm vi để “dọn cho sạch”.

## 15. Thực hành B — Kiểm tra thứ tự ! và rule cuối

**Mục tiêu:** chứng minh kết quả match không chỉ phụ thuộc sự tồn tại của `!` mà còn thứ tự các rule.

### 15.1. Tạo context khác trong một lab riêng

~~~bash
NEG_LAB="$(mktemp -d)"
chmod 700 "$NEG_LAB"
printf 'README_PUBLIC\n' > "$NEG_LAB/README.md"
printf 'DOC_PRIVATE_LAB_MARKER\n' > "$NEG_LAB/README-secret.md"
printf 'NOTES_LAB_MARKER\n' > "$NEG_LAB/notes.md"

cat > "$NEG_LAB/.dockerignore" <<'IGNORE'
*.md
!README*.md
README-secret.md
IGNORE
~~~

### 15.2. Dockerfile kiểm tra

~~~bash
cat > "$NEG_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /check
COPY . .
RUN test -f README.md \
 && test ! -e README-secret.md \
 && test ! -e notes.md \
 && echo "ORDER_TEST_PASS"
CMD ["true"]
DOCKERFILE

docker build --progress=plain --no-cache \
  -t local/dockerignore-order-demo:lab "$NEG_LAB"
~~~

Nếu kết quả pass, thứ tự **ignore Markdown → re-include README → exclude README-secret lần nữa** đã làm đúng ý định trên fixture.

### 15.3. Đổi thứ tự để quan sát

Thử chuyển `README-secret.md` lên dòng trước `!README*.md`. Trên builder áp dụng nguyên tắc rule cuối match, `README-secret.md` có thể được re-include. Bài kiểm tra phải báo thất bại với test cũ, minh họa vì sao việc “format/sắp xếp lại” ignore rules cần regression tests.

Sau bài lab, quay về rule an toàn và chỉ dọn đúng image/thư mục riêng của lab. Không sử dụng bài kiểm tra này với file nhạy cảm thật.

### 15.4. Ghi kết luận

| File | Rule cuối có tác dụng | Kết quả ban đầu |
|---|---|---|
| `README.md` | `!README*.md` | Được giữ |
| `README-secret.md` | `README-secret.md` | Bị loại |
| `notes.md` | `*.md` | Bị loại |

Đây là nơi nên áp test **âm tính**: không chỉ xác nhận file cần thiết còn đó, mà còn xác nhận file cần loại thực sự không còn.

## 16. Thực hành C — Dockerfile-specific ignore có thể thay đổi phạm vi

**Mục tiêu:** quan sát vì sao review root `.dockerignore` chưa chắc đủ khi build có nhiều Dockerfile.

### 16.1. Cấu trúc kiểm thử

~~~text
specific-ignore-lab/
├── .dockerignore                  # Có rule: private-demo/
├── public.txt
├── private-demo/
│   └── fake.txt                  # Chỉ chứa DEMO, không có secret
└── docker/
    ├── audit.Dockerfile
    └── audit.Dockerfile.dockerignore
~~~

Tạo root ignore:

~~~dockerignore
private-demo/
~~~

Và Dockerfile-specific ignore với nội dung:

~~~dockerignore
**/*.log
~~~

Với các Docker/BuildKit phiên bản hỗ trợ precedence như tài liệu, ignore file cạnh Dockerfile sẽ được ưu tiên. Việc chỉ kiểm tra root ignore có thể khiến reviewer **tưởng file `private-demo/fake.txt` đã bị exclude**, nhưng thực tế pattern đó không có trong bộ rule áp dụng.

### 16.2. Lệnh minh họa

~~~bash
# Chạy tại root của specific-ignore-lab khi có đủ file demo.
docker build --progress=plain \
  -f docker/audit.Dockerfile \
  -t local/specific-ignore-demo:lab \
  .
~~~

Tạo một Dockerfile kiểm tra `COPY . /inspection` và `RUN test` để xác nhận một file giả có xuất hiện không. Sau đó thêm `private-demo/` vào **đúng Dockerfile-specific ignore** và test lại. Không push image demo có file giả nếu không cần.

**Bài học:** một repository có thể có nhiều build targets. Security team phải map được:

~~~text
Build target
  → context root
  → Dockerfile thực dùng
  → ignore file có hiệu lực
  → named/remote inputs
  → tập artifact cần kiểm tra
~~~

Không dùng suy đoán “root ignore áp cho mọi thứ” thay bằng kiểm thử thực nghiệm trên pipeline thật.

## 17. Đưa kiểm tra .dockerignore vào CI

### 17.1. Chính sách có thể kiểm thử

Một CI gate tối thiểu nên:

1. Xác định từng **build target** mà pipeline hỗ trợ (production, test, debug, multi-platform).
2. Resolve context root và Dockerfile của target.
3. Xác định ignore file được áp, gồm Dockerfile-specific khi có.
4. Chặn các pattern nguy hiểm hoặc thiếu rule theo policy tổ chức, nhưng không chỉ kiểm tra bằng regex.
5. Build với **fixture chỉ chứa dữ liệu giả** để xác minh file bị loại.
6. Quét secret ở source/Git và final artifact (bao gồm layers/history khi cần).
7. Ghi evidence không chứa secret: digest, rule version, path test, result và builder version.

### 17.2. Kiểm tra trước commit

Một hook/linter có thể yêu cầu:

- Repository có `.dockerignore` khi build local context.
- Không commit những file như `.env`, private keys, local credential stores.
- Không dùng `COPY . .` nếu không có lý do được duyệt và kiểm thử context.
- Không dùng `ARG`/`ENV` để truyền secret thật.
- Các Dockerfile-specific ignore được đưa vào review.

Nhưng **kiểm tra có file `.dockerignore` là chưa đủ**: một file rỗng vẫn đáp ứng quy tắc có mặt; một rule phủ định sai có thể mở lại path nhạy cảm.

### 17.3. Mô hình gate dữ liệu giả

~~~yaml
# PSEUDO-POLICY: không phải schema CI chính thức.
docker_context_policy:
  require_ignore_file_for_local_directory_context: true
  require_build_target_inventory: true
  deny_sensitive_file_classes:
    - env_and_local_configuration
    - private_keys
    - cloud_or_kubernetes_credentials
    - data_backups
  require_negative_fixture_tests: true
  require_selective_copy_review: true
  review_dockerfile_specific_ignore: true
  check_remote_and_named_contexts: true
  require_source_secret_scan: true
  require_image_layer_and_history_scan: true
  evidence:
    include_builder_version: true
    include_image_digest: true
    redact_sensitive_values: true
~~~

Đoạn YAML này chỉ biểu đạt **ý tưởng quản trị**, không được gửi trực tiếp cho Kubernetes hay một CI engine. Cần chuyển từng thuộc tính thành rule có bằng chứng và xác định ai chịu trách nhiệm duy trì rule.

### 17.4. Không đưa chính secret vào test

Regression test chỉ cần một file tên `secrets/fake-token.txt` với nội dung `FAKE_TOKEN_NOT_VALID` để kiểm tra hành vi. Nếu dùng key production làm fixture, **bản thân quá trình kiểm thử đã tạo sự cố**.

Với secret scanning thực tế, dùng test vectors công khai hoặc credentials giả được thiết kế để không hoạt động, không paste token thật vào issue để hỏi scanner có nhận ra không.

### 17.5. Build matrix là điều kiện bắt buộc

| Target | Ví dụ context | Dockerfile | Điều cần test |
|---|---|---|---|
| API production | `services/api` | `Dockerfile` | Không có `.env`, credentials, local caches |
| UI build | `services/ui` | `docker/build.Dockerfile` | Các file Node/TS cần build còn, secret bị loại |
| CI test image | Root repository | `docker/test.Dockerfile` | Fixtures test phù hợp, không copy secrets |
| Debug image | Root repository | `docker/debug.Dockerfile` | Không mở rộng context ngoài policy hoặc có ngoại lệ |
| Multi-platform | Context chung | Dockerfile tương ứng | Cùng bộ rule và input hợp lệ trên từng platform |

Không đảm bảo production an toàn chỉ vì test image đã dùng ignore đúng. Các target có Dockerfile-specific ignore có thể khác nhau.

## 18. Chẩn đoán khi COPY báo file không tồn tại

### 18.1. Các nguyên nhân thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
|---|---|---|
| `COPY file.txt /app/` không tìm được file | File không nằm dưới context root | Xem đối số cuối của `docker build` |
| File có trên disk nhưng COPY thất bại | `.dockerignore` hoặc Dockerfile-specific ignore đã loại | Xem rule có hiệu lực và thứ tự phủ định |
| Compose build khác CLI build | `build.context`, `dockerfile` hoặc additional contexts khác | Resolve cấu hình Compose và build target |
| Chỉ CI lỗi, local chạy được | File chỉ tồn tại local/untracked hoặc được tạo bởi bước chưa chạy | Kiểm tra input artifact và Git commit |
| Git remote build thiếu file | File chưa commit, submodule/LFS/remote revision khác | Kiểm tra ref và fetch semantics |
| File đã có ở builder stage nhưng final không thấy | Multi-stage chưa `COPY --from` đúng | Kiểm tra stage output, không đổ lỗi .dockerignore ngay |
| File ở named context nhưng default COPY không thấy | Đã chọn sai context/source | Kiểm tra `--build-context` và Dockerfile source |
| File certificate bị ignore | Rule `**/*.pem` quá rộng | Dùng public certificate allow hẹp, test và review |

### 18.2. Trình tự debug không nới bảo mật

1. Ghi chính xác build command và current working directory.
2. Xác định context root, Dockerfile path, build target và builder version.
3. Đọc root `.dockerignore` và Dockerfile-specific ignore (nếu tồn tại).
4. Tìm rule match path thất bại; kiểm tra negation/order.
5. Xác minh file có tồn tại trong **source context được phép**, không chỉ trên máy developer.
6. Kiểm tra symlink, generated artifact, file naming/case sensitivity và Git/CI source.
7. Tạo fixture hoặc test có chủ đích, không thêm secret thật.
8. Sửa rule tối thiểu, chạy test khẳng định các file nhạy cảm khác vẫn bị loại.

Không khắc phục lỗi build bằng cách **xóa toàn bộ `.dockerignore`** hoặc đặt `COPY ..` để tìm file ngoài context. Một lỗi “not found” có thể là bằng chứng bảo vệ đang hoạt động đúng.

### 18.3. Dữ liệu đầu ra của Docker build có thể bị cắt gọn

Với BuildKit, log quá ngắn có thể khiến người xem không thấy thông tin cần thiết. `--progress=plain` thường giúp quan sát build steps, nhưng output vẫn chịu builder/logging settings. Không chạy debug mode ghi toàn bộ environment variables hoặc credentials để tìm lỗi; ưu tiên metadata đã redacted.

## 19. Threat model của build context

### 19.1. Tài sản

- Source code và thuật toán nội bộ.
- Secrets của CI, developer và runtime: API keys, SSH keys, kubeconfig, registry credentials.
- Dữ liệu khách hàng trong database dump, logs hoặc test fixtures.
- Image layers/cache, remote builder storage và OCI registry.
- Build provenance/SBOM và quyền của hệ thống deploy.

### 19.2. Đối thủ và đường lộ dữ liệu

| Kịch bản | Tiền điều kiện | Hậu quả | Biện pháp |
|---|---|---|---|
| Developer thêm `COPY . .` | Context có `.env` chưa ignore | Credential được đóng trong image layer | Ignore file, selective COPY, secret scan |
| Build remote từ directory quá rộng | Repo chứa backups/credentials | Builder nhận input ngoài phạm vi cần thiết | Thu hẹp context, phân tách service |
| Dockerfile-specific ignore thiếu rule | CI dùng Dockerfile phụ, root ignore đúng nhưng không có hiệu lực | File bí mật có thể được include | Review từng target + regression tests |
| Build context có dump dữ liệu | Dump nằm trong directory project | Nội dung có thể vào image/cache hoặc chuyển tới builder | Không giữ dump trong repo; ignore và data handling policy |
| Named context bị bỏ quên | Secondary context chứa private repo | Dữ liệu bị tiếp cận qua nguồn phụ | Policy cho mọi context và quyền builder |
| BuildKit cache export rộng | Intermediate layers đã chứa secret từ build lỗi | Người khác có thể đọc cache | Cache IAM/scope, không cho secrets vào layer |
| Attacker sửa ignore để mở file | Có quyền sửa source/pipeline, thiếu review | Image mới chứa file không được phép | Protected branch, code owner, policy gates |
| Secret lộ từ Git history | Đã từng commit file nhạy cảm | Khó thu hồi bản sao ngoài builder | Secret scanning, rotate/revoke, incident response |

### 19.3. Cấp độ kiểm soát

Không có một file cấu hình nào ngăn được toàn bộ đường tấn công. Cần phối hợp:

1. **Source:** branch protection, review, secret scanning, không lưu secrets thật.
2. **Context:** root tối thiểu, `.dockerignore`, selective `COPY`.
3. **Builder:** identity, network, cache scope, secret mounts, logging.
4. **Artifact:** layer/history scans, SBOM, signature/provenance.
5. **Registry:** pull/push IAM, retention, quarantines, digest pinning.
6. **Runtime:** non-root, user namespaces khi phù hợp, seccomp/LSM, secrets manager, monitoring.

Ngay cả một image chạy rootless, không có privileged permissions, vẫn có thể mang secret trong layer cũ nếu Dockerfile đã copy sai.

## 20. Khi một file nhạy cảm từng nằm trong context

### 20.1. Phân biệt mức độ phơi lộ

**Trường hợp A — file chỉ nằm trong local working tree, chưa bị gửi cho builder:** cần kiểm tra repo/backup/local access, nhưng không được tự kết luận registry đã bị lộ.

**Trường hợp B — file đã được đưa vào context của local hoặc remote builder:** phải đánh giá builder trust boundary, access logs, cache và pipeline; chưa chắc có trong image cuối.

**Trường hợp C — file bị `COPY`/`ADD` vào layer hoặc xuất hiện trong history/cache/log:** có rủi ro cao hơn vì dữ liệu có thể được truy xuất từ artifact hoặc môi trường build.

**Trường hợp D — image đã push/pull/mirror:** cần xét quyền của tất cả principal có thể tải artifact, backups và các bản sao khó thu hồi.

Không yêu cầu token nguyên văn để phân biệt các trường hợp; dùng dấu vết file path, content fingerprint đã che giấu và audit theo chính sách.

### 20.2. Runbook ban đầu

1. Xác định loại dữ liệu, owner, phạm vi và tính hợp lệ của credential.
2. Nếu credential có khả năng đã lộ, **rotate/revoke sớm theo mức rủi ro**.
3. Dừng promotion artifact bị nghi ngờ, xác định image digest/tags và environments.
4. Kiểm tra Dockerfile, ignore rules, builder cache, CI logs và registry access.
5. Sửa nguồn leak: xóa file khỏi build inputs, dùng secret management, tách contexts.
6. Rebuild từ nguồn sạch, tạo image digest mới và quét cả các lớp liên quan.
7. Rollout, xác minh workloads đã sử dụng digest mới.
8. Làm việc với registry/cache/mirror owners để cleanup có kiểm soát.
9. Ghi rõ bản sao nào có thể còn tồn tại, bổ sung monitoring và kiểm thử không tái diễn.

Đổi `.dockerignore` **không tự thu hồi** credentials đã được push, cũng không xóa các layers trong registry. Nếu file từng xuất hiện trong Git history, sửa một commit hiện tại cũng chưa đủ để vô hiệu hóa các bản sao cũ.

### 20.3. Không gây sự cố mới khi điều tra

- Tránh in lại token hoặc nội dung dump trong CI output.
- Không gửi image nghi vấn lên registry công cộng để dùng công cụ phân tích.
- Không giải nén tar/image không tin cậy vào thư mục host production.
- Không chạy `docker system prune -a` trên môi trường dùng chung.
- Không xóa logs/evidence trước khi phân loại và bảo quản theo quy trình.

## 21. Bài tập quyết định nhanh

### Tình huống 1 — Đã có .gitignore nhưng thiếu .dockerignore

Repository chứa `.env.local` chưa commit, bị `.gitignore` loại khỏi Git. Dockerfile có `COPY . .`.

**Quyết định:** có nguy cơ `.env.local` nằm trong context local và bị copy vào image. Thêm ignore rule, dùng selective `COPY`, quét artifact/history và xử lý nếu credential đã được phát hành. `.gitignore` không thay `.dockerignore`.

### Tình huống 2 — Context root là toàn monorepo

Nhóm xây `services/api/Dockerfile` bằng `docker build -f services/api/Dockerfile .` từ monorepo root.

**Quyết định:** context là monorepo root, không phải chỉ `services/api`. Cân nhắc đổi context root khi kiến trúc cho phép hoặc sử dụng allowlist/selective COPY được test; review ignore file thực tế của Dockerfile.

### Tình huống 3 — Nhóm đổi thứ tự hai rule

`README-secret.md` trước đây bị exclude, nay được include sau khi formatter sắp xếp rule.

**Quyết định:** kiểm tra rule cuối match. Duy trì order-sensitive tests và không tự format ignore rules nếu chưa chứng minh output không đổi.

### Tình huống 4 — CI build không thấy file public certificate

Ignore policy loại `**/*.pem`, nhưng build cần `certificates/ca-public.pem`.

**Quyết định:** xác định file là public hay private, cấp ngoại lệ đúng file/path có review, kiểm tra directory re-include và âm tính với các private keys khác.

### Tình huống 5 — Dockerfile-specific ignore

Root `.dockerignore` loại `secrets/`, nhưng `docker/prod.Dockerfile.dockerignore` chỉ loại `node_modules`.

**Quyết định:** theo precedence hỗ trợ của Docker, file specific có thể là rule set quyết định. Kiểm thử build target production; đưa `secrets/` vào đúng file và chạy regression test.

### Tình huống 6 — Build log có `transferring context: 2B`

Một engineer kết luận mọi secret đã bị loại vì kích thước được ghi rất nhỏ.

**Quyết định:** kết luận chưa có bằng chứng. BuildKit có thể tối ưu truyền context, dữ liệu có thể đi qua remote contexts, cache và source ngoài; cần kiểm thử rule và quét artifact.

### Tình huống 7 — Secret mount qua BuildKit

CI dùng BuildKit secret mount nhưng Dockerfile cũng có `COPY . .`; repository còn `.env`.

**Quyết định:** secret mount không giải quyết `.env` được copy từ context. Cần ignore và selective COPY; kiểm tra cả build script có làm lộ secret mount không.

### Tình huống 8 — Image đã xóa file ở layer cuối

Một Dockerfile copy `config-with-token.json` ở layer A rồi `RUN rm` ở layer B; cuối cùng app không thấy file.

**Quyết định:** file có thể còn bytes trong layer A; cần rotate/revoke token, rebuild sạch, scan history/layers, xử lý registry/cache/mirrors. Không coi ignore rule mới là sửa xong.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Trong `docker build -f docker/Dockerfile .`, context root là đâu?

**Đáp án:** Directory được biểu thị bằng `.` tại thời điểm chạy lệnh; không mặc định là `docker/`.

**Câu 2.** Vì sao `.gitignore` không đủ để giữ `.env` khỏi Docker build?

**Đáp án:** Git ignore quản lý các file untracked Git hiển thị; Docker dùng `.dockerignore` và context logic riêng.

**Câu 3.** `**/*.log` khác gì một rule chỉ định `logs/`?

**Đáp án:** Rule đầu biểu diễn ý định loại file `.log` ở các cấp; rule sau nhắm tới một directory/path theo context. Phải test trên cấu trúc thực tế.

**Câu 4.** Trong `*.md`, `!README*.md`, `README-secret.md`, file `README-secret.md` bị xử lý ra sao?

**Đáp án:** Bị loại theo rule cuối match, bất chấp rule phủ định phía trước.

**Câu 5.** Vì sao không đổi mọi Dockerfile sang `COPY . .` rồi dựa vào `.dockerignore`?

**Đáp án:** Denylist có thể bỏ sót file mới hoặc bị phủ định sai; selective COPY là lớp hạn chế đầu vào độc lập và tường minh hơn.

**Câu 6.** Chỉnh root `.dockerignore` có chắc ảnh hưởng một Dockerfile dùng file `my.Dockerfile.dockerignore` không?

**Đáp án:** Không thể giả định. Dockerfile-specific ignore có precedence trong môi trường hỗ trợ; phải xác định ignore có hiệu lực.

**Câu 7.** `.dockerignore` có tự chặn dữ liệu từ named build context không?

**Đáp án:** Không mặc định. Mỗi context phải được kiểm soát theo cơ chế nguồn và builder đang dùng.

**Câu 8.** Không tìm thấy secret trong final container có nghĩa secret chưa từng vào context?

**Đáp án:** Không. Dữ liệu có thể chỉ nằm ở context/builder hoặc đã từng được copy rồi whiteout ở layer sau.

**Câu 9.** Một rule ignore làm `COPY requirements.txt` lỗi. Có nên bỏ hẳn file ignore không?

**Đáp án:** Không. Xác định và sửa rule phù hợp với input hợp lệ, sau đó kiểm thử file nhạy cảm vẫn bị loại.

**Câu 10.** Làm sao chứng minh chiến lược ignore hoạt động hơn là chỉ tin vào tên pattern?

**Đáp án:** Dùng fixture dương tính/âm tính, xác định target/context/ignore thực tế, build thử trong lab/CI và lưu evidence.

**Câu 11.** `.dockerignore` có ngăn một lệnh `RUN` tải dữ liệu từ Internet không?

**Đáp án:** Không. Remote fetches và quyền network là ranh giới khác, cần policy/provenance riêng.

**Câu 12.** Nếu phát hiện secret thật trong layer cũ, bước nào quan trọng hơn việc dọn cache?

**Đáp án:** Rotate/revoke credential theo rủi ro, chặn artifact và xử lý nguồn leak; cleanup là phần tiếp theo, không bảo đảm thu hồi mọi bản sao.

## 23. Checklist review một build target

### Xác định nguồn

- [ ] Ghi rõ build command, working directory và context root.
- [ ] Xác định Dockerfile được dùng và target/stage được build.
- [ ] Xác định root `.dockerignore` và Dockerfile-specific ignore nếu có.
- [ ] Liệt kê các named/additional/remote contexts, Git refs, tar archives.
- [ ] Xác minh ai có quyền đọc builder/cache và registry.

### Kiểm soát file

- [ ] Loại `.env`, credentials, private keys, cloud/kube configs và backups không cần thiết.
- [ ] Loại Git metadata, local dependencies, caches, logs và test outputs nếu không cần.
- [ ] Giữ đúng manifest/lockfile, build scripts và artifact hợp lệ cho workflow.
- [ ] Review `!` và thứ tự rule, không tái mở cả thư mục nhạy cảm.
- [ ] Ưu tiên `COPY` chọn lọc; `COPY . .` phải có lý do và tests.
- [ ] Nếu dùng Dockerfile-specific ignore, các rule bảo mật cốt lõi vẫn phải được áp.

### CI và secrets

- [ ] Có source/Git secret scanning, không chỉ `.dockerignore`.
- [ ] Không đưa credential vào `ARG`, `ENV`, Dockerfile hoặc source scripts.
- [ ] Sử dụng secret/SSH mount được kiểm soát khi thật sự cần trong build.
- [ ] Remote builder và cache dùng least privilege, IAM và retention.
- [ ] Có fixture để chứng minh file nhạy cảm giả bị loại.
- [ ] Scan image filesystem, layer/history/config với phạm vi phù hợp.
- [ ] Lưu report có digest, builder version, rule version và redaction.

### Release và vận hành

- [ ] Base image và final image pin theo digest đã được duyệt.
- [ ] Có SBOM/provenance và image signature verification theo policy.
- [ ] Registry pull/push IAM không mở rộng tùy tiện.
- [ ] Runtime non-root, drop capabilities, seccomp/LSM, read-only rootfs khi phù hợp.
- [ ] Secrets cấp ở runtime qua cơ chế có kiểm soát, không bake vào image.
- [ ] Có runbook rotate/revoke, rebuild và quarantine khi credential đã lọt vào artifact.

## 24. Tiêu chí chấm bài thực hành

Một bài nộp chất lượng không chỉ đưa ra một file ignore có nhiều dòng. Cần chứng minh:

| Tiêu chí | Bằng chứng đạt |
|---|---|
| Nhận diện context | Ghi đúng context root và Dockerfile của lệnh build |
| Pattern đúng | Rule phủ định/thứ tự được giải thích và test |
| Giữ input hợp lệ | File source/lockfile cần thiết còn trong context |
| Loại input nhạy cảm | Fake secret fixture không vào image qua `COPY .` lab |
| Nhiều targets | Nếu có file specific/Compose, kiểm tra đúng từng cấu hình |
| Không dùng secret thật | Toàn bộ file kiểm thử là marker giả, không có credential hợp lệ |
| Security reasoning | Phân biệt context, final image, layers, cache và remote sources |
| Báo cáo an toàn | Không đưa raw credential, directory nhạy cảm hoặc env dump vào tài liệu |

Nhóm thực hiện nên so sánh **trước–sau** và lưu cả các test thất bại có chủ đích. Một rule được chứng minh bằng cả file phải tồn tại và file phải biến mất đáng tin hơn một bảng liệt kê pattern không có kiểm thử.

## 25. Tài liệu tham khảo

Các tài liệu sau nên được đối chiếu với Docker/BuildKit/Compose version mà tổ chức đang sử dụng:

1. [Docker — Build context](https://docs.docker.com/build/concepts/context/): khái niệm context, `.dockerignore`, pattern rules và Dockerfile-specific ignores.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, `RUN`, build instructions và mounts.
3. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): build context nhỏ, selective COPY, cache và image tối thiểu.
4. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): builder/final stages và chọn artifact.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret/SSH mounts.
6. [Docker — Named contexts](https://docs.docker.com/build/concepts/context/#named-contexts): các tùy chọn context bổ sung và cách chọn nguồn build.
7. [Docker — Build cache backends](https://docs.docker.com/build/cache/backends/): remote cache storage và quản lý phạm vi.
8. [Docker Compose — Build specification](https://docs.docker.com/reference/compose-file/build/): `context`, `dockerfile` và build settings.
9. [Docker — Dockerfile .dockerignore patternmatcher](https://github.com/moby/patternmatcher): cơ chế parsing/matching được Docker sử dụng.
10. [OCI Image Specification](https://github.com/opencontainers/image-spec): image layers, descriptors và metadata.
11. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references và digest trong workload.
12. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): phòng vệ image và container runtime.

## 26. Tổng kết

`.dockerignore` là một phần nhỏ nhưng **có ảnh hưởng lớn đến ranh giới dữ liệu của quá trình build**. Nó giúp giảm những file không cần thiết được cung cấp cho builder, tránh vô tình copy credential/local artifacts và thường cải thiện hiệu năng. Nhưng một ignore file chỉ an toàn khi được đặt đúng context, có pattern đúng, xử lý `!` đúng thứ tự và được kiểm chứng trên **đúng build target**.

Quy trình cần nhớ:

1. **Xác định context thực:** đối số cuối của build, Dockerfile, Dockerfile-specific ignore, Compose và remote/named contexts.
2. **Thu hẹp input:** loại secret/local caches/backups, giữ lockfile và artifact cần thiết, dùng `COPY` có chọn lọc.
3. **Thử cả hai chiều:** file hợp lệ vẫn được build; file nhạy cảm giả phải bị exclude.
4. **Phòng vệ nhiều lớp:** source secret scan, BuildKit secret mounts, builder/cache policy, layer/history checks, registry IAM và provenance.
5. **Xử lý đúng khi đã lộ:** `.dockerignore` không xóa layers cũ, Git history hay remote caches; phải rotate credentials, rebuild sạch và quản trị các bản sao.

Đối với **DEVSECOPS_CONTAINER_SECURITY**, dùng `.dockerignore` đúng không chỉ là cách “làm image nhẹ hơn”, mà là **một biện pháp giới hạn dữ liệu đầu vào có thể kiểm thử**, giúp đội phát triển giải thích dữ liệu nào được phép đi vào build, vì sao được phép, ai tiếp cận được và phải xử lý thế nào khi ranh giới ấy bị vi phạm.

