# Quản lý số bản sao cũ và mới cùng tồn tại trong giai đoạn chuyển tiếp

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, cập nhật ứng dụng trên cluster thường diễn ra theo từng phần. Khi một Deployment rolling update, Pod phiên bản mới được tạo trong khi một số Pod phiên bản cũ vẫn đang chạy. Trong giai đoạn này, cả hai phiên bản có thể cùng nhận request, đọc/ghi cùng database, xử lý cùng message queue hoặc giao tiếp với các service khác.

Việc hai phiên bản cùng tồn tại là trạng thái chuyển tiếp cần được thiết kế trước. Phiên bản mới phải tương thích với dữ liệu và giao thức mà phiên bản cũ đang sử dụng; phiên bản cũ cũng phải chịu được những thay đổi mà phiên bản mới đã đưa vào. Nếu không, rollout có thể tạo lỗi dù từng Pod đều Running và Ready. Một chiến lược an toàn cần phối hợp thứ tự triển khai, tương thích API/schema, traffic shifting, graceful shutdown, quan sát và khả năng rollback.

## 1. Vì sao phiên bản cũ và mới cùng tồn tại?

Deployment thường cập nhật Pod theo từng bước thay vì dừng toàn bộ ứng dụng rồi khởi động lại. Với RollingUpdate, controller có thể tạo Pod mới trước, chờ Pod mới Ready, sau đó giảm Pod cũ. Trong một khoảng thời gian, ReplicaSet cũ và ReplicaSet mới cùng có Pod.

Việc overlap giúp duy trì capacity và giảm downtime, nhưng tạo ra version skew: các instance trong cùng một dịch vụ không chạy cùng phiên bản. Trong khoảng này:

- Client có thể gửi hai request liên tiếp tới hai phiên bản khác nhau.
- Pod mới có thể đọc dữ liệu do Pod cũ ghi và ngược lại.
- Consumer cũ có thể đọc message do producer mới phát ra.
- Job hoặc worker dài hạn có thể tiếp tục chạy bằng image cũ trong khi API đã lên image mới.
- Connection, session hoặc stream có thể được tạo bởi phiên bản cũ và tồn tại sau khi Pod mới đã nhận traffic.

Vì vậy, Pod mới đã Ready chưa đủ để kết luận toàn bộ hệ thống đã cập nhật xong. Cần xác minh tương thích ở mọi ranh giới giao tiếp và dữ liệu.

## 2. Các kiểu triển khai có giai đoạn overlap

| Chiến lược | Cách chuyển traffic | Đặc điểm khi cũ và mới cùng tồn tại |
|---|---|---|
| Rolling update | Deployment thay Pod theo từng đợt; Service tiếp tục chọn endpoint Ready | Hai ReplicaSet có thể cùng phục vụ traffic trong thời gian rollout |
| Blue-green | Chuẩn bị môi trường mới song song, sau đó chuyển selector hoặc routing sang môi trường mới | Có thể chạy hai nhóm độc lập; traffic chuyển theo một lần hoặc theo bước |
| Canary | Gửi một phần traffic tới phiên bản mới, sau đó tăng dần tỷ lệ | Hai phiên bản cùng nhận traffic có chủ đích để đánh giá hành vi |
| Recreate | Dừng Pod cũ rồi tạo Pod mới | Giảm thời gian overlap, nhưng có thể gây downtime; không giải quyết tự động tương thích dữ liệu |

Rolling update là chiến lược mặc định phổ biến của Deployment. Blue-green và canary thường cần cấu hình Service, Ingress/Gateway, service mesh hoặc controller triển khai bổ sung. Kubernetes Service cơ bản chọn endpoint theo selector và không cung cấp weighted traffic split theo tỷ lệ phần trăm. Muốn chia 5%, 10% hay 50% traffic cần cơ chế routing hỗ trợ.

## 3. Điều kiện để hai phiên bản có thể cùng hoạt động

Trước khi rollout, hãy lập danh sách các hợp đồng mà phiên bản cũ và mới cùng sử dụng:

- **HTTP/gRPC API:** tên field, kiểu dữ liệu, mã lỗi, semantics và hành vi mặc định.
- **Database schema:** bảng, cột, index, constraint, kiểu dữ liệu và stored procedure.
- **Message schema:** topic, queue, event name, field và serialization format.
- **Cache:** key format, value structure, TTL và cách invalidation.
- **Session/state:** cookie, token, session record, distributed lock và workflow đang chạy.
- **File/object storage:** tên file, format, metadata và cách đọc/ghi.
- **Configuration/secrets:** tên biến, đường dẫn file, credential và quyền truy cập.
- **Background jobs:** lịch chạy, idempotency, leader election và khả năng chạy đồng thời.

Hai phiên bản tương thích khi mỗi phiên bản có thể xử lý đúng dữ liệu và thông điệp mà phiên bản còn lại tạo ra trong khoảng overlap. Không nên chỉ kiểm tra việc container khởi động; cần kiểm thử giao tiếp theo cả hai chiều và trạng thái dữ liệu sau khi trộn phiên bản.

## 4. Tương thích ngược và tương thích xuôi

**Backward compatibility (tương thích ngược)** trong rollout thường có nghĩa phiên bản mới vẫn đọc/hiểu dữ liệu hoặc request theo định dạng cũ. Ví dụ, API mới vẫn chấp nhận field cũ trong request.

**Forward compatibility (tương thích xuôi)** có nghĩa phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu mới mà nó chưa biết. Ví dụ, phiên bản cũ bỏ qua một field tùy chọn mới trong JSON thay vì từ chối toàn bộ message.

Trong giai đoạn overlap, cần kiểm tra cả hai chiều:

| Thành phần | Điều cần bảo đảm |
|---|---|
| Client cũ → API mới | API mới vẫn hiểu request cũ hoặc client được nâng cấp trước |
| Client mới → API cũ | Client mới không gửi field/operation mà API cũ không hiểu trong lúc còn endpoint cũ |
| App cũ ↔ database mới | Schema mới vẫn giữ cấu trúc cũ mà app cũ cần |
| App mới ↔ database cũ | App mới chưa phụ thuộc cột/index/constraint chưa được triển khai |
| Producer mới → consumer cũ | Message mới vẫn đọc được bởi consumer cũ hoặc consumer được nâng cấp trước |
| Producer cũ → consumer mới | Consumer mới vẫn xử lý event cũ đang còn trong queue |

Một nguyên tắc thực tế là triển khai thay đổi theo hướng additive trước: thêm field hoặc endpoint tùy chọn, giữ hành vi cũ trong giai đoạn chuyển tiếp, rồi chỉ xóa cấu trúc cũ sau khi xác nhận mọi consumer đã chuyển đổi.

## 5. Database migration theo mô hình expand-contract

Database là nơi thường gây lỗi nghiêm trọng khi phiên bản cũ và mới cùng tồn tại. Nếu phiên bản mới đổi tên cột hoặc xóa cột ngay khi rollout bắt đầu, Pod cũ có thể tiếp tục truy vấn cột đã bị xóa và lỗi.

Mô hình expand-contract chia thay đổi schema thành các bước nhỏ:

1. **Expand:** thêm cấu trúc mới mà không phá cấu trúc cũ.
2. **Deploy compatible code:** phiên bản ứng dụng mới có thể đọc/ghi theo cách tương thích với cả schema cũ và mới.
3. **Migrate data:** backfill dữ liệu cũ sang cấu trúc mới, kiểm tra tính đầy đủ.
4. **Switch usage:** chuyển ứng dụng sang đọc/ghi cấu trúc mới.
5. **Verify:** xác nhận không còn phiên bản cũ hoặc consumer nào phụ thuộc cấu trúc cũ.
6. **Contract:** xóa cột, index, bảng hoặc đường xử lý cũ trong một lần phát hành sau.

Ví dụ cần đổi cột customer_name thành display_name. Không nên rename hoặc drop customer_name ngay trong cùng đợt phát hành ứng dụng mới.

~~~~sql
-- Giai đoạn expand: thêm cột mới, giữ cột cũ
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);

-- Backfill theo lô trong migration/job có kiểm soát
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
~~~~

Ứng dụng mới có thể tạm thời ghi cả hai cột trong khi các phiên bản cũ chỉ ghi customer_name. Cần bảo đảm thứ tự ghi và cơ chế đồng bộ không tạo giá trị lệch. Một lựa chọn là trigger hoặc job backfill có kiểm soát; lựa chọn khác là triển khai một phiên bản trung gian dual-write. Sau khi tất cả writer cũ đã được loại bỏ và dữ liệu đã đồng bộ, ứng dụng chuyển sang display_name; việc drop customer_name diễn ra ở một lần phát hành riêng.

Dual-write có rủi ro ghi thành công một cột nhưng thất bại ở cột còn lại, hoặc hai writer ghi giá trị theo thứ tự khác nhau. Cần xác định nguồn dữ liệu chuẩn, transaction boundary, cách reconcile và metric phát hiện lệch dữ liệu. Không dùng dual-write nếu chưa có cách xử lý lỗi một phần.

## 6. Thứ tự triển khai migration và ứng dụng

Một thứ tự thường an toàn cho thay đổi schema là:

| Giai đoạn | Database | Ứng dụng |
|---|---|---|
| 1. Chuẩn bị | Thêm cấu trúc mới, giữ cấu trúc cũ | Phiên bản cũ tiếp tục hoạt động |
| 2. Phát hành tương thích | Schema cũ và mới cùng tồn tại | Phiên bản mới hiểu cả hai |
| 3. Backfill | Đồng bộ dữ liệu sang cấu trúc mới | Code có thể dual-read hoặc dual-write theo kế hoạch |
| 4. Chuyển sử dụng | Kiểm tra dữ liệu mới đầy đủ | Phiên bản mới chuyển sang cấu trúc mới |
| 5. Loại bỏ consumer cũ | Giữ schema cũ thêm một khoảng an toàn | Không còn Pod/job/worker cũ dùng cấu trúc cũ |
| 6. Contract | Xóa cấu trúc cũ | Phiên bản mới chỉ dùng cấu trúc mới |

Migration cần có khả năng chạy lại an toàn hoặc có cơ chế ghi nhận tiến độ. Tránh chạy migration phá hủy dữ liệu trong startup của mọi Pod vì nhiều replica có thể cùng chạy migration đồng thời. Nên dùng migration job hoặc pipeline có kiểm soát, có lock và quan sát trạng thái rõ ràng.

## 7. API và message contract trong giai đoạn overlap

Với REST/JSON, thêm field tùy chọn thường ít rủi ro hơn xóa hoặc đổi kiểu field đang dùng. Client cũ có thể bỏ qua field mới; API mới có thể tiếp tục chấp nhận field cũ trong thời gian chuyển đổi.

Ví dụ response cũ:

~~~~json
{
  "id": "ord-123",
  "customer_name": "An"
}
~~~~

Response mới có thể thêm field mà không xóa field cũ ngay:

~~~~json
{
  "id": "ord-123",
  "customer_name": "An",
  "display_name": "An"
}
~~~~

Chỉ loại customer_name sau khi mọi client đã chuyển sang display_name và không còn consumer cũ. Với gRPC/protobuf, cần tuân thủ quy tắc tương thích field number, reserve field number/name đã xóa và tránh tái sử dụng field number. Với event-driven architecture, consumer mới nên xử lý event cũ còn tồn đọng trong queue; producer mới chỉ phát schema mới sau khi consumer đã sẵn sàng.

Một chiến lược an toàn cho producer/consumer thường là nâng cấp consumer trước, sau đó nâng cấp producer. Nếu consumer mới hiểu cả schema cũ và mới, message cũ trong queue vẫn được xử lý trong khi producer bắt đầu phát schema mới.

## 8. Rolling update với maxSurge và maxUnavailable

Deployment RollingUpdate cho phép kiểm soát số Pod mới được tạo thêm và số Pod có thể tạm thời không khả dụng:

- maxSurge: số Pod vượt số replica mong muốn được phép tồn tại trong rollout.
- maxUnavailable: số Pod tối đa có thể không Available trong quá trình rollout.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: ghcr.io/example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
~~~~

Với bốn replica, maxSurge bằng một cho phép tối đa một Pod vượt desired trong quá trình update; maxUnavailable bằng không yêu cầu Deployment giữ đủ số Pod Available theo quy tắc rollout. Cấu hình này cần capacity cho Pod surge. Nếu node không đủ CPU/memory hoặc quota, Pod mới có thể Pending và rollout không tiến triển.

maxUnavailable và maxSurge có thể là số nguyên hoặc phần trăm. Khi dùng phần trăm, Kubernetes làm tròn theo quy tắc của từng trường: maxSurge làm tròn lên và maxUnavailable làm tròn xuống. Với số replica nhỏ, hãy tính rõ số Pod thực tế thay vì chỉ đọc phần trăm.

## 9. Readiness quyết định khi nào phiên bản mới nhận traffic

Pod mới không nên được đưa vào Service chỉ vì container process đã mở port. Readiness cần kiểm tra điều kiện để phục vụ request thật: cấu hình đã nạp, connection pool sẵn sàng, schema tương thích và ứng dụng không ở chế độ drain.

Khi readiness thành công, endpoint của Pod có thể được đưa vào EndpointSlice ở trạng thái phù hợp. Service/Ingress/Gateway sau đó có thể gửi request mới tới Pod. Khi Pod cũ bị đánh dấu terminating hoặc NotReady, endpoint được cập nhật để ngừng nhận traffic thông thường; tuy nhiên connection đang mở có thể vẫn tồn tại trong một khoảng thời gian.

Readiness nên phản ánh khả năng phục vụ của phiên bản mới, không chỉ việc database có kết nối được. Nếu ứng dụng mới yêu cầu một cột schema chưa được migration, readiness có thể thất bại và rollout dừng lại. Đây là tín hiệu hữu ích để phát hiện thứ tự triển khai sai trước khi loại bỏ phiên bản cũ.

Không nên để readiness của phiên bản cũ thất bại chỉ vì schema mới đã được thêm. Schema expand cần giữ tương thích với phiên bản cũ cho tới khi rollout hoàn tất.

## 10. Graceful shutdown và drain phiên bản cũ

Khi Deployment scale down Pod cũ, Pod chuyển sang Terminating. Ứng dụng cần dừng nhận request mới, hoàn tất request/transaction đang chạy và đóng kết nối trước khi termination grace period hết.

Quy trình shutdown thường gồm:

1. Nhận tín hiệu kết thúc hoặc bắt đầu drain.
2. Đánh dấu readiness false để ngừng nhận traffic mới.
3. Ngừng nhận job/message mới hoặc dừng consumer fetch.
4. Chờ request, transaction và stream hiện tại hoàn tất trong giới hạn cho phép.
5. Commit/ack message đã xử lý; để message chưa xử lý được retry.
6. Đóng connection pool, client và listener.
7. Thoát trước khi hết terminationGracePeriodSeconds.

Ví dụ cấu hình:

~~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
~~~~

Endpoint /internal/drain là logic do ứng dụng cung cấp. Nó có thể bật chế độ drain, làm readiness trả false và từ chối công việc mới. Cần phối hợp thời gian preStop, propagation EndpointSlice, connection draining của proxy và thời gian SIGTERM. Nếu preStop chiếm gần hết grace period, ứng dụng còn ít thời gian để hoàn tất shutdown.

Không thể chuyển một TCP connection hoặc WebSocket đang mở từ Pod cũ sang Pod mới. Client cần reconnect; ứng dụng phải lưu trạng thái phiên bên ngoài Pod hoặc cung cấp cursor/resume token nếu cần tiếp tục stream.

## 11. Blue-green: hai nhóm workload độc lập

Blue-green tạo hai môi trường cùng chạy:

- Blue là phiên bản hiện tại đang nhận traffic.
- Green là phiên bản mới được triển khai và kiểm tra trước khi chuyển traffic.

Có thể dùng hai Deployment với label khác nhau và một Service chọn nhóm đang active. Ví dụ:

~~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: storefront
spec:
  selector:
    app: storefront
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~~

Deployment blue và green cần có label tương ứng. Khi green đã qua kiểm thử, có thể cập nhật selector Service sang track: green. Thao tác chuyển selector là chuyển traffic theo endpoint mới sau khi control plane và data plane hội tụ; không phải chuyển đổi tức thời mọi connection đang mở. Một số request có thể còn tới backend cũ trong thời gian propagation/drain.

Blue-green cần capacity để chạy song song hai nhóm và phải quản lý schema tương thích với cả hai. Nếu database dùng chung, green không được thực hiện migration phá hủy khiến blue không thể tiếp tục hoạt động trong thời gian rollback.

## 12. Canary: tăng dần traffic tới phiên bản mới

Canary đưa một phần nhỏ traffic tới phiên bản mới trước khi mở rộng. Một trình tự minh họa:

1. Triển khai một hoặc một tỷ lệ nhỏ Pod mới.
2. Chỉ định routing để một phần request tới canary.
3. Theo dõi error rate, latency, saturation và metric nghiệp vụ.
4. Tăng tỷ lệ traffic theo các bước, ví dụ 5%, 10%, 25%, 50%, rồi 100%.
5. Dừng hoặc rollback nếu metric vượt ngưỡng.

Kubernetes Service mặc định không có trường weight để phân chia tỷ lệ traffic giữa hai nhóm Pod. Canary thường cần Ingress/Gateway controller, service mesh hoặc progressive delivery controller hỗ trợ weighted routing. Cấu hình cụ thể phụ thuộc implementation.

Canary cần phân nhóm metric theo version/track để so sánh. Nếu chỉ nhìn error rate tổng, lỗi ở 5% traffic có thể bị che bởi 95% traffic ổn định của phiên bản cũ. Cần kiểm tra cả metric tổng và metric riêng từng phiên bản.

## 13. Feature flag giúp tách deploy khỏi release

Deploy là đưa code mới lên môi trường; release là bật chức năng mới cho người dùng. Feature flag cho phép triển khai code trong khi giữ chức năng mới tắt hoặc chỉ bật cho một nhóm nhỏ.

Trong giai đoạn overlap:

- Code mới có thể chạy nhưng feature flag vẫn tắt.
- Chỉ bật cho internal user hoặc một nhóm canary.
- Tăng dần phạm vi sau khi metric ổn định.
- Tắt flag nhanh khi có lỗi mà không cần rebuild image.

Feature flag cần có owner, thời hạn dọn dẹp và trạng thái mặc định an toàn. Flag cũ không được dọn có thể tạo nhiều nhánh code khó kiểm thử. Không dùng flag để che một schema migration không tương thích hoặc để cho hai phiên bản ghi dữ liệu theo quy tắc xung đột.

## 14. Rollback khi hai phiên bản cùng tồn tại

Rollback ứng dụng không luôn đồng nghĩa khôi phục toàn bộ hệ thống. Nếu phiên bản mới đã ghi dữ liệu theo format mới, phiên bản cũ có thể không đọc được. Nếu migration đã xóa cột cũ, rollback binary có thể khiến ứng dụng lỗi.

Trước khi rollout, xác định:

- Phiên bản cũ có tương thích với schema sau bước expand không?
- Phiên bản mới có thể chạy với dữ liệu do phiên bản cũ ghi không?
- Feature flag có thể tắt mà không làm mất dữ liệu không?
- Có thể chuyển traffic về nhóm blue hoặc ReplicaSet cũ không?
- Có migration nào không thể đảo ngược không?
- Nếu dữ liệu đã đổi format, có kế hoạch forward-fix hoặc restore không?

Ưu tiên migration additive và backward-compatible để rollback binary vẫn an toàn. Nếu đã thực hiện contract migration, thường không thể rollback đơn giản về image cũ; có thể cần phát hành bản sửa mới tương thích với schema hiện tại hoặc phục hồi dữ liệu theo quy trình riêng.

## 15. Các lệnh theo dõi rollout

~~~~bash
# Xem tiến độ Deployment
kubectl rollout status deployment/orders-api -n shop

# Xem lịch sử revision
kubectl rollout history deployment/orders-api -n shop

# Xem ReplicaSet cũ và mới
kubectl get replicasets -n shop -l app=orders-api

# Xem Pod, version label và node
kubectl get pods -n shop -l app=orders-api --show-labels -o wide

# Tạm dừng rollout nếu Deployment còn đang tiến triển
kubectl rollout pause deployment/orders-api -n shop

# Tiếp tục rollout
kubectl rollout resume deployment/orders-api -n shop

# Quay về revision trước nếu rollback còn an toàn
kubectl rollout undo deployment/orders-api -n shop

# Xem điều kiện và nguyên nhân rollout chậm
kubectl describe deployment orders-api -n shop

# Xem endpoint đang được Service công bố
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders-api -o yaml
~~~~

rollout pause/resume điều khiển tiến trình Deployment rollout, không đóng băng toàn bộ ứng dụng hoặc mọi thay đổi từ controller khác. rollout undo thay Pod template về revision trước; nó không tự hoàn tác database migration, message đã phát, file đã ghi hoặc side effect bên ngoài. Chỉ rollback sau khi xác nhận tương thích dữ liệu và trạng thái nghiệp vụ.

## 16. Quan sát phiên bản cũ và mới

Trong thời gian overlap, cần theo dõi theo version, không chỉ theo tên Deployment:

| Tín hiệu | Câu hỏi |
|---|---|
| Request rate theo version | Traffic có được phân phối đúng tỷ lệ dự kiến? |
| Error rate theo version | Phiên bản mới có lỗi nhiều hơn phiên bản cũ? |
| p95/p99 latency theo version | Phiên bản mới có chậm hơn hoặc gây tail latency? |
| Ready/available replicas theo ReplicaSet | Đủ Pod mới sẵn sàng và ổn định chưa? |
| Database connection/user/version | Pod cũ còn dùng principal hoặc schema cũ không? |
| Query error/schema error | Có consumer nào dùng field/table đã thay đổi sai thứ tự? |
| Message lag và deserialization error | Consumer cũ/mới có đọc được message của nhau? |
| Active connections/streams | Còn connection nào gắn với Pod cũ? |
| Job/worker version | Có tác vụ dài hoặc CronJob còn chạy image cũ? |
| Business outcome | Tỷ lệ thanh toán, đơn hàng hoặc tác vụ hoàn tất có thay đổi? |

Nên gắn version, build ID hoặc deployment track vào metric và trace. Không đưa thông tin nhạy cảm vào label. Cần xác định ngưỡng dừng canary trước khi phát hành, ví dụ tỷ lệ lỗi hoặc p99 latency vượt ngưỡng trong một khoảng quan sát đủ lớn.

## 17. Những rủi ro khi hai phiên bản cùng ghi dữ liệu

Khi hai phiên bản cùng hoạt động, rủi ro không chỉ nằm ở việc đọc schema. Hai phiên bản có thể áp dụng quy tắc nghiệp vụ khác nhau và ghi các giá trị không nhất quán.

Ví dụ:

- Phiên bản cũ ghi trạng thái đơn hàng là paid; phiên bản mới dùng thêm trạng thái settled.
- Worker cũ xử lý lại message theo semantics at-least-once, worker mới giả định message chỉ đến một lần.
- Hai phiên bản tạo cache key theo format khác nhau và ghi đè giá trị của nhau.
- Một phiên bản ghi tiền theo đơn vị cũ, phiên bản mới theo đơn vị mới.
- Hai phiên bản cùng chạy scheduled job hoặc consumer singleton.

Trước overlap, cần xác định source of truth, quy tắc chuyển đổi, idempotency key, version field và cách xử lý dữ liệu cũ. Nếu semantics không thể tương thích, có thể cần tách luồng traffic hoặc thực hiện maintenance window thay vì cho hai phiên bản cùng ghi.

## 18. Background worker và CronJob cần kế hoạch riêng

API Pod thường được thay theo rolling update, nhưng worker có thể đang xử lý một job dài hoặc giữ lease. Khi image mới được triển khai, worker cũ có thể tiếp tục tới khi kết thúc hoặc bị shutdown. Cần:

- Dừng nhận message/job mới khi bắt đầu drain.
- Ack message sau khi xử lý thành công; message chưa hoàn tất phải được retry.
- Thiết kế handler idempotent để tránh side effect trùng.
- Giữ schema message tương thích trong suốt thời gian queue còn message cũ.
- Kiểm soát concurrency giữa worker cũ và mới.
- Dùng leader election/lease hoặc khóa phân tán nếu chỉ một worker được chạy một tác vụ singleton.

CronJob có thể tạo Job mới theo lịch trong lúc Job cũ vẫn chạy nếu concurrency policy cho phép. Forbid ngăn tạo Job mới khi Job trước còn active theo cách controller quản lý; Replace có thể thay Job đang chạy. Các policy này không tự bảo đảm hai phiên bản không chạy đồng thời nếu Job cũ được tạo từ template trước đó hoặc có worker ngoài Kubernetes. Cần kiểm tra lịch và thời gian chạy thực tế.

## 19. StatefulSet và cập nhật tuần tự

StatefulSet thường cập nhật theo thứ tự ordinal ngược khi dùng RollingUpdate mặc định, và chờ Pod trước đó Ready trước khi tiếp tục Pod tiếp theo. Cách này hữu ích cho ứng dụng stateful nhưng có thể kéo dài rollout nếu một member không Ready.

Các điểm cần chú ý:

- Pod có identity ổn định theo ordinal; Pod mới có UID mới nhưng có thể dùng lại tên.
- Mỗi replica có thể gắn PVC riêng; schema hoặc data format trên volume phải tương thích với phiên bản cũ/mới.
- Database membership, replication protocol và quorum phải được ứng dụng/operator quản lý.
- Không nên cập nhật đồng thời mọi member nếu database yêu cầu duy trì quorum.
- partition trong StatefulSet rolling update có thể giới hạn ordinal nào được cập nhật; cần hiểu rõ thứ tự và mục đích trước khi thay đổi.

OnDelete update strategy yêu cầu người vận hành xóa Pod để StatefulSet tạo lại theo template mới; nó cho phép kiểm soát thứ tự thủ công nhưng cần quy trình theo dõi chặt chẽ.

## 20. PDB không thay thế chiến lược rollout

PodDisruptionBudget giới hạn voluntary disruptions thông qua Eviction API, chẳng hạn thao tác drain node. PDB không phải công cụ điều khiển thứ tự rolling update của Deployment và không thay thế maxSurge/maxUnavailable.

Deployment rolling update được kiểm soát bởi strategy của Deployment. PDB chủ yếu áp dụng cho voluntary eviction; nó không ngăn node crash, liveness restart hoặc mọi thao tác xóa Pod. Cần thiết kế PDB và rollout strategy cùng mục tiêu availability nhưng hiểu đúng phạm vi của từng cơ chế.

## 21. Checklist trước khi bắt đầu rollout

- Có xác định chính xác image/tag và build ID của phiên bản mới không?
- Hai phiên bản có tương thích API và protocol trong thời gian overlap không?
- Schema migration đã theo expand-contract và chưa xóa cấu trúc cũ quá sớm chưa?
- Producer/consumer có đọc được message của phiên bản còn lại không?
- Cache key, session, token và file format có tương thích không?
- Job/worker dài hạn và CronJob đã có kế hoạch drain/version riêng chưa?
- Readiness kiểm tra đúng khả năng phục vụ của phiên bản mới chưa?
- maxSurge/maxUnavailable có phù hợp capacity và SLO không?
- Có đủ resource quota, node capacity và storage cho Pod mới cùng Pod cũ không?
- Có metric theo version và ngưỡng dừng/rollback đã định trước không?
- Rollback binary có an toàn với dữ liệu mà phiên bản mới đã ghi không?
- Có điều kiện rõ ràng để xác nhận không còn consumer cũ trước khi contract schema không?

## 22. Tình huống thực tế: đổi schema trong khi API vẫn phục vụ

Một hệ thống đơn hàng có bốn Pod API phiên bản 2.3.0. Nhóm cần chuyển từ cột customer_name sang display_name mà không dừng dịch vụ.

Đầu tiên, DBA thêm display_name và giữ customer_name. Một phiên bản trung gian 2.4.0 được triển khai; code vẫn đọc được cột cũ và mới, ghi theo chiến lược tương thích đã chọn. Rolling update tạo Pod 2.4.0 trong khi Pod 2.3.0 vẫn phục vụ. Vì schema cũ còn nguyên, Pod cũ không bị lỗi.

Sau khi toàn bộ API Pod chuyển sang 2.4.0, nhóm backfill và đối chiếu dữ liệu. Worker, CronJob và consumer cũ cũng được kiểm tra. Phiên bản 2.5.0 chuyển sang đọc display_name làm nguồn chính nhưng vẫn giữ fallback trong giai đoạn an toàn. Khi metric xác nhận không còn truy vấn hoặc writer nào dùng customer_name, nhóm mới triển khai migration contract để xóa cột cũ.

Nếu 2.4.0 có lỗi, có thể rollback binary về 2.3.0 vì schema cũ vẫn còn. Nếu đã xóa customer_name, rollback về 2.3.0 có thể thất bại; khi đó cần forward-fix hoặc phục hồi schema/data theo kế hoạch.

## 23. Những điểm cần nắm vững

- Rolling update tạo overlap giữa Pod cũ và mới để duy trì capacity; cả hai phiên bản có thể cùng nhận traffic và truy cập dữ liệu.
- Overlap tạo version skew; phải kiểm tra tương thích API, schema, message, cache, session, file và background job.
- Expand-contract thêm cấu trúc mới trước, chuyển code và dữ liệu, rồi chỉ xóa cấu trúc cũ sau khi không còn consumer cũ.
- Readiness quyết định Pod mới có thể nhận traffic; graceful shutdown giúp Pod cũ ngừng nhận việc mới và drain công việc đang chạy.
- maxSurge và maxUnavailable kiểm soát số Pod mới/cũ trong rolling update; cần capacity cho surge.
- Blue-green chạy hai nhóm song song và chuyển routing; canary tăng dần traffic để đánh giá phiên bản mới.
- Kubernetes Service cơ bản không tự chia weighted traffic; cần Gateway, Ingress controller hoặc service mesh hỗ trợ.
- Rollback Deployment không tự hoàn tác database migration, message đã phát hoặc side effect bên ngoài.
- Worker, CronJob, stream và StatefulSet cần quy trình overlap riêng; không chỉ cập nhật API Deployment.
- Chỉ contract schema và thu hồi đường tương thích cũ sau khi xác minh mọi Pod, worker, job và consumer đã chuyển đổi.

Khi quản lý có chủ đích giai đoạn số bản sao cũ và mới cùng tồn tại, người vận hành có thể cập nhật từng phần mà vẫn giữ dịch vụ hoạt động, hạn chế lỗi tương thích và duy trì đường rollback an toàn.
