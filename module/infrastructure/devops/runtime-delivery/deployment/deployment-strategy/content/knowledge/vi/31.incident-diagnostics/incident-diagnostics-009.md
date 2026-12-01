# Xử lý rollback thất bại vì schema, cấu hình hoặc bí mật không còn tương thích

> **Chương: Sự cố và chẩn đoán.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn xử lý tình huống đã quyết định quay về release cũ nhưng phiên bản cũ không còn chạy an toàn vì database schema, runtime configuration hoặc secret/credential đã thay đổi.

## 1. Vì sao rollback có thể thất bại?

Rollback thường được hiểu là đưa ứng dụng về image hoặc function version trước đó. Nhưng một release làm thay đổi nhiều trạng thái cùng lúc:

- Binary/image/function version.
- Database schema, dữ liệu và migration state.
- Runtime configuration, feature flag và endpoint.
- Secret version, credential rotation và trạng thái revocation.
- IAM/RBAC permission, certificate và trust policy.
- Queue/event schema, checkpoint và side effect.

Việc đổi image về bản cũ không tự khôi phục những trạng thái này. Một ứng dụng cũ có thể không đọc được cột mới, không hiểu enum mới, thiếu config key, gọi endpoint đã bị bỏ hoặc không thể xác thực bằng credential cũ đã bị revoke.

Ví dụ:

1. Release v3.2 thêm cột payment_state_v2 và bắt đầu ghi trạng thái mới.
2. Secret database credential cũ bị thu hồi sau rotation.
3. Config cũ trỏ tới endpoint đã ngừng hoạt động.
4. Release v3.2 phát hiện lỗi nghiệp vụ; operator chuyển traffic về v3.1.
5. v3.1 khởi động nhưng không thể đọc dữ liệu mới, không xác thực được database hoặc gọi nhầm endpoint.

Đây không còn là thao tác đổi image đơn thuần. Cần xác định trạng thái nào đã thay đổi, trạng thái nào có thể đảo ngược, và cách khôi phục dịch vụ mà không làm mất hoặc nhân đôi dữ liệu.

## 2. Phân biệt bốn loại rollback

| Loại | Đối tượng được đưa về | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| Application rollback | Binary/image/function version | v3.2 → v3.1 | Không tự khôi phục schema, config hoặc secret |
| Configuration rollback | Config revision/feature flag | config-42 → config-41 | Revision cũ có thể tham chiếu endpoint/secret không còn hợp lệ |
| Traffic rollback | Route/Service selector/alias | Green → Blue | Chỉ đổi nơi nhận request mới; không đảo side effect |
| Data/schema recovery | Schema/data state | Restore snapshot, forward migration hoặc repair | Có thể mất dữ liệu mới, cần kiểm soát consistency và downtime |

Secret rollback là một trường hợp riêng của secret lifecycle. Secret value cũ có thể đã hết hạn, bị rotate hoặc bị revoke vì lý do bảo mật. Không được khôi phục credential đã bị thu hồi chỉ để làm ứng dụng cũ chạy lại. Khi đó cần cấp credential mới hợp lệ, cập nhật reference/config và xác minh runtime identity.

Một lần recovery có thể kết hợp nhiều loại hành động, nhưng phải phân biệt rõ mỗi hành động tác động tới lớp nào.

## 3. Phân loại nguyên nhân trước khi thay đổi

Khi rollback thất bại, thu thập lỗi cụ thể và phân loại:

### 3.1. Schema hoặc dữ liệu không tương thích

- column/table/type does not exist.
- Enum/state mới không được binary cũ nhận diện.
- Constraint hoặc index mới làm query cũ lỗi.
- Binary cũ đọc sai semantics của field đã đổi.
- Migration đã drop/rename field cũ.
- Event hoặc message backlog mang schema mới.
- Data format trên disk không được phiên bản cũ hỗ trợ.

### 3.2. Configuration không tương thích

- Thiếu key mới bắt buộc.
- Key bị đổi tên hoặc đổi kiểu.
- Endpoint, hostname, port hoặc TLS mode đã thay.
- Feature flag đã bật behavior tạo dữ liệu mới.
- Config cũ trỏ tới service/region đã ngừng.
- Runtime không reload config như kỳ vọng.
- Config revision bị rollback nhưng secret reference không còn active.

### 3.3. Secret/credential không tương thích

- Password/token cũ đã rotate hoặc revoke.
- Certificate hết hạn hoặc trust chain đã thay.
- KMS key/policy không cho phép decrypt.
- Workload identity/role trust policy đã đổi.
- Secret version cũ bị disabled hoặc deleted.
- Ứng dụng cũ dùng authentication method đã ngừng hỗ trợ.
- Connection pool vẫn giữ credential cũ sau rotation.

### 3.4. Lỗi khác bị nhầm là rollback incompatibility

- Route chưa hội tụ hoặc connection cũ chưa drain.
- Pod cũ chưa Ready hoặc image pull thất bại.
- DNS/CDN cache còn state cũ.
- IAM permission bị thiếu do policy rollout.
- Downstream outage độc lập với release.

Không thay database schema hoặc rotate secret lần nữa trước khi có bằng chứng rằng đó là nguyên nhân. Ghi lại error message, release ID, config revision, secret reference/version metadata, request/trace ID và thời điểm bắt đầu lỗi.

## 4. Nguyên tắc xử lý: ổn định dịch vụ trước, bảo toàn dữ liệu và credential

Thứ tự ưu tiên khi rollback không tương thích:

1. Ngăn mở rộng tác động: dừng promotion, pause rollout hoặc giảm traffic tới candidate.
2. Xác định request/job nào đang chạy và trạng thái dữ liệu có thể đã ghi.
3. Bảo toàn log, audit, database transaction và queue/checkpoint cần điều tra.
4. Xác định phiên bản cũ có thể chạy với schema/config/secret hiện tại không.
5. Chọn một recovery path được hỗ trợ: forward-fix, compatibility adapter, config repair, credential reissue hoặc data restore có kiểm soát.
6. Chỉ route traffic về phiên bản cũ khi mọi dependency bắt buộc đã tương thích.
7. Đối soát dữ liệu, side effect và backlog sau khi dịch vụ phục hồi.

Không route-back mù chỉ vì image cũ đã có sẵn. Không xóa dữ liệu mới hoặc khôi phục credential bị thu hồi để làm cho trạng thái giống hệt trước release.

## 5. Decision tree: chọn recovery path

~~~text
Rollback về release cũ thất bại
              |
              v
   Dịch vụ có đang bị ảnh hưởng?
        /              \
      Có                Không
      |                  |
 Pause/contain       Giữ trạng thái an toàn,
 candidate traffic   thu thập bằng chứng
      |
      v
 Xác định blocker chính
      |
  +---+------------------+-------------------+
  |                      |                   |
 Schema/data          Config              Secret/identity
  |                      |                   |
  v                      v                   v
 Cũ đọc được          Revision cũ         Credential cũ
 state hiện tại?      còn hợp lệ?          còn active?
  |                      |                   |
 +--+--+              +--+--+             +--+--+
 |     |              |     |             |     |
Có    Không           Có   Không          Có   Không
 |      |              |     |             |     |
Route  Forward-fix/   Restore config     Reissue/rotate
back   adapter/repair + validate          credential
        hoặc restore                         |
  |                                           |
  +--------------------+----------------------+
                       |
                       v
         Compatibility + health + business gate
                       |
                       v
              Route/promote có kiểm soát
                       |
                       v
             Reconcile dữ liệu và audit
~~~

Decision tree là khung phân loại. Nếu có nhiều blocker cùng lúc, phải giải quyết tất cả; một nhánh pass không bù được nhánh khác fail.

## 6. Schema đã thay đổi: xác định mức độ đảo ngược

Không phải mọi database migration đều có thể rollback bằng cách chạy migration ngược.

### 6.1. Thay đổi additive

Ví dụ:

- Thêm nullable column.
- Thêm table mới.
- Thêm index không phá query cũ.
- Thêm field optional vào event.

Nếu binary cũ bỏ qua các field mới và schema cũ vẫn tồn tại, application rollback có thể an toàn. Tuy vậy, phải kiểm tra constraint, trigger, default, index lock và query planner; một thay đổi “chỉ thêm cột” vẫn có thể làm write/query cũ bị ảnh hưởng.

### 6.2. Thay đổi destructive

Ví dụ:

- Drop hoặc rename column mà binary cũ còn dùng.
- Đổi kiểu dữ liệu không thể đọc ngược.
- Thay enum và ghi giá trị mới.
- Gộp hoặc tách bảng rồi xóa cấu trúc cũ.
- Thay encoding/on-disk format.
- Xóa dữ liệu hoặc thay semantics.

Sau khi thay đổi destructive đã được áp dụng hoặc dữ liệu mới đã được ghi, rollback binary cũ có thể không an toàn. Có thể cần roll-forward, compatibility view/adapter, backfill hoặc restore có kiểm soát.

### 6.3. Phân biệt schema rollback và data rollback

Schema rollback thay cấu trúc database; data rollback thay nội dung dữ liệu. Hai việc này khác nhau.

- Có thể thêm lại một column nhưng không khôi phục được giá trị đã bị xóa.
- Có thể restore snapshot cũ nhưng mất giao dịch hợp lệ phát sinh sau snapshot.
- Có thể chuyển traffic về binary cũ nhưng binary đó vẫn đọc state mới.
- Có thể reverse một migration cấu trúc nhưng không reverse được side effect bên ngoài.

Không chạy down migration chỉ vì deployment rollback. Trước tiên xác định migration có reversible không, dữ liệu nào đã được ghi và có thể mất những gì.

## 7. Dùng expand-migrate-contract để giữ đường rollback

Một cách giảm rủi ro là tách thay đổi schema thành nhiều release:

1. **Expand:** thêm cấu trúc mới theo hướng additive, giữ cấu trúc cũ.
2. **Compatible application:** phát hành code có thể đọc/ghi theo quy tắc chuyển tiếp.
3. **Migrate:** backfill dữ liệu theo batch, có checkpoint và đối soát.
4. **Switch:** chuyển read/write path hoặc feature flag sau khi dữ liệu đã sẵn sàng.
5. **Observe:** giữ cấu trúc cũ trong rollback window.
6. **Contract:** chỉ xóa cấu trúc cũ khi không còn binary/consumer nào cần và rollback window đã kết thúc.

### 7.1. Ví dụ đổi tên cột

Giả sử orders.customer_name cần đổi thành orders.customer_display_name.

Không nên:

1. Rename cột ngay.
2. Deploy code mới.
3. Khi lỗi, rollback code cũ và phát hiện cột customer_name không còn.

Quy trình an toàn hơn:

1. Thêm customer_display_name, giữ customer_name.
2. Deploy code tương thích, đọc cột mới nếu có và fallback cột cũ.
3. Dual-write trong thời gian chuyển đổi nếu cần, bảo đảm transaction consistency.
4. Backfill dữ liệu cũ sang cột mới và đối soát.
5. Chuyển toàn bộ read path sang cột mới.
6. Giữ cột cũ trong rollback window.
7. Sau khi xác nhận không còn code cũ, ngừng dual-write và drop cột cũ trong release riêng.

### 7.2. Không dual-write tùy tiện

Dual-write có thể tạo dữ liệu lệch nếu một lần ghi thành công ở cột mới nhưng thất bại ở cột cũ. Dùng transaction khi cùng database hỗ trợ, hoặc outbox/reconciliation khi phải đồng bộ qua nhiều hệ thống. Ghi lại nguồn dữ liệu có thẩm quyền và cách xử lý conflict.

## 8. Rollback thất bại vì enum hoặc state mới

Ví dụ version mới ghi order_status = READY_FOR_PICKUP, nhưng version cũ chỉ biết:

PENDING, PAID, PACKING, SHIPPED, CANCELLED.

Nếu route traffic về binary cũ, code có thể:

- Throw exception khi parse enum.
- Map giá trị mới thành null/default sai.
- Bỏ qua đơn hàng.
- Chuyển state sai khi update.
- Gây lỗi báo cáo hoặc downstream event.

Recovery options:

- Roll-forward một bản tương thích hiểu cả enum cũ và mới.
- Dùng adapter/view ánh xạ state mới sang representation cũ nếu semantics không mất.
- Chặn ghi state mới trong thời gian chuyển đổi nếu nghiệp vụ cho phép.
- Repair dữ liệu có kiểm soát sau khi xác định state machine và audit.

Không map tự động READY_FOR_PICKUP thành SHIPPED chỉ để code cũ chạy; hai trạng thái có thể mang ý nghĩa nghiệp vụ khác nhau.

## 9. Configuration rollback: revision cũ có còn đúng?

Config thường được thay cùng release nhưng có lifecycle riêng. Trước khi khôi phục config:

- Kiểm tra schema/type/range của từng key.
- Xác minh endpoint/hostname vẫn tồn tại.
- Kiểm tra TLS mode, CA bundle và certificate.
- Xác minh region, tenant và namespace.
- Kiểm tra feature flag và rollout cohort.
- Xác minh config reload/restart semantics.
- Kiểm tra secret reference/version mà config trỏ tới.

### 9.1. Config revision không phải snapshot của toàn bộ hệ thống

Một config revision cũ có thể chứa:

- URL của database endpoint đã đổi.
- Feature flag đã bị xóa.
- Secret reference đã bị revoke.
- Certificate path không còn mount.
- Queue/topic đã được migrate.
- Schema version cũ không còn được consumer hỗ trợ.

Khôi phục revision cũ chỉ là một thao tác trên config store. Cần validate dependency và runtime behavior trước khi áp dụng.

### 9.2. Tạo recovery config revision

Nếu config cũ tham chiếu secret đã bị thu hồi, tạo một revision mới kết hợp:

- Các setting ứng dụng đã được xác minh từ config cũ.
- Endpoint/feature setting còn hợp lệ.
- Secret reference trỏ tới credential mới đang active.
- Config schema tương thích với binary được chọn.

Không sửa lịch sử hoặc tái kích hoạt secret đã bị revoke. Recovery revision mới phải có owner, lý do và audit record riêng.

## 10. Secret rotation và revocation: không khôi phục credential đã bị thu hồi

Secret có lifecycle riêng:

- **Active:** được phép sử dụng.
- **Rotating:** credential mới đã được cấp, hai credential có thể cùng hợp lệ trong khoảng overlap nếu chính sách cho phép.
- **Expired:** hết hạn theo thời gian.
- **Revoked:** bị thu hồi; không được sử dụng lại.
- **Disabled/Deleted:** không còn được cung cấp theo trạng thái của secret manager.

Một rollback không thể biến credential revoked thành hợp lệ. Nếu credential bị thu hồi vì nghi ngờ lộ lọt, việc khôi phục nó có thể tái mở đường truy cập trái phép.

### 10.1. Phân biệt rotation và compromise

**Rotation định kỳ:**

1. Cấp credential mới.
2. Cho phép overlap ngắn nếu policy hỗ trợ.
3. Cập nhật secret reference hoặc version.
4. Reload/restart workload theo cơ chế an toàn.
5. Xác minh connection mới dùng credential mới.
6. Thu hồi credential cũ sau khi không còn consumer sử dụng.

**Credential bị compromise:**

1. Revoke credential bị ảnh hưởng theo incident policy.
2. Cấp credential mới từ nguồn tin cậy.
3. Cập nhật secret manager và workload identity.
4. Xác minh mọi replica/region đã dùng credential mới.
5. Đóng connection pool hoặc session còn dùng credential cũ.
6. Kiểm tra access log và dấu hiệu sử dụng trái phép.

Không duy trì overlap với credential bị compromise chỉ để tránh gián đoạn. Containment bảo mật có thể cần ưu tiên hơn khả năng rollback ứng dụng cũ.

### 10.2. Connection pool có thể giữ credential cũ

Ứng dụng có thể đã đọc secret mới nhưng connection pool vẫn giữ connection được tạo bằng credential cũ. Ngược lại, một Pod chưa reload vẫn cố mở connection bằng credential cũ.

Kiểm tra:

- Secret version thực tế được mount/resolve.
- Environment variable có cần restart Pod mới nhận giá trị không.
- Projected volume refresh semantics.
- SDK/secret cache TTL.
- Connection pool max lifetime và reconnect behavior.
- Database audit log cho identity/credential đang kết nối.

Không log secret value để chứng minh version. Ghi metadata version ID hoặc fingerprint an toàn nếu nền tảng hỗ trợ.

## 11. Recovery khi schema, config và secret cùng thay đổi

Trong thực tế có thể gặp nhiều blocker đồng thời. Ví dụ:

- Binary cũ không đọc được enum mới.
- Config cũ trỏ tới endpoint đã decommission.
- Secret cũ đã revoke.

Một kế hoạch phục hồi nên:

1. Giữ candidate không nhận thêm traffic hoặc giảm exposure.
2. Xác định dữ liệu đã được ghi bởi candidate và event đang chờ.
3. Tạo config recovery revision từ setting tương thích.
4. Cấp credential mới hợp lệ và cập nhật secret reference.
5. Chọn binary có thể đọc schema/state hiện tại: phiên bản cũ có adapter, bản hotfix hoặc forward-fix.
6. Test trên snapshot/clone hoặc staging có schema tương đương.
7. Xác minh quyền, connection, health và business flow.
8. Chuyển traffic từng bước và quan sát.
9. Đối soát dữ liệu, side effect và backlog.

Nếu không tồn tại binary nào có thể chạy an toàn với schema/state hiện tại, cần forward-fix hoặc restore dữ liệu theo kế hoạch đã phê duyệt. Không ép binary cũ chạy trên state mà nó không hiểu.

## 12. Khi nào nên forward-fix thay vì rollback?

| Điều kiện | Hướng xử lý ưu tiên |
| --- | --- |
| Binary mới lỗi nhưng schema/config/secret vẫn tương thích với bản cũ | Application rollback có thể phù hợp |
| Schema additive, code cũ bỏ qua phần mới | Có thể rollback sau khi test |
| Schema destructive hoặc dữ liệu mới không đọc được bởi code cũ | Forward-fix/adapter/data repair |
| Config mới có key bắt buộc nhưng config cũ thiếu | Recovery config revision hoặc hotfix tương thích |
| Secret cũ đã revoke/compromise | Cấp credential mới; không khôi phục secret cũ |
| Endpoint cũ đã decommission | Dùng endpoint hợp lệ hoặc forward-fix |
| Queue chứa event schema mới | Consumer tương thích, transform/replay có kiểm soát hoặc roll-forward |
| Side effect đã phát ra bên ngoài | Reconciliation/compensation, không chỉ đổi image |
| Không rõ dữ liệu đã ghi tới đâu | Pause, bảo toàn bằng chứng và đối soát trước khi đổi trạng thái |

Forward-fix thường phù hợp khi trạng thái dữ liệu đã tiến về phía trước và không thể đảo an toàn. Một bản hotfix nhỏ có thể giữ schema/config hiện tại, khôi phục hành vi đúng và giảm rủi ro hơn việc quay về binary cũ.

## 13. Data restore: chỉ dùng khi hiểu rõ mất mát và consistency

Restore backup có thể khôi phục dữ liệu về thời điểm trước release, nhưng cũng có thể xóa các giao dịch hợp lệ phát sinh sau thời điểm đó.

Trước restore:

- Xác định recovery point và RPO.
- Xác định thời gian phục hồi và RTO.
- Xác định dữ liệu nào đã commit sau backup.
- Xác định side effect ngoài database: payment, email, message, webhook.
- Cô lập writer để không tiếp tục thay đổi trong lúc restore.
- Kiểm tra snapshot/backup consistency.
- Có kế hoạch replay giao dịch hợp lệ nếu cần.
- Đối soát số lượng và invariant sau restore.

Không restore riêng một bảng hoặc một node nếu quan hệ transaction/replication không cho phép. Với distributed database hoặc consensus store, dùng quy trình restore chính thức và đảm bảo các member cũ không thể ghi đồng thời.

### 13.1. Restore và replay

Nếu restore về thời điểm T0 nhưng có giao dịch hợp lệ từ T0 tới T1, cần xác định:

- Giao dịch nào đã commit.
- Giao dịch nào đã phát event.
- Event nào còn trong queue/stream.
- Side effect nào đã hoàn tất ở hệ thống ngoài.
- Cách replay mà không tạo duplicate.

Dùng idempotency key, ledger và reconciliation để phân biệt transaction cần phát lại với transaction đã hoàn tất.

## 14. Kubernetes: kiểm tra và phục hồi có kiểm soát

### 14.1. Xác định workload, image và config

~~~bash
kubectl get deployment orders-api -n production -o yaml
kubectl rollout history deployment/orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe deployment orders-api -n production
~~~

Đối chiếu image digest, Pod template, release label, config reference và ServiceAccount. Không dựa riêng vào revision number; revision history không lưu toàn bộ state bên ngoài Deployment.

### 14.2. Kiểm tra Secret reference mà không in secret value

~~~bash
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.containers[*].env[*].valueFrom.secretKeyRef.name}'
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.volumes[*].secret.secretName}'
kubectl describe pod <pod-name> -n production
~~~

Các lệnh trên hiển thị tên Secret reference và event, không đọc value. Không dùng kubectl get secret -o yaml để chép credential vào terminal log hoặc incident ticket.

Kubernetes Secret object không tự thể hiện toàn bộ lifecycle của credential trong external secret manager. Nếu dùng External Secrets, CSI driver hoặc workload identity, kiểm tra trạng thái/version qua hệ thống quản lý tương ứng.

### 14.3. Tạo recovery revision thay vì khôi phục secret cũ

Quy trình khái quát:

1. Cấp credential mới trong secret manager.
2. Cập nhật ExternalSecret/Secret reference theo quy trình được quản lý.
3. Tạo config revision mới trỏ tới secret reference mới.
4. Rollout workload có kiểm soát để mọi Pod nhận config/credential hợp lệ.
5. Xác minh connection mới và database audit identity.
6. Chỉ sau đó route traffic tới workload đã kiểm tra.

Không lưu credential thật trong manifest Git, patch command hoặc bài học/runbook.

### 14.4. Rollout undo không phục hồi dependency state

kubectl rollout undo deployment/orders-api chỉ khôi phục Pod template revision theo lịch sử Deployment. Nó không:

- Reverse database migration.
- Khôi phục ConfigMap/Secret đã thay.
- Revoke credential mới hoặc kích hoạt credential cũ.
- Khôi phục queue message/checkpoint.
- Hoàn tác side effect bên ngoài.
- Đổi Gateway/Ingress nếu route được quản lý riêng.

Chỉ dùng rollout undo khi target revision còn tương thích với schema, config, secret, IAM và event contract hiện tại. Nếu không, deploy một hotfix/recovery revision có các tham chiếu đã được xác minh.

## 15. Blue-Green và Canary khi rollback không còn tương thích

### 15.1. Blue-Green

Giữ Blue không đảm bảo Blue còn là rollback target hợp lệ. Trong thời gian Green chạy:

- Green có thể ghi schema mới.
- Config shared có thể đã thay.
- Secret của Blue có thể bị revoke.
- Worker Green có thể đã xử lý queue hoặc side effect.

Trước route-back, kiểm tra Blue có đọc được dữ liệu mới và dùng được credential/config hiện tại không. Nếu không, giữ Blue làm bằng chứng hoặc fallback có điều kiện nhưng dùng forward-fix/adapter để khôi phục traffic.

### 15.2. Canary

Canary có thể phát hiện regression sớm khi chỉ một phần traffic tới candidate. Nhưng ngay cả 5% traffic cũng có thể ghi dữ liệu mới hoặc phát event schema mới.

Khi abort:

- Dừng tăng weight.
- Xác định candidate đã ghi những state nào.
- Kiểm tra stable có đọc được state đó không.
- Đối soát event và side effect.
- Chỉ route về stable khi compatibility gate pass.

Không giả định exposure nhỏ đồng nghĩa dữ liệu không bị thay đổi.

## 16. Runbook điều tra và khắc phục

### Giai đoạn A — Containment

1. Dừng promotion/traffic increase.
2. Pause hoặc giảm candidate traffic theo policy.
3. Giữ các workload và log cần thiết để điều tra.
4. Không xóa queue, database record, Secret metadata hoặc release history.
5. Ghi incident ID, thời điểm, release ID và người điều phối.

### Giai đoạn B — Chẩn đoán

1. Xác định lỗi là schema/data, config, secret/IAM hay routing.
2. Ghi exact error và request/trace ID.
3. Xác định release mới đã ghi dữ liệu hoặc side effect gì.
4. Kiểm tra migration history và schema hiện tại.
5. Kiểm tra config revision, key/type và endpoint.
6. Kiểm tra secret reference/version/status mà không lộ value.
7. Xác định binary cũ có thể chạy với trạng thái hiện tại không.

### Giai đoạn C — Chọn recovery path

1. Nếu chỉ lỗi binary và mọi dependency tương thích: application/traffic rollback.
2. Nếu config sai: tạo recovery config revision đã validate.
3. Nếu credential cũ revoked: reissue/rotate và cập nhật identity/reference.
4. Nếu schema additive: có thể dùng bản cũ sau compatibility test.
5. Nếu schema/data không tương thích: forward-fix, adapter hoặc data repair.
6. Nếu cần restore: xác định RPO/RTO, writer isolation và replay plan.

### Giai đoạn D — Verify và resume

1. Test trên staging/clone có schema và config tương đương.
2. Xác minh identity/permission và kết nối dependency.
3. Chạy smoke test và business transaction an toàn.
4. Đối soát dữ liệu và side effect.
5. Chuyển traffic theo từng bước.
6. Quan sát error, latency, queue age, retry và business outcome.
7. Ghi recovery revision và audit trail.

## 17. Ví dụ quyết định theo ba blocker

| Blocker | Bằng chứng | Recovery action | Không nên làm |
| --- | --- | --- | --- |
| Schema | Binary cũ lỗi enum READY_FOR_PICKUP | Forward-fix parser hoặc adapter; giữ schema tương thích | Ép map enum sang trạng thái khác |
| Config | Revision cũ trỏ endpoint decommission | Tạo recovery config revision với endpoint active | Khôi phục nguyên xi config cũ |
| Secret | Credential cũ bị revoke | Cấp credential mới, update reference, reload connection pool | Re-enable credential revoked |
| Schema + config | Column mới và endpoint cũ không còn | Compatibility hotfix + recovery config | Chỉ rollout undo Deployment |
| Config + secret | Config cũ trỏ secret version đã revoke | Giữ setting hợp lệ, tạo reference mới | Ghi secret value vào YAML |
| Cả ba | Binary cũ không đọc state, config sai và credential cũ revoked | Contain, forward-fix/adapter, recovery config và credential mới | Route-back mù hoặc restore không có replay plan |

## 18. Bài thực hành: rollback sau migration database

### Bối cảnh

Release orders-api v3.2 đã:

- Thêm enum READY_FOR_PICKUP.
- Bắt đầu ghi giá trị mới cho một số đơn hàng.
- Đổi config từ ORDERS_DB_URL sang ORDERS_PRIMARY_URL.
- Rotate database credential; credential cũ đã bị revoke.

Sau release, tỷ lệ lỗi API tăng. Nhóm muốn quay về v3.1.

### Nhiệm vụ

1. Xác định vì sao kubectl rollout undo có thể không khôi phục dịch vụ.
2. Xác định dữ liệu nào khiến v3.1 không tương thích.
3. Xử lý config cũ và secret cũ như thế nào?
4. Chọn forward-fix hay data restore.
5. Nêu các gate trước khi route traffic về backend phục hồi.

### Gợi ý lời giải

Rollout undo chỉ đổi Pod template về image v3.1. v3.1 có thể không parse được READY_FOR_PICKUP, config cũ dùng key/endpoint không còn và credential cũ đã revoke. Không re-enable credential cũ. Trước tiên pause candidate traffic và xác định số đơn đã ghi state mới.

Ưu tiên forward-fix hoặc adapter giúp ứng dụng xử lý enum mới và dùng config revision mới trỏ tới credential active. Nếu có thể chứng minh state mới chưa được ghi hoặc v3.1 có compatibility adapter, mới cân nhắc route-back. Data restore chỉ dùng khi có quyết định chấp nhận mất/đối soát giao dịch sau recovery point và có replay plan. Trước cutover, kiểm tra DB connection, read/write, state transition, idempotency, queue backlog, business transaction và audit.

## 19. Bài thực hành: credential bị compromise trong lúc rollback

### Bối cảnh

Release mới thay đổi authentication sang credential version 12. Trong quá trình incident, security team xác định credential version 11 đã bị lộ và revoke. Operator muốn khôi phục config revision trước release, vốn tham chiếu version 11.

### Nhiệm vụ

1. Có được phép bật lại version 11 để rollback không?
2. Làm sao khôi phục ứng dụng cũ mà vẫn giữ revocation?
3. Cần xử lý connection pool và replica chưa reload thế nào?
4. Cần bằng chứng gì để xác nhận credential mới đã có hiệu lực?

### Gợi ý lời giải

Không re-enable version 11. Giữ revocation và xử lý như security incident. Cấp credential mới từ secret manager, tạo recovery config revision giữ các setting ứng dụng cũ nhưng tham chiếu credential active mới. Rollout/reload mọi replica, đóng connection pool cũ theo graceful procedure, xác minh database audit cho thấy identity/credential mới được sử dụng. Kiểm tra mọi region/worker/cronjob và thu hồi session cũ. Sau đó mới cho traffic quay về binary cũ nếu schema và event state cũng tương thích.

## 20. Checklist trước khi xác nhận rollback thành công

### Application và schema

- [ ] Binary target có thể đọc schema/state hiện tại.
- [ ] Enum, field, constraint và event contract tương thích.
- [ ] Migration có thể đảo ngược hoặc đã có forward-fix/adapter.
- [ ] Không có data loss ngoài kế hoạch.
- [ ] Queue/stream backlog và checkpoint được xử lý.

### Configuration

- [ ] Config revision được xác minh theo từng key.
- [ ] Endpoint, region, TLS và feature flag còn hợp lệ.
- [ ] Config schema tương thích với binary target.
- [ ] Recovery config revision được lưu và audit.

### Secret và identity

- [ ] Không khôi phục credential đã revoked/compromised.
- [ ] Secret reference trỏ tới version active.
- [ ] Runtime identity có đúng permission.
- [ ] Replica/worker/region đã reload credential.
- [ ] Connection pool/session cũ đã được xử lý.
- [ ] Secret value không xuất hiện trong log, manifest hoặc ticket.

### Traffic và business

- [ ] Route/selector/alias trỏ tới backend đã xác minh.
- [ ] Readiness, dependency health và smoke test đạt.
- [ ] Business transaction và state transition đúng.
- [ ] Idempotency/reconciliation ngăn duplicate side effect.
- [ ] Queue age/retry/DLQ và data integrity đạt.
- [ ] Có rollback window và owner quan sát.

### Audit và recovery

- [ ] Lưu release ID, image digest, schema version và config revision.
- [ ] Ghi secret reference/version metadata, không ghi secret value.
- [ ] Ghi lý do chọn rollback/forward-fix/restore.
- [ ] Backup/PITR và replay plan có bằng chứng.
- [ ] Incident timeline và quyết định được lưu.

## Ghi nhớ

Rollback ứng dụng không đồng nghĩa rollback toàn bộ hệ thống. Binary cũ chỉ chạy an toàn nếu schema/data, config, secret, IAM, event contract và downstream vẫn tương thích. Khi rollback thất bại, hãy dừng promotion, bảo toàn dữ liệu và bằng chứng, phân loại blocker rồi chọn forward-fix, adapter, recovery config, credential reissue hoặc data restore có kiểm soát.

Không khôi phục credential đã bị revoke hoặc compromise. Không chạy down migration hay restore snapshot chỉ vì image cũ không khởi động. Kiểm tra dữ liệu mới đã ghi, event backlog, side effect và khả năng đọc của phiên bản mục tiêu. Chỉ route traffic sau khi health, compatibility và business gate đạt; ghi lại recovery revision, audit và giới hạn rollback còn lại.
