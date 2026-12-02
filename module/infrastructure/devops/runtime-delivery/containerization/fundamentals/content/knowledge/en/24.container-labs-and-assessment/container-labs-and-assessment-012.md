# Lab nâng phiên bản, kiểm tra graceful shutdown và rollback image

Trong chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng**, người học cần kết hợp các thao tác build image, quản lý vòng đời container, xử lý signal, bảo toàn request đang chạy và phục hồi phiên bản trước. Một lần nâng cấp chỉ được xem là hoàn tất khi image mới đã được xác minh, dịch vụ dừng có kiểm soát, dữ liệu và công việc đang xử lý được bảo toàn, đồng thời nhóm vận hành có thể quay lại artifact ổn định khi tiêu chí phát hành không đạt.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài lab này mô phỏng một lần nâng phiên bản ứng dụng từ image cũ lên image mới, kiểm tra graceful shutdown trong lúc có request đang chạy, rồi rollback về image cũ bằng tag đã lưu và đối chiếu digest.

Sau bài thực hành, người học có thể:

- Ghi nhận image, container, cấu hình và trạng thái dịch vụ trước khi thay đổi.
- Build hai phiên bản image từ cùng một Dockerfile với metadata phiên bản khác nhau.
- Cập nhật image và recreate container theo đúng trình tự.
- Gửi SIGTERM thông qua docker stop và quan sát ứng dụng drain request.
- Phân biệt graceful exit với forced termination do hết stop timeout.
- Kiểm tra log, healthcheck, exit code, image ID và restart count.
- Rollback về image đã biết là ổn định.
- Xác minh image thực tế sau rollback và ghi lại kết quả vào change record.

## 1. Mục tiêu và phạm vi lab

Lab dùng một API HTTP nhỏ chạy trong container. API cung cấp ba endpoint:

| Endpoint | Chức năng |
|---|---|
| /version | Trả về phiên bản image/ứng dụng đang chạy |
| /ready | Trả trạng thái sẵn sàng nhận request |
| /work?seconds=12 | Mô phỏng request xử lý trong một khoảng thời gian |

Ứng dụng xử lý SIGTERM bằng cách:

1. Chuyển readiness sang false.
2. Ngừng nhận kết nối mới.
3. Cho request đang chạy hoàn tất trong giới hạn nội bộ.
4. Đóng server và thoát.

Docker được cấu hình stop_grace_period dài hơn thời gian xử lý request thử nghiệm. Nhờ đó, người học có thể quan sát container kết thúc bình thường trước khi runtime phải gửi SIGKILL.

Lab thực hiện theo chuỗi:

~~~mermaid
flowchart TD
    BASE["Ghi nhận baseline image v1"] --> BUILD["Build image v2"]
    BUILD --> DEPLOY["Recreate service với v2"]
    DEPLOY --> VERIFY["Kiểm tra version, health và log"]
    VERIFY --> REQUEST["Gửi request dài đang xử lý"]
    REQUEST --> STOP["docker stop gửi SIGTERM"]
    STOP --> DRAIN["Ứng dụng drain request"]
    DRAIN --> EXIT["Container thoát bình thường"]
    EXIT --> ROLLBACK["Giả lập release không đạt và rollback v1"]
    ROLLBACK --> CHECK["Xác minh version và image ID"]
~~~

Phạm vi lab là một service stateless. Trong hệ thống có database hoặc volume, cần bổ sung backup, migration compatibility và kiểm tra dữ liệu persistent trước khi rollback.

## 2. Điều kiện chuẩn bị

Cần có:

- Docker Engine đang hoạt động.
- Docker Compose plugin.
- Quyền build image và tạo container.
- Terminal có thể chạy Docker CLI.
- curl để gửi HTTP request từ host; có thể thay bằng công cụ HTTP tương đương.

Kiểm tra môi trường:

~~~bash
docker version
docker compose version
docker info
curl --version
~~~

Ghi nhận Docker Client và Server version, OS/architecture, cgroup version và storage driver. Không cần gửi toàn bộ output ra ngoài; chỉ giữ những trường phục vụ change record.

Tạo một thư mục lab riêng và đặt ba file sau trong đó:

~~~text
container-upgrade-lab/
  Dockerfile
  compose.yaml
  server.js
  .env
~~~

Không dùng project Compose đang phục vụ dữ liệu thật. Đảm bảo port 8080 trên host chưa được ứng dụng khác sử dụng.

## 3. Tạo ứng dụng mẫu có graceful shutdown

Tạo file server.js:

~~~javascript
const http = require("node:http");
const { URL } = require("node:url");

const version = process.env.APP_VERSION || "dev";
const port = Number(process.env.PORT || 8080);
const shutdownLimitMs = 20000;

let shuttingDown = false;
let activeRequests = 0;

const server = http.createServer((req, res) => {
  activeRequests += 1;
  let completed = false;

  const markCompleted = () => {
    if (!completed) {
      completed = true;
      activeRequests -= 1;
      console.log("request completed; active=" + activeRequests);
    }
  };

  res.once("finish", markCompleted);
  res.once("close", markCompleted);

  const requestUrl = new URL(
    req.url,
    "http://" + (req.headers.host || "localhost")
  );

  if (requestUrl.pathname === "/ready") {
    const status = shuttingDown ? 503 : 200;
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify({
      ready: !shuttingDown,
      version
    }));
    return;
  }

  if (shuttingDown) {
    res.writeHead(503, { "content-type": "application/json" });
    res.end(JSON.stringify({ error: "server is shutting down" }));
    return;
  }

  if (requestUrl.pathname === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ version }));
    return;
  }

  if (requestUrl.pathname === "/work") {
    const requestedSeconds = Number(requestUrl.searchParams.get("seconds") || 10);
    const seconds = Math.min(25, Math.max(1, requestedSeconds));
    console.log("work started; seconds=" + seconds);

    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify({
          result: "completed",
          version,
          seconds
        }));
      }
    }, seconds * 1000);

    req.once("aborted", () => clearTimeout(timer));
    res.once("close", () => clearTimeout(timer));
    return;
  }

  res.writeHead(404, { "content-type": "application/json" });
  res.end(JSON.stringify({ error: "not found" }));
});

server.listen(port, "0.0.0.0", () => {
  console.log("api started; version=" + version + "; port=" + port);
});

function shutdown(signal) {
  if (shuttingDown) {
    return;
  }

  shuttingDown = true;
  console.log(
    "received " + signal +
    "; readiness=false; activeRequests=" + activeRequests
  );

  const forceTimer = setTimeout(() => {
    console.error("shutdown deadline exceeded; forcing connection close");
    server.closeAllConnections();
    process.exit(1);
  }, shutdownLimitMs);

  forceTimer.unref();

  server.close(() => {
    clearTimeout(forceTimer);
    console.log("graceful shutdown complete");
    process.exitCode = 0;
  });
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));
~~~

Ứng dụng dùng Node.js HTTP server. Khi nhận SIGTERM, nó chuyển readiness sang false và gọi server.close để ngừng nhận kết nối mới, đồng thời chờ request hiện tại kết thúc. Nếu vượt quá 20 giây, timer buộc đóng kết nối và thoát với mã lỗi.

Đây là ứng dụng mô phỏng cho lab. Ứng dụng thật cần bổ sung xử lý transaction, queue, connection pool, background task và telemetry theo đúng thứ tự phụ thuộc.

## 4. Tạo Dockerfile

Tạo file Dockerfile:

~~~dockerfile
FROM node:22-alpine

ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080

WORKDIR /app
COPY --chown=node:node server.js /app/server.js

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=5s --timeout=2s --start-period=2s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]

CMD ["node", "/app/server.js"]
~~~

Các điểm cần chú ý:

- ARG APP_VERSION nhận version ở thời điểm build.
- ENV APP_VERSION lưu version để ứng dụng đọc khi chạy.
- USER node chạy ứng dụng bằng user không phải root.
- STOPSIGNAL xác định SIGTERM là signal dừng.
- HEALTHCHECK kiểm tra endpoint readiness.
- CMD dùng exec form để Node trở thành tiến trình chính trong container.

Tag image sẽ chứa cùng version với APP_VERSION. Khi build version mới, pipeline phải truyền đúng build argument và tạo tag mới.

## 5. Tạo Docker Compose file

Tạo file compose.yaml:

~~~yaml
services:
  api:
    container_name: container-lab-api
    image: container-lab-api:$APP_VERSION
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: $APP_VERSION
    ports:
      - "8080:8080"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 2s
~~~

Tạo file .env:

~~~dotenv
APP_VERSION=1.0.0
~~~

Compose đọc .env để thay thế APP_VERSION trong image reference và build args. Thay đổi file này sẽ chọn tag ứng dụng khác cho lần build/recreate tiếp theo.

Stop grace period là 30 giây, dài hơn shutdown deadline 20 giây của ứng dụng. Request thử nghiệm sẽ chạy trong 12 giây để có đủ thời gian hoàn tất.

## 6. Kiểm tra cấu hình trước khi build

Chạy:

~~~bash
docker compose config
docker compose config --images
~~~

Xác nhận:

- Image reference là container-lab-api:1.0.0.
- Build context trỏ tới thư mục lab.
- Port mapping là 8080:8080.
- Stop signal là SIGTERM.
- Stop grace period là 30 giây.

Không chia sẻ output docker compose config nếu cấu hình thật có secret đã được resolve. Lab này không dùng secret.

## 7. Build và chạy baseline version 1.0.0

Build và khởi chạy:

~~~bash
docker compose up -d --build
~~~

Kiểm tra trạng thái:

~~~bash
docker compose ps
docker compose logs --tail 50 api
~~~

Chờ healthcheck chuyển healthy. Sau đó kiểm tra endpoint:

~~~bash
curl -i http://localhost:8080/ready
curl -i http://localhost:8080/version
~~~

Kết quả mong đợi:

- /ready trả HTTP 200.
- JSON có ready=true.
- /version trả version 1.0.0.
- Container ở trạng thái running.
- Health status là healthy.

Nếu chưa healthy, xem log và kiểm tra port, Dockerfile, healthcheck command trước khi tiếp tục.

## 8. Ghi nhận baseline trước nâng cấp

Lưu các thông tin sau vào change record:

~~~bash
docker compose ps --all
docker image inspect \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}' \
  container-lab-api:1.0.0
docker inspect \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} restart={{.RestartCount}} image={{.Image}}' \
  container-lab-api
~~~

Ghi nhận:

- Application version: 1.0.0.
- Image tag: container-lab-api:1.0.0.
- Image ID.
- OS/architecture.
- Container state và restart count.
- Health status.
- Thời điểm ghi nhận.

Image ID xác định image configuration trong local Docker image store. Nếu phát hành qua registry, cần lưu thêm registry digest để có thể pull đúng artifact ở môi trường khác.

Không xóa tag 1.0.0 sau khi build version 2.0.0. Tag cũ là artifact phục vụ rollback trong lab.

## 9. Build version 2.0.0

Sửa .env:

~~~dotenv
APP_VERSION=2.0.0
~~~

Build image mới:

~~~bash
docker compose build --pull api
~~~

Tùy chọn --pull yêu cầu kiểm tra/cập nhật base image theo tag đang khai báo. Trong môi trường phát hành thật, nên pin base image bằng digest hoặc ghi lại digest được sử dụng để bảo đảm khả năng tái lập.

Kiểm tra image:

~~~bash
docker image inspect \
  --format 'id={{.Id}} created={{.Created}} os={{.Os}} arch={{.Architecture}}' \
  container-lab-api:2.0.0
~~~

Xác nhận image 2.0.0 tồn tại và version metadata được build đúng. Image 1.0.0 vẫn phải còn trên máy.

## 10. Recreate service bằng image mới

Chạy:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Lệnh này tạo lại container từ image reference mới được Compose resolve. --no-deps phù hợp trong lab vì service không có dependency khác; trong hệ thống thật chỉ dùng khi dependency đã sẵn sàng và không cần thay đổi.

Kiểm tra:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
curl -i http://localhost:8080/ready
docker compose logs --tail 50 api
~~~

Kết quả mong đợi:

- Version endpoint trả 2.0.0.
- Readiness trả HTTP 200.
- Healthcheck chuyển healthy.
- Container mới có image ID khác baseline nếu nội dung build thay đổi.

Compose restart không tự build Dockerfile mới. Trong lab, image đã được build ở bước trước và up --force-recreate tạo container mới từ tag 2.0.0.

## 11. Kiểm tra image và container thực tế

Xem image reference và image ID mà container sử dụng:

~~~bash
docker inspect \
  --format 'configured={{.Config.Image}} image_id={{.Image}} status={{.State.Status}}' \
  container-lab-api
~~~

Đối chiếu image ID:

~~~bash
docker image inspect --format '{{.Id}}' container-lab-api:2.0.0
~~~

Image ID của container phải trùng ID của tag 2.0.0 vừa build. Không chỉ dựa vào tên tag vì tag có thể được cập nhật để trỏ tới image khác.

Nếu image được push lên registry, dùng digest do registry/buildx trả về và deploy theo dạng repository@sha256:digest. Tag vẫn hữu ích cho con người, còn digest khóa nội dung artifact.

## 12. Kiểm tra graceful shutdown với request đang chạy

Mở hai terminal tại thư mục lab.

### Terminal A: gửi request dài

Chạy request mô phỏng mất 12 giây:

~~~bash
curl --max-time 25 "http://localhost:8080/work?seconds=12"
~~~

Giữ terminal này mở và chờ tới khi request bắt đầu xử lý. Nếu muốn quan sát rõ hơn, dùng curl -v.

### Terminal B: yêu cầu dừng container

Trong khi request vẫn đang chạy, thực hiện:

~~~bash
docker compose stop --timeout 30 api
~~~

Docker gửi SIGTERM tới tiến trình chính và chờ tối đa 30 giây. Ứng dụng đánh dấu readiness false, ngừng nhận kết nối mới và chờ request hiện tại hoàn tất.

### Quan sát kết quả

Terminal A nên nhận response thành công sau khi đủ 12 giây. Terminal B trả về sau khi container dừng.

Đọc log:

~~~bash
docker compose logs --tail 100 api
~~~

Log mong đợi có các thông điệp tương tự:

~~~text
work started; seconds=12
received SIGTERM; readiness=false; activeRequests=1
request completed; active=0
graceful shutdown complete
~~~

Kiểm tra trạng thái:

~~~bash
docker inspect \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  container-lab-api
~~~

Kết quả mong đợi là container exited với exit code 0 và OOMKilled=false. Đây là bằng chứng ứng dụng đã xử lý graceful shutdown trong thời gian được cấp.

## 13. Quan sát readiness trong lúc shutdown

Trong khi container bắt đầu shutdown, endpoint readiness chuyển sang HTTP 503. Có thể dùng một vòng lặp polling từ terminal khác:

~~~bash
while true; do
  date -u
  curl -sS -o /dev/null -w '%{http_code}\n' http://localhost:8080/ready
  sleep 1
done
~~~

Khi Docker đã ngừng listener hoặc container dừng, curl có thể nhận connection refused thay vì HTTP 503. Điều này bình thường sau khi process kết thúc.

Readiness false là tín hiệu ứng dụng không còn nhận traffic mới. Docker Engine độc lập không tự động loại container khỏi load balancer chỉ vì healthcheck unhealthy; hệ thống routing hoặc orchestrator cần tích hợp readiness theo cơ chế riêng.

## 14. Phân biệt graceful exit với forced termination

Trong lab, ứng dụng có shutdown deadline nội bộ 20 giây, còn Docker stop timeout là 30 giây. Do đó request 12 giây có đủ thời gian hoàn tất.

Nếu stop timeout ngắn hơn thời gian request, Docker có thể gửi SIGKILL trước khi request hoàn tất. SIGKILL không thể được ứng dụng bắt để chạy cleanup.

Có thể thử nghiệm trong một vòng lab riêng:

1. Khởi động lại service.
2. Gửi request dài 20 giây.
3. Dùng docker stop với timeout ngắn hơn thời gian xử lý.
4. Quan sát client bị ngắt và log shutdown không có thông điệp hoàn tất bình thường.
5. Kiểm tra exit code và event.

Không dùng forced termination test trên service có dữ liệu thật. Mục tiêu là hiểu hậu quả khi timeout không đủ.

Một exit code 137 thường biểu diễn SIGKILL theo quy ước shell, nhưng không tự chứng minh OOM. Kiểm tra State.OOMKilled, Docker events, kernel log và thời điểm thao tác stop trước khi kết luận.

## 15. Khởi động lại service sau bài kiểm tra shutdown

docker compose stop giữ container lại ở trạng thái stopped. Khởi động lại container hiện tại:

~~~bash
docker compose start api
~~~

Kiểm tra:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
~~~

Lệnh start chạy lại container hiện có và image đã gắn với container đó. Nếu cần đổi image tag hoặc cấu hình build, dùng up để recreate.

## 16. Giả lập release version 2.0.0 không đạt

Để thực hành rollback, giả sử image 2.0.0 không đạt một tiêu chí staging, ví dụ:

- Latency cao hơn ngưỡng đã thống nhất.
- Integration test thất bại.
- Một native dependency không tương thích.
- Error rate tăng sau rollout.

Trong lab này không cần cố ý làm ứng dụng hỏng. Chỉ cần ghi nhận quyết định rollback như một bài tập change management.

Trước rollback, xác nhận image cũ vẫn còn:

~~~bash
docker image ls container-lab-api
docker image inspect --format '{{.Id}}' container-lab-api:1.0.0
~~~

Nếu image 1.0.0 đã bị xóa, phải pull hoặc build lại đúng source và metadata cũ. Không dùng tag latest để thay thế artifact rollback đã xác định.

## 17. Rollback về image 1.0.0

Sửa .env:

~~~dotenv
APP_VERSION=1.0.0
~~~

Yêu cầu Compose dùng image đã có ở local và recreate container:

~~~bash
docker compose up -d \
  --no-deps \
  --force-recreate \
  --no-build \
  --pull never \
  api
~~~

--no-build ngăn Compose build image trong bước rollback. --pull never yêu cầu không tải image từ registry. Nếu tag cũ không tồn tại ở local, lệnh sẽ thất bại thay vì tự lấy một artifact khác.

Kiểm tra:

~~~bash
docker compose ps
curl -i http://localhost:8080/version
curl -i http://localhost:8080/ready
~~~

Kết quả mong đợi:

- Version endpoint trả 1.0.0.
- Readiness trả HTTP 200.
- Container ở trạng thái running và healthy.
- Image ID của container trùng image ID đã ghi nhận trước nâng cấp.

## 18. Xác minh rollback bằng image ID

Lấy ID image cũ:

~~~bash
docker image inspect --format '{{.Id}}' container-lab-api:1.0.0
~~~

Lấy ID image đang gắn với container:

~~~bash
docker inspect --format '{{.Image}}' container-lab-api
~~~

Hai giá trị phải trùng nhau. Đây là cách kiểm tra local phù hợp với lab.

Trong registry production, nên lưu digest của image cũ trước khi deploy. Rollback bằng reference theo digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

Digest phải được lấy từ registry/build output thực tế. Placeholder trong ví dụ không phải digest có thể dùng trực tiếp.

## 19. Đối chiếu change record

Ghi lại bảng kết quả:

| Thuộc tính | Trước nâng cấp | Sau nâng cấp | Sau rollback |
|---|---|---|---|
| App version | 1.0.0 | 2.0.0 | 1.0.0 |
| Image tag | container-lab-api:1.0.0 | container-lab-api:2.0.0 | container-lab-api:1.0.0 |
| Image ID | Ghi giá trị thực | Ghi giá trị thực | Phải khớp baseline |
| Container state | running | running/stopped khi test | running |
| Health | healthy | healthy trước shutdown | healthy |
| Graceful shutdown | Chưa thử | Exit 0, request hoàn tất | Có thể thử lại |
| Rollback | Chưa áp dụng | Chưa áp dụng | Hoàn tất |

Không điền giá trị giả cho image ID hoặc digest. Lấy chúng từ lệnh inspect và registry.

## 20. Mở rộng: phát hành và rollback theo registry digest

Lab local sử dụng tag để dễ thực hành. Trong pipeline phát hành thực tế, cần push image lên registry và lưu digest.

Build và push:

~~~bash
docker buildx build \
  --tag registry.example.com/lab/api:1.0.0 \
  --metadata-file build-v1.json \
  --push \
  .
~~~

Lặp lại với version 2.0.0 và lưu build-v2.json. Đọc digest từ metadata output theo schema Buildx của phiên bản đã pin, sau đó xác minh với:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/api:1.0.0
docker buildx imagetools inspect registry.example.com/lab/api:2.0.0
~~~

Release manifest nên ghi:

- Version.
- Full Git commit SHA.
- Image repository.
- Registry digest.
- Base image digest.
- Build timestamp và CI run ID.
- Test result.
- Provenance/SBOM reference nếu có.

Deploy và rollback bằng digest để tránh tag bị di chuyển sau khi đã kiểm thử.

## 21. Mở rộng: kiểm tra image đa nền tảng

Nếu ứng dụng phát hành cho AMD64 và ARM64, build index:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/lab/api:2.0.0 \
  --push \
  .
~~~

Kiểm tra index:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/api:2.0.0
~~~

Xác nhận có manifest cho từng platform. Chạy smoke test trên runner native tương ứng nếu có. QEMU có thể hỗ trợ thử nghiệm nhưng không thay thế hoàn toàn kiểm thử trên phần cứng đích.

Khi rollback, dùng index digest của release trước để runtime tự chọn manifest phù hợp với kiến trúc host.

## 22. Mở rộng: service có database hoặc volume

API trong lab không lưu dữ liệu persistent. Với service thật có database hoặc volume:

- Backup database bằng công cụ nhất quán của database.
- Kiểm tra restore trước maintenance.
- Dùng named volume hoặc storage ngoài container writable layer.
- Không dùng docker compose down -v như thao tác rollback thông thường.
- Kiểm tra migration có tương thích với phiên bản cũ không.
- Dùng expand-and-contract khi cần rolling deployment qua nhiều schema version.
- Chỉ ack message sau khi kết quả job được ghi bền vững theo semantics của queue.

Rollback image không tự rollback dữ liệu hoặc schema. Nếu version mới đã thực hiện migration không tương thích ngược, cần kế hoạch forward-fix hoặc phục hồi dữ liệu riêng.

## 23. Tiêu chí nghiệm thu lab

Lab đạt khi tất cả điều kiện sau được chứng minh bằng output:

| Nhóm | Tiêu chí |
|---|---|
| Baseline | Version 1.0.0 chạy và healthy |
| Build | Image 2.0.0 được tạo thành công |
| Upgrade | Container mới trả version 2.0.0 |
| Identity | Image ID của container khớp image 2.0.0 |
| Graceful shutdown | SIGTERM được nhận và log ghi nhận bắt đầu shutdown |
| Request drain | Request 12 giây hoàn tất trước stop timeout |
| Exit | Container dừng với exit code 0 và OOMKilled=false |
| Rollback | Container được recreate bằng image 1.0.0 |
| Verification | Version, health và image ID khớp baseline |
| Evidence | Change record ghi version, image ID, thời điểm và kết quả |

Nếu request bị ngắt, exit code khác 0 hoặc rollback chạy sai image ID, lab chưa đạt. Xác định nguyên nhân, khôi phục baseline rồi thực hiện lại.

## 24. Checklist vận hành

### Trước nâng cấp

- [ ] Ghi Engine version và host platform.
- [ ] Ghi application image tag và digest/ID hiện tại.
- [ ] Ghi base image reference và digest.
- [ ] Xác nhận cấu hình healthcheck và stop timeout.
- [ ] Xác nhận có artifact rollback.
- [ ] Kiểm tra backup/restore nếu workload có dữ liệu.
- [ ] Đặt maintenance window và tiêu chí dừng.

### Trong nâng cấp

- [ ] Build image mới từ source revision xác định.
- [ ] Scan và chạy test trên image mới.
- [ ] Ghi image ID/digest sau build.
- [ ] Drain traffic/job trước khi dừng instance cũ.
- [ ] Recreate service bằng image reference mới.
- [ ] Xác nhận version, health và logs.

### Trong graceful shutdown test

- [ ] Có request đang chạy trước khi gửi stop.
- [ ] Docker gửi SIGTERM.
- [ ] Readiness chuyển false.
- [ ] Ứng dụng ngừng nhận request mới.
- [ ] Request đang chạy hoàn tất trong deadline.
- [ ] Log ghi graceful shutdown complete.
- [ ] Container thoát trước stop timeout.

### Sau rollback

- [ ] Compose chọn lại image tag cũ.
- [ ] Container được recreate, không chỉ start container sai image.
- [ ] Version endpoint trả phiên bản cũ.
- [ ] Image ID/digest khớp baseline.
- [ ] Healthcheck healthy.
- [ ] Log không có lỗi khởi động.
- [ ] Dữ liệu persistent và schema vẫn tương thích.
- [ ] Change record có kết quả và lý do rollback.

## 25. Lỗi thường gặp và cách xử lý

**Sửa .env nhưng container vẫn chạy version cũ.** Thay đổi biến không tự cập nhật container đang chạy. Chạy Compose up với force-recreate để tạo container mới.

**Dùng docker compose restart sau khi build image mới.** Restart chạy lại container hiện có. Cần recreate để container sử dụng image reference mới.

**Image tag mới trỏ tới image cũ.** Kiểm tra build args, image tag và image ID bằng docker image inspect.

**Graceful shutdown luôn kết thúc bằng SIGKILL.** Stop timeout có thể quá ngắn, request bị treo hoặc signal không đến đúng PID 1. Kiểm tra Dockerfile exec form, init, app handler và deadline.

**Request đang chạy bị ngắt.** Xác nhận request đã bắt đầu trước docker stop, stop timeout đủ dài và server.close chờ request hiện tại.

**Healthcheck chuyển unhealthy khi shutdown.** Đây là hành vi dự kiến khi readiness false. Phân biệt trạng thái này với lỗi khởi động hoặc process crash.

**Exit code 137 bị kết luận ngay là OOM.** Đối chiếu State.OOMKilled, event, kernel log và thao tác stop. SIGKILL có thể đến từ nhiều nguồn.

**Rollback chọn sai image.** Kiểm tra .env, Compose resolved image, image ID và digest. Không dùng latest/stable làm artifact rollback.

**Không còn image cũ local.** Pull theo digest từ registry hoặc build lại từ source/release manifest đã xác minh.

**Rollback image nhưng dữ liệu không tương thích.** Kiểm tra schema migration, backup và kế hoạch phục hồi dữ liệu; image rollback không tự đảo ngược dữ liệu.

## 26. Câu hỏi đánh giá

1. Vì sao cần ghi image ID hoặc digest trước khi nâng cấp?
2. Docker compose restart khác docker compose up --force-recreate như thế nào?
3. Vai trò của STOPSIGNAL trong Dockerfile là gì?
4. Vì sao CMD exec form giúp ứng dụng nhận SIGTERM trực tiếp?
5. Readiness chuyển false có ý nghĩa gì khi ứng dụng bắt đầu shutdown?
6. Vì sao stop_grace_period phải lớn hơn thời gian drain request và cleanup?
7. Làm thế nào chứng minh request đang chạy đã hoàn tất trước khi container dừng?
8. Exit code 137 có đủ để kết luận OOM không? Cần kiểm tra thêm gì?
9. Vì sao rollback cần recreate container bằng image cũ thay vì chỉ start container đã dừng?
10. Tại sao tag có thể không đủ tin cậy cho production rollback?
11. Khi nào cần rollback cả schema hoặc dữ liệu chứ không chỉ image?
12. Những bằng chứng nào cần đính kèm change record sau khi lab hoàn tất?

## 27. Ghi nhớ

- Ghi baseline image ID/digest, version, container state và health trước khi nâng cấp.
- Build image mới với version rõ ràng, kiểm tra metadata và test trước khi deploy.
- Compose restart không thay image; dùng build/pull rồi recreate container.
- Docker stop gửi SIGTERM, chờ grace period và có thể gửi SIGKILL khi hết timeout.
- Ứng dụng cần ngừng nhận việc mới, drain request/job đang dở và cleanup trong deadline hữu hạn.
- Kiểm tra log, readiness, exit code và OOMKilled để phân biệt graceful exit với forced termination.
- Giữ image cũ làm artifact rollback và xác minh bằng image ID hoặc registry digest.
- Rollback phải kiểm tra lại version, health và image identity sau recreate.
- Với workload stateful, bảo toàn volume, backup và compatibility của database migration.
- Lưu change record để người khác có thể tái hiện quyết định nâng cấp, kiểm thử và rollback.
