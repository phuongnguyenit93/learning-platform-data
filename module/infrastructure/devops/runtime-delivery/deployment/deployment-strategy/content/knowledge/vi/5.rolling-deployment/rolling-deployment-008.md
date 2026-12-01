# Xử lý một lô thất bại mà không làm lan rộng ảnh hưởng

> **Phạm vi bài học:** Triển khai cuốn chiếu (Rolling Update) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn nhận diện một nhóm Pod mới bị lỗi, dừng tiến trình mở rộng, giữ năng lực của phiên bản ổn định, cô lập lưu lượng bị ảnh hưởng, điều tra nguyên nhân và phục hồi an toàn trên Kubernetes. Trọng tâm là kiểm soát phạm vi sự cố trước khi quyết định rollback hoặc tiếp tục phát hành.

## 1. Vì sao một lô lỗi có thể lan rộng?

Rolling Update thay thế Pod theo từng đợt trong khi phiên bản cũ và mới có thể cùng tồn tại. Mục tiêu là giữ dịch vụ hoạt động trong quá trình phát hành. Tuy nhiên, nếu nhóm Pod mới có lỗi, việc tiếp tục tạo thêm Pod cùng phiên bản có thể làm tăng số request lỗi, giảm năng lực phục vụ hoặc gây áp lực lên dependency dùng chung.

Ví dụ dịch vụ checkout có 10 replica v1. Nhóm phát hành v2 với cấu hình cho phép tạo thêm tối đa 2 Pod và giảm tối đa 1 Pod cũ không khả dụng:

~~~text
Trước rollout:
  v1: [1][2][3][4][5][6][7][8][9][10]   10 Pod khỏe

Bắt đầu rollout:
  v1: [1][2][3][4][5][6][7][8][9][10]
  v2: [A][B]                              tối đa 2 Pod surge

Nếu A không Ready:
  v1: [1][2][3][4][5][6][7][8][9][10]
  v2: [A lỗi][B khởi động]

Nếu rollout tiếp tục mà không kiểm soát:
  nhiều Pod v2 có cùng lỗi có thể được tạo thêm,
  traffic hoặc tài nguyên bị ảnh hưởng trên phạm vi lớn hơn.
~~~

Kubernetes Deployment có cơ chế giới hạn số Pod surge và số Pod unavailable, nhưng các giới hạn đó không tự phát hiện mọi lỗi nghiệp vụ. Một Pod có thể báo Ready nhưng vẫn tính sai giá, trả dữ liệu sai hoặc gọi downstream với payload không hợp lệ. Nếu Service chọn cả Pod v1 và v2, request có thể được gửi đến mọi Pod Ready phù hợp selector.

Vì vậy, khi phát hiện một lô thất bại, cần trả lời bốn câu hỏi:

1. **Lỗi nằm ở đâu?** Pod chưa khởi động, readiness thất bại, ứng dụng lỗi sau khi Ready, cấu hình sai hay dependency có vấn đề?
2. **Phạm vi đã đến đâu?** Bao nhiêu Pod mới đã được tạo, bao nhiêu Pod cũ đã bị thu hồi, request nào đã đến phiên bản lỗi?
3. **Có thể ngăn lan rộng bằng cách nào?** Dừng tiến độ rollout, giữ traffic ở bản cũ, loại phiên bản lỗi khỏi đường request hoặc giảm tải dependency.
4. **Phục hồi theo hướng nào?** Sửa nguyên nhân rồi tiếp tục, rollback, hoặc forward fix khi dữ liệu không cho phép quay về phiên bản cũ.

Nguyên tắc là giữ sự cố trong phạm vi nhỏ nhất có thể, bảo toàn bằng chứng và đưa dịch vụ về trạng thái có thể kiểm soát trước khi tăng thêm mức độ thay đổi.

## 2. Hiểu đúng cơ chế Rolling Update

### 2.1. Deployment thay Pod theo giới hạn nào?

Kubernetes Deployment sử dụng chiến lược \`RollingUpdate\` để tạo ReplicaSet mới và giảm dần ReplicaSet cũ. Hai tham số quan trọng là:

- **maxSurge:** số Pod có thể vượt quá số replica mong muốn trong quá trình rollout.
- **maxUnavailable:** số Pod tối đa có thể thấp hơn số replica mong muốn mà Deployment vẫn chấp nhận trong quá trình rollout.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 10
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  revisionHistoryLimit: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

Với 10 replica, cấu hình trên cho phép tối đa 12 Pod trong lúc rollout và chấp nhận tối đa 1 Pod unavailable theo giới hạn Deployment. Đây là giới hạn điều phối, không phải cam kết luôn có 9 request-serving Pod khỏe: lỗi ứng dụng, node failure, dependency hoặc readiness sai có thể làm số backend thực tế thấp hơn.

Nếu khai báo tỷ lệ phần trăm, Kubernetes làm tròn **maxSurge lên** và **maxUnavailable xuống**. Ví dụ 25% trên 10 replica tương ứng 3 Pod surge và 2 Pod unavailable.

### 2.2. Không có khái niệm "batch size" cố định trong Deployment

Khi nói "một lô", đội vận hành thường mô tả nhóm Pod được tạo hoặc thay trong một giai đoạn. Deployment điều khiển tiến độ bằng surge, availability và trạng thái ReplicaSet; nó không nhất thiết triển khai theo một số lượng batch cố định do người dùng đặt.

Số Pod mới có thể xuất hiện đồng thời chịu ảnh hưởng của:

- replicas mong muốn;
- maxSurge và maxUnavailable;
- Pod mới có được schedule, khởi động và Ready hay không;
- minReadySeconds;
- tài nguyên cluster, quota và autoscaling;
- trạng thái Pod cũ và các điều kiện tiến độ.

Do đó, khi sự cố xảy ra, cần nhìn vào số Pod/ReplicaSet thực tế thay vì giả định mỗi đợt luôn có cùng kích thước.

### 2.3. Vì sao readiness quan trọng?

Deployment chỉ xem Pod mới là Available sau khi Pod Ready và đáp ứng \`minReadySeconds\`. Pod chưa Ready không được Service đưa vào EndpointSlice như endpoint sẵn sàng thông thường. Nếu Pod mới không qua readiness, rollout có thể bị chặn khi đã sử dụng hết khả năng surge hoặc không còn điều kiện giảm Pod cũ.

Tuy nhiên, readiness chỉ tốt khi endpoint phản ánh khả năng xử lý request thực tế. Nếu \`/readyz\` luôn trả 200 dù luồng thanh toán bị lỗi, Deployment vẫn có thể xem Pod đó là Ready và traffic vẫn có thể đến.

Cần kết hợp readiness với smoke test, metric theo version, synthetic check và kiểm tra nghiệp vụ.

## 3. Phân loại dấu hiệu của lô thất bại

Không phải mọi hiện tượng bất thường đều cần rollback. Phải phân biệt lỗi khởi động, lỗi sức khỏe, lỗi nghiệp vụ và lỗi dependency để chọn biện pháp đúng.

| Dấu hiệu | Nguyên nhân có thể | Tác động cần đánh giá |
| --- | --- | --- |
| Pod Pending | Thiếu CPU/memory, quota, node selector, volume hoặc IP | Pod mới không thể khởi động, rollout đứng |
| ImagePullBackOff | Sai image/tag/digest, registry auth hoặc network | Không có container v2 |
| CrashLoopBackOff | App crash, cấu hình sai, Secret thiếu, migration lỗi | Pod liên tục restart |
| Readiness probe fail | App chưa sẵn sàng, sai path/port, dependency thiết yếu chưa kết nối | Pod không nhận traffic, rollout chậm |
| Liveness probe fail | App bị kẹt hoặc probe quá nhạy | Container restart, có thể tạo vòng lặp lỗi |
| Pod Ready nhưng 5xx tăng | Lỗi runtime, route, code path hoặc dependency | Request thật bị lỗi |
| Pod Ready nhưng latency tăng | Query chậm, CPU throttling, connection pool hoặc downstream | SLO suy giảm |
| Metric nghiệp vụ sai | Logic v2 sai, serialization hoặc dữ liệu không tương thích | Có thể gây tác động nghiêm trọng dù HTTP 200 |
| DB connection/queue lag tăng | Phiên bản mới tăng tải hoặc thay đổi cách truy cập | Ảnh hưởng cả v1 và các service khác |
| Lỗi chỉ xuất hiện ở một zone/node | Node, network, volume hoặc cấu hình vùng | Có nguy cơ tập trung sự cố theo topology |

### Phân biệt hai trường hợp đặc biệt

**Trường hợp A — Pod v2 chưa Ready:** Service thường không gửi request mới đến Pod đó. Nếu maxUnavailable và maxSurge được cấu hình hợp lý, các Pod v1 khỏe có thể tiếp tục phục vụ trong khi rollout bị chặn. Vẫn cần xác minh số endpoint thực tế và capacity.

**Trường hợp B — Pod v2 Ready nhưng xử lý sai:** Service có thể gửi request đến Pod lỗi. Pause rollout không tự loại Pod Ready khỏi Service. Cần dùng feature flag, traffic management hoặc cơ chế cô lập phiên bản để ngừng request đến nhóm Pod đó, đồng thời kiểm tra tác động dữ liệu đã phát sinh.

Sự khác biệt này quyết định cách containment. Không được mặc định rằng "pause rollout xong là người dùng không còn chạm vào bản lỗi".

## 4. Phản ứng ban đầu: dừng mở rộng và bảo toàn trạng thái

Khi có tín hiệu lô mới lỗi, thực hiện theo thứ tự sau.

### 4.1. Xác nhận và ghi nhận

- Ghi release ID, Deployment, namespace, image digest, revision và thời điểm bắt đầu.
- Xác định ReplicaSet cũ/mới, số Pod Ready/Available, số Pod restart và node/zone liên quan.
- Ghi lại traffic split, error rate, latency, queue lag và chỉ số nghiệp vụ theo version.
- Thu thập event, log, trace và thông tin probe trước khi Pod bị thay thế hoặc xóa.
- Xác định Pod v2 đã nhận request nào và có ghi dữ liệu hoặc tạo side effect không.

Không xóa Pod lỗi trước khi thu thập bằng chứng cần thiết. Xóa Pod có thể làm mất trạng thái, log cục bộ hoặc dấu hiệu crash quan trọng; ReplicaSet cũng có thể tạo Pod thay thế và lặp lại lỗi.

### 4.2. Pause rollout

Có thể tạm dừng tiến độ Deployment:

~~~bash
kubectl -n production rollout pause deployment/checkout
kubectl -n production get deployment checkout
kubectl -n production rollout status deployment/checkout
~~~

Pause giúp ngăn Deployment tiếp tục tiến hành rollout theo template đang phát hành trong khi nhóm điều tra. Các Pod hiện có vẫn chạy; request đang xử lý, health probe, autoscaling và các controller khác vẫn có thể hoạt động. Pause **không** đóng traffic, không dừng ứng dụng và không tự cô lập Pod lỗi khỏi Service.

Nếu Pod v2 đã Ready nhưng có lỗi nghiệp vụ, cần thêm bước containment traffic. Nếu Pod v2 chưa Ready và chưa có endpoint, pause thường giúp giữ nguyên nhóm Pod hiện tại để điều tra mà không tiếp tục thay thêm Pod cũ.

### 4.3. Giữ năng lực của phiên bản ổn định

- Không giảm replicas của ReplicaSet v1 khỏe bằng thao tác thủ công.
- Không tự tăng maxUnavailable để "đẩy cho xong" rollout.
- Không xóa hàng loạt Pod cũ nhằm giải phóng tài nguyên khi chưa hiểu trạng thái.
- Kiểm tra số endpoint Ready còn lại và năng lực chịu tải.
- Nếu cần giảm tải, dùng rate limit, queue backpressure hoặc biện pháp traffic control đã được kiểm thử.

Deployment controller sở hữu việc điều chỉnh ReplicaSet. Việc scale ReplicaSet con bằng tay trong lúc Deployment đang quản lý có thể bị controller điều chỉnh lại hoặc làm trạng thái khó dự đoán. Ưu tiên thay đổi ở Deployment hoặc công cụ rollout được dùng trong tổ chức.

### 4.4. Đánh giá tác động trước khi tiếp tục

Một lô lỗi có thể chưa ảnh hưởng người dùng nếu Pod chưa Ready. Ngược lại, chỉ một Pod Ready lỗi cũng có thể ảnh hưởng giao dịch quan trọng. Cần đánh giá theo request và dữ liệu, không chỉ theo số Pod.

Các câu hỏi bắt buộc:

- EndpointSlice hiện có bao nhiêu endpoint v1 và v2?
- Request có đang được route đến Pod v2 không?
- Error rate/latency thay đổi ở version nào?
- Có dữ liệu ghi sai, message phát ra hoặc tác vụ nền bị xử lý trùng không?
- Dependency dùng chung có đang bị quá tải do v2 không?
- Có thể cô lập v2 mà vẫn giữ đủ capacity v1 không?

## 5. Cô lập traffic khi Pod mới vẫn Ready

Đây là bước dễ bị bỏ sót nhất trong xử lý Rolling Update. Trong cấu hình thông thường, Service chọn Pod theo nhãn chung như \`app: checkout\`. Khi cả ReplicaSet v1 và v2 có Pod Ready cùng mang nhãn đó, cả hai nhóm đều có thể nhận traffic.

### 5.1. Vì sao pause không đủ?

~~~text
Deployment rollout paused
       |
       +---- v1 Pod Ready  ──┐
       |                    ├── Service ── Client
       +---- v2 Pod Ready  ──┘
             nhưng logic lỗi
~~~

Pause dừng tiến độ thay thế. Nó không thay đổi selector của Service và không thay đổi readiness của Pod. Nếu v2 vẫn Ready, request vẫn có thể đến v2.

### 5.2. Các phương án containment

| Phương án | Khi phù hợp | Điều kiện và rủi ro |
| --- | --- | --- |
| Tắt feature flag | Lỗi nằm trong chức năng mới và có cờ tắt độc lập | Cần xác minh flag thực sự vô hiệu hóa side effect |
| Weighted routing về stable | Có Gateway, Ingress controller, service mesh hoặc cloud LB hỗ trợ routing theo phiên bản | Phải có Service/backend tách biệt và telemetry xác nhận traffic |
| Chuyển Service selector về nhóm stable | Pod có nhãn version ổn định và nhóm stable còn đủ capacity | Chuyển selector có thể làm thay đổi toàn bộ backend; cần xác minh EndpointSlice |
| Tạm đóng route/maintenance | Lỗi nghiêm trọng, không thể cô lập an toàn | Gây gián đoạn nhưng bảo vệ dữ liệu và người dùng |
| Rate limit / circuit breaker | Dependency đang quá tải hoặc lỗi có thể giảm tải | Không thay thế rollback code nếu logic dữ liệu sai |

Không nên patch nhãn Pod tùy tiện để loại nó khỏi Service selector; ReplicaSet có thể coi Pod đó không còn khớp selector và tạo Pod thay thế, làm tình hình khó kiểm soát. Cũng không nên dựa vào việc xóa endpoint thủ công vì controller sẽ tái tạo trạng thái từ Pod và selector.

### 5.3. Ví dụ Service tách backend theo version

Nếu hệ thống đã chuẩn bị hai nhóm backend với nhãn version, có thể tách Service stable và candidate:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: production
spec:
  selector:
    app: checkout
    version: v1
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-candidate
  namespace: production
spec:
  selector:
    app: checkout
    version: v2
  ports:
    - port: 80
      targetPort: 8080
~~~

Ví dụ này đòi hỏi Pod template của hai ReplicaSet thực sự có nhãn \`version: v1\` và \`version: v2\`, cùng một lớp routing biết Service nào nhận traffic. Trong nhiều hệ thống Rolling Update đơn giản, public Service chỉ chọn \`app: checkout\`; khi đó cần chuẩn bị cơ chế routing riêng trước release mới có thể tách traffic theo version.

Không áp dụng YAML trên một cách máy móc vào Deployment hiện tại nếu selector, label hoặc Gateway chưa được thiết kế tương ứng. Thay đổi selector giữa sự cố có thể làm Service không còn endpoint và gây gián đoạn.

### 5.4. Xác minh containment

Sau khi chuyển traffic hoặc tắt feature:

~~~bash
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout-stable
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
kubectl -n production get pods -l app=checkout -o wide
~~~

Kết hợp access log, metric theo version hoặc trace để xác nhận request mới không còn đến nhóm lỗi. EndpointSlice cho biết backend được công bố, nhưng không chứng minh mọi kết nối hiện hữu đã kết thúc; cần tính cả keep-alive, streaming và connection draining.

## 6. Chẩn đoán nguyên nhân mà không làm tăng tác động

Sau khi giữ tiến độ và traffic ở trạng thái kiểm soát, điều tra theo lớp.

### 6.1. Trạng thái Deployment và ReplicaSet

~~~bash
kubectl -n production get deployment checkout -o wide
kubectl -n production describe deployment checkout
kubectl -n production get replicasets -l app=checkout
kubectl -n production rollout history deployment/checkout
kubectl -n production get pods -l app=checkout -o wide
~~~

Đối chiếu:

- desired, updated, ready, available và unavailable replicas;
- revision của ReplicaSet mới và cũ;
- image của từng ReplicaSet;
- điều kiện \`Progressing\`, \`Available\`, reason và message;
- số Pod v1 còn phục vụ;
- Pod nào thuộc node/zone đang có vấn đề.

### 6.2. Event, describe và log

~~~bash
kubectl -n production describe pod POD_NAME
kubectl -n production logs POD_NAME --all-containers=true
kubectl -n production logs POD_NAME --all-containers=true --previous
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Dùng \`--previous\` khi container đã restart và cần xem log của lần chạy trước. Tránh đưa token, password, connection string hoặc dữ liệu cá nhân vào báo cáo sự cố.

### 6.3. Kiểm tra readiness và tài nguyên

- Probe path/port có đúng với container không?
- Ứng dụng có khởi động chậm hơn ngưỡng startup không?
- CPU có bị throttling; memory có OOMKilled không?
- Pod có bị Pending vì requests vượt capacity không?
- Node có DiskPressure, MemoryPressure hoặc network issue không?
- PVC/volume mount có hoạt động không?
- Pod có bị phân bố tập trung vào một zone hoặc node không?

Nếu lỗi do thiếu capacity, rollback có thể giảm tải nếu bản v2 cần nhiều tài nguyên hơn, nhưng cũng cần kiểm tra node/cluster. Đừng chỉ tăng maxSurge; tăng surge có thể làm cluster cạn tài nguyên và khiến cả nhóm workload khác bị ảnh hưởng.

### 6.4. Kiểm tra dependency và nghiệp vụ

- DB connection pool, query latency, lock wait và error.
- Cache hit rate, eviction, serialization và key version.
- Queue lag, retry, dead-letter và message schema.
- Downstream API timeout, circuit breaker và retry storm.
- Error rate, latency và success rate theo version.
- Kết quả nghiệp vụ như thanh toán, tạo đơn, đăng nhập, xử lý message.

Nếu v2 làm tăng retry, nó có thể gây quá tải DB hoặc downstream, khiến v1 cũng bắt đầu lỗi. Khi đó sự cố không còn giới hạn ở Pod v2; cần giảm áp lực dependency và xác minh tác động chéo trước khi tiếp tục.

## 7. Quyết định: tiếp tục, giữ nguyên, sửa hay rollback?

Sau khi có bằng chứng, chọn một hướng rõ ràng. Không để rollout ở trạng thái pause vô thời hạn mà không có người chịu trách nhiệm và thời hạn xem xét.

| Quyết định | Khi nào chọn | Hành động |
| --- | --- | --- |
| **HOLD** | Chưa đủ mẫu, telemetry không đầy đủ hoặc nguyên nhân chưa rõ nhưng dịch vụ vẫn kiểm soát được | Giữ rollout và traffic split, điều tra theo thời hạn |
| **RESUME** | Nguyên nhân đã được khắc phục, bản mới đã kiểm tra lại và guardrail đạt | Resume rollout, theo dõi từng bước |
| **FORWARD FIX** | Lỗi có thể sửa an toàn trong bản mới và rollback không phù hợp hoặc không cần thiết | Cập nhật template đã sửa, kiểm tra rồi tiếp tục theo quy trình |
| **ABORT / ROLLBACK** | Bản mới gây tác động nghiêm trọng hoặc không thể khắc phục trong giới hạn | Ngừng mở rộng, đưa traffic về stable, phục hồi template |
| **MITIGATE** | Lỗi đến từ dependency hoặc hạ tầng dùng chung | Giảm tải, circuit break, phối hợp phục hồi dependency |

### HOLD

HOLD thích hợp khi cần thêm dữ liệu. Ví dụ: một Pod v2 chưa Ready do image pull chậm nhưng v1 vẫn đủ capacity; hoặc error rate tăng nhẹ nhưng số request chưa đủ kết luận. Giữ rollout, theo dõi và đặt thời hạn quyết định tiếp theo.

### RESUME

Chỉ resume khi đã có bằng chứng:

- Nguyên nhân được xác định và khắc phục.
- Image/config mới được xác minh.
- Pod mới qua startup/readiness và smoke test.
- Traffic đang ở trạng thái an toàn.
- SLI và nghiệp vụ đạt guardrail.
- Người chịu trách nhiệm phê duyệt bước tiếp theo.

### FORWARD FIX

Forward fix phù hợp khi rollback không an toàn vì schema hoặc dữ liệu đã thay đổi, hoặc lỗi có thể sửa bằng một bản code/config mới mà không tăng rủi ro. Cần cập nhật template có kiểm soát, kiểm tra tương thích và giữ nguyên traffic containment cho đến khi bản sửa đạt điều kiện.

### ABORT / ROLLBACK

Chọn khi lỗi nghiêm trọng, dữ liệu sai, bảo mật bị ảnh hưởng, hoặc không thể phục hồi trong RTO. Trước khi rollback, xác minh bản cũ có thể đọc dữ liệu và message do bản mới tạo ra.

## 8. Rollback Rolling Update có kiểm soát

### 8.1. Kiểm tra revision trước khi rollback

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production rollout history deployment/checkout --revision=REVISION
~~~

Xác nhận revision đích là phiên bản đã biết tốt, đúng image/config và tương thích schema hiện tại.

### 8.2. Resume và rollback khi Deployment đang paused

Một Deployment đang paused không thể thực hiện thao tác rollback bằng \`kubectl rollout undo\` trong trạng thái pause. Cần tránh để controller tiếp tục rollout lỗi ngoài ý muốn.

Một cách kiểm soát là cập nhật Pod template về manifest đã biết tốt trong lúc Deployment vẫn paused, sau đó resume để controller tiến hành rollout theo template tốt:

~~~bash
# Deployment đã được pause và đã xác định manifest tốt
kubectl -n production apply -f checkout-known-good.yaml

# Xác nhận template hiện tại trỏ tới artifact/config đã biết tốt
kubectl -n production get deployment checkout \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Resume để controller áp dụng template đã khôi phục
kubectl -n production rollout resume deployment/checkout

# Theo dõi quá trình phục hồi
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Manifest \`checkout-known-good.yaml\` phải là bản đầy đủ đã được kiểm chứng, giữ đúng replicas, selector, probes, resource và cấu hình mong muốn. Nếu chỉ thay image trong khi lỗi còn nằm ở ConfigMap, Secret reference hoặc Pod template khác, rollback sẽ không khắc phục được nguyên nhân.

Một phương án khác là resume rồi chạy \`kubectl rollout undo\` ngay theo runbook đã thử nghiệm. Vì resume có thể cho phép controller tiếp tục tiến độ trước khi lệnh undo được áp dụng, cần cân nhắc race và dùng thao tác đã được diễn tập. Không thực hiện tùy hứng trong production.

### 8.3. Xác minh sau rollback

- ReplicaSet mới nhất đang dùng template tốt.
- Pod v1 mới tạo đạt Ready/Available.
- EndpointSlice có đủ endpoint stable.
- Traffic mới không còn đến bản lỗi.
- Error rate, latency và metric nghiệp vụ trở lại vùng cho phép.
- DB, queue, cache và downstream không còn tác động do v2.
- Dữ liệu được đối soát; giao dịch hoặc message đã phát sinh được xử lý.

Rollback không hoàn tất khi lệnh trả về thành công. Cần xác nhận request thật và kết quả nghiệp vụ.

## 9. Giới hạn của maxSurge, maxUnavailable và PDB

### 9.1. Chọn giới hạn để giảm blast radius

Với dịch vụ 10 replica, một cấu hình thận trọng có thể là:

~~~yaml
replicas: 10
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 30
progressDeadlineSeconds: 300
~~~

Ý nghĩa:

- Chỉ cho phép thêm tối đa một Pod surge.
- Không cho phép Deployment chủ động giảm số Pod Available dưới desired replicas trong quá trình rollout.
- Pod mới phải giữ Ready đủ 30 giây trước khi được xem là Available.
- Nếu không có tiến triển trong thời hạn, Deployment có thể báo \`ProgressDeadlineExceeded\`.

Cấu hình này làm giảm tốc độ rollout và cần thêm tài nguyên để chạy Pod surge. Nó không bảo đảm zero downtime nếu node, dependency hoặc toàn bộ phiên bản cũ gặp sự cố. Nếu cluster không đủ chỗ cho Pod surge, rollout có thể đứng chờ.

### 9.2. maxUnavailable không giới hạn mọi nguyên nhân Pod lỗi

maxUnavailable là giới hạn cho hành vi rollout của Deployment. Nó không bảo vệ khỏi node failure, application crash sau khi Ready, lỗi dependency hoặc thao tác quản trị khác. Số endpoint phục vụ thực tế có thể giảm do các nguyên nhân nằm ngoài rollout controller.

### 9.3. PodDisruptionBudget không thay thế rollout strategy

PodDisruptionBudget (PDB) điều tiết một số hành động voluntary disruption thông qua Eviction API, ví dụ drain node. Không nên dựa vào PDB như cơ chế duy nhất để giới hạn việc Deployment scale ReplicaSet khi rolling update. Hãy cấu hình maxSurge/maxUnavailable phù hợp và hiểu rõ loại disruption đang xảy ra.

PDB cũng không ngăn Pod crash, node failure, lỗi ứng dụng hoặc Pod Ready nhưng xử lý sai.

### 9.4. Phân bố theo zone và node

Để tránh một nhóm Pod mới tập trung vào cùng một zone, có thể dùng topology spread constraints hoặc anti-affinity phù hợp. Tuy nhiên, việc phân bố cần tính cả tài nguyên, số node, zone, khả năng autoscale và ràng buộc storage.

Không đặt constraint quá chặt khiến tất cả Pod mới Pending. Kiểm tra scheduling trước release và theo dõi phân bố thực tế khi rollout.

## 10. Tương thích dữ liệu khi một lô đã chạy

Một lô Pod v2 có thể đã nhận request và ghi dữ liệu trước khi phát hiện lỗi. Việc quay về code v1 không tự đảo ngược những thay đổi đó.

### 10.1. Ma trận tương thích

| Thành phần | Điều cần xác minh |
| --- | --- |
| Database schema | v1 còn đọc/ghi được schema và dữ liệu do v2 tạo không? |
| API contract | Producer/consumer v1 có hiểu response/request của v2 không? |
| Event/message | Message đã phát có schema mà consumer hiện tại đọc được không? |
| Cache/session | Serialization, key và token có tương thích không? |
| Queue/job | Có message đang xử lý dở hoặc side effect bị lặp không? |
| Feature flag | Tắt flag có dừng hoàn toàn hành vi mới và ngăn ghi dữ liệu mới không? |
| File/object storage | Định dạng file mới có thể được phiên bản cũ đọc không? |

### 10.2. Expand – Migrate – Contract

- **Expand:** thêm schema mới theo hướng tương thích.
- **Migrate:** chuyển dữ liệu có checkpoint, idempotency và khả năng retry.
- **Observe:** đối chiếu dữ liệu, error và consumer.
- **Contract:** chỉ gỡ cấu trúc cũ sau khi hết thời hạn rollback.

Nếu lỗi làm sai dữ liệu, dừng ghi thêm qua đường lỗi, lưu bằng chứng và chạy quy trình sửa/bù trừ được phê duyệt. Không tự chạy migration ngược khi chưa hiểu dữ liệu thực tế.

## 11. Thực hành Kubernetes: mô phỏng một lô lỗi

### Mục tiêu

- Quan sát Rolling Update với giới hạn surge/unavailable.
- Mô phỏng Pod mới không Ready.
- Pause rollout và giữ nhóm v1.
- Phân biệt lỗi readiness với lỗi nghiệp vụ của Pod vẫn Ready.
- Khôi phục bằng manifest tốt và xác minh traffic.

### Điều kiện lab

- Kubernetes cluster thử nghiệm và kubectl.
- Namespace \`demo-rolling\`.
- Ứng dụng demo có endpoint \`/readyz\`, \`/healthz\`, \`/version\`.
- Có image v1 khỏe, image v2 bình thường và image v2 lỗi dành riêng cho lab.
- Có Service chọn \`app: checkout\` và dashboard/log theo version.
- Không thực hiện bài mô phỏng lỗi trên production.

### Thực hành A — Pod v2 không Ready

1. Triển khai 5 replica v1, cấu hình \`maxSurge: 1\`, \`maxUnavailable: 0\`.
2. Xác nhận cả 5 Pod Ready và Service có đủ endpoint.
3. Cập nhật image sang v2 lỗi readiness.
4. Quan sát Deployment tạo Pod mới nhưng Pod không Available.
5. Xác nhận Pod v1 vẫn phục vụ và rollout không tiếp tục giảm nhóm v1 khi giới hạn availability không cho phép.
6. Pause rollout, thu thập describe/log/event và xác định nguyên nhân.
7. Cập nhật template về manifest v1 đã biết tốt trong lúc pause, sau đó resume.
8. Theo dõi rollout phục hồi và xác nhận tất cả endpoint đều là phiên bản ổn định.

### Thực hành B — Pod v2 Ready nhưng lỗi nghiệp vụ

1. Dùng image v2 có readiness trả thành công nhưng endpoint nghiệp vụ trả kết quả sai trong lab.
2. Bắt đầu rolling update và xác nhận Pod v2 Ready.
3. Quan sát Service có thể gửi request tới cả v1 và v2 vì cùng selector.
4. Pause rollout; xác nhận request vẫn có thể đến Pod v2 Ready.
5. Dùng feature flag hoặc routing theo version đã chuẩn bị để ngừng request đến v2.
6. Kiểm tra metric theo version và đối soát dữ liệu thử.
7. Chọn rollback hoặc forward fix theo tương thích dữ liệu.
8. Xác minh request mới không còn đến bản lỗi.

### Thực hành C — Kiểm tra giới hạn capacity

1. Tạo môi trường có quota đủ cho 5 Pod nhưng không đủ cho Pod surge thứ sáu.
2. Cấu hình \`maxSurge: 1\`, \`maxUnavailable: 0\`.
3. Bắt đầu rollout và quan sát Pod mới Pending.
4. Kiểm tra quota, resource requests, node capacity và event.
5. Không giảm maxUnavailable một cách tùy tiện; đánh giá tăng capacity hoặc thay đổi kế hoạch phát hành.
6. Ghi lại thời gian rollout bị chặn và ảnh hưởng tới các workload khác.

### Nhật ký thực hành

| Thời điểm | Revision | v1 Ready | v2 Ready | Traffic đến v2 | Quyết định | Bằng chứng |
| --- | --- | ---: | ---: | --- | --- | --- |
| Baseline | v1 | 5 | 0 | Không | GO | Endpoint, SLI |
| Rollout | v2 | 5 | 0 | Không | HOLD | Readiness fail |
| Containment | v2 | 5 | 1 | Có thể có | Pause + isolate | EndpointSlice, route |
| Recovery | v1 template | 5 → ổn định | 0 | Không | Resume/rollback | Manifest, rollout status |
| Verify | v1 | 5 | 0 | Không | Complete recovery | Smoke test, metric |

Các con số và thời điểm trong bảng là ví dụ cho lab. Thực tế cần ghi rõ Pod nào thuộc ReplicaSet nào và request nào đã được xử lý bởi version nào.

## 12. Runbook khi một lô thất bại

**Trong 5 phút đầu hoặc theo thời gian phản ứng của dịch vụ:**

1. Xác nhận tín hiệu, release ID, revision và phạm vi lỗi.
2. Pause rollout nếu cần chặn tiến độ.
3. Kiểm tra Pod Ready/Available và EndpointSlice.
4. Nếu Pod lỗi vẫn Ready, cô lập traffic bằng cơ chế routing/feature flag đã chuẩn bị.
5. Giữ nhóm Pod ổn định và không scale down thủ công.
6. Lưu log, event, trace, metric và bằng chứng dữ liệu.

**Trong giai đoạn điều tra:**

- Phân loại lỗi code, config, image, resource, node, dependency hay dữ liệu.
- So sánh v1/v2 theo endpoint, latency, error và business outcome.
- Xác định request và side effect đã đến phiên bản lỗi.
- Chọn HOLD, RESUME, FORWARD FIX hoặc ABORT.
- Ghi owner và thời hạn ra quyết định.

**Khi phục hồi:**

- Nếu sửa lỗi: cập nhật template đã kiểm tra và resume theo từng bước.
- Nếu rollback: xác nhận tương thích dữ liệu, áp dụng template tốt, resume controller và theo dõi đến khi stable.
- Xác minh EndpointSlice, request thật và SLI sau phục hồi.
- Không xóa ReplicaSet/artifact cần thiết trước khi hoàn tất điều tra.

**Sau sự cố:**

- Đối soát dữ liệu, message và giao dịch.
- Ghi nhận blast radius, thời gian phát hiện, containment, phục hồi và tác động.
- Cập nhật readiness, smoke test, metric guardrail và rollout policy.
- Xác định vì sao một Pod Ready vẫn có thể gây lỗi nghiệp vụ nếu đó là nguyên nhân.
- Chỉ kết thúc incident khi owner xác nhận dịch vụ và dữ liệu ổn định.

## 13. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý đúng |
| --- | --- | --- |
| Tiếp tục rollout vì chỉ có một Pod lỗi | Tăng số Pod lỗi và phạm vi traffic | Pause, xác định nguyên nhân và blast radius |
| Nghĩ pause sẽ chặn traffic | Pod lỗi vẫn Ready và vẫn có thể nhận request | Cô lập traffic riêng |
| Chỉ nhìn Pod Running | Không phát hiện lỗi readiness hoặc nghiệp vụ | Kiểm tra Ready, EndpointSlice và SLI |
| Xóa Pod lỗi liên tục | ReplicaSet tạo Pod mới, lỗi lặp lại và mất bằng chứng | Giữ Pod để điều tra, dừng tiến độ trước |
| Scale down ReplicaSet v1 bằng tay | Controller có thể điều chỉnh lại, capacity khó dự đoán | Thao tác qua Deployment hoặc rollout controller |
| Tăng maxUnavailable để rollout chạy tiếp | Có thể làm giảm năng lực stable | Giữ guardrail, xử lý nguyên nhân |
| Dùng PDB thay cho maxUnavailable | PDB không kiểm soát mọi scale-down của Deployment | Cấu hình rolling update đúng |
| Rollback image mà không kiểm tra DB | Phiên bản cũ không đọc được dữ liệu mới | Kiểm tra schema, event và side effect |
| Chỉ theo dõi metric tổng | Lỗi v2 bị che bởi v1 | Phân tách theo version/cohort |
| Resume khi chưa đủ bằng chứng | Controller tiếp tục thay Pod trong lúc lỗi còn tồn tại | Định nghĩa điều kiện RESUME rõ ràng |

## 14. Tự kiểm tra kiến thức

1. Với 10 replica, \`maxSurge: 2\`, \`maxUnavailable: 1\`, tổng Pod tối đa theo cấu hình rollout là bao nhiêu?
2. Vì sao Pod v2 chưa Ready thường chưa nhận traffic qua Service?
3. Vì sao một Pod v2 Ready nhưng sai logic vẫn có thể làm hỏng request dù Deployment đã pause?
4. Pause rollout có dừng ứng dụng và các request đang chạy không?
5. Khi Pod mới Pending vì quota, có nên tăng maxUnavailable ngay không? Cần đánh giá điều gì?
6. Vì sao không nên xóa liên tục Pod lỗi trong khi ReplicaSet vẫn quản lý chúng?
7. PDB có thay thế được maxUnavailable trong Deployment RollingUpdate không?
8. Khi Deployment đang paused, cần chú ý gì trước khi rollback?
9. Một Pod lỗi đã ghi dữ liệu mới; những thành phần nào phải kiểm tra trước khi quay về v1?
10. Những bằng chứng nào xác nhận containment và recovery đã thành công?

**Gợi ý đối chiếu:** (1) tối đa 12 Pod; (2) Pod chưa Ready không được công bố như endpoint sẵn sàng thông thường; (3) Service vẫn chọn Pod Ready theo selector và pause không thay đổi routing; (4) không, Pod hiện có và request vẫn hoạt động; (5) kiểm tra capacity, quota, mức availability chấp nhận được và tác động người dùng; (6) controller có thể tạo Pod thay thế, lỗi lặp lại và mất bằng chứng; (7) không, PDB chủ yếu điều tiết voluntary disruption qua Eviction API; (8) không dùng rollout undo khi Deployment đang paused, cần phục hồi Pod template theo runbook rồi resume; (9) DB, event, queue, cache, session, file và side effect; (10) EndpointSlice, traffic metrics, request thật, SLI, dữ liệu và nghiệp vụ.

---

**Nguyên tắc vận hành:** khi một lô Rolling Update thất bại, hãy giữ các Pod ổn định, chặn tiến độ mở rộng, xác định chính xác traffic và dữ liệu đã chịu tác động, rồi mới chọn cách phục hồi. Pause bảo vệ tiến độ rollout; việc cô lập traffic, giữ capacity và xác minh nghiệp vụ vẫn cần những bước riêng.
