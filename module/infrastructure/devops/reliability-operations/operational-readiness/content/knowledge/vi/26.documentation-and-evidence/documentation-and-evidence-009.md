# Thiết lập nguồn hồ sơ chuẩn để tránh tài liệu mâu thuẫn

Trong quá trình vận hành một dịch vụ production, cùng một thông tin có thể xuất hiện ở nhiều nơi: service catalog ghi một owner, CMDB ghi owner khác; runbook chỉ đến dashboard cũ; change record dùng phiên bản cấu hình không còn chạy; tài liệu kiến trúc mô tả một dependency đã được thay thế. Khi incident xảy ra, người trực phải mất thời gian xác định đâu là thông tin đáng tin cậy. Nếu họ chọn nhầm, thao tác có thể tác động sai tài nguyên, gọi nhầm nhóm hoặc dùng một quy trình không còn phù hợp.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, cần thiết lập nguồn hồ sơ chuẩn (authoritative source) cho từng loại thông tin vận hành, quy định ai sở hữu dữ liệu, ai được cập nhật, cách giải quyết xung đột và cách các tài liệu tham chiếu lẫn nhau. Một nguồn hồ sơ chuẩn không nhất thiết là một hệ thống duy nhất cho toàn tổ chức. Mỗi miền dữ liệu cần một nơi có thẩm quyền rõ ràng, ví dụ service catalog cho ownership, CMDB/cloud inventory cho tài nguyên, Git cho cấu hình khai báo, incident system cho timeline sự cố và backup platform cho trạng thái bản sao lưu. Các tài liệu khác nên tham chiếu đến nguồn đó thay vì duy trì bản sao độc lập.

## Phân biệt nguồn hồ sơ chuẩn, bản sao tham chiếu và bằng chứng

Ba loại thông tin thường bị trộn lẫn:

- **Authoritative source / system of record:** nơi được tổ chức chỉ định là nguồn có thẩm quyền cho một miền dữ liệu. Quy trình cập nhật, owner và quyền thay đổi được xác định.
- **Reference copy / view:** bản trình bày, dashboard, trang tổng hợp hoặc tài liệu dẫn lại dữ liệu từ nguồn chuẩn. Nó giúp người đọc dễ sử dụng nhưng không tự trở thành nơi có quyền quyết định dữ liệu gốc.
- **Evidence record:** bằng chứng ghi nhận một trạng thái hoặc sự kiện tại một thời điểm, như approval, deployment digest, kết quả restore test, audit event hoặc snapshot cấu hình.

Ví dụ, service catalog là nguồn chuẩn về service owner; một trang runbook hiển thị owner để người trực liên hệ là bản tham chiếu. Khi ownership đổi, service catalog được cập nhật và các trang tham chiếu cần đồng bộ. Một bản export service catalog được đính kèm vào ORR có thể là evidence snapshot cho thời điểm đánh giá, nhưng không thay thế catalog hiện tại.

### Không có một nguồn duy nhất cho mọi loại dữ liệu

Một nền tảng tài liệu tổng hợp có thể cung cấp điểm truy cập thuận tiện, nhưng dữ liệu gốc vẫn nằm ở các hệ thống chuyên trách. Ví dụ:

| Miền dữ liệu | Nguồn hồ sơ chuẩn có thể dùng | Bản tham chiếu thường gặp |
|---|---|---|
| Service identity, owner, criticality | Service catalog | Runbook, ORR checklist, team wiki |
| Hạ tầng và asset inventory | CMDB hoặc cloud asset inventory được chỉ định | Architecture document, spreadsheet |
| Desired infrastructure/configuration | Git repository và IaC/configuration management | Wiki, deployment notes |
| Trạng thái runtime thực tế | Cloud/Kubernetes/host inventory và telemetry | CMDB snapshot, dashboard |
| SLI/SLO và error budget policy | Service reliability specification hoặc SLO registry | Dashboard, service review |
| Alert rule và routing | Monitoring/paging configuration repository hoặc platform | Runbook, catalog |
| Incident timeline và quyết định | Incident management system | Postmortem, status update |
| Change approval | Change management system | Release note, deployment page |
| Release artifact/version | Artifact registry và release/deployment record | Change ticket, runbook |
| Backup/restore status | Backup platform và restore-test record | DR plan, ORR evidence |
| Access policy và grant | IAM system/access governance | Access matrix, onboarding guide |
| Security finding và exception | Vulnerability/risk management system | ORR risk register, remediation plan |
| Vendor support entitlement | Contract/procurement record hoặc vendor portal được chỉ định | Support contact sheet |

Các ví dụ này không áp đặt một sản phẩm cụ thể. Tổ chức phải chỉ định chính xác hệ thống, project, repository hoặc document ID đang có thẩm quyền. Nếu chưa có system of record, cần ghi nhận khoảng trống, chỉ định interim owner và thời hạn thiết lập.

## Xác định miền dữ liệu và quyền sở hữu

Trước khi chọn công cụ, hãy liệt kê các thông tin cần thiết để vận hành service. Gom theo miền dữ liệu để mỗi thuộc tính có một nguồn chuẩn và owner.

Một miền dữ liệu có thể gồm:

- **Service registry:** tên service, service ID, owner, criticality, lifecycle, support model.
- **Architecture/dependency:** component, API, data flow, dependency, trust boundary.
- **Infrastructure/asset:** resource ID, environment, region, cluster, version, capacity.
- **Reliability:** SLI, SLO, error budget, RTO/RPO và maintenance objective.
- **Operations:** runbook, alert, on-call roster, escalation và support hours.
- **Change/release:** change approval, artifact, version, deployment status và rollback.
- **Security/access:** principal, role, scope, exception, finding và audit.
- **Continuity/recovery:** backup, restore, DR plan, exercise và recovery evidence.
- **Incident/learning:** incident timeline, decision, postmortem và action item.

Với mỗi miền, xác định:

1. **Data owner:** chịu trách nhiệm về định nghĩa, chất lượng và tính đúng của dữ liệu.
2. **System owner:** chịu trách nhiệm vận hành nền tảng lưu trữ và kiểm soát truy cập.
3. **Steward/maintainer:** thực hiện cập nhật thường xuyên và xử lý chất lượng dữ liệu.
4. **Consumer:** các nhóm hoặc quy trình sử dụng dữ liệu.
5. **Approver:** người có quyền phê duyệt thay đổi nhạy cảm hoặc ngoại lệ.
6. **Review cadence:** chu kỳ kiểm tra độ mới và tính đầy đủ.

Không đồng nhất data owner với administrator của công cụ. Người quản trị hệ thống có thể quản lý quyền và availability của nền tảng nhưng không nhất thiết hiểu hoặc chịu trách nhiệm về ý nghĩa nghiệp vụ của trường dữ liệu.

### Chỉ định một nguồn có thẩm quyền cho từng thuộc tính

Một record có thể chứa nhiều thuộc tính thuộc nhiều miền dữ liệu. Ví dụ service catalog quản lý owner và criticality; CMDB quản lý resource ID và location; Git quản lý desired configuration. Không nên chỉ định cả ba là nguồn chuẩn cho toàn bộ record.

Tạo một data ownership matrix:

| Thuộc tính | Nguồn chuẩn | Data owner | Cập nhật khi |
|---|---|---|---|
| Service ID | Service catalog | Service portfolio owner | Tạo, đổi tên hoặc decommission service |
| Service owner | Service catalog | Engineering/service owner | Thay đổi ownership |
| Resource ID và environment | CMDB/cloud inventory | Platform asset owner | Provision, replace, retire |
| Desired replica count | Git/IaC | Service/platform team | Thay đổi cấu hình |
| Running image digest | Deployment/runtime inventory | Release/platform owner | Mỗi deployment |
| SLO target | SLO registry | Service owner và business owner | Review reliability objective |
| Alert routing | Paging configuration | On-call/service owner | Đổi roster hoặc escalation |
| Restore result | Backup/restore evidence store | Data/recovery owner | Mỗi lần test hoặc restore |
| Incident severity/timeline | Incident management system | Incident commander | Trong incident |
| Risk exception expiry | Risk register | Risk owner | Khi chấp nhận hoặc gia hạn |

Nếu một trường cần được đồng bộ sang hệ thống khác, ghi rõ nguồn gốc và cơ chế đồng bộ. Không để người dùng tự chọn giữa hai giá trị khác nhau.

## Thiết kế canonical identity và liên kết hồ sơ

Tên hiển thị có thể thay đổi hoặc trùng nhau. Một dịch vụ có thể có nhiều tên viết tắt, repository hoặc deployment name. Dùng định danh ổn định để liên kết hồ sơ.

Ví dụ:

- Service ID: svc-orders-prod.
- Component ID: cmp-orders-api.
- Environment ID: env-prod-ap-southeast-1.
- Resource ID: cloud provider resource identifier hoặc Kubernetes UID.
- Incident ID: ID do incident management system cấp.
- Change ID: ID của change record.
- Release ID: ID gắn với artifact digest và deployment.
- Document ID: ID ổn định của runbook/plan.

Không dùng tên hiển thị làm khóa nếu tên có thể đổi. Khi service đổi tên, canonical ID giữ nguyên nếu vẫn là cùng một service; nếu phạm vi hoặc ownership boundary thay đổi đến mức tạo service mới, cần quy trình tạo ID mới và lưu quan hệ predecessor/successor.

### Quan hệ giữa các hồ sơ

Một hồ sơ vận hành thường cần dẫn đến các hồ sơ khác:

~~~mermaid
flowchart TD
    S[Service catalog record] --> A[Architecture and dependency map]
    S --> R[Runbook and support model]
    S --> O[SLI/SLO and alert definitions]
    S --> C[Change and release records]
    S --> I[Incident and postmortem records]
    S --> B[Backup and recovery evidence]
    S --> X[Access and security records]
    C --> D[Artifact digest and deployment evidence]
    I --> P[Corrective action records]
    B --> T[Restore/DR exercise results]
~~~

Các liên kết cần ổn định, có quyền truy cập phù hợp và dẫn đến record cụ thể. Link đến trang tìm kiếm chung hoặc thư mục chứa hàng trăm file không đủ để người trực tìm đúng hồ sơ trong incident.

### Lưu metadata cho từng hồ sơ

Mỗi tài liệu quan trọng nên có metadata tối thiểu:

- Document ID và tiêu đề.
- Service/component/environment liên quan.
- Document owner và reviewer.
- Nguồn dữ liệu chuẩn được sử dụng.
- Version hoặc revision.
- Trạng thái: draft, approved, superseded, retired.
- Ngày cập nhật, review gần nhất và review tiếp theo.
- Ngày hiệu lực nếu có.
- Change/incident/ORR reference liên quan.
- Classification và access policy.

Metadata giúp người đọc đánh giá tài liệu còn hiệu lực không và ai chịu trách nhiệm khi phát hiện sai lệch.

## Quy tắc giải quyết thông tin mâu thuẫn

Khi hai hồ sơ không thống nhất, người vận hành cần có cách xử lý an toàn. Không mặc định tài liệu mới hơn luôn đúng; bản mới có thể là draft, chưa được phê duyệt hoặc được tạo từ dữ liệu cũ.

### Thứ tự xác minh

1. Xác định chính xác thuộc tính đang mâu thuẫn và service/resource liên quan.
2. Tra data ownership matrix để tìm nguồn có thẩm quyền cho thuộc tính đó.
3. Kiểm tra trạng thái, version, approval và thời điểm hiệu lực của record.
4. Đối chiếu canonical ID, không chỉ dựa vào tên hiển thị.
5. Nếu thuộc tính mô tả trạng thái mong muốn, kiểm tra Git/IaC hoặc policy; nếu mô tả trạng thái thực tế, kiểm tra runtime inventory/telemetry.
6. Xác định bản nào là reference copy và bản nào là evidence snapshot.
7. Nếu nguồn chuẩn cũng không rõ hoặc có hai nguồn cùng được tuyên bố authoritative, dừng thao tác có rủi ro và escalates tới data owner.
8. Sửa nguồn chuẩn theo quy trình; sau đó đồng bộ các bản tham chiếu.
9. Ghi lại conflict, quyết định, người xác nhận và các hồ sơ đã được cập nhật.

### Mong muốn và thực tế là hai loại trạng thái khác nhau

Một số xung đột chỉ là khác biệt giữa desired state và observed state. Ví dụ Git khai báo ba replica nhưng cluster hiện có hai replica healthy. Không nên sửa Git thành hai chỉ để khớp runtime; cần xác định đây là drift, rollout chưa hoàn tất hay capacity issue.

| Câu hỏi | Nguồn cần xem |
|---|---|
| Hệ thống nên chạy thế nào? | Approved policy, Git/IaC, desired configuration |
| Hệ thống đang chạy thế nào? | Runtime API, cloud inventory, telemetry |
| Ai cho phép thay đổi? | Change approval và policy |
| Điều gì thực sự đã xảy ra? | Deployment log, audit event, incident/change timeline |
| Trạng thái nào được chấp nhận? | Service owner, SLO/risk policy và approved exception |

Nếu desired và observed state khác nhau, ghi drift và xử lý theo quy trình configuration management. Không sửa một nguồn để che giấu sự khác biệt.

### Trường hợp khẩn cấp

Trong incident, có thể phải hành động trước khi giải quyết xong conflict. Khi đó:

- Dùng runtime evidence đáng tin cậy để xác nhận target hiện tại.
- Ưu tiên hành động giảm impact theo incident commander.
- Không thực hiện hành động destructive nếu target/ownership chưa xác định.
- Ghi rõ nguồn thông tin đã dùng và mức độ không chắc chắn.
- Sau khi ổn định, đối chiếu và sửa authoritative source.

Không biến bản ghi tạm thời trong chat hoặc incident notes thành nguồn chuẩn lâu dài. Incident record lưu quyết định và sự kiện; thay đổi chính thức cần được cập nhật vào hệ thống quản lý tương ứng.

## Quản lý vòng đời hồ sơ và thay đổi

Nguồn hồ sơ chuẩn cần có lifecycle từ lúc tạo đến khi retire. Việc sửa một tài liệu không nên làm mất lịch sử hoặc khiến người dùng không biết phiên bản nào đang có hiệu lực.

### Vòng đời đề xuất

~~~mermaid
flowchart TD
    A[Draft] --> B[Review]
    B --> C{Approved?}
    C -- No --> A
    C -- Yes --> D[Published / Effective]
    D --> E[Periodic or event-triggered review]
    E --> F{Still valid?}
    F -- Yes --> D
    F -- No --> G[Update or replace]
    G --> B
    D --> H[Superseded / Retired]
~~~

Các trạng thái cần có ý nghĩa rõ:

- **Draft:** đang soạn, không dùng làm hướng dẫn production trừ khi được cho phép rõ ràng.
- **In review:** chờ người có thẩm quyền xác nhận.
- **Approved/effective:** phiên bản được phép sử dụng từ ngày hiệu lực.
- **Superseded:** có phiên bản mới thay thế; giữ lại để truy vết.
- **Retired:** không còn áp dụng; giữ theo retention policy.

Không xóa lịch sử chỉ vì tài liệu đã cũ. Bản cũ có thể cần để giải thích incident, change hoặc audit tại thời điểm trước.

### Change control

Thay đổi nguồn hồ sơ chuẩn nên có:

- Lý do và phạm vi thay đổi.
- Record/attribute bị ảnh hưởng.
- Người đề xuất và data owner.
- Reviewer/approver theo mức độ rủi ro.
- Giá trị trước và sau hoặc revision reference.
- Thời điểm hiệu lực.
- Hệ thống tham chiếu cần đồng bộ.
- Cách kiểm tra sau cập nhật.
- Audit trail và liên kết change record.

Với thay đổi tự động từ pipeline hoặc integration, vẫn cần xác định principal, nguồn đầu vào, validation rule và cách xử lý lỗi đồng bộ. Automation không làm mất trách nhiệm của data owner.

### Review định kỳ và theo sự kiện

Review theo lịch giúp phát hiện hồ sơ cũ; review theo sự kiện giúp phản ứng với thay đổi thực tế. Các trigger thường gặp:

- Thay đổi service owner, team, support hours hoặc on-call roster.
- Thêm/bỏ component, region, tenant hoặc dependency.
- Thay đổi architecture, network, database, runtime hoặc cloud account.
- Thay SLI/SLO, RTO/RPO hoặc criticality.
- Thay alert rule, paging route hoặc runbook procedure.
- Thay đổi IAM, security control, certificate hoặc vendor.
- Incident lớn, audit finding hoặc ORR action.
- Patch, resource replacement, migration hoặc DR exercise.
- Tài liệu hết hạn review hoặc link bị lỗi.

Chu kỳ review phải dựa trên criticality và tốc độ thay đổi. Runbook của service critical có thể cần kiểm tra thường xuyên hơn một tài liệu mô tả kiến trúc ít thay đổi. Không chỉ dựa vào ngày sửa cuối; một tài liệu vừa được chỉnh sửa vẫn có thể sai nếu không được review đúng chuyên môn.

## Đồng bộ reference copy mà không tạo thêm nguồn sự thật

Reference copy hữu ích cho người dùng nhưng dễ trở thành bản sao lỗi thời. Có thể giảm rủi ro bằng các cách:

- Nhúng hoặc truy vấn dữ liệu trực tiếp từ nguồn chuẩn khi nền tảng hỗ trợ.
- Dùng link đến record cụ thể thay vì sao chép toàn bộ nội dung.
- Nếu phải sao chép, hiển thị nguồn, ngày đồng bộ và owner.
- Dùng automation kiểm tra link, version và timestamp.
- Đánh dấu rõ bản sao là “reference” hoặc “generated view”.
- Tránh cho phép chỉnh sửa trực tiếp bản render nếu thay đổi không được ghi về nguồn chuẩn.
- Có quy trình cập nhật khi nguồn chuẩn đổi.

Ví dụ, runbook có thể hiển thị tên service owner từ catalog bằng integration. Nếu không thể nhúng dữ liệu, ghi rõ “Owner theo service catalog” kèm link và ngày kiểm tra. Không tự duy trì một danh sách tên riêng trong mỗi runbook.

### Phát hiện drift giữa các nguồn

Một số kiểm tra tự động có thể phát hiện:

- Owner trong service catalog khác alert routing team.
- Resource trong CMDB không tồn tại trong cloud inventory.
- Workload chạy image digest không khớp release record.
- Runbook trỏ đến dashboard hoặc document đã retire.
- SLO dashboard không khớp target đã được phê duyệt.
- Backup policy không khớp retention/restore objective trong DR plan.
- IAM group chứa thành viên không còn thuộc team sở hữu.
- Incident action đã đóng nhưng risk register vẫn mở, hoặc ngược lại.

Drift detector cần biết nguồn nào có thẩm quyền cho từng thuộc tính. Nếu không, automation có thể báo sai hoặc tự ghi đè dữ liệu đúng. Mặc định nên tạo finding để owner xem xét; chỉ tự sửa khi rule đồng bộ được phê duyệt và có audit.

## Ví dụ: giải quyết mâu thuẫn owner và alert routing

Một dịch vụ orders-api vừa chuyển từ Commerce Engineering sang Order Reliability. Service catalog đã cập nhật owner mới, nhưng alert routing vẫn gửi page đến roster cũ. Runbook có tên nhóm mới nhưng link escalation vẫn trỏ đến contact sheet cũ.

### Phân tích nguồn

- Service catalog là nguồn chuẩn cho service owner.
- Paging platform là nguồn chuẩn cho route và on-call schedule thực tế.
- Runbook là tài liệu hướng dẫn, phải tham chiếu cả hai nguồn.
- Transfer record là evidence cho thời điểm và phê duyệt chuyển giao.

Không sửa service catalog trở lại nhóm cũ chỉ để khớp alert route. Cần xác định route chưa được cập nhật hay ownership transfer chưa có hiệu lực.

### Xử lý

1. Kiểm tra transfer record, effective time và acceptance status.
2. Xác nhận primary/secondary roster mới đã sẵn sàng.
3. Cập nhật paging route theo change được duyệt.
4. Chạy test page có kiểm soát để xác nhận đúng người nhận.
5. Cập nhật runbook link và đánh dấu contact sheet cũ superseded.
6. Lưu delivery/ACK evidence và change reference.
7. Kiểm tra lại service catalog, paging platform và runbook sau đồng bộ.

Nếu thời điểm chuyển giao chưa đến, giữ route cũ cho đến mốc hiệu lực và ghi rõ transition arrangement. Không chuyển route sớm khi nhóm mới chưa có coverage.

## Ví dụ: desired configuration khác runtime state

Git khai báo ba replica cho orders-api, nhưng Kubernetes chỉ có hai pod Ready. Một trang wiki ghi rằng service chạy ba replica. Người trực cần phân biệt:

- Git/IaC mô tả desired state.
- Kubernetes API cho biết observed state.
- Wiki là reference copy có thể đã lỗi thời.
- Dashboard cung cấp xu hướng readiness và availability.
- Change/incident record cho biết có rollout hoặc sự cố đang diễn ra không.

Người trực không sửa wiki thành hai replica rồi coi vấn đề đã giải quyết. Họ kiểm tra deployment status, scheduling event, capacity, quota và recent change. Nếu đây là drift ngoài dự kiến, mở incident/change hoặc action theo policy. Khi trạng thái được khôi phục, cập nhật evidence và chỉ sửa desired configuration nếu có quyết định thay đổi được phê duyệt.

## Ví dụ manifest cho data ownership

Một manifest đơn giản giúp ghi rõ nguồn chuẩn và cách xử lý khi có xung đột:

~~~yaml
data_domains:
  - domain: service_identity
    attributes:
      - service_id
      - service_owner
      - criticality
    authoritative_source:
      system: service-catalog
      record_key: service_id
    data_owner: service-portfolio-owner
    consumers:
      - runbook
      - alert-routing
      - operational-readiness-review
    update_trigger:
      - ownership_change
      - service_lifecycle_change
    conflict_action: escalate_to_data_owner

  - domain: desired_runtime_configuration
    attributes:
      - replica_count
      - resource_limits
      - image_digest
    authoritative_source:
      system: git-iac
      repository: orders-platform-config
      protected_branch: main
    data_owner: orders-platform-team
    observed_source:
      system: kubernetes-api
    conflict_action: create_configuration_drift_finding

  - domain: incident_history
    attributes:
      - severity
      - timeline
      - decisions
      - resolution
    authoritative_source:
      system: incident-management
      record_key: incident_id
    data_owner: incident-commander
    consumers:
      - postmortem
      - service-review
      - risk-register
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Tên hệ thống, repository và record key phải khớp với môi trường thực tế. Manifest cũng cần owner, version và review date nếu được dùng như một hồ sơ quản trị.

## Quy trình kiểm tra nguồn hồ sơ trước Operational Readiness Review

Trước ORR, người chuẩn bị hồ sơ nên:

1. Xác định danh mục thông tin cần dùng để đánh giá service.
2. Tra data ownership matrix để tìm authoritative source cho từng thuộc tính.
3. Kiểm tra service ID, component ID, environment và resource ID thống nhất.
4. Kiểm tra record đang ở trạng thái approved/effective và còn trong thời hạn review.
5. Đối chiếu desired state với observed state; ghi drift thay vì che giấu.
6. Kiểm tra runbook, dashboard, alert route, roster và dependency links.
7. Xác minh owner, approver và access của nhóm vận hành.
8. Thu evidence snapshot cho các quyết định cần chứng minh tại thời điểm ORR.
9. Ghi conflict, exception và action item còn mở vào risk register.
10. Xác nhận service owner và data owner chịu trách nhiệm cho các miền liên quan.

### Snapshot evidence cần giữ gì?

Một ORR có thể cần snapshot vì nguồn chuẩn sẽ tiếp tục thay đổi sau cuộc review. Snapshot nên có:

- Nguồn và record ID.
- Thời điểm lấy, timezone và người thực hiện.
- Version/revision hoặc event ID.
- Phạm vi service/resource.
- Trạng thái approval.
- Checksum hoặc immutable reference khi phù hợp.
- Link về nguồn hiện tại.

Snapshot là bằng chứng lịch sử, không phải bản để cập nhật thay cho nguồn gốc. Nếu snapshot cho thấy một trạng thái đã cũ, người đánh giá cần kiểm tra nguồn hiện tại và xác định trạng thái tại thời điểm ra quyết định.

## Bảo đảm truy cập, tính toàn vẹn và khả năng audit

Nguồn chuẩn chỉ hữu ích nếu người cần dùng có thể truy cập và tin rằng dữ liệu không bị thay đổi trái phép.

Kiểm soát nên gồm:

- Role-based access và least privilege.
- Tách quyền đọc, sửa, approve và quản trị hệ thống.
- Audit log cho thay đổi record và quyền.
- Version history hoặc immutable event log cho dữ liệu quan trọng.
- Backup/restore cho hệ thống hồ sơ.
- Retention policy và legal hold khi áp dụng.
- Classification, encryption và kiểm soát dữ liệu nhạy cảm.
- Review quyền định kỳ và thu hồi khi đổi nhóm sở hữu.
- Quy trình truy cập khẩn cấp khi hệ thống chuẩn không khả dụng.

Không đưa secret, token, private key hoặc dữ liệu cá nhân không cần thiết vào runbook, manifest hay evidence snapshot. Với dữ liệu nhạy cảm, lưu tại hệ thống có kiểm soát và chỉ tham chiếu ID hoặc vị trí.

### Khi nguồn chuẩn không khả dụng

Một hệ thống hồ sơ có thể gặp outage đúng lúc incident. Kế hoạch cần xác định:

- Bản read-only/cache/offline nào được phép dùng.
- Thời điểm snapshot và cách nhận biết dữ liệu có thể cũ.
- Ai xác nhận thông tin tạm thời.
- Hành động nào bị cấm khi chỉ có bản sao cũ.
- Cách ghi nhận quyết định tạm thời.
- Cách reconcile với nguồn chuẩn sau khi phục hồi.

Với thao tác destructive hoặc thay đổi ownership, không dựa vào bản cache cũ nếu không thể xác minh target và quyền. Có thể ưu tiên hành động an toàn, có thể đảo ngược hoặc chờ hệ thống hồ sơ trở lại.

## Những sai lầm thường gặp

- **Một file tổng hợp được coi là nguồn chuẩn cho tất cả:** không có owner theo miền dữ liệu và dễ xung đột.
- **Sao chép cùng thông tin ở nhiều nơi:** mỗi bản được cập nhật vào thời điểm khác nhau.
- **Không có canonical ID:** tên service hoặc resource khác nhau khiến liên kết sai.
- **Không phân biệt desired và observed state:** sửa cấu hình để che giấu drift runtime.
- **Chọn bản mới nhất mà không kiểm tra approval:** draft mới ghi đè bản đang có hiệu lực.
- **Không chỉ định data owner:** không ai có quyền quyết định khi hai record mâu thuẫn.
- **Link đến thư mục hoặc search page chung:** người trực không tìm được record cụ thể.
- **Không có version và effective date:** không biết runbook nào áp dụng cho incident tại thời điểm đó.
- **Đồng bộ tự động không có validation:** automation ghi dữ liệu sai sang hệ thống khác.
- **Snapshot bị dùng như dữ liệu hiện tại:** evidence lịch sử thay thế nhầm source of record.
- **Không lưu audit trail:** không truy vết được ai thay đổi owner, quyền hoặc policy.
- **Không có fallback khi catalog outage:** người trực không thể tìm owner hoặc recovery contact.
- **Không reconcile sau incident:** thông tin tạm trong incident channel tiếp tục được dùng như sự thật lâu dài.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Data ownership matrix xác định miền dữ liệu, authoritative source và data owner.
- Mỗi thuộc tính quan trọng có một nguồn có thẩm quyền được chỉ định.
- Service ID, component ID, environment và resource ID có quy tắc canonical rõ.
- Service catalog, CMDB, Git/IaC, monitoring, incident và change records có ranh giới trách nhiệm phù hợp.
- Tài liệu tham chiếu dẫn đến record cụ thể và hiển thị version/status khi cần.
- Runbook và architecture có owner, reviewer, effective version và review date.
- Quy trình xử lý conflict phân biệt desired state, observed state và evidence snapshot.
- Có quy trình escalation khi nguồn chuẩn không rõ hoặc không khả dụng.
- Change control có approver, audit trail và cách đồng bộ reference copy.
- Drift detection có quy tắc dựa trên authoritative source, không tự ghi đè mù quáng.
- Snapshot ORR có source, timestamp, record ID và revision.
- Access control, version history, retention và backup của hệ thống hồ sơ được xác nhận.
- Bản tham chiếu/offline có freshness indicator và giới hạn sử dụng.
- Các conflict, exception và drift còn mở có owner, risk, deadline và disposition.

Nếu cùng một thông tin quan trọng có hai giá trị khác nhau mà không biết nguồn nào có thẩm quyền, người vận hành chưa có cơ sở đáng tin cậy để thực hiện thay đổi production. ORR cần ghi rõ miền dữ liệu bị ảnh hưởng, owner chịu trách nhiệm và điều kiện phải hoàn tất trước khi chấp nhận readiness.

## Duy trì nguồn hồ sơ chuẩn sau go-live

Service owner chịu trách nhiệm về tính đúng của service record và các thuộc tính reliability; data owner quản lý định nghĩa và chất lượng từng miền; system owner bảo đảm nền tảng hồ sơ hoạt động, có backup và audit; document steward cập nhật nội dung và liên kết; SRE/operations báo cáo conflict hoặc drift phát hiện trong thực tế; security/IAM quản lý quyền; change manager bảo đảm thay đổi có approval và traceability.

Rà soát data ownership matrix khi thêm hệ thống, chuyển công cụ, đổi team, thay vendor hoặc thay kiến trúc. Sau mỗi ownership transfer, release, patch, resource replacement, incident hoặc DR exercise, kiểm tra các hồ sơ liên quan đã được cập nhật ở đúng nguồn chưa. Định kỳ kiểm tra link, canonical ID, trạng thái approved/effective và thời hạn review; retire bản sao cũ và thông báo người dùng khi có phiên bản thay thế.

Thiết lập nguồn hồ sơ chuẩn để tránh tài liệu mâu thuẫn giúp người vận hành biết thông tin nào có thẩm quyền, ai chịu trách nhiệm và cách xử lý khi các bản ghi không khớp. Khi mỗi miền dữ liệu có owner, nguồn chuẩn, canonical ID, quy trình change và bằng chứng có thể truy vết, tổ chức giảm thời gian xác minh trong incident và có cơ sở vững chắc hơn cho Operational Readiness Review.
