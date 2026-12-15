# Xử lý sự kiện lặp, sai thứ tự và chống tác dụng phụ trùng

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, webhook chuyển thông tin về `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled` và nhiều sự kiện khác từ repository đến một dịch vụ nhận HTTP. Các dịch vụ này có thể gửi thông báo, cập nhật Jira/dashboard, khởi chạy CI ngoài Bitbucket Pipelines hoặc đưa phiên bản đã merge vào quy trình phát hành. Điểm khó không chỉ là **nhận đúng payload** mà còn là **xử lý đúng khi webhook đến nhiều lần, không đúng thứ tự hoặc xảy ra đồng thời**.

Sau bài học thuộc chương **Webhook**, bạn có thể:

- Phân biệt **retry của cùng một delivery**, **sự kiện nghiệp vụ khác nhau nhưng cùng tác dụng**, và **sự kiện cũ tới sau sự kiện mới**.
- Đọc header `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` và những trường payload cần thiết.
- Thiết kế **idempotency key** theo *ý nghĩa nghiệp vụ*, không chỉ theo request UUID.
- Dùng **inbox/event ledger**, ràng buộc unique và transaction để chống xử lý trùng khi có nhiều worker.
- Phân biệt lỗi delivery, lỗi xử lý bất đồng bộ và hiệu ứng phụ trên hệ thống bên ngoài.
- Dùng **version/watermark**, truy vấn trạng thái hiện tại và kiểm tra lại trước tác vụ nhạy cảm để giảm rủi ro sự kiện sai thứ tự.
- Tạo luồng xử lý có queue, retry backoff, dead-letter queue (DLQ), audit và đối soát định kỳ.
- Vận dụng thiết kế an toàn khi cập nhật trạng thái PR, khởi chạy CI, gửi thông báo và deploy.

> **Phạm vi:** Bitbucket Cloud và dịch vụ receiver do nhóm quản lý. Mã/SQL trong bài là ví dụ thiết kế, không được triển khai thẳng vào production khi chưa hoàn thiện bảo mật, quyền, kiểm thử tích hợp và xử lý failure. Không giả định Bitbucket bảo đảm delivery **exactly once** hoặc luôn giữ nguyên thứ tự mà ứng dụng mong muốn.

## 2. Vì sao một sự kiện không đồng nghĩa một tác vụ duy nhất?

Webhook là **thông báo qua mạng**. Một delivery cần đi từ Bitbucket Cloud qua Internet đến endpoint, được xác thực, ghi nhận rồi kích hoạt xử lý nghiệp vụ. Dù dữ liệu nguồn đúng, bất kỳ chặng nào cũng có thể bị timeout, mất kết nối hoặc lỗi sau khi nhận.

### 2.1. Ba vấn đề thường bị gộp làm một

| Hiện tượng | Ví dụ | Vì sao xảy ra? | Biện pháp trọng tâm |
| --- | --- | --- | --- |
| **Delivery lặp (retry/replay)** | `repo:push` tới receiver, server ghi queue rồi trả 500; Bitbucket gửi lại. | Sender không chắc request đầu đã được tiếp nhận. | Lưu định danh delivery và **unique idempotency key** bền vững trước khi trả thành công. |
| **Sự kiện khác nhau, cùng hiệu ứng** | Merge PR phát `pullrequest:fulfilled` và cập nhật `main` phát `repo:push`; cả hai đều yêu cầu deploy. | Hai loại sự kiện mô tả hai góc nhìn của cùng thay đổi. | Chọn một nguồn trigger chính hoặc **khóa tác vụ nghiệp vụ** theo release/ref/commit. |
| **Sai thứ tự / xử lý đồng thời** | Push commit B xảy ra sau A nhưng worker xử lý B trước, rồi A ghi đè dashboard. | Queue, mạng, retry, nhiều worker và công việc chậm tạo ra thứ tự hoàn tất khác thứ tự phát sinh. | Truy vấn trạng thái hiện tại, so sánh version, serialize theo đối tượng hoặc dùng compare-and-swap. |

Vấn đề thứ tư là **mất delivery**: webhook không đến vì network, kích thước payload, cấu hình hoặc retry đã hết. Idempotency **không** tự giải quyết việc này; cần **reconciliation** qua REST API/snapshot của hệ thống đích.

### 2.2. Ví dụ dòng thời gian

```text
Thời điểm     Bitbucket                     Receiver/Worker
09:00:00      Push A vào main
09:00:01      POST A ---------------------> Nhận A, lưu queue
09:00:02                                   Phản hồi 500 do lỗi khi trả HTTP
09:00:03      Thử gửi A lần nữa --------> Nhận A lần 2
09:00:04      Push B vào main
09:00:05      POST B ---------------------> Nhận B
09:00:06                                   Worker B hoàn tất trước
09:00:08                                   Worker A mới hoàn tất

Không có guard:
  - A có thể tạo 2 build/deploy.
  - Trạng thái hiển thị của B có thể bị A ghi đè.
```

**Mục tiêu thiết kế:** Cùng một ý định nghiệp vụ không gây tác dụng phụ ngoài dự kiến khi nhận lại event; dữ liệu cuối phản ánh trạng thái đúng ở Bitbucket; hệ thống còn khả năng tự phục hồi nếu delivery bị lỡ.

## 3. Những bảo đảm thực tế của Bitbucket Cloud

### 3.1. Request headers và retry

Theo tài liệu Atlassian, webhook request của Bitbucket Cloud có các header:

| Header | Ý nghĩa | Dùng đúng cách |
| --- | --- | --- |
| `X-Event-Key` | Loại event, ví dụ `repo:push`. | Chọn logic xử lý theo schema của event. |
| `X-Hook-UUID` | Định danh webhook đã kích hoạt request. | Phân biệt webhook của các cấu hình khác nhau. |
| `X-Request-UUID` | Định danh request do Bitbucket gửi. | Correlation cho request log và điều tra delivery; không tự suy là khóa nghiệp vụ duy nhất. |
| `X-Attempt-Number` | Lần thử gửi payload. | Phân biệt các attempt trong delivery và hỗ trợ chẩn đoán retry. |
| `X-Hub-Signature` | HMAC của raw body nếu webhook có secret. | Xác minh integrity và nguồn request trước khi tiếp nhận nghiệp vụ. |

Bitbucket Cloud được Atlassian mô tả là **tự gửi lại tối đa hai lần** khi endpoint trả HTTP trong **khoảng 500–599**. Nếu chưa nhận phản hồi sau khoảng **10 giây**, delivery bị báo timeout. Không giả định tất cả lỗi 4xx, mạng và timeout sẽ được retry theo cùng một quy tắc. Khi cần biết thực tế, xem **Webhooks → View requests → View details**. Lịch sử request phải được bật trước để ghi những request tiếp theo.

**Quan trọng:** Tài liệu có `X-Request-UUID` và `X-Attempt-Number`, nhưng không nên suy ra một quy ước bất biến rằng request UUID luôn không đổi giữa mọi attempt, webhook hoặc đường xử lý. Dùng chúng để **truy vết**; để bảo đảm chống side effect lặp, thêm **khóa nghiệp vụ ổn định** và unique constraint.

### 3.2. Đừng suy “đến đúng thứ tự” từ các timestamp

Webhook không phải commit log có khóa thứ tự toàn cục dành cho receiver. Ngay cả khi request đến theo đúng thời gian, một worker có thể xử lý chậm hơn worker khác. Hơn nữa:

- `X-Attempt-Number` là **số lần gửi**, **không** phải version của commit hoặc PR.
- `X-Request-UUID` là **request ID**, **không** cho biết event nào mới hơn.
- `actor`, commit author timestamp và `pullrequest.updated_on` là dữ liệu khác nhau; đồng hồ người dùng/đơn vị thời gian không thể thay thế một thứ tự commit đáng tin.
- Hai branch phát triển song song không có **một version số** để so sánh lớn/nhỏ.

Với Git, commit hash **không tăng dần**; chỉ nên so ancestry khi cần, hoặc hỏi lại ref hiện hành. Với PR, có thể dùng `updated_on` làm tín hiệu quan sát nhưng khi quyết định quan trọng vẫn nên **truy vấn trạng thái PR hiện tại qua API**.

## 4. Phân tích payload để lấy khóa đúng

### 4.1. `repo:push` có thể thay nhiều Git refs

Payload push có `repository`, `actor` và `push.changes[]`. Mỗi phần tử mô tả ref trước/sau; một push có thể thay nhiều ref. Theo tài liệu:

- `new=null` khi ref bị xóa.
- `old=null` khi ref mới được tạo.
- `new.type` có thể là `branch` hoặc `tag`.
- `new.target.hash` là commit sau khi ref thay đổi (khi `new` tồn tại).
- `forced` nhận diện force-push.
- `commits` thường chỉ tối đa **5 commit** và có `truncated`; không lấy mảng này làm toàn bộ lịch sử.

Payload rút gọn:

```json
{
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "push": {
    "changes": [
      {
        "old": { "type": "branch", "name": "main", "target": { "hash": "aaaa111" } },
        "new": { "type": "branch", "name": "main", "target": { "hash": "bbbb222" } },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [{ "hash": "bbbb222", "message": "Fix API validation" }],
        "truncated": false
      }
    ]
  }
}
```

Đây là JSON **minh họa**, hash rút gọn không dùng như khóa sản xuất. Khi tạo idempotency key thật, chọn **hash đầy đủ** mà payload cung cấp (và nơi cần, xác minh qua API).

### 4.2. `pullrequest:*` có đối tượng PR cụ thể

Các sự kiện phổ biến:

| Event | Ý nghĩa nghiệp vụ | Khóa thường phù hợp |
| --- | --- | --- |
| `pullrequest:created` | PR được tạo. | Repository đích + PR ID + loại hành động `pr-created`. |
| `pullrequest:updated` | Metadata hoặc nội dung PR được cập nhật. | Xử lý theo trạng thái PR mới nhất; không mặc định mọi update phải gửi thông báo. |
| `pullrequest:approved` / `pullrequest:unapproved` | Reviewer thay đổi trạng thái approval. | Repository + PR ID + reviewer + *trạng thái hiện tại*; truy vấn lại khi cần. |
| `pullrequest:fulfilled` | PR được merged. | Repository đích + PR ID + `pr-merged` cho thông báo, hoặc **deployment revision** cho deploy. |
| `pullrequest:rejected` | PR bị declined. | Repository đích + PR ID + `pr-declined`. |

**Đừng dùng riêng PR ID** làm khóa trên toàn hệ thống: các repository khác nhau có thể có PR cùng số `36`. Với PR từ fork, source repository khác destination; luôn xác nhận repository/branch đích khi cập nhật hệ thống phát hành.

### 4.3. Delivery key và business key khác nhau

| Tầng chống lặp | Ví dụ key | Mục đích | Điều không bảo đảm |
| --- | --- | --- | --- |
| **Delivery/inbox** | `hookUUID + requestUUID` và metadata attempt khi cần | Truy vết, giảm xử lý lại cùng request. | Không phát hiện hai event khác nhau cùng kích hoạt deploy. |
| **Git ref update** | `repoUUID + refType + refName + oldHash + newHash` | Chống xử lý lại cùng một chuyển đổi ref. | Force-push có thể làm ref quay lại hash cũ; cần xét mục đích và trạng thái hiện tại. |
| **Build** | `repoUUID + commitHash + pipelineKind` | Một build logic cho một commit và loại kiểm tra. | Không áp dụng cho build được chủ động rerun theo phiên bản cấu hình mới nếu không bổ sung `runVersion`. |
| **PR notification** | `repoUUID + prID + eventPurpose` | Không gửi lại một thông báo “PR đã merge”. | Những cập nhật hợp lệ khác của PR cần key riêng/refresh state. |
| **Deployment** | `environment + service + releaseRevision` | Tránh hai yêu cầu deploy cùng bản vào cùng môi trường. | Không tự bảo đảm bản cũ không chạy sau bản mới; cần guard thứ tự. |

**Nguyên tắc:** Chọn khóa theo **tác dụng phụ muốn thực hiện đúng một lần về mặt logic**, không chọn chỉ theo payload raw, thời điểm nhận hoặc số lần thử.

## 5. Ba lớp idempotency cần phối hợp

### 5.1. Lớp A — Xác thực request trước khi ghi inbox

Receiver cần:

1. Chỉ nhận HTTPS, giới hạn kích thước body và kiểm tra định dạng method/content type.
2. Xác minh `X-Hub-Signature` bằng HMAC với **raw bytes**, secret lưu an toàn và so sánh constant-time.
3. Kiểm tra `X-Event-Key` thuộc danh sách được chấp nhận.
4. Kiểm tra `repository.uuid`/repository thực tế khớp allowlist, cùng với hook identity đã cấu hình.
5. Parse JSON sau khi kiểm tra chữ ký và validate những trường dùng để tạo key; bỏ qua event ngoài phạm vi mà không phát sinh tác dụng phụ.

Header `X-Event-Key`, `X-Request-UUID`, branch name hoặc PR ID **không tự được xác thực nếu chỉ đọc chuỗi header**. HMAC là bằng chứng request body không bị sửa khi truyền với secret đúng; ứng dụng cũng cần kiểm tra header và danh tính hook trong cấu hình được tin cậy. Với hệ thống nhiều nguồn gửi, ràng buộc secret theo **hook/workspace** phù hợp.

### 5.2. Lớp B — Inbox và unique constraint

Không dùng biến `Set` trong RAM của từng web server để chống trùng trong production: server có thể restart, scale thành nhiều instance hoặc mất dữ liệu. Nên có **cơ sở dữ liệu/queue bền vững** hỗ trợ tạo record chỉ một lần theo khóa.

Ví dụ lược đồ PostgreSQL:

```sql
-- Event đã được xác thực và tiếp nhận
CREATE TABLE webhook_inbox (
  id             BIGSERIAL PRIMARY KEY,
  hook_uuid      TEXT NOT NULL,
  request_uuid   TEXT,
  event_key      TEXT NOT NULL,
  repository_uuid TEXT NOT NULL,
  business_key   TEXT NOT NULL UNIQUE,
  payload        JSONB NOT NULL,
  state          TEXT NOT NULL DEFAULT 'PENDING',
  attempts       INTEGER NOT NULL DEFAULT 0,
  received_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at   TIMESTAMPTZ
);

CREATE INDEX webhook_inbox_pending
  ON webhook_inbox (state, received_at);

-- Chỉ một job logic cho mỗi mục tiêu; các loại job có unique key riêng.
CREATE TABLE integration_jobs (
  id             BIGSERIAL PRIMARY KEY,
  job_key        TEXT NOT NULL UNIQUE,
  job_type       TEXT NOT NULL,
  payload        JSONB NOT NULL,
  state          TEXT NOT NULL DEFAULT 'PENDING',
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Khi ghi inbox bằng transaction, dùng `INSERT ... ON CONFLICT DO NOTHING` trên `business_key`. Nếu record đã có, receiver **ghi nhận delivery trùng và trả 2xx**, không xếp thêm job. Nếu database không thể ghi bền vững, trả lỗi server để cơ chế retry có cơ hội hoạt động, thay vì trả 2xx giả thành công.

Ví dụ SQL:

```sql
INSERT INTO webhook_inbox
  (hook_uuid, request_uuid, event_key, repository_uuid, business_key, payload)
VALUES
  ($1, $2, $3, $4, $5, $6::jsonb)
ON CONFLICT (business_key) DO NOTHING
RETURNING id;
```

**Quan trọng:** `business_key` không nên dùng cho tất cả event nếu mục tiêu khác nhau. Ví dụ webhook `pullrequest:updated` hợp lệ nhiều lần, cần chọn khóa cho **mỗi revision/state change** hoặc biến nó thành yêu cầu **refresh PR hiện tại**. Không “xóa hết update về sau” chỉ vì PR ID đã từng được nhìn thấy.

### 5.3. Lớp C — Idempotency của tác vụ bên ngoài

Inbox chống trùng khi tiếp nhận, **chưa đủ** để chống tác dụng phụ sau khi worker làm việc. Có một khoảng nguy hiểm:

```text
Worker gọi API Deploy hoặc gửi email
            |
            v
Hệ thống đích đã thực hiện thành công
            |
            X Worker chết trước khi ghi DONE vào database
            |
            v
Worker retry và gọi API lần nữa
```

Đây là lý do **không thể chỉ dựa vào “exactly once queue consumer” để bảo đảm side effect exactly once trên hệ thống ngoài**. Cần thêm:

- API đích hỗ trợ **Idempotency-Key** (nếu có): truyền **cùng khóa** cho mọi retry của cùng tác vụ.
- Nếu API không hỗ trợ, thiết kế hành động dạng **PUT/upsert trạng thái mong muốn**, hoặc kiểm tra trạng thái đích trước khi gọi.
- Dùng bảng `integration_jobs` với unique `job_key`; giữ state `PENDING/RUNNING/SUCCEEDED/FAILED`.
- Với email/thông báo, ghi **notification key** và chấp nhận rủi ro còn lại khi nhà cung cấp không cung cấp idempotency.
- Với deploy, lock/lease theo environment và kiểm tra version **ngay trước khi bắt đầu hoặc chuyển trạng thái cuối cùng**.

**Khả năng cần nêu rõ với người vận hành:** Không phải mọi hệ thống ngoài có thể bảo đảm exactly once tuyệt đối. Mục tiêu thực tế là **at-least-once delivery + idempotent business effects + reconciliation**.

## 6. Transactional inbox và outbox: tránh mất việc khi trả 2xx

### 6.1. Đừng ACK trước khi lưu bền vững

Nếu receiver trả HTTP `204` rồi mới bắt đầu lưu queue, process có thể chết khiến event mất hoàn toàn. Ngược lại, nếu đã lưu queue nhưng response bị mất, sender retry; inbox phải nhận ra và không tạo thêm tác vụ.

Quy trình đề xuất:

```text
HTTP POST
  |
  +--> Verify raw-body HMAC
  +--> Validate event/schema/repository
  +--> BEGIN TRANSACTION
  |      +--> INSERT inbox ON CONFLICT DO NOTHING
  |      +--> INSERT outbox/job nếu event mới
  |      +--> COMMIT
  +--> HTTP 2xx (đã lưu bền vững)
                           |
                           v
                     Worker/Outbox dispatcher
                       +--> gọi hệ thống đích
                       +--> lưu kết quả
                       +--> retry/DLQ khi lỗi
```

Với queue không nằm trong cùng database, dùng **transactional outbox**: transaction ghi cả inbox và thông điệp outbox vào cùng DB; một dispatcher riêng gửi outbox tới broker rồi đánh dấu đã gửi. Bản thân dispatcher có thể gửi trùng nếu crash giữa publish và mark, nên worker vẫn cần idempotency.

### 6.2. Pseudocode receiver

```text
function acceptWebhook(request):
    require HTTPS
    raw = readRawBodyWithLimit(request, maxBytes)
    assertValidHMAC(raw, request.headers, secretForHook)
    event = validateJSONSchema(raw)
    assertAllowedRepositoryAndEvent(event)

    businessKey = deriveKey(event)
    beginTransaction()
      inserted = insertInboxIfAbsent(businessKey, event)
      if inserted:
          insertOutboxIfAbsent(jobKey(event), classifyJob(event))
    commit()

    return HTTP 204
```

Đây là **pseudocode**, không phải chức năng Node/Python được cung cấp sẵn. Các lệnh `insert...IfAbsent` phải được thực thi bằng **unique constraint/transaction** để hai HTTP request đồng thời không cùng thắng. Chỉ trả 204 sau commit; nếu DB lỗi trước commit, trả 5xx để báo chưa nhận bền vững.

## 7. Xử lý sự kiện sai thứ tự

### 7.1. Sai thứ tự đến và sai thứ tự hoàn tất đều nguy hiểm

Giả sử Git branch `main` chuyển từ commit A sang B:

```text
08:00 Push A thành công, webhook A tạo job index(A).
08:01 Push B thành công, webhook B tạo job index(B).
08:02 Worker B ghi dashboard: main = B.
08:03 Worker A ghi dashboard: main = A.  <-- Sai, dù A gửi trước!
```

Vấn đề ở đây là **last-completion-wins** thay vì **latest-authoritative-state-wins**. Không sửa bằng cách so sánh hash B lớn hơn A: commit hash là chuỗi định danh, **không** là số thứ tự tăng.

### 7.2. Bốn mẫu giải quyết

| Phương án | Ý tưởng | Khi phù hợp / giới hạn |
| --- | --- | --- |
| **Fetch-current-state** | Sau webhook, gọi Bitbucket REST API để đọc trạng thái repo/PR hiện tại. | Dashboard tổng hợp; tránh áp dụng snapshot cũ. Cần quyền API và xử lý rate limit. |
| **Serialize theo entity** | Chỉ một worker xử lý các job của cùng `repo + branch` hoặc `repo + PR ID`. | Tác vụ cần thứ tự xử lý; vẫn phải kiểm tra phiên bản vì delivery có thể đến sai thứ tự. |
| **Watermark/version + CAS** | Lưu version đã áp dụng, update khi sự kiện mới hơn. | Nguồn có version so sánh đáng tin; với Git hash cần xét ancestry/ref hiện tại. |
| **Convergent/desired-state processing** | Event chỉ đánh dấu “cần refresh”; worker tính lại trạng thái từ nguồn chuẩn rồi upsert. | Đồng bộ trạng thái cuối (PR dashboard, branch head). Nhiều event có thể gộp thành một job refresh. |

Với thông tin như **PR hiện đang OPEN/MERGED/DECLINED**, phương án **fetch current PR** thường an toàn hơn việc lấy từng webhook làm mệnh lệnh “đặt trạng thái theo payload”. Với build/deploy, chọn **commit/release cụ thể** và guard deployment version theo chính sách; không chỉ cập nhật state theo thời gian nhận webhook.

### 7.3. PR dashboard: refresh thay vì ghi trạng thái cũ

```text
Event received: pullrequest:updated, PR #36
Event received: pullrequest:fulfilled, PR #36

Queue key: refresh-pr:repo-uuid:36

Worker:
  GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/36
  if found:
      UPSERT pr_state from current API response
  else:
      follow controlled handling for inaccessible/deleted PR
```

Khi API trả state hiện tại là `MERGED`, một webhook `pullrequest:updated` đã chậm tới sau không được làm dashboard lùi về `OPEN`. Nếu có nhiều worker, dùng lock/CAS khi ghi snapshot để worker lấy dữ liệu cũ không ghi đè snapshot mới.

**Cẩn thận:** Trường `pullrequest.updated_on` hữu ích cho chẩn đoán, nhưng chưa chắc đủ làm **version bảo đảm tính đơn điệu** trong mọi thao tác. Với trạng thái nhạy cảm, nên đồng bộ snapshot mới nhất và có kiểm tra điều kiện khi ghi DB.

### 7.4. Branch ref: đối chiếu với commit HEAD hiện hành

Với `repo:push` tới `main`:

1. Đọc `change.new.target.hash` ở event.
2. Trước khi tạo job “xây dựng trạng thái mới nhất”, gọi REST/Git đọc **HEAD hiện hành của main**.
3. Nếu HEAD khác commit trong event, không triển khai bản cũ như thể nó mới nhất; lên lịch refresh/build cho HEAD mới hoặc dùng job riêng nếu nghiệp vụ yêu cầu build mọi commit.
4. Nếu `forced=true` hoặc ref bị tạo/xóa, xử lý theo chính sách riêng; **đừng áp dụng suy luận ancestry tuyến tính** khi có force-push.
5. Ghi commit hash đã kiểm chứng vào job và kiểm tra lại trước thao tác deploy không thể đảo ngược.

Ví dụ endpoint tham chiếu:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches/main
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pr_id}
```

`GET` là truy vấn đọc; thao tác này không thay đổi repository. Nếu đang xử lý hàng nghìn event, áp dụng cache ngắn, coalescing và backoff để không vượt hạn mức Bitbucket API.

## 8. Chống side effect trùng: ví dụ deploy và thông báo

### 8.1. Một merge có thể tạo hai tín hiệu

Ví dụ PR `#36` merge vào `main` và làm HEAD thành commit `C`:

```text
pullrequest:fulfilled (PR #36) -----+
                                     +--> "Deploy production C" (nếu cấu hình sai: 2 job)
repo:push (main -> commit C) -------+
```

Hai cách thiết kế:

**Cách A — Một trigger chính:** chỉ `repo:push` của `main` làm nguồn deploy; `pullrequest:fulfilled` chỉ cập nhật dashboard/notification. Phù hợp nếu production cần cập nhật cho mọi thay đổi hợp lệ lên `main`, kể cả không qua PR.

**Cách B — Cả hai cùng yêu cầu một job logic:** chuẩn hóa về `deploy:<env>:<service>:<release-commit>`. Unique key khiến chỉ một job tồn tại cho commit C, dù event bắt nguồn từ push hay PR merge. Phải lấy **đúng commit ở nhánh đích**; `source.commit.hash` của PR không luôn là hash đích sau squash/merge.

### 8.2. Deploy cần kiểm tra “không lùi phiên bản”

Chỉ unique `deploy:prod:api-service:C` không đủ: nếu job B chạy xong trước job A, prod vẫn có thể trở lại A. Cần:

- Hàng đợi riêng hoặc lock có thời hạn cho **environment + service**.
- Mỗi job mang `releaseRevision` và thông tin **trạng thái mong muốn**.
- Trước khi bắt đầu deploy, kiểm tra target commit/ref được chính sách hiện hành chọn.
- Nếu platform có **compare-and-swap / deployment generation**, chỉ cập nhật nếu không bị phiên bản mới hơn vượt qua.
- Khi deploy hoàn tất, đánh dấu outcome, xác minh health checks và không cho một job stale override phiên bản mới.
- Với rollback có chủ đích, tạo **lệnh rollback riêng được ủy quyền**; không để webhook cũ bị retry vô tình đóng vai trò rollback.

**Không thể bảo đảm an toàn production chỉ từ khóa idempotency**; cần thêm thứ tự phiên bản, approval, môi trường và khả năng khôi phục.

### 8.3. Gửi notification: phân biệt trùng và nội dung cập nhật

“Thông báo PR được tạo” chỉ cần một lần cho `repoUUID + prID + created`. “Thông báo có bình luận mới” cần key theo `repoUUID + prID + commentID`, không phải chỉ theo PR ID. “Bảng tổng hợp số reviewer đã approve” nên **upsert trạng thái mới nhất** thay vì gửi email cho mỗi lần webhook đến.

| Tác vụ | Khóa logic | Chính sách |
| --- | --- | --- |
| Gửi email PR mới | `pr-created:<repoUUID>:<prID>` | Một lần; có thể có thao tác resend thủ công với key khác có kiểm soát. |
| Đồng bộ PR hiện tại | `refresh-pr:<repoUUID>:<prID>` | Coalesce nhiều event, fetch trạng thái mới nhất. |
| Thông báo comment mới | `pr-comment:<repoUUID>:<prID>:<commentID>` | Một lần trên mỗi comment. |
| Chạy unit test theo commit | `unit-test:<repoUUID>:<commitHash>:<configVersion>` | Chống chạy trùng trong cùng phiên bản cấu hình; cho phép rerun có chủ đích. |
| Deploy một bản release | `deploy:<environment>:<service>:<releaseRevision>` | Chống trùng và áp dụng guard thứ tự phiên bản. |

## 9. Retry, backoff, DLQ và reconciliation

### 9.1. Phân loại lỗi trước khi retry

| Loại lỗi | Ví dụ | Hành vi đề xuất |
| --- | --- | --- |
| **Không thể xác thực / sai schema** | HMAC sai, thiếu repository ID, JSON lỗi | Từ chối request, **không** thực thi side effect; báo vận hành khi cần. |
| **Dịch vụ nhận không lưu được inbox** | Database down | Trả 5xx nếu chưa ghi bền vững; sender có thể retry theo chính sách. |
| **Downstream tạm thời lỗi** | API CI 503, database/broker chập chờn | Sau khi đã ACK, worker tự retry với backoff/jitter, không chờ HTTP mở lâu. |
| **Lỗi không phục hồi bằng retry** | Thiếu quyền, PR đã xóa, payload không phù hợp | Đánh dấu FAILED/không áp dụng, báo cần can thiệp. |
| **Không rõ downstream đã thực thi chưa** | Timeout sau khi gọi deploy/email | Dùng idempotency key/query trạng thái đích trước khi retry. |

`X-Attempt-Number` chỉ nói về **Bitbucket delivery attempts**, không thay thế bộ đếm `worker.attempts` trong queue. Hai vòng retry có thể diễn ra độc lập; log phải phân biệt.

### 9.2. Backoff và dead-letter queue

Một chính sách nội bộ có thể:

```text
Worker attempt 1 -> lỗi tạm thời
Chờ ~5s + jitter
Worker attempt 2 -> lỗi tạm thời
Chờ ~30s + jitter
Worker attempt 3 -> lỗi tạm thời
Chờ ~2 phút + jitter
...
Quá retry budget -> DLQ + cảnh báo có người xử lý
```

Các khoảng trên **chỉ là ví dụ thiết kế receiver**, không phải lịch retry mặc định do Bitbucket Cloud cam kết. Worker phải giới hạn concurrency, có timeout rõ ràng và không lặp vô tận gây áp lực lên hệ thống CI, Jira hoặc dịch vụ deploy.

**DLQ** giữ sự kiện không xử lý được cùng metadata đã lọc nhạy cảm, nguyên nhân, số lần thử và khả năng replay thủ công **sau khi sửa lỗi**. Replay vẫn phải đi qua idempotency, authorization và stale-event guards.

### 9.3. Reconciliation: xử lý sự kiện bị bỏ lỡ

Bitbucket Cloud có thể không gửi một webhook khi payload quá lớn (tài liệu Atlassian nêu giới hạn khoảng **256 KB**) hoặc khi cấu hình/network gặp vấn đề. Không có hệ thống chống trùng nào tự tạo lại event chưa từng đến.

Ví dụ task định kỳ mỗi 15 phút:

1. Lấy danh sách PR đang mở/đã merge gần đây qua REST API trong phạm vi được phép.
2. So với snapshot PR mà dịch vụ ngoài đang lưu.
3. Tạo job `refresh-pr` cho phần chênh lệch, dùng cùng key/guard như luồng webhook.
4. Với branch `main`, đối chiếu HEAD hiện hành với version dashboard/CI đã ghi.
5. Báo số lượng sự kiện được bổ sung; hạn chế gọi API theo rate limit.

**Webhook** giúp phản ứng nhanh. **Reconciliation** giúp đạt trạng thái cuối đúng khi có mất sự kiện; cả hai dùng chung logic cập nhật idempotent.

## 10. Bảo mật và kiểm soát tính toàn vẹn dữ liệu

Một receiver có idempotency nhưng không xác thực vẫn có thể bị người ngoài gửi payload giả để khóa job hợp lệ hoặc yêu cầu deploy trái phép. Vì vậy:

- **Bắt buộc xác minh HMAC** của Bitbucket Cloud bằng raw body và secret đủ entropy; so sánh timing-safe. Hiện Bitbucket thường ký SHA-256 trong `X-Hub-Signature`; thuật toán có thể thay đổi, nên dùng danh sách hash được phép và kiểm tra format.
- Giữ **TLS certificate verification** bật khi Bitbucket gọi HTTPS endpoint; không dùng URL nhúng token.
- Phân tách secret theo hook/tenant khi có nhiều workspace; không tin `repository.full_name` từ request chưa xác minh.
- Lưu payload hạn chế, mã hóa log theo yêu cầu tổ chức và đặt thời hạn lưu; commit message/PR description có thể chứa dữ liệu nhạy cảm.
- Validate input và không nối `branch`, `commit message` hay PR title trực tiếp vào shell/SQL/URL cho service khác.
- Không nhận lệnh deploy chỉ dựa vào tên branch do webhook mang đến; còn cần kiểm tra quyền, branch restrictions, merge checks/CI status theo chính sách.
- Dùng token ít quyền nhất cho REST API/CI; không cấp workspace Admin chỉ để cập nhật dashboard.
- Có giám sát các dấu hiệu lạm dụng: số lượng delivery lạ, signature mismatch, retry tăng đột biến, trùng business key bất thường.

**HMAC xác thực nguồn và integrity của request**, không tự phòng toàn bộ replay: một request hợp lệ bị ghi lại và gửi lại có thể vẫn có chữ ký hợp lệ. Chống replay phải dựa trên dedupe, thời hạn nhận hợp lý, policy trạng thái hiện tại và giới hạn side effect.

## 11. Quan sát và truy vết delivery trên Bitbucket

Trong Bitbucket Cloud, mở **Repository → Repository settings → Webhooks → View requests**. Nếu chưa bật lưu lịch sử, chọn **Enable history**; Bitbucket sẽ ghi **những request mới từ thời điểm bật**, không khôi phục log trước đó. Trong Request log, chọn **View details** để xem event, request/response headers, HTTP status, các attempts, `TIMEOUT` hoặc `NETWORK ERROR`.

**Chỉ báo vận hành nên theo dõi:**

| Metric / log | Câu hỏi trả lời |
| --- | --- |
| `hook_uuid`, `request_uuid`, `attempt_number`, `event_key` | Delivery này từ hook nào và đã được gửi bao nhiêu lần? |
| `repository_uuid`, `pr_id/ref/hash` | Tác vụ liên quan đối tượng nào? |
| `business_key`, `job_key` | Một sự kiện hay hai sự kiện cùng yêu cầu một side effect? |
| `inbox_inserted` vs `duplicate_skipped` | Có chống trùng ở DB không? |
| `job_state`, `worker_attempts`, `downstream_request_id` | Tác vụ chạy thành công, retry hay mắc kẹt? |
| `stale_event_skipped`, `desired_version` | Event cũ bị bỏ đúng lúc chưa? |
| `dlq_count`, `queue_lag`, `reconcile_repairs` | Hệ thống có đang mất đồng bộ hay tích tụ lỗi? |

Không đưa toàn bộ payload private repository vào dịch vụ log công khai. Khi gửi ticket hỗ trợ Atlassian, chỉ chia sẻ ID và log đã che dữ liệu nhạy cảm theo chính sách.

## 12. Các lỗi thiết kế và cách xử lý

| Biểu hiện | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Một push chạy CI hai lần | Sender retry, hoặc receiver chạy job trước khi ghi dấu đã nhận. | Unique key `repo+commit+pipelineKind` trong DB, enqueue trong transaction. |
| Một merge tạo hai deployment | `repo:push` và `pullrequest:fulfilled` cùng gọi deploy. | Chỉ một trigger chính hoặc unique `env+service+releaseRevision`. |
| Dashboard ghi PR thành OPEN sau khi đã MERGED | `pullrequest:updated` cũ hoàn tất sau `fulfilled`. | Refresh PR hiện tại qua API, dùng lock/CAS khi upsert. |
| Dashboard báo branch HEAD cũ | Job A hoàn tất sau job B. | Đọc HEAD mới nhất, kiểm tra version trước khi commit state. |
| Event xóa branch gây lỗi null | `push.changes[].new` là null. | Kiểm tra `created/closed/new/old` và loại ref trước khi đọc target. |
| Dedupe không hoạt động khi scale receiver | Dùng `Set` trong RAM từng instance. | Dùng unique constraint và kho bền vững dùng chung. |
| Sự kiện đến lại sau restart nhưng được xử lý hai lần | Không lưu job ID/outcome bền vững. | Transactional inbox/outbox và idempotency phía downstream. |
| Email gửi hai lần sau timeout | Email provider đã gửi nhưng receiver chưa ghi SUCCEEDED. | Dùng provider idempotency key nếu có; nếu không, kiểm tra trạng thái và chấp nhận/giới hạn rủi ro còn lại. |
| Retry liên tục làm nghẽn hệ thống | Không phân biệt lỗi tạm thời với lỗi vĩnh viễn. | Backoff+jitter, attempt budget và DLQ. |
| Event đã lưu nhưng không ai xử lý | Queue/worker ngừng hoạt động, outbox chưa dispatch. | Metric queue lag, outbox dispatcher, cảnh báo/khởi động lại an toàn. |
| Nhận 2xx rồi event mất | ACK trước khi ghi queue/DB thành công. | Chỉ trả success sau khi đã lưu bền vững. |
| Bitbucket không có request log của event cũ | History chưa được bật trước thời điểm event. | Bật history cho delivery mới; đối soát state qua API. |
| Payload lớn không tới receiver | Vượt giới hạn payload 256 KB hoặc lỗi kết nối. | Kiểm tra Atlassian request logs, giảm dữ liệu, dùng reconciliation API. |
| Duplicate request IDs khác nhau nhưng cùng deploy | Chỉ dedupe bằng `X-Request-UUID`. | Dedupe thêm bằng **business key** gắn vào side effect. |
| HMAC đúng nhưng payload gây hành động không được phép | Chưa kiểm tra repository/branch/role/policy. | Xác thực + allowlist + kiểm tra trạng thái nguồn và quyền trước khi chạy. |

## 13. Bài thực hành: ba lỗi, một quy trình an toàn

**Bối cảnh:** Nhóm có repository private `nhom-san-pham/api-service-lab`, branch `main` được bảo vệ. Endpoint thử nghiệm nhận `repo:push`, `pullrequest:updated` và `pullrequest:fulfilled`. Tác vụ của receiver là cập nhật dashboard và yêu cầu CI/deploy đã được ủy quyền. Không cần thay đổi branch production để thực hiện bài.

### Phần A — Phân tích delivery lặp

Giả sử receiver đã nhận:

```text
Delivery A: X-Event-Key=repo:push
            X-Request-UUID=req-001
            X-Attempt-Number=1
            main -> commit bbbb222
            HTTP response=500 (DB đã ghi inbox và job)

Delivery A được gửi lại (tình huống mô phỏng):
            X-Event-Key=repo:push
            X-Attempt-Number=2
            main -> commit bbbb222

Đồng thời, một worker khác cũng cố tạo job build bbbb222.
```

**Nhiệm vụ:** Chọn `business_key` để chỉ có một job `ci-unit-test` cho commit `bbbb222`. Đề xuất transaction SQL dùng unique constraint. Giải thích tại sao không chỉ kiểm tra `SELECT` rồi `INSERT` không có ràng buộc unique (hai worker có thể đọc “chưa có” cùng lúc).

**Đáp án mẫu:** `unit-test:repo-uuid:bbbb222:config-v1`, dùng `INSERT ... ON CONFLICT DO NOTHING` hoặc thao tác atomic tương đương; trả HTTP 2xx cho duplicate đã tiếp nhận bền vững.

### Phần B — Xử lý sai thứ tự

```text
10:00:00 A: main -> bbbb222
10:00:02 B: main -> cccc333
10:00:04 Worker B cập nhật "main=cccc333"
10:00:07 Worker A muốn cập nhật "main=bbbb222"
```

**Nhiệm vụ:** Thiết kế logic ngăn A làm dashboard lùi phiên bản. Cho biết vì sao **so sánh hash dạng chuỗi** không hợp lệ; nêu phương án GET branch hiện hành và upsert có lock/CAS. Nêu cách xử lý nếu có force-push hợp lệ về commit cũ: hỏi trạng thái thực tế thay vì luôn coi hash “cũ” là không hợp lệ.

**Đáp án mẫu:** Khi worker A đến bước ghi, truy vấn HEAD hiện tại của `main` là `cccc333` và phát hiện mục tiêu `bbbb222` không còn là desired state; thay vì ghi A, worker bỏ stale job và lên lịch refresh từ HEAD. Ở môi trường có nhiều worker, cần guard để worker đã đọc snapshot cũ không ghi đè kết quả mới sau khi B hoàn tất.

### Phần C — Chống deploy trùng khi merge

```text
Event 1: pullrequest:fulfilled, PR #36, main -> commit dddd444
Event 2: repo:push, main -> commit dddd444
```

**Nhiệm vụ:** Chọn **một** trong hai chiến lược:

1. Chỉ `repo:push` trên `main` khởi chạy deploy; `pullrequest:fulfilled` chỉ cập nhật dashboard.
2. Cả hai tạo `deploy:prod:api-service:dddd444`, DB chặn trùng và deploy worker bảo đảm thứ tự phiên bản.

Giải thích cách khóa tác vụ, trường cần kiểm tra trước deploy và phải làm gì khi nhận lại cùng payload sau khi deploy đã thành công.

**Đáp án mẫu:** Với chiến lược 2, cả hai event map vào cùng `job_key`. Unique constraint chỉ tạo một job. Retry tiếp theo đọc trạng thái `SUCCEEDED` và không gọi deploy lại; nếu job chưa hoàn tất thì chờ/tiếp tục xử lý theo lease thay vì tạo job mới. Trước deploy vẫn xác minh trạng thái nhánh đích và quyền triển khai.

### Phần D — Kiểm tra trên môi trường test

1. Dùng payload giả lập đã **được nhóm phê duyệt**, không ghi secret production vào ví dụ.
2. Xây dựng bộ giả lập webhook có thể gửi duplicate, đảo thứ tự delivery và trả 500 ở lần đầu.
3. Quan sát `inbox`, `integration_jobs`, queue và dashboard theo từng tình huống.
4. Đồng thời cho hai worker nhận cùng `business_key`, xác nhận chỉ một record thắng nhờ unique constraint.
5. Cho một worker chết sau khi downstream thực hiện nhưng trước khi ghi `SUCCEEDED`; xác minh cách phục hồi không chạy tác vụ phá hủy lần hai.
6. Thử một event có chữ ký HMAC sai, xác nhận không được chấp nhận hoặc tạo side effect.
7. Thử mất một event và chạy reconciliation để đạt trạng thái cuối đúng.

### Tiêu chí đạt bài

| Tiêu chí | Kết quả cần chứng minh |
| --- | --- |
| Delivery lặp | Không thêm job nghiệp vụ thứ hai cho cùng key. |
| Worker đồng thời | Unique constraint/transaction ngăn race tạo duplicate. |
| Event sai thứ tự | Snapshot cuối không bị sự kiện stale ghi đè. |
| Push + PR merge | Không deploy hai lần cùng một revision ngoài chủ đích. |
| Downstream timeout/crash | Retry an toàn hoặc ghi nhận trạng thái chưa chắc và đối soát trước khi gọi lại. |
| HMAC không hợp lệ | Không ghi inbox/job hoặc thực hiện side effect. |
| Mất delivery | Reconciliation bổ sung thông tin thiếu. |
| Audit | Truy vết được event, job, commit/PR và kết quả mà không lộ secret. |

## 14. Câu hỏi tự kiểm tra

1. Vì sao một event có thể đến nhiều lần dù Bitbucket chỉ phát sinh một hành động người dùng?
2. `X-Request-UUID`, `X-Attempt-Number` và business key khác nhau ở điểm nào?
3. Tại sao merge PR có thể tạo hai tín hiệu dẫn tới cùng một tác vụ deploy?
4. Vì sao chỉ dùng bộ nhớ RAM hoặc `SELECT` rồi `INSERT` không đủ chống trùng khi có nhiều receiver?
5. Tại sao trả HTTP 2xx trước khi lưu queue bền vững có thể làm mất event?
6. Nếu worker đã gửi email nhưng crash trước khi ghi DONE, sẽ xảy ra gì khi retry?
7. Hash commit Git có thể dùng như số version tăng dần không?
8. Khi cập nhật dashboard PR bị sai thứ tự, nên truy vấn nguồn chuẩn ở đâu?
9. Khi branch bị force-push, giả định ancestor nào có thể không còn đúng?
10. Retry của Bitbucket đối với lỗi 5xx khác worker retry nội bộ thế nào?
11. DLQ và reconciliation giải quyết những loại failure nào mà dedupe không xử lý được?
12. HMAC đúng có bảo đảm request luôn được phép deploy production không?

## 15. Checklist hoàn thành

- [ ] Tôi phân biệt được retry delivery, duplicate business action và out-of-order processing.
- [ ] Tôi hiểu `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID` và `X-Attempt-Number`.
- [ ] Tôi biết tạo khóa dedupe phù hợp với repository, commit, PR và loại tác vụ.
- [ ] Tôi biết cần unique constraint/transaction trong inbox thay cho `Set` trong RAM.
- [ ] Tôi hiểu phải lưu bền vững event trước khi trả HTTP 2xx.
- [ ] Tôi biết worker cần idempotency riêng cho tác dụng phụ downstream.
- [ ] Tôi có thể thiết kế coalesced refresh cho PR và guard trạng thái Git branch mới nhất.
- [ ] Tôi không dùng hash/attempt number làm timestamp hoặc version số.
- [ ] Tôi phân biệt được trigger deploy chính với event chỉ cập nhật dashboard.
- [ ] Tôi hiểu retry backoff, DLQ, log có ID và reconciliation qua API.
- [ ] Tôi xác minh HMAC, repository/branch allowlist và quyền trước mọi tác vụ nhạy cảm.
- [ ] Tôi có thể thử duplicate, out-of-order, concurrent worker, crash và missing delivery trong môi trường test.

**Kết luận:** Xử lý webhook tin cậy không có nghĩa “nhận một HTTP POST rồi chạy một lệnh”. Thiết kế vững cần **xác minh nguồn**, **ghi bền vững**, **dedupe theo ý nghĩa nghiệp vụ**, **chống dữ liệu cũ ghi đè**, và **đối soát khi event bị mất**. Nhờ đó, webhook mới có thể phối hợp an toàn với Bitbucket Pipelines, PR/code review, merge checks, webhook receiver, runner và hệ thống phát hành của nhóm.

## Tài liệu tham khảo chính thức

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud REST API: Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud REST API: Refs — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/)
- [Bitbucket Cloud REST API: Webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
