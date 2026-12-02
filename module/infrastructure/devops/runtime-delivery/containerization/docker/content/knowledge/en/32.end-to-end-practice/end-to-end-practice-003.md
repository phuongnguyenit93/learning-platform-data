# Tối ưu cache bằng cách thay đổi mã nguồn và tệp phụ thuộc

Một Dockerfile có thể build đúng nhưng mỗi khi lập trình viên sửa một dòng code, pipeline lại mất nhiều phút để tải và cài toàn bộ dependencies. Một Dockerfile được sắp xếp hợp lý thì **tái sử dụng bước cài dependency** khi chỉ đổi source, nhưng vẫn **cài lại dependency đúng lúc** khi `package.json` hoặc `package-lock.json` đổi.

Bài thực hành tổng hợp này dùng một ứng dụng Node.js có HTTP endpoint và unit test, hai Dockerfile đối chứng, BuildKit/Buildx và các thay đổi có chủ đích. Người học quan sát log `CACHED`, thời gian và kết quả chạy thực tế để phân biệt **instruction/layer cache**, **cache mount**, **build context**, **CI external cache** và những trường hợp phải invalidate cache.

Bài thuộc chương **Thực hành tổng hợp**, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, kết nối Docker Engine, image layers, Dockerfile, BuildKit, Compose, registry, kiểm soát tài nguyên và bảo mật chuỗi cung ứng. Mục tiêu không phải “ép Docker luôn báo CACHED”, mà là **tái sử dụng công việc hợp lệ mà không dùng cache sai dữ liệu**.

> **Nguyên tắc:** Đưa đầu vào ít thay đổi lên trước, đầu vào hay thay đổi xuống sau; tách manifest/lockfile khỏi source; khi bước cài lại là cần thiết, tận dụng BuildKit cache mount để giảm tải package download.

## 1. Mục tiêu và bằng chứng phải thu được

Sau bài, người học có thể:

1. Giải thích tại sao `COPY . .` trước `RUN npm ci` làm source changes khiến dependency install cache miss.
2. Dùng `COPY package.json package-lock.json` trước install, `COPY src/` và `COPY test/` sau install.
3. Phân biệt **layer cache hit** (lệnh không chạy) và **cache mount reuse** (lệnh chạy nhưng package archives sẵn có).
4. Tạo `.dockerignore` để loại bỏ `node_modules`, logs, temporary files và secrets.
5. Sinh lockfile bằng npm và giải thích tại sao `npm ci` fail khi manifest/lockfile không đồng bộ.
6. Dùng multi-stage deps → unit-test → runtime, kiểm thử stage cần thiết bằng `--target`.
7. Thử các phép đo: build đầu, build lặp, đổi source, đổi lockfile, đổi file bị ignore.
8. Ghi lại `CACHED`/execution của từng bước và đo thời gian **thực**, không bịa số.
9. Giải thích ảnh hưởng cache từ `ARG`, base image, Dockerfile instruction, platform, builder khác.
10. Kiểm tra HTTP health, kết quả test và tránh tối ưu cache bằng cách bỏ kiểm thử.
11. Biết khi nào cần `--no-cache`, `--pull` và khi nào không nên `prune` trên host chia sẻ.
12. Áp dụng external registry cache trong CI mà không mở quyền ghi cache cho untrusted PRs.
13. Liên hệ cache với secure builds, provenance, digest, SBOM, vulnerability scanning và reproducibility.

| Tình huống | Đầu vào thay đổi | Dockerfile chưa tối ưu | Dockerfile tối ưu |
| --- | --- | --- | --- |
| A: lần đầu | Chưa có cached state tương ứng | Cài dependencies | Cài dependencies |
| B: lặp ngay | Không đổi tệp/flags/builder | CACHED các bước phù hợp | CACHED các bước phù hợp |
| C: sửa source | `src/greeting.js` và test | `COPY . .` miss → `npm ci` thường chạy lại | `deps` vẫn CACHED; chỉ test/runtime source đổi |
| D: đổi dependency | `package.json` + `package-lock.json` | `npm ci` chạy lại | `npm ci` chạy lại; npm download cache có thể reuse |
| E: tệp bị ignore | `build-logs/notes.txt` | Không ảnh hưởng `COPY` khi ignore đúng | Không ảnh hưởng image build |
| F: kiểm thử runtime | Image đã build | HTTP response/health đúng | HTTP response/health đúng |

**Lưu ý:** bảng thể hiện kỳ vọng về cache dependencies khi giữ nguyên base image, Docker context, builder, platform và build inputs. Không hứa hẹn thời gian hoặc step numbers giống nhau giữa các máy.

## 2. Cách BuildKit kiểm tra và tái sử dụng kết quả

~~~mermaid
flowchart TD
    INPUT["Build context: package.json, lockfile, src, test"] --> IGNORE[".dockerignore: loại files không cần thiết"]
    IGNORE --> GRAPH["Dockerfile → BuildKit build graph"]
    GRAPH --> LOOKUP{"Cache key hợp lệ và dữ liệu còn?"}
    LOOKUP -->|Có| HIT["CACHED: reuse result, không chạy command"]
    LOOKUP -->|Không| EXEC["Execute instruction, lưu result mới"]
    EXEC --> MOUNT{"RUN có cache mount?"}
    MOUNT -->|Có| PKG["Package manager dùng lại archive nếu có"]
    MOUNT -->|Không| NET["Có thể tải packages từ network"]
    HIT --> OUTPUT["Bước tiếp theo / image output"]
    PKG --> OUTPUT
    NET --> OUTPUT
~~~

Build cache tồn tại ở **builder**. Builder so từng bước và cache dependencies; khi một bước thay đổi, những bước phụ thuộc phía sau có thể phải chạy lại. Không nên hiểu mọi dòng Dockerfile đều tạo một filesystem layer độc lập: `CMD`, `ENV` hoặc `USER` có thể chỉ đổi image metadata, còn BuildKit tối ưu graph và snapshots.

### 2.1. Những đầu vào ảnh hưởng cache

| Đầu vào | Ảnh hưởng đến cache |
| --- | --- |
| Base image digest | Base đổi khiến result downstream có thể không dùng lại |
| Nội dung Dockerfile instruction | Đổi `RUN`, `COPY` hay flags làm cache key đổi |
| `COPY`/`ADD` source | Builder tính checksum từ nội dung/metadata liên quan |
| `RUN --mount=type=bind` | Source metadata liên quan ảnh hưởng cache key |
| Build ARG/ENV khi được sử dụng | Giá trị khác có thể invalidate bước sử dụng và phía sau |
| Files trong context không bị ignore | Nếu được copy/bind, chúng có thể gây invalidation |
| Target OS/architecture | Stage/base/build output khác theo platform |
| Builder và cache store | Builder mới hoặc garbage collection có thể không có cached result |
| BuildKit/frontend version | Có thể ảnh hưởng cấu trúc graph/cache compatibility |

**Chi tiết quan trọng:** theo Docker Docs, **mtime không được dùng trong checksum** của `COPY`/`ADD` (và file inputs liên quan). Chỉ chạm timestamp bằng `touch` mà không đổi content/metadata khác thường **không** invalidate cache. Muốn thử “sửa source”, phải sửa **nội dung thực**.

### 2.2. Vì sao `COPY . .` trước install làm cache miss?

~~~mermaid
flowchart LR
    BASE["FROM node"] --> ALL["COPY . .<br/>package files + source + tests"]
    ALL --> INSTALL["RUN npm ci"]
    INSTALL --> APP["CMD application"]
    CHANGE["Sửa src/greeting.js"] --> ALL
    ALL -.-> MISS["COPY miss"]
    MISS -.-> REDO["RUN npm ci rerun"]
~~~

Thay đổi `src/greeting.js` làm state của bước `COPY . .` đổi. Bước `RUN npm ci` nhận filesystem trước lệnh khác nên không thể dựa vào cached result trước đó trong cùng đường build, dù `package-lock.json` không thay.

### 2.3. Layer cache và package download cache khác nhau

| Thuộc tính | Instruction/layer cache | `RUN --mount=type=cache` |
| --- | --- | --- |
| Câu hỏi | Bước này cần chạy lại không? | Khi chạy lại, có dữ liệu tải/tính cũ để dùng không? |
| Khi không đổi dependency | `RUN npm ci` có thể hiển thị `CACHED` | Lệnh không chạy, không cần đọc npm cache |
| Khi đổi lockfile | `RUN npm ci` phải chạy lại | Các tarballs đã tải có thể reuse |
| Nơi lưu | Internal BuildKit builder cache | Directory riêng trong builder storage |
| Có nằm trong final image? | Kết quả RUN có thể xuất thành layers | **Nội dung mount không tự nằm trong image layer** |
| Có thể bị GC? | Có | Có |
| Được export qua `--cache-to`? | Các build cache records/layers tùy backend | **Cache mount contents không tự được export** |
| Hữu ích khi mọi lần build khác nhau? | Hạn chế | Có thể có, tùy package cache còn |
| Cần an toàn với mount trống? | Không áp dụng | **Có, build phải đúng khi mount trống** |

Ví dụ:

~~~dockerfile
RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund
~~~

- `target=/root/.npm`: thư mục download cache của npm trong build stage chạy root.
- `id=npm-cache-003`: tên cache riêng cho lab.
- `sharing=locked`: nhiều builds dùng cùng cache sẽ chờ nhau khi cần ghi, tránh truy cập đồng thời; một lựa chọn bảo thủ, không phải yêu cầu bắt buộc cho mọi npm workload.
- `npm ci`: cài chính xác dependency tree theo lockfile; không chọn version ngẫu nhiên từ cache mount.
- `--omit=dev`: cài production dependencies; test lab sử dụng built-in Node test runner nên không cần devDependencies.
- `--no-audit --no-fund`: giúp log/timing ổn định hơn; **không thay scanner và security policy của CI**.

Nếu `RUN npm ci` in `CACHED`, nó không thực thi lệnh. Nếu `RUN npm ci` thực thi nhưng npm cache mount có package archive từ lần trước, tốc độ tải có thể cải thiện. Đừng gọi hai hiện tượng đó cùng là “cache hit” mà không chỉ rõ loại nào.

## 3. Thiết kế lab và an toàn

Lab chạy bằng **Bash trên Linux hoặc WSL 2** với Docker Linux Engine và Buildx. macOS hoặc PowerShell có cú pháp `sed -i` và bind mount khác, nên chỉnh phần edit path cho đúng shell. Không dùng daemon production hoặc host có workload quan trọng để thử các lệnh thay state.

~~~text
docker-cache-lab-003/
├── package.json
├── package-lock.json         (npm sinh)
├── .dockerignore
├── Dockerfile.bad
├── Dockerfile.good
├── src/
│   ├── greeting.js
│   └── server.js
├── test/
│   └── greeting.test.js
└── build-logs/               (được loại khỏi context)
~~~

### 3.1. Preflight

~~~bash
docker context show
docker version
docker buildx version
docker buildx ls
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
~~~

Yêu cầu: Engine chạy Linux containers, quyền pull `node:24-alpine` và npm registry, quyền tạo images và một container thử nghiệm; port host `127.0.0.1:18093` chưa bận. **Dùng cùng một Docker context và cùng builder** trong mọi phép đo, nếu không kết quả cache không còn so sánh được.

Một Docker context remote có thể build tốt nhưng **không mount được host path `$PWD`** khi sinh lockfile. Khi dùng remote daemon, chọn Node/npm trên máy có source hoặc một builder/test host khác phù hợp.

### 3.2. Tạo thư mục riêng

~~~bash
mkdir -p docker-cache-lab-003/src docker-cache-lab-003/test \
         docker-cache-lab-003/build-logs
cd docker-cache-lab-003
pwd
~~~

Nếu thư mục đã có dữ liệu, chọn thư mục/tên khác trước khi làm. Không sửa project công việc đang dùng để học phép đo.

## 4. Tạo source, manifests và test

### 4.1. package.json

~~~json
{
  "name": "docker-cache-lab-003",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --test"
  },
  "dependencies": {
    "lodash": "4.17.21"
  }
}
~~~

Đây là ví dụ học cache với dependency version cố định. Không dùng suy luận “đã pin = an toàn”; trong CI thật vẫn cần scan CVEs, license và review phiên bản.

### 4.2. src/greeting.js

~~~javascript
"use strict";

const startCase = require("lodash/startCase");

function formatGreeting(name) {
  return "Hello " + startCase(name) + " from Docker cache lab";
}

module.exports = { formatGreeting };
~~~

`lodash` được ứng dụng thực sự dùng để đổi chuỗi `build_cache` thành `Build Cache`.

### 4.3. src/server.js

~~~javascript
"use strict";

const http = require("node:http");
const { formatGreeting } = require("./greeting");
const port = Number(process.env.PORT || "3000");

http.createServer((req, res) => {
  res.setHeader("content-type", "text/plain; charset=utf-8");
  if (req.url === "/health") {
    res.writeHead(200);
    res.end("ok\n");
    return;
  }
  res.writeHead(200);
  res.end(formatGreeting("build_cache") + "\n");
}).listen(port, "0.0.0.0", () => {
  console.log("listening on 0.0.0.0:" + port);
});
~~~

`/health` trả `ok`, `/` trả greeting; đây là app minh họa, không có TLS/auth/rate-limiting production.

### 4.4. test/greeting.test.js

~~~javascript
"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { formatGreeting } = require("../src/greeting");

test("formatGreeting normalizes a name", () => {
  assert.equal(
    formatGreeting("build_cache"),
    "Hello Build Cache from Docker cache lab"
  );
});
~~~

Unit test kiểm tra code và dependency trên cùng install stage; nó không thay smoke test của final image.

### 4.5. .dockerignore

~~~dockerignore
.git
node_modules
build-logs
coverage
dist
.env
.env.*
secrets
*.pem
*.key
*.log
.DS_Store
~~~

`.dockerignore` là yếu tố của thí nghiệm. `build-logs/` chứa log mỗi lần chạy; nếu không ignore, Dockerfile.bad dùng `COPY . .` có thể bị cache miss **chỉ vì log của lần build trước đã thay đổi**. `node_modules` của host có thể mang native binaries không hợp Linux/architecture và làm context rất lớn. `.env`, private keys và secrets không nên gửi vào context/image.

### 4.6. Sinh package-lock.json mà không cần Node trên host

Trong thư mục lab có `package.json`:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  --env npm_config_cache=/tmp/npm-cache \
  --mount "type=bind,src=$PWD,dst=/work" \
  --workdir /work \
  node:24-alpine \
  npm install --package-lock-only --ignore-scripts --no-audit --no-fund

test -s package-lock.json
grep -n '"lodash"' package-lock.json | head
~~~

Lệnh chạy npm trong container phụ trợ, ghi lockfile vào thư mục lab. `--package-lock-only` tạo/cập nhật lock nhưng không cài `node_modules` trên host; `--user`, `HOME=/tmp` và npm cache tạm giúp giảm lỗi quyền trên Linux bind mount. Trên Docker Desktop/WSL hoặc remote filesystem, ownership/mount path có thể cần điều chỉnh theo chính môi trường, **không dùng chmod 777**.

`npm ci` cần manifest và lockfile tương thích. Không tự tay sửa lockfile cho khớp “trông có vẻ đúng”: khi dependency đổi, dùng npm cập nhật cả hai rồi review diff.

## 5. Hai Dockerfile đối chứng

### 5.1. Dockerfile.bad: cố ý đặt COPY sai vị trí

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app

# Bad: source cũng ảnh hưởng cache của npm ci.
COPY . .
RUN npm ci --omit=dev --no-audit --no-fund

ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

~~~mermaid
flowchart LR
    A["FROM node"] --> B["COPY . .: manifests + src + tests"]
    B --> C["RUN npm ci"]
    C --> D["CMD"]
    E["Chỉ sửa src/greeting.js"] --> B
    B -.-> F["COPY miss → npm ci miss"]
~~~

**Đây là anti-pattern có chủ đích.** Nó vẫn có thể build đúng, nhưng sửa bất kỳ file không bị ignore trong context khiến `COPY . .` đổi; `npm ci` thường phải chạy lại dù dependency manifest không đổi.

### 5.2. Dockerfile.good: dependency trước, source sau

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund

# Chỉ chạy stage này khi build --target unit-test.
FROM deps AS unit-test
COPY src/ ./src/
COPY test/ ./test/
RUN npm test

FROM node:24-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=deps --chown=node:node /app/node_modules ./node_modules
COPY --chown=node:node package.json ./package.json
COPY --chown=node:node src/ ./src/
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

~~~mermaid
flowchart TD
    BASE["node:24-alpine"] --> MAN["deps: COPY package.json + lock"]
    MAN --> INSTALL["deps: RUN npm ci<br/>layer cache + npm download cache"]
    INSTALL --> UNIT["unit-test: COPY src, test → npm test"]
    INSTALL --> RT["runtime: COPY node_modules"]
    SRC["Sửa source"] --> UNIT
    SRC --> COPY["runtime: COPY src"]
    COPY --> IMAGE["runtime image"]
    RT --> IMAGE
    LOCK["Sửa lockfile"] --> MAN
~~~

**Quan trọng:** `unit-test` không tự chạy khi chỉ build `--target runtime`, vì runtime không tham chiếu stage test. Phải **build `--target unit-test` tường minh** trong lab/CI để unit tests thật sự chạy. Các bước sau chạy cả target test và runtime rồi smoke-test runtime.

### 5.3. Vì sao Dockerfile.good tối ưu mà vẫn an toàn hơn?

- Dependency layer phụ thuộc vào `package.json` + `package-lock.json`, không phụ thuộc source/test files.
- `npm ci` kiểm soát version tree theo lockfile.
- Stage test dùng source và modules vừa cài; runtime không mang test files.
- Runtime chỉ lấy modules và source cần thiết, không `COPY . .` bừa bãi.
- Non-root `node` user cho runtime; npm install trong isolated build stage root.
- Cache mount không lưu package source/tokens vào final image theo cơ chế mặc định.
- Khi lockfile đổi, dependency layer **phải** invalidate. Tốc độ tối ưu không được đánh đổi tính đúng đắn.

**Chú ý:** `node:24-alpine` là tag thuận tiện cho lab, có thể đổi digest theo thời gian. Production nên pin base digest và có quy trình cập nhật base/scan. `--no-audit` chỉ tắt npm audit output ở build lab, không thay vulnerability gate của CI.

## 6. Đo lần đầu: build hai Dockerfile

Ở đầu lab, **không** chạy `docker builder prune` hoặc xóa Buildx builder để giả vờ tạo “cold cache”. Builder có thể được dùng bởi project khác. Nếu đã từng xây image giống hệt, một số steps có thể CACHED ngay từ đầu; hãy ghi nhận thực tế và tiếp tục so các **thay đổi đối chứng**.

### 6.1. Xác nhận đúng thư mục/context/builder

~~~bash
pwd
test -s package.json
test -s package-lock.json
test -s src/greeting.js
test -s src/server.js
test -s test/greeting.test.js
test -s .dockerignore
test -s Dockerfile.bad
test -s Dockerfile.good

docker context show
docker buildx ls
~~~

`test -s` chỉ kiểm tra file tồn tại/không rỗng, không chứng minh source/lockfile đúng cú pháp. Nếu một preflight fail, dừng và sửa file trong lab trước khi chạy build.

### 6.2. Build Dockerfile.bad

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.bad \
  --tag cachelab003:bad \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-bad.log

printf 'A1 bad elapsed: %s seconds\n' "$SECONDS"
~~~

Kỳ vọng ở lần build chưa có cached state: `COPY . .` và `RUN npm ci` thực thi, npm tải/cài `lodash`. `--load` nạp **single-platform** image vào local Engine để chạy. `--progress=plain` in chi tiết BuildKit thay vì progress bar.

**Lưu ý:** các bước tải image hoặc npm registry phụ thuộc network/CDN/caches và có thể nhanh/chậm bất kể thứ tự Dockerfile. Không so tuyệt đối thời gian A1 và B1 để kết luận tối ưu; đây là hai build graphs khác nhau, có cache/base warmup chéo. So sự **lặp lại của một bước install khi chỉ đổi source** mới là thí nghiệm phân biệt.

### 6.3. Build Dockerfile.good target unit-test trước

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.good \
  --target unit-test \
  --tag cachelab003:test \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-good-test.log

printf 'A1 good test elapsed: %s seconds\n' "$SECONDS"
~~~

Lệnh thật sự thực hiện `RUN npm test` ở stage `unit-test`. Nếu test fail, **không** tiếp tục build runtime như thể đã qua quality gate. Trong thực tế CI nên tách test và build artifacts theo policy, nhưng kết quả test phải được kiểm soát bằng exit code.

### 6.4. Build Dockerfile.good target runtime

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --tag cachelab003:good \
  --progress=plain \
  --load \
  . 2>&1 | tee build-logs/A1-good-runtime.log

printf 'A1 good runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Do vừa build `unit-test`, `deps` thường đã được tạo trong **cùng builder**, nên runtime build có thể in `CACHED` tại bước `npm ci` ngay lần đầu bạn build target runtime. Đây là hành vi đúng, **không** phải lab thất bại.

### 6.5. Đọc log đúng cách

Ví dụ log rút gọn, **không phải kết quả được đo trên máy của bạn**:

~~~text
#8 [deps 3/3] RUN --mount=type=cache,id=npm-cache-003,target=/root/.npm ... npm ci ...
#8 2.4s added 1 package, and audited 2 packages

#9 [unit-test 3/3] RUN npm test
#9 ... 1 test passed
~~~

Ở lần lặp:

~~~text
#8 CACHED [deps 3/3] RUN --mount=type=cache ... npm ci ...
#9 CACHED [unit-test 3/3] RUN npm test
~~~

**Step numbers (`#8`, `#9`) thay đổi theo BuildKit version và build graph**. Không chấm bài bằng số bước cố định; chấm bằng description của `RUN npm ci` và trạng thái `CACHED`/executed.

### 6.6. Câu hỏi trước khi chạy lần tiếp theo

- Có đúng một `npm ci` trong mỗi build graph?
- `Dockerfile.good` có copy manifests trước source?
- `--target unit-test` đã chạy `npm test`, không chỉ tồn tại câu lệnh trong Dockerfile?
- Runtime image có copy test files không?
- `build-logs` có được exclude bởi `.dockerignore` không?
- Các logs có đang ghi lại Docker context, builder và timestamp để so sánh không?

## 7. Đo lần B: build lại khi không đổi dữ liệu đầu vào

Giữ nguyên mọi file, Docker context, builder và build options. Lặp lại cả hai:

~~~bash
set -o pipefail

SECONDS=0
docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-bad-repeat.log
printf 'B bad elapsed: %s seconds\n' "$SECONDS"

SECONDS=0
docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-good-test-repeat.log
printf 'B test elapsed: %s seconds\n' "$SECONDS"

SECONDS=0
docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/B-good-runtime-repeat.log
printf 'B runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Nếu không đổi inputs và builder còn cache, bước `RUN npm ci` trong cả hai thường có `CACHED`. Stage unit-test `RUN npm test` cũng có thể `CACHED`. BuildKit **không chạy lại test** khi cache hợp lệ, vì test stage output được tái sử dụng.

Đây là một điểm đáng nhớ: khi CI policy muốn test **luôn thực thi** trên một schedule mới, việc để `RUN npm test` được cache có thể không đáp ứng ý định ấy. Khi đó dùng **test command bên ngoài Docker build**, hoặc cơ chế invalidate có chủ đích cho test stage, không phá dependency cache trên toàn build một cách tùy tiện.

### 7.1. Đọc bằng chứng

~~~bash
grep -n -E 'CACHED|npm ci|npm test|COPY ' \
  build-logs/B-bad-repeat.log \
  build-logs/B-good-test-repeat.log \
  build-logs/B-good-runtime-repeat.log
~~~

Một dòng có `RUN npm ci` **không** tự nói lệnh đã chạy. Phải xem cạnh nó có `CACHED` hay output npm đã thực thi hay không.

### 7.2. Vì sao thời gian vẫn không bằng 0?

Ngay cả khi các bước cached, Docker CLI còn phải:

- Khởi tạo Buildx/BuildKit session.
- Kiểm tra input context, metadata và xác định cache graph.
- Load/export image qua `--load`.
- Truy vấn base/registry tùy flags và trạng thái cache.
- Ghi log, network, filesystem metadata.

Vì thế “B nhanh hơn A” là hữu ích, nhưng **tốc độ thuần** không phải bằng chứng duy nhất. Quan sát từng `RUN` quan trọng hơn.

## 8. Đo lần C: thay đổi duy nhất mã nguồn và unit test

Đây là phép thử **quan trọng nhất**. Mục tiêu là đổi nội dung source thật sự, **không đổi `package.json`/`package-lock.json`**.

Trong lab, đổi lời chào:

~~~text
Trước:
Hello Build Cache from Docker cache lab

Sau:
Hello Build Cache from Docker cache practice
~~~

Trên Linux Bash/GNU sed:

~~~bash
sed -i 's/from Docker cache lab/from Docker cache practice/' \
  src/greeting.js test/greeting.test.js

grep -n 'from Docker cache' src/greeting.js test/greeting.test.js
~~~

Trên macOS BSD sed hoặc editor khác, sửa hai file bằng tay theo đúng nội dung trên; **không sửa lockfile**. Unit test được cập nhật cho output mới nên tiếp tục PASS.

### 8.1. Build lại Dockerfile.bad sau source change

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-bad-source-change.log

printf 'C bad elapsed: %s seconds\n' "$SECONDS"
~~~

Kỳ vọng:

~~~text
[COPY . .]         → không cached, vì src/test đổi
[RUN npm ci]       → chạy lại dù package-lock không đổi
[CMD / metadata]   → build ra image mới
~~~

Mục đích của bước này là phát hiện **re-install dư thừa**. `npm ci` của Dockerfile.bad không có BuildKit cache mount trong mẫu, nên có thể phải tải lại gói (tùy package registry/base image/cache khác). Đừng tự kết luận lần nào cũng tải lại qua mạng; cần đọc npm logs/network để chứng minh.

### 8.2. Build lại test stage của Dockerfile.good

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-good-test-source-change.log

printf 'C test elapsed: %s seconds\n' "$SECONDS"
~~~

Kỳ vọng:

~~~text
[deps COPY package.json package-lock.json]  → CACHED
[deps RUN npm ci]                          → CACHED
[unit-test COPY src/]                      → chạy lại
[unit-test COPY test/]                     → chạy lại
[unit-test RUN npm test]                   → chạy lại, test PASS
~~~

`npm test` chạy lại **là đúng** vì source/test code đã thay; không được cố cache nó qua một source change để “tối ưu” sai.

### 8.3. Build lại runtime stage của Dockerfile.good

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/C-good-runtime-source-change.log

printf 'C runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Kỳ vọng:

~~~text
[deps COPY package manifests]    → CACHED
[deps RUN npm ci]                 → CACHED
[runtime COPY --from=deps]        → CACHED hoặc được tái sử dụng
[runtime COPY src/]              → chạy lại
[final image metadata/export]    → phản ánh source mới
~~~

**Kết luận có thể kiểm chứng:** `Dockerfile.good` đã **tách dependency install khỏi source-only changes**. Nó không làm mọi bước cached; nó **chỉ invalidate phần cần invalidate**.

### 8.4. Giữ nguồn bằng chứng

Ghi vào bảng của bạn:

| Log | `RUN npm ci` cached? | `npm test` cached? | Thời gian đo (s) |
| --- | --- | --- | --- |
| `C-bad-source-change.log` | Dự kiến **không** | Không có test stage | Điền từ máy bạn |
| `C-good-test-source-change.log` | Dự kiến **có** | Dự kiến **không** | Điền từ máy bạn |
| `C-good-runtime-source-change.log` | Dự kiến **có** | Không thuộc build target này | Điền từ máy bạn |

Đừng thay `Điền từ máy bạn` bằng số tưởng tượng trong tài liệu báo cáo. Nếu kết quả khác kỳ vọng, phần troubleshooting sẽ giúp tìm builder/base/context/lockfile thay đổi.

## 9. Smoke test runtime sau source-only change

Dù cache tối ưu đến đâu, ứng dụng phải **chạy đúng**. Trong lab, hai images có thể được thử từng cái một để tránh trùng container name/port.

### 9.1. Test Dockerfile.good

~~~bash
docker run -d \
  --name cachelab003-api \
  --publish 127.0.0.1:18093:3000 \
  cachelab003:good

docker ps --filter name=cachelab003-api
docker logs --tail 30 cachelab003-api

curl --fail --silent --show-error http://127.0.0.1:18093/health
curl --fail --silent --show-error http://127.0.0.1:18093/
~~~

Kỳ vọng:

~~~text
ok
Hello Build Cache from Docker cache practice
~~~

Đây là **output minh họa**, phụ thuộc đúng những file bạn đã sửa. Nếu `curl` thất bại, kiểm tra `docker logs` và `docker inspect .State`, không kết luận ngay là lỗi cache.

### 9.2. Dọn container trước khi thử bản bad

~~~bash
docker rm -f cachelab003-api
~~~

Lệnh `rm -f` có tác động xóa container, nên chỉ dùng khi đã chắc tên này thuộc lab; không dùng với container khác. Image và build cache vẫn giữ để tiếp tục thí nghiệm.

### 9.3. Test Dockerfile.bad

~~~bash
docker run -d \
  --name cachelab003-api \
  --publish 127.0.0.1:18093:3000 \
  cachelab003:bad

curl --fail --silent --show-error http://127.0.0.1:18093/health
curl --fail --silent --show-error http://127.0.0.1:18093/
docker rm -f cachelab003-api
~~~

Nếu cả hai đều trả lời như nhau, phần **functionality** là tương đương trong tình huống lab; khác biệt chính nằm ở **số lần cài dependency** và cấu trúc caching. Đừng kết luận “Dockerfile.bad không chạy đúng” chỉ vì thiết kế cache không tối ưu.

### 9.4. Điều gì được và chưa được kiểm chứng?

Đã kiểm tra:

- Stage test cho code với production dependency tree.
- Runtime container chạy dưới `USER node`.
- Cổng host chỉ publish trên `127.0.0.1`.
- HTTP health/response đúng sau khi source thay đổi.

Chưa kiểm chứng: image vulnerability policy, rootless runtime, multi-platform artifacts, high-concurrency performance, load testing, OOM behavior, TLS, SBOM/provenance. Phần CI/security sau bài chỉ ra cách mở rộng.

## 10. Đo lần D: thay đổi dependency và lockfile

Khác với lần C, lần D phải **buộc dependency install cache miss** một cách đúng đắn. Thêm một package ví dụ `dayjs@1.11.13` vào **package.json và package-lock.json**.

Trong lab, không dùng package mới cho ứng dụng để giữ thay đổi **chỉ ở dependency manifests**. Điều này chỉ phục vụ thí nghiệm cache; trong sản phẩm thực, không nên giữ dependency không được sử dụng.

### 10.1. Tạo thay đổi có consistency

Bằng npm trong container helper trên Linux Bash:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --env HOME=/tmp \
  --env npm_config_cache=/tmp/npm-cache \
  --mount "type=bind,src=$PWD,dst=/work" \
  --workdir /work \
  node:24-alpine \
  sh -c 'npm pkg set dependencies.dayjs=1.11.13 &&
         npm install --package-lock-only --ignore-scripts --no-audit --no-fund'

grep -n '"dayjs"' package.json package-lock.json | head
~~~

**Không sửa source/test ở lần D**. Lệnh `npm pkg set` cập nhật `package.json`, sau đó `npm install --package-lock-only` đồng bộ lockfile. Nếu package registry unavailable, sửa lỗi network/lockfile rồi mới tiếp tục; không xóa lockfile hoặc dùng `npm install` ngẫu nhiên trong Dockerfile.good để vượt lỗi.

### 10.2. Build lại Dockerfile.good test target

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target unit-test \
  -t cachelab003:test --progress=plain --load . \
  2>&1 | tee build-logs/D-good-test-deps-change.log

printf 'D test elapsed: %s seconds\n' "$SECONDS"
~~~

Dự kiến:

~~~text
[deps COPY package manifests]  → cache miss
[deps RUN npm ci]               → CHẠY LẠI
[unit-test RUN npm test]        → CHẠY LẠI / phụ thuộc state mới
~~~

Nếu `npm ci` không chạy lại sau khi thực sự đổi `package.json` và lockfile, cần điều tra có đang build **đúng context** không, files đã được save chưa và Dockerfile/target có trỏ tới các manifests thật không.

### 10.3. Build lại runtime target

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good --progress=plain --load . \
  2>&1 | tee build-logs/D-good-runtime-deps-change.log

printf 'D runtime elapsed: %s seconds\n' "$SECONDS"
~~~

Do `deps` vừa được build từ test target, bước `RUN npm ci` ở lần build runtime có thể đã **CACHED**; không được hiểu rằng “đổi lockfile mà npm không rerun”. Phải xem log `D-good-test-deps-change.log`, **bước đầu tiên sau đổi manifests**.

### 10.4. Đọc khác biệt cache mount

Ở lần D, BuildKit không được phép tái dùng kết quả install cũ vì dependency tree mới. Tuy nhiên:

- `lodash` tarball/version cũ có thể đã có trong `/root/.npm` cache mount.
- Npm có thể chỉ cần tải thêm `dayjs`.
- `node_modules` được `npm ci` dựng lại đúng lockfile trong new image layer.
- Cache mount **không tự đảm bảo** 0 network calls; registry metadata/revalidation, missing archives và settings có thể cần network.
- npm cache data có thể bị GC; lần đầu sau chuyển builder sẽ không còn.

**Tối ưu đúng:** `RUN npm ci` **rerun vì lockfile khác**, nhưng tốc độ có thể được cải thiện vì package download cache. Cố ép `RUN npm ci` vẫn cached bằng cách không copy lockfile hoặc xóa dependency metadata khỏi cache key là **sai tính đúng đắn**.

### 10.5. So với Dockerfile.bad

~~~bash
set -o pipefail
SECONDS=0

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/D-bad-deps-change.log

printf 'D bad elapsed: %s seconds\n' "$SECONDS"
~~~

Ở lần này, cả hai Dockerfiles đều cần cài lại dependency. Tuy nhiên Dockerfile.good có cache mount, còn Dockerfile.bad mẫu **không**. Nếu muốn tách riêng tác động của cache mount khỏi tác động của COPY ordering, hãy tạo một Dockerfile thứ ba có cùng thứ tự good nhưng bỏ cache mount; **không nhầm chênh lệch thời gian của bad vs good là do riêng cache mount**.

### 10.6. Kiểm tra package mới nằm trong runtime image

~~~bash
docker run --rm cachelab003:good \
  node -e 'console.log(require("dayjs")().isValid())'
~~~

Kỳ vọng `true`, vì package đã được cài theo lockfile. Đây là lệnh thực thi trong **lab image**, không phải lệnh quét bảo mật. Đừng để một dependency thừa tồn tại trong image production chỉ để kiểm tra caching.

### 10.7. Khi package.json và package-lock.json không đồng bộ

Một case lỗi học tập:

~~~text
package.json:         dayjs = 1.11.13
package-lock.json:    chưa cập nhật dayjs
RUN npm ci:           FAIL
~~~

Đây là **điều nên xảy ra** để CI không âm thầm sửa dependency graph. Khắc phục đúng: tạo lockfile mới bằng npm, review diff, commit cùng manifest, rồi build lại. Không chuyển từ `npm ci` sang `npm install` chỉ để pipeline xanh.

## 11. Đo lần E: thay đổi file bị .dockerignore loại trừ

Phần này chứng minh rằng **context hygiene** không chỉ giúp giảm dữ liệu gửi tới builder mà còn tránh cache invalidation do file local không liên quan.

### 11.1. Ghi một tệp chỉ dành cho phép đo

~~~bash
printf 'This file is deliberately ignored by Docker build context.\n' \
  > build-logs/notes.txt

test -s build-logs/notes.txt
~~~

`.dockerignore` đã chứa:

~~~dockerignore
build-logs
~~~

Vì thế `COPY . .` trong Dockerfile.bad **không** copy tệp này. Nếu mọi thứ khác giữ nguyên, việc đổi `notes.txt` không làm khác checksum của source mà `COPY . .` sử dụng.

### 11.2. Build lặp lại và quan sát

~~~bash
set -o pipefail

docker buildx build \
  -f Dockerfile.bad -t cachelab003:bad \
  --progress=plain --load . \
  2>&1 | tee build-logs/E-bad-ignored-file.log

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/E-good-ignored-file.log
~~~

Kỳ vọng: khi không đổi file khác, `COPY . .` ở bad và `deps`/`COPY src` ở good có thể đều `CACHED`. Nếu kết quả bất thường, kiểm tra `.dockerignore`, builder/cache state và có file **không bị ignore** nào khác thay đổi hay không.

### 11.3. Nếu quên ignore build logs?

Một lỗi thực tế:

~~~text
Dockerfile: COPY . .
CI: build ... | tee build.log
Build log thay đổi mỗi lần
COPY . . lấy build.log
→ context thay đổi → cache miss dù source app không đổi
~~~

Điều tương tự xảy ra khi build context vô tình có:

- `node_modules/` của host.
- `coverage/` tạo từ test.
- Tệp `.DS_Store` hoặc editor swap/temp files.
- Local `.env` hay credential files.
- `.git/` (Git metadata, refs, hooks), nếu ứng dụng không cần.
- `dist/` build artifact cũ.
- Logs từ các lệnh `docker buildx`.

**Đừng “fix” bằng cách bỏ test/logging**. Hãy quản lý build context và thứ tự instructions đúng.

### 11.4. Vì sao không nên đưa .dockerignore vào một luật quá rộng?

Nếu viết:

~~~dockerignore
*
~~~

rồi không tạo exception đầy đủ, Dockerfile có thể không thấy `package.json`, `package-lock.json`, `src/` hoặc `test/`, dẫn đến `COPY failed: file not found`. Một bộ ignore rules phải **giữ toàn bộ source cần build** và **loại phần không cần**.

Trong project thật có generated code hoặc vendor dependencies, cần xác định điều gì được commit, điều gì sinh ra trong build và điều gì phải tồn tại trong context. Đừng xem `*.json` là “rác” khi package-lock chính là cache boundary.

## 12. Đo lần F: chỉ đổi timestamp, nội dung không đổi

Trên Linux, sau khi xác nhận build vừa thành công và không ai khác chỉnh file:

~~~bash
touch src/greeting.js

docker buildx build \
  -f Dockerfile.good --target runtime \
  -t cachelab003:good \
  --progress=plain --load . \
  2>&1 | tee build-logs/F-touch-source.log
~~~

Theo Docker Docs, `mtime` của tệp `COPY` không nằm trong cache checksum. Vì vậy **chỉ đổi mtime** thường không làm `COPY src/` cache miss.

Nếu cached result không được dùng, kiểm tra:

1. Thao tác edit/format tool có vô tình đổi **nội dung hoặc mode** của file không?
2. Có đổi `ARG`, Dockerfile, builder/context, base image hay platform không?
3. Builder có bị garbage collected hoặc cache import/export khác không?
4. Dùng đúng `Dockerfile.good` và `--target runtime` không?

**Không dựa vào timestamp là tín hiệu chắc chắn để buộc build lại**. Nếu thật sự cần invalidate một bước, dùng cơ chế có chủ đích và có audit.

## 13. Bảng tổng hợp kết quả đo (điền từ log thật)

Lấy thông tin trong `build-logs/`. Ký hiệu:

- `HIT`: bước `RUN npm ci` hiện `CACHED`.
- `MISS`: bước `RUN npm ci` thật sự thực thi.
- `N/A`: build target không đi qua bước đó hoặc bước không tồn tại.
- `? `: log thiếu thông tin, cần kiểm tra lại.
- **Elapsed** là thời gian đo từ máy; không điền theo mong đợi.

| Case | Log | `npm ci` HIT/MISS | `npm test` HIT/MISS | Elapsed (giây thực tế) | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| A1 bad | `A1-bad.log` | Tự điền | N/A | Tự điền | Lần đầu đối chứng |
| A1 good test | `A1-good-test.log` | Tự điền | Tự điền | Tự điền | Stage có test |
| A1 good runtime | `A1-good-runtime.log` | Thường HIT sau test stage | N/A | Tự điền | Dùng lại deps |
| B bad | `B-bad-repeat.log` | Thường HIT | N/A | Tự điền | Không đổi source |
| B good test | `B-good-test-repeat.log` | Thường HIT | Thường HIT | Tự điền | Không đổi source |
| B good runtime | `B-good-runtime-repeat.log` | Thường HIT | N/A | Tự điền | Không đổi source |
| C bad | `C-bad-source-change.log` | Thường MISS | N/A | Tự điền | Source/test đổi |
| C good test | `C-good-test-source-change.log` | **HIT kỳ vọng** | **MISS kỳ vọng** | Tự điền | Chỉ source/test đổi |
| C good runtime | `C-good-runtime-source-change.log` | **HIT kỳ vọng** | N/A | Tự điền | Runtime COPY src đổi |
| D good test | `D-good-test-deps-change.log` | **MISS kỳ vọng** | Thường MISS | Tự điền | Manifest+lock đổi |
| D good runtime | `D-good-runtime-deps-change.log` | Thường HIT sau D test | N/A | Tự điền | Cùng builder |
| D bad | `D-bad-deps-change.log` | MISS | N/A | Tự điền | Dependency đổi |
| E bad/good | `E-*-ignored-file.log` | HIT kỳ vọng | N/A | Tự điền | Chỉ ignored file đổi |
| F good | `F-touch-source.log` | HIT kỳ vọng | N/A | Tự điền | Chỉ mtime |

### 13.1. Lệnh lọc log

~~~bash
grep -n -E 'CACHED|npm ci|npm test|COPY ' \
  build-logs/C-bad-source-change.log \
  build-logs/C-good-test-source-change.log \
  build-logs/C-good-runtime-source-change.log \
  build-logs/D-good-test-deps-change.log

# Một log đầy đủ để xem các bước có dữ liệu:
less build-logs/D-good-test-deps-change.log
~~~

**Không tự động grep `CACHED` rồi đếm tổng số dòng để tuyên bố tối ưu thành công.** Cần xác định **đúng bước dependency install** và những inputs liên quan của nó.

### 13.2. Định lượng hiệu quả đúng cách

Một báo cáo có thể ghi:

~~~text
Metric 1: Có/không phải chạy npm ci khi source-only change?
Metric 2: Thời gian rebuild sau source-only change.
Metric 3: Thời gian dependency install sau lockfile change.
Metric 4: Bytes chuyển qua build context, kích thước final image.
Metric 5: Có bị lỗi test hoặc sai package version không?
Metric 6: Có SBOM/provenance và policy gate thích hợp khi release không?
~~~

**Kết luận đúng** chỉ khi build đạt functional/security requirements và các bước cache được chứng minh. Một lần nhanh do registry gần hơn hoặc CPU nhàn hơn không tự đủ làm bằng chứng.

### 13.3. Không so sánh “cold build” khi cache chưa thật sự lạnh

Ví dụ `docker buildx build --no-cache` bỏ instruction layer cache trong build đó, nhưng cache mount npm **có thể vẫn còn**. Do vậy lệnh này không mô phỏng chính xác runner mới hoàn toàn không có cache, và không tạo cơ sở so sánh mạng với `npm ci` ở môi trường sạch.

Muốn đo cold start chặt chẽ, dùng **một builder/VM thử nghiệm riêng đã có kế hoạch khởi tạo và cleanup**, không prune shared builder đang phục vụ công việc khác. Ghi lại trạng thái builder/cache trước khi đo.

## 14. Cache key nâng cao: ARG, environment và bước bị đặt sai

### 14.1. Tại sao ARG có thể làm cache miss?

~~~dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=dev
RUN echo "label=$BUILD_LABEL"
~~~

Nếu thay giá trị `BUILD_LABEL` khi build, bước `RUN` liên quan có thể invalidate. Với một `ARG` được khai báo trước `RUN`, thay giá trị có thể làm cache miss từ điểm nó được dùng/được đưa vào environment của RUN theo Dockerfile semantics.

Một anti-pattern:

~~~dockerfile
FROM node:24-alpine
ARG GIT_COMMIT
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
~~~

Nếu pipeline đổi `--build-arg GIT_COMMIT` theo mỗi commit, việc để `ARG` ảnh hưởng `RUN npm ci` sớm **có thể phá dependency cache** dù lockfile không đổi.

Tốt hơn: chỉ khai báo/dùng build metadata tại **bước cuối** hoặc tạo OCI labels bằng release/exporter workflow phù hợp, không đặt một cache-busting build arg trước expensive dependency install.

### 14.2. Biến môi trường ảnh hưởng tới cài packages

Nếu bạn đổi:

~~~dockerfile
ENV NODE_ENV=production
RUN npm ci --omit=dev
~~~

so với môi trường không khai báo `NODE_ENV`, cache graph và npm behavior có thể khác. Đừng thay env/flags qua lại giữa các phép đo rồi kết luận do source change.

### 14.3. COPY thứ tự nhưng quên lockfile

Anti-pattern:

~~~dockerfile
COPY package.json ./
RUN npm install
COPY package-lock.json ./
COPY src/ ./src/
~~~

Bước cài dependency **không phụ thuộc vào lockfile đúng lúc**, dễ tạo tree khác với CI expectations. Tối ưu cache bằng cách loại lockfile khỏi dependency step là **không đúng tính tái hiện**. Luôn `COPY package.json package-lock.json ./` trước `RUN npm ci`.

### 14.4. Build scripts có thể ghi vào cache hoặc mang native dependencies

Trong project Node thật, `npm ci` có thể chạy lifecycle scripts và cài native modules. Nếu dependencies compile native `.node` addons, chúng phải tương thích **OS/architecture/libc** của runtime. Đừng copy `node_modules` từ host macOS sang Linux Alpine chỉ để tiết kiệm thời gian; `node:alpine` dùng musl, khác nhiều image glibc.

Cache key và BuildKit stage phải tôn trọng `linux/amd64`, `linux/arm64` và target platform. Một `node_modules` installation cho ARM64 không nên bị tái sử dụng như artifact hợp lệ cho amd64. Với multi-platform builds, xây dependency stages theo target phù hợp và kiểm thử từng platform.

## 15. Cache của BuildKit và image layers không phải một “kho duy nhất”

Có ít nhất bốn nhóm cần phân biệt:

| Lớp | Ví dụ | Ai quản lý? |
| --- | --- | --- |
| BuildKit instruction cache | `COPY` và `RUN` result snapshots | Buildx builder |
| BuildKit cache mount | `/root/.npm` tarball cache | BuildKit builder local storage |
| Local Engine image store | `cachelab003:good` sau `--load` | Docker daemon |
| External build cache | Registry `:buildcache-main` hoặc GitHub Actions cache | Registry/CI backend, builder import/export |

`docker image ls` liệt kê images trong **Engine**, không phải toàn bộ internal BuildKit cache records. `docker buildx du` có thể cho biết dung lượng cache của builder được chọn; `docker system df` nói về Docker Engine objects và có thể không thể hiện đầy đủ mọi cache mount trên builder backend khác.

### 15.1. Kiểm tra builder và dung lượng mà không xóa gì

~~~bash
docker buildx ls
docker buildx du
docker image ls --filter reference='cachelab003:*'
docker system df
~~~

`docker buildx du` và `docker system df` chủ yếu dùng để quan sát; các con số có thể khác theo driver, Docker Engine version, containerd image store và GC state.

### 15.2. Tại sao image đã xóa nhưng cache vẫn còn?

Xóa `cachelab003:good` khỏi local image store không nhất thiết xóa BuildKit snapshots hoặc npm cache mount. Ngược lại, BuildKit GC có thể loại cache records dù bạn còn image tag trong Engine. Đừng dùng image tag list như proxy cho cache hit certainty.

### 15.3. Buildx builders tách biệt

`docker buildx ls` có thể cho thấy các builders với driver `docker`, `docker-container`, remote hoặc Kubernetes. Chuyển builder nghĩa là chuyển nơi quản lý cache (trừ những phần đã externalize/import), khiến lần build mới không nhìn thấy cached result cũ. Một lệnh `docker context use` cũng có thể đổi daemon/builder context phù hợp.

Trong lab **không tự thay builder giữa B, C, D, E, F**. Nếu bất đắc dĩ phải chuyển, ghi nhận cache reset là thay đổi môi trường chứ không quy về source edit.

## 16. Khi nào dùng --no-cache, --no-cache-filter và --pull?

Các flag này phục vụ mục tiêu khác nhau:

| Flag/biện pháp | Mục đích | Giới hạn |
| --- | --- | --- |
| `--no-cache` | Không tái dùng instruction cache cho build đó | Không đảm bảo cache mounts/network caches rỗng |
| `--no-cache-filter deps` | Invalidate có chọn lọc stage `deps` khi backend/version hỗ trợ | Các downstream cần thiết vẫn phải rebuild |
| `--pull` | Yêu cầu kiểm tra/tải base image mới hơn khi cần | Không tự chạy vulnerability scan |
| Đổi `package-lock.json` | Khi dependency tree được cập nhật hợp lệ | Khiến install layer miss là đúng |
| Đổi Dockerfile instruction | Khi logic build/options đổi | Invalidate có thể lan downstream |
| Builder/CI cache reset | Khi cần một phép đo cold hoặc khắc phục corrupt cache | Không nên làm trên shared infrastructure |
| `docker buildx prune` | Dọn cache theo scope có chủ đích | **Có thể xóa cache project khác và làm CI chậm** |

### 16.1. Ví dụ --no-cache-filter

~~~bash
# Chỉ trong lab, khi muốn kiểm tra riêng dependency stage
docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --no-cache-filter deps \
  --progress=plain \
  --load \
  --tag cachelab003:good \
  .
~~~

Khi thực hiện, đừng báo “source-only change gây miss” vì bạn vừa **cố ý ép stage deps rebuild**. Đây là dụng cụ chẩn đoán, không là kết quả benchmark C.

### 16.2. --pull và mutable base tag

Base image tag có thể bị cập nhật. Nếu bạn dùng:

~~~dockerfile
FROM node:24-alpine
~~~

một lần build sau có thể lấy digest mới hoặc vẫn dùng base đang cached tùy trạng thái builder và flags. Khi base đổi, dependency stage có thể cần rebuild dù package manifests không đổi. Trong release production, thường pin base digest và có automation/chính sách nâng version an toàn thay vì “cứ giữ cache cũ”.

### 16.3. RUN apt-get update hoặc npm install có tự phát hiện CVE mới không?

Không. BuildKit cache lookup của lệnh `RUN` **không kiểm tra tự động trạng thái package repository phía ngoài**. Nếu `RUN apk add ...` hoặc `RUN apt-get update ...` bị cached, command không chạy lại để nhận security updates. Tương tự, `RUN npm ci` được cached sẽ không “kiểm tra advisory mới” cho package đã lock.

Cần **quy trình scan SBOM/image theo advisory DB mới**, nâng version/base có chủ đích rồi build image digest mới. Không dựa vào “đã build hôm nay” như bằng chứng mọi package đều mới.

## 17. Áp dụng vào CI: vì sao local có cache nhưng runner mới lại chậm?

Khi chạy liên tiếp trên laptop, Dockerfile.good có thể reuse deps layer từ BuildKit local cache. Trong CI, mỗi job có thể dùng VM/runner mới, Buildx builder mới và cache storage trống.

~~~mermaid
flowchart TD
    CI1["CI run #1, runner A"] --> BUILD1["Build image<br/>deps cache generated"]
    BUILD1 --> END1["Runner A terminated<br/>local cache có thể mất"]
    CI2["CI run #2, runner B"] --> MISS["Builder mới:<br/>không có deps cached layer"]
    REG["OCI registry cache<br/>:buildcache-main"] --> IMPORT["--cache-from"]
    IMPORT --> CI2
    CI2 --> EXPORT["--cache-to mode=max<br/>sau build được phép ghi"]
    EXPORT --> REG
~~~

**Tối ưu layer ordering chỉ giải quyết một nửa bài toán CI**. Nếu builder không có cache giữa runs, dù `COPY package.json` đứng đầu, runner vẫn phải làm lại bước cài package. Cần cân nhắc **external BuildKit cache** để import/export qua những lần build.

### 17.1. Registry cache với Buildx

Ví dụ **chỉ minh họa**, không chạy khi chưa có quyền truy cập registry:

~~~bash
IMAGE="ghcr.io/your-org/cachelab003"
CACHE_REF="ghcr.io/your-org/cachelab003:buildcache-main"
CANDIDATE_TAG="candidate-replace-with-commit"

docker buildx build \
  --file Dockerfile.good \
  --target runtime \
  --platform linux/amd64 \
  --cache-from "type=registry,ref=$CACHE_REF" \
  --cache-to "type=registry,ref=$CACHE_REF,mode=max" \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Lệnh thay đổi remote registry; chỉ dùng với `IMAGE`, `CACHE_REF` thuộc repository được cấp phép. Không dùng namespace `your-org` nguyên văn và không thử ghi vào image repository của người khác.

### 17.2. Vì sao mode=max?

- `mode=min`: export cache cần cho image output cuối theo mô hình cache backend.
- `mode=max`: export cache nhiều intermediate stages hơn, hữu ích cho **multi-stage Dockerfile** gồm deps/test/runtime.
- Với pipeline chỉ xuất final stage, nhiều cache entries của stage khác có thể không có trong cache exporter ở mode=min.
- `mode=max` thường tốn storage/bandwidth hơn; đánh đổi với tốc độ rebuild.

Registry cache là **một object/cache reference riêng**, không nên trùng với image tag dùng làm kết quả phát hành. Nếu ghi đè cache ref với image ref, bạn có thể phá nghĩa của cả hai.

### 17.3. Yêu cầu backend/driver

Theo tài liệu Docker, registry cache exporter với default `docker` driver phụ thuộc vào **containerd image store** được bật; nếu không, chọn Buildx driver có hỗ trợ như `docker-container` hoặc cấu hình Engine phù hợp.

Không suy “Docker buildx có cài” là mọi cache exporter đều hoạt động. Khi exporter báo unsupported, kiểm tra:

~~~bash
docker buildx version
docker buildx ls
docker info
~~~

Trên host dùng chung, không tự thay default builder/daemon storage backend để chữa một exercise. Liên hệ người quản trị và chọn builder do CI quản lý.

### 17.4. External cache KHÔNG tự chứa npm cache mount

Đây là khác biệt thường gặp:

~~~text
CI run A:
  deps RUN npm ci → tạo image layer và lưu npm tarballs trong cache mount

Export --cache-to registry:
  có thể xuất BuildKit result/layers của deps
  KHÔNG tự xuất /root/.npm cache mount data

CI run B:
  import image layers từ registry → deps RUN có thể CACHED
  nếu lockfile đổi → deps RUN rerun
  npm download cache mount của runner B có thể rỗng
~~~

Vì vậy, cache layer có thể hoạt động xuyên CI runs trong khi **npm package download cache mount không tồn tại** trên runner mới. Đừng mô tả `--cache-to` như một giải pháp tự động chia sẻ mọi contents của `RUN --mount=type=cache`.

Có các cơ chế/workarounds để chuyển cache mount data riêng nhưng cần kiểm tra security, tính đồng thời, quota và platform dependencies. Với phần lớn pipeline, ưu tiên **đúng layer boundaries** và **registry cache hợp lệ** trước khi thêm thủ thuật phức tạp.

## 18. CI sample: test trước, build candidate và cache được kiểm soát

Ví dụ GitHub Actions dưới đây thể hiện cấu trúc release-ready cơ bản (cần thay repository, quyền và versions theo tổ chức). Workflow chỉ trigger trên `main` đã được bảo vệ; untrusted pull requests **không được phép** ghi cache ref mà release job sẽ tin dùng.

~~~yaml
name: docker-cache-lab

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    env:
      IMAGE: ghcr.io/your-org/cachelab003
      CACHE_REF: ghcr.io/your-org/cachelab003:buildcache-main
    steps:
      - name: Checkout
        uses: actions/checkout@v6

      - name: Setup Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to registry
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Run unit-test stage
        uses: docker/build-push-action@v7
        with:
          context: .
          file: Dockerfile.good
          target: unit-test
          push: false
          cache-from: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main

      - name: Build/push candidate image
        uses: docker/build-push-action@v7
        with:
          context: .
          file: Dockerfile.good
          target: runtime
          platforms: linux/amd64
          push: true
          tags: ghcr.io/your-org/cachelab003:candidate-${{ github.sha }}
          cache-from: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main
          cache-to: type=registry,ref=ghcr.io/your-org/cachelab003:buildcache-main,mode=max
          provenance: mode=min
          sbom: true
~~~

**Điều kiện áp dụng:**

- `your-org` phải thay bằng GitHub organization/repository có quyền GHCR package push.
- Ví dụ dùng version tags của Actions để dễ đọc; **production phải pin từng Action theo full commit SHA được duyệt**, kiểm soát dependency updates.
- GHCR `GITHUB_TOKEN` phải có `packages:write` và repository/package permissions phù hợp.
- Các lệnh truy cập registry và build cache có thể thất bại do permissions, network hoặc backend driver.
- Job test `push: false` và target `unit-test` chạy `npm test`; job runtime **không tự chạy lại test stage**. Nếu test fail, GitHub Actions dừng trước push.
- Mẫu này **chưa có smoke test trên candidate digest**, vulnerability policy gate, Cosign verification, approval và deployment. Không gọi nó là một release security pipeline hoàn chỉnh.
- Candidate image chỉ được coi là đủ điều kiện phát hành sau khi kiểm tra **chính OCI digest** của image đã push trong một quy trình đầy đủ.

### 18.1. Bổ sung artifact-level test và scan, không rebuild

Sau `docker/build-push-action`, lấy `steps.<build_id>.outputs.digest`, tạo `registry/image@sha256:...` rồi:

1. `docker pull image@digest`, chạy HTTP smoke/integration test trên **đúng image đã push**.
2. Quét `registry://image@digest` bằng Docker Scout hoặc scanner với policy/exit code.
3. Kiểm tra SBOM/provenance và platform coverage.
4. Ký/verify nếu release policy yêu cầu.
5. Gắn release tag cho **chính digest đó** mà không build lại.
6. Deploy theo `image@digest`.

Lý do: external cache làm build nhanh, nhưng không chứng minh bản release là cùng artifact đã kiểm tra. **Tối ưu cache và bảo vệ chuỗi cung ứng cần đi cùng nhau**.

### 18.2. Không cho pull requests không tin cậy ghi shared release cache

Một shared cache `:buildcache-main` bị ghi bởi pipeline chạy code untrusted có thể tạo nguy cơ cache poisoning hoặc race/overwrite. Một thiết kế an toàn hơn:

| Nguồn CI | Đọc cache | Ghi cache |
| --- | --- | --- |
| PR từ fork/untrusted branch | Chỉ đọc cache từ nguồn được duyệt nếu policy cho phép | **Không** ghi shared protected cache |
| Trusted main branch | Đọc cache đã kiểm soát | Được ghi protected cache ref |
| Release signing/promotion | Có thể đọc trusted cache khi build | Không nên để tùy ý ghi hoặc thay release artifact |
| Scheduled rebuild/security patch | Đọc cache theo policy | Ghi ref/version thuộc trust domain được duyệt |

Nếu tổ chức dùng `type=gha`, cũng cần hiểu GitHub Actions cache scopes, API token, quota, read/write restrictions và vấn đề cache mounts không tự được export. Không đưa secrets vào cache key hay cache tarballs.

## 19. Cache và bảo mật: nhanh không đủ

### 19.1. Đừng đặt token vào ARG/ENV

Anti-pattern:

~~~dockerfile
ARG NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken "$NPM_TOKEN" \
    && npm ci
~~~

Dữ liệu `ARG` có thể xuất hiện trong build metadata/provenance/logs, token có thể lưu lại trong file npm config hoặc layers. **Không áp dụng ví dụ này** với credential thật.

Thay vào đó, BuildKit có secret mount cho private npm configuration:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    --mount=type=cache,id=npm-private-cache-003,target=/root/.npm,sharing=locked \
    npm ci --omit=dev --no-audit --no-fund
~~~

Khi build, truyền secret từ source được cấp quyền:

~~~bash
# NPMRC_PATH trỏ file bảo mật do CI secret manager cấp trong môi trường phù hợp
docker buildx build \
  --secret id=npmrc,src="$NPMRC_PATH" \
  --tag cachelab003:private-demo \
  --load \
  .
~~~

Đây là **mẫu riêng**, không chạy nguyên dạng với Dockerfile.good của lab (Dockerfile.good hiện **không yêu cầu secret**). Việc mount file secret không có nghĩa script không thể tự log/copy token. Npm download cache có thể chứa metadata/artifacts của private packages; hạn chế quyền truy cập và retention của cache mount/external cache cho đúng trust boundary.

### 19.2. Nội dung secret không tự làm invalidation

BuildKit **không tự dùng bytes của secret mount làm cache key**. Nếu token/secret thay, bước `RUN` có thể tiếp tục CACHED vì command và public inputs không đổi. Điều này giúp bảo vệ nội dung secret, nhưng nếu build outcome thật sự cần chạy lại sau rotation, hãy invalidate bước một cách **có chủ đích** bằng một tham số **không bí mật**, ví dụ policy/credential epoch counter, và ghi audit.

Không đưa raw password/token vào `--build-arg CACHEBUST=...`. Build ARG values có thể được lưu ở metadata/provenance; cache-bust value phải không nhạy cảm.

### 19.3. Cache poisoning và rủi ro của nguồn base

- Base `FROM` từ một tag không được kiểm soát có thể bị thay bởi một digest khác; pin digest và verify registry provenance khi cần.
- Package tarballs trong npm cache mount có integrity checks theo lockfile, nhưng vẫn phải xác thực dependency source, scripts và supply-chain policy.
- BuildKit cache imported từ registry cần có **trust/permissions** tương xứng; không cho untrusted jobs ghi protected cache.
- Cache exporter không phải nơi lưu secrets hay signing keys.
- `npm ci --no-audit` không tương đương “không có CVEs”; scan image runtime sau build.
- Một cached `npm ci` không tự cập nhật packages cũ khi CVE mới xuất hiện; dùng lockfile update/base update + rebuild được duyệt.
- Stage `COPY src` không được bỏ qua vì “đã cached dependencies”; ứng dụng cần artifact mới phản ánh source mới.

### 19.4. Multi-platform và native dependencies

Nếu thêm `--platform linux/amd64,linux/arm64`:

- Từng platform phải có image manifest và runnable runtime.
- Node native addons có thể cần compile theo target architecture, glibc/musl ABI.
- Không copy một `node_modules` đã cài trên macOS hoặc amd64 vào image ARM64 chỉ nhờ chọn platform tag.
- Cache mount npm lưu archives có thể dùng lại một số packages nhưng **không phải installed `node_modules` chung cho mọi architecture**.
- Buildx builder có thể cần native nodes/QEMU/cross-compiler tương ứng; đo cache per-platform.
- Scanner/CI phải test mỗi platform bắt buộc, không chỉ amd64.

## 20. Troubleshooting: cache hit sai kỳ vọng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và cách xử lý |
| --- | --- | --- |
| `npm ci` chạy lại sau mỗi sửa source ở bad | `COPY . .` trước install | Tách `COPY package manifests` trước `RUN npm ci` |
| Good vẫn rerun npm sau source edit | Đổi builder, base, ARG, manifests hoặc Dockerfile thực | Xem `buildx ls`, log `COPY`, diff manifests |
| Good `COPY src` không đổi dù đã “touch” | mtime không nằm trong checksum | Sửa content thật và đọc lại source |
| Good không phát hiện sửa code | Đang build sai context/path hoặc bị ignore | `pwd`, build context `.`, `.dockerignore`, Dockerfile COPY paths |
| `npm ci` báo package-lock mismatch | Đổi `package.json` nhưng chưa update lock | Tạo lockfile bằng npm, commit/review |
| `npm ci` báo ENOENT package-lock | Lock chưa tạo hoặc bị ignore | `test -s package-lock.json`, `.dockerignore` |
| `npm ci` chạy lại dù lock không đổi | Trước bước install có `ARG`/instruction đổi | Đọc Dockerfile history và verbose logs |
| Image thiếu module | Runtime copy modules sai path hoặc cài với sai flags | `COPY --from=deps`, `npm ci` logs, module require |
| App chạy nhưng test không được thực thi | Chỉ build `--target runtime` | Build `--target unit-test` tường minh |
| Node test chạy nhưng CI xanh dù test fail | Exit code bị swallow bởi pipe/CI step | `set -o pipefail`, no `|| true` |
| Build log thay đổi làm bad luôn miss | Logs bị copy trong `COPY . .` | Ignore `build-logs/` |
| Cache mount có mà vẫn download | Cache bị GC/miss hoặc package mới | Điều tra npm log, builder, network, lock |
| Cache mount trống trong CI mới | Cache mount không được external-export mặc định | Import layer cache; cân nhắc mount persistence riêng |
| `cache-to type=registry` unsupported | Builder driver/containerd store không phù hợp | `buildx ls`, docs cache backends |
| Registry cache không được import | Wrong ref, auth, cache chưa có, offline | `cache-from` log, permissions, verify ref |
| Untrusted PR ghi đè protected cache | Cache IAM/workflow permissions sai | Tách trust scope, chỉ main trusted ghi |
| `docker image ls` không hiện BuildKit cache | Engine image store và builder cache khác | `docker buildx du`, builder selection |
| `--load` mất multi-platform index | Classic image store/exporter limits | Dùng `--push` với OCI registry khi multi-platform |
| `--no-cache` nhưng npm vẫn nhanh | Cache mount/download caches vẫn còn | Không coi đây là hoàn toàn cold |
| `--pull` làm mọi thứ rebuild | Base digest cập nhật | Đây có thể là security patch hợp lệ |
| Dùng mtime để cache-bust không hiệu quả | Docker ignores mtime for COPY checksum | Thay version/input có chủ đích |
| File secret xuất hiện trong image | `COPY . .`, ARG/ENV, không ignore | Rà soát context, rotate, BuildKit secrets |
| Khác biệt giữa amd64 và arm64 | Native deps hoặc stage platform sai | Kiểm tra manifest, native modules, target test |
| Build được nhưng runtime HTTP không lên | Startup, port, process exited | `docker logs`, inspect, port bind |
| `docker buildx prune` ảnh hưởng jobs khác | Shared cache bị xóa | Không prune host shared, dùng managed GC |

### 20.1. Cây quyết định khi kết quả khác kỳ vọng

~~~mermaid
flowchart TD
    A["Sau đổi source, npm ci lại RUN"] --> B{"Dùng Dockerfile.bad?"}
    B -->|Có| FIX["Đổi thứ tự COPY theo Dockerfile.good"]
    B -->|Không| C{"package.json / lockfile có đổi không?"}
    C -->|Có| EXPECT["Cài lại dependencies là ĐÚNG"]
    C -->|Không| D{"Cùng builder/context/platform/base?"}
    D -->|Không| RESET["Cache store khác hoặc base changed"]
    D -->|Có| E{"File khác bị copy/bind hoặc ARG đổi?"}
    E -->|Có| INPUT["Giảm build context / đặt ARG phù hợp"]
    E -->|Không| CACHE["Xem detailed BuildKit logs và cache availability"]
    EXPECT --> VERIFY["Unit test + runtime smoke test"]
    FIX --> VERIFY
    RESET --> VERIFY
    INPUT --> VERIFY
    CACHE --> VERIFY
~~~

**Không sửa cache issue bằng cách bỏ qua test hoặc bỏ lockfile**. Nếu dependencies thật sự đổi, cache miss là tính năng bảo đảm đúng đắn.

## 21. Tiêu chí hoàn thành bài lab

Để coi thực hành thành công, không chỉ cần image build PASS. Hãy nộp **bằng chứng** ở từng nhóm:

### 21.1. Tính đúng đắn của source và dependencies

- [ ] `package.json` có `lodash` với version cụ thể.
- [ ] `package-lock.json` được tạo bằng npm và đồng bộ manifest.
- [ ] `npm ci` thành công trước và sau khi thêm `dayjs`.
- [ ] `npm test` thật sự chạy trong `unit-test` target.
- [ ] Sau sửa source, unit test kỳ vọng message mới và PASS.
- [ ] Final runtime `cachelab003:good` chạy được, `/health` trả `ok`.
- [ ] Runtime chạy `USER node`, không cần root.
- [ ] `node_modules` không được copy từ host vào image.

### 21.2. Chứng minh cache behavior

- [ ] Lưu log A1, B, C, D, E, F vào thư mục bị ignore.
- [ ] Đánh dấu chính xác bước `RUN npm ci` và trạng thái `CACHED`/executed.
- [ ] Chỉ sửa source: bad mất cache install, good giữ dependency layer cache.
- [ ] Đổi dependency/lockfile: good cài lại đúng lúc, không dùng install layer cũ.
- [ ] Có thể giải thích npm cache mount tận dụng tarball mà không tự cache `node_modules` sai phiên bản.
- [ ] Sửa file dưới `build-logs/` không ảnh hưởng build context khi `.dockerignore` đúng.
- [ ] Chỉ `touch` file không được gọi là thay đổi nội dung.
- [ ] Thời gian trong báo cáo lấy từ máy thực hành, không bịa số.
- [ ] Giữ nguyên builder/context/platform/flags cho các phép so sánh.

### 21.3. An toàn và vận hành

- [ ] Không dùng `docker builder prune`/`docker system prune` trên shared daemon.
- [ ] Không đưa `.env`, private keys hoặc tokens vào build context/layers.
- [ ] Không dùng token thật qua `ARG`/`ENV`.
- [ ] Hiểu rằng external cache không tự mang cache mount contents.
- [ ] CI chỉ cho nguồn đáng tin ghi protected cache.
- [ ] Không kết luận cache hit là image đã được vulnerability scan.
- [ ] Nếu phát hành, scan/ký/kiểm tra **OCI digest của artifact cuối cùng**, không rebuild từ cùng source rồi gọi là cùng gói.
- [ ] Có kế hoạch cleanup chỉ với images/containers của lab.

## 22. Thử thách mở rộng có kiểm soát

### 22.1. Thử thách 1 — tách hiệu ứng thứ tự COPY và npm cache mount

Hiện hai Dockerfiles khác nhau ở **hai đặc điểm**: COPY ordering và có/không cache mount. Muốn kết luận có căn cứ về tác động riêng từng yếu tố, thiết kế một ma trận 2×2:

| Biến thể | COPY manifests trước source? | npm cache mount? |
| --- | --- | --- |
| A | Không | Không |
| B | Có | Không |
| C | Không | Có |
| D | Có | Có |

Dùng cùng base image, flags, lockfile và builder. Sau source-only change, so `RUN npm ci` cache hit theo chiều **thứ tự COPY**. Sau lockfile change, so thời gian package download theo chiều **cache mount**. Không đổi nhiều biến cùng lúc rồi quy mọi chênh lệch cho một nguyên nhân.

**Không cần tạo thêm biến thể trong module data của bài học này**; thử thách là bài tập trong lab riêng của người học.

### 22.2. Thử thách 2 — sửa tệp test nhưng không sửa source

Chỉ thay assertion message/test name trong `test/greeting.test.js` (không thay package manifests). Dự đoán:

- Dockerfile.bad `COPY . .` miss → cài dependencies lại.
- Dockerfile.good `deps` vẫn cached.
- Dockerfile.good `unit-test` chạy lại `RUN npm test`.
- Dockerfile.good `runtime` có thể giữ image cached vì stage runtime **không copy test/** và không phụ thuộc `unit-test`.

Đây là sự phân tách hữu ích: **test input đổi không có nghĩa production runtime bytes phải đổi**. Tuy nhiên, CI vẫn phải chạy kiểm tra test mới trước phát hành.

### 22.3. Thử thách 3 — thêm file data vào source

Thêm file `src/message.txt` và chỉnh server đọc nó. Nếu Dockerfile.good đã dùng `COPY src/ ./src/`, file mới được đưa vào runtime; dependency stage không đổi. Nếu Dockerfile chỉ copy vài `.js` cố định, file mới có thể không được đóng gói. Tối ưu cache không được làm mất application assets hoặc configs cần thiết.

### 22.4. Thử thách 4 — thay base image digest

Pin một base image digest đã duyệt, ghi lại nó, sau đó cập nhật theo chính sách tới digest mới. Dự đoán cache invalidation và kiểm chứng rằng image mới được scan/test, không chỉ nhìn thấy cached dependency output. Đừng dùng một base `:latest` thay đổi không có log làm thí nghiệm khó lặp lại.

### 22.5. Thử thách 5 — buildx cache registry có kiểm soát

Trên một registry/staging lab được cấp phép:

1. Dùng builder hỗ trợ `type=registry`.
2. Build/push một lần với `--cache-to ...mode=max`.
3. Dùng một builder/runner lab mới và `--cache-from` cùng ref.
4. Chứng minh `RUN npm ci` có thể CACHED do imported result khi lockfile không đổi.
5. Đổi lockfile; quan sát `RUN npm ci` rerun và npm cache mount có thể vẫn trống trên builder mới.
6. Kiểm tra ai có quyền ghi cache, log import/export và scan đúng final image digest.

Đây là bài tập **có tác động registry và IAM**. Không chạy lên protected production caches nếu không được phép.

## 23. Dọn đúng đối tượng lab và giữ bằng chứng

### 23.1. Kiểm tra trước khi xóa

~~~bash
docker ps -a --filter name=cachelab003-api
docker image ls --filter reference='cachelab003:*'
docker buildx ls
~~~

Phải xác nhận container/image names thuộc lab. Nếu tên trùng một project khác, **không** dùng lệnh xóa chỉ dựa trên prefix.

### 23.2. Xóa container và image lab (tùy chọn)

~~~bash
# Chỉ khi container này thực sự do lab tạo và còn tồn tại
docker rm -f cachelab003-api

# Chỉ xóa đúng local image tags do lab tạo, khi không còn container tham chiếu
docker image rm cachelab003:bad cachelab003:good cachelab003:test
~~~

Lệnh có thể trả `No such container`/`No such image` nếu đã dọn từ trước; điều đó không có nghĩa cần xóa thêm tài nguyên khác.

**Không tự chạy:**

~~~bash
# Lệnh nguy hiểm cho môi trường chia sẻ: KHÔNG chạy trong lab
docker system prune --all --volumes
docker buildx prune --all
~~~

Chúng có thể ảnh hưởng cache, unused images, volumes và dữ liệu của workload khác. Cache mount/npm archives còn trong builder có thể được GC theo chính sách quản trị, **không bắt buộc phá toàn builder để dọn ba image tags**.

### 23.3. Giữ build logs phục vụ đánh giá

`build-logs/` chứa bằng chứng so sánh A–F và đã bị ignore khỏi build context. Bạn có thể giữ nó riêng trong lab cho tới khi hoàn tất bài thực hành. Trước khi chia sẻ ra ngoài, rà soát registry hosts, image names, đường dẫn riêng, network information hoặc package metadata có thể nhạy cảm.

Không cần đưa `build-logs` vào image hoặc release artifact. Không commit npm credentials, `.env` hay Docker config auth tokens.

## 24. Câu hỏi tự kiểm tra

1. **Tại sao `COPY . .` trước `npm ci` gây cache miss khi đổi source?** Vì state đầu vào của bước install thay đổi.
2. **Tại sao `COPY package.json package-lock.json` trước source lại tốt?** Nó tạo ranh giới cache riêng cho dependencies.
3. **Khi chỉ đổi source, `RUN npm ci` ở Dockerfile.good nên thế nào?** Cache hit nếu builder/cache/base/flags không đổi.
4. **Khi đổi lockfile, `RUN npm ci` có nên cached không?** Không; phải cài dependency tree mới.
5. **Cache mount giúp gì khi install layer bị miss?** Tái sử dụng package download cache còn lưu.
6. **Cache mount có chứa kết quả `node_modules` trong final image không?** Không tự động; bước `npm ci` tạo modules trong layer của build stage.
7. **`--cache-to type=registry` có tự export `/root/.npm` mount không?** Không.
8. **`npm ci` khác `npm install` ở CI thế nào?** Nó cài theo lockfile và fail khi manifest/lock không đồng bộ.
9. **Vì sao không copy host `node_modules`?** Khác OS/architecture, rác không kiểm soát và làm context/cache nhiễu.
10. **Nếu sửa file ở `build-logs/`, khi nào cache bị ảnh hưởng?** Khi tệp không được ignore và bị copy/bind vào build graph.
11. **Có thể dùng `touch` để chắc chắn cache miss cho COPY không?** Không; mtime không tham gia checksum.
12. **Log `RUN npm ci` có từ khóa CACHED nói gì?** Lệnh không được chạy, BuildKit tái sử dụng result.
13. **RUN npm ci thật sự chạy nhưng tải ít package có thể nhờ gì?** Cache mount/npm tarballs còn dữ liệu.
14. **Source test mới có chạy nếu chỉ build runtime target của Dockerfile.good?** Không; unit-test stage cần build tường minh.
15. **Vì sao unit test cần rerun khi source đổi?** Để kiểm tra hành vi mới; cache hit test cũ không đủ.
16. **Dockerfile.good runtime có copy thư mục `test/` không?** Không.
17. **Sau source change, bad và good có thể đều chạy app đúng không?** Có; tối ưu cache không quyết định logic ứng dụng.
18. **Làm sao đo thời gian không bịa số?** Ghi log và `SECONDS`/`time` từ máy thực tế.
19. **Một run build nhanh hơn có tự chứng minh layer hit không?** Không; phải đọc BuildKit log.
20. **Vì sao cần cùng builder trong các phép so sánh?** Cache storage phụ thuộc builder; đổi builder làm sai đối chứng.
21. **Chuyển Docker context có ảnh hưởng cache không?** Có thể, vì daemon/builder thực tế khác.
22. **Vì sao `docker image ls` không đủ quan sát BuildKit cache?** Image store khác builder cache store.
23. **`docker buildx du` dùng để làm gì?** Quan sát dung lượng cache của builder.
24. **`--no-cache` có xóa npm cache mount không?** Không nhất thiết.
25. **`--no-cache-filter deps` giúp gì?** Cố ý invalidate stage deps theo phạm vi được hỗ trợ.
26. **`--pull` có nghĩa image đã được scan không?** Không; nó liên quan cập nhật base image.
27. **Thay base digest có thể làm install layer miss không?** Có.
28. **RUN apk/apt/npm đã cached có tự cập nhật CVEs mới không?** Không; phải scan/nâng versions có chủ đích.
29. **Nếu `ARG GIT_COMMIT` đổi trước install, tác động gì?** Có thể invalidate RUN install dù manifests không đổi.
30. **Vì sao không bỏ lockfile để “cải thiện cache”?** Vì làm mất kiểm soát resolution/tính tái hiện.
31. **`.dockerignore` có phải cách che secrets khỏi mọi build metadata không?** Không; vẫn cần secret manager và review context.
32. **Vì sao không dùng ARG cho NPM_TOKEN?** Có nguy cơ lộ trong metadata, logs, layers/provenance.
33. **BuildKit secret mount có tự invalidate khi credential thay không?** Không theo nội dung secret.
34. **Vì sao không cho PR untrusted ghi protected registry cache?** Cache poisoning/trust-boundary risk.
35. **`mode=max` external cache hữu ích cho gì?** Intermediate multi-stage cache records.
36. **Tại sao runner mới chậm dù Dockerfile được tối ưu?** Không có local builder cache; cần import external cache.
37. **Tại sao registry layer cache import có nhưng npm download cache rỗng?** Cache mount contents không đi cùng external exporter.
38. **Node native modules có cần quan tâm platform không?** Có; installed binaries có thể phụ thuộc architecture/libc.
39. **Có nên chạy `docker system prune --volumes` để kết thúc lab không?** Không trên shared host; có thể gây mất dữ liệu.
40. **Tối ưu cache có cho phép bỏ container smoke test không?** Không; caching và functional correctness là hai mục tiêu riêng.
41. **Image dùng cache đã qua CVE scan lần trước có đủ cho release hiện tại không?** Không; scan phải phù hợp digest/policy/advisory hiện tại.
42. **Khi dependency đã thay, “npm ci cache miss” là lỗi hay đúng?** Đúng, đó là invalidation cần thiết.
43. **Vì sao CI nên pin base image digest?** Kiểm soát thay đổi build input và supply-chain provenance.
44. **Kết luận quan trọng nhất của bài là gì?** Source change giữ dependency layer cache; dependency change buộc cập nhật dependencies; cache mount chỉ tăng tốc phần tải.
45. **Bạn chứng minh kết luận đó bằng gì?** Log BuildKit, thay đổi file có kiểm soát, unit tests, smoke tests và bảng đo thực.

## 25. Tài liệu tham khảo chính thức

- [Docker Docs – Docker build cache](https://docs.docker.com/build/cache/): mô hình build caching và layer dependencies.
- [Docker Docs – Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cache keys, COPY/ADD/RUN behavior, mtime, ARG và secrets.
- [Docker Docs – Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): order layers, .dockerignore, bind/cache mounts và external cache.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `RUN --mount=type=cache`, `--mount=type=secret`, arguments và stages.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách deps/tests/runtime và copy stage artifacts.
- [Docker Docs – .dockerignore and build context](https://docs.docker.com/build/concepts/context/#dockerignore-files): giảm context và kiểm soát sources.
- [Docker Docs – Cache storage backends](https://docs.docker.com/build/cache/backends/): inline, registry, local và GHA cache availability.
- [Docker Docs – Registry cache](https://docs.docker.com/build/cache/backends/registry/): `mode=max` và OCI registry cache exporter.
- [Docker Docs – GitHub Actions cache management](https://docs.docker.com/build/ci/github-actions/cache/): scope, permissions, backend và cache-mount caveats.
- [Docker Docs – GitHub Actions with Docker Build](https://docs.docker.com/build/ci/github-actions/): build-push-action và workflow examples.
- [Docker Docs – Docker Build secrets](https://docs.docker.com/build/building/secrets/): bảo vệ credentials trong build stage.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): target architecture, QEMU/native builders.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance và registry/exporter.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): quét vulnerabilities theo OCI images và chính sách.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--progress`, `--target`, `--load`, cache flags.
- [Docker Docs – docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): đọc kích thước builder cache.
- [Docker Docs – docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/): phạm vi xóa cache và cảnh báo.
- [npm CLI – npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci): lockfile-based clean install và CI behavior.
- [npm CLI – npm install](https://docs.npmjs.com/cli/v11/commands/npm-install): package/lockfile changes.
- [npm CLI – npm pkg](https://docs.npmjs.com/cli/v11/commands/npm-pkg): chỉnh sửa package manifest có kiểm soát.

**Mô hình ghi nhớ:** **Docker build cache tối ưu đúng là tách đầu vào theo mức độ thay đổi.** Với Node.js: **COPY package manifests → RUN npm ci (có cache mount) → COPY src/test → RUN tests → xuất runtime image**. Khi chỉ sửa source, `RUN npm ci` nên **CACHED**; khi lockfile đổi, `RUN npm ci` **phải chạy lại**, còn cache mount có thể giảm tải lại packages. `.dockerignore` giúp những file ngoài ý muốn không làm context đổi; CI cần external cache nhưng không tự export cache-mount bytes. Mỗi phép thử phải ghi lại logs/timing **thật**, và image cuối cùng vẫn phải kiểm thử, quét và công bố theo **OCI digest** trước khi dùng trong môi trường quan trọng.
