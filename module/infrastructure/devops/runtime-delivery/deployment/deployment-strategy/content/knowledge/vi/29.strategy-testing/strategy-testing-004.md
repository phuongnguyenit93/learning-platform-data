# Giả lập khởi động chậm, lỗi readiness và lỗi chỉ xuất hiện dưới tải

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, kiểm thử chiến lược triển khai cần chứng minh hệ thống xử lý đúng cả khi phiên bản mới khởi động chậm, Pod không đạt readiness hoặc lỗi chỉ xuất hiện khi concurrency và lưu lượng tăng. Một rollout thành công về mặt controller chưa chắc đồng nghĩa ứng dụng phục vụ tốt: Pod có thể Ready nhưng trả lỗi khi tải cao; ngược lại, Pod khởi động chậm có thể làm rollout đứng lại dù code không có lỗi.

Bài học này hướng dẫn tạo các tình huống lỗi có chủ đích trong môi trường kiểm thử, quan sát cách Kubernetes và tầng routing phản ứng, so sánh Recreate, Rolling Update, Blue-Green và Canary, rồi xác định tiêu chí Go/Hold/Abort. Người học thực hành phân biệt startup probe, readiness probe và liveness probe; giả lập readiness flapping; tạo lỗi theo ngưỡng concurrency; chạy tải theo nhiều giai đoạn; và kiểm tra khả năng giữ traffic, chuyển traffic hoặc rollback.

## 1. Mục tiêu và phạm vi kiểm thử

Một bài kiểm thử chiến lược triển khai nên trả lời được:

1. Phiên bản mới mất bao lâu từ lúc Pod được tạo đến khi có thể nhận traffic?
2. Nếu startup chậm hơn dự kiến, workload cũ có tiếp tục phục vụ không?
3. Readiness thất bại liên tục hoặc chập chờn có khiến Pod bị loại khỏi endpoints đúng cách không?
4. Deployment có dừng mở rộng khi Pod mới chưa Available không?
5. Khi lỗi chỉ xuất hiện trên một mức concurrency hoặc một nhóm request, telemetry có phát hiện theo version không?
6. Mỗi chiến lược có giới hạn blast radius và hành vi phục hồi phù hợp không?
7. Quyết định promote, hold, abort hoặc rollback có dựa trên dữ liệu đủ mới và đủ mẫu không?

Phạm vi bài học tập trung vào kiểm thử hành vi rollout và quan sát runtime. Kiểm thử cần chạy trên namespace/cluster cô lập hoặc môi trường staging có tải và dữ liệu thử nghiệm. Các lỗi được tiêm vào phải có nút tắt, giới hạn thời gian và giới hạn tài nguyên để không ảnh hưởng workload ngoài phạm vi.

## 2. Ba loại probe và vai trò khác nhau

Kubernetes có ba loại probe thường dùng để đánh giá vòng đời container:

| Probe | Câu hỏi | Khi thất bại | Dùng để kiểm thử |
|---|---|---|---|
| `startupProbe` | Ứng dụng đã hoàn tất khởi tạo chưa? | Sau đủ lần thất bại liên tiếp, container bị restart | Startup chậm, init code, tải model/cache hoặc warm-up |
| `readinessProbe` | Pod hiện có thể nhận request mới không? | Pod chuyển NotReady và không được đưa vào Service endpoints sẵn sàng | Dependency tạm lỗi, connection pool chưa sẵn sàng, readiness flapping |
| `livenessProbe` | Process có còn hoạt động và có thể tự phục hồi không? | Container bị restart sau đủ lần thất bại | Deadlock hoặc process bị kẹt không tự hồi phục |

Readiness failure không tự restart container. Đây là điểm quan trọng khi giả lập lỗi: Pod có thể vẫn chạy nhưng tạm thời không nhận traffic. Liveness failure mới là cơ chế khiến kubelet restart container. Nếu dùng liveness để kiểm tra mọi dependency bên ngoài, một outage database có thể làm tất cả Pod restart đồng loạt và tạo thêm áp lực cho hệ thống.

Khi một container có `startupProbe`, kubelet chưa chạy readiness và liveness probe cho container đó cho đến khi startup probe thành công. Vì vậy startup probe giúp ứng dụng có đủ thời gian khởi tạo mà không bị liveness restart quá sớm.

## 3. Thiết kế probe phù hợp trước khi tiêm lỗi

Một cấu hình minh họa cho API có startup chậm tối đa khoảng hai phút:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: strategy-test-api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 420
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: strategy-test-api
  template:
    metadata:
      labels:
        app: strategy-test-api
        version: candidate
    spec:
      containers:
        - name: api
          image: registry.example.com/strategy-test-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

Với `periodSeconds: 5` và `failureThreshold: 30`, startup probe cho phép xấp xỉ 150 giây thất bại liên tiếp trước khi container bị restart; thời gian thực tế còn phụ thuộc timeout và thời điểm probe bắt đầu. `progressDeadlineSeconds` là khoảng không có tiến triển của Deployment, không phải thời hạn tổng của release và không tự rollback. Giá trị trong ví dụ cần được điều chỉnh theo startup p95/p99, thời gian schedule/image pull và `minReadySeconds`.

`minReadySeconds: 10` yêu cầu Pod duy trì Ready liên tục 10 giây trước khi Deployment tính là Available. Điều này giúp phát hiện Pod vừa Ready rồi lập tức flapping, nhưng cũng làm rollout chậm hơn.

### 3.1. Endpoint health nên có semantics rõ ràng

- `/startupz`: chỉ trả thành công khi phần khởi tạo bắt buộc đã hoàn tất.
- `/readyz`: trả thành công khi instance có thể nhận loại request mà Service đang route đến nó.
- `/livez`: kiểm tra process còn hoạt động và không bị deadlock; tránh phụ thuộc vào mọi dịch vụ bên ngoài.

Không nên để cả ba endpoint trả cùng một trạng thái tổng hợp. Nếu database tạm gián đoạn, readiness có thể cần trả fail để ngừng nhận request ghi; liveness vẫn nên pass nếu process có thể phục hồi khi database hoạt động lại.

## 4. Tạo fault có thể điều khiển trong môi trường kiểm thử

Để kiểm thử lặp lại được, fault nên được điều khiển qua biến môi trường hoặc cấu hình test riêng:

| Tham số kiểm thử | Hành vi | Điều cần quan sát |
|---|---|---|
| `STARTUP_DELAY_MS` | Trì hoãn trạng thái startup thành công | Thời gian Pod đến Ready và rollout progress |
| `READINESS_FAIL_AFTER_MS` | Sau một khoảng thời gian, readiness trả lỗi | Pod bị loại khỏi endpoints, rollout giữ hay dừng |
| `READINESS_FAIL_EVERY_N` | Cứ mỗi N lần probe thì readiness fail | Pod Ready/NotReady flapping và `minReadySeconds` |
| `LOAD_ERROR_THRESHOLD` | Khi concurrency vượt ngưỡng, request trả lỗi | Error rate theo version và concurrency |
| `WORK_DELAY_MS` | Kéo dài thời gian xử lý mỗi request | In-flight requests, latency và saturation |
| `RESPONSE_ERROR_RATE` | Tạo tỷ lệ lỗi xác định trong test | Độ nhạy của alert và quality gate |

Chỉ bật các tham số này trong test build hoặc namespace kiểm thử. Không đưa fault switch vào cấu hình production có thể bị kích hoạt tùy tiện. Nếu cần kiểm thử trên production-like environment, dùng cơ chế fault injection được phê duyệt, scope hẹp, TTL và kill switch.

### 4.1. Ví dụ test server nhỏ

Đoạn Node.js sau minh họa ba tình huống: startup chậm, readiness thất bại theo chu kỳ và lỗi request khi concurrency vượt ngưỡng. Đây là test harness đơn giản để chạy trong môi trường cô lập, không phải server production.

```javascript
const http = require("node:http");

const startedAt = Date.now();
const startupDelay = Number(process.env.STARTUP_DELAY_MS || 0);
const readinessFailAfter = Number(process.env.READINESS_FAIL_AFTER_MS || -1);
const readinessFailEvery = Number(process.env.READINESS_FAIL_EVERY_N || 0);
const loadErrorThreshold = Number(process.env.LOAD_ERROR_THRESHOLD || 0);
const workDelay = Number(process.env.WORK_DELAY_MS || 100);

let readinessChecks = 0;
let inFlight = 0;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const server = http.createServer(async (req, res) => {
  const elapsed = Date.now() - startedAt;

  if (req.url === "/startupz") {
    res.writeHead(elapsed >= startupDelay ? 200 : 503);
    return res.end(elapsed >= startupDelay ? "started" : "starting");
  }

  if (req.url === "/livez") {
    res.writeHead(200);
    return res.end("alive");
  }

  if (req.url === "/readyz") {
    readinessChecks += 1;
    const failedByTime = readinessFailAfter >= 0 && elapsed >= readinessFailAfter;
    const cyclePosition = readinessFailEvery > 0
      ? (readinessChecks - 1) % readinessFailEvery
      : -1;
    const failedByCycle = readinessFailEvery >= 2 && cyclePosition < 2;
    const ready = elapsed >= startupDelay && !failedByTime && !failedByCycle;
    res.writeHead(ready ? 200 : 503);
    return res.end(ready ? "ready" : "not-ready");
  }

  if (req.url === "/work") {
    inFlight += 1;
    const concurrencyAtStart = inFlight;
    await sleep(workDelay);
    const overloaded = loadErrorThreshold > 0 && concurrencyAtStart > loadErrorThreshold;
    inFlight -= 1;
    res.writeHead(overloaded ? 503 : 200, { "content-type": "application/json" });
    return res.end(JSON.stringify({
      outcome: overloaded ? "overloaded" : "ok",
      concurrencyAtStart
    }));
  }

  res.writeHead(404);
  res.end("not-found");
});

server.listen(8080, "0.0.0.0");
```

Ví dụ: đặt `STARTUP_DELAY_MS=90000` để mô phỏng khởi động 90 giây; đặt `READINESS_FAIL_EVERY_N=4` để hai probe đầu của mỗi chu kỳ bốn lần thất bại liên tiếp rồi hai lần tiếp theo thành công, qua đó kiểm tra readiness flapping với `failureThreshold: 2`; đặt `LOAD_ERROR_THRESHOLD=20` và tăng tải vượt 20 request đồng thời để tạo lỗi 503. Trong test thật, ghi thêm version/build ID và caller group vào response/log để phân tích đúng phiên bản.

## 5. Kịch bản A: giả lập startup chậm

### 5.1. Cách tạo tình huống

Tạo candidate version có startup delay tăng dần, ví dụ 30, 60, 90 và 150 giây. Có thể mô phỏng bằng init code, tải dữ liệu thử nghiệm hoặc biến `STARTUP_DELAY_MS` của test harness.

Chạy thử với nhiều mức:

1. Startup nhanh hơn ngân sách probe.
2. Startup gần bằng ngân sách probe.
3. Startup vượt startup probe budget.
4. Startup thay đổi giữa các Pod để kiểm tra trường hợp cold cache hoặc node mới.

### 5.2. Tín hiệu cần thu thập

- Thời điểm Pod được tạo, schedule, image pull xong và container start.
- Thời gian startup probe thành công lần đầu.
- Thời gian readiness thành công lần đầu.
- Thời điểm Pod được tính Available sau `minReadySeconds`.
- `updatedReplicas`, `readyReplicas`, `availableReplicas` và condition Progressing.
- Số Pod cũ còn phục vụ và request success rate trong thời gian chờ.

### 5.3. Kết quả mong đợi

Nếu startup nằm trong budget, startup probe tiếp tục kiểm tra và container không bị restart chỉ vì ứng dụng cần thời gian khởi tạo. Khi startup probe pass, readiness/liveness mới bắt đầu.

Nếu startup vượt budget, startup probe có thể thất bại đủ ngưỡng và kubelet restart container. Deployment có thể không có tiến triển và cuối cùng báo `ProgressDeadlineExceeded`. Điều này không tự động rollback; pipeline cần ghi nhận trạng thái và quyết định Hold/Abort theo policy.

## 6. Kịch bản B: giả lập readiness failure và flapping

### 6.1. Readiness fail liên tục

Cho `/readyz` trả 503 sau khi startup hoàn tất. Container vẫn chạy và `/livez` vẫn trả 200.

Quan sát:

- Pod chuyển NotReady.
- EndpointSlice/Service không còn xem Pod là endpoint sẵn sàng cho traffic mới.
- Deployment không tính Pod đó là Available.
- Rolling Update không nên tiếp tục giảm Pod cũ nếu giới hạn `maxUnavailable` yêu cầu giữ đủ availability.
- Nếu không có Pod candidate Available trong thời gian dài, rollout có thể stalled.

### 6.2. Readiness flapping

Cho readiness pass/fail luân phiên, ví dụ mỗi lần probe thứ tư fail. Đây là cách kiểm tra một Pod có lúc nhận traffic rồi lại bị rút khỏi endpoints.

Quan sát:

- Số lần chuyển Ready/NotReady.
- Thời gian Pod duy trì Ready liên tục.
- Ảnh hưởng của `minReadySeconds` đến Available replicas.
- Request đang xử lý có bị gián đoạn khi endpoint bị loại không.
- Traffic có bị dồn sang Pod khác và gây tăng concurrency không.

Readiness probe có `failureThreshold` và `periodSeconds` giúp tránh phản ứng với một lần lỗi đơn lẻ. Tuy nhiên, tăng threshold quá cao có thể khiến Pod lỗi vẫn tiếp tục nhận traffic trong thời gian dài; giảm quá thấp có thể làm Pod flapping do một spike ngắn.

### 6.3. Kiểm tra liveness độc lập

Trong kịch bản readiness fail, `/livez` vẫn pass để chứng minh container không cần restart. Sau đó tạo một kịch bản deadlock riêng để xác minh liveness restart đúng lúc.

Không dùng cùng một endpoint readiness phụ thuộc database làm liveness. Nếu database outage kéo dài, liveness sẽ restart mọi Pod và có thể làm recovery chậm hơn.

## 7. Kịch bản C: lỗi chỉ xuất hiện dưới tải

Một phiên bản có thể vượt qua smoke test và readiness probe nhưng thất bại khi concurrency tăng. Các nguyên nhân thường gặp:

- Race condition hoặc shared mutable state.
- Connection pool cạn hoặc mở connection quá nhanh.
- CPU throttling, memory pressure hoặc OOM.
- Lock contention, thread/worker pool cạn.
- Queue backlog và timeout ở downstream.
- Rate limit của API bên ngoài.
- Payload lớn hoặc một caller group có workload khác biệt.
- Retry storm, duplicate side effect hoặc idempotency lỗi.

### 7.1. Các profile tải

| Profile | Cách chạy | Điều muốn phát hiện |
|---|---|---|
| Baseline | Tải bình thường trong một cửa sổ ổn định | Mốc error rate/latency và resource usage |
| Ramp-up | Tăng concurrency từng bậc | Ngưỡng bắt đầu tăng lỗi/latency |
| Spike | Tăng tải nhanh lên nhiều lần baseline | Khả năng chịu burst và autoscaling delay |
| Sustained | Giữ tải cao đủ lâu | Leak, pool exhaustion, queue accumulation và throttling |
| Soak | Giữ tải trung bình trong thời gian dài | Memory leak, connection leak, latency drift |
| Mixed workload | Trộn request nhẹ/nặng và nhiều caller group | Regression chỉ xuất hiện ở payload/route cụ thể |
| Recovery | Giảm tải sau spike | Khả năng drain queue và phục hồi latency/error rate |

### 7.2. Định nghĩa ngưỡng lỗi có chủ đích

Với test harness, đặt `LOAD_ERROR_THRESHOLD=20` và `WORK_DELAY_MS=500`. Khi số request đang xử lý vượt 20, request mới có thể nhận 503. Chạy tải lần lượt ở concurrency 5, 10, 20, 25 và 40 để xác định:

- Mức concurrency bắt đầu có lỗi.
- Error rate theo version.
- p50/p95/p99 duration.
- In-flight request và queue depth.
- CPU/memory, throttling và connection pool.
- Thời gian hệ thống trở lại baseline sau khi giảm tải.

Không chỉ kiểm tra tỷ lệ lỗi. Một workload có thể trả 200 nhưng latency tăng lên vài giây, hoặc trả lỗi ít nhưng làm backlog tăng liên tục.

### 7.3. K6 smoke/load test minh họa

Ví dụ script k6 đơn giản để tăng VU và gắn tag caller group:

```javascript
import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const failed = new Rate("request_failed");
const duration = new Trend("request_duration_ms", true);

export const options = {
  stages: [
    { duration: "1m", target: 5 },
    { duration: "2m", target: 10 },
    { duration: "2m", target: 20 },
    { duration: "2m", target: 40 },
    { duration: "1m", target: 0 }
  ],
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<800"]
  }
};

export default function () {
  const callerGroup = __ENV.CALLER_GROUP || "test-client";
  const version = __ENV.TEST_VERSION || "candidate";
  const response = http.get(`${__ENV.BASE_URL}/work`, {
    tags: { caller_group: callerGroup, test_version: version }
  });
  const ok = check(response, { "status is 200": (r) => r.status === 200 });
  failed.add(!ok, { caller_group: callerGroup, test_version: version });
  duration.add(response.timings.duration, {
    caller_group: callerGroup,
    test_version: version
  });
  sleep(0.1);
}
```

Đây là script minh họa; `BASE_URL` phải trỏ đến endpoint kiểm thử và ngưỡng cần điều chỉnh theo SLO. Với bài load test so sánh stable/candidate, hãy chạy hai nhóm trong cùng thời gian và giữ workload mix tương đương. Tag `test_version` của load generator chỉ là nhãn kịch bản; version thực thi phải được xác minh từ response header/log/telemetry của server.

## 8. Ma trận kiểm thử theo chiến lược triển khai

| Tình huống | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Startup chậm | Workload cũ đã dừng; có thể tạo downtime đến khi bản mới Ready | Pod cũ tiếp tục phục vụ nếu `maxUnavailable` và capacity được cấu hình phù hợp; rollout chờ Pod mới | Green khởi động chậm nhưng Blue vẫn phục vụ trước cutover | Candidate chưa Ready thì chưa nên nhận traffic; stable tiếp tục phục vụ |
| Readiness fail | Service có thể không có endpoint cho đến khi bản mới Ready | Pod candidate không Available; controller giữ rollout ở checkpoint | Không chuyển route sang Green khi readiness chưa đạt | Không tăng weight; giữ candidate ở 0% hoặc mức an toàn theo thiết kế |
| Readiness flapping | Có thể kéo dài downtime/khởi động lại quy trình phục vụ | `minReadySeconds` và probe threshold có thể ngăn promote sớm; rollout có thể stalled | Chặn cutover nếu Green không ổn định đủ lâu | Phân tích theo candidate; giữ hoặc abort nếu endpoints flapping |
| Lỗi chỉ dưới tải | Chỉ phát hiện sau khi mở traffic; blast radius có thể lớn | Mixed version nhận tải; phải tách metric theo version | Có thể test Green bằng synthetic/pre-cutover traffic; sau switch cần route back nếu tương thích | Giới hạn blast radius bằng weight nhỏ và tăng dần |
| Rollback | Phải khởi động lại revision cũ; có thể kéo dài downtime | Đưa Deployment về revision trước nếu dữ liệu tương thích | Chuyển route về Blue nếu Blue vẫn tương thích với trạng thái hiện tại | Đưa candidate weight về 0 nếu side effect/dữ liệu cho phép |

Không chiến lược nào tự phát hiện mọi lỗi. Probe đánh giá khả năng của Pod; load test và telemetry đánh giá hành vi ứng dụng; traffic controller quyết định exposure. Cần kết hợp cả ba.

## 9. Kiểm thử Recreate

Recreate scale workload cũ xuống trước khi đưa phiên bản mới lên. Đây là chiến lược dễ quan sát nhưng có khoảng gián đoạn dịch vụ.

Thực hành:

1. Ghi baseline request rate, error rate, latency và số endpoint Ready.
2. Bắt đầu rollout Recreate với candidate có startup delay 60–90 giây.
3. Ghi thời điểm Pod cũ kết thúc, endpoint cuối cùng bị gỡ và Pod mới Ready.
4. Gửi synthetic traffic liên tục trong toàn bộ cửa sổ để đo downtime thực tế.
5. Lặp lại với readiness fail và lỗi dưới tải.
6. Kiểm tra rollback có phải khởi động lại bản cũ và mất thêm thời gian hay không.

Kết quả mong đợi: downtime quan sát được phản ánh thời gian không có endpoint phục vụ, không chỉ thời gian container startup. Nếu yêu cầu không downtime, Recreate cần có maintenance window hoặc cơ chế chuyển traffic ngoài Deployment.

## 10. Kiểm thử Rolling Update

Rolling Update thay Pod theo batch. Nó phù hợp khi old/new version có thể chạy đồng thời và capacity đủ cho surge.

Thực hành:

1. Đặt `maxUnavailable: 0`, `maxSurge: 1` để ưu tiên giữ Pod cũ Available.
2. Tạo candidate khởi động chậm; quan sát Pod cũ vẫn phục vụ trong lúc Pod mới startup.
3. Tạo readiness failure; xác minh Pod mới không được tính Available và rollout không giảm Pod cũ ngoài giới hạn.
4. Bật readiness flapping; kiểm tra `minReadySeconds` và condition Progressing.
5. Chạy load test khi old/new cùng tồn tại; so sánh lỗi theo label version.
6. Thử lỗi candidate chỉ ở concurrency cao; xác minh rollout dừng hoặc rollback theo policy.

Chú ý: `maxUnavailable: 0` có thể khiến rollout không tiến triển nếu không đủ capacity cho Pod surge. Đây là kết quả hữu ích của bài test: nó cho thấy cần capacity headroom hoặc điều chỉnh batch, không phải lý do để xóa readiness check.

## 11. Kiểm thử Blue-Green

Blue là môi trường đang phục vụ; Green là môi trường chứa phiên bản mới. Hai môi trường thường cần chạy song song nên tiêu thụ thêm tài nguyên.

Thực hành:

1. Giữ Blue nhận 100% traffic.
2. Khởi động Green với startup delay và readiness probe tương tự production.
3. Khi Green Ready, chạy smoke test và synthetic load trực tiếp vào Green qua route nội bộ.
4. Tiêm lỗi readiness; xác minh router không chuyển traffic sang Green.
5. Chạy tải tăng dần vào Green để tìm concurrency threshold và lỗi downstream.
6. Chỉ cutover khi Green đạt gate; ghi desired route và observed traffic.
7. Nếu lỗi xuất hiện sau cutover, thử chuyển về Blue và xác minh schema/session/data compatibility.

Blue-Green chỉ giúp switch traffic nhanh khi Blue vẫn có thể xử lý trạng thái dữ liệu hiện tại. Nếu Green đã ghi schema hoặc event mà Blue không hiểu, route back có thể gây lỗi dù Blue vẫn chạy.

## 12. Kiểm thử Canary

Canary đưa một phần traffic đến candidate trước khi mở rộng. Đây là chiến lược hữu ích để phát hiện lỗi chỉ xuất hiện ở một version hoặc caller group, miễn là telemetry có thể phân biệt stable/candidate.

Thực hành:

1. Bắt đầu candidate ở 1–5% traffic hoặc một cohort kiểm thử.
2. Xác minh executed version và observed traffic share thực tế.
3. Chạy đủ request để candidate có sample đại diện, gồm caller group và payload class quan trọng.
4. Theo dõi readiness, error rate, p95/p99, throttling, saturation và business metric.
5. Tăng weight theo checkpoint chỉ khi freshness và sample adequacy đạt.
6. Khi lỗi chỉ xuất hiện dưới tải, giữ weight hoặc abort theo hard guardrail.
7. Khi readiness flapping, không promote chỉ vì một cửa sổ ngắn có nhiều request thành công.

Ví dụ lịch tăng weight: 1% → 5% → 10% → 25% → 50% → 100%. Mỗi bước cần cửa sổ quan sát riêng; thời gian cửa sổ phụ thuộc traffic và mức rủi ro, không dùng một con số cố định cho mọi service.

## 13. Thiết kế phép đo và tiêu chí Go/Hold/Abort

Trước khi chạy test, xác định baseline và ngưỡng:

| Nhóm đo | Metric | Ví dụ tiêu chí |
|---|---|---|
| Startup | Time to container started, startup probe success, time to Ready | p95 startup nằm trong budget; không restart loop |
| Availability | Ready/Available replicas, endpoint count, request success | Không thấp hơn availability floor đã đặt |
| Errors | 5xx, timeout, application exception, throttle | Candidate không vượt error delta hard threshold |
| Latency | p50/p95/p99, end-to-end duration | p95 regression trong giới hạn SLO; p99 không có tail spike nghiêm trọng |
| Capacity | CPU/memory, throttling, OOM, concurrency, connection pool | Không chạm saturation kéo dài hoặc tạo OOM |
| Dependency | DB errors, queue age, downstream latency | Không làm downstream vượt guardrail |
| Data quality | Version/caller labels, ingestion lag, sample count | Đủ mới, đủ nhãn và đủ mẫu để so sánh |
| Business | Payment success, order completion, duplicate, reconciliation | Không vi phạm hard business invariant |

Quyết định:

- **GO/PROMOTE:** startup/readiness ổn định, đủ capacity, error/latency/business guardrail đạt và dữ liệu phân tích đủ tin cậy.
- **HOLD:** Pod chưa Ready, metric đến chậm, sample chưa đủ hoặc cần thêm thời gian quan sát; giữ exposure hiện tại.
- **ABORT:** hard guardrail bị vi phạm, data corruption, authorization/payment failure nghiêm trọng hoặc candidate gây outage.
- **ROLLBACK:** chỉ khi phiên bản cũ tương thích với schema, message, session và side effect đã phát sinh.
- **ROLL-FORWARD:** nếu quay lui không an toàn, giới hạn blast radius và phát hành bản sửa tương thích với trạng thái hiện tại.

Không dùng `no data` như `0% error`. Khi không có request, không có version label hoặc telemetry stale, kết quả phải là Insufficient Data.

## 14. Quan sát và truy vấn trong Kubernetes

Các lệnh sau giúp kiểm tra trạng thái rollout và probe:

```bash
kubectl rollout status deployment/strategy-test-api --timeout=8m
kubectl get deployment strategy-test-api -o wide
kubectl describe deployment strategy-test-api
kubectl get rs -l app=strategy-test-api -o wide
kubectl get pods -l app=strategy-test-api -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c api
kubectl logs <pod-name> -c api --previous
kubectl get endpointslices -l kubernetes.io/service-name=strategy-test-api
kubectl get events --sort-by=.lastTimestamp
```

Khi kiểm tra readiness, xem cả Pod condition và EndpointSlice. Pod NotReady cần được phản ánh trong danh sách endpoint sẵn sàng của Service. EndpointSlice có thể chứa endpoint với condition `ready`/`serving`/`terminating`; cách hiển thị tùy phiên bản Kubernetes và trạng thái Pod.

Khi `kubectl rollout status --timeout` hết hạn, đó là timeout của client đang chờ; Deployment vẫn có thể tiếp tục. Đọc `Progressing` condition và `ProgressDeadlineExceeded` để phân biệt rollout stalled với lệnh CLI dừng chờ.

## 15. Những lỗi thiết kế test thường gặp

- **Chỉ kiểm tra Pod Ready:** bỏ sót lỗi chỉ xuất hiện dưới tải hoặc ở một route.
- **Dùng readiness làm liveness:** dependency chậm khiến container restart hàng loạt.
- **Startup budget quá ngắn:** ứng dụng khởi động hợp lệ nhưng bị restart trước khi sẵn sàng.
- **Startup budget quá dài:** lỗi khởi động thực sự mất nhiều thời gian mới bị phát hiện.
- **Không gắn version vào telemetry:** không biết lỗi thuộc stable hay candidate.
- **Chỉ xem error rate tổng:** lỗi của caller group nhỏ bị traffic lớn che khuất.
- **Chỉ chạy load test một mức:** không tìm được ngưỡng concurrency bắt đầu lỗi.
- **Không kiểm tra recovery:** giảm tải rồi nhưng queue/backlog hoặc connection pool không hồi phục.
- **Promote khi sample chưa đủ:** một cửa sổ ít request không chứng minh candidate an toàn.
- **Rollback không kiểm tra tương thích:** binary cũ có thể không đọc được dữ liệu hoặc side effect mới.
- **Tiêm lỗi không có TTL/kill switch:** fault còn bật sau khi test kết thúc.

## 16. Ví dụ thực hành tổng hợp: readiness flapping và lỗi concurrency ở candidate

Giả sử service `checkout-api` có stable version `1.8.4` và candidate `1.9.0`. Candidate có startup delay 60 giây, readiness fail mỗi lần probe thứ năm và trả 503 khi concurrency vượt 30 request. Bài test dùng 4 Pod stable, `maxSurge: 1`, `maxUnavailable: 0`.

**Bước 1 — Baseline.** Chạy tải 10 VU trong 5 phút, lưu request rate, error rate, p95/p99, CPU/memory và EndpointSlice. Xác minh mọi request được gắn version.

**Bước 2 — Startup chậm.** Bắt đầu rollout candidate. Ghi thời gian từ Pod creation đến startup probe pass, readiness pass và Available. Stable tiếp tục nhận traffic trong khi candidate khởi động.

**Bước 3 — Readiness flapping.** Khi candidate bắt đầu fail readiness theo chu kỳ, quan sát Pod NotReady và endpoint bị rút khỏi Service. Deployment không nên giảm stable replicas khi chưa có candidate Available đủ điều kiện.

**Bước 4 — Giữ rollout.** Nếu candidate không duy trì Ready đủ `minReadySeconds`, không promote batch tiếp theo. Đọc probe events, readiness transition và condition Progressing.

**Bước 5 — Tải tăng.** Khi readiness ổn định, route 5% traffic đến candidate rồi tăng concurrency từ 10 lên 20, 30 và 40. Tại mức trên 30, candidate bắt đầu trả 503. Dashboard phải cho thấy lỗi theo version `1.9.0`, không chỉ error rate toàn service.

**Bước 6 — Quyết định.** Giữ hoặc đưa candidate weight về 0 theo policy; thu thập trace, concurrency và error class. Không tăng traffic để cố đạt sample size sau khi hard error threshold đã bị vi phạm.

**Bước 7 — Sửa và chạy lại.** Điều chỉnh connection pool/concurrency handling hoặc code path gây lỗi, tạo candidate mới và lặp lại test startup, readiness, ramp-up, sustained và recovery.

**Bước 8 — Xác minh cuối.** Chỉ promote khi candidate giữ Ready ổn định, error/latency đạt guardrail ở các mức tải mục tiêu, không gây downstream saturation và có đủ dữ liệu theo route/caller group quan trọng.

## 17. Checklist kiểm thử chiến lược triển khai

### Chuẩn bị

- [ ] Chạy trong namespace/cluster và dataset kiểm thử có giới hạn.
- [ ] Xác định stable/candidate bằng version hoặc artifact digest bất biến.
- [ ] Có baseline request rate, error rate, latency và resource usage.
- [ ] Probe startup/readiness/liveness có semantics riêng và ngưỡng được giải thích.
- [ ] Fault injection có cấu hình, TTL và kill switch.
- [ ] Có traffic generator và caller group/payload class đại diện.

### Startup và readiness

- [ ] Đo thời gian startup đến lần đầu startup probe pass.
- [ ] Đo thời gian từ startup đến Ready và Available.
- [ ] Kiểm tra startup chậm dưới budget và vượt budget.
- [ ] Kiểm tra readiness fail liên tục và readiness flapping.
- [ ] Xác minh Pod NotReady bị loại khỏi endpoints nhận traffic mới.
- [ ] Xác minh readiness fail không restart container.
- [ ] Kiểm tra liveness failure riêng và xác minh restart đúng dự kiến.
- [ ] Kiểm tra `minReadySeconds` và progress deadline.

### Load và rollout

- [ ] Chạy baseline, ramp-up, spike, sustained, soak, mixed workload và recovery.
- [ ] Tìm concurrency threshold bắt đầu phát sinh lỗi.
- [ ] Theo dõi p50/p95/p99, 5xx, timeout, throttle, CPU/memory và downstream.
- [ ] Phân tích metric theo version, route, region và caller group.
- [ ] Thử Recreate, Rolling Update, Blue-Green và Canary với cùng fault profile.
- [ ] Ghi desired traffic và observed traffic share.
- [ ] Xác minh hold/abort/rollback hoặc roll-forward theo guardrail.

### Kết thúc

- [ ] Tắt fault injection và xác minh cấu hình test đã được gỡ.
- [ ] Xác minh queue, connection pool và resource usage trở về baseline.
- [ ] Lưu timeline, artifact, test profile, metric window và decision record.
- [ ] Ghi rõ giới hạn test, sample count và các trường hợp chưa được kiểm tra.
- [ ] Chỉ kết luận chiến lược đạt khi cả controller state, traffic behavior và business metrics đều phù hợp.

Giả lập startup chậm, readiness failure và lỗi chỉ xuất hiện dưới tải giúp kiểm chứng những khoảng trống mà smoke test thông thường không phát hiện. Hãy tạo fault có thể điều khiển, tách biệt startup/readiness/liveness, tăng tải theo từng bậc và gắn mọi kết quả với version thực thi. So sánh cách Recreate, Rolling Update, Blue-Green và Canary giới hạn ảnh hưởng; chỉ promote khi Pod ổn định, traffic thực tế đúng kế hoạch, dữ liệu quan sát đủ tin cậy và các guardrail kỹ thuật lẫn nghiệp vụ đều đạt.
