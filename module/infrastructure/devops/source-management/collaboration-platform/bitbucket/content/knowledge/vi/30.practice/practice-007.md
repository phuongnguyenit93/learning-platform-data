# Nhận webhook và cập nhật báo cáo Code Insights cho đúng commit

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review. Người học áp dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Thực hành.  
> **Phạm vi:** Bitbucket Cloud repository push webhook, webhook receiver, xử lý sự kiện bất đồng bộ và Code Insights Reports API. Ví dụ dùng Node.js, Express, BullMQ/Redis và scanner giả lập; workspace, repository, token, commit SHA và findings đều là dữ liệu lab.  
> **Ngày tham chiếu:** 15/12/2026. Event payload, API scopes, limits và giao diện có thể thay đổi; đối chiếu tài liệu Atlassian hiện hành trước khi triển khai production.

## Mục tiêu thực hành

Sau bài học, người học có thể:

1. Tạo repository webhook cho sự kiện push và cấu hình endpoint HTTPS.
2. Xác thực webhook bằng HMAC SHA-256 trên raw request body.
3. Đọc X-Event-Key, X-Hook-UUID, X-Request-UUID và X-Attempt-Number.
4. Phân tích repo:push payload để lấy branch head commit từ changes[].new.target.hash.
5. Bỏ qua branch deletion và tag events khi chỉ cần scan branch.
6. Nhận biết commits[] có thể bị truncate và chọn đúng API khi cần xử lý toàn bộ commit range.
7. Ghi webhook event vào durable queue và trả response nhanh.
8. Thiết kế idempotency để retry không tạo nhiều scan/report trùng.
9. Chạy scanner trên đúng commit SHA đã nhận từ webhook.
10. Tạo hoặc cập nhật Code Insights report bằng REST API.
11. Gắn annotations vào đúng file, dòng và commit.
12. Dùng report ID và annotation external IDs ổn định để cập nhật kết quả.
13. Xử lý report/annotation limits, findings cũ và API retry.
14. Xác minh report xuất hiện trong pull request có chứa commit tương ứng.
15. Chẩn đoán lỗi webhook signature, delivery timeout, API authentication và report gắn nhầm commit.

## 1. Kiến trúc bài thực hành

Bài lab xây dựng một luồng tích hợp giữa Bitbucket Cloud và hệ thống phân tích mã:

1. Developer push code lên branch.
2. Bitbucket gửi repo:push webhook tới HTTPS endpoint.
3. Receiver xác thực chữ ký HMAC, kiểm tra event và trích commit SHA mới.
4. Receiver ghi một hoặc nhiều scan jobs vào queue bền vững rồi trả HTTP 202.
5. Worker lấy job, checkout/scan đúng commit SHA và tạo kết quả phân tích.
6. Worker gọi Code Insights Reports API để upsert report vào commit đó.
7. Worker gửi annotations có finding ID ổn định vào report.
8. Reviewer mở pull request chứa commit đó và xem report/annotations trong Code Insights.

```mermaid
flowchart TD
    A["Developer push branch"] --> B["Bitbucket Cloud repo:push"]
    B --> C["HTTPS webhook receiver"]
    C --> D{"HMAC hợp lệ?"}
    D -- "Không" --> E["401: từ chối"]
    D -- "Có" --> F["Parse changes[].new.target.hash"]
    F --> G["Lưu job vào durable queue"]
    G --> H["HTTP 202 Accepted"]
    G --> I["Worker lấy job"]
    I --> J["Checkout và scan đúng commit SHA"]
    J --> K["PUT Code Insights report"]
    K --> L["POST annotations theo batch"]
    L --> M["Xác minh report theo commit"]
    M --> N["Pull request hiển thị report và annotations"]
```

### 1.1. Vì sao cần tách receiver và worker?

Webhook sender chờ phản hồi HTTP trong thời gian ngắn. Atlassian ghi nhận request có thể timeout nếu server không phản hồi trong 10 giây; response 5xx có thể được gửi lại tối đa hai lần. Scanner có thể mất vài phút và API có thể tạm thời lỗi, vì vậy không chạy toàn bộ quá trình scan ngay trong request handler.

Receiver chỉ nên xác thực request, parse payload, kiểm tra repository/event được phép, xác định commit SHA, ghi job bền vững vào queue và trả 2xx sau khi queue đã nhận job.

Worker xử lý scan, API calls, retry và ghi log. Nếu queue không ghi được, receiver trả 503 để Bitbucket có cơ hội gửi lại. Không trả 202 trước khi job được lưu thành công.

### 1.2. Dữ liệu và hệ thống cần chuẩn bị

| Thành phần | Mục đích | Chuẩn bị |
| --- | --- | --- |
| Bitbucket Cloud repository | Phát sinh push events | Repository lab có branch main và feature branch |
| Webhook URL | Nhận event | HTTPS endpoint có certificate hợp lệ |
| Webhook secret | Xác thực payload | Chuỗi ngẫu nhiên entropy cao, lưu trong secret manager |
| Node.js | Chạy receiver/worker | Node.js LTS được tổ chức hỗ trợ |
| Express | HTTP endpoint | Middleware nhận raw body |
| Redis + BullMQ | Durable queue | Redis lab hoặc dịch vụ queue được quản lý |
| Scanner | Phân tích commit | Script giả lập hoặc SAST/test scanner |
| Bitbucket API credential | Ghi Code Insights | OAuth/API token/access token có quyền cần thiết |
| Report ID | Định danh scanner trong Code Insights | Ví dụ org-sast |
| Finding external ID | Upsert annotations | ID ổn định theo rule/path/fingerprint |

Không đưa webhook secret, API token, Basic Authorization header hoặc private key vào source code, YAML pipeline, log hay commit.

## 2. Tạo repository webhook trong Bitbucket Cloud

### 2.1. Tạo endpoint

Ví dụ endpoint lab:

`https://insights.example.net/webhooks/bitbucket`

Endpoint phải truy cập được từ Bitbucket Cloud, dùng HTTPS với certificate được public certificate authority tin cậy, chấp nhận POST có JSON body, có giới hạn body phù hợp, trả phản hồi nhanh sau khi ghi job và có request logging.

Bitbucket Cloud webhook payload hiện được tài liệu troubleshooting nêu giới hạn 256 KB. Không bật Skip certificate verification chỉ để làm webhook hoạt động. Nếu endpoint dùng certificate tự ký, hãy triển khai certificate hợp lệ hoặc cấu hình TLS đúng cách.

### 2.2. Tạo webhook

1. Mở repository trong Bitbucket Cloud.
2. Chọn Repository settings → Webhooks.
3. Chọn Add webhook.
4. Nhập tên, ví dụ Code Insights scanner.
5. Nhập URL endpoint.
6. Tạo secret token có entropy cao và lưu ở secret manager.
   Sau khi lưu, secret không thể được xem lại trong giao diện; nếu bị mất, tạo/rotate secret mới rồi cập nhật đồng thời ở receiver.
7. Chọn trigger Repository push.
8. Giữ certificate verification được bật.
9. Save webhook.
10. Thực hiện một push thử để xác nhận delivery.

Repository administrator là người có quyền tạo webhook cho repository. Bitbucket Cloud hiện cho phép tối đa 50 webhooks trên một repository; kiểm tra tài liệu hiện hành nếu tổ chức có nhiều integration.

### 2.3. Header của webhook request

Bitbucket Cloud gửi các header quan trọng:

| Header | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| X-Event-Key | Loại event, ví dụ repo:push | Chọn parser/handler |
| X-Hook-UUID | UUID của webhook | Truy vết webhook configuration |
| X-Request-UUID | UUID của request delivery | Idempotency và correlation |
| X-Attempt-Number | Số lần Bitbucket gửi request | Phân biệt lần gửi đầu và retry |
| X-Hub-Signature | HMAC signature của raw payload | Xác thực body |

Không chỉ dựa vào địa chỉ IP hoặc User-Agent để xác thực webhook. Dùng secret và HMAC signature; có thể bổ sung IP allowlist theo chính sách mạng.

## 3. Đọc đúng repo:push payload

### 3.1. Cấu trúc chính

Push event có event key repo:push. Payload chứa actor, repository và push.changes. Mỗi change mô tả một reference được cập nhật.

Các trường cần chú ý:

- repository.full_name: workspace/repository định danh nguồn.
- push.changes[]: danh sách branch/tag refs được cập nhật trong push.
- change.new.type: loại ref, ví dụ branch hoặc tag.
- change.new.name: tên ref.
- change.new.target.hash: commit head sau push.
- change.old.target.hash: commit head trước push nếu có.
- change.forced: push có force hay không.
- change.new: có thể là null khi branch bị xóa.
- change.commits: danh sách tối đa 5 commit gần nhất trong payload.
- change.truncated: cho biết danh sách commits đã bị cắt ngắn.

Ví dụ payload rút gọn:

```json
{
  "actor": {
    "display_name": "Developer One"
  },
  "repository": {
    "full_name": "commerce/payment-api",
    "slug": "payment-api"
  },
  "push": {
    "changes": [
      {
        "created": false,
        "forced": false,
        "closed": false,
        "old": {
          "target": {
            "hash": "1111111111111111111111111111111111111111"
          }
        },
        "new": {
          "type": "branch",
          "name": "feature/retry-payment",
          "target": {
            "type": "commit",
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788"
          }
        },
        "commits": [
          {
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788",
            "message": "Add retry handling"
          }
        ],
        "truncated": false
      }
    ]
  }
}
```

### 3.2. Lấy đúng commit SHA

Đối với mỗi branch change, commit head sau push nằm tại:

`change.new.target.hash`

Không dùng các giá trị sau làm commit đích của report:

- change.old.target.hash: đây là commit trước push.
- Tên branch như main hoặc feature/retry-payment.
- repository.mainbranch: default branch không nhất thiết là branch được push.
- PR destination commit: đó là code ở nhánh đích, không phải source commit đang được scan.
- Commit đầu tiên trong change.commits[]: thứ tự và nội dung mảng này không phải cách đáng tin cậy để xác định head.

Nếu chỉ cần report cho trạng thái mới nhất của branch, dùng change.new.target.hash. Đây là SHA của ref sau push và là commit cần scan.

### 3.3. Branch deletion, tag và force push

| Trường hợp | Payload | Hành động |
| --- | --- | --- |
| Push branch bình thường | new.type = branch, new.target.hash có giá trị | Queue scan cho head SHA |
| Tạo branch | old = null, new.type = branch | Queue scan cho head SHA |
| Xóa branch | new = null | Không tạo scan job |
| Push tag | new.type = tag | Bỏ qua nếu policy chỉ scan branch |
| Force push | forced = true, new.target.hash là head mới | Scan commit mới; không dùng old SHA |
| Một push cập nhật nhiều refs | changes[] có nhiều phần tử | Xử lý từng branch ref, dedupe theo commit SHA |

Một commit có thể xuất hiện ở nhiều branch trong cùng một push. Dedupe theo repository + commit + scanner revision để tránh scan cùng một SHA nhiều lần.

### 3.4. Payload không chứa mọi commit

Bitbucket Cloud chỉ đưa tối đa 5 commits gần nhất vào mỗi change payload. Nếu push có nhiều hơn 5 commits, truncated được đặt thành true.

- Nếu chỉ cập nhật Code Insights cho branch head, new.target.hash vẫn đủ để xác định đúng commit.
- Nếu cần report cho từng commit trong push, dùng API commits link của change để truy vấn commit range và xử lý pagination.
- Không giả định commits[] là toàn bộ commit history.
- Khi force push, danh sách commits phản ánh reference mới; các commit bị loại bỏ trong rebase/force push không nằm trong danh sách đó.

## 4. Xác thực HMAC trước khi parse payload

### 4.1. Cách Bitbucket ký webhook

Khi webhook secret được cấu hình, Bitbucket Cloud tạo HMAC từ raw payload body và secret. Chữ ký được gửi trong X-Hub-Signature theo dạng:

`sha256=<hex-digest>`

Tại thời điểm tài liệu tham chiếu, Bitbucket Cloud gửi HMAC SHA-256. Header có trường method để chỉ thuật toán; code cần đọc method và chỉ cho phép thuật toán nằm trong allowlist được hỗ trợ.

**Phải xác thực raw body trước khi parse hoặc format JSON.** Chỉ một thay đổi whitespace/encoding cũng có thể làm digest khác.

### 4.2. Ví dụ Node.js xác minh chữ ký

```javascript
import { createHmac, timingSafeEqual } from "node:crypto";

export function verifyBitbucketSignature(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret || !signatureHeader) {
    return false;
  }

  const parts = signatureHeader.split("=", 2);
  if (parts.length !== 2) return false;

  const method = parts[0];
  const suppliedHex = parts[1];

  // Current Bitbucket Cloud webhook documentation specifies sha256.
  // Extend this allowlist only when the provider documents another method.
  if (method !== "sha256") return false;
  if (!/^[0-9a-f]{64}$/i.test(suppliedHex)) return false;

  const expected = createHmac(method, secret)
    .update(rawBody)
    .digest();

  const supplied = Buffer.from(suppliedHex, "hex");

  return supplied.length === expected.length &&
    timingSafeEqual(expected, supplied);
}
```

Dùng timingSafeEqual để so sánh digest. Không dùng phép so sánh chuỗi thông thường cho signature. Secret phải được lưu trong secret manager hoặc environment secret; không ghi ra log.

### 4.3. Kiểm tra request sau khi signature hợp lệ

Sau khi signature pass:

1. Đọc X-Event-Key.
2. Đọc X-Hook-UUID và X-Request-UUID.
3. Parse JSON từ raw body.
4. Kiểm tra repository thuộc allowlist workspace/repository.
5. Kiểm tra event type được hỗ trợ.
6. Trích commit SHA và tạo job.
7. Ghi job vào queue.
8. Chỉ trả 202 sau khi queue persist thành công.

Nếu signature sai, trả 401. Nếu body JSON không hợp lệ, trả 400. Nếu queue không ghi được, trả 503 để Bitbucket có thể retry.

## 5. Tạo webhook receiver bằng Express và BullMQ

### 5.1. Cài dependencies

Ví dụ lab dùng Node.js và Redis:

```bash
npm init -y
npm install express bullmq ioredis
```

Tạo file webhook-server.mjs. Đặt các biến môi trường:

- PORT
- BITBUCKET_WEBHOOK_SECRET
- REDIS_URL
- SCANNER_REVISION

Không đặt secret trực tiếp trong file .mjs.

### 5.2. Receiver code

```javascript
import express from "express";
import { createHmac, timingSafeEqual } from "node:crypto";
import { Queue } from "bullmq";
import IORedis from "ioredis";

const app = express();
const redis = new IORedis(process.env.REDIS_URL, {
  maxRetriesPerRequest: null
});

const queue = new Queue("bitbucket-code-insights", {
  connection: redis
});

const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const scannerRevision = process.env.SCANNER_REVISION || "v1";

function verifySignature(rawBody, header) {
  if (!Buffer.isBuffer(rawBody) || !secret || !header) return false;

  const parts = header.split("=", 2);
  if (parts.length !== 2) return false;

  const method = parts[0];
  const suppliedHex = parts[1];

  if (method !== "sha256") return false;
  if (!/^[0-9a-f]{64}$/i.test(suppliedHex)) return false;

  const expected = createHmac(method, secret)
    .update(rawBody)
    .digest();

  const supplied = Buffer.from(suppliedHex, "hex");

  return supplied.length === expected.length &&
    timingSafeEqual(expected, supplied);
}

function makeScanJobs(payload, requestId, hookId) {
  const fullName = payload.repository?.full_name || "";
  const repoParts = fullName.split("/");

  if (repoParts.length !== 2 || !repoParts[0] || !repoParts[1]) {
    throw new Error("Invalid repository.full_name");
  }

  const workspace = repoParts[0];
  const repoSlug = repoParts[1];
  const changes = payload.push?.changes || [];
  const jobs = [];
  const seen = new Set();

  for (const change of changes) {
    const ref = change.new;

    // Branch deletion has new=null. Tags are outside this lab's scope.
    if (!ref || ref.type !== "branch") continue;

    const commit = ref.target?.hash;
    if (!commit || !/^[0-9a-f]{40}$/i.test(commit)) {
      throw new Error("Missing or invalid full commit SHA");
    }

    if (seen.has(commit)) continue;
    seen.add(commit);

    const jobId = [
      workspace,
      repoSlug,
      commit,
      scannerRevision
    ].join("-");

    jobs.push({
      name: "scan-commit",
      data: {
        workspace,
        repoSlug,
        branch: ref.name,
        commit,
        forced: Boolean(change.forced),
        requestId,
        hookId,
        scannerRevision
      },
      opts: {
        jobId,
        attempts: 4,
        backoff: {
          type: "exponential",
          delay: 5000
        },
        removeOnComplete: {
          age: 7 * 24 * 60 * 60
        },
        removeOnFail: false
      }
    });
  }

  return jobs;
}

// Keep raw body for HMAC validation. Do not add express.json() before this route.
app.post(
  "/webhooks/bitbucket",
  express.raw({
    type: "application/json",
    limit: "256kb"
  }),
  async (req, res) => {
    const signature = req.get("X-Hub-Signature");

    if (!verifySignature(req.body, signature)) {
      return res.sendStatus(401);
    }

    const eventKey = req.get("X-Event-Key") || "";
    const requestId = req.get("X-Request-UUID") || "";
    const hookId = req.get("X-Hook-UUID") || "";

    if (!requestId || !hookId) {
      return res.sendStatus(400);
    }

    if (eventKey !== "repo:push") {
      return res.sendStatus(204);
    }

    let payload;
    try {
      payload = JSON.parse(req.body.toString("utf8"));
    } catch {
      return res.sendStatus(400);
    }

    let jobs;
    try {
      jobs = makeScanJobs(payload, requestId, hookId);
    } catch (error) {
      console.error("Invalid push payload:", error.message);
      return res.sendStatus(400);
    }

    try {
      if (jobs.length > 0) {
        await queue.addBulk(jobs);
      }

      // Acknowledge only after the jobs are persisted in Redis.
      return res.sendStatus(202);
    } catch (error) {
      console.error("Unable to persist webhook jobs:", error.message);
      return res.sendStatus(503);
    }
  }
);

const port = Number(process.env.PORT || 3000);
app.listen(port, () => {
  console.log("Webhook receiver listening on port " + port);
});
```

Đây là skeleton cho lab; trước production cần bổ sung allowlist repository, structured logging, metrics, queue monitoring, Redis persistence/backup và quản lý secret. Không log raw payload nếu payload có dữ liệu nội bộ không cần thiết.

### 5.3. Vì sao job ID không chứa branch name?

Một commit có thể được trỏ tới bởi nhiều branches. Code Insights report được gắn vào commit SHA, không phải branch. Vì vậy job identity nên dựa trên workspace, repository slug, commit SHA và scanner revision/configuration.

Nếu scanner rule set thay đổi đáng kể, tăng SCANNER_REVISION để cho phép scan lại cùng commit. Nếu chỉ retry delivery, BullMQ giữ cùng job ID để tránh enqueue cùng công việc nhiều lần.

## 6. Chọn đúng commit cho Code Insights

### 6.1. Push webhook: dùng branch head mới

Với repo:push, report cho trạng thái mới nhất của branch nên gắn với:

`change.new.target.hash`

Ví dụ:

| Trường | Giá trị | Có dùng làm report commit không? |
| --- | --- | --- |
| change.old.target.hash | 1111... | Không, đây là head trước push |
| change.new.target.hash | a81f... | Có, đây là head sau push |
| change.new.name | feature/retry-payment | Không, đây là tên branch |
| repository.mainbranch.name | main | Không nhất thiết là branch vừa push |
| change.commits[0].hash | Một commit trong danh sách | Không dùng để suy ra head nếu chưa xác minh |

Nếu push cập nhật 3 commits và chỉ cần report tổng hợp cho trạng thái branch mới, scan new.target.hash. Report sẽ gắn với commit head đó.

### 6.2. Nếu webhook là pull request event

Pull request event chứa:

- pullrequest.source.commit.hash: commit head của source branch.
- pullrequest.destination.commit.hash: commit head của destination branch.
- pullrequest.merge_commit.hash: commit merge nếu PR đã được merge.

Nếu scanner chạy theo PR event, chọn source commit hash khi muốn phân tích code do PR đề xuất. Không gắn report cho destination commit chỉ vì PR hướng tới main. Nếu muốn phân tích merge result sau khi PR đã merge, đó là một workflow riêng và cần dùng merge commit hash.

Lưu ý: ví dụ event payload của pull request có thể hiển thị source commit hash ở dạng rút gọn. Reports API cần commit định danh chính xác; nếu hash trong payload không đầy đủ, truy vấn source branch/commit qua REST API để lấy full commit hash trước khi tạo report URL. Không tự nối thêm ký tự hoặc đoán SHA.

Nếu source repository là fork, xác định repository thực sự chứa source commit và bảo đảm API credential có quyền truy cập repository đó.

### 6.3. Không scan commit SHA do worker tự đoán

Webhook là snapshot của một lần thay đổi ref. Worker có thể bắt đầu xử lý sau khi branch đã nhận thêm commit mới. Không thay SHA từ event bằng git rev-parse origin/branch tại thời điểm worker chạy, vì khi đó worker có thể scan một commit khác với event đang xử lý.

Quy tắc:

- Job lưu nguyên commit SHA từ webhook.
- Scanner checkout đúng SHA đó.
- Report URL chứa đúng SHA đó.
- Nếu job cũ không còn cần xử lý vì có commit mới hơn, có thể đánh dấu obsolete bằng policy rõ ràng; không được ghi kết quả của commit cũ vào report path của commit mới.

### 6.4. Nếu cần report cho mọi commit trong push

commits[] trong webhook chỉ có tối đa 5 entries. Khi truncated = true:

1. Dùng change.links.commits.href hoặc endpoint commits tương ứng.
2. Gửi request đã xác thực.
3. Theo next URL để paginate cho tới khi hết dữ liệu.
4. Xác định commit range dựa trên old/new refs.
5. Tạo scan job cho từng commit cần xử lý.
6. Dedupe theo commit SHA và scanner revision.

Không tự tăng/giảm SHA hoặc suy ra commit list bằng cách chỉ đọc 5 entries trong payload.

## 7. Code Insights Reports API

### 7.1. Report là tài nguyên gắn với commit

Code Insights cung cấp report, metrics và annotations cho code review. Reports API có đường dẫn dạng:

```text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

Đường dẫn chứa commit là phần quyết định report được gắn vào commit nào. Report không được tạo cho branch name hoặc pull request ID.

### 7.2. Report ID ổn định

Ví dụ report ID:

`org-sast`

ID phải unique giữa các reports của cùng một commit. Nên prefix bằng tên hệ thống để tránh trùng với scanner/integration khác.

- Lần đầu PUT tạo report.
- PUT lại cùng report ID trên cùng commit cập nhật report hiện có.
- Cùng report ID trên một commit khác là report khác vì commit path khác.
- GET reports theo commit có thể dùng để kiểm tra report đã được tạo.

Không sinh UUID mới mỗi lần retry nếu muốn upsert. Dùng ID ổn định theo scanner.

### 7.3. Payload report

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| title | Tên report | SAST security scan |
| details | Mô tả kết quả | 3 vulnerabilities found |
| report_type | Nhóm report | SECURITY |
| reporter | Tên hệ thống tạo report | org-sast |
| result | Trạng thái tổng thể | PASSED, FAILED, PENDING |
| link | URL mở kết quả đầy đủ | Link tới scanner run |
| data | Metrics hiển thị trên report | Count, duration, coverage |

Report data có thể có tối đa 10 elements. Hãy luôn gửi ít nhất một metric để tạo summary dễ đọc.

Các report_type thường dùng gồm SECURITY, COVERAGE, TEST, BUG. Metrics có thể dùng các kiểu BOOLEAN, DATE, DURATION, LINK, NUMBER, PERCENTAGE, TEXT.

### 7.4. Ví dụ report payload

```json
{
  "title": "SAST security scan",
  "details": "The scanner found 2 vulnerabilities in this commit.",
  "report_type": "SECURITY",
  "reporter": "org-sast",
  "link": "https://scanner.example.net/runs/run-2026-001",
  "result": "FAILED",
  "data": [
    {
      "title": "Findings",
      "type": "NUMBER",
      "value": 2
    },
    {
      "title": "High or critical",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Scan duration",
      "type": "DURATION",
      "value": 18300
    }
  ]
}
```

DURATION dùng milliseconds. PERCENTAGE dùng số từ 0 đến 100. BOOLEAN phải là JSON boolean, không phải chuỗi "true".

## 8. Tạo report và annotations bằng worker

### 8.1. Cài đặt worker

Tạo file insights-worker.mjs. Worker dùng cùng Redis connection và queue name với receiver. Trong ví dụ, runScannerForCommit() là adapter cần thay bằng công cụ SAST/test thật của tổ chức.

```javascript
import { Worker } from "bullmq";
import IORedis from "ioredis";

const redis = new IORedis(process.env.REDIS_URL, {
  maxRetriesPerRequest: null
});

const queueName = "bitbucket-code-insights";
const reportId = "org-sast";
const authHeader = process.env.BITBUCKET_AUTH_HEADER;

if (!authHeader) {
  throw new Error("BITBUCKET_AUTH_HEADER is required");
}

function reportUrl(job) {
  return (
    "https://api.bitbucket.org/2.0/repositories/" +
    encodeURIComponent(job.workspace) + "/" +
    encodeURIComponent(job.repoSlug) +
    "/commit/" + encodeURIComponent(job.commit) +
    "/reports/" + encodeURIComponent(reportId)
  );
}

async function apiRequest(url, options) {
  const response = await fetch(url, {
    ...options,
    headers: {
      Authorization: authHeader,
      Accept: "application/json",
      ...(options.headers || {})
    }
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(
      "Bitbucket API returned " + response.status + ": " + body
    );
  }

  return response;
}

function mapFinding(finding) {
  if (!finding.fingerprint || !finding.path) {
    throw new Error("Finding fingerprint and repository path are required");
  }
  if (finding.line !== undefined &&
      (!Number.isInteger(finding.line) || finding.line < 1)) {
    throw new Error("Finding line must be a 1-based positive integer");
  }

  const allowedSeverity = new Set([
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "LOW"
  ]);

  const severity = String(finding.severity || "MEDIUM").toUpperCase();
  const safeSeverity = allowedSeverity.has(severity)
    ? severity
    : "MEDIUM";

  return {
    external_id: finding.fingerprint,
    title: finding.ruleName,
    annotation_type: "VULNERABILITY",
    summary: finding.message,
    details: finding.description || finding.message,
    severity: safeSeverity,
    path: finding.path,
    line: finding.line
  };
}

async function publishReport(job, scan) {
  const findings = scan.findings || [];
  const criticalOrHigh = findings.filter((finding) => {
    const severity = String(finding.severity || "").toUpperCase();
    return severity === "CRITICAL" || severity === "HIGH";
  }).length;

  const report = {
    title: "SAST security scan",
    details: findings.length === 0
      ? "No security findings were reported."
      : findings.length + " finding(s) were reported.",
    report_type: "SECURITY",
    reporter: "org-sast",
    link: scan.reportUrl,
    result: criticalOrHigh > 0 ? "FAILED" : "PASSED",
    data: [
      {
        title: "Findings",
        type: "NUMBER",
        value: findings.length
      },
      {
        title: "High or critical",
        type: "NUMBER",
        value: criticalOrHigh
      },
      {
        title: "Duration",
        type: "DURATION",
        value: scan.durationMs
      }
    ]
  };

  const url = reportUrl(job);

  await apiRequest(url, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(report)
  });

  // Code Insights allows up to 1000 annotations per report.
  // Keep the most severe findings if the scanner produces more.
  const orderedFindings = [...findings].sort((a, b) => {
    const rank = {
      CRITICAL: 4,
      HIGH: 3,
      MEDIUM: 2,
      LOW: 1
    };
    const aRank = rank[String(a.severity).toUpperCase()] || 0;
    const bRank = rank[String(b.severity).toUpperCase()] || 0;
    return bRank - aRank;
  });

  const annotations = orderedFindings
    .slice(0, 1000)
    .map(mapFinding);

  const annotationsUrl = url + "/annotations";

  // Bulk annotation endpoint accepts at most 100 objects per request.
  for (let index = 0; index < annotations.length; index += 100) {
    const batch = annotations.slice(index, index + 100);

    await apiRequest(annotationsUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(batch)
    });
  }
}

async function runScannerForCommit(job) {
  // Replace this stub with your scanner adapter.
  // It must checkout and analyze job.commit exactly.
  return {
    findings: [],
    durationMs: 1200,
    reportUrl: "https://scanner.example.net/runs/" + job.commit
  };
}

const worker = new Worker(
  queueName,
  async (job) => {
    const scan = await runScannerForCommit(job.data);
    await publishReport(job.data, scan);
    return {
      commit: job.data.commit,
      reportId
    };
  },
  {
    connection: redis,
    concurrency: 4
  }
);

worker.on("failed", (job, error) => {
  console.error(
    "Code Insights job failed",
    job?.id,
    job?.data?.commit,
    error.message
  );
});
```

Trong production, scanner adapter cần checkout commit bằng SHA, không chỉ branch name. runScannerForCommit() cũng cần lưu artifact/log kết quả ở nơi được kiểm soát và trả URL report hợp lệ.

### 8.2. Cấu hình authentication

Ví dụ worker nhận BITBUCKET_AUTH_HEADER từ secret manager. Giá trị phải theo authentication method được chọn:

- OAuth 2.0: dùng access token và Bearer header.
- API token: dùng authentication scheme được Atlassian hỗ trợ cho API token, thường là Basic với Atlassian account email và API token.
- Access token: dùng scheme được tài liệu token tương ứng quy định.

Biến BITBUCKET_AUTH_HEADER phải chứa cả scheme, ví dụ Bearer ... hoặc Basic ...; không lưu token thô rồi giả định mọi loại credential đều dùng Bearer.

Không giả định các loại token có cùng scope semantics. Reports API cần quyền truy cập repository và repository scopes tương ứng với loại credential. Dùng least privilege; không cấp workspace admin nếu scanner chỉ cần ghi Code Insights cho một repository.

Nếu report được tạo trực tiếp từ Bitbucket Pipelines, có thể dùng Reports API proxy ở localhost:29418 để Bitbucket tự thêm authorization header; xem mục 12.

### 8.3. Report URL phải dùng commit SHA trong job

Worker tạo URL từ workspace, repoSlug, commit và reportId. Không lấy SHA mới từ branch khi worker chạy. Ví dụ job nhận a81f... thì report URL phải chứa chính a81f..., kể cả khi branch đã tiến tới commit khác.

## 9. Tạo annotations có ID ổn định

### 9.1. Annotation là finding gắn với diff

Annotation có thể hiển thị ở file hoặc dòng code trong pull request diff. Các field thường dùng:

| Field | Ý nghĩa |
| --- | --- |
| external_id | ID duy nhất và ổn định của finding |
| annotation_type | VULNERABILITY, CODE_SMELL hoặc BUG |
| summary | Mô tả ngắn |
| details | Mô tả bổ sung |
| severity | CRITICAL, HIGH, MEDIUM, LOW |
| path | Đường dẫn tương đối từ repository root |
| line | Dòng code liên quan |
| link | URL tới finding trong scanner |

annotation_type và summary là các field bắt buộc theo tài liệu. Nếu finding không gắn được vào một dòng cụ thể, có thể tạo annotation cấp file bằng path mà không gửi line.

Path phải tương đối từ repository root và khớp file trong commit được scan. Line là số dòng của phiên bản file tại chính commit đó; dùng số dòng bắt đầu từ 1. Nếu scanner báo line 0-based, chuyển đổi trước khi gửi. Nếu path/line không còn tồn tại trong commit do scanner phân tích nhầm revision, annotation có thể không xuất hiện đúng vị trí.

### 9.2. external_id phải ổn định

Không tạo UUID ngẫu nhiên cho mỗi lần retry. Dùng scanner fingerprint hoặc tổ hợp ổn định:

- Rule ID.
- Repository-relative path.
- Finding fingerprint.
- Location/line nếu fingerprint của scanner chưa bao gồm location.

Ví dụ:

`external_id = sast:SQLI:src/payment/query.ts:fingerprint-7f12`

Cùng một finding trong lần scan sau phải dùng cùng external ID để API cập nhật annotation hiện có thay vì tạo bản sao.

### 9.3. Giới hạn annotations

- Một report có tối đa 1.000 annotations.
- Bulk POST nhận tối đa 100 annotations mỗi request.
- Mỗi annotation cần external ID unique trong report.
- Nếu scanner tạo hơn 1.000 findings, ưu tiên severity cao và đưa link tới full scanner result trong report details.
- Chia batch 100 khi upload.
- Kiểm tra response từng batch; không đánh dấu job hoàn tất nếu còn batch thất bại.

### 9.4. Xóa annotations đã hết hiệu lực

Bulk create/update không tự động xóa annotations của lần scan trước nếu finding không còn tồn tại.

Ví dụ lần scan đầu có finding F-100, lần scan mới đã sửa lỗi và không còn finding này. Nếu chỉ POST các annotations mới, annotation F-100 cũ có thể vẫn nằm trong report.

Quy trình reconcile:

1. GET danh sách annotations hiện có cho report, theo tất cả trang.
2. Tạo tập external_id của scan mới.
3. So sánh với tập IDs đã lưu trên Bitbucket.
4. PUT/POST để tạo hoặc cập nhật findings còn tồn tại.
5. DELETE những annotation IDs cũ không còn trong kết quả scan.
6. GET lại report/annotations để xác nhận state cuối.

Nếu không muốn reconcile thủ công, có thể xóa report cũ rồi tạo lại theo quy trình kiểm soát, nhưng thao tác đó có thể làm report tạm thời biến mất khỏi PR. Không xóa report của scanner khác.

## 10. Đảm bảo report gắn vào đúng commit trong pull request

### 10.1. Điều kiện để report xuất hiện trong PR

Code Insights report được tạo cho một commit. Để reviewer thấy report trong PR:

- Commit SHA trong Reports API phải là commit thuộc source branch/PR đang review.
- Repository/workspace trong API path phải là repository chứa commit.
- Report được upload trước hoặc trong thời gian PR đang được review.
- Integration có quyền ghi report và annotations.
- Report type, data và annotation payload hợp lệ.

Report gắn vào destination commit hoặc một commit không nằm trong PR source history sẽ không đại diện cho code thay đổi mà reviewer đang xem.

### 10.2. Ví dụ so sánh

PR feature/retry-payment → main:

| Commit | Vai trò | Có dùng làm Code Insights commit cho source scan? |
| --- | --- | --- |
| a81f... | Source branch HEAD sau push | Có |
| 1111... | Source branch HEAD trước push | Không cho kết quả scan mới |
| ce59... | Destination main HEAD | Không |
| 7644... | Merge commit sau khi PR được merge | Chỉ dùng nếu scan merge result sau merge |

### 10.3. Xác minh bằng GET Reports API

Sau khi PUT report, gọi:

```bash
curl --request GET \
  "https://api.bitbucket.org/2.0/repositories/commerce/payment-api/commit/a81f3c9d7e6b5a4c3d2e1f001122334455667788/reports" \
  --header "Authorization: Bearer <access-token>" \
  --header "Accept: application/json"
```

Kiểm tra:

- Report ID org-sast có trong kết quả.
- title, report_type, result đúng.
- data có metrics mong đợi.
- updated_on phản ánh lần cập nhật mới.
- Annotations thuộc đúng report ID.

Sau đó mở PR chứa commit a81f... → Reports. Trong diff view, xác minh annotation trỏ đúng file và dòng.

## 11. Xử lý retries, idempotency và out-of-order events

### 11.1. Webhook delivery retry

Atlassian Cloud webhook troubleshooting ghi nhận:

- Request timeout sau 10 giây nếu endpoint chưa phản hồi.
- Response 500–599 có thể được gửi lại tối đa hai lần.
- X-Attempt-Number cho biết lần gửi.
- Request log hiển thị HTTP status, TIMEOUT hoặc NETWORK ERROR.
- Payload có giới hạn 256 KB.

Vì vậy receiver cần phản hồi nhanh sau khi queue persist thành công. Không chạy scanner, clone repository hoặc upload annotations đồng bộ trong webhook HTTP request.

### 11.2. Idempotency ở hai tầng

**Tầng webhook/queue:**

- Lưu X-Request-UUID, X-Hook-UUID và event key.
- Dedupe scan job theo workspace/repository/commit/scanner revision.
- Giữ completed job IDs đủ lâu để loại duplicate deliveries.
- Nếu queue persist thất bại, trả 503.

**Tầng Code Insights:**

- Dùng report ID ổn định.
- Dùng annotation external IDs ổn định.
- PUT report cùng ID để update.
- POST annotations với external IDs để upsert.
- Reconcile/delete stale annotations sau lần scan mới.

### 11.3. Out-of-order events

Hai push events có thể được xử lý theo thứ tự khác với thời gian push nếu queue có nhiều worker.

Không ghi report cho commit cũ vào URL của commit mới. Mỗi job phải mang SHA riêng. Report của commit cũ có thể vẫn tồn tại trên commit cũ; PR hiện tại sẽ lấy report của commit đang nằm trong source branch.

Nếu policy chỉ cần kết quả của branch head mới nhất, có thể so sánh current branch head trước khi scan để đánh dấu job cũ obsolete. Nếu bỏ qua job, ghi lý do; không thay SHA job bằng SHA mới.

## 12. Tạo Code Insights trực tiếp từ Bitbucket Pipelines

Nếu scanner chạy trong Pipelines, có thể dùng Reports API proxy để Bitbucket tự thêm authorization header. Tài liệu Atlassian nêu proxy trong mỗi pipeline tại localhost:29418.

Ví dụ step:

Giả sử security-scan.sh tạo file report.json từ kết quả scan trước khi gọi Reports API.

```yaml
image: atlassian/default-image:4

pipelines:
  default:
    - step:
        name: Scan and publish Code Insights
        script:
          - ./scripts/security-scan.sh
          - >
            curl --proxy 'http://localhost:29418'
            --request PUT
            "http://api.bitbucket.org/2.0/repositories/$BITBUCKET_REPO_OWNER/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/org-sast"
            --header 'Content-Type: application/json'
            --data @report.json
```

Trong pipeline, BITBUCKET_COMMIT là commit đang chạy pipeline. Đây là cách phù hợp khi report được tạo bởi pipeline của chính commit đó.

Nếu code nằm trong custom pipe chạy trong Docker container, proxy URL được tài liệu nêu là http://host.docker.internal:29418.

Không trộn lẫn hai luồng:

- Webhook receiver bên ngoài: dùng SHA trong webhook job và authentication credential của integration.
- Pipeline step: dùng BITBUCKET_COMMIT của step và Reports API proxy.

Nếu dùng pipeline để scan commit do webhook chọn, bảo đảm pipeline được trigger với đúng SHA; không mặc định branch HEAD tại thời điểm pipeline chạy là commit gốc của event.

## 13. Troubleshooting webhook và Code Insights

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Receiver trả 401 | HMAC sai, secret khác hoặc raw body bị parse/format trước khi verify | Kiểm tra secret, header và xác thực trên raw bytes |
| Signature đúng ở môi trường này nhưng sai ở môi trường khác | Encoding/whitespace hoặc body parser đã biến đổi payload | Dùng Buffer nguyên gốc, UTF-8 và HMAC trước JSON parsing |
| Webhook request log báo TIMEOUT | Receiver scan đồng bộ hoặc queue persist quá chậm | Chỉ verify, enqueue bền vững và trả 202 nhanh |
| Bitbucket gửi lại cùng event | Response 5xx/timeout | Dedupe theo request UUID và job ID |
| Không có webhook request log | Trigger chưa bật, URL sai hoặc payload quá lớn | Enable history, kiểm tra trigger/URL và giới hạn payload |
| new bằng null | Branch bị xóa | Bỏ qua scan job |
| new.type là tag | Tag push | Áp dụng policy tag riêng hoặc bỏ qua |
| Report gắn vào commit cũ | Dùng old.target.hash hoặc commit array sai | Dùng new.target.hash |
| Report không hiện trong PR | Commit không thuộc source branch/PR hoặc repository path sai | Kiểm tra source head SHA và repository chứa commit |
| Report PUT trả 401/403 | Credential thiếu quyền hoặc auth scheme sai | Kiểm tra token type, repository access và scopes |
| Report PUT trả 400 | Payload thiếu field/enum sai/data sai kiểu | Kiểm tra title/details/report_type, data và result |
| Report bị tạo nhiều lần | report ID sinh ngẫu nhiên | Dùng report ID ổn định theo scanner |
| Annotation trùng lặp | external_id thay đổi mỗi lần scan | Dùng fingerprint ổn định |
| Annotation cũ vẫn còn sau khi sửa code | Chưa xóa stale annotations | GET existing IDs và DELETE findings không còn |
| Annotation không gắn vào dòng code | Path/line không khớp file ở commit SHA | Dùng repository-relative path và line number của đúng SHA |
| Chỉ có 100 findings đầu tiên | POST bulk vượt giới hạn | Chia batch tối đa 100 |
| Report quá nhiều annotations | Vượt 1.000 annotations/report | Lọc findings ưu tiên và link tới full result |
| Worker retry liên tục | API 429/5xx hoặc scanner lỗi | Backoff, đọc response body, theo dõi failure queue |
| Report mới không cập nhật sau force push | Worker thay SHA bằng branch HEAD hoặc job cũ | Giữ nguyên SHA của event và tăng scanner revision khi cần rescan |

### 13.1. Dùng webhook request logs

Trong Bitbucket Cloud:

1. Mở Repository settings → Webhooks.
2. Chọn webhook cần điều tra.
3. Mở View requests.
4. Bật Enable history nếu chưa bật.
5. Xem event, request time và delivery status.
6. Mở Request details để xem request headers/body và response.
7. Đối chiếu X-Request-UUID và X-Attempt-Number với receiver logs.

Request history chỉ ghi những delivery mới sau khi bật history. Nếu endpoint không trả response, response details có thể không có.

### 13.2. Xử lý 401/403 của Reports API

Kiểm tra theo thứ tự:

1. Token còn hiệu lực không?
2. Authorization scheme có đúng loại token không?
3. Token principal có quyền vào repository không?
4. Credential có repository scope phù hợp không?
5. Workspace/repo slug trong URL có đúng không?
6. Commit SHA có tồn tại trong repository đó không?
7. Report ID/annotation path đã encode đúng chưa?

Không giải quyết 401/403 bằng cách cấp workspace admin hoặc dùng tài khoản cá nhân không kiểm soát. Cấp quyền tối thiểu cần thiết cho integration identity.

## 14. Case study: SAST report gắn sai commit sau khi push nhiều commit

### 14.1. Bối cảnh giả định

Team commerce tích hợp scanner vào payment-api. Developer push 8 commits lên feature/retry-payment.

Payload push có:

- old.target.hash = 1111...
- new.target.hash = a81f...
- commits[] chỉ chứa 5 commits.
- truncated = true
- forced = false

Một worker cũ chọn commits[0].hash và upload report cho SHA đó. Reviewer mở PR nhưng không thấy report ở source head.

### 14.2. Root cause

- Worker nhầm commit trong mảng commits với branch head.
- Worker không kiểm tra truncated.
- Code Insights Reports API gắn report vào commit trong URL.
- PR source head là a81f..., nhưng report được tạo ở một SHA khác.

### 14.3. Khắc phục

1. Sửa parser để lấy change.new.target.hash.
2. Dedupe job theo workspace/repository/commit/scanner revision.
3. Checkout chính xác a81f...
4. Chạy scanner trên commit đó.
5. PUT report ID org-sast tại URL commit a81f...
6. POST annotations theo batch và dùng external IDs ổn định.
7. GET reports theo a81f... để xác minh.
8. Mở PR và xác nhận report/annotations xuất hiện.
9. Nếu cần báo cáo cả 8 commits, truy vấn commits API theo change.links.commits.href và paginate; không dùng 5 entries trong webhook payload.

### 14.4. Tiêu chí hoàn tất

- Receiver xác thực HMAC thành công.
- Webhook request log ghi delivery HTTP 202.
- Queue chỉ có một job cho cùng commit/scanner revision.
- Scanner checkout đúng a81f...
- Reports API PUT trả 200.
- Report ID ổn định và report được gắn vào a81f...
- Annotation IDs không trùng.
- PR hiển thị report và findings ở đúng diff.
- Retry event không tạo thêm report/annotation trùng.

## 15. Bài lab: nhận webhook và cập nhật Code Insights report

### 15.1. Chuẩn bị

- Một Bitbucket Cloud workspace và repository test.
- Một branch feature/code-insights-lab.
- Một PR từ branch này vào main.
- Một endpoint HTTPS test.
- Node.js, Redis và dependencies ở mục 5.
- Webhook secret và API credential được lưu trong environment.
- Một scanner stub trả về hai findings giả lập.

Không dùng secret hoặc kết quả scan production trong lab.

### 15.2. Tạo webhook

1. Tạo endpoint /webhooks/bitbucket.
2. Tạo repository webhook với trigger Repository push.
3. Gán secret.
4. Enable webhook history.
5. Push một commit mới lên feature/code-insights-lab.
6. Kiểm tra X-Event-Key là repo:push.
7. Kiểm tra X-Hub-Signature xác thực thành công.
8. Xác nhận receiver trả 202.

### 15.3. Kiểm tra commit extraction

Dùng payload fixture có:

```json
{
  "repository": {
    "full_name": "commerce/payment-api"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/code-insights-lab",
          "target": {
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788"
          }
        },
        "forced": false,
        "commits": [],
        "truncated": false
      }
    ]
  }
}
```

Kết quả mong đợi:

- Workspace: commerce
- Repository: payment-api
- Branch: feature/code-insights-lab
- Commit SHA: a81f3c9d7e6b5a4c3d2e1f001122334455667788

Thử thêm fixture với new: null và new.type: tag; cả hai không tạo scan job trong lab này.

### 15.4. Chạy scanner stub

Tạo hai findings:

```json
[
  {
    "fingerprint": "sast-001",
    "ruleName": "SQL injection",
    "severity": "HIGH",
    "message": "Query uses untrusted input.",
    "description": "Use a parameterized query.",
    "path": "src/payment/query.ts",
    "line": 42
  },
  {
    "fingerprint": "sast-002",
    "ruleName": "Weak random",
    "severity": "LOW",
    "message": "A non-cryptographic random source is used.",
    "description": "Use a cryptographic random generator.",
    "path": "src/payment/token.ts",
    "line": 18
  }
]
```

Worker phải checkout đúng commit SHA từ queue, không checkout branch name rồi dùng HEAD hiện tại.

### 15.5. Upload report và annotations

1. PUT report ID org-sast cho commit SHA.
2. Gửi report_type SECURITY.
3. Gửi result FAILED vì có HIGH finding.
4. Gửi ít nhất một metric trong data array.
5. POST hai annotations với external IDs sast-001 và sast-002.
6. GET report và annotations để xác minh.
7. Mở PR chứa commit đó và xem Reports/Annotations.

### 15.6. Kiểm thử idempotency

1. Gửi lại cùng webhook payload và cùng commit SHA.
2. Xác nhận queue không tạo job trùng trong thời gian retention.
3. Nếu cố ý chạy lại scanner với cùng commit, xác nhận PUT report cập nhật report ID cũ.
4. Xác nhận annotations có cùng external IDs được update thay vì tạo duplicates.
5. Xóa một finding khỏi scanner output, chạy lại và xác nhận stale annotation được DELETE.

### 15.7. Kiểm thử retry và lỗi

- Gửi signature sai: receiver trả 401, không tạo job.
- Gửi JSON không hợp lệ: receiver trả 400.
- Tạm dừng Redis: receiver trả 503.
- Tạo worker lỗi tạm thời: queue retry theo backoff.
- Gửi branch deletion: không tạo scan job.
- Gửi tag event: không tạo scan job.
- Gửi push có truncated = true: report head vẫn dùng new.target.hash.
- Dừng receiver quá lâu: quan sát TIMEOUT/retry trong webhook request log.

### 15.8. Bài nộp

- Ảnh chụp cấu hình webhook (ẩn secret).
- Request log thể hiện event và HTTP status.
- Receiver log có request UUID, hook UUID, event key và commit SHA.
- Queue job record cho commit đã scan.
- Scanner output JSON.
- Report GET response.
- Annotation GET response.
- Ảnh chụp Code Insights trong PR.
- Kết quả idempotency/retry test.
- Biên bản root cause nếu có lỗi.

## 16. Checklist vận hành production

### Webhook receiver

- [ ] HTTPS certificate hợp lệ.
- [ ] Webhook secret có entropy cao và lưu trong secret manager.
- [ ] HMAC kiểm tra trên raw body.
- [ ] Signature comparison dùng constant-time compare.
- [ ] Có repository/workspace allowlist.
- [ ] Có giới hạn payload và request rate.
- [ ] Có durable queue và retry policy.
- [ ] Receiver trả 2xx nhanh sau khi persist job.
- [ ] Có idempotency key và correlation IDs.
- [ ] Không log token, secret hoặc raw payload nhạy cảm.
- [ ] Có dead-letter/failure monitoring.

### Commit selection

- [ ] Push event dùng new.target.hash.
- [ ] Branch deletion new = null được bỏ qua.
- [ ] Tag events được xử lý theo policy riêng.
- [ ] Force push dùng head SHA mới.
- [ ] Không nhầm old SHA, branch name hoặc destination SHA.
- [ ] truncated = true được xử lý đúng nếu cần toàn bộ commits.
- [ ] Worker checkout đúng SHA trong job.

### Code Insights

- [ ] Report ID unique và ổn định theo scanner.
- [ ] Report URL có workspace/repo/commit đúng.
- [ ] Report type/result enum hợp lệ.
- [ ] Data array có tối đa 10 metrics.
- [ ] Annotation external IDs ổn định và unique.
- [ ] Path là repository-relative path của đúng commit.
- [ ] Line number hợp lệ với file trong commit.
- [ ] Annotation upload chia batch tối đa 100.
- [ ] Tổng annotations không vượt 1.000/report.
- [ ] Stale annotations được reconcile.
- [ ] API credential có quyền tối thiểu.
- [ ] Có GET verification và PR acceptance test.

## 17. Câu hỏi tự kiểm tra

1. Webhook là gì và khác API polling như thế nào?
2. Repository push webhook dùng event key nào?
3. X-Event-Key dùng để làm gì?
4. X-Hub-Signature chứa thông tin gì?
5. Vì sao phải HMAC raw request body trước khi parse JSON?
6. Vì sao dùng timingSafeEqual thay vì so sánh chuỗi thông thường?
7. X-Hook-UUID, X-Request-UUID và X-Attempt-Number có vai trò gì?
8. Webhook payload có giới hạn kích thước bao nhiêu theo tài liệu troubleshooting hiện hành?
9. Bitbucket Cloud chờ webhook receiver phản hồi tối đa bao lâu trước timeout?
10. Khi receiver trả HTTP 5xx, Bitbucket có thể gửi lại bao nhiêu lần?
11. Vì sao receiver nên ghi job vào durable queue rồi trả 202?
12. Nếu Redis/queue không persist được job, receiver nên trả status nào?
13. Commit head sau push nằm ở field nào?
14. old.target.hash khác new.target.hash như thế nào?
15. Vì sao không dùng branch name làm commit path của Reports API?
16. Khi branch bị xóa, field new có giá trị gì?
17. Làm gì khi new.type là tag?
18. forced = true ảnh hưởng lựa chọn commit SHA ra sao?
19. Webhook payload có thể chứa tối đa bao nhiêu commits trong commits[]?
20. truncated = true có nghĩa gì?
21. Nếu chỉ tạo report cho branch head, có cần lấy toàn bộ commits không?
22. Nếu cần report cho từng commit trong push, nên dùng API nào?
23. Vì sao report Code Insights gắn với commit thay vì branch?
24. Khi scan PR, nên chọn source commit hay destination commit?
25. merge_commit.hash nên dùng trong trường hợp nào?
26. Vì sao worker không được thay commit SHA từ event bằng branch HEAD hiện tại?
27. Reports API tạo/cập nhật report bằng HTTP method nào?
28. reportId cần đáp ứng điều kiện uniqueness nào?
29. Vì sao nên prefix report ID bằng tên scanner?
30. Những field nào cần có trong report payload?
31. report_type có các giá trị nào?
32. result có các giá trị nào?
33. Report data có thể chứa tối đa bao nhiêu metrics?
34. DURATION dùng đơn vị nào?
35. Annotation là gì và có thể gắn với file/dòng như thế nào?
36. annotation_type có những giá trị nào?
37. severity có những giá trị nào?
38. Vì sao annotation external_id phải ổn định?
39. Một report có tối đa bao nhiêu annotations?
40. Một bulk POST có thể chứa tối đa bao nhiêu annotations?
41. Vì sao phải xóa stale annotations khi finding đã biến mất?
42. Bitbucket Pipelines Reports API proxy chạy ở địa chỉ nào?
43. Vì sao API token/OAuth scope không nên được suy luận giống nhau?
44. Làm thế nào xác minh report đã gắn đúng commit?
45. Khi nào cần kiểm tra webhook request logs?
46. Vì sao duplicate webhook delivery không được tạo duplicate scan/report?
47. Khi nào nên tăng scanner revision để scan lại cùng commit?
48. Làm thế nào xử lý push event có nhiều refs?
49. Những trường hợp nào cần bỏ qua scan job?
50. Những bằng chứng nào cần lưu trong biên bản nghiệm thu?

## 18. Tài liệu tham khảo chính thức

### Webhooks và event payload

- [Manage webhooks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): tạo repository webhook, secret, HTTPS và HMAC signature.
- [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): header, repo:push, changes, new.target.hash, truncated và pull request source/destination commit.
- [Troubleshoot webhooks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): request history, payload size, 10-second timeout và retries.
- [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): quản lý webhook subscriptions qua REST API.

### Code Insights và Reports API

- [Code Insights — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): reports, annotations, metrics, authentication và Pipelines proxy.
- [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): create/update/list/delete reports và annotations.
- [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): scope theo authentication method.
- [API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): repository, Pipelines và quyền token.

### Pipelines và triển khai

- [Git clone behavior in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): biến môi trường và hành vi clone của pipeline.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cấu hình YAML và step options.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): lưu secrets và variables an toàn.

> **Ghi nhớ:** Webhook push cung cấp branch head mới tại changes[].new.target.hash; Code Insights Reports API gắn report vào commit SHA nằm trong URL. Xác thực HMAC trên raw body, lưu event vào durable queue và trả lời nhanh. Worker checkout đúng SHA, dùng report ID và annotation external IDs ổn định, chia annotations thành batch tối đa 100 và kiểm soát tổng tối đa 1.000/report. Luôn GET xác minh report và mở PR chứa commit để xác nhận report/annotations xuất hiện đúng nơi.
