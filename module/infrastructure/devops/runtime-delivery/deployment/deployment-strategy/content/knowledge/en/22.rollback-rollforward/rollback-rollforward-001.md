# Phân biệt quay lui phiên bản với sửa tiếp trên phiên bản mới

> **Phạm vi bài học:** Rollback và Roll-forward trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn lựa chọn giữa quay về bản phát hành ổn định trước đó và triển khai một bản sửa tiếp theo trên phiên bản hiện tại. Quyết định được đặt trong bối cảnh Recreate, Rolling Update, Blue-Green, Canary và triển khai Kubernetes/cloud, có xét đến schema, dữ liệu đã ghi, side effect, feature flag, traffic routing và thời gian phục hồi.

## 1. Rollback và roll-forward giải quyết vấn đề gì?

Sau khi một bản phát hành tạo lỗi, đội vận hành cần khôi phục dịch vụ nhanh và bảo vệ dữ liệu nghiệp vụ. Có hai hướng xử lý chính:

- **Rollback:** đưa hệ thống về một phiên bản hoặc cấu hình đã biết là ổn định trước đó. Thường là chuyển traffic về artifact cũ, khôi phục image digest, tắt hành vi mới hoặc khôi phục một release đã được kiểm chứng.
- **Roll-forward:** giữ nền tảng hiện tại và triển khai một thay đổi tiếp theo để sửa lỗi. Thay đổi có thể là hotfix, patch, cấu hình mới, migration bổ sung hoặc bản build mới đã sửa nguyên nhân.

Ví dụ checkout v2 bị lỗi khi tạo đơn hàng:

~~~text
Release trước:
  checkout v1  ---> Database schema S1
       |
       v
  Hoạt động ổn định

Release mới:
  checkout v2  ---> Database schema S2
       |
       v
  Tạo đơn hàng lỗi / timeout

Lựa chọn A — Rollback:
  Route traffic về checkout v1
  Giữ schema S2 nếu v1 còn tương thích

Lựa chọn B — Roll-forward:
  Sửa lỗi trên code v2
  Build checkout v2.0.1
  Test và triển khai bản sửa theo release gate
~~~

Rollback thường phù hợp khi phiên bản cũ vẫn chạy được với trạng thái dữ liệu và dependency hiện tại. Roll-forward phù hợp khi quay lại phiên bản cũ không an toàn, không tương thích hoặc không giải quyết được trạng thái đã thay đổi.

Hai hướng này không loại trừ nhau trong một incident. Đội vận hành có thể tắt feature flag để giảm tác động ngay, route traffic về stable, sau đó triển khai forward fix. Có thể rollback ứng dụng nhưng vẫn forward-fix dữ liệu. Điều quan trọng là xác định từng lớp đang được khôi phục: traffic, artifact, config, schema, record nghiệp vụ hay side effect bên ngoài.

## 2. Phân biệt những thứ có thể rollback

Từ “rollback” thường được dùng chung cho nhiều hành động khác nhau. Cần tách rõ:

| Đối tượng | Ví dụ hành động | Có thể quay lại dễ dàng không? |
| --- | --- | --- |
| Traffic | Chuyển route từ Green về Blue hoặc Canary về Stable | Thường nhanh nếu backend cũ còn khỏe |
| Application artifact | Chạy lại image digest trước đó | Có điều kiện; phụ thuộc schema/data/runtime |
| Configuration | Khôi phục config revision | Có điều kiện; có thể làm thay đổi hành vi tức thì |
| Feature flag | Tắt treatment hoặc bật kill switch | Thường nhanh, nhưng propagation cần xác minh |
| Database schema | Chạy down migration hoặc restore | Rủi ro cao; có thể mất dữ liệu hoặc phá consumer khác |
| Business data | Khôi phục record, sửa giá trị hoặc compensation | Cần phân tích nghiệp vụ và audit |
| External side effect | Refund, hủy shipment, gửi thông báo bù | Không thể “undo” nguyên trạng; cần thao tác bù |
| Queue/event | Replay, reprocess hoặc chuyển consumer | Cần idempotency và kiểm tra side effect |

Một lệnh quay lại image không tự động đảo giao dịch đã commit. Chuyển Service selector về Blue không thu hồi email đã gửi. Lệnh Kubernetes rollout undo không tự reverse database migration. Một feature flag OFF không xóa dữ liệu mà treatment đã ghi.

Vì vậy, incident runbook phải chỉ rõ hành động nào là rollback code, rollback traffic, config rollback, data repair hoặc compensation. Không dùng một lệnh chung để giả định toàn hệ thống đã trở về trạng thái cũ.

## 3. Khi nào nên rollback, khi nào nên roll-forward?

Quyết định dựa trên mức độ nghiêm trọng, khả năng quay lại, tính tương thích dữ liệu, thời gian phục hồi và rủi ro của bản sửa.

| Điều kiện | Rollback thường phù hợp | Roll-forward thường phù hợp |
| --- | --- | --- |
| Artifact cũ | Còn sẵn, đã biết ổn định | Không còn tương thích hoặc đã có lỗi khác |
| Schema hiện tại | Phiên bản cũ đọc/ghi an toàn | Schema đã thay đổi theo cách code cũ không hiểu |
| Dữ liệu đã ghi | Không có format/state mới gây lỗi cho bản cũ | Dữ liệu mới cần logic sửa hoặc migration tiếp |
| Nguyên nhân | Gắn rõ với release mới và bản cũ không bị ảnh hưởng | Lỗi cần thay đổi logic/config/data mới |
| Thời gian | Có thể chuyển về stable nhanh | Rollback chậm hoặc tạo thêm downtime |
| Security | Bản cũ không còn lỗ hổng liên quan | Bản cũ có lỗ hổng, không thể quay lại |
| Dependency | Bản cũ tương thích dependency hiện tại | Dependency đã nâng cấp và không hỗ trợ bản cũ |
| Side effect | Có thể dừng phát sinh mới và bản cũ tiếp tục an toàn | Cần repair/compensation hoặc logic xử lý trạng thái mới |
| Blast radius | Có thể giảm nhanh bằng route/flag | Rollback sẽ ảnh hưởng nhiều service/region hơn |

### 3.1. Rollback khi điều kiện quay lại đã được chứng minh

Ví dụ:

- v2 làm tăng 5xx ngay sau deploy.
- Database schema vẫn tương thích với v1.
- v2 chưa ghi dữ liệu theo format mới.
- Image digest v1 vẫn tồn tại.
- Dependency vẫn phục vụ contract mà v1 cần.
- Chuyển traffic về v1 có thể hoàn tất trong RTO.

Trong trường hợp này rollback thường là đường phục hồi nhanh và ít rủi ro.

### 3.2. Roll-forward khi trạng thái đã tiến lên

Ví dụ:

- v2 đã ghi dữ liệu mà v1 không đọc được.
- Migration contract đã xóa field cũ.
- Dependency đã chuyển sang protocol không hỗ trợ v1.
- Bản cũ chứa lỗ hổng bảo mật cần tránh.
- Lỗi nằm trong data transformation hoặc business state; quay code về không sửa dữ liệu sai.
- Bản sửa nhỏ có thể được test và phát hành an toàn hơn việc khôi phục toàn bộ hệ thống.

Roll-forward không có nghĩa tiếp tục mở traffic cho bản lỗi. Có thể giữ traffic ở mức thấp, tắt feature flag, route sang một pool ổn định tương thích hoặc bật maintenance trong khi chuẩn bị bản sửa.

### 3.3. Kết hợp cả hai

Một quy trình phổ biến:

1. Tắt feature flag hoặc ngừng traffic đến path lỗi.
2. Nếu artifact cũ tương thích, rollback traffic/application để giảm tác động.
3. Giữ nguyên schema mở rộng và dữ liệu đã commit.
4. Điều tra, sửa code hoặc dữ liệu bằng forward fix.
5. Triển khai bản sửa theo Canary/Blue-Green.
6. Chỉ contract hoặc cleanup sau khi release ổn định.

Đây là cách tách containment khỏi permanent fix. Không cần ép mọi hành động phải là rollback hoặc roll-forward duy nhất.

## 4. Cây quyết định phục hồi

Có thể dùng trình tự sau khi phát hiện release gây lỗi:

~~~text
             Release mới gây incident
                       |
                       v
             Có safety/data/security risk?
                 /              \
               Có                Không
               |                  |
               v                  v
       Tắt flag / stop        Xác định scope,
       traffic ngay           version và nguyên nhân
               |                  |
               +--------+---------+
                        |
                        v
          Artifact cũ còn chạy được với
          schema, data và dependency hiện tại?
                  /             \
                Có               Không
                |                 |
                v                 v
       Rollback traffic/       Giữ traffic an toàn,
       artifact có kiểm soát   chuẩn bị roll-forward
                |                 |
                v                 v
       Verify SLI và data      Build/test forward fix
                |                 |
                +--------+--------+
                         |
                         v
              Reconcile side effects/data
                         |
                         v
                 Ghi decision và audit
~~~

Cây quyết định không thay thế incident commander hoặc policy của tổ chức. Security incident, data corruption hoặc payment error có thể cần quy trình containment riêng và ưu tiên dừng hành vi gây hại ngay.

## 5. Điều kiện tương thích trước khi rollback artifact

Trước khi khởi chạy bản cũ, xác minh ít nhất các lớp sau:

### 5.1. Database schema

- Bản cũ có query được schema hiện tại không?
- Cột/bảng/index cũ còn tồn tại không?
- Constraint mới có reject write hợp lệ của code cũ không?
- Data type, nullability, enum và default có còn tương thích không?
- Migration nào đã chạy và migration nào chưa?
- Có DDL đang chạy hoặc replication chưa hoàn tất không?

Nếu đã dùng Expand–Migrate–Contract, schema expanded thường được thiết kế để cả v1/v2 cùng chạy. Giữ schema expanded và rollback app thường an toàn hơn chạy down migration vội vàng.

### 5.2. Business data

- Bản mới đã ghi record theo state/format mới chưa?
- Bản cũ có hiểu trạng thái mới không?
- Có giá trị enum mới, currency unit mới hoặc semantics mới không?
- Backfill có đang chạy dở?
- Có dual-write mismatch?
- Có giao dịch đã commit nhưng response bị mất?

Nếu v2 đã tạo state mới, có thể cần adapter, compatibility view hoặc data repair trước khi v1 nhận traffic.

### 5.3. Event và queue

- Producer v2 đã phát event schema mới chưa?
- Consumer v1 có đọc được event mới không?
- Queue có message mới chưa xử lý?
- DLQ hoặc replay có thể phát lại event nào?
- Idempotency key format có thay đổi?
- Worker v1 có thể xử lý state do worker v2 tạo?

Không rollback consumer về v1 nếu message v2 vẫn nằm trong queue và consumer cũ không hiểu payload đó.

### 5.4. Cache, session và token

- Serialization cache có thay đổi?
- Session do v2 tạo có được v1 đọc?
- Token claim hoặc signing key mới có được validator cũ chấp nhận?
- Có cache key mới hoặc state local trong Pod?
- TTL của state cũ/mới còn hiệu lực?

Nếu không tương thích, có thể cần giữ v2 reader, xóa cache theo kế hoạch hoặc dùng bridge version trước khi chuyển traffic.

### 5.5. External dependency

- API provider đã bỏ endpoint cũ?
- TLS/certificate/key đã rotate?
- Message broker/topic/consumer group đã đổi?
- Feature flag/config schema có tương thích?
- Third-party provider đã nhận request/side effect theo logic mới?

Không đánh giá rollback chỉ từ application image. Hãy đánh giá toàn bộ contract mà artifact cũ phụ thuộc.

## 6. Rollback code không đồng nghĩa rollback dữ liệu

Đây là nguyên tắc quan trọng nhất trong phục hồi production.

Giả sử checkout v2 đã tạo 100 đơn hàng bằng schema mới, sau đó phát hiện lỗi tính phí. Rollback image về v1 có thể ngăn lỗi tiếp tục xảy ra, nhưng:

- 100 đơn hàng đã tạo vẫn tồn tại.
- Phí sai đã được ghi vào ledger.
- Payment provider có thể đã capture.
- Event OrderCreated đã được publish.
- Email xác nhận có thể đã gửi.
- Downstream inventory có thể đã reserve hàng.

Những side effect đó cần được đối soát riêng.

| Trạng thái | Hành động phù hợp |
| --- | --- |
| Chỉ có request lỗi, chưa commit | Rollback app/traffic có thể đủ |
| Record commit nhưng chưa phát event | Kiểm tra outbox và state, tránh publish sai |
| Event đã phát và consumer xử lý | Reconcile consumer state, có thể cần compensation |
| Payment đã capture | Tra provider reference; refund/void theo nghiệp vụ nếu cần |
| Shipment đã tạo | Hủy shipment hoặc xử lý trả hàng theo quy trình |
| Email/webhook đã gửi | Không thể thu hồi; có thể gửi thông báo sửa |
| Data transformation sai | Data repair có audit, backup và idempotency |

Không chạy DELETE hoặc down migration để “đưa dữ liệu về như cũ” khi chưa hiểu các side effect phụ thuộc. Một giao dịch có thể đã được hệ thống khác sử dụng.

## 7. Roll-forward có kiểm soát

Roll-forward là triển khai thay đổi mới để sửa lỗi, không phải tiếp tục phát hành nhanh mà bỏ qua kiểm thử.

### 7.1. Hotfix nhỏ

Một hotfix có thể sửa:

- Null handling hoặc validation.
- Sai điều kiện feature flag.
- Timeout/retry configuration.
- Mapping enum.
- Query hoặc index usage.
- Race condition.
- Lỗi parsing hoặc API contract.

Trước khi deploy, xác định phạm vi thay đổi và kiểm tra tương thích với dữ liệu đã được bản lỗi ghi ra.

### 7.2. Forward migration

Nếu schema/data cần sửa, tạo migration mới có version riêng:

- Kiểm tra trạng thái schema hiện tại.
- Viết migration idempotent hoặc có ledger/checkpoint.
- Backfill theo batch.
- Đối soát số lượng và business invariant.
- Không ghi đè dữ liệu mới hơn.
- Có kế hoạch resume/retry.
- Chỉ bật code phụ thuộc sau khi migration gate đạt.

Không chỉnh sửa lịch sử migration đã chạy ở production để giả vờ rằng migration cũ chưa từng tồn tại. Tạo migration tiếp theo để sửa trạng thái hiện tại.

### 7.3. Roll-forward khi không thể rollback

Nếu code cũ không tương thích, giữ traffic ở stable path hiện có nếu có; nếu không, giảm traffic hoặc bật maintenance. Chuẩn bị forward fix với:

- Reproduction từ log/trace.
- Unit/integration/contract tests cho nguyên nhân.
- Migration/data repair nếu cần.
- Canary trên traffic nhỏ.
- Guardrail và rollback/forward recovery plan.
- Image digest bất biến và release record.

### 7.4. Tránh hotfix không có đường thoát

Một hotfix có thể giải quyết incident trước mắt nhưng tạo nhánh logic tạm thời. Ghi rõ:

- Lý do hotfix.
- Owner.
- Phạm vi ảnh hưởng.
- Điều kiện loại bỏ.
- Test cần bổ sung.
- Deadline cleanup.
- Có cần backport hoặc forward merge sang nhánh release khác không.

## 8. Vai trò của Feature Flag và Kill Switch

Feature flag có thể là cách containment nhanh nhất khi lỗi chỉ nằm trong một hành vi mới và code cũ vẫn hoạt động.

Ví dụ:

- v2 được deploy nhưng pricingV2 flag đang ON.
- Lỗi tính giá chỉ xảy ra khi flag ON.
- Tắt flag đưa request về logic cũ mà không cần thay image.
- Sau đó nhóm sửa code và triển khai v2.0.1.

Tuy nhiên, cần xác nhận:

- Flag propagation đến mọi instance/region.
- Default khi flag provider không truy cập được.
- Cache và local evaluation có giữ giá trị cũ không.
- Request đang chạy có hoàn tất với logic cũ/mới không.
- Dữ liệu đã được tạo từ treatment có tương thích không.
- Worker/background job có dùng cùng flag không.

Flag OFF không đảo side effect đã xảy ra. Nếu treatment đã phát event hoặc capture payment, cần reconciliation riêng.

### 8.1. Flag là cấu hình runtime, không phải rollback artifact

| Hành động | Thay đổi | Phạm vi |
| --- | --- | --- |
| Tắt flag | Ngừng một hành vi | Có thể theo cohort/region/request |
| Rollback artifact | Chạy code cũ | Toàn bộ instance hoặc pool được chọn |
| Roll-forward | Triển khai code sửa | Release mới |
| Data repair | Sửa record đã ghi | Phạm vi dữ liệu cụ thể |
| Compensation | Tạo hành động nghiệp vụ bù | Payment/refund/shipment/event |

Không dùng flag để thay thế việc sửa code lỗi vĩnh viễn. Flag tạm cần owner, expiry và cleanup plan; operational kill switch có thể được giữ nếu có mục đích vận hành rõ.

## 9. Chiến lược phục hồi theo Recreate, Rolling Update, Blue-Green và Canary

### 9.1. Recreate

Recreate dừng phiên bản cũ trước khi khởi chạy phiên bản mới. Khi có lỗi:

- Nếu artifact cũ và schema hiện tại tương thích, triển khai lại artifact cũ.
- Dự trù downtime trong lúc dừng bản lỗi và khởi động lại bản ổn định.
- Kiểm tra migration và data state trước khi quay lại.
- Nếu bản cũ không tương thích, giữ maintenance/traffic block và roll-forward.

Recreate có thể cần downtime cho cả release lẫn rollback. Health check và startup time phải nằm trong RTO.

### 9.2. Rolling Update

Rolling Update thay Pod dần. Nếu v2 lỗi:

- Dừng rollout ngay.
- Nếu Pod v1 còn healthy, giữ traffic ở các Pod ổn định.
- Dùng rollout undo hoặc apply manifest/image digest trước.
- Xác minh ReplicaSet cũ, readiness và EndpointSlice.
- Không xóa schema expanded nếu v1 còn cần.
- Theo dõi request đang chạy và drain.

Rollback cũng là một rollout mới: Pod v2 cần được thay dần bằng Pod v1. Trong lúc đó có thể vẫn có mixed-version. Cần compatibility giữa v1/v2 và dữ liệu.

### 9.3. Blue-Green

Blue-Green có thể chuyển traffic về Blue nhanh nếu Blue còn chạy và tương thích:

1. Giữ Blue sẵn sàng trong rollback window.
2. Chuyển route sang Green theo gate.
3. Khi Green lỗi, chuyển route về Blue.
4. Xác minh LB/service mesh propagation và connection draining.
5. Kiểm tra dữ liệu Green đã ghi có được Blue đọc an toàn không.
6. Giữ Green để điều tra nếu cần, không xóa bằng chứng.

Chuyển traffic nhanh không có nghĩa rollback dữ liệu. Nếu Green đã ghi format mới, Blue có thể không đọc được; phải kiểm tra trước khi failback.

### 9.4. Canary

Canary giới hạn blast radius bằng cách chỉ gửi một phần traffic đến candidate:

- Giữ traffic weight hiện tại hoặc pause rollout khi metric bất thường.
- Abort Canary và route về stable khi guardrail fail.
- Tắt flag nếu lỗi chỉ ở treatment.
- Kiểm tra side effect do cohort Canary đã tạo.
- Đối soát queue/event và transaction trước khi replay.
- Chỉ tăng traffic lại sau khi forward fix qua gate.

Canary giúp giảm phạm vi ảnh hưởng ban đầu, nhưng một request Canary vẫn có thể ghi vào database dùng chung hoặc phát event toàn hệ thống.

### 9.5. So sánh cách phục hồi

| Chiến lược | Rollback traffic | Rollback artifact | Rủi ro chính |
| --- | --- | --- | --- |
| Recreate | Không có pool cũ song song; cần khởi động lại | Redeploy artifact cũ | Downtime và schema compatibility |
| Rolling Update | Giữ/đưa traffic về Pod cũ nếu còn | Rollout ngược sang ReplicaSet/image cũ | Mixed-version trong lúc rollback |
| Blue-Green | Chuyển route về Blue nhanh | Giữ Blue, hủy/không promote Green | Dữ liệu Green đã ghi có thể không tương thích |
| Canary | Đưa weight về stable/0% candidate | Abort candidate hoặc deploy artifact cũ | Side effect đã phát sinh ở cohort nhỏ |

## 10. Kubernetes: rollback Deployment và xác minh

### 10.1. Xem lịch sử rollout

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production get deployment checkout -o wide
kubectl -n production get replicasets -l app=checkout
kubectl -n production get pods -l app=checkout -L version
~~~

Kiểm tra revision, image digest, số replica và trạng thái Ready. Không suy ra revision cũ là an toàn chỉ từ số revision; đối chiếu với release record và artifact đã được xác nhận.

### 10.2. Rollback về revision trước

~~~bash
kubectl -n production rollout undo deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

Nếu cần chọn revision cụ thể:

~~~bash
kubectl -n production rollout undo deployment/checkout --to-revision=12
~~~

Số revision là ví dụ. Phải xem rollout history trước khi chọn. Lệnh rollout undo cập nhật Pod template về revision trước; nó không tự khôi phục database, ConfigMap, Secret, external service hoặc side effect.

### 10.3. Dùng manifest/image digest đã biết

Với GitOps, thay đổi desired state về commit/revision ổn định đã được review. Nếu dùng image tag mutable, rollback có thể kéo về image khác với artifact ban đầu. Ưu tiên image digest bất biến và lưu manifest theo release ID.

Không sửa trực tiếp cluster rồi để GitOps controller lập tức reconcile ngược lại desired state lỗi. Rollback cần cập nhật nguồn desired state hoặc tạm dừng sync theo quy trình được quản lý.

### 10.4. Xác minh sau rollback

- Deployment đã chạy đúng image digest.
- ReplicaSet ổn định và Pod Ready.
- Service/Ingress/Gateway route đến backend mong muốn.
- Error rate, latency và saturation phục hồi.
- Database query/constraint không phát lỗi mới.
- Queue lag, DLQ và worker version phù hợp.
- Business metric và dữ liệu giao dịch được đối soát.
- Không còn traffic tới candidate lỗi ngoài các kết nối đang drain.

Lệnh rollout status chỉ xác nhận tiến trình rollout theo controller; nó không chứng minh nghiệp vụ đã phục hồi.

## 11. Roll-forward trên Kubernetes và GitOps

### 11.1. Build artifact mới

Mỗi forward fix cần artifact có version/digest riêng, ví dụ checkout v2.0.1. Không ghi đè image v2.0.0 bằng tag cũ vì khó tái lập chính xác trạng thái release.

### 11.2. Kiểm thử trước khi mở traffic

- Unit test tái hiện lỗi.
- Integration test với database/schema hiện tại.
- Contract test với service/consumer cũ và mới.
- Regression test cho luồng nghiệp vụ.
- Security scan nếu thay đổi liên quan dependency/auth.
- Smoke test và synthetic transaction.
- Rollback/forward recovery plan.

### 11.3. Triển khai theo gate

~~~bash
kubectl -n production set image deployment/checkout checkout=registry.example.com/checkout:v2.0.1
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

Đây là ví dụ cho lab hoặc quy trình imperative. Trong môi trường GitOps, sửa manifest trong repository và để controller đồng bộ theo pipeline được duyệt. Không dùng lệnh trực tiếp nếu policy yêu cầu mọi thay đổi đi qua Git.

### 11.4. Forward migration

Nếu forward fix cần schema/data:

1. Kiểm tra migration state hiện tại.
2. Tạo migration mới, không sửa lịch sử đã chạy.
3. Expand schema trước nếu cần.
4. Chạy backfill/repair theo batch và checkpoint.
5. Validate business invariant.
6. Deploy code tương thích.
7. Mở traffic theo nấc.
8. Chỉ contract sau rollback window.

## 12. Xử lý database và data repair khi phục hồi

### 12.1. Ưu tiên giữ schema tương thích

Nếu v2 đã thêm cột mới và v1 vẫn chạy trên schema đó, rollback app không cần chạy down migration. Giữ schema expanded giúp giảm rủi ro và cho phép forward fix tiếp tục sử dụng dữ liệu mới.

### 12.2. Data repair có audit

Data repair cần:

- Danh sách record và phạm vi ảnh hưởng.
- Nguồn dữ liệu chuẩn.
- Quy tắc chuyển đổi và lý do.
- Preview/dry-run và số lượng dự kiến.
- Checkpoint và idempotency key.
- Transaction/batch size.
- Audit log người thực hiện và thời điểm.
- Postcondition và reconciliation.
- Cách phục hồi nếu repair chạy dở.

Không thực hiện mass update/delete dựa trên giả định rằng mọi record được tạo trong release lỗi đều sai. Phải xác định record nào thực sự bị ảnh hưởng.

### 12.3. Compensation cho side effect

Một số hành động không thể đảo ngược bằng cách sửa database:

- Payment capture cần refund/void theo provider và nghiệp vụ.
- Shipment đã gửi cần hủy/return flow.
- Email đã gửi không thể thu hồi; có thể gửi thông báo sửa.
- Webhook đã gửi cần event correction hoặc consumer reconciliation.
- Voucher đã dùng có thể cần điều chỉnh ledger.

Compensation là một hành động nghiệp vụ mới, có idempotency, approval và audit. Không gọi nó là “undo” nếu hệ thống bên ngoài đã ghi nhận hành động ban đầu.

### 12.4. Restore từ backup

Restore là lựa chọn cho data corruption nghiêm trọng, nhưng thường có phạm vi lớn và RTO/RPO đáng kể. Cần xem:

- Backup consistency và thời điểm snapshot.
- Point-in-time recovery có sẵn không.
- Giao dịch hợp lệ phát sinh sau snapshot sẽ được xử lý thế nào.
- Replication topology và các region.
- External side effects không nằm trong database.
- Quy trình reconcile sau restore.

Restore database không tự khôi phục payment provider, email, queue đã tiêu thụ hoặc dịch vụ khác. Cần incident plan toàn hệ thống.

## 13. Quyết định theo RTO, RPO và blast radius

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ.
- **RPO (Recovery Point Objective):** lượng dữ liệu/thời gian mất dữ liệu tối đa chấp nhận.
- **Blast radius:** phạm vi người dùng, giao dịch, region hoặc service bị ảnh hưởng.

Rollback artifact có thể nhanh nhưng không giảm RPO nếu dữ liệu đã bị ghi sai. Restore database có thể đáp ứng tính đúng đắn nhưng vượt RTO. Roll-forward có thể giữ dữ liệu hiện tại nhưng cần thời gian build/test/deploy.

| Tình huống | RTO/RPO cần cân nhắc | Hướng xử lý thường gặp |
| --- | --- | --- |
| v2 5xx, chưa ghi dữ liệu mới | RTO ngắn, RPO ít rủi ro | Rollback traffic/artifact |
| v2 ghi sai một số record | Cần bảo toàn lịch sử giao dịch | Containment + rollback/flag + data repair |
| Migration drop cột, v1 không chạy | RTO quan trọng, schema không thể đảo dễ | Roll-forward/forward migration |
| Security vulnerability ở v1 | Không được quay lại bản có lỗ hổng | Roll-forward hoặc release an toàn khác |
| Canary lỗi chỉ một region | Giảm blast radius theo vùng | Abort region/route về stable, kiểm tra failover |
| Database corruption diện rộng | RPO và consistency quyết định | Restore/PITR + reconciliation |
| Third-party payment timeout | Kết quả giao dịch chưa rõ | Query provider/reconcile trước retry |

Đặt RTO/RPO cho từng loại sự cố và kiểm thử bằng diễn tập. Không chỉ ghi mục tiêu trong tài liệu; đo thời gian thực tế từ phát hiện đến containment, recovery và verification.

## 14. Runbook incident: rollback hay roll-forward

### 14.1. Containment ngay lập tức

- Xác nhận alert và phạm vi ảnh hưởng.
- Dừng traffic ramp hoặc rollout tiếp theo.
- Tắt kill switch/feature flag nếu hành vi mới là nguồn gây lỗi.
- Pause worker/producer nếu có side effect tiếp diễn.
- Giữ log, trace, event ID và release metadata.
- Gán incident commander và owner kỹ thuật.

### 14.2. Đánh giá khả năng rollback

- Artifact ổn định trước đó có sẵn và đúng digest không?
- Schema/data hiện tại có tương thích không?
- Queue/event/cache/session/token có đọc được không?
- Dependency có còn hỗ trợ contract cũ?
- Bản cũ có rủi ro security hoặc lỗi đã biết không?
- Traffic switch có đáp ứng RTO không?
- Có dữ liệu/side effect cần reconcile không?

### 14.3. Chọn hướng phục hồi

- Nếu tương thích và nhanh: rollback traffic/artifact.
- Nếu chỉ hành vi mới lỗi: tắt flag và giữ artifact nếu an toàn.
- Nếu code cũ không tương thích: giữ traffic an toàn và roll-forward.
- Nếu dữ liệu đã sai: containment trước, rồi data repair/compensation riêng.
- Nếu kết quả external side effect chưa rõ: chuyển UNKNOWN và đối soát trước retry.
- Nếu security issue: không quay lại artifact có lỗ hổng.

### 14.4. Verify phục hồi

- SLI/SLO trở về ngưỡng.
- Business transaction mới thành công.
- Không còn duplicate/missing operation.
- Queue lag và DLQ trong ngưỡng.
- Database integrity và replication ổn.
- Traffic đến đúng version/region.
- Client session/reconnect hoạt động.
- Không còn producer hoặc feature flag tiếp tục tạo lỗi.

### 14.5. Ghi lại quyết định

Incident record cần có:

- Release ID, image digest và config revision.
- Thời điểm phát hiện, containment, rollback/roll-forward và phục hồi.
- Metric/trace/log evidence.
- Schema migration và data state.
- Quyết định rollback hay forward, lý do và approver.
- Side effect đã xảy ra và reconciliation.
- RTO/RPO thực tế.
- Follow-up, owner và deadline.

## 15. Kiểm thử rollback và roll-forward trước production

Một kế hoạch phục hồi chưa được diễn tập chỉ là giả định.

### 15.1. Rollback drill

- Triển khai candidate vào staging.
- Tạo traffic và state đại diện.
- Chuyển route về stable.
- Khởi chạy artifact cũ trên schema hiện tại.
- Kiểm tra API, worker, queue, session và data.
- Đo thời gian phục hồi.
- Xác minh rollback không làm mất dữ liệu hợp lệ.

### 15.2. Roll-forward drill

- Tạo lỗi có thể tái hiện.
- Chuẩn bị hotfix và migration nếu cần.
- Chạy test và security checks.
- Triển khai candidate fix bằng Canary/Blue-Green.
- Xác minh metric và business invariants.
- Đo thời gian từ code fix đến phục hồi.
- Kiểm tra cách tiếp tục nếu forward fix cũng lỗi.

### 15.3. Fault injection

Trong môi trường kiểm thử, mô phỏng:

- Pod crash trong lúc request.
- Database connection reset sau commit.
- Migration job thất bại giữa các bước.
- Queue redelivery sau khi side effect đã xảy ra.
- Region failover sang version cũ.
- Feature flag propagation chậm.
- Third-party timeout với kết quả UNKNOWN.

Mục tiêu là xác minh runbook và cơ chế dữ liệu, không phải chỉ kiểm tra lệnh rollout.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi rollback image là khôi phục toàn hệ thống | Data/event/side effect vẫn ở trạng thái mới | Tách artifact, traffic, schema, data và external side effect |
| Chạy down migration ngay sau khi rollback | Mất dữ liệu hoặc phá service khác | Giữ schema expanded; contract riêng |
| Rollback về artifact cũ mà không kiểm tra schema | Code cũ lỗi query/parse | Compatibility matrix và rollback drill |
| Tiếp tục traffic khi đang chuẩn bị hotfix | Blast radius tăng | Pause/containment trước |
| Roll-forward không có test | Tạo incident thứ hai | Reproduce, test và rollout theo gate |
| Dùng mutable image tag | Không tái lập được artifact cũ | Pin image digest và release manifest |
| GitOps bị reconcile ngược lại | Rollback trực tiếp bị ghi đè | Cập nhật desired state đúng quy trình |
| Tắt flag nhưng không kiểm tra propagation | Một số instance tiếp tục chạy treatment | Xác minh config revision và runtime metrics |
| Replay queue không giữ idempotency key | Side effect bị lặp | Giữ operation ID và reconcile |
| Restore DB nhưng quên external system | State giữa các hệ thống lệch | Reconcile payment, queue, notification và partner |
| Không tính RTO/RPO | Chọn hướng phục hồi không đáp ứng mục tiêu | Diễn tập và đo thời gian thực tế |
| Không lưu decision record | Khó audit và lặp lại lỗi | Incident timeline, owner và evidence |

## 17. Bài thực hành: lựa chọn rollback hay roll-forward cho checkout

### Mục tiêu

- Nhận diện lỗi do artifact, config, schema hay dữ liệu.
- Đánh giá khả năng chạy lại v1 trên schema hiện tại.
- Thực hiện rollback traffic/artifact trên Kubernetes.
- Tạo forward fix và triển khai theo Canary.
- Đối soát side effect đã phát sinh.
- Ghi quyết định theo RTO/RPO và bằng chứng.

### Điều kiện lab

- Kubernetes cluster hoặc namespace sandbox.
- Checkout v1, v2 và v2.0.1.
- PostgreSQL sandbox có schema S1/S2.
- Feature flag checkout.newPricing.
- Gateway/Service routing có thể chuyển traffic.
- Queue giả lập OrderCreated và worker consumer.
- Dashboard error rate, latency, DB mismatch và business metric.
- Không dùng payment hoặc dữ liệu khách hàng thật.

### Thực hành A — Incident có thể rollback

1. Deploy checkout v1 và ghi image digest.
2. Mở rộng schema S1 lên S2 nhưng giữ cột cũ.
3. Deploy checkout v2 và chuyển một phần traffic.
4. Mô phỏng lỗi 5xx trong v2 trước khi ghi dữ liệu mới.
5. Dừng traffic ramp.
6. Xác minh v1 tương thích S2.
7. Rollback traffic/artifact về v1.
8. Kiểm tra error rate, latency, DB và business flow.
9. Ghi thời gian recovery và release record.

### Thực hành B — Incident cần roll-forward

1. Deploy v2 với logic mới đã ghi một số record theo format S2.
2. Mô phỏng lỗi khiến v1 không đọc được trạng thái mới.
3. Xác nhận rollback v1 không an toàn.
4. Tắt feature flag hoặc giới hạn traffic để containment.
5. Tạo v2.0.1 sửa parser/logic và giữ tương thích dữ liệu S2.
6. Chạy test, migration/repair nếu cần.
7. Triển khai v2.0.1 bằng Canary.
8. Xác minh data invariant và business outcome.
9. Mở rộng traffic sau khi gate đạt.

### Thực hành C — Side effect đã xảy ra

1. Cho v2 phát OrderCreated và worker xử lý.
2. Mô phỏng lỗi sau khi notification/payment sandbox đã thực hiện.
3. Xác định event ID, operation key và external reference.
4. Không replay message bằng key mới.
5. Đối soát trạng thái provider/worker.
6. Chạy compensation giả lập nếu cần.
7. Lưu audit record và xác minh không có duplicate.

### Thực hành D — Chọn hướng qua ma trận

Cho mỗi tình huống, ghi quyết định, điều kiện và bằng chứng:

| Tình huống | Câu hỏi | Quyết định cần đánh giá |
| --- | --- | --- |
| 5xx tăng, schema tương thích | Bản cũ có chạy được không? | Rollback |
| Feature mới gây sai giá | Có thể tắt flag an toàn không? | Flag OFF, sau đó forward fix |
| Cột cũ đã drop | Bản cũ có query được không? | Roll-forward/restore có kiểm soát |
| Payment timeout | Provider đã capture chưa? | UNKNOWN và reconcile |
| v1 có CVE nghiêm trọng | Có thể quay lại không? | Roll-forward sang artifact an toàn |
| Canary lỗi Region A | Region B có version/schema tương thích không? | Route theo region sau compatibility check |

### Nhật ký lab

| Mốc | Artifact | Schema | Traffic | Data/side effect | Quyết định |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | S1 | v1 100% | Bình thường | Stable |
| Expand | v1 | S2 | v1 100% | Cột cũ + mới | Tiếp tục |
| Canary | v2 | S2 | v1/v2 | Chưa có state mới | Observe |
| Incident A | v2 lỗi | S2 | v2 tăng lỗi | Không ghi state mới | Rollback |
| Incident B | v2 lỗi | S2 | v2 đã ghi state mới | Có state v2 | Containment + forward fix |
| Recovery | v1 hoặc v2.0.1 | S2 | Stable/canary | Reconcile hoàn tất | Verify |
| Contract | v2.0.1 | S3 nếu cần | v2.0.1 100% | Hết rollback window | Approval |

Các trạng thái chỉ minh họa. Trong lab, ghi image digest, migration ID, feature flag revision, event/operation ID, timestamp và metric trước/sau.

## 18. Tự kiểm tra kiến thức

1. Rollback artifact và rollback dữ liệu khác nhau như thế nào?
2. Vì sao schema expanded thường nên được giữ sau khi rollback ứng dụng?
3. Khi nào roll-forward an toàn hơn rollback?
4. Nếu feature flag OFF, những side effect nào vẫn cần đối soát?
5. Vì sao lệnh Kubernetes rollout undo không đủ để khẳng định hệ thống đã phục hồi?
6. Nếu v2 đã phát event mới vào queue, vì sao không nên rollback consumer về v1 ngay?
7. Khi nào cần compensation thay vì data rollback?
8. Vì sao không nên sửa lịch sử migration đã chạy ở production?
9. Blue-Green có thể chuyển traffic nhanh nhưng vẫn gặp lỗi rollback nào?
10. RTO và RPO ảnh hưởng quyết định rollback/roll-forward ra sao?
11. Khi GitOps quản lý cluster, rollback cần cập nhật gì?
12. Những điều kiện nào cần đạt trước khi tuyên bố incident đã phục hồi?

**Gợi ý đối chiếu:** (1) artifact là code; dữ liệu và side effect có vòng đời riêng; (2) giữ khả năng chạy code cũ và tránh down migration mất dữ liệu; (3) khi schema/data/dependency không còn tương thích với artifact cũ hoặc bản cũ có lỗ hổng; (4) payment, event, email, shipment, record và job đã thực hiện; (5) lệnh chỉ đổi Pod template, không xác minh DB, queue, route và nghiệp vụ; (6) message mới còn trong queue có thể không parse/xử lý được; (7) khi hành động bên ngoài đã được hệ thống khác ghi nhận; (8) vì ledger/audit và trạng thái thực tế đã tiến lên, cần migration mới; (9) Blue có thể không đọc dữ liệu Green đã ghi; (10) chúng đặt giới hạn thời gian phục hồi và dữ liệu có thể mất; (11) desired state/manifest hoặc commit ổn định; (12) SLI, business invariant, data reconciliation, queue, route và side effect đều được xác minh.

---

**Nguyên tắc vận hành:** rollback là quay về trạng thái ứng dụng đã biết ổn định khi artifact cũ còn tương thích với schema, dữ liệu và dependency hiện tại. Roll-forward là triển khai thay đổi tiếp theo khi trạng thái đã tiến lên hoặc bản cũ không còn an toàn. Trong cả hai trường hợp, phải containment trước, kiểm tra side effect/data riêng, xác minh phục hồi bằng SLI và business invariant, rồi lưu lại quyết định cùng bằng chứng.
