# Quan sát hệ thống tạo bản sao thay thế khi tiến trình hoặc nút gặp lỗi

## Mục tiêu thực hành

Một nền tảng điều phối container cần duy trì trạng thái mong muốn khi tiến trình, container, Pod hoặc node gặp sự cố. Tuy nhiên, mỗi lớp lỗi kích hoạt một cơ chế phục hồi khác nhau. Nếu không phân biệt các cơ chế này, người vận hành có thể thấy một Pod đang chạy lại và kết luận hệ thống đã tự phục hồi, trong khi số replica sẵn sàng vẫn thiếu hoặc ứng dụng đã mất dữ liệu.

Bài thực hành này dùng một ứng dụng mẫu có hai replica để quan sát bốn tình huống:

1. Tiến trình trong container kết thúc hoặc bị liveness probe đánh giá không khỏe.
2. Readiness probe thất bại nhưng tiến trình vẫn chạy.
3. Một Pod bị xóa và Deployment tạo Pod thay thế.
4. Worker node mất kết nối và workload được lập lịch lại trên node khỏe.

Các thao tác dùng một namespace riêng. Phần mô phỏng mất node thật dùng một cluster Kind nhiều worker được tạo riêng, để không ảnh hưởng cluster dùng chung.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học kết nối các khái niệm desired state, Deployment, ReplicaSet, kubelet, scheduler, probe, eviction, node condition và volume lifecycle với bằng chứng quan sát được bằng kubectl.

Sau khi hoàn thành, người học có thể trả lời: thành phần nào phát hiện lỗi, thành phần nào khởi động lại container, thành phần nào tạo Pod mới, Pod mới được đặt ở đâu, khi nào dịch vụ trở lại đủ replica và dữ liệu nào có thể cần phục hồi riêng.

## Phân biệt các lớp tự phục hồi

Kubernetes có nhiều cơ chế cùng tham gia, nhưng không phải cơ chế nào cũng tạo một Pod mới.

| Tình huống | Cơ chế phát hiện/xử lý | Điều thường thay đổi | Pod UID |
| --- | --- | --- | --- |
| Tiến trình trong container thoát | kubelet áp dụng restartPolicy | Container được khởi động lại trong Pod hiện tại | Giữ nguyên |
| Liveness probe thất bại liên tục | kubelet kết thúc và khởi động lại container | Restart count tăng; Pod tiếp tục tồn tại | Giữ nguyên |
| Readiness probe thất bại | kubelet đánh dấu container/Pod chưa sẵn sàng | Pod bị loại khỏi endpoint phục vụ traffic | Giữ nguyên |
| Pod bị xóa hoặc eviction | ReplicaSet/Deployment hoặc controller tương ứng đối chiếu desired state | Tạo Pod thay thế | Thay đổi |
| Node mất kết nối | Node controller cập nhật condition/taint; eviction và workload controller xử lý | Pod trên node có thể bị xóa sau thời gian chờ; controller tạo bản thay thế | Thay đổi |
| Job Pod thất bại | Job controller áp dụng backoffLimit và retry policy | Có thể tạo Pod mới cho lần thử tiếp theo | Thay đổi |
| StatefulSet Pod được tạo lại | StatefulSet controller duy trì ordinal và identity | Pod mới có thể dùng lại tên và PVC của ordinal cũ | Thay đổi |

### Container restart và Pod replacement là hai việc khác nhau

Khi tiến trình chính trong container kết thúc, kubelet có thể khởi động lại container theo restartPolicy. Trong Deployment, restartPolicy của Pod được cố định là Always. Container mới chạy trong cùng Pod, nên Pod name và UID thường giữ nguyên; restartCount tăng.

Khi Pod bị xóa, Deployment không khởi động lại container cũ. ReplicaSet nhận thấy số Pod hiện có thấp hơn số replica mong muốn và tạo Pod mới. Pod mới có UID khác, có thể được đặt trên node khác và bắt đầu filesystem writable layer mới.

Điều này cũng có nghĩa log của container trước và log của Pod cũ là hai phạm vi khác nhau. kubectl logs --previous có thể đọc lần chạy container trước trong cùng Pod nếu log còn tồn tại. Nó không phải cơ chế truy vấn log của Pod đã bị xóa; trường hợp đó cần log tập trung.

### Readiness, liveness và startup probe

- **Readiness probe** cho biết container có thể nhận traffic hay chưa. Khi readiness thất bại, endpoint của Pod không còn được xem là sẵn sàng; container không bị restart chỉ vì readiness probe thất bại.
- **Liveness probe** xác định tiến trình có cần được khởi động lại hay không. Khi probe thất bại đủ số lần liên tiếp, kubelet kết thúc container và khởi động lại theo restartPolicy.
- **Startup probe** bảo vệ ứng dụng khởi động chậm. Trong thời gian startup probe chưa thành công, kubelet chưa chạy liveness và readiness probe theo cách thông thường.

Probe cần đo trạng thái mà ứng dụng có thể khôi phục. Nếu liveness probe phụ thuộc một database bên ngoài, database chậm có thể khiến mọi replica liên tục restart dù tiến trình ứng dụng vẫn khỏe. Thường nên dùng readiness để ngừng nhận traffic khi dependency cần thiết tạm thời không sẵn sàng, còn liveness tập trung vào lỗi nội tại khiến tiến trình không thể tiếp tục.

### Node failure không được xử lý ngay lập tức

Kubelet gửi heartbeat và cập nhật Lease để control plane theo dõi node. Khi heartbeat mất quá thời gian cho phép, node controller đánh dấu node NotReady hoặc Unknown và thêm taint phù hợp, thường là node.kubernetes.io/not-ready hoặc node.kubernetes.io/unreachable.

Pod được tạo qua API thường có toleration mặc định 300 giây cho các taint NoExecute này, trừ khi Pod hoặc cấu hình cluster đặt giá trị khác. Vì vậy, Pod có thể vẫn hiện trạng thái Unknown hoặc gắn với node lỗi một khoảng thời gian trước khi bị eviction. Khi Pod được xóa, Deployment/ReplicaSet mới tạo bản thay thế.

DaemonSet Pod có toleration đặc biệt cho một số tình trạng node không sẵn sàng để giữ vai trò agent trên node. Pod do DaemonSet quản lý không được hiểu như replica ứng dụng thông thường.

PDB (PodDisruptionBudget) kiểm soát voluntary disruption qua Eviction API, chẳng hạn thao tác drain. PDB không thể ngăn node đột ngột mất nguồn hoặc mất mạng. Involuntary disruption vẫn có thể làm số Pod healthy giảm dưới PDB; PDB không tạo capacity thay thế.

## Chuẩn bị môi trường lab an toàn

Cần có:

- kubectl trỏ đến một cluster thử nghiệm;
- quyền tạo namespace, Deployment, Service và xem Pod/Events;
- một image registry có thể truy cập được từ node;
- tối thiểu một node cho các bài container/Pod; bài node failure cần cluster riêng có ít nhất hai worker node;
- terminal có thể chạy kubectl.

Trước khi thao tác, xác nhận context:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
~~~

Tạo namespace lab:

~~~bash
kubectl create namespace self-healing-lab
~~~

Không chạy các bước cố ý xóa Pod hoặc làm mất node trên cluster production hay cluster dùng chung. Nếu cluster hiện tại chỉ có một node, hoàn thành các bài process/Pod ở namespace lab và dùng cluster Kind riêng cho bài node failure.

## Tạo ứng dụng mẫu có readiness và liveness probe

Ứng dụng mẫu dùng BusyBox httpd. Tiến trình httpd chạy ở PID 1; hai marker file giúp điều khiển probe độc lập:

- /tmp/ready dùng cho readiness probe;
- /tmp/live dùng cho liveness probe.

Khi xóa marker ready, Pod sẽ chuyển NotReady nhưng container vẫn chạy. Khi xóa marker live, liveness probe thất bại và kubelet khởi động lại container. Khi container khởi động lại, script tạo lại hai marker.

Tạo file self-healing-demo.yaml với nội dung:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: self-heal-demo
  namespace: self-healing-lab
  labels:
    app: self-heal-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: self-heal-demo
  template:
    metadata:
      labels:
        app: self-heal-demo
    spec:
      terminationGracePeriodSeconds: 10
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                topologyKey: kubernetes.io/hostname
                labelSelector:
                  matchLabels:
                    app: self-heal-demo
      containers:
        - name: app
          image: busybox:1.36.1
          command:
            - /bin/sh
            - -c
          args:
            - |
              mkdir -p /www
              echo "self-healing demo" > /www/index.html
              touch /tmp/live /tmp/ready
              echo "demo process started"
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -f /tmp/ready
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -f /tmp/live
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: self-heal-demo
  namespace: self-healing-lab
spec:
  selector:
    app: self-heal-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Áp dụng manifest:

~~~bash
kubectl apply -f self-healing-demo.yaml
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide
kubectl get service,endpointslice -n self-healing-lab
~~~

Kết quả mong đợi:

- Deployment có desired replicas bằng 2 và available replicas bằng 2.
- ReplicaSet quản lý hai Pod.
- Hai Pod ở trạng thái Running và Ready.
- Service chọn hai Pod thông qua label app=self-heal-demo.
- EndpointSlice có địa chỉ của các Pod Ready.

Lưu lại tên Pod và node của từng Pod để dùng ở các bước tiếp theo:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Nếu Pod không Ready, xem nguyên nhân trước khi tiếp tục:

~~~bash
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

## Bài 1: Readiness thất bại nhưng container không restart

Mục tiêu là quan sát sự khác biệt giữa khả năng nhận traffic và vòng đời tiến trình.

Chọn một Pod:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

Ghi lại restart count hiện tại:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
~~~

Xóa marker readiness:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- rm /tmp/ready
~~~

Chờ một vài chu kỳ probe rồi xem trạng thái:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
~~~

Ở terminal khác, kiểm tra endpoint:

~~~bash
kubectl get endpointslice -n self-healing-lab -l kubernetes.io/service-name=self-heal-demo -o yaml
~~~

Kết quả mong đợi:

- Pod vẫn Running.
- Pod chuyển Ready=False.
- Restart count không tăng.
- EndpointSlice đánh dấu endpoint của Pod này chưa sẵn sàng; Service không gửi traffic mới đến endpoint đó.
- ReplicaSet vẫn thấy Pod tồn tại, nên không tạo Pod thứ ba chỉ vì readiness probe thất bại.

Khôi phục marker:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- touch /tmp/ready
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

Pod sẽ trở lại Ready sau khi readiness probe thành công. Nếu ứng dụng thật bị mất kết nối database, readiness có thể giúp rút Pod khỏi traffic trong lúc dependency phục hồi; không nên dùng liveness probe để restart đồng loạt mọi replica vì một dependency bên ngoài đang chậm.

## Bài 2: Liveness thất bại và kubelet restart container

Mục tiêu là quan sát container được khởi động lại trong cùng Pod.

Chọn Pod còn Ready và xóa marker liveness:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- rm /tmp/live
~~~

Theo dõi Pod:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
~~~

Liveness probe kiểm tra mỗi 5 giây và cần hai lần thất bại liên tiếp. Sau khi vượt ngưỡng, kubelet kết thúc container và khởi động lại.

Kiểm tra restart count, UID và trạng thái container:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}{" "}{.status.containerStatuses[0].state}{"\n"}'
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app --previous
~~~

Kết quả mong đợi:

- Pod name và UID giữ nguyên.
- Container restart count tăng ít nhất một.
- Pod có thể tạm thời NotReady trong lúc container khởi động lại.
- Script khởi động tạo lại marker, tiến trình httpd chạy lại và Pod trở về Ready.
- Events có thông tin liveness probe thất bại và kubelet đã kết thúc container.

Nếu container khởi động lại liên tục, trạng thái có thể chuyển thành CrashLoopBackOff. Đây là trạng thái backoff khi Kubernetes trì hoãn lần restart tiếp theo; nó không phải nguyên nhân gốc. Cần xem terminated reason, exit code, logs --previous, probe và resource limit.

## Bài 3: Tiến trình chính thoát bất ngờ

Bài này mô phỏng tiến trình PID 1 kết thúc mà không cần probe thất bại.

Chọn một Pod Ready:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

Gửi SIGTERM đến tiến trình chính trong container:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- kill -TERM 1
~~~

Theo dõi Pod và restart count:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
kubectl describe pod <pod-name> -n self-healing-lab
~~~

Kết quả mong đợi:

- Tiến trình httpd kết thúc.
- kubelet nhận thấy container đã thoát và khởi động lại container vì Pod thuộc Deployment dùng restartPolicy Always.
- Pod UID không đổi.
- restart count tăng.
- Pod trở lại Ready khi tiến trình mới chạy và probe thành công.

Trong ứng dụng thực tế, tín hiệu dừng nên được xử lý để ngừng nhận request mới, hoàn tất request đang xử lý, đóng kết nối và flush dữ liệu. Việc kubelet restart container không bảo đảm thao tác nghiệp vụ đang chạy được hoàn tất.

## Bài 4: Xóa Pod và quan sát controller tạo Pod thay thế

Bài này mô phỏng Pod bị mất khỏi API. Khác với hai bài trước, Kubernetes cần tạo một Pod mới.

Ghi lại Pod name và UID:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Xóa một Pod:

~~~bash
kubectl delete pod <pod-name> -n self-healing-lab
~~~

Theo dõi Deployment và Pod:

~~~bash
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide -w
~~~

Kết quả mong đợi:

- Pod đã xóa biến mất khỏi danh sách.
- ReplicaSet nhận thấy số Pod thấp hơn replicas mong muốn.
- ReplicaSet tạo Pod mới.
- Pod mới có tên và UID khác.
- Deployment quay lại hai replica Ready nếu cluster còn đủ capacity và các ràng buộc scheduling cho phép.

Kiểm tra UID của Pod thay thế:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount
~~~

Việc xóa Pod không đồng nghĩa container cũ được restart. Pod mới có filesystem writable layer mới; dữ liệu chỉ lưu trong filesystem tạm của Pod cũ có thể mất. Nếu ứng dụng cần dữ liệu tồn tại qua lần thay Pod, cần thiết kế PVC, database hoặc object storage.

Thử so sánh với một Pod không có controller trong namespace lab:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unmanaged-pod
  namespace: self-healing-lab
spec:
  containers:
    - name: pause
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Áp dụng, xóa Pod rồi quan sát:

~~~bash
kubectl apply -f unmanaged-pod.yaml
kubectl delete pod unmanaged-pod -n self-healing-lab
kubectl get pod unmanaged-pod -n self-healing-lab
~~~

Kết quả mong đợi là Pod không được tạo lại. Pod object độc lập không có controller chịu trách nhiệm duy trì số lượng. Đây là lý do workload ứng dụng thường được quản lý bằng Deployment, StatefulSet, Job hoặc DaemonSet.

## Bài 5: Mô phỏng node bị loại khỏi placement bằng taint

Bài này minh họa tác động của NoSchedule và NoExecute trên một worker node. Đây là mô phỏng có kiểm soát về cơ chế scheduling/eviction, không phải mô phỏng hoàn chỉnh việc phần cứng mất nguồn.

Chỉ thực hiện trên cluster lab riêng có ít nhất hai worker node và đủ capacity trên node còn lại. Taint NoExecute có thể eviction các Pod không có toleration trên node mục tiêu; không dùng trên node dùng chung hoặc production.

Trước tiên, scale Deployment lên ba replica để dễ quan sát:

~~~bash
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get nodes -o wide
~~~

Trong manifest, Pod mẫu có thể được cấu hình toleration NoExecute 30 giây cho key lab này. Toleration NoExecute cho phép Pod hiện tại ở lại trong 30 giây; Pod không có toleration NoSchedule sẽ không được scheduler đặt mới lên node đó.

Với Deployment mẫu ở trên, nếu muốn chạy mô phỏng này, thêm phần sau vào spec.template.spec.tolerations rồi apply lại manifest trước khi thêm taint:

~~~yaml
tolerations:
  - key: lab.example.com/node-unavailable
    operator: Equal
    value: "true"
    effect: NoExecute
    tolerationSeconds: 30
~~~

Áp dụng thay đổi và đợi rollout hoàn tất:

~~~bash
kubectl apply -f self-healing-demo.yaml
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
~~~

Đọc lại vị trí Pod sau rollout, rồi chọn một worker node đang chạy ít nhất một Pod self-heal-demo. Kiểm tra các workload khác trên node đó. Không chọn control-plane node.

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Sau đó thêm hai taint có cùng key nhưng khác effect:

~~~bash
kubectl taint node <worker-node> lab.example.com/node-unavailable=true:NoSchedule
kubectl taint node <worker-node> lab.example.com/node-unavailable=true:NoExecute
~~~

Sau khi thêm taint, quan sát:

~~~bash
kubectl get nodes
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide -w
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

Kết quả mong đợi:

- Node mang taint NoSchedule và không nhận Pod mới không có toleration tương ứng.
- Pod hiện có với toleration NoExecute 30 giây có thể tiếp tục chạy trong thời gian toleration.
- Sau khi hết thời gian, Pod bị eviction.
- ReplicaSet tạo Pod thay thế.
- Scheduler đặt Pod mới lên node khỏe còn đủ capacity.
- Pod thay thế có UID mới và Deployment quay về số replica mong muốn.

Nếu Pod không được tạo lại, kiểm tra node còn lại có đủ requests/allocatable, Pod affinity, taint/toleration, quota và Pod IP capacity hay không.

Gỡ taint ngay sau khi quan sát xong:

~~~bash
kubectl taint node <worker-node> lab.example.com/node-unavailable:NoSchedule-
kubectl taint node <worker-node> lab.example.com/node-unavailable:NoExecute-
kubectl get nodes
~~~

Taint mô phỏng này có thể tác động đến mọi Pod trên node mục tiêu, kể cả agent hệ thống không có toleration tương ứng. Chỉ dùng worker dành riêng cho lab. Không thêm toleration NoSchedule cho ứng dụng trong bài này, vì mục tiêu là ngăn scheduler đặt Pod mới lên node đang bị loại khỏi placement.

## Bài 6: Mô phỏng worker node mất kết nối trong cluster Kind riêng

Taint ở bài trước kiểm tra cơ chế scheduling và eviction. Để quan sát quá trình node thật sự mất kết nối, có thể dùng cluster Kind riêng với một control plane và hai worker.

Tạo file kind-multi-node.yaml:

~~~yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
~~~

Tạo cluster riêng:

~~~bash
kind create cluster --name self-healing-lab --config kind-multi-node.yaml
kubectl config use-context kind-self-healing-lab
kubectl get nodes -o wide
~~~

Tạo namespace và áp dụng manifest ứng dụng ở phần trước. Scale lên ba replica:

~~~bash
kubectl create namespace self-healing-lab
kubectl apply -f self-healing-demo.yaml
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Xác nhận ba Pod được phân bố trên các worker và worker còn lại có đủ capacity. Preferred pod anti-affinity trong manifest khuyến khích phân tán Pod theo hostname nhưng không bắt buộc. Nếu cả ba Pod cùng nằm trên một worker, hãy điều chỉnh placement hoặc tạo lại lab để có phân bố phù hợp trước khi thử.

Tìm tên container Kind tương ứng với worker node:

~~~bash
docker ps --filter "label=io.x-k8s.kind.cluster=self-healing-lab" --format "{{.Names}}"
~~~

Trong Kind, tên container worker thường theo dạng self-healing-lab-worker và self-healing-lab-worker2. Đối chiếu danh sách container với node name từ kubectl get nodes. Chỉ chọn worker, giữ control-plane hoạt động để API server vẫn truy cập được.

Dừng container của một worker để mô phỏng node mất nguồn/mất kết nối:

~~~bash
docker stop <kind-worker-container>
~~~

Theo dõi node, Pod và Events:

~~~bash
kubectl get nodes -w
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide -w
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

Diễn biến có thể gồm:

1. Node ngừng gửi heartbeat/Lease.
2. Sau thời gian phát hiện node failure, condition của node chuyển NotReady hoặc Unknown.
3. Control plane thêm taint not-ready hoặc unreachable.
4. Pod trên node lỗi có thể giữ trạng thái Unknown trong thời gian toleration.
5. Sau khi eviction diễn ra, ReplicaSet tạo Pod thay thế.
6. Scheduler đặt Pod thay thế lên worker còn khỏe nếu còn đủ capacity và thỏa ràng buộc.
7. Deployment trở lại đủ replica Ready sau khi container khởi động và probe thành công.

Thời gian chờ phụ thuộc node-monitor-grace-period, taint eviction, tolerationSeconds và cấu hình cluster. Pod được tạo qua API thường có toleration 300 giây cho taint not-ready/unreachable nếu không được cấu hình khác. Không đánh giá bài thực hành thất bại chỉ vì Pod chưa được thay thế ngay khi node vừa dừng.

Sau khi quan sát Pod thay thế và trạng thái Deployment, khởi động lại worker:

~~~bash
docker start <kind-worker-container>
kubectl get nodes -w
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Xác nhận node trở lại Ready, các DaemonSet trên node hoạt động lại và không còn workload lab ở trạng thái bất thường. Nếu worker được khôi phục sau khi Pod cũ đã bị eviction, Pod mới có thể tiếp tục chạy trên node còn lại; Kubernetes không bắt buộc đưa chúng quay lại node vừa phục hồi.

## Bài 7: So sánh drain có chủ đích với node failure

Drain là thao tác bảo trì tự nguyện. Node failure là sự cố ngoài ý muốn. Cả hai có thể dẫn đến Pod được tạo lại, nhưng đường xử lý và tác động đến PDB khác nhau.

Tạo PDB cho Deployment ba replica:

~~~bash
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
~~~

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: self-heal-demo-pdb
  namespace: self-healing-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: self-heal-demo
~~~

Áp dụng và kiểm tra ngân sách:

~~~bash
kubectl apply -f self-heal-demo-pdb.yaml
kubectl get pdb -n self-healing-lab
~~~

Trong cluster nhiều worker, chọn một worker node đang chạy Pod lab. Cordon rồi drain worker đó:

~~~bash
kubectl cordon <worker-node>
kubectl drain <worker-node> --ignore-daemonsets --timeout=5m
~~~

Drain dùng Eviction API và tôn trọng PDB. Nếu PDB không cho phép gián đoạn thêm, drain có thể bị chặn cho đến khi có đủ Pod healthy hoặc ngân sách thay đổi. Các Pod DaemonSet được bỏ qua bằng tùy chọn ignore-daemonsets; chúng được quản lý theo vòng đời riêng.

Kiểm tra Pod replacement và trạng thái ứng dụng, sau đó uncordon:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get pdb -n self-healing-lab
kubectl uncordon <worker-node>
~~~

So sánh với node failure:

| Thuộc tính | Drain | Node failure |
| --- | --- | --- |
| Nguyên nhân | Bảo trì có kế hoạch | Mất nguồn, mạng, kubelet hoặc hạ tầng |
| Cơ chế | Eviction API | Node condition, taint và eviction sau thời gian chờ |
| PDB | Được Eviction API kiểm tra | Không thể ngăn gián đoạn ngoài ý muốn |
| Graceful shutdown | Kubelet có thể xử lý nếu node còn hoạt động | Không bảo đảm nếu node mất đột ngột |
| Thời điểm tạo Pod thay thế | Thường bắt đầu sau eviction | Có thể chậm do node failure detection và toleration |
| Rủi ro | Drain bị chặn hoặc Pod không di chuyển được | Pod cũ có thể còn chạy khi mạng phân vùng; volume có thể chưa detach |

PDB giúp kiểm soát bảo trì chủ động. Nó không phải cơ chế HA thay cho replica, topology spread hoặc capacity dự phòng.

## Khác biệt giữa Deployment, StatefulSet, Job và DaemonSet

Không phải mọi workload đều tạo bản thay thế theo cùng cách.

| Workload | Hành vi khi Pod thất bại/mất | Điều cần xác minh |
| --- | --- | --- |
| Deployment/ReplicaSet | Duy trì số replica; tạo Pod mới khi Pod cũ bị xóa | Số replica Ready, Pod UID, placement và Service endpoints |
| StatefulSet | Tạo lại Pod theo ordinal và danh tính ổn định | PVC cũ, attach/detach, dữ liệu, fencing và thứ tự khởi động |
| Job | Retry Pod theo backoffLimit và trạng thái Job | Số lần thử, side effect, idempotency và checkpoint |
| CronJob | Tạo Job theo lịch; Job quản lý Pod | concurrencyPolicy, missed schedule và job history |
| DaemonSet | Duy trì Pod trên mỗi node đủ điều kiện | Pod agent trên node mới và node bị mất |
| Pod độc lập | Không có controller tự tạo lại sau khi bị xóa | Cần chuyển sang controller phù hợp nếu muốn duy trì |

### Stateful workload và nguy cơ hai tiến trình cùng ghi

StatefulSet thường giữ tên Pod theo ordinal, ví dụ database-0. Khi Pod được tạo lại, tên có thể giống cũ nhưng UID khác. PVC gắn với ordinal có thể được sử dụng lại. Tuy nhiên, volume attach/detach có thể mất thời gian và bị giới hạn bởi CSI driver, access mode hoặc zone.

Nếu node cũ chỉ bị phân vùng mạng nhưng tiến trình vẫn chạy và có quyền ghi dữ liệu, việc tạo Pod thay thế ở node khác có thể gây hai tiến trình cùng ghi. Với database hoặc hệ thống lưu trữ có trạng thái, cần cơ chế fencing, lease, quorum hoặc bảo vệ ở tầng storage/application trước khi cho instance mới nhận quyền ghi.

Không xóa PVC chỉ để Pod mới khởi động được. Trước tiên cần xác định dữ liệu nào phải giữ, volume đã detach chưa, backend storage có hỗ trợ attach an toàn và quy trình phục hồi của ứng dụng.

### Job và xử lý trùng

Job có thể tạo Pod mới khi Pod trước thất bại, nhưng không bảo đảm công việc chỉ chạy đúng một lần. Nếu worker đã gửi side effect ra hệ thống ngoài rồi mới mất node trước khi ghi nhận hoàn tất, lần retry có thể thực hiện lại thao tác đó.

Ứng dụng xử lý Job nên dùng idempotency key, checkpoint hoặc transaction phù hợp. Quan sát số lần thử và trạng thái Job:

~~~bash
kubectl get jobs,pods -n self-healing-lab
kubectl describe job <job-name> -n self-healing-lab
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

## Thu thập bằng chứng để xác nhận tự phục hồi

Không chỉ dựa vào trạng thái Running. Cần thu thập bằng chứng từ nhiều lớp:

| Bằng chứng | Lệnh hoặc nguồn | Câu hỏi |
| --- | --- | --- |
| Desired/current replicas | kubectl get deployment | Controller có đủ số Pod mong muốn không? |
| Pod UID và node | kubectl get pods -o wide | Đây là Pod cũ hay Pod thay thế? Pod đang ở node nào? |
| Restart count | kubectl get pod -o jsonpath | Container có restart trong cùng Pod không? |
| Probe và termination event | kubectl describe pod | Vì sao kubelet kết thúc container? |
| Previous container logs | kubectl logs --previous | Tiến trình trước restart đã ghi gì? |
| Controller history | kubectl get rs | ReplicaSet nào đã tạo Pod thay thế? |
| Node condition/taint | kubectl describe node | Node có NotReady, Unknown hoặc pressure condition không? |
| Scheduling | Pod events | Pod mới có Pending vì thiếu tài nguyên hoặc placement không? |
| Service endpoints | kubectl get endpointslice | Chỉ Pod Ready có được đưa vào endpoint không? |
| Application health | metrics, logs, traces | Request và nghiệp vụ đã phục hồi chưa? |

Các lệnh tổng hợp:

~~~bash
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide
kubectl get nodes
kubectl get pdb -n self-healing-lab
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app --previous
kubectl get endpointslice -n self-healing-lab
~~~

Trong cluster lớn, lọc theo namespace, label và khoảng thời gian để tránh nhầm sự kiện của workload khác. Nên lưu Pod UID, node name, image version, timestamp và release ID trong incident timeline.

## Chẩn đoán khi không thấy Pod thay thế

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Container restart nhưng Pod UID không đổi | kubelet restart container theo restartPolicy hoặc liveness | restartCount, probe events và container state |
| Pod NotReady nhưng không restart | readiness probe thất bại | Probe config, dependency và EndpointSlice |
| Pod bị xóa nhưng không có Pod mới | Pod độc lập hoặc controller không còn desired replicas | ownerReferences, Deployment/ReplicaSet status |
| Pod mới Pending | Thiếu capacity, quota hoặc ràng buộc placement | FailedScheduling event, requests, taints, affinity, PVC |
| Node NotReady nhưng Pod chưa bị xóa | Node failure detection/toleration chưa hết | Node condition, taint và tolerationSeconds |
| Pod replacement không Ready | Image pull, startup, probe, config hoặc dependency lỗi | describe Pod, logs, events và Secret references |
| PVC không attach | Volume còn gắn node cũ, topology hoặc CSI lỗi | PVC/PV events, VolumeAttachment và CSI logs |
| Service vẫn không phục hồi | Không có endpoint Ready hoặc ứng dụng lỗi nghiệp vụ | EndpointSlice, readiness, request metrics và traces |
| Job chạy trùng side effect | Retry sau khi mất node hoặc timeout không rõ kết quả | Idempotency, checkpoint và transaction |
| Node trở lại nhưng agent thiếu | DaemonSet chưa chạy hoặc node chưa đủ điều kiện | DaemonSet status, taint/toleration và node labels |

Khi Pod Pending, không tăng replica vô hạn. Xác định scheduler đang thiếu loại tài nguyên nào và node pool có thể cung cấp capacity thay thế hay không. Nếu không có node phù hợp, controller vẫn có thể tạo Pod nhưng scheduler không thể đặt nó vào trạng thái Running.

## Tiêu chí hoàn tất bài thực hành

| Bài | Bằng chứng cần thu được | Kết quả đạt |
| --- | --- | --- |
| Readiness failure | Ready condition, restartCount và EndpointSlice | Pod NotReady, không restart, endpoint không còn nhận traffic |
| Liveness failure | Event probe, restartCount và Pod UID | Container restart trong cùng Pod, Pod UID giữ nguyên |
| Process exit | Terminated state và restartCount | kubelet khởi động lại container trong cùng Pod |
| Pod deletion | ReplicaSet, Pod name và UID | Controller tạo Pod mới với UID khác |
| Node taint simulation | Node taint, Pod events và node placement | Pod bị eviction sau toleration, Pod mới được đặt lên node khỏe |
| Node failure | Node NotReady/Unknown, eviction và replacement Pod | Workload phục hồi trên node còn khỏe khi đủ capacity |
| Drain/PDB | disruptionsAllowed và drain result | Eviction tự nguyện tôn trọng PDB |
| Stateful/Job review | PVC, retry count và dữ liệu nghiệp vụ | Có phương án tránh mất dữ liệu hoặc side effect trùng |

Ghi lại trước/sau cho mỗi bài: Pod name, UID, node, restartCount, Ready condition, số replica available và timestamp. Một lần phục hồi được coi là hoàn tất khi workload đạt trạng thái mong muốn và service/business health trở lại, không chỉ khi Pod mới xuất hiện.

## Dọn dẹp môi trường lab

Nếu chỉ chạy các bài trong cluster hiện tại, xóa namespace lab sau khi đã lưu kết quả:

~~~bash
kubectl delete namespace self-healing-lab
~~~

Nếu đã tạo Kind cluster riêng, chuyển về context phù hợp trước khi xóa:

~~~bash
kubectl config get-contexts
kind delete cluster --name self-healing-lab
~~~

Lệnh xóa Kind cluster sẽ xóa cluster lab cùng các workload và dữ liệu nằm trong đó. Không chạy lệnh này với cluster khác tên hoặc context production.

## Nguyên tắc vận hành

- Phân biệt container restart, Pod replacement và node recovery bằng Pod UID, restartCount và node placement.
- Dùng readiness để điều khiển traffic, liveness để phát hiện tiến trình cần restart và startup probe cho ứng dụng khởi động chậm.
- Đặt probe theo khả năng phục hồi thực tế; tránh liveness phụ thuộc trực tiếp vào dịch vụ bên ngoài.
- Dùng Deployment, StatefulSet, Job hoặc DaemonSet đúng với vòng đời workload.
- Dự phòng capacity và topology để Pod thay thế có nơi chạy.
- Hiểu node failure detection, taint và toleration trước khi đặt kỳ vọng về thời gian phục hồi.
- Dùng PDB để bảo vệ voluntary disruption; không xem PDB là bảo vệ trước node failure.
- Kiểm tra PVC, attach/detach, fencing và idempotency cho workload có trạng thái.
- Theo dõi logs, metrics, events, EndpointSlice và application SLO để xác nhận phục hồi.
- Thử failure injection trong môi trường riêng, có kế hoạch khôi phục và dọn dẹp.

Cơ chế tự phục hồi của Kubernetes là sự phối hợp giữa kubelet, node controller, scheduler và workload controller. kubelet có thể restart container trong cùng Pod; ReplicaSet/Deployment tạo Pod mới khi thiếu replica; node controller và eviction xử lý Pod trên node mất kết nối; scheduler tìm node phù hợp cho Pod thay thế. Hệ thống chỉ thực sự phục hồi khi Pod mới Ready, service có endpoint khỏe, dữ liệu còn nhất quán và ứng dụng tiếp tục đáp ứng yêu cầu nghiệp vụ.
