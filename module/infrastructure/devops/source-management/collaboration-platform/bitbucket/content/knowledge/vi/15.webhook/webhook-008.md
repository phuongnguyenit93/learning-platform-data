# Kiểm thử webhook khi phát triển và khi triển khai tích hợp

Webhook giúp Bitbucket gửi thông báo đến một ứng dụng khác ngay khi có sự kiện như **push commit**, **tạo pull request**, **approve PR** hoặc **merge PR**. Ví dụ, nhóm có thể dùng webhook để đánh thức một hệ thống CI bên ngoài, gửi thông báo review lên kênh nội bộ, cập nhật dashboard hoặc khởi động quy trình triển khai **sau khi đủ điều kiện**. Tuy nhiên, “đã cấu hình URL” không có nghĩa luồng tích hợp hoạt động: kết nối mạng có thể hỏng, chữ ký sai, payload khác dự kiến, xử lý quá chậm, hoặc cùng một event bị gửi lại khiến công việc chạy hai lần.

Bài học thuộc chương **Webhook** của mô-đun **COLLABORATION_BITBUCKET**. Người học kết hợp kiểm thử webhook với workspace, repository Git, quyền truy cập, branch, pull request/code review, merge checks, Bitbucket Pipelines, runner và bảo mật để kiểm soát những thay đổi mã và hoạt động phát hành theo nhóm.

> **Nguyên tắc chính:** Kiểm thử webhook phải xác nhận **cả đường truyền HTTP lẫn tác động nghiệp vụ**, không chỉ nhận mã `200`. Trong **Bitbucket Cloud**, dùng **View requests → Enable history** và phát sinh **sự kiện thật** trên repository thử để kiểm tra end-to-end. **Bitbucket Data Center** có thêm **Test connection**, nhưng kiểm tra kết nối chưa thay thế việc thử push/PR thực tế. Mọi webhook nhận từ ngoài phải được xác thực chữ ký và xử lý an toàn trước khi gọi CI hoặc triển khai.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích vai trò của **webhook**, **event**, **HTTP endpoint**, **payload**, **secret**, **request history** và **receiver**.
2. Tạo một webhook thử trên **Bitbucket Cloud** với URL, secret và tập triggers tối thiểu.
3. Dựng receiver cục bộ có **kiểm tra HMAC SHA-256 trên raw request body**, giới hạn payload và phản hồi nhanh.
4. Kiểm thử ở **ba cấp**: gọi HTTP giả lập, trigger Bitbucket thật và xác minh tác động cuối.
5. Đọc **View requests/Request details** trên Cloud và **Event log/Test connection** trên Data Center.
6. Giải thích timeout **10 giây**, retry **5xx tối đa hai lần thêm**, giới hạn payload **256 KB** của Cloud và hệ quả đối với thiết kế idempotent.
7. Chẩn đoán lỗi **TLS, DNS, firewall, 401/403/404/429/5xx, timeout, HMAC, thiếu trigger và payload**.
8. Triển khai tích hợp qua môi trường dev → staging → production với secret, quyền, giám sát, rollback và kiểm tra CI/CD.

## 2. Webhook là gì và quá trình gửi diễn ra thế nào?

Webhook là một **HTTP callback**: khi sự kiện thỏa điều kiện xảy ra trên repository, Bitbucket gửi **HTTP POST** chứa dữ liệu JSON tới URL đã cấu hình. Dịch vụ nhận yêu cầu gọi là **receiver** hoặc **webhook consumer**.

Một cấu hình webhook thường gồm:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| **Subject** | Repository `shop-team/checkout-api` | Nguồn sinh sự kiện |
| **Event trigger** | `repo:push`, `pullrequest:created` | Những sự kiện cần gửi |
| **URL** | `https://hooks.example.org/bitbucket/events` | Endpoint nhận HTTP POST |
| **Secret** | Giá trị ngẫu nhiên, lưu trong secret manager | Xác thực HMAC payload |
| **Active** | Bật | Cho phép gửi; có thể tắt khi dừng tích hợp |
| **HTTPS/TLS** | Certificate tin cậy, hostname hợp lệ | Bảo vệ dữ liệu trên đường truyền |
| **Receiver** | API/worker do nhóm vận hành | Kiểm tra, ghi nhận và xử lý event |
| **Observability** | Request history, log/metric/trace | Điều tra nguyên nhân lỗi |

### Chuỗi xử lý

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket
    participant H as Receiver HTTPS
    participant Q as Durable Queue
    participant W as Integration Worker
    participant C as CI / Bot / Jira
    D->>B: Push hoặc mở/merge PR
    B->>H: POST JSON + X-Event-Key + X-Hub-Signature
    H->>H: Verify HMAC, giới hạn size, check event/repository
    H->>Q: Ghi event + khóa idempotency bền vững
    H-->>B: HTTP 2xx nhanh
    Q->>W: Job đã được xác thực
    W->>C: Kích hoạt thao tác theo policy
    C-->>W: Kết quả xử lý
    W->>W: Log, retry nội bộ, trạng thái hoàn thành
~~~

Đây là kiến trúc **production gợi ý**, không phải chức năng tự động của Bitbucket. Bitbucket chịu trách nhiệm **gửi request**; hệ thống nhận chịu trách nhiệm **kiểm tra và xử lý chính xác một cách an toàn**. Mã `200` hay `202` chỉ nói receiver đã chấp nhận HTTP request; không bảo đảm một công việc bất đồng bộ phía sau đã hoàn tất.

### Webhook khác gì REST API, Pipelines và polling?

| Cơ chế | Ai bắt đầu? | Mục đích | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Webhook** | Bitbucket gửi sau event | Thông báo ứng dụng bên ngoài | Có thể gửi trùng, thiếu/đến chậm; receiver phải bảo mật |
| **Bitbucket REST API** | Ứng dụng chủ động gọi | Truy vấn dữ liệu/kiểm tra trạng thái hiện tại | Cần auth, scopes, xử lý rate limit |
| **Bitbucket Pipelines** | Trigger CI/CD trên Bitbucket Cloud | Chạy build/test/deploy | Cấu hình trong `bitbucket-pipelines.yml`; webhook không thay thế pipeline |
| **Polling** | Ứng dụng định kỳ truy vấn | Đồng bộ dữ liệu hoặc bù sự kiện bị bỏ lỡ | Tốn request, độ trễ và cần checkpoint |

Đối với hành động quan trọng, receiver thường **nhận sự kiện bằng webhook, rồi đọc lại trạng thái hiện tại bằng API** trước khi thực thi. Ví dụ nhận event `pullrequest:fulfilled` chỉ là tín hiệu PR vừa merge; nếu chuẩn bị deploy production, vẫn phải kiểm tra môi trường, quyền, artifact và trạng thái release.

## 3. Bitbucket Cloud và Data Center: không dùng lẫn giao diện

| Nội dung | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Cấp cấu hình phổ biến | Webhook tại **repository** | Webhook tại **project hoặc repository** |
| Đường dẫn GUI | Repository → **More actions (…) → Settings → Webhooks** | **Project settings → Webhooks** hoặc **Repository settings → Webhooks** |
| Test connectivity trong GUI | Dùng **sự kiện thật** và **View requests** theo hướng dẫn Cloud; không giả định có nút Test connection | Có nút **Test connection** khi tạo/sửa webhook |
| Xem lịch sử | **View requests → Enable history → Load new requests → View details** | **View details/Event log** ở trang Webhooks |
| Event header Cloud | `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` | Event schema/header khác theo phiên bản instance |
| Ký request | `X-Hub-Signature` khi có Secret | HMAC khi cấu hình Secret, theo cấu hình Data Center |
| Số webhook | Cloud cho phép **tối đa 50 webhook/repository** theo tài liệu | Phụ thuộc cấu hình/tài nguyên instance |
| Mạng tới receiver | Từ hạ tầng Atlassian Cloud đến URL | Từ hạ tầng Bitbucket do tổ chức vận hành |
| Khả năng project inheritance | Không áp nguyên quy trình project webhook của Data Center | Project webhook áp dụng cho repositories con |
| Cơ chế quá tải | Timeout/retry Cloud được tài liệu hóa | **Circuit breaking**, giới hạn concurrent deliveries có thể cấu hình |

**Không copy URL, payload parser hoặc mã sự kiện Data Center sang Cloud** mà chưa đối chiếu. Các tên event như `repo:push` và `pullrequest:fulfilled` là tên **Cloud**. Data Center có thể dùng tên event khác, chẳng hạn `repo:refs_changed` hoặc `pr:merged` trong những payload/API của instance.

## 4. Trước khi kiểm thử: thiết kế một kế hoạch nhỏ, an toàn

### 4.1. Chọn phạm vi thử nghiệm

Giả sử nhóm có:

~~~text
Bitbucket Cloud workspace : shop-team
Repository thử            : checkout-webhook-lab
Nhánh thử                 : feature/HOOK-81-test-events
Receiver dev              : https://<tunnel-host>/hooks/bitbucket
Receiver staging          : https://hooks-staging.example.org/bitbucket/events
Receiver production       : https://hooks.example.org/bitbucket/events
Các sự kiện thử           : repo:push, pullrequest:created, pullrequest:fulfilled
Hành động downstream      : chỉ ghi log hoặc thông báo vào kênh test
~~~

Các host là **minh họa**, không phải dịch vụ đang hoạt động. Không dùng repository phát hành production để thử nghiệm event merge, force push hoặc token với quyền rộng.

### 4.2. Quyền và công cụ cần có

- **Repository admin trên Cloud** để tạo/sửa webhook trong repository; người chỉ có Read/Write chưa chắc được thay cấu hình.
- Quyền tạo branch/push/PR trên **repository thử** để kích hoạt sự kiện.
- Môi trường chạy receiver (Node.js, Python, Go hoặc framework khác) có thể nhận HTTP POST.
- Một **địa chỉ HTTPS có thể truy cập từ phía Bitbucket**. `localhost` của laptop thường **không thể** được Bitbucket Cloud gọi trực tiếp.
- **Secret** ngẫu nhiên chỉ tồn tại trong kho bí mật hoặc biến môi trường; phải dùng **cùng giá trị** ở Bitbucket và receiver.
- Công cụ xem log ứng dụng/CI và quyền đọc **Request history**.
- Một kênh thông báo hoặc API sandbox, không phải bot được cấp quyền deploy production.

### 4.3. Ba cấp độ kiểm thử

| Cấp | Bạn chủ động tạo | Xác minh được | Không chứng minh được |
| --- | --- | --- | --- |
| **Unit/HTTP local** | Gửi POST JSON giả lập bằng `curl`/HTTP client | Parser, HMAC, status code, giới hạn size, routing | Bitbucket có thực sự gửi đến URL hay không |
| **Integration end-to-end** | Push/tạo PR thật trên repository thử | Trigger, đường mạng, TLS, secret, event headers, delivery logs | Hành động production an toàn nếu chưa kiểm tra policy |
| **Staging/production smoke test** | Event được phê duyệt với tác động vô hại | Cấu hình môi trường, secret, queue, monitoring và tính ổn định | Tính đúng đắn mọi loại event hoặc mọi sự cố tương lai |

**Không chỉ kiểm thử bằng một POST do bạn tự tạo** rồi tuyên bố webhook Bitbucket hoạt động: request giả lập chỉ thử receiver. Cần ít nhất một **sự kiện thật** và đối chiếu lịch sử delivery.

## 5. Tạo webhook trên Bitbucket Cloud

### 5.1. Cấu hình giao diện

1. Đăng nhập Bitbucket Cloud, mở **đúng workspace và repository thử**.
2. Bên cạnh tên repository, chọn **More actions (…) → Settings**.
3. Trong mục **Workflow**, chọn **Webhooks → Add webhook**.
4. Đặt **Title**, ví dụ `checkout-staging-integration`.
5. Nhập **URL HTTPS** của receiver thử. Đảm bảo hostname DNS, path và cổng nhận đúng.
6. Nhập **Secret** ngẫu nhiên (khuyến nghị mạnh); sử dụng trình tạo secret của giao diện hoặc kho bí mật tổ chức.
7. Giữ **Active** khi muốn test, hoặc tắt nếu chỉ lưu cấu hình trước.
8. Trong **Triggers**, chọn **Repository push** và các sự kiện PR cần thiết. Mặc định thường là push; không chọn “tất cả” nếu không dùng.
9. Giữ **xác minh TLS certificate**; không bật **Skip certificate verification** chỉ vì chứng chỉ dev cấu hình sai.
10. Chọn **Save**. Đọc lại URL, tập trigger, trạng thái Active và người quản lý secret.

**Lưu ý bảo mật:** Secret đã lưu **không thể xem lại** trong Bitbucket theo hướng dẫn Atlassian. Nếu mất, phải đặt/rotate secret mới và đồng bộ receiver; không tìm secret trong commit hoặc log.

### 5.2. Chọn triggers vừa đủ

| Nhu cầu | Event key Cloud điển hình | Ví dụ xử lý |
| --- | --- | --- |
| Có thay đổi refs do push | `repo:push` | Đánh thức CI, cập nhật index |
| PR mới | `pullrequest:created` | Thông báo team review |
| PR được sửa | `pullrequest:updated` | Đồng bộ metadata PR |
| PR được approve | `pullrequest:approved` | Cập nhật dashboard review |
| Approval bị rút | `pullrequest:unapproved` | Đánh giá lại trạng thái review |
| Yêu cầu sửa được tạo/gỡ | `pullrequest:changes_request_created` / `pullrequest:changes_request_removed` | Đồng bộ review status |
| PR đã merge | `pullrequest:fulfilled` | Khởi động bước hậu merge **theo policy** |
| PR bị decline | `pullrequest:rejected` | Đóng thông báo review |
| Commit build status đổi | `repo:commit_status_created` / `repo:commit_status_updated` | Theo dõi CI |

**Cẩn trọng vòng lặp sự kiện:** một bot nhận `repo:commit_status_updated` rồi ghi lại commit status có thể kích hoạt thêm webhook tương tự. Thiết kế filter theo **event key, repository, build key, actor và business state** để tránh vòng lặp.

### 5.3. Secret và network

Với webhook Cloud có Secret, request đến kèm header **`X-Hub-Signature`**. Giá trị thường là `sha256=<hex HMAC>`, được tính từ **raw HTTP request body** và secret đã đăng ký.

Receiver phải:

- Đọc **raw bytes** trước khi JSON parse hoặc format lại.
- Kiểm tra **thuật toán được cho phép** (hiện tại thường là SHA-256).
- So sánh chữ ký với **constant-time comparison**.
- Từ chối request thiếu/sai signature với `401` hoặc `403`.
- Sau khi xác thực, kiểm tra thêm repository được allowlist và event được cho phép.

Chỉ allowlist IP Atlassian **không thay thế HMAC**. Đồng thời phải đảm bảo firewall cho phép dải IP Cloud hiện hành theo tài liệu, không hardcode một địa chỉ lịch sử. HTTPS hợp lệ là mặc định an toàn cho kết nối trên Internet.

## 6. Kiểm thử trong lúc phát triển trên máy cá nhân

### 6.1. Tại sao `localhost` không nhận được Cloud webhook?

Receiver chạy trên laptop, ví dụ `http://127.0.0.1:3000/hooks/bitbucket`, chỉ có thể được truy cập từ máy đó. Bitbucket Cloud chạy trên hạ tầng Atlassian, không thể tự tìm ra `localhost` của người phát triển.

Để nhận event thật trong dev, chọn **một** cách được tổ chức cho phép:

1. Deploy receiver vào một **môi trường dev/staging HTTPS** có thể truy cập từ Cloud.
2. Dùng **HTTPS tunnel có kiểm soát** chuyển request tới `127.0.0.1:3000` trong thời gian thử.
3. Nếu chỉ test parser/HMAC, dùng **HTTP POST local** mà không cần webhook thật.

**Không công khai endpoint dev chứa secrets hoặc lệnh deploy chỉ để tiện thử.** Nếu dùng tunnel, bảo vệ bằng HMAC, giới hạn thời gian hoạt động, không lưu payload private vào dịch vụ quan sát công khai, và **xóa hoặc tắt webhook/tunnel sau phiên thử**.

### 6.2. Quy trình thử với HTTPS tunnel

~~~text
Máy dev: receiver nghe trên 127.0.0.1:3000
       |
HTTPS tunnel đã phê duyệt, URL duy nhất theo phiên
       |
Bitbucket Cloud webhook URL = https://<tunnel-host>/hooks/bitbucket
       |
Push/tạo PR trên repository thử
       |
Bitbucket gửi HTTP POST → tunnel → receiver
~~~

Các bước:

1. Chạy receiver ở local và xác nhận `GET /healthz` trả về `200` (đây là thử health, chưa phải webhook).
2. Bật tunnel của tổ chức, kiểm tra URL public HTTPS và TLS.
3. Dùng HTTP client gửi **một POST giả lập có chữ ký hợp lệ** qua URL tunnel để xác minh routing.
4. Cấu hình URL đó và Secret trong **webhook của repository thử**.
5. Thực hiện một push nhỏ, quan sát Cloud **View requests** và log local.
6. Thử một PR created; xác nhận event key và xử lý khác với push.
7. Tắt tunnel và **disable/delete webhook thử** khi xong; nếu secret có nguy cơ lộ, rotate.

**Đừng lấy thành công của bước 3 làm bằng chứng đã nhận event Bitbucket thật.** Bước 5/6 mới chứng minh end-to-end.

## 7. Ví dụ receiver Node.js kiểm tra chữ ký HMAC

Ví dụ này phục vụ **học và kiểm thử local**, không cần framework hoặc dependency ngoài Node.js. Nó kiểm tra đường dẫn, phương thức, kích thước body, chữ ký, event key và repository, rồi trả **202 Accepted**. Trong môi trường production, phải thay dòng ghi log bằng **ghi vào durable queue/database transaction** trước khi xác nhận request.

### 7.1. Mẫu `receiver.mjs`

~~~javascript
import http from "node:http";
import { createHmac, timingSafeEqual } from "node:crypto";

const PORT = Number(process.env.PORT ?? 3000);
const SECRET = process.env.BB_WEBHOOK_SECRET;
const EXPECTED_REPO = process.env.BB_EXPECTED_REPO ?? "shop-team/checkout-webhook-lab";
const ALLOWED_EVENTS = new Set([
  "repo:push",
  "pullrequest:created",
  "pullrequest:fulfilled",
]);

if (!SECRET) {
  throw new Error("Missing BB_WEBHOOK_SECRET");
}

function send(res, status, message) {
  res.writeHead(status, {
    "content-type": "text/plain; charset=utf-8",
    "cache-control": "no-store",
  });
  res.end(message);
}

function validSignature(rawBody, headerValue) {
  if (typeof headerValue !== "string") return false;
  // Ví dụ chỉ chấp nhận SHA-256, không tự chạy thuật toán do header yêu cầu.
  if (!/^sha256=[0-9a-f]{64}$/i.test(headerValue)) return false;
  const supplied = Buffer.from(headerValue.slice(7), "hex");
  const expected = createHmac("sha256", SECRET).update(rawBody).digest();
  return (
    supplied.length === expected.length &&
    timingSafeEqual(supplied, expected)
  );
}

const server = http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/healthz") {
    return send(res, 200, "ok");
  }
  if (req.method !== "POST" || req.url !== "/hooks/bitbucket") {
    return send(res, 404, "not found");
  }

  const chunks = [];
  let bytes = 0;
  try {
    for await (const chunk of req) {
      bytes += chunk.length;
      if (bytes > 256 * 1024) {
        return send(res, 413, "payload too large");
      }
      chunks.push(chunk);
    }
  } catch {
    return send(res, 400, "cannot read body");
  }

  const rawBody = Buffer.concat(chunks);
  if (!validSignature(rawBody, req.headers["x-hub-signature"])) {
    return send(res, 401, "invalid signature");
  }

  const event = req.headers["x-event-key"];
  if (typeof event !== "string" || !ALLOWED_EVENTS.has(event)) {
    return send(res, 400, "unsupported event");
  }

  let payload;
  try {
    payload = JSON.parse(rawBody.toString("utf8"));
  } catch {
    return send(res, 400, "invalid JSON");
  }

  if (payload?.repository?.full_name !== EXPECTED_REPO) {
    return send(res, 403, "unexpected repository");
  }

  // CHỈ CHO DEV: ghi vài trường tối thiểu, không chạy deploy thật.
  console.log({
    event,
    repo: EXPECTED_REPO,
    hook: req.headers["x-hook-uuid"],
    requestId: req.headers["x-request-uuid"],
    attempt: req.headers["x-attempt-number"],
  });
  // PRODUCTION: ghi job bền vững + dedup trước khi trả 2xx.
  return send(res, 202, "accepted for dev inspection");
});

server.listen(PORT, "127.0.0.1", () => {
  console.log("Webhook dev receiver listening on", PORT);
});
~~~

**Giới hạn ví dụ:** Receiver chỉ bind `127.0.0.1`, có thể dùng sau tunnel nội bộ; **không phải một server production**. Nó chưa có database/queue, retry nội bộ, idempotency, rate limit, structured audit, TLS termination hay quản lý secret rotation. `202` trong ví dụ chỉ cho biết payload hợp lệ đã tới một tiến trình dev; **không có downstream job được cam kết**.

### 7.2. Khởi động ở dev

Trong **Bash**:

~~~bash
# Secret này chỉ là ví dụ dev, tuyệt đối không dùng cho production
export BB_WEBHOOK_SECRET='local-test-secret-only'
export BB_EXPECTED_REPO='shop-team/checkout-webhook-lab'
node receiver.mjs
~~~

Trong **PowerShell**:

~~~powershell
$env:BB_WEBHOOK_SECRET = "local-test-secret-only"
$env:BB_EXPECTED_REPO = "shop-team/checkout-webhook-lab"
node .\receiver.mjs
~~~

Với production, lấy secret từ **secret manager/runtime injection**; không ghi secret thật vào script, file `.env` được commit hoặc tài liệu. Đóng session dev xong thì xóa biến môi trường nhạy cảm theo cơ chế hệ điều hành.

## 8. Thử HTTP local trước khi bật webhook thật

### 8.1. Chuẩn bị payload mẫu

Tạo một file thử `payload.json` **trong thư mục thực hành riêng** (không đặt secret trong Git):

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab"
  },
  "actor": {
    "display_name": "Test Developer"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "abc1234" }
        },
        "old": null,
        "created": true,
        "closed": false
      }
    ]
  }
}
~~~

Đây là **payload rút gọn do người học tạo**, không đại diện mọi trường mà Bitbucket thực sự gửi. Chỉ dùng để thử receiver; không dùng giá trị `abc1234` như một commit SHA thật.

### 8.2. Tạo signature dựa trên **đúng bytes** của file

Một cách tạo header HMAC trong Bash có Node.js:

~~~bash
export BB_WEBHOOK_SECRET='local-test-secret-only'

SIG=$(node -e '
  const fs = require("node:fs");
  const crypto = require("node:crypto");
  const body = fs.readFileSync("payload.json");
  const digest = crypto
    .createHmac("sha256", process.env.BB_WEBHOOK_SECRET)
    .update(body).digest("hex");
  process.stdout.write("sha256=" + digest);
')

curl -i \
  -X POST http://127.0.0.1:3000/hooks/bitbucket \
  -H "Content-Type: application/json" \
  -H "X-Event-Key: repo:push" \
  -H "X-Hub-Signature: $SIG" \
  --data-binary @payload.json
~~~

Kỳ vọng nếu receiver đã chạy, repo đúng và chữ ký đúng:

~~~text
HTTP/1.1 202 Accepted

accepted for dev inspection
~~~

**Tại sao dùng `--data-binary @payload.json`?** Vì việc ký được tính theo **raw bytes** của file. Chuyển sang `-d` hoặc tự thêm/bớt xuống dòng, khoảng trắng, mã hóa khác có thể khiến chữ ký không khớp. Không copy JSON từ log rồi format lại trước khi xác minh HMAC.

Trong PowerShell, có thể tạo signature với Node theo lệnh tương tự:

~~~powershell
$env:BB_WEBHOOK_SECRET = "local-test-secret-only"
$signature = node -e 'const fs=require("node:fs"); const c=require("node:crypto"); const b=fs.readFileSync("payload.json"); process.stdout.write("sha256="+c.createHmac("sha256",process.env.BB_WEBHOOK_SECRET).update(b).digest("hex"));'
curl.exe -i -X POST "http://127.0.0.1:3000/hooks/bitbucket" -H "Content-Type: application/json" -H "X-Event-Key: repo:push" -H "X-Hub-Signature: $signature" --data-binary "@payload.json"
~~~

### 8.3. Thử trường hợp chữ ký sai

~~~bash
curl -i \
  -X POST http://127.0.0.1:3000/hooks/bitbucket \
  -H "Content-Type: application/json" \
  -H "X-Event-Key: repo:push" \
  -H "X-Hub-Signature: sha256=0000000000000000000000000000000000000000000000000000000000000000" \
  --data-binary @payload.json
~~~

Kỳ vọng **`401 invalid signature`**; không ghi job hoặc gọi CI. Những thử nghiệm quan trọng khác:

| Trường hợp | Thay đổi giả lập | Kết quả mong đợi |
| --- | --- | --- |
| Signature hợp lệ | Không đổi payload sau khi ký | `202` trên receiver dev |
| Thiếu signature | Bỏ header `X-Hub-Signature` | `401` |
| Sai secret | Ký bằng secret khác | `401` |
| Payload bị sửa sau khi ký | Sửa một ký tự/whitespace trong `payload.json` | `401` |
| Event không được phép | `X-Event-Key: pullrequest:updated` khi receiver chỉ cho 3 loại | `400` |
| Repository khác | `repository.full_name` không đúng allowlist; ký lại đúng body | `403` |
| JSON không hợp lệ nhưng signature đúng | Gửi raw text không parse được | `400` |
| Không đúng path/method | POST tới `/wrong-path` hoặc GET vào endpoint webhook | `404` |
| Body quá lớn | Vượt giới hạn receiver | `413` hoặc kết nối từ chối theo client |
| Receiver tắt | Gửi tới cổng không có process | Connection refused / network error |

Không gửi secret production qua công cụ request công cộng. **Dùng một secret và repository riêng cho bài tập**, không sao chép URL/tài khoản thật vào screenshot hoặc diễn đàn.

### 8.4. Kiểm tra vector HMAC chính thức từ Atlassian

Tài liệu **Manage webhooks** của Bitbucket Cloud cung cấp bộ giá trị kiểm chứng:

~~~text
Secret    : It's a Secret to Everybody
Payload   : Hello World!
Algorithm : sha256
X-Hub-Signature:
sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9
~~~

Bộ này chỉ dùng cho **unit test chữ ký**, không làm secret sản xuất. Nếu code của bạn tạo chữ ký khác khi dùng đúng byte string và đúng secret trên, phải sửa HMAC implementation trước khi thử event thật.

## 9. End-to-end: phát sinh sự kiện thật trên Bitbucket Cloud

Sau khi receiver chạy và webhook Active với URL HTTPS đúng, hãy thử một **tác động Git/PR thật** trong repository **đào tạo**.

### 9.1. Thử `repo:push`

Trong bản clone repository thử đã cấp quyền:

~~~bash
git status --short --branch
git remote -v
git fetch origin
git switch -c feature/HOOK-81-test-events origin/main

# Tạo một thay đổi tài liệu an toàn trong repository thử, rồi:
git add README.md
git diff --cached
git commit -m "test: verify webhook delivery"
git push -u origin feature/HOOK-81-test-events
~~~

Các lệnh giả định `main` và `README.md` tồn tại; nếu không, thay bằng nhánh/file thật của repository thử. Không chạy `git switch -c` khi branch đã có sẵn và không làm mất thay đổi chưa commit. **Không force push hoặc thử trên nhánh production**.

Khi push thành công:

1. Bitbucket cập nhật branch.
2. Webhook có trigger **Repository push** được xét gửi POST `repo:push`.
3. Receiver dev xác minh HMAC và repo/event.
4. Receiver ghi log metadata event.
5. Cloud request history hiển thị status HTTP từ receiver.

### 9.2. Thử `pullrequest:created`

1. Vào **repository thử → Pull requests → Create pull request**.
2. Chọn **source = feature/HOOK-81-test-events**, **destination = main**.
3. Đặt tiêu đề như `HOOK-81: Test webhook created event`.
4. Tạo PR theo quyền nhóm; không cần merge để test event created.
5. Xem receiver nhận `X-Event-Key: pullrequest:created` và payload chứa thông tin PR.
6. Xác nhận PR ID/source/destination trong hệ thống downstream.

### 9.3. Thử `pullrequest:fulfilled` một cách có kiểm soát

Sự kiện **PR merged** là nơi dễ kích hoạt triển khai không mong muốn. Chỉ test khi:

- Repository chỉ là **sandbox**, không có CI/CD được cấu hình triển khai production.
- PR được duyệt/merge theo chính sách của repository thử.
- Receiver ở chế độ **dry-run**, chỉ ghi “would trigger deployment”.
- Người kiểm thử có quyền và được phép merge trong môi trường này.

Nếu chưa thể merge an toàn, **không cần cố tạo event fulfilled trong production**. Có thể thử logic parser bằng payload giả lập/recording đã loại dữ liệu nhạy cảm, còn kiểm tra end-to-end chỉ giới hạn push/created.

## 10. Đọc Request History trên Bitbucket Cloud

Atlassian hướng dẫn bật **history riêng cho webhook** để thấy các lần giao. Lịch sử có thể đang tắt; **bật xong chỉ ghi các request mới**.

### 10.1. Bật và xem log

1. Mở **Repository → Settings → Webhooks**.
2. Tìm webhook cần kiểm tra, chọn **View requests**.
3. Nếu thấy **Enable history**, chọn để bắt đầu lưu log.
4. **Phát sinh event thật** như push/tạo PR trên repository thử.
5. Nhấn **Load new requests** khi cần làm mới danh sách.
6. Đọc **Event**, **Request time**, **Status** và **View details**.
7. Trong **View details**, xem **request headers/body**, **response headers/body** và lịch sử các lần attempt.

**Không thấy event lịch sử cũ sau khi vừa bật history không nhất thiết là lỗi webhook.** Tạo một event mới để xác minh.

### 10.2. Hiểu trạng thái trong log

| Trạng thái Cloud log | Ý nghĩa thường gặp | Bước tiếp theo |
| --- | --- | --- |
| `200` / `201` / `202` / `204` | Receiver phản hồi thành công ở tầng HTTP | Kiểm tra **side effect**: job/kênh thông báo/build đã hoàn thành? |
| `400` | Receiver từ chối payload/sự kiện không hợp lệ | Kiểm tra schema/event, raw body, content-type |
| `401` / `403` | Auth/HMAC/allowlist/permissions từ chối | Kiểm tra secret đồng bộ, repo allowlist và auth |
| `404` | URL path sai hoặc route không tồn tại | Kiểm tra endpoint, ingress, reverse proxy |
| `405` | Receiver không chấp nhận POST | Cấu hình method/routing đúng |
| `413` | Receiver từ chối body quá lớn | Kiểm tra size, giới hạn payload Cloud và design |
| `429` | Receiver rate limit/queue quá tải | Điều chỉnh công suất, backpressure; **không giả định Cloud luôn retry 429** |
| `500–599` | Lỗi server nhận | Sửa ứng dụng; Cloud được tài liệu hóa tự retry tối đa hai lần thêm |
| **TIMEOUT** | Bitbucket không nhận phản hồi đúng hạn | Trả 2xx nhanh sau khi enqueue; kiểm tra network/latency |
| **NETWORK ERROR** | TCP/DNS/TLS/firewall/route không kết nối được | Kiểm tra DNS, certificate, IP allowlist, proxy/tunnel |

**Không đồng nhất 2xx với thành công của nghiệp vụ.** Nếu receiver trả `202` ngay nhưng worker queue phía sau crash, Bitbucket có thể coi delivery đã thành công; cần log/metric/alert và retry nội bộ.

### 10.3. Timeout và retry của Cloud

Theo bài **Troubleshoot webhooks**:

- **Timeout: 10 giây** nếu Bitbucket không nhận phản hồi trong thời hạn.
- Nếu receiver trả **HTTP 500–599**, Bitbucket **tự gửi lại tối đa hai lần nữa** (tối đa ba attempts tính cả lần đầu).
- Khi có nhiều attempts, xem cột **Request attempts**; header `X-Attempt-Number` cho biết lượt gửi.
- `X-Request-UUID` hữu ích để tương quan request; **không nên coi nó là khóa duy nhất bảo đảm chống mọi lần gửi trùng theo logic nghiệp vụ**.
- **Payload webhook Cloud tối đa 256 KB**; payload quá lớn **có thể không kích hoạt gửi mà không hiện lỗi rõ**.

Các giới hạn ở đây là **đặc điểm Cloud**, không mặc định áp dụng cho Data Center. **Không khẳng định Bitbucket Cloud retry vô hạn hay bảo đảm delivery đúng một lần**. Đối với các response ngoài 5xx, hãy đối chiếu log và tài liệu hiện hành; không thiết kế xử lý sự kiện quan trọng trên giả định 4xx/429 sẽ được tự gửi lại.

## 11. Đọc và xác minh payload sự kiện

### 11.1. Headers của Bitbucket Cloud

| Header | Ý nghĩa | Dùng như thế nào |
| --- | --- | --- |
| `X-Event-Key` | Loại event Cloud, như `repo:push` | Dispatch theo event đã allowlist |
| `X-Hook-UUID` | UUID của webhook đã phát | Kiểm tra webhook/cấu hình và log |
| `X-Request-UUID` | UUID của request | Correlation/trace |
| `X-Attempt-Number` | Số attempt gửi | Chẩn đoán retry |
| `X-Hub-Signature` | HMAC của raw body khi cấu hình Secret | **Xác thực trước khi xử lý** |
| `Content-Type` | Định dạng request body | Kỳ vọng JSON và validate schema |

Đọc headers trong **View details** thay vì chỉ dựa vào suy đoán từ payload. Dù header event đúng, vẫn kiểm tra `repository.uuid`/`full_name` trong body để tránh gửi nhầm repo hoặc lạm dụng webhook.

### 11.2. Ví dụ cấu trúc `repo:push`

Payload Cloud `repo:push` thường chứa `actor`, `repository` và `push.changes[]`. Mỗi phần tử mô tả một ref được tạo/cập nhật/xóa:

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab",
    "uuid": "{example-repository-uuid}"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "abc1234" }
        },
        "old": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "def5678" }
        },
        "created": false,
        "closed": false,
        "forced": false
      }
    ]
  }
}
~~~

**Đây là payload rút gọn** để giải thích schema; mã SHA và UUID ở đây chỉ mang tính minh họa. Đối với `repo:push`:

- Khi **branch được tạo**, `old` có thể là `null`.
- Khi **branch bị xóa**, `new` có thể là `null`.
- **Một push có thể thay đổi nhiều refs**, cần duyệt toàn bộ `push.changes[]`.
- `push.changes[].commits` theo tài liệu có thể chỉ gồm **tối đa 5 commit gần nhất**, với cờ `truncated`. Không dùng mảng này như **toàn bộ danh sách commit** cho một push lớn; truy vấn Bitbucket API khi cần đầy đủ.
- `forced: true` cần xử lý riêng nếu hệ thống đang so sánh lịch sử Git.

### 11.3. Ví dụ `pullrequest:created` và `pullrequest:fulfilled`

Một payload PR có thông tin `pullrequest`, `repository`, `actor`, source/destination branch và trạng thái PR:

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab"
  },
  "pullrequest": {
    "id": 42,
    "title": "HOOK-81: Test webhook",
    "state": "OPEN",
    "draft": false,
    "source": {
      "branch": { "name": "feature/HOOK-81-test-events" },
      "commit": { "hash": "abc1234" }
    },
    "destination": {
      "branch": { "name": "main" }
    }
  }
}
~~~

Loại event nằm ở **`X-Event-Key` header**, không nhất thiết nằm trong một trường `event` hay `event_key` của body. Khi xử lý sự kiện PR merged, xem `state`, `merge_commit`, PR ID và nhánh đích trong payload/REST API tương ứng. **Không coi PR created/approved là PR merged**, và không triển khai dựa vào mỗi tiêu đề PR.

## 12. Xử lý duplicate, retry và tác vụ mất đồng bộ

### 12.1. Tại sao idempotency là bắt buộc?

Giả sử receiver nhận `pullrequest:fulfilled` và gọi API tạo một deployment. Worker đã triển khai thành công nhưng HTTP response tới Bitbucket bị đứt, khiến Bitbucket thử lại. Nếu receiver lặp lại **deploy** hoặc **tạo Jira ticket**, hậu quả có thể rất lớn.

**Idempotent processing** nghĩa là cùng một **sự kiện nghiệp vụ** được gửi nhiều lần thì hệ thống vẫn chỉ thực hiện **tác dụng mong muốn một lần** hoặc đưa về cùng trạng thái.

Ví dụ:

| Tác vụ | Nguy cơ khi gửi trùng | Thiết kế an toàn |
| --- | --- | --- |
| Gửi thông báo | Spam hai tin giống nhau | Khóa unique theo event/repo/PR |
| Tạo Jira bug | Tạo hai ticket trùng | Lookup ticket hiện có hoặc idempotency key |
| Khởi động CI | Chạy build trùng, tốn tài nguyên | Khóa theo repo + SHA + job type |
| Tạo deployment | Triển khai lại phiên bản không cần thiết | Idempotent deployment ID và trạng thái release |
| Đồng bộ dashboard | Ghi đè dữ liệu bằng sự kiện cũ | Version/timestamp hoặc truy vấn trạng thái mới nhất |

### 12.2. Chọn khóa idempotency theo nghiệp vụ

`X-Request-UUID` dùng cho **request tracing**; để xử lý hiệu ứng nghiệp vụ, nên suy khóa bền vững từ dữ liệu đã xác thực, ví dụ:

~~~text
repo:push:
  repo UUID + ref name + new target SHA + loại hành động ref

pullrequest:created:
  repo UUID + PR ID + event key

pullrequest:fulfilled:
  repo UUID + PR ID + merge commit SHA + event key

build status updated:
  repo UUID + SHA + build key + trạng thái/version
~~~

Đây là **ví dụ thiết kế**, không phải một khóa universal dùng được cho mọi loại event. Với `repo:push`, một push không thay đổi target SHA (trường hợp đặc biệt) hoặc event lặp hợp lệ cần đánh giá theo yêu cầu nghiệp vụ. Với sự kiện cập nhật PR, một PR có thể được sửa **nhiều lần thật**, nên không được chỉ dùng PR ID rồi bỏ mất các bản cập nhật hợp lệ.

### 12.3. Pattern triển khai production

~~~text
HTTP receiver
  1. Verify HTTPS/TLS at ingress, kiểm tra HMAC raw body.
  2. Kiểm tra event, repo allowlist, payload size/schema.
  3. Tạo idempotency key theo event business.
  4. Trong transaction: insert event mới vào inbox/durable queue
     nếu chưa có; trường hợp đã có thì acknowledge duplicate.
  5. Chỉ trả 2xx sau khi dữ liệu đã được persist thành công.

Background worker
  6. Đọc event từ queue; kiểm tra lại trạng thái qua Bitbucket API
     khi quyết định quan trọng.
  7. Thực hiện tác vụ bằng API có idempotency/conditional update.
  8. Lưu trạng thái processed, lỗi và số lần retry nội bộ.
  9. Nếu hết retry, đưa vào dead-letter queue + alert.
~~~

Nếu cơ sở dữ liệu/queue không sẵn sàng, **không trả `202` giả** nếu có thể làm mất event; cần trả lỗi theo chính sách để Cloud retry khi phù hợp. Nhưng cũng đừng tạo một dịch vụ **trả 5xx liên tục vô hạn**: Cloud chỉ có retry hạn chế và có giới hạn delivery; cần có công cụ **reconciliation** đọc lại dữ liệu qua API để bù.

## 13. Theo dõi webhook bằng log, metrics và kiểm tra định kỳ

### 13.1. Những trường nên ghi

| Trường log/metric | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `received_at` | ISO-8601 UTC | Khi endpoint nhận |
| `event_key` | `repo:push` | Phân loại nghiệp vụ |
| `hook_uuid` | UUID | Xác định cấu hình webhook |
| `request_uuid` | UUID | Correlation tới Cloud View requests |
| `attempt_number` | 1, 2, 3 | Nhận diện retry |
| `repository_uuid` | UUID repo | Kiểm tra allowlist |
| `pr_id` / `commit_sha` | 42 / SHA đầy đủ | Liên kết với mã và công việc |
| `http_status` | 202 / 401 / 500 | Tình trạng tầng HTTP |
| `latency_ms` | 83 | Giám sát timeout và độ trễ |
| `queue_enqueued` | true/false | Job đã được lưu bền vững? |
| `deduplicated` | true/false | Có phải event trùng? |
| `process_status` | success/retry/dead-letter | Kết quả nghiệp vụ |

Không log **Bearer token, webhook Secret, raw Authorization header hoặc toàn bộ payload private** theo mặc định. Nếu cần capture payload để debug, phải **giới hạn truy cập, thời gian lưu, ẩn dữ liệu nhạy cảm** và tuân thủ chính sách tổ chức.

### 13.2. Các cảnh báo nên có

- Tỷ lệ response `5xx` hoặc `401` tăng đột ngột.
- Tỷ lệ **TIMEOUT** hoặc **NETWORK ERROR** tăng.
- Endpoint không nhận event trong thời gian kỳ vọng của hệ thống có hoạt động.
- Hàng đợi tích lũy quá nhiều, dead-letter tăng, latency xử lý vượt SLO.
- Số lần retry/deduplicated tăng bất thường.
- Có event từ repository hoặc hook UUID không nằm trong allowlist.
- Sau khi rotate secret hoặc thay ingress/TLS, lỗi HMAC đột ngột tăng.

**Không cảnh báo chỉ vì “không có webhook trong 5 phút”** ở repository ít hoạt động; phải thiết kế health/probe và ngưỡng theo lưu lượng thực tế.

## 14. Bitbucket Data Center: Test connection, Event log và circuit breaker

Bitbucket Data Center thường do tổ chức vận hành trên mạng nội bộ. Có thể tạo webhook ở **project** hoặc **repository**; webhook project được kế thừa tới repositories con.

### 14.1. Tạo và thử kết nối

1. Mở **project → Project settings → Webhooks** hoặc **repository → Repository settings → Webhooks**.
2. Chọn **Create webhook**.
3. Nhập title, URL HTTPS và phương thức xác thực/Secret nếu được cấu hình.
4. Chọn các **Webhook events** phù hợp; mặc định thường là push.
5. Chọn **Test connection** để kiểm tra kết nối tới endpoint. Ghi lại kết quả.
6. Cấu hình **Active** và chọn **Create**.
7. **Phát sinh một sự kiện thật** trên repo thử (push/PR) để kiểm tra schema, signature và xử lý nghiệp vụ.
8. Vào **Webhooks → View details/Event log**, xem kết quả request và lỗi.

**Test connection chỉ giúp kiểm tra khả năng kết nối**, không chứng minh toàn bộ luồng event-specific payload, permission, dedup hoặc downstream API đã đúng. Không bỏ qua bước 7/8.

### 14.2. Event log và circuit breaking

Theo tài liệu **Bitbucket Data Center 10.2**:

- Khi một webhook thất bại liên tiếp, cơ chế **circuit breaker** có thể tạm **skip** những lần giao mới để bảo vệ instance.
- Giá trị mặc định được tài liệu mô tả là **5 lần fail liên tiếp** rồi tạm bỏ qua.
- Thời gian skip tăng dần từ khoảng **10 giây**, có thể tới **10 giờ** nếu tiếp tục lỗi.
- Khi có quá nhiều webhook request đang được gọi đồng thời (mặc định tài liệu nêu **250 in flight**), những request thêm có thể bị skip cho tới khi tải giảm.
- Các giá trị là **configuration properties** và có thể được admin điều chỉnh.

Nếu **không thấy request trong log receiver**, đừng chỉ tìm lỗi firewall: Data Center có thể đã **skip webhook do circuit breaker hoặc giới hạn concurrency**. Cần xem Event log, server log/JMX và cấu hình instance.

### 14.3. Security khác Cloud

Data Center có thể cấu hình secret HMAC, authentication và URL variables như `project.key`, `repo.slug`, `pr.fromRef.branchName` theo tài liệu phiên bản. Với instance nội bộ:

- Quản trị viên cần kiểm soát **outbound network** từ Bitbucket server, DNS, proxy và TLS.
- URL webhook có thể tạo rủi ro **SSRF** nếu người có quyền cấu hình có thể buộc server gọi đến địa chỉ nội bộ nhạy cảm; hạn chế quyền tạo webhook và dùng allowlist egress.
- Không tùy tiện tắt SSL/TLS verification vì lý do chứng chỉ self-signed; ưu tiên CA nội bộ được tin cậy.
- Không dùng Cloud retry/timeout/schema làm mặc định cho Data Center.

## 15. Triển khai tích hợp từ dev sang staging và production

### 15.1. Tách cấu hình môi trường

| Thuộc tính | Dev | Staging | Production |
| --- | --- | --- | --- |
| Repository | Sandbox/test repo | Repo hoặc nhánh staging được phê duyệt | Repo thật theo chính sách |
| Webhook URL | HTTPS tunnel hoặc dev endpoint | Host staging có TLS | Host production HA/TLS |
| Secret | Dev-only, ngắn hạn | Secret riêng | Secret riêng, rotate có kế hoạch |
| Hành động downstream | Log/dry-run | CI/Jira sandbox, thông báo test | Hành động thật có kiểm soát |
| Dữ liệu | Payload giả hoặc được làm sạch | Dữ liệu staging | Giới hạn theo quyền thực |
| Giám sát | Console/HTTP logs | Metrics, trace, alerts thử | Monitoring/SLO/alerts, runbook |
| Rollback | Tắt webhook/tunnel | Disable webhook/rollback receiver | Controlled rollback theo change management |

**Không dùng cùng secret và cùng URL giữa ba môi trường**. Điều này tránh event từ dev kích hoạt deployment production khi một cấu hình bị copy nhầm.

### 15.2. Kế hoạch triển khai từng giai đoạn

1. **Thiết kế:** xác định event key, repository allowlist, business side effect, người sở hữu và điều kiện rollback.
2. **Local tests:** kiểm tra HTTP parser, raw-body signature, sai secret, event không hỗ trợ, quá size.
3. **End-to-end sandbox:** cấu hình Cloud webhook, bật history, tạo push/PR, đối chiếu request details.
4. **Staging:** dùng HTTPS thật, secret staging, queue và worker đầy đủ; thử retry, downtime, duplicate.
5. **Security review:** xác minh TLS, ingress, firewall, IP allowlist khi cần, rate limit và scopes của CI/Jira.
6. **Load test có giới hạn:** mô phỏng lưu lượng gần dự kiến với endpoint staging, tránh bắn load test trực tiếp vào Bitbucket Cloud.
7. **Deploy production receiver** trước khi bật event production; health check và quyền/secret đã sẵn sàng.
8. **Bật webhook từng bước**: chọn một sự kiện ít rủi ro trước (ví dụ PR created), rồi mới thêm push/PR fulfilled nếu cần.
9. **Smoke test không gây tác động nguy hiểm**: xác minh 2xx, request ID, event processing, audit và dashboard.
10. **Giám sát sau triển khai:** tỷ lệ lỗi, latency, backlog queue, số event và tình trạng downstream.
11. **Rollback:** tắt Active cho webhook hoặc chuyển receiver sang dry-run theo runbook; không xóa nhầm event chưa xử lý.

### 15.3. Rotate webhook secret

Khi secret hết hạn chính sách hoặc nghi lộ:

1. Chuẩn bị secret mới trong secret manager, kiểm tra receiver staging.
2. Xác định cách chuyển đổi **theo từng webhook**, tránh tạo khoảng thời gian dài receiver và Bitbucket dùng secret khác nhau.
3. Với hệ thống hỗ trợ, triển khai tạm **kiểm tra hai secret trong một cửa sổ rotate có giới hạn**, sau đó xóa secret cũ.
4. Cập nhật Secret của webhook trên Bitbucket; record người thao tác và thời gian.
5. Phát sinh event thử, xem `X-Hub-Signature` được xác minh và history có 2xx.
6. Loại secret cũ khỏi receiver, log và vault theo chính sách.

**Không đưa secret vào query string webhook URL.** Query string dễ rò vào access logs, monitoring, proxy và screenshot. Không tắt HMAC chỉ để “qua giai đoạn triển khai”.

## 16. Gắn webhook với PR, merge checks và CI/CD

### 16.1. Ví dụ: webhook đánh thức Jenkins

~~~text
Bitbucket repo: repo:push
  -> Receiver xác thực HMAC và lọc branch
  -> Enqueue job có key repo + SHA + pipeline name
  -> Jenkins chạy test
  -> Jenkins gửi commit/build status về đúng SHA
  -> Bitbucket PR hiển thị build result
  -> Merge checks đánh giá approvals, tasks, successful builds
~~~

**Không để receiver webhook tự quyết định merge PR chỉ vì nhận event push**. Quá trình merge vẫn chịu **branch restrictions, merge checks và quyền của người merge**.

### 16.2. Bitbucket Pipelines đã có trigger riêng

**Bitbucket Pipelines Cloud** có thể chạy theo branch/PR triggers trong `bitbucket-pipelines.yml` mà **không cần webhook ngoài** để bắt đầu test. Webhook hữu ích khi:

- CI chạy **ngoài Bitbucket** (Jenkins, Bamboo hoặc hệ thống nội bộ).
- Cần tích hợp với dashboard, bot thông báo, hệ thống compliance hoặc Jira.
- Cần một receiver thống nhất cho nhiều nguồn event.

Không cấu hình **cả Pipelines auto trigger và webhook đánh thức cùng một job** nếu chưa có dedup/idempotency; có thể tạo hai lần build, hai commit statuses hoặc trùng lịch deploy.

### 16.3. Khi merge checks đang chặn PR

Ví dụ CI chạy fail sau push:

~~~text
repo:push → external CI → status FAILED
PR: vẫn Open
Code review: 2 approvals
Merge check: require successful build on last commit
~~~

Nếu Cloud dùng **Premium và bật “Prevent a merge with unresolved merge checks”**, merge check có thể chặn merge theo build. Trên **Free/Standard**, các built-in checks có thể chỉ cảnh báo. **Một webhook giao thành công không tự bật cơ chế bắt buộc này**.

### 16.4. PR merged không đồng nghĩa deploy production

`pullrequest:fulfilled` là **tín hiệu PR được merge**, không phải lệnh “deploy ngay” không cần kiểm tra. Nếu xây quy trình release:

- Chỉ cho phép repo/branch đích nằm trong allowlist.
- Xác minh PR state và merge commit qua REST API khi hành động nhạy cảm.
- Kiểm tra artifact đã được build, scan và ký/xác minh theo chính sách.
- Kiểm tra approvals cho **deployment environment**, feature flag và thời gian triển khai.
- Dùng service account có quyền **tối thiểu**, theo dõi rollback/audit.
- Nếu nhận event lặp, idempotency bảo đảm chỉ triển khai cùng artifact một lần theo policy.

## 17. Bảo mật tích hợp webhook

### 17.1. HMAC, TLS và không tin payload trước xác thực

Thứ tự kiểm tra được khuyến nghị:

1. TLS được chấm dứt tại ingress tin cậy và request đi tới đúng receiver.
2. Giới hạn phương thức, route, Content-Type, kích thước body và tốc độ truy cập.
3. Thu thập **raw body** và kiểm tra HMAC **trước JSON parse/side effect**.
4. Từ chối thuật toán/format chữ ký không được hỗ trợ.
5. So sánh constant-time và dùng secret trong secret manager.
6. Kiểm tra `X-Event-Key`, repository UUID/full_name và các thuộc tính nhánh/PR cần thiết.
7. Validate JSON schema, xử lý trường thiếu/null và sự kiện không hỗ trợ.
8. Ghi event bền vững, deduplicate, xử lý nghiệp vụ theo quyền phù hợp.

**Không thực hiện shell command trực tiếp từ `branch_name` hoặc `PR title`** lấy trong payload. Các trường này là dữ liệu do người dùng tạo và có thể chứa ký tự đặc biệt; dùng API/khuôn mẫu an toàn, không nối chuỗi vào `bash -c`, SQL, URL nội bộ hay lệnh deploy.

### 17.2. Rủi ro SSRF và outgoing webhook

Ở phía **Data Center**, webhook URL là đầu ra do Bitbucket server gọi; nếu một tài khoản có quyền tạo webhook với URL tùy ý, server có thể bị lạm dụng gọi metadata endpoint hoặc dịch vụ nội bộ. Biện pháp:

- Giới hạn ai được tạo/sửa webhook.
- Áp egress allowlist hoặc proxy có kiểm soát ở tầng hạ tầng.
- Không cho truy cập metadata/management endpoints từ tầng webhook.
- Theo dõi danh sách URL webhook và audit những thay đổi bất thường.

Ở phía **receiver**, không tự động fetch URL bất kỳ có trong payload sau khi kiểm tra HMAC: payload có thể chứa URL do người dùng tác động được. Chỉ gọi API đến các domain đã allowlist khi cần.

### 17.3. Replay và khả năng gửi lặp

HMAC **chứng minh payload có thể đến từ cấu hình biết secret**, nhưng không tự ngăn **replay** của một request hợp lệ bị ghi lại. Cần:

- Idempotency key theo business event.
- Correlation/request tracing và lưu thời điểm nhận.
- Nếu hệ thống yêu cầu chống replay nghiêm ngặt, dùng một tầng chống replay được kiểm chứng, không giả định Cloud ký timestamp vào mọi webhook.
- Bảo vệ transport, log, retention và secret; rotate khi lộ.

### 17.4. Không dùng payload như bằng chứng cuối cho hành động nguy hiểm

Ví dụ một payload PR chứa trạng thái `MERGED` có thể đến trễ; trước khi deploy hãy kiểm tra lại Bitbucket API và release policy. Nếu token CI bị lộ, người tấn công có thể tạo commit statuses giả; cần bảo vệ credential và xác minh nguồn status/runner.

## 18. Tình huống thực tế: từ push đến một thông báo phát hành

**Bối cảnh:** nhóm Checkout có repo private `shop-team/checkout-api`, nhánh `main` được bảo vệ. Một dịch vụ `team-hooks` nhận sự kiện để nhắc review và đồng bộ trạng thái CI; deployment production vẫn cần người phê duyệt.

### Giai đoạn A — Dev

1. Developer chạy Node receiver ở `127.0.0.1:3000` với dev secret.
2. Tạo chữ ký với payload mẫu và gửi `curl`; `202` khi đúng, `401` khi sai.
3. Bật HTTPS tunnel được phê duyệt, thêm Cloud webhook cho repo sandbox.
4. Chọn triggers `repo:push` và `pullrequest:created`.
5. Push commit lên branch thử, bật **View requests → Enable history**, xác minh event.
6. Mở PR thử, kiểm tra một thông báo dry-run được tạo.

### Giai đoạn B — Staging

1. Deploy receiver sau ingress HTTPS với **staging secret**.
2. Thay thao tác console bằng **durable queue**, worker idempotent.
3. Dùng PR staging để kiểm tra payload, request correlation và build statuses.
4. Giả lập worker fail rồi khởi động lại; bảo đảm job không biến mất hoặc chạy side effect trùng.
5. Thử scanner/CI fail; chắc chắn webhook không tự đánh dấu PR “approved” hay “ready to deploy”.

### Giai đoạn C — Production

1. Cấu hình webhook production trên repo thật theo change approval, chỉ nhận event cần dùng.
2. Theo dõi 2xx, 4xx/5xx, timeout, queue lag và alerts.
3. Trên `pullrequest:fulfilled`, worker kiểm tra destination `main`, merge commit và trạng thái release; **chỉ phát hành nếu policy cho phép**.
4. Ghi audit kết quả, người phê duyệt, artifact version và rollback metadata.
5. Nếu có sự cố, disable webhook/đưa receiver vào dry-run theo runbook, đồng thời đảm bảo đã xử lý các event đang nằm trong queue.

### Điều kiện hoàn thành của bài tập

| Kiểm chứng | Bằng chứng cần có |
| --- | --- |
| Receiver chặn request giả | `401` với HMAC sai |
| Receiver nhận payload thử | `202` với HMAC đúng và repo/event hợp lệ |
| Bitbucket thực sự gửi request | Cloud **View requests** có event mới và status HTTP |
| Chọn đúng event | Log `X-Event-Key` khớp push/PR |
| Không kích hoạt side effect sai | Dev/staging chỉ dry-run hoặc sandbox |
| Chịu retry | Job idempotent, không tạo ticket/deploy trùng |
| Tuân thủ chính sách CI/CD | Không merge/deploy khi merge checks hoặc release policy chưa đạt |
| Bảo mật | TLS, HMAC, secrets/scopes, log đã làm sạch |

## 19. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý an toàn |
| --- | --- | --- |
| Không có request nào trong Cloud history | Chưa **Enable history**, webhook inactive hoặc chưa phát event mới | Bật history, kiểm tra Active/Triggers, tạo event mới |
| Push thành công nhưng không có `repo:push` | Webhook chọn sai trigger, repo sai, payload lớn | Kiểm tra trigger, repository và giới hạn **256 KB** |
| URL là `localhost`, Cloud không gọi được | Localhost chỉ có trên máy developer | Dùng HTTPS dev/staging host hoặc tunnel được cho phép |
| `NETWORK ERROR` | DNS, firewall, IP allowlist, route, TLS lỗi | Kiểm tra ingress, DNS/cert và egress tới receiver |
| `TIMEOUT` | Receiver xử lý quá lâu hoặc mạng chậm | Acknowledge trong **10 giây**, enqueue rồi xử lý sau |
| `401` ở receiver | Thiếu/sai `X-Hub-Signature`, secret khác | Kiểm tra raw body/secret và rotation |
| `403` ở receiver | Repository/hook không thuộc allowlist hoặc policy từ chối | Kiểm tra subject repo và quyền thực tế |
| `404` | URL path sai, reverse proxy chuyển sai | Kiểm tra route và URL trong webhook |
| `405` | Endpoint chỉ hỗ trợ GET | Receiver phải nhận POST |
| `413` | Body vượt giới hạn receiver | Kiểm tra kích thước, phân luồng và khả năng Cloud |
| `429` | Rate limit hoặc queue quá tải | Tăng năng lực có kiểm soát; đừng mặc định Cloud retry 429 |
| `500` rồi cùng event xuất hiện nhiều lần | Cloud tự retry với 5xx | Sửa lỗi và dùng idempotency |
| `200` nhưng thông báo/Jira không cập nhật | Receiver trả thành công trước khi job được lưu hoặc worker fail | Kiểm tra queue/outbox và downstream logs |
| Cùng một CI job chạy hai lần | Hai triggers/attempts hoặc Pipelines + webhook cùng đánh thức | Dedup theo repo/SHA/job, giảm trigger trùng |
| Chữ ký hợp lệ local nhưng Cloud thật fail | JSON bị format lại trước HMAC, sai UTF-8, secret giữa hai môi trường khác | Kiểm tra **raw bytes** và secret map |
| Tên nhánh/PR không parse được | Giả định field luôn tồn tại, gặp `new:null` khi xóa branch | Validate schema, null handling |
| Push lớn nhưng mảng commits thiếu | Cloud chỉ đưa tối đa 5 commit gần nhất/changes | Truy vấn API để lấy danh sách đầy đủ |
| Không thấy nút **Test connection** trong Cloud | Đây là workflow **Data Center** | Cloud: phát sự kiện thật và dùng View requests |
| Data Center Test connection pass nhưng không có event | Chỉ thử connectivity, trigger/receiver vẫn có thể sai | Tạo push/PR thật và xem Event log |
| Data Center webhook bị skip | Circuit breaker, nhiều request in-flight | Xem Event log, server log/JMX, cấu hình admin |
| Data Center không kết nối URL nội bộ | DNS/proxy/egress policy hoặc TLS instance | Kiểm tra từ host Bitbucket, không từ laptop đơn thuần |
| Bot gửi tin trùng sau deploy | Replay/retry không dedup | Durable inbox + idempotency key |
| Webhook POST có 2xx nhưng PR không merge được | Merge checks và quyền PR độc lập với delivery | Xem reviewer, builds, tasks và branch restrictions |
| Rotate secret xong toàn bộ delivery 401 | Bitbucket và receiver chưa đồng bộ secret | Thực hiện lại rotation có kiểm soát, thử event |

### Thứ tự chẩn đoán nên làm

1. **Nền tảng:** Cloud hay Data Center? Menu Test/History nào được hỗ trợ?
2. **Cấu hình:** đúng repo, event triggers, Active, URL/path, Secret?
3. **Sự kiện:** đã tạo một push/PR thật **sau khi bật history** chưa?
4. **Delivery:** Cloud View requests hoặc Data Center Event log báo HTTP/status gì?
5. **Mạng:** DNS, TLS, firewall/egress/IP allowlist, reverse proxy có ổn?
6. **Authentication:** HMAC raw bytes, thuật toán, secret, repo allowlist đúng?
7. **Ứng dụng:** parse JSON, xử lý null, routing event, giới hạn size và latency?
8. **Nghiệp vụ:** job đã enqueue, worker đã xử lý, có duplicate hoặc dead-letter?
9. **Chính sách:** PR/CI/merge checks/deploy permissions có cho phép side effect không?
10. **Đối chiếu:** lưu request ID, SHA, PR ID và kết quả kiểm tra; không log secret.

## 20. Câu hỏi tự kiểm tra

1. **Webhook Cloud là HTTP polling hay server chủ động POST?** Bitbucket chủ động gửi POST khi có event, không cần consumer liên tục polling.
2. **Vì sao Cloud không gửi được tới `http://localhost:3000` trên laptop?** `localhost` là loopback của máy chạy receiver, không phải endpoint truy cập từ hạ tầng Cloud.
3. **Cloud có chắc có nút Test connection giống Data Center không?** Không nên giả định; dùng View requests và trigger event thật theo hướng dẫn Cloud.
4. **Nên kiểm tra HMAC trước hay sau khi JSON.parse?** Trên **raw body**, trước khi parse/format lại và trước side effect.
5. **Header dùng nhận diện loại sự kiện Cloud là gì?** `X-Event-Key`.
6. **Header nào chứa chữ ký khi webhook có Secret?** `X-Hub-Signature`.
7. **Cloud timeout sau bao lâu nếu chưa có HTTP response?** Theo tài liệu Troubleshoot webhooks: **10 giây**.
8. **Cloud có thể tự retry mấy lần với HTTP 5xx?** Tối đa **hai lần thêm** sau lần gửi đầu theo tài liệu.
9. **Nếu receiver trả 202 nhưng worker thất bại sau đó, Cloud có biết không?** Không chỉ qua 202; cần durable queue, monitoring và retry nội bộ.
10. **`X-Request-UUID` có thay thế được business idempotency key không?** Không nên; dùng để correlation, dedup phải căn cứ vào ý nghĩa sự kiện.
11. **Payload `repo:push` có chắc chứa mọi commit của một push lớn không?** Không; mảng commits trong changes chỉ có thể chứa tối đa 5 commit gần nhất.
12. **Data Center Test connection pass có chứng minh PR merged webhook sẽ deploy đúng không?** Không; phải thử event và policy end-to-end.
13. **Tại sao Data Center có thể skip webhook dù URL khỏe trở lại?** Circuit breaker/công suất in-flight và trạng thái instance.
14. **Một event `pullrequest:fulfilled` có cho phép bỏ qua merge checks khi deploy không?** Không; kiểm tra trạng thái PR, artifact và release permissions.
15. **Có nên tắt TLS certificate verification để vượt lỗi staging không?** Không nên; cấu hình certificate chain/CA tin cậy.

## 21. Checklist kiểm thử và phát hành webhook

**Cấu hình**

- [ ] Đã xác định đúng Cloud/Data Center và phạm vi project/repository.
- [ ] URL HTTPS, route POST và DNS đúng; không dùng localhost trực tiếp cho Cloud.
- [ ] Chỉ chọn triggers thực sự cần dùng, webhook Active khi kiểm thử.
- [ ] Secret ngẫu nhiên được lưu ở secret manager, không lưu trong Git.
- [ ] TLS validation hoạt động, ingress/egress/firewall cho phép địa chỉ phù hợp.

**Kiểm thử dev**

- [ ] Receiver trả 2xx với payload HMAC đúng và repo/event hợp lệ.
- [ ] Receiver trả 401 với thiếu/sai signature, 400/403 với input không hợp lệ.
- [ ] Đã thử raw-body HMAC, Unicode, thay đổi whitespace, JSON lỗi và payload lớn.
- [ ] Đã thử push/PR thật ở repository đào tạo.
- [ ] Cloud View requests đã bật history trước khi tạo event, xem View details được.
- [ ] Đã đối chiếu event key, SHA, PR ID, request UUID và status receiver.

**Độ tin cậy**

- [ ] Receiver phản hồi trước timeout Cloud và **ghi job bền vững trước 2xx** trong production.
- [ ] Có idempotency, retry nội bộ, dead-letter và reconciliation khi mất event.
- [ ] Không phụ thuộc mảng commits 5 phần tử cho push lớn.
- [ ] Có monitor 401/403/5xx, TIMEOUT, NETWORK ERROR và queue lag.
- [ ] Data Center (nếu dùng) đã xem Event log/circuit breaker.

**Bảo mật và CI/CD**

- [ ] Đã kiểm tra chính sách token/scopes tối thiểu, TLS và chống SSRF/command injection.
- [ ] Không log secret, raw private payload hoặc dữ liệu khách hàng trái chính sách.
- [ ] Tách dev/staging/production URL và secret, đã có kế hoạch rotate.
- [ ] Không cho webhook tự merge/deploy trái branch restrictions, merge checks và release policy.
- [ ] Đã kiểm tra duplicate triggers giữa Pipelines và webhook CI bên ngoài.
- [ ] Có rollback/dry-run và người chịu trách nhiệm khi downstream lỗi.

## 22. Tổng kết và tài liệu tham khảo

**Kiểm thử webhook thành công gồm bốn bằng chứng:** **(1)** Bitbucket đã sinh event phù hợp, **(2)** request thực sự tới receiver và vượt xác thực, **(3)** receiver phản hồi nhanh và ghi công việc an toàn, **(4)** tác động nghiệp vụ đúng, không lặp và không vượt quyền.

- Trên **Cloud**, tạo webhook ở **repository settings**, dùng **View requests → Enable history** rồi trigger **sự kiện thật** để xem status, headers, body và attempts.
- Cloud có **timeout 10 giây**, **retry 5xx tối đa hai lần thêm** và **giới hạn payload 256 KB** theo tài liệu hỗ trợ; vì vậy receiver cần phản hồi nhanh và có đường xử lý mất/sai/trùng sự kiện.
- **Secret + HMAC SHA-256 trên raw body + HTTPS** là nền tảng xác thực; không dùng IP allowlist hoặc status 2xx làm bằng chứng duy nhất.
- Trên **Data Center**, có **Test connection**, **Event log**, project-level webhooks và **circuit breaker**; phải kiểm tra theo phiên bản instance.
- Webhook là cầu nối tới **CI, thông báo, Jira và quy trình phát hành**, không thay thế **Pipelines, code review, branch protections hoặc merge checks**.

**Nguồn Atlassian và tài liệu kỹ thuật chính thức:**

1. [Atlassian — Manage webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — tạo webhook, 50 webhooks/repository, trigger, HTTPS, HMAC và vector kiểm chứng signature.
2. [Atlassian — Troubleshoot webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/) — **View requests**, **Enable history**, HTTP status, retries 5xx, 10s timeout, 256 KB payload.
3. [Atlassian — Event payloads, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — headers `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number`, schema push/PR.
4. [Atlassian — Create and trigger a webhook tutorial](https://support.atlassian.com/bitbucket-cloud/docs/create-and-trigger-a-webhook/) — vòng tạo/trigger webhook Cloud.
5. [Atlassian — Verify webhook signature using Python](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/) — đọc headers/raw payload từ Request History để đối chiếu HMAC.
6. [Atlassian — Bitbucket Cloud REST API, Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — quản lý webhook bằng API và scopes.
7. [Atlassian — Bitbucket Cloud REST API, Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — liên kết CI build status với commit SHA.
8. [Atlassian — Manage webhooks, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/manage-webhooks-1791787843.html) — Test connection, Event log, project/repository hooks, URL variables, circuit breaking.
9. [Atlassian — Bitbucket Data Center REST API, Test webhook](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/) — endpoint kiểm tra kết nối ở cấp repository.
10. [Atlassian — Bitbucket webhook infrastructure updates](https://developer.atlassian.com/cloud/bitbucket/bitbucket-webhooks-update/) — thay đổi IP nguồn, khuyến nghị kiểm tra dải Atlassian mới.
11. [Git — git-push](https://git-scm.com/docs/git-push) — phát sinh thay đổi Git trên nhánh thử.

*Lưu ý phiên bản:* Bài được viết theo tài liệu Atlassian đối chiếu **tháng 12/2026**. Cơ chế/giới hạn delivery và menu có thể thay đổi; luôn kiểm tra theo **Cloud hoặc phiên bản Data Center đang vận hành**. Không thực hiện những thử nghiệm có khả năng tạo deployment, ghi dữ liệu production hay tiết lộ secret nếu chưa được phê duyệt.
