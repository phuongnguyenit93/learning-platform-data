# Quá trình thay đổi bị treo, mất kết nối hoặc hết thời gian theo dõi

Một pipeline có thể báo timeout trong khi hệ thống đích vẫn đang triển khai; một runner có thể mất kết nối sau khi API đã nhận lệnh; hoặc rollout có thể đứng lâu ở trạng thái Progressing mà không tạo thêm tiến triển. Đây là những tình huống dễ dẫn đến hành động sai: chạy lại lệnh tạo tài nguyên, hủy nhầm migration đang ghi dữ liệu, hoặc khởi động một lần deploy khác trong khi lần trước vẫn còn hoạt động.

Khi một thay đổi bị treo, mất kết nối hoặc hết thời gian theo dõi, điều đầu tiên cần xác định là trạng thái thực tế của hệ thống đích. Trạng thái job trong CI/CD chỉ mô tả điều runner quan sát được; nó không luôn phản ánh kết quả cuối của thao tác từ xa. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, xử lý sự cố này đòi hỏi phân biệt lỗi thực thi với lỗi quan sát, kiểm tra tác động đã xảy ra, giới hạn thay đổi cạnh tranh và chỉ tiếp tục khi có bằng chứng đủ tin cậy.

## 1. Ba tình huống thường gặp

Các biểu hiện có thể giống nhau nhưng nguyên nhân và cách xử lý khác nhau:

- **Thay đổi bị treo:** thao tác vẫn đang chạy hoặc chờ dependency, lock, capacity hay controller; trạng thái không tiến triển trong khoảng thời gian dự kiến.
- **Mất kết nối:** runner hoặc client không liên lạc được với hệ thống đích. Lệnh có thể chưa tới nơi, đang được xử lý hoặc đã hoàn tất nhưng phản hồi bị mất.
- **Hết thời gian theo dõi:** công cụ giám sát hoặc lệnh chờ trạng thái dừng theo dõi vì vượt deadline. Thao tác phía hệ thống đích có thể vẫn tiếp tục.

Ví dụ, pipeline gọi API cập nhật Deployment rồi chờ Pod mới Ready trong mười phút. Runner timeout ở phút thứ mười. Điều này chỉ chứng minh runner đã hết thời gian chờ; nó chưa chứng minh Kubernetes đã hủy rollout. Controller có thể vẫn tạo Pod, Pod có thể đang tải image hoặc readiness có thể vẫn chưa đạt.

## 2. Phân biệt trạng thái pipeline với trạng thái hệ thống đích

Một workflow phân tán có ít nhất hai trạng thái cần quan sát:

- **Workflow state:** trạng thái job, step, attempt và checkpoint do CI/CD ghi nhận.
- **Target state:** trạng thái tài nguyên và tác động thực tế tại cluster, database, cloud API, registry hoặc dịch vụ bên ngoài.

Hai trạng thái này có thể lệch nhau:

| Workflow state | Target state | Diễn giải |
|---|---|---|
| Failed / Timeout | Chưa có thay đổi | Lệnh có thể chưa được gửi hoặc bị từ chối |
| Failed / Timeout | Đang thay đổi | Thao tác từ xa vẫn chạy sau khi runner ngừng chờ |
| Failed / Timeout | Đã hoàn tất | Phản hồi hoặc bước ghi checkpoint bị mất |
| Running | Đã hoàn tất | Runner chưa nhận được kết quả hoặc đang chờ kiểm tra hậu điều kiện |
| Success | Chưa đạt yêu cầu | Lệnh được chấp nhận nhưng workload hoặc nghiệp vụ chưa khỏe |

Không nên lấy trạng thái Failed của pipeline làm bằng chứng rằng môi trường chưa thay đổi. Với thao tác quan trọng, trạng thái ở hệ thống đích và hậu điều kiện thực tế mới quyết định bước tiếp theo.

## 3. Kết quả không xác định (ambiguous outcome)

Kết quả không xác định xảy ra khi client không biết chắc thao tác đã được hệ thống đích thực hiện hay chưa. Đây là tình huống phổ biến khi mất kết nối đúng lúc gửi request hoặc nhận response.

Một trình tự có thể diễn ra:

1. Runner gửi yêu cầu tạo release.
2. API server nhận và xử lý yêu cầu.
3. Tài nguyên được tạo thành công.
4. Kết nối bị đứt trước khi response đến runner.
5. Runner ghi nhận timeout.

Nếu runner gửi lại một yêu cầu mới mà không kiểm tra trạng thái, có thể tạo release hoặc resource trùng. Cách xử lý đúng là reconcile: truy vấn bằng operation ID, release ID, idempotency key hoặc định danh tài nguyên; sau đó xác định thao tác chưa xảy ra, đang chạy, đã hoàn tất hay chỉ hoàn tất một phần.

Nếu hệ thống đích không hỗ trợ truy vấn theo operation ID, cần dùng các dấu hiệu khác như resource name ổn định, generation, audit event, migration history hoặc trạng thái nghiệp vụ. Khi không đủ bằng chứng, giữ trạng thái cần điều tra và tránh retry tạo side effect mới.

## 4. Phân loại điểm thất bại trong một thay đổi nhiều bước

Một lần triển khai có thể gồm preflight, publish artifact, migration, cập nhật workload, chuyển traffic và smoke test. Cần xác định chính xác bước nào bị gián đoạn và bước nào đã hoàn tất.

| Điểm xảy ra sự cố | Câu hỏi cần trả lời |
|---|---|
| Trước khi gửi lệnh | Hệ thống đích đã nhận yêu cầu chưa? |
| Trong khi gọi API | Có operation ID hoặc resource được tạo không? |
| Sau khi API chấp nhận | Controller đã bắt đầu thực hiện chưa? |
| Trong lúc rollout | Có bao nhiêu instance cũ/mới, trạng thái readiness thế nào? |
| Trong migration | Transaction hoặc DDL còn chạy, đang chờ lock hay đã commit? |
| Sau khi chuyển traffic | Traffic thực tế đang đi đến backend nào? |
| Trong smoke test | Thay đổi đã hoàn tất nhưng test thất bại, hay test chưa chạy? |
| Trước khi ghi checkpoint | Hậu điều kiện đã đạt nhưng workflow chưa lưu kết quả? |

Không nên chạy lại toàn bộ workflow nếu chỉ một bước cuối chưa ghi checkpoint. Hãy đọc trạng thái từng bước và chỉ tiếp tục từ điểm đã được xác minh.

## 5. Tìm nguyên nhân thay vì chỉ tăng timeout

Timeout quá ngắn có thể làm workflow kết thúc trước khi một thao tác bình thường hoàn tất. Nhưng tăng timeout không giải quyết được deadlock, thiếu capacity, quyền sai, dependency không phản hồi hoặc controller bị lỗi.

Các nhóm nguyên nhân thường gặp:

- **Control plane:** API server, cloud control plane hoặc CI provider bị quá tải hay gián đoạn.
- **Network:** DNS, route, proxy, firewall, TLS hoặc kết nối VPN gặp vấn đề.
- **Capacity:** thiếu CPU, memory, disk, IP, quota hoặc node phù hợp.
- **Dependency:** registry, database, secret manager, message broker hoặc service phụ trợ không sẵn sàng.
- **Concurrency:** một migration, deployment hoặc IaC apply khác đang giữ lock hay ghi cùng tài nguyên.
- **Application:** startup chậm, readiness thất bại, crash loop hoặc lỗi cấu hình.
- **Authorization:** token hết hạn, role bị thu hồi hoặc policy từ chối thao tác.
- **Workflow:** runner bị dừng, checkpoint lỗi, deadline tổng quá ngắn hoặc step không có retry phù hợp.

Thu thập bằng chứng theo thời điểm xảy ra sự cố. So sánh trạng thái trước, trong và sau khi job timeout giúp phân biệt nguyên nhân gốc với triệu chứng phát sinh sau đó.

## 6. Quy trình phản ứng ban đầu

Khi nhận cảnh báo một thay đổi bị treo hoặc mất kết nối, người xử lý nên:

1. Ghi nhận workflow run ID, attempt, step, release ID và target.
2. Xác định môi trường, cluster, namespace, database hoặc tài nguyên bị tác động.
3. Kiểm tra pipeline còn chạy hay đã kết thúc; xác định có retry hoặc runner khác đang thực thi không.
4. Đọc trạng thái thực tế của hệ thống đích bằng thao tác quan sát.
5. Xác định thay đổi đã bắt đầu, hoàn tất hay mới xảy ra một phần.
6. Kiểm tra có thao tác cạnh tranh hoặc lock đang tồn tại không.
7. Đánh giá tác động người dùng và giới hạn thay đổi mới nếu cần.
8. Chọn tiếp tục chờ, reconcile, hủy, phục hồi hoặc chuyển sang roll-forward.

Nếu có ảnh hưởng production, cần cập nhật incident channel theo quy trình của tổ chức và chỉ định một người điều phối. Ghi lại quyết định và timestamp để các nhóm không thực hiện các thao tác trái ngược nhau.

## 7. Thu thập trạng thái từ Kubernetes

Với rollout Kubernetes, các lệnh đọc trạng thái giúp xác định Deployment, ReplicaSet và Pod hiện tại:

~~~bash
kubectl get deployment order-api -n production
kubectl describe deployment order-api -n production
kubectl rollout history deployment/order-api -n production
kubectl get rs,pods -n production -l app=order-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Các lệnh này chỉ minh họa; cần xác minh context, cluster và namespace trước khi chạy. Kiểm tra image digest trong Pod template, số replica desired/updated/available, điều kiện Deployment, trạng thái Pod, event, image pull và readiness.

Để tiếp tục quan sát rollout, có thể dùng:

~~~bash
kubectl rollout status deployment/order-api -n production --timeout=5m
~~~

Nếu lệnh này timeout, nó dừng việc chờ ở client. Nó không tự động hủy Deployment hoặc dừng controller phía cluster. Sau timeout, phải đọc lại trạng thái và quyết định bước tiếp theo.

## 8. Deployment ProgressDeadlineExceeded và rollout không tiến triển

Kubernetes Deployment có thể báo điều kiện **ProgressDeadlineExceeded** khi rollout không tạo tiến triển trong khoảng thời gian được cấu hình bằng progress deadline. Đây là tín hiệu Deployment không đạt tiến độ mong đợi; nó không tự động rollback phiên bản.

Nguyên nhân có thể gồm:

- Pod không schedule được do thiếu capacity hoặc constraint.
- Image không tải được hoặc image reference sai.
- Container crash hoặc không khởi động.
- Readiness probe thất bại.
- Pod bị chặn bởi quota, admission policy hoặc volume mount.
- Dependency cần thiết không sẵn sàng.

Kiểm tra mô tả Deployment, ReplicaSet, Pod events và log container để tìm điểm nghẽn. Không nên tăng progress deadline chỉ để làm cảnh báo biến mất. Chỉ điều chỉnh sau khi xác định startup bình thường cần nhiều thời gian hơn và đã kiểm tra nguyên nhân thực tế.

## 9. Khi rollout đang tiến triển nhưng runner mất kết nối

Nếu runner bị mất kết nối trong khi controller vẫn làm việc, cần để hệ thống đích tiếp tục được quan sát. Xác định:

- Pod mới đã được tạo bao nhiêu.
- Pod nào đã Ready và Pod nào đang lỗi.
- Pod cũ có còn phục vụ traffic không.
- Image digest và revision đang được khai báo.
- Có rollout hoặc deployment job khác bắt đầu sau đó không.
- Error rate và latency của dịch vụ có thay đổi không.

Nếu rollout vẫn tiến triển bình thường và chưa có tác động xấu, có thể tiếp tục theo dõi bằng một phiên quan sát mới. Nếu rollout đã đạt desired state, chạy hậu kiểm và cập nhật checkpoint theo trạng thái đã xác minh. Nếu rollout đứng hoặc có dấu hiệu gây sự cố, dừng mở rộng và thực hiện runbook phục hồi.

Không tạo một Deployment thứ hai chỉ để “thử lại” khi Deployment đầu vẫn đang được controller quản lý. Hãy dùng cùng tài nguyên và release identity nếu cần tiếp tục trạng thái mong muốn.

## 10. Phân biệt pause, cancel, abort và rollback

Các thao tác này không đồng nghĩa:

- **Pause:** tạm dừng một tiến trình hoặc rollout nếu công cụ hỗ trợ; tài nguyên đã tạo có thể vẫn tồn tại.
- **Cancel:** yêu cầu runner hoặc workflow dừng; thao tác từ xa có thể tiếp tục.
- **Abort:** chấm dứt một thao tác theo cơ chế của hệ thống đích; cần biết rõ hậu quả và trạng thái còn lại.
- **Rollback:** đưa workload hoặc cấu hình về một trạng thái ổn định đã chọn.
- **Roll-forward:** sửa bằng một thay đổi mới để đưa hệ thống đến trạng thái đúng.

Ví dụ, hủy CI job không tự hủy Kubernetes rollout. Pause Deployment không xóa các Pod đã tạo. Rollback Pod template không tự hoàn tác database migration. Trước khi chọn hành động, cần biết lệnh tác động lên runner, controller, resource hay dữ liệu.

## 11. Khi nào nên chờ và khi nào nên dừng?

Chờ có thể hợp lý khi thao tác vẫn tiến triển, tải nằm trong ngưỡng, không có lỗi người dùng đáng kể và deadline còn đủ. Dừng hoặc phục hồi cần được cân nhắc khi:

- Không có tiến triển trong thời gian vượt ngưỡng.
- Lỗi readiness hoặc crash tăng liên tục.
- Error rate hoặc latency vượt ngưỡng vận hành.
- Capacity hoặc disk tiến gần mức nguy hiểm.
- Migration giữ lock và gây ảnh hưởng giao dịch.
- Traffic đã chuyển một phần đến phiên bản lỗi.
- Có hai runner cùng thay đổi một target.
- Trạng thái không rõ nhưng nguy cơ tạo side effect trùng lặp cao.

Quyết định cần dựa trên tín hiệu và mức độ tác động. Không nên để một rollout tiếp tục vô thời hạn chỉ vì chưa có lệnh hủy; cũng không nên hủy ngay khi thấy một bước chậm hơn trung bình nếu hệ thống vẫn đang hội tụ bình thường.

## 12. Xử lý migration bị treo hoặc mất kết nối

Migration cần được xử lý thận trọng vì DDL và DML có hành vi transaction khác nhau theo database engine. Khi runner timeout, migration có thể:

- Chưa bắt đầu vì đang chờ lock.
- Đang thực hiện trong transaction.
- Đã commit nhưng runner chưa ghi migration history hoặc chưa nhận response.
- Đã hoàn thành một phần nếu quy trình chia batch.
- Để lại index hoặc đối tượng ở trạng thái chưa hợp lệ nếu thao tác bị gián đoạn.

Các bước kiểm tra:

1. Xác định database, schema, migration version và runner.
2. Kiểm tra session, transaction, lock wait và blocker.
3. Kiểm tra migration history và trạng thái schema thực tế.
4. Xác định DDL có transactional hay không trên engine/phiên bản đang chạy.
5. Kiểm tra dữ liệu đã được cập nhật đến đâu và checkpoint nào đã ghi.
6. Không chạy lại migration trước khi xác định trạng thái lần trước.

Nếu thao tác còn chạy và giữ lock, người xử lý cần xác định có thể chờ, hủy hay phải để hoàn tất. Không kill session chỉ vì nó chạy lâu; việc hủy có thể làm rollback kéo dài hoặc để lại trạng thái cần phục hồi riêng.

## 13. Xử lý IaC apply bị treo

Một lần apply hạ tầng có thể tạo resource ở cloud nhưng runner mất kết nối trước khi cập nhật state. Khi đó, state file và trạng thái cloud có thể không đồng bộ.

Trước khi chạy apply lại:

- Kiểm tra backend state và lock có còn tồn tại không.
- Xác định runner cũ còn hoạt động hay không.
- Đọc trạng thái resource từ provider bằng định danh ổn định.
- Kiểm tra operation đang chạy ở cloud control plane.
- Đối chiếu resource thực tế với state và cấu hình mong muốn.
- Chỉ xử lý state lock sau khi xác minh không có apply hợp lệ đang chạy.

Không xóa lock state một cách tùy tiện. Lock có thể đang bảo vệ một tiến trình thật; xóa nó có thể cho phép lần apply khác ghi đồng thời và làm hỏng state. Nếu lock bị bỏ lại sau khi runner chết, dùng quy trình recovery của backend/IaC tool và ghi nhận ai đã thực hiện thao tác.

## 14. Kiểm tra network và TLS khi mất kết nối

Khi runner không thể liên lạc với target, cần xác định lỗi ở DNS, TCP, TLS, proxy, route hay authorization:

- DNS có phân giải đúng hostname không?
- Kết nối TCP đến endpoint có thiết lập được không?
- Certificate còn hạn và hostname có khớp không?
- Proxy hoặc firewall có chặn đường đi không?
- Token có hết hạn hoặc audience sai không?
- API server có trả 429, 5xx hoặc lỗi throttling không?
- Runner có bị đổi network, IP hoặc route giữa job không?

Phân biệt lỗi kết nối trước khi request tới server với lỗi mất response sau khi server xử lý. Trường hợp đầu có thể chưa tạo tác động; trường hợp sau có kết quả không xác định và cần reconcile.

Không nên tắt TLS verification hoặc mở rộng firewall vĩnh viễn để “khắc phục timeout”. Nếu cần kiểm tra tạm thời, phải dùng môi trường và phương thức an toàn, có phạm vi và thời hạn rõ.

## 15. Timeout ở từng lớp và cách đặt deadline

Một quy trình có thể có nhiều timeout:

| Lớp | Timeout kiểm soát điều gì? |
|---|---|
| DNS/connect timeout | Thời gian phân giải tên và thiết lập kết nối |
| Request timeout | Thời gian client chờ phản hồi API |
| Operation timeout | Thời gian hệ thống đích cho phép thao tác chạy |
| Step timeout | Thời gian tối đa của một bước trong pipeline |
| Job timeout | Thời gian tối đa của toàn job |
| Rollout/progress deadline | Khoảng thời gian controller kỳ vọng workload tạo tiến triển |
| Business deadline | Thời gian tối đa chấp nhận để release phục vụ người dùng |

Các timeout cần được lồng ghép có chủ đích. Ví dụ, request timeout có thể ngắn hơn operation timeout; client hết thời gian chờ nhưng operation vẫn chạy. Step timeout cần dành đủ thời gian cho request, polling và hậu kiểm. Job timeout cần bao phủ các bước cộng lại nhưng vẫn nằm trong business deadline.

Không nên đặt tất cả timeout bằng cùng một giá trị hoặc tăng đồng loạt khi có lỗi. Hãy xác định lớp nào hết hạn và lớp nào vẫn đang thực hiện.

## 16. Retry có kiểm soát và exponential backoff

Retry phù hợp với lỗi tạm thời như network reset, HTTP 429 hoặc 503, nhưng cần giới hạn:

- Chỉ retry các lỗi được xác định là tạm thời.
- Dùng exponential backoff để tăng khoảng chờ giữa các lần thử.
- Thêm jitter để nhiều runner không retry cùng thời điểm.
- Đặt số lần thử tối đa và deadline tổng.
- Tôn trọng Retry-After nếu API cung cấp.
- Dùng cùng idempotency key hoặc operation ID cho một ý định thao tác.
- Reconcile trước khi gửi lại request có kết quả không xác định.

Không retry liên tục lỗi cấu hình, permission denied, invalid manifest hoặc constraint violation. Những lỗi này cần sửa nguyên nhân. Retry quá dày có thể làm control plane hoặc database quá tải hơn.

## 17. Checkpoint và tiếp tục workflow an toàn

Workflow dài nên lưu checkpoint cho từng bước đã hoàn tất. Checkpoint có thể chứa:

- Run ID và step ID.
- Release ID, source revision và artifact digest.
- Target environment và resource identity.
- Operation ID hoặc migration version.
- Trạng thái trước và sau bước.
- Timestamp, attempt và bằng chứng hậu kiểm.
- Trạng thái cần tiếp tục hoặc cần người xử lý.

Khi tiếp tục, pipeline cần đọc checkpoint rồi xác minh hậu điều kiện tại hệ thống đích. Nếu thao tác đã hoàn tất nhưng checkpoint chưa được ghi, cập nhật checkpoint sau khi có bằng chứng. Nếu checkpoint nói completed nhưng resource đã drift, reconcile lại theo release intent.

Không lưu token, password hoặc payload nhạy cảm vào checkpoint. Checkpoint là dữ liệu điều phối, không thay thế audit log hoặc trạng thái thực tế của hệ thống đích.

## 18. Ngăn nhiều lần chạy cùng thay đổi một target

Khi một runner timeout, job retry hoặc người vận hành có thể khởi chạy attempt mới trong khi attempt cũ vẫn đang chạy từ xa. Đây là tình huống dễ tạo race condition.

Các cơ chế kiểm soát:

- Concurrency group theo môi trường và phạm vi tài nguyên.
- Distributed lock hoặc lease có thời hạn.
- Fencing token để từ chối thao tác từ runner cũ đã mất quyền sở hữu.
- Optimistic concurrency bằng generation, resource version hoặc ETag.
- Idempotency key và operation ID ổn định.
- Quy tắc chỉ một migration runner cho mỗi database/schema.

Lock ở pipeline không đủ nếu thao tác thủ công hoặc công cụ khác không dùng cùng lock. Với tài nguyên quan trọng, cần guard ở hệ thống đích hoặc controller quản lý trạng thái để không chấp nhận ghi dựa trên version đã cũ.

## 19. Khi nào cần rollback hoặc roll-forward?

Sau khi đã xác định trạng thái thực tế, chọn phương án dựa trên nguyên nhân và khả năng tương thích:

| Tình huống | Hướng xử lý có thể phù hợp |
|---|---|
| Runner timeout nhưng rollout vẫn tiến triển bình thường | Tiếp tục quan sát và hậu kiểm |
| Request chưa được hệ thống đích nhận | Retry có giới hạn |
| Thao tác đã hoàn tất nhưng checkpoint bị thiếu | Reconcile và ghi nhận kết quả |
| Rollout đứng do image/config sai | Dừng mở rộng, sửa cấu hình hoặc rollback |
| Migration đang chờ lock | Tìm blocker và xử lý theo runbook database |
| IaC apply còn operation từ xa đang chạy | Theo dõi operation và bảo vệ state lock |
| Phiên bản mới gây lỗi, phiên bản cũ tương thích dữ liệu | Rollback artifact hoặc traffic |
| Schema đã thay đổi không tương thích với bản cũ | Forward fix hoặc phục hồi dữ liệu có kiểm soát |
| Dependency bên ngoài đang lỗi | Fallback, giảm tải hoặc khôi phục dependency |

Rollback không nên được chọn chỉ vì pipeline có trạng thái Failed. Cần xác định release đã tác động đến đâu, dữ liệu đã thay đổi chưa và phiên bản cũ có thể hoạt động với trạng thái hiện tại không.

## 20. Ví dụ: runner mất kết nối sau khi cập nhật Deployment

Pipeline gửi manifest order-api với image digest mới đến Kubernetes. API server chấp nhận thay đổi, nhưng runner mất kết nối trước khi nhận response và job kết thúc với timeout.

Người xử lý:

1. Ghi nhận run ID, release ID, cluster và namespace.
2. Kiểm tra không có attempt khác đang triển khai cùng target.
3. Đọc Deployment và Pod template để xác định digest hiện tại.
4. Đọc ReplicaSet, Pod status, event và rollout condition.
5. Nếu digest đã được cập nhật và Pod đang tiến triển, tiếp tục theo dõi bằng lệnh status mới.
6. Nếu rollout đã hoàn tất, chạy smoke test và kiểm tra metrics; sau đó ghi checkpoint theo trạng thái đã xác minh.
7. Nếu Pod mới không Ready hoặc error rate tăng, dừng mở rộng và áp dụng runbook rollback/roll-forward.
8. Nếu digest chưa thay đổi và không có operation nào đang chạy, xác định request trước có tới API server không rồi mới retry cùng release intent.

Người xử lý không tạo Deployment thứ hai và không xóa Pod chỉ để làm pipeline chạy lại. Hệ thống đích vẫn là nơi cần đọc để quyết định thao tác tiếp theo.

## 21. Ví dụ: migration bị timeout khi đang chờ khóa

Một migration cần thêm index vào bảng orders. Pipeline chờ mười phút rồi timeout. Trước khi retry, người vận hành kiểm tra session và thấy DDL đang chờ metadata/table lock do transaction dài.

Quy trình xử lý:

1. Xác định transaction đang giữ lock và chủ sở hữu.
2. Đánh giá transaction có thuộc request nghiệp vụ đang hoạt động không.
3. Kiểm tra tác động của việc chờ lên latency và connection pool.
4. Nếu có thể, yêu cầu ứng dụng kết thúc transaction theo quy trình; không kill session tùy tiện.
5. Kiểm tra DDL còn chờ hay đã được hủy khi client timeout.
6. Đọc schema và index catalog để xác định trạng thái thực tế.
7. Chỉ chạy lại khi đã xác nhận thao tác cũ không còn hoạt động và điều kiện lock đã được xử lý.

Nếu index đã được tạo nhưng pipeline chưa ghi nhận thành công, cần kiểm tra định nghĩa và trạng thái index trước khi chạy lại. Với một số engine, thao tác tạo index concurrent có thể để lại index invalid sau khi thất bại; cần xử lý theo tài liệu và runbook của engine.

## 22. Ghi nhận và truyền đạt trong incident

Khi nhiều nhóm cùng xử lý, thông tin cần được ghi theo một timeline chung:

- Thời điểm thay đổi bắt đầu và release ID.
- Pipeline run, step, attempt và runner identity.
- Thời điểm timeout hoặc mất kết nối.
- Trạng thái target trước và sau khi kiểm tra.
- Các operation ID, resource version hoặc migration version.
- Người thực hiện thao tác điều tra hoặc phục hồi.
- Quyết định chờ, retry, abort, rollback hay roll-forward và lý do.
- Kết quả smoke test, metrics và xác minh nghiệp vụ.

Thông báo incident nên nói rõ điều gì đã biết, điều gì chưa xác định và hành động tiếp theo. Tránh kết luận “deploy thất bại, không có thay đổi” chỉ từ log của runner nếu chưa đọc trạng thái target.

## 23. Phòng ngừa sự cố lặp lại

Sau khi dịch vụ ổn định, nhóm cần tìm nguyên nhân và cập nhật hệ thống:

- Điều chỉnh timeout theo thời gian thực tế của từng lớp.
- Thêm operation ID, idempotency key và checkpoint.
- Cải thiện trạng thái progress và heartbeat của workflow.
- Thêm cảnh báo cho lock wait, rollout stalled và controller failure.
- Giới hạn concurrency trên cùng target.
- Cải thiện retry policy, backoff và jitter.
- Tách bước apply khỏi bước chờ và hậu kiểm nếu phù hợp.
- Bổ sung runbook đọc trạng thái target sau timeout.
- Thử nghiệm runner crash, network partition và mất response sau khi target đã commit.
- Rà soát quyền, credential và network path của runner.

Không nên chỉ tăng thời gian timeout để làm pipeline xanh trở lại. Cần chứng minh thay đổi đã hội tụ và người dùng không còn bị ảnh hưởng.

## 24. Checklist xử lý thay đổi bị treo, mất kết nối hoặc timeout

Khi một lần triển khai không hoàn tất như dự kiến, nhóm có thể rà soát:

- [ ] Đã ghi workflow run ID, step, attempt, release ID và target.
- [ ] Đã phân biệt workflow state với target state.
- [ ] Đã xác định kết quả là chưa thực hiện, đang chạy, đã hoàn tất hay không xác định.
- [ ] Đã kiểm tra không có runner hoặc pipeline khác cùng thay đổi target.
- [ ] Đã đọc trạng thái resource, operation, migration hoặc routing từ hệ thống đích.
- [ ] Đã xác định timeout ở lớp connect, request, operation, step, job hay progress deadline.
- [ ] Đã kiểm tra network, authorization, capacity, dependency và lock wait.
- [ ] Không retry side effect khi chưa reconcile kết quả lần trước.
- [ ] Không xóa lock state hoặc kill session khi chưa xác minh owner và tác động.
- [ ] Retry có giới hạn, backoff, jitter và dùng cùng operation identity.
- [ ] Checkpoint chỉ được cập nhật sau khi hậu điều kiện có bằng chứng.
- [ ] Đã chọn chờ, tiếp tục, abort, rollback hoặc roll-forward theo tiêu chí rõ.
- [ ] Đã chạy smoke test và kiểm tra metrics nghiệp vụ sau khi phục hồi.
- [ ] Timeline, quyết định và kết quả được ghi vào incident.
- [ ] Runbook hoặc pipeline được cải thiện để tránh lặp lại nguyên nhân.

Khi một thay đổi bị treo, mất kết nối hoặc hết thời gian theo dõi, trạng thái job không đủ để kết luận điều gì đã xảy ra ở môi trường đích. Người xử lý cần đọc trạng thái thực tế, xác định bước đã tạo tác động, kiểm tra thao tác cạnh tranh và chỉ retry khi kết quả đã rõ hoặc có cơ chế chống trùng. Kết hợp deadline theo từng lớp, checkpoint, idempotency và runbook xác minh giúp phục hồi có kiểm soát mà không biến một lần timeout thành sự cố triển khai thứ hai.
