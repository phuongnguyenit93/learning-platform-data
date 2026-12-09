# Triển khai đặc tả, kiểm tra trước và khả năng quay về phiên bản cũ

Một hệ thống khai báo thường lưu ý định trong SQL, DSL, schema, rule set hoặc desired-state document. Khi đưa thay đổi đó vào môi trường thật, engine diễn giải đặc tả và có thể đọc dữ liệu, ghi kết quả, tạo tài nguyên hoặc thay đổi cấu hình đang chạy. Vì vậy, triển khai một đặc tả cần có quy trình kiểm tra trước, kiểm soát phiên bản, rollout có quan sát và phương án phục hồi.

Triển khai an toàn bắt đầu trước khi gửi đặc tả tới runtime. Cần xác nhận cú pháp, schema, semantics, quyền, dependency, tài nguyên và khả năng tương thích. Sau đó mới tạo execution plan hoặc dry-run để biết thay đổi dự kiến. Khi triển khai, nên chia phạm vi theo môi trường, tenant, partition hoặc nhóm tài nguyên; quan sát kết quả thực tế và dừng khi các chỉ số vượt ngưỡng. Nếu phát hiện lỗi, quyết định rollback hay roll-forward dựa trên loại thay đổi và khả năng đảo ngược của dữ liệu.

Bài học này trình bày cách quản lý phiên bản đặc tả, preflight validation, dry-run, rollout, migration, rollback và recovery trong các hệ thống SQL, Java pipeline, logic/constraint, DSL và desired-state controller.

## 1. Đặc tả cũng là một artifact cần quản lý phiên bản

Đặc tả khai báo có thể trông như một file cấu hình nhỏ, nhưng nó có thể quyết định:

- Nguồn dữ liệu nào được đọc.
- Điều kiện nào lọc hoặc biến đổi dữ liệu.
- Quy tắc nghiệp vụ nào được áp dụng.
- Schema hoặc contract nào được công bố.
- Tài nguyên nào được tạo, sửa hoặc xóa.
- Quyền và giới hạn runtime nào được sử dụng.

Vì vậy, đặc tả cần được quản lý như source code và artifact triển khai:

- Có version hoặc revision rõ.
- Có lịch sử thay đổi và người chịu trách nhiệm.
- Có review và approval phù hợp.
- Có validation tự động.
- Có thể xác định artifact đã triển khai ở từng môi trường.
- Có thể khôi phục nội dung trước đó.
- Có liên kết tới build, dependency, policy và execution result.

Không nên chỉnh sửa thủ công trực tiếp file đang chạy ở production mà không tạo revision có thể kiểm tra lại. Khi có incident, nhóm vận hành cần biết chính xác phiên bản nào đã được áp dụng.

### Desired state và deployed state

Hãy phân biệt:

- **Source specification:** nội dung được lưu trong repository hoặc catalog.
- **Approved specification:** revision đã qua review và validation.
- **Desired state:** revision được yêu cầu triển khai ở một môi trường.
- **Observed state:** trạng thái runtime mà controller hoặc engine quan sát được.
- **Effective state:** cấu hình và hành vi thực tế sau khi engine resolve defaults, dependencies, policy và runtime options.

Các trạng thái này có thể lệch nhau. Một commit mới không có nghĩa production đã hội tụ tới commit đó; một controller nhận desired state cũng không có nghĩa mọi resource đã được cập nhật thành công.

## 2. Version hóa đặc tả và contract

Version hóa giúp engine, producer và consumer hiểu họ đang sử dụng contract nào.

### Version của document

Có thể lưu metadata trong file:

~~~yaml
apiVersion: declarative.example/v2
kind: RevenueReport
metadata:
  name: daily-revenue
  revision: 17
spec:
  source: reporting.orders
  groupBy:
    - region
  measures:
    - name: revenue
      expression: sum(total)
~~~

Ví dụ này chỉ minh họa cấu trúc. Engine cần định nghĩa rõ apiVersion, kind, revision, defaults và validation rules.

### Version của schema khác revision của nội dung

- API/schema version mô tả cấu trúc và semantics của contract.
- Revision/commit mô tả một lần thay đổi nội dung.
- Engine version mô tả runtime diễn giải đặc tả.
- Dependency version mô tả function, connector, plugin hoặc library được sử dụng.

Không gộp tất cả thành một số version duy nhất nếu chúng có vòng đời khác nhau.

### Semantic versioning và compatibility

Với public contract, có thể dùng quy tắc gần với semantic versioning:

- Patch: sửa lỗi không thay đổi contract dự kiến.
- Minor: bổ sung khả năng tương thích ngược.
- Major: thay đổi có thể khiến consumer cũ không còn hoạt động.

Tuy nhiên, con số version không tự chứng minh compatibility. Cần kiểm tra schema diff, behavior diff và consumer usage. Một field mới có default có thể vẫn phá consumer strict; đổi cách tính một measure có thể là breaking change dù schema không đổi.

### Immutable revision

Sau khi một revision được approve hoặc deploy, không sửa nội dung tại chỗ. Tạo revision mới để thay đổi. Immutable revision giúp:

- Tái lập deployment.
- So sánh plan và behavior giữa các lần chạy.
- Truy nguyên incident.
- Kiểm tra chữ ký/provenance.
- Khôi phục nội dung trước đó.

## 3. Dependency và môi trường triển khai

Một đặc tả có thể tham chiếu nhiều thành phần:

- Schema/table/view.
- Function hoặc DSL module.
- Connector và source endpoint.
- Policy và role.
- Secret reference.
- Runtime engine/plugin.
- External API hoặc resource provider.

Trước khi triển khai, phải biết dependency nào được resolve theo version cố định và dependency nào được resolve động.

### Pin version khi cần tính tái lập

Nếu một DSL gọi function normalizeAddress, thay implementation của function có thể thay đổi kết quả dù đặc tả không đổi. Có thể pin function package version hoặc ghi dependency lockfile để deployment có thể tái lập.

### Phân biệt cấu hình và secret

Đặc tả nên tham chiếu secret theo tên/identity hoặc secret version được quản lý:

~~~yaml
source:
  connector: warehouse-reader
  credentialRef: secret://production/warehouse-reader
~~~

Không ghi secret value trực tiếp vào repository, execution plan, log hoặc artifact. Cần xác định secret reference được resolve ở thời điểm validate hay runtime và principal nào có quyền đọc nó.

### Promotion giữa môi trường

Một artifact đã build/validate nên được promote qua development, staging và production mà không thay đổi nội dung đặc tả. Những khác biệt môi trường nên được truyền qua parameter hoặc environment binding được kiểm soát.

Nếu mỗi môi trường dùng một nội dung đặc tả được chỉnh tay khác nhau, kết quả staging không còn là bằng chứng đáng tin cho production.

## 4. Preflight: kiểm tra trước khi triển khai

Preflight là tập kiểm tra chạy trước khi thay đổi trạng thái runtime. Mục tiêu là phát hiện lỗi sớm và cung cấp lý do rõ ràng để từ chối deployment.

### Các lớp validation

| Lớp | Nội dung kiểm tra | Ví dụ lỗi |
|---|---|---|
| Syntax | Cú pháp DSL/YAML/SQL hợp lệ | Thiếu dấu ngoặc hoặc field sai kiểu |
| Schema | Field bắt buộc, type, enum, version | Thiếu apiVersion |
| Semantic | Biểu thức và quan hệ có ý nghĩa | Aggregate không hợp lệ |
| Dependency | Resource/function/connector tồn tại | Source table không tồn tại |
| Compatibility | Engine và consumer hỗ trợ contract | Runtime không hiểu API version |
| Authorization | Principal có quyền thực hiện plan | Không có quyền ghi sink |
| Resource budget | Capacity và quota đủ | Vượt giới hạn memory |
| Policy | Security, compliance, naming rules | Resource public trái policy |
| Operational | Timeout, retry, owner, rollback plan | Thiếu owner hoặc health gate |

Không phải mọi lỗi đều có thể phát hiện ở thời điểm compile. Một connector có thể mất kết nối sau preflight; dữ liệu thực tế có thể thay đổi; resource provider có thể từ chối thao tác. Preflight giảm rủi ro chứ không đảm bảo triển khai sẽ thành công.

### Validation phải fail closed

Nếu engine không hiểu version hoặc không thể xác minh quyền cần thiết, không nên mặc định cho phép. Cần phân biệt:

- Valid: tất cả kiểm tra bắt buộc đã pass.
- Invalid: có lỗi xác định.
- Unknown/unverified: không đủ thông tin để kết luận.

Unknown không nên bị diễn giải thành valid. Có thể cho phép một số cảnh báo không nghiêm trọng, nhưng các kiểm tra bảo mật và an toàn dữ liệu phải có policy rõ.

## 5. Kiểm tra schema và semantics

Một document parse thành công vẫn có thể sai về ý nghĩa.

### Schema validation

Kiểm tra:

- apiVersion và kind được hỗ trợ.
- Field bắt buộc có mặt.
- Type, range, enum và format hợp lệ.
- Unknown field được reject hoặc xử lý theo policy đã công bố.
- Default được áp dụng nhất quán.
- Reference có định dạng hợp lệ.
- Không có duplicate key mơ hồ trong YAML/JSON.

### Semantic validation

Ví dụ một query:

~~~sql
SELECT region, SUM(total) AS revenue
FROM orders
GROUP BY region;
~~~

Parser có thể chấp nhận cú pháp, nhưng semantic checker còn cần xác nhận:

- Source có tồn tại và schema tương thích.
- total là kiểu dữ liệu hỗ trợ SUM.
- region là biểu thức hợp lệ cho grouping.
- Function được resolve đúng version.
- Principal được phép đọc source.
- Plan không tạo output vượt quota.

### Static analysis cho đặc tả

Có thể phát hiện trước:

- Predicate không thể đúng.
- Field không được dùng.
- Join key không tương thích.
- Rule unreachable hoặc xung đột.
- Constraint luôn UNSAT theo cấu trúc đơn giản.
- Desired resource trùng identity.
- Sink thiếu schema hoặc không có write permission.

Static analysis có thể có false positive/false negative. Cần phân loại severity và cung cấp giải thích, không chỉ trả validation failed.

## 6. Dry-run và execution plan

Dry-run cho biết engine dự định làm gì nếu đặc tả được áp dụng. Đây là công cụ quan trọng để review thay đổi trước khi có side effect.

### Dry-run cần thể hiện điều gì?

- Resource được tạo, sửa, giữ nguyên hoặc xóa.
- Source và sink được truy cập.
- Schema diff và field diff.
- Query logical/physical plan.
- Policy decision và scope đã áp dụng.
- Dependency được resolve.
- Estimated rows, cost hoặc resource usage.
- Những action cần approval.
- Những bước chưa thể xác minh.

### Ví dụ plan cho desired state

~~~text
Plan: deployment/api

  replicas: 3 -> 4
  image: registry.example/api:v12 -> registry.example/api:v13
  cpu request: unchanged
  secret reference: unchanged

Actions:
  UPDATE deployment/api
  WAIT rollout health

No delete actions.
~~~

Plan phải cho biết diff và hậu quả dự kiến đủ rõ để người review nhận diện thay đổi ngoài ý muốn.

### Dry-run không phải transaction

Giữa dry-run và apply, trạng thái thực tế có thể thay đổi. Một resource có thể bị người khác sửa hoặc một permission bị thu hồi. Vì vậy, apply cần revalidate các điều kiện nhạy cảm và xử lý conflict.

### Dry-run có thể có side effect không?

Một số hệ thống gọi external provider để validate hoặc resolve metadata. Cần bảo đảm dry-run không tạo resource, gửi message, ghi dữ liệu hoặc gọi function có side effect. Nếu có thao tác chỉ đọc nhưng tốn tài nguyên, phải giới hạn budget.

## 7. Review và approval trước khi apply

Không phải mọi thay đổi đều cần cùng mức approval.

### Phân loại rủi ro

| Mức | Ví dụ | Kiểm soát |
|---|---|---|
| Thấp | Thay đổi label không ảnh hưởng runtime | Automated validation |
| Vừa | Thay đổi query filter hoặc output schema nội bộ | Peer review và staging |
| Cao | Thay đổi write path, migration hoặc permission | Owner approval, canary và recovery plan |
| Rất cao | Xóa dữ liệu, đổi identity hoặc cluster policy | Explicit approval, staged execution và audit |

### Review nội dung và plan

Reviewer cần xem:

- Source diff.
- Schema/API version diff.
- Resolved execution plan.
- Read/write/delete scope.
- Resource budget.
- Compatibility impact.
- Migration order.
- Rollback/roll-forward strategy.
- Owner và thời gian triển khai.

Một source diff nhỏ có thể tạo physical plan lớn. Review plan giúp thấy tác động sau khi engine resolve defaults và dependencies.

### Separation of duties

Người tạo đặc tả không nhất thiết là người duyệt quyền production hoặc người bấm apply. Với thay đổi nhạy cảm, tách người author, reviewer và operator giúp giảm lỗi và hành vi vượt quyền.

## 8. Triển khai theo môi trường

Một pipeline điển hình:

~~~mermaid
flowchart LR
    A[Commit specification] --> B[Syntax and schema validation]
    B --> C[Semantic, dependency and policy checks]
    C --> D[Dry-run and plan review]
    D --> E[Development]
    E --> F[Staging / integration]
    F --> G[Canary or limited scope]
    G --> H[Production rollout]
    H --> I[Observe convergence and SLO]
~~~

### Development

Kiểm tra nhanh cú pháp, unit tests, schema và logic cơ bản. Dữ liệu thường nhỏ và môi trường có thể được reset.

### Staging

Kiểm tra integration, permission, connector, migration và workload gần production. Dùng artifact giống production và dữ liệu đại diện đã được xử lý phù hợp.

### Canary

Áp dụng cho một phần nhỏ traffic, tenant, partition hoặc resource. So sánh behavior mới với baseline.

### Production rollout

Mở rộng theo các bước có health gate. Không tiếp tục nếu lỗi, latency, data quality hoặc drift vượt ngưỡng đã đặt.

### Promotion thay vì rebuild

Promote cùng artifact đã được kiểm tra. Nếu cần thay đổi environment-specific value, bind qua config được version hóa và validate riêng.

## 9. Chiến lược rollout

Không có một chiến lược rollout phù hợp cho mọi loại thay đổi.

### Rolling update

Thay instance hoặc worker theo từng nhóm trong khi hệ thống vẫn phục vụ. Cần bảo đảm phiên bản cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.

### Blue-green deployment

Chuẩn bị môi trường mới song song với môi trường cũ, kiểm tra rồi chuyển traffic. Cần xét data store dùng chung, session, queue và side effect; chuyển traffic không tự đảo được dữ liệu đã ghi.

### Canary release

Đưa phiên bản mới tới một phần nhỏ traffic hoặc resource. Tăng dần phạm vi khi metric tốt. Chọn canary đại diện, tránh chỉ chọn tenant nhỏ dễ xử lý.

### Feature flag

Tách deploy code/spec khỏi thời điểm bật behavior. Flag cần owner, default, scope, expiration và audit. Flag cũ phải được dọn để tránh nhiều nhánh hành vi tồn tại mãi.

### Batch rollout

Áp dụng theo partition, tenant, namespace hoặc nhóm record. Giới hạn batch size và tốc độ để kiểm soát tải và phạm vi lỗi.

### Chọn chiến lược theo đặc tính

| Đặc tính thay đổi | Chiến lược phù hợp để cân nhắc |
|---|---|
| Stateless service | Rolling, canary hoặc blue-green |
| Query read-only | Canary theo traffic/tenant |
| Stream processor có state | Rolling có state compatibility hoặc parallel consumer |
| Schema migration | Expand-contract và rollout theo thứ tự |
| Desired-state resources | Reconcile theo namespace/batch |
| Rule set | Shadow evaluation rồi bật action |
| Permission policy | Test deny/allow và staged enforcement |

## 10. Kiểm tra trước và sau triển khai

Preflight và post-deploy validation bổ sung cho nhau.

### Pre-deploy

- Syntax/schema/semantic validation.
- Dependency và version compatibility.
- Authorization và secret references.
- Dry-run diff và execution plan.
- Resource budget.
- Test suite và migration check.
- Rollback/roll-forward plan.
- Baseline metrics và health criteria.

### Post-deploy

- Runtime version đúng artifact dự kiến.
- Controller đã hội tụ desired state.
- Query result hoặc data quality invariant đúng.
- Error rate, latency và resource usage trong giới hạn.
- Không phát sinh delete/write ngoài plan.
- Consumer cũ vẫn hoạt động nếu cần compatibility window.
- Audit event và deployment record đầy đủ.

### Health gate

Đặt ngưỡng cụ thể trước khi rollout, ví dụ:

- Error rate không tăng quá mức cho phép.
- p95 latency không vượt SLO.
- Data quality checks pass.
- Reconcile backlog không tăng liên tục.
- Không có permission denial ngoài dự kiến.
- Không có resource drift nghiêm trọng.

Ngưỡng phải dựa trên baseline và SLO của hệ thống, không chọn sau khi xem kết quả.

## 11. Migration dữ liệu và schema

Schema và data migration thường khó rollback hơn ứng dụng vì dữ liệu mới có thể đã được ghi và consumer khác có thể đã phụ thuộc schema mới.

### Expand-contract pattern

Một cách triển khai thay đổi schema an toàn:

1. **Expand:** thêm field/table/index mới mà code cũ vẫn hoạt động.
2. **Dual compatibility:** code mới đọc được schema cũ và mới; ghi dữ liệu theo chiến lược tương thích.
3. **Backfill:** điền dữ liệu cũ theo batch có thể retry.
4. **Switch:** chuyển consumer sang field/schema mới.
5. **Verify:** kiểm tra completeness và consistency.
6. **Contract:** sau khi mọi consumer đã chuyển, loại bỏ field cũ trong một release riêng.

Không xóa field cũ ngay khi thêm field mới. Consumer cũ có thể vẫn đang chạy hoặc được deploy chậm.

### Migration phải có tính idempotent

Nếu job backfill chạy lại sau timeout, nó không nên nhân đôi dữ liệu hoặc ghi sai kết quả. Có thể dùng key ổn định, upsert, checkpoint hoặc batch marker.

### Backward và forward compatibility

- Backward compatibility: phiên bản mới đọc/hiểu dữ liệu hoặc contract cũ.
- Forward compatibility: phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu/field mới.

Hệ thống cần định nghĩa rõ consumer nào phải tương thích theo chiều nào trong giai đoạn rollout.

### Lock và concurrency

Migration cần tránh chạy song song nhiều lần hoặc xung đột với application write. Dùng migration lock, advisory lock, maintenance window hoặc batch coordination tùy hệ thống. Kiểm tra lock timeout và cách resume sau lỗi.

## 12. Rollback và roll-forward

Rollback đưa hệ thống về một revision hoặc behavior trước đó. Roll-forward tạo một revision mới để sửa trạng thái hiện tại.

Hai cách này có mục tiêu khác nhau:

| Tình huống | Hướng xử lý thường phù hợp |
|---|---|
| App release không tương thích, dữ liệu chưa đổi | Rollback app/spec |
| Feature flag gây lỗi | Tắt flag hoặc rollback behavior |
| Query plan mới chậm | Revert spec/optimizer setting |
| Schema đã mở rộng nhưng chưa contract | Có thể rollback app, giữ schema mới |
| Backfill ghi dữ liệu sai | Dừng, xác định phạm vi và repair/compensate |
| Dữ liệu đã bị xóa hoặc ghi đè | Restore/point-in-time recovery hoặc roll-forward từ nguồn chuẩn |
| API/resource đã có side effect | Reconcile/compensate theo contract, không giả định revert tự động |

### Rollback không phải lúc nào cũng đảo ngược dữ liệu

Ví dụ một phiên bản mới đã gửi payment request hoặc phát event ra hệ thống khác. Đưa application binary về phiên bản cũ không rút lại payment hoặc xóa event đã được consumer xử lý.

Với side effect không thể đảo ngược, cần:

- Idempotency key.
- Outbox và event version.
- Compensation action có kiểm soát.
- Reconciliation từ source of truth.
- Audit và khả năng truy nguyên.

### Roll-forward khi dữ liệu đã tiến hóa

Nếu schema mới đã được consumer sử dụng, quay về schema cũ có thể làm mất dữ liệu hoặc khiến consumer mới lỗi. Tạo migration sửa lỗi có thể an toàn hơn. Roll-forward phải có plan, validation và backup như một deployment mới.

## 13. Thiết kế rollback plan

Rollback plan cần được viết trước khi triển khai, không chờ incident mới quyết định.

Nội dung nên có:

- Trigger: metric hoặc điều kiện nào khiến dừng/rollback.
- Owner: ai có quyền quyết định.
- Target revision: phiên bản quay về.
- Scope: toàn bộ hay chỉ canary/tenant/partition.
- State compatibility: phiên bản cũ có đọc được dữ liệu hiện tại không?
- Side effects: action nào đã xảy ra và không thể đảo tự động?
- Recovery: backup, restore, replay hoặc compensation.
- Verification: điều kiện xác nhận rollback thành công.
- Communication/audit: ghi nhận quyết định và kết quả.

### Rollback cần kiểm tra dependency

Quay về application version cũ nhưng giữ connector, schema hoặc function package mới có thể không tương thích. Cần pin hoặc kiểm tra toàn bộ dependency graph, không chỉ version của application.

### Giữ artifact cũ

Lưu artifact, đặc tả, dependency lockfile, migration và policy revision đủ lâu để phục hồi theo retention policy. Một tag Git đơn lẻ không đảm bảo image, plugin hoặc external dependency cũ vẫn còn truy cập được.

## 14. Rollback cho SQL và query specification

Query khai báo thường ít side effect hơn write pipeline, nhưng vẫn có thể gây thay đổi nếu query tạo bảng, ghi kết quả hoặc chạy DML.

### Read-only query

Với query báo cáo:

- Lưu revision SQL và parameter schema.
- So sánh logical/physical plan.
- Canary một phần traffic.
- Theo dõi latency, scan volume và output correctness.
- Revert query revision nếu plan hoặc semantics không đạt.

### DML và materialized output

Với INSERT, UPDATE, MERGE hoặc refresh materialized table:

- Ghi batch/run ID.
- Xác định transaction boundary.
- Kiểm tra row count và invariant trước commit nếu có thể.
- Lưu checkpoint hoặc source snapshot.
- Thiết kế delete/compensation theo run ID nếu cần.
- Không xóa output cũ trước khi output mới được xác minh.

Ví dụ ghi output vào bảng versioned:

~~~sql
INSERT INTO reporting.daily_revenue_runs
    (run_id, report_date, region, revenue)
SELECT
    :run_id,
    :report_date,
    region,
    SUM(total)
FROM sales.orders
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY region;
~~~

Việc lưu run_id giúp truy nguyên và có thể cleanup một lần chạy cụ thể theo policy. Nó không tự làm cho thao tác an toàn; cần unique constraint, transaction và kiểm tra duplicate.

### Plan regression

Một SQL revision có thể giữ nguyên kết quả nhưng physical plan chậm hơn. So sánh estimated/actual rows, join order, spill, scan volume và latency trên dữ liệu đại diện trước khi rollout toàn bộ.

## 15. Rollback cho Java Stream và pipeline

Java Stream pipeline thường nằm trong application release, nhưng pipeline xử lý batch/event có thể đã ghi output hoặc checkpoint.

### Application rollback

Giữ artifact build bất biến, config tương thích và migration contract để có thể chạy lại version cũ.

### Batch processing

Ghi:

- Input range hoặc snapshot ID.
- Job version.
- Output partition/run ID.
- Checkpoint và progress.
- Idempotency key.
- Schema version của output.

Nếu job lỗi giữa chừng, resume từ checkpoint hoặc chạy lại batch theo semantics idempotent. Không chạy lại toàn bộ nếu side effect không được bảo vệ.

### Stream processing

Stateful stream processor cần kiểm tra state schema compatibility. Phiên bản mới có thể thay key, window, aggregation state hoặc serialization format. Rollback binary cũ không có ích nếu nó không đọc được state mới.

Có thể cần:

- Savepoint/checkpoint trước rollout.
- Dual-run hoặc shadow processing.
- Versioned state serializer.
- Replay từ durable log.
- State migration.
- Drain và handoff có kiểm soát.

## 16. Rollback cho logic, constraint và rule engine

Rule set hoặc constraint model có thể thay đổi quyết định của nhiều hệ thống downstream.

### Shadow evaluation

Chạy rule version mới song song với version hiện tại nhưng không thực thi action. So sánh:

- Số rule match.
- Kết quả classification.
- Số nghiệm/loại nghiệm.
- Những record có decision khác.
- Thời gian và resource budget.

Shadow mode cần bảo đảm function được gọi không tạo side effect. Nếu rule engine có action, tách evaluation khỏi action execution.

### Version hóa rule và model

Gắn revision cho rule set, model, solver configuration và input schema. Lưu decision trace đủ để tái lập kết quả mà không lưu dữ liệu nhạy cảm quá mức.

### Khi rule đã tạo side effect

Nếu rule mới đã gửi message hoặc cập nhật resource, rollback rule set chỉ ngăn action trong tương lai. Cần xử lý các action đã xảy ra bằng compensation hoặc reconciliation. Không giả định rule version cũ sẽ tự đảo trạng thái.

## 17. Rollback cho desired-state controller

Desired-state controller liên tục so sánh desired và observed state. Nếu chỉ đổi manifest về revision trước, controller sẽ cố hội tụ về trạng thái cũ theo semantics của resource.

### Quy trình

1. Lưu desired revision hiện tại và revision trước.
2. Chạy diff/plan cho revision cần áp dụng.
3. Kiểm tra resource có thay đổi ngoài owner scope không.
4. Apply theo batch/namespace.
5. Theo dõi reconcile status và health.
6. Nếu lỗi, đặt desired revision về bản trước hoặc tạo corrective revision.
7. Quan sát controller hội tụ và xác minh side effect.

### Không phải field nào cũng rollback an toàn

Ví dụ:

- Replicas có thể giảm lại.
- Image tag có thể đổi về phiên bản trước nếu image còn tồn tại.
- Secret rotation có thể yêu cầu giữ credential cũ trong một khoảng chuyển tiếp.
- PVC/data volume không tự quay về nội dung cũ khi đổi manifest.
- Xóa resource có thể làm mất state ngoài cluster.

### Ownership và drift

Controller khác hoặc operator có thể sửa resource trong lúc rollback. Cần kiểm tra field ownership, conflict và source of truth. Không ghi đè field không thuộc quyền quản lý của controller.

## 18. Database migration và rollback an toàn

Schema migration là trường hợp cần thận trọng vì DDL có thể không transactional hoặc có lock/behavior khác nhau theo database.

### Phân loại migration

- Additive: thêm column/table/index.
- Transformative: backfill hoặc chuyển đổi giá trị.
- Destructive: drop/rename field, xóa dữ liệu.
- Constraint tightening: thêm NOT NULL, UNIQUE, foreign key hoặc validation.

Additive thường dễ tương thích hơn destructive. Với thay đổi destructive, cần xác nhận không còn consumer dùng schema cũ.

### Rollback migration

Một migration có thể có down script nhưng không có nghĩa down script phục hồi dữ liệu. Nếu đã drop column hoặc transform mất thông tin, down migration không thể tái tạo dữ liệu cũ nếu không có backup/snapshot.

Trước migration có rủi ro:

- Backup/point-in-time recovery đã được kiểm tra.
- Có snapshot hoặc export cần thiết.
- Có plan restore và thời gian phục hồi dự kiến.
- Có owner chịu trách nhiệm.
- Có validation trước/sau.
- Có cách xử lý write phát sinh trong thời gian migration.

### Migration lock và version table

Dùng migration history để biết script nào đã chạy. Chống hai deployment cùng chạy migration. Nếu migration thất bại, ghi trạng thái rõ để operator biết có thể retry, resume hay cần manual repair.

## 19. Data contract và consumer compatibility

Một đặc tả có thể được nhiều consumer sử dụng. Thay đổi schema hoặc semantics cần kiểm tra tất cả consumer đang phụ thuộc.

### Consumer-driven contract test

Consumer công bố những field, type, ordering hoặc behavior mà nó cần. Producer chạy contract tests trước khi phát hành thay đổi.

### Schema evolution

Các thay đổi thường cần xem xét:

- Thêm field optional.
- Thêm field required.
- Đổi type hoặc precision.
- Đổi enum value.
- Đổi nullability.
- Đổi timezone/format.
- Đổi semantics của field mà không đổi tên.
- Đổi ordering hoặc duplicate behavior.

Một thay đổi thêm field vẫn có thể phá strict deserializer. Một thay đổi type từ integer sang decimal có thể mất precision nếu consumer cũ cast về integer.

### Deprecation window

Khi bỏ field/API:

1. Đánh dấu deprecated.
2. Thông báo owner và consumer.
3. Thu thập usage telemetry.
4. Cung cấp replacement.
5. Chờ consumer chuyển đổi.
6. Chỉ xóa sau khi hết thời hạn và không còn usage hợp lệ.

## 20. Rollout policy và feature flags

Feature flag giúp tách việc deploy artifact khỏi thời điểm kích hoạt behavior.

### Flag cần metadata

- Owner.
- Purpose.
- Default value.
- Scope/targeting.
- Expiration date.
- Rollback behavior.
- Audit history.

### Flag không thay authorization

Ẩn một chức năng bằng flag không có nghĩa principal không có quyền gọi API. Authorization vẫn phải được kiểm tra ở runtime.

### Tránh flag interaction

Nhiều flag có thể tạo tổ hợp behavior khó kiểm thử. Hãy giới hạn số flag liên quan, xác định dependency và dọn flag sau khi rollout hoàn tất.

## 21. Observability và quyết định dừng rollout

Rollout cần được điều khiển bằng dữ liệu:

- Deployment revision và stage.
- Số resource đã cập nhật/tổng số.
- Reconcile success/failure.
- Error/timeout rate.
- p50/p95/p99 latency.
- CPU, memory, I/O, network.
- Data quality và result diff.
- Permission denied ngoài dự kiến.
- Queue depth, lag và retry.
- Số action ngoài plan.

### So sánh với baseline

Canary cần so sánh cohort mới và cohort cũ trong cùng khoảng thời gian, cùng loại traffic và cùng điều kiện. Nếu tải hoặc dữ liệu khác nhau đáng kể, chênh lệch metric có thể không do phiên bản mới.

### Tự động pause/rollback

Có thể tự động pause khi:

- Error rate vượt threshold.
- Health check thất bại liên tiếp.
- Data invariant bị vi phạm.
- Reconcile backlog tăng không kiểm soát.
- Resource usage vượt budget.
- Có delete hoặc write ngoài expected plan.

Tự động rollback chỉ nên bật khi thao tác rollback đã được kiểm thử và an toàn với trạng thái dữ liệu hiện tại. Nếu không chắc, tự động pause và yêu cầu quyết định có kiểm soát.

## 22. Recovery: backup, restore, replay và compensation

Rollback revision chỉ là một phần của recovery.

### Backup và restore

Backup cần được kiểm tra khả năng restore, consistency và thời gian phục hồi. Một file backup chưa từng restore thử không chứng minh hệ thống có thể phục hồi.

### Point-in-time recovery

Với database hỗ trợ PITR, có thể phục hồi về thời điểm trước lỗi. Cần xác định cách xử lý transaction hợp lệ phát sinh sau thời điểm đó và cách chuyển traffic sang restored instance.

### Replay

Với event log bền vững, có thể replay từ offset/checkpoint. Consumer phải idempotent hoặc có deduplication để không nhân đôi side effect.

### Compensation

Một thao tác không thể đảo ngược bằng cách đặt trạng thái cũ có thể cần thao tác bù. Ví dụ hoàn tiền cho một payment đã capture hoặc phát event correction. Compensation là một business operation mới, cần authorization, audit và idempotency.

### Reconciliation

Với desired state, đặt lại desired spec hoặc tạo corrective spec để controller đưa resource về trạng thái mong muốn. Cần phân biệt drift có thể sửa tự động với stateful data cần restore/compensate.

## 23. Diễn tập rollback và recovery

Không chờ production incident mới thử rollback.

### Game day

Chọn một thay đổi có kiểm soát và diễn tập:

- Canary gây tăng latency.
- Migration thất bại giữa chừng.
- Connector credential bị revoke.
- Controller không thể hội tụ.
- Consumer không đọc được schema mới.
- Stream processor không load được checkpoint.

Đo thời gian phát hiện, thời gian quyết định, thời gian phục hồi và dữ liệu bị ảnh hưởng.

### Kiểm tra runbook

Runbook cần có:

- Trigger và severity.
- Người điều phối.
- Artifact/revision cần khôi phục.
- Lệnh hoặc thao tác đã được kiểm thử.
- Kiểm tra dependency.
- Cách pause traffic/job/controller.
- Restore/replay/compensation steps.
- Post-recovery validation.

### RTO và RPO

- RTO: thời gian mục tiêu để khôi phục dịch vụ.
- RPO: lượng dữ liệu tối đa có thể mất tính theo thời gian.

Rollback strategy và backup cadence phải phù hợp RTO/RPO. Không thể hứa khôi phục trong vài phút nếu restore database thực tế cần hàng giờ.

## 24. Ví dụ một deployment có kiểm soát

Giả sử thay đổi đặc tả báo cáo doanh thu:

### Revision mới

~~~yaml
apiVersion: reports.example/v2
kind: RevenueReport
metadata:
  name: daily-revenue
  revision: 18
spec:
  source: reporting.orders_v2
  groupBy: [region]
  measure:
    name: revenue
    expression: sum(net_total)
  output: reporting.daily_revenue_v2
~~~

### Preflight

- Schema orders_v2 tồn tại.
- net_total có kiểu numeric phù hợp.
- Principal có SELECT trên source columns.
- Principal có INSERT trên output.
- Function/dependency version đã pin.
- Query plan không scan vượt budget.
- Output schema tương thích consumer.
- Dry-run không có delete action.

### Rollout

1. Chạy unit/integration/contract tests.
2. Chạy query shadow để so kết quả với revision 17.
3. Ghi output vào bảng versioned mới.
4. So sánh aggregate theo region và date.
5. Canary một nhóm report consumer.
6. Theo dõi latency, error và data quality.
7. Chuyển consumer sang v2 khi gate pass.
8. Giữ v1 trong deprecation window.

### Recovery

Nếu query v2 sai kết quả nhưng output v1 còn nguyên:

- Dừng job v2.
- Không chuyển thêm consumer.
- Đặt consumer về v1.
- Ghi nhận run_id và xóa/đánh dấu output v2 sai theo policy.
- Sửa đặc tả thành revision 19 và chạy lại validation.

Nếu v2 đã được downstream dùng để tạo side effect, cần truy nguyên consumer và thực hiện compensation hoặc correction. Chỉ revert file YAML không sửa được dữ liệu đã phát tán.

## 25. Những sai lầm thường gặp

**Chỉ kiểm tra syntax.** Document parse được nhưng dependency, quyền hoặc semantics sai. Thêm semantic, authorization và compatibility checks.

**Dry-run rồi apply mà không revalidate.** State có thể thay đổi giữa hai bước. Re-check conflict và permission khi apply.

**Deploy khác nội dung ở từng môi trường.** Kết quả staging không đại diện production. Promote cùng artifact, bind config có kiểm soát.

**Review source nhưng không review plan.** Một thay đổi nhỏ có thể tạo nhiều resource hoặc scan lớn. Review resolved diff và plan.

**Dùng một chiến lược rollout cho mọi loại thay đổi.** Stateful pipeline, schema và stateless service có yêu cầu khác nhau. Chọn theo compatibility và side effect.

**Rollback binary rồi giả định dữ liệu đã quay lại.** Side effect và migration vẫn tồn tại. Có data recovery/compensation plan riêng.

**Viết down migration nhưng không kiểm tra mất dữ liệu.** Down script có thể không phục hồi được giá trị đã drop. Backup và expand-contract.

**Không pin dependency.** Đặc tả cũ chạy với function/connector mới và cho kết quả khác. Pin hoặc record dependency versions.

**Canary chỉ chọn nhóm dễ.** Không phát hiện hot tenant hoặc dữ liệu lệch. Chọn cohort đại diện và có heavy-user profile.

**Tự động rollback mọi lỗi.** Có lỗi mà rollback gây thêm mất dữ liệu. Pause trước; chỉ tự động rollback khi thao tác an toàn đã được diễn tập.

**Không giữ artifact cũ.** Có revision nhưng image/plugin/dependency đã bị xóa. Lưu đủ artifact theo retention policy.

## 26. Quy trình triển khai đặc tả an toàn

1. Tạo revision bất biến và gắn owner.
2. Pin schema, engine và dependency versions cần thiết.
3. Validate syntax, schema, semantics và references.
4. Kiểm tra authorization, secret reference và resource budget.
5. Tạo dry-run/plan và lưu diff.
6. Review risk, compatibility, migration và recovery plan.
7. Chạy test unit, integration, contract và data validation.
8. Promote artifact qua development và staging.
9. Rollout canary hoặc batch có health gate.
10. Theo dõi convergence, SLO và side effects.
11. Mở rộng rollout nếu đạt ngưỡng.
12. Pause/rollback/roll-forward theo loại lỗi và state đã phát sinh.
13. Xác minh kết quả, lưu audit và cập nhật deployment record.
14. Dọn feature flag, compatibility code và revision cũ theo deprecation policy.

## 27. Checklist trước khi triển khai production

- Đặc tả có version, owner và revision bất biến.
- Engine/schema/dependency compatibility đã được xác nhận.
- Secret được tham chiếu an toàn, không nằm trong artifact.
- Syntax, schema và semantic validation đã pass.
- Dependency và authorization đã được kiểm tra.
- Dry-run/plan cho thấy đầy đủ read/write/delete/resource changes.
- Unknown/unverified checks được xử lý theo policy.
- Artifact staging giống artifact production.
- Contract tests bao phủ consumer quan trọng.
- Migration có expand-contract hoặc kế hoạch tương đương.
- Rollout có canary/batch và health gates.
- Metrics baseline và rollback trigger được xác định trước.
- Rollback plan xét cả application, schema, data và external side effect.
- Backup/restore/replay/compensation đã được kiểm tra nếu cần.
- Artifact cũ và dependency cần phục hồi vẫn còn.
- Audit ghi revision, actor, approval, plan và outcome.

## 28. Tự kiểm tra mức độ hiểu

1. Vì sao đặc tả khai báo cần được version hóa như code?
2. Phân biệt source specification, desired state, observed state và effective state.
3. Preflight validation cần kiểm tra những lớp nào ngoài syntax?
4. Dry-run khác transaction và apply như thế nào?
5. Vì sao cần review resolved plan thay vì chỉ xem source diff?
6. Khi nào nên dùng canary, rolling, blue-green hoặc batch rollout?
7. Expand-contract giúp schema migration tương thích ra sao?
8. Vì sao rollback application không tự đảo dữ liệu và side effect?
9. Khi nào roll-forward an toàn hơn rollback?
10. Stateful stream processor cần chuẩn bị gì trước rollback?
11. Desired-state controller có thể khôi phục resource nào và không thể tự khôi phục điều gì?
12. RTO và RPO ảnh hưởng recovery strategy như thế nào?
13. Vì sao cần diễn tập rollback và restore trước incident?

Triển khai đặc tả an toàn là một chuỗi kiểm soát từ version hóa, validation, dry-run, review, rollout tới quan sát và recovery. Rollback chỉ đáng tin khi biết rõ dữ liệu, schema, dependency và side effect nào đã thay đổi. Hãy thiết kế khả năng quay về ngay từ lúc tạo đặc tả, dùng canary và health gate để giới hạn phạm vi lỗi, đồng thời chuẩn bị roll-forward, restore, replay hoặc compensation cho những thay đổi không thể đảo ngược bằng một lần đổi version.
