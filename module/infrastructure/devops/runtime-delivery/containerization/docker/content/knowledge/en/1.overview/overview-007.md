# Docker trong môi trường phát triển, kiểm thử và triển khai

Docker giúp đóng gói ứng dụng cùng runtime, thư viện và cấu hình mặc định thành **image**, rồi tạo **container** từ image đó ở các môi trường khác nhau. Trong quy trình DevOps, giá trị lớn nhất của Docker là xây dựng một đơn vị triển khai có thể kiểm thử, phân phối và truy vết. Để đạt được tính nhất quán, nhóm phát triển cần quản lý cả image, cấu hình chạy, dữ liệu, mạng, tài nguyên và quy trình phát hành.

Sau bài này, bạn có thể:

- Phân biệt vai trò của Docker Engine, image, container và registry trong vòng đời ứng dụng.
- Thiết kế môi trường phát triển thuận tiện sửa mã, môi trường kiểm thử có thể lặp lại và môi trường triển khai có kiểm soát.
- Sử dụng Dockerfile nhiều giai đoạn, BuildKit và Docker Compose để tạo, chạy và kiểm thử một ứng dụng mẫu.
- Xây dựng luồng CI/CD phát hành cùng một image đã kiểm thử, có khả năng truy vết về phiên bản mã nguồn.
- Nhận biết các lỗi phổ biến về mạng, volume, cấu hình, tài nguyên và bảo mật khi chuyển môi trường.

## 1. Mô hình chung: một image, nhiều môi trường chạy

Docker Engine nhận lệnh build, pull, create, run, stop; quản lý container, image, network và volume trên máy chạy Docker. Dockerfile mô tả cách tạo image; BuildKit thực thi quá trình build và tối ưu cache; Docker Compose mô tả cách chạy một hoặc nhiều dịch vụ; registry lưu và phân phối image giữa máy phát triển, CI và máy triển khai.

~~~mermaid
flowchart LR
    A["Mã nguồn + Dockerfile"] --> B["BuildKit tạo image"]
    B --> C["Image registry"]
    B --> D["Dev: container + bind mount"]
    B --> E["Test: container tạm thời"]
    C --> F["Staging: image theo digest"]
    C --> G["Production: cùng image digest"]
    D --> H["Phản hồi sửa mã"]
    E --> I["Kết quả kiểm thử"]
    F --> J["Kiểm tra trước phát hành"]
~~~

**Image** là mẫu chỉ đọc gồm các layer và metadata; **container** là một phiên chạy có lớp ghi riêng, trạng thái tiến trình và cấu hình mạng/tài nguyên. Một image có thể tạo nhiều container độc lập. Khi container bị xóa, dữ liệu chỉ nằm trong lớp ghi của nó cũng mất; dữ liệu cần giữ lâu phải nằm ở volume, hệ thống lưu trữ ngoài hoặc dịch vụ chuyên trách.

| Khía cạnh | Phát triển (dev) | Kiểm thử (test/CI) | Triển khai (staging/production) |
| --- | --- | --- | --- |
| Mục tiêu | Sửa mã và phản hồi nhanh | Kết quả lặp lại, phát hiện lỗi | Ổn định, bảo mật, quan sát và phục hồi |
| Mã nguồn | Có thể bind mount mã từ máy lập trình | Đóng gói vào image, không sửa khi chạy | Dùng image đã phát hành, không bind mount mã |
| Tag/digest | Tag cục bộ có thể thay đổi | Gắn build với commit | Khóa phiên bản bằng digest hoặc tag được quản trị chặt |
| Cấu hình | Biến môi trường dành cho dev | Biến môi trường và dữ liệu kiểm thử riêng | Cấu hình và secret từ hệ thống vận hành |
| Phụ thuộc | Dịch vụ giả lập hoặc database cục bộ | Dịch vụ tạm thời, dữ liệu tạo mới | Dịch vụ bền vững và có kế hoạch backup |
| Vòng đời | Dễ khởi động, dừng, xóa, tạo lại | Tự động dựng và dọn sau mỗi lần chạy | Health check, giới hạn tài nguyên, rollout và rollback |

Nguyên tắc cốt lõi là **build một lần, kiểm thử artifact đó, rồi triển khai chính artifact đã kiểm thử**. Mỗi môi trường có thể cấp biến môi trường, secret, endpoint và tài nguyên khác nhau; các thay đổi này không đòi hỏi sửa hay build lại mã nguồn trong image.

Docker không tự bảo đảm các môi trường giống hệt nhau. Kernel, kiến trúc CPU (`amd64`/`arm64`), cấu hình mạng, mount, thời gian hệ thống và dịch vụ bên ngoài vẫn có thể khác. Container Linux dùng kernel Linux của máy chủ; trên Docker Desktop, Docker chạy thông qua một môi trường Linux được quản lý bên dưới hệ điều hành máy cá nhân.

## 2. Ví dụ xuyên suốt: đóng gói một API Node.js

Ta dùng một API HTTP nhỏ có endpoint `GET /healthz` để thấy rõ cách sử dụng cùng mã nguồn qua ba môi trường. Ví dụ này không cần database; ở hệ thống thực, có thể thêm PostgreSQL, Redis hoặc dịch vụ khác qua Compose và kiểm thử tích hợp.

Cấu trúc dự án:

~~~text
demo-api/
├── .dockerignore
├── Dockerfile
├── compose.yaml
├── compose.test.yaml
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── test/
    └── health.test.js
~~~

`package.json`:

~~~json
{
  "name": "demo-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "dev": "node --watch src/server.js",
    "start": "node src/server.js",
    "test": "node --test"
  }
}
~~~

Tạo `package-lock.json` bằng `npm install --package-lock-only` rồi commit lockfile vào Git. `npm ci` trong Dockerfile yêu cầu lockfile khớp với `package.json`; đây là cơ chế giúp cài dependency theo phiên bản đã khóa.

`src/server.js`:

~~~javascript
const http = require('node:http');

function createServer() {
  return http.createServer((req, res) => {
    if (req.method === 'GET' && req.url === '/healthz') {
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ status: 'ok' }));
      return;
    }
    res.writeHead(404);
    res.end();
  });
}

if (require.main === module) {
  const port = Number(process.env.PORT || 3000);
  const server = createServer();
  server.listen(port, '0.0.0.0', () => {
    console.log('Listening on port ' + port);
  });
  process.on('SIGTERM', () => server.close());
}

module.exports = { createServer };
~~~

Ứng dụng lắng nghe trên `0.0.0.0` để container khác hoặc cổng đã publish có thể kết nối; nếu chỉ lắng nghe `127.0.0.1` bên trong container, truy cập từ bên ngoài container thường sẽ thất bại.

`test/health.test.js`:

~~~javascript
const test = require('node:test');
const assert = require('node:assert/strict');
const { createServer } = require('../src/server');

test('GET /healthz returns HTTP 200', async () => {
  const server = createServer();
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));

  try {
    const port = server.address().port;
    const response = await fetch('http://127.0.0.1:' + port + '/healthz');
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { status: 'ok' });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
~~~

Bài kiểm thử dùng bộ `node:test` có sẵn trong Node.js. API mẫu không ghi dữ liệu; ứng dụng thật cần kiểm thử cả thao tác với database, timeout, lỗi dependency và cách đóng tiến trình.

## 3. Dockerfile nhiều giai đoạn và BuildKit

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM deps AS dev
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]

FROM deps AS test
COPY . .
RUN npm test

FROM deps AS prod-deps
RUN npm prune --omit=dev && mkdir -p node_modules

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000
COPY package.json package-lock.json ./
COPY --from=prod-deps /app/node_modules ./node_modules
COPY --from=test /app/src ./src
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 CMD node -e "fetch('http://127.0.0.1:3000/healthz').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
CMD ["node", "src/server.js"]
~~~

Các giai đoạn có mục đích khác nhau:

1. `deps` cài dependency theo lockfile. Lệnh `COPY` chỉ sao chép manifest trước nên thay mã nguồn không tự động làm mất cache của bước cài đặt.
2. `dev` giữ công cụ cần cho phát triển và cho phép chạy chế độ watch.
3. `test` chạy unit test ngay trong quá trình build; khi stage này lỗi, build tiếp sang `runtime` cũng thất bại vì `runtime` sao chép mã từ `test`.
4. `prod-deps` bỏ dependency chỉ phục vụ phát triển; `runtime` chỉ nhận phần cần để chạy, không mang theo cây test hoặc mã công cụ build.

Các lệnh thường dùng:

~~~bash
docker build --target dev -t demo-api:dev .
docker build --target test -t demo-api:test .
docker build --target runtime -t demo-api:local .
docker run --rm -p 127.0.0.1:3000:3000 demo-api:local
~~~

Kiểm tra từ một terminal khác:

~~~bash
curl --fail http://127.0.0.1:3000/healthz
~~~

`EXPOSE 3000` chỉ ghi metadata về cổng; tùy chọn `-p` mới publish cổng từ host sang container. Ví dụ bind cổng host vào `127.0.0.1` để chỉ máy cục bộ truy cập. Với dịch vụ production public, thường đặt reverse proxy hoặc load balancer ở phía trước.

Tạo `.dockerignore` để tránh đưa file thừa và thông tin nhạy cảm vào build context:

~~~dockerignore
.git
node_modules
coverage
npm-debug.log*
.npmrc
.env
.env.*
!.env.example
~~~

BuildKit hỗ trợ cache mount như `RUN --mount=type=cache` ở trên. Cache giúp tải dependency nhanh hơn qua các lần build, nhưng **không phải thành phần của image cuối**. Khi build cần token truy cập repository riêng, dùng secret mount thay vì `ARG` hay `ENV`:

~~~dockerfile
# Ví dụ riêng cho dự án dùng private npm registry:
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm npm ci
~~~

~~~bash
docker build --secret id=npmrc,src=.npmrc --target runtime .
~~~

Đoạn minh họa secret mount là biến thể thay thế lệnh `npm ci` trong stage `deps` khi cần registry riêng; không thêm hai lệnh cài đặt song song. File `.npmrc` chứa thông tin bí mật cần nằm ngoài Git và được chặn khỏi build context. Secret mount chỉ tồn tại trong bước `RUN` tương ứng, không nên ghi giá trị secret ra layer hoặc log.

Trong môi trường nghiêm ngặt, khóa base image theo digest sau khi đánh giá phiên bản và lỗ hổng. Tag như `node:24-bookworm-slim` thuận tiện cho bài thực hành nhưng tag có thể trỏ tới nội dung mới theo thời gian.

## 4. Môi trường phát triển: thay mã nhanh, phụ thuộc rõ ràng

`compose.yaml` dùng cho máy phát triển:

~~~yaml
services:
  api:
    build:
      context: .
      target: dev
    init: true
    command: npm run dev
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      NODE_ENV: development
      PORT: "3000"
    volumes:
      - .:/app
      - node_modules:/app/node_modules

volumes:
  node_modules:
~~~

Chạy tại thư mục `demo-api`:

~~~bash
docker compose up --build
docker compose exec api npm test
docker compose logs --tail=100 api
docker compose down
~~~

Bind mount `.:/app` giúp mã sửa trên máy lập trình được nhìn thấy trong container. Volume `node_modules:/app/node_modules` giữ dependency theo môi trường Linux của container, tránh dùng nhầm `node_modules` được cài trên máy host; Docker có thể khởi tạo volume mới bằng nội dung đã có trong image. Nếu lockfile hoặc dependency thay đổi, hãy chạy lại `npm ci` trong container và kiểm tra dữ liệu volume.

Docker Compose tự tạo network cho project; các service trong cùng network có thể dùng tên service làm hostname (ví dụ `postgres:5432`). Từ bên trong container `api`, `localhost` là chính container `api`, không phải host và cũng không phải container database. Biến môi trường nên mang endpoint thực của môi trường tương ứng.

Một số lưu ý khi phát triển:

- Không đưa mật khẩu thực vào `compose.yaml` hoặc commit `.env`; `environment`/`env_file` phù hợp cho cấu hình không bí mật hoặc môi trường dev đã được kiểm soát.
- File watcher qua bind mount có thể hoạt động khác nhau giữa Linux và Docker Desktop; kiểm tra cơ chế watch/polling của công cụ khi sửa file nhưng ứng dụng không tải lại.
- Volume phục vụ phát triển là trạng thái tạm có thể tái tạo. Dùng `docker compose down --volumes` chỉ khi chủ động muốn xóa cả dữ liệu volume của project.
- Chạy ứng dụng bằng `CMD` dạng mảng/exec form để tiến trình nhận tín hiệu dừng; `init: true` giúp thu gom tiến trình con trong môi trường dev.

## 5. Môi trường kiểm thử: dựng được, chạy được, xóa được

Kiểm thử bằng container gồm nhiều lớp. Unit test xác minh hàm hoặc module; integration test xác minh kết nối với dịch vụ phụ thuộc; smoke test xác minh image cuối có thể khởi động và trả kết quả tối thiểu; kiểm thử tải và bảo mật đánh giá ứng dụng dưới những điều kiện khác. Chạy `npm test` trên máy host chưa đủ để bảo đảm image production hoạt động.

Đầu tiên, CI build target `test` để chạy unit test:

~~~bash
docker build --target test -t demo-api:test .
~~~

Tiếp theo, build **một image ứng viên** từ target `runtime` rồi chạy smoke test trên chính image đó trong network nội bộ:

~~~bash
docker build --target runtime -t demo-api:candidate .
~~~

Tạo `compose.test.yaml`:

~~~yaml
services:
  api:
    image: demo-api:candidate

  smoke:
    image: node:24-bookworm-slim
    depends_on:
      api:
        condition: service_healthy
    command:
      - node
      - -e
      - |
        fetch('http://api:3000/healthz')
          .then(r => process.exit(r.ok ? 0 : 1))
          .catch(() => process.exit(1))
~~~

~~~bash
docker compose -f compose.test.yaml up --no-build --abort-on-container-exit --exit-code-from smoke
docker compose -f compose.test.yaml down --volumes
~~~

Dockerfile đã khai báo `HEALTHCHECK` cho image `runtime`. Compose đợi `api` được báo healthy rồi mới chạy `smoke`; `smoke` truy cập bằng hostname `api` trong network Compose, không cần publish cổng ra host. Cờ `--no-build` tránh tạo lại image ứng viên; `--exit-code-from smoke` trả trạng thái của bước kiểm thử làm mã thoát lệnh, giúp CI xác định pass/fail. Khi dùng runner CI khác máy, có thể push image ứng viên vào registry tạm, chạy smoke test bằng digest đó, rồi promote đúng digest sau khi đạt yêu cầu.

Health check không đồng nghĩa ứng dụng đã sẵn sàng phục vụ mọi loại yêu cầu. Ví dụ, `/healthz` ở đây chỉ xác minh HTTP server còn phản hồi; ứng dụng thật có thể cần endpoint readiness kiểm tra những dependency bắt buộc. `depends_on` hỗ trợ thứ tự khởi động và điều kiện ban đầu, không tự xử lý mọi tình huống dịch vụ phía sau bị lỗi sau khi đã khởi động.

Với kiểm thử tích hợp có database, thêm service database tạm, health check của database và dữ liệu fixture trong project Compose dành cho test. Mỗi lần chạy nên dùng database hoặc schema riêng; không trỏ CI tới database production, không phụ thuộc dữ liệu được giữ lại từ lượt trước.

## 6. Từ CI tới staging và production: giữ nguyên artifact

Một pipeline phát hành thực tế có thể diễn ra như sau:

~~~mermaid
flowchart LR
    A["Commit mã + lockfile"] --> B["Unit test + build"]
    B --> C["Smoke/integration test"]
    C --> D["Quét image + SBOM"]
    D --> E["Push lên registry"]
    E --> F["Lấy digest + ghi release"]
    F --> G["Deploy staging"]
    G --> H["Kiểm tra và phê duyệt"]
    H --> I["Deploy production"]
    I --> J["Quan sát + rollback nếu cần"]
~~~

| Cổng kiểm soát | Nội dung xác minh | Khi thất bại |
| --- | --- | --- |
| Build | Dockerfile chạy được, dependency theo lockfile | Dừng pipeline |
| Test | Unit, integration, smoke test và hợp đồng API thiết yếu | Không phát hành image |
| Security | Quét CVE, kiểm tra secret, cấu hình và chính sách image | Chặn hoặc yêu cầu xử lý theo mức rủi ro |
| Publish | Image có tag gắn với commit; lưu digest và metadata | Không chuyển sang deploy |
| Staging | Kết nối dịch vụ, migration, health/readiness, log và metric | Không promote lên production |
| Production | Triển khai theo đợt, kiểm tra lỗi và hiệu năng | Rollback về digest đã biết tốt |

Ví dụ CI gắn **image ứng viên đã qua smoke test** với commit `abc1234` rồi push, không build lại:

~~~bash
docker tag demo-api:candidate registry.example.com/team/demo-api:abc1234
docker push registry.example.com/team/demo-api:abc1234
docker buildx imagetools inspect registry.example.com/team/demo-api:abc1234
~~~

Registry trả về digest dạng `sha256:...`. Lưu digest của image hoặc manifest tương ứng với nền tảng triển khai vào bản ghi release. Dùng tham chiếu `registry.example.com/team/demo-api@sha256:...` để triển khai ở staging và production; thay phần `...` bằng digest thực lấy từ registry. Tag có thể bị gắn lại vào nội dung khác, còn digest xác định nội dung artifact.

Một cấu hình Compose tối giản cho **máy triển khai đơn lẻ**, ví dụ `compose.prod.yaml`:

~~~yaml
services:
  api:
    image: registry.example.com/team/demo-api@sha256:REPLACE_WITH_REAL_DIGEST
    restart: unless-stopped
    init: true
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    mem_limit: 256m
    cpus: 1.0
    env_file:
      - ./runtime.env
    ports:
      - "127.0.0.1:3000:3000"
~~~

Đây là mẫu minh họa: digest và tài nguyên phải được điều chỉnh theo artifact, tải thực tế và hệ thống triển khai. File `runtime.env` là cấu hình riêng của máy triển khai, không commit cùng mã nguồn; bí mật production nên lấy từ secret manager hoặc file được cấp quyền truy cập chặt chẽ. Biến môi trường có thể bị người có quyền quản trị container đọc được, nên không xem chúng là cơ chế bảo vệ secret tuyệt đối.

Quy trình vận hành trên host mẫu:

~~~bash
docker compose -f compose.prod.yaml config
docker compose -f compose.prod.yaml pull
docker compose -f compose.prod.yaml up -d
docker compose -f compose.prod.yaml ps
docker compose -f compose.prod.yaml logs --tail=100 api
~~~

`docker compose config` giúp kiểm tra Compose file sau khi nội suy cấu hình. Không chia sẻ đầu ra lệnh này nếu có dữ liệu nhạy cảm. Với dịch vụ public, nên đặt reverse proxy hoặc load balancer phía trước cổng loopback của API và cấu hình TLS, domain, timeout, giới hạn lưu lượng ở tầng phù hợp.

**Rollback** nghĩa là đổi tham chiếu image về digest đã được kiểm thử trước đó rồi triển khai lại. Nếu có database migration không tương thích ngược, rollback image có thể không đủ; cần thiết kế chiến lược migration tương thích và kế hoạch phục hồi dữ liệu.

Docker Compose phù hợp cho local development, test và nhiều triển khai đơn host. Khi cần scheduling nhiều node, tự phục hồi theo cluster, phân phối tải và rollout nâng cao, cần giải pháp điều phối đáp ứng các yêu cầu đó; Compose tự nó không cung cấp đầy đủ các chức năng điều phối đa host.

## 7. Những khác biệt môi trường phải thiết kế rõ

### Mạng và service discovery

- `docker run -p 8080:3000` nghĩa là cổng 8080 của host chuyển tới cổng 3000 trong container; `EXPOSE` không tự tạo ánh xạ này.
- Container trong cùng network Compose kết nối qua tên service và cổng container, chẳng hạn `http://api:3000`, không dùng cổng publish trên host.
- `localhost` trong một container chỉ container đó. Kết nối từ container sang host cần địa chỉ hoặc cơ chế host gateway phù hợp nền tảng.
- Không publish database hoặc service quản trị ra toàn bộ interface nếu chỉ các container nội bộ cần dùng.

### Dữ liệu và volume

- **Bind mount** phù hợp với source code khi phát triển; nội dung và quyền file chịu ảnh hưởng của host.
- **Named volume** phù hợp dữ liệu cần bền qua việc xóa/tạo container, ví dụ dữ liệu database đơn host; backup và restore vẫn cần kế hoạch riêng.
- **Lớp ghi của container** phù hợp dữ liệu tạm. Thay container có thể làm mất dữ liệu này; volume cũng không mặc nhiên được backup khi backup image.
- Production nên coi filesystem ứng dụng là bất biến; file upload, log và dữ liệu nghiệp vụ cần được chuyển tới hệ thống lưu trữ phù hợp.

### Tài nguyên và tín hiệu hệ thống

- Giới hạn CPU, memory, số tiến trình và số file handle theo nhu cầu thực tế. Không có giới hạn có thể khiến một workload gây ảnh hưởng workload khác trên cùng host.
- Khi chạm giới hạn memory, tiến trình có thể bị OOM kill; theo dõi `docker stats`, mã thoát container và metric từ host.
- Ứng dụng cần xử lý `SIGTERM` để ngừng nhận việc mới và hoàn tất tác vụ đang chạy trong khoảng thời gian cho phép. Trong Dockerfile, ưu tiên `CMD ["node", "..."]` thay cho shell form khó chuyển tiếp tín hiệu.
- `HEALTHCHECK` giúp báo trạng thái healthy/unhealthy. Docker Engine không mặc nhiên restart container chỉ vì trạng thái unhealthy; cơ chế phục hồi phải được thiết kế ở lớp triển khai.

## 8. Bảo mật image và chuỗi cung ứng

Việc container hóa không làm ứng dụng tự động an toàn. Cần kiểm soát từ nguồn phụ thuộc đến runtime:

1. **Nguồn image:** dùng image chính thống/được thẩm định, quản lý cập nhật bản vá và cân nhắc khóa base image bằng digest.
2. **Dependency:** commit lockfile, sử dụng `npm ci` và quét package; không tải phụ thuộc tùy ý tại thời điểm container khởi động.
3. **Build:** giới hạn build context với `.dockerignore`; cấp secret bằng BuildKit secret mount; không ghi token vào `ARG`, layer, artifact hay log.
4. **Artifact:** quét lỗ hổng, tạo danh mục thành phần phần mềm (SBOM), ghi lại commit, digest, kết quả CI và provenance; ký image hoặc xác minh nguồn gốc khi chính sách yêu cầu.
5. **Runtime:** chạy bằng người dùng không phải root, bỏ Linux capabilities không cần, ưu tiên filesystem chỉ đọc, cấp giới hạn tài nguyên và chỉ mở cổng cần thiết.
6. **Quyền truy cập:** không mount `/var/run/docker.sock` cho ứng dụng thông thường, tránh `--privileged` và hạn chế quyền đối với registry, secret, host và pipeline.

Không phải cờ hardening nào cũng phù hợp mọi ứng dụng: ví dụ `read_only: true` sẽ gây lỗi nếu ứng dụng ghi file vào thư mục chưa được gắn volume hoặc tmpfs. Phải xác định trước nhu cầu ghi file, quyền user và các thư mục cần mount, sau đó thử nghiệm trong staging.

## 9. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xác minh và xử lý |
| --- | --- | --- |
| Build lỗi ở `npm ci` | Thiếu hoặc lệch `package-lock.json`; dependency không tương thích nền tảng | Đồng bộ lockfile; kiểm tra log build và phiên bản Node/base image |
| Dev sửa code nhưng container không cập nhật | Bind mount sai đường dẫn, watcher không nhận sự kiện, image cũ | `docker compose config`, kiểm tra mount bằng `docker compose exec`, kiểm tra watch/polling |
| API không truy cập được từ host | Thiếu `-p`, process chỉ listen `127.0.0.1` trong container hoặc sai cổng | Kiểm tra `docker compose ps`, port mapping và địa chỉ bind của app |
| API không nối tới database | Dùng `localhost` thay cho tên service; DB chưa sẵn sàng | Dùng hostname của service, kiểm tra network, log, health và retry có giới hạn |
| Container chạy dev nhưng lỗi production | Dev bind mount che file bị thiếu trong image; thiếu env hoặc quyền ghi | Chạy thử target `runtime` không mount mã và với cấu hình gần production |
| Container liên tục khởi động lại | Tiến trình chính thoát; lỗi cấu hình, thiếu secret, không đủ tài nguyên | `docker compose logs`, `docker inspect`, exit code và `docker stats` |
| Image chạy trên máy này nhưng lỗi máy khác | Khác kiến trúc CPU, thư viện native hoặc dependency hệ điều hành | Xác định platform, build/test đúng `linux/amd64` hoặc `linux/arm64` cần hỗ trợ |
| Dữ liệu biến mất sau khi tái tạo container | Dữ liệu nằm ở lớp ghi thay vì volume hoặc external storage | Kiểm tra mount, backup và quy trình restore trước khi thay container |
| Health check báo unhealthy | Endpoint sai, app chưa sẵn sàng, timeout quá ngắn | Kiểm tra `docker inspect` và gọi endpoint ngay trong container |

Các lệnh quan sát cơ bản:

~~~bash
docker compose ps
docker compose logs --tail=100 api
docker compose exec api node -v
docker stats
docker inspect --format='{{.State.ExitCode}}' demo-api
docker inspect --format='{{json .State.Health}}' demo-api
~~~

Hai lệnh `docker inspect` cuối cần tên hoặc ID container thật. Nếu chạy bằng Compose, xem tên/ID bằng `docker compose ps` hoặc dùng `docker compose ps -q api`; không mặc định container tên `demo-api`. Log ứng dụng nên ghi ra stdout/stderr và được thu thập tập trung; tránh phụ thuộc việc SSH vào container để xem file log nội bộ.

## 10. Bài thực hành và tiêu chí hoàn thành

Thực hiện theo thứ tự:

1. Tạo dự án mẫu gồm các file ở phần 2, 3 và 4; tạo lockfile. Chạy `docker compose up --build`, gọi `/healthz` rồi sửa thông điệp trả về để xác nhận chế độ dev tự cập nhật.
2. Chạy unit test bằng `docker build --target test .`. Chủ động làm test thất bại một lần để quan sát pipeline build dừng đúng chỗ.
3. Chạy smoke test bằng `compose.test.yaml`; kiểm tra rằng container `smoke` gọi `api` qua network nội bộ và trả mã thoát phù hợp.
4. Build target `runtime` và chạy không bind mount mã nguồn. Xác minh tiến trình dùng user không phải root, endpoint phản hồi, health check hoạt động và ứng dụng vẫn chạy khi filesystem ở chế độ chỉ đọc với vùng `/tmp` phù hợp.
5. Đánh tag gắn với một commit, push image lên registry thử nghiệm có quyền truy cập, lấy digest rồi dùng **cùng digest** ở staging và một môi trường mô phỏng production. Ghi lại cách rollback về digest trước.

Một triển khai đạt mục tiêu bài học khi người khác có thể lấy mã và lockfile để dựng được môi trường dev; CI kiểm thử image mà không dựa vào trạng thái máy lập trình; staging và production dùng artifact xác định bằng digest; cấu hình, secret, dữ liệu và tài nguyên được cấp từ bên ngoài image; đồng thời có log, health check và phương án rollback rõ ràng.

### Tài liệu tham khảo

- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Optimize build cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Compose documentation](https://docs.docker.com/compose/)
- [Docker Engine security](https://docs.docker.com/engine/security/)
