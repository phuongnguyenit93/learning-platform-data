# Quản lý vòng đời đăng ký, đổi chủ sở hữu, lưu trữ và xóa mục catalog

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vòng đời của một mục software catalog**, **vòng đời của service phần mềm** và **vòng đời của một deployment hoặc tài nguyên hạ tầng**.
2. Thiết kế luồng **đăng ký và xác minh** service mới hoặc service đã tồn tại, có kiểm tra identity, owner, tài liệu và các tham chiếu quan trọng.
3. Xây quy trình **chuyển quyền sở hữu** có sự chấp thuận của nhóm nhận, bàn giao quyền thực thi, tài liệu, on-call và lịch sử audit.
4. Phân biệt **deprecate**, **archive**, **unregister**, **delete** và **deprovision**; xác định điều kiện, tác động và đường khôi phục của mỗi hành động.
5. Đưa guardrail, xử lý lỗi, idempotency, quyền truy cập, quản trị lưu giữ và quan sát workflow vào Internal Developer Platform (IDP).
6. Đo trải nghiệm developer và sự an toàn của vòng đời catalog bằng chỉ số có định nghĩa rõ ràng.

## 1. Vòng đời mục catalog là vấn đề quản trị, không chỉ là nút xóa

Giả sử công ty dùng **checkout-api** để tạo đơn hàng. Một developer có thể tạo bản ghi trong software catalog bằng cách commit một file mô tả service. Sáu tháng sau, đội Checkout chuyển sang nhóm Order Experience. Một năm sau, API cũ bị thay thế, nhưng một vài ứng dụng vẫn gọi nó. Cuối cùng, service được tắt và phần mô tả cũ được lưu lại để điều tra sự cố hoặc tra cứu lịch sử thay đổi.

Nếu catalog chỉ có hai thao tác **“Add”** và **“Delete”**, tổ chức rất dễ gặp các vấn đề:

- Tạo một service mới nhưng thiếu owner hoặc trùng identity với bản ghi đã có.
- Đổi chủ sở hữu trong catalog mà không chuyển quyền repository, pipeline, secret, tài nguyên và trực ca.
- Xóa một Component vì repo đã chuyển tên dù workload production vẫn chạy.
- Xóa API entity trước khi consumer có kế hoạch chuyển sang phiên bản mới.
- Coi việc xóa metadata catalog là hành động thu hồi tài nguyên cloud, hoặc ngược lại, quên cleanup tài nguyên sau khi retire service.
- Xóa bản ghi lịch sử cần thiết cho audit, điều tra sự cố hoặc chính sách lưu giữ.

Để tránh các hậu quả đó, cần thiết kế vòng đời catalog như **một sản phẩm nội bộ có hợp đồng, trạng thái, quyền và quy trình**.

Đây là chủ đề thuộc chương **Danh mục dịch vụ** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun hướng tới một **Internal Developer Platform** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden path**, kết nối **service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm developer**. Quản lý vòng đời nhất quán giúp các hành trình này không chỉ tạo ra service nhanh mà còn duy trì và kết thúc service an toàn.

## 2. Phân biệt ba vòng đời thường bị đánh đồng

| Lớp | Đối tượng | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|---|
| **Vòng đời component** | Phần mềm logic do một nhóm sở hữu | experimental, production, deprecated | Giai đoạn phát triển và hỗ trợ của service |
| **Vòng đời đăng ký catalog** | Entity record và quan hệ trong hệ thống tra cứu | pending, verified, archived, removal-requested | Metadata có được công bố, kiểm chứng, tìm kiếm và lưu giữ thế nào |
| **Vòng đời hạ tầng/triển khai** | Deployment, cloud resource, database, queue, artifact | provisioned, deployed, stopped, retired | Những đối tượng runtime thực sự tồn tại và được vận hành ra sao |

Một service **production** có thể có deployment production tạm thời lỗi nhưng vẫn cần tồn tại trong catalog. Ngược lại, Component `experimental` có thể đã được khai báo trong catalog dù chưa có workload nào được triển khai.

**Hành động xóa entity khỏi catalog không mặc nhiên xóa repository, workload, database, secret hoặc cloud account.** Đây là hai loại thay đổi khác nhau, có thể liên quan nhưng phải được điều phối riêng và có kiểm soát.

### 2.1. “Lifecycle” trong Backstage không phải trạng thái workflow đăng ký

Trong mô hình Component của Backstage, `spec.lifecycle` thường biểu diễn giai đoạn như `experimental`, `production`, `deprecated` theo quy ước tổ chức. Giá trị này không phải state machine có sẵn để quản lý `AWAITING_APPROVAL`, `ARCHIVED`, `PENDING_DELETION` hay `DELETED`.

Các trạng thái quản trị trong bài dưới đây là **đề xuất thiết kế workflow IDP**, cần được triển khai bằng công cụ/orchestrator hoặc mô hình dữ liệu mở rộng riêng. Không nên thêm các giá trị tùy tiện vào `spec.lifecycle` rồi giả định catalog tự động tạo approval, redirect, retention hay deprovision.

### 2.2. Mô hình trạng thái tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> Proposed: Tạo yêu cầu / phát hiện service
    Proposed --> Validating: Kiểm tra định danh và metadata
    Validating --> NeedsReview: Thiếu owner hoặc có xung đột
    NeedsReview --> Validating: Bổ sung và xác minh
    Validating --> Registered: Đạt điều kiện đăng ký
    Registered --> Active: Ingest/index và kiểm tra tham chiếu
    Active --> TransferPending: Đề nghị chuyển owner
    TransferPending --> Active: Bàn giao thành công hoặc hủy
    Active --> Deprecating: Công bố kế hoạch ngừng hỗ trợ
    Deprecating --> Active: Hủy kế hoạch, có phê duyệt
    Deprecating --> Archived: Xác nhận ngừng phục vụ và lưu trữ
    Archived --> RestoreReview: Yêu cầu khôi phục
    RestoreReview --> Active: Xác minh và kích hoạt lại
    Archived --> RemovalPending: Đề nghị xóa metadata
    RemovalPending --> Archived: Từ chối hoặc tạm dừng
    RemovalPending --> Removed: Kiểm tra retention và references
    Removed --> [*]
~~~

Sơ đồ là một **mô hình khái niệm**. Tổ chức có thể cho phép đăng ký ở `Active` ngay nếu mọi điều kiện đạt hoặc giữ Component deprecated trong catalog rất lâu. Trạng thái `Removed` là dấu mốc của quy trình quản trị; trong công cụ catalog cụ thể, entity có thể biến mất khi nguồn metadata ngừng cung cấp nó và lần ingest sau hoàn tất.

Hai trạng thái quan trọng phải được tách khỏi sơ đồ:

- **Workflow execution state:** RUNNING, WAITING_FOR_APPROVAL, FAILED, RETRYABLE, SUCCEEDED. Một yêu cầu chuyển owner có thể thất bại, trong khi Component vẫn Active.
- **Runtime state:** trạng thái workload/triển khai có timestamp, không tự động được đổi vì entity đang Deprecating hay Archived.

## 3. Hợp đồng dữ liệu tối thiểu để quản lý vòng đời

Một workflow an toàn cần đủ metadata để xác định đúng mục và người có trách nhiệm.

| Nhóm trường | Ví dụ | Mục đích |
|---|---|---|
| **Canonical entity reference** | `component:default/checkout-api` | Định danh ổn định qua rename hoặc chuyển repository |
| **Entity kind/type** | Component/service, API/openapi, Resource/database | Áp quy trình đúng đối tượng |
| **Description/system/domain** | Checkout API, commerce | Hiểu mục đích và tác động |
| **Lifecycle khai báo** | production, deprecated | Biết chính sách hỗ trợ của phần mềm |
| **Owner group** | `group:default/checkout-team` | Người chịu trách nhiệm xác minh, thay đổi và tiếp nhận |
| **Source of truth** | Git descriptor và SCM ID | Địa chỉ sửa metadata thực sự |
| **External IDs** | SCM repo ID, CMDB CI ID, GitOps app ID | Hòa giải khi tên URL thay đổi |
| **Relationships** | dependsOn, providesApis, consumesApis | Tìm consumer và phạm vi tác động |
| **Docs/runbook/release** | Link có phân quyền | Hỗ trợ bàn giao, deprecation và điều tra |
| **Deployment references** | dev, staging, production theo target | Kiểm tra workload còn hoạt động khi retire |
| **Provenance/freshness** | source, sourceRevision, observedAt, syncedAt | Đánh giá bằng chứng mới và hợp lệ |
| **Governance record** | workflowId, approvals, decisions, audit | Truy vết thay đổi vòng đời |

Một bản ghi quản trị có thể cần thêm `replacementRef`, `deprecationNotice`, `sunsetAt`, `archiveReason`, `retentionUntil` và `legalHold`; **đây là ví dụ mở rộng nội bộ**, không phải các field Component mặc định của Backstage.

### 3.1. Identity không bằng tên repo hoặc tên deployment

Trước khi đăng ký, chuyển hoặc xóa:

- Repository `commerce-services` có thể chứa **checkout-api** và **pricing-worker**: một repository không nhất thiết là một Component.
- Checkout-api có thể chạy ở staging và hai vùng production: nhiều workload vẫn thuộc một Component logic.
- Một API entity có thể được cung cấp bởi Component và được nhiều consumer sử dụng, cần quy trình retire riêng.
- Khi đổi tên repository, không nên tạo entity mới nếu component logic không đổi.

Mọi workflow phải dùng **canonical ref** cộng mapping nguồn đã xác minh, tránh áp nhầm thao tác lên service cùng tên ở namespace khác.

## 4. Đăng ký service mới: từ yêu cầu đến entity đáng tin

Đăng ký trong catalog không đồng nghĩa với tạo code, tạo repo hay deploy. Tuy nhiên, một golden path tốt có thể **điều phối** các bước đó và cho developer thấy tiến độ toàn hành trình.

### 4.1. Luồng cho service mới qua template

1. **Chọn template và ngữ cảnh:** REST API, worker hoặc scheduled job; chọn system/domain, group owner, mô tả và nhu cầu tài nguyên.
2. **Kiểm tra identity và quyền:** canonical ref chưa trùng, requester có quyền với team/system, policy/quota cho phép tài nguyên dự kiến.
3. **Scaffold và provision:** tạo source repo/module, CI/CD, docs, IaC và các tài nguyên theo workflow có checkpoint.
4. **Sinh descriptor:** đưa name, description, owner, system, lifecycle, repository, API/Resource refs và docs vào metadata.
5. **Đăng ký location/discovery:** để catalog có thể ingest descriptor từ nguồn hợp lệ.
6. **Xác minh ingest/index:** entity thực sự truy vấn được; owner và các ref quan trọng resolve được; link repo/docs hoạt động.
7. **Bàn giao:** developer có link catalog, repo, pipeline, docs, hướng dẫn triển khai và thông báo hạng mục readiness còn thiếu.

Không thông báo **READY** chỉ vì SCM API đã tạo repository. Các bước index, provider discovery, validation và mapping resource có thể diễn ra bất đồng bộ.

### 4.2. Validation: chặn cái gì, cảnh báo cái gì?

| Quy tắc | Mức độ đề xuất | Lý do |
|---|---|---|
| Canonical ref trùng hoặc định dạng sai | Chặn đăng ký mới | Tránh hai Component cạnh tranh identity |
| Requester không có quyền tạo dưới owner/system | Chặn | Phòng giả mạo ownership hoặc cấp tài nguyên trái phép |
| Owner group không tồn tại hoặc chưa có nhóm nhận | Chặn hoàn tất theo policy | Không có trách nhiệm duy trì rõ |
| Descriptor YAML sai schema | Chặn ingestion | Không thể tạo entity hợp lệ |
| Thiếu mô tả mục đích | Cảnh báo hoặc chặn theo loại | Làm giảm khả năng tìm kiếm |
| API/resource ref chưa resolve | Theo mức quan trọng của ref | Tránh tạo quan hệ không đáng tin |
| Thiếu runbook production | Chặn production readiness hoặc cảnh báo có kế hoạch | Không đánh đồng đăng ký với sẵn sàng vận hành |
| Deployment chưa tồn tại | Không mặc định là lỗi catalog | Service có thể đang ở bước phát triển |

Lỗi phải cho biết **sửa ở đâu, ai có quyền sửa và thử lại bằng cách nào**. Một API self-service không nên trả kết quả mơ hồ “400 Invalid” khi đã biết source metadata hoặc owner ref bị lỗi.

### 4.3. Trạng thái bất đồng bộ, retry và bù trừ

Một workflow có thể tạo repo thành công nhưng không cấp được database. Nếu retry toàn bộ mà không có checkpoint, hệ thống có thể tạo trùng repository hoặc tài nguyên.

Nên thiết kế:

- **Idempotency key** cho yêu cầu có side effect.
- **Operation ID** để theo dõi bước đã chạy và tài nguyên được tạo.
- **Checkpoint** của từng công đoạn; retry bước an toàn khi có lỗi tạm thời.
- **Compensation** có kiểm soát khi hủy; không tự xóa database chứa dữ liệu chỉ vì một bước sau đó thất bại.
- **Audit** các yêu cầu, policy, phê duyệt, kết quả và lý do thất bại.
- **Thời điểm hoàn tất** chỉ sau khi kiểm tra đúng đầu ra được cam kết.

## 5. Tiếp nhận service có sẵn: khác với tạo mới

Một tổ chức có thể có hàng trăm service tồn tại trước khi IDP được triển khai. Buộc tất cả chuyển CI/CD, runtime hoặc repository ngay mới được đăng ký sẽ làm catalog thiếu một phần lớn hệ thống đang vận hành.

Một luồng tiếp nhận phù hợp:

1. **Discover:** tìm service từ Git, Kubernetes/cloud inventory, CI/CD hoặc API registry.
2. **Resolve identity:** đối chiếu canonical ref, repo ID/path, workload/target, tên cũ và alias; tránh nhập trùng.
3. **Xác nhận owner:** người commit gần nhất hay team trực ca chỉ là bằng chứng tham khảo, không tự trở thành owner.
4. **Chuẩn hóa metadata:** mô tả, lifecycle, system, API, Resource, docs, runbook và liên kết triển khai.
5. **Đăng ký catalog:** dùng descriptor/SCM discovery/provider đúng cấu hình; kiểm tra entity và quan hệ.
6. **Chấm điểm độ sẵn sàng:** đánh dấu các guardrail chưa đạt, có owner và hạn cải thiện.
7. **Nâng cấp từng phần:** áp dụng template, CI security scan, SLO, policy, observability khi có kế hoạch phù hợp.

**Onboarding vào catalog không phải chứng nhận đã đạt mọi tiêu chí production readiness.** Legacy service đang chạy vẫn nên được tìm thấy với trạng thái chất lượng metadata rõ ràng, ngay cả khi cần khắc phục các thiếu sót.

## 6. Chuyển owner là thay đổi trách nhiệm có hệ quả thực thi

Chuyển `spec.owner` từ `group:default/checkout-team` sang `group:default/order-experience-team` là **một phần** của công việc, không phải toàn bộ.

Nếu nhóm mới không có quyền đọc repo, chạy pipeline, điều tra alert hoặc truy cập runbook, catalog chỉ hiển thị **ownership trên giấy**. Ngược lại, nếu nhóm cũ bị thu hồi quyền trước khi nhóm mới tiếp nhận, sự cố có thể không còn ai xử lý.

### 6.1. Ai cần tham gia?

| Vai trò | Trách nhiệm |
|---|---|
| **Outgoing owner** | Cung cấp ngữ cảnh, tình trạng, công việc tồn đọng và lịch bàn giao |
| **Incoming owner** | Xác nhận phạm vi trách nhiệm, năng lực hỗ trợ và nhận quyền cần thiết |
| **System owner/manager** | Giải quyết trường hợp tranh chấp hoặc không có owner rõ |
| **Platform team** | Quản lý workflow, catalog schema, access automation và xác minh đầu ra |
| **Security/IAM** | Đặt policy về quyền, secret, approval và thu hồi truy cập |
| **SRE/on-call owner** | Chuyển lịch trực, escalation và cảnh báo nếu có thay đổi |
| **Developer/requester** | Tạo yêu cầu, cung cấp lý do và kiểm tra kết quả được phép xem |

Không nên mặc định mọi transfer đều phải có một hội đồng phê duyệt lớn; với service ít rủi ro, nhóm nhận và chính sách tự động có thể đủ. Với service quan trọng, dữ liệu nhạy cảm hoặc quyền production, cần mức kiểm soát tương xứng.

### 6.2. Các điều kiện trước khi chuyển

- Canonical Component tồn tại và không đang bị tranh chấp identity.
- Incoming group tồn tại, active và có người được ủy quyền xác nhận nhận trách nhiệm.
- Requester có quyền đề xuất chuyển; thay đổi owner phải được authorized theo policy.
- Không có workflow xóa hoặc transfer khác đang chạy trên cùng entity nếu cơ chế xung đột không hỗ trợ.
- Có bản kiểm kê repository, pipeline, secrets ownership, tài nguyên, dashboard, SLO, runbook, on-call và API consumer.
- Quyền/phê duyệt quan trọng được cập nhật qua IAM, CI/CD hoặc hệ thống nguồn có thẩm quyền; catalog không tự cấp quyền chỉ nhờ sửa metadata.

### 6.3. Trình tự bàn giao ít gián đoạn

~~~mermaid
sequenceDiagram
    participant Req as Người yêu cầu
    participant IDP as IDP Workflow
    participant Old as Nhóm cũ
    participant New as Nhóm nhận
    participant IAM as IAM / Git / Deploy
    participant Cat as Catalog
    Req->>IDP: Đề nghị chuyển owner, lý do, entityRef
    IDP->>Cat: Xác minh identity và owner hiện hành
    IDP->>New: Yêu cầu xác nhận nhận trách nhiệm
    New-->>IDP: Đồng ý + checklist cần bàn giao
    IDP->>Old: Thông báo và đề nghị bàn giao
    Old-->>IDP: Tài liệu / lịch trực / tồn đọng
    IDP->>IAM: Cấp quyền mới theo policy
    IAM-->>IDP: Quyền nhóm nhận đã xác minh
    IDP->>Cat: Cập nhật owner tại nguồn chuẩn
    Cat-->>IDP: Ingest và ref mới resolve
    IDP->>IAM: Thu hồi quyền cũ theo kế hoạch
    IAM-->>IDP: Hoàn thành / cần xử lý
    IDP-->>Req: Trạng thái bàn giao, audit và link
~~~

**Trình tự trong sơ đồ là một ví dụ**, cần điều chỉnh theo chính sách an toàn. Một số quyền cũ chỉ nên thu hồi sau cửa sổ hỗ trợ chuyển tiếp, hoặc sau khi xác minh nhóm mới có đủ khả năng khôi phục sự cố. Khi một bước thất bại, workflow phải nói rõ quyền nào đang ở trạng thái trung gian và ai có quyền xử lý.

### 6.4. Checklist chuyển giao

| Hạng mục | Bằng chứng hoàn tất |
|---|---|
| Owner tiếp nhận | Incoming group active và chấp thuận được ghi audit |
| Repository | Nhóm mới có quyền cần thiết; CODEOWNERS/review rules được cập nhật phù hợp |
| CI/CD và GitOps | Quyền build/deploy đúng môi trường, account và policy |
| Secrets và IAM | Đầu mối quản lý/rotation rõ; không chuyển secret trực tiếp qua ticket |
| On-call và alert | Có schedule, escalation, kênh liên lạc phù hợp |
| Docs, runbook, SLO | Nhóm nhận đọc và xác nhận mức độ sẵn sàng |
| Tài nguyên và chi phí | Quota, resource ownership, cost attribution được xem lại nếu cần |
| API/consumer | Các đội phụ thuộc được thông báo khi trách nhiệm hỗ trợ thay đổi |
| Catalog record | Owner ref mới resolve; search và link hiển thị đúng |
| Hậu kiểm | Không còn quyền không cần thiết của nhóm cũ; ngoại lệ được ghi thời hạn |

**Không nên ghi toàn bộ quyền và bí mật vào metadata catalog.** Catalog liên kết tới nguồn có thẩm quyền và hiển thị mức hoàn tất hoặc policy status; IAM và hệ thống quản lý secret thực thi thay đổi thực sự.

### 6.5. Nếu owner cũ không còn tồn tại

Khi `old-checkout-team` đã giải thể, không thể đợi một approval không bao giờ đến. Cần quy trình **orphan ownership remediation**: steward/system owner được ủy quyền đề xuất người nhận; incoming group xác nhận; policy xác định ai có thể phê duyệt thay cho nhóm cũ; audit ghi rõ lý do sử dụng ngoại lệ.

Không tự gán tất cả service thiếu owner cho platform team. **Steward xử lý vấn đề** khác **owner chính của Component**; nếu chưa xác minh, trang catalog phải hiển thị rõ “Owner chưa xác nhận”.

## 7. Deprecation: công bố ngừng hỗ trợ trước khi ngừng phục vụ

**Deprecation** là tuyên bố rằng một service, API hoặc phiên bản **không còn được khuyến nghị cho tích hợp mới** và có lộ trình thay thế hoặc ngừng hỗ trợ. Nó không đồng nghĩa đã tắt mọi workload.

Đối với **checkout-public-api v1**, các bước thường gồm:

1. Xác định phạm vi cụ thể: API version, endpoint, Component hay toàn bộ system.
2. Tìm consumer được khai báo trong catalog và consumer được quan sát từ API gateway/telemetry nếu có.
3. Xác định replacement, đường migration, compatibility, mốc thông báo và hỗ trợ.
4. Gửi thông báo tới nhóm phụ thuộc; ghi quyết định và owner của kế hoạch.
5. Cập nhật docs/API registry, các thông báo deprecation và lifecycle metadata tương ứng.
6. Theo dõi migration, các dependency còn tồn tại và ngoại lệ cần gia hạn.
7. Chỉ chuyển sang ngừng hoạt động khi đạt điều kiện đã xác minh.

### 7.1. Có đường dẫn replacement

Một trang catalog của API cũ nên trả lời:

- Thay bằng API hoặc Component nào?
- Vẫn có quyền truy cập tới ngày nào, ở môi trường nào?
- Thông tin migration và ví dụ thay đổi contract nằm ở đâu?
- Consumer nào đã xác nhận chuyển, consumer nào còn bị chặn?
- Có trường hợp ngoại lệ nào và ai phê duyệt?

Không tự suy rằng mọi consumer đã chuyển chỉ vì không có trace trong vài ngày. Telemetry có sampling, batch jobs và những luồng ít được gọi; cần kết hợp khai báo, runtime, owner attestation và đánh giá theo cửa sổ đủ dài.

### 7.2. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| **AnnouncedAt** | Bắt đầu thông báo kế hoạch ngừng hỗ trợ |
| **DeprecatedAt** | Không khuyến nghị sử dụng mới, nhưng có thể vẫn hoạt động |
| **SunsetTargetAt** | Mốc dự kiến tắt chức năng/phiên bản, phụ thuộc điều kiện |
| **LastObservedUseAt** | Lần nguồn telemetry nhìn thấy usage; không tự chứng minh hết consumer |
| **RetiredAt** | Đã xác minh ngừng vận hành theo quy trình |
| **ArchivedAt** | Metadata chuyển sang trạng thái lưu trữ |
| **DeletionEligibleAt** | Có thể xem xét xóa nếu không vướng retention, legal hold, policy |

Những mốc trên là **trường quản trị minh họa của tổ chức**, không mặc định được mọi catalog hỗ trợ. Cần định nghĩa timezone, người có quyền chỉnh và bằng chứng cho mỗi mốc.

## 8. Archive: lưu tri thức, không mặc nhiên tắt hệ thống

**Archiving** là giữ lại bản ghi cho mục đích tra cứu hoặc tuân thủ sau khi service hoặc phiên bản không còn là lựa chọn sử dụng thường ngày. Một record archived có thể còn hữu ích để hiểu sự cố cũ, các dependency lịch sử hoặc lý do một API được thay thế.

Trong thực hành IDP, archive có thể gồm:

- Chuyển entity ra khỏi kết quả tìm kiếm mặc định của service đang hoạt động, nhưng có filter **“Bao gồm đã lưu trữ”**.
- Hiển thị banner về ngừng sử dụng, replacement và thời điểm xác minh.
- Đóng băng hoặc hạn chế các thao tác self-service không phù hợp (chẳng hạn không tạo deployment mới từ Component đã retire), nhưng vẫn cho xem dữ liệu theo quyền.
- Giữ owner/steward chịu trách nhiệm archive, link docs/ADR/runbook quan trọng và audit theo chính sách.
- Lưu những relationship phục vụ điều tra lịch sử, phân biệt chúng với dependency hiện hành.
- Ghi retention deadline, legal hold và các quy tắc khôi phục.

**Archive là trạng thái quản trị metadata của IDP, không phải nút “Archive” phổ quát có sẵn trong mọi bản cài Backstage.** Triển khai có thể dùng scorecard, annotation, entity processor riêng, archived entity store hoặc liên kết tới hệ thống lưu trữ.

### 8.1. Khi nào nên archive?

Ví dụ điều kiện có thể yêu cầu:

1. Owner xác nhận service hoặc phiên bản đã ngừng phục vụ theo mục tiêu đề ra.
2. Không còn deployment production thuộc phạm vi cần retire hoặc có ngoại lệ được chấp thuận.
3. Consumer và upstream/downstream dependency đã được xem xét, migration được ghi nhận.
4. Những dữ liệu cần lưu giữ theo audit, incident và compliance đã có nơi bảo quản phù hợp.
5. Tài nguyên vật lý/cloud được quản lý bởi quy trình riêng, không bị bỏ quên.
6. Có chỉ dẫn “đây là lịch sử” để người tìm kiếm không lựa chọn nhầm service đã ngừng.

Một service có thể bị gắn **deprecated** rất lâu mà chưa đủ điều kiện **archived** vì còn consumer production.

### 8.2. Archive khác giữ lại một bản sao cũ vô thời hạn

Metadata archived vẫn cần người chịu trách nhiệm, điều kiện truy cập và chính sách lưu giữ. Không nên lưu bí mật, token hoặc thông tin người dùng quá hạn vào bản archive chỉ vì “để lịch sử”.

Một số tài liệu/runbook có thể là đối tượng retention khác với dữ liệu vận hành hay dữ liệu cá nhân. Khi hết retention, việc xóa phải kiểm tra chính sách và legal hold; không dùng một thời hạn cố định cho mọi trường.

## 9. “Xóa” có nhiều nghĩa: xác định chính xác thao tác

| Thao tác | Nó tác động tới đâu? | Điều không tự xảy ra |
|---|---|---|
| **Ẩn khỏi tìm kiếm mặc định** | Search/UI view của catalog | Không xóa entity, repo hay runtime |
| **Đánh dấu archived** | Metadata quản trị vòng đời | Không tắt workload hoặc xóa tài nguyên |
| **Unregister catalog source/location** | Hệ thống ingest không còn đọc descriptor từ nguồn đó | Không bảo đảm mọi bản ghi đều biến mất ngay; còn tùy provider và nguồn khác |
| **Remove entity khỏi catalog** | Entity/quan hệ trong data store hoặc qua quá trình ingestion | Không xóa CI/CD, SCM, database, cloud resource |
| **Delete/retire source descriptor** | Git/registry nguồn của metadata | Không bảo đảm entity biến mất nếu provider khác vẫn tạo cùng ref |
| **Delete repository** | SCM repository, theo policy SCM | Không mặc nhiên xóa workload hoặc resource đã provision |
| **Decommission deployment** | CI/CD/GitOps/Kubernetes hoặc cloud platform | Không tự xóa catalog record hoặc dữ liệu cần retention |
| **Deprovision resource** | Database, queue, bucket, VM, cloud account, v.v. | Không đồng nghĩa đã xử lý backup, dữ liệu, consumer hay audit |

Sự khác biệt này quan trọng: yêu cầu “xóa checkout-api khỏi catalog” không có nghĩa “xóa tất cả dữ liệu đơn hàng”. Workflow cần **tên thao tác cụ thể**, mô tả phạm vi và cảnh báo khi có nguy cơ tác động dữ liệu.

### 9.1. Soft delete, tombstone và hard delete

- **Soft delete:** ẩn hoặc đánh dấu bản ghi không còn Active; có thể khôi phục theo policy.
- **Tombstone:** giữ dấu vết tối thiểu rằng canonical ref từng tồn tại, ai retire và ID mới/redirect nếu có. Không được chứa dữ liệu đã hết quyền lưu giữ.
- **Hard delete:** loại bỏ bản ghi khỏi nơi lưu đang dùng theo quy tắc retention; cần kiểm tra backup, cache, search index và nguồn đồng bộ theo phạm vi mà tổ chức kiểm soát.

Không phải software catalog nào cũng hỗ trợ cả ba ở mức API. Nếu một entity được tạo bởi provider, xóa bản ghi cache trực tiếp có thể khiến nó **được tạo lại ở lần sync tiếp theo**. Phải xử lý tại **nguồn có thẩm quyền hoặc provider registration**.

### 9.2. Một yêu cầu xóa không có nghĩa xóa ngay

Nếu một service vẫn được API consumer dùng, hoặc database chưa được di chuyển, yêu cầu có thể chuyển thành `BLOCKED_BY_DEPENDENTS` hoặc `NEEDS_REVIEW` và hiển thị các bước bắt buộc. Điều này tốt hơn việc ẩn service rồi để consumer mất đầu mối.

Với metadata đã archived và không còn ràng buộc, quy trình có thể cho phép unregister/deletion có audit. Nếu có legal hold hoặc yêu cầu lưu giữ, cần giữ phần dữ liệu thuộc phạm vi bắt buộc và từ chối hard delete khi không có thẩm quyền.

## 10. Pre-delete checklist: kiểm tra trước khi loại mục catalog

Một checklist tối thiểu cho Component production:

| Câu hỏi | Nguồn kiểm tra | Nếu chưa đạt |
|---|---|---|
| Yêu cầu đúng canonical ref và phạm vi? | Catalog identity, source mapping | Chặn thao tác nếu identity mơ hồ |
| Người yêu cầu và người phê duyệt có quyền? | IAM, workflow policy | Chờ approval/ủy quyền |
| Đã thông báo owner và nhóm liên quan? | Group directory, audit workflow | Chờ xác nhận hoặc điều phối |
| Có API consumer hoặc dependents còn hoạt động? | Catalog graph + API gateway/telemetry + owner review | Chặn/hẹn kế hoạch migration |
| Có deployment ở dev/staging/production hoặc nhiều region? | GitOps, CI/CD, Kubernetes/cloud inventory | Không coi đã retire |
| Tài nguyên hoặc dữ liệu nào còn tồn tại? | IaC, cloud, database inventory, backup catalog | Có kế hoạch deprovision/retention riêng |
| Có change/incident/contract cần lưu không? | CMDB/ITSM, audit, compliance | Xác định retention và legal hold |
| Có link/reference đi vào entity? | Graph, docs, URL bookmarks, automation configs | Tạo redirect hoặc cập nhật refs trước |
| Source descriptor/provider nào còn khai báo entity? | Git, catalog location, discovery providers | Ngăn entity tự xuất hiện lại |
| Cần đường khôi phục nào? | Archive snapshot, backups/retention, runbook | Lập phương án restore/rollback |
| Trạng thái nguồn có mới và đầy đủ không? | Provenance, connector health, snapshot completeness | Hoãn khi không chắc entity đã ngừng chạy |

Với `API` và `Resource`, điều kiện cần điều chỉnh theo loại: API cần kiểm tra consumer/version và lộ trình deprecation; Resource database cần kiểm tra dữ liệu, backup, chính sách retention và mọi service còn phụ thuộc.

**Đồ thị quan hệ khai báo chỉ cung cấp danh sách ứng viên**: thiếu một cạnh không chứng minh không còn consumer. Khi tác động lớn, đối chiếu thêm runtime và nguồn chuyên trách, chú ý job định kỳ, batch và traffic hiếm xuất hiện.

### 10.1. Thứ tự retire/deprovision và unregister

Với một service ngừng hoạt động chủ động, một quy trình thường là:

1. Công bố deprecation và replacement.
2. Chuyển consumer và xác minh giảm usage theo điều kiện.
3. Xác nhận phạm vi môi trường và lịch decommission.
4. Tắt/thu hồi deployment theo công cụ thực thi có quyền, duy trì rollback trong thời hạn phù hợp.
5. Quản lý tài nguyên, dữ liệu, backup và secret theo policy riêng; có thể không xóa ngay khi tắt app.
6. Đánh dấu archived trong catalog, giữ runbook, owner/steward và audit cần thiết.
7. Sau thời gian lưu giữ và khi không còn ref/ràng buộc, unregister/remove metadata theo nguồn.

**Thứ tự có thể khác** với service có rủi ro bảo mật hoặc yêu cầu pháp lý khẩn cấp; policy và người có thẩm quyền quyết định. Nhưng không nên xóa ngữ cảnh catalog quá sớm khiến operator mất thông tin khi chính việc decommission còn đang diễn ra.

## 11. Mô hình dữ liệu minh họa: khai báo và governance tách biệt

Một Component có thể được mô tả bằng định dạng Backstage thông thường:

~~~yaml
# catalog-info.yaml (ví dụ theo mô hình Backstage)
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Xác nhận giỏ hàng và tạo đơn
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
  links:
    - url: https://example.org/docs/checkout-api
      title: Tài liệu kỹ thuật
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

Sau khi owner chấp thuận kế hoạch ngừng hỗ trợ, nhóm có thể sửa lifecycle theo taxonomy của tổ chức:

~~~yaml
spec:
  type: service
  lifecycle: deprecated
  owner: group:default/order-experience-team
  system: commerce
~~~

Đoạn thứ hai **chỉ minh họa phần `spec` được thay đổi trong descriptor hiện có**, không phải file catalog đầy đủ để đăng ký độc lập. Việc cập nhật `spec.owner` phải đi kèm quy trình nhận trách nhiệm, không phải một edit tự phát.

### 11.1. Lưu governance ở hợp đồng riêng

Nếu tổ chức cần quản lý lifecycle workflow, có thể thiết kế một bản ghi nội bộ:

~~~json
{
  "entityRef": "component:default/checkout-api",
  "governance": {
    "catalogRecordState": "DEPRECATING",
    "operationId": "lifecycle-op-2041",
    "currentOwner": "group:default/order-experience-team",
    "replacementRef": "component:default/checkout-v2",
    "announcedAt": "2026-11-01T09:00:00Z",
    "sunsetTargetAt": "2027-02-01T00:00:00Z",
    "retentionClass": "engineering-audit",
    "approvedBy": [
      "group:default/order-experience-team"
    ],
    "sourceRevision": "git-commit-abc123",
    "lastVerifiedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

**Đây là JSON API/data contract giả định do platform team tự thiết kế**, không phải trường hay endpoint mặc định của Backstage. Các giá trị thời gian và nhóm chỉ phục vụ minh họa. Khi dùng thật, retention class phải ánh xạ tới chính sách có thẩm quyền; thuộc tính approval cần lưu bằng chứng xác thực, không chỉ chuỗi tên nhóm.

### 11.2. Ví dụ self-service API để đề nghị chuyển owner

~~~http
POST /platform/v1/catalog/lifecycle-operations
Authorization: Bearer <access-token>
Idempotency-Key: <unique-request-id>
Content-Type: application/json

{
  "entityRef": "component:default/checkout-api",
  "operation": "TRANSFER_OWNER",
  "parameters": {
    "fromOwner": "group:default/checkout-team",
    "toOwner": "group:default/order-experience-team",
    "reason": "Bàn giao năng lực checkout cho nhóm Order Experience"
  },
  "expectedEntityRevision": "git-commit-abc123"
}
~~~

Đây cũng là **endpoint minh họa của IDP**, không phải API chuẩn có sẵn. Backend có thể trả `202 Accepted` cùng `operationId` cho quy trình bất đồng bộ. Nó phải:

- Xác thực requester và quyền đề xuất/chuyển owner.
- Xác minh expected revision để tránh áp thay đổi trên dữ liệu đã được người khác cập nhật.
- Áp policy approval; incoming group xác nhận.
- Điều phối quyền Git/IAM/deploy/on-call theo workflow riêng.
- Cập nhật đúng nguồn descriptor và kiểm tra ingestion/ref.
- Báo lỗi có mã và hướng khắc phục; không báo thành công khi còn bước quan trọng chưa hoàn tất.

Không gửi secret, token production hay mật khẩu qua API quản lý lifecycle hoặc lưu chúng trong issue/audit log.

## 12. Kiến trúc điều phối và các ranh giới chịu trách nhiệm

~~~mermaid
flowchart TD
    UI["Developer Portal / Self-service UI"] --> WF["Lifecycle Workflow API"]
    WF --> AU["AuthN/AuthZ + Policy + Approval"]
    AU --> ST["Operation store / Audit / Idempotency"]
    ST --> G["Git descriptor / SCM"]
    ST --> ID["Group directory / IAM"]
    ST --> CD["CI/CD / GitOps / Provisioning"]
    ST --> IT["ITSM / CMDB / Retention registry"]
    G --> ING["Catalog ingestion & reconciliation"]
    ID --> ING
    CD --> ING
    ING --> CA["Software catalog / Search index"]
    CA --> UI
    CD --> OBS["Runtime observations / Health"]
    OBS --> UI
~~~

Sơ đồ là **một kiến trúc đề xuất**, không nói rằng mọi hệ thống phải được triển khai thành các service riêng hay mọi nguồn đều viết dữ liệu vào catalog. Các trách nhiệm nên tách rõ:

| Thành phần | Chịu trách nhiệm |
|---|---|
| **Portal** | Người dùng chọn hành động, xem điều kiện, tiến độ và nơi sửa lỗi |
| **Lifecycle workflow engine** | Điều phối các bước, checkpoint, retry/compensation và trạng thái yêu cầu |
| **Policy/approval** | Xác định ai được đăng ký, chuyển, archive hoặc xóa đối tượng nào |
| **SCM/source metadata** | Nguồn chuẩn của descriptor, repo, docs và các thay đổi được review |
| **Identity/IAM** | Group active, quyền repository/deploy và các access grant |
| **Deployment/provisioning** | Thao tác hạ tầng thực tế, health và cleanup theo policy |
| **CMDB/ITSM/retention** | CI, change record, business impact và chính sách lưu giữ nếu tổ chức dùng |
| **Catalog ingestion/graph/search** | Đọc nguồn, chuẩn hóa entity, tạo quan hệ và lập chỉ mục |
| **Audit/observability** | Ai yêu cầu gì, bước nào hoàn tất, lỗi ở đâu và bằng chứng nào được dùng |

### 12.1. Đừng biến catalog thành hệ thống thực thi thiếu kiểm soát

Catalog chủ yếu trả lời “cái gì đang tồn tại, ai chịu trách nhiệm và thông tin ở đâu”. Một nút **“Delete”** xuất hiện trên portal không được tự thực hiện `kubectl delete`, xóa database hoặc xóa repo với quyền quản trị chung.

Mỗi backend thực thi phải kiểm tra quyền tại thời điểm hành động, loại tài nguyên, môi trường, quota và policy. Với thao tác phá hủy, cần bảo vệ khỏi nhầm mục tiêu bằng canonical ID, target ID và cơ chế approval tương xứng.

### 12.2. Một hoạt động dài có thể thất bại từng phần

Ví dụ yêu cầu transfer đã cập nhật owner trong Git nhưng bước chuyển on-call thất bại. Nếu trả `SUCCEEDED`, người dùng tin rằng bàn giao hoàn tất trong khi vẫn có rủi ro vận hành.

Nên ghi:

- Từng bước `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `WAITING_FOR_APPROVAL`, hoặc `MANUAL_ACTION_REQUIRED`.
- Operation ID, target entity revision, nguồn và kết quả kiểm tra.
- Tài nguyên/quyền nào đã thay đổi; phần nào còn phải xác minh.
- Người có thể retry, hủy hoặc hoàn tất thủ công.
- Trạng thái cuối `SUCCEEDED` chỉ sau khi các điều kiện chấp nhận của thao tác đạt.

## 13. Các tình huống góc cạnh cần thiết kế trước

### 13.1. Repo bị xóa nhưng workload production vẫn chạy

SCM discovery không tìm thấy descriptor nữa. **Đừng tự xem service đã ngừng hoạt động.** Có thể repo bị đổi tên, permission lỗi hoặc Git API trả snapshot không đầy đủ.

Hướng xử lý: đánh dấu `source_missing/needs_review` trong chất lượng metadata, giữ thông tin catalog gần nhất với dấu thời gian phù hợp, đối chiếu runtime, hỏi owner và khôi phục link/source khi cần.

### 13.2. Group owner bị vô hiệu hóa khi đang chuyển giao

Directory báo owner cũ inactive trước khi nhóm mới chấp thuận. Không âm thầm thay owner bằng platform team; dùng steward/system owner được policy ủy quyền để điều phối. Hiển thị rõ owner chưa xác nhận, trạng thái transfer và người xử lý tạm thời.

### 13.3. API đã deprecated nhưng vẫn có consumer production

Không chuyển ngay sang Archived hoặc xóa API entity. Ghi rõ replacement, hỗ trợ migration, owner consumer và dữ liệu usage. Một số consumer batch có thể không xuất hiện trong telemetry ngắn hạn; cần xác minh với đội liên quan.

### 13.4. Hai provider cùng đăng ký một entity

Xóa descriptor ở một repo không bảo đảm entity mất nếu provider thứ hai tiếp tục cấp cùng canonical ref. Cần liệt kê nguồn đang sở hữu entity, xác định authority và hợp nhất/loại nguồn trùng an toàn. Không xử lý duplicate bằng cách xóa record đang dùng mà chưa xem các relation riêng.

### 13.5. Recreate service với tên đã retire

Một nhóm muốn tạo service mới dùng tên `checkout-api` đã archived. Có thể xảy ra **identity reuse** gây nhầm các link cũ, API consumer và audit. Nên kiểm tra tombstone/alias và áp chính sách:

- Nếu là **khôi phục cùng service**, thực hiện quy trình restore, tái xác minh owner, docs, permissions và target.
- Nếu là **service khác với ranh giới mới**, dùng identity mới hoặc namespace được phê duyệt; tránh chiếm lại canonical ID cũ một cách tùy tiện.

### 13.6. Full scan trả thiếu dữ liệu

Một connector chỉ đọc được 60% repository do API rate limit. Không được coi 40% vắng mặt là xóa và chuyển hàng loạt entity sang Removed. Chỉ áp quy tắc phát hiện deletion sau khi snapshot hoàn chỉnh và các điều kiện nguồn, grace period được thỏa.

### 13.7. Service được tắt nhưng dữ liệu cần lưu giữ

Decommission workload có thể hoàn tất, trong khi database chứa dữ liệu hợp đồng hoặc bản ghi audit cần giữ. Catalog có thể Archive và liên kết tới retention record; không khởi động hard delete tài nguyên từ thao tác “xóa mục catalog”. Quy trình dữ liệu phải xử lý backup, bản sao, quyền truy cập, retention và legal hold theo chính sách riêng.

### 13.8. Đã xóa metadata nhưng search vẫn trả kết quả

Catalog store, ingestion và search index có thể **eventually consistent**. Sau unregister, phải xác minh nguồn không tái sinh entity, index đã cập nhật, cache đã làm mới và redirect/bookmark có hành vi đúng. Không chỉ dựa trên response thành công từ một API để báo “đã xóa hoàn tất”.

## 14. Chính sách bảo mật, tuân thủ và khả năng kiểm toán

### 14.1. Phân quyền theo hành động, môi trường và mức độ ảnh hưởng

| Hành động | Quyền/kiểm tra tối thiểu |
|---|---|
| Đăng ký service | Requester có quyền tạo dưới owner/system; ID hợp lệ |
| Sửa description/docs | Được phép sửa metadata tại nguồn, qua review phù hợp |
| Chuyển owner | Incoming owner xác nhận; policy quyết định approver và access handover |
| Deprecate API | Owner có quyền; xem consumer, replacement và thời gian thông báo |
| Archive Component | Được phê duyệt trong phạm vi phù hợp; xác minh retirement/retention |
| Unregister/delete metadata | Đúng source/identity, không vi phạm retention và phụ thuộc |
| Decommission production | Quyền runtime và change policy riêng, có kế hoạch phục hồi |
| Xóa resource chứa dữ liệu | Kiểm tra quyền hạ tầng, backup, data retention, legal hold, consumers |

Quyền **xem catalog** khác quyền **sửa owner**, khác quyền **deploy** và khác quyền **xóa database**. Các guardrail quan trọng phải đặt ở backend, không chỉ ẩn nút trên giao diện.

### 14.2. Audit cần trả lời những gì?

Một bản ghi audit hữu ích gồm:

1. **Ai** yêu cầu, phê duyệt, từ chối hoặc thực thi (principal/service account).
2. **Làm gì** với entity ref nào, target và nguồn nào.
3. **Trước/sau** đối với các field quan trọng, không lộ secret.
4. **Khi nào** và theo policy phiên bản nào.
5. **Bằng chứng** như owner attestation, CI result, source revision, kiểm tra dependency.
6. **Operation ID** và trạng thái từng bước.
7. **Lý do/ngoại lệ**, thời hạn và người chịu trách nhiệm.

Không đẩy token, secret hoặc dữ liệu cá nhân nhạy cảm vào log. Quyền xem audit và thời hạn lưu giữ phải do chính sách của tổ chức xác định.

### 14.3. Retention và quyền xóa

Yêu cầu lưu giữ có thể đến từ chính sách kỹ thuật, hợp đồng, pháp lý, quản trị dữ liệu hoặc điều tra sự cố. Không có một khoảng thời gian retention phù hợp cho mọi tổ chức hoặc mọi loại record.

Với yêu cầu xóa, cần xem xét:

- Metadata active/archive đang nằm ở đâu, nguồn SCM nào chứa phiên bản cũ?
- Search index, cache, backup, audit có cần xóa hoặc giữ theo chính sách nào?
- Có legal hold, regulatory retention hoặc incident đang mở không?
- Người yêu cầu có đúng thẩm quyền không?
- Có thể khôi phục dữ liệu nếu xóa nhầm không; và dữ liệu nào không nên khôi phục sau khi xóa theo yêu cầu hợp lệ?

**Không dùng tombstone chứa dữ liệu nhạy cảm để né một chính sách xóa.** Nếu cần ngăn tái sử dụng ID, giữ một dấu vết tối thiểu được phép lưu và được đánh giá quyền truy cập.

## 15. Vận hành vòng đời và đo trải nghiệm developer

IDP là sản phẩm nội bộ; không nên chỉ đếm số API call thành công hay số Component đã xóa. Cần kết hợp chất lượng quy trình, an toàn thao tác và kết quả người dùng.

| Chỉ số | Cách đo đề xuất | Câu hỏi phục vụ |
|---|---|---|
| **Registration time-to-ready** | Trung vị từ yêu cầu hợp lệ đến entity tra cứu được với owner/ref tối thiểu | Developer tự tạo service nhanh không? |
| **Self-service completion rate** | Yêu cầu đăng ký/transfer hoàn thành không cần platform can thiệp / tổng yêu cầu hợp lệ tương ứng | Workflow có thực sự self-service? |
| **Ownership transfer lead time** | Từ đề nghị đến khi nhóm nhận, quyền và catalog đều xác minh xong | Bàn giao có bị tắc nghẽn? |
| **Owner validity coverage** | Component có owner group active và đã xác nhận / tổng Component phải có owner | Catalog có đầu mối đáng tin? |
| **Stale/orphan issue backlog** | Số entity/ref thiếu nguồn, trùng hoặc owner không hợp lệ theo độ tuổi | Nợ quản trị có được xử lý? |
| **Deprecation migration completion** | Consumer đã được xác minh chuyển / tổng consumer cần chuyển | Có thể retire an toàn? |
| **Deletion request safety** | Tỷ lệ yêu cầu destructive được kiểm tra toàn bộ điều kiện bắt buộc trước khi thực thi | Guardrail có hoạt động? |
| **Unintended recreation rate** | Entity đã remove nhưng xuất hiện lại trái ý muốn / tổng removal | Nguồn ingestion có được quản lý? |
| **Dangling reference rate** | Inbound/outbound ref không resolve được / tổng ref trong phạm vi | Merge/archive/delete có làm hỏng graph? |
| **Time to find historical owner** | Thời gian xác định owner/steward của service archived | Lịch sử có hữu ích khi cần điều tra? |
| **Workflow failure recovery time** | Thời gian từ FAILED đến khi retry/compensation hoặc bàn giao thủ công hoàn tất | Vận hành có bền vững? |
| **Developer task success** | Người dùng hoàn thành đúng tác vụ đăng ký, chuyển owner, tìm bản archived trong bài thử | Trải nghiệm thực tế ra sao? |

### 15.1. Ví dụ tính tỷ lệ hoàn thành transfer

Giả sử trong một quý có **40 yêu cầu chuyển owner hợp lệ**, trong đó:

- **28 yêu cầu** hoàn tất đầy đủ với xác nhận incoming team, quyền truy cập, catalog update và hậu kiểm mà không cần platform can thiệp thủ công.
- **7 yêu cầu** hoàn tất nhưng cần platform team hỗ trợ.
- **5 yêu cầu** còn chờ hoặc thất bại.

Khi đó:

~~~text
Self-service transfer completion = 28 / 40 × 100% = 70%
Total completed transfer = (28 + 7) / 40 × 100% = 87.5%
~~~

Hai tỷ lệ trả lời hai câu hỏi khác nhau. Không tính một yêu cầu chỉ mới đổi `spec.owner` là hoàn tất nếu quyền production hoặc lịch trực vẫn chưa bàn giao theo tiêu chí.

### 15.2. Đừng tối ưu một chỉ số gây tác dụng ngược

- **Xóa nhiều entity** không đồng nghĩa catalog sạch hơn nếu đã xóa nhầm service vẫn chạy.
- **Transfer nhanh** không có nghĩa an toàn nếu bỏ qua incoming owner attestation và quyền on-call.
- **Registration nhiều** có thể che lấp duplicate hoặc owner không hợp lệ.
- **Không có deletion lỗi** có thể là do hệ thống không kiểm tra hậu quả sau xóa.

Đặt KPI chất lượng và an toàn cạnh KPI tốc độ. Với quy trình nhiều rủi ro, chậm để xác minh một dependency production có thể là hành vi phù hợp hơn tự động làm nhanh mà sai.

## 16. Runbook cho ba tình huống

### 16.1. Trùng dịch vụ khi đăng ký mới

**Tình huống:** developer tạo `checkout-api` từ template nhưng catalog đã có `component:default/checkout-api`.

**Cách xử lý:**

1. Dừng tạo thêm nguồn nếu kiểm tra trước phát hiện canonical ID trùng.
2. Hiển thị entity hiện có theo đúng quyền của requester; không tiết lộ metadata mà người dùng không được phép xem.
3. Cho lựa chọn hợp lệ: mở entity, đề nghị onboarding bổ sung, restore nếu chính là service đã archived, hoặc chọn identity mới.
4. Nếu race condition khiến hai yêu cầu cùng qua validation, backend dùng unique constraint, idempotency key hoặc reservation cơ chế tương đương.
5. Nếu có tài nguyên đã tạo dở, dùng checkpoint để reconcile; không tự cleanup dữ liệu có thể đã được sử dụng.

**Không làm:** tạo `checkout-api-2` tự động mà không có ý nghĩa kiến trúc hoặc owner chấp thuận.

### 16.2. Chuyển owner khi team cũ giải thể

**Tình huống:** descriptor còn `old-checkout-team`, directory cho biết group đã inactive.

**Cách xử lý:**

1. Đánh dấu owner cần xác minh, không tuyên bố đang có owner hợp lệ.
2. Thu thập CODEOWNERS, lịch sử repo, on-call, system steward và người quản lý đã được ủy quyền.
3. Đề nghị incoming group nhận trách nhiệm, có checklist repo, IAM, secrets ownership, deployment và runbook.
4. Nếu outgoing approval bất khả thi, áp chính sách exception qua system owner/security phù hợp.
5. Cấp và xác minh quyền mới; cập nhật owner ở nguồn chuẩn, kiểm tra ingestion và search.
6. Thu hồi quyền cũ an toàn, lưu audit và đóng issue sau hậu kiểm.

**Không làm:** coi người commit gần nhất hoặc platform team mặc nhiên là owner mới.

### 16.3. Yêu cầu xóa Component vẫn có deployment

**Tình huống:** team đề nghị xóa `checkout-api` khỏi catalog vì “không dùng nữa”, nhưng GitOps còn application ở production.

**Cách xử lý:**

1. Chuyển yêu cầu về `NEEDS_REVIEW`; hiển thị đúng application, cluster, environment và timestamp.
2. Kiểm tra quan hệ consumer/API, usage, dữ liệu và bản ghi tài nguyên. Không suy kết luận chỉ từ một nguồn đang stale.
3. Xác nhận kế hoạch deprecation/migration và điều kiện ngừng vận hành.
4. Để nhóm có quyền thực thi decommission theo workflow riêng; xác minh trạng thái runtime sau thực thi.
5. Archive metadata và xử lý retention; khi đủ điều kiện, unregister tại nguồn catalog được quản lý.
6. Xác minh entity không bị provider khác tạo lại, các ref quan trọng được điều hướng hoặc cập nhật, audit còn đầy đủ.

**Không làm:** xem “Remove from catalog” là tương đương “xóa sạch ứng dụng, database và dữ liệu sản xuất”.

## 17. Lộ trình triển khai cho platform team

1. **Chốt định danh và taxonomy:** canonical ref, loại entity, owner group, lifecycle khai báo và mô hình source mapping.
2. **Chọn hai use case đầu tiên:** tạo service mới qua template và chuyển owner của service hiện hữu.
3. **Xây state machine vận hành:** request, validation, approval, execution, verification, failed/retryable, archived/removal theo chính sách.
4. **Thiết kế policy và field ownership:** ai có quyền thay đổi, nguồn nào giữ dữ liệu chuẩn, kiểm tra nào chặn và kiểm tra nào cảnh báo.
5. **Thêm API với idempotency và audit:** operation ID, expected revision, checkpoint và lỗi rõ nguyên nhân.
6. **Tích hợp directory, SCM và deployment:** xác minh owner, repo, relation và workload trước các thay đổi quan trọng.
7. **Triển khai deprecation/archive trước delete:** làm rõ replacement, consumer migration, retention và khả năng khôi phục.
8. **Xây checklist removal và decommission riêng:** xác nhận runtime, dữ liệu, legal hold, refs, index và provider sources.
9. **Chạy pilot với một system:** đo registration time, transfer lead time, task success và tỷ lệ lỗi hậu kiểm.
10. **Mở rộng dần:** bổ sung Resource/API lifecycle, nhiều runtime, CMDB/ITSM nếu tổ chức cần và cải tiến self-service từ phản hồi.

Đội platform sở hữu **trải nghiệm và cơ chế vòng đời**, không thể thay trách nhiệm service owner hay đội quản lý dữ liệu. Một workflow tốt cần giải thích rõ phần việc thuộc người dùng, nhóm nhận trách nhiệm và hệ thống thực thi.

## 18. Bài tập tình huống

**Bối cảnh:** tổ chức có 75 Component production và 20 Component experimental. Nhóm Commerce đổi tên và tách thành Checkout và Pricing. Một API checkout v1 sắp bị ngừng hỗ trợ; hai consumer production đã migration nhưng một batch job chạy hằng tuần chưa được xác nhận. Repository checkout-api đang được chuyển vào monorepo mới, workload production còn chạy ở hai region. Platform team nhận ba yêu cầu:

- Đăng ký `pricing-worker` mới bằng template nhưng tên đã tồn tại trong catalog do legacy import.
- Chuyển owner `checkout-api` từ `commerce-team` sang `checkout-team`.
- “Xóa checkout-public-api-v1 và checkout-api cũ khỏi catalog” trước ngày triển khai phiên bản mới.

**Yêu cầu:**

1. Phân biệt những bước thuộc **registration**, **ownership transfer**, **deprecation**, **archival**, **catalog removal** và **decommission**.
2. Với pricing-worker, nêu các bằng chứng để xác định record có sẵn là cùng Component logic, một service khác hay một alias cũ; giải thích vì sao không được ghi đè.
3. Với checkout-api, thiết kế approval và checklist bàn giao giữa hai team, bao gồm repo, CI/CD, IAM, on-call, docs và audit.
4. Với API v1, xác định điều kiện cần để sunset; giải thích vì sao batch job ít traffic không được tự coi là đã migration.
5. Xác định dữ liệu nào cần giữ trong catalog/archive khi deployment production vẫn còn ở hai region.
6. Nêu các nguồn cần kiểm tra trước khi unregister: Git provider, directory, API registry, GitOps/Kubernetes, consumer graph và retention.
7. Phác thảo state machine hoặc workflow API cho một trong ba yêu cầu, kèm idempotency và xử lý thất bại từng phần.
8. Chọn ít nhất ba KPI về an toàn/chất lượng dữ liệu và hai KPI về trải nghiệm developer.

**Gợi ý hướng giải:**

- Với pricing-worker, tra canonical ref, repo stable ID/module path, mapping deployment và owner; record cùng tên chưa chứng minh trùng. Nếu là legacy service hiện hữu, dùng onboarding/reconciliation thay vì tạo mới; nếu là service mới khác nghĩa, chọn ID mới theo taxonomy.
- Với owner transfer, incoming group phải nhận trách nhiệm và quyền thực thi được kiểm chứng, sau đó cập nhật source descriptor, ref và audit; CODEOWNERS/on-call chỉ hỗ trợ xác minh.
- Với API v1, giữ status deprecating và đường migration đến khi owner xác nhận tất cả consumer, bao gồm batch chạy theo tuần, đã xử lý; telemetry vắng trong vài ngày không đủ kết luận.
- Với checkout-api production đa region, không ẩn/xóa ngay catalog; runtime có thể còn chạy và cần owner, runbook để xử lý sự cố.
- Unregister catalog phải xem nguồn provider, refs, retention và index; decommission app/database là workflow riêng, được kiểm tra quyền.
- KPI có thể gồm dangling-reference rate, owner validity, unintended recreation, transfer lead time, time-to-ready và task success.

## 19. Câu hỏi tự kiểm tra

1. Vì sao `spec.lifecycle: deprecated` không đồng nghĩa entity đã bị xóa hoặc workload đã dừng?
2. Một service có thể được đăng ký vào catalog trước khi deploy không? Khi nào workflow nên báo READY?
3. Tại sao đổi repository URL không tự động đòi đổi canonical Component ref?
4. Điều gì cần làm nếu một service legacy có owner ref trỏ tới Group đã bị disable?
5. Vai trò của incoming owner attestation khác gì việc sửa `spec.owner` trong Git?
6. Với ownership transfer, tại sao phải quan tâm quyền IAM và on-call ngoài catalog metadata?
7. Khi API bị deprecated, tại sao không thể dựa duy nhất vào việc không có trace để kết luận hết consumer?
8. Archive và hard delete khác nhau thế nào về khả năng tra cứu, retention và khôi phục?
9. Xóa file `catalog-info.yaml` có bảo đảm entity mất khỏi catalog không? Vì sao?
10. Xóa entity khỏi software catalog có xóa database production không?
11. Vì sao full scan thiếu dữ liệu không phải bằng chứng một service đã retire?
12. Khi re-register một canonical ID từng bị retire, cần kiểm tra những gì?
13. Độ mới của status GitOps ảnh hưởng thế nào đến quyết định cho phép xóa mục catalog?
14. Tại sao nên tách workflow state, component lifecycle và runtime health?
15. Với một yêu cầu chuyển owner thất bại sau khi đã cấp quyền Git, làm thế nào báo trạng thái và khôi phục an toàn?
16. Những bằng chứng tối thiểu nào cần lưu cho audit của một yêu cầu xóa metadata?
17. Tỷ lệ transfer được đánh dấu thành công cao có thể che giấu vấn đề gì?
18. Làm sao một IDP vừa hỗ trợ developer tự phục vụ vừa bảo đảm các thao tác phá hủy được kiểm soát?

## Kết luận

Quản lý vòng đời software catalog không dừng ở việc tạo và xóa một dòng metadata. Nó đòi hỏi **định danh ổn định, nguồn dữ liệu rõ ràng, ownership thực sự được bàn giao, lộ trình deprecation, lưu trữ có chính sách và quy trình loại bỏ an toàn**. Một Component đã archived vẫn có thể chứa tri thức cần thiết cho lịch sử và vận hành; ngược lại, xóa metadata chưa bao giờ tự chứng minh deployment hay dữ liệu hạ tầng đã được decommission.

Trong **Internal Developer Platform**, các quy trình này phải kết nối với **template, self-service API, service catalog, cấp tài nguyên, golden path, guardrail và vận hành**. Một trải nghiệm tốt giúp developer thực hiện đúng hành động, thấy rõ tiến độ và nguyên nhân bị chặn; đồng thời bảo đảm mỗi bước thay đổi trách nhiệm hoặc xóa bỏ có bằng chứng, quyền phù hợp và khả năng kiểm chứng sau thực thi.
