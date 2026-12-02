# Chờ khởi động, làm nóng và kiểm tra sẵn sàng trước khi thay lô tiếp

**Chương: Triển khai cuốn chiếu**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Trong Rolling Update, Kubernetes thay thế Pod theo từng đợt. Để mỗi đợt không làm giảm năng lực phục vụ quá mức, nhóm vận hành cần kiểm soát thời gian khởi động, quá trình làm nóng ứng dụng, readiness và thời điểm Deployment được phép giảm số Pod cũ.

Một Pod mới ở trạng thái Running chưa chắc đã phục vụ request được. Một Pod đã Ready cũng chưa chắc đã ổn định dưới tải. Bài học này làm rõ cách phối hợp `startupProbe`, `readinessProbe`, `minReadySeconds` với `maxSurge` và `maxUnavailable` để chờ phiên bản mới đạt điều kiện trước khi thay lô tiếp theo.

## 1. Một lô Pod mới cần vượt qua những giai đoạn nào?

Một lần thay Pod trong Rolling Update thường đi qua các giai đoạn:

1. **Được tạo:** Deployment controller tạo Pod mới từ Pod template của revision mới.
2. **Khởi tạo container:** Kubernetes lập lịch Pod, tải image, mount volume, cấp cấu hình và bắt đầu container.
3. **Startup:** Ứng dụng nạp cấu hình, khởi tạo runtime, kết nối dependency và hoàn tất các bước khởi động bắt buộc.
4. **Warm-up:** Ứng dụng chuẩn bị cache, nạp model, biên dịch mã, tạo connection pool hoặc thực hiện tác vụ chuẩn bị để đạt hiệu năng ổn định.
5. **Readiness:** Readiness probe xác nhận Pod có thể nhận request. Khi Ready, endpoint của Pod có thể được đưa vào Service.
6. **Ổn định:** Pod duy trì trạng thái Ready liên tục trong khoảng `minReadySeconds` để Deployment tính Pod đó là Available.
7. **Thay lô tiếp:** Khi ngân sách availability cho phép, Deployment có thể giảm thêm Pod của ReplicaSet cũ và tiếp tục rollout.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Tạo Pod phiên bản mới"] --> B["Schedule, pull image, mount volume"]
    B --> C["Startup probe"]
    C -->|Chưa thành công| C
    C -->|Thành công| D["Ứng dụng thực hiện warm-up"]
    D --> E["Readiness probe"]
    E -->|Chưa sẵn sàng| E
    E -->|Ready| F["Pod có thể nhận traffic qua Service"]
    F --> G["Duy trì Ready trong minReadySeconds"]
    G -->|Mất Ready| E
    G -->|Đủ thời gian| H["Pod được tính là Available"]
    H --> I["Deployment có thể giảm Pod cũ và tiến lô tiếp"]
~~~

Các giai đoạn có quan hệ với nhau nhưng không đồng nghĩa. Startup probe kiểm soát thời điểm bắt đầu các probe khác. Warm-up là công việc của ứng dụng hoặc quy trình khởi tạo. Readiness kiểm soát khả năng nhận traffic. `minReadySeconds` giúp Deployment chờ thêm trước khi xem Pod là Available.

## 2. Phân biệt Running, Ready và Available

Ba trạng thái này trả lời ba câu hỏi khác nhau:

| Trạng thái | Ý nghĩa | Có đủ để thay Pod cũ không? |
|---|---|---|
| Running | Pod đã được bind vào node và ít nhất một container đang chạy hoặc khởi động theo trạng thái Pod | Không |
| Ready | Các điều kiện readiness của Pod đạt; Pod đủ điều kiện tham gia endpoint phục vụ | Chưa chắc |
| Available | Pod đã Ready liên tục ít nhất bằng `minReadySeconds` | Là tín hiệu Deployment dùng để tính mức khả dụng trong rollout |

Container có thể Running nhưng ứng dụng vẫn đang nạp dữ liệu, chưa mở cổng hoặc chưa kết nối được dependency. Vì vậy, không dùng trạng thái Running làm điều kiện kết thúc giai đoạn thay Pod.

Readiness có ý nghĩa trực tiếp với traffic: khi readiness probe thất bại, Pod không còn được xem là endpoint Ready của Service thông thường. Khi probe thành công, Pod có thể bắt đầu nhận traffic. Do đó, endpoint readiness phải phản ánh khả năng thực tế xử lý request.

Available có thêm yêu cầu về thời gian. Nếu `minReadySeconds: 20`, Pod phải giữ trạng thái Ready liên tục trong 20 giây trước khi Deployment tính nó là Available. Nếu Pod mất Ready trong khoảng đó, bộ đếm ổn định được tính lại theo trạng thái mới.

**Điểm quan trọng:** `minReadySeconds` không trì hoãn thời điểm Service bắt đầu gửi traffic đến Pod. Pod có thể nhận traffic ngay khi Ready, trong khi Deployment vẫn đang chờ hết thời gian minReadySeconds để đánh giá Pod là Available. Nếu cần làm nóng hoàn tất trước khi nhận traffic, hãy giữ readiness ở trạng thái false cho đến khi warm-up hoàn tất.

## 3. Vai trò của startupProbe, readinessProbe và livenessProbe

### Startup probe: bảo vệ giai đoạn khởi động

Startup probe dành cho ứng dụng mất nhiều thời gian để khởi động. Khi probe này được khai báo, Kubernetes chưa chạy readiness và liveness probe cho container cho đến khi startup probe thành công. Điều này tránh việc liveness kết luận ứng dụng lỗi quá sớm trong lúc khởi động hợp lệ.

Ví dụ:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
~~~

Với chu kỳ 5 giây và ngưỡng 36 lần thất bại, cấu hình cho phép khoảng thời gian khởi động dài trước khi Kubernetes kết luận startup thất bại; thời gian thực tế còn chịu ảnh hưởng của timeout, lịch thực thi probe và các trường thời gian khác.

Startup probe cần kiểm tra ứng dụng đã hoàn thành khởi tạo nền tảng cần thiết. Không nên dùng nó để thay thế readiness nếu ứng dụng đã khởi động nhưng chưa sẵn sàng nhận request.

### Readiness probe: cổng kiểm soát traffic

Readiness probe trả lời câu hỏi: “Pod có thể nhận request ngay bây giờ không?”

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
~~~

Endpoint `/readyz` nên chỉ trả thành công khi ứng dụng đã:

- Nạp xong cấu hình bắt buộc.
- Khởi tạo thành công các thành phần cần cho request.
- Thiết lập dependency bắt buộc hoặc có phương án degraded mode được chấp nhận.
- Hoàn tất warm-up cần thiết trước khi nhận traffic.
- Có khả năng xử lý loại request mà Service sẽ gửi đến.

Readiness probe có thể tiếp tục chạy trong suốt vòng đời Pod. Nếu ứng dụng tạm thời quá tải hoặc mất một dependency bắt buộc, readiness có thể chuyển false để tạm ngừng nhận request qua Service.

### Liveness probe: phát hiện tiến trình bị kẹt

Liveness probe kiểm tra tiến trình có còn hoạt động đúng theo điều kiện đã định nghĩa hay không. Nếu thất bại liên tiếp vượt ngưỡng, Kubernetes khởi động lại container.

~~~yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Liveness không nên kiểm tra tất cả dependency theo cách khiến sự cố database hoặc API bên ngoài làm mọi container đồng loạt restart. Readiness có thể phản ánh dependency cần thiết để nhận traffic; liveness nên tập trung vào tình trạng tiến trình mà restart có khả năng khắc phục.

## 4. Warm-up phải được thiết kế ở đâu?

Warm-up là quá trình đưa ứng dụng từ trạng thái vừa khởi động sang trạng thái có thể phục vụ ổn định. Kubernetes không có một trường cấu hình chung tên là warm-up duration cho Deployment. Nhóm phát triển phải thiết kế warm-up phù hợp với ứng dụng và kết nối nó với readiness.

Một số ví dụ:

| Công việc warm-up | Cách triển khai thường gặp | Điều kiện readiness |
|---|---|---|
| Nạp cấu hình và metadata | Thực hiện trong quá trình khởi động ứng dụng | Cấu hình bắt buộc đã được xác thực |
| Khởi tạo connection pool | Ứng dụng mở và kiểm tra kết nối đến database hoặc cache | Pool có đủ kết nối tối thiểu và dependency đáp ứng yêu cầu |
| Nạp cache | Đọc dữ liệu cần thiết hoặc dựng cache nền | Cache đạt mức sẵn sàng đã định nghĩa |
| Nạp model hoặc rule engine | Tải model, compile rule hoặc khởi tạo runtime | Model/rule có thể xử lý request |
| JIT hoặc biên dịch nóng | Thực hiện compile các đường xử lý quan trọng hoặc warm-up có kiểm soát | Các thao tác cần thiết hoàn tất, latency ở mức chấp nhận |
| Kiểm tra tích hợp | Chạy smoke check nội bộ hoặc synthetic request | Các luồng bắt buộc trả kết quả hợp lệ |

Có ba cách tổ chức phổ biến:

**Cách 1 – Warm-up bên trong ứng dụng trước khi readiness thành công.**

Ứng dụng khởi động, nạp dữ liệu và làm nóng cache. Trong thời gian đó, `/readyz` trả trạng thái chưa sẵn sàng. Khi hoàn tất, endpoint mới trả thành công. Đây là cách phù hợp khi Pod không nên nhận request production trước khi warm-up xong.

**Cách 2 – Dùng init container cho bước chuẩn bị trước khi container chính chạy.**

Init container có thể kiểm tra dependency, tải artifact hoặc chuẩn bị volume. Container ứng dụng chỉ bắt đầu sau khi các init container hoàn thành. Tuy nhiên, init container không thay thế readiness: ứng dụng chính vẫn có thể cần thời gian khởi tạo sau đó.

**Cách 3 – Warm-up bằng synthetic request có kiểm soát.**

Một tiến trình trong ứng dụng hoặc hệ thống triển khai có thể gọi các đường xử lý quan trọng trước khi readiness bật. Cần bảo đảm request này không tạo giao dịch thật, không gửi email, không phát sinh thanh toán và không gây side effect. Dùng dữ liệu thử hoặc endpoint warm-up nội bộ có kiểm soát.

Không nên cố định một khoảng ngủ tùy ý rồi coi ứng dụng chắc chắn đã sẵn sàng. Thời gian khởi động có thể thay đổi theo node, tải, cache và trạng thái dependency. Kiểm tra điều kiện thực tế bằng probe đáng tin cậy sẽ an toàn hơn.

## 5. Dùng minReadySeconds để chờ Pod ổn định

`minReadySeconds` là số giây tối thiểu một Pod phải duy trì Ready liên tục trước khi Deployment xem Pod là Available. Giá trị mặc định là 0.

~~~yaml
spec:
  minReadySeconds: 20
  progressDeadlineSeconds: 600
~~~

Ví dụ đặt `minReadySeconds: 20`:

- Pod mới vượt readiness ở thời điểm T0 và bắt đầu có thể nhận traffic.
- Trong 20 giây tiếp theo, Deployment chưa tính Pod là Available.
- Nếu readiness vẫn thành công liên tục đến T0 + 20 giây, Pod được tính là Available.
- Nếu Pod mất Ready trước thời điểm đó, nó chưa đạt điều kiện Available; sau khi Ready trở lại, thời gian duy trì được tính lại.

Thời gian này hữu ích khi một Pod có thể báo Ready sớm nhưng cần thêm một khoảng quan sát để phát hiện lỗi khởi động muộn, cache chưa ổn định hoặc dependency vừa kết nối đã rớt.

Tuy nhiên, `minReadySeconds` không thay thế readiness probe. Nếu readiness trả thành công quá sớm, Pod vẫn có thể nhận traffic ngay trong khoảng chờ. Hãy đặt readiness đúng trước, rồi dùng minReadySeconds làm thời gian xác nhận ổn định bổ sung.

Cũng không nên đặt minReadySeconds quá dài mà không có lý do. Nó kéo dài rollout và có thể làm tăng thời gian phát hành. Hãy dựa trên dữ liệu quan sát về thời gian warm-up, lỗi xuất hiện muộn và độ ổn định của ứng dụng.

## 6. Điều phối lô bằng maxSurge và maxUnavailable

Rolling Update sử dụng hai tham số để giới hạn số Pod thêm vào và số Pod có thể không khả dụng trong lúc rollout:

- `maxSurge`: số Pod vượt trên số replica mong muốn mà Deployment được phép tạo thêm trong quá trình cập nhật.
- `maxUnavailable`: số Pod tối đa có thể không khả dụng so với số replica mong muốn trong quá trình cập nhật.

Với cấu hình số nguyên dễ tính:

~~~yaml
replicas: 6
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 20
~~~

Giả sử có 6 replica:

- Deployment có thể chạy tối đa 7 Pod trong giai đoạn rollout.
- Mục tiêu là giữ đủ 6 Pod Available.
- Một Pod mới được tạo thêm. Khi Pod mới Ready, nó có thể nhận traffic.
- Pod mới phải duy trì Ready liên tục 20 giây để được tính Available.
- Vì `maxUnavailable: 0`, Deployment không được chủ động giảm số Pod khả dụng dưới 6 trong rollout.
- Khi Pod mới đạt Available, controller có thể giảm một Pod cũ, giải phóng chỗ surge và tạo Pod mới tiếp theo.
- Quy trình lặp lại cho đến khi toàn bộ Pod mới thay thế Pod cũ.

Sơ đồ lô minh họa:

~~~text
Ban đầu:       OLD OLD OLD OLD OLD OLD       (6 Pod)
Tạo surge:     OLD OLD OLD OLD OLD OLD NEW   (7 Pod)
Chờ startup:   NEW đang khởi tạo, OLD vẫn phục vụ
Warm-up:       NEW chưa Ready, OLD tiếp tục phục vụ
Readiness:     NEW Ready, bắt đầu nhận traffic
Ổn định:       NEW giữ Ready đủ minReadySeconds
Thay lô:       OLD OLD OLD OLD OLD NEW       (6 Pod)
Lặp lại:       tạo NEW tiếp theo và tiếp tục kiểm tra
Kết thúc:      NEW NEW NEW NEW NEW NEW       (6 Pod)
~~~

Đây là mô hình giải thích. Số Pod và thứ tự scale thực tế do Deployment controller điều phối theo trạng thái quan sát được, số replica, ngân sách surge/unavailable và các điều kiện khả dụng.

Nếu đặt `maxUnavailable` lớn hơn 0, Deployment có thể giảm số Pod cũ trong khi Pod mới chưa đạt Available, miễn là vẫn nằm trong ngân sách không khả dụng. Vì vậy, nếu mục tiêu là chờ một Pod mới ổn định trước khi giảm Pod cũ tương ứng, đặt `maxUnavailable: 0` và dùng surge nhỏ là cấu hình dễ kiểm soát.

Với `replicas: 6`, cấu hình `maxSurge: 1` và `maxUnavailable: 0` tạo ra cách thay thế từng Pod một. Nếu tăng maxSurge lên 2, có thể tạo tối đa hai Pod mới cùng lúc, và mỗi Pod cần vượt qua các điều kiện readiness/availability tương ứng trước khi controller giải phóng đủ capacity để tiếp tục.

Khi dùng giá trị phần trăm, Kubernetes làm tròn `maxSurge` lên và `maxUnavailable` xuống. Khi cần một nhịp rollout dễ dự đoán, số nguyên thường giúp người vận hành tính capacity và mức availability rõ ràng hơn.

## 7. Manifest Rolling Update mẫu

Ví dụ đầy đủ dưới đây kết hợp startup, readiness, liveness, thời gian ổn định và thay từng Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: staging
spec:
  replicas: 6
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  minReadySeconds: 20
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        version: "2.3.0"
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
~~~

Trong ví dụ này:

- `startupProbe` cho phép ứng dụng có thời gian khởi động dài.
- Ứng dụng chỉ bật readiness khi warm-up hoàn tất.
- Pod mới có thể nhận traffic sau khi readiness thành công.
- `minReadySeconds: 20` yêu cầu Pod giữ Ready liên tục 20 giây để được tính Available.
- `maxSurge: 1` giới hạn một Pod bổ sung.
- `maxUnavailable: 0` yêu cầu Deployment giữ đủ số Pod khả dụng theo replica mong muốn trong quá trình rollout.
- `terminationGracePeriodSeconds: 45` cho Pod cũ thời gian dừng có kiểm soát.

Manifest này là mẫu cho môi trường staging. Cần điều chỉnh resource, probe path, thời gian và image theo ứng dụng thực tế. Các endpoint `/startupz`, `/readyz` và `/healthz` phải được ứng dụng triển khai đúng.

## 8. Quan sát và quyết định có tiến sang lô tiếp theo không

Không nên chỉ nhìn số Pod Ready. Hãy quan sát cả trạng thái Kubernetes và chất lượng request mà Pod mới đang xử lý.

| Nhóm | Dữ liệu quan sát | Điều kiện để tiếp tục |
|---|---|---|
| Khởi động | Thời gian schedule, pull image, startup probe | Pod khởi động trong thời gian dự kiến, không lặp lỗi |
| Warm-up | Cache hit, connection pool, model load, CPU | Các thành phần đạt ngưỡng ổn định |
| Readiness | Ready condition, probe failure | Pod giữ Ready và endpoint đúng |
| Availability | Available replicas, thời gian minReadySeconds | Số Pod Available đáp ứng ngân sách rollout |
| Chất lượng request | 5xx, timeout, p95/p99 latency | Không vượt ngưỡng cảnh báo đã thống nhất |
| Tài nguyên | CPU, memory, throttling, OOM, network | Không có dấu hiệu saturation bất thường |
| Nghiệp vụ | Tỷ lệ giao dịch thành công, job hoàn tất | Không giảm so với baseline |
| Phụ thuộc | Database latency, queue lag, cache | Dependency còn đủ capacity |

Các lệnh quan sát:

~~~bash
kubectl rollout status deployment/catalog-api -n staging --timeout=10m
kubectl get deployment catalog-api -n staging
kubectl describe deployment catalog-api -n staging
kubectl get pods -n staging -l app=catalog-api -L version -w
kubectl get replicasets -n staging -l app=catalog-api
kubectl get endpointslice -n staging -l kubernetes.io/service-name=catalog-api
kubectl get events -n staging --sort-by=.lastTimestamp
~~~

Một Pod mới được tính Available không có nghĩa mọi chỉ số nghiệp vụ đã tốt. Có thể cần thêm thời gian quan sát sau khi nhận traffic, nhất là với workload có tải theo chu kỳ hoặc các luồng ít được gọi. Nếu dùng minReadySeconds, hãy hiểu nó là điều kiện ổn định ở mức Pod; điều kiện tiếp tục theo metrics nghiệp vụ có thể cần progressive delivery controller hoặc quy trình phát hành bổ sung.

Quy trình quyết định:

1. Chờ Pod mới được tạo và khởi động.
2. Xác nhận startup probe thành công.
3. Xác nhận warm-up đã hoàn tất và readiness bật.
4. Theo dõi Pod duy trì Ready đủ minReadySeconds.
5. Xác nhận số Available replicas không thấp hơn ngưỡng cho phép.
6. Kiểm tra metrics và request đại diện.
7. Cho phép tiến thêm lô khi mọi điều kiện đều đạt.
8. Dừng rollout và điều tra nếu Pod liên tục mất Ready, lỗi tăng hoặc rollout không tiến triển.

## 9. Xử lý khi Pod mới không đạt điều kiện

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pod Pending | Thiếu CPU/memory, quota, node hoặc PVC chưa sẵn sàng | Kiểm tra events, requests/limits, quota và storage |
| ImagePullBackOff | Sai image, registry auth hoặc network | Kiểm tra image digest, secret và quyền pull |
| Startup probe thất bại | Ứng dụng khởi động lỗi hoặc timeout cấu hình quá ngắn | Đọc logs, kiểm tra dependency và điều chỉnh ngưỡng dựa trên dữ liệu |
| Readiness probe thất bại | Warm-up chưa xong, cấu hình sai hoặc dependency không đáp ứng | Kiểm tra endpoint readiness và log ứng dụng |
| Pod Ready rồi mất Ready | Ứng dụng quá tải, cache/dependency không ổn định | Kiểm tra metrics, giới hạn tải và readiness condition |
| Available replicas không tăng | Pod chưa giữ Ready đủ minReadySeconds hoặc không đủ capacity | Xem describe Deployment, Pod condition và events |
| Rollout đứng lâu | Probe, image, tài nguyên hoặc dependency làm Pod mới không khả dụng | Dừng tiến trình phát hành theo runbook, tìm nguyên nhân trước khi thay đổi tiếp |
| Lỗi tăng sau khi Pod mới nhận traffic | Warm-up chưa đủ hoặc phiên bản mới có lỗi runtime | Giữ rollout, giảm traffic nếu có routing hỗ trợ hoặc rollback |

Khi rollout bị chặn, `progressDeadlineSeconds` khiến Deployment báo điều kiện tiến triển thất bại sau khoảng thời gian đã cấu hình. Kubernetes không tự động rollback Deployment chỉ vì deadline này bị vượt. Người vận hành cần đọc trạng thái, quyết định dừng hoặc rollback theo runbook.

Có thể dừng rollout đang chạy bằng:

~~~bash
kubectl rollout pause deployment/catalog-api -n staging
~~~

Sau khi điều tra và chuẩn bị bản sửa, tiếp tục rollout:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
~~~

Nếu cần khôi phục revision trước:

~~~bash
kubectl rollout history deployment/catalog-api -n staging
kubectl rollout undo deployment/catalog-api -n staging
kubectl rollout status deployment/catalog-api -n staging --timeout=10m
~~~

Pause chỉ ngăn controller tiếp tục tiến trình rollout theo thay đổi đang áp dụng; nó không tự chuyển traffic về phiên bản cũ và không thay thế rollback.

## 10. Các giới hạn cần hiểu đúng

- `minReadySeconds` là thời gian Pod phải giữ Ready trước khi được tính Available; nó không trì hoãn traffic sau khi readiness đã thành công.
- Readiness chỉ kiểm soát endpoint của Pod trong Service thông thường; nó không tự tạo weighted traffic hay chia traffic theo phần trăm.
- Warm-up phải được ứng dụng hoặc quy trình chuẩn bị thực hiện; Kubernetes không tự hiểu cache hay model đã đủ nóng.
- `maxUnavailable: 0` yêu cầu giữ đủ số Pod Available trong rollout, nhưng cần capacity cho surge và không bảo đảm dịch vụ không lỗi do dependency, node failure hoặc sự cố ngoài rollout.
- `progressDeadlineSeconds` báo rollout không tiến triển; nó không tự rollback.
- `minReadySeconds` và probe chỉ kiểm tra tín hiệu đã định nghĩa. Chúng không thay thế smoke test, metrics, logs, traces và kiểm tra nghiệp vụ.
- Rolling Update có thể chạy đồng thời phiên bản cũ và mới. API, database schema và message format phải tương thích trong giai đoạn đó.

## 11. Bài thực hành: chờ Pod ổn định trước khi thay lô tiếp

Thực hiện trong namespace lab hoặc staging. Dùng dịch vụ có endpoint startup, readiness, liveness và một chỉ số warm-up quan sát được.

**Bước 1 – Thiết lập baseline**

- Triển khai phiên bản hiện tại với 6 replica.
- Ghi lại thời gian khởi động, thời gian warm-up và p95 latency.
- Xác nhận Service có đủ endpoint Ready.
- Lưu image digest và revision hiện tại.

**Bước 2 – Cấu hình Rolling Update**

- Đặt `maxSurge: 1` và `maxUnavailable: 0`.
- Đặt `minReadySeconds: 20` cho bài thử.
- Cấu hình startup probe, readiness probe và liveness probe.
- Đảm bảo readiness chỉ thành công sau warm-up.

**Bước 3 – Cập nhật phiên bản**

- Thay image sang phiên bản mới.
- Theo dõi số Pod cũ và mới.
- Ghi lại thời điểm Pod mới Running, startup thành công, warm-up xong, Ready và Available.
- Quan sát việc Deployment chỉ giảm Pod cũ tương ứng khi ngân sách availability cho phép.

**Bước 4 – Tạo tình huống warm-up kéo dài**

- Trong môi trường lab, cấu hình phiên bản mới warm-up lâu hơn bình thường.
- Xác nhận readiness vẫn false trong thời gian warm-up.
- Quan sát Pod cũ tiếp tục phục vụ và rollout chờ.
- Khi warm-up xong, readiness thành công và Pod duy trì Ready đủ minReadySeconds, quan sát rollout tiếp tục.

**Bước 5 – Tạo tình huống mất readiness**

- Trong lab, tạo một lỗi có kiểm soát khiến readiness thất bại trước khi hết minReadySeconds.
- Xác nhận Pod chưa được tính Available.
- Quan sát Deployment giữ lại Pod cũ theo ngân sách maxUnavailable.
- Khôi phục readiness và theo dõi lại thời gian ổn định.

**Bước 6 – Xác minh hoặc rollback**

- Kiểm tra toàn bộ replica đã chạy phiên bản mới.
- So sánh error rate, latency, CPU, memory và chỉ số nghiệp vụ với baseline.
- Nếu phát hiện lỗi, rollback về revision cũ.
- Xác nhận Pod cũ Ready, Service có endpoint và dữ liệu vẫn tương thích.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Replica / maxSurge / maxUnavailable | Số lượng Pod và ngân sách rollout |
| Startup duration | Thời gian từ tạo Pod đến startup thành công |
| Warm-up duration | Thời gian chuẩn bị cache, pool hoặc model |
| Readiness | Thời điểm Ready và các lần probe thất bại |
| minReadySeconds | Thời gian duy trì Ready trước Available |
| Lô tiếp theo | Thời điểm Pod cũ được giảm và Pod mới được tạo |
| Availability | Số Pod Available trong từng giai đoạn |
| Chất lượng dịch vụ | Error rate, p95/p99 latency và chỉ số nghiệp vụ |
| Rollback | Revision, thời gian phục hồi và kết quả xác minh |

## 12. Tiêu chí hoàn thành

Một rollout cuốn chiếu có chờ ổn định được xem là đạt yêu cầu khi:

- Pod mới được tạo từ image và cấu hình đã xác định.
- Startup probe chỉ cho qua khi ứng dụng hoàn tất khởi động.
- Warm-up hoàn tất trước khi readiness cho phép nhận traffic.
- Readiness phản ánh khả năng phục vụ thực tế.
- Pod duy trì Ready đủ minReadySeconds trước khi được tính Available.
- maxSurge và maxUnavailable giữ số Pod khả dụng trong giới hạn đã chọn.
- Người vận hành quan sát được thời điểm thay từng lô và có điều kiện dừng rõ ràng.
- Metrics, logs và kiểm thử nghiệp vụ xác nhận phiên bản mới ổn định.
- Có revision và image cũ để rollback; dữ liệu vẫn tương thích với phiên bản cần khôi phục.

Kubernetes cung cấp cơ chế điều phối lô và tính khả dụng của Pod. Ứng dụng cung cấp tín hiệu readiness và thực hiện warm-up đúng cách. Nhóm vận hành kết hợp hai phần này với quan sát chất lượng dịch vụ để chỉ tiến sang lô tiếp theo khi phiên bản mới đã chứng minh được khả năng phục vụ ổn định.
