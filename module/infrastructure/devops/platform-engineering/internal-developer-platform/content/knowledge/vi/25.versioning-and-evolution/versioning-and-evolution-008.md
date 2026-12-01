# Quay lại phiên bản nền tảng mà không làm mất trạng thái tài nguyên

## 1. Vì sao rollback nền tảng khác rollback ứng dụng?

Internal Developer Platform (IDP) là tập hợp nhiều thành phần có thể tạo và quản lý tài nguyên thay mặt cho đội phát triển: portal, API, workflow engine, catalog, policy service, provisioning adapter, controller/operator, template, pipeline và các backend lưu trạng thái. Khi một bản phát hành nền tảng gây lỗi, đội vận hành có thể cần quay lại phiên bản trước để khôi phục khả năng self-service hoặc điều khiển hạ tầng.

Khó khăn nằm ở chỗ nền tảng không chỉ xử lý request. Nó còn lưu trạng thái và điều khiển tài nguyên đã được tạo: database, cluster, namespace, queue, network, secret binding, service account và deployment. Một phiên bản mới có thể đã thay đổi schema database, định dạng workflow state, Kubernetes CRD, API contract, Terraform provider hoặc metadata resource. Nếu chỉ hạ binary về phiên bản cũ, phiên bản cũ có thể không đọc được trạng thái mới hoặc hiểu sai tài nguyên đang tồn tại.

Vì vậy, rollback nền tảng phải tách hai việc:

- **Khôi phục phiên bản phần mềm điều khiển:** quay lại portal, API, controller, workflow hoặc adapter đã phát hành trước.
- **Bảo toàn trạng thái tài nguyên:** giữ nguyên định danh, cấu hình, dữ liệu, ownership và quan hệ của các tài nguyên mà nền tảng đang quản lý.

Hai việc có liên quan nhưng không đồng nhất. Hạ phiên bản control plane không có nghĩa phải hạ phiên bản mọi tài nguyên, xóa tài nguyên được tạo sau release hoặc phục hồi toàn bộ database về snapshot cũ. Những hành động đó có thể làm mất thay đổi hợp lệ của người dùng.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, rollback cần là một quy trình phục hồi có kiểm soát. IDP phải biết release nào đang chạy, state nào đã thay đổi, tài nguyên nào bị tác động và phiên bản cũ có thể đọc/điều khiển state hiện tại hay không.

## 2. Phân biệt platform release, desired state và actual state

Một nền tảng quản lý tài nguyên thường có ít nhất ba loại trạng thái:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Platform release | Phiên bản code, schema và contract của các thành phần IDP | API `3.8.0`, controller `2.6.1`, template bundle `2026.12` |
| Desired state | Cấu hình người dùng hoặc policy yêu cầu nền tảng duy trì | 3 replica, private ingress, database profile `standard` |
| Actual state | Trạng thái quan sát được ở cloud, cluster hoặc hệ thống đích | Deployment có 3 pod, database đang chạy, route đã được tạo |

Desired state có thể nằm trong Git, catalog, database hoặc resource custom. Actual state tồn tại trong Kubernetes, cloud provider, database service hay hệ thống tích hợp. Controller so sánh hai trạng thái và thực hiện hành động để hội tụ.

Rollback nền tảng nên khôi phục code điều khiển và các contract cần thiết trong khi vẫn giữ desired state hợp lệ và actual resource hiện có. Nếu actual state đã thay đổi hợp lệ sau lần phát hành mới, không được tự ý quay nó về snapshot cũ chỉ vì muốn hạ phiên bản controller.

### 2.1. Control plane và data plane

Control plane nhận request, xác thực, lưu metadata, tính policy và điều phối thao tác. Data plane là workload, network, database hoặc tài nguyên mà người dùng sử dụng. Một số thành phần IDP có thể vừa thuộc control plane vừa chạy agent/controller trong cluster.

Khi control plane lỗi, data plane có thể vẫn phục vụ traffic bình thường. Một mục tiêu quan trọng là giữ workload đang chạy hoạt động ngay cả khi portal hoặc provisioning API tạm thời không sẵn sàng. Vì vậy, rollback control plane thường không nên kéo theo restart hàng loạt workload hay tái tạo hạ tầng.

### 2.2. Trạng thái lưu ở đâu?

Inventory trạng thái trước khi thiết kế rollback:

- Database của IDP: service catalog, request, ownership, workflow và policy metadata.
- State backend của IaC: mapping giữa resource address và resource ID ngoài thực tế.
- Kubernetes API: object, CRD, status, finalizer và annotation của controller.
- Object storage: template, artifact, state snapshot và tài liệu release.
- Secret manager: secret reference, version và binding.
- Cloud control plane: resource, IAM, network và metadata provider.
- Event/workflow store: operation đang chạy, retry, checkpoint và idempotency key.

Không phải toàn bộ trạng thái đều thuộc một database. Một bản backup database IDP không tự khôi phục được Terraform state, CRD, secret version hoặc resource thực tế ở cloud.

## 3. Những thành phần có thể thay đổi giữa hai phiên bản nền tảng

Trước khi rollback, cần biết release mới đã thay đổi những contract nào.

| Thành phần | Thay đổi có thể gặp | Rủi ro khi chạy phiên bản cũ |
|---|---|---|
| Portal/API | Request/response schema, endpoint, authorization behavior | Client hoặc workflow không tương thích |
| IDP database | Column, index, enum, serialization format | Code cũ không đọc được record mới hoặc ghi sai dữ liệu |
| Workflow engine | State format, task type, retry semantics | Workflow đang chạy không thể resume |
| Kubernetes CRD | Field mới, required field, served/storage version | API server hoặc controller cũ không hiểu object |
| Controller/operator | Reconcile logic, ownership, finalizer, defaulting | Controller cũ có thể sửa hoặc xóa resource sai |
| Terraform/IaC | Provider version, resource schema, state format | Plan/apply có thể đề xuất thay đổi hoặc recreate ngoài ý muốn |
| Template/catalog | Input schema, default, generated manifest | Dự án mới và cũ sinh cấu hình khác nhau |
| Policy engine | Policy schema, evaluation order, identity claims | Request hợp lệ bị deny hoặc request không hợp lệ được allow |
| Secret integration | Secret reference, encryption context, credential binding | Phiên bản cũ không resolve được secret hiện tại |
| Event/message schema | Payload version, event name, ordering | Consumer cũ parse sai hoặc xử lý trùng |

Rollback readiness cần có compatibility matrix cho từng thành phần. Chỉ biết container image cũ còn trong registry là chưa đủ để kết luận có thể hạ phiên bản an toàn.

## 4. Thiết kế tương thích ngược cho schema và API

Cách giảm rủi ro tốt nhất là thiết kế thay đổi để phiên bản mới và phiên bản cũ có thể cùng đọc trạng thái trong một khoảng thời gian. Điều này tạo cửa sổ rollback mà không phải đảo ngược mọi migration.

### 4.1. Expand-and-contract migration

Một migration database có thể chia thành hai giai đoạn:

1. **Expand:** thêm cột, bảng hoặc index mới theo cách không làm hỏng code cũ.
2. **Deploy compatible code:** phiên bản mới có thể đọc dữ liệu cũ và mới; nếu cần, ghi đồng thời theo quy tắc rõ ràng.
3. **Backfill:** chuyển dữ liệu theo batch, có checkpoint và kiểm tra kết quả.
4. **Switch:** chuyển code sang trường hoặc định dạng mới sau khi dữ liệu đã sẵn sàng.
5. **Contract:** chỉ xóa trường cũ sau khi rollback window kết thúc và không còn consumer phiên bản cũ.

Nếu release mới chỉ thêm trường nullable và phiên bản cũ bỏ qua trường đó, có thể rollback code mà giữ nguyên database. Nếu migration đã xóa hoặc đổi nghĩa dữ liệu cũ, rollback code có thể không còn an toàn.

### 4.2. API versioning

API giữa portal, workflow engine, provisioner và controller cần có versioning hoặc quy tắc tương thích rõ. Khi thêm field, nên ưu tiên additive change và định nghĩa default. Khi đổi semantics hoặc xóa field, cần deprecation window và consumer inventory.

Phiên bản API không nhất thiết phải trùng với version của binary. Một controller cũ có thể hỗ trợ `v1` nhưng không hiểu `v2`; một API server mới có thể tiếp tục serve cả hai version trong thời gian chuyển đổi. Compatibility matrix cần ghi rõ phiên bản client/controller nào tương tác được với phiên bản API nào.

### 4.3. Serialization và workflow state

Workflow có thể chạy qua nhiều giờ hoặc nhiều ngày. Nếu release mới đổi tên task, payload hoặc state machine, một workflow được tạo bởi phiên bản mới có thể không resume được bằng worker cũ.

Nên version hóa workflow definition và payload. Worker cũ chỉ nhận các workflow version mà nó hỗ trợ; workflow mới có thể được tạm dừng hoặc giữ ở queue cho đến khi có worker tương thích. Không sửa payload đang chạy bằng thao tác tìm-thay thế không có migration và kiểm tra.

## 5. Bảo toàn Terraform và IaC state

IaC state là mapping giữa địa chỉ resource trong cấu hình và resource ID thực tế. Nó không phải bản sao của hạ tầng. Khôi phục một state file cũ không tự khôi phục cloud resource; nó có thể làm mất mapping tới resource đã tạo sau snapshot.

Ví dụ, release mới của provisioner đã tạo database `orders-prod-02` và cập nhật state backend. Nếu rollback provisioner rồi phục hồi state file cũ không có resource này, Terraform có thể xem database là unmanaged. Một lần apply tiếp theo có thể tạo resource trùng, bỏ sót resource hoặc đề xuất thay đổi ngoài dự kiến.

Các nguyên tắc bảo vệ:

- Lưu state trong backend có versioning, locking và encryption.
- Backup state trước migration hoặc thay đổi provider/schema.
- Ghi lại Terraform CLI, provider lockfile, module version và workspace.
- Không phục hồi state snapshot cũ chỉ để đồng bộ với binary cũ.
- Kiểm tra state lineage, serial và resource mapping trước khi dùng state backup.
- Chạy plan ở chế độ review sau khi rollback; không tự động apply plan cũ.
- Nếu state format cần chuyển đổi, dùng công cụ migration tương thích và backup có thể khôi phục.
- Không xóa resource thực tế chỉ vì state mapping tạm thời bị thiếu.

### 5.1. State lock và thao tác đang chạy

Trước khi rollback provisioner, cần dừng hoặc drain các operation đang chạy và giữ state lock theo cơ chế backend. Nếu hai phiên bản provisioner cùng thao tác một state, chúng có thể ghi đè hoặc tạo mapping không nhất quán.

Lock không thay thế backup hoặc kiểm tra compatibility. Nó chỉ điều phối quyền ghi đồng thời trong phạm vi mà backend hỗ trợ.

### 5.2. Plan cũ không phải bằng chứng an toàn

Một Terraform plan được tạo trước khi state hoặc actual resource thay đổi có thể đã lỗi thời. Không nên tái sử dụng plan binary cũ sau rollback nếu provider, state serial, credentials hoặc resource đã thay đổi. Hãy tạo plan mới từ cấu hình và state hiện tại, review diff và yêu cầu approval theo policy.

## 6. Bảo toàn Kubernetes resource và CRD

IDP controller/operator có thể quản lý custom resource như `ServiceBlueprint`, `DatabaseClaim` hoặc `Environment`. CRD định nghĩa schema và các phiên bản API được Kubernetes API server phục vụ.

Một phiên bản operator mới có thể thêm field, đổi default hoặc chuyển storage version. Hạ operator về phiên bản cũ có thể nguy hiểm nếu CRD hiện tại đã lưu object theo schema mà controller cũ không hiểu.

Trước khi rollback cần kiểm tra:

- CRD version nào đang được serve và version nào là storage version.
- Object đã được convert sang storage version mới chưa.
- Controller cũ có đọc và ghi được các field hiện tại không.
- Conversion webhook có tương thích với phiên bản API server/CRD không.
- Finalizer và owner reference có thể được controller cũ xử lý đúng không.
- Reconcile loop cũ có tạo drift hoặc xóa resource do không hiểu field mới không.

### 6.1. Không hạ CRD một cách mù quáng

Rollback deployment của operator không đồng nghĩa phải hạ CRD ngay. Có thể giữ CRD tương thích mới trong khi chạy controller cũ nếu schema và served versions hỗ trợ. Nhưng cần kiểm tra kỹ vì controller cũ có thể ghi object làm mất field mà nó không biết.

Nếu cần đổi storage version hoặc chuyển đổi object, phải có migration được thử nghiệm, backup object và kế hoạch khôi phục. Không xóa CRD khi còn custom resource; hành động đó có thể xóa cả object và kích hoạt xóa tài nguyên phụ thuộc vào finalizer/controller.

### 6.2. Reconciliation sau rollback

Controller thường liên tục so sánh desired state với actual state. Sau khi hạ phiên bản, cần theo dõi reconcile diff và event. Nếu controller cũ diễn giải desired state khác, nó có thể liên tục sửa cấu hình hoặc tạo resource mới.

Có thể tạm dừng một số workflow hoặc reconciliation trong cửa sổ bảo trì theo cơ chế được hỗ trợ, nhưng không nên tắt controller vô thời hạn. Cần có owner, thời hạn và điều kiện bật lại; sau rollback, reconcile phải được kiểm tra trên phạm vi nhỏ trước.

## 7. Release bundle và metadata cần lưu

Mỗi bản phát hành IDP nên có một release bundle bất biến để có thể tái dựng chính xác phiên bản trước.

Release bundle nên ghi:

- Version và digest của từng service/container image.
- Source commit, build provenance và artifact signature.
- Helm chart/Kustomize bundle và manifest đã áp dụng.
- API/CRD versions và compatibility matrix.
- Database schema version và migration ID đã chạy.
- Workflow definition version và serialization version.
- Terraform CLI/provider/module lock versions.
- Template/catalog bundle version.
- Policy bundle version và cấu hình feature flag.
- State backup references, timestamp và checksum.
- Deployment environment, cluster/account và operation ID.

Ví dụ metadata khái niệm:

```yaml
platformRelease:
  release: idp-4.7.2
  components:
    api:
      imageDigest: sha256:api-digest
    workflowWorker:
      imageDigest: sha256:worker-digest
    resourceController:
      imageDigest: sha256:controller-digest
  contracts:
    apiSchema: v3
    crdStorageVersion: v1
    workflowState: v5
    databaseSchema: 42
    terraformProviderLock: provider-lock-18
  stateReferences:
    idpDatabaseBackup: backup-2026-12-01-0300
    terraformBackendVersion: state-version-882
  compatibility:
    previousRelease: idp-4.7.1
    rollbackSupported: true
```

Đây là ví dụ minh họa. Metadata cần phản ánh phiên bản thực tế và được lưu cùng release record; không tự suy ra khả năng rollback chỉ từ trường `rollbackSupported` nếu preflight chưa xác minh state và compatibility.

## 8. Quy trình rollback có bảo toàn trạng thái

Rollback nên được thực hiện qua workflow có operation ID, preflight, approval và verification. Các bước tham khảo:

1. **Declare incident/change:** ghi lý do, triệu chứng, phạm vi và release đích.
2. **Freeze risky writes:** tạm dừng các thay đổi control-plane có thể làm state biến đổi trong lúc rollback; workload đang chạy tiếp tục phục vụ nếu an toàn.
3. **Inventory operations:** xác định provisioning, migration, workflow và reconcile đang chạy; drain hoặc checkpoint theo cơ chế hỗ trợ.
4. **Capture state:** backup database/state backend/CRD và lưu checksum, version, timestamp.
5. **Check compatibility:** xác minh phiên bản đích đọc được schema, API, workflow state và resource hiện tại.
6. **Prepare rollback bundle:** chọn image, chart, manifest, policy và cấu hình đúng digest/version.
7. **Canary control plane:** rollback một instance hoặc một cell không nhận toàn bộ traffic; kiểm tra read path và reconcile ở phạm vi an toàn.
8. **Switch control plane:** chuyển traffic/worker về release đích sau khi preflight đạt.
9. **Resume carefully:** mở lại operation queue và reconciliation theo thứ tự; tránh chạy lại side effect đã hoàn thành.
10. **Verify:** so sánh resource inventory, state mapping, API health, drift, workflow và user-facing SLI.
11. **Close and record:** lưu kết quả, state reference, resource diff, người phê duyệt và giới hạn còn lại.

```mermaid
flowchart TD
    A[Incident: select target platform release] --> B[Freeze risky control-plane writes]
    B --> C[Inventory active operations and controllers]
    C --> D[Backup database, IaC state and CRD objects]
    D --> E[Check backward compatibility]
    E --> F{Can target read current state?}
    F -->|No| G[Block rollback; migrate forward or restore through tested recovery]
    F -->|Yes| H[Prepare immutable rollback bundle]
    H --> I[Canary old control plane]
    I --> J{Health and reconciliation safe?}
    J -->|No| K[Stop and contain; choose recovery plan]
    J -->|Yes| L[Switch traffic and workers]
    L --> M[Resume queues and reconciliation]
    M --> N[Verify resource inventory and state mappings]
    N --> O[Record outcome and close incident]
```

Không phải mọi hệ thống đều cần dừng mọi thao tác ghi. Freeze cần giới hạn vào các thay đổi có thể gây xung đột state; nếu dừng quá rộng có thể làm gián đoạn self-service không cần thiết. Phạm vi freeze phải được xác định trong runbook của nền tảng.

## 9. Khi nào chỉ rollback code, khi nào phải phục hồi state?

Không nên phục hồi snapshot chỉ vì một release mới bị lỗi. Hãy chọn hành động theo loại thay đổi và bằng chứng.

| Tình huống | Hướng xử lý ưu tiên | Vì sao |
|---|---|---|
| Lỗi UI/API không làm đổi schema hoặc resource | Rollback code/config | State vẫn tương thích; không cần phục hồi dữ liệu |
| Controller mới gây reconcile sai nhưng resource còn đúng | Dừng rollout, rollback controller sau compatibility check | Tránh thay đổi thêm lên actual resource |
| Database IDP đã expand schema tương thích | Rollback application code, giữ schema mới | Tránh mất record tạo sau release |
| Migration phá vỡ tương thích | Không hạ code trực tiếp; roll forward hoặc phục hồi theo kế hoạch dữ liệu | Code cũ không đọc được schema mới |
| IaC provider state format thay đổi | Dùng state migration/restore đã kiểm thử và provider tương thích | State cũ có thể không ánh xạ đúng resource hiện tại |
| CRD mới có field controller cũ không hiểu | Giữ controller tương thích hoặc chuyển đổi object có kiểm soát | Controller cũ có thể làm mất field hoặc reconcile sai |
| Resource thực tế bị xóa hoặc hỏng | Resource recovery riêng từ backup/snapshot | Rollback control plane không tái tạo dữ liệu/resource đã mất |
| Workflow bị thực hiện một phần | Resume từ checkpoint hoặc reconcile idempotent | Chạy lại toàn bộ có thể tạo resource trùng hoặc side effect lặp |

Nếu target version không đọc được trạng thái hiện tại, lựa chọn an toàn có thể là roll forward bằng hotfix hoặc migration tương thích. Rollback không phải mục tiêu bắt buộc bằng mọi giá.

## 10. Quản lý workflow và operation đang chạy

Provisioning workflow có thể ở trạng thái giữa chừng khi release mới bị rollback. Ví dụ, cloud database đã được tạo nhưng catalog record chưa được ghi; hoặc resource đã được tạo và state backend cập nhật nhưng operation status chưa chuyển sang complete.

Mỗi operation nên có:

- Operation ID và idempotency key.
- Phiên bản workflow definition và worker đã thực hiện.
- Checkpoint của từng bước.
- Resource IDs được tạo hoặc thay đổi.
- External side effect đã hoàn thành.
- Retry count và kết quả gần nhất.
- Trạng thái compensation hoặc cleanup nếu có.

Khi rollback, cần phân loại operation:

- **Completed:** không chạy lại; chỉ xác minh kết quả.
- **Not started:** có thể giữ queue hoặc chạy bằng worker tương thích.
- **In progress:** drain, checkpoint hoặc chờ hoàn tất nếu an toàn.
- **Partially completed:** resume từ checkpoint hoặc chạy reconciliation idempotent.
- **Failed/unknown:** kiểm tra resource thực tế trước khi retry.

Không suy luận rằng workflow status `failed` nghĩa là không có resource nào được tạo. Một API timeout có thể xảy ra sau khi provider đã tạo resource thành công. Trước khi retry, hãy tìm resource theo idempotency key, operation label hoặc provider request ID.

## 11. Giữ nguyên resource identity, ownership và metadata

Resource identity là mối nối giữa catalog, IaC state và tài nguyên thực tế. Nếu rollback làm thay đổi ID, owner hoặc relation, IDP có thể tạo resource trùng hoặc mất khả năng quản lý tài nguyên cũ.

Các metadata cần bảo toàn:

- Resource ID và provider ID.
- Team/project/service owner.
- Environment, region và tenant.
- Dependency và consumer relationships.
- Data classification và retention.
- Tags/labels dùng cho billing, policy và inventory.
- Secret/certificate references.
- Creation time, lifecycle state và operation history.

Không dùng phiên bản controller làm nguồn duy nhất cho ownership. Ownership nên được lưu trong catalog hoặc metadata có nguồn có thẩm quyền và được kiểm tra với actual resource. Khi chuyển release, các controller cũ/mới phải hiểu cùng resource identity hoặc có migration rõ ràng.

## 12. Rollback controller và reconciliation an toàn

Controller là thành phần nhạy cảm vì nó liên tục tác động lên actual state. Một bug trong reconcile logic có thể làm nhiều tài nguyên thay đổi ngay cả khi API vẫn khỏe.

Trước khi hạ controller:

- Kiểm tra resource type và CRD version mà controller quản lý.
- Kiểm tra field mới, default mới và status condition đã được ghi.
- Xác minh controller cũ không xóa hoặc reset field mà nó không hiểu.
- Dừng rollout controller mới và tránh hai phiên bản cùng reconcile một resource nếu không hỗ trợ.
- Kiểm tra leader election và ownership của reconcile loop.
- Xác minh finalizer và deletion behavior.
- Chạy canary trên một nhóm resource không quan trọng hoặc môi trường staging tương đương.

Sau rollback, quan sát event, reconcile error, resource diff và provider API call. Nếu controller cũ bắt đầu tạo drift, dừng reconcile theo cơ chế an toàn, cô lập phạm vi và chọn phiên bản tương thích hoặc hotfix. Không để hai controller khác phiên bản cùng quản lý một resource set nếu không có cơ chế coordination rõ ràng.

## 13. Backup và restore: điều gì cần bảo vệ?

Backup chỉ hữu ích khi có thể xác định nó chứa trạng thái nào, tại thời điểm nào và restore có tạo ra trạng thái nhất quán hay không.

| State domain | Bằng chứng backup | Kiểm tra restore |
|---|---|---|
| IDP database | Snapshot/PITR, schema version, timestamp | Khôi phục trong môi trường thử nghiệm, kiểm tra record và foreign key |
| IaC state | Backend version, serial/lineage, encryption | Kiểm tra resource mapping và tạo plan không phá hủy |
| Kubernetes/CRD | Object export, CRD schema/version, cluster backup | Kiểm tra conversion, owner reference và finalizer |
| Workflow/event store | Queue snapshot, checkpoint, idempotency records | Xác minh không phát lại side effect đã hoàn tất |
| Secret metadata | Secret version/reference và key recovery process | Kiểm tra consumer có thể resolve đúng secret mà không lộ giá trị |
| Artifact/config | Image digest, chart, manifest, policy bundle | Xác minh chữ ký và khả năng triển khai đúng release |

### 13.1. Snapshot nhất quán

Nếu backup nhiều state domain, cần biết thứ tự và thời điểm để chúng tương thích. Database snapshot lúc 10:00 và Terraform state backup lúc 10:30 có thể mô tả hai trạng thái khác nhau nếu provisioning đã chạy trong khoảng đó.

Có thể freeze operation, tạo checkpoint hoặc lưu một release/operation watermark để liên kết snapshot. Với hệ thống phân tán, không nên giả định một snapshot đồng thời tuyệt đối nếu công cụ không hỗ trợ; hãy ghi rõ khoảng thời gian và cách reconcile sau restore.

### 13.2. Restore không phải lựa chọn mặc định

Restore database cũ có thể làm mất request, approval, resource record hoặc operation mới. Restore Terraform state cũ có thể làm mất mapping. Restore Kubernetes snapshot cũ có thể ghi đè resource thay đổi hợp lệ sau snapshot. Chỉ restore khi xác định được dữ liệu cần phục hồi, phạm vi mất dữ liệu được chấp nhận và kế hoạch reconcile với actual resource.

## 14. Feature flags và rollout theo cell

Feature flag có thể giảm nhu cầu rollback toàn bộ release. Nếu lỗi nằm trong một capability mới như provisioning một loại database, có thể disable capability đó trong khi giữ API và các workflow không bị ảnh hưởng.

Feature flag cần:

- Owner, phạm vi và môi trường áp dụng.
- Default state và điều kiện bật/tắt.
- Audit thay đổi và người phê duyệt.
- Tương thích với database/API schema hiện tại.
- Kế hoạch xóa flag sau khi rollout ổn định.

Với nền tảng phục vụ nhiều nhóm, có thể triển khai theo cell/tenant ring: internal, pilot team, nhóm đại diện rồi mở rộng. Nếu một cell gặp lỗi, chỉ rollback cell đó nếu state và resource boundary độc lập. Nếu các cell dùng chung database schema hoặc controller toàn cluster, cần đánh giá blast radius trước khi giả định rollback riêng biệt.

## 15. Preflight checklist trước khi rollback

Trước khi thực hiện, người vận hành cần có câu trả lời cho các câu hỏi sau:

- Release đích và digest của mọi component đã được xác định chưa?
- Database schema hiện tại có tương thích với code đích không?
- Có migration nào phá vỡ tương thích đã chạy không?
- API/CRD/workflow state có version nào mới mà bản cũ không hiểu không?
- Terraform state, provider lockfile và backend version đã được ghi nhận chưa?
- Controller nào đang quản lý resource; có reconcile hoặc provisioning operation đang chạy không?
- Có backup phù hợp và đã kiểm tra restore path chưa?
- Resource inventory, owner, provider ID và dependency mapping có đầy đủ không?
- Credential, policy và secret reference có tương thích với release đích không?
- Có cách canary và quan sát drift trước khi chuyển toàn bộ traffic không?
- Có kế hoạch nếu rollback không đạt hoặc state không tương thích không?
- Ai phê duyệt và ai điều phối incident?

Nếu thiếu bằng chứng về state compatibility hoặc backup, không nên tuyên bố rollback an toàn. Cần chặn bước phá hủy và chọn phương án phục hồi khác.

## 16. Ví dụ xuyên suốt: rollback IDP sau khi controller tạo resource sai

Giả sử IDP release `4.7.2` nâng controller quản lý `DatabaseClaim`. Sau rollout, controller mới áp dụng default storage class không đúng cho một số request. Một số database đã được tạo; các request khác đang ở trạng thái provisioning. Đội vận hành muốn quay lại `4.7.1`.

**Bước 1 — Xác định tác động:** dừng rollout `4.7.2`, liệt kê DatabaseClaim được tạo hoặc thay đổi từ thời điểm release, xác định operation đã hoàn tất, đang chạy và thất bại. Workload đang dùng database tiếp tục hoạt động.

**Bước 2 — Bảo toàn state:** ghi release bundle, CRD version, database schema version, IaC state version và resource IDs. Backup IDP database, state backend và object CRD theo quy trình. Không xóa database đã tạo.

**Bước 3 — Kiểm tra compatibility:** xác minh `4.7.1` controller hiểu CRD và fields hiện tại. Nếu CRD đã chuyển storage version hoặc controller cũ sẽ bỏ field mới, cần migration/compatibility bridge trước khi hạ controller.

**Bước 4 — Drain operation:** dừng nhận request provisioning mới cho loại resource bị lỗi. Operation chưa bắt đầu được giữ lại; operation đang chạy được checkpoint hoặc chờ trạng thái provider rõ ràng. Operation đã tạo database nhưng chưa cập nhật catalog được reconcile theo provider ID, không tạo lại database.

**Bước 5 — Canary rollback:** triển khai controller `4.7.1` trong phạm vi canary, kiểm tra nó chỉ đọc và reconcile đúng resource. Theo dõi event, finalizer, API call và state diff.

**Bước 6 — Chuyển toàn bộ:** nếu canary an toàn, chuyển controller/workflow worker về release tương thích, giữ schema và state hiện tại. Không phục hồi database snapshot cũ và không apply Terraform plan cũ.

**Bước 7 — Reconcile:** chạy đối soát desired/actual state, cập nhật catalog cho resource đã tạo, tiếp tục operation còn chờ bằng worker tương thích và xác minh database được giữ nguyên.

**Bước 8 — Đóng incident:** xác minh số resource, provider ID, owner, storage class, connection và service health. Lưu release/operation history và tạo hotfix để sửa default trước lần phát hành tiếp theo.

| Thành phần | Hành động rollback | Trạng thái cần giữ |
|---|---|---|
| Portal/API | Hạ về release `4.7.1` nếu API tương thích | Service catalog và request history |
| Database IDP | Giữ schema hiện tại nếu tương thích | Resource records, owner, operation IDs |
| CRD | Giữ version tương thích hoặc chuyển đổi có kiểm soát | DatabaseClaim và status/metadata |
| Controller | Rollback sau canary | Database đã tạo và actual configuration |
| IaC state | Giữ state hiện tại; chỉ migrate nếu định dạng bắt buộc | Mapping tới provider resource IDs |
| Workflow | Resume từ checkpoint tương thích | Idempotency và external side effects |

Ví dụ này cho thấy có thể rollback phần mềm điều khiển mà không xóa hoặc tạo lại tài nguyên. Trạng thái mới chỉ được phục hồi riêng khi có bằng chứng nó đã hỏng và có recovery plan được phê duyệt.

## 17. Xác minh sau rollback

Sau khi release cũ hoạt động, cần xác minh cả control plane và resource state.

### 17.1. Kiểm tra control plane

- Portal/API availability và latency.
- Authentication, authorization và policy evaluation.
- Workflow worker nhận và xử lý operation đúng version.
- Controller leader election và reconcile success.
- Catalog query, resource lookup và ownership resolution.
- Secret manager, token broker và integration connectivity.

### 17.2. Kiểm tra resource state

- Số lượng resource trước/sau rollback theo loại và environment.
- Provider ID và resource ID không thay đổi ngoài kế hoạch.
- Owner, team, project, tags và dependency mapping được giữ nguyên.
- IaC state không có resource bị quên hoặc mapping trùng.
- Kubernetes CRD/object không mất field và finalizer.
- Database, storage, network và identity thực tế không bị xóa hoặc recreate.
- Operation không bị thực hiện lặp hoặc để trạng thái không xác định.

### 17.3. Kiểm tra drift và người dùng

Chạy reconciliation có kiểm soát và xem diff trước khi cho phép sửa hàng loạt. Kiểm tra một số luồng self-service đại diện, xác nhận developer vẫn nhìn thấy tài nguyên đúng owner và có thể tiếp tục quản lý. Theo dõi alert, support ticket và SLI trong một khoảng quan sát phù hợp.

Rollback chỉ được xem là thành công khi control plane ổn định và trạng thái tài nguyên được bảo toàn hoặc sai lệch đã được xử lý theo kế hoạch.

## 18. Audit, metrics và cải thiện khả năng rollback

Mỗi lần rollback cần có record để có thể tái dựng quyết định và cải thiện release engineering.

Record nên gồm:

- Incident/change ID và người điều phối.
- Release hiện tại và release đích cùng artifact digest.
- Component/schema/API/CRD/workflow versions.
- State backup references và checksum.
- Operation được freeze, drain, resume hoặc retry.
- Resource inventory trước/sau và diff.
- Approval, preflight result và compatibility evidence.
- Thời gian thực hiện, lỗi, verification result và action còn lại.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Rollback readiness | Tỷ lệ release có bundle, compatibility matrix và state backup | Có đủ bằng chứng để quay lại không? |
| Recovery time | Thời gian từ quyết định tới control plane ổn định | Nền tảng phục hồi nhanh tới đâu? |
| State integrity | Số resource mất mapping, trùng, recreate ngoài ý muốn hoặc drift | Trạng thái tài nguyên có được giữ đúng không? |
| Workflow safety | Operation bị lặp, stuck hoặc không xác định sau rollback | Workflow có thể resume an toàn không? |
| Compatibility | Số rollback bị chặn do schema/API/CRD không tương thích | Release có giữ backward compatibility không? |
| Backup quality | Restore test success và thời gian khôi phục theo state domain | Backup có dùng được khi cần không? |
| User impact | Self-service downtime, resource operation delay và ticket phát sinh | Developer bị ảnh hưởng ở mức nào? |

Thử nghiệm rollback định kỳ trong môi trường đại diện giúp phát hiện sớm vấn đề về schema, state và controller behavior. Không nên chỉ kiểm tra lệnh deploy image cũ; cần xác minh resource mapping và reconciliation.

## 19. Những sai lầm thường gặp

- **Coi rollback binary là rollback toàn nền tảng:** database, CRD, IaC state và workflow có thể đã tiến hóa. Hãy kiểm tra từng state domain.
- **Restore database snapshot cũ ngay lập tức:** có thể mất request và resource record mới. Hãy ưu tiên rollback code khi schema còn tương thích.
- **Phục hồi Terraform state cũ mà không đối chiếu resource:** có thể làm resource bị quên hoặc tạo trùng. Hãy kiểm tra mapping và plan mới.
- **Hạ CRD cùng lúc với controller:** object hiện tại có thể không tương thích hoặc bị xóa. Hãy đánh giá served/storage version và conversion.
- **Chạy lại toàn bộ workflow sau rollback:** có thể tạo database, secret hoặc webhook side effect trùng. Hãy resume từ checkpoint và dùng idempotency.
- **Để hai controller khác phiên bản cùng reconcile:** chúng có thể ghi đè trạng thái của nhau. Hãy điều phối leader và rollout rõ ràng.
- **Dùng plan hoặc manifest cũ không kiểm tra:** actual resource có thể đã thay đổi. Hãy tạo diff mới từ state hiện tại.
- **Không giữ release bundle bất biến:** không thể tái dựng phiên bản cũ chính xác. Hãy lưu digest, chart, policy và toolchain version.
- **Chỉ kiểm tra API health:** resource có thể bị drift hoặc mất owner. Hãy xác minh resource inventory và state mapping.
- **Đóng incident trước khi reconcile ổn định:** lỗi có thể xuất hiện sau khi controller tiếp tục hoạt động. Hãy quan sát drift và operation queue.

## 20. Kết luận

Rollback IDP an toàn đòi hỏi tách phiên bản phần mềm điều khiển khỏi trạng thái tài nguyên mà nền tảng quản lý. Trước khi hạ phiên bản, cần inventory database schema, workflow state, Kubernetes CRD, Terraform state, policy, secret reference và operation đang chạy. Thiết kế expand-and-contract, API versioning và release bundle bất biến tạo khả năng tương thích ngược để rollback code mà vẫn giữ trạng thái hợp lệ.

Khi thực hiện, hãy freeze các thay đổi rủi ro, backup đúng state domain, kiểm tra compatibility, canary controller cũ, resume operation theo checkpoint và xác minh resource identity cùng desired/actual state. Chỉ phục hồi snapshot hoặc migrate state khi có bằng chứng và recovery plan riêng. Cách làm này giúp nền tảng có thể quay lại phiên bản ổn định mà không làm mất tài nguyên, ownership, dữ liệu hoặc lịch sử vận hành của các nhóm phát triển.
