# Di chuyển metadata và trạng thái công việc có kiểm chứng

## Thay đổi mô hình dữ liệu mà vẫn giữ được tính liên tục

Internal Developer Platform (IDP) lưu và trao đổi nhiều loại metadata: service catalog, owner, tenant, project, environment, resource profile, template version, artifact reference, deployment record, policy binding và trạng thái workflow. Các thành phần này thường được sử dụng đồng thời bởi Portal, API, controller, pipeline, worker và hệ thống quan sát. Khi mô hình metadata thay đổi, Platform cần di chuyển dữ liệu mà vẫn duy trì khả năng đọc, ghi và vận hành của các thành phần đang chạy.

Một thay đổi schema có thể đơn giản như đổi tên trường owner thành ownerTeamId, hoặc phức tạp hơn như chuyển quan hệ từ một owner duy nhất sang nhiều contributor, chuẩn hóa tên environment, tách một trường status thành desired state và observed state, hay chuyển workflow engine sang mô hình operation có version. Nếu chỉ sửa schema và cập nhật một service, các thành phần còn lại có thể tiếp tục ghi định dạng cũ, đọc sai dữ liệu hoặc hiển thị trạng thái không còn đúng.

Di chuyển metadata (metadata migration) là quá trình chuyển dữ liệu và hợp đồng giữa các phiên bản mô hình. Trạng thái công việc có kiểm chứng (verifiable work status) là cách ghi nhận tiến độ và kết quả bằng các sự kiện, bằng chứng và phép kiểm tra có thể truy xuất. Hai khả năng này cần đi cùng nhau: sau migration, Platform phải biết dữ liệu đã chuyển tới đâu, bản ghi nào hợp lệ, workflow nào đang chạy và trạng thái nào đã được xác minh.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, metadata migration hỗ trợ tiến hóa service catalog, project template, resource model và policy. Trạng thái có kiểm chứng giúp Portal và operator biết một thao tác provisioning, migration, deployment hoặc decommission đã thực sự hoàn tất hay chỉ mới được yêu cầu.

Một quy trình đáng tin cậy cần trả lời:

- Schema cũ và schema mới khác nhau ở đâu?
- Những producer và consumer nào đang sử dụng metadata đó?
- Có thể chạy đồng thời phiên bản cũ và mới trong bao lâu?
- Bản ghi nào đã được migrate, bản ghi nào lỗi hoặc cần xử lý thủ công?
- Làm thế nào chứng minh dữ liệu mới giữ nguyên ý nghĩa nghiệp vụ?
- Trạng thái workflow được cập nhật bởi thành phần nào và dựa trên bằng chứng nào?
- Nếu worker crash, event đến trễ hoặc hệ thống đích thay đổi ngoài dự kiến, trạng thái có được khôi phục chính xác không?

## Phân biệt các loại version và trạng thái

### Schema version, object version và application version

Một hệ thống thường có nhiều loại version cùng tồn tại. Không nên dùng một trường version cho mọi mục đích.

| Loại version | Mô tả | Ví dụ |
|---|---|---|
| Schema version | Phiên bản cấu trúc và ý nghĩa của metadata | service-catalog schema v2 |
| Object version | Phiên bản của một bản ghi cụ thể | service revision 18 |
| API version | Hợp đồng request/response của API | platform API v1 |
| Event version | Cấu trúc và ý nghĩa của event | workspace.created v2 |
| Template version | Phiên bản template dùng tạo project hoặc resource | node-service template 3.4 |
| Application version | Phiên bản phần mềm đang chạy | catalog-api 2.8.0 |
| Migration version | Phiên bản migration đã áp dụng | migration 2026.12.05 |

Schema version trả lời metadata được biểu diễn theo quy tắc nào. Object version giúp phát hiện một bản ghi đã thay đổi kể từ lần đọc trước. API và event version điều khiển khả năng tương thích giữa producer và consumer. Application version mô tả binary đang chạy, không tự cho biết dữ liệu đã được chuyển đổi hay chưa.

Ví dụ, catalog-api phiên bản 2.8.0 có thể đọc cả schema v1 và v2 trong giai đoạn chuyển đổi. Một service record có schemaVersion=2 và objectVersion=18. Việc application đã nâng phiên bản không chứng minh tất cả record đã migrate.

### Metadata version khác với business version

Service có thể có business version hoặc release version như 2.8.0. Metadata của service có thể được chỉnh sửa nhiều lần mà không tạo release mới. Ví dụ, owner team thay đổi hoặc service được gắn thêm dependency không nhất thiết làm thay đổi artifact.

Hãy tách:

- Artifact/application version: phần mềm được build và triển khai.
- Service metadata version: cấu trúc hoặc revision của bản ghi catalog.
- Resource configuration revision: cấu hình runtime hoặc desired state.
- Workflow definition version: logic điều phối công việc.
- Workflow execution version: phiên bản cụ thể của một lần chạy.

Nếu các version bị gộp, audit và rollback sẽ khó xác định thay đổi nào đã xảy ra.

### Desired state, observed state và verification state

Một thao tác provisioning có thể có ba góc nhìn:

- **Desired state**: người dùng hoặc policy yêu cầu trạng thái nào.
- **Observed state**: hệ thống đích hiện đang ở trạng thái nào.
- **Verification state**: bằng chứng đã được kiểm tra và xác nhận tới mức nào.

Ví dụ, desired state của workspace là RUNNING. Controller gửi lệnh tạo namespace và deployment. Kubernetes đã tạo namespace nhưng Pod vẫn chưa Ready; observed state chưa đáp ứng yêu cầu. Portal không nên hiển thị workspace đã sẵn sàng chỉ vì API tạo namespace trả thành công.

Verification state có thể là PENDING, VERIFIED, FAILED hoặc STALE. Nó cho biết lần kiểm tra gần nhất đã chứng minh điều gì và dữ liệu đó còn mới hay không.

## Xác định phạm vi metadata cần di chuyển

### Lập inventory trước khi thay schema

Trước khi thay đổi metadata, cần tìm tất cả nơi lưu, tạo, đọc, biến đổi và xuất dữ liệu. Với một service catalog, inventory có thể gồm:

- Catalog database và API.
- Developer Portal và CLI.
- Project template và scaffolder.
- Pipeline, workflow engine và background worker.
- Policy engine và authorization service.
- Kubernetes controller hoặc cloud provisioner.
- Observability collector, dashboard và alert router.
- Export, reporting, billing và audit pipeline.
- Integration webhook và event consumer.
- Script vận hành hoặc công cụ migration đã được phê duyệt.

Không chỉ tìm tên trường trong database. Một field có thể được sao chép vào event payload, cache, search index, config file, template output hoặc báo cáo. Nếu chỉ migrate database, các bản sao có thể tiếp tục mang semantics cũ.

### Phân loại dữ liệu và mức độ quan trọng

Metadata có thể được phân nhóm:

| Nhóm | Ví dụ | Yêu cầu migration |
|---|---|---|
| Identity và ownership | tenantId, ownerTeamId, membership | Giữ đúng ranh giới quyền và lịch sử |
| Catalog metadata | service name, system, lifecycle, dependency | Bảo toàn liên kết và khả năng tìm kiếm |
| Provisioning metadata | profile, region, resource size | Không thay đổi ý nghĩa resource request |
| Runtime metadata | environment, cluster, namespace | Giữ đúng mapping tới tài nguyên thực |
| Workflow metadata | operation ID, state, step, retry count | Không làm mất tiến độ hoặc chạy lặp side effect |
| Audit metadata | actor, timestamp, policy reference | Giữ tính toàn vẹn và khả năng truy xuất |
| Derived data | search index, cache, dashboard model | Có thể rebuild từ nguồn authoritative |

Phân loại giúp quyết định thứ tự migration, retention, kiểm tra và rollback. Audit, entitlement và ownership thường cần kiểm soát chặt hơn cache hoặc search index có thể tái tạo.

### Xác định source of truth

Một giá trị có thể xuất hiện ở nhiều hệ thống. Cần chỉ rõ nơi nào có thẩm quyền:

- Identity provider là nguồn danh tính và group membership.
- Service catalog là nguồn service ownership và metadata sản phẩm theo hợp đồng của tổ chức.
- Policy engine hoặc entitlement store là nguồn quyết định quyền hiệu lực.
- Workflow store là nguồn trạng thái operation.
- Hệ thống runtime là nguồn observed state của workload.
- Audit store là nguồn bằng chứng lịch sử.

Không nên để migration chọn giá trị ngẫu nhiên giữa các bản sao. Nếu owner trong catalog khác owner trong cache hoặc template output, cần xác định nguồn authoritative và cách xử lý xung đột.

### Lập bản đồ schema cũ sang schema mới

Một migration cần ghi rõ:

- Field cũ và field mới.
- Thay đổi kiểu dữ liệu, cardinality hoặc semantics.
- Giá trị mặc định và cách xử lý null.
- Quy tắc chuyển đổi và chuẩn hóa.
- Quan hệ cần tạo hoặc xóa.
- Consumer cần nâng cấp.
- Điều kiện validation.
- Cách xử lý dữ liệu không thể ánh xạ tự động.

Ví dụ, schema cũ có một trường owner dạng string:

~~~yaml
service:
  name: orders-api
  owner: team-commerce
  environment: prod
~~~

Schema mới tách owner thành một định danh team và chuẩn hóa environment:

~~~yaml
service:
  name: orders-api
  ownerTeamId: team-commerce
  environments:
    - production
  schemaVersion: 2
~~~

Đây không chỉ là đổi tên field. Nếu owner cũ chứa email cá nhân, group name hoặc alias không ổn định, migration cần tra identity/catalog mapping để tìm team ID hợp lệ. Nếu environment có các giá trị prod, prd và live, cần một bảng mapping đã được xác nhận.

## Thiết kế migration tương thích

### Expand-contract pattern

Expand-contract là cách tiến hóa schema theo nhiều giai đoạn để phiên bản cũ và mới có thể cùng hoạt động trong một khoảng chuyển tiếp.

**Expand:**

- Thêm field hoặc cấu trúc mới.
- Giữ field cũ để consumer hiện tại chưa bị lỗi.
- Nâng cấp reader để hiểu cả định dạng cũ và mới.
- Bắt đầu ghi field mới hoặc dual-write có kiểm soát.

**Migrate:**

- Chuyển dữ liệu cũ sang cấu trúc mới.
- Backfill theo batch có checkpoint.
- Đối chiếu dữ liệu và sửa trường hợp lỗi.
- Theo dõi producer nào còn ghi định dạng cũ.

**Contract:**

- Ngừng ghi định dạng cũ.
- Xác nhận không còn consumer đọc field cũ.
- Xóa field cũ hoặc compatibility adapter.
- Tăng schema version và cập nhật tài liệu/hợp đồng.

Không nên xóa field cũ ngay khi đã thêm field mới. Các instance application chưa được nâng cấp có thể vẫn cần đọc hoặc ghi field cũ.

### Tương thích ngược và tương thích xuôi

Backward compatibility nghĩa là consumer mới có thể đọc dữ liệu cũ hoặc tương tác với producer cũ theo hợp đồng đã định. Forward compatibility nghĩa là consumer cũ có thể bỏ qua hoặc chịu được phần mở rộng từ producer mới trong giới hạn đã thiết kế.

Ví dụ, thêm một field optional thường dễ tương thích hơn việc đổi kiểu của field hiện có. Tuy nhiên, consumer cũ có thể từ chối field lạ nếu schema validation quá nghiêm. Một enum mới có thể làm consumer cũ lỗi nếu không có nhánh xử lý unknown value.

Trước khi rollout, cần xác định ma trận:

| Producer | Consumer | Câu hỏi cần xác minh |
|---|---|---|
| Cũ | Cũ | Hành vi hiện tại vẫn hoạt động |
| Mới | Cũ | Consumer cũ có chịu được dữ liệu mới không? |
| Cũ | Mới | Consumer mới có đọc được dữ liệu cũ không? |
| Mới | Mới | Hai bên dùng cùng semantics mới không? |

Trong hệ thống nhiều service, rollout không xảy ra đồng thời. Ma trận tương thích giúp tránh tình trạng API mới phát field mà worker cũ không hiểu.

### Thay đổi additive và breaking change

Các thay đổi additive thường ít rủi ro hơn:

- Thêm field optional.
- Thêm metadata không làm thay đổi semantics hiện tại.
- Thêm event type mới mà consumer có thể bỏ qua theo hợp đồng.
- Thêm một giá trị mặc định rõ ràng.

Các thay đổi có thể phá vỡ tương thích:

- Xóa hoặc đổi tên field đang được sử dụng.
- Đổi string thành object hoặc array.
- Thay đổi ý nghĩa của một enum hiện có.
- Chuyển quan hệ một-nhiều thành nhiều-nhiều.
- Đổi đơn vị đo hoặc timezone.
- Thay đổi cách diễn giải trạng thái terminal.
- Đổi identity key hoặc tenant boundary.

Một thay đổi có thể additive về cú pháp nhưng breaking về ngữ nghĩa. Ví dụ, trường owner vẫn tồn tại nhưng đổi nghĩa từ “team chịu trách nhiệm” thành “tenant tính chi phí”. Consumer có thể tiếp tục chạy mà đưa ra quyết định sai. Do đó, migration phải kiểm tra semantics, không chỉ kiểm tra JSON/YAML schema.

### Versioning cho API và event

API và event contract nên có version hoặc cơ chế schema registry rõ ràng. Khi thay đổi breaking, có thể tạo endpoint/event version mới hoặc một giai đoạn tương thích được công bố.

Không nên tăng event version cho mọi thay đổi nội bộ không ảnh hưởng contract. Ngược lại, không nên giữ nguyên version nếu semantics hoặc required fields đã thay đổi theo cách consumer cần xử lý khác.

Consumer nên:

- Kiểm tra version được hỗ trợ.
- Xử lý unknown optional fields.
- Từ chối version không tương thích một cách rõ ràng.
- Ghi nhận event không hỗ trợ vào quarantine hoặc dead-letter.
- Có thể chạy contract test với producer trước khi rollout.

## Thực hiện backfill có kiểm soát

### Chia migration thành batch

Với số lượng lớn service hoặc resource, không nên migrate tất cả trong một transaction dài. Chia thành batch nhỏ giúp kiểm soát lock, tải database, thời gian retry và phạm vi lỗi.

Mỗi batch cần:

- Xác định tập record đầu vào.
- Có cursor hoặc checkpoint ổn định.
- Có giới hạn số record và thời gian.
- Ghi số lượng thành công, bỏ qua và lỗi.
- Cho phép retry an toàn.
- Không bỏ qua record lỗi mà không có báo cáo.

Có thể chia theo tenant, namespace, thời điểm tạo hoặc hash range. Cách chia phải tránh một tenant lớn chiếm hết tài nguyên hoặc làm một batch quá lâu.

### Idempotent backfill

Backfill cần có thể chạy lại mà không làm dữ liệu sai hoặc nhân đôi. Ví dụ, cập nhật ownerTeamId chỉ khi chưa được migrate hoặc khi revision vẫn bằng giá trị đã đọc. Tạo quan hệ contributor nên dùng khóa duy nhất theo service/team/role.

Không nên thực hiện một thao tác kiểu “append mọi quan hệ” mỗi lần retry nếu không có uniqueness constraint. Với migration cần chuyển đổi nhiều bảng, dùng transaction hoặc operation marker để bảo đảm các bước liên quan không bị tách rời.

### Checkpoint và migration ledger

Migration ledger ghi nhận tiến độ theo phiên bản và phạm vi. Ví dụ:

~~~yaml
apiVersion: platform.example.io/v1
kind: MetadataMigration
metadata:
  id: service-catalog-v1-to-v2
spec:
  sourceSchema: 1
  targetSchema: 2
  batchSize: 250
  strategy: expand-backfill-contract
status:
  phase: BACKFILLING
  lastCheckpoint: service-0750
  processed: 750
  succeeded: 742
  skipped: 5
  failed: 3
  startedAt: "2026-12-01T02:00:00Z"
  updatedAt: "2026-12-01T02:18:00Z"
~~~

Đây là metadata minh họa. Ledger cần có migration ID, source/target schema, phạm vi, checkpoint, counts, trạng thái và thời điểm. Có thể lưu lỗi theo record ở bảng riêng để tránh nhồi payload nhạy cảm vào ledger.

Checkpoint phải biểu diễn ranh giới đã commit. Nếu worker xử lý xong batch nhưng crash trước khi cập nhật checkpoint, lần chạy sau cần phát hiện record đã migrate và không lặp side effect. Nếu checkpoint được cập nhật trước dữ liệu, record có thể bị bỏ qua vĩnh viễn. Thứ tự commit và idempotency phải được thiết kế cùng nhau.

### Xử lý record không thể migrate tự động

Một số record có thể thiếu owner, environment không hợp lệ, reference bị dangling hoặc chứa giá trị không còn ánh xạ. Không nên tự điền giá trị mặc định không có căn cứ.

Có thể phân loại:

- **Migrated**: chuyển đổi thành công và vượt validation.
- **Skipped**: đã ở schema đích hoặc được miễn trừ có lý do.
- **Needs review**: thiếu thông tin hoặc có xung đột.
- **Failed**: lỗi kỹ thuật hoặc vi phạm constraint.
- **Quarantined**: dữ liệu nghi ngờ hoặc không an toàn để tiếp tục.

Mỗi record ngoại lệ cần có lý do, owner xử lý và đường dẫn khắc phục. Migration chỉ được coi là hoàn tất khi tỷ lệ record chưa xử lý nằm trong ngưỡng được phê duyệt và không ảnh hưởng ranh giới quyền hoặc dữ liệu quan trọng.

## Xác minh tính đúng đắn sau migration

### Kiểm tra cấu trúc và ràng buộc

Các kiểm tra cơ bản gồm:

- Tất cả field bắt buộc có mặt.
- Kiểu dữ liệu và enum hợp lệ.
- ID không trùng trong phạm vi cần duy nhất.
- Foreign key hoặc reference trỏ tới đối tượng tồn tại.
- Quan hệ không vi phạm cardinality mới.
- Tenant và owner scope hợp lệ.
- Timestamp, timezone và đơn vị đo được chuẩn hóa.
- Không còn field cũ ngoài phạm vi được phép trong giai đoạn contract.

Schema validation là cần thiết nhưng chưa đủ. Một record có thể đúng cú pháp nhưng sai nghiệp vụ, ví dụ service production bị gán sang tenant development hoặc owner không chịu trách nhiệm về service.

### Kiểm tra invariant nghiệp vụ

Invariant là điều kiện phải luôn đúng sau migration. Ví dụ:

- Mỗi service production có một owner team hợp lệ.
- Mỗi resource thuộc một tenant quản lý chính hoặc có quy tắc shared ownership.
- Environment trong catalog khớp với deployment inventory.
- Quota con không vượt giới hạn cha theo mô hình phân bổ cứng.
- Mọi workflow đang chạy có operation ID và state hợp lệ.
- Mọi entitlement tạm thời có expiration.
- Mọi deployment record trỏ tới artifact digest tồn tại.

Kiểm tra invariant giúp phát hiện sai lệch mà schema validator không thể nhận biết.

### Đối chiếu số lượng và checksum

Với migration có chuyển dữ liệu hàng loạt, có thể so sánh:

- Tổng số record theo tenant/type.
- Số record migrated, skipped, failed và quarantined.
- Số quan hệ trước và sau.
- Tổng resource count theo environment.
- Hash hoặc checksum của các field cần bảo toàn.
- Tổng quota, usage hoặc cost allocation.

Không phải field nào cũng có thể so sánh byte-for-byte vì schema mới có thể chuẩn hóa dữ liệu. Cần định nghĩa canonical representation và invariant tương đương trước khi tính checksum.

### Shadow read và so sánh kết quả

Trong giai đoạn chuyển tiếp, một số request có thể đọc cả schema cũ và mới nhưng chỉ dùng một nguồn làm kết quả chính. Kết quả từ nguồn còn lại được so sánh ở chế độ shadow.

Ví dụ, Portal tiếp tục hiển thị owner từ field cũ trong khi backend tính ownerTeamId từ schema mới. Hệ thống ghi nhận mismatch để xử lý mà không ảnh hưởng người dùng.

Shadow read hữu ích khi:

- Muốn kiểm tra mapping trên traffic thật.
- Chưa sẵn sàng chuyển toàn bộ consumer.
- Có thể so sánh kết quả mà không tạo side effect.

Không nên để shadow path gọi API destructive hoặc tạo resource. Nó chỉ nên đọc và đánh giá.

### Canary migration

Thay vì migrate toàn bộ tenant cùng lúc, có thể chọn một nhóm nhỏ có dữ liệu đại diện. Sau khi validation và quan sát đạt, mở rộng dần.

Canary cần chọn cả trường hợp bình thường và trường hợp biên: tenant lớn, shared service, service có nhiều environment, owner đã thay đổi và record cũ. Nếu chỉ chọn một tenant đơn giản, kết quả có thể không đại diện.

## Quản lý trạng thái công việc có kiểm chứng

### Trạng thái phải phản ánh điều đã xảy ra

Một workflow có thể có trạng thái QUEUED, RUNNING, SUCCEEDED hoặc FAILED. Tuy nhiên, tên trạng thái chỉ có giá trị khi có quy tắc chuyển tiếp và bằng chứng hỗ trợ.

Ví dụ, worker gửi yêu cầu tạo database rồi nhận HTTP 202. Điều đó chỉ chứng minh request được tiếp nhận, không chứng minh database đã sẵn sàng. Trạng thái operation nên là PROVISIONING hoặc WAITING_FOR_RESOURCE, cho tới khi controller xác minh resource tồn tại và đạt điều kiện Ready.

Tương tự, một migration worker ghi xong record không chứng minh dữ liệu mới hợp lệ. Cần có validation result và checkpoint được commit.

### State machine rõ ràng

Một state machine cho operation có thể gồm:

| State | Ý nghĩa |
|---|---|
| REQUESTED | Yêu cầu được tạo |
| VALIDATING | Kiểm tra input, quyền và policy |
| QUEUED | Đang chờ worker |
| RUNNING | Một bước đang thực thi |
| WAITING | Chờ dependency hoặc hệ thống ngoài |
| VERIFYING | Đang kiểm tra kết quả |
| SUCCEEDED | Mục tiêu đã đạt và được xác minh |
| FAILED | Lỗi không thể tự tiếp tục |
| RETRYING | Đang chờ hoặc thực hiện retry |
| BLOCKED | Thiếu điều kiện hoặc cần quyết định |
| CANCEL_REQUESTED | Có yêu cầu hủy |
| CANCELLED | Đã dừng và xác minh trạng thái sau hủy |

Các trạng thái terminal thường là SUCCEEDED, FAILED và CANCELLED, nhưng một số hệ thống có thể cho phép retry một operation FAILED bằng cách tạo attempt mới. Không nên âm thầm chuyển một operation đã kết thúc trở lại RUNNING; hãy tạo retry attempt hoặc operation revision có liên kết.

### Quy tắc chuyển trạng thái

State machine cần định nghĩa:

- Trạng thái bắt đầu hợp lệ.
- Những transition được phép.
- Điều kiện trước khi chuyển.
- Actor hoặc worker được phép chuyển.
- Bằng chứng cần ghi.
- Xử lý duplicate event.
- Cách retry, cancel và resume.
- Ý nghĩa terminal và cách tạo attempt mới.

Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> QUEUED
    VALIDATING --> BLOCKED
    VALIDATING --> FAILED
    QUEUED --> RUNNING
    RUNNING --> WAITING
    WAITING --> RUNNING
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED
    VERIFYING --> RETRYING
    RETRYING --> QUEUED
    RUNNING --> FAILED
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    BLOCKED --> VALIDATING
~~~

Sơ đồ là một ví dụ. Mỗi transition cần được kiểm tra trong backend. Không nên để client gửi tùy ý `status=SUCCEEDED` hoặc tự chuyển operation sang trạng thái terminal.

### Lưu state transition như event

Thay vì chỉ ghi đè một cột status, có thể lưu transition event:

~~~json
{
  "eventId": "op-9921-seq-7",
  "operationId": "op-9921",
  "sequence": 7,
  "fromState": "VERIFYING",
  "toState": "SUCCEEDED",
  "occurredAt": "2026-12-01T03:18:45Z",
  "actor": {
    "type": "controller",
    "id": "workspace-controller"
  },
  "evidence": [
    {
      "type": "resource-condition",
      "reference": "k8s://cluster-a/ns-commerce/workspace-184",
      "result": "Ready"
    },
    {
      "type": "health-check",
      "reference": "check-781",
      "result": "passed"
    }
  ],
  "reasonCode": "TARGET_STATE_VERIFIED"
}
~~~

Transition event hỗ trợ dựng lại lịch sử, audit actor và xác định vì sao trạng thái thay đổi. Current state có thể được materialize để truy vấn nhanh, nhưng cần có event history hoặc bằng chứng tương đương để điều tra.

### Optimistic concurrency và sequence

Hai worker có thể cùng cập nhật operation. Nếu không có kiểm soát, worker cũ có thể ghi RUNNING sau khi worker mới đã ghi SUCCEEDED.

Có thể dùng object version, sequence number hoặc compare-and-swap:

~~~sql
UPDATE operations
   SET state = :next_state,
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE operation_id = :operation_id
   AND state = :expected_state
   AND version = :expected_version;
~~~

Nếu số dòng cập nhật bằng 0, trạng thái đã thay đổi hoặc worker đang dùng version cũ. Worker cần đọc lại state và quyết định bỏ qua, retry hoặc báo conflict. Không được ghi đè mù.

## Bằng chứng cho trạng thái hoàn tất

### Evidence cần gắn với mục tiêu

Mỗi operation nên xác định trước điều kiện thành công. Ví dụ:

| Operation | Bằng chứng có thể cần |
|---|---|
| Create workspace | Namespace tồn tại, workload Ready, endpoint hoạt động, owner/tenant mapping đúng |
| Deploy service | Artifact digest được triển khai, rollout hoàn tất, health check đạt |
| Grant entitlement | Entitlement active, scope đúng, expiry được đặt và enforcement xác nhận |
| Migrate metadata | Record schema đích hợp lệ, invariant đạt, checkpoint được commit |
| Decommission resource | Resource không còn tồn tại hoặc được giữ theo retention, quyền đã thu hồi |
| Publish template | Template version được đăng ký, schema validation và consumer compatibility đạt |

Không nên dùng một dấu hiệu duy nhất nếu mục tiêu có nhiều điều kiện. Ví dụ, deployment rollout complete chưa chứng minh endpoint phục vụ request thành công; cần health/smoke check theo yêu cầu.

### Evidence reference và evidence snapshot

Evidence có thể là:

- Resource condition từ Kubernetes hoặc cloud API.
- Test report và policy decision.
- Artifact digest và signature verification.
- Health check hoặc synthetic transaction.
- Audit event từ hệ thống đích.
- Migration validation report.
- Approval record.
- Checkpoint và checksum.

Có thể lưu reference tới hệ thống nguồn cùng snapshot tối thiểu của kết quả. Reference cần ổn định và có quyền truy cập; snapshot giúp giữ kết luận ngay cả khi hệ thống nguồn hết retention. Với bằng chứng quan trọng, lưu cả nguồn, timestamp, version và integrity hash.

### Freshness và stale status

Một status có thể từng đúng nhưng hiện đã cũ. Ví dụ, workspace được xác minh Ready lúc 10:00 nhưng node bị lỗi lúc 10:05. Portal cần hiển thị thời điểm xác minh và freshness, thay vì coi trạng thái VERIFIED là đúng mãi mãi.

Có thể lưu:

- `verifiedAt`: thời điểm kiểm tra.
- `validUntil` hoặc freshness window.
- `observedResourceVersion`: version resource đã quan sát.
- `evidenceSource`: nguồn bằng chứng.
- `verificationPolicyVersion`: quy tắc xác minh.
- `lastObservedAt`: lần cuối nhận trạng thái từ hệ thống đích.

Nếu quá freshness window hoặc nguồn telemetry bị mất, status có thể chuyển thành STALE hoặc UNKNOWN. Không nên tự động hiển thị SUCCEEDED vĩnh viễn nếu mục tiêu cần duy trì liên tục.

### Trạng thái không xác định

Timeout không đồng nghĩa thất bại. Nếu API cloud timeout sau khi tạo resource, operation có thể ở UNKNOWN hoặc RECONCILING cho tới khi query hệ thống đích. Nếu worker crash, trạng thái RUNNING có thể đã lỗi thời.

Một hệ thống tốt phân biệt:

- FAILED: có bằng chứng thao tác thất bại.
- UNKNOWN: chưa đủ bằng chứng xác định kết quả.
- STALE: bằng chứng trước đây đã quá cũ.
- BLOCKED: cần điều kiện hoặc quyết định bên ngoài.

Không nên biến mọi timeout thành FAILED rồi retry mù, vì side effect có thể đã xảy ra.

## Reconciliation giữa trạng thái mong muốn và thực tế

### Controller không chỉ phát lệnh

Controller hoặc reconciler liên tục so sánh desired state với observed state. Nếu desired state là RUNNING nhưng workload không tồn tại, controller có thể tạo lại theo policy. Nếu desired state là DECOMMISSIONED nhưng resource vẫn tồn tại, reconciler có thể tạo task cleanup hoặc cảnh báo.

Reconciliation giúp xử lý:

- Worker crash giữa các bước.
- Event bị mất hoặc đến trễ.
- Resource bị thay đổi ngoài workflow.
- API timeout sau khi side effect đã xảy ra.
- State store và runtime không đồng bộ.
- Migration đã commit dữ liệu nhưng chưa cập nhật ledger.

Controller cần giới hạn quyền và tôn trọng policy. Không nên tự động sửa mọi drift nếu thay đổi có thể do một thao tác được phê duyệt hoặc incident response.

### Desired state và observed state phải có nguồn

Desired state thường đến từ user request, catalog hoặc policy. Observed state đến từ hệ thống đích. Nếu hai bên cùng ghi vào một field status, rất dễ mất dấu nguồn gốc.

Nên lưu riêng:

~~~yaml
spec:
  desiredState: RUNNING
status:
  observedState: READY
  verificationState: VERIFIED
  observedAt: "2026-12-01T03:18:45Z"
  evidenceRef: "check-781"
  resourceVersion: "42"
~~~

Đây là cấu trúc minh họa theo mô hình desired/observed. Người dùng hoặc API có thể thay đổi spec trong phạm vi quyền; controller cập nhật status dựa trên quan sát và bằng chứng.

### Reconciliation không thay thế audit

Controller có thể đưa resource về trạng thái mong muốn nhưng cần ghi lại vì sao nó làm vậy. Một thay đổi ngoài workflow có thể là drift hợp lệ, thao tác khẩn cấp hoặc hành vi trái phép. Audit event và change reference giúp phân biệt.

Khi reconciler sửa resource, cần lưu actor/workload identity, policy version, resource version trước/sau và operation ID. Với thao tác nhạy cảm, có thể yêu cầu approval thay vì tự sửa.

## Rollback và phục hồi khi migration gặp lỗi

### Rollback schema không phải lúc nào cũng an toàn

Nếu migration đã ghi field mới, consumer mới đã dùng field đó hoặc dữ liệu đã được chuẩn hóa mất thông tin cũ, rollback database có thể không khôi phục được trạng thái ban đầu.

Trước migration cần xác định:

- Có thể restore snapshot không?
- Field mới có thể chuyển ngược về field cũ không?
- Có mất thông tin khi chuẩn hóa không?
- Consumer nào đã bắt đầu ghi schema mới?
- Có event hoặc side effect đã phát ra không?
- Có cần dừng write trong lúc rollback không?

Với thay đổi destructive, ưu tiên expand-contract và giữ compatibility window đủ dài. Sau khi contract xóa field cũ, có thể chỉ còn forward fix hoặc restore từ backup.

### Rollback dữ liệu và forward fix

Rollback dữ liệu phù hợp khi mapping ngược không mất thông tin và các consumer chưa phụ thuộc schema mới. Forward fix phù hợp khi migration đã được sử dụng hoặc dữ liệu mới không thể chuyển ngược an toàn.

Forward fix có thể:

- Sửa mapping sai.
- Chạy lại batch lỗi.
- Tạo migration bổ sung.
- Rebuild derived index.
- Cập nhật consumer compatibility.
- Reconcile resource state với hệ thống đích.

Không nên chạy lại toàn bộ migration nếu chỉ một batch lỗi. Dùng ledger, checkpoint và record-level result để giới hạn phạm vi sửa.

### Dừng migration theo ngưỡng

Migration có thể tự pause nếu:

- Error rate vượt ngưỡng.
- Validation mismatch tăng bất thường.
- Database latency hoặc lock vượt giới hạn.
- Consumer compatibility failure xuất hiện.
- Resource quota hoặc cost vượt dự kiến.
- Có thay đổi ownership hoặc policy trong lúc chạy.

Pause cần giữ checkpoint và trạng thái từng batch. Khi resume, workflow phải xác minh điều kiện trước khi tiếp tục. Nếu điều kiện không còn phù hợp, yêu cầu review hoặc tạo migration plan mới.

## Quan sát và báo cáo tiến độ migration

### Chỉ số vận hành

Nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| migration_records_total | Tổng số record trong phạm vi |
| migration_processed_total | Số record đã được xử lý |
| migration_succeeded_total | Số record đã migrate và validate thành công |
| migration_failed_total | Số record lỗi |
| migration_skipped_total | Số record được bỏ qua có lý do |
| migration_backlog | Số record còn lại |
| migration_duration | Thời gian thực hiện |
| migration_batch_duration | Thời gian mỗi batch |
| migration_validation_mismatch | Số mismatch theo invariant |
| legacy_write_rate | Tần suất producer còn ghi schema cũ |
| workflow_stale_status | Số operation có status quá cũ |
| evidence_missing_total | Số operation thiếu evidence bắt buộc |

Metric label nên có migration ID, schema version và tenant tier với cardinality được kiểm soát. Record ID, operation ID và payload hash nên nằm trong log/trace hoặc bảng chi tiết thay vì metric label.

### Dashboard tiến độ

Portal hoặc operations dashboard nên hiển thị:

- Migration ID, source/target schema và owner.
- Phạm vi tenant/service/resource.
- Phase hiện tại và thời điểm bắt đầu.
- Tổng record, processed, succeeded, failed và skipped.
- Checkpoint gần nhất và batch đang chạy.
- Validation result và mismatch.
- Consumer/producer còn dùng schema cũ.
- Pause/block reason và hành động tiếp theo.
- Liên kết audit, logs và migration report.

Không nên chỉ hiển thị phần trăm hoàn thành. Một migration đạt 99% nhưng 1% còn lại là service production không có owner có thể chưa được phép cutover.

### Báo cáo trạng thái có thể kiểm chứng

Một status report nên cho biết:

- Trạng thái được cập nhật lúc nào.
- Ai hoặc controller nào tạo ra.
- Bằng chứng nào hỗ trợ kết luận.
- Bằng chứng còn mới không.
- Các điều kiện chưa đạt.
- Có bước nào cần con người phê duyệt không.

Nếu report được xuất ra file hoặc gửi sang hệ thống khác, cần có migration ID, report version, timestamp và hash để người nhận biết report thuộc lần chạy nào.

## Ví dụ xuyên suốt: migrate service catalog từ schema v1 sang v2

Platform cần chuẩn hóa service catalog để thay field owner dạng tự do bằng ownerTeamId, chuẩn hóa environment và hỗ trợ nhiều contributor. Catalog v1 hiện được sử dụng bởi Portal, API, scaffolder, alert router và reporting.

**1. Inventory:** Đội Platform xác định catalog database là nguồn authoritative. Portal và API đọc owner; scaffolder tạo record; alert router dùng owner để định tuyến; reporting xuất dữ liệu theo environment. Một số worker cũ vẫn ghi schema v1.

**2. Thiết kế v2:** Schema mới thêm ownerTeamId, contributors, environments dạng danh sách và schemaVersion=2. Field owner cũ được giữ trong giai đoạn tương thích. Mapping từ alias owner sang team ID được chuẩn bị và các giá trị environment được chuẩn hóa.

**3. Expand:** Database thêm các field mới. Reader được nâng cấp để đọc v2 và fallback v1. Producer mới ghi cả owner cũ và ownerTeamId theo quy tắc dual-write tạm thời. Producer cũ vẫn hoạt động.

**4. Canary:** Một nhóm service đại diện được migrate. Shadow read so sánh owner và environment từ hai schema. Validation phát hiện một record có owner là email cá nhân thay vì team; record được đưa vào NEEDS_REVIEW và chưa cutover.

**5. Backfill:** Worker xử lý batch 250 record, ghi migration ledger và checkpoint. Unique constraints bảo đảm contributor không bị thêm trùng. Một batch lỗi do team ID không tồn tại được retry sau khi catalog team được sửa.

**6. Validate:** Platform so sánh tổng số service, mapping owner, environment, dependency và tenant scope. Các invariant production owner và tenant mapping đạt. Mismatch còn lại được phân loại và có owner xử lý.

**7. Cutover:** Portal và alert router chuyển sang đọc ownerTeamId. Metrics cho thấy không còn request fallback v1. Scaffolder và các producer khác được nâng cấp để chỉ ghi v2.

**8. Contract:** Sau compatibility window, field owner cũ được ngừng ghi và xóa trong migration riêng. Schema version tăng theo policy; consumer cũ không còn được phép triển khai.

**9. Verify work status:** Migration operation chỉ chuyển SUCCEEDED khi ledger cho biết toàn bộ record trong scope đã được xử lý, validation report đạt, legacy write rate bằng 0 trong cửa sổ quan sát và audit evidence được lưu. Dashboard hiển thị số record NEEDS_REVIEW còn lại như ngoại lệ được phê duyệt nếu có.

Sơ đồ rollout:

~~~mermaid
flowchart TD
    A[Inventory producers and consumers] --> B[Define schema v2 and mapping]
    B --> C[Expand database and readers]
    C --> D[Dual-write and shadow-read]
    D --> E[Canary migration]
    E --> F[Backfill with checkpoints]
    F --> G[Validate schema and business invariants]
    G --> H{Validation passes?}
    H -->|No| I[Pause, review and repair]
    I --> F
    H -->|Yes| J[Cut over readers and producers]
    J --> K[Observe legacy usage]
    K --> L[Contract old schema]
    L --> M[Verify migration evidence]
    M --> N[SUCCEEDED]
~~~

Ví dụ này cho thấy migration không kết thúc khi câu lệnh update cuối cùng chạy xong. Cần chứng minh consumer đã chuyển, dữ liệu đúng semantics và trạng thái công việc được xác nhận từ nhiều nguồn.

## Những sai lầm thường gặp

- **Đổi schema và deploy đồng thời mọi thành phần**: rollout không đồng bộ dễ làm producer/consumer lỗi. Hãy dùng expand-contract và compatibility matrix.
- **Dùng application version thay cho schema version**: không biết record đã migrate hay chưa. Hãy tách version của application, schema và object.
- **Chỉ kiểm tra cú pháp dữ liệu**: record có thể hợp lệ nhưng sai owner hoặc tenant. Hãy kiểm tra business invariant.
- **Backfill một lần trong transaction lớn**: lock và retry khó kiểm soát. Hãy chia batch, checkpoint và đo tải.
- **Không thiết kế migration idempotent**: retry có thể nhân đôi quan hệ hoặc side effect. Hãy dùng unique constraint và conditional update.
- **Cập nhật checkpoint trước dữ liệu**: record có thể bị bỏ qua. Hãy commit dữ liệu và checkpoint theo transaction hoặc cơ chế phục hồi rõ.
- **Bỏ qua record lỗi bằng default value**: tạo metadata sai nhưng trông có vẻ hoàn chỉnh. Hãy quarantine hoặc yêu cầu review.
- **Xóa field cũ ngay khi thêm field mới**: consumer cũ có thể ngừng hoạt động. Hãy đợi compatibility window và legacy usage bằng 0.
- **Chỉ ghi đè một cột status**: mất lịch sử và không biết ai chuyển trạng thái. Hãy lưu transition event và actor.
- **Coi HTTP 202 hoặc API success là công việc hoàn tất**: resource có thể chưa Ready. Hãy xác minh trạng thái ở hệ thống đích.
- **Không phân biệt UNKNOWN với FAILED**: timeout có thể khiến side effect bị lặp. Hãy reconcile trước khi retry.
- **Không kiểm tra freshness của evidence**: trạng thái VERIFIED có thể đã cũ. Hãy lưu verifiedAt và freshness policy.
- **Cho client tự cập nhật terminal state**: người dùng có thể khai báo giả SUCCEEDED. Hãy để backend/controller có thẩm quyền chuyển state.
- **Rollback schema mà không xét dữ liệu đã chuyển đổi**: có thể mất thông tin. Hãy chọn rollback hoặc forward fix theo khả năng đảo ngược.
- **Chỉ hiển thị phần trăm migration**: phần lỗi nhỏ có thể chứa dữ liệu quan trọng. Hãy hiển thị mismatch, exception và owner.

## Checklist di chuyển metadata và xác minh trạng thái công việc

- [ ] Inventory đầy đủ producer, consumer, datastore, cache, event và báo cáo liên quan.
- [ ] Xác định source of truth cho từng loại metadata.
- [ ] Phân biệt schema version, object version, API/event version và application version.
- [ ] Lập mapping field cũ/mới, semantics, null/default và exception.
- [ ] Định nghĩa compatibility matrix cho producer và consumer.
- [ ] Dùng expand-contract cho thay đổi cần rollout nhiều giai đoạn.
- [ ] Migration có batch, checkpoint, ledger và idempotency.
- [ ] Record không ánh xạ được có trạng thái, lý do và owner xử lý.
- [ ] Validation kiểm tra schema, reference, ownership, tenant và business invariant.
- [ ] Có checksum/count reconciliation và shadow read hoặc canary khi phù hợp.
- [ ] Chỉ cutover khi validation đạt và consumer cũ được kiểm soát.
- [ ] Contract schema cũ sau khi legacy read/write không còn hoạt động.
- [ ] Workflow có state machine, transition rule và terminal state rõ.
- [ ] Mỗi transition ghi actor, timestamp, sequence và correlation reference.
- [ ] Desired state, observed state và verification state được tách riêng.
- [ ] Operation completion dựa trên evidence từ hệ thống đích.
- [ ] UNKNOWN, STALE, BLOCKED và FAILED được phân biệt.
- [ ] Controller/reconciler xử lý drift và trạng thái không đồng bộ.
- [ ] Rollback/forward-fix plan được xác định trước migration.
- [ ] Dashboard hiển thị checkpoint, mismatch, stale status và evidence.
- [ ] Audit giữ lịch sử migration, policy, actor và kết quả xác minh.

Di chuyển metadata và trạng thái công việc có kiểm chứng giúp IDP tiến hóa schema mà không làm mất tính liên tục của các nhóm sử dụng nền tảng. Khi migration có compatibility, checkpoint, validation và cutover rõ ràng, còn workflow có state machine cùng evidence từ hệ thống đích, Platform có thể giải thích dữ liệu đã thay đổi thế nào và chứng minh một công việc thực sự hoàn tất tới đâu.
