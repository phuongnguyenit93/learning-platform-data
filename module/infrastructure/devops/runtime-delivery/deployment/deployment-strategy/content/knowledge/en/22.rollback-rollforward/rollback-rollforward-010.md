# Diễn tập rollback và đo thời gian phục hồi thực tế

## 1. Vì sao phải diễn tập rollback?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Một chiến lược triển khai chỉ đáng tin khi đội ngũ có thể phục hồi có kiểm soát nếu release gây lỗi.

Có runbook rollback không đồng nghĩa hệ thống đã sẵn sàng rollback. Khi sự cố xảy ra, nhóm có thể phát hiện chậm, không biết revision nào ổn định, thiếu quyền truy cập, traffic không chuyển như dự kiến, Pod cũ không còn đủ capacity hoặc database đã nhận dữ liệu mà phiên bản cũ không đọc được. Một thao tác rollback có thể hoàn tất ở Kubernetes nhưng người dùng vẫn gặp lỗi vì cache, queue, session, DNS hoặc dependency chưa phục hồi.

Diễn tập rollback giúp kiểm tra toàn bộ quy trình trước khi có sự cố thật. Nhóm thực hành nhận diện tín hiệu, quyết định dừng rollout, khôi phục phiên bản hoặc chuyển traffic, xác minh dữ liệu và đo thời gian cho từng bước. Kết quả giúp biết thời gian phục hồi thực tế, điểm nghẽn và khoảng cách với mục tiêu RTO/RPO.

Sau bài học, bạn có thể:

- Phân biệt rollback, roll-forward, restore và disaster recovery.
- Hiểu RTO, RPO và cách đo thời gian phục hồi thực tế.
- Thiết kế buổi diễn tập rollback có phạm vi, giả thuyết và tiêu chí thành công rõ ràng.
- Đo thời gian phát hiện, quyết định, thực thi, khôi phục dịch vụ và xác minh dữ liệu.
- Thực hành rollback cho Kubernetes, Canary, Blue-Green, database và worker.
- Xác định khi nào nên rollback, khi nào nên roll-forward hoặc phục hồi dữ liệu.
- Ghi lại bằng chứng, sai lệch và hành động cải thiện sau diễn tập.

## 2. Phân biệt rollback, roll-forward và restore

Ba cách phục hồi này giải quyết các tình huống khác nhau.

| Cách | Ý nghĩa | Khi phù hợp | Rủi ro cần xem xét |
| --- | --- | --- | --- |
| Rollback | Quay ứng dụng, cấu hình hoặc traffic về trạng thái trước đó | Release mới gây lỗi và trạng thái cũ vẫn tương thích | Schema/dữ liệu mới có thể không tương thích với bản cũ |
| Roll-forward | Sửa lỗi bằng một phiên bản mới hơn hoặc thay đổi tiến về phía trước | Không thể quay về bản cũ an toàn hoặc hotfix nhanh hơn | Cần kiểm thử và kiểm soát thay đổi tiếp theo |
| Restore | Khôi phục dữ liệu/hệ thống từ backup hoặc recovery point | Dữ liệu bị hỏng, mất hoặc cần khôi phục trạng thái đã lưu | Có thể mất dữ liệu phát sinh sau recovery point; thời gian phục hồi dài |
| Disaster recovery | Khôi phục dịch vụ ở site/region/hệ thống dự phòng | Mất hạ tầng hoặc vùng hoạt động chính | Phụ thuộc replication, DNS, identity, network và quy trình failover |

Rollback ứng dụng không tự rollback database, queue, object storage hay side effect ở hệ thống ngoài. Restore database cũng không phải cách mặc định để xử lý mọi release lỗi: khôi phục snapshot cũ có thể làm mất giao dịch hợp lệ phát sinh sau snapshot.

Trước khi diễn tập, xác định chính xác đối tượng sẽ rollback: image, Deployment revision, route, feature flag, config, schema, dữ liệu hay toàn bộ region. Tránh dùng từ “rollback” chung chung mà không nói trạng thái nào sẽ được đưa về đâu.

## 3. RTO, RPO và thời gian phục hồi thực tế

### 3.1. RTO — Recovery Time Objective

RTO là khoảng thời gian mục tiêu tối đa để khôi phục dịch vụ về mức hoạt động đã thỏa thuận sau một sự cố. RTO cần gắn với định nghĩa “dịch vụ đã phục hồi”: endpoint trả lời được, critical journey hoạt động, hay toàn bộ workload đã ổn định.

Ví dụ, RTO 30 phút có thể có nghĩa là trong vòng 30 phút từ khi sự cố bắt đầu, người dùng có thể hoàn tất checkout ở mức SLO tối thiểu. Nó không nhất thiết có nghĩa mọi batch, dashboard hoặc tác vụ hậu kiểm đều đã hoàn tất.

### 3.2. RPO — Recovery Point Objective

RPO là mức mất dữ liệu tối đa có thể chấp nhận được, thường được diễn tả bằng khoảng thời gian dữ liệu. RPO 5 phút có nghĩa điểm khôi phục có thể thiếu tối đa khoảng 5 phút dữ liệu theo định nghĩa và cơ chế bảo vệ đã thống nhất.

RPO không phải thời gian rollback. Một hệ thống có thể phục hồi ứng dụng trong 2 phút nhưng mất 20 phút dữ liệu nếu chỉ có recovery point cũ. Ngược lại, replication gần thời gian thực có thể giữ RPO rất thấp nhưng cần nhiều thời gian để chuyển traffic và xác minh dịch vụ.

### 3.3. Thời gian phục hồi thực tế

Thời gian phục hồi thực tế phải được đo bằng timestamp từ các sự kiện đã định nghĩa. Một cách đo hữu ích là:

- T0 — sự cố hoặc lỗi được chủ động kích hoạt.
- T_detect — hệ thống hoặc người trực phát hiện.
- T_ack — người chịu trách nhiệm xác nhận và bắt đầu xử lý.
- T_decide — quyết định rollback, roll-forward hoặc phương án khác được đưa ra.
- T_action — bắt đầu hành động phục hồi.
- T_service — critical service/journey hoạt động trở lại ở mức đã định nghĩa.
- T_data — dữ liệu và side effect được xác minh an toàn.
- T_stable — dịch vụ duy trì ổn định hết cửa sổ quan sát.

Các khoảng thời gian có thể tính:

| Chỉ số | Cách tính | Ý nghĩa |
| --- | --- | --- |
| MTTD | T_detect − T0 | Thời gian phát hiện |
| Acknowledgement time | T_ack − T_detect | Thời gian có người nhận xử lý |
| Decision time | T_decide − T_ack | Thời gian chọn phương án |
| Execution time | T_service − T_action | Thời gian thực thi đến khi dịch vụ trở lại |
| Service recovery time | T_service − T0 | Thời gian từ lúc sự cố bắt đầu đến khi dịch vụ phục hồi |
| Data recovery time | T_data − T0 | Thời gian đến khi dữ liệu được xác minh |
| Stable recovery time | T_stable − T0 | Thời gian đến khi dịch vụ ổn định qua cửa sổ quan sát |

Không nên chỉ đo thời gian chạy lệnh kubectl hoặc thời gian đổi traffic. Người dùng chỉ thực sự được phục vụ khi critical journey hoạt động và các điều kiện dữ liệu cần thiết đã đạt.

### 3.4. Định nghĩa điểm kết thúc trước khi diễn tập

Một buổi diễn tập có thể có nhiều mốc kết thúc:

- **Service restored:** request quan trọng thành công và latency/error nằm trong ngưỡng.
- **Data safe:** dữ liệu, event và side effect đã được đối chiếu; không có mất hoặc nhân đôi giao dịch ngoài mức cho phép.
- **Stable:** các chỉ số duy trì trong ngưỡng qua một cửa sổ quan sát.
- **Fully recovered:** cả service, data, worker, queue và tác vụ vận hành đã hoạt động bình thường.

RTO cần ghi rõ mốc nào được dùng. Nếu chỉ dùng Service restored, hãy báo riêng Data recovery time và Stable recovery time để không che phần công việc còn lại.

## 4. Thiết kế mục tiêu phục hồi có thể kiểm chứng

Mục tiêu cần cụ thể, có thể đo và gắn với nghiệp vụ.

Ví dụ:

| Thành phần | Mục tiêu minh họa | Cách xác minh |
| --- | --- | --- |
| Checkout API | Service restored trong 15 phút | Synthetic checkout thành công, 5xx và p95 trong ngưỡng |
| Order database | RPO không quá 1 phút | So sánh commit position, transaction log và order đã xác nhận |
| Order worker | Catch up backlog trong 20 phút sau khi API phục hồi | Oldest message age và consumer lag giảm về ngưỡng |
| Payment | Không tạo charge trùng hoặc mất trạng thái giao dịch | Đối chiếu provider reference và payment ledger |
| Toàn journey | Stable trong 10 phút liên tục | Synthetic journey và business invariants đạt |

Đây chỉ là ví dụ. Mục tiêu thực tế phải xuất phát từ SLO, yêu cầu nghiệp vụ, khả năng hạ tầng và mức chấp nhận mất dữ liệu. Không đặt RTO thấp hơn khả năng kỹ thuật đã được thử nghiệm.

### 4.1. Xác định phạm vi dịch vụ tối thiểu

Với mỗi dịch vụ, ghi rõ:

- Critical user journey nào phải hoạt động trước.
- Endpoint hoặc thao tác nào có thể tạm degrade.
- Dependency nào bắt buộc, dependency nào có fallback.
- Tác vụ nền nào có thể chạy bù sau khi API phục hồi.
- Mức dữ liệu có thể chấp nhận thiếu hoặc trễ.
- Ai xác nhận service restored và ai xác nhận data safe.

Một API health endpoint trả 200 chưa đủ nếu người dùng không thể tạo đơn hoặc tra cứu trạng thái thanh toán.

## 5. Chọn kịch bản diễn tập

Không bắt đầu bằng cách làm hỏng toàn hệ thống. Chọn một kịch bản có giả thuyết rõ, phạm vi kiểm soát và cách dừng.

| Kịch bản | Sự cố mô phỏng | Mục tiêu diễn tập |
| --- | --- | --- |
| Release lỗi | v2 tăng 5xx hoặc latency | Phát hiện, hold Canary và rollback traffic |
| Pod không Ready | Startup/config lỗi sau deploy | Nhận biết rollout stalled và khôi phục replica |
| Lỗi cấu hình | Secret/flag/config mới sai | Xác định config revision và quay về giá trị tốt |
| Blue-Green cutover lỗi | Green trả lỗi sau khi nhận traffic | Chuyển route về Blue và drain connection |
| Migration tương thích kém | N không đọc được schema/dữ liệu mới | Quyết định rollback app hay roll-forward schema/code |
| Consumer lỗi | Worker N+1 không đọc message mới | Giữ message, rollback hoặc dùng compatibility consumer |
| Dependency suy giảm | Cache/DB/payment provider timeout | Xác định blast radius và dùng fallback |
| Region outage | Một vùng không phục vụ được | Failover traffic và đo recovery theo vùng |

Kịch bản phải phù hợp mức độ sẵn sàng của đội ngũ. Bắt đầu với staging hoặc môi trường rehearsal gần production; chỉ thực hiện production game day khi đã có phạm vi, phê duyệt vận hành, guardrail và phương án dừng rõ ràng.

## 6. Chuẩn bị buổi rollback rehearsal

### 6.1. Viết giả thuyết

Một giả thuyết tốt có thể kiểm chứng. Ví dụ:

“Khi checkout v2 vượt ngưỡng 5xx trong 3 phút ở Canary 10%, on-call phát hiện trong 2 phút, pause traffic trong 1 phút, chuyển traffic về v1 trong 4 phút, sau đó synthetic checkout phục hồi và không có duplicate order.”

Giả thuyết cần nêu điều kiện ban đầu, sự kiện kích hoạt, hành động mong đợi, mốc thời gian và kết quả cần xác minh.

### 6.2. Xác định người tham gia và vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Exercise lead | Điều phối, giữ phạm vi và quyết định dừng diễn tập |
| Incident commander | Tiếp nhận tín hiệu, phân công và ghi quyết định |
| Release operator | Thực hiện pause/rollback/traffic switch |
| Service owner | Xác nhận behavior và critical journey |
| Data owner/DBA | Xác minh schema, transaction, backup và data integrity |
| Observer/timekeeper | Ghi timestamp, hành động, trở ngại và bằng chứng |
| Communications owner | Cập nhật trạng thái cho nhóm liên quan theo kênh đã thống nhất |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng người thực thi không nên là người duy nhất ghi lại thời gian và tự xác nhận thành công.

### 6.3. Xác định điều kiện dừng

Dừng diễn tập nếu:

- Traffic hoặc dữ liệu thật bị ảnh hưởng ngoài phạm vi đã phê duyệt.
- Có nguy cơ mất dữ liệu hoặc side effect không thể đảo ngược.
- Dependency dùng chung vượt guardrail.
- Không còn phương án khôi phục đã xác minh.
- Người điều phối hoặc service owner yêu cầu dừng.
- Kịch bản không còn phản ánh điều kiện dự kiến và có thể gây rủi ro ngoài mục tiêu.

Điều kiện dừng phải được thống nhất trước khi bắt đầu, không đợi tới khi sự cố lan rộng.

### 6.4. Chuẩn bị trước khi kích hoạt

- Ghi lại release ID, image digest, Deployment revision và config version.
- Xác minh bản ổn định trước đó còn tồn tại và có thể chạy.
- Xác minh capacity để nhận lại traffic.
- Kiểm tra database schema và backward compatibility.
- Kiểm tra queue, in-flight message, consumer offset/ack và DLQ.
- Kiểm tra backup/recovery point nếu kịch bản liên quan dữ liệu.
- Mở dashboard, log, trace, event timeline và synthetic monitor.
- Xác nhận quyền thao tác và runbook.
- Thông báo các nhóm có dependency hoặc shared resource.
- Ghi timestamp đồng bộ, thống nhất timezone.

Không bắt đầu khi không biết rõ phiên bản ổn định là gì hoặc không xác minh được phương án phục hồi.

## 7. Các bước thực hiện một buổi diễn tập

Một vòng diễn tập chuẩn có thể đi theo trình tự:

1. **Baseline:** xác nhận service khỏe, traffic và dữ liệu ở trạng thái bình thường.
2. **Inject:** kích hoạt lỗi trong phạm vi đã chọn.
3. **Detect:** quan sát alert/synthetic monitor và ghi thời điểm phát hiện.
4. **Triage:** xác định version, route, region, cohort và dependency bị ảnh hưởng.
5. **Decide:** chọn rollback, roll-forward, traffic shift hoặc pause.
6. **Execute:** thực hiện hành động qua runbook.
7. **Verify service:** kiểm tra critical journey, error rate, latency và capacity.
8. **Verify data:** đối chiếu record, event, payment và các side effect.
9. **Observe stability:** giữ cửa sổ quan sát đủ dài để phát hiện lỗi trễ.
10. **Close:** ghi kết quả, thời gian, sai lệch và action items.

Không bỏ qua bước Verify data chỉ vì service đã trả response thành công. Một thao tác có thể được phục hồi ở tầng HTTP nhưng dữ liệu đã bị ghi sai hoặc message đang bị kẹt.

## 8. Đo thời gian bằng timeline có bằng chứng

### 8.1. Ghi timestamp theo sự kiện

Observer nên ghi lại timestamp tự động từ alert, deployment event, audit log, broker và synthetic monitor. Nếu cần ghi thủ công, thống nhất đồng hồ và timezone.

| Mốc | Timestamp | Bằng chứng |
| --- | --- | --- |
| T0 — lỗi được inject | 10:00:00 | Exercise event / change log |
| T_detect — alert phát | 10:01:20 | Alert event |
| T_ack — on-call nhận | 10:02:10 | Incident timeline |
| T_decide — chọn rollback | 10:03:40 | Decision log |
| T_action — bắt đầu rollback | 10:04:00 | Deployment audit |
| T_service — synthetic pass | 10:08:30 | Synthetic result |
| T_data — đối chiếu đạt | 10:12:00 | Reconciliation report |
| T_stable — ổn định đủ cửa sổ | 10:18:30 | Dashboard snapshot |

Với ví dụ này:
- MTTD = 1 phút 20 giây.
- Acknowledgement time = 50 giây.
- Decision time = 1 phút 30 giây.
- Service recovery time = 8 phút 30 giây.
- Data recovery time = 12 phút.
- Stable recovery time = 18 phút 30 giây.

Các mốc chỉ minh họa. Chỉ tính chỉ số khi timestamp có nguồn và định nghĩa rõ ràng.

### 8.2. Không đo từ lúc người trực bắt đầu gõ lệnh

Nếu chỉ đo thời gian thực thi lệnh rollback, nhóm bỏ qua thời gian phát hiện, phân tích, chờ phê duyệt và xác minh. Đối với RTO, cần đo từ điểm bắt đầu sự cố đã thống nhất đến mốc service restored hoặc fully recovered theo định nghĩa.

### 8.3. Ghi cả thời gian chờ

Thời gian phục hồi thường có phần lớn là chờ:
- Chờ alert được route tới đúng người.
- Chờ xác định release hoặc dependency.
- Chờ approval hoặc quyền truy cập.
- Chờ Pod startup/readiness.
- Chờ DNS/cache/session hết hiệu lực.
- Chờ queue catch up.
- Chờ reconciliation hoặc data validation.

Ghi rõ thời gian chủ động thao tác và thời gian chờ để biết cần tối ưu công cụ, quy trình hay năng lực hệ thống.

## 9. Diễn tập rollback trên Kubernetes

Giả sử Deployment checkout-api đang chạy v42 và cần quay về revision ổn định v41.

### 9.1. Xác nhận cluster và trạng thái hiện tại

~~~bash
kubectl config current-context
kubectl -n checkout get deployment checkout-api -o wide
kubectl -n checkout get replicasets -l app=checkout-api
kubectl -n checkout get pods -l app=checkout-api -L version -o wide
kubectl -n checkout rollout history deployment/checkout-api
~~~

Xác minh đúng cluster, namespace, Deployment và revision trước khi thay đổi. Không chạy rollback dựa trên tên service gần giống hoặc context chưa xác nhận.

### 9.2. Thực hiện rollback

~~~bash
kubectl -n checkout rollout undo deployment/checkout-api
kubectl -n checkout rollout status deployment/checkout-api --timeout=180s
kubectl -n checkout get pods -l app=checkout-api -L version -o wide
~~~

Lệnh undo khôi phục Pod template theo revision trước đó mà Kubernetes lưu. Trong production, nên xác minh revision mục tiêu và image digest trước khi chạy; có thể dùng tham số revision cụ thể khi đã xác nhận lịch sử. Không giả định revision liền trước luôn là bản ổn định mong muốn.

### 9.3. Xác minh sau rollback

- Deployment và ReplicaSet đạt trạng thái mong muốn.
- Pod Ready và không tăng restart bất thường.
- Traffic thực tế đã về v41.
- Synthetic login/checkout hoặc journey critical đạt.
- 5xx, timeout và p95/p99 trở lại trong ngưỡng.
- DB connection, cache, queue và downstream không bị quá tải.
- Không có dữ liệu mới mà v41 không đọc được.
- Không có request hoặc job bị xử lý trùng.

### 9.4. Giới hạn của rollout undo

Lệnh kubectl rollout undo chỉ đổi Pod template. Nó không:
- Rollback database migration.
- Khôi phục message đã ack/commit hoặc xóa event đã publish.
- Hoàn tác payment, email, webhook hay side effect bên ngoài.
- Xóa cache hoặc session đã ghi theo format mới.
- Chuyển DNS/Gateway/feature flag nếu chúng nằm ngoài Deployment.

Runbook phải có các bước riêng cho những trạng thái này.

## 10. Diễn tập Blue-Green và Canary

### 10.1. Blue-Green

Với Blue-Green, hai môi trường chạy song song. Khi Green lỗi sau cutover:

1. Xác nhận lỗi thuộc Green hay dependency dùng chung.
2. Kiểm tra Blue còn hoạt động và đủ capacity.
3. Chuyển route/service selector về Blue theo cơ chế đã định.
4. Xác nhận traffic thực tế về Blue.
5. Drain connection/session tới Green theo kế hoạch.
6. Chạy synthetic journey và kiểm tra business outcome.
7. Xác minh Blue đọc được dữ liệu Green đã ghi.
8. Giữ Green ở trạng thái cách ly để điều tra, không xóa ngay.

Nếu Green đã ghi schema hoặc giá trị mà Blue không hiểu, chuyển traffic về Blue có thể khiến lỗi dữ liệu xuất hiện sau cutover. Kiểm thử compatibility trước diễn tập.

### 10.2. Canary

Với Canary, rollback có thể là đưa weight v2 về 0%, tắt cohort/feature flag hoặc route toàn bộ traffic về v1.

1. Pause bước tăng traffic.
2. Xác định cohort/version bị ảnh hưởng.
3. Đưa weight v2 về 0 hoặc tắt flag theo runbook.
4. Xác nhận request mới không còn tới v2.
5. Drain in-flight request và worker nếu có.
6. Kiểm tra v1 có đủ capacity và tương thích dữ liệu.
7. Chạy synthetic checks trên v1.
8. Quan sát dependency shared và dữ liệu do v2 đã ghi.

Rollback traffic không tự động dừng worker hoặc hoàn tác side effect. Hãy kiểm tra tất cả workload thuộc release.

### 10.3. Đo thời gian theo từng stage

Với Canary nhiều stage, ghi thời gian pause, giảm weight, drain và đạt synthetic pass. Với Blue-Green, đo riêng thời gian route switch và thời gian session drain. Điều này giúp biết phần nào thực sự chi phối RTO.

## 11. Diễn tập rollback database và dữ liệu

Database là phần cần thận trọng nhất vì nhiều migration không thể đảo ngược an toàn.

### 11.1. Phân loại thay đổi

| Thay đổi | Khả năng rollback | Cách tiếp cận |
| --- | --- | --- |
| Additive column/table | Thường có thể giữ lại khi rollback app | Giữ schema mở rộng, quay app về phiên bản tương thích |
| Backfill dữ liệu | Phụ thuộc mapping và write đồng thời | Reconcile, forward-fix hoặc phục hồi từ bản sao |
| Đổi tên/xóa cột | Có thể phá binary cũ | Expand-Migrate-Contract; tránh drop trong rollback window |
| Đổi semantics/enum | Khó đảo ngược nếu giá trị mới đã được ghi | Giữ compatibility reader hoặc roll-forward |
| Data transformation mất thông tin | Không thể đảo ngược từ dữ liệu đã chuyển | Backup, mapping log và recovery plan |
| DDL phá hủy | Có thể cần restore/forward-fix | Diễn tập trên bản sao tương đương production |

### 11.2. Rollback ứng dụng, giữ schema mở rộng

Đây thường là lựa chọn an toàn hơn khi N+1 chỉ thêm cột hoặc bảng và N vẫn chạy được trên schema mới. Quay ứng dụng về N nhưng giữ cấu trúc database mới. Sau khi điều tra, nhóm có thể roll-forward code hoặc hoàn tất migration.

Không cần xóa cột mới chỉ để “đưa database về như cũ”. DDL xóa cột có thể gây lock, mất dữ liệu hoặc tạo thêm rủi ro.

### 11.3. Khi nào cần restore dữ liệu?

Restore phù hợp khi dữ liệu bị hỏng hoặc mất và không thể sửa an toàn bằng forward-fix/reconciliation. Trước khi restore:
- Xác định recovery point và dữ liệu phát sinh sau đó.
- Tính RPO thực tế.
- Xác định giao dịch cần replay từ log/queue/provider.
- Kiểm tra ảnh hưởng tới các service dùng chung database.
- Thử restore trên môi trường riêng và đo thời gian.
- Có owner phê duyệt việc mất hoặc tái tạo dữ liệu.

Không restore snapshot cũ một cách máy móc nếu sẽ làm mất giao dịch hợp lệ sau snapshot.

## 12. Diễn tập queue, worker và tác vụ nền

Rollback consumer phải bảo toàn message đã được publish.

Kiểm tra:
- Consumer N có đọc được message do producer N+1 tạo không?
- Message nào đang in-flight hoặc chưa ack/commit?
- Offset có được giữ đúng khi đổi binary không?
- Retry/DLQ có chứa schema mới không?
- Consumer có idempotent khi nhận lại message không?
- Queue backlog có tăng vượt SLA không?
- Event đã phát tiếp có side effect nào cần đối chiếu không?

Trong diễn tập, dừng poll/fetch, drain handler, ack/commit những message hoàn tất và để broker giao lại message chưa hoàn tất. Không purge queue hoặc reset offset chỉ để làm dashboard hết lag.

Sau rollback, chạy consumer với concurrency thấp, kiểm tra schema và business invariant, rồi tăng dần tốc độ. Đo riêng thời gian service API phục hồi và thời gian queue catch up.

## 13. Kiểm tra dependency, cache, session và routing

Một rollback ứng dụng có thể chưa phục hồi trải nghiệm nếu trạng thái phụ trợ vẫn ở phiên bản mới.

| Thành phần | Vấn đề sau rollback | Cách xác minh/phục hồi |
| --- | --- | --- |
| Cache | v2 ghi serializer/key mà v1 không đọc được | Version hóa key, reader đa format hoặc invalidate có kiểm soát |
| Session/token | Claim hoặc signing key mới không tương thích | Xác minh validator, key rotation và session lifetime |
| DNS/Gateway | Traffic vẫn route tới endpoint mới | Kiểm tra route, weight, TTL và actual request version |
| Connection pool | Connection cũ còn giữ session hoặc endpoint | Drain, reconnect và quan sát pool saturation |
| Feature flag | Flag vẫn bật cho cohort lỗi | Xác nhận evaluation và propagation ở mọi replica |
| Identity provider | Config/redirect/certificate mới còn hiệu lực | Kiểm tra login journey và trust configuration |
| External provider | Payment/webhook đã thực hiện side effect | Tra cứu reference và reconciliation, không gọi lại bằng key mới |
| Object storage/CDN | File hoặc cache asset mới đã phát ra | Kiểm tra versioning, cache invalidation và backward compatibility |

Không xóa cache toàn hệ thống như phản xạ mặc định. Cache invalidation có thể tạo stampede và làm database quá tải. Chọn phạm vi và tốc độ phù hợp.

## 14. Xác minh phục hồi bằng nhiều lớp bằng chứng

Một buổi diễn tập chỉ đạt khi có bằng chứng ở các lớp cần thiết.

### 14.1. Workload

- Deployment/ReplicaSet/Pod ở trạng thái mong muốn.
- Đúng image digest/version.
- Pod Ready, restart và termination ổn định.
- Capacity đủ cho traffic hiện tại.

### 14.2. Traffic và trải nghiệm

- Routing thực tế tới version đúng.
- Synthetic critical journey thành công.
- Error rate, timeout và latency trong ngưỡng.
- Không có cohort/region quan trọng bị che bởi metric tổng.

### 14.3. Dữ liệu và nghiệp vụ

- Record count, invariant và trạng thái giao dịch hợp lệ.
- Không có duplicate payment/order ngoài quy tắc.
- Event/queue được xử lý đúng và không mất message.
- CDC/replication bắt kịp nếu liên quan.
- Side effect ngoài được đối chiếu.

### 14.4. Ổn định

- Các chỉ số giữ trong ngưỡng qua cửa sổ quan sát.
- Queue backlog giảm về mức bình thường.
- Dependency không tiếp tục tăng saturation.
- Không xuất hiện lỗi trễ từ job hoặc client cũ.
- Người phụ trách xác nhận trạng thái.

## 15. Tính thời gian phục hồi và so sánh với mục tiêu

Ví dụ một dịch vụ đặt RTO 15 phút và RPO 1 phút. Trong buổi diễn tập:

| Chỉ số | Kết quả đo | Mục tiêu | Đánh giá |
| --- | ---: | ---: | --- |
| MTTD | 1 phút 20 giây | ≤ 2 phút | Đạt |
| Acknowledgement | 50 giây | ≤ 1 phút | Đạt |
| Decision time | 1 phút 30 giây | ≤ 2 phút | Đạt |
| Service recovery | 8 phút 30 giây | ≤ 15 phút | Đạt |
| Data recovery | 12 phút | ≤ 15 phút | Đạt |
| Stable recovery | 18 phút 30 giây | ≤ 15 phút nếu RTO bao gồm ổn định | Không đạt |
| Data loss window | 20 giây | ≤ 1 phút | Đạt |

Kết quả cho thấy endpoint phục hồi trong RTO 15 phút, nhưng trạng thái ổn định chỉ đạt sau 18 phút 30 giây. Nếu RTO của tổ chức được định nghĩa là Fully recovered, buổi diễn tập chưa đạt. Cần sửa định nghĩa hoặc cải thiện quy trình, không thay đổi nhãn kết quả để làm đẹp báo cáo.

RPO được đánh giá riêng qua dữ liệu mất hoặc transaction gap, không suy ra từ service recovery time.

### 15.1. Phân tích phần thời gian chiếm nhiều nhất

Tách tổng thời gian thành:
- Phát hiện và route alert.
- Xác nhận/triage.
- Quyết định.
- Thực thi rollback.
- Startup/readiness/traffic drain.
- Data reconciliation.
- Stable observation.

Ưu tiên cải thiện đoạn chiếm nhiều thời gian hoặc có biến động lớn giữa các lần diễn tập. Ví dụ nếu thao tác rollback chỉ mất 2 phút nhưng chờ phê duyệt mất 8 phút, tối ưu câu lệnh không giải quyết được điểm nghẽn chính.

## 16. Ghi nhận kết quả và cải thiện runbook

Sau buổi diễn tập, tạo một record có thể kiểm tra lại.

| Trường | Nội dung |
| --- | --- |
| Exercise ID | Mã buổi diễn tập |
| Service/release | Service, release ID, image digest |
| Strategy/stage | Canary 10%, Blue-Green, Rolling Update... |
| Scenario | Sự cố được mô phỏng |
| Start/end | T0, T_service, T_data, T_stable |
| RTO/RPO | Mục tiêu áp dụng |
| Actual recovery | Service/data/stable recovery time |
| Data validation | Kết quả đối chiếu và sai lệch |
| Evidence | Alert, deployment audit, logs, traces, dashboard |
| Outcome | Pass/Fail/Partial |
| Blockers | Quyền, công cụ, thiếu thông tin, dependency |
| Action items | Việc cần làm, owner, due date và cách xác minh |

### 16.1. Action item phải đo được

Tránh ghi “cải thiện rollback”. Hãy ghi hành động cụ thể, ví dụ:

- Bổ sung release ID và image digest vào dashboard trước ngày X.
- Tự động kiểm tra revision ổn định trong pipeline.
- Thêm synthetic checkout theo version và region.
- Tạo test xác minh N đọc được schema sau migration.
- Bổ sung inbox/idempotency cho consumer trước khi cho phép retry.
- Diễn tập lại và chứng minh service recovery dưới 10 phút.

Mỗi action item cần owner, hạn hoàn thành và bằng chứng kiểm chứng.

## 17. Những lỗi thường gặp khi diễn tập rollback

**Chỉ chạy lệnh undo.** Điều này chứng minh thao tác Kubernetes, không chứng minh người dùng đã phục hồi. Bổ sung synthetic journey, routing và business checks.

**Không ghi baseline.** Không thể biết hệ thống đã trở lại bình thường hay chưa. Lưu baseline và SLO trước khi inject lỗi.

**Không đo từ T0.** Chỉ đo execution time làm RTO có vẻ ngắn hơn thực tế. Ghi cả detect, decision, execution, data và stable time.

**Rollback ứng dụng cùng lúc xóa schema mới.** Có thể làm mất dữ liệu hoặc gây lock. Giữ schema mở rộng trong rollback window và dùng Expand-Migrate-Contract.

**Bỏ qua queue và side effect.** API có thể xanh trong khi message bị mất hoặc payment bị trùng. Đối chiếu broker, worker và external provider.

**Dùng dữ liệu thật trong game day không kiểm soát.** Có thể tạo giao dịch hoặc tác động ngoài phạm vi. Dùng tenant/test data, sandbox và điều kiện dừng.

**Không kiểm tra capacity của phiên bản cũ.** v1 có thể không đủ tải khi nhận lại 100% traffic. Kiểm tra autoscaling, connection pool và dependency trước khi rollback.

**Đóng diễn tập ngay khi alert xanh.** Lỗi trễ hoặc backlog có thể xuất hiện sau đó. Duy trì cửa sổ ổn định và kiểm tra tác vụ nền.

**Không diễn tập đủ thường xuyên.** Runbook, quyền và môi trường thay đổi. Lập lịch theo mức độ critical và sau các thay đổi lớn.

## 18. Bài thực hành: đo RTO/RPO của rollback checkout

Một dịch vụ checkout triển khai v42 bằng Canary 10%. Sau 3 phút, synthetic checkout phát hiện lỗi 5xx và duplicate order ở cohort thử nghiệm. Hệ thống có:
- Kubernetes Deployment với v41 và v42.
- Database dùng chung, schema đã được Expand.
- Queue order-events với consumer v41/v42.
- Payment provider sandbox có idempotency key.
- Gateway weighted routing.
- RTO mục tiêu 15 phút, RPO mục tiêu 1 phút.

Trong diễn tập, nhóm ghi nhận:

| Sự kiện | Thời điểm |
| --- | --- |
| Inject lỗi v42 | 09:00:00 |
| Alert phát | 09:01:10 |
| On-call xác nhận | 09:02:00 |
| Quyết định rollback | 09:03:30 |
| Pause Canary | 09:04:00 |
| Traffic chuyển về v41 | 09:06:00 |
| Synthetic checkout thành công | 09:07:30 |
| Đối chiếu order/payment hoàn tất | 09:11:00 |
| Queue catch up và ổn định | 09:17:00 |

Hãy trả lời:

1. MTTD, acknowledgement time, decision time và service recovery time là bao nhiêu?
2. Data recovery time và stable recovery time là bao nhiêu?
3. Nếu RTO được định nghĩa tới Service restored, diễn tập có đạt không?
4. Nếu RTO được định nghĩa tới Fully recovered, kết quả ra sao?
5. Cần xác minh gì trước khi đưa traffic 100% về v41?
6. Xử lý duplicate order/payment và message đã publish thế nào?
7. Vì sao không nên xóa schema mới ngay sau rollback?
8. Đề xuất ba action items giúp giảm thời gian phục hồi lần sau.

### Hướng giải quyết tham khảo

- MTTD = 1 phút 10 giây.
- Acknowledgement time = 50 giây.
- Decision time = 1 phút 30 giây.
- Service recovery time = 7 phút 30 giây.
- Data recovery time = 11 phút.
- Stable recovery time = 17 phút.

Nếu RTO 15 phút kết thúc ở Service restored, kết quả đạt. Nếu RTO kết thúc ở Fully recovered và cần queue catch up/ổn định, kết quả không đạt vì mất 17 phút. Cần ghi rõ định nghĩa RTO trong service agreement.

Trước khi đưa traffic 100% về v41, xác minh v41 đủ capacity, đọc được schema đã Expand, tương thích event còn trong queue, cache/session và feature flag ở trạng thái phù hợp. Đối chiếu order ID, payment provider reference, inbox/deduplication record và message đã ack/commit. Không tạo payment mới bằng idempotency key khác để “thử lại” giao dịch chưa rõ kết quả.

Giữ schema mở rộng sau rollback. Điều tra duplicate và dữ liệu do v42 ghi; chỉ contract khi hết rollback window và mọi reader/writer cũ đã được xử lý. Action items có thể gồm tự động hóa pause/traffic switch, thêm dashboard theo version và queue, và bổ sung reconciliation/idempotency test cho order/payment.

## 19. Checklist tổ chức rollback rehearsal

### Trước diễn tập

- [ ] Có giả thuyết, phạm vi, mục tiêu RTO/RPO và tiêu chí thành công.
- [ ] Đã định nghĩa T0, Service restored, Data safe và Stable.
- [ ] Có owner, exercise lead, operator và observer/timekeeper.
- [ ] Xác minh cluster/context, release ID, image digest và revision ổn định.
- [ ] Kiểm tra capacity phiên bản cũ và compatibility database/event/cache.
- [ ] Có dashboard, log, trace, synthetic monitor và deployment audit.
- [ ] Có điều kiện dừng, phạm vi dữ liệu và phương án khôi phục.
- [ ] Đã thông báo các nhóm liên quan và xác nhận quyền thao tác.

### Trong diễn tập

- [ ] Ghi timestamp từ nguồn có bằng chứng.
- [ ] Đo detect, acknowledgement, decision và execution riêng.
- [ ] Pause rollout và kiểm tra blast radius.
- [ ] Thực hiện rollback/traffic switch theo runbook.
- [ ] Xác minh Pod, routing, synthetic journey và SLO.
- [ ] Đối chiếu database, queue, payment và side effect.
- [ ] Theo dõi backlog và cửa sổ ổn định.
- [ ] Dừng diễn tập nếu vượt guardrail hoặc có nguy cơ dữ liệu thật.

### Sau diễn tập

- [ ] Tính service/data/stable recovery time.
- [ ] Đánh giá RTO/RPO theo định nghĩa đã thống nhất.
- [ ] Lưu evidence và ghi rõ ngoại lệ.
- [ ] Xác định bottleneck và nguyên nhân.
- [ ] Tạo action item có owner, hạn và cách xác minh.
- [ ] Cập nhật runbook/dashboard/test sau khi thay đổi.
- [ ] Lên lịch diễn tập lại cho các điểm chưa đạt.

## 20. Nguyên tắc vận hành cần nhớ

Diễn tập rollback phải kiểm tra toàn bộ hành trình từ lúc sự cố bắt đầu đến khi dịch vụ và dữ liệu thực sự an toàn. Hãy tách RTO khỏi RPO, định nghĩa rõ mốc Service restored, Data safe và Stable, rồi ghi timestamp có bằng chứng cho từng bước. Thời gian chạy lệnh rollback chỉ là một phần nhỏ của thời gian phục hồi.

Chọn kịch bản có phạm vi kiểm soát, xác minh capacity và compatibility trước khi thực hiện, giữ dữ liệu và message an toàn, rồi kiểm tra critical journey cùng business invariant. Nếu rollback ứng dụng không an toàn với schema hoặc dữ liệu mới, cân nhắc giữ schema mở rộng, roll-forward hoặc phục hồi dữ liệu theo kế hoạch. Sau mỗi lần diễn tập, chuyển các điểm nghẽn thành action item có owner và diễn tập lại để chứng minh thời gian phục hồi đã cải thiện.
