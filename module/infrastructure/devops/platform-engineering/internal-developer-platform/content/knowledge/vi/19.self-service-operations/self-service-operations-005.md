# Xác nhận phạm vi ảnh hưởng trước thao tác gây gián đoạn

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi dịch vụ đã đi vào vận hành, người dùng cũng cần thực hiện các thao tác thay đổi như restart workload, rollout phiên bản, thay cấu hình mạng, rotate credential, scale tài nguyên, thu hồi môi trường hoặc nâng cấp dịch vụ phụ trợ. Một số thao tác có thể làm gián đoạn request, mất kết nối, thay đổi dữ liệu hoặc ảnh hưởng tới nhiều dịch vụ dùng chung.

Trước khi cho phép thực hiện, IDP cần giúp người dùng xác nhận phạm vi ảnh hưởng (impact scope): tài nguyên nào sẽ thay đổi, dịch vụ và nhóm nào phụ thuộc, môi trường nào bị tác động, hành vi người dùng có thể bị ảnh hưởng ra sao và có điều kiện an toàn nào phải đáp ứng. Nếu chỉ dựa vào tên tài nguyên hoặc thông tin do người gửi nhập, hệ thống có thể bỏ sót consumer, đánh giá thấp blast radius hoặc thực hiện thay đổi trên một thành phần dùng chung.

Xác nhận phạm vi ảnh hưởng không phải là một hộp thoại “Bạn có chắc chắn không?”. Đó là một bước phân tích dựa trên inventory, dependency graph, owner, trạng thái thực tế, policy và kế hoạch thực thi. Kết quả cần đủ rõ để người gửi, người phê duyệt và đội vận hành hiểu điều gì sẽ xảy ra, ai cần được thông báo và khi nào phải dừng thao tác.

## 1. Vì sao cần xác nhận phạm vi trước thao tác gây gián đoạn?

Một thao tác kỹ thuật có thể có phạm vi rộng hơn đối tượng mà người dùng nhìn thấy. Ví dụ, restart một deployment có thể ảnh hưởng một service; nâng cấp database dùng chung có thể ảnh hưởng hàng chục service; thay đổi DNS hoặc certificate ở gateway có thể tác động nhiều hostname; thu hồi một namespace có thể xóa cả workload và dữ liệu được gắn trong đó.

Nếu không phân tích trước, các rủi ro thường gặp gồm:

- Dịch vụ phụ thuộc bị gián đoạn dù không nằm trong yêu cầu ban đầu.
- Consumer đang xử lý request hoặc message bị mất kết nối.
- Thao tác trên production được thực hiện nhầm vào thời điểm cao tải.
- Thay đổi schema hoặc protocol làm ứng dụng cũ không tương thích.
- Tài nguyên dùng chung bị restart, xóa hoặc cấu hình sai.
- Nhóm owner không được thông báo và không chuẩn bị phương án ứng phó.
- Rollback không khả thi vì dữ liệu hoặc trạng thái đã thay đổi.
- Một thao tác được retry tạo ra tác động lặp hoặc rộng hơn dự kiến.

IDP cần chuyển những rủi ro này thành thông tin có thể xem xét trước khi thực thi. Người dùng phải thấy đối tượng trực tiếp, các đối tượng phụ thuộc, mức độ ảnh hưởng, điều kiện chưa đạt và kế hoạch phục hồi.

## 2. Phân biệt đối tượng trực tiếp và phạm vi ảnh hưởng

Đối tượng trực tiếp là tài nguyên mà thao tác nhắm tới. Phạm vi ảnh hưởng bao gồm đối tượng đó và những thành phần có thể bị tác động thông qua quan hệ phụ thuộc, chia sẻ tài nguyên, định tuyến traffic hoặc quy trình vận hành.

Ví dụ, thao tác nâng cấp `payments-db` có đối tượng trực tiếp là database cluster. Phạm vi ảnh hưởng có thể bao gồm:

- Các database hoặc schema trên cluster.
- Các service đọc/ghi dữ liệu.
- Worker xử lý payment event.
- Dashboard và alert phụ thuộc vào metric của database.
- Pipeline migration và scheduled job.
- Nhóm owner, on-call và các bên nghiệp vụ liên quan.

Nên phân biệt ít nhất bốn lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Direct target | Tài nguyên nào sẽ bị thay đổi? | Database cluster `payments-db` |
| Dependent resources | Thành phần nào phụ thuộc trực tiếp hoặc gián tiếp? | API, worker, connection pool |
| Affected services/consumers | Dịch vụ hoặc nhóm nào có thể chịu tác động? | `checkout-api`, `billing-worker` |
| User/business impact | Hành trình hoặc chức năng nào có thể bị gián đoạn? | Thanh toán và đối soát |

Phạm vi không nên chỉ là danh sách tài nguyên. Nó cần diễn giải tác động có thể quan sát được, chẳng hạn kết nối bị reset, request có thể timeout, queue lag tăng hoặc thao tác ghi bị tạm dừng.

## 3. Xây dựng inventory đáng tin cậy

Phân tích ảnh hưởng chỉ tốt khi inventory phản ánh đủ tài nguyên và quan hệ. IDP nên kết hợp metadata từ service catalog với trạng thái thực tế của runtime platform và các hệ thống quản lý hạ tầng.

Inventory có thể gồm:

- Service, system, component và owner.
- Repository, pipeline, artifact và phiên bản đang chạy.
- Environment, cluster, namespace, region và account.
- Database, schema, queue, bucket, volume và secret reference.
- DNS record, ingress, gateway, load balancer và network policy.
- Scheduled job, consumer, subscription và webhook.
- Operation đang chạy, maintenance window và reservation.
- Quan hệ shared resource và các consumer đã đăng ký.

Mỗi đối tượng nên có định danh ổn định, loại, scope, owner, lifecycle, nguồn dữ liệu và thời điểm quan sát gần nhất. Tên hiển thị có thể thay đổi hoặc trùng nhau; việc xác định target cần dựa vào resource ID, UID, ARN hoặc định danh tương đương.

### Nguồn dữ liệu và độ tin cậy

Có thể thu thập inventory từ nhiều nguồn:

| Nguồn | Thông tin có thể cung cấp | Giới hạn cần lưu ý |
|---|---|---|
| Service catalog | Owner, service identity, dependency khai báo | Có thể thiếu hoặc chưa cập nhật |
| IaC/GitOps | Trạng thái mong muốn và quan hệ khai báo | Không luôn phản ánh trạng thái thực |
| Cloud/provider API | Resource ID, trạng thái và quan hệ provider | Có thể không biết consumer nghiệp vụ |
| Kubernetes API | Workload, service, endpoint và owner reference | Không bao quát dependency ngoài cluster |
| DNS/gateway/network | Route, hostname, kết nối và policy | Quan hệ có thể được cấu hình ngoài IDP |
| Observability | Traffic, trace, dependency thực tế và thời điểm sử dụng | Quan sát theo cửa sổ thời gian, có thể bị sampling |
| Team/identity directory | Owner và nhóm liên quan | Có thể thay đổi sau khi inventory đồng bộ |

Không có nguồn đơn lẻ bảo đảm đầy đủ. IDP nên thể hiện nguồn và thời điểm cập nhật, đồng thời đánh dấu dữ liệu stale hoặc mâu thuẫn. Nếu không xác định được owner hoặc consumer của tài nguyên quan trọng, kết quả phân tích phải nêu rõ khoảng trống đó.

## 4. Lập dependency graph và consumer graph

Dependency graph mô tả quan hệ giữa các thành phần. Khi phân tích tác động, cần xem cả chiều phụ thuộc và chiều tiêu thụ.

Ví dụ, `orders-api` phụ thuộc database và cache; nhiều ứng dụng có thể cùng phụ thuộc database cluster. Nếu thao tác nhắm vào database, phải đi theo chiều từ resource tới tất cả consumer. Nếu thao tác nhắm vào service, cần biết các dependency mà service đó sử dụng và các consumer gọi tới nó.

Có thể mô hình hóa quan hệ như:

- `depends_on`: service hoặc resource phụ thuộc vào đối tượng khác.
- `consumes`: workload sử dụng API, queue hoặc datastore.
- `provides`: thành phần cung cấp endpoint hoặc capability.
- `hosted_on`: workload chạy trên cluster, node pool hoặc runtime.
- `routes_to`: hostname hoặc gateway định tuyến tới backend.
- `owned_by`: tài nguyên thuộc service hoặc team.
- `shared_with`: resource được nhiều consumer sử dụng.

~~~mermaid
flowchart TD
    DB[Shared database] --> ORD[orders-api]
    DB --> PAY[payment-worker]
    DB --> BILL[billing-api]
    ORD --> WEB[web-storefront]
    PAY --> QUEUE[Payment queue]
    GATEWAY[API Gateway] --> ORD
    GATEWAY --> BILL
    DNS[orders.example.internal] --> GATEWAY
~~~

Khi database được nâng cấp, impact graph cần chỉ ra các consumer và đường đi từ client qua gateway tới service. Khi gateway thay đổi route, cần xác định hostname, backend và client sử dụng endpoint đó.

### Phân biệt dependency khai báo và dependency quan sát được

Dependency khai báo trong catalog hoặc IaC cho biết quan hệ dự kiến. Dependency quan sát được từ trace, network flow hoặc service mesh cho biết thành phần nào thực sự giao tiếp trong một khoảng thời gian.

Hai loại dữ liệu bổ sung cho nhau. Dependency quan sát có thể bỏ sót traffic ít xảy ra hoặc bị sampling; dependency khai báo có thể chứa quan hệ cũ không còn sử dụng. IDP nên kết hợp cả hai và thể hiện độ tin cậy thay vì coi một danh sách là hoàn chỉnh tuyệt đối.

## 5. Xác định blast radius

Blast radius là phạm vi tối đa có thể bị ảnh hưởng nếu thao tác gây ra lỗi hoặc gián đoạn. Cần đánh giá cả số lượng tài nguyên, mức độ quan trọng và mối quan hệ nghiệp vụ.

Một số chiều đánh giá:

- **Breadth:** số service, environment, team và consumer bị ảnh hưởng.
- **Criticality:** mức độ quan trọng của các service liên quan.
- **Data impact:** khả năng mất, hỏng hoặc không truy cập được dữ liệu.
- **Availability impact:** thời gian gián đoạn dự kiến và mức suy giảm.
- **Security impact:** quyền, trust boundary hoặc bề mặt truy cập thay đổi.
- **Geographic scope:** region, zone, cluster hoặc account liên quan.
- **Propagation:** khả năng sự cố lan qua dependency hoặc retry cascade.
- **Recoverability:** khả năng rollback, failover hoặc restore.

Có thể phân loại phạm vi theo mức:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Local | Một workload hoặc môi trường thử nghiệm riêng | Restart một deployment development |
| Service | Một service và các instance của nó | Rollout `orders-api` ở staging |
| Shared | Nhiều service dùng chung tài nguyên | Nâng cấp database cluster dùng chung |
| Critical | Nhiều dịch vụ production hoặc hành trình nghiệp vụ trọng yếu | Thay đổi gateway hoặc identity platform |
| Unknown | Không đủ dữ liệu để xác định phạm vi | Resource thiếu owner hoặc dependency graph stale |

Mức `Unknown` không nên tự động được xem là thấp. Khi không đủ dữ liệu, hệ thống cần yêu cầu điều tra hoặc review bổ sung trước thao tác có tác động lớn.

## 6. Phân tích theo loại thao tác

Mỗi loại thao tác có cơ chế tác động khác nhau. IDP nên có impact analyzer hoặc policy profile phù hợp với operation type.

| Thao tác | Phạm vi cần xem xét | Rủi ro điển hình |
|---|---|---|
| Restart workload | Replica, traffic, readiness, PDB, dependency | Giảm capacity hoặc mất kết nối |
| Rolling deployment | Version cũ/mới, schema, traffic, rollback | Regression hoặc không tương thích |
| Scale down | Capacity, queue, autoscaler, consumer | Không xử lý kịp tải |
| Database maintenance | Tất cả consumer, connection pool, transaction | Timeout, lock hoặc downtime |
| Rotate secret/certificate | Tất cả workload dùng credential | Authentication failure |
| DNS/gateway change | Hostname, route, backend và client | Định tuyến sai hoặc gián đoạn |
| Network policy change | Source/destination và dependency | Chặn traffic hợp lệ |
| Delete environment | Resource, data, shared dependency | Xóa nhầm hoặc mất dữ liệu |
| Upgrade cluster/runtime | Workload, node pool, API compatibility | Nhiều service bị ảnh hưởng |
| Revoke access | User, workload identity và automation | Job hoặc tích hợp không còn quyền |

Không nên áp dụng cùng một checklist cho mọi thao tác. Một lần restart deployment có thể cần kiểm tra replica và PDB; một lần rotate key cần xác minh consumer, overlap period và cách cập nhật credential; một lần xóa database cần kiểm tra backup, retention và legal hold.

## 7. Đánh giá mức độ rủi ro và điều kiện bắt buộc

Impact scope cho biết ai và cái gì có thể bị ảnh hưởng; risk assessment đánh giá khả năng và mức độ hậu quả. Có thể dùng ma trận đơn giản kết hợp likelihood và impact, nhưng phải bổ sung điều kiện bắt buộc theo policy.

Các yếu tố đánh giá:

- Môi trường production hay non-production.
- Mức criticality của service.
- Số lượng consumer và dependency.
- Tác động tới dữ liệu hoặc tính toàn vẹn.
- Khả năng phục hồi và thời gian phục hồi.
- Thời điểm thực hiện và lưu lượng hiện tại.
- Thay đổi có tương thích ngược không.
- Trạng thái backup, replication và failover.
- Mức độ chắc chắn của inventory.
- Có sự cố hoặc thay đổi khác đang diễn ra không.

Có thể định nghĩa các mức:

- **Low:** tác động nhỏ, phạm vi cô lập, rollback đơn giản.
- **Medium:** ảnh hưởng một service hoặc môi trường quan trọng, cần owner review.
- **High:** ảnh hưởng shared resource hoặc production, cần change approval và kế hoạch phục hồi.
- **Critical:** có khả năng ảnh hưởng nhiều hệ thống trọng yếu hoặc dữ liệu; yêu cầu quy trình đặc biệt.
- **Unassessed:** thiếu dữ liệu hoặc điều kiện đánh giá chưa đạt.

Điểm số không được thay thế policy. Ví dụ, thao tác xóa dữ liệu có legal hold phải bị chặn dù ma trận rủi ro cho điểm thấp. Tương tự, production access hoặc thay đổi trust boundary có thể luôn yêu cầu phê duyệt theo quy định.

## 8. Xác minh owner và người chịu trách nhiệm

Impact report cần nêu owner của target và các thành phần bị ảnh hưởng. Khi có nhiều team, phải phân biệt:

- Owner của tài nguyên trực tiếp.
- Owner của service phụ thuộc.
- Owner của nền tảng hoặc shared service.
- On-call team chịu trách nhiệm ứng phó.
- Business owner của hành trình bị ảnh hưởng.
- Người có thẩm quyền phê duyệt thay đổi.

Thông tin owner nên lấy từ service catalog hoặc directory có thẩm quyền. Không nên chỉ gửi thông báo tới người tạo request, vì họ có thể không sở hữu mọi service bị tác động.

Nếu owner thiếu hoặc nhóm đã ngừng hoạt động, workflow nên chuyển sang hàng đợi quản trị hoặc platform operations để xác định trách nhiệm. Không nên tự động chọn nhóm gần giống theo tên.

## 9. Xây dựng preflight checklist trước khi thực thi

Preflight là bước kiểm tra các điều kiện trước thao tác. Một checklist chung có thể gồm:

1. Xác định chính xác resource ID, scope và environment.
2. Xác minh requester có quyền yêu cầu thao tác.
3. Lấy inventory và dependency graph mới nhất.
4. Xác định consumer, owner và criticality bị ảnh hưởng.
5. Kiểm tra operation khác đang chạy trên cùng resource.
6. Kiểm tra traffic, workload health và capacity hiện tại.
7. Xác định data impact, backup, retention và khả năng restore.
8. Đánh giá tương thích version, schema, API và protocol.
9. Kiểm tra maintenance window và change freeze.
10. Tạo plan, thứ tự thao tác và điều kiện dừng.
11. Xác định rollback hoặc compensation có thể thực hiện.
12. Xác định người phê duyệt và nhóm cần thông báo.
13. Đặt timeout, success criteria và postcondition.
14. Lưu snapshot của trạng thái và policy dùng để đánh giá.

Preflight phải trả về kết quả có thể giải thích. Nếu một điều kiện không đạt, hệ thống nêu rõ điều gì thiếu và ai cần xử lý. Không nên dùng một thông báo chung như “preflight failed”.

## 10. Dry-run và impact report

Trước khi thực hiện thao tác có tác động, IDP nên cung cấp chế độ dry-run hoặc plan preview. Dry-run mô phỏng hoặc tính toán thay đổi dự kiến mà chưa áp dụng hành động phá hủy.

Một impact report nên có:

- Operation type và target.
- Resource trực tiếp sẽ thay đổi.
- Danh sách dependency và consumer bị ảnh hưởng.
- Team/service owner liên quan.
- Môi trường, region và cluster.
- Tác động dự kiến tới traffic, availability và dữ liệu.
- Mức rủi ro và lý do phân loại.
- Điều kiện đã đạt và điều kiện chưa đạt.
- Thời gian dự kiến, maintenance window.
- Các bước thực hiện và thứ tự.
- Rollback/compensation plan.
- Thông báo cần gửi và người nhận.
- Nguồn dữ liệu và thời điểm inventory được thu thập.

Ví dụ một request API có thể cung cấp preview:

~~~http
POST /platform/v1/operations/impact-analysis
Content-Type: application/json

{
  "operation": "database-maintenance",
  "targetResourceId": "db-prod-a/payments",
  "requestedWindow": {
    "start": "2026-12-05T20:00:00Z",
    "end": "2026-12-05T21:00:00Z"
  }
}
~~~

Phản hồi có thể trả về impact report ID, risk level, affected services, blockers và plan revision. Đây là API minh họa; contract thực tế cần quy định quyền, schema và cách dữ liệu được cập nhật.

### Dry-run không phải bảo đảm tuyệt đối

Trạng thái hệ thống có thể thay đổi giữa lúc tạo report và lúc thực thi. Consumer mới có thể xuất hiện, traffic tăng hoặc một resource được thay thế. Vì vậy, impact report cần có thời điểm tạo và thời hạn hiệu lực. Trước execute, workflow phải revalidate những điều kiện quan trọng và tạo report revision mới nếu phạm vi đã thay đổi.

## 11. Đánh giá thời điểm và maintenance window

Cùng một thao tác có thể có tác động khác nhau tùy thời điểm. Restart một service vào giờ thấp điểm có thể chấp nhận được; thao tác tương tự trong giờ cao điểm hoặc khi đang có incident có thể làm gián đoạn nghiêm trọng.

Cần xem xét:

- Lưu lượng và pattern sử dụng theo thời gian.
- Batch job, settlement, backup hoặc lịch xử lý định kỳ.
- Release window và change freeze.
- Sự cố đang mở hoặc error budget đã cạn.
- Trạng thái capacity và redundancy.
- Region/zone đang bảo trì.
- Các thay đổi khác được lên lịch trên cùng dependency.

Maintenance window cần có timezone rõ ràng, owner, phạm vi và thời gian dự kiến. Nếu thao tác vượt quá window, workflow cần dừng an toàn hoặc xin gia hạn theo policy. Không nên tự động tiếp tục thay đổi ngoài thời gian được phê duyệt.

Với thao tác khẩn cấp để giảm rủi ro bảo mật hoặc khôi phục dịch vụ, quy trình emergency change có thể khác quy trình thông thường. Tuy nhiên, vẫn cần ghi lý do, người quyết định, phạm vi, bước kiểm tra và audit sau thực hiện.

## 12. Approval theo mức ảnh hưởng

Không phải thao tác nào cũng cần cùng số lượng người phê duyệt. Approval nên dựa trên policy, criticality và phạm vi ảnh hưởng.

Ví dụ:

- Restart workload development riêng có thể chỉ cần quyền của service owner.
- Thay đổi staging dùng chung có thể cần owner của service và platform team.
- Database maintenance production có thể cần data owner, DBA/platform owner và change approver.
- Thay đổi gateway ảnh hưởng nhiều service có thể cần owner của gateway cùng đại diện các service quan trọng.
- Xóa dữ liệu hoặc thay đổi retention có thể cần phê duyệt theo data governance.

Approval cần gắn với target, operation, plan revision và maintenance window cụ thể. Nếu target hoặc phạm vi ảnh hưởng thay đổi sau phê duyệt, hệ thống cần đánh giá lại và có thể yêu cầu approval mới.

Không nên xem approval là hành động xác nhận chung chung. Người phê duyệt cần thấy impact report, rủi ro, điều kiện chưa đạt và phương án phục hồi trước khi quyết định.

## 13. Thông báo tới các nhóm bị ảnh hưởng

Thông báo cần được gửi trước thao tác đủ sớm để owner chuẩn bị. Nội dung nên nêu:

- Dịch vụ hoặc resource sẽ thay đổi.
- Lý do và mục tiêu thay đổi.
- Nhóm, môi trường và consumer có thể bị ảnh hưởng.
- Tác động dự kiến và thời gian gián đoạn.
- Maintenance window và thời gian dự phòng.
- Hành động mà owner cần thực hiện.
- Kênh liên hệ và incident bridge nếu có.
- Điều kiện hoãn hoặc hủy.
- Kết quả và trạng thái sau khi hoàn tất.

Thông báo cần được định tuyến theo owner hiện tại và kênh hỗ trợ đã đăng ký. Với thay đổi lớn, có thể cần thông báo tới business owner hoặc người phụ trách hành trình người dùng.

Không nên gửi toàn bộ chi tiết hạ tầng nhạy cảm cho danh sách người nhận rộng. Cần cung cấp đúng mức thông tin theo quyền. Đồng thời, phải ghi nhận thông báo đã gửi và những nhóm chưa xác nhận khi quy trình yêu cầu acknowledgement.

## 14. Thực hiện theo từng giai đoạn và giới hạn blast radius

Nếu thao tác có thể chia nhỏ, nên triển khai theo từng giai đoạn để quan sát tác động trước khi mở rộng.

Một số chiến lược:

- **Canary:** thay đổi một phần nhỏ instance hoặc traffic trước.
- **Rolling update:** thay từng nhóm instance, giữ đủ capacity.
- **Blue/green:** chuẩn bị môi trường mới, kiểm tra rồi chuyển traffic.
- **Zone-by-zone:** thay đổi từng zone để giữ redundancy.
- **Tenant-by-tenant:** thực hiện từng tenant hoặc nhóm consumer.
- **Read-only/maintenance mode:** giới hạn thao tác ghi trong thời gian bảo trì.
- **Feature flag:** bật hành vi mới cho một nhóm nhỏ trước khi mở rộng.

Mỗi giai đoạn cần có điều kiện tiếp tục và điều kiện dừng. Ví dụ, nếu error rate tăng vượt ngưỡng, readiness giảm hoặc latency tăng kéo dài, workflow không tiếp tục sang nhóm tiếp theo.

Không phải mọi thay đổi đều có thể canary. Database schema hoặc thay đổi mạng có thể có phạm vi toàn cục. Trong trường hợp đó, cần dùng compatibility strategy, backup, failover hoặc maintenance window để giảm rủi ro.

## 15. Định nghĩa guardrail và stop condition

Guardrail là giới hạn bảo vệ trong lúc thực hiện. Stop condition xác định khi nào workflow phải dừng hoặc chuyển sang xử lý sự cố.

Ví dụ guardrail:

- Không để số replica ready thấp hơn ngưỡng tối thiểu.
- Không thực hiện nếu có incident severity cao đang mở.
- Không thay đổi nhiều zone cùng lúc.
- Không xóa resource có consumer chưa xác minh.
- Không tiếp tục nếu backup hoặc snapshot chưa hoàn tất.
- Không vượt maintenance window đã phê duyệt.
- Không thực hiện khi impact inventory quá cũ.
- Không retry thao tác phá hủy nếu chưa xác minh trạng thái thực tế.

Stop condition có thể dựa trên:

- Error rate hoặc latency vượt ngưỡng.
- Health check hoặc readiness thất bại.
- Số consumer mất kết nối tăng bất thường.
- Data integrity check thất bại.
- Provider API trả lỗi không phục hồi.
- Phạm vi ảnh hưởng thực tế vượt plan.
- Có thay đổi owner, policy hoặc dependency trong lúc chờ.

Guardrail cần được thực thi bằng máy ở nơi có thể, không chỉ viết trong tài liệu. Người vận hành vẫn cần quyền dừng khẩn cấp và quy trình xử lý khi guardrail không thể đánh giá.

## 16. Thiết kế rollback và compensation trước khi thay đổi

Rollback là đưa hệ thống về phiên bản hoặc trạng thái trước đó. Compensation là hành động bù để xử lý tác động của một bước đã thực hiện khi không thể đảo ngược trực tiếp.

Không phải thao tác nào cũng rollback được. Ví dụ, thay đổi cấu hình có thể hoàn nguyên; xóa dữ liệu đã ghi hoặc gửi message ra bên ngoài có thể không thể đảo ngược hoàn toàn. Trước khi thực hiện cần xác định:

- Có thể rollback hay chỉ có compensation?
- Cần backup, snapshot hoặc bản cấu hình cũ nào?
- Ai có quyền kích hoạt rollback?
- Thời gian rollback dự kiến là bao lâu?
- Điều kiện nào khiến rollback an toàn?
- Dữ liệu phát sinh sau thay đổi được xử lý thế nào?
- Có thể tiếp tục phục vụ trong trạng thái degraded không?

Với database schema, có thể dùng expand-and-contract: bổ sung schema tương thích trước, triển khai ứng dụng mới, chuyển traffic, rồi mới loại bỏ schema cũ sau thời gian chuyển tiếp. Cách này giảm phụ thuộc vào rollback tức thời.

Rollback plan cần được review cùng impact plan. Nếu không có cách phục hồi an toàn, cần nêu rõ và yêu cầu mức phê duyệt phù hợp.

## 17. Revalidate phạm vi ngay trước khi execute

Impact report được tạo tại một thời điểm. Trước khi thực thi, workflow cần kiểm tra lại những điều kiện có thể thay đổi:

- Resource ID và target còn đúng không?
- Owner và consumer graph có thay đổi không?
- Có service mới đăng ký dependency không?
- Có operation khác đang thay đổi cùng resource không?
- Inventory và telemetry còn đủ mới không?
- Maintenance window và incident status có còn hợp lệ không?
- Policy, approval và quyền requester còn hiệu lực không?
- Backup, capacity và rollback prerequisites còn đạt không?

Nếu phạm vi ảnh hưởng tăng hoặc một điều kiện bắt buộc không còn đạt, workflow cần dừng để tạo plan revision hoặc yêu cầu phê duyệt lại. Không nên tiếp tục chỉ vì một approval đã được cấp trước đó.

Có thể dùng version hoặc hash cho plan. Mỗi bước quan trọng xác minh plan revision hiện hành; thay đổi target, resource set, thời gian hoặc hành động sẽ làm revision thay đổi. Điều này giúp bảo đảm thao tác thực tế khớp với kế hoạch đã được xem xét.

## 18. Theo dõi trong khi thực hiện và xác minh sau thao tác

Impact analysis không kết thúc khi người dùng bấm Execute. Trong quá trình thực hiện, IDP cần theo dõi trạng thái operation và tín hiệu thực tế:

- Bước hiện tại và resource đang được thay đổi.
- Số instance đã hoàn tất và còn lại.
- Health, readiness, latency và error rate.
- Consumer connection, queue lag và retry.
- Các cảnh báo hoặc incident mới.
- Thời gian còn lại trong maintenance window.

Sau khi thao tác hoàn tất, cần xác minh postcondition:

- Target đạt phiên bản hoặc cấu hình mong muốn.
- Resource và endpoint ở trạng thái sẵn sàng.
- Các consumer quan trọng kết nối lại thành công.
- Traffic và error rate trở về mức chấp nhận được.
- Dữ liệu và integrity check đạt nếu có tác động dữ liệu.
- Catalog, inventory và audit được cập nhật.
- Owner liên quan nhận thông báo kết quả.

Nếu operation báo thành công nhưng trạng thái thực chưa đạt, không nên đóng change như hoàn tất. Cần giữ trạng thái verifying/degraded hoặc chuyển sang incident theo mức độ.

## 19. Xử lý khi phạm vi thực tế vượt dự kiến

Có thể phát hiện trong lúc thực hiện rằng một dependency không được ghi nhận hoặc một nhóm khác đang dùng resource. Khi đó, phải dừng phần thao tác có thể gây tác động ngoài plan.

Quy trình xử lý:

1. Dừng hoặc pause các bước tiếp theo.
2. Giữ trạng thái và log để không mất bằng chứng.
3. Xác định resource/consumer mới được phát hiện.
4. Đánh giá lại blast radius và rủi ro.
5. Thông báo owner mới bị ảnh hưởng.
6. Cập nhật plan và approval nếu cần.
7. Quyết định tiếp tục, hoãn, rollback hoặc chuyển incident.
8. Ghi audit lý do phạm vi thay đổi.

Không nên tiếp tục chỉ vì phần lớn thao tác đã hoàn tất. Nếu dừng có thể gây trạng thái không ổn định, workflow cần chọn điểm dừng an toàn và thực hiện compensation phù hợp.

## 20. Kiến trúc impact analysis trong IDP

Một quy trình có thể được triển khai bằng các thành phần:

- **Operation API:** tiếp nhận yêu cầu và xác định target.
- **Inventory service:** truy vấn catalog và provider để lấy tài nguyên.
- **Dependency analyzer:** xây dựng graph và consumer list.
- **Risk/policy engine:** phân loại rủi ro, điều kiện và approval.
- **Impact planner:** tạo report, action plan và revision.
- **Approval service:** lưu quyết định theo plan revision.
- **Workflow engine:** điều phối preflight, execute, pause, retry và rollback.
- **Notification service:** thông báo owner và consumer.
- **Observability integration:** theo dõi health, traffic và tác động.
- **Audit store:** lưu snapshot, quyết định và kết quả.

~~~mermaid
flowchart TD
    A[Disruptive operation request] --> B[Resolve target and requester]
    B --> C[Collect inventory and dependencies]
    C --> D[Analyze consumers and blast radius]
    D --> E[Evaluate risk and policy]
    E --> F[Generate impact report and plan]
    F --> G{Approval required?}
    G -->|Yes| H[Owner and change approval]
    G -->|No| I[Pre-execution revalidation]
    H --> I
    I --> J{Plan still valid?}
    J -->|No| F
    J -->|Yes| K[Execute with guardrails]
    K --> L[Observe impact and postconditions]
    L --> M{Healthy and verified?}
    M -->|No| N[Stop, rollback or incident]
    M -->|Yes| O[Update catalog and close]
~~~

Các thành phần cần dùng cùng một operation ID và plan revision để liên kết dữ liệu. Inventory snapshot, impact report và approval phải được lưu bền vững để có thể truy vết sau sự cố.

## 21. Ví dụ: nâng cấp database dùng chung

Giả sử đội data platform muốn nâng cấp database `payments-db` lên phiên bản mới. Database phục vụ `checkout-api`, `billing-worker` và `reconciliation-job` ở production.

IDP phân tích:

1. **Target:** database cluster, region, phiên bản hiện tại và phiên bản đích.
2. **Consumers:** ba service, các connection pool và scheduled job.
3. **Business impact:** thanh toán, ghi nhận giao dịch và đối soát có thể bị chậm hoặc tạm ngừng.
4. **Compatibility:** driver, SQL behavior, schema và extension được kiểm tra với phiên bản mới.
5. **Timing:** maintenance window được chọn ngoài thời điểm settlement.
6. **Data protection:** backup, PITR và restore test được xác nhận.
7. **Plan:** chuẩn bị replica, chuyển đổi theo chiến lược được hỗ trợ, kiểm tra kết nối và theo dõi.
8. **Approval:** database owner, service owners và change approver xem impact report.
9. **Execution:** workflow kiểm tra lại consumer và incident status, sau đó thực hiện theo từng bước.
10. **Verification:** kiểm tra connection, query, latency, error rate và nghiệp vụ mẫu.
11. **Close:** cập nhật catalog, phiên bản database, kết quả và audit.

Nếu `reconciliation-job` có lịch chạy trùng maintenance window, impact analyzer phát hiện xung đột và yêu cầu đổi thời gian. Nếu một service mới được phát hiện đang kết nối tới database sau khi plan được duyệt, workflow tạo revision và yêu cầu đánh giá lại trước execute.

## 22. Quản lý emergency change

Có trường hợp thao tác gây gián đoạn cần thực hiện khẩn cấp để xử lý sự cố hoặc lỗ hổng bảo mật. Quy trình emergency change có thể rút gọn một số bước, nhưng không được bỏ qua việc xác định target và phạm vi ở mức cần thiết.

Cần ghi nhận:

- Lý do khẩn cấp và rủi ro nếu trì hoãn.
- Target và phạm vi ảnh hưởng đã biết.
- Người ra quyết định và người thực hiện.
- Những kiểm tra bắt buộc đã làm hoặc chưa thể làm.
- Guardrail và stop condition.
- Phương án phục hồi hoặc giảm thiểu.
- Các nhóm được thông báo.
- Đánh giá sau thay đổi và audit bổ sung.

Nếu không đủ thời gian để có dependency graph đầy đủ, cần công bố rõ phần chưa biết và chọn biện pháp giới hạn blast radius. Sau khi ổn định, thực hiện post-change review để bổ sung inventory, kiểm tra tác động thực tế và cập nhật quy trình.

## 23. Audit và khả năng giải thích quyết định

Một impact analysis cần để lại bằng chứng cho biết vì sao hệ thống cho phép hoặc chặn thao tác. Audit record nên gồm:

- Request ID, operation ID và plan revision.
- Người yêu cầu, người phê duyệt và người thực hiện.
- Target resource ID và scope.
- Inventory snapshot, nguồn dữ liệu và thời điểm.
- Dependency/consumer graph và mức độ tin cậy.
- Risk level, policy version và lý do phân loại.
- Điều kiện preflight, blockers và exception.
- Maintenance window và thông báo đã gửi.
- Các bước thực hiện, kết quả và thời gian.
- Guardrail trigger, stop, retry hoặc rollback.
- Postcondition và trạng thái xác minh cuối.

Audit cần bảo vệ khỏi sửa đổi trái phép, giới hạn quyền truy cập và không chứa secret hoặc payload nhạy cảm. Nếu dữ liệu chi tiết được lưu ở hệ thống khác, audit có thể lưu tham chiếu cùng định danh và checksum phù hợp.

Khi chặn thao tác, thông báo cần giải thích điều kiện nào chưa đạt và cách xử lý. Ví dụ: “Không thể restart database vì còn một migration đang chạy” hữu ích hơn “Operation denied”. Với lý do nhạy cảm, có thể hiển thị mã policy và hướng dẫn liên hệ owner được phân quyền.

## 24. Đo lường chất lượng xác nhận phạm vi ảnh hưởng

Đội nền tảng cần đo độ chính xác của impact analysis và tác động của nó tới độ an toàn vận hành.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Inventory coverage | Tỷ lệ target có owner, scope và metadata hợp lệ | Phân tích có đủ dữ liệu không? |
| Dependency coverage | Tỷ lệ dependency quan trọng được khai báo hoặc phát hiện | Có bỏ sót consumer không? |
| Freshness | Tuổi của inventory và telemetry tại thời điểm plan | Dữ liệu có đủ mới không? |
| Prediction accuracy | Tỷ lệ consumer thực tế nằm trong impact report | Phạm vi dự đoán có chính xác không? |
| Change safety | Số incident hoặc outage do thao tác ngoài dự kiến | Quy trình có giảm sự cố không? |
| Approval quality | Tỷ lệ approval gắn đúng plan revision | Quyết định có áp dụng cho hành động thực tế không? |
| Execution health | Tỷ lệ thao tác đạt postcondition và không trigger stop | Thay đổi có hoàn tất an toàn không? |
| Rollback readiness | Tỷ lệ operation có phương án phục hồi đã kiểm chứng | Có thể xử lý khi thay đổi thất bại không? |
| Lead time | Thời gian từ request tới approval và execute | Kiểm soát có tạo độ trễ không cần thiết không? |
| Experience | Số lần yêu cầu hỗ trợ để hiểu impact; phản hồi owner | Báo cáo có dễ hiểu và hành động được không? |

Cần đo theo loại operation, môi trường, criticality và provider. Tỷ lệ prediction accuracy không nên chỉ đếm số consumer; cần định nghĩa thế nào là consumer thực sự bị ảnh hưởng trong một cửa sổ thời gian. Có thể so sánh impact report với trace, traffic và incident sau thay đổi để cải thiện thuật toán.

Mục tiêu không phải làm mọi thao tác cần nhiều phê duyệt hơn. Mục tiêu là áp dụng đúng mức kiểm soát theo rủi ro, đồng thời giảm thời gian tìm kiếm và trao đổi thủ công.

## 25. Những sai lầm cần tránh

- **Chỉ xác nhận tên target:** không biết resource thực tế, scope và consumer.
- **Dựa hoàn toàn vào service catalog:** metadata có thể stale hoặc thiếu dependency runtime.
- **Chỉ dựa vào telemetry:** sampling và cửa sổ quan sát có thể bỏ sót consumer ít hoạt động.
- **Coi phạm vi không xác định là rủi ro thấp:** thiếu dữ liệu cần dẫn tới review hoặc giới hạn thao tác.
- **Dùng một checklist cho mọi operation:** bỏ qua đặc thù của database, DNS, secret hoặc workload.
- **Approval không gắn với plan revision:** hành động có thể thay đổi sau khi được duyệt.
- **Không revalidate trước execute:** inventory, policy hoặc consumer có thể thay đổi.
- **Không có stop condition:** workflow tiếp tục dù health hoặc phạm vi đã vượt ngưỡng.
- **Không chuẩn bị rollback/compensation:** không biết cách xử lý khi thay đổi chỉ hoàn tất một phần.
- **Thông báo chỉ cho người gửi:** owner và consumer bị ảnh hưởng không được chuẩn bị.
- **Đóng change khi operation báo thành công:** chưa xác minh postcondition và tác động thực tế.
- **Chỉ đo thời gian thực hiện:** bỏ qua chất lượng dự đoán và sự cố phát sinh.

## 26. Tiêu chí của một quy trình xác nhận phạm vi ảnh hưởng đáng tin cậy

Một IDP hỗ trợ tốt cho thao tác gây gián đoạn thường đáp ứng các tiêu chí sau:

- Target được xác định bằng resource ID và scope ổn định.
- Inventory có owner, lifecycle, nguồn dữ liệu và thời điểm cập nhật.
- Dependency graph kết hợp quan hệ khai báo và consumer quan sát được.
- Impact report phân biệt target, dependent resource, service và business impact.
- Blast radius và risk level có lý do giải thích.
- Preflight kiểm tra quyền, operation đang chạy, data, capacity và maintenance window.
- Dry-run tạo plan có thể review, có revision và thời hạn hiệu lực.
- Approval gắn với target, plan revision và thời gian thực hiện.
- Owner và consumer được thông báo theo phạm vi.
- Thao tác được chia giai đoạn với guardrail và stop condition.
- Rollback hoặc compensation được xác định trước.
- Phạm vi được revalidate ngay trước execute.
- Postcondition và tác động thực tế được xác minh sau thao tác.
- Audit lưu quyết định, thay đổi và kết quả.
- Metrics đo coverage, prediction accuracy, safety và trải nghiệm.

Khi IDP xác nhận phạm vi ảnh hưởng trước thao tác gây gián đoạn, người dùng có thể hiểu chính xác tài nguyên nào sẽ thay đổi và dịch vụ nào có thể chịu tác động. Owner và người phê duyệt có đủ thông tin để quyết định; workflow thực hiện theo plan có guardrail, có thể dừng và có phương án phục hồi; đội nền tảng có bằng chứng để cải thiện độ chính xác. Nhờ đó, self-service operations vẫn nhanh và thuận tiện trong khi giữ được khả năng kiểm soát rủi ro trên toàn hệ sinh thái dịch vụ.

