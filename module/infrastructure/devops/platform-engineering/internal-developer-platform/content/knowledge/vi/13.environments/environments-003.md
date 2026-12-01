# Tạo môi trường xem trước cho đề xuất thay đổi khi có nhu cầu

Một nhóm phát triển đang xem xét pull request (PR) thay đổi quy trình đặt hàng. Người review không chỉ muốn đọc mã nguồn hay xem ảnh chụp màn hình: họ muốn mở một địa chỉ riêng, đi qua luồng đặt hàng thử, nhận xét ngay trên PR và biết chính xác bản mã nào đã được triển khai. Nếu phải gửi ticket cho đội hạ tầng để tạo namespace, database, cấu hình DNS và cấp quyền cho từng PR, phần lớn thời gian review sẽ bị mất trong phối hợp thủ công.

Giải pháp thường được gọi là **preview environment**, **review app** hoặc **ephemeral environment**: một môi trường triển khai tạm thời gắn với đề xuất thay đổi, cho phép kiểm chứng hành vi trước khi merge và có cơ chế thu hồi khi không còn cần. Nhưng nếu mọi PR đều tự động dựng môi trường đầy đủ mà không xét nhu cầu, tổ chức có thể tạo hàng trăm resource đắt tiền, triển khai mã chưa tin cậy với quyền quá rộng và để lại dữ liệu, DNS, volumes hay service accounts sau khi PR đóng.

Chủ đề **“Tạo môi trường xem trước cho đề xuất thay đổi khi có nhu cầu”** đặt trọng tâm vào ba yếu tố:

1. **Khi có nhu cầu:** preview được tạo theo sự kiện hoặc yêu cầu hợp lệ, có điều kiện rõ ràng; không nhất thiết tạo cho mọi PR.
2. **Có thể sử dụng và đáng tin:** người review nhận đúng artifact, endpoint, bộ dữ liệu kiểm thử, trạng thái và bằng chứng tương ứng với revision của PR.
3. **An toàn và có vòng đời:** profile cô lập, quyền, quota, dữ liệu, bảo vệ code chưa tin cậy, TTL, cleanup và đối soát được thực thi bởi nền tảng.

Đây là một năng lực của **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden paths**. **Service catalog, software templates, self-service API, CI/CD, guardrails, quan sát vận hành và đo trải nghiệm developer** cùng tạo ra một hành trình preview, thay vì chỉ là nút “Deploy PR”.

## 1. Preview environment là gì và không phải gì?

**Preview environment** là một môi trường có mục đích, owner, quyền truy cập, tài nguyên, dữ liệu và vòng đời gắn với một phiên bản đề xuất thay đổi. Nó thường tồn tại trong quá trình PR được xem xét, có thể tái sử dụng khi PR cập nhật, và được xóa theo yêu cầu, khi PR đóng hoặc khi hết hạn.

Một preview hoàn chỉnh có thể bao gồm:

- **Danh tính ổn định:** repository ID, PR ID, environment ID, owner team và revision đã triển khai.
- **Workload:** image hoặc artifact xác định bằng digest, cấu hình theo profile và trạng thái runtime.
- **Phụ thuộc:** database, queue, API giả lập, sandbox service và dữ liệu fixtures phù hợp.
- **Địa chỉ truy cập:** preview URL/DNS/TLS, xác thực và phân quyền người được xem.
- **Bằng chứng:** kết quả build/test, trạng thái rollout, logs, traces, smoke tests và link catalog.
- **Vòng đời:** TTL, giới hạn thời gian gia hạn, xóa khi không còn nhu cầu, audit và thu hồi quyền.

Không nhất thiết một PR phải có **một cluster riêng**, một database instance riêng hay mọi service phụ thuộc được sao chép. Độ cô lập và độ đầy đủ phải được lựa chọn theo rủi ro, mục tiêu kiểm thử và chi phí.

### Các khái niệm khác nhau

| Khái niệm | Ý nghĩa | Tại sao cần tách biệt |
| --- | --- | --- |
| **Pull request / merge request** | Đề xuất thay đổi vào nhánh mục tiêu. | Một PR có thể có nhiều commit/revisions và không phải PR nào cũng cần preview. |
| **Preview environment instance** | Ngữ cảnh chạy tạm thời cho một PR hoặc phiên review. | Có environment ID và lifecycle độc lập với từng build. |
| **Artifact** | Kết quả build cụ thể, tốt nhất có digest bất biến. | Cần xác định đúng mã được xem xét, không dựa vào tag mutable. |
| **Deployment/revision** | Một phiên triển khai artifact vào instance. | PR cập nhật có thể tạo rollout mới mà không tạo environment mới. |
| **Preview URL** | Điểm truy cập được cấp hoặc ánh xạ tới môi trường. | Có thể thay đổi routing mà không đổi identity môi trường. |
| **Review evidence** | Test result, health, logs và phiên bản đã kiểm chứng. | Người review cần biết URL hiện hiển thị bản nào, không chỉ “nó chạy”. |

**Preview không tương đương production.** Nó hỗ trợ review chức năng, giao diện, tích hợp và một phần kiểm chứng vận hành; không bảo đảm hiệu năng, bảo mật, khả năng mở rộng hoặc hành vi với dữ liệu thực giống production.

## 2. “Khi có nhu cầu” là quyết định sản phẩm, không chỉ tối ưu hạ tầng

Có ba cách kích hoạt thường gặp:

| Chiến lược | Cách hoạt động | Điểm mạnh | Đánh đổi |
| --- | --- | --- | --- |
| **Always-on per PR** | Mọi PR đủ điều kiện đều được tự tạo preview. | Phản hồi nhanh, trải nghiệm đơn giản. | Nhiều resource nhàn rỗi; chi phí và rủi ro tăng theo số PR. |
| **On-demand explicit** | Người có quyền gắn nhãn, ra lệnh qua chat/CLI hoặc bấm nút yêu cầu. | Chỉ cấp khi cần review/test; dễ quản lý quota. | Có thêm một thao tác và cần trạng thái yêu cầu rõ. |
| **Conditional automation** | Tạo theo loại thay đổi, nhãn, nhánh, team hoặc quy tắc policy. | Tự động cho trường hợp giá trị cao, tránh tài nguyên không cần thiết. | Rule phức tạp; cần minh bạch vì sao có/không có preview. |

Một IDP thực tế có thể **kết hợp**: PR thay đổi UI được tạo preview tự động; PR backend thay đổi tài liệu thì không; PR cần test tích hợp đặc biệt được tạo khi reviewer yêu cầu. Điều quan trọng là quyết định phải dựa trên **giá trị của review, loại workload, quyền và giới hạn tài nguyên**, không dựa trên việc portal có sẵn nút hay chưa.

### Các câu hỏi khám phá người dùng

1. Người review thường cần nhìn thấy điều gì mà unit/integration tests hiện tại không cho biết?
2. Preview có giúp phát hiện lỗi trước khi merge, giảm thời gian QA/UAT hay cải thiện giao tiếp với product/design không?
3. Tỷ lệ PR nào thực sự có người mở preview, sử dụng trong bao lâu và làm gì ở đó?
4. Phụ thuộc nào bắt buộc chạy thật, phụ thuộc nào có thể giả lập hoặc dùng sandbox chung?
5. Những rủi ro nếu chạy mã PR chưa được review là gì?
6. Mức chi phí tối đa hợp lý cho mỗi giờ preview có thể sử dụng là bao nhiêu?

Nếu nhu cầu chủ yếu là lint/unit test, việc tạo đầy đủ môi trường cho mọi thay đổi có thể là giải pháp quá nặng. **Chọn hành trình có người dùng thật và kết quả đo được** trước khi đầu tư lớn.

## 3. Ai có quyền yêu cầu và ai là chủ sở hữu preview?

Một PR chứa thông tin về tác giả và reviewer, nhưng **người tạo PR không nhất thiết có quyền cấp tài nguyên cloud**. Tác giả cũng có thể là người đóng góp bên ngoài tổ chức. Hệ thống phải phân biệt:

| Vai trò / định danh | Trách nhiệm |
| --- | --- |
| **PR author** | Đề xuất code; có thể yêu cầu preview theo quyền đã được cấp. |
| **Preview requester** | Người hoặc automation đưa ra ý định tạo/cập nhật môi trường. |
| **Authorizer/approver** | Chủ thể được trao thẩm quyền quyết định có cho phép yêu cầu không. |
| **Service owner team** | Chịu trách nhiệm mã và mục đích nghiệp vụ của service. |
| **Environment owner** | Chịu trách nhiệm lifecycle, ngân sách, dữ liệu và việc ngừng sử dụng instance. |
| **Platform capability owner** | Duy trì API, workflow, templates, quota, isolation và support. |
| **Machine identity** | Danh tính có quyền cụ thể để build/provision/deploy; không đồng nhất với PR author. |
| **Reviewer/user** | Truy cập bản preview theo quyền phù hợp, đưa nhận xét và kiểm thử. |

Một environment nên lưu được **actor yêu cầu**, **lý do chấp thuận**, **owner chịu chi phí**, **PR và revision**, **mức cô lập**, **thời điểm hết hạn** và **lịch sử các lần triển khai**.

Khi một developer rời nhóm hoặc PR được chuyển ownership, quy tắc cập nhật owner phải rõ. Không nên duy trì tài nguyên không giới hạn chỉ vì tài khoản tạo ban đầu đã mất quyền truy cập.

## 4. Tách PR identity, môi trường và revision

Đây là điểm thiết kế quyết định cách xử lý push thêm commit, force-push, đổi nhánh và retry webhook.

~~~mermaid
erDiagram
    REPOSITORY ||--o{ PROPOSAL : contains
    PROPOSAL ||--o{ REVISION : has
    PROPOSAL ||--o{ PREVIEW_ENVIRONMENT : requests
    PREVIEW_ENVIRONMENT ||--o{ DEPLOYMENT : receives
    REVISION ||--o{ ARTIFACT : produces
    ARTIFACT ||--o{ DEPLOYMENT : used_by
    PREVIEW_ENVIRONMENT ||--o{ RESOURCE_BINDING : uses
    TEAM ||--o{ PREVIEW_ENVIRONMENT : owns
    PREVIEW_ENVIRONMENT ||--o{ LIFECYCLE_EVENT : tracks
~~~

Ví dụ:

| Field | Ý nghĩa | Giá trị giả định |
| --- | --- | --- |
| **repositoryId** | ID bền vững do hệ thống Git cấp. | repo-9821 |
| **proposalId** | ID PR bền vững trong repository, không chỉ branch name. | 217 |
| **environmentId** | Instance logic dùng cho PR và scope tương ứng. | orders-pr-217 |
| **sourceRevision** | Commit SHA hoặc ref bất biến được xác minh. | commit-sha-abc123 |
| **artifactDigest** | Digest image/artifact thực sự triển khai. | sha256:... |
| **deploymentRunId** | Lần rollout cụ thể của revision. | deploy-run-134 |
| **environmentClass** | Loại môi trường. | testing-preview |
| **ownerTeamId** | Team chịu trách nhiệm resource. | team-checkout |
| **expiresAt** | Thời điểm hết hạn theo policy. | Mốc UTC có timezone. |

**Không dùng tên nhánh như khóa định danh duy nhất.** Branch có thể đổi tên, trùng giữa forks hoặc chứa ký tự không phù hợp DNS/resource names. Nếu hai kho mã có PR #217, chúng không được chia sẻ resource identity hoặc quyền truy cập chỉ vì cùng số PR.

### Một PR, nhiều preview có được không?

Có thể. Một PR có thể cần:

- Preview frontend bình thường.
- Preview chạy kịch bản migration.
- Preview riêng cho mobile/backend integration.
- Một session có dữ liệu test đặc thù.

Vì vậy khóa identity có thể gồm **repository ID + proposal ID + preview purpose/profile/scope**. Đừng giả định toàn tổ chức chỉ có đúng một môi trường cho mỗi số PR.

## 5. Hợp đồng kích hoạt: tạo, cập nhật, ngủ, đánh thức và xóa

Nếu mục tiêu là **on-demand**, API phải hỗ trợ vòng đời theo nhu cầu thay vì chỉ Create và Delete:

| Hành động | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| **Request preview** | Đề xuất tạo instance mới. | PR còn hợp lệ, actor được ủy quyền, profile trong policy. |
| **Refresh/update** | Đưa revision/artifact mới vào instance hiện có. | Yêu cầu không stale, policy và quota còn hợp lệ. |
| **Pause/scale-to-zero** | Giảm tiêu thụ compute khi không có người dùng. | Không làm mất dữ liệu cần giữ ngoài chính sách. |
| **Resume/wake** | Khởi động lại instance đang tạm dừng. | Còn TTL, quota/capacity phù hợp; health verified. |
| **Extend TTL** | Duy trì preview thêm thời gian. | Owner, lý do, budget và hạn gia hạn hợp lệ. |
| **Recreate** | Tạo lại một instance sạch nếu lỗi dữ liệu/config. | Có khả năng thu hồi an toàn và không làm mất bằng chứng cần lưu. |
| **Delete** | Thu hồi tất cả resource thuộc sở hữu instance. | Quyền xóa, dependency/data retention và cleanup checks. |

Không phải loại resource nào cũng có thể **pause** an toàn; managed database có thể vẫn tính phí storage hoặc không hỗ trợ scale-to-zero. Cần công bố rõ profile hỗ trợ thao tác nào, thời gian đánh thức và ảnh hưởng đối với state.

### Một UX đơn giản nhưng không đánh lừa

Developer có thể thấy các nút **Create Preview**, **Update to latest PR revision**, **Extend**, **Delete** cùng quota và TTL; reviewer thấy **Open Preview** khi Ready. Các thao tác phải dẫn đến **hành động backend thật** có request ID và trạng thái, không phải chỉ sửa metadata trong catalog.

## 6. Điều kiện nào cho phép tạo preview?

Một yêu cầu nên qua **admission policy**:

1. Repository/service có được phép dùng golden path này không?
2. PR đang mở? Revision có tồn tại trong repository đúng ID?
3. Actor có quyền yêu cầu hoặc chấp thuận môi trường ở team/tenant này không?
4. Code từ **nhánh đáng tin** hay fork/contribution chưa tin cậy?
5. Profile có phù hợp loại workload và phân loại dữ liệu không?
6. Team còn quota về số previews, CPU/memory/storage, managed services và ngân sách không?
7. Target còn capacity thực; có policy vùng, network và identity không?
8. Có conflict với yêu cầu khác cùng PR/profile không?
9. TTL, retention và cleanup rule có hợp lệ không?
10. Có bước approval nào thực sự cần theo rủi ro không?

Trạng thái **denied** cần nêu lý do mà không rò rỉ dữ liệu bảo mật; với quota/capacity, có thể đưa ra lựa chọn profile nhỏ hơn, dọn môi trường cũ hoặc quy trình xin gia hạn theo quyền.

### Yêu cầu bị từ chối vẫn có giá trị tự phục vụ

Một hệ thống cho phép developer xem **“Không thể tạo preview do team đã có 5/5 instances; môi trường X sắp hết hạn; xem chính sách quota tại đây”** giúp giảm việc hỏi người hỗ trợ. Self-service không có nghĩa mọi request đều tự động được chấp nhận.

## 7. Kiến trúc tham khảo: control plane tách workload chưa tin cậy

Một kiến trúc an toàn nên phân biệt **phần điều khiển có quyền** và **mã đang được review**.

~~~mermaid
flowchart TB
    USER["Developer / Reviewer"]
    SCM["SCM: PR events, commit IDs"]
    CTRL["IDP Preview API / Controller"]
    POL["Identity, admission, quota, policy"]
    BUILD["Controlled build / artifact provenance"]
    WF["Provision / deploy workflow"]
    INV["Environment inventory + TTL"]
    BOX["Sandbox runtime: preview workload"]
    DATA["Synthetic DB / mock dependencies"]
    OBS["Monitoring, logs, catalog links"]

    USER -->|"request / open"| CTRL
    SCM -->|"verified event"| CTRL
    CTRL <--> POL
    CTRL --> WF
    SCM --> BUILD
    BUILD -->|"artifact ref + digest"| WF
    WF -->|"scoped identity"| BOX
    WF --> DATA
    WF --> INV
    WF --> OBS
    BOX --> DATA
    BOX --> OBS
    INV -. "expiry / reconcile" .-> WF
~~~

**Controller và runner có quyền provision không được thực thi mã PR chưa tin cậy trong cùng context/credential đặc quyền.** Việc build code có thể chạy script từ dependency hoặc repository; vì vậy build worker cũng phải được xem là môi trường thực thi mã có thể không tin cậy, với quyền và network được hạn chế.

Các đối tượng có thể được triển khai qua portal, API, CI job, GitOps controller hoặc workflow engine; không có công nghệ nào bắt buộc. Điều quan trọng là **ranh giới tin cậy, giao thức yêu cầu, quyền và khả năng khôi phục**.

## 8. Một contract self-service cho PR preview

Thay vì để developer nhập namespace, IAM policy và DNS thủ công, một profile đã được kiểm chứng nên che phần lớn quyết định hạ tầng.

~~~yaml
# Ví dụ giả định, không phải CRD/API chuẩn sẵn có.
apiVersion: platform.example.org/v1alpha1
kind: PreviewRequest
metadata:
  name: orders-pr-217
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  source:
    repositoryId: repo-9821
    proposalId: 217
    revision: abc123def456
  trigger:
    mode: manual-approved
    requestedBy: developer-42
  profile:
    name: preview-web-small
  environment:
    class: testing
    region: sandbox-region-a
    dataProfile: synthetic-orders-v3
  access:
    audience: project-reviewers
  lifecycle:
    ttlHours: 24
    deleteOnProposalClosed: true
  deployment:
    artifactDigestRef: "registry.example.org/orders-api@sha256:example"
~~~

Tên, digest, ID và các trường trong manifest chỉ để minh họa cách thiết kế contract; digest giả trong ví dụ **không phải một digest image hợp lệ để thực thi**. API thực phải xác minh repository/PR/revision, artifact provenance và quyền actor **qua nguồn có thẩm quyền**, không tin dữ liệu client tự khai.

### Input và output tối thiểu

| Hạng mục | Contract đề xuất |
| --- | --- |
| **Input** | Stable repo/proposal ID, desired revision, profile, mục đích, owner, TTL trong phạm vi cho phép. |
| **Kiểm tra** | Actor, PR status, source trust, image policy, quota, isolation, region, data, resource ownership. |
| **Output sau tiếp nhận** | Request ID, environment ID, trạng thái accepted/queued/rejected và status link. |
| **Output khi Ready** | Preview URL có kiểm soát, deployed revision/digest, test links, logs, resources, expiry. |
| **Output khi lỗi** | Bước lỗi, reason code, có retry được không, nguồn hỗ trợ và resource đã tạo. |
| **Lifecycle** | Update, suspend/resume nếu hỗ trợ, extend, delete, cleanup verification và audit. |

**Không cho phép một trường “allowProductionSecrets: true” do user tự đặt** phá vỡ chính sách bảo vệ. Profile và policy phải là nguồn quyết định mức quyền thực.

### Ví dụ phản hồi khi preview đã sẵn sàng

~~~json
{
  "requestId": "preview-req-217",
  "environmentId": "orders-pr-217",
  "status": "ready",
  "source": {
    "repositoryId": "repo-9821",
    "proposalId": 217,
    "requestedRevision": "abc123def456",
    "observedRevision": "abc123def456"
  },
  "deploymentRunId": "deploy-run-134",
  "profile": "preview-web-small",
  "previewUrl": "https://pr-217.orders.preview.example.org",
  "expiresAt": "2026-12-02T18:00:00Z",
  "ownerTeamId": "team-checkout",
  "verification": {
    "runtimeReady": true,
    "smokeTestsPassed": true
  },
  "statusUrl": "https://platform.example.org/previews/orders-pr-217"
}
~~~

Các ID, URL, thời điểm và kết quả trong ví dụ là **dữ liệu giả định**. Trạng thái Ready chỉ có giá trị theo các điều kiện đã định nghĩa trong contract; muốn dùng response này cho mục đích review, client vẫn phải kiểm tra **requestedRevision trùng observedRevision** và quyền xem preview phù hợp.

## 9. Tích hợp sự kiện Git/SCM và yêu cầu thủ công

Tùy workflow, những sự kiện sau có thể tác động môi trường:

| Sự kiện | Ý định có thể sinh ra | Lưu ý |
| --- | --- | --- |
| PR opened | Ghi nhận nhu cầu; có thể auto-request nếu đạt điều kiện. | Không nên cấp toàn bộ resource khi chưa có nhu cầu thực. |
| PR label/comment/command | Request preview theo quyền người yêu cầu. | Xác thực actor và event, không coi comment là lệnh admin. |
| New commit / synchronize | Cập nhật revision cần triển khai. | Cancel/supersede rollout cũ để không deploy sai thứ tự. |
| Review requested | Có thể thông báo link hoặc kích hoạt theo policy. | Không tự cấp quyền người review vượt phạm vi repository. |
| PR converted to draft | Có thể pause/cancel theo quy tắc. | Phải giữ trạng thái và thông báo trước khi xóa dữ liệu. |
| PR reopened | Có thể tạo lại hoặc resume nếu hợp lệ. | Không khôi phục quyền cũ đã hết hạn một cách mù quáng. |
| PR merged/closed | Yêu cầu cleanup. | Cần xử lý webhook mất, trùng, tới sai thứ tự. |
| Timer/expiry | Thu hồi hoặc cảnh báo hết hạn. | Reconciler định kỳ phải hoạt động khi SCM webhook không đến. |

### Webhook là dữ liệu đầu vào, không là quyền

- Xác minh nguồn webhook (chữ ký, secret/verification theo nhà cung cấp).
- Lấy **repository/PR ID và trạng thái mới nhất** từ API có thẩm quyền khi quyết định tác vụ nhạy cảm.
- Kiểm tra actor thực, quyền theo thời điểm và policy.
- Dedupe sự kiện theo event ID, repository/PR/revision; chống replay trong phạm vi cho phép.
- Không tin tùy ý branch name, URL, command hoặc tham số từ đóng góp bên ngoài.
- Ghi audit: sự kiện nào, actor nào, rule nào và quyết định nào làm thay đổi môi trường.

Nếu người dùng bấm Create Preview từ portal, backend vẫn phải thực hiện **cùng kiểm tra và quota** như khi yêu cầu đến từ CI/webhook.

## 10. Bảo mật với PR chưa tin cậy và đóng góp từ fork

Đây là ranh giới rất quan trọng: **mã trong PR có thể chạy lệnh tùy ý trong build hoặc lúc service khởi động**. Một contributor bên ngoài có thể thay đổi Dockerfile, build scripts, test scripts, package lifecycle hooks, startup command hoặc HTTP endpoints.

### Threat model tối thiểu

| Mối đe dọa | Cách thất bại | Biện pháp thiết kế |
| --- | --- | --- |
| **Exfiltrate secret** | PR code đọc token CI/cloud rồi gửi ra ngoài. | Không cấp production secrets cho build/preview; scoped identity và egress controls. |
| **Privilege escalation** | Mã PR chạy trên runner có quyền provision account. | Tách trusted controller khỏi untrusted build/runtime, không chia sẻ admin tokens. |
| **Cross-environment access** | Preview gọi database production hoặc secrets của team khác. | IAM, network isolation, data boundaries và kiểm thử chặn. |
| **Supply-chain attack** | Dependency/build scripts thực thi code độc hại. | Build isolation, provenance, dependency/image scanning, không tin build stage. |
| **Abuse compute** | PR tạo crypto-mining, vòng lặp hoặc workload nặng. | Quota, rate limits, timeouts, policy và giám sát sử dụng bất thường. |
| **Malicious preview URL** | PR triển khai phishing hoặc thu thập credential của reviewer. | Domain và auth phù hợp, cảnh báo môi trường không tin cậy, hạn chế dữ liệu. |
| **Persistence after deletion** | Token, volume hoặc cloud resource tồn tại sau PR close. | Cleanup và revoke identity có kiểm chứng, reconcile định kỳ. |

### Điều kiện bắt buộc khi chạy mã chưa được tin cậy

1. Không cho code PR chạy trực tiếp trong một workflow có **token ghi repository hoặc cloud administrator**.
2. Không truyền secrets hoặc access tokens nhạy cảm vào process/container chạy code PR.
3. Hạn chế quyền, egress, storage và runtime; dùng môi trường cô lập phù hợp threat model.
4. Áp dụng policy cho registry, artifact, image execution, container privilege và resource limits.
5. Với fork PR hoặc nguồn không tin cậy, có thể cần **chấp thuận bởi maintainer** hoặc chỉ build/test trong sandbox rất hạn chế; không tự tạo môi trường có truy cập hệ thống nội bộ.
6. Không coi một lệnh từ comment của PR author là đủ để cấp quyền vượt chuẩn.

Các workflow CI chạy trong ngữ cảnh đặc quyền và checkout code từ PR không tin cậy là một mẫu rủi ro. **Không chạy nội dung PR với credential quyền cao chỉ để tạo preview nhanh hơn.** Nên tách công việc xác nhận yêu cầu/provision có quyền khỏi công việc build và chạy mã chưa được review.

## 11. Artifact và revision fidelity: reviewer đang xem bản nào?

Một preview giúp review chỉ khi người dùng biết **nó đang chạy đúng thay đổi nào**.

| Tín hiệu | Công dụng |
| --- | --- |
| **Repository ID + PR ID** | Truy nguyên đề xuất thay đổi. |
| **Commit SHA** | Xác định revision chính xác của PR. |
| **Build run ID** | Dẫn tới log và kết quả build/test. |
| **Artifact digest** | Xác định chính xác thứ được triển khai. |
| **Deployment ID** | Biết rollout nào đã áp dụng artifact. |
| **Observed revision/digest** | Kiểm tra runtime thật đã hội tụ đến bản mong muốn. |
| **Readiness + smoke test result** | Xác định bản deploy có thể dùng cho review hay chưa. |
| **Last updated / source** | Tránh nhầm dữ liệu cũ hoặc build pending. |

Một tag kiểu pr-217 có thể được gắn lại khi PR push commit mới. Nếu chỉ hiển thị tag, reviewer khó biết lần nào đang chạy. Nên pin digest và hiển thị **desired revision** so với **observed deployment revision**.

### Khi PR có commit mới

Nếu đang có một rollout A, rồi commit B xuất hiện:

1. Ghi nhận B là revision mong muốn mới.
2. Đánh dấu deployment A là cũ hoặc hủy/supersede nếu an toàn.
3. Build B trong context phù hợp và kiểm chứng artifact.
4. Chạy rollout B theo workflow, không để event cũ deploy A sau B.
5. Chỉ công bố **Ready for revision B** khi runtime và checks xác nhận B.
6. Nếu B thất bại, hiển thị rõ **“last healthy revision A; latest requested B failed”**, không gọi A là preview của B.

Như vậy người review không vô tình ký duyệt một revision chưa được xem.

## 12. Preview URL và quyền truy cập của người review

Preview URL là đầu ra rất hữu ích nhưng cũng có thể mở rộng bề mặt tấn công.

### Các cách truy cập

| Cách truy cập | Lợi ích | Rủi ro / điều kiện |
| --- | --- | --- |
| **Private VPN/internal network** | Dễ giới hạn người trong tổ chức. | Không phải reviewer bên ngoài nào cũng truy cập được. |
| **SSO-gated URL** | Quyền theo danh tính, nhóm review và thời hạn. | Phải xác thực ở gateway, không chỉ trong UI ứng dụng. |
| **Signed expiring link** | Có thể chia sẻ review có giới hạn. | Link dễ bị lộ nếu chuyển tiếp; TTL, audience và audit phải phù hợp. |
| **Public random URL** | Truy cập đơn giản, thuận tiện với demo không nhạy cảm. | URL khó đoán không phải cơ chế bảo mật; không phù hợp dữ liệu nhạy cảm. |

**DNS ngẫu nhiên và HTTPS không tự bảo đảm authorization.** Nếu preview chứa dữ liệu nội bộ hoặc logic chưa phát hành, cần quyền truy cập phù hợp. Không dùng cookie, session hoặc token production một cách mặc định cho preview.

### Thiết kế URL và TLS

- Dùng domain phụ chuyên cho preview, ví dụ https://pr-217.orders.preview.example.org.
- Tạo mapping từ environment ID đến ingress/runtime target một cách ổn định.
- Cấp TLS theo cơ chế đáng tin; không bỏ kiểm tra certificate cho nhanh.
- Xóa ingress, certificate/DNS mapping theo lifecycle; kiểm tra còn tài nguyên không.
- Dùng host isolation/cookie scope đúng để tránh session lẫn giữa preview và sản phẩm chính.
- Cân nhắc robots/noindex, CSP và giới hạn truy cập khi cần; **noindex không thay thế xác thực**.
- Không để một preview chiếm hostname của preview khác hay của production.

Một UI có thể hiển thị “Protected preview · PR #217 · revision abc123 · expires 18:00 UTC” để reviewer biết ngữ cảnh và tính tạm thời.

## 13. Dữ liệu preview: tái lập được và không gây side effect thật

Preview của hệ thống đặt hàng có thể cần cơ sở dữ liệu, queue, mock payment gateway, email/sms sandbox và các đơn hàng giả. Dữ liệu phải hỗ trợ review nhưng không làm phát sinh giao dịch thật hoặc vi phạm chính sách.

| Nhu cầu | Phương án an toàn thường phù hợp |
| --- | --- |
| Review màn hình và luồng cơ bản | Synthetic fixtures có version, seeded deterministic data. |
| Test migration schema | Database tạm với schema/cấu trúc đại diện, kịch bản migrate được kiểm chứng. |
| Test API đối tác | Sandbox endpoint hoặc contract mock; khóa riêng của test. |
| Kiểm tra edge cases | Generator tạo tình huống thiếu dữ liệu, đơn hàng lớn, lỗi thanh toán giả. |
| Test hiệu năng | Dataset và capacity theo mục tiêu; không suy diễn từ preview-small. |
| Tái hiện lỗi chỉ xảy ra với dữ liệu thật | Quy trình dữ liệu có kiểm soát, phân loại, xử lý/ẩn danh và phê duyệt cần thiết. |

### Fixture và test versioning

Bộ fixtures nên gắn **version/seed** với build hoặc test suite. Nếu ngày hôm nay reviewer mở URL thấy một đơn hàng khác ngày hôm qua, khó biết do code mới hay do dữ liệu đã thay đổi.

Nên công bố:

- Cách reset dữ liệu preview.
- Dữ liệu có bị xóa khi update revision không.
- Dependency nào dùng shared sandbox và dữ liệu nào riêng từng PR.
- Mức lưu giữ logs và bằng chứng khi preview bị xóa.
- Cách xử lý khi schema migration thất bại hoặc không thể đảo ngược.

**Không mặc định database production có thể sao chép nguyên vẹn sang preview.** Khi tổ chức cho phép dùng dữ liệu đã xử lý từ production, phải đánh giá quyền, rủi ro tái nhận dạng, lưu giữ và cách xóa thực tế.

## 14. Tập hợp phụ thuộc: clone mọi service hay dùng shared sandbox?

Một PR frontend có thể cần backend; một PR backend có thể cần database, queue, search và thanh toán. Clone toàn bộ một hệ thống microservices cho từng PR dễ làm chi phí tăng gấp bội và thời gian cấp chậm.

### Ba mô hình phụ thuộc

| Mô hình | Khi dùng | Đánh đổi |
| --- | --- | --- |
| **Full isolated stack** | Tác vụ yêu cầu thay đổi nhiều service có tác động qua lại. | Phức tạp, tốn compute/storage và cần dữ liệu nhất quán. |
| **Changed service + shared sandbox dependencies** | Phần lớn PR của một service độc lập tương đối. | Cần test data isolation và bảo vệ môi trường chia sẻ. |
| **Changed service + mocks/stubs/contracts** | Review UI, hành vi cục bộ, tests nhanh. | Không xác nhận được toàn bộ tương tác runtime thật. |

Một golden path nên chọn **mức fidelity đủ cho mục tiêu**, không mặc định một mô hình duy nhất. Nếu shared dependencies có dữ liệu hoặc side effects thay đổi từ nhiều PR, cần tách namespace dữ liệu, test tenant, schema hoặc dùng fixtures cô lập.

### Preview xuyên nhiều repository

Với thay đổi có cả frontend và backend, cần làm rõ **composition manifest**:

- PR/revision nào của mỗi service được ghép vào preview?
- Những service còn lại lấy version nền nào?
- Ai sở hữu việc chọn version và rollback?
- Khi một PR đóng, có làm hỏng preview vẫn được team khác dùng không?

Không nên thay deployment shared sandbox một cách toàn cục chỉ để review một PR nếu hành động đó ảnh hưởng các team khác.

## 15. Quota, thời gian sống và quyết định chi phí

Môi trường tự tạo chỉ thật sự bền vững nếu quota và vòng đời được mô tả ngay trong contract.

| Kiểm soát | Ví dụ minh họa | Mục đích |
| --- | --- | --- |
| **Concurrent preview count** | Tối đa 4 previews active/team. | Tránh một nhóm chiếm hết sandbox. |
| **Per-preview CPU/memory/storage** | 1 vCPU request, 2 GiB memory request, 10 GiB PVC. | Tối ưu nhu cầu review thông thường. |
| **Aggregate quota** | Tổng 6 vCPU requests/team cho previews. | Kiểm soát nhiều PR cùng chạy. |
| **Managed resources quota** | Số database, load balancer, IP theo team. | Tránh vượt chi phí ngoài cluster. |
| **Rate limit** | Tối đa một số yêu cầu tạo mỗi giờ. | Tránh abuse và request storms. |
| **TTL** | 24 giờ, gia hạn tối đa theo policy. | Không giữ resource sau khi hết nhu cầu. |
| **Idle suspension** | Có thể ngủ sau khoảng không sử dụng. | Giảm compute cost khi phù hợp loại resource. |
| **Budget notification** | Cảnh báo owner khi vượt ngưỡng dự đoán. | Cung cấp minh bạch chi phí và xử lý sớm. |

**Quota khác capacity.** Team có thể còn 2 vCPU trong quota nhưng cluster không còn node thích hợp; đó là lỗi **capacity**, không phải quota. **Budget** là ràng buộc tài chính có thể dựa trên dữ liệu billing đến chậm; không thay thế admission quota.

### Ví dụ tính nhu cầu

Giả sử 8 team, mỗi team có tối đa 4 previews đồng thời, mỗi preview request 1 vCPU và 2 GiB RAM. Mức yêu cầu tối đa theo giả định tất cả dùng hết là **32 vCPU requests và 64 GiB RAM requests**, chưa tính system overhead, headroom, database, network và logs. Đây là **ước tính phân bổ**, không phải actual utilization hay chi phí thực tế.

Một pilot có thể thu utilization và thời gian thực sự có người review để quyết định giảm quota, dùng scale-to-zero hoặc tạo preview chỉ khi có nhãn/command.

## 16. Quota admission phải an toàn khi có nhiều yêu cầu đồng thời

Nếu còn một slot nhưng hai PR cùng tạo preview, kiểm tra quota ở UI rồi cấp sau có thể khiến cả hai vượt giới hạn.

Hành trình admission cần:

1. Kiểm tra identity/authorization và policy.
2. Kiểm tra class/profile, data classification và target.
3. Kiểm tra quota theo instance, team, managed services và concurrency.
4. **Reserve** tài nguyên/quota một cách an toàn với các yêu cầu đồng thời.
5. Bắt đầu workflow; theo dõi reserved/allocated/used và resource IDs.
6. Chuyển reservation thành allocation khi resource tồn tại và được kiểm chứng.
7. Khi thất bại, cleanup và giải phóng reservation có kiểm soát.

Không nhất thiết tự viết một quota ledger nếu có native quota/admission phù hợp. Nhưng **kiểm tra phải diễn ra tại backend có thẩm quyền**, không chỉ trong portal hoặc comment bot.

### Khi hết quota

Hệ thống nên trả rõ:

> Team-checkout đang có 4/4 previews hoạt động. Có thể xóa một preview đã hết nhu cầu, chờ đến thời điểm hết TTL, hoặc yêu cầu quota bổ sung có thời hạn theo chính sách.

Thông tin này hữu ích hơn việc mở ticket chung “platform lỗi” và bắt người hỗ trợ tự tìm lý do.

## 17. Luồng tạo preview từ yêu cầu của reviewer

~~~mermaid
sequenceDiagram
    actor Review as Developer / Reviewer
    participant SCM as Git/SCM
    participant API as IDP Preview API
    participant POL as AuthZ + Policy + Quota
    participant CI as Isolated build + artifact registry
    participant WF as Provision / Deploy workflow
    participant ENV as Preview runtime
    participant CAT as Catalog / status

    Review->>SCM: Yêu cầu preview trên PR 217
    SCM->>API: Verified event (repo, PR, actor)
    API->>SCM: Verify PR state, revision và actor context
    API->>POL: Authorize + admit + quota reservation
    alt Không hợp lệ
      POL-->>API: Denied + reason
      API-->>Review: Lý do và phương án hợp lệ
    else Hợp lệ
      POL-->>API: Allowed, reserved
      API->>CI: Build revision trong sandbox
      CI-->>API: Build result + digest
      API->>WF: Provision/refresh preview theo profile
      API-->>Review: Request ID + status link
      WF->>ENV: Cấp identity, network, DB, deploy digest
      ENV-->>WF: Readiness + resource IDs
      WF->>ENV: Seed synthetic fixtures + smoke checks
      ENV-->>WF: Verification result
      WF->>CAT: Publish owner, revision, URL, TTL
      WF-->>API: Ready for revision
      API-->>Review: Preview link + evidence
      Review->>ENV: Mở preview theo quyền
    end
~~~

Sơ đồ là mô hình khái niệm. Trong thực tế CI có thể build trước khi request preview được phê duyệt nếu build được cô lập và quyền phù hợp; hoặc build trong khi quota đang được giữ. Cần quyết định **khi nào giữ quota** để tránh giữ lâu cho build thất bại, đồng thời tránh tạo resource khi chưa được ủy quyền.

### Điều kiện “Ready for review”

Không đủ nếu container đang Running. Tùy profile, cần kiểm chứng:

- Artifact digest đúng revision được yêu cầu.
- Rollout đạt readiness và endpoint/TLS/routing hoạt động.
- Auth/RBAC cho reviewer đúng policy.
- Database/dependencies và fixtures ở trạng thái phù hợp.
- Smoke tests quan trọng hoàn tất thành công.
- Catalog/status có owner, TTL, source/time và runbook liên quan.
- Nếu một điều kiện không thể kiểm tra, trạng thái ghi **Unknown hoặc Partial**, không tự báo Ready.

Một preview có thể **Ready nhưng chưa có acceptance testing**; ngữ nghĩa trạng thái cần được định nghĩa trước để người review không suy diễn quá mức.

## 18. Quản lý trạng thái khi PR tiếp tục thay đổi

Preview là môi trường sống trong quá trình review, không phải snapshot bất biến một lần rồi bỏ.

~~~mermaid
stateDiagram-v2
    [*] --> NotRequested
    NotRequested --> Validating: request
    Validating --> Rejected: policy/authorization
    Validating --> Queued: admitted
    Queued --> Building
    Building --> Provisioning: artifact accepted
    Provisioning --> Verifying
    Verifying --> Ready: checks passed
    Building --> Failed: build error
    Provisioning --> Failed: resource error
    Verifying --> Failed: health/test error
    Failed --> Building: corrected revision or safe retry
    Ready --> Updating: new PR revision
    Updating --> Verifying: deployed
    Updating --> Failed: rollout error
    Ready --> Paused: idle/owner request
    Paused --> Updating: resume
    Ready --> Expiring: TTL/PR closed
    Paused --> Expiring: TTL/PR closed
    Failed --> Expiring: cleanup authorized
    Expiring --> Deleting
    Deleting --> Deleted: cleanup verified
    Deleting --> CleanupFailed: partial cleanup
    CleanupFailed --> Deleting: reconcile/retry
    Deleted --> [*]
    Rejected --> [*]
~~~

Các trạng thái mang tính gợi ý; hệ thống thật cần **phân biệt request status, environment status và deployment status**. Khi build mới fail, environment có thể vẫn đang chạy revision cũ. UI phải nói rõ: **environment runtime healthy cho revision cũ** không đồng nghĩa **PR revision mới đã được review thành công**.

### Hiển thị theo bước

| Giai đoạn | Điều developer nên thấy |
| --- | --- |
| Validation | PR/revision có hợp lệ, actor có quyền, profile nào sẽ dùng? |
| Queued | Đang chờ capacity, quota reservation hoặc approval nào? |
| Building | Build run ID, kết quả test/scan và artifact digest. |
| Provisioning | Namespace/resource/database/identity đã tạo đến đâu? |
| Verifying | Health, routing, smoke tests và fixtures có đạt không? |
| Ready | URL, revision quan sát được, expiry, owner, logs và links. |
| Updating | Revision mới đang triển khai; revision hiện đang phục vụ là gì? |
| Deleting | Resource nào đã xóa, resource nào đang chờ? |
| Failed/CleanupFailed | Reason code, bước lỗi, hướng retry và owner hỗ trợ. |

## 19. Idempotency, webhook trùng và phiên bản cũ đến muộn

Webhook được gửi lại hoặc đến không theo thứ tự là hiện tượng cần chuẩn bị. PR cũng có thể bị force-push, close rồi reopen, hoặc nhiều reviewer cùng bấm tạo.

### Trường hợp cạnh tranh phổ biến

Một PR đi qua ba revision **A → B → C**. Build C hoàn tất nhanh nhưng build B bị chậm và trả kết quả muộn. Nếu controller lấy artifact “hoàn thành gần nhất” thay vì kiểm tra **desired revision**, B có thể ghi đè môi trường đang chạy C.

Thiết kế an toàn:

1. Dùng stable environment ID cho **PR + profile + scope**.
2. Mỗi request có idempotency key và run ID rõ ràng.
3. Ghi desired revision cùng thế hệ/generation của yêu cầu.
4. Event/worker hoàn thành phải xác minh generation còn hợp lệ trước khi áp dụng.
5. Khi generation cũ bị supersede, bỏ qua kết quả cũ hoặc xử lý cleanup an toàn.
6. Chỉ cập nhật catalog “ready for revision X” từ observed deployment đã kiểm chứng.
7. Khi request retry, đối soát resource đã tạo trước khi tạo lại.

### API timeout sau khi resource đã tạo

Nếu cloud API đã nhận lệnh tạo database rồi connection timeout, lần retry không được gọi create mới vô điều kiện. Workflow nên truy vấn resource bằng **request/resource identity**, xác minh trạng thái và tiếp tục từ bước thích hợp. Nếu không thể xác định, phải báo trạng thái **Unknown/Reconciling** thay vì tạo resource thứ hai.

**Idempotency không có nghĩa mọi bước thực thi đều tự động rollback được.** Schema migration, email đã gửi hoặc tạo giao dịch bên ngoài có thể có hiệu ứng không thể đảo ngược; preview nên dùng sandbox và dữ liệu giả để giảm rủi ro.

## 20. Thu hồi môi trường: đóng PR chỉ là một trigger

Một lỗi dễ gặp là xóa namespace khi PR đóng và coi như mọi tài nguyên đã biến mất. Preview có thể còn **database, backups, storage volumes, DNS, load balancers, public IP, IAM, secret references, logs và external sandbox accounts**.

### Lifecycle triggers

- PR merged/closed.
- TTL hết hạn; không có gia hạn hợp lệ.
- Người có quyền nhấn Delete.
- PR chuyển trạng thái theo rule; ví dụ draft quá lâu được pause.
- Tài nguyên không còn owner hoặc vượt chính sách đã công bố.
- Hệ thống phát hiện preview orphaned sau khi mất webhook.

### Luồng cleanup có xác minh

~~~mermaid
flowchart TD
    EVENT["PR close / TTL / authorized delete"]
    VALIDATE["Xác minh actor, source, scope và dependency"]
    DRAIN["Thông báo / ngừng routing và workloads"]
    REVOKE["Thu hồi identity, tokens và secrets access"]
    RET["Kiểm tra retention và resource ownership"]
    DEL["Xóa compute, DB, storage, DNS, LB..."]
    CHECK{"Provider inventory xác nhận cleanup?"}
    DONE["Mark Deleted + release quota + audit"]
    RETRY["CleanupFailed, retry / escalate"]
    EVENT --> VALIDATE --> DRAIN --> REVOKE --> RET --> DEL --> CHECK
    CHECK -->|"Có"| DONE
    CHECK -->|"Chưa"| RETRY
    RETRY -. "reconcile" .-> DEL
~~~

Nếu data backup phải giữ theo policy, record phải ghi **resource được giữ hợp lệ, owner và thời hạn**. Không nên xóa shared database chỉ vì một preview hết TTL, cũng không nên giải phóng quota trước khi biết resource thuộc quota thực tế đã được dọn.

### Webhook mất thì sao?

Một **reconciler định kỳ** cần so sánh:

- Environment registry và TTL.
- PR status từ SCM có thẩm quyền.
- Inventory resource thực tại runtime/cloud.
- Các reservations, allocations và owner mappings.

Khi phát hiện resource mồ côi, controller xử lý theo policy hoặc chuyển escalation cho owner có quyền. Cleanup phải **idempotent** để retry không gây lỗi phá hủy nhầm resource khác.

## 21. Reuse, suspend và đánh thức để giảm chi phí

Không phải mọi preview đều được xem ngay sau khi tạo. Mô hình on-demand có thể tối ưu:

### Reuse cùng môi trường khi PR push thêm commit

Giữ environment ID, DNS và resource bindings nếu profile cho phép, rồi triển khai artifact revision mới. Điều này giảm thời gian tạo resource và số địa chỉ mới, nhưng migration dữ liệu phải được kiểm soát.

### Pause/scale-to-zero khi nhàn rỗi

Giảm compute khi không có request hoặc reviewer; khi người dùng mở URL, hệ thống đánh thức hoặc cho phép nhấn Resume. Cần nêu rõ:

- Cold-start latency.
- Data có còn giữ không?
- Database, storage, load balancer có tiếp tục tính phí không?
- Cách nhận biết idle mà không xóa nhầm test dài đang chạy.
- TTL có tiếp tục đếm trong thời gian paused hay không.

### Pool hoặc shared dependencies

Một số resource tốn chi phí có thể dùng chung nếu dữ liệu và quyền được cô lập: mock server, registry, test identity provider, một phần cache hoặc sandbox endpoints. Nhưng shared dependencies phải có owner và giới hạn blast radius; không nên biến preview này thành nguyên nhân làm test của preview khác sai.

## 22. Golden path, template và service catalog đóng vai trò gì?

Preview cần gắn vào hành trình developer của IDP chứ không trở thành một hệ thống tách biệt:

| Năng lực IDP | Vai trò trong preview |
| --- | --- |
| **Software template** | Cấu hình mặc định health checks, pipeline, test harness, telemetry, resource metadata. |
| **Service catalog** | Ghi service owner, PR/environment links, preview status, expiry, deployment và support contacts. |
| **Self-service API/CLI/portal** | Nhận Create/Update/Extend/Delete theo contract có validation và quyền. |
| **Golden path** | Nối code → build → isolated runtime → test data → endpoint → review evidence → cleanup. |
| **Policy/guardrails** | Kiểm quyền actor, code trust, resource profile, quota, data/network policy, audit. |
| **CI/CD và artifact registry** | Build revision, kiểm tra provenance, scan/test, quản lý digest và rollout. |
| **Observability** | Logs, metrics, traces, provisioning status, SLI của capability và incident support. |
| **Environment controller** | Quản lý logical identity, resources, TTL, retry, cleanup và reconciliation. |

Catalog **không nên tự trở thành nguồn sự thật** của health/deployment nếu runtime/CI là nơi có thẩm quyền. Catalog có thể hiển thị trạng thái tóm tắt kèm **source, observedAt, freshness** và liên kết sang hệ thống nguồn.

### Template nên tạo những gì?

Một service template hỗ trợ preview có thể cung cấp:

- Health/readiness endpoints và smoke test mẫu.
- Metadata serviceId, owner và artifact provenance.
- CI job build trong context đúng quyền.
- Tham chiếu tới preview profile tiêu chuẩn.
- Manifest cấu hình test, fixtures và dependency contracts.
- Observability labels gắn serviceId, environmentId và revision.
- README hướng dẫn yêu cầu preview, xem trạng thái và cleanup.

**Template tạo điểm bắt đầu**, nhưng không tự bảo đảm các service đã tạo từ template cũ sẽ được nâng cấp. Cần version, deprecation và hướng migration cho những thay đổi về bảo mật/contract.

## 23. Giao diện preview trên PR và trong portal

Người review cần **ít thao tác, thông tin rõ và ít nhầm bản**.

Một trạng thái PR hữu ích có thể nói:

~~~text
Preview: READY FOR REVIEW
Service: orders-api
PR: #217
Environment: orders-pr-217
Profile: preview-web-small
Deployed revision: abc123def456
Artifact: sha256:<verified-digest>
Access: project reviewers (SSO)
URL: https://pr-217.orders.preview.example.org
Smoke tests: 12 passed / 0 failed
Expires: 2026-12-02 18:00 UTC
Owner: team-checkout
Links: build | deployment | logs | request status | delete
~~~

Đây là **ví dụ hiển thị**, không phải trạng thái thực tế. UI phải đọc trạng thái từ nguồn và xác minh revision. Nếu build mới fail nhưng bản cũ còn chạy, nên dùng:

> **Update failed for revision B. Preview is still serving revision A.**

Thông điệp như vậy hữu ích hơn nút “Open preview” xanh mà không có ngữ cảnh.

### Khi chưa có preview

Có thể hiển thị:

- **Not requested:** Create Preview (kèm profile, quota và dự kiến giới hạn).
- **Not eligible:** lý do/đường xử lý, không có nút gây hiểu lầm.
- **Quota exhausted:** quota team và các previews đang dùng có thể thu hồi.
- **Awaiting approval:** người quyết định, trạng thái và hướng theo dõi.
- **Expired:** có thể Recreate nếu PR còn hợp lệ và policy cho phép.

Tùy hệ thống nguồn, PR comment/status check/commit deployment link có thể là giao diện đủ tốt cho pilot; **không cần dựng portal hoàn chỉnh trước khi có giá trị**.

## 24. Đo tác động: tốc độ review, chất lượng và chi phí

Một preview có nhiều lượt mở không tự chứng minh cải thiện trải nghiệm developer. Cần đo **tác vụ review thực tế**, độ tin cậy và chi phí vận hành.

| Nhóm | Chỉ số | Điều cần làm rõ |
| --- | --- | --- |
| **Adoption hữu ích** | Tỷ lệ PR phù hợp có preview được yêu cầu và thực sự được sử dụng. | Không xem mọi PR thiếu preview là thất bại. |
| **Time to usable preview** | Từ yêu cầu hợp lệ đến Ready for specified revision. | Tách queue, build, provisioning, deployment và verification. |
| **Reviewer task success** | Tỷ lệ người review hoàn tất kịch bản trên preview. | Ghi lý do: auth, data, stale revision, lỗi ứng dụng. |
| **Update fidelity** | Tỷ lệ previews khớp desired PR revision khi công bố Ready. | Phải đối chiếu observed digest, không chỉ tag. |
| **Lead time review** | Thời gian từ yêu cầu review đến khi có thể kiểm chứng thay đổi. | Phân nhóm PR có nhu cầu preview và không có. |
| **Provisioning reliability** | Tỷ lệ request thành công, lỗi và stuck theo bước. | Policy rejection đúng quy tắc không phải lỗi hệ thống. |
| **Isolation incidents** | Vi phạm IAM/network/data được xác minh. | Không đánh đổi an toàn để giảm vài phút. |
| **Cleanup timeliness** | Tỷ lệ instance hết hạn được thu hồi theo mục tiêu. | Kiểm tra resource ngoài namespace, quota và secrets. |
| **Orphan resource rate** | Resource không còn owner/instance hợp lệ. | Phân biệt retained resource có policy với leak. |
| **Cost efficiency** | Tổng chi phí, cost per used preview-hour hoặc per successful review. | Billing lag, shared cost và định nghĩa “used” rõ. |
| **DX** | Mức dễ mở, dễ debug, ít hỏi hỗ trợ và sự hài lòng. | Phỏng vấn cả reviewer lẫn developer tạo PR. |

### Thời gian tạo và thời gian chờ review là hai chỉ số

Nếu preview chỉ được tạo khi reviewer có nhu cầu, **time to Ready** bắt đầu từ thời điểm **yêu cầu hợp lệ**, không từ thời điểm PR mở. Nhưng muốn biết người review có phải chờ quá lâu không, cũng nên xem lúc review được yêu cầu và lúc preview đủ điều kiện sử dụng. Tách các mốc giúp phân biệt chờ do chưa ai bấm Create với chờ do backend.

### Ví dụ số liệu giả định

Giả sử một tuần có **120 PR**, trong đó **45 PR cần xem preview**, **40 PR đã yêu cầu preview**, và **36 preview thực sự được mở**. Khi đó:

- **Request adoption among eligible PRs:** 40/45 ≈ 88,9%.
- **Actual preview use among requested PRs:** 36/40 = 90%.

Những tỷ lệ này không chứng minh môi trường an toàn, review hiệu quả hoặc đáng chi phí. Cần đối chiếu với lead time, lỗi, bug phát hiện trước merge, cleanup và phản hồi. Các số trên hoàn toàn là **dữ liệu giả định để minh họa cách đo**.

## 25. Vận hành capability preview như sản phẩm nội bộ

Preview tạo ra trách nhiệm hỗ trợ thường xuyên. Một nhóm cần được chỉ định quản lý:

1. **Product ownership:** biết nhu cầu review, chọn profile và ưu tiên cải tiến theo outcome.
2. **Platform/API ownership:** contract, CI integration, provisioning, quota, policy, versioning.
3. **Runtime/infra ownership:** capacity, network/identity, môi trường thực thi và lỗi provider.
4. **Security ownership:** phân loại code/data, quyền, audit, chính sách ngoại lệ.
5. **Application ownership:** logic nghiệp vụ, test scenarios, fixture schema và tính đúng của service.
6. **On-call/support contract:** kênh liên hệ, runbook, thời gian phản hồi thích hợp với class và ảnh hưởng.

Không nhất thiết cần 24/7 support cho một preview sandbox có SLA nội bộ giới hạn; nhưng người dùng cần biết điều đó. Nếu preview lỗi khi một buổi demo quan trọng đang diễn ra, phải xác định **owner hỗ trợ và đường khôi phục** chứ không chuyển qua chat nhiều đội.

### Runbook cho những lỗi phổ biến

| Triệu chứng | Kiểm tra đầu tiên | Chủ thể thường phối hợp |
| --- | --- | --- |
| Request bị từ chối | Actor, repo/PR state, profile, policy decision. | Platform API + owner nếu cần exception. |
| Build failure | Revision, build log, dependency, test và artifact provenance. | Application developer; platform nếu runner dùng chung lỗi. |
| Preview 404 | DNS/ingress mapping, deployment readiness, auth gateway, TTL. | Platform/runtime và application. |
| Bản preview cũ | Desired vs observed revision/generation, stale events. | Platform controller và CI owner. |
| Database migration lỗi | DB readiness, schema version, migration log, fixture. | Application/database owner với platform hỗ trợ. |
| Một PR thấy dữ liệu PR khác | Isolation/data tenant binding, identity, shared dependency. | Security + platform + application; ưu tiên xử lý rủi ro. |
| Cleanup stuck | Resource inventory, owner/consumer, provider errors, quota ledger. | Platform/infra owner, security nếu credential còn sống. |

Một tính năng preview được vận hành tốt giúp **giảm ticket lặp** và tăng khả năng developer tự chẩn đoán. Nếu mọi lỗi đều yêu cầu kỹ sư platform chạy lệnh bí mật, self-service chỉ mới hoàn thành phần giao diện.

## 26. Các anti-pattern thường gặp

| Sai lầm | Hệ quả | Hướng điều chỉnh |
| --- | --- | --- |
| **Mọi PR tự tạo full stack.** | Chi phí, capacity và cleanup áp lực lớn, nhiều instance không ai mở. | On-demand/conditional triggers, chọn profile theo mục tiêu. |
| **Mã fork PR chạy với admin cloud token.** | Nguy cơ đánh cắp secrets hoặc chiếm quyền. | Trusted controller tách untrusted build/runtime, least privilege. |
| **Chỉ dùng branch name để định danh.** | Collisions, rename/force-push và mapping sai. | Stable repository/PR IDs và generation cho revision. |
| **Dùng mutable tag mà không ghi digest.** | Reviewer không biết đang xem commit nào. | Artifact provenance, desired/observed digest và timestamp. |
| **Preview công khai chỉ vì URL khó đoán.** | Lộ tính năng, dữ liệu hoặc phiên đăng nhập. | Auth gateway, audience, isolation và TLS đúng policy. |
| **Dùng secrets hoặc database production trong preview.** | Rủi ro rò rỉ và side effects nghiệp vụ. | Synthetic data, sandbox integrations và scoped identities. |
| **Một preview ghi đè service dùng chung.** | PR này làm test PR khác sai hoặc ảnh hưởng staging. | Isolated instance hoặc sandbox dependency có dữ liệu tách biệt. |
| **Phản hồi accepted nhưng hiển thị Ready.** | Reviewer gặp endpoint lỗi và hỏi hỗ trợ. | Kiểm chứng conditions thực và công bố trạng thái theo bước. |
| **Webhook nào đến sau thì thắng.** | Revision cũ ghi đè revision mới. | Generation, idempotency, order-aware reconciliation. |
| **Không xử lý sự kiện PR close bị mất.** | Môi trường tồn tại vô hạn. | TTL và đối soát registry/SCM/cloud định kỳ. |
| **Chỉ xóa namespace.** | DB, IP, LB, storage, tokens còn tồn tại. | Inventory-based cleanup và kiểm chứng trước release quota. |
| **Quota chỉ ở UI.** | Workflow/CI khác vẫn tạo vượt hạn mức. | Backend admission và enforcement có thẩm quyền. |
| **Dùng một profile cho cả load test và UI preview.** | Quá đắt hoặc không đáp ứng yêu cầu test. | Profile theo rủi ro, workload và resource plan. |
| **Không có owner, support hoặc budget.** | Resource mồ côi, nền tảng thành nút thắt mới. | Product/capability owner, resource attribution và runbook. |
| **Báo “preview success” chỉ bằng số URL tạo.** | Bỏ qua review usability, stale builds, bảo mật và cleanup. | Đo task completion, fidelity, reliability, cost và DX. |

## 27. Bài tập tình huống: preview cho thay đổi quy trình checkout

Một công ty có **tám nhóm backend/frontend**, trung bình 120 PR mỗi tuần. Đội product/design muốn mở bản chạy thử cho các thay đổi UI và quy trình checkout, nhưng hiện staging được chia sẻ và mọi PR đều phải xếp hàng. Một nhóm đề xuất tạo Kubernetes namespace cho từng PR, copy database staging và cấu hình tự động một URL public.

Những vấn đề hiện có:

- Không phải PR nào cũng cần preview; nhiều PR chỉ sửa tài liệu hoặc unit tests.
- Một số PR được gửi từ fork bên ngoài.
- Runner CI đang có token ghi repository và quyền cloud quá rộng.
- Staging chứa dữ liệu có khả năng liên quan người dùng thật.
- Mỗi PR có thể push liên tiếp nhiều commit; đôi khi build cũ hoàn tất sau build mới.
- Managed DB và load balancer tiếp tục tồn tại ngay cả sau khi namespace được xóa.
- Team cần giới hạn chi phí nhưng muốn reviewer tạo preview dễ dàng.

### Yêu cầu phân tích

1. **Nhu cầu:** xác định PR nào cần preview và điều kiện tạo tự động, thủ công hoặc theo nhãn.
2. **Thiết kế identity:** đề xuất stable repo/PR/environment ID, revision generation, artifact digest và deployment ID.
3. **Bảo mật:** trình bày cách tách trusted control plane khỏi untrusted PR code, đặc biệt với fork PR và CI token.
4. **Data:** thay việc copy staging database bằng fixture/synthetic data và sandbox dependencies; nêu ngoại lệ cần kiểm soát.
5. **Quyền reviewer:** chọn giữa SSO-gated URL, private network và public access; giải thích trade-off.
6. **Contract:** xác định input/output, profile, quota, TTL, trạng thái Ready và cách dùng API/CLI/SCM events.
7. **Concurrency:** khi team chỉ còn một preview slot, hai request cùng lúc phải xử lý quota reservation ra sao?
8. **Revision fidelity:** build B hoàn tất sau C; controller phải làm gì để người review không xem nhầm B?
9. **Failure:** database đã tạo nhưng workflow timeout; phải đối soát thế nào trước retry?
10. **Cleanup:** mô tả các bước xử lý PR close, lost webhook, backup, IP, DNS, secrets và quota.
11. **Measurement:** chọn chỉ số tốc độ tới Ready, tỷ lệ preview thực sự được dùng, review task success, isolation incidents, orphaned resource rate và chi phí.
12. **Ownership:** ai xử lý lỗi code checkout, lỗi runner/provisioning, sai phân quyền, dữ liệu fixtures và cleanup?

### Phương án tham khảo

Một lựa chọn hợp lý là **on-demand preview cho PR có thay đổi giao diện hoặc luồng nghiệp vụ**, được kích hoạt bởi maintainer/reviewer đã xác thực hoặc quy tắc đáng tin. API kiểm tra nguồn PR và actor, chọn **preview-web-small** với namespace/network/IAM cô lập trong sandbox, dùng synthetic checkout fixtures và payment sandbox; PR code không được truy cập token đặc quyền. Artifact được gắn digest với revision/generation, chỉ công bố Ready khi rollout và smoke tests đạt. URL được kiểm soát quyền, có expiry và catalog links; TTL kết hợp cleanup-on-close và reconciliation xóa tài nguyên ngoài cluster.

Không nhất thiết full stack riêng cho mọi PR. Nếu ứng dụng phức tạp, có thể kết hợp isolated changed service với shared sandbox dependencies; nếu dữ liệu/threat model không cho phép shared runtime, tăng cấp cô lập. **Giá trị chính là review có thể thực hiện nhanh và an toàn theo yêu cầu**, không phải tạo thật nhiều namespaces.

## 28. Checklist trước khi mở preview cho nhóm khác

### Nhu cầu và trải nghiệm

- [ ] Có nhóm dùng thử, loại PR cần preview và kịch bản review rõ ràng.
- [ ] Biết trigger tạo/cập nhật/xóa và ai được yêu cầu.
- [ ] Người review nhìn thấy PR, revision, environment, URL, owner, status và expiry.
- [ ] Có thông báo khi build mới fail nhưng preview vẫn đang chạy revision cũ.

### An toàn và guardrails

- [ ] Phân biệt PR author, actor yêu cầu và machine identity có quyền.
- [ ] Không chạy mã chưa tin cậy với CI/cloud credentials đặc quyền.
- [ ] Có isolation về network, IAM, data, compute, storage và quota.
- [ ] Không dùng production secrets hoặc dữ liệu thật ngoài chính sách.
- [ ] URL và logs được bảo vệ theo đối tượng review phù hợp.
- [ ] Policy được cưỡng chế ở API/backend/IAM/runtime, không chỉ UI.

### Quản lý revision và vòng đời

- [ ] Stable IDs cho repo/PR/environment; artifact digest và observed revision rõ.
- [ ] Xử lý webhook trùng/sai thứ tự, retries và request concurrency.
- [ ] Có idempotency, resource inventory và partial-failure recovery.
- [ ] Có TTL, cleanup-on-close, lost-event reconciliation và xác nhận resource đã xóa.
- [ ] Release quota theo kết quả cleanup thực, không chỉ sau khi xóa namespace.

### Vận hành và đo kết quả

- [ ] Có platform capability owner, runbook, kênh hỗ trợ và giới hạn hỗ trợ.
- [ ] Có metrics provisioning, update fidelity, review usage, failures, cleanup và cost.
- [ ] Có feedback từ reviewer và developer về độ dễ dùng, sai dữ liệu và thời gian chờ.
- [ ] Có điều kiện mở rộng hoặc dừng pilot dựa trên outcome và rủi ro thực tế.

## 29. Ghi nhớ

- **On-demand PR preview** tạo môi trường phục vụ review/test khi có nhu cầu thực; không bắt buộc tạo full stack cho mọi pull request.
- **Preview là ngữ cảnh logic tạm thời**, có environment ID, owner, artifact/revision, quyền truy cập, tài nguyên, trạng thái và vòng đời.
- **Tách code chưa tin cậy khỏi control plane đặc quyền**: mã PR, đặc biệt từ fork, không được mặc nhiên có cloud tokens, secrets hoặc quyền production.
- **Reviewer phải biết chính xác revision đang chạy.** Gắn commit, build run, artifact digest và observed deployment; không gọi bản cũ là Ready cho revision mới.
- **Tự phục vụ phải có contract và guardrails**: actor, policy, quota, isolation, data, URL authorization, idempotency, retry và error status.
- **Synthetic fixtures và sandbox integrations** là lựa chọn mặc định hữu ích để tránh side effects và rò rỉ dữ liệu thật.
- **TTL và cleanup là phần của tính năng tạo**. Webhook close không đủ; cần đối soát resource, xóa secret/DNS/DB phù hợp và release quota có kiểm chứng.
- **Đo giá trị qua tác vụ review**, không chỉ số môi trường tạo: time to Ready, use rate, fidelity, test success, DX, reliability, isolation incidents và cost.
- **Golden path, API, CI, catalog và observability** nên kết nối thành một hành trình dễ khám phá, được vận hành như sản phẩm nội bộ.

**Câu hỏi tự ôn tập:** Nếu một contributor từ fork gửi PR #217 và reviewer muốn xem bản chạy thử, nhưng build cần secrets, PR mới được force-push và quota preview đang gần hết, bạn sẽ thiết kế **quyết định cấp quyền, build cô lập, revision tracking, profile tài nguyên, trạng thái Ready, URL có kiểm soát và cleanup** như thế nào để reviewer có thể dùng preview mà không tạo đường truy cập trái phép hoặc tài nguyên mồ côi?
