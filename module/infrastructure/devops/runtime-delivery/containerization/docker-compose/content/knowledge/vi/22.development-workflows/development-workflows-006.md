# Quy trình phát triển

## Tránh xung đột giữa thư mục phụ thuộc trên host với môi trường container

Một lợi ích lớn của Docker Compose trong lúc phát triển là **bind mount mã nguồn từ máy host vào container**: bạn sửa file bằng editor quen thuộc, rồi ứng dụng trong container nhận được thay đổi mà không cần build image cho mỗi dòng code. Tuy nhiên, nếu mount toàn bộ thư mục project vào đúng nơi chứa thư viện đã cài trong image, bạn có thể vô tình **che khuất thư mục phụ thuộc của container** và thay bằng dữ liệu trên host.

Ví dụ với Node.js:

~~~yaml
services:
  web:
    build: .
    volumes:
      - .:/workspace
~~~

Nếu Dockerfile đã chạy **npm ci** và tạo **/workspace/node_modules**, dòng **.:/workspace** sẽ đưa nội dung thư mục project trên host phủ lên **/workspace** trong container. Hệ quả:

- Host **không có node_modules**: ứng dụng có thể báo **Cannot find module 'express'**, dù Docker build vừa cài Express thành công.
- Host có **node_modules từ Windows/macOS**: container Linux có thể nhìn thấy thư viện host với binary, symlink, quyền hoặc cấu trúc khác môi trường nó cần.
- Host có **node_modules từ một phiên bản Node/lockfile khác**: các dependency được nạp không nhất thiết khớp với image đã build; lỗi có thể xuất hiện sau một lần nâng package.
- Dữ liệu phụ thuộc vô tình được ghi từ container ngược ra host: editor, Git và các công cụ local có thể thấy những file không mong muốn.

**Giải pháp trọng tâm:** Tách **mã nguồn cần đồng bộ** khỏi **thư mục phụ thuộc phải được quản lý theo môi trường container**. Một pattern thường dùng trong Compose dev là bind mount source code vào **/workspace**, đồng thời gắn **named volume riêng vào /workspace/node_modules**. Chạy **npm ci** bên trong container để cài dependency theo **package-lock.json** vào đúng volume đó.

Bài thuộc chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững, phục vụ môi trường phát triển/kiểm thử tích hợp có thể tái tạo. Ở đây, ta học cách tổ chức **source bind mount**, **dependency directory**, **image build** và **volume lifecycle** sao cho trải nghiệm chỉnh code nhanh mà vẫn tránh lệch môi trường.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao bind mount **.:/workspace** có thể che khuất thư viện được **RUN npm ci** cài vào image.
2. Phân biệt mã nguồn, lockfile, **node_modules trên host**, **node_modules trong image**, và **node_modules trong named volume**.
3. Chỉ ra rủi ro trộn binary giữa Windows/macOS/Linux, x86_64/ARM64 và glibc/musl.
4. Sử dụng đồng thời **bind mount mã nguồn** và **nested named volume** cho dependency trong Docker Compose.
5. Hiểu vai trò **volume.nocopy: true**, cơ chế copy-up của volume và vì sao vẫn phải quản lý phiên bản dependency rõ ràng.
6. Khởi tạo **package-lock.json** bằng công cụ trong container, dùng **npm ci** để cài dependency nhất quán theo lockfile.
7. Chạy lab **Node.js/Express + Redis** với hai file **compose.yaml** và **compose.dev.yaml**, kiểm chứng trạng thái khỏe và thay đổi source.
8. Tái hiện lỗi **MODULE_NOT_FOUND** bằng service tùy chọn thiếu volume node_modules, rồi so sánh với service dev đúng.
9. Phân biệt **rebuild image**, **recreate container**, **restart process** và **refresh dependency volume**.
10. Áp dụng nguyên tắc tương tự cho Python **.venv**, PHP **vendor**, Rust **target** và các thư mục cache/build khác, đồng thời cleanup không mất dữ liệu.

### 2. Cơ chế gốc: mount che khuất đường dẫn có sẵn trong image

Giả sử Dockerfile:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci

COPY server.js ./
CMD ["node", "server.js"]
~~~

Trong image sau build, thư mục **/workspace** chứa:

~~~text
/workspace/
├── package.json
├── package-lock.json
├── server.js
└── node_modules/
    └── express/
~~~

Nếu chạy container **không có bind mount**, Node có thể dùng **/workspace/node_modules** do image cung cấp.

Nhưng khi Compose khai báo:

~~~yaml
services:
  web:
    build: .
    volumes:
      - type: bind
        source: .
        target: /workspace
~~~

thì **/workspace được hiển thị bằng nội dung thư mục trên host**. Nếu host chỉ có:

~~~text
project/
├── package.json
├── package-lock.json
└── server.js
~~~

container sẽ nhìn thấy đúng các file đó ở **/workspace**, nhưng **node_modules có sẵn trong image không còn nhìn thấy qua đường dẫn đã bị mount phủ**.

**Điểm dễ nhầm:** Docker **không xóa thư viện trong image** khi bind mount. Các layer image vẫn tồn tại. Chỉ là đường dẫn trong **filesystem view của container đang chạy** bị mount mới che khuất. Khi chạy container khác từ cùng image **không có bind mount**, thư viện vẫn có thể được tìm thấy.

~~~mermaid
flowchart TB
    Image["Image sau Docker build<br/>/workspace/server.js<br/>/workspace/node_modules"] --> Mount["Container runtime"]
    Host["Thư mục host ./<br/>server.js, package.json<br/>không có node_modules"] --> Bind["Bind . → /workspace"]
    Bind --> Mount
    Mount --> Hidden["/workspace trong container<br/>phản ánh nội dung host"]
    Hidden --> Error["require('express') có thể thất bại"]
~~~

**Không thể khắc phục bằng cách chỉ thêm COPY . . hoặc RUN npm ci vào Dockerfile** nếu bind mount vẫn che chính vị trí chứa dependency. Cần xem cả **build-time filesystem** và **runtime mounts**.

### 3. Ba nơi có thể chứa thư viện

| Nơi lưu | Được tạo bằng gì? | Ai kiểm soát? | Rủi ro |
|---|---|---|---|
| **Host ./node_modules** | npm/yarn/pnpm chạy trên host | Toolchain và hệ điều hành host | Không nhất thiết tương thích với Linux container; có thể bị bind mount vào |
| **Image /workspace/node_modules** | **RUN npm ci** lúc docker build | Dockerfile, image và lockfile | Có thể bị **bind mount /workspace** che ở runtime |
| **Named volume node_deps ở /workspace/node_modules** | **npm ci** chạy trong container hoặc copy-up lần đầu | Runtime container và volume lifecycle | Có thể giữ dependency cũ qua rebuild nếu không cập nhật có chủ đích |

Một pattern phát triển ổn định phải trả lời được:

1. **Source code lấy từ đâu?** Trong dev, thường lấy từ host để editor sửa nhanh.
2. **Dependency lấy từ đâu?** Cần được cài bởi runtime/toolchain bên trong container, theo lockfile được quản lý.
3. **Dependency có bị che phủ không?** Có nested mount riêng hay install directory nằm ngoài bind mount?
4. **Khi đổi dependency hoặc image, ai cập nhật volume?** Không thể kỳ vọng rebuild image luôn làm mới named volume đã tồn tại.

### 4. Vì sao dependency giữa host và container không luôn hoán đổi được?

Không phải mọi package đều chứa binary gắn với hệ điều hành; **Express chủ yếu là JavaScript** nên có thể hoạt động trên nhiều nền tảng. Nhưng các dự án thực tế có thể dùng dependency chứa **native addon, executable hoặc prebuilt binary**.

Các nguồn khác biệt:

| Trục khác biệt | Ví dụ | Triệu chứng tiềm ẩn |
|---|---|---|
| **Hệ điều hành** | Windows host và Linux container | Binary có đuôi/định dạng hoặc quyền thực thi không tương thích |
| **CPU architecture** | ARM64 laptop, amd64 container | Native module “wrong architecture”, không tải được binary |
| **C runtime / distro** | Debian/Ubuntu glibc và Alpine musl | Prebuilt binary cần thư viện hệ thống khác |
| **Phiên bản runtime** | Node 18 ở host, Node 22 trong container | Native ABI hoặc API không phù hợp |
| **Cách bố trí dependency** | npm, pnpm symlink layout, Yarn Plug'n'Play | Đường dẫn hoặc symlink khác kỳ vọng |
| **Permission và file sharing** | Linux UID/GID, Docker Desktop/WSL | EACCES, file watch không hoạt động |
| **Trạng thái lockfile** | Host cài từ lock cũ, container đang build từ lock mới | Module missing/version drift |

Vì vậy, **không dùng “node_modules trên máy tôi chạy được” làm bằng chứng rằng mount nó vào container sẽ đúng**. Với native module như một số phiên bản của **sharp**, **sqlite3** hoặc các package có platform-specific binaries, sự khác biệt có thể chỉ xuất hiện ở runtime, khiến lỗi rất khó tái tạo giữa các thành viên nhóm.

### 5. Pattern giải pháp: source bind mount và dependency volume riêng

Cấu hình dev phổ biến:

~~~yaml
services:
  web:
    build: .
    working_dir: /workspace
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node_deps
        target: /workspace/node_modules
        volume:
          nocopy: true

volumes:
  node_deps:
~~~

Hình dung filesystem:

~~~mermaid
flowchart LR
    Host["Host project ./<br/>package.json, server.js"] -->|"bind mount"| Code["Container<br/>/workspace"]
    Volume["Named volume node_deps<br/>cài bằng npm ci trong container"] -->|"nested mount"| Deps["/workspace/node_modules"]
    Code --> Node["Node process"]
    Deps --> Node
    Node --> Result["Source mới + dependencies theo container"]
~~~

Hai mount có **đường đích lồng nhau**:

- **.:/workspace** cho phép code và lockfile trên host xuất hiện ngay trong container.
- **node_deps:/workspace/node_modules** khiến đường dẫn dependency bên trong container được cung cấp bởi **named volume**, không phụ thuộc nội dung **./node_modules** của host.

Ngay cả khi host có **./node_modules**, nested mount tại **/workspace/node_modules** giúp container nhìn vào **volume riêng** ở điểm đó, thay vì trực tiếp tiêu thụ thư viện host.

**volume.nocopy: true** yêu cầu không tự copy dữ liệu đã có tại mount target trong image vào một volume mới, theo khả năng hỗ trợ của Docker Compose/Engine. Nó giúp lab không dựa vào dữ liệu copy-up ngầm; ta sẽ **chạy npm ci trong container** để cài thư viện vào volume. Nếu bỏ **nocopy**, Docker volume rỗng thường được **copy nội dung có sẵn ở target trong image** khi tạo volume lần đầu. Cơ chế copy-up có thể hữu ích, nhưng **không bảo đảm volume cũ tự đồng bộ mỗi lần image rebuild**.

**Ghi nhớ:** Một named volume đang tồn tại có vòng đời riêng. Rebuild image không xóa hoặc làm sạch volume đó; muốn dependency mới theo lockfile, phải thực hiện bước cập nhật có chủ đích.

### 6. Vì sao dùng npm ci thay npm install trong workflow có lockfile?

**npm ci** dành cho trường hợp đã có **package-lock.json** hợp lệ:

- Cài dependency theo lockfile và thường **không tự sửa package.json/package-lock.json**.
- Báo lỗi nếu trạng thái dependency khai báo không khớp lockfile, thay vì âm thầm tạo ra một đồ thị khác.
- Xóa nội dung **node_modules** ở vị trí cài đặt và thiết lập lại theo lockfile, giúp tránh nhiều trường hợp dependency stale.

Trong lab, chạy **npm ci** bên trong container là cách thực tế để chuẩn hóa dependency cho Linux/Node của image. Tuy nhiên, chạy **npm ci ở mọi lần start** tăng thời gian khởi động và có thể cần network/cache; với project lớn có thể dùng script tối ưu hoặc image/volume cache, miễn có quy trình đối chiếu lockfile và xử lý lỗi rõ ràng.

**Không dùng một giải pháp chỉ kiểm tra “node_modules đã tồn tại” rồi bỏ qua cài đặt mãi mãi.** Sự tồn tại của thư mục không chứng minh dependency đúng phiên bản. Nếu đổi lockfile mà không cài lại, ứng dụng có thể chạy sai hoặc gặp lỗi khó hiểu.

### 7. Lab: chạy image sạch, tái hiện lỗi bind mount, rồi sửa bằng volume

Bài lab xây dựng một stack **Node.js/Express + Redis**. Mục tiêu không phải học Express, mà là quan sát ba môi trường:

- **Base image:** Dockerfile cài dependency vào image; không bind mount source. Container chạy đúng bằng thư viện trong image.
- **Broken dev:** Bind mount toàn bộ project vào **/workspace** nhưng không có nested volume. Khi host không có **node_modules**, Express bị che khuất, tiến trình không start được.
- **Correct dev:** Bind mount source nhưng đặt **/workspace/node_modules** trên named volume riêng và chạy **npm ci** trong container. Dependency đúng môi trường, source vẫn chỉnh được ngay trên host.

Ta dùng **compose.yaml** làm base và **compose.dev.yaml** làm override **được chọn tường minh bằng -f**. Tệp tên **compose.dev.yaml không tự được nạp** khi gọi Compose không có -f; điều này tránh cấu hình dev vô tình áp dụng cho môi trường khác.

#### 7.1. Chuẩn bị project

Cần Docker Engine đang chạy, Docker Compose plugin v2, terminal, trình soạn thảo và Internet lần đầu để pull Node/Redis image cũng như tải gói npm. Cổng host **8089/TCP** cần chưa bị ứng dụng khác chiếm.

Tạo thư mục **mới, sạch, chưa có node_modules**:

~~~text
dev-deps-boundary-lab/
├── compose.yaml
├── compose.dev.yaml
├── Dockerfile
├── .dockerignore
├── .gitignore
├── package.json
├── package-lock.json       # tạo ở bước bootstrap
└── server.js
~~~

**Không copy node_modules từ một dự án hiện có vào thư mục lab.** Bước tái hiện lỗi dựa vào việc host chưa có dependency directory. Đừng xóa node_modules của một dự án đang làm việc chỉ để làm lab.

Chạy mọi lệnh **docker compose** bên dưới từ **dev-deps-boundary-lab**.

#### 7.2. Khai báo dependency qua package.json

Tạo **package.json**:

~~~json
{
  "name": "dev-deps-boundary-lab",
  "version": "1.0.0",
  "private": true,
  "type": "commonjs",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "express": "4.21.2"
  }
}
~~~

**Express 4.21.2** được cố định trong package.json cho bài lab. Bản lockfile sẽ cố định thêm cây phụ thuộc bắc cầu và metadata để **npm ci** tái tạo chính xác hơn. Không tự viết package-lock.json bằng tay; bước tiếp theo tạo file đó bằng npm chạy **trong image Node**.

#### 7.3. Viết server.js

Tạo **server.js**:

~~~javascript
const express = require("express");
const net = require("node:net");

const app = express();
const CACHE_HOST = process.env.CACHE_HOST || "cache";
const CACHE_PORT = Number(process.env.CACHE_PORT || 6379);

function pingRedis() {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    let finished = false;

    function finish(ok) {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(ok);
    }

    socket.setTimeout(1500);
    socket.once("timeout", () => finish(false));
    socket.once("error", () => finish(false));
    socket.once("data", (chunk) => {
      finish(chunk.toString("utf8").startsWith("+PONG"));
    });

    socket.connect(CACHE_PORT, CACHE_HOST, () => {
      socket.write("*1\r\n$4\r\nPING\r\n");
    });
  });
}

app.get("/health", async (req, res) => {
  const ok = await pingRedis();
  res.status(ok ? 200 : 503).json({ status: ok ? "ok" : "not_ready" });
});

app.get("/", async (req, res) => {
  const ok = await pingRedis();
  res.status(ok ? 200 : 503).json({
    message: "Express runs in Docker Compose",
    app_mode: process.env.APP_MODE || "unset",
    runtime_platform: process.platform,
    runtime_arch: process.arch,
    express_path: require.resolve("express"),
    redis_ok: ok
  });
});

app.listen(3000, "0.0.0.0", () => {
  console.log("Web listening on 0.0.0.0:3000");
});
~~~

Lưu ý:

- **require("express")** diễn ra ngay khi tiến trình bắt đầu. Nếu **node_modules** không nhìn thấy ở runtime, Node báo lỗi trước khi server mở cổng.
- API bind **0.0.0.0:3000** bên trong container để host có thể truy cập qua published port.
- **/health** chỉ trả HTTP 200 khi Redis PING thành công; Compose dùng endpoint này để quan sát readiness.
- **/** trả trường **express_path** để thấy Node đang resolve thư viện ở đâu. Chỉ dùng thông tin đường dẫn này trong lab; không đưa đường dẫn nội bộ, biến môi trường hoặc secrets thực tế lên endpoint công khai.

Đoạn Redis PING sử dụng **RESP** và Node standard library để tránh thêm một dependency chỉ để minh họa. Nó không phải client Redis production. Trong ứng dụng thật, cần authentication/TLS khi phù hợp, timeout, retry, xử lý reconnect và chính sách bảo mật.

#### 7.4. Dockerfile cài phụ thuộc vào image

Tạo **Dockerfile**:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY server.js ./

EXPOSE 3000
CMD ["node", "server.js"]
~~~

**Tại sao copy package.json và package-lock.json trước server.js?** Docker có thể tái sử dụng layer cài dependency khi chỉ sửa source. Khi lockfile thay đổi, layer npm ci sẽ được build lại theo dữ liệu mới.

Tạo **.dockerignore**:

~~~text
node_modules/
.git/
.env
coverage/
dist/
.npm/
*.log
~~~

**.dockerignore ảnh hưởng build context**, không ảnh hưởng nội dung bind mount runtime. Nếu host có node_modules và bạn quên .dockerignore, Docker build có thể tải một lượng file không cần thiết vào build context hoặc thậm chí **COPY . .** chép dependency host vào image ở Dockerfile khác. Tránh hai vấn đề đó bằng cách loại host dependency directory khỏi build context.

Tạo **.gitignore**:

~~~text
node_modules/
.env
dist/
coverage/
*.log
~~~

**.gitignore không thay thế .dockerignore.** Nó chỉ giúp Git tránh theo dõi các file phù hợp; nó không ngăn Docker bind mount thư mục trên host. File **package-lock.json** cần được giữ và commit theo quy trình của dự án ứng dụng, không đưa vào .gitignore.

#### 7.5. compose.yaml: base dùng image dependency, không bind mount

Tạo **compose.yaml**:

~~~yaml
name: dev-deps-boundary-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  web:
    image: dev-deps-boundary-lab:web
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      APP_MODE: "image"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:8089:3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  lockfile:
    image: node:22-alpine
    profiles:
      - tools
    working_dir: /workspace
    volumes:
      - type: bind
        source: .
        target: /workspace
    command:
      - npm
      - install
      - --package-lock-only
      - --ignore-scripts
      - --no-audit
      - --no-fund

volumes:
  redis_data:
~~~

**Service lockfile** là một công cụ one-shot thuộc profile tools: nó dùng Node/npm trong container để tạo/cập nhật **package-lock.json** trên host. Nó không có dependency khác và không cần build web image. **Không nên chạy docker compose --profile tools up -d** để tạo lockfile, vì khi đó cũng có thể khởi động web trước khi package-lock.json tồn tại. Hãy **chạy đích danh lockfile** theo bước tiếp theo.

**Vì sao base không có bind mount?** Khi chạy bằng image, thư viện cài ở **/workspace/node_modules trong image** được nhìn thấy đúng như Dockerfile đã tạo. Đây là phương án phù hợp để kiểm thử image giống release hơn và giảm phụ thuộc vào filesystem host.

**Cache có named volume nhưng không publish cổng 6379 ra host.** Web cùng network vẫn kết nối được qua hostname **cache**, và healthcheck giúp Compose chờ Redis sẵn sàng khi khởi tạo web. Redis lab không bật password; đừng sử dụng cấu hình này trên network không tin cậy.

#### 7.6. compose.dev.yaml: source bind + dependency volume

Tạo **compose.dev.yaml**:

~~~yaml
services:
  web:
    environment:
      APP_MODE: "dev-bind"
    command:
      - sh
      - -c
      - "npm ci --no-audit --no-fund && node --watch server.js"
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node_deps
        target: /workspace/node_modules
        volume:
          nocopy: true

  broken:
    profiles:
      - repro
    image: dev-deps-boundary-lab:web
    working_dir: /workspace
    command: ["node", "server.js"]
    volumes:
      - type: bind
        source: .
        target: /workspace

volumes:
  node_deps:
~~~

**Cấu hình của web sau merge:**

- Giữ **build**, **image**, **ports**, **healthcheck**, **depends_on** từ base.
- Ghi đè **APP_MODE** từ **image** sang **dev-bind**; vẫn giữ **CACHE_HOST/CACHE_PORT**.
- Bổ sung bind mount source và nested named volume dependency.
- Ghi đè command để **npm ci vào volume ở mỗi lần start**, rồi chạy **node --watch server.js**.

**Service broken** chỉ phục vụ tái hiện lỗi. Nó dùng **cùng image đã build cho web** nhưng chỉ mount **.:/workspace**, cố tình **không có mount /workspace/node_modules**. Service này có profile **repro**, nên không xuất hiện khi chạy project dev thông thường.

**Quan trọng:** Với Compose dev, named volume **node_deps** sẽ có tên Docker thực tế theo project, thường dạng **dev-deps-boundary-lab_node_deps**. Không hardcode tên volume giữa nhiều dự án, và không mount dependency volume của project khác vào lab. **nocopy: true** yêu cầu volume rỗng không tự nhận thư viện trong image; bước **npm ci** của web sẽ chịu trách nhiệm cài đặt.

### 8. Tạo lockfile bằng Node trong container

Tại thư mục lab mới, sau khi viết **package.json**, **compose.yaml**, **compose.dev.yaml**, **Dockerfile**, **server.js**, chạy:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml run --rm --no-deps lockfile
~~~

Lệnh thứ hai **nhắm đích danh lockfile**, nên dù nó mang profile tools, Compose vẫn có thể chạy job này khi chưa bật profile. Cờ **--no-deps** giữ job độc lập, tránh khởi động service không cần thiết; **--rm** dọn one-off container sau khi command kết thúc. Nó chỉ chạy **npm install --package-lock-only** để tạo lockfile và không thực hiện install dependency vào host node_modules.

Sau lệnh thành công, trong thư mục project phải có:

~~~text
package.json
package-lock.json
server.js
Dockerfile
compose.yaml
compose.dev.yaml
~~~

**Nếu có file node_modules trên host dù chỉ chạy --package-lock-only**, hãy kiểm tra lệnh thực sự đã dùng và trạng thái project. Trong tình huống thông thường của lab, không cần cài node_modules trên host.

**Vấn đề ownership trên Linux:** Container npm chạy theo user mặc định của image và bind mount source là writable để tạo lockfile. Nếu file xuất hiện với owner UID khác người dùng host, hãy sửa quyền đúng phạm vi file lab theo chính sách máy; không dùng **chmod -R 777** trên cả repository. Với Docker Desktop/WSL, hành vi UID/GID có thể khác.

**Không đưa package-lock.json ra khỏi Git vì nghĩ nó “chỉ là file tự sinh”.** Lockfile là hợp đồng phiên bản dependency; với ứng dụng Node dùng npm, nó giúp build và CI ổn định hơn. Khi đổi dependency, cập nhật lockfile có kiểm soát.

### 9. Thí nghiệm A: base image hoạt động khi không có bind mount

Kiểm tra cấu hình chỉ dùng base:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d --build
docker compose -f compose.yaml ps
~~~

Chờ cache và web khỏe; nếu khởi động chưa xong, xem log:

~~~bash
docker compose -f compose.yaml logs --tail=60 cache web
~~~

Kiểm tra từ host:

~~~bash
curl -i http://127.0.0.1:8089/
curl -i http://127.0.0.1:8089/health
~~~

Ví dụ JSON của GET /:

~~~json
{
  "message": "Express runs in Docker Compose",
  "app_mode": "image",
  "runtime_platform": "linux",
  "runtime_arch": "x64",
  "express_path": "/workspace/node_modules/express/index.js",
  "redis_ok": true
}
~~~

Giá trị **runtime_arch** có thể là **arm64** tùy nền tảng. Trường express_path cho thấy thư viện được resolve từ thư mục **node_modules trong container image**, không phải bằng chứng rằng host đã cài Express.

Kiểm tra trực tiếp:

~~~bash
docker compose -f compose.yaml exec web node -p "require.resolve('express')"
docker compose -f compose.yaml exec web npm ls --depth=0
~~~

**Kỳ vọng:** Express được tìm thấy, npm liệt kê dependency hợp lệ.

Đến đây, Dockerfile và image đã được chứng minh đủ dependency để chạy. Nếu sang bước tiếp theo ứng dụng báo thiếu Express, nguyên nhân không nhất thiết là build thất bại: **runtime mount có thể đang che đường dẫn đã cài trong image**.

Dừng container base nhưng giữ volume Redis:

~~~bash
docker compose -f compose.yaml down
~~~

Đây là lệnh an toàn cho dữ liệu volume theo hành vi mặc định; **không thêm -v** nếu cần giữ dữ liệu.

### 10. Thí nghiệm B: tái hiện lỗi bind mount che node_modules

Xác nhận thư mục **host project vẫn không chứa node_modules**. Nếu bạn đã từng chạy **npm install trên host**, demo này có thể không cho đúng lỗi dự kiến. **Không xóa một thư mục dependency có dữ liệu đang dùng**; hãy thử trong một thư mục lab mới hoặc kiểm tra lý do host đã có thư mục đó.

Lệnh sau dùng cùng image đã build ở thí nghiệm A nhưng bật service **broken**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile repro run --rm --no-deps broken
~~~

Giải thích:

- **-f compose.yaml -f compose.dev.yaml** ghép file base và file dev.
- **--profile repro** cho phép service broken được chọn (dù với một số lệnh targeting cũng tự được chọn).
- **run --rm** tạo container one-off, chạy command của broken rồi dọn container khi nó thoát.
- **--no-deps** không khởi động Redis/web trong bài thử lỗi import.
- **broken** bind **.:/workspace** và không có **node_deps:/workspace/node_modules**.

Khi host không chứa node_modules, kết quả **dự kiến thất bại** với thông báo tương tự:

~~~text
Error: Cannot find module 'express'
Require stack:
- /workspace/server.js
code: 'MODULE_NOT_FOUND'
~~~

Đây **không phải một bước lab bị hỏng ngoài ý muốn**; mục tiêu của nó chính là chứng minh Dockerfile đã install Express nhưng **bind source directory che khuất thư viện tại runtime**.

Nếu host có sẵn **node_modules**, broken có thể chạy được đối với Express thuần JS hoặc lỗi theo cách khác khi gặp native dependencies. Trường hợp đó **không phủ định cơ chế mount**. Nó có nghĩa container đang nhìn thấy dữ liệu dependency từ host, chính điều ta muốn tránh trong thiết kế dev bền vững.

### 11. Thí nghiệm C: chạy dev đúng với nested dependency volume

Chọn **tường minh cả hai file**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Trong cấu hình hiệu lực của web, kiểm tra có hai mount:

~~~yaml
volumes:
  - type: bind
    source: /duong/dan/host/project
    target: /workspace
  - type: volume
    source: node_deps
    target: /workspace/node_modules
    volume:
      nocopy: true
~~~

Đây là **trích đoạn minh họa**. Compose có thể chuẩn hóa đường dẫn tuyệt đối, volume name và thứ tự trường; đường dẫn host thực tế của bạn sẽ khác.

Khởi động:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=60 web
~~~

**Trình tự dự kiến:**

1. Build image cài Express theo package-lock.json.
2. Tạo container web với bind **/workspace** và volume **/workspace/node_modules**.
3. Khi container bắt đầu, command **npm ci --no-audit --no-fund** cài dependency **vào named volume node_deps**.
4. **node --watch server.js** khởi động API theo source trên host.
5. Redis healthy, web trả HTTP 200 ở **/health**.

Lưu ý: **npm ci** có thể tải package lần đầu, do đó web chưa ready ngay khi container vừa được tạo. Healthcheck cần chịu được khoảng khởi động thông thường. Nếu môi trường mạng chậm, tăng timeout/retries/start_period có căn cứ hoặc tối ưu cache npm; không sửa healthcheck thành luôn trả 0 để che lỗi.

Kiểm tra HTTP:

~~~bash
curl -i http://127.0.0.1:8089/
curl -i http://127.0.0.1:8089/health
~~~

JSON của GET / sẽ có **app_mode=dev-bind**, **express_path** vẫn hướng tới **/workspace/node_modules/express/index.js**, và **redis_ok=true**.

Kiểm tra từ container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec web node -p "require.resolve('express')"
docker compose -f compose.yaml -f compose.dev.yaml exec web npm ls --depth=0
docker compose -f compose.yaml -f compose.dev.yaml exec web node -e "const fs=require('node:fs'); console.log(fs.existsSync('/workspace/node_modules/express'))"
~~~

Kỳ vọng:

~~~text
/workspace/node_modules/express/index.js
dev-deps-boundary-lab@1.0.0 /workspace
└── express@4.21.2

true
~~~

Đầu ra npm có thể khác định dạng theo phiên bản, nhưng phải cho thấy dependency đã được cài đúng.

**Tại sao lệnh broken thất bại nhưng web thành công?** Cả hai cùng bind source; chỉ **web có nested volume /workspace/node_modules và bước npm ci trong container**. Dependency của web không còn phụ thuộc vào thư mục node_modules trên host.

### 12. Quan sát hai mount để kiểm chứng nguyên nhân

Đừng chỉ nhìn source YAML. Lấy ID container đang chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml ps -q web
~~~

Dùng ID thực để thay **CONTAINER_ID**:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
~~~

Trong dữ liệu mounts, tìm:

- Một entry kiểu **bind** với **Destination=/workspace**.
- Một entry kiểu **volume** với **Destination=/workspace/node_modules**.

Đừng nhầm đường dẫn **Source** của volume do Docker quản lý với **./node_modules trên host**. Named volume có nơi lưu do Docker/driver kiểm soát, và trong Docker Desktop đường dẫn thực có thể nằm trong Linux VM thay vì là đường dẫn dễ mở bằng file explorer host.

Bạn có thể kiểm tra volume qua:

~~~bash
docker volume ls
~~~

Volume của lab có thể mang tên **dev-deps-boundary-lab_node_deps** tùy project name. **Không sử dụng đường dẫn Mountpoint để tự chmod hoặc chép file dependency thủ công khi container đang chạy**; để npm và Docker quản lý dữ liệu trong volume.

### 13. Chỉnh source: khi nào hot reload hoạt động?

Với dev command:

~~~yaml
command:
  - sh
  - -c
  - "npm ci --no-audit --no-fund && node --watch server.js"
~~~

Node 22 có chế độ **--watch**: khi phát hiện thay đổi file được theo dõi, nó có thể restart tiến trình ứng dụng. Hãy sửa **server.js trên host**, chẳng hạn thay:

~~~javascript
message: "Express runs in Docker Compose",
~~~

thành:

~~~javascript
message: "Source updated from host",
~~~

rồi gọi:

~~~bash
curl http://127.0.0.1:8089/
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=40 web
~~~

Nếu file watching của Docker Desktop/WSL hoặc filesystem remote không phát hiện sự kiện đúng cách, đừng kết luận bind mount thất bại ngay. Trước tiên kiểm tra file thực tế trong container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec web grep "Source updated" /workspace/server.js
~~~

Nếu file đã đổi mà watcher chưa restart, có thể chủ động restart service trong lab:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml restart web
~~~

**Restart khác rebuild:** Khi chỉ đổi **server.js** được bind mount, image không nhất thiết cần build lại để container dev nhìn thấy source mới. Tuy nhiên restart service khiến command của bài lab chạy **npm ci** lại, làm tăng thời gian nếu project lớn. Khi muốn kiểm tra build image mới có mang source đúng không, dùng **up -d --build** theo mục tiêu riêng.

**Không để file watcher liên tục thay thế chiến lược production.** Trong CI và production, nên chạy image được build từ source đã kiểm soát, không phụ thuộc code host đang mở trong editor.

### 14. Đổi package.json hoặc package-lock.json: làm gì với volume cũ?

Đây là nguồn lỗi thứ hai sau chuyện che khuất node_modules. Một named volume tồn tại độc lập với image, nên:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
~~~

có thể build image mới nhưng **không tự xóa/thay toàn bộ nội dung volume node_deps**. Nếu command của web chỉ chạy **node server.js** và dựa vào node_modules từ lần cài trước, thư viện có thể stale.

Lab tránh điều này bằng **npm ci trước khi chạy Node**. Khi đổi dependency, workflow nên là:

1. Sửa **package.json** có chủ đích.
2. Cập nhật **package-lock.json** bằng npm tương thích (có thể dùng service lockfile).
3. Xem diff của cả package.json và lockfile, tránh tự ý thay phiên bản rộng.
4. Áp dụng lại build/runtime dev để web chạy **npm ci** vào dependency volume.
5. Kiểm tra **npm ls --depth=0**, import và một integration test thực.
6. Để CI build image sạch từ cùng lockfile, không dùng lại cache/volume của developer làm nguồn phụ thuộc.

Ví dụ cập nhật lockfile sau khi sửa package.json:

~~~bash
docker compose -f compose.yaml run --rm --no-deps lockfile
docker compose -f compose.yaml -f compose.dev.yaml up -d --build web
docker compose -f compose.yaml -f compose.dev.yaml exec web npm ls --depth=0
~~~

Nếu **package.json** và **package-lock.json** không khớp, **npm ci** sẽ báo lỗi. Đó là tín hiệu cần sửa lockfile, **không phải lý do bỏ lockfile hoặc đổi sang npm install âm thầm ở startup**.

**Khi nào cần xóa dependency volume?** Có thể cân nhắc nếu npm ci không thể khôi phục trạng thái, volume bị hỏng hoặc bạn chủ đích đổi major runtime/OS và cần reset cache. Nhưng trước hết phải xác định **đúng volume dependency**, phân biệt với **redis_data hoặc volume database khác**. Không dùng **docker compose down -v** khi mục tiêu chỉ là làm sạch node_modules; lệnh này có thể xóa **cả Redis volume** của project.

### 15. Dọn dependency volume có chủ đích, không xóa nhầm dữ liệu

Với bài lab, hai named volumes phục vụ mục đích khác nhau:

| Volume | Mount | Nội dung | Có thể tự tạo lại? |
|---|---|---|---|
| **node_deps** | **/workspace/node_modules** | Dependency cài từ package-lock | **Có**, bằng npm ci và kho npm phù hợp |
| **redis_data** | **/data** của Redis | Dữ liệu Redis/AOF được service ghi | **Không đảm bảo** nếu không có backup/restore |

Giả sử bạn thực sự muốn reset dependency volume. **Chỉ làm trên project lab**, hãy:

1. Dừng riêng web để tránh có process đang sử dụng node_deps.
2. Xem **docker volume ls**, **docker volume inspect** và mount của web để xác định **đúng tên volume**.
3. Bảo đảm không có container nào còn gắn volume đó; Docker có thể từ chối xóa volume còn được container tham chiếu dù container đã stop.
4. Chỉ sau khi xác nhận, xóa **đúng volume node_deps** bằng quy trình phù hợp; không xóa redis_data.
5. Chạy lại web để npm ci tạo dependency volume mới.

**Không có một câu lệnh docker volume rm cố định an toàn cho mọi project name.** Compose có thể dùng **-p**, COMPOSE_PROJECT_NAME hoặc volume external/name tùy chỉnh. Vì vậy hãy nhận diện volume thực tế, và không copy một lệnh xóa volume từ ví dụ mà chưa kiểm tra.

Một lệnh dọn không phá dữ liệu cho toàn lab khi kết thúc:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Lệnh này xóa container và network của project, **mặc định giữ cả node_deps lẫn redis_data**. Nếu bạn cần backup Redis hoặc dữ liệu khác, xử lý bằng quy trình backup/restore riêng; **volume persistence không phải bản sao lưu**.

### 16. Vai trò của Dockerfile cache, .dockerignore và bind mounts

Ba cơ chế xử lý vấn đề ở các thời điểm khác nhau:

| Cơ chế | Thời điểm tác động | Tác dụng | Không giải quyết được gì |
|---|---|---|---|
| **Dockerfile COPY package + RUN npm ci** | **Build time** | Cài dependency trong image và tận dụng cache layer | Nếu runtime bind che /workspace, image deps vẫn bị ẩn |
| **.dockerignore** | **Build context** | Không gửi host node_modules và file rác vào Docker build | Không ngăn host directory xuất hiện qua bind mount |
| **Bind mount .:/workspace** | **Container runtime** | Cập nhật source nhanh từ host | Có thể che nội dung image tại target |
| **Named volume /workspace/node_modules** | **Container runtime** | Tách dependency khỏi host source | Có thể giữ dependency cũ nếu không cài lại |
| **npm ci trong container** | **Runtime/install step** | Cài đúng dependency theo lockfile vào filesystem container/volume | Không thay thế kiểm soát phiên bản image hoặc backup dữ liệu |
| **Lockfile** | **Dependency resolution** | Ghi nhận phiên bản cây dependency | Không tự giải quyết binary host không tương thích nếu bạn dùng lại host modules |

Một lỗi dễ bỏ sót: Dockerfile có **COPY . .** ở cuối và .dockerignore không có node_modules. Nếu host đã cài node_modules, bước COPY có thể mang dependency host vào image, làm hỏng môi trường build. **Luôn kiểm tra build context và loại dependency directories khỏi .dockerignore**.

Một lỗi khác: **.gitignore** có node_modules/ rồi nghĩ Docker build và bind mount đều bỏ qua thư mục đó. Không đúng. Git, Docker build context và runtime bind mount là ba cơ chế độc lập.

### 17. Tách file base và dev để không mang mount vào production

Bài lab đã dùng:

~~~text
compose.yaml      # image/build, network, healthcheck, volume Redis
compose.dev.yaml  # bind source, volume dependency, file watch
~~~

Các lệnh có mục đích rõ:

~~~bash
# Chạy theo cấu hình base, không bind source:
docker compose -f compose.yaml up -d --build

# Chạy dev, ghép source bind và named volume:
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
~~~

Tệp tên **compose.dev.yaml** là tệp tùy chọn do dự án tự đặt; **không được Compose tự ghép chỉ vì nó tồn tại**. Trong CI, dùng danh sách **-f** chính xác để chỉ dùng cấu hình muốn chạy. Nếu dự án còn **compose.override.yaml**, khi không chỉ định **-f** CLI có thể tự nạp override mặc định; đừng vô tình để bind mount dev xuất hiện trong job production.

**Không đưa bind source từ workstation vào production** như một mặc định. Image cần chứa chương trình và dependency đã build, được kiểm tra và versioned; runtime production không nên cần thư mục code trên laptop người phát triển.

Nếu một môi trường khác như CI muốn chạy smoke test bằng tên service, nó có thể chạy **docker compose -f compose.yaml up -d** hoặc chọn một file CI riêng, rồi dùng **docker compose run --rm ...** với service test được khai báo phù hợp. Việc dùng Redis và named volume trong test không tự đảm bảo dữ liệu sạch; hãy cô lập project name/test data theo mỗi run.

### 18. Một số pattern thay thế

**Pattern A — Bind mount từng phần mã nguồn thay vì toàn project.**

~~~yaml
services:
  web:
    build: .
    volumes:
      - ./server.js:/workspace/server.js
~~~

Nếu không mount đè **/workspace**, thư mục **/workspace/node_modules trong image** vẫn hiển thị. Cách này đơn giản cho project nhỏ, nhưng phải liệt kê các đường dẫn source/config cần theo dõi; nếu package-lock thay đổi, image vẫn cần rebuild/install phù hợp.

**Pattern B — Cài thư viện ở đường dẫn ngoài thư mục bind.**

Với Python, dùng virtual environment tại **/opt/venv** trong image rồi bind mã nguồn vào **/workspace**; venv không bị mount che. Với Node có thể thiết kế một thư mục dependency riêng ngoài source và cấu hình **NODE_PATH**, nhưng phải cân nhắc module resolution và công cụ build; với Node thông thường, nested node_modules volume dễ hiểu hơn.

**Pattern C — Compose watch hoặc công cụ sync thay bind.**

Một số phiên bản Docker Compose hỗ trợ workflow **develop/watch** để đồng bộ source hoặc rebuild theo thay đổi. Điều này có thể tránh mount cả project và cho phép phân biệt hành động **sync source** với **rebuild khi lockfile đổi**. Tuy nhiên mức hỗ trợ và cách cấu hình phụ thuộc phiên bản; hãy kiểm tra tài liệu của Compose plugin đang dùng và không thay toàn bộ workflow một cách máy móc.

**Pattern D — Không mount dependency cache vào source.**

Thư mục cache npm như **/root/.npm** khác với **node_modules** thực thi. Có thể cache gói tải về để tăng tốc **npm ci** mà vẫn cài dependency chính xác vào volume riêng. Đừng dùng cache npm như bằng chứng rằng ứng dụng đã có đầy đủ node_modules.

### 19. Các hệ sinh thái khác gặp cùng vấn đề

| Hệ sinh thái | Thư mục có thể xung đột | Pattern xử lý |
|---|---|---|
| **Node.js/npm** | **node_modules/** | Nested volume tại path dependency hoặc chỉ bind source cần thiết |
| **Python** | **.venv/** trong project | Đặt venv tại **/opt/venv** ngoài bind mount, hoặc dùng volume riêng đúng phiên bản Python |
| **PHP/Composer** | **vendor/** | Composer install bên trong container, volume riêng cho vendor hoặc image không bind che vendor |
| **Rust** | **target/** | Build artifacts phụ thuộc target triple/toolchain; dùng volume/cache container riêng |
| **Go** | **vendor/**, **GOMODCACHE**, binary build | Tách module cache và build output, không dùng binary host sai OS/arch |
| **Java/Gradle/Maven** | **.gradle/**, **target/**, **build/** | Cache nằm ngoài source mount hoặc phân biệt build output theo toolchain |
| **Frontend frameworks** | **.next/**, **dist/**, cache bundler | Tách output/cache sinh trong container khỏi host khi cần và kiểm soát watch |

Ví dụ Python image:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /workspace

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
CMD ["python", "app.py"]
~~~

Nếu chỉ bind mã nguồn vào **/workspace**, thư mục **/opt/venv** vẫn tồn tại ngoài đường dẫn bị che. Tuy nhiên nếu **requirements.txt** thay đổi, phải rebuild hoặc cài lại dependency một cách có chủ đích. Không dùng **.venv** được tạo trên Windows để chạy Python Linux trong container chỉ vì cả hai có cùng requirements.

**Lưu ý:** Không phải mọi project cần một nested volume. Chọn giải pháp theo vị trí thực tế của dependency và mục tiêu dev. Nếu dependency nằm ngoài thư mục bind và không bị che, thêm volume mới có thể chỉ tạo phức tạp không cần thiết.

### 20. Khi nào file watch, permissions và filesystem làm dev chậm?

Ngoài dependency directory, bind mount cũng có hệ quả khác:

- **File watch qua Docker Desktop/WSL:** Sự kiện thay đổi file từ host có thể được chuyển vào container khác Linux native. Nếu watcher không reload, xác minh file đã xuất hiện trong container trước khi sửa code.
- **UID/GID:** Khi container ghi file vào bind mount, file mới có thể thuộc UID/GID không khớp user host trên Linux. Có thể dùng user mapping hoặc container user phù hợp, nhưng kiểm tra quyền và không mở world-writable toàn repository.
- **Symlinks/case sensitivity:** Module manager như pnpm dùng symlink; Windows/macOS và Linux có khác biệt filesystem, tên file và quyền execute. Dùng dependency container để giảm rủi ro.
- **Hiệu năng I/O:** Mount hàng trăm nghìn file node_modules qua filesystem sharing có thể chậm. Named volume của Docker thường giảm giao tiếp qua lớp chia sẻ filesystem, nhưng không bảo đảm nhanh trong mọi workload.
- **Live editing và build output:** Watch process có thể ghi **dist/**, **coverage/** hoặc cache. Đặt output vào volume/temp path hoặc ignore đúng chỗ nếu không muốn host bị ngập file sinh.
- **Nguy cơ ghi ngược vào host:** Bind mount writable cho phép tiến trình container sửa file host trong phạm vi mount. Cân nhắc **read_only: true** cho source bind nếu quy trình chỉ cần đọc source và có volume RW riêng cho dependency/output.

Ví dụ nâng mức bảo vệ source mount:

~~~yaml
services:
  web:
    volumes:
      - type: bind
        source: .
        target: /workspace
        read_only: true
      - type: volume
        source: node_deps
        target: /workspace/node_modules
~~~

Cấu hình này cần được kiểm thử với tooling thực tế: npm ci cần ghi vào nested volume, watcher cần đọc source, còn một số framework muốn ghi cache hoặc generated files dưới /workspace nên cần volume/path riêng. **Không áp dụng read_only bừa bãi rồi kết luận quyền ghi ở mọi nested mount đều bị chặn**; quyền phụ thuộc từng mount.

### 21. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và xử lý |
|---|---|---|
| **Cannot find module 'express'** ngay sau khi bind source | Mount **.:/workspace** che node_modules trong image | Xem docker inspect Mounts, require.resolve; dùng nested dependency volume và npm ci |
| Docker build chạy npm ci thành công nhưng runtime thiếu package | Dependency trong image bị che bởi runtime mount | Phân biệt image build với container filesystem |
| Local host Node chạy được nhưng container lỗi native addon | node_modules host sai OS/arch/libc/Node ABI | Cài lại trong môi trường container, tránh mount host dependencies |
| Sau đổi package.json ứng dụng vẫn dùng package cũ | Named volume giữ dependency stale, chưa cài lại | Cập nhật lockfile, chạy npm ci trong container, npm ls |
| **npm ci** báo package/lockfile không đồng bộ | package.json khác package-lock.json | Cập nhật lockfile có chủ đích; không xóa lockfile tùy tiện |
| **npm ci** ghi Permission denied vào node_modules | Volume owner/UID không phù hợp user runtime | Kiểm tra user, mount, owner; sửa cấp quyền theo môi trường |
| Rebuild image xong nhưng dependency vẫn cũ | Named volume không tự đồng bộ theo image mới | Đảm bảo command install theo lockfile hoặc refresh volume có kiểm soát |
| Không thấy source sửa đổi trong container | Mount sai path, chọn nhầm -f, cwd sai | docker compose config, inspect mounts, đọc file trong container |
| Source đã đổi trong container nhưng browser không đổi | File watcher bỏ lỡ sự kiện hoặc app cache | Kiểm tra log watch, restart service có chủ đích |
| Dev dùng code mới nhưng production image vẫn cũ | Bind source che hình ảnh runtime; chưa rebuild release | Build image sạch và test base không có bind |
| docker compose config có cả hai mount nhưng web không ready | npm ci lỗi/mạng lỗi, Redis chưa healthy, port sai | Logs web/cache, healthcheck, network, npm ls |
| Host có node_modules mặc dù đã dùng volume | Ai đó đã chạy npm install trên host hoặc tool local tự cài | Kiểm tra source thực; volume không tự xóa thư mục host |
| Container dùng modules trong host dù đã có volume | Nested mount bị thiếu ở file Compose hiệu lực hoặc gõ sai target | Kiểm tra config/inspect đúng file -f và target |
| **down -v** làm mất Redis data | Lệnh dọn xóa volume cả project | Cần backup/restore; không dùng -v chỉ để reset dependencies |
| Dockerfile COPY . . mang node_modules host vào image | .dockerignore thiếu node_modules | Bổ sung .dockerignore và rebuild sạch có chủ đích |
| Permission lỗi chỉ trên Linux CI | UID/GID của file/volume khác Docker Desktop | Đo metadata và user; không dùng chmod 777 làm mặc định |
| Port host 8089 bị chiếm | Ứng dụng khác đang bind cổng đó | Đổi HOST_PORT trong base có chủ đích, không đổi nhầm cổng container 3000 |
| CI chạy được, dev không chạy | Image sạch đúng nhưng bind mount dev che deps hoặc volume stale | So sánh config base/dev, mount/lockfile và logs |
| Một developer dùng Node 22, người khác Node 18 | Toolchain/version lệch | Pin image/toolchain, commit lockfile, cài dependency trong container |

**Trình tự gỡ lỗi nên làm:**

1. Xác định bạn chạy **-f compose.yaml** hay **-f compose.yaml -f compose.dev.yaml**; dùng **docker compose ... config** để xem cấu hình hiệu lực.
2. Kiểm tra container có thực sự running/healthy và log có **MODULE_NOT_FOUND** hay **EACCES** không.
3. Kiểm tra mounts bằng **docker inspect**; xác nhận **/workspace** và **/workspace/node_modules** do loại mount nào cung cấp.
4. Kiểm tra **package-lock.json** tồn tại, khớp package.json và có trong container.
5. Kiểm tra **npm ls --depth=0** và **require.resolve("express")** ở container đúng.
6. Xác định lỗi do file watcher, runtime Node version, platform architecture hay dependency package.
7. Chỉ sau đó chọn reinstall/rebuild/recreate hoặc sửa quyền; không xóa mọi volume theo phản xạ.

### 22. Bài tập tự thực hành

**Bài 1 — Che khuất do bind.** Dockerfile đã chạy **RUN npm ci** và image chứa **/workspace/node_modules**. Host có **server.js**, **package.json**, **package-lock.json** nhưng không có node_modules; Compose bind **.:/workspace**. Dự đoán vì sao **require('express')** thất bại. Đáp án: bind mount che nội dung image tại **/workspace**, kể cả thư mục dependency.

**Bài 2 — So sánh broken và web.** Với lab, chạy **broken** và **web**; chỉ ra chính xác hai dòng volumes nào khiến web đọc dependency container nhưng broken không đọc được khi host trống.

**Bài 3 — Phân biệt ba nơi phụ thuộc.** Hãy vẽ ba vị trí **host node_modules**, **image node_modules** và **named volume node_deps**. Cho biết phiên bản nào dùng trong base, trong broken khi host có node_modules, và trong dev chuẩn.

**Bài 4 — Vì sao Docker build không đủ?** Một đồng đội sửa Dockerfile thêm **RUN npm ci**, rebuild thành công nhưng runtime vẫn **MODULE_NOT_FOUND**. Hãy chỉ ra những bằng chứng cần kiểm tra từ **docker compose config**, **docker inspect Mounts** và **require.resolve**.

**Bài 5 — Lockfile cập nhật.** Bạn thêm dependency vào package.json, quên cập nhật package-lock.json. Khi web chạy **npm ci**, kết quả nào có thể xảy ra? Vì sao việc cài đặt thất bại sớm có ích hơn việc âm thầm dùng dependency không xác định?

**Bài 6 — Volume stale.** Rebuild image sau khi nâng Node major hoặc package nhưng named volume node_deps vẫn tồn tại. Vì sao chỉ rebuild không bảo đảm volume được làm mới? Đề xuất quy trình refresh an toàn không đụng **redis_data**.

**Bài 7 — So sánh hệ điều hành.** Một package có native addon được cài trên Windows host, sau đó node_modules bị bind vào Alpine container. Nêu những khác biệt liên quan OS, libc, CPU, Node ABI; giải thích vì sao nên cài theo container.

**Bài 8 — Hot reload.** Sửa **server.js** trên host, file đã thay trong container nhưng endpoint trả nội dung cũ. Bạn sẽ kiểm tra log watch và dùng lệnh gì để restart service dev? Phân biệt bước này với rebuild image.

**Bài 9 — Python tương tự.** Python project tạo **.venv** tại **/workspace/.venv** trong Dockerfile, rồi bind source **.:/workspace**. Dự đoán vấn đề và đề xuất chuyển venv sang **/opt/venv** hoặc nested volume phù hợp.

**Bài 10 — Tách CI/prod.** Tại sao nên dùng base image không bind source cho CI/production và file dev được chọn tường minh? Nêu rủi ro nếu để bind source và volume phụ thuộc tùy môi trường vào cấu hình production.

**Bài 11 — Bảo toàn dữ liệu.** Project có hai named volumes: node_deps và redis_data. Đồng đội muốn chạy **docker compose down -v** chỉ để reset node_modules. Giải thích rủi ro và cách xác định đúng volume dependency trước bất kỳ lệnh xóa nào.

**Bài 12 — Quyền ghi bind.** Một container Node chạy root ghi file build vào bind mount khiến user host không thể sửa. Vì sao chuyện này xảy ra? Đề xuất user mapping, output riêng, read-only source mount hoặc permissions hợp lý thay vì chmod 777 toàn repo.

### 23. Checklist trước khi kết thúc

- [ ] Tôi hiểu bind mount có thể **che nội dung filesystem của image**, không phải xóa nội dung image.
- [ ] Tôi biết **node_modules trên host** không được xem là nguồn dependency đáng tin cho Linux container.
- [ ] Tôi biết phân biệt **host deps, image deps, volume deps**.
- [ ] Tôi có **package-lock.json** hợp lệ và dùng **npm ci** trong image/container.
- [ ] Tôi thêm **node_modules/** vào **.dockerignore** và **.gitignore** theo mục tiêu riêng.
- [ ] Tôi biết **.dockerignore** không chặn bind mount runtime.
- [ ] Tôi dùng **bind mount source + named volume con /workspace/node_modules** khi phù hợp.
- [ ] Tôi hiểu **nocopy** và việc volume không tự đồng bộ theo image rebuild.
- [ ] Tôi kiểm tra **docker compose config** để biết tệp dev override và volumes có được áp dụng không.
- [ ] Tôi xác minh bằng **docker inspect Mounts**, **npm ls** và **require.resolve**.
- [ ] Tôi đã quan sát được broken service lỗi khi host không có node_modules.
- [ ] Tôi chạy được dev web có Express và Redis healthy, response từ host đúng.
- [ ] Tôi hiểu file watch có thể cần xử lý riêng trên Docker Desktop/WSL.
- [ ] Tôi biết thay dependency cần cập nhật lockfile và cài lại vào volume.
- [ ] Tôi không dùng **down -v** chỉ để reset dependency và làm mất data volume Redis.
- [ ] Tôi hiểu pattern tương tự với Python .venv, PHP vendor, Rust target hoặc các toolchain khác.
- [ ] Tôi giữ cấu hình dev riêng, không vô tình bind source host vào CI/production.
- [ ] Tôi không nhầm persistence của named volume với một bản sao lưu đã kiểm chứng.

Kết thúc lab với file set dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

Docker Compose mặc định **giữ named volumes node_deps và redis_data**, nên lần chạy sau có thể sử dụng lại dữ liệu. Trong lab, **npm ci** vẫn được thực thi trước khi chạy web để cài dependency theo lockfile. Nếu không còn muốn dùng lab, dọn các tài nguyên theo đúng tên project và loại dữ liệu, không dùng các lệnh prune hoặc down -v thiếu kiểm tra.

**Kết quả mong đợi:** Bạn giải thích được tại sao **node_modules đã có trong image vẫn có thể biến mất khỏi filesystem view khi bind mount mã nguồn từ host**, vì sao mang dependency host vào container gây rủi ro tương thích, và cách tổ chức Compose dev để **source cập nhật nhanh nhưng dependencies được quản lý đúng môi trường container**. Quan trọng hơn, bạn biết kiểm chứng kết quả bằng mounts, lockfile và lệnh Node thực tế, đồng thời giữ an toàn cho named volume chứa dữ liệu nghiệp vụ.
