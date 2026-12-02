# Cập nhật phiên bản rồi diễn tập quay lại khi kiểm tra thất bại

## Mục tiêu thực hành

Trong bài thực hành này, bạn triển khai một ứng dụng web lên Kubernetes, cập nhật image sang phiên bản mới, cố ý làm cho readiness check thất bại rồi đưa workload trở lại phiên bản ổn định. Bạn sẽ quan sát Deployment, ReplicaSet, Pod, Service và Events để hiểu Kubernetes xử lý một lần rollout không đạt yêu cầu như thế nào.

Sau bài này, bạn có thể:

- Tạo Deployment và Service trong một namespace riêng.
- Xác minh phiên bản đang chạy và kiểm tra Service endpoint.
- Cập nhật Pod template để tạo một Deployment revision mới.
- Nhận biết Pod Running nhưng chưa Ready và hiểu ảnh hưởng tới rollout.
- Đọc Events, Deployment conditions và ReplicaSet để tìm nguyên nhân.
- Dùng **kubectl rollout undo** để quay lại revision trước.
- Xác minh phiên bản cũ đã phục vụ trở lại và biết giới hạn của rollback.

Lab dùng NGINX làm ứng dụng mẫu. Phiên bản mới được cấu hình readiness probe tới một đường dẫn không tồn tại để mô phỏng lỗi kiểm tra sau khi cập nhật. Đây là lỗi có chủ đích của bài thực hành; không dùng cấu hình probe lỗi này trong môi trường thật.

Các tag image cụ thể giúp bài lab dễ theo dõi. Khi phát hành production, nên dùng image digest đã được xác minh để cố định nội dung artifact.

## 1. Chuẩn bị môi trường an toàn

Bạn cần:

- Một Kubernetes cluster thử nghiệm có ít nhất một node Ready.
- **kubectl** đã cài và có quyền tạo namespace, Deployment, Service, Pod.
- Node có thể pull image từ registry công khai.
- Kết nối tới Kubernetes API ổn định.

Chỉ chạy bài thực hành trên cluster dùng cho lab hoặc namespace thử nghiệm được phép. Không chạy lệnh cleanup trên production hay namespace đang chứa workload thật.

Kiểm tra context và cluster trước khi tạo tài nguyên:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
~~~

Đọc kỹ context hiện tại để chắc chắn bạn đang thao tác đúng cluster. Nếu có nhiều context, có thể chọn context lab đã được cấp:

~~~bash
kubectl config use-context <lab-context>
kubectl config current-context
~~~

Tạo namespace dành riêng cho bài thực hành:

~~~bash
kubectl create namespace release-lab
kubectl get namespace release-lab
~~~

Mọi manifest trong bài đều dùng namespace **release-lab**. Nếu namespace đã tồn tại từ một lần thực hành trước, hãy kiểm tra nội dung của nó trước khi tiếp tục.

## 2. Triển khai phiên bản ban đầu

Tạo Deployment ba replica. Chiến lược **maxUnavailable: 0** giữ các replica đang phục vụ cho tới khi Pod thay thế Ready; **maxSurge: 1** cho phép tạo thêm tối đa một Pod trong lúc cập nhật.

Lưu manifest sau thành **web-v1.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: release-lab
  labels:
    app: web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
        app.kubernetes.io/version: "1.27.5"
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: release-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Áp dụng manifest và chờ Deployment sẵn sàng:

~~~bash
kubectl apply -f web-v1.yaml
kubectl rollout status deployment/web -n release-lab --timeout=120s
kubectl get deployment,replicaset,pods -n release-lab -l app=web -o wide
~~~

Kết quả mong đợi:

- Deployment có READY là 3/3.
- Ba Pod có trạng thái Running và Ready.
- ReplicaSet của phiên bản ban đầu có đủ ba replica.
- Không có lỗi readiness kéo dài.

Nếu rollout chưa hoàn tất, dùng **kubectl describe deployment web -n release-lab** và **kubectl get events -n release-lab** để kiểm tra image pull, scheduling, resource hoặc probe.

## 3. Tạo đường kiểm tra Service

Service **web** chọn Pod theo label **app: web**. Trong lab này, selector không gắn với version, vì vậy Service tiếp tục trỏ tới các Pod Ready thuộc workload trong suốt quá trình cập nhật.

Tạo một Pod kiểm tra tạm thời có **curl**:

~~~bash
kubectl run curl-check -n release-lab \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --command -- sleep 3600

kubectl wait --for=condition=Ready pod/curl-check -n release-lab --timeout=60s
~~~

Gọi Service qua DNS nội bộ:

~~~bash
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
~~~

Kết quả mong đợi là nội dung trang mặc định của NGINX. Xác minh image version đang chạy:

~~~bash
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

**nginx -v** cho biết phiên bản NGINX trong container được chọn. EndpointSlice cho biết các endpoint của Service; ở trạng thái ổn định, bạn sẽ thấy ba endpoint Ready.

## 4. Chuẩn bị bản cập nhật có lỗi kiểm tra

Bây giờ cập nhật image từ **nginx:1.27.5** lên **nginx:1.28.0**. Đồng thời, manifest mới có readiness probe gọi **/healthz-not-found**. NGINX mặc định không có đường dẫn này nên trả HTTP 404; kubelet sẽ đánh dấu probe thất bại và Pod không trở thành Ready.

Lưu manifest sau thành **web-v2-fail.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: release-lab
  labels:
    app: web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
        app.kubernetes.io/version: "1.28.0"
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: web
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /healthz-not-found
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Lưu ý: liveness probe vẫn gọi **/**, nên container tiếp tục chạy. Readiness probe gọi đường dẫn sai, vì vậy Pod có thể ở Running nhưng READY là 0/1. Đây là điểm quan trọng của bài: container sống không có nghĩa ứng dụng đã sẵn sàng nhận traffic.

## 5. Áp dụng phiên bản mới và quan sát rollout

Áp dụng manifest lỗi có chủ đích:

~~~bash
kubectl apply -f web-v2-fail.yaml
kubectl get deployment web -n release-lab
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
~~~

Với **maxUnavailable: 0**, Deployment giữ các Pod cũ đang Ready trong khi chờ Pod mới sẵn sàng. Vì Pod mới không vượt qua readiness probe, rollout không thể thay thế các replica cũ.

Chờ Deployment báo rollout không hoàn tất:

~~~bash
kubectl rollout status deployment/web -n release-lab --timeout=120s
~~~

<text color="secondary" size="sm">Kết quả mong đợi:</text> lệnh có thể kết thúc với thông báo Deployment vượt quá progress deadline hoặc hết thời gian chờ. Trong lab này, đó là kết quả thất bại có chủ đích để bạn thực hành rollback.

Kiểm tra trạng thái Deployment:

~~~bash
kubectl describe deployment web -n release-lab
kubectl get deployment web -n release-lab -o yaml
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
kubectl get events -n release-lab --sort-by=.metadata.creationTimestamp
~~~

Bạn cần tìm các dấu hiệu:

- Progressing có thể chuyển sang False với reason **ProgressDeadlineExceeded**.
- ReplicaSet mới có Pod chưa Ready.
- Pod mới ở trạng thái Running nhưng cột READY là 0/1.
- Events có thông báo **Readiness probe failed** và HTTP status 404.
- ReplicaSet cũ vẫn duy trì các Pod Ready do **maxUnavailable: 0**.

**progressDeadlineSeconds** chỉ khiến Deployment báo trạng thái tiến triển thất bại khi rollout không tiến triển trong khoảng thời gian đã đặt; Kubernetes Deployment controller không tự động rollback. Người vận hành hoặc progressive-delivery controller phải quyết định và thực hiện bước quay lại.

Chọn Pod mới từ kết quả **kubectl get pods** rồi mô tả chi tiết:

~~~bash
kubectl describe pod <new-pod-name> -n release-lab
kubectl logs <new-pod-name> -n release-lab -c web
~~~

Trong phần Events của Pod, xác nhận kubelet không nhận được response thành công từ readiness endpoint. Log NGINX có thể cho thấy request tới đường dẫn kiểm tra sai, nhưng Events và trạng thái probe là bằng chứng chính.

## 6. Xác minh dịch vụ cũ vẫn phục vụ

Trong lúc rollout bị chặn, Service vẫn nên có endpoint Ready từ các Pod cũ. Gọi lại Service:

~~~bash
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

Kết quả mong đợi:

- Request tới Service vẫn nhận được HTTP response.
- EndpointSlice vẫn có các endpoint Ready của Pod cũ.
- Pod mới chưa Ready không được đưa vào nhóm endpoint phục vụ thông thường.
- Deployment chưa hoàn tất rollout.

Điều này cho thấy readiness probe có vai trò bảo vệ traffic. Kubernetes không tự xóa mọi Pod cũ chỉ vì image mới đã được tải; controller cần quan sát Pod mới đạt điều kiện sẵn sàng trước khi tiếp tục thay thế theo chiến lược đã cấu hình.

## 7. Xem lại lịch sử revision

Deployment lưu lịch sử các thay đổi Pod template thông qua ReplicaSet. Kiểm tra revision:

~~~bash
kubectl rollout history deployment/web -n release-lab
kubectl rollout history deployment/web -n release-lab --revision=1
kubectl rollout history deployment/web -n release-lab --revision=2
~~~

Revision đầu tiên là cấu hình phiên bản ban đầu. Revision tiếp theo chứa image mới và readiness path sai. Số revision thực tế có thể khác nếu bạn đã chỉnh sửa Deployment thêm lần nữa; hãy đọc nội dung history thay vì giả định số cố định.

Trường **revisionHistoryLimit: 5** giữ lại một số ReplicaSet cũ để hỗ trợ rollback. Nếu history đã bị dọn hoặc ReplicaSet trước đó không còn, **rollout undo** có thể không quay lại được revision mong muốn.

## 8. Thực hiện rollback về revision ổn định

Khi đã xác nhận lỗi nằm ở bản cập nhật mới và revision trước còn tồn tại, đưa Deployment về revision trước:

~~~bash
kubectl rollout undo deployment/web -n release-lab
kubectl rollout status deployment/web -n release-lab --timeout=120s
~~~

Lệnh **rollout undo** khôi phục Pod template của revision trước. Deployment controller sau đó tạo/điều chỉnh ReplicaSet để đạt lại số replica mong muốn. Việc rollback cũng tạo ra một revision mới trong lịch sử.

Kiểm tra lại image và trạng thái:

~~~bash
kubectl get deployment web -n release-lab
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

Kết quả mong đợi:

- Deployment đạt READY 3/3 và rollout hoàn tất.
- Pod Ready dùng image **nginx:1.27.5**.
- Readiness probe trở lại đường dẫn **/**.
- Service trả response thành công.
- EndpointSlice có đủ endpoint Ready.

Nếu rollback không hoàn tất, tiếp tục đọc Events, Deployment conditions và trạng thái ReplicaSet. Đừng chỉ nhìn image tag; hãy xác nhận Pod mới thực sự Ready và Service có endpoint.

## 9. Thử sửa lỗi và triển khai phiên bản mới thành công

Sau khi rollback thành công, có thể thử lại bản cập nhật với readiness probe đúng. Dùng manifest **web-v2-fixed.yaml**, giống **web-v2-fail.yaml** nhưng:

- Giữ image **nginx:1.28.0**.
- Đổi **app.kubernetes.io/version** thành **"1.28.0"**.
- Đổi readiness probe path từ **/healthz-not-found** thành **/**.
- Giữ liveness probe path **/**.

Áp dụng manifest đã sửa:

~~~bash
kubectl apply -f web-v2-fixed.yaml
kubectl rollout status deployment/web -n release-lab --timeout=120s
kubectl get deployment,replicaset,pods -n release-lab -l app=web -o wide
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
~~~

Lần này Pod mới có thể vượt qua readiness probe. Deployment lần lượt tăng replica mới và thu hẹp ReplicaSet cũ cho tới khi phiên bản mới đạt đủ ba replica Ready.

Nếu muốn thực hành lại rollback, có thể áp dụng lại manifest **web-v2-fail.yaml** trên namespace lab, xác nhận lỗi, rồi chạy **kubectl rollout undo**. Mỗi lần lặp nên ghi lại revision và kết quả để so sánh.

## 10. Cách xử lý nếu kết quả khác dự kiến

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Pod ở ImagePullBackOff | Registry không truy cập được, tag sai hoặc thiếu quyền pull | Kiểm tra Events, image name, registry access |
| Pod ở Pending | Thiếu CPU/memory, taint, quota hoặc không có node phù hợp | kubectl describe pod, kiểm tra node và requests |
| Pod Running nhưng 0/1 Ready | Readiness probe sai path/port hoặc ứng dụng chưa sẵn sàng | Đọc Events, kiểm tra endpoint probe |
| Pod restart liên tục | Liveness probe, process exit hoặc OOMKilled | Xem lastState, kubectl logs --previous, resource |
| Service không có endpoint | Selector không khớp hoặc Pod chưa Ready | Kiểm tra Service selector, Pod labels và EndpointSlice |
| Rollout vẫn tiến dù probe lỗi | Có thể manifest không áp dụng đúng, strategy khác hoặc một số Pod mới đã Ready | Kiểm tra Pod template, ReplicaSet và Deployment conditions |
| Rollback không tìm thấy revision trước | ReplicaSet history đã bị dọn hoặc revision không còn | Kiểm tra rollout history; dùng manifest/release đã lưu để khôi phục |
| Service vẫn trả response nhưng version không như mong đợi | Service có thể còn endpoint từ Pod cũ | Kiểm tra image từng Pod, ReplicaSet và EndpointSlice |

Các lệnh chẩn đoán tổng hợp:

~~~bash
kubectl describe deployment web -n release-lab
kubectl describe pod <pod-name> -n release-lab
kubectl get events -n release-lab --sort-by=.metadata.creationTimestamp
kubectl get rs -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web --show-labels
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

## 11. Nếu workload được quản lý bằng GitOps

Lab ở trên dùng **kubectl apply** trực tiếp để người học quan sát Deployment revision và **kubectl rollout undo**. Trong cluster do GitOps quản lý, repository là nguồn desired state. Nếu chạy **kubectl rollout undo** trực tiếp, GitOps controller có thể phát hiện drift và đưa cấu hình về nội dung đang có trong Git.

Với GitOps, quy trình rollback nên là:

1. Xác định commit/release cấu hình đã đưa image hoặc probe lỗi vào môi trường.
2. Revert commit đó hoặc tạo commit mới trỏ về image digest/cấu hình ổn định.
3. Review và merge theo quy trình của môi trường.
4. Chờ GitOps controller sync desired state.
5. Xác minh Deployment rollout, Pod Ready, Service endpoint và SLI.

**kubectl rollout undo** vẫn có thể hữu ích cho thử nghiệm hoặc xử lý tạm thời khi được phép, nhưng không thay thế thay đổi ở nguồn Git nếu GitOps đang sở hữu resource.

## 12. Giới hạn của rollback

Rollback Deployment chỉ khôi phục Pod template, ví dụ image, command, environment và probe. Nó không tự động:

- Hoàn tác database schema hoặc dữ liệu đã ghi.
- Thu hồi message đã phát hoặc hoàn tác side effect như thanh toán/gửi email.
- Khôi phục Secret/ConfigMap nếu chúng được quản lý độc lập và đã thay đổi.
- Đảo ngược thay đổi network, storage hoặc IAM ở lớp nền tảng.
- Bảo đảm phiên bản cũ tương thích với dữ liệu do phiên bản mới tạo ra.

Trước một release có database migration, nên dùng chiến lược expand/contract để phiên bản cũ và mới cùng hoạt động trong thời gian chuyển đổi. Với stateful workload, cần quy trình backup/restore và kiểm tra tính toàn vẹn dữ liệu riêng.

Trong lab NGINX này, chỉ image và readiness probe thay đổi, không có database hay side effect nghiệp vụ. Vì vậy **rollout undo** đủ để diễn tập phục hồi workload.

## 13. Dọn dẹp tài nguyên lab

Sau khi hoàn tất và đã lưu lại kết quả cần thiết, xóa namespace lab:

~~~bash
kubectl delete namespace release-lab
~~~

Lệnh này xóa Deployment, ReplicaSet, Pod, Service và Pod kiểm tra trong namespace **release-lab**. Chỉ chạy khi chắc chắn namespace này dành riêng cho bài thực hành và không chứa tài nguyên cần giữ.

## 14. Bảng ghi nhận kết quả

Điền kết quả thực tế sau khi hoàn thành:

| Mốc | Trạng thái cần ghi |
|---|---|
| Context/cluster ban đầu | Tên context và cluster |
| Phiên bản ban đầu | Image và số Pod Ready |
| Kiểm tra Service ban đầu | HTTP response và số endpoint Ready |
| Phiên bản cập nhật | Image mới và revision |
| Lỗi được phát hiện | Readiness failure reason/status code |
| Trạng thái rollout lỗi | Deployment condition và ReplicaSet |
| Rollback | Revision được khôi phục và thời gian hoàn tất |
| Xác minh sau rollback | Image, Pod Ready, Service response và endpoints |
| Bài học | Nguyên nhân, tín hiệu phát hiện và cải tiến quy trình |

Không ghi kết quả PASS chỉ vì lệnh **kubectl apply** trả về thành công. Một manifest được API server chấp nhận chưa chứng minh rollout đã hoàn tất hoặc ứng dụng phục vụ đúng.

## 15. Câu hỏi tự kiểm tra

1. Vì sao Pod mới có thể Running nhưng chưa Ready? **Container process đang chạy, nhưng readiness probe chưa đạt nên Pod chưa đủ điều kiện nhận traffic qua Service thông thường.**
2. maxUnavailable: 0 có tác dụng gì trong lab? **Giữ số Pod khả dụng không giảm dưới mức mong muốn trong quá trình RollingUpdate; Pod mới phải Ready trước khi Pod cũ bị thay thế.**
3. Vì sao Deployment bị kẹt khi readiness path trả HTTP 404? **Kubelet liên tục kiểm tra endpoint sai, Pod không đạt Ready và Deployment không thể hoàn thành rollout.**
4. Events nào giúp xác định lỗi? **Event Unhealthy/Readiness probe failed gắn với Pod, thường kèm HTTP status code.**
5. kubectl rollout undo khôi phục những gì? **Khôi phục Pod template từ revision trước, không tự hoàn tác dữ liệu hoặc thay đổi ở hệ thống khác.**
6. Vì sao cần giữ revisionHistoryLimit phù hợp? **ReplicaSet cũ là dữ liệu để Deployment hỗ trợ xem history và rollback; nếu bị dọn, revision có thể không còn.**
7. Khi nào nên rollback qua Git thay vì kubectl rollout undo? **Khi GitOps đang quản lý desired state; cần sửa nguồn Git để controller không ghi đè lại thay đổi trực tiếp.**
8. Vì sao cần kiểm tra Service và EndpointSlice sau rollback? **Để xác nhận request thực sự đi tới Pod Ready và phiên bản ổn định đã trở lại phục vụ.**

Thực hành cập nhật và quay lại phiên bản giúp bạn thấy rõ quan hệ giữa Pod readiness, ReplicaSet, Deployment revision và Service endpoint. Khi kiểm tra thất bại, hãy dừng rollout, tìm nguyên nhân từ Events và trạng thái workload, đưa traffic về phiên bản ổn định rồi xác minh bằng request thực tế. Trong môi trường GitOps hoặc hệ thống có dữ liệu persistent, thực hiện rollback qua đúng nguồn quản lý và đánh giá riêng tác động lên dữ liệu trước khi kết thúc release.
