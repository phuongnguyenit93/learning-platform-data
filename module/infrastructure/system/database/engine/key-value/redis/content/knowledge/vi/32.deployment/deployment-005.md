# Kubernetes: StatefulSet, Service và khám phá nút trong Redis

## 1. Bài toán triển khai Redis trên Kubernetes

Redis là hệ thống dữ liệu khóa–giá trị có các cấu trúc String, Hash, Set, Sorted Set và Streams. Khi ứng dụng dùng Redis làm cache hoặc lưu trạng thái cần độ bền, việc chạy Redis trong Kubernetes phải giải quyết đồng thời ba vấn đề:

1. **Danh tính ổn định của từng tiến trình Redis** để các nút nhận ra nhau sau khi Pod được tạo lại.
2. **Định tuyến kết nối** từ ứng dụng tới đúng nút, nhất là khi Redis Cluster phân chia 16.384 hash slot.
3. **Lưu dữ liệu và cấu hình cụm** qua vòng đời của Pod, đồng thời xử lý failover, mở rộng và cập nhật có kiểm soát.

Bài này tập trung vào ba thành phần Kubernetes: **StatefulSet**, **Service** và **DNS/khám phá nút**. Ví dụ sử dụng **Redis Cluster gồm 6 tiến trình Redis** (thường khởi tạo thành 3 master và 3 replica), Redis 7.4, namespace `redis-demo`. Đây là cấu hình minh họa để học và thử nghiệm trong cụm Kubernetes có StorageClass cấp được volume. Môi trường production cần bổ sung chính sách mạng, TLS, giám sát, sao lưu, kế hoạch nâng cấp và kiểm tra đặt replica trên các failure domain khác nhau.

Sau bài học, người đọc có thể:

- Phân biệt danh tính Pod, địa chỉ Pod, địa chỉ Service và topology của Redis Cluster.
- Xây dựng StatefulSet với volume riêng cho từng Redis Pod.
- Dùng headless Service để phân giải tên DNS của từng nút, hiểu vai trò của Service dạng ClusterIP.
- Khởi tạo cụm, kiểm tra Redis Cluster, và chẩn đoán các lỗi DNS, kết nối hoặc mất quorum.
- Giải thích vì sao tăng số replica của StatefulSet chưa đồng nghĩa với mở rộng dữ liệu Redis.

## 2. Chọn mô hình Redis trước khi chọn Kubernetes resource

| Mô hình Redis | Cấu trúc | Cách client tìm nút phục vụ | Vai trò của Kubernetes |
|---|---|---|---|
| **Standalone** | Một Redis chính, không có phân mảnh hoặc failover tự động | Kết nối tới một endpoint cố định | StatefulSet 1 replica và Service ClusterIP thường đủ |
| **Primary + replica, Sentinel** | Replication và Sentinel giám sát, bầu primary mới | Client tương thích Sentinel hỏi Sentinel để biết primary hiện tại | StatefulSet, headless Service cho địa chỉ nút; Service chỉ trỏ primary cần cơ chế cập nhật selector hoặc controller |
| **Redis Cluster** | Phân mảnh 16.384 hash slot, replication và failover do Redis Cluster quản lý | Redis Cluster client học bản đồ slot từ Redis và xử lý chuyển hướng `MOVED`/`ASK` | StatefulSet cung cấp Pod ổn định; headless Service cung cấp DNS; Redis tự duy trì quan hệ giữa các nút |

**Kubernetes không tự biến nhiều Pod Redis thành một Redis Cluster.** StatefulSet chỉ tạo Pod, volume và danh tính mạng theo thứ tự xác định. Redis Cluster cần được khởi tạo bằng công cụ Redis hoặc một controller/operator có khả năng quản lý cụm.

Trong Redis Cluster, số replica của **StatefulSet** là tổng số Pod, còn từ “replica” của **Redis** chỉ một nút sao chép dữ liệu từ master. Hai khái niệm này không tương đương: cấu hình `replicas: 6` cho StatefulSet không tự tạo 3 master + 3 replica trong Redis.

## 3. StatefulSet cung cấp danh tính và storage như thế nào?

Giả sử có StatefulSet tên `redis`, thuộc namespace `redis-demo`, với `replicas: 6`. Kubernetes đặt tên Pod theo ordinal:

| Pod | Tên DNS khi dùng headless Service `redis-headless` | PersistentVolumeClaim do StatefulSet tạo |
|---|---|---|
| `redis-0` | `redis-0.redis-headless.redis-demo.svc.cluster.local` | `data-redis-0` |
| `redis-1` | `redis-1.redis-headless.redis-demo.svc.cluster.local` | `data-redis-1` |
| `redis-2` | `redis-2.redis-headless.redis-demo.svc.cluster.local` | `data-redis-2` |
| `redis-3` | `redis-3.redis-headless.redis-demo.svc.cluster.local` | `data-redis-3` |
| `redis-4` | `redis-4.redis-headless.redis-demo.svc.cluster.local` | `data-redis-4` |
| `redis-5` | `redis-5.redis-headless.redis-demo.svc.cluster.local` | `data-redis-5` |

Tên DNS giả định cluster domain mặc định `cluster.local`; nếu cụm Kubernetes dùng cluster domain khác thì thay phần hậu tố tương ứng.

StatefulSet bảo đảm **tên Pod và liên kết với PVC theo ordinal** ổn định. Khi `redis-2` bị thay thế, Pod mới vẫn có tên `redis-2` và thường gắn lại PVC `data-redis-2`. Tuy nhiên, **địa chỉ IP của Pod có thể thay đổi** và Redis node ID không phải là tên Pod:

- Redis lưu node ID, quan hệ peer và thông tin cluster trong file `nodes.conf` do Redis tự quản lý. Ví dụ đặt file này trong `/data` để tồn tại qua lần khởi động lại.
- Redis lưu RDB/AOF trong volume dữ liệu nếu được cấu hình persistence.
- Kubernetes Service/DNS giúp tìm địa chỉ IP hiện tại của Pod theo tên ổn định.
- Redis Cluster vẫn phải trao đổi trạng thái bằng cluster bus và cập nhật thông tin thành viên khi IP thay đổi. Tên DNS ổn định không bảo đảm mọi tình huống thay IP đều tự phục hồi hoàn toàn.

Với `volumeClaimTemplates`, mỗi Pod được cấp PVC riêng. **Không dùng một volume chung có thể ghi cho toàn bộ Pod Redis** để thay thế cơ chế replication của Redis. Cần storage có hành vi phù hợp workload, hỗ trợ gắn lại volume khi Pod được lên lịch sang node khác, và có phương án backup/restore riêng.

## 4. Headless Service, ClusterIP Service và hai lớp khám phá

### 4.1. Headless Service ánh xạ tên nút thành địa chỉ Pod

Một Service khai báo `clusterIP: None` được gọi là *headless Service*. Nó không tạo một IP ảo để cân bằng tải các kết nối Redis. Thay vào đó, DNS của Kubernetes trả về địa chỉ của các endpoint/Pod phù hợp. Khi StatefulSet có `serviceName: redis-headless`, từng Pod còn có tên ổn định theo mẫu:

~~~text
<pod-name>.<headless-service>.<namespace>.svc.<cluster-domain>
redis-0.redis-headless.redis-demo.svc.cluster.local
~~~

Các giá trị quan trọng phải khớp nhau: tên `StatefulSet.spec.serviceName`, tên headless Service và nhãn Pod khớp `Service.spec.selector`.

Thông thường, DNS record của Pod/endpoint phụ thuộc trạng thái Ready. Trong quy trình bootstrap, có thể xảy ra vòng lặp: Redis chưa tìm được peer nên chưa Ready, DNS lại chưa công bố peer vì chưa Ready. Thuộc tính `publishNotReadyAddresses: true` trên headless Service giúp DNS công bố các Pod ngay cả khi chưa Ready. Chỉ dùng cách này cho kênh khám phá peer; nó **không phải xác nhận Pod đã sẵn sàng nhận lưu lượng ứng dụng**.

### 4.2. ClusterIP Service dùng làm điểm vào, không đại diện cho mọi hash slot

Một Service `redis-seed` loại ClusterIP có thể chọn tất cả Pod Redis và trả về một Pod đang Ready khi client mở kết nối đầu tiên. Cách này phù hợp làm **seed endpoint** cho client hiểu Redis Cluster. Khi đã kết nối:

1. Client lấy bản đồ hash slot qua giao thức Redis (ví dụ `CLUSTER SLOTS` hoặc `CLUSTER SHARDS`).
2. Client giao tiếp trực tiếp với nút đang nắm slot của khóa.
3. Nếu topology thay đổi, Redis trả `MOVED` hoặc `ASK`; client Cluster cập nhật tuyến kết nối.

Vì thế, **không dùng Service ClusterIP cân bằng tải thông thường như một endpoint duy nhất cho client không hỗ trợ Redis Cluster**. Một yêu cầu `GET` đến Pod ngẫu nhiên có thể bị chuyển hướng tới Pod khác. Client phải truy cập được những endpoint mà Redis công bố; hostname `*.svc.cluster.local` chỉ có thể phân giải trong phạm vi mạng/DNS phù hợp.

### 4.3. Kubernetes DNS không thay Redis Cluster gossip

~~~mermaid
flowchart TD
    C["Ứng dụng dùng Redis Cluster client"] -->|"1. Kết nối đầu tiên"| S["Service redis-seed (ClusterIP)"]
    S --> P0["redis-0"]
    S --> P1["redis-1"]
    S --> P2["redis-2 ... redis-5"]
    C -.->|"2. CLUSTER SHARDS / MOVED / ASK"| N["Các endpoint Redis theo hash slot"]
    N --> P0
    N --> P1
    N --> P2
    D["DNS headless redis-headless"] -.->|"Tên ổn định → IP hiện tại"| P0
    D -.-> P1
    D -.-> P2
    P0 <-->|"Cluster bus TCP 16379"| P1
    P1 <-->|"Cluster bus TCP 16379"| P2
~~~

Hai lớp khám phá có nhiệm vụ riêng:

- **Kubernetes DNS**: phân giải tên Pod hoặc Service thành địa chỉ mạng đang có.
- **Redis Cluster**: quyết định nút nào sở hữu slot, nút nào là master/replica, nhận diện lỗi và điều phối failover qua cluster bus.

Với port Redis thông thường `6379`, cluster bus mặc định dùng `16379` (port dịch vụ cộng 10.000; ví dụ cấu hình bên dưới đặt rõ giá trị này). Các Redis Pod phải liên lạc được với nhau trên **cả hai cổng**. Chỉ mở cổng 6379 có thể khiến `PING` thành công nhưng cluster không hội tụ.

## 5. Triển khai Redis Cluster mẫu bằng StatefulSet

Ví dụ dưới đây dành cho cụm Kubernetes có DNS hoạt động, StorageClass mặc định, đủ tài nguyên và tối thiểu một vài worker node. Ba master và ba replica chỉ thực sự chịu được lỗi theo yêu cầu khi việc phân bố Pod, vai trò Redis và failure domain được thiết kế, kiểm tra cẩn thận.

### 5.1. Chuẩn bị namespace và Secret

Ví dụ dùng chung một mật khẩu để xác thực client và replication, lưu trong Kubernetes Secret. Các lệnh sau chạy trên máy có `kubectl` và `openssl`; file chứa mật khẩu chỉ là tệp tạm trên máy quản trị:

~~~bash
kubectl create namespace redis-demo
umask 077
openssl rand -hex 32 | tr -d '\n' > redis.password
kubectl -n redis-demo create secret generic redis-auth \
  --from-file=password=redis.password
rm redis.password
~~~

Mật khẩu dạng hexadecimal giúp ví dụ sinh cấu hình Redis đơn giản, không phải xử lý escaping ký tự đặc biệt. Kubernetes Secret được mã hóa base64 ở dạng manifest, **base64 không phải cơ chế bảo mật**; ở production cần bật bảo vệ Secret tại nơi lưu trữ, giới hạn RBAC và cân nhắc secret manager. Tránh commit mật khẩu hoặc đưa mật khẩu thật vào tài liệu.

### 5.2. Manifest ConfigMap, hai Service và StatefulSet

Lưu manifest sau thành `redis-cluster.yaml` để chạy thử. Các giá trị CPU, RAM, dung lượng volume và chính sách eviction chỉ mang tính minh họa; cần định cỡ theo dataset, persistence và tốc độ ghi.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-config
  namespace: redis-demo
data:
  redis.conf: |
    bind 0.0.0.0
    protected-mode yes
    port 6379
    dir /data
    appendonly yes
    appendfsync everysec
    maxmemory 256mb
    maxmemory-policy noeviction
    cluster-enabled yes
    cluster-config-file /data/nodes.conf
    cluster-node-timeout 5000
    cluster-port 16379
    include /run/redis-auth/redis.conf
---
apiVersion: v1
kind: Service
metadata:
  name: redis-headless
  namespace: redis-demo
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: redis-cluster
  ports:
    - name: redis
      port: 6379
      targetPort: redis
    - name: cluster-bus
      port: 16379
      targetPort: cluster-bus
---
apiVersion: v1
kind: Service
metadata:
  name: redis-seed
  namespace: redis-demo
spec:
  type: ClusterIP
  selector:
    app: redis-cluster
  ports:
    - name: redis
      port: 6379
      targetPort: redis
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis
  namespace: redis-demo
spec:
  serviceName: redis-headless
  replicas: 6
  podManagementPolicy: Parallel
  selector:
    matchLabels:
      app: redis-cluster
  template:
    metadata:
      labels:
        app: redis-cluster
    spec:
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 999
        runAsGroup: 999
        fsGroup: 999
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: redis-cluster
      containers:
        - name: redis
          image: redis:7.4
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              umask 077
              printf 'requirepass %s\nmasterauth %s\n' \
                "$REDISCLI_AUTH" "$REDISCLI_AUTH" \
                > /run/redis-auth/redis.conf
              exec redis-server /etc/redis/redis.conf \
                --cluster-announce-ip "$POD_IP" \
                --cluster-announce-hostname "$POD_NAME.redis-headless.$POD_NAMESPACE.svc.cluster.local" \
                --cluster-preferred-endpoint-type hostname
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
            - name: REDISCLI_AUTH
              valueFrom:
                secretKeyRef:
                  name: redis-auth
                  key: password
          ports:
            - name: redis
              containerPort: 6379
            - name: cluster-bus
              containerPort: 16379
          startupProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 5
          livenessProbe:
            exec:
              command: ["sh", "-ec", 'test "$(redis-cli ping)" = PONG']
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: config
              mountPath: /etc/redis
              readOnly: true
            - name: runtime-auth
              mountPath: /run/redis-auth
            - name: data
              mountPath: /data
      volumes:
        - name: config
          configMap:
            name: redis-config
        - name: runtime-auth
          emptyDir:
            medium: Memory
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 10Gi
~~~

Giải thích các lựa chọn trọng tâm:

- `serviceName: redis-headless` kết hợp với headless Service tạo DNS cho các Pod `redis-0` đến `redis-5`.
- `podManagementPolicy: Parallel` cho phép tạo đồng thời các Pod để chuẩn bị bootstrap. Việc này không đồng nghĩa Redis Cluster được khởi tạo tự động.
- `volumeClaimTemplates` tạo PVC riêng cho mỗi ordinal; `/data/nodes.conf`, AOF và dữ liệu nằm trên storage riêng của từng Pod. **Không chỉnh sửa thủ công `nodes.conf` khi Redis đang chạy**.
- `POD_IP` lấy qua Downward API giúp Redis công bố IP hiện tại trên cluster bus. `cluster-announce-hostname` và `cluster-preferred-endpoint-type hostname` (Redis 7+) ưu tiên công bố DNS của Pod cho Cluster client. Client vẫn cần truy cập được địa chỉ và cổng Redis được công bố.
- `REDISCLI_AUTH` lấy từ Secret; lúc khởi động, container tạo một file cấu hình xác thực trong `emptyDir` ở RAM với quyền hạn chế. Lệnh khởi động Redis không đưa mật khẩu trực tiếp vào đối số của tiến trình.
- `maxmemory-policy noeviction` làm Redis từ chối một số lệnh ghi khi vượt ngưỡng bộ nhớ thay vì xóa khóa; phù hợp với ví dụ có dữ liệu cần giữ. Nếu Redis chỉ làm cache, phải cân nhắc chính sách eviction và mục tiêu cache hit theo nhu cầu thực tế.
- `topologySpreadConstraints` cố gắng dàn Pod giữa các node; `ScheduleAnyway` **không bảo đảm** tách được master và replica trên các node/zone khác nhau. Cần kiểm tra vai trò Redis sau bootstrap và thiết kế scheduler thích hợp khi đòi hỏi HA.

Các probe dùng lệnh `PING` đã xác thực để kiểm tra tiến trình có phản hồi. **PING trả `PONG` không khẳng định cluster đã có đủ 16.384 slot hoặc đang phục vụ dữ liệu thành công.** Nếu muốn readiness phụ thuộc `cluster_state:ok`, cần thiết kế bootstrap riêng để tránh kẹt vòng lặp Pod chưa Ready → không khám phá được peer → chưa tạo cluster. Trong manifest mẫu, ứng dụng chỉ kết nối sau khi bước khởi tạo và kiểm tra cluster hoàn tất.

### 5.3. Áp dụng và kiểm tra Pod, PVC, DNS

~~~bash
kubectl apply -f redis-cluster.yaml

kubectl -n redis-demo rollout status statefulset/redis
kubectl -n redis-demo get pods -l app=redis-cluster -o wide
kubectl -n redis-demo get pvc
kubectl -n redis-demo get svc redis-headless redis-seed
kubectl -n redis-demo get endpointslice \
  -l kubernetes.io/service-name=redis-headless
~~~

Đến đây, các Pod đã chạy Redis ở chế độ cluster nhưng **chưa được ghép thành một cụm có slot**. Một số lệnh dữ liệu có thể trả `CLUSTERDOWN`; đó là trạng thái chờ bootstrap, không nhất thiết là lỗi cấu hình.

Kiểm tra phân giải DNS nội bộ bằng một Pod công cụ:

~~~bash
kubectl -n redis-demo run dns-check --rm -it \
  --restart=Never --image=busybox:1.36 -- \
  nslookup redis-0.redis-headless.redis-demo.svc.cluster.local
~~~

Lệnh `nslookup` phải phân giải được tên của Pod `redis-0` thành IP hiện tại. Nếu môi trường không dùng hậu tố `cluster.local`, cần thay bằng cluster domain thực tế. Ngoài DNS, hãy bảo đảm NetworkPolicy/CNI cho phép Redis Pod truy cập nhau trên TCP 6379 và 16379.

### 5.4. Khởi tạo 3 master và 3 replica

Thực hiện lệnh sau **một lần trên tập Pod mới, chưa có cluster cũ**, sau khi cả sáu Pod chạy và có thể phân giải DNS lẫn nhau:

~~~bash
kubectl -n redis-demo exec redis-0 -- \
  redis-cli --cluster create \
  redis-0.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-1.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-2.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-3.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-4.redis-headless.redis-demo.svc.cluster.local:6379 \
  redis-5.redis-headless.redis-demo.svc.cluster.local:6379 \
  --cluster-replicas 1 --cluster-yes
~~~

Lệnh chạy trong Pod có biến môi trường `REDISCLI_AUTH`, nên Redis CLI sử dụng mật khẩu của Secret. `--cluster-replicas 1` yêu cầu một replica cho mỗi master; Redis CLI chọn phân công cụ thể. Không được mặc định `redis-0`, `redis-1` và `redis-2` luôn là master: phải đọc topology thực tế.

**Không chạy lại `--cluster create` khi Pod bị restart hoặc khi cluster đã tồn tại.** Node ID và topology được Redis giữ trong file `nodes.conf` trên volume; chạy lại bootstrap trong môi trường còn dữ liệu/cluster cũ có thể thất bại hoặc làm rối quy trình khôi phục. Để bổ sung nút, dùng thủ tục Redis Cluster `add-node`/`reshard` thích hợp.

### 5.5. Kiểm tra trạng thái, phân mảnh và chuyển hướng

~~~bash
kubectl -n redis-demo exec redis-0 -- redis-cli cluster info
kubectl -n redis-demo exec redis-0 -- redis-cli cluster nodes
kubectl -n redis-demo exec redis-0 -- \
  redis-cli --cluster check \
  redis-0.redis-headless.redis-demo.svc.cluster.local:6379

kubectl -n redis-demo exec redis-0 -- \
  redis-cli -c -h redis-seed -p 6379 SET demo:deployment "hello"
kubectl -n redis-demo exec redis-0 -- \
  redis-cli -c -h redis-seed -p 6379 GET demo:deployment
~~~

Kết quả kỳ vọng:

- `cluster_state:ok`: cluster có thể phục vụ theo kiểm tra nội bộ Redis.
- `cluster_slots_assigned:16384` và không có slot chưa được gán.
- Danh sách `CLUSTER NODES` có sáu node ID với quan hệ master/replica phù hợp; các node giao tiếp được.
- Lệnh `SET`/`GET` với `redis-cli -c` thành công; tùy slot, client có thể theo chuyển hướng tới nút sở hữu slot.

Thử kết nối **không có `-c`** tới một Pod không sở hữu slot của khóa có thể thấy phản hồi dạng:

~~~text
MOVED 1234 redis-2.redis-headless.redis-demo.svc.cluster.local:6379
~~~

Số slot, tên node và vai trò trong ví dụ trên chỉ để minh họa; giá trị thực tế phụ thuộc hash của khóa và việc Redis phân công slot. `MOVED` là một phần của cơ chế định tuyến Redis Cluster, không phải một thông báo rằng Kubernetes Service bị lỗi.

## 6. Chu trình sự cố và thay đổi topology

### 6.1. Khi Pod bị xóa rồi tạo lại

Giả sử Kubernetes tái tạo Pod `redis-2`:

1. Kubernetes cố gắng sử dụng lại PVC `data-redis-2`; Pod mới giữ nguyên tên `redis-2`.
2. Pod có thể nhận IP mới; tên DNS trỏ sang IP mới sau khi endpoint và DNS được cập nhật.
3. Redis nạp `nodes.conf`, AOF/RDB từ `/data` và công bố thông tin IP/hostname đã cấu hình.
4. Các peer Redis Cluster phải trao đổi lại thông tin; ứng dụng có thể nhận `MOVED` hoặc gặp lỗi tạm thời trong giai đoạn chuyển tiếp.
5. Kiểm tra lại `CLUSTER NODES`, `CLUSTER INFO`, log và kết nối thực tế. Nếu peer vẫn giữ IP cũ hoặc không giao tiếp được, cần xử lý cluster membership theo trạng thái thực.

Kubernetes chỉ cung cấp hạ tầng để khởi động lại và gắn lại storage. Quyết định failover, đồng bộ dữ liệu và công bố owner của slot thuộc về Redis.

### 6.2. Khi một master không còn truy cập được

Redis Cluster có thể bầu một replica thành master nếu điều kiện quorum, kết nối và thời gian phát hiện lỗi cho phép. Một cụm **3 master + 3 replica** là bố cục thường gặp để chịu một số lỗi nút, nhưng không cam kết sẽ chịu được mọi cách mất hai node, mất cả zone hoặc phân vùng mạng. Nếu master và replica của nó nằm chung một worker node, mất worker node đó có thể mất cả bản gốc lẫn bản sao.

Để tăng độ sẵn sàng:

- Thiết kế node/zone affinity và topology spread sao cho master và replica không cùng failure domain quan trọng.
- Dùng `PodDisruptionBudget` phù hợp để hạn chế tác động của bảo trì tự nguyện, đồng thời nhớ rằng PDB không ngăn lỗi node và không điều khiển vai trò Redis.
- Theo dõi replication lag, số replica khỏe, quorum, cluster bus, số slot và hoạt động failover.
- Có backup độc lập; replication tự động không thay thế backup và không tránh được mọi dạng mất dữ liệu.

### 6.3. Scale StatefulSet không tự thực hiện Redis reshard

Lệnh:

~~~bash
kubectl -n redis-demo scale statefulset/redis --replicas=7
~~~

chỉ tạo thêm `redis-6` và PVC của nó. Node mới chưa tự nhận hash slot hoặc vai trò replica mong muốn. Cần dùng quy trình Redis Cluster để **add-node**, có thể **reshard** slot hoặc chỉ định nút làm replica; sau đó kiểm tra cluster và cập nhật chính sách đặt Pod.

Khi giảm số Pod, phải chuyển dữ liệu/slot, loại nút khỏi Redis Cluster một cách có kiểm soát **trước** khi scale down. Không xóa PVC như một cách “dọn cụm”: PVC chứa dữ liệu và node ID; chính sách giữ PVC sau scale down/xóa StatefulSet còn phụ thuộc cấu hình retention và phiên bản Kubernetes.

### 6.4. Rolling update và thay đổi cấu hình

StatefulSet hỗ trợ cập nhật Pod có thứ tự, nhưng việc đổi image, mật khẩu, port hay cấu hình cluster đều có thể ảnh hưởng quorum hoặc client. Trước rolling update, kiểm tra cluster đang khỏe, đã có replica đủ điều kiện và storage hoạt động. ConfigMap cập nhật không có nghĩa Redis tự đọc lại mọi tham số; nhiều thay đổi đòi restart hoặc cách áp dụng cấu hình riêng.

Nếu đổi mật khẩu đang dùng trong Redis Cluster, cần có kế hoạch xoay vòng toàn cụm: Secret mới được tạo không lập tức cập nhật giá trị biến môi trường trong Pod đang chạy. Trong production, nên dùng operator/chart được kiểm chứng và quy trình vận hành kiểm soát failover, nâng cấp và backup/restore.

## 7. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước xác minh hoặc hướng khắc phục |
|---|---|---|
| Pod `Pending`, PVC `Pending` | Không có StorageClass phù hợp, thiếu volume, quota hoặc ràng buộc scheduler | `kubectl describe pod`, `kubectl describe pvc`; kiểm tra provisioner và dung lượng |
| `nslookup redis-0.redis-headless...` trả NXDOMAIN | Sai `serviceName`, namespace, selector, cluster domain hoặc DNS chưa cập nhật | Kiểm tra Service headless, Pod labels, EndpointSlice và CoreDNS; lưu ý DNS negative caching |
| Có sáu Pod Ready nhưng `CLUSTERDOWN` | Chưa chạy bootstrap, slot chưa đủ hoặc cluster mất quorum | `redis-cli cluster info` và `redis-cli --cluster check` |
| `PING` hoạt động nhưng cluster không hội tụ | Chặn TCP 16379, IP announce sai, kết nối mạng giữa các Pod lỗi | Kiểm tra NetworkPolicy/CNI, port client và cluster bus, `CLUSTER NODES`, log |
| Client nhận `MOVED` nhưng không theo được | Client không hỗ trợ Cluster hoặc không thể phân giải/truy cập endpoint được announce | Dùng Redis Cluster client; kiểm tra hostname/IP công bố và DNS/mạng của client |
| Client bên ngoài Kubernetes không kết nối được tới nút sau redirect | Redis công bố Pod IP hoặc DNS nội bộ không có tuyến truy cập từ ngoài cluster | Thiết kế ingress/proxy hỗ trợ Redis Cluster hoặc endpoint được công bố có thể truy cập từ bên ngoài; ClusterIP đơn lẻ không giải quyết redirect |
| Pod mới tạo lại nhưng peer vẫn trỏ tới IP cũ | Thông tin node/cluster bus chưa cập nhật sau chuyển Pod | Kiểm tra `cluster-announce-ip`, DNS, `nodes.conf` và gossip; thực hiện thủ tục repair nếu cần |
| Redis bị `OOMKilled` | Dung lượng thực tế và overhead AOF, replication, fork lớn hơn giới hạn container | Kiểm tra `kubectl describe pod`, Redis `INFO memory`; điều chỉnh `maxmemory` và giới hạn Pod với headroom |
| Dữ liệu hoặc cluster identity mất sau restart | `/data` không được gắn PVC, volume bị thay/xóa hoặc quy trình restore sai | Kiểm tra volumeMount, PVC ordinal, file AOF/RDB và `nodes.conf`; khôi phục từ backup thích hợp |

Một chuỗi kiểm tra nhanh:

~~~bash
kubectl -n redis-demo get pods -l app=redis-cluster -o wide
kubectl -n redis-demo get pvc
kubectl -n redis-demo get svc,endpointslice
kubectl -n redis-demo describe pod redis-0
kubectl -n redis-demo logs redis-0
kubectl -n redis-demo exec redis-0 -- redis-cli cluster info
kubectl -n redis-demo exec redis-0 -- redis-cli cluster nodes
~~~

Khi chẩn đoán, luôn hỏi theo thứ tự: **DNS có phân giải đúng không → có kết nối được 6379 và 16379 không → Redis có xác thực thành công không → Redis Cluster có đủ slot và quorum không → client có theo redirect được không?** Thứ tự này giúp phân biệt lỗi Kubernetes với lỗi cluster topology và lỗi phía ứng dụng.

## 8. Các giới hạn cần xử lý trước production

Ví dụ triển khai giúp hiểu cơ chế, nhưng chưa phải một bộ cấu hình production hoàn chỉnh:

1. **Bảo mật mạng và truy cập:** Cần NetworkPolicy giới hạn ứng dụng nào được đến port 6379 và chỉ Redis peers được đến cluster bus; cân nhắc TLS, ACL riêng theo ứng dụng, secret manager, RBAC và chính sách image. Mật khẩu Redis trong ví dụ là điểm bắt đầu, không thay TLS.
2. **Khả dụng:** Cần kiểm tra thực sự vị trí master/replica theo worker node và availability zone. Cấu hình spread `ScheduleAnyway` chỉ thể hiện mong muốn phân bố, không bảo đảm một kịch bản hỏng node cụ thể.
3. **Lưu bền:** AOF `appendfsync everysec` có đánh đổi giữa thông lượng và khả năng mất một khoảng dữ liệu khi lỗi đột ngột. Có thể dùng RDB, snapshot storage, backup ngoài cụm và diễn tập restore theo RPO/RTO.
4. **Sức chứa:** Redis dùng nhiều bộ nhớ; `maxmemory` cần chừa chỗ cho overhead, bộ đệm replica, persistence/fork và các tác vụ khác. PVC cũng phải đủ dung lượng cho AOF rewrite và dữ liệu lâu dài.
5. **Tự động hóa cluster lifecycle:** Kubernetes StatefulSet không tự khởi tạo, reshard, sửa membership hay quản lý failover Redis thay bạn. Khi yêu cầu HA cao, hãy đánh giá operator hoặc chart Redis Cluster có quy trình vận hành và hỗ trợ phiên bản rõ ràng.
6. **Client:** Ứng dụng Java nên dùng client hỗ trợ Redis Cluster (ví dụ Lettuce hoặc Jedis ở chế độ cluster), cấu hình seed nodes, timeout, reconnect/topology refresh và kiểm chứng `MOVED`/`ASK`. Java client chạy ngoài Kubernetes cần phương án kết nối có thể truy cập đầy đủ các nút được Redis quảng bá.

## 9. Bài thực hành và câu hỏi tự kiểm tra

**Thực hành A — DNS và danh tính:** Kiểm tra địa chỉ IP, DNS và tên PVC của `redis-1`. Trong môi trường lab có thể xóa Pod này rồi quan sát IP thay đổi ra sao, DNS cập nhật thế nào và PVC có được dùng lại không. Sau đó kiểm tra `CLUSTER NODES` và dữ liệu.

**Thực hành B — Định tuyến slot:** Dùng `redis-cli -c` gửi `SET`/`GET` qua `redis-seed`, sau đó thử Redis CLI không bật cluster mode tới một nút không sở hữu slot của khóa. Giải thích `MOVED` trả về tên hoặc IP nào và vì sao client cần kết nối tới đích được trả về.

**Thực hành C — Khả dụng:** Ghi lại master/replica thực tế và node Kubernetes đang chạy từng Pod. Xác định liệu mất một worker node có làm mất đồng thời một master và replica của nó hay không. Không thử tình huống lỗi phá hủy trên hệ thống có dữ liệu quan trọng.

**Câu hỏi tự kiểm tra:**

1. Vì sao StatefulSet tạo Pod tên cố định nhưng Redis vẫn có thể gặp lỗi peer dùng IP cũ?
2. Tại sao một headless Service và một Service ClusterIP phục vụ hai mục đích khác nhau trong Redis Cluster?
3. Vì sao `publishNotReadyAddresses: true` có ích khi bootstrap nhưng không nên coi các Pod được công bố là đã phục vụ ứng dụng?
4. Sau khi tăng `StatefulSet.spec.replicas` từ 6 lên 7, cần thao tác gì với Redis Cluster để tận dụng nút mới?
5. Tại sao `PING = PONG` không đủ để xác nhận cluster có thể đọc/ghi mọi khóa?

## 10. Tài liệu chính thức để tra cứu

- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — Redis Cluster tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)

Kết quả cần đạt là hiểu rõ sự phân công trách nhiệm: **StatefulSet giữ danh tính và volume, headless Service cung cấp đường khám phá Pod, ClusterIP Service có thể làm seed, còn Redis Cluster quyết định thành viên, vai trò và đường đi của từng hash slot.**
