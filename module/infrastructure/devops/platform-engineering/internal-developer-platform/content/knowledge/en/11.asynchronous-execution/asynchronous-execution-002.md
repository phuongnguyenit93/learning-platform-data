# Lựa chọn hàng đợi, workflow engine hoặc bộ điều khiển đối soát theo bài toán

Trong **Internal Developer Platform (IDP)**, một nút **Create service**, **Provision database** hoặc **Deploy** trên cổng self-service có thể kích hoạt nhiều công việc phía sau: tạo repository từ template, kiểm tra chính sách, cấp tài nguyên, cấu hình pipeline, triển khai ứng dụng và chờ hệ thống đích hội tụ. Vì các tác vụ này có thể kéo dài, thất bại hoặc phải thực hiện lại, IDP cần cơ chế xử lý bất đồng bộ.

Ở phạm vi mô-đun **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`**, mục tiêu không chỉ là chọn công nghệ tạo job. IDP là một **sản phẩm nội bộ**: lập trình viên phải biết yêu cầu của mình đã đến đâu, khi nào cần hành động, kết quả có thể tin cậy đến mức nào và ai chịu trách nhiệm khi hệ thống lệch trạng thái. Cần lựa chọn mô hình phù hợp với service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và các chỉ số trải nghiệm developer.

Ba công cụ thường được xem xét là:

- **Hàng đợi và worker (queue + worker):** truyền tín hiệu có việc cần làm, phân phối tải và chạy những tác vụ tương đối độc lập.
- **Workflow engine:** quản lý tiến trình nhiều bước, các trạng thái chờ, retry, timeout và lịch sử thực thi có thể phục hồi.
- **Bộ điều khiển đối soát (reconciliation controller):** liên tục so sánh **trạng thái mong muốn** với **trạng thái quan sát được**, rồi thực hiện hành động để thu hẹp sai lệch.

**Ba mô hình không loại trừ nhau.** Một IDP có thể dùng queue để phát sự kiện, workflow engine để điều phối quy trình cấp dịch vụ, rồi dùng controller để duy trì tài nguyên sau khi được tạo. Quyết định đúng bắt đầu bằng việc nhận diện *loại bài toán và nguồn chân lý của trạng thái*, trước khi chọn sản phẩm hoặc thư viện.

## 1. Ba câu hỏi xác định mô hình

Xét ba yêu cầu có vẻ giống nhau trên giao diện:

1. **“Quét image sau khi build.”** Mỗi image digest kích hoạt một công việc quét bảo mật. Có thể thêm worker để xử lý nhiều image song song. Nếu quét lỗi tạm thời, có thể thử lại; sau khi có kết quả, công việc kết thúc.
2. **“Tạo dịch vụ mới cho một nhóm.”** Quy trình tạo repository, thiết lập CI, yêu cầu phê duyệt production database, cấp tài nguyên rồi chờ xác nhận có thể kéo dài hàng giờ hoặc hàng ngày. Các bước có phụ thuộc và cần nhớ bước nào đã hoàn thành.
3. **“Luôn giữ ứng dụng có 3 replica và cấu hình chuẩn.”** Sau khi cấu hình đích được lưu, tài nguyên có thể bị xóa hoặc chỉnh tay. Hệ thống cần phát hiện và sửa sai lệch trong suốt vòng đời ứng dụng, không chỉ vào thời điểm nhận yêu cầu.

Trường hợp thứ nhất nghiêng về **queue**, thứ hai nghiêng về **workflow**, thứ ba nghiêng về **controller**. Khác biệt cốt lõi là công việc muốn **hoàn thành một lần**, **đi qua một chuỗi bước có trạng thái** hay **duy trì một bất biến theo thời gian**.

| Tiêu chí | Queue + worker | Workflow engine | Reconciliation controller |
| --- | --- | --- | --- |
| Câu hỏi trọng tâm | “Ai sẽ xử lý công việc này?” | “Quy trình đang ở bước nào, tiếp tục thế nào?” | “Thực tế đã khớp trạng thái mong muốn chưa?” |
| Dữ liệu trung tâm | Job/event và kết quả | Workflow instance, lịch sử bước, timer/signal | Desired state, observed state, điều kiện hội tụ |
| Kiểu công việc mạnh nhất | Độc lập, có thể chạy lại, tải cao | Nhiều bước, phụ thuộc, chờ lâu, phê duyệt | Tài nguyên sống lâu, cần sửa drift |
| Kích hoạt | Message, outbox event, lịch chạy | Request, event/signal, lịch/timer | Thay đổi desired state, event/watch, resync |
| Sau khi “xong” | Job kết thúc | Workflow instance kết thúc | Controller vẫn đối soát khi tài nguyên còn tồn tại |
| Retry | Ở worker/broker hoặc job store | Theo từng bước/activity với policy | Requeue hoặc lần đối soát kế tiếp |
| Trạng thái tiến trình | Tự thiết kế job state machine | Engine lưu lịch sử tiến trình | `status`/conditions phản ánh mức độ hội tụ |
| Điểm cần chú ý | At-least-once, trùng lặp, DLQ, thứ tự | Versioning, lịch sử dài, side effect, bù trừ | Idempotency, drift, vòng lặp, resource ownership |
| Độ phức tạp vận hành | Thường thấp hơn nếu đã có broker | Cao hơn do engine, worker, history, versioning | Cao hơn do watch/cache, RBAC, CRD, reconcile loop |
| Không phù hợp khi | Phải tự mã hóa quá nhiều bước chờ | Chỉ cần một job độc lập rất đơn giản | Không có trạng thái mong muốn cần duy trì |

Bảng phản ánh **đặc trưng thiết kế**, không phải ranh giới tuyệt đối. Queue có thể xử lý pipeline qua nhiều job, workflow engine có thể tạo tài nguyên Kubernetes, controller có thể điều phối từng bước. Vấn đề là mức độ công sức để giữ đúng tính chất của bài toán khi hệ thống gặp lỗi.

## 2. Tư duy lựa chọn theo vòng đời và nguồn chân lý

~~~mermaid
flowchart TD
    A["Bắt đầu: một khả năng self-service của IDP"] --> B{"Tài nguyên phải liên tục hội tụ về trạng thái mong muốn?"}
    B -->|Có| C["Chọn reconciliation controller làm cơ chế duy trì trạng thái"]
    B -->|Không| D{"Có nhiều bước phụ thuộc, chờ phê duyệt hoặc timer dài?"}
    D -->|Có| E["Chọn workflow engine để điều phối"]
    D -->|Không| F{"Tác vụ độc lập, chạy lại được, cần phân phối tải?"}
    F -->|Có| G["Chọn queue + worker"]
    F -->|Không| H["Xem lại bài toán: có thật sự cần bất đồng bộ?"]
    C --> I{"Có bước onboarding/phê duyệt trước khi tạo desired state?"}
    I -->|Có| J["Kết hợp workflow tạo/đổi desired state; controller duy trì"]
    I -->|Không| K["API ghi desired state; controller đối soát"]
~~~

Hãy trả lời bốn câu trước khi tạo repository hoặc chọn công cụ:

- **Đích thành công là gì?** Job trả kết quả một lần, một quy trình hoàn tất, hay tài nguyên luôn hội tụ?
- **Trạng thái có thể kéo dài bao lâu?** Vài giây/phút, nhiều ngày vì người phê duyệt, hay suốt vòng đời service?
- **Ai là nguồn chân lý?** Bản ghi job, lịch sử workflow hay khai báo desired state trong Git/CRD/database?
- **Điều gì xảy ra khi hệ thống đích thay đổi ngoài luồng?** Không làm gì, khởi động yêu cầu mới, hay tự đối soát lại?

Không thể quyết định chỉ từ thời lượng chạy. Một task quét image mất 30 phút vẫn có thể phù hợp queue nếu độc lập và chạy lại an toàn. Một quy trình chờ phê duyệt 2 ngày không nên giữ một worker chiếm slot trong suốt thời gian đợi. Một Deployment hội tụ sau 15 giây vẫn cần controller nếu mục tiêu là **giữ** trạng thái đó trong nhiều tháng.

## 3. Hàng đợi và worker: phân phối công việc độc lập

### Khi nào chọn?

Queue là lựa chọn tốt cho những tác vụ có **đầu vào rõ, đầu ra rõ**, tương đối độc lập với nhau và có thể retry theo chính sách đơn giản:

- Quét image theo digest; kiểm tra license hoặc SBOM sau build.
- Tạo báo cáo chi phí theo namespace; đồng bộ một bản ghi service catalog.
- Chạy một tác vụ cấu hình đã được phê duyệt và có thể kiểm tra kết quả.
- Gửi thông báo công việc hoặc tạo artifact, với cơ chế chống gửi trùng phù hợp.

~~~mermaid
sequenceDiagram
    actor Developer
    participant API as Self-service API
    participant DB as Job store / outbox
    participant Queue as Broker
    participant Worker as Worker quyền giới hạn
    participant Target as Hệ thống đích

    Developer->>API: POST /scans (image digest, idempotency key)
    API->>DB: Transaction: ghi job + outbox
    API-->>Developer: 202 Accepted + jobId
    DB-->>Queue: Outbox relay publish jobId
    Queue->>Worker: Giao jobId
    Worker->>DB: Claim lease, đọc job
    Worker->>Target: Quét image theo chính sách
    Target-->>Worker: Kết quả
    Worker->>DB: Lưu kết quả SUCCEEDED / FAILED
    Worker-->>Queue: Ack sau khi lưu bền vững
    Developer->>API: GET /jobs/{jobId}
    API->>DB: Đọc job có kiểm tra quyền
    API-->>Developer: Trạng thái và kết quả
~~~

**Lưu ý:** broker thường bảo đảm việc **giao** message theo hợp đồng của nó; broker không tự bảo đảm rằng side effect bên ngoài chạy chính xác một lần. Thiết kế ứng dụng phải dự phòng message bị phát lặp, worker crash hoặc việc đích đã xong nhưng chưa ack. Chính sách retry cần gắn với cả loại lỗi và độ an toàn của thao tác.

### Job store và transactional outbox

Một thiết kế vững chắc giữ **job store là nguồn chân lý**, queue chuyển tham chiếu `jobId`. API ghi job và sự kiện outbox **trong một transaction** để không mất công việc khi tiến trình API dừng giữa việc ghi database và publish message.

~~~sql
BEGIN;

INSERT INTO jobs
  (id, tenant_id, kind, payload, status, request_idempotency_key)
VALUES
  (:job_id, :tenant_id, 'SCAN_IMAGE', :validated_payload,
   'QUEUED', :idempotency_key);

INSERT INTO outbox_events
  (id, job_id, event_type)
VALUES
  (:event_id, :job_id, 'JobRequested');

COMMIT;
~~~

Đây là SQL minh họa; triển khai thực tế cần ràng buộc unique theo phạm vi tenant/chủ thể và idempotency key, transaction isolation phù hợp, index và cơ chế cleanup. Relay đọc outbox để publish; nếu publish đã thành công nhưng relay chưa đánh dấu, message có thể xuất hiện lại, và worker phải chấp nhận điều đó.

Message nên tối giản:

~~~json
{"schemaVersion": 1, "jobId": "job_scan_73d"}
~~~

Worker lấy dữ liệu đã chuẩn hóa từ job store, xác thực loại job, điều kiện chính sách và quyền tenant trước khi thực thi. **Không** nhét token người dùng, kubeconfig hay lệnh shell tự do vào message.

### Claim, retry và dead-letter

Worker cần *claim* bằng thao tác lưu trữ có điều kiện và dùng lease/fencing token để nhiều worker không cùng ghi trạng thái. Mã giả:

~~~python
async def consume(message):
    ref = parse_versioned_job_reference(message)
    lease = await jobs.try_claim(ref.job_id)
    if not lease:
        return  # Job đã hoàn thành hoặc có worker khác giữ lease.

    try:
        job = lease.job
        await policy.recheck(job.requester, job.tenant, job.kind)
        result = await scan_approved_image(job.payload.image_digest)
        await jobs.succeed_if_lease_owner(job.id, lease.token, result)
    except TransientDependencyError as exc:
        await jobs.schedule_retry(job.id, lease.token, exc, backoff=True)
    except (InvalidRequest, PolicyDenied) as exc:
        await jobs.fail_if_lease_owner(job.id, lease.token, exc.safe_code)
~~~

Cần phân loại lỗi: lỗi mạng tạm thời có thể retry với exponential backoff và jitter; `POLICY_DENIED`, payload sai hoặc tài nguyên bị cấm nên dừng. Job vượt deadline hoặc số lần thử phải chuyển sang trạng thái cuối/DLQ được vận hành và kiểm soát re-drive. Timeout của một API call **không chứng minh** side effect chưa xảy ra; worker phải kiểm tra hệ thống đích trước khi lặp lại.

**Giới hạn của queue:** nếu một quy trình có 12 bước, 3 sự kiện callback, 2 lần phê duyệt và cơ chế bù trừ, tự nối nhiều queue, bảng trạng thái và timer có thể biến ứng dụng thành một workflow engine tự chế. Lúc đó cần cân nhắc mô hình thứ hai.

## 4. Workflow engine: điều phối quy trình nhiều bước và chờ lâu

### Khi nào chọn?

Workflow engine phù hợp khi IDP cần **nhớ vị trí của quy trình**, chờ sự kiện, thực hiện các bước có phụ thuộc, retry từng bước và khôi phục sau khi worker/process khởi động lại.

Một yêu cầu **Create service từ template** có thể gồm:

1. Xác thực quyền tạo service theo nhóm và tên dịch vụ.
2. Dựng repository từ template chuẩn.
3. Đăng ký service catalog và chủ sở hữu.
4. Thiết lập pipeline hoặc cấu hình GitOps.
5. Chờ phê duyệt production database; có thể mất nhiều ngày.
6. Khi phê duyệt hợp lệ, yêu cầu cấp tài nguyên.
7. Chờ tài nguyên đạt trạng thái `Ready`.
8. Xuất đường dẫn repository, pipeline và thông tin môi trường về portal.

Các bước có thời gian chờ và loại lỗi khác nhau. Một workflow engine cho phép tách **logic điều phối** khỏi **activity thực hiện tác động**. Activity chạy bằng worker có quyền riêng; workflow không nên chứa secret hoặc lời gọi API tùy ý từ người dùng.

~~~mermaid
flowchart TD
    S["CreateService workflow"] --> V["Kiểm tra policy và template"]
    V --> R["Activity: tạo repository"]
    R --> C["Activity: đăng ký catalog"]
    C --> A{"Production DB cần phê duyệt?"}
    A -->|Có| H["Chờ signal phê duyệt có thời hạn"]
    A -->|Không| P["Activity: ghi yêu cầu cấp tài nguyên"]
    H -->|Được duyệt| P
    H -->|Từ chối / quá hạn| F["Đóng workflow, lưu trạng thái và hành động khắc phục"]
    P --> W["Chờ tài nguyên Ready"]
    W --> D["Hoàn tất và trả thông tin truy cập"]
~~~

### Mã giả một workflow bền vững

Ví dụ dưới đây là **mã giả độc lập công nghệ**. `workflow.call_activity`, `workflow.wait_for_signal` và `workflow.wait_for_condition` tượng trưng cho năng lực phải được ánh xạ sang API cụ thể của engine được chọn.

~~~python
async def create_service_workflow(request):
    await workflow.call_activity(
        "check_template_and_policy",
        request,
        retry="bounded",
    )

    repository = await workflow.call_activity(
        "ensure_repository_exists",
        {
            "service_id": request.service_id,
            "template_version": request.template_version,
        },
        idempotency_key=f"{request.request_id}:repository",
    )

    await workflow.call_activity(
        "ensure_catalog_record_exists",
        {"service_id": request.service_id, "repo": repository},
        idempotency_key=f"{request.request_id}:catalog",
    )

    if request.needs_production_database:
        approval = await workflow.wait_for_signal(
            "approval_decision",
            timeout="P3D",
        )
        if not approval.is_approved:
            return {"status": "REJECTED"}

        await workflow.call_activity(
            "verify_approval_and_policy",
            {"request_id": request.request_id, "approval": approval},
        )

    resource_id = await workflow.call_activity(
        "submit_managed_resource_request",
        {"service_id": request.service_id},
        idempotency_key=f"{request.request_id}:database",
    )
    await workflow.wait_for_condition(
        resource_id=resource_id,
        status="Ready",
        timeout="PT30M",
    )
    return {"status": "SUCCEEDED", "repository": repository}
~~~

Đầu vào yêu cầu dùng định danh ổn định; mỗi activity có cách lặp lại an toàn. Cần kiểm tra policy và hiệu lực phê duyệt **ngay trước** bước tác động có quyền cao, vì quyền có thể thay đổi trong lúc workflow chờ. Signal phê duyệt phải xác thực người phê duyệt, quyền phê duyệt và gắn với đúng workflow; không chấp nhận tín hiệu từ một caller chỉ biết workflow ID.

### Những đặc trưng cần hiểu trước khi dùng

- **Durable progress:** engine lưu đủ trạng thái/lịch sử để quy trình tiếp tục sau restart. Cách thực thi khác nhau theo engine, không mặc định có một worker liên tục chạy.
- **Timer và signal:** có thể chờ hàng giờ/ngày mà không giữ kết nối HTTP hoặc chiếm một worker đang chạy; nguồn tín hiệu phải được xác thực.
- **Retry theo activity:** bước tạo repository và bước kiểm tra `Ready` có thể có timeout, số lần thử và logic bù trừ khác nhau.
- **Lịch sử, versioning và replay:** nhiều engine tái dựng tiến trình từ event history; những thay đổi không tương thích trong workflow code có thể làm lỗi instance đang chạy. Cần chiến lược versioning, patch/migration hoặc giữ worker tương thích.
- **Bù trừ (compensation):** khi các side effect thuộc nhiều hệ thống không chung một transaction, có thể cần Saga. Ví dụ thất bại khi tạo pipeline có thể đánh dấu repository cần cleanup, nhưng xóa repository không phải lúc nào cũng là bù trừ an toàn nếu người dùng đã đẩy commit.
- **Cancellation và deadline:** yêu cầu hủy không làm biến mất các thao tác đã thành công. Cần xác định hành động nào có thể ngừng và trạng thái nào vẫn phải đối soát tiếp.

**Điểm dễ nhầm:** “Workflow chạy bền vững” không đồng nghĩa “mọi activity exactly-once”. Activity vẫn có thể được thực hiện lại nếu worker chết ở ranh giới lưu kết quả. Mỗi tác động ra bên ngoài phải idempotent, có khóa thao tác hoặc có cách phát hiện đã làm.

### Khi không nên dùng workflow engine?

Nếu mỗi request chỉ là một tác vụ quét độc lập có một kết quả, việc thêm engine, event history, versioning và runtime riêng có thể tốn công hơn giá trị thu được. Ngược lại, nếu nguồn chân lý cuối là một khai báo “cần 3 replica” tồn tại lâu dài, workflow một lần chỉ đạt trạng thái ban đầu và **không tự giải quyết drift phát sinh sau khi instance kết thúc**.

## 5. Reconciliation controller: giữ tài nguyên hội tụ theo desired state

### Khi nào chọn?

Controller phù hợp khi IDP quản lý một **tài nguyên tồn tại lâu dài**, ví dụ:

- `AppService`: service phải có namespace, Deployment, Service, policy và quota đúng cấu hình.
- `ManagedDatabase`: một cơ sở dữ liệu phải duy trì tier, phiên bản, hạn mức và trạng thái sẵn sàng theo khai báo được cho phép.
- `PreviewEnvironment`: môi trường tạm phải tồn tại khi yêu cầu còn hiệu lực và được dọn khi hết hạn.

Người dùng hoặc workflow ghi **desired state**; controller đọc trạng thái thực tế, tính độ lệch và hành động hội tụ. Khi người khác chỉnh tay một thuộc tính được controller sở hữu hoặc một tài nguyên bị xóa, controller có thể đưa nó về cấu hình mong muốn vào lần đối soát kế tiếp.

~~~mermaid
flowchart LR
    U["Developer / GitOps / Workflow"] --> S["Desired state: CRD hoặc database"]
    S --> C["Reconcile loop"]
    O["Observed state: K8s / cloud API"] --> C
    C --> P{"Có sai lệch?"}
    P -->|Có| X["Áp thay đổi được phép, có idempotency"]
    X --> O
    P -->|Không| K["Cập nhật status / Ready condition"]
    K --> S
    O -. watch / resync .-> C
~~~

Trong Kubernetes, mô hình này thường được hiện thực bằng **Custom Resource Definition (CRD) và controller/operator**. Tuy nhiên reconciliation không giới hạn ở Kubernetes: một dịch vụ quản trị tài nguyên có database làm nguồn chân lý cũng có thể chạy vòng đối soát theo nguyên tắc tương tự.

### Ví dụ tài nguyên khai báo cho IDP

~~~yaml
apiVersion: platform.example.internal/v1alpha1
kind: AppService
metadata:
  name: orders-api
  namespace: team-orders-dev
spec:
  templateVersion: "2.1"
  image: "registry.example.internal/orders-api@sha256:<digest>"
  replicas: 3
  exposure: internal
~~~

Đây là CRD **minh họa**, không phải tài nguyên Kubernetes có sẵn. API server chỉ nhận nó nếu nền tảng đã đăng ký CRD tương ứng. Cấu hình sản xuất cần validation schema, defaulting và admission/policy thích hợp, đồng thời không cho phép người dùng tự vượt giới hạn của tenant.

Controller có thể ghi `status` như sau:

~~~yaml
status:
  observedGeneration: 7
  conditions:
    - type: Ready
      status: "True"
      reason: DependenciesReady
      message: "Deployment and Service have converged"
      observedGeneration: 7
  observedImage: "registry.example.internal/orders-api@sha256:<digest>"
~~~

`metadata.generation` tăng khi desired state thay đổi; `status.observedGeneration` cho biết controller đã xem xét phiên bản cấu hình nào. Người dùng cần đối chiếu **condition Ready và observedGeneration** với phiên bản hiện tại, thay vì coi `Ready=True` cũ là bằng chứng cấu hình mới đã được triển khai.

### Mẫu vòng đối soát

~~~python
async def reconcile(key):
    desired = await api.get_app_service(key)
    if desired is None:
        return  # Tài nguyên đã không còn, tùy cơ chế cleanup.

    if desired.metadata.deletion_timestamp:
        await cleanup_managed_resources_safely(desired)
        await remove_finalizer_after_cleanup(desired)
        return

    target = validate_and_resolve_owned_target(desired)
    await ensure_namespace_policy(target)
    await ensure_service(target)
    await ensure_deployment(
        target,
        image=desired.spec.image,
        replicas=desired.spec.replicas,
    )

    observed = await observe_managed_resources(target)
    await update_status_conditions(
        desired,
        observed,
        observed_generation=desired.metadata.generation,
    )
~~~

Hàm `ensure_*` phải **idempotent**: chạy lại với desired state không đổi không được tạo thêm tài nguyên ngoài ý muốn. Controller cần gắn nhãn/owner reference phù hợp, tuân theo cơ chế cập nhật trường được sở hữu và tránh ghi đè thuộc tính do các controller khác quản lý.

Một controller có thể bị gọi nhiều lần, nhận event trùng, dùng cache chưa kịp cập nhật hoặc bị lỗi mạng. Vì thế mỗi lần reconcile phải tự đọc đủ trạng thái cần thiết và có thể chạy lại. Watch giúp phản ứng nhanh; **resync hoặc requeue định kỳ** xử lý trường hợp bỏ lỡ event và kiểm tra drift, với tần suất phù hợp tránh gây tải.

### Finalizer, xóa tài nguyên và ranh giới quyền

Khi xóa `AppService`, cần quyết định cleanup theo chính sách: tài nguyên nào thuộc sở hữu IDP, tài nguyên nào phải giữ để bảo vệ dữ liệu. **Finalizer** cho phép controller hoàn tất cleanup cần thiết trước khi API server xóa CR, nhưng một finalizer kẹt có thể khiến người dùng không xóa được tài nguyên. Phải có timeout, hướng dẫn xử lý và quan sát rõ nguyên nhân.

Controller thường hoạt động lâu dài và có quyền sửa tài nguyên, nên cần giới hạn quyền Kubernetes RBAC, namespace, cloud role và network access. Admission/policy tại điểm ghi desired state giúp chặn cấu hình nguy hiểm; controller vẫn phải xác minh ranh giới tenant khi thực thi. Một CRD không nên trở thành cửa hậu để người dùng yêu cầu controller tạo đối tượng tùy ý bằng danh tính có quyền cao.

**Điểm dễ nhầm:** controller không bảo đảm hội tụ tức thì. Quá trình này thường mang tính **eventual consistency**. Nếu spec liên tục bị hai tác nhân ghi đè, controller sẽ dao động; nếu hệ thống đích lỗi kéo dài, status phải mô tả rõ `Progressing`/`Degraded` chứ không hứa hội tụ thành công.

## 6. Ma trận quyết định cho các chức năng IDP

| Tính năng self-service | Mô hình thường phù hợp | Vì sao | Lưu ý thực thi |
| --- | --- | --- | --- |
| Quét image sau build | **Queue + worker** | Tác vụ đơn lẻ, khối lượng cao, dễ phân phối | Deduplicate theo digest, giới hạn retry |
| Sinh báo cáo chi phí hằng đêm | **Queue + worker** kèm scheduler | Các job có đầu vào và đầu ra độc lập | Cửa sổ dữ liệu rõ, kiểm soát re-run |
| Khởi tạo repo từ template | **Queue** nếu chỉ một bước; **workflow** nếu kèm CI/catalog/approval | Độ phức tạp phụ thuộc số bước và trạng thái chờ | Dùng `service_id` ổn định để tránh repo trùng |
| Onboard service: repo → CI → secret policy → môi trường | **Workflow engine** | Nhiều bước phụ thuộc, rollback/bù trừ và trạng thái hiển thị | Mỗi activity có idempotency và retry riêng |
| Chờ phê duyệt cấp DB production | **Workflow engine** | Chờ tín hiệu bên ngoài và có deadline | Kiểm quyền người phê duyệt khi nhận signal |
| Duy trì Deployment, Service và policy trên Kubernetes | **Reconciliation controller** | Tài nguyên tồn tại lâu, có drift sau khi tạo | CRD/status, ownership, RBAC, finalizer |
| Duy trì cấu hình database managed service | **Controller**, có thể kèm workflow khi khởi tạo | Cần giữ cấu hình theo desired state | Phân biệt thay đổi an toàn với thao tác phá hủy dữ liệu |
| Cấp môi trường preview có ngày hết hạn | **Controller** cho tồn tại/cleanup; **workflow** nếu onboarding nhiều bước | Có vòng đời mong muốn và thời điểm hết hạn | Quy tắc TTL, cleanup và giữ dữ liệu rõ ràng |
| Deploy production cần approval, canary và chờ SLO | **Workflow** cho rollout; **controller** cho trạng thái đích | Có checkpoints/signal và nhu cầu duy trì sau rollout | Quy định một chủ sở hữu đối với trường thay đổi |
| Thông báo developer khi job hoàn tất | **Queue + worker** | Tác vụ fan-out độc lập | Chống gửi trùng, không làm thất bại job chính |

**Lưu ý:** từ “deploy” không đủ để quyết định. *Deploy một phiên bản rồi chờ kết quả và kết thúc* có thể là workflow. *Duy trì service ở phiên bản đã khai báo lâu dài* cần một controller/GitOps reconciler. Một sản phẩm IDP tốt có thể dùng cả hai nếu hợp đồng ownership rõ ràng.

## 7. Kết hợp ba mô hình mà không tạo hai nguồn chân lý

Mô hình kết hợp thường hợp lý với các lộ trình chuẩn có cả **quy trình xét duyệt** và **tài nguyên cần duy trì**:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Portal/API
    participant WF as Workflow engine
    participant Policy as Policy & catalog
    participant Desired as Desired state/CRD
    participant Ctrl as Reconciliation controller
    participant Infra as Kubernetes/Cloud

    Dev->>API: Yêu cầu service mới
    API->>WF: Khởi tạo workflow có idempotency key
    WF->>Policy: Kiểm tra quyền và template
    WF-->>Dev: Trạng thái chờ phê duyệt trên portal
    Dev->>API: Quyết định phê duyệt từ người có quyền
    API->>WF: Signal đã xác thực
    WF->>Policy: Kiểm tra lại quyền và hiệu lực
    WF->>Desired: Ghi desired state được duyệt
    Desired-->>Ctrl: Watch / reconcile
    Ctrl->>Infra: Cấp/cập nhật tài nguyên trong phạm vi
    Infra-->>Ctrl: Observed state
    Ctrl->>Desired: Status Ready, observedGeneration
    WF->>Desired: Theo dõi condition của generation tương ứng
    Desired-->>WF: Ready và đã quan sát generation mới
    WF-->>API: Hoàn tất onboarding
    API-->>Dev: URL, catalog entry, kết quả
~~~

Trong ví dụ này:

- **Workflow engine** sở hữu trình tự onboarding, phê duyệt, deadline và câu chuyện nghiệp vụ “đã hoàn tất”.
- **Controller** sở hữu triển khai/cấu hình các tài nguyên đã được khai báo, kể cả sau khi onboarding kết thúc.
- **Desired state** là nguồn chân lý cho cấu hình cần duy trì. Workflow **không trực tiếp patch** Deployment sau khi giao ownership cho controller.
- **Queue/outbox** có thể chuyển các tín hiệu như `ServiceRequested`, `ReadyConditionChanged` hoặc thông báo, nhưng không thay thế các bản ghi trạng thái bền vững.

Có hai sai lầm thiết kế dễ dẫn đến xung đột:

1. Workflow và controller **cùng sửa một trường** của Deployment. Workflow đang rollout image `A` trong khi controller thấy spec mong muốn `B` và liên tục đưa image về `B`. Cần xác lập owner rõ: workflow cập nhật desired state, controller thực thi thay đổi.
2. Workflow đợi “có `Ready=True`” mà không đối chiếu generation. Condition từ phiên bản cũ có thể khiến workflow tuyên bố xong khi phiên bản vừa yêu cầu vẫn chưa áp dụng.

Nếu quản lý cấu hình bằng GitOps, Git có thể là nơi khai báo desired state; bộ điều khiển GitOps đối soát xuống Kubernetes. Khi đó phải quy định liệu workflow tạo PR và chờ merge hay chỉnh trực tiếp custom resource. Tránh hai luồng cập nhật cạnh tranh mà không có cơ chế kiểm soát thứ tự và quyền ghi.

## 8. Thiết kế hợp đồng trạng thái cho người dùng

Dù chọn mô hình nào, portal và CLI cần một hợp đồng thống nhất để người dùng biết điều gì đang diễn ra. Một API nhận yêu cầu thường trả:

~~~http
POST /v1/service-requests HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: service-orders-a3
Content-Type: application/json

{"serviceName":"orders-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_41e
Content-Type: application/json

{"operationId":"op_41e","status":"ACCEPTED"}
~~~

`202 Accepted` nghĩa là **yêu cầu đã được tiếp nhận để xử lý**, không phải tài nguyên đã sẵn sàng. Chỉ nên trả 202 sau khi có bản ghi yêu cầu bền vững hoặc cam kết tiếp nhận tương đương theo thiết kế hệ thống.

Một hợp đồng đọc trạng thái có thể ánh xạ cả ba mô hình:

~~~json
{
  "operationId": "op_41e",
  "serviceId": "orders-api",
  "state": "WAITING_FOR_RESOURCE",
  "phase": "Provisioning",
  "reasonCode": "RESOURCE_NOT_READY",
  "resourceRef": "AppService/team-orders-dev/orders-api",
  "requestedGeneration": 7,
  "links": {
    "self": "/v1/operations/op_41e",
    "resource": "/v1/services/orders-api"
  }
}
~~~

Đây là schema minh họa, không phải tiêu chuẩn chung. Các state công khai nên ít, nhất quán, có mã lỗi ổn định và không tiết lộ secret. Có thể bổ sung phần trăm tiến trình **chỉ nếu** có phép đo hợp lý; tỷ lệ 80% trên workflow nhiều nhánh thường gây hiểu nhầm.

Ánh xạ ví dụ:

| Trạng thái phía portal | Queue | Workflow | Controller |
| --- | --- | --- | --- |
| `ACCEPTED` / `QUEUED` | Job đã ghi, chờ worker | Instance đã tạo, chờ bước đầu | Desired state đã ghi, chưa có observed status mới |
| `RUNNING` | Worker có lease | Đang chạy activity | `Progressing=True` cho generation hiện tại |
| `WAITING_FOR_APPROVAL` | Cần tự xây logic riêng | Chờ signal có timeout | Không phải năng lực cốt lõi của controller |
| `SUCCEEDED` / `READY` | Job đã lưu kết quả | Workflow kết thúc thành công | `Ready=True` và `observedGeneration` khớp |
| `FAILED` / `DEGRADED` | Job hết retry/lỗi vĩnh viễn | Workflow thất bại hoặc bước bị chặn | Condition báo không hội tụ, có thể tiếp tục đối soát |

Với controller, **`Ready` là trạng thái tài nguyên tại thời điểm quan sát**, không nhất thiết là kết quả vĩnh viễn. Một API hoàn tất “yêu cầu tạo service” có thể đóng operation khi Ready, nhưng trang service vẫn phải hiển thị tình trạng hiện tại và thay đổi sau đó.

API đọc operation/resource phải kiểm tra quyền theo **tenant, team và từng tài nguyên**; không coi ID khó đoán là kiểm soát truy cập. Log và event phải có correlation ID để liên kết request, workflow/job, controller và thay đổi ở hạ tầng.

## 9. Kiểm soát độ bền, an toàn và quyền hạn

### Các kiểu lỗi đặc trưng

| Tình huống | Queue + worker | Workflow engine | Controller |
| --- | --- | --- | --- |
| Process chết giữa chừng | Re-deliver và claim lại; kiểm tra side effect | Engine phục hồi tiến trình; activity vẫn có thể chạy lại | Reconcile tiếp trên trạng thái quan sát mới |
| Message/event bị lặp | Job/idempotency/fencing | Signal/command phải có khóa chống trùng | Reconcile idempotent, event lặp không đáng ngại |
| Đích timeout sau khi đã nhận yêu cầu | Đọc lại đích rồi quyết định retry | Activity kiểm tra kết quả trước khi lặp | Vòng sau so sánh desired/observed |
| Người dùng mất quyền khi đang chờ | Worker recheck trước thực thi | Recheck trước activity đặc quyền | Policy khi ghi desired state và kiểm tra ranh giới khi reconcile |
| Hai yêu cầu thay đổi cùng service | Khóa/version theo service/environment | Serialize hoặc kiểm soát phiên bản workflow | Resource version/field ownership/generation |
| Không còn worker/controller | Queue backlog tăng | Workflow chờ worker, activity/timer không tiến | Drift tồn tại tới khi controller hoạt động lại |
| Lỗi kéo dài | DLQ, cảnh báo, re-drive kiểm soát | Timeout, escalation, trạng thái chờ can thiệp | Conditions Degraded, cảnh báo, requeue phù hợp |

**Không mô hình nào tự thay thế kiểm soát quyền.** IDP phải tách danh tính người yêu cầu, API, workflow/worker và controller. Khi một workflow activity cần ghi CRD, nó chỉ nên có quyền tạo/sửa đúng resource phù hợp; controller mới có quyền tác động lên hệ thống đích trong namespace/tài khoản đã được giới hạn. Với hạ tầng đám mây, dùng workload identity và token ngắn hạn khi có thể, không truyền credential qua queue hay lưu trong workflow history.

Chính sách phải kiểm tra tại **điểm thực thi** cho các thao tác đặc quyền, đặc biệt khi chờ approval lâu. Cần giữ audit về người yêu cầu, người phê duyệt, version của template/policy, resource đích, quyết định chấp thuận và kết quả; không ghi bí mật. Workflow history và custom resource status cũng là dữ liệu có thể nhạy cảm, phải áp dụng quyền đọc/retention phù hợp.

### Chọn cơ chế retry theo bản chất sai lệch

- **Lỗi tạm thời:** mạng ngắt, API đích `429` hoặc `5xx` có thể retry với backoff, jitter và deadline.
- **Lỗi vĩnh viễn hoặc chính sách:** thiếu quyền, schema sai, approval hết hạn nên dừng hoặc chuyển trạng thái cần can thiệp, không retry vô hạn.
- **Tác động không thể hoàn tác:** xóa database, gửi email, tạo tài khoản tính phí phải có bước xác nhận, khóa idempotency và kế hoạch bù trừ rõ ràng nếu được phép.
- **Drift liên tục:** controller tiếp tục hội tụ nếu an toàn; nếu tài nguyên bị khóa hoặc người quản trị tạm dừng, nên biểu đạt `Paused`/`Degraded` có lý do, không tạo vòng lặp phá thay đổi thủ công một cách bất ngờ.

Đặt quota theo tenant, giới hạn concurrency cho từng hệ thống đích, circuit breaker nếu cần và giới hạn tuổi job/workflow. Tránh một đợt tạo hàng nghìn môi trường làm nghẽn API hạ tầng và ảnh hưởng nhóm khác.

## 10. Chi phí vận hành và cách đo trải nghiệm developer

Chọn mô hình phù hợp còn là quyết định về **độ phức tạp nền tảng**. Việc vận hành queue, workflow engine hoặc controller cần quan sát, xử lý lỗi và quản lý nâng cấp tương ứng.

| Góc đo | Queue | Workflow engine | Controller |
| --- | --- | --- | --- |
| Khả năng quan sát | Queue depth, lag, DLQ, retry, thời gian job | Số instance đang chờ, thời gian từng bước, timeout/signal | Reconcile duration, error rate, drift, condition |
| Nguy cơ nghẽn | Backlog, hot partition, worker thiếu tải | Activity worker thiếu năng lực, history/timer tăng | Watch/cache áp lực, API rate limit, vòng lặp reconcile |
| Chi phí lưu trạng thái | Job store, broker retention | Workflow history và metadata instance | Desired/observed resource, event và status |
| Khó khăn khi nâng cấp | Schema message, tương thích producer/consumer | Versioning workflow cho instance sống lâu | CRD schema conversion, controller/field ownership |
| Trải nghiệm developer | Thời gian bắt đầu và kết quả job | Bước nào đang chạy/chờ, ai phải phê duyệt | Mức hội tụ hiện tại và lý do chưa Ready |

Những chỉ số đáng theo dõi xuyên suốt sản phẩm IDP:

- **Time to first useful result:** từ yêu cầu tạo service đến khi developer có repository, pipeline hoặc URL chạy được.
- **Queue wait / workflow wait / reconcile latency:** phân rã thời gian chờ để sửa đúng nút thắt.
- **Self-service success rate:** tỷ lệ yêu cầu hợp lệ hoàn tất mà không cần hỗ trợ thủ công.
- **Policy-denied và manual-intervention rate:** phân biệt từ chối chính sách hợp lệ với lỗi quy trình thiếu rõ ràng.
- **Drift and convergence:** tỷ lệ tài nguyên Ready, tuổi của sai lệch và thời gian phục hồi.
- **Developer feedback:** nguyên nhân hủy request, mức độ hiểu được status/lỗi, số lần phải mở ticket.

SLO phải được định nghĩa theo loại tác vụ và kỳ vọng thực tế. Ví dụ *để thảo luận* có thể đặt “95% job quét image bắt đầu trong 1 phút” và “95% AppService hợp lệ có `Ready` trong 5 phút khi hạ tầng bình thường”. Đây **không** phải ngưỡng mặc định của các công cụ; cần điều chỉnh theo khối lượng, hạn mức, loại môi trường và đo đạc thực tế.

## 11. Checklist ra quyết định trước khi triển khai

Dùng các câu hỏi dưới đây trong thiết kế một self-service capability mới:

| Câu hỏi | Nếu câu trả lời là… | Hàm ý thiết kế |
| --- | --- | --- |
| Tác vụ chạy một lần rồi kết thúc? | Có; dễ lặp lại và không có bước chờ phức tạp | Bắt đầu với queue + worker |
| Có nhiều bước phải nhớ tiến độ? | Có; cần chờ callback/approval/timer | Workflow engine là ứng viên chính |
| Có desired state phải duy trì lâu dài? | Có; cần tự khắc phục drift | Controller/reconciler là ứng viên chính |
| Có cả approval rồi duy trì tài nguyên? | Có | Workflow đặt desired state, controller duy trì |
| Nhiều yêu cầu cùng thay một resource? | Có | Quy định resource ownership, concurrency/version trước |
| Tác động ngoài hệ thống có thể lặp lại an toàn? | Chưa | Thiết kế idempotency/reconciliation trước khi mở rộng worker |
| Người dùng cần xem trạng thái gì? | Bước xử lý hay độ hội tụ hiện tại | Chọn API status khớp với mô hình thực tế |
| Ai vận hành khi job/controller kẹt? | Chưa rõ | Bổ sung alert, runbook, thao tác re-drive hoặc unstick có kiểm soát |

**Quy tắc tránh phức tạp không cần thiết:** bắt đầu bằng cơ chế đơn giản nhất đáp ứng đúng ngữ nghĩa. Ví dụ nếu chỉ có một activity độc lập, queue + job store đủ cho phiên bản đầu; thêm workflow khi xuất hiện nhiều bước chờ và phụ thuộc thực sự. Nếu cần duy trì trạng thái lâu dài, đưa ownership về controller phù hợp thay vì chạy một cron “deploy lại mọi thứ” không có desired state và điều kiện hội tụ rõ.

### Bài tập tình huống: “Create preview environment”

Portal có nút **Create preview**. Hệ thống phải chuẩn bị một namespace tạm, deploy image đã duyệt, cung cấp URL, tự sửa khi Pod bị xóa, và xóa môi trường sau 48 giờ. Có thể đôi lúc cần phê duyệt vì vượt quota.

Một thiết kế hợp lý:

1. API tiếp nhận request, xác thực team, kiểm tra quota và ghi operation bền vững.
2. **Workflow** xử lý nhánh phê duyệt nếu vượt quota, timeout sau một khoảng định trước và theo dõi yêu cầu tạo môi trường.
3. Workflow (hoặc API nếu không cần workflow) tạo khai báo **`PreviewEnvironment`** chứa image digest, owner, `expiresAt` và hạn mức đã duyệt.
4. **Controller** cấp các Kubernetes resource được phép và ghi `Ready/Degraded` cùng `observedGeneration`; nó cũng đảm bảo môi trường trở lại trạng thái mong muốn khi xảy ra drift.
5. Khi hết hạn, controller thực hiện cleanup theo chính sách dữ liệu và hoàn tất deletion; portal thể hiện trạng thái thật. **Queue** có thể dùng để gửi thông báo môi trường sắp hết hạn hoặc đã xóa, với idempotency chống gửi trùng.

Nếu hệ thống chỉ cần chạy một lệnh script tạo môi trường rồi bỏ mặc, queue có thể tạo ra tài nguyên ban đầu nhưng không đáp ứng yêu cầu **tự sửa drift và quản lý vòng đời đến hết hạn**. Nếu dùng workflow giữ một timer 48 giờ để xóa mà không có controller, cần bổ sung cơ chế phát hiện drift, cleanup khi workflow lỗi và đảm bảo không còn tài nguyên mồ côi. Cách chọn phụ thuộc vào nghĩa vụ vận hành thật sự của IDP.

### Tự kiểm tra

**Câu 1.** Một tác vụ scan image mất 40 phút và có thể chạy lại. Có bắt buộc cần workflow engine vì nó chạy lâu?  
**Trả lời:** Không. Độ dài thời gian chưa đủ; queue với worker, deadline, retry và state store có thể phù hợp.

**Câu 2.** Sau khi workflow báo cấp database thành công, ai bảo đảm cấu hình database không bị thay đổi trái phép vào ngày hôm sau?  
**Trả lời:** Cần nguồn desired state và reconciliation/kiểm soát drift tương ứng; một workflow đã kết thúc không tự duy trì cấu hình.

**Câu 3.** Một controller thấy `Ready=True` sau khi người dùng nâng image, liệu UI có thể lập tức báo deploy mới thành công?  
**Trả lời:** Chưa. Phải kiểm tra condition hiện hành ứng với `metadata.generation` mới và observed state liên quan.

**Câu 4.** Workflow đã chờ phê duyệt ba ngày; quyền của người yêu cầu bị thu hồi trong thời gian đó. Có nên thực hiện activity cấp tài nguyên?  
**Trả lời:** Phải kiểm tra lại quyền và hiệu lực approval/policy ngay trước tác động; khi không còn hợp lệ, dừng hoặc chuyển sang trạng thái cần xử lý theo chính sách.

## Ghi nhớ

- **Queue + worker** giải quyết bài toán *phân phối và chạy công việc*.
- **Workflow engine** giải quyết bài toán *điều phối quy trình nhiều bước và chờ bền vững*.
- **Reconciliation controller** giải quyết bài toán *duy trì tài nguyên theo trạng thái mong muốn*.

IDP thường dùng các mô hình theo lớp: API tiếp nhận ý định, workflow quản lý lộ trình nghiệp vụ khi cần, controller duy trì tài nguyên, queue chuyển tín hiệu/tác vụ độc lập. Chất lượng thiết kế được quyết định bởi **trạng thái và ownership minh bạch, quyền tối thiểu, idempotency, khả năng phục hồi và trải nghiệm theo dõi của developer** hơn là tên của sản phẩm điều phối được chọn.
