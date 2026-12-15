# Tiếp nhận nhanh và xử lý tác vụ dài ở hệ thống nhận webhook Bitbucket Cloud

Khi một lập trình viên push commit hoặc một pull request (PR) được merge trên **Bitbucket Cloud**, webhook có thể gửi thông báo HTTP đến một hệ thống bên ngoài: máy chủ CI, dịch vụ thông báo, hệ thống đồng bộ Jira, trình tạo báo cáo hoặc quy trình phát hành. Điểm quan trọng là **webhook thông báo sự kiện, không phải lời mời thực thi toàn bộ công việc ngay trong kết nối HTTP**.

Nếu endpoint nhận webhook chạy test, tạo bản phát hành hoặc gọi nhiều API trước khi trả phản hồi, Bitbucket có thể **hết thời gian chờ**, ghi nhận lỗi và thử gửi lại. Một sự kiện có thể bị xử lý hai lần, thông báo đến trễ hoặc không đến được. Cách thiết kế đáng tin cậy là **tiếp nhận và xác minh nhanh, lưu sự kiện bền vững, phản hồi trong thời gian ngắn, rồi giao tác vụ dài cho worker bất đồng bộ**.

Bài thuộc chương **Webhook** của mô-đun **COLLABORATION_BITBUCKET**. Chủ đề gắn với cộng tác trên workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, runner và bảo mật quy trình thay đổi/phát hành. Trọng tâm ở đây là **hệ thống nhận webhook** (receiver/consumer), không phải thay thế Bitbucket Pipelines hoặc hướng dẫn cấu hình đầy đủ một nền tảng queue cụ thể.

> **Bối cảnh:** Các giới hạn và header được mô tả cho **Bitbucket Cloud** theo tài liệu Atlassian tại thời điểm biên soạn; Bitbucket Data Center có cơ chế, event key và cấu hình riêng. Các tên repository, URL, secret, thời gian và commit hash dưới đây đều là ví dụ minh họa. Không chạy mẫu trực tiếp trên production khi chưa triển khai lưu trữ, giám sát và kiểm soát bảo mật phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao webhook endpoint phải **phản hồi nhanh** thay vì chờ job lâu hoàn tất.
2. Đọc các header `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` và `X-Hub-Signature`.
3. Thiết kế luồng **kiểm tra chữ ký → ghi sự kiện bền vững → phản hồi 2xx → xử lý qua queue/worker**.
4. Phân biệt **đã nhận yêu cầu**, **đã xếp hàng**, **đã thực thi thành công** và **đã hoàn thành tác vụ nghiệp vụ**.
5. Chống xử lý trùng bằng **idempotency**, kể cả khi webhook hoặc worker được chạy lại.
6. Đặt retry/backoff, dead-letter queue (DLQ), giám sát và cơ chế khôi phục khi sự kiện thất bại.
7. Tránh lỗi bảo mật như bỏ qua HMAC, lưu token trong log, chạy nội dung payload như lệnh hoặc chấp nhận event từ nguồn chưa xác thực.
8. Kiểm thử các tình huống timeout, cùng một sự kiện gửi hai lần, queue lỗi và nhiều sự kiện đến không đúng thứ tự.

## 2. Webhook hoạt động thế nào?

Trong Bitbucket Cloud, một webhook gồm **nguồn phát sinh (repository/workspace tùy kiểu đăng ký)**, tập **event** và **URL endpoint** nhận thông báo. Khi sự kiện phù hợp diễn ra, Bitbucket gửi **HTTP POST chứa JSON** tới URL đã cấu hình.

| Event key ví dụ | Khi nào xuất hiện | Tác vụ nhận thường gặp |
| --- | --- | --- |
| `repo:push` | Có push các thay đổi vào repository. | Đồng bộ chỉ mục, yêu cầu CI bên ngoài kiểm tra commit, gửi thông báo. |
| `pullrequest:created` | Một PR được tạo. | Đăng ký theo dõi PR, nhắc người review theo quy trình. |
| `pullrequest:updated` | Nội dung/trạng thái PR được cập nhật theo event tương ứng. | Làm mới dữ liệu đánh giá hoặc thông tin tích hợp. |
| `pullrequest:fulfilled` | Một PR được merge. | Tạo yêu cầu cập nhật release note hoặc kiểm tra triển khai. |
| `repo:commit_status_updated` | Build/commit status được cập nhật. | Đồng bộ trạng thái trên dashboard bên ngoài. |

Một webhook không tự cấp quyền Git, không tự merge PR và không thay thế merge checks. Nếu sự kiện `pullrequest:fulfilled` kích hoạt một bước phát hành, **worker vẫn phải kiểm tra chính sách, repository, nhánh đích và quyền triển khai** trước khi thay đổi môi trường thật.

### Những header quan trọng

| Header | Nội dung | Cách dùng ở phía receiver |
| --- | --- | --- |
| `X-Event-Key` | Loại sự kiện, ví dụ `repo:push`. | Định tuyến đúng handler, chỉ nhận event đã cho phép. |
| `X-Hook-UUID` | Định danh webhook đã phát sự kiện. | Xác định nguồn đăng ký, phân vùng cấu hình và giám sát. |
| `X-Request-UUID` | UUID của request gửi đến. | Hỗ trợ theo dõi lần gửi và chống trùng ở tầng tiếp nhận **nếu định danh ổn định trong tình huống đang xét**. |
| `X-Attempt-Number` | Số lần Bitbucket thử gửi payload. | Ghi log retry và điều tra sự kiện bị gửi nhiều lần. |
| `X-Hub-Signature` | HMAC của **raw HTTP body** khi webhook đã được cấu hình secret. | Kiểm tra nguồn và tính toàn vẹn dữ liệu bằng secret lưu an toàn. |

**Lưu ý:** `X-Hub-Signature` chỉ được gửi khi webhook có **secret**. Giá trị hiện có dạng `sha256=<hex-digest>`; không được coi chỉ nhìn thấy header là đã xác thực thành công. Các event key, header và nội dung JSON cụ thể được mô tả ở tài liệu [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/).

## 3. Tại sao không xử lý việc dài ngay trong HTTP request?

Theo tài liệu xử lý sự cố webhook của Atlassian, nếu **Bitbucket không nhận phản hồi sau khoảng 10 giây**, request sẽ bị timeout. Khi receiver trả HTTP **5xx**, Bitbucket có thể tự động gửi lại **tối đa hai lần nữa**. Một event có thể có nhiều lần thử, thể hiện trong Request logs và `X-Attempt-Number`.

Hãy xem tình huống sau:

```text
0s     Bitbucket gửi repo:push đến /webhooks/bitbucket
1s     Receiver bắt đầu clone repository
5s     Receiver bắt đầu chạy unit tests
10s    Bitbucket vẫn chưa nhận HTTP response → ghi timeout
35s    Test chạy xong; receiver mới cố trả 200
?      Một bản gửi lại có thể khiến CI chạy thêm lần nữa
```

Ở đây, chương trình có thể **đã thực thi công việc**, nhưng Bitbucket **không có bằng chứng nhận thành công**. Vì vậy không nên dựa vào mô hình “mỗi webhook chỉ đến đúng một lần” hay “trả 200 cuối cùng chắc chắn là đủ”.

### Những thao tác nên và không nên làm trong request

| Có thể làm nhanh trong receiver | Nên chuyển cho worker hoặc hệ thống phụ |
| --- | --- |
| Kiểm tra phương thức HTTP và Content-Type. | Clone/fetch repository lớn. |
| Giới hạn kích thước request. | Chạy unit, integration, E2E tests. |
| Xác thực `X-Hub-Signature` trên raw body. | Build container, package, artifact. |
| Đọc event key và định danh source. | Phân tích tĩnh/quét bảo mật hàng phút. |
| Kiểm tra JSON và dữ liệu tối thiểu cần thiết. | Tạo release note, đồng bộ hàng nghìn issue. |
| Ghi sự kiện vào **inbox/queue bền vững**. | Deploy, cập nhật hệ thống bên ngoài, gửi thông báo hàng loạt. |
| Trả `202 Accepted` khi đã lưu để xử lý tiếp. | Retry API bên ngoài nhiều lần, chờ webhook kế tiếp. |

Mục tiêu nội bộ có thể là **phản hồi trong 1–2 giây ở tình huống bình thường** để có khoảng an toàn dưới giới hạn 10 giây, nhưng đây là **ngưỡng vận hành do đội ngũ tự đặt**, không phải bảo đảm của Bitbucket.

## 4. Kiến trúc đề xuất: nhận nhanh, xử lý sau

```mermaid
flowchart TD
    A["Bitbucket Cloud\nWebhook POST"] --> B["HTTPS endpoint / receiver"]
    B --> C{"Kiểm tra HMAC, kích thước, event?"}
    C -->|"Không hợp lệ"| D["401 / 400 / 413\nKhông xử lý"]
    C -->|"Hợp lệ"| E["Lưu bền vững: inbox + outbox / durable queue"]
    E -->|"Đã ghi hoặc đã có bản trùng"| F["202 Accepted\nPhản hồi nhanh"]
    E -->|"Không lưu được"| G["503 Service Unavailable\nKhông giả vờ đã nhận"]
    E --> H["Worker lấy job"]
    H --> I{"Tác vụ thành công?"}
    I -->|"Có"| J["Ghi kết quả + đánh dấu DONE"]
    I -->|"Lỗi tạm thời"| K["Retry với backoff"]
    K --> H
    I -->|"Lỗi không thể tự khắc phục"| L["DLQ / chờ can thiệp"]
```

### Từng bước một

1. **Receive:** Endpoint HTTPS nhận POST, chỉ đọc dữ liệu và metadata cần thiết.
2. **Authenticate:** Xác minh HMAC từ **raw request body** trước khi tin payload. Đảm bảo secret đúng theo webhook.
3. **Validate:** Kiểm tra event key nằm trong danh sách cho phép, cấu trúc JSON, kích thước và repository/nhánh trong phạm vi tích hợp.
4. **Persist:** Ghi sự kiện vào **database inbox** hoặc **durable message queue**. Nếu dùng inbox + outbox, cần một transaction bảo đảm event đã nhận **và yêu cầu gửi job** được lưu cùng nhau.
5. **Acknowledge:** Trả nhanh `202 Accepted` hoặc mã 2xx phù hợp **chỉ sau khi dữ liệu đã được ghi bền vững**.
6. **Consume:** Worker độc lập đọc job, lấy thông tin mới từ Bitbucket khi cần và thực thi công việc lâu.
7. **Finalize:** Ghi trạng thái `DONE`/lỗi, metric và log; retry hoặc chuyển DLQ theo quy tắc.

**Nguyên tắc cốt lõi:** HTTP response biểu thị **tiếp nhận**, không hứa công việc đã hoàn thành. Nếu receiver trả 2xx trước khi dữ liệu vào nơi lưu bền vững, một sự cố ngay sau đó có thể khiến event **mất vĩnh viễn** mà Bitbucket lại xem là đã được chấp nhận.

## 5. Chọn mã HTTP phản hồi đúng tình huống

| Trường hợp | Phản hồi ví dụ | Ý nghĩa ở receiver |
| --- | --- | --- |
| HMAC hợp lệ, event đúng loại, đã lưu vào inbox/queue | `202 Accepted` | Nhận xử lý bất đồng bộ; chưa khẳng định job đã xong. |
| Cùng event đã có trong inbox và vẫn hợp lệ | `200 OK` hoặc `202 Accepted` | Xác nhận đã nhận trước đó, **không** tạo công việc trùng. |
| Event có chữ ký hợp lệ nhưng không thuộc tập cần xử lý | `204 No Content` | Bỏ qua có chủ đích, sau khi xác thực/kiểm tra policy. |
| Thiếu hoặc sai chữ ký trên endpoint yêu cầu secret | `401 Unauthorized` / `403 Forbidden` | Không tin tưởng request; không lưu làm job. |
| JSON/headers bắt buộc sai định dạng | `400 Bad Request` | Yêu cầu không hợp lệ; ghi log tối thiểu để điều tra. |
| Payload vượt giới hạn receiver | `413 Content Too Large` | Không cố parse/lưu dữ liệu vượt ngưỡng; theo dõi giới hạn phía nguồn. |
| Database/queue không thể ghi bền vững | `503 Service Unavailable` | Không xác nhận thành công; kích hoạt cơ chế hồi phục. |

Atlassian ghi rõ cơ chế **retry cho HTTP 500–599** (tối đa hai lần gửi bổ sung). **Không nên giả định** mọi HTTP 4xx, 429, timeout hoặc sự cố mạng đều được retry theo cùng cách; khi bảo đảm dữ liệu quan trọng, cần bổ sung giám sát và đối soát với Bitbucket API.

### Lưu ý giới hạn payload

Atlassian ghi nhận **payload webhook tối đa 256 KB**; payload lớn hơn có thể **không kích hoạt webhook mà không báo lỗi rõ ràng**. Vì vậy việc ứng dụng nhận đặt limit cao hơn **không khắc phục được sự kiện không được Bitbucket gửi**. Với sự kiện push nhiều thay đổi, nên lưu ID/ref/commit và lấy thêm chi tiết qua REST API nếu cần, thay vì trông đợi payload chứa toàn bộ lịch sử.

## 6. Xác thực request trước khi đưa vào queue

Việc tạo webhook nên có **Secret** đủ ngẫu nhiên và được lưu trong secret manager ở hệ thống nhận. Khi đó Bitbucket gửi header `X-Hub-Signature` chứa chữ ký HMAC của **nguyên văn HTTP body**. Receiver:

1. Đọc body ở dạng **byte gốc**, không parse JSON rồi stringify lại trước khi tính chữ ký.
2. Đọc thuật toán từ tiền tố (hiện tài liệu Atlassian ghi `sha256`).
3. Dùng secret tương ứng webhook để tính HMAC và so sánh bằng hàm **constant-time comparison**.
4. Chỉ sau khi kiểm tra thành công mới phân tích payload cho nghiệp vụ.
5. Kiểm tra thêm `X-Hook-UUID`, repository, event key và nhánh nằm trong phạm vi được phép.

### Mã TypeScript/Express minh họa tầng tiếp nhận

Đoạn sau minh họa **thứ tự xử lý**. `durableInbox.persistAndScheduleOnce` là **interface cần hiện thực bằng database/queue của hệ thống**; code không phải ứng dụng có thể chạy ngay khi sao chép.

```ts
import express from "express";
import { createHmac, timingSafeEqual } from "node:crypto";

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
if (!secret) {
  throw new Error("Missing BITBUCKET_WEBHOOK_SECRET");
}

const allowedEvents = new Set(["repo:push", "pullrequest:fulfilled"]);

// Chỉ route webhook dùng raw body để giữ nguyên byte phục vụ HMAC.
app.post("/hooks/bitbucket", express.raw({
  type: "application/json",
  limit: "256kb",
}), async (req, res) => {
  if (!Buffer.isBuffer(req.body)) {
    return res.sendStatus(415);
  }

  const signature = req.header("X-Hub-Signature") ?? "";
  const match = /^sha256=([a-f0-9]{64})$/i.exec(signature);
  if (!match) {
    return res.sendStatus(401);
  }

  const calculated = createHmac("sha256", secret)
    .update(req.body)
    .digest();
  const received = Buffer.from(match[1], "hex");
  if (
    received.length !== calculated.length ||
    !timingSafeEqual(received, calculated)
  ) {
    return res.sendStatus(401);
  }

  const eventKey = req.header("X-Event-Key");
  const hookId = req.header("X-Hook-UUID");
  const requestId = req.header("X-Request-UUID");
  if (!eventKey || !hookId || !requestId) {
    return res.sendStatus(400);
  }
  if (!allowedEvents.has(eventKey)) {
    return res.sendStatus(204);
  }

  let payload: unknown;
  try {
    payload = JSON.parse(req.body.toString("utf8"));
  } catch {
    return res.sendStatus(400);
  }

  try {
    // Ví dụ về interface cần hiện thực:
    // - xác thực repository/nhánh được cho phép;
    // - ghi inbox + outbox trong một giao dịch bền vững;
    // - có unique constraint cho deliveryKey;
    // - không tạo job mới nếu cùng delivery đã được ghi nhận.
    await durableInbox.persistAndScheduleOnce({
      deliveryKey: hookId + ":" + requestId,
      hookId,
      requestId,
      eventKey,
      payload,
    });
    return res.status(202).json({ accepted: true });
  } catch {
    // Ghi lỗi vận hành có che thông tin nhạy cảm; không ghi toàn body.
    return res.sendStatus(503);
  }
});
```

**Điểm cần hoàn thiện trước production:** cấu hình `durableInbox`, kiểu payload và schema validation, giới hạn thời gian ghi dữ liệu, log/metrics, xử lý lỗi middleware, TLS, kiểm soát overload, secret rotation và xác minh quyền repository theo webhook. Nếu dùng nhiều webhook secrets, chọn secret **theo danh sách hook ID đã cấu hình và đáng tin trong server**, nhưng chỉ tin `X-Hook-UUID` sau khi HMAC tương ứng được xác thực.

**Không viết** `JSON.stringify(req.body)` rồi HMAC: khoảng trắng, thứ tự key hoặc Unicode có thể thay đổi chữ ký. **Không dùng `===` để so sánh chữ ký** trong code nhạy cảm về timing. Tránh đăng raw payload hoặc secret vào CI logs.

## 7. Tại sao phải lưu bền vững trước khi phản hồi?

Giả sử server dùng một mảng trong bộ nhớ:

```ts
const pendingJobs: unknown[] = [];
pendingJobs.push(event);
res.sendStatus(202);
```

Nếu process restart ngay sau phản hồi, mảng biến mất và job cũng mất. HTTP 202 lúc đó chỉ xác nhận “đã cho vào RAM”, không phải “đã nhận an toàn”.

**Giải pháp phổ biến:**

| Cơ chế | Cách bảo đảm | Lưu ý |
| --- | --- | --- |
| **Durable queue** (dịch vụ hàng đợi có persistence) | Xác nhận ghi thành công rồi ACK webhook. | Cấu hình durability, ACK của queue và retention; không nhầm publish được gọi với publish đã được xác nhận. |
| **Database inbox** | Insert event vào DB có unique key; worker quét/claim công việc. | Cần transaction, chỉ mục, cơ chế claim/lease, dọn dữ liệu và tránh nhiều worker xử lý trùng. |
| **Transactional outbox** | Ghi inbox và ý định phát job trong **cùng transaction DB**; publisher độc lập đẩy job tới queue. | Outbox publisher có thể gửi lặp; worker vẫn cần idempotency. |
| **In-memory queue** | Thao tác nhanh nhưng dữ liệu mất khi process chết. | Chỉ phù hợp thử nghiệm, không đủ cho workflow phát hành cần khôi phục. |

### Mô hình bảng inbox tối giản

```text
webhook_inbox(
  delivery_key UNIQUE,
  hook_id,
  request_id,
  event_key,
  received_at,
  status,         -- RECEIVED / PROCESSING / DONE / FAILED
  attempt_count,
  next_attempt_at,
  payload_ref,    -- dữ liệu được lưu bảo mật hoặc tham chiếu tới object store
  last_error_code
)
```

Đây là **mô hình khái niệm**, không phải DDL áp dụng cho mọi database. Nếu xử lý số lượng lớn, cần thêm index phục vụ lấy job chưa xử lý, lease/visibility timeout, retention và dữ liệu kiểm toán phù hợp.

### Quy tắc đồng bộ dữ liệu

- **Insert và tạo việc xử lý phải nhất quán**: tránh tình huống insert thành công nhưng job không bao giờ được xuất sang queue.
- **Chỉ trả 202 sau khi commit/publish được xác nhận**.
- Nếu insert trả về “đã tồn tại” theo unique key, trả 2xx mà **không khởi động thêm job**.
- Nếu storage bị lỗi, trả 5xx; không tiếp tục chạy tác vụ dài ngay trong HTTP request để “chữa cháy”.
- Có cơ chế dọn dữ liệu sau thời gian lưu được quy định, đồng thời lưu đủ nhật ký kiểm toán cần thiết.

## 8. Chống trùng (idempotency) ở cả receiver lẫn worker

Webhook có thể gửi lặp khi Bitbucket retry hoặc phản hồi 2xx bị mất trên đường mạng. Queue và worker cũng có thể giao job lặp sau crash hoặc mất ACK. Hệ thống phải thiết kế theo mục tiêu **một hiệu ứng nghiệp vụ cho một thay đổi**, chứ không giả định mỗi request chạy đúng một lần.

### Hai lớp chống trùng

1. **Delivery-level deduplication** tại receiver: lưu cặp `X-Hook-UUID + X-Request-UUID` (hoặc định danh delivery đã được xác minh từ thực tế). Điều này giúp nhận biết **cùng request** gửi lại; không nên giả định mọi lần gửi lặp luôn giữ nguyên UUID nếu chưa kiểm tra contract và log của phiên bản đang dùng.
2. **Business-level idempotency** tại worker: đặt khóa theo **đối tượng và hiệu ứng thực sự muốn tạo**. Ví dụ yêu cầu test cho cùng `repository UUID + commit SHA + test-suite` nên sinh **một** pipeline/build hoặc một yêu cầu build có định danh idempotent, dù có nhiều delivery khác nhau.

| Công việc | Business key minh họa | Hiệu ứng cần bảo vệ |
| --- | --- | --- |
| Đưa commit vào chỉ mục tìm kiếm | `repo_uuid:commit_sha:index:v1` | Không tạo bản ghi chỉ mục trùng. |
| Chạy bộ test riêng cho commit | `repo_uuid:commit_sha:test-suite:v1` | Không tạo build tương đương nhiều lần ngoài chủ đích. |
| Gửi thông báo PR đã merge | `repo_uuid:pr_id:merge_commit:notify:v1` | Tránh gửi cùng một thông báo merge nhiều lần. |
| Đồng bộ trạng thái PR | `repo_uuid:pr_id:desired_state` cộng version | Không ghi đè dữ liệu mới bằng event cũ. |

Ví dụ worker (giả mã):

```text
job = claim_next_job_with_lease()
business_key = derive_key(job.event, job.payload)

if business_effect_is_completed(business_key):
    mark_job_done(job)
    return

try:
    reserve_effect_atomically(business_key)
    execute_external_operation_with_idempotency_key(business_key)
    mark_effect_completed_and_job_done()
except temporary_error:
    schedule_retry_with_backoff()
except permanent_error:
    send_to_dlq_with_reason()
```

**Giới hạn:** Nếu hệ thống gọi API bên ngoài thành công rồi worker crash **trước khi đánh dấu DONE**, worker có thể gọi lại. Vì vậy nên truyền idempotency key tới API đích nếu API hỗ trợ, hoặc truy vấn trạng thái bên ngoài để xác nhận hiệu ứng đã có trước khi lặp lại. Unique key chỉ ở bảng inbox **không đảm bảo exactly-once side effect**.

## 9. Retry tác vụ dài, backoff và dead-letter queue

Cần phân biệt **Bitbucket retry HTTP delivery** và **worker retry tác vụ**; đây là hai cơ chế khác nhau:

| Cơ chế | Ai kích hoạt? | Khi nào | Điều khiển ở đâu? |
| --- | --- | --- | --- |
| **Webhook redelivery** | Bitbucket Cloud | Chẳng hạn receiver trả HTTP 5xx; tài liệu Atlassian ghi tối đa hai lần bổ sung. | Phần lớn do Bitbucket quản lý; xem Request logs. |
| **Queue redelivery** | Hệ thống hàng đợi | Worker crash, lease/visibility timeout, không ACK job. | Cấu hình queue/consumer. |
| **Business retry** | Worker/job scheduler | API ngoài tạm lỗi, timeout hoặc throttling. | Backoff, retry limit và policy do nhóm quyết định. |
| **Reconciliation/replay** | Job vận hành | Event có thể đã mất, payload quá lớn, outage kéo dài. | Lịch đối soát và API nguồn; phải tránh tạo hiệu ứng trùng. |

### Gợi ý retry cho worker

- **Lỗi tạm thời:** HTTP 503, mạng không ổn định, service phụ trợ quá tải → thử lại với **exponential backoff + jitter**, giới hạn tổng lần thử.
- **Lỗi cần xử lý con người:** PR đã bị xóa, quyền truy cập bị thu hồi, schema không hợp lệ → đưa vào DLQ hoặc trạng thái lỗi rõ ràng, không retry vô hạn.
- **Timeout khi gọi hệ thống ngoài:** trạng thái có thể **không rõ đã thành công chưa**; phải tra cứu hoặc dùng idempotency key trước khi retry.
- **Rate limit:** tuân thủ tín hiệu `Retry-After` nếu hệ thống đích có hỗ trợ và giới hạn tốc độ theo từng workspace/repository.

Một lịch thử **minh họa**: lần đầu, sau khoảng 5 giây, 20 giây, 1 phút và 5 phút có jitter. Các con số **do hệ thống nhận lựa chọn**, không phải lịch retry do Bitbucket quy định.

### DLQ dùng khi nào?

DLQ chứa job đã vượt ngưỡng retry hoặc có lỗi cần xem xét. Mỗi bản ghi cần đủ **định danh event, reason code, lần thử, thời điểm, repository/PR/commit liên quan** nhưng không lộ secret hoặc payload nhạy cảm không cần thiết. Cần có dashboard/cảnh báo cho DLQ, quy trình replay an toàn và thời hạn giữ dữ liệu.

**Không đánh dấu DLQ là “xong nghiệp vụ”.** Endpoint webhook có thể đã trả 202 thành công, nhưng công việc nền vẫn có thể thất bại. Hai trạng thái này phải được giám sát tách biệt.

## 10. Thứ tự sự kiện và trạng thái mới nhất

Webhook là thông báo thay đổi theo thời gian; **không nên thiết kế worker dựa trên giả định tất cả event luôn đến đúng thứ tự hoặc đến đúng một lần**.

Ví dụ:

```text
10:00  PR #42 cập nhật source head từ A sang B
10:01  PR #42 cập nhật source head từ B sang C
10:02  Worker nhận sự kiện chứa C và cập nhật dashboard
10:03  Sự kiện cũ chứa B mới được xử lý
```

Nếu worker ghi đè trạng thái bằng payload cuối xử lý, dashboard có thể **lùi từ C về B**.

### Thiết kế chống cập nhật ngược

- Với trạng thái cần **hiện tại**, lấy giá trị mới từ **Bitbucket REST API** theo repository/PR ID khi worker thực thi, thay vì tin một payload cũ là trạng thái cuối cùng.
- Khi có version/sequence đáng tin cậy, cập nhật theo điều kiện **chỉ chấp nhận bản mới hơn**.
- Với push event, dùng repository + branch/ref + target commit SHA để phân biệt các lần cập nhật và kiểm tra ref HEAD hiện tại trước khi phát hành.
- Với thao tác có side effect không thể đảo ngược (ví dụ deploy), yêu cầu đối chiếu **commit mong muốn, branch, trạng thái review và policy** tại thời điểm thực thi.
- Cân nhắc khóa xử lý theo **repository/PR** nếu tác vụ thực sự cần tuần tự; vẫn phải có idempotency vì khóa không loại bỏ duplicate delivery.

## 11. Bảo mật receiver và hàng đợi

### Chữ ký và kết nối

- Dùng **HTTPS** với chứng chỉ hợp lệ. Không tắt xác minh chứng chỉ chỉ để webhook “hoạt động”.
- Cấu hình webhook **Secret** đủ ngẫu nhiên, lưu bằng secret manager, xoay vòng theo quy trình và cập nhật hai đầu đồng bộ.
- Xác minh **`X-Hub-Signature` bằng raw bytes** và so sánh hằng thời gian.
- Đừng tin `X-Event-Key`, repo name hay thông tin actor khi chữ ký chưa hợp lệ.
- IP allowlist nếu cần có thể là lớp bổ sung theo dải IP Atlassian công bố; **không thay thế chữ ký HMAC**, vì IP/proxy có thể thay đổi.

### Hạn chế phạm vi công việc

- Chỉ xử lý danh sách event đã chọn; không chạy code/URL hoặc shell command đến từ JSON payload.
- Kiểm tra workspace/repository/branch chính xác trong hệ thống nhận; webhook từ repository khác không được tự thao tác tài nguyên production.
- Queue workers dùng service credential **ít quyền nhất**, tách quyền đọc Git với quyền deploy/phát hành nếu có.
- Đặt giới hạn kích thước body, giới hạn tốc độ, timeout nội bộ và bảo vệ overload.
- Ngăn rò rỉ thông tin qua log: không in `Authorization`, `X-Hub-Signature`, secret, raw payload chứa dữ liệu người dùng hoặc URL nhạy cảm.
- Đặt retention và quyền đọc bảng inbox/DLQ theo nguyên tắc tối thiểu.

### Replay attack và chữ ký hợp lệ

Một bản payload đã ký có thể bị gửi lại nếu ai đó có bản sao hợp lệ. **HMAC kiểm tra tính toàn vẹn/nguồn ký, không tự ngăn replay**. Cần deduplication, kiểm tra trạng thái đối tượng hiện tại và hạn chế thao tác nguy hiểm. Không tự tạo cơ chế kiểm tra timestamp bắt buộc nếu payload/header không có trường thời gian được bảo đảm; hãy xác minh hợp đồng dữ liệu trước.

## 12. Giám sát cả HTTP tiếp nhận lẫn worker xử lý

Một dashboard webhook đáng tin nên có **hai tập metric**, bởi trả 202 không chứng minh job hoàn thành.

| Khu vực | Metric/tín hiệu đề xuất | Vì sao hữu ích |
| --- | --- | --- |
| **Ingress** | Số request theo `X-Event-Key` và hook UUID | Biết event nào đang nhận và từ nguồn nào. |
| **Ingress** | HTTP `2xx/4xx/5xx`, timeout, request duration p50/p95/p99 | Phát hiện tiếp nhận chậm, lỗi ký/định dạng, storage quá tải. |
| **Ingress** | Số duplicate deliveries; `X-Attempt-Number` lớn hơn 1 | Biết có retry và các lần gửi lặp. |
| **Durable store** | Inbox insert lỗi, thời gian transaction, outbox backlog | Biết receiver có thực sự lưu bền vững không. |
| **Workers** | Queue depth, oldest job age, processing duration, attempts | Phát hiện backlog, worker quá chậm hoặc mắc kẹt. |
| **Workers** | DONE/FAILED/DLQ theo loại tác vụ | Đánh giá chất lượng xử lý nghiệp vụ. |
| **Business** | Thời gian từ PR merge đến hệ thống downstream cập nhật | Đo kết quả mà người dùng thực sự quan tâm. |
| **Reconciliation** | Số event/đối tượng chênh lệch so với Bitbucket | Phát hiện event bị mất khi lỗi kéo dài. |

### Correlation ID và log cấu trúc

Trong log, nên mang theo `hook_id`, `request_id`, `event_key`, `repository_uuid`, `pr_id`/ref/commit phù hợp, `job_id` và `trace_id` do hệ thống tự tạo. Không dùng một chuỗi dễ đoán từ payload làm bằng chứng xác thực; dùng HMAC và quyền truy cập.

Ví dụ log đã loại dữ liệu nhạy cảm:

```json
{
  "level": "info",
  "event_key": "pullrequest:fulfilled",
  "repository_uuid": "{repo-example}",
  "request_id": "{request-example}",
  "job_id": "job-42",
  "stage": "enqueued",
  "http_status": 202,
  "duration_ms": 34
}
```

**Cảnh báo thực tế:** Tăng nhanh `5xx`, p95 nhận gần 10 giây, hàng đợi tăng liên tục, job lâu không được xử lý hoặc DLQ có bản ghi mới đều cần điều tra. Ngưỡng cảnh báo cụ thể phải phù hợp lưu lượng và SLA của hệ thống nhận.

## 13. Cách xem Request logs và chẩn đoán webhook thất bại

Bitbucket Cloud cung cấp lịch sử request khi bật trong khu vực webhook:

1. Mở repository có webhook → **Repository settings → Webhooks**.
2. Chọn webhook cần kiểm tra và vào **View requests**.
3. Nếu chưa bật, chọn **Enable history**. Chỉ các request mới sau khi bật mới được ghi lại theo hướng dẫn Atlassian.
4. Xem thời gian, event, HTTP status, `TIMEOUT` hoặc `NETWORK ERROR`.
5. Chọn **View details** để xem attempts, request/response headers và phần body (cẩn thận dữ liệu nhạy cảm).
6. Đối chiếu `X-Request-UUID` và `X-Attempt-Number` với ingress logs, sau đó tìm `job_id` trong queue/worker.

### Ma trận sự cố

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `TIMEOUT` sau một thời gian chờ | Receiver chạy tác vụ dài trước khi ACK, DB quá chậm hoặc kết nối trễ. | Tách queue/worker, giới hạn thời gian ghi, trả 202 sau commit. |
| HTTP `500/503` | Receiver lỗi hoặc durable store unavailable. | Kiểm tra log/health storage, xem các attempt, đối soát và replay an toàn. |
| HTTP `401/403` | Secret không đồng bộ, HMAC sai, proxy biến đổi body hoặc cấu hình quyền sai. | Kiểm tra raw body, algorithm prefix, secret rotation và middleware. |
| HTTP `400` | Payload không đúng JSON/schema bắt buộc, xử lý Content-Type sai. | Kiểm tra event type, parse raw bytes, nâng cấp parser/schema có kiểm soát. |
| HTTP `413` | Receiver đặt limit quá thấp hoặc body lớn. | Xác minh limit và size; không bỏ qua giới hạn payload phía Bitbucket. |
| Không thấy request log sau push | Chưa bật history, event không được đăng ký, webhook inactive, payload quá lớn hoặc mạng. | Kiểm tra subscription, Active, giới hạn 256 KB và lịch sử của request mới. |
| Bitbucket báo HTTP 202 nhưng tác vụ không chạy | Đã ACK nhưng không publish job, outbox backlog hoặc worker down. | Kiểm tra inbox/outbox, queue, lease và xử lý DLQ; tránh ACK trước khi lưu. |
| Một lần push tạo hai build | Webhook redelivery, queue redelivery hoặc hai subscriptions cùng event. | Kiểm tra headers, unique key, source subscriptions và idempotency của worker. |
| Job mới xử lý trước job cũ | Queue parallelism hoặc event đến khác thứ tự. | Lấy trạng thái mới nhất, kiểm tra version/ref và khóa theo đối tượng nếu cần. |
| Worker liên tục retry cùng một lỗi | Lỗi vĩnh viễn bị xem nhầm tạm thời. | Giới hạn attempts, phân loại lỗi, chuyển DLQ và cảnh báo. |

### Bài học từ giới hạn của nhà cung cấp

Atlassian lưu ý payload vượt **256 KB có thể khiến webhook không được phát ra**. Do đó ngay cả kiến trúc nhận bền vững cũng không phải bảo đảm mọi sự kiện nguồn đều đến. Với tích hợp quan trọng (chẳng hạn đồng bộ trạng thái phát hành), thiết kế **job định kỳ đối soát các PR/commit/build thông qua API Bitbucket** để phát hiện chênh lệch và lên lịch xử lý lại một cách idempotent.

## 14. Thực hành có kiểm soát

**Tình huống:** Nhóm có repository sandbox `acme-dev/orders-api-sandbox`. Khi PR được merge vào nhánh tích hợp, receiver tạo job cập nhật dashboard và gửi thông báo. Một lần cập nhật dashboard mất 25 giây. Mục tiêu là để Bitbucket nhận HTTP response nhanh, còn công việc được worker thực thi an toàn.

### Phần A — Thiết kế kiến trúc

1. Vẽ đường đi từ `pullrequest:fulfilled` đến endpoint HTTPS, HMAC validator, inbox/outbox, queue, worker và dashboard.
2. Xác định **điểm bắt buộc ghi bền vững** trước khi trả `202`.
3. Đặt một **business idempotency key** dựa trên repo UUID, PR ID và định danh merge/commit đã xác nhận.
4. Chọn retry/backoff và tình huống cần chuyển DLQ.
5. Thiết kế ít nhất ba metric: request duration p95, queue age và DLQ count.

### Phần B — Thử các trường hợp biên

| Kịch bản giả lập | Kết quả mong đợi |
| --- | --- |
| Request hợp lệ, queue lưu thành công | Trả `202` nhanh; đúng một job nghiệp vụ được lên lịch. |
| Gửi lại cùng delivery | Trả 2xx; không tạo job/side effect trùng. |
| HMAC không hợp lệ | Trả `401/403`, không enqueue. |
| Storage ngừng hoạt động | Trả `503`, không giả vờ accepted; log/cảnh báo. |
| Worker thực thi tác vụ 25 giây | HTTP response đã trả trước; worker báo DONE khi xong. |
| Worker crash ngay sau gọi API downstream | Tái xử lý kiểm tra effect/idempotency key trước khi gọi lại. |
| API downstream tạm trả 503 | Worker retry với backoff và giới hạn attempts. |
| Job lỗi vĩnh viễn | Chuyển DLQ, lưu reason code, cần người phụ trách can thiệp. |
| Sự kiện cũ đến sau sự kiện mới | Không ghi đè trạng thái mới bằng dữ liệu cũ. |

Không cần tạo webhook thật tới endpoint ngoài Internet nếu không được tổ chức cấp quyền. Có thể dùng payload và request **giả lập cục bộ** qua test harness để kiểm chứng luồng xử lý. Tránh thử bằng cách push hoặc merge vào repository production.

### Phần C — Câu hỏi ôn tập

1. Tại sao không nên chạy test 25 giây rồi mới trả HTTP 200 cho Bitbucket?
2. `202 Accepted` có chứng minh job nền đã hoàn thành chưa?
3. Vì sao việc gọi `queue.push()` nhưng chưa xác nhận ghi thành công vẫn chưa đủ để ACK webhook?
4. `X-Hub-Signature` được tính trên JSON đã parse hay **raw body**?
5. Khi nào Bitbucket Cloud thử gửi lại webhook theo tài liệu và tối đa bao nhiêu lần bổ sung?
6. Chống trùng theo `X-Request-UUID` đã bảo đảm không tạo hai bản phát hành chưa? Vì sao?
7. Với event `pullrequest:updated` đến sai thứ tự, bạn làm gì để dashboard không lùi trạng thái?
8. Nếu Bitbucket ghi nhận 202 nhưng worker thất bại, bạn xem metric và log nào?
9. Vì sao có thể cần đối soát API khi webhook payload quá lớn?
10. Vì sao phải tách quyền của webhook receiver, worker đọc Git và hệ thống deploy?

**Gợi ý trả lời:** (1) Bitbucket có giới hạn chờ khoảng 10 giây; (2) chưa, chỉ đã tiếp nhận; (3) process có thể chết làm mất dữ liệu; (4) raw bytes; (5) với 5xx có tối đa hai lần gửi thêm; (6) chưa, business effect/API ngoài vẫn có thể chạy trùng; (7) kiểm tra version hoặc lấy trạng thái hiện tại; (8) inbox/outbox, queue age, job attempts, DLQ, request ID; (9) sự kiện có thể không được gửi khi vượt giới hạn; (10) giảm thiểu tác động khi credential bị lộ hoặc event sai phạm vi.

## 15. Checklist triển khai receiver webhook

- [ ] Đúng Bitbucket Cloud workspace/repository và đúng nhóm event đã đăng ký.
- [ ] Endpoint dùng HTTPS và certificate validation; webhook có secret đủ mạnh.
- [ ] HMAC được kiểm tra trên **raw body** trước khi tin payload.
- [ ] Chỉ nhận event và repository/branch nằm trong policy.
- [ ] Body size, timeout và khả năng chịu tải của endpoint đã được kiểm soát.
- [ ] Có **durable inbox/queue**; không trả 2xx trước khi ghi thành công.
- [ ] Có unique key ở tầng delivery và **idempotency theo nghiệp vụ** ở worker.
- [ ] Worker retry lỗi tạm thời với backoff, giới hạn attempts và DLQ.
- [ ] Tác vụ có thể chạy lại khi crash giữa chừng mà không tạo side effect trùng.
- [ ] Xử lý sự kiện trễ/khác thứ tự; kiểm tra branch/PR/commit mới nhất khi cần.
- [ ] Có request log, correlation ID, metric p95/queue age/DLQ và cảnh báo.
- [ ] Không ghi secret, raw payload nhạy cảm hoặc token vào log/ticket.
- [ ] Có phương án đối soát API và replay an toàn cho sự kiện có thể thất lạc.
- [ ] Đã thử cả duplicate, invalid signature, storage lỗi và worker crash trên môi trường sandbox.

## 16. Tài liệu tham khảo chính thức

- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): tạo webhook, chọn sự kiện, cấu hình secret, HMAC trên raw body và lưu ý bảo mật.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): các event key, header `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` và cấu trúc payload.
- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): ngưỡng timeout 10 giây, retry với HTTP 5xx, giới hạn 256 KB và Request logs.
- [Atlassian Developer — Bitbucket Cloud webhook API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): REST API quản lý webhook và phạm vi ứng dụng.
- [Atlassian Developer — Repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): định nghĩa webhook và secret trên repository.

## Tổng kết

Đối với Bitbucket Cloud, một webhook receiver đáng tin **không thực hiện toàn bộ công việc trước khi trả HTTP response**. Hãy **xác thực chữ ký, giới hạn và kiểm tra payload, lưu sự kiện bền vững, phản hồi 202 nhanh, rồi giao việc cho worker** có cơ chế retry, idempotency, dead-letter queue và quan trắc. Phân biệt rõ **Bitbucket đã nhận phản hồi 2xx** với **tác vụ nghiệp vụ đã thành công**; xử lý bản gửi lại, sự kiện trễ và cả trường hợp sự kiện không được phát bằng cách đối soát dữ liệu nguồn khi cần. Cách tiếp cận này giúp tích hợp với Pipelines, Jira, hệ thống thông báo và phát hành theo nhóm vừa nhanh vừa có khả năng khôi phục.
