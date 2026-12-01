# Quản lý bước phụ thuộc và trạng thái công việc bền vững

Một nền tảng **Internal Developer Platform (IDP)** cho phép lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Trên portal, thao tác **Create service** có thể chỉ là một nút bấm; bên dưới, nền tảng phải tạo repository từ template, đăng ký service catalog, cấu hình pipeline, cấp namespace, áp chính sách bảo vệ và chờ ứng dụng sẵn sàng. Các bước phụ thuộc nhau, một số chạy song song, một số cần đợi hệ thống bên ngoài hoặc phê duyệt.

Nếu tiến trình điều phối bị khởi động lại sau khi đã tạo repository nhưng chưa kịp ghi kết quả, hệ thống cần trả lời được: **bước nào đã hoàn thành, bước nào được phép chạy tiếp, thao tác nào đã tác động ra bên ngoài, và làm sao tiếp tục mà không tạo tài nguyên trùng?** Đó là bài toán quản lý **phụ thuộc giữa các bước (step dependencies)** và **trạng thái công việc bền vững (durable job state)**.

Trong mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, nội dung này gắn với thiết kế IDP như một **sản phẩm nội bộ**: không chỉ làm cho tác vụ chạy được, mà còn phải cung cấp trạng thái đáng tin cậy cho người dùng, thực thi chính sách đúng thời điểm, phục hồi khi lỗi, và đo được trải nghiệm nhà phát triển. Bài viết dùng một yêu cầu tạo dịch vụ để đi từ mô hình phụ thuộc đến lưu trữ, thuật toán điều phối, retry, khôi phục và vận hành.

## 1. Từ một yêu cầu đến đồ thị các bước

Giả sử developer yêu cầu tạo dịch vụ `billing-api` trong môi trường `dev`. Một lộ trình chuẩn có thể gồm:

| Mã bước | Công việc | Phụ thuộc | Kết quả bền vững cần lưu |
| --- | --- | --- | --- |
| `A` | Kiểm tra yêu cầu, chủ sở hữu, template và chính sách | Không có | Ý định chuẩn hóa, phiên bản template/policy |
| `B` | Tạo hoặc tìm repository từ template | `A` | Repository ID/URL |
| `C` | Đăng ký service catalog | `B` | Catalog entity ID |
| `D` | Cấu hình CI pipeline | `B` | Pipeline/project ID |
| `E` | Cấp namespace `dev` và quota đúng chính sách | `A` | Namespace/resource reference |
| `F` | Triển khai image ban đầu | `C`, `D`, `E` | Deployment ID và desired image |
| `G` | Kiểm tra ứng dụng đạt `Ready` | `F` | Phiên bản đã quan sát, tình trạng readiness |
| `H` | Đánh dấu onboarding hoàn tất và công bố URL | `G` | URL, mốc hoàn tất, kết quả tổng hợp |

~~~mermaid
flowchart LR
    S["Yêu cầu tạo billing-api"] --> A["A. Policy và template"]
    A --> B["B. Repository"]
    A --> E["E. Namespace + quota"]
    B --> C["C. Service catalog"]
    B --> D["D. CI pipeline"]
    C --> F["F. Deploy"]
    D --> F
    E --> F
    F --> G["G. Kiểm tra Ready"]
    G --> H["H. Hoàn tất"]
~~~

Đây là **đồ thị có hướng không chu trình (DAG)**. `B` và `E` có thể chạy song song khi `A` thành công. `F` chỉ được chạy sau khi **tất cả** `C`, `D` và `E` hoàn thành thành công. Nếu `D` đang retry, `F` vẫn phải chờ dù `C` và `E` đã xong.

Điều kiện thông thường để một bước `s` trở nên **READY** là:

\[
\operatorname{ready}(s)
= \bigl(\operatorname{status}(s)=\text{BLOCKED}\bigr)
\land \bigwedge_{d \in \operatorname{deps}(s)}
\bigl(\operatorname{status}(d)=\text{SUCCEEDED}\bigr)
\]

Trong đó `deps(s)` là tập các bước tiền nhiệm bắt buộc của `s`. Với bước không có phụ thuộc, điều kiện “tất cả tiền nhiệm thành công” luôn đúng. Cần kiểm tra đồ thị **không có chu trình**, tất cả mã bước tham chiếu đều tồn tại và điều kiện thành công của mỗi bước có thể xác minh.

### Phụ thuộc kỹ thuật và phụ thuộc nghiệp vụ

Không nên nhầm “bước trước đã chạy xong” với “điều kiện kinh doanh đã được đáp ứng”:

- `D` cấu hình pipeline thành công có thể chỉ nghĩa là pipeline đã tồn tại, **chưa** nghĩa là build image đã hoàn thành. Nếu `F` cần image, DAG phải có bước build hoặc điều kiện kiểm tra artifact riêng.
- `E` đã gửi yêu cầu cấp namespace không có nghĩa namespace và quota đã sẵn sàng. Nếu cần trạng thái `Ready`, bước `E` phải chờ hoặc ghi điều kiện hội tụ rõ.
- Phê duyệt production là **một cổng chính sách**, không phải một checkbox tùy ý do client đưa vào. Việc vượt qua cổng phải gắn với danh tính người phê duyệt, phạm vi, thời hạn và phiên bản yêu cầu.

Đồ thị nên mô tả **điều kiện để được phép làm tiếp**, không chỉ mô tả thứ tự các HTTP call.

## 2. Phân biệt trạng thái của job, từng bước và tài nguyên

Một job có thể đã được tiếp nhận, nhưng chưa bước nào bắt đầu. Một bước có thể báo thành công trong khi tài nguyên do nó tạo ra vẫn đang hội tụ. Vì vậy nên giữ ba lớp trạng thái:

1. **Job/operation:** tiến trình nghiệp vụ tổng thể mà người dùng theo dõi.
2. **Step/attempt:** từng đơn vị thực thi, mối quan hệ phụ thuộc, lịch retry và lỗi.
3. **Resource/desired state:** trạng thái thật của hệ thống được tạo, triển khai hoặc quản lý lâu dài.

Ví dụ `CreateService` có job `RUNNING`, bước `F` `SUCCEEDED` vì Kubernetes đã chấp nhận khai báo Deployment, nhưng bước `G` vẫn `WAITING_EXTERNAL` vì Pod chưa `Ready`. Portal phải hiển thị **“Đang chờ ứng dụng sẵn sàng”** thay vì tuyên bố đã hoàn tất onboarding.

### State machine cho từng bước

~~~mermaid
stateDiagram-v2
    [*] --> BLOCKED: Đã tạo bước
    BLOCKED --> READY: Mọi tiền nhiệm thành công
    READY --> RUNNING: Worker claim + lease
    RUNNING --> SUCCEEDED: Kết quả được xác minh và ghi bền vững
    RUNNING --> RETRY_WAIT: Lỗi tạm thời, còn ngân sách retry
    RETRY_WAIT --> READY: Đến nextRunAt
    RUNNING --> WAITING_EXTERNAL: Đã đăng ký điều kiện chờ
    WAITING_EXTERNAL --> READY: Tín hiệu hợp lệ yêu cầu chạy tiếp
    WAITING_EXTERNAL --> SUCCEEDED: Điều kiện ngoài đã hoàn thành, xác minh hợp lệ
    RUNNING --> FAILED: Lỗi vĩnh viễn hoặc hết retry
    RETRY_WAIT --> FAILED: Hết deadline chung
    BLOCKED --> SKIPPED: Nhánh không được chọn
    READY --> CANCELED: Chưa thực thi và được hủy
    WAITING_EXTERNAL --> CANCELED: Hủy điều kiện chờ
    SUCCEEDED --> [*]
    FAILED --> [*]
    SKIPPED --> [*]
    CANCELED --> [*]
~~~

Đây là **mẫu trạng thái**, không phải quy định cứng cho mọi workflow. Các trạng thái nên có ý nghĩa nhất quán:

| Trạng thái bước | Ý nghĩa | Có worker đang làm việc? |
| --- | --- | --- |
| `BLOCKED` | Chưa đủ điều kiện phụ thuộc | Không |
| `READY` | Đủ điều kiện và sẵn sàng được claim | Không |
| `RUNNING` | Đã có attempt và lease hợp lệ | Có hoặc worker đang bị mất kết nối |
| `RETRY_WAIT` | Lỗi tạm thời, chờ `nextRunAt` | Không |
| `WAITING_EXTERNAL` | Đợi approval, callback hoặc resource condition | Không cần giữ worker |
| `SUCCEEDED` | Điều kiện thành công của bước đã được xác minh và lưu | Không |
| `FAILED` | Bước kết thúc với lỗi cần can thiệp hoặc không retry tiếp | Không |
| `SKIPPED` | Nhánh có điều kiện không cần chạy | Không |
| `CANCELED` | Bước được dừng theo quy trình hủy | Không |

Ở cấp job, có thể dùng `ACCEPTED`, `RUNNING`, `WAITING_APPROVAL`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED` và `CANCELED`. Trạng thái job **không nên được tính đơn giản** từ “đã có một bước thành công”: cần xét toàn bộ các bước bắt buộc, nhánh được chọn, lỗi và tình trạng hủy.

**Quy tắc nhất quán:** chỉ khi mọi bước thuộc đường đi bắt buộc đã hoàn thành đúng điều kiện, đồng thời các phép kiểm tra cuối cùng còn hợp lệ, mới chuyển job sang `SUCCEEDED`. Một số bước `SKIPPED` là hợp lệ nếu workflow chọn nhánh khác; bước bị bỏ qua không thể tự động thỏa một phụ thuộc cần `SUCCEEDED` nếu đồ thị không định nghĩa như vậy.

## 3. Thiết kế dữ liệu bền vững: lưu ý định, phụ thuộc, attempt và kết quả

Một thiết kế đơn giản cho phép dùng cơ sở dữ liệu quan hệ làm **nguồn chân lý**. Queue, scheduler và worker có thể dừng rồi khởi động lại mà không mất trạng thái đã commit. Ví dụ schema PostgreSQL rút gọn:

~~~sql
CREATE TABLE platform_jobs (
    id                UUID PRIMARY KEY,
    tenant_id         TEXT NOT NULL,
    requester_subject TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    request_hash      TEXT NOT NULL,
    workflow_version  INTEGER NOT NULL,
    status            TEXT NOT NULL,
    request_snapshot  JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, requester_subject, idempotency_key)
);

CREATE TABLE platform_steps (
    id              UUID PRIMARY KEY,
    job_id          UUID NOT NULL REFERENCES platform_jobs(id),
    step_key        TEXT NOT NULL,
    step_type       TEXT NOT NULL,
    status          TEXT NOT NULL,
    input_snapshot  JSONB NOT NULL,
    output_snapshot JSONB,
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_run_at     TIMESTAMPTZ,
    lease_owner     TEXT,
    lease_expires_at TIMESTAMPTZ,
    fence           BIGINT NOT NULL DEFAULT 0,
    error_code      TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (job_id, step_key)
);

CREATE TABLE step_dependencies (
    step_id       UUID NOT NULL REFERENCES platform_steps(id),
    predecessor_id UUID NOT NULL REFERENCES platform_steps(id),
    PRIMARY KEY (step_id, predecessor_id),
    CHECK (step_id <> predecessor_id)
);

CREATE TABLE outbox_events (
    id           UUID PRIMARY KEY,
    job_id       UUID NOT NULL REFERENCES platform_jobs(id),
    event_type   TEXT NOT NULL,
    payload      JSONB NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

Đây là **schema minh họa**, chưa phải migration sẵn sàng production. Cần bổ sung check constraint/enum trạng thái, index cho các bước `READY` và `next_run_at`, retention/partitioning, lịch sử attempt, khóa và kiểm tra cùng `job_id` trong bảng phụ thuộc, cũng như quyền truy cập dữ liệu. Việc phát hiện chu trình DAG nên được thực hiện lúc biên dịch/khởi tạo workflow, không dựa vào ràng buộc `CHECK` đơn giản.

### Tại sao cần từng nhóm trường?

- `workflow_version` và `request_snapshot` ghi lại bản kế hoạch được duyệt lúc tạo job. Thay đổi template hoặc mã workflow sau này không được âm thầm viết lại các bước của job đang chạy.
- `step_key` là mã nghiệp vụ ổn định (`repo`, `pipeline`, `deploy`) trong phạm vi job. Đừng dùng thứ tự phần tử trong danh sách làm định danh bền vững.
- `input_snapshot` giữ dữ liệu đầu vào đã chuẩn hóa, đủ tái lập bước. Chỉ lưu tham chiếu đến secret, không đưa token hoặc mật khẩu vào bảng.
- `output_snapshot` chứa kết quả cần cho bước sau, ví dụ `repository_id`, `namespace`, `deployment_ref`. Cần phân quyền và giới hạn dữ liệu nhạy cảm.
- `lease_owner`, `lease_expires_at` và `fence` phục vụ worker claim và chống ghi kết quả bởi worker sở hữu lease cũ.
- `attempts`, `next_run_at`, `error_code` hỗ trợ retry, hiển thị lỗi và cảnh báo.
- `outbox_events` giúp phát tín hiệu cập nhật queue mà không phụ thuộc vào việc API/worker còn sống sau commit.

Có thể chọn event sourcing thay cho bảng trạng thái hiện tại, nhưng khi đó cần xây dựng cách tái tạo trạng thái, xử lý sự kiện lặp, event schema versioning và snapshot. **Dữ liệu bền vững là đảm bảo về ghi nhận tiến trình**, không phải đảm bảo mọi tác động bên ngoài đều exactly-once.

### Ghi nhận toàn bộ đồ thị từ đầu hay tạo động?

- **DAG tĩnh:** lưu toàn bộ bước và phụ thuộc trong transaction khởi tạo job. Dễ xác minh, thống kê tiến độ và so sánh phiên bản.
- **DAG động:** các bước có thể được bổ sung sau khi một bước trả về kết quả, ví dụ tạo các bước scan cho từng image tìm được. Phải ghi việc mở rộng DAG **một cách nguyên tử**, có khóa chống tạo lặp, xác minh không tạo chu trình và ghi phiên bản quyết định.
- **Nhánh có điều kiện:** quyết định chọn nhánh được lưu như dữ liệu lịch sử, không đánh giá lại tùy ý ở mỗi lần restart nếu điều đó làm đổi đường đi đã được phê duyệt.

Một nguyên tắc hữu ích: mỗi quyết định làm thay đổi cấu trúc công việc phải được **commit trước khi** scheduler có thể phát bước mới.

## 4. Thực hiện chuyển trạng thái nguyên tử

Giả sử worker vừa hoàn thành `D` (cấu hình CI). Khi nó ghi `D=SUCCEEDED`, scheduler cần kiểm tra xem `F` có đủ ba tiền nhiệm `C`, `D`, `E` hay chưa. Nếu ghi trạng thái bước và phát thông điệp trong hai thao tác không liên kết, việc crash giữa chừng có thể làm mất thông báo hoặc chạy sai thứ tự.

Thiết kế dùng **giao dịch database** cho chuyển trạng thái và **transactional outbox** để phát tín hiệu:

~~~mermaid
sequenceDiagram
    participant W as Worker step D
    participant DB as Job/step store
    participant Relay as Outbox relay
    participant Q as Queue
    participant S as Scheduler/worker step F

    W->>DB: Begin transaction, kiểm tra lease và fence
    W->>DB: D = SUCCEEDED, lưu pipelineId
    W->>DB: Kiểm tra tất cả deps(F) thành công
    W->>DB: Nếu đủ: F BLOCKED -> READY, tạo outbox
    W->>DB: Commit
    DB-->>Relay: Sự kiện chưa publish
    Relay->>Q: Publish StepReady(F)
    Q->>S: Giao jobId, stepKey
    S->>DB: Claim F bằng điều kiện READY + version
    DB-->>S: Lease/fencing token nếu claim thành công
~~~

Trong database, việc “kiểm tra mọi phụ thuộc và đổi `BLOCKED → READY`” cần được thực hiện với **đồng bộ tranh chấp hợp lệ**. Hai worker có thể hoàn tất `C` và `E` cùng lúc. Có thể khóa hàng của job hoặc step đích, dùng transaction isolation thích hợp, hoặc chạy scheduler tuần tự theo job. Không nên dựa vào kiểm tra-ghi tách rời bên ngoài transaction.

Mã giả cho transaction hoàn tất bước:

~~~python
async def finish_step(job_id, step_key, lease_fence, output):
    async with db.transaction() as tx:
        changed = await tx.mark_succeeded_if_running_and_fenced(
            job_id=job_id,
            step_key=step_key,
            fence=lease_fence,
            output=output,
        )
        if not changed:
            return "STALE_OR_DUPLICATE_RESULT"

        newly_ready = await tx.unlock_successors_if_all_deps_succeeded(
            job_id=job_id,
            completed_step=step_key,
        )
        for step in newly_ready:
            await tx.add_outbox_event(
                kind="StepReady",
                job_id=job_id,
                step_key=step.key,
            )

        if await tx.all_required_steps_succeeded(job_id):
            await tx.mark_job_succeeded(job_id)
            await tx.add_outbox_event(kind="JobSucceeded", job_id=job_id)

    return "COMMITTED"
~~~

Các hàm là **adapter minh họa**; việc đánh dấu job thành công cũng cần kiểm tra điều kiện cuối và trạng thái hủy trong cùng transaction. `StepReady` có thể được publish nhiều lần khi relay retry, nên consumer phải claim bằng trạng thái/lease từ database. **Message cho phép thử xử lý, còn database quyết định có quyền xử lý hay không.**

### Quy tắc commit và acknowledgment

1. Đảm bảo side effect thực tế đã đạt điều kiện thành công của bước.
2. Commit `step=SUCCEEDED`, output và chuyển trạng thái các successor đủ điều kiện trong một transaction.
3. Publish từ outbox; message có thể bị phát lặp.
4. Chỉ ack message sau khi đã ghi trạng thái bền vững hoặc đã ghi quyết định retry/dừng một cách bền vững.

Nếu dùng một workflow engine có sẵn, engine có thể cung cấp persistence, timer và chuyển bước tương đương. Nhưng các hoạt động bên ngoài engine vẫn cần hợp đồng idempotency và xử lý lỗi như trên.

## 5. Scheduler và worker: claim công việc mà không chạy trùng mất kiểm soát

Scheduler lấy các bước `READY` đủ thời điểm chạy, áp quota và giới hạn concurrency, rồi phát tín hiệu. Một số hệ thống đẩy trực tiếp sự kiện qua queue; một số quét bảng `READY` để phục hồi khi mất event. Cách nào cũng cần một nguồn chân lý thống nhất.

### Claim có điều kiện và lease

Một cách triển khai là dùng lệnh `UPDATE ... WHERE status='READY' ... RETURNING` hoặc lấy hàng bằng `SELECT ... FOR UPDATE SKIP LOCKED` trong transaction rồi cập nhật lease. Khả năng transaction/locking phải phù hợp với database cụ thể.

~~~sql
-- Ví dụ PostgreSQL cho một step có id đã biết.
UPDATE platform_steps
SET status = 'RUNNING',
    lease_owner = :worker_id,
    lease_expires_at = now() + interval '2 minutes',
    fence = fence + 1,
    attempts = attempts + 1,
    updated_at = now()
WHERE id = :step_id
  AND status = 'READY'
  AND (next_run_at IS NULL OR next_run_at <= now())
RETURNING job_id, step_key, input_snapshot, fence;
~~~

Nếu không có dòng nào được trả về, message có thể đã trùng, step chưa `READY` hoặc đã có worker khác claim. Lease cần có khả năng gia hạn cho công việc dài; recovery process chỉ cho phép claim lại sau khi lease hết hạn và đã kiểm tra điều kiện phù hợp. Tăng `fence` ở mỗi lần chuyển quyền sở hữu.

### Fencing token giúp được gì, chưa giúp được gì?

Giả sử worker `W1` mất kết nối, lease hết hạn. Worker `W2` claim lại với `fence=12`. Sau đó `W1` tỉnh lại và cố ghi kết quả với `fence=11`. Lệnh cập nhật có điều kiện `WHERE fence=11` sẽ thất bại, tránh `W1` ghi đè **trạng thái trong job store**.

Tuy nhiên fencing trong database **không tự ngăn** `W1` tiếp tục gọi API Kubernetes hay tạo repository. Với hệ thống đích cần có biện pháp tương ứng: khóa tài nguyên/phiên bản, idempotency key được hỗ trợ, resource version, owner marker, hoặc cơ chế serialize theo `(tenant, service, environment)`. Với thao tác không hỗ trợ fencing, cần chấp nhận nguy cơ lặp và thiết kế bước **kiểm tra kết quả thực tế** trước khi thực thi tiếp.

### Worker không phải nơi giữ trạng thái duy nhất

Mã giả thực thi một bước:

~~~python
async def run_step(message):
    ref = parse_message(message)  # Chỉ jobId/stepKey/schemaVersion.
    claim = await job_store.claim_if_ready(ref.job_id, ref.step_key)
    if claim is None:
        return  # Đã được claim, đã hoàn thành hoặc message cũ.

    try:
        await policy.authorize_execution(
            requester=claim.job.requester,
            tenant=claim.job.tenant,
            step_type=claim.step.type,
            target=claim.step.input.target,
        )
        result = await activity_runner.ensure_effect(
            step_type=claim.step.type,
            input=claim.step.input,
            operation_key=f"{claim.job.id}:{claim.step.key}",
            deadline=claim.step.deadline,
        )
        await job_store.finish_step_if_fenced(
            claim.job.id, claim.step.key, claim.fence, result
        )
    except RetryableError as err:
        await job_store.schedule_retry_if_fenced(
            claim.job.id, claim.step.key, claim.fence, err.safe_code
        )
    except (PolicyDenied, InvalidInput) as err:
        await job_store.fail_step_if_fenced(
            claim.job.id, claim.step.key, claim.fence, err.safe_code
        )
~~~

Các hàm ở trên là **mã giả**, không phải SDK cụ thể. Worker phải dùng danh tính workload với quyền tối thiểu cho loại activity; không giữ thông tin xác thực hạ tầng của người dùng hoặc chạy command tự do lấy trực tiếp từ payload.

## 6. Side effect và bài toán “đã làm nhưng chưa kịp ghi”

Tình huống quan trọng nhất trong thực tế:

1. Worker gọi API tạo repository.
2. Git provider **đã tạo** repository thành công.
3. Worker bị kill trước khi ghi `B=SUCCEEDED` và `repository_id`.
4. Sau khi lease hết hạn, worker khác thực hiện lại `B`.

Nếu activity chỉ gọi “Create repository” một lần nữa, IDP có thể tạo hai repository hoặc nhận lỗi trùng tên. Mục tiêu đúng là **thực thi hiệu quả có thể lặp lại an toàn**, không hứa exactly-once cho những hệ thống không có giao dịch chung.

### Mẫu ensure thay cho create mù

~~~python
async def ensure_repository(service_id, template_version, operation_key):
    existing = await git_provider.find_repository_by_service_id(service_id)
    if existing:
        validate_owner_and_template_policy(existing, service_id)
        return {"repository_id": existing.id, "url": existing.url}

    try:
        created = await git_provider.create_from_template(
            service_id=service_id,
            template_version=template_version,
            request_key=operation_key,  # Chỉ dùng nếu provider hỗ trợ.
        )
        return {"repository_id": created.id, "url": created.url}
    except AlreadyExists:
        existing = await git_provider.find_repository_by_service_id(service_id)
        if not existing:
            raise RetryableError("REPOSITORY_VISIBILITY_DELAY")
        validate_owner_and_template_policy(existing, service_id)
        return {"repository_id": existing.id, "url": existing.url}
~~~

Nếu provider không hỗ trợ idempotency key và tìm-kiểm tra-tạo không nguyên tử, vẫn tồn tại race condition; cần **đặt tên/định danh tài nguyên duy nhất và ràng buộc phía provider**, hoặc serialize theo `service_id`. Khi bước có kết quả không chắc chắn sau timeout, worker phải **quan sát lại tài nguyên** trước khi retry.

| Side effect | Cách giảm trùng lặp | Điều kiện xác nhận thành công |
| --- | --- | --- |
| Tạo repository | Service ID cố định, lookup có kiểm tra owner, xử lý `AlreadyExists` | Repository thuộc đúng service/template policy |
| Đăng ký catalog | Upsert theo service ID hoặc resource version | Entity tồn tại và phản ánh owner/metadata đã duyệt |
| Tạo namespace | Desired resource name ổn định, create-or-patch | Namespace và quota khớp cấu hình đích |
| Deploy image | Digest bất biến, compare-and-set/resource version | Deployment đã nhận image mong muốn |
| Gửi email | Delivery idempotency key nếu được hỗ trợ, bảng sent marker | Kết quả gửi được ghi nhận; chấp nhận rằng một số provider có giới hạn chống trùng |
| Cấp database | Request ID ổn định từ nhà cung cấp, tra cứu tài nguyên hiện có | DB đúng owner, tier, region, trạng thái sẵn sàng |

Đừng lưu toàn bộ response chứa token hoặc credential vào `output_snapshot`. Lưu reference không nhạy cảm và dùng secret manager/workload identity để truy cập lại khi cần.

## 7. Xử lý phê duyệt, callback và điều kiện chờ lâu

Không nên giữ worker chạy suốt 48 giờ chỉ để đợi trưởng nhóm phê duyệt. Khi gặp bước chờ, workflow cần ghi **`WAITING_EXTERNAL` cùng điều kiện đánh thức, correlation ID và deadline**, rồi trả worker về pool.

Ví dụ một bước cấp database production:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    actor Approver as Người phê duyệt
    participant API as IDP API
    participant Store as Durable job store
    participant Scheduler as Scheduler
    participant Worker as Worker quyền hạn chế

    Dev->>API: POST /database-requests
    API->>Store: Lưu job, DAG, approval step
    API-->>Dev: 202 Accepted + operationId
    Worker->>Store: Approval step = WAITING_EXTERNAL
    Approver->>API: Phê duyệt yêu cầu
    API->>API: Xác thực danh tính, policy, request/version
    API->>Store: Transaction: ghi approval + đánh thức bước
    Store-->>Scheduler: Outbox ApprovalRecorded
    Scheduler->>Worker: Chạy bước cấp DB khi đủ phụ thuộc
    Worker->>API: Kiểm tra lại quyền/approval trước thao tác
    Worker->>Store: Lưu kết quả bền vững
    API-->>Dev: GET /operations/{id} để theo dõi
~~~

Các yêu cầu thiết kế quan trọng:

- **Tín hiệu đến sớm:** nếu callback đến trước khi bước được đánh dấu `WAITING_EXTERNAL`, cần lưu event có khóa tương quan, sau đó áp dụng khi điều kiện chờ xuất hiện. Đừng bỏ tín hiệu chỉ vì chưa có worker chờ.
- **Tín hiệu trùng hoặc đến muộn:** ghi `event_id` và ràng buộc unique, kiểm tra workflow/job version, trạng thái hiện hành; một phê duyệt đã dùng không được đánh thức hai lần.
- **Xác thực và phân quyền:** biết `operationId` chưa đủ quyền phê duyệt; phải xác minh quyền người ký và phạm vi team/service/environment.
- **Timeout có thể phục hồi:** lưu `deadline_at` trong database/engine để scheduler xử lý sau restart; không dựa hoàn toàn vào timer trong RAM.
- **Đổi policy trong lúc chờ:** kiểm tra lại hiệu lực approval, quyền người yêu cầu và policy ngay trước hoạt động đặc quyền.
- **Không treo tài nguyên:** bước đợi external có deadline và tình huống escalation hoặc kết thúc với lý do rõ ràng.

Nếu dùng workflow engine có persistent signal/timer, các nguyên tắc về authentication, idempotency, timeout và versioning vẫn áp dụng dù engine tự lo phần lưu trạng thái chờ.

## 8. Retry, timeout và lỗi dây chuyền theo phụ thuộc

Mỗi bước nên khai báo một **retry policy** cụ thể theo loại thao tác, không dùng một số lần thử chung cho toàn DAG.

Ví dụ:

~~~yaml
steps:
  - key: repo
    type: ensure_repository
    dependsOn: [validate]
    timeout: 90s
    retry:
      maxAttempts: 4
      initialBackoff: 2s
      maxBackoff: 30s
      jitter: true

  - key: await_deployment_ready
    type: await_condition
    dependsOn: [deploy]
    timeout: 15m
    retry:
      maxAttempts: 1
    waiting:
      condition: DeploymentReady
      deadline: 15m
~~~

Đây là **cú pháp workflow minh họa**, không khẳng định một công cụ cụ thể hỗ trợ trực tiếp file YAML này. `timeout` của một attempt và `deadline` của toàn bước có thể là hai khái niệm khác nhau. Khi dùng cơ chế callback/waiting, timeout nên được hiện thực bằng mốc thời gian bền vững, không giữ một process ngủ dài.

| Trường hợp | Cách xử lý | Tác động lên các bước phụ thuộc |
| --- | --- | --- |
| Lỗi mạng đến Git provider | Retry với backoff và jitter | Bước kế tiếp tiếp tục `BLOCKED` |
| `429 Too Many Requests` | Tôn trọng `Retry-After` nếu có, hạn mức chung | Tránh chạy nhiều bước làm khuếch đại tải |
| Dữ liệu template không hợp lệ | `FAILED` với mã lỗi ổn định | Không mở khóa bước phụ thuộc |
| Người dùng mất quyền tạo tài nguyên | Từ chối khi thực thi, audit và mã lý do | Không mở khóa bước có đặc quyền |
| API deploy timeout nhưng đã nhận lệnh | Quan sát trạng thái đích trước khi retry | Chỉ chuyển thành công khi có bằng chứng |
| Chờ approval quá hạn | `FAILED`/`EXPIRED` theo hợp đồng, thông báo | Các bước sau không được thực thi |
| Worker chết sau side effect | Lease hết hạn, claim lại, chạy `ensure_*` | Khi xác minh xong mới mở khóa successor |
| Một nhánh song song thất bại vĩnh viễn | Xác định fail-fast hay chờ các nhánh đang chạy hoàn tất an toàn | Các bước join vẫn bị chặn, job cập nhật lý do |

### Failure propagation phải được định nghĩa

Khi `D` thất bại vĩnh viễn, `F` không thể chạy. Có ba quyết định nghiệp vụ khác nhau:

- **Fail-fast:** đánh dấu job thất bại, dừng khởi chạy bước mới và yêu cầu các bước đang chạy dừng ở checkpoint an toàn.
- **Collect failures:** để các nhánh độc lập còn lại hoàn thành rồi tổng hợp lỗi, phù hợp tác vụ thu thập kết quả.
- **Partial success:** nếu sản phẩm cho phép tạo repository thành công dù pipeline thất bại, hiển thị trạng thái `PARTIAL` và cung cấp thao tác tiếp tục/sửa cụ thể; không gọi đó là hoàn tất onboarding.

Đừng tự động chuyển mọi bước `BLOCKED` thành `FAILED` theo kiểu “các bước này đã thực thi và lỗi”: nên dùng mã **`BLOCKED_BY_DEPENDENCY`** hoặc trạng thái `SKIPPED` có lý do để phản ánh đúng rằng chúng chưa chạy.

### Retry không phải compensation

Ví dụ tạo namespace đã thành công nhưng bước deploy thất bại. Retry deploy là thử thực hiện lại **cùng ý định**; compensation là xử lý side effect đã tạo nếu toàn bộ nghiệp vụ không thể tiếp tục, chẳng hạn dọn namespace mới tạo. Compensation có thể là một DAG khác, phải có quyền, idempotency và audit riêng:

~~~mermaid
flowchart TD
    X["B. Repository thành công"] --> Y["E. Namespace thành công"]
    Y --> Z["F. Deploy thất bại vĩnh viễn"]
    Z --> P{"Chính sách cleanup?"}
    P -->|Giữ để sửa lỗi| R["PARTIAL: giữ resource, cấp hướng dẫn sửa"]
    P -->|Cho phép dọn| C["Compensation: dọn resource được phép"]
    C --> V["Kiểm tra cleanup + ghi audit"]
~~~

**Cảnh báo về dữ liệu:** không xóa database hoặc repository đang chứa dữ liệu người dùng chỉ để “rollback sạch” nếu không có chính sách và sự đồng ý phù hợp. Một số tác động không thể hoàn tác; trạng thái phải phản ánh chính xác phần đã hoàn thành.

## 9. Hủy công việc và thay đổi yêu cầu đang chạy

Lệnh `Cancel` không nhất thiết dừng ngay một cuộc gọi API đã gửi. IDP cần thiết kế **hủy có kiểm soát**:

1. API xác thực người có quyền hủy, ghi `CANCEL_REQUESTED` cùng người yêu cầu và thời điểm.
2. Scheduler không mở khóa các bước mới; những bước `BLOCKED`, `READY` hoặc `WAITING_EXTERNAL` có thể chuyển `CANCELED` theo chính sách.
3. Worker đang chạy kiểm tra cancellation ở các checkpoint; nếu thao tác bên ngoài không thể ngắt an toàn thì đợi phản hồi hoặc đối soát kết quả.
4. Tính toán phần đã tạo: giữ, dọn theo compensation hoặc bàn giao cho người dùng. Lưu trạng thái cuối đúng với side effect thực tế.
5. Portal hiển thị có thể còn tài nguyên nào cần quản lý; không gắn nhãn `CANCELED` như một cam kết đã rollback toàn bộ.

Nếu developer đổi image, template hoặc môi trường giữa chừng, **không nên sửa lén `request_snapshot` của job hiện tại**. Những thay đổi đáng kể có thể được triển khai thành operation mới, một version mới của desired state hoặc một nhánh workflow có chuyển đổi được ghi rõ; tránh khiến kết quả không thể tái hiện.

Hai yêu cầu đồng thời trên cùng `(tenant, service, environment)` cũng cần concurrency policy: xếp hàng nối tiếp, “last request wins” với version rõ, hoặc báo `409 Conflict`. Nếu bỏ qua, một job cũ hoàn thành muộn có thể ghi đè bản deploy mới.

## 10. Khôi phục tiến trình và nâng cấp khi workflow đang chạy

“Durable” phải được kiểm chứng bằng một câu hỏi rất thực tế: **nếu tất cả API pod, scheduler pod và worker pod cùng restart ngay bây giờ, hệ thống có thể xác định bước tiếp theo chỉ từ dữ liệu đã lưu không?**

Một thành phần recovery nên xử lý:

- Bước `RUNNING` có lease đã hết hạn: đối chiếu tình trạng external side effect, cho retry/claim lại theo chính sách.
- Bước `RETRY_WAIT` có `next_run_at` đã tới: chuyển lại `READY` và phát outbox.
- Bước `READY` nhưng event queue bị mất: phát lại tín hiệu hoặc scheduler quét và claim trực tiếp.
- Bước `WAITING_EXTERNAL` quá deadline: kết thúc chờ, ghi lỗi hoặc escalation.
- Job còn `RUNNING` nhưng không bước nào đang chạy và không có điều kiện chờ hợp lệ: đánh dấu bất thường và cảnh báo để tránh job “mồ côi”.
- Outbox chưa publish: relay gửi lại; consumer chấp nhận message trùng.

### Quy trình thử lỗi

~~~mermaid
flowchart LR
    A["Khôi phục từ job store"] --> B["Đọc job/version và đồ thị"]
    B --> C{"Bước nào có tiến độ cần sửa?"}
    C --> D["Lease quá hạn → kiểm tra side effect"]
    C --> E["Retry đến hạn → READY"]
    C --> F["Wait deadline → timeout/escalate"]
    C --> G["READY chưa có tín hiệu → publish lại"]
    D --> H["Chuyển trạng thái có điều kiện + outbox"]
    E --> H
    F --> H
    G --> H
~~~

Khôi phục không nên tạo ra **cơ chế thực thi thứ hai bỏ qua chính sách**, ví dụ một cron script tự xử lý mọi bước theo quyền admin. Recovery phải dùng cùng state machine, ràng buộc quyền, idempotency và điều kiện chuyển trạng thái với luồng bình thường.

### Versioning của workflow, template và dữ liệu

Một workflow có thể tồn tại nhiều giờ trong khi phiên bản phần mềm mới đã triển khai. Muốn tiếp tục an toàn, cần phân biệt:

| Phiên bản | Lưu để làm gì? | Rủi ro khi bỏ qua |
| --- | --- | --- |
| `workflow_version` | Xác định cấu trúc bước, tên activity, semantics chuyển trạng thái | Job đang chạy có bước không còn tồn tại trong code mới |
| `template_version` hoặc commit SHA | Xác định nội dung template đã dùng | Retry tạo ra repository khác với lần thử trước |
| `policy_decision` và thời điểm | Giữ audit quyết định lúc tiếp nhận/phê duyệt | Không giải thích được vì sao job được nhận |
| Policy hiện hành tại thời điểm thực thi | Chặn quyền đã bị thu hồi hoặc môi trường bị khóa | Job chờ lâu vẫn thực hiện thao tác không còn hợp lệ |
| `schemaVersion` của event và output | Cho phép đọc lại message/snapshot cũ | Consumer mới không parse được dữ liệu cũ |

Có hai vấn đề tưởng như mâu thuẫn nhưng phải xử lý đồng thời: giữ **dữ liệu mô tả ý định ban đầu** để job tái hiện được; và **đánh giá lại những điều kiện an toàn bắt buộc** trước khi dùng quyền đặc biệt. Cần chính sách rõ cho thay đổi policy giữa chừng: dừng, yêu cầu phê duyệt lại hoặc tiếp tục với một grant có hiệu lực được xác minh.

Với workflow engine hỗ trợ event history/replay, thay đổi mã điều phối có thể cần workflow versioning, patch markers hoặc giữ worker tương thích. Với bộ điều phối tự xây trên DB, cần migration có thể đọc cả các `step_type` và output schema từ phiên bản trước; không xóa handler khi vẫn có job đang dùng nó.

## 11. Quyền hạn chế, tenant isolation và kiểm toán

Trạng thái bền vững dễ tạo ra một lỗ hổng khác: **job được chấp nhận dưới danh tính người gọi rồi thực thi sau bởi worker có quyền hạ tầng**. Bởi vậy cần ba lớp kiểm soát:

- **Lúc nhận yêu cầu:** API xác thực người gọi, kiểm tra team/service, schema, quota và điều kiện dùng template. Trường `tenant_id` và `requester_subject` phải xuất phát từ danh tính được kiểm chứng, không tin payload tự khai.
- **Lúc mở khóa và thực thi bước:** scheduler chỉ phát bước đúng DAG; worker kiểm tra lại policy, approval, resource mapping từ catalog và giới hạn đích. Worker tạo repo không nhất thiết cần quyền Kubernetes, worker deploy `dev` không cần `cluster-admin`.
- **Lúc đọc và thay đổi trạng thái:** API kiểm tra quyền xem theo operation/tenant; callback/approval và cancel đều yêu cầu phân quyền tương ứng. Worker chỉ được cập nhật bước mà nó đang sở hữu lease/fence và không tự tạo trạng thái thành công cho job bất kỳ.

Không đưa access token, kubeconfig, thông tin đăng nhập database hay webhook secret vào event, step input/output hoặc log. Dùng secret manager và workload identity; hạn chế retention và quyền đọc workflow history, bởi metadata như URL repository, tên tài nguyên, người phê duyệt cũng có thể nhạy cảm.

Audit tối thiểu nên ghi **ai yêu cầu**, **service/environment nào**, **phiên bản ý định**, **bước và attempt**, **lần kiểm tra policy**, **ai phê duyệt**, **worker identity**, **kết quả/side effect reference** và **mốc thời gian**. Trường `correlation_id`/`operation_id` phải theo suốt API, outbox, queue, worker và hệ thống đích.

## 12. Thiết kế giao diện trạng thái và đo trải nghiệm developer

Người dùng không cần biết nội bộ dùng queue hay workflow engine. Họ cần trả lời được: **Đã nhận việc chưa? Đang ở bước nào? Vì sao bị chặn? Tôi phải làm gì? Kết quả có dùng được chưa?**

Một phản hồi từ API minh họa:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-2026-12-01
Content-Type: application/json

{
  "serviceName": "billing-api",
  "template": "http-service",
  "environment": "dev"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_a82d
Content-Type: application/json

{"operationId":"op_a82d","status":"ACCEPTED"}
~~~

`202 Accepted` phải tương ứng với một **cam kết tiếp nhận bền vững**, ví dụ job/outbox đã được commit. Nó **không** đồng nghĩa dịch vụ đã được tạo xong.

API trạng thái:

~~~json
{
  "operationId": "op_a82d",
  "type": "CREATE_SERVICE",
  "serviceName": "billing-api",
  "status": "RUNNING",
  "currentPhase": "Setting up CI",
  "completedRequiredSteps": 4,
  "totalRequiredSteps": 8,
  "steps": [
    {"key": "validate", "status": "SUCCEEDED"},
    {"key": "repository", "status": "SUCCEEDED"},
    {"key": "catalog", "status": "SUCCEEDED"},
    {"key": "namespace", "status": "SUCCEEDED"},
    {"key": "pipeline", "status": "RETRY_WAIT", "reasonCode": "PROVIDER_RATE_LIMIT"},
    {"key": "deploy", "status": "BLOCKED", "blockedBy": ["pipeline"]},
    {"key": "verify_ready", "status": "BLOCKED", "blockedBy": ["deploy"]},
    {"key": "complete", "status": "BLOCKED", "blockedBy": ["verify_ready"]}
  ],
  "nextAction": "Automatic retry scheduled",
  "links": {"self": "/v1/operations/op_a82d"}
}
~~~

Đây là hợp đồng **minh họa**, không phải tiêu chuẩn cố định. Số bước hoàn thành có thể giúp định hướng nhưng **không nhất thiết** là tỷ lệ thời gian hoàn tất; bước deploy có thể lâu hơn mọi bước khác cộng lại. Với DAG động, tổng số bước cũng có thể thay đổi; portal nên ưu tiên tên bước, lý do chờ, thời điểm retry và hành động tiếp theo hơn phần trăm không đáng tin.

### Metrics theo lớp

| Nhóm đo | Chỉ số hữu ích | Câu hỏi trả lời |
| --- | --- | --- |
| Tiếp nhận | `request_accept_latency`, tỉ lệ từ chối hợp lệ | Developer có nhận phản hồi nhanh, rõ ràng không? |
| Điều phối | `ready_queue_age`, số bước `BLOCKED` lâu, tuổi job già nhất | Có bước đủ điều kiện nhưng chưa được chạy không? |
| Thực thi | Attempt duration, retry count, lease expiry, error code | Lỗi nằm ở worker, hạ tầng hay provider? |
| Chờ phụ thuộc | `dependency_wait_seconds` theo bước, approval wait time | Bước nào làm dài thời gian onboarding? |
| Phục hồi | Outbox lag, orphan jobs, duplicate event ignored | Restart và event lặp có được xử lý đúng không? |
| Sản phẩm | Time-to-first-deploy, success rate, manual intervention | Self-service có thực sự tiết kiệm thời gian cho developer? |

Có thể đặt SLO theo trải nghiệm thực: “95% yêu cầu tạo service hợp lệ hoàn tất mà không cần ticket” hoặc “95% bước `READY` được claim trong 30 giây khi hệ thống bình thường”. Các con số chỉ là **ví dụ để thiết kế chỉ tiêu**, phải dựa vào số liệu và cam kết của nền tảng.

Quan sát kỹ chuỗi **critical path**: tăng worker cho nhánh `E` không giúp giảm tổng thời gian nếu `D` luôn là nút thắt trước `F`. Khi có DAG, việc đo thời gian từng bước và thời gian chờ phụ thuộc giúp đội platform đầu tư vào đúng nút nghẽn.

## 13. Những tình huống cần kiểm chứng trước khi phát hành

Thay vì chỉ thử “Create service thành công”, hãy dựng các kịch bản phá vỡ thời điểm ghi trạng thái. Kết quả mong đợi là trạng thái nhất quán, không tăng quyền và có cách phục hồi rõ.

| Kịch bản thử | Điều phải đúng |
| --- | --- |
| API chết ngay sau commit tạo job | Job vẫn tra cứu được, outbox được phát lại |
| Hai worker cùng nhận `StepReady(B)` | Tối đa một lease hợp lệ; không ghi kết quả từ fence cũ |
| `B` tạo repository xong nhưng worker chết trước commit | Attempt sau nhận diện repository có sẵn đúng owner và lưu lại output |
| `C` và `E` hoàn tất đồng thời | `F` chỉ chuyển `READY` khi cả `D` cũng thành công |
| Queue làm mất tín hiệu `StepReady(F)` | Scheduler/recovery phát lại từ trạng thái bền vững |
| Worker hết lease rồi kết quả cũ đến muộn | Không ghi đè kết quả của worker đang sở hữu lease mới |
| Callback approval đến trước bước chờ | Event được lưu, xác thực và xử lý đúng một lần theo ngữ nghĩa nghiệp vụ |
| Approval trùng hoặc đã hết hạn | Không mở khóa hai lần, không thực thi khi không còn hợp lệ |
| `D` thất bại vĩnh viễn | `F` vẫn chưa chạy; job phản ánh rõ bước lỗi và hành động tiếp theo |
| Hủy job khi đang deploy | Không phát bước mới; trạng thái tài nguyên thực tế vẫn được phản ánh |
| Hai job cùng sửa service/environment | Không để job cũ ghi đè cấu hình mới trái quy tắc concurrency |
| Nâng cấp engine giữa khi workflow đang chờ | Job cũ vẫn tiếp tục bằng phiên bản/handler tương thích |
| Tenant A đoán được operation ID của B | API từ chối đọc, sửa và approve job không thuộc quyền |
| Worker bị giảm quyền Kubernetes | Bước dừng có mã lỗi phù hợp, không bí mật nâng quyền hoặc retry vô hạn |

### Checklist đưa vào vận hành

1. **Phạm vi thành công rõ:** mỗi bước có điều kiện thành công kiểm tra được, output và người chịu trách nhiệm.
2. **DAG hợp lệ:** không chu trình, quan hệ phụ thuộc chính xác, trạng thái các nhánh có điều kiện được lưu.
3. **Độ bền rõ:** request, bước, dependency, attempt, kết quả và outbox được commit theo đúng ranh giới transaction.
4. **Đồng thời an toàn:** claim có điều kiện, lease/fencing, idempotency và kiểm soát thay đổi cùng tài nguyên.
5. **Lỗi có đường ra:** retry có hạn, deadline, phân loại lỗi, compensation và cơ chế can thiệp thủ công.
6. **Đợi lâu bền vững:** approval/signal/timer được lưu, xác thực và đánh thức lại sau restart.
7. **Quyền đúng lúc:** kiểm tra lại policy trước side effect đặc quyền, worker có danh tính quyền tối thiểu.
8. **Dễ quan sát:** portal/CLI thể hiện tiến trình, bước bị chặn, mã lỗi và kết quả; logs/audit có correlation ID.
9. **Nâng cấp an toàn:** workflow/template/schema version và cơ chế tiếp tục job cũ được định nghĩa.
10. **Khôi phục đã thử:** các kịch bản crash, duplicate, timeout, lost signal và stale lease có kết quả đúng.

## 14. Tự đánh giá

**Câu hỏi 1.** Trong đồ thị mẫu, `C` và `E` đã thành công nhưng `D` đang chờ retry. Có được chạy `F` chưa?  
**Trả lời:** Chưa. `F` phụ thuộc vào **tất cả** `C`, `D` và `E`; `D` phải được xác minh thành công trước khi mở khóa `F`.

**Câu hỏi 2.** Vì sao chỉ ghi `step=SUCCEEDED` rồi publish `StepReady` trong hai thao tác độc lập có thể nguy hiểm?  
**Trả lời:** Tiến trình có thể chết giữa hai thao tác, làm job chờ mà không có tín hiệu. Dùng transaction cho trạng thái/outbox và relay có thể phát lại an toàn.

**Câu hỏi 3.** Worker nhận lease mới có `fence=12`. Worker cũ `fence=11` có thể vô tình tạo thêm repository không?  
**Trả lời:** Có thể, nếu hệ thống đích không có idempotency hoặc cơ chế fencing tương ứng. Fence trong job store chỉ chặn ghi trạng thái cũ; activity phải kiểm tra, bảo vệ tác động bên ngoài.

**Câu hỏi 4.** Một approval mất 2 ngày, có nên giữ worker trong `RUNNING` suốt thời gian chờ?  
**Trả lời:** Không. Lưu trạng thái `WAITING_EXTERNAL`, correlation/deadline và signal handler, sau đó trả worker về pool; kiểm quyền khi nhận signal và khi thực thi tác động đặc quyền.

**Câu hỏi 5.** Nếu một bước tạo namespace thành công nhưng deploy thất bại, có thể hiển thị job đã rollback hoàn toàn sau khi người dùng bấm Cancel?  
**Trả lời:** Chỉ khi quá trình cleanup/compensation đã thực sự hoàn tất và được xác minh. Ngược lại phải báo rõ namespace hoặc tài nguyên nào vẫn tồn tại.

## Ghi nhớ

**Phụ thuộc xác định khi nào một bước được phép chạy; trạng thái bền vững xác định sau sự cố hệ thống biết mình đã làm đến đâu.** Muốn tự phục vụ đáng tin cậy, IDP phải lưu DAG và quyết định chuyển bước như dữ liệu có thể phục hồi, thực hiện trạng thái/outbox theo transaction, dùng lease và idempotency cho các activity, kiểm tra quyền khi thực thi, và hiển thị tiến trình có ý nghĩa với lập trình viên. Mục tiêu cuối cùng không phải là chạy đủ các task, mà là hoàn tất một lộ trình chuẩn **đúng thứ tự, đúng chính sách, không gây tác động trùng ngoài kiểm soát và có thể giải thích được kết quả**.
