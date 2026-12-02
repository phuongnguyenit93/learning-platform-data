# Khóa hoặc tuần tự hóa các thay đổi trên cùng đơn vị triển khai

## 1. Vì sao cần điều phối các thay đổi cùng mục tiêu?

Một đơn vị triển khai có thể được thay đổi bởi nhiều pipeline, người vận hành hoặc controller. Ví dụ, pipeline A cập nhật image của orders-api, pipeline B thay cấu hình cùng deployment, còn một thao tác thủ công đang drain node chứa các replica của dịch vụ. Nếu các thay đổi chạy đồng thời mà không phối hợp, chúng có thể ghi đè trạng thái của nhau, làm sai thứ tự phụ thuộc hoặc khiến dịch vụ mất nhiều replica hơn dự kiến.

Khóa triển khai (deployment lock) hoặc tuần tự hóa (serialization) là cơ chế bảo đảm những thay đổi xung đột trên cùng một phạm vi mục tiêu không thực hiện đồng thời. Một thay đổi phải giành được quyền thực thi trước khi sửa tài nguyên; các thay đổi khác sẽ chờ trong hàng đợi, bị từ chối hoặc được yêu cầu thử lại sau.

Ví dụ, hai pipeline cùng triển khai production của payments-api. Pipeline A muốn đưa image 6.2.0 lên 50% replica; pipeline B muốn đưa image 6.3.0 lên toàn bộ replica. Nếu B bắt đầu khi A chưa kết thúc, các controller có thể liên tục ghi đè desired state. Một pipeline có thể đánh dấu thành công dựa trên trạng thái mà pipeline kia vừa thay đổi, hoặc bản phát hành cuối cùng không phải bản đã được phê duyệt. Khóa theo service và environment giúp chỉ một workflow thay đổi payments-api production tại một thời điểm.

Cơ chế điều phối cần trả lời:

- Đơn vị tài nguyên nào đang được thay đổi?
- Những thao tác nào xung đột và cần loại trừ lẫn nhau?
- Khóa được cấp trong bao lâu và được gia hạn ra sao?
- Làm thế nào nhận biết chủ sở hữu đã mất quyền hoặc runner đã chết?
- Làm sao ngăn một chủ sở hữu cũ tiếp tục ghi sau khi khóa hết hạn?
- Các thay đổi đang chờ được xếp hàng, hủy hoặc ưu tiên như thế nào?
- Khi workflow thất bại giữa chừng, ai được phép tiếp tục và cần đối soát trạng thái nào?
- Có bằng chứng nào cho biết ai đã giữ khóa, thay đổi tài nguyên gì và khi nào?

Khóa giúp điều phối quyền thay đổi; nó không tự bảo đảm nội dung thay đổi đúng, thao tác có thể rollback hoặc trạng thái ứng dụng đã khỏe. Các điều kiện này vẫn cần được kiểm tra riêng trong deployment workflow.

## 2. Xác định đơn vị triển khai và phạm vi xung đột

Khóa quá hẹp có thể không ngăn được hai thay đổi xung đột. Khóa quá rộng làm giảm khả năng triển khai song song và khiến các nhóm phải chờ nhau dù đang làm việc trên tài nguyên độc lập.

Đơn vị khóa (lock key hoặc lock scope) cần phản ánh ranh giới mà các thay đổi có thể ghi đè hoặc ảnh hưởng lẫn nhau. Một số phạm vi thường gặp:

| Phạm vi khóa | Ví dụ | Khi nào phù hợp |
|---|---|---|
| Service + environment | orders-api / production | Nhiều pipeline cùng thay đổi một dịch vụ trong một môi trường |
| Cluster hoặc namespace | cluster-a / namespace-prod | Thao tác có thể ảnh hưởng nhiều workload trong cùng phạm vi |
| Workload/resource | deployment/orders-api | Chỉ một tài nguyên cụ thể cần loại trừ |
| Host hoặc node | node-17 | Bảo trì, drain hoặc nâng cấp cùng một node |
| Stateful group | database-cluster-primary | Thay đổi có thể ảnh hưởng quorum, leader hoặc dữ liệu dùng chung |
| Global/shared dependency | production-database | Thay đổi có thể ảnh hưởng nhiều dịch vụ tiêu thụ chung |
| Region hoặc site | ap-southeast-1 / production | Các thao tác thay đổi routing hoặc capacity của một miền triển khai |

Một deployment có thể sửa nhiều tài nguyên. Ví dụ, release orders-api có thể cập nhật Deployment, ConfigMap, Secret reference, Service và một migration job. Nếu chỉ khóa riêng Deployment, pipeline khác vẫn có thể thay ConfigMap hoặc chạy migration đồng thời. Cần chọn phạm vi khóa theo toàn bộ tập tài nguyên có thể bị thay đổi trong transaction logic của workflow.

### Xác định quan hệ xung đột

Không phải mọi thao tác trong cùng namespace đều xung đột. Hai dịch vụ độc lập có thể triển khai song song nếu không chia sẻ tài nguyên có thể bị thay đổi hoặc giới hạn chung. Ngược lại, hai dịch vụ khác tên có thể xung đột nếu cùng thay đổi một database schema, ingress, gateway route, secret hoặc node pool.

Có thể xây dựng conflict map:

- Cùng một resource identity: mặc định xung đột nếu cả hai thao tác có quyền ghi.
- Resource cha và con: cần đánh giá xem thao tác cấp cha có thay đổi trạng thái của con không.
- Cùng một dependency dùng chung: xung đột nếu thay đổi schema, cấu hình hoặc capacity có ảnh hưởng lẫn nhau.
- Hai thao tác chỉ đọc: thường không cần loại trừ, trừ khi yêu cầu snapshot nhất quán.
- Một thao tác đọc và một thao tác ghi: có thể cần version check hoặc snapshot, tùy mục đích đọc.
- Hai thao tác ghi vào tài nguyên độc lập: có thể chạy song song nếu không có phụ thuộc chung.

### Lock key cần ổn định và chuẩn hóa

Các pipeline phải tạo cùng một lock key cho cùng một đơn vị triển khai. Nếu một pipeline dùng production/orders-api, pipeline khác dùng orders-api/prod, hệ thống có thể cấp hai khóa riêng dù mục tiêu là một. Cần quy định cách chuẩn hóa tên môi trường, cluster, namespace, service và resource ID.

Không đưa thông tin bí mật vào lock key. Dùng identifier ổn định, dễ kiểm toán và không chứa token hoặc credential.

## 3. Mutual exclusion và các cách điều phối phổ biến

Mutual exclusion là tính chất chỉ cho phép một chủ thể trong nhóm xung đột thực hiện vùng thao tác được bảo vệ tại một thời điểm. Có nhiều cách triển khai, mỗi cách có giới hạn riêng.

### Distributed mutex

Distributed mutex lưu trạng thái quyền sở hữu trong một hệ thống dùng chung mà nhiều runner có thể truy cập. Một runner chỉ được tiếp tục khi thao tác acquire thành công. Các runner khác phải chờ hoặc nhận kết quả lock-busy.

Hệ thống cấp khóa cần có thao tác nguyên tử để hai runner không thể cùng nhận quyền. Cơ chế có thể dựa trên transaction database, compare-and-set, conditional write hoặc primitive lock của nền tảng. Không nên mô phỏng mutex bằng cách kiểm tra file tồn tại rồi tạo file riêng nếu thao tác kiểm tra và tạo không nguyên tử.

### Queue serialization

Thay vì để nhiều workflow tranh nhau một khóa, hệ thống đưa các thay đổi vào hàng đợi theo lock key. Một consumer xử lý lần lượt các thay đổi thuộc cùng đơn vị; các đơn vị độc lập vẫn có thể chạy song song.

Queue có thể cung cấp FIFO, retry, visibility timeout và trạng thái chờ. Tuy nhiên, cần xác định cách xử lý job bị kẹt, job ưu tiên, hủy yêu cầu và thứ tự giữa các thay đổi khẩn cấp. FIFO toàn cục có thể làm giảm throughput; partition theo lock key giúp chỉ tuần tự hóa những thay đổi cùng mục tiêu.

### Optimistic concurrency control

Một số hệ thống không giữ khóa trong suốt thao tác. Thay vào đó, workflow đọc generation hoặc revision hiện tại rồi chỉ ghi nếu revision vẫn không đổi. Nếu tài nguyên đã bị thay đổi bởi một actor khác, thao tác bị từ chối và workflow phải đọc lại, đánh giá và thử lại.

Ví dụ, pipeline đọc resource generation 42. Khi ghi, nó yêu cầu generation vẫn là 42. Nếu người khác đã cập nhật lên 43, API trả conflict và pipeline không được ghi đè trạng thái mới bằng bản kế hoạch cũ.

Optimistic concurrency phù hợp khi xung đột hiếm hoặc nền tảng đã hỗ trợ resource version/ETag. Nó không tự tuần tự hóa các thao tác có side effect ngoài resource được kiểm tra, chẳng hạn migration database hoặc gửi thông báo.

### Maintenance window và manual gate

Một số thay đổi lớn có thể được xếp vào maintenance window hoặc cần người vận hành xác nhận trước khi thực thi. Đây là cơ chế điều phối lịch và phê duyệt, nhưng không thay thế mutex nếu vẫn có thể có hai workflow cùng chạy. Manual approval cũng không tự ngăn một pipeline khác sửa cùng tài nguyên.

## 4. Vòng đời của một deployment lock

Một khóa cần có vòng đời rõ ràng, từ yêu cầu đến giải phóng hoặc thu hồi. Trạng thái mẫu:

1. **REQUESTED:** workflow yêu cầu quyền thay đổi.
2. **WAITING:** mục tiêu đang bị khóa bởi workflow khác hoặc yêu cầu đang chờ trong queue.
3. **ACQUIRED:** hệ thống cấp quyền sở hữu khóa cho một owner.
4. **RENEWING:** owner đang gia hạn lease để tiếp tục giữ quyền.
5. **RELEASED:** owner hoàn tất và giải phóng khóa.
6. **EXPIRED:** lease hết hạn vì không được gia hạn.
7. **REVOKED:** hệ thống hoặc người có quyền thu hồi khóa theo quy trình.
8. **ABANDONED/RECOVERY_REQUIRED:** workflow mất liên lạc hoặc kết thúc bất thường; cần đối soát trạng thái mục tiêu.

Mỗi bản ghi lock nên có:

- Lock key và scope.
- Owner identity: pipeline run ID, workflow ID hoặc actor.
- Lease ID hoặc lock token duy nhất.
- Thời điểm acquire, expiry và lần renew gần nhất.
- Resource revision hoặc generation tại thời điểm bắt đầu.
- Lý do thay đổi và Change ID.
- Trạng thái workflow và liên kết đến execution log.
- Fencing token nếu hệ thống hỗ trợ.
- Thông tin giải phóng, thu hồi hoặc xử lý hết hạn.

Không dùng tên người dùng đơn lẻ làm owner ID vì một người có thể chạy nhiều pipeline đồng thời. Nên dùng ID của lần thực thi cụ thể, gắn với actor khởi tạo.

### Acquire và release phải có tính nguyên tử

Acquire cần bảo đảm chỉ một owner nhận được quyền. Release cần kiểm tra owner/token hiện tại trước khi xóa hoặc giải phóng khóa. Nếu runner A đã hết lease và runner B được cấp khóa mới, runner A không được phép release khóa của B chỉ vì nó vẫn giữ lock key cũ.

Cách làm an toàn là gắn mỗi lần acquire với một token duy nhất. Lệnh release chỉ thành công nếu token và owner vẫn khớp bản ghi đang giữ. Tránh thao tác xóa lock theo tên mà không kiểm tra quyền sở hữu.

## 5. Lease, heartbeat và fencing token

Một khóa vô thời hạn có thể bị kẹt nếu runner crash, máy mất mạng hoặc tiến trình bị kill. Lease là quyền sở hữu có thời hạn. Owner cần gia hạn trước khi lease hết hạn; nếu không, hệ thống có thể cấp khóa cho workflow khác.

### Lease và heartbeat

Giả sử lease có thời hạn 90 giây. Owner gửi heartbeat mỗi 20 giây và yêu cầu gia hạn nếu vẫn đang thực thi. Nếu runner bị dừng và không còn heartbeat, lease sẽ hết hạn sau thời gian quy định.

Các nguyên tắc:

- Thời hạn lease phải lớn hơn jitter mạng và thời gian xử lý heartbeat thông thường.
- Heartbeat phải chạy độc lập đủ tin cậy trong khi workflow làm việc.
- Owner phải dừng hoặc tự vô hiệu hóa khi không thể xác nhận lease còn hiệu lực.
- Không coi việc runner còn chạy là bằng chứng lease còn hợp lệ.
- Hệ thống cần dùng đồng hồ hoặc primitive expiry đáng tin cậy; tránh dựa vào clock cục bộ của nhiều máy không đồng bộ.
- Gia hạn phải kiểm tra owner/token hiện tại để owner cũ không gia hạn một lease đã được cấp lại.

Lease ngắn giúp phục hồi nhanh nhưng tăng tải heartbeat và nguy cơ mất khóa do mạng chập chờn. Lease dài giảm số lần renew nhưng làm workflow khác phải chờ lâu khi owner chết. Chọn thời hạn theo đặc tính runner, mạng và mức rủi ro của thao tác.

### Vấn đề stale owner

Một tình huống nguy hiểm: runner A giữ khóa, bị pause hoặc mất kết nối lâu hơn lease. Hệ thống cấp khóa cho runner B. Sau đó A tiếp tục chạy và vẫn gửi lệnh ghi tài nguyên. Lúc này A và B cùng thay đổi mục tiêu dù hệ thống lock nghĩ chỉ B đang sở hữu.

Fencing token giúp xử lý trường hợp này. Mỗi lần cấp khóa, hệ thống tăng một số thứ tự đơn điệu. Ví dụ A nhận token 41, lease hết hạn; B nhận token 42. Resource provider hoặc lớp ghi trạng thái phải từ chối mọi thao tác mang token thấp hơn token mới nhất đã chấp nhận. Vì vậy, lệnh đến muộn từ A không thể ghi đè thay đổi của B.

Fencing chỉ có tác dụng khi mọi thao tác ghi được bảo vệ kiểm tra token hoặc được thực hiện qua một lớp điều phối có kiểm tra. Chỉ phát token mà resource đích không xác minh thì chưa đủ để ngăn stale owner.

### Lease không thay thế fencing hoặc version check

Lease xác định quyền sở hữu trong một khoảng thời gian. Nó không bảo đảm owner cũ đã dừng thực thi khi mất kết nối. Với thay đổi có side effect quan trọng, cần kết hợp fencing token, optimistic concurrency hoặc cơ chế idempotency tại resource đích.

## 6. Hàng đợi và tuần tự hóa theo lock key

Queue serialization phù hợp khi có nhiều thay đổi cần xử lý theo thứ tự. Ví dụ, các lần phát hành cùng một service production có thể được xếp hàng; các service độc lập vẫn triển khai song song.

Mỗi job cần mang:

- Lock key hoặc partition key.
- Change ID và workflow ID.
- Artifact/config revision mục tiêu.
- Thời điểm yêu cầu và priority.
- Precondition hoặc resource generation dự kiến.
- Timeout, retry policy và cancellation state.
- Owner/actor và audit metadata.

### FIFO, priority và fairness

FIFO dễ hiểu và giữ thứ tự yêu cầu. Tuy nhiên, một job dài có thể chặn các job ngắn phía sau. Priority queue giúp xử lý incident hoặc thay đổi khẩn cấp nhưng có thể khiến job thường bị starvation nếu ưu tiên liên tục xuất hiện.

Có thể dùng fairness theo service, environment hoặc nhóm người yêu cầu; giới hạn số job ưu tiên liên tiếp; hoặc cho phép hủy job chờ đã lỗi thời. Quy tắc phải minh bạch để người dùng biết vì sao deployment đang chờ.

### Chỉ tuần tự hóa phạm vi cần thiết

Không nên khóa toàn bộ production cho mọi thay đổi nếu chỉ một service bị tác động. Một queue có thể partition theo service/environment. Nếu hai service dùng chung database migration, cần thêm lock hoặc dependency key ở mức database để ngăn migration xung đột.

Một workflow có thể cần nhiều lock key. Ví dụ thay đổi service A và database shared-prod. Cần quy định thứ tự lấy khóa nhất quán để tránh deadlock. Nếu một workflow lấy service lock trước rồi chờ database lock, workflow khác lấy database lock trước rồi chờ service lock, cả hai có thể chờ nhau vô hạn. Cách đơn giản là sắp xếp lock key theo thứ tự chuẩn và luôn acquire theo cùng thứ tự, hoặc dùng một coordinator cấp nhiều khóa như một thao tác.

### Hủy job đang chờ

Job ở trạng thái WAITING có thể bị hủy an toàn nếu chưa thực hiện side effect. Job đang RUNNING chỉ được hủy qua cơ chế workflow có checkpoint và cancellation handling. Không xóa bản ghi queue rồi giả định các thao tác đang chạy đã dừng.

## 7. Optimistic concurrency và kiểm tra resource revision

Nhiều API quản lý tài nguyên cung cấp generation, resourceVersion, ETag hoặc revision. Workflow có thể dùng giá trị đó để phát hiện một actor khác đã thay đổi tài nguyên kể từ lúc đọc.

Quy trình mẫu:

1. Đọc resource và lưu revision hiện tại.
2. Tạo kế hoạch thay đổi dựa trên snapshot đó.
3. Trước khi ghi, gửi điều kiện revision phải còn đúng.
4. Nếu revision không khớp, dừng thao tác ghi.
5. Đọc trạng thái mới, tính lại diff và xác minh có thể tiếp tục.
6. Ghi với revision mới sau khi các precondition đạt.

Ví dụ:

~~~text
GET resource -> revision 42
Prepare desired state based on revision 42
PATCH resource with If-Match: 42
If current revision is 43 -> reject with conflict
Read revision 43 and reconcile before retry
~~~

Cơ chế này tránh lost update khi hai actor cùng đọc một trạng thái rồi lần lượt ghi đè. Nó đặc biệt hữu ích cho API resource, GitOps controller và cấu hình có version.

Tuy nhiên, optimistic concurrency không tự bảo vệ side effect ngoài resource. Nếu workflow đã chạy database migration rồi mới phát hiện resource revision thay đổi, migration không tự được hoàn tác. Cần đặt revision check trước side effect và chia workflow thành bước có checkpoint.

## 8. Kết hợp lock với idempotency và checkpoint

Lock ngăn hai workflow cùng thay đổi một mục tiêu; idempotency giúp một workflow có thể retry mà không tạo side effect trùng. Hai cơ chế giải quyết hai vấn đề khác nhau.

Ví dụ, pipeline giữ lock rồi gửi lệnh tạo release. Server tạo release thành công nhưng phản hồi bị mất. Pipeline timeout và thử lại. Nếu lệnh không có idempotency key hoặc kiểm tra trạng thái, nó có thể tạo release thứ hai. Khóa không ngăn việc này vì cả hai lần gọi đều đến từ cùng owner đang giữ lock.

Mỗi bước có side effect nên có execution ID hoặc idempotency key ổn định. Khi retry, hệ thống kiểm tra kết quả đã được tạo hay chưa và tiếp tục từ trạng thái đã xác minh.

Checkpoint nên lưu:

- Lock key, owner và fencing token đang dùng.
- Step ID cuối cùng đã hoàn tất.
- Resource revision trước/sau.
- Side effect đã thực hiện và kết quả đối soát.
- Các tài nguyên đã thay đổi.
- Các bước còn chờ.
- Trạng thái cancellation hoặc recovery.

Khi runner khởi động lại, nó phải xác minh lease còn hợp lệ, đối soát trạng thái mục tiêu và tiếp tục theo checkpoint. Nếu lease đã hết hoặc token không còn hiện hành, workflow không được tiếp tục ghi; cần acquire lại theo quy trình mới và reconcile.

## 9. Tương tác với autoscaler, GitOps và các controller

Khóa trong pipeline không tự động chặn mọi controller hoặc actor khác. Một autoscaler, GitOps controller, operator hoặc người vận hành có thể tiếp tục thay đổi resource trong khi pipeline giữ khóa.

Cần phân biệt:

- **Human/pipeline changes:** thao tác triển khai, cấu hình hoặc bảo trì có chủ đích.
- **Reconciliation controllers:** controller liên tục điều chỉnh trạng thái thực tế theo desired state.
- **Autoscalers:** thay đổi replica hoặc node count dựa trên metric.
- **Platform maintenance:** drain node, thay node hoặc cập nhật control plane.
- **Emergency operations:** thao tác khẩn cấp có thể cần vượt qua queue.

Một lock chỉ có hiệu lực với các actor tham gia hoặc tôn trọng cơ chế lock. Để phối hợp với controller, cần chọn rõ tài nguyên nào được controller sở hữu và tránh hai bên cùng quản lý cùng một field. Ví dụ HPA quản lý replica count; pipeline nên thay image template mà không ghi đè replica count nếu không có lý do và cơ chế phối hợp.

### GitOps reconciliation

Nếu Git là nguồn desired state, pipeline có thể tạo commit hoặc pull request thay đổi manifest. GitOps controller sẽ reconcile sau đó. Hai pipeline cùng sửa cùng manifest vẫn cần kiểm soát conflict ở Git hoặc hàng đợi theo ứng dụng. Một lock chỉ trong pipeline deploy không ngăn người khác merge commit hoặc sửa trực tiếp cluster.

Có thể dùng branch protection, required checks, concurrency group theo app/environment và resource revision để bảo đảm một thay đổi được review và reconcile theo thứ tự. Cần xác định ai là nguồn sự thật cho từng field để tránh pipeline và controller liên tục ghi đè lẫn nhau.

### Emergency override

Trong incident, có thể cần ưu tiên một thay đổi khẩn cấp. Override phải có actor được ủy quyền, lý do, phạm vi, thời hạn và audit. Nếu override lấy khóa đang được workflow khác giữ, hệ thống cần dừng hoặc yêu cầu owner hiện tại chuyển sang trạng thái an toàn; không chỉ xóa lock rồi bắt đầu thao tác mới.

## 10. Deadlock, starvation và các lỗi điều phối

Khóa có thể tạo ra vấn đề mới nếu thiết kế không tốt.

| Vấn đề | Nguyên nhân | Cách giảm thiểu |
|---|---|---|
| Deadlock | Workflow giữ lock A và chờ B, workflow khác giữ B và chờ A | Quy định thứ tự acquire nhất quán hoặc coordinator cấp nhiều lock |
| Starvation | Job thường liên tục bị job ưu tiên vượt qua | Fairness, giới hạn priority burst và theo dõi thời gian chờ |
| Stale lock | Runner chết nhưng lock không được giải phóng | Lease, heartbeat và recovery process |
| Stale owner | Runner cũ tiếp tục ghi sau khi lease hết | Fencing token và resource version check |
| Lock scope quá rộng | Thay đổi độc lập phải chờ nhau | Thu hẹp scope theo conflict map |
| Lock scope quá hẹp | Hai workflow xung đột vẫn chạy đồng thời | Bao phủ đầy đủ resource và shared dependency |
| Duplicate execution | Retry tạo side effect lần hai | Idempotency key và checkpoint |
| Premature release | Giải phóng khóa trước khi thao tác bất đồng bộ hoàn tất | Giữ quyền tới khi trạng thái cuối được đối soát hoặc chuyển ownership rõ ràng |
| Manual bypass | Người vận hành thay đổi trực tiếp ngoài cơ chế | RBAC, audit và quy trình emergency override |
| Queue backlog | Workflow lâu hoặc capacity runner thấp | Giới hạn concurrency, scale runner và loại job lỗi thời |

### Deadlock do nhiều khóa

Nếu một workflow cần khóa nhiều tài nguyên, phải tránh thứ tự lấy khóa khác nhau. Ví dụ chuẩn hóa thứ tự theo lock key đã sắp xếp. Nếu không lấy được tất cả khóa trong thời hạn, workflow giải phóng các khóa đã lấy và chờ thử lại theo backoff. Không giữ một khóa vô thời hạn trong lúc chờ khóa khác.

### Starvation và thay đổi khẩn cấp

Một queue ưu tiên có thể khiến job thông thường không bao giờ được chạy nếu job khẩn cấp liên tục đến. Theo dõi thời gian chờ và áp dụng fairness. Với emergency override, cần hậu kiểm để bảo đảm các job đã bị bỏ qua được đánh giá lại, không chạy kế hoạch cũ trên trạng thái đã thay đổi.

## 11. Bảo vệ khóa và quyền thay đổi

Lock manager là một phần của control plane triển khai và cần được bảo vệ. Nếu bất kỳ pipeline nào cũng có thể xóa lock của pipeline khác, cơ chế điều phối sẽ mất ý nghĩa.

Cần áp dụng:

- Authentication cho mọi thao tác acquire, renew, release và revoke.
- Authorization theo service, environment và scope.
- Owner identity gắn với workflow run và actor.
- Audit log cho mọi thay đổi trạng thái lock.
- Chỉ owner hiện tại hoặc vai trò quản trị được phép release/revoke theo policy.
- Không cho client tự chọn fencing token hoặc sửa owner metadata.
- Giới hạn thời gian lease và tốc độ heartbeat.
- Bảo vệ lock store khỏi sửa/xóa ngoài quy trình.
- Theo dõi truy cập bất thường và thao tác override.

Không lưu credential vào lock metadata hoặc log. Chỉ lưu identifier và liên kết đến hệ thống secret manager khi cần.

### Audit trail

Mỗi sự kiện nên ghi:

- Lock key và scope.
- Owner/workflow ID và actor khởi tạo.
- Action: requested, acquired, renewed, released, expired, revoked.
- Lease ID, fencing token và resource revision.
- Timestamp, duration và lý do.
- Change ID và liên kết execution log.
- Kết quả hoặc mã từ chối.

Audit giúp trả lời vì sao pipeline phải chờ, ai đang giữ khóa, ai đã override và liệu một workflow có ghi sau khi lease hết hay không.

## 12. Ví dụ: tuần tự hóa hai lần triển khai cùng service production

Một nhóm có hai pipeline cùng có thể phát hành catalog-api lên production. Pipeline A triển khai version 7.4.0; pipeline B triển khai 7.5.0. Cả hai cùng thay image của Deployment, cập nhật config reference và chạy một bước kiểm tra sau phát hành.

Nhóm định nghĩa lock key là production/catalog-api. Khi pipeline A yêu cầu khóa, hệ thống cấp lease với owner run-A và fencing token 105. Pipeline B được đưa vào WAITING. A triển khai batch, xác minh readiness, chuyển traffic và hoàn tất kiểm tra. Sau khi trạng thái cuối được đối soát, A release khóa.

B được cấp khóa mới với token 106. Trước khi thực thi, B đọc lại resource revision và trạng thái version hiện tại. Nếu revision đã thay đổi so với kế hoạch B tạo trước đó, pipeline tính lại diff và chạy preflight. Sau đó B mới triển khai version 7.5.0.

| Thời điểm | Pipeline A | Pipeline B | Trạng thái khóa |
|---|---|---|---|
| T0 | Request lock | Request lock | A được cấp, B chờ |
| T1 | Deploy 7.4.0 | WAITING | Owner A, token 105 |
| T2 | Verify và post-release checks | WAITING | A vẫn giữ khóa |
| T3 | Đối soát và release | WAITING | Khóa được giải phóng |
| T4 | Hoàn tất | Acquire lock và đọc lại revision | Owner B, token 106 |
| T5 | Kết thúc | Deploy 7.5.0 và verify | B giữ khóa |
| T6 | Kết thúc | Release và ghi audit | Không còn owner |

Nếu A mất kết nối và lease hết hạn, B chỉ được cấp khóa sau khi hệ thống xác định lease đã hết theo cơ chế tin cậy. B nhận token mới. Khi A quay lại, mọi thao tác ghi của A phải bị từ chối bởi fencing/resource revision check. B cần đối soát trạng thái thực tế vì A có thể đã hoàn thành một phần thay đổi trước khi mất kết nối.

Nếu B bị hủy khi đang WAITING, job được đánh dấu CANCELLED và không có side effect. Nếu B bị hủy sau khi acquire, workflow cần chạy cancellation handler, dừng bước tiếp theo, lưu checkpoint và release khóa chỉ sau khi trạng thái mục tiêu đã an toàn.

## 13. Quy trình xử lý khóa bị kẹt hoặc workflow mất kết nối

Không nên xóa lock chỉ vì nó đã tồn tại lâu. Trước khi thu hồi, cần xác minh owner, lease, heartbeat, runner state và thay đổi đã xảy ra.

Quy trình recovery:

1. Đọc lock record, owner ID, lease expiry, token và Change ID.
2. Kiểm tra heartbeat và trạng thái workflow/runner.
3. Xác minh lease thực sự đã hết theo đồng hồ của lock store.
4. Kiểm tra runner cũ có thể còn thực thi hoặc có request đang chờ ở hệ thống đích không.
5. Đọc trạng thái tài nguyên và đối chiếu với checkpoint gần nhất.
6. Nếu owner còn hoạt động, yêu cầu owner tự hoàn tất hoặc release theo quy trình.
7. Nếu owner đã chết, thu hồi theo policy và tăng fencing token cho owner mới.
8. Chạy reconcile/preflight trước khi tiếp tục bất kỳ thay đổi nào.
9. Ghi audit về lý do recovery, actor và trạng thái cuối.

Nếu không thể chứng minh runner cũ đã mất quyền ghi, không nên cấp một khóa mới rồi để hai workflow cùng tiếp tục. Có thể cần vô hiệu hóa runner, credential hoặc session cũ, hoặc chờ request đang xử lý kết thúc trước khi tiếp tục.

### Khi lock store không truy cập được

Nếu lock manager bị lỗi, workflow không thể xác nhận quyền sở hữu. Với thao tác ghi có rủi ro, hành vi an toàn thường là fail closed: dừng trước khi thay đổi và thử lại khi lock service phục hồi. Không nên mặc định không lấy được khóa thì cứ deploy vì điều đó phá vỡ mutual exclusion.

Các hệ thống có thể có chế độ emergency được kiểm soát riêng, nhưng phải có fencing hoặc biện pháp bảo đảm không có owner khác đang thực thi. Việc bỏ qua lock cần được ghi audit và hậu kiểm.

## 14. Thiết kế thời hạn và ranh giới giữ khóa

Giữ khóa quá lâu làm các thay đổi khác phải chờ; nhả khóa quá sớm có thể để workflow khác sửa tài nguyên khi thao tác trước vẫn còn side effect.

Nên giữ khóa qua toàn bộ vùng có khả năng xung đột:

- Preflight cuối cùng và xác minh revision.
- Thay đổi tài nguyên đích.
- Migration hoặc cập nhật cấu hình thuộc cùng phạm vi.
- Chuyển traffic và đối soát trạng thái cuối.
- Các thao tác bất đồng bộ có thể tiếp tục sửa cùng tài nguyên.

Không nhất thiết giữ khóa trong lúc chờ phê duyệt thủ công dài nếu chưa có thao tác ghi. Có thể yêu cầu approval trước, sau đó acquire lock ngay trước preflight cuối và thực thi. Nếu trạng thái thay đổi trong lúc chờ approval, resource revision check sẽ phát hiện và workflow phải tính lại kế hoạch.

Với thao tác theo giai đoạn kéo dài hàng giờ, cân nhắc chia thành các transaction nhỏ có checkpoint. Mỗi giai đoạn acquire khóa, thực hiện thay đổi, ghi trạng thái và release; giai đoạn sau phải đọc lại trạng thái và xác minh precondition. Cách này tăng khả năng song song nhưng chỉ an toàn nếu các khoảng giữa các giai đoạn không tạo trạng thái mà workflow khác có thể phá vỡ.

### Timeout và gia hạn

Đặt ba loại giới hạn:

- **Acquire timeout:** thời gian workflow chờ được cấp khóa.
- **Lease duration:** thời gian quyền sở hữu còn hiệu lực nếu chưa renew.
- **Execution deadline:** thời gian tối đa cho cả vùng thao tác được bảo vệ.

Acquire timeout giúp job không chờ vô hạn. Lease duration hỗ trợ phục hồi khi runner chết. Execution deadline giới hạn thay đổi kéo dài bất thường. Các timeout này có mục đích khác nhau và không nên dùng thay thế nhau.

## 15. Checklist thiết kế và vận hành deployment lock

**Phạm vi và xung đột:**

- [ ] Xác định service, environment, cluster, namespace và shared dependency bị tác động.
- [ ] Lập conflict map cho các thao tác ghi và controller.
- [ ] Chuẩn hóa lock key để cùng mục tiêu luôn dùng cùng key.
- [ ] Chỉ khóa phạm vi cần loại trừ, tránh khóa toàn hệ thống không cần thiết.
- [ ] Xác định thứ tự acquire nếu workflow cần nhiều khóa.

**Acquire, renew và release:**

- [ ] Acquire là thao tác nguyên tử.
- [ ] Owner gắn với workflow run ID và actor.
- [ ] Lease có expiry và heartbeat/renewal.
- [ ] Renew và release xác minh owner/token hiện hành.
- [ ] Có fencing token hoặc resource revision check để ngăn stale owner.
- [ ] Acquire timeout, lease duration và execution deadline được đặt riêng.
- [ ] Lock store lỗi thì workflow có hành vi fail-safe đã định nghĩa.

**Queue và concurrency:**

- [ ] Job cùng lock key được tuần tự hóa.
- [ ] Job độc lập có thể chạy song song khi không xung đột.
- [ ] Có quy tắc FIFO, priority, fairness và cancellation.
- [ ] Retry không tạo side effect trùng; có idempotency key.
- [ ] Workflow lưu checkpoint và reconcile khi resume.
- [ ] Phối hợp với autoscaler, GitOps và controller có quyền thay resource.

**Recovery và bảo mật:**

- [ ] Có quy trình kiểm tra stale lock trước khi thu hồi.
- [ ] Đối soát trạng thái thực tế trước khi cấp quyền tiếp tục.
- [ ] Owner cũ không thể ghi sau khi lease hết hoặc bị revoke.
- [ ] RBAC giới hạn acquire, release, revoke và emergency override.
- [ ] Audit đầy đủ actor, lock key, token, revision, thời điểm và lý do.
- [ ] Không ghi secret hoặc credential vào lock record.
- [ ] Có dashboard cho lock đang giữ, thời gian chờ, lease expiry và queue backlog.

## 16. Kết nối khóa triển khai với tự động hóa và độ tin cậy

Khóa hoặc tuần tự hóa thay đổi giúp tránh các workflow cùng ghi một mục tiêu và tạo ra trạng thái không nhất quán. Muốn hiệu quả, cơ chế cần được thiết kế theo ranh giới xung đột thật, có acquire nguyên tử, lease, owner identity, fencing hoặc revision check, cùng quy trình recovery và audit.

Trong một pipeline, khóa nên được lấy ngay trước vùng thao tác có side effect, giữ đến khi các thay đổi xung đột đã được đối soát và release có xác minh. Những job cùng mục tiêu có thể được xếp hàng; các thay đổi độc lập vẫn chạy song song. Khi runner mất kết nối, hệ thống phải ngăn stale owner tiếp tục ghi và yêu cầu workflow mới reconcile trạng thái trước khi tiếp tục.

Lock không thay thế idempotency, checkpoint, health check hoặc rollback. Kết hợp các cơ chế này giúp hệ thống vừa tránh xung đột giữa nhiều actor, vừa có thể phục hồi sau lỗi mà không lặp side effect hoặc ghi đè một thay đổi mới hơn.
