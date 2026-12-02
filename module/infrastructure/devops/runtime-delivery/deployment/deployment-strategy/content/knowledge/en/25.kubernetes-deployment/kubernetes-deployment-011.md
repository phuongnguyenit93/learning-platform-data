# Đánh giá chiến lược riêng cho StatefulSet, DaemonSet và Job

> **Chương:** Triển khai Kubernetes  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao StatefulSet, DaemonSet và Job cần cách triển khai khác Deployment thông thường.
2. Đánh giá Rolling Update, Recreate, Blue-Green và Canary theo identity, storage, quorum, node coverage và tính chất run-to-completion.
3. Thiết kế rollout StatefulSet theo ordinal, partition và readiness.
4. Triển khai DaemonSet theo từng node/ring, kiểm soát maxUnavailable, maxSurge và tài nguyên độc quyền trên node.
5. Phát hành Job/CronJob theo phiên bản, giới hạn concurrency, retry và bảo đảm idempotency.
6. Chọn cơ chế canary phù hợp: một ordinal, một nhóm node, một partition dữ liệu hoặc một phần input.
7. Lập kế hoạch rollback/forward recovery có xét tới persistent data, side effect và tiến trình đang chạy.
8. Dùng health checks, metrics, events và rollout status để quyết định tiếp tục, pause hoặc dừng.
9. Xây dựng runbook và checklist triển khai cho từng loại workload.

## 1. Vì sao không thể dùng cùng một chiến lược cho mọi workload?

Kubernetes có nhiều workload controller vì mỗi loại ứng dụng có vòng đời khác nhau. Deployment phù hợp với ứng dụng stateless, các replica thường có thể thay thế lẫn nhau. StatefulSet, DaemonSet và Job có các ràng buộc riêng:

- **StatefulSet:** Pod có identity ổn định, ordinal, network identity và thường gắn với persistent volume riêng.
- **DaemonSet:** mục tiêu là chạy một Pod trên mỗi node phù hợp; thay đổi cần quan tâm phạm vi node, hệ điều hành, kernel, thiết bị và tài nguyên tại từng node.
- **Job:** tạo Pod để hoàn thành một công việc hữu hạn; điều quan trọng là kết quả, retry, checkpoint và side effect có an toàn khi chạy lại không.

Vì vậy, khái niệm Rolling Update không có cùng ý nghĩa vận hành ở cả ba loại. Với StatefulSet, update thường theo ordinal và có thể giữ nguyên identity/storage. Với DaemonSet, update trải rộng theo node. Với Job, không có một tập replica phục vụ liên tục để thay dần; thường tạo Job mới cho một lần chạy mới.

| Workload | Đơn vị cần bảo vệ | Rủi ro triển khai nổi bật | Chiến lược thường dùng |
|---|---|---|---|
| StatefulSet | Pod identity, PVC, quorum, thứ tự node | Mất quorum, dữ liệu không tương thích, volume attach | Ordered RollingUpdate, partition, OnDelete, staged replacement |
| DaemonSet | Node, host resource, node coverage | Thiếu agent trên node, xung đột hostPort/device, kernel incompatibility | RollingUpdate theo node, node rings, OnDelete |
| Job | Một lần thực thi, input/output, side effect | Chạy trùng, output dở dang, retry không an toàn | Job mới theo version/run ID, canary input, checkpoint |
| CronJob | Lịch chạy và các Job được tạo | Chạy chồng, bỏ lịch, thay lịch khi job đang chạy | Versioned CronJob, concurrency policy, controlled cutover |

## 2. Bắt đầu từ bản chất của từng controller

### 2.1. Deployment: các replica stateless có thể thay thế

Deployment quản lý ReplicaSet và Pod. Với RollingUpdate, Kubernetes tăng replica của ReplicaSet mới và giảm replica của ReplicaSet cũ theo maxSurge và maxUnavailable.

Đây là mô hình phù hợp khi:
- Replica không giữ identity riêng cần bảo toàn.
- State nằm ở hệ thống ngoài hoặc có thể chia sẻ an toàn.
- Request có thể chuyển sang Pod khác.
- Phiên bản cũ và mới có thể cùng tồn tại trong thời gian rollout.

Không nên áp dụng giả định này cho một database node, agent chạy trên host hoặc batch job có side effect.

### 2.2. StatefulSet: identity và storage là một phần của contract

StatefulSet tạo Pod có tên ổn định theo ordinal, ví dụ db-0, db-1, db-2. Pod có thể được thay thế nhưng identity vẫn giữ; volume claim tạo từ volumeClaimTemplates thường gắn với ordinal tương ứng.

Một Pod mới db-1 có thể mount lại PVC tương ứng, nhưng điều đó không có nghĩa dữ liệu hoặc protocol của ứng dụng tự tương thích với phiên bản mới.

### 2.3. DaemonSet: coverage theo node

DaemonSet bảo đảm có Pod trên mỗi node phù hợp với selector, affinity và tolerations. Khi node mới được thêm vào cluster, DaemonSet controller có thể tạo Pod tương ứng.

Rollout DaemonSet phải trả lời:
- Trong lúc update, có node nào không còn agent không?
- Candidate có tương thích kernel, runtime, CNI/CSI hoặc device plugin không?
- Hai phiên bản có thể chạy đồng thời trên một node không?
- Có hostPort, hostPath, socket hoặc thiết bị độc quyền không?
- Nếu update lỗi, làm sao khôi phục coverage trên mọi node?

### 2.4. Job: hoàn thành công việc, không duy trì endpoint

Job tạo Pod cho tới khi đạt số lần hoàn thành mong muốn hoặc thất bại theo policy. Một Job không có traffic routing như service thông thường.

Cần quan tâm:
- Công việc có thể chạy lại mà không nhân đôi side effect không?
- Input đã được chia partition chưa?
- Output chỉ được công bố sau khi hoàn tất chưa?
- Có checkpoint để resume không?
- Có giới hạn thời gian và retry không?
- Job mới có thể chạy song song với Job cũ không?

## 3. Bản đồ lựa chọn chiến lược

Các tên Recreate, Rolling Update, Blue-Green và Canary mô tả cách chuyển phiên bản hoặc exposure. Chúng không phải bốn giá trị cấu hình có thể áp dụng giống nhau cho mọi controller.

| Chiến lược | StatefulSet | DaemonSet | Job |
|---|---|---|---|
| Recreate | Dừng/thay Pod theo kế hoạch; có thể ảnh hưởng quorum và storage | Có thể tạo khoảng trống agent trên node; cần maintenance window | Dừng/hủy run cũ rồi tạo Job mới; phải xử lý checkpoint và side effect |
| Rolling Update | Controller thay Pod theo ordinal; partition cho phép giới hạn phạm vi | Controller thay Pod theo node; điều khiển unavailable/surge | Không có rolling update liên tục theo nghĩa service; tạo Job version mới |
| Blue-Green | Hai StatefulSet/môi trường riêng; khó nhất ở data replication và single-writer | Hai DaemonSet hoặc node pool; dễ xung đột tài nguyên host | Hai pipeline/job version; thường dùng output staging rồi promote kết quả |
| Canary | Một số ordinal hoặc replica thử trước; cần quản lý quorum và routing | Một nhóm node/ring nhận candidate trước | Một phần input/partition chạy candidate trước; so sánh output và side effect |

Quy tắc quan trọng: chọn chiến lược theo đơn vị stateful identity, node coverage hoặc batch result; không chỉ theo tên controller.

## 4. StatefulSet: Rolling Update, partition và identity

### 4.1. StatefulSet giữ identity khi Pod được thay thế

Ví dụ StatefulSet có 3 replica:

- ledger-0
- ledger-1
- ledger-2

Mỗi Pod có ordinal ổn định. Nếu ledger-1 bị thay thế, Pod mới vẫn mang tên ledger-1 và có thể mount PVC tương ứng. Headless Service thường cung cấp network identity ổn định cho từng Pod.

Những đặc tính này hữu ích cho:
- Database cluster.
- Distributed log/broker.
- Search cluster.
- Coordination service.
- Stateful application có shard hoặc replica identity.

Identity ổn định giúp hệ thống biết node nào đang hoạt động, nhưng cũng khiến thứ tự thay thế quan trọng hơn Deployment stateless.

### 4.2. RollingUpdate theo ordinal

StatefulSet mặc định dùng RollingUpdate. Khi Pod template thay đổi, controller thường cập nhật từ ordinal cao xuống thấp và chờ Pod mới đạt Ready trước khi tiếp tục Pod thấp hơn.

Ví dụ với 3 replica:
1. Cập nhật ledger-2.
2. Chờ ledger-2 Ready và đạt minReadySeconds nếu được cấu hình.
3. Cập nhật ledger-1.
4. Chờ Ready.
5. Cập nhật ledger-0.

Điều này tạo rollout có thứ tự, nhưng không tự hiểu quorum hoặc replication health của database. Readiness probe chỉ có thể xác nhận điều mà probe được thiết kế để kiểm tra.

### 4.3. Dùng partition để Canary StatefulSet

spec.updateStrategy.rollingUpdate.partition giới hạn ordinal nào được cập nhật:

- Pod có ordinal lớn hơn hoặc bằng partition dùng revision mới.
- Pod có ordinal thấp hơn partition giữ revision cũ.
- Giảm partition dần sẽ mở rộng phạm vi cập nhật.
- Partition bằng 0 cho phép cập nhật toàn bộ Pod theo chiến lược RollingUpdate.

Ví dụ 3 replica có ordinal 0, 1, 2. Đặt partition bằng 2 thì chỉ ledger-2 được cập nhật. Sau khi xác minh, hạ partition xuống 1 để cập nhật thêm ledger-1, rồi về 0.

Ví dụ manifest:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: registry.example.com/ledger:v2
          ports:
            - name: peer
              containerPort: 7000
          readinessProbe:
            tcpSocket:
              port: peer
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

Ví dụ này minh họa partition, identity và PVC; production cần readiness probe phản ánh trạng thái ứng dụng thực tế, storage class phù hợp và cấu hình service/headless service đầy đủ.

### 4.4. Partition không phải weighted traffic routing

Partition quyết định Pod nào chạy revision mới. Nó không tự định tuyến 5% request hoặc 5% tenant tới Pod đó.

Nếu Service chọn tất cả Pod, candidate ordinal có thể nhận traffic theo cơ chế phân phối endpoint. Muốn kiểm soát exposure theo request/tenant, cần routing layer hoặc ứng dụng có logic cohort. Với database cluster, có thể không có khái niệm chia user traffic theo Pod vì role leader/follower và protocol replication quyết định đường truy cập.

### 4.5. OnDelete

updateStrategy.type: OnDelete cập nhật Pod template nhưng không tự thay Pod đang chạy. Pod cũ chỉ được thay khi bị xóa; StatefulSet controller tạo Pod mới theo template hiện tại.

OnDelete phù hợp khi:
- Operator hoặc người vận hành cần kiểm soát thứ tự từng node.
- Có bước kiểm tra replication/leader election trước khi xóa Pod tiếp.
- Upgrade cần thao tác thủ công theo từng ordinal.
- Có quy trình chuyên biệt mà RollingUpdate tự động không thể diễn tả.

Hạn chế là dễ quên Pod cũ, rollout có thể dừng giữa chừng và trạng thái version bị phân tán lâu. Cần inventory rõ Pod nào đã cập nhật.

### 4.6. OrderedReady và Parallel

podManagementPolicy điều khiển cách StatefulSet tạo/xóa Pod khi scale:

- OrderedReady là mặc định, tạo/xóa theo thứ tự và chờ readiness theo quy tắc.
- Parallel cho phép tạo/xóa nhiều Pod đồng thời khi scale.

Parallel không biến mọi thao tác update thành rollout song song; thứ tự update RollingUpdate vẫn cần được hiểu theo semantics của StatefulSet. Không bật Parallel chỉ để tăng tốc nếu ứng dụng cần quorum, leader election hoặc bootstrap theo thứ tự.

## 5. StatefulSet: storage, quorum và compatibility

### 5.1. PVC không phải tài nguyên tạm

Pod StatefulSet có thể bị xóa và tạo lại trong khi PVC vẫn tồn tại. Chính sách retention PVC có thể điều khiển hành vi khi StatefulSet bị xóa hoặc scale down; mặc định thường giữ PVC để bảo toàn dữ liệu.

Cần xác định:
- PVC nào thuộc ordinal nào.
- StorageClass có hỗ trợ attach/mount trên node mới không.
- Volume có thể attach đồng thời hay chỉ một node?
- Snapshot/backup có kiểm chứng restore không?
- Khi scale down, PVC được giữ hay xóa theo policy?
- Khi Blue-Green, hai môi trường có được phép ghi cùng volume không?

Không giả định xóa StatefulSet đồng nghĩa dữ liệu đã được xóa hoặc ngược lại. Kiểm tra PVC retention policy, PV reclaim policy và storage provider.

### 5.2. Blue-Green với StatefulSet khó vì dữ liệu

Tạo StatefulSet Green song song với Blue có thể tạo identity và PVC riêng. Điều này hữu ích để kiểm thử hoặc dựng cluster mới, nhưng dữ liệu cần được đồng bộ.

Các lựa chọn:
- Snapshot/restore sang Green rồi kiểm tra.
- Replication từ Blue sang Green.
- Change data capture hoặc log shipping.
- Read-only validation trước cutover.
- Một writer duy nhất trong lúc chuyển đổi.
- Cutover có checkpoint và khả năng reverse replication nếu cần.

Không cho Blue và Green cùng ghi vào một PVC hoặc cùng làm leader trên một dataset nếu ứng dụng không hỗ trợ rõ ràng. Rủi ro split-brain/data corruption có thể lớn hơn lợi ích rollback nhanh.

### 5.3. Quorum và thứ tự update

Với hệ thống có quorum, số node còn hoạt động và trạng thái replication quan trọng hơn số Pod Ready.

Ví dụ cluster 3 voting members có thể chỉ chịu được một member unavailable theo quorum majority. Nếu hai member cùng down, cluster mất quorum. Một StatefulSet rollout tuần tự thường giảm nguy cơ nhưng không thay thế kiểm tra membership và replication lag.

Trước mỗi Pod update:
- Xác định leader và follower.
- Kiểm tra quorum hiện tại.
- Kiểm tra replication lag.
- Xác nhận node có thể rejoin bằng protocol mới.
- Chờ catch-up sau khi Pod quay lại.
- Chỉ tiếp tục khi hệ thống ổn định.

PDB hỗ trợ kiểm soát một số voluntary disruption qua eviction API, nhưng không thay thế update strategy và logic quorum của ứng dụng. Không dựa vào PDB như bằng chứng duy nhất rằng StatefulSet rollout an toàn.

### 5.4. Schema và protocol compatibility

Trong thời gian RollingUpdate, Pod cũ và mới có thể cùng chạy. Cần tương thích:
- Replication protocol.
- On-disk data format.
- WAL/log format.
- Snapshot format.
- Network protocol.
- Client/driver version.
- Schema migration.
- Message/event schema.

Nếu version mới ghi format mà version cũ không đọc được, rollback image có thể không khôi phục được cluster. Ưu tiên expand-then-contract:
1. Phát hành version có thể đọc cả format cũ và mới.
2. Chuyển writer theo kế hoạch.
3. Chuyển toàn bộ member.
4. Xác minh dữ liệu và replication.
5. Chỉ loại bỏ format cũ sau rollback window.

## 6. StatefulSet: xử lý lỗi và rollback

### 6.1. Readiness bị fail có thể dừng rollout

Nếu Pod ordinal cao nhất được cập nhật nhưng không Ready, StatefulSet có thể dừng việc cập nhật các ordinal thấp hơn. Điều này ngăn lỗi lan rộng, nhưng cũng khiến rollout bị kẹt.

Cần xác định:
- Image có khởi động được không?
- PVC attach/mount có thành công không?
- Schema/data format có tương thích không?
- Probe có quá nghiêm ngặt hoặc sai port không?
- Pod có join cluster được không?
- Có quorum và network path không?

### 6.2. Rollback image chưa chắc rollback được data

kubectl rollout undo statefulset/ledger có thể đưa Pod template về revision trước, nhưng dữ liệu do version mới ghi có thể không tương thích với version cũ.

Trước khi rollback:
- Dừng tiếp tục update.
- Kiểm tra Pod nào đã chuyển revision.
- Xác định version data format đang tồn tại.
- Kiểm tra khả năng đọc/ghi của version cũ.
- Chọn rollback image, restore snapshot hoặc forward fix.
- Xác minh quorum và replication sau khi phục hồi.

### 6.3. StatefulSet rollout bị kẹt sau revision lỗi

Một tình huống cần biết: khi một Pod được cập nhật theo revision lỗi và không bao giờ Ready, controller dừng rollout. Chỉ revert Pod template về revision cũ đôi khi chưa đủ để controller tự phục hồi Pod lỗi; có thể cần xóa Pod lỗi để controller tạo lại bằng template đã revert. Thao tác này phải theo runbook và xác minh PVC/ordinal trước khi thực hiện.

Ví dụ kiểm tra:

```text
kubectl get statefulset ledger -n production
kubectl get pods -n production -l app=ledger -o wide
kubectl rollout status statefulset/ledger -n production
kubectl rollout history statefulset/ledger -n production
```

Lệnh xóa Pod không được chạy như một bước thử ngẫu nhiên. Trước khi làm, xác định ordinal, leader/follower, volume và trạng thái dữ liệu.

## 7. DaemonSet: rollout theo node

### 7.1. Đơn vị triển khai là node

DaemonSet tạo Pod trên các node phù hợp với selector, affinity và tolerations. Ví dụ:
- Log/metrics agent.
- CNI/CSI node plugin.
- Security sensor.
- Node exporter.
- GPU/device plugin.
- Storage/network daemon.

Một update có thể ảnh hưởng trực tiếp tới mọi node. Nếu agent bị mất trên node, hệ thống có thể mất log, metrics, network hoặc storage capability.

### 7.2. RollingUpdate

DaemonSet mặc định thường dùng RollingUpdate. Controller thay Pod trên các node theo giới hạn maxUnavailable và maxSurge.

- maxUnavailable giới hạn số Pod DaemonSet không sẵn sàng trong quá trình update.
- maxSurge cho phép có Pod mới chạy trước khi Pod cũ bị thay, nếu cluster và resource cho phép.
- maxUnavailable mặc định thường là 1 nếu không cấu hình.
- maxSurge mặc định là 0.
- Không để cả maxUnavailable và maxSurge cùng bằng 0.

Kiểm tra phiên bản Kubernetes và controller semantics đang dùng trước khi dựa vào surge behavior.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  template:
    metadata:
      labels:
        app: node-agent
    spec:
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/node-agent:v2
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
```

Ví dụ cần được kiểm tra theo Kubernetes version và tài nguyên thực tế. Nếu agent dùng hostPort, hostPath, Unix socket hoặc device độc quyền, Pod surge trên cùng node có thể không schedule được hoặc gây xung đột.

### 7.3. maxUnavailable và maxSurge

Chọn maxUnavailable nhỏ khi:
- Agent thiết yếu cho observability hoặc networking.
- Cần giữ coverage trên hầu hết node.
- Update có thể gây gián đoạn host-level.

Chọn maxSurge khi:
- Có thể chạy hai phiên bản agent đồng thời trên node.
- Có đủ CPU/memory.
- Không xung đột hostPort, socket, mount hoặc device.
- Cần kiểm tra Pod mới Ready trước khi bỏ Pod cũ.

Nếu plugin chỉ cho phép một instance truy cập thiết bị hoặc mount path, surge có thể không phù hợp. Cần thử nghiệm trên node pool canary trước.

### 7.4. OnDelete

Với OnDelete, thay đổi template không tự update Pod hiện có. Operator hoặc người vận hành xóa Pod trên từng node theo lịch, DaemonSet controller tạo Pod mới.

Dùng khi:
- Driver/kernel module cần thao tác node riêng.
- Cần drain hoặc kiểm tra node trước/sau update.
- Có thiết bị phần cứng hoặc plugin độc quyền.
- Muốn chọn từng node để xác nhận tương thích.

Nhược điểm là rollout cần quy trình thủ công hoặc automation riêng để tránh bỏ sót node.

## 8. DaemonSet: Canary theo node ring

### 8.1. Vì sao nên chia node thành ring?

Một DaemonSet thường có thể chạy trên hàng chục/hàng nghìn node. Canary theo node ring giới hạn phạm vi ảnh hưởng:

- Ring 0: một vài node thử nghiệm.
- Ring 1: một nhóm node trong một zone/pool.
- Ring 2: phần lớn node.
- Ring 3: toàn fleet.

Ring nên đại diện các loại node khác nhau: kernel version, architecture, instance type, zone, GPU/accelerator, OS image và workload.

### 8.2. Hai cách tạo ring

**Cách A: node label và DaemonSet riêng**

Gắn label cho nhóm canary, tạo DaemonSet candidate chỉ chọn node có label đó. Khi đủ điều kiện, mở rộng selector sang ring tiếp theo hoặc tạo DaemonSet tương ứng theo nhóm.

**Cách B: OnDelete trên một DaemonSet**

Cập nhật template rồi lần lượt xóa Pod trên từng node đã chọn. Controller tạo Pod mới trên node đó. Cách này kiểm soát thứ tự nhưng cần inventory và automation chính xác.

Cách A tách stable/candidate rõ hơn nhưng cần tránh hai DaemonSet tranh cùng host resource. Cách B giữ một controller nhưng rollout thủ công khó scale.

### 8.3. Ví dụ node ring bằng label

Pod DaemonSet candidate chỉ chạy trên node có label rollout-ring=canary:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent-canary
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-agent
      track: canary
  template:
    metadata:
      labels:
        app: node-agent
        track: canary
    spec:
      nodeSelector:
        rollout-ring: canary
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/node-agent:v2
```

Stable DaemonSet phải có selector và node placement được thiết kế để không tạo hai agent cạnh tranh trên cùng node nếu agent không hỗ trợ multi-instance. Label ring cần được quản lý có audit; xóa/đổi label có thể làm Pod bị tạo hoặc xóa trên node.

### 8.4. Promote giữa các ring

Trước khi mở rộng:
- Xác nhận Pod candidate Ready trên tất cả node canary.
- Kiểm tra agent heartbeat và telemetry ingest.
- Đo CPU/memory overhead.
- Kiểm tra log loss, metric gaps và network/storage errors.
- Xác nhận kernel/driver compatibility.
- Kiểm tra host resource conflict.
- Theo dõi ít nhất một chu kỳ workload liên quan.

Không chỉ nhìn DaemonSet desired/current/ready. Một Pod Running chưa chứng minh agent đang thu thập hoặc xử lý đúng.

## 9. DaemonSet: Blue-Green và rollback

### 9.1. Blue-Green bằng hai DaemonSet

Có thể chạy DaemonSet Blue và Green trên hai node pool hoặc tập node được kiểm soát. Điều này hữu ích khi:
- Agent version mới cần kiểm tra trước trên pool riêng.
- Có thể cô lập node.
- Tài nguyên host cho phép hai phiên bản cùng tồn tại.
- Có cách chuyển traffic/telemetry/ownership rõ.

Tuy nhiên, DaemonSet không có Service traffic switch giống API service. Cutover có thể là thay đổi node label, agent destination, config, route hoặc việc node pool nào nhận workload.

### 9.2. Xung đột tài nguyên trên host

Hai DaemonSet có thể tranh:
- hostPort.
- Unix domain socket.
- hostPath file/directory.
- Device plugin registration path.
- Kernel module.
- eBPF attachment.
- iptables/nftables rules.
- CNI/CSI socket hoặc mount.
- Process lock hoặc singleton daemon.

Nếu không thể chạy hai phiên bản đồng thời, Blue-Green trên cùng node không an toàn. Dùng node pool riêng hoặc cập nhật tuần tự có maintenance window.

### 9.3. Rollback DaemonSet

Rollback thường gồm:
1. Dừng mở rộng ring.
2. Đưa image/template về revision trước.
3. Đợi controller thay Pod theo maxUnavailable/maxSurge.
4. Xác nhận coverage trên toàn node đủ điều kiện.
5. Kiểm tra telemetry/network/storage trở lại.
6. Ghi nhận node nào chưa hội tụ.

Lệnh kiểm tra:

```text
kubectl get daemonset node-agent -n observability
kubectl rollout status daemonset/node-agent -n observability
kubectl rollout history daemonset/node-agent -n observability
kubectl get pods -n observability -l app=node-agent -o wide
```

Với CNI/CSI hoặc agent ảnh hưởng truy cập cluster, rollback cần kế hoạch node recovery. Một node mất network/storage có thể không tự nhận được Pod mới; có thể cần out-of-band access.

## 10. Job: triển khai một lần chạy, không phải một service

### 10.1. Job là run-to-completion

Job đại diện một công việc hữu hạn. Ví dụ:
- Migration dữ liệu.
- Backfill.
- Reconciliation.
- Export/import.
- Batch scoring.
- Cleanup.
- Tính toán partition.
- Gửi thông báo theo lô.

Không có khái niệm thay 10% Pod đang phục vụ request như Deployment. Với Job, Canary nên được hiểu là chạy một phần input/partition hoặc một bản chạy thử có giới hạn trước khi mở rộng.

### 10.2. Tạo Job version mới thay vì sửa Job đang chạy

Pod template của Job nhìn chung không phải nơi để cập nhật image như Deployment. Nhiều field của Job đã tạo là immutable; một số ngoại lệ có thể phụ thuộc phiên bản Kubernetes và trạng thái suspended. Cách an toàn, dễ truy vết là tạo Job mới với tên/version/run ID mới.

Ví dụ:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-reconcile-v3-run-20261201
  namespace: batch
  labels:
    app: invoice-reconcile
    version: v3
spec:
  completions: 20
  parallelism: 4
  backoffLimit: 3
  activeDeadlineSeconds: 3600
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app: invoice-reconcile
        version: v3
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: registry.example.com/invoice-reconcile:v3
          args:
            - "--run-id=20261201"
            - "--input-prefix=s3://example/input/20261201/"
```

Tên, image, bucket và run ID chỉ là ví dụ. Production cần dùng artifact digest, quyền truy cập tối thiểu, output location có kiểm soát và input manifest bất biến.

### 10.3. Completions và parallelism

- completions xác định số lần hoàn thành thành công mong muốn.
- parallelism giới hạn số Pod chạy đồng thời.
- backoffLimit điều khiển số lần thất bại được retry trước khi Job bị đánh dấu Failed.
- activeDeadlineSeconds giới hạn thời gian Job hoạt động.
- ttlSecondsAfterFinished cho phép dọn Job đã hoàn tất sau khoảng thời gian.
- restartPolicy của Pod Job thường là Never hoặc OnFailure.

Tăng parallelism có thể tăng throughput nhưng cũng tăng tải database, API, queue và storage. Không dùng số worker tối đa mà bỏ qua rate limit của dependency.

### 10.4. Retry và idempotency

Job có thể retry Pod hoặc công việc sau lỗi. Vì vậy, một task có thể chạy lại sau khi đã thực hiện một phần side effect.

Thiết kế idempotent:
- Dùng run ID và item ID duy nhất.
- Ghi checkpoint sau đơn vị công việc hoàn tất.
- Dùng unique constraint hoặc idempotency key.
- Ghi trạng thái processing/completed rõ ràng.
- Tách output staging khỏi output đã publish.
- Có thể resume mà không nhân đôi thanh toán, event hoặc record.
- Xử lý trường hợp worker chết sau khi side effect đã commit nhưng trước khi ghi checkpoint.

Không giả định Job cung cấp exactly-once execution. Thường cần thiết kế xử lý ít nhất một lần (at-least-once) an toàn ở tầng ứng dụng và dữ liệu.

## 11. Job: Canary, Blue-Green và Recreate theo batch

### 11.1. Canary theo input hoặc partition

Có thể chọn một phần nhỏ dữ liệu:
- Một partition.
- Một tenant thử nghiệm.
- Một ngày dữ liệu.
- Một nhóm record có thể xác định.
- Một sample được chọn ổn định.

Chạy candidate trên phần input này, so sánh output với baseline hoặc version cũ, kiểm tra duplicate/missing/error và tài nguyên. Chỉ mở rộng khi kết quả đạt.

Không chạy cùng hai version trên cùng input nếu cả hai đều ghi side effect production mà không có isolation. Có thể chạy shadow/dry-run hoặc output vào namespace/bucket riêng để so sánh.

### 11.2. Blue-Green cho batch processing

Blue và Green có thể là hai pipeline hoặc Job version riêng:

- Blue là processor đang tạo output chính thức.
- Green chạy candidate trên sample hoặc input staging.
- Green ghi output vào vùng riêng.
- So sánh kết quả, checksum, row count và business invariants.
- Promote Green bằng cách đổi manifest/output pointer hoặc cho phép publish.
- Giữ Blue artifact và checkpoint để phục hồi.

Không để cả hai cùng publish kết quả cho cùng một batch nếu không có cơ chế deduplication và ownership.

### 11.3. Recreate cho Job

Với một batch job không thể chạy song song, Recreate có thể nghĩa là dừng run cũ và khởi chạy run mới. Nhưng dừng Pod không hoàn tác side effect đã commit.

Trước khi thay:
- Ghi checkpoint.
- Xác định item đã xử lý.
- Dừng nhận input mới.
- Cho worker hiện tại hoàn tất hoặc dừng an toàn.
- Xác minh output partial.
- Khởi chạy version mới với resume token hoặc input manifest đã kiểm tra.

### 11.4. Job mới và versioned output

Một mô hình an toàn là mỗi lần chạy có:
- Job name riêng.
- Run ID riêng.
- Image digest.
- Input manifest version.
- Output staging path.
- Checkpoint store.
- Validation report.
- Publish marker sau khi hoàn tất.

Chỉ promote output khi validation đạt. Điều này giúp rollback logic bằng cách giữ output cũ và không publish kết quả candidate lỗi.

## 12. CronJob: lịch chạy và concurrency policy

CronJob tạo Job theo lịch. concurrencyPolicy điều khiển quan hệ giữa các Job được tạo bởi cùng một CronJob:

- Allow: cho phép các Job chạy đồng thời; đây là mặc định.
- Forbid: không tạo Job mới nếu Job trước đó vẫn đang chạy.
- Replace: thay Job đang chạy bằng Job mới theo semantics của CronJob.

Chính sách này áp dụng cho các Job được tạo bởi cùng CronJob; nó không tự điều phối Job từ CronJob khác hoặc Job tạo thủ công.

Ví dụ:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconcile
  namespace: batch
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 5400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.com/reconcile:v3
```

Forbid phù hợp khi không muốn hai lần chạy cùng logic chồng lên nhau. Replace có thể gây mất tiến trình nếu Job cũ đang ghi dở; chỉ dùng khi ứng dụng có checkpoint/cancellation semantics an toàn. Allow chỉ phù hợp nếu các lần chạy độc lập hoặc dữ liệu được partition/idempotent.

Suspend CronJob ngăn tạo các Job mới theo lịch trong thời gian suspend; nó không tự dừng các Job đang chạy. Khi cập nhật CronJob, Job đã được tạo trước đó thường tiếp tục theo Pod template mà nó đã nhận.

## 13. Phân tích sâu theo từng workload

### 13.1. StatefulSet decision matrix

| Điều kiện | Cách tiếp cận gợi ý | Điều cần xác minh |
|---|---|---|
| Cluster có quorum | Ordered RollingUpdate, từng ordinal | Quorum, leader, replication lag |
| Muốn canary một member | Partition cao, cập nhật ordinal cao nhất | Member đó có đại diện và an toàn không |
| Cần kiểm soát thủ công | OnDelete | Inventory Pod cũ/mới |
| Thay đổi on-disk format | Staged compatibility hoặc migration riêng | Rollback data format |
| Dựng cluster mới | Blue-Green với replication/snapshot | Single-writer và cutover |
| Không thể chạy mixed version | Recreate/maintenance plan | Downtime, restore, quorum |

### 13.2. DaemonSet decision matrix

| Điều kiện | Cách tiếp cận gợi ý | Điều cần xác minh |
|---|---|---|
| Agent stateless, tương thích node | RollingUpdate với maxUnavailable nhỏ | Coverage và heartbeat |
| Cần thử trên vài node | Node ring/canary DaemonSet | Kernel/architecture mix |
| Không thể chạy hai agent trên một node | maxSurge=0 hoặc OnDelete | HostPort/socket/device conflict |
| Cần rollback nhanh | RollingUpdate với artifact cũ | Node nào đã cập nhật |
| Thay CNI/CSI/kernel plugin | Node pool/ring và maintenance | Out-of-band recovery |
| Cần thay toàn fleet đồng thời | Chỉ khi có maintenance và recovery plan | Blast radius lớn |

### 13.3. Job decision matrix

| Điều kiện | Cách tiếp cận gợi ý | Điều cần xác minh |
|---|---|---|
| Batch nhỏ, side effect idempotent | Job version mới, retry có giới hạn | Deduplication/checkpoint |
| Batch lớn, chia partition được | Canary partition rồi tăng parallelism | Input ownership |
| Cần so output hai version | Shadow/dry-run, output riêng | Không ghi trùng production |
| Job cũ đang chạy | Suspend/cancel có checkpoint hoặc đợi hoàn tất | Partial side effect |
| Lịch chạy có nguy cơ overlap | CronJob Forbid | Job có thể vượt lịch không |
| Cần thay logic khó rollback | Versioned output và publish gate | Validation/reconciliation |

## 14. Observability và health gate

### 14.1. StatefulSet

Theo dõi:
- Ready/Current/Updated replicas.
- CurrentRevision và UpdateRevision.
- Pod ordinal, restart và readiness duration.
- PVC/PV attach, mount và storage latency.
- Quorum/member health.
- Replication lag và leader changes.
- Error rate, latency và connection saturation.
- Data consistency, checksum và recovery events.

Không chỉ nhìn kubectl rollout status. Một StatefulSet có thể đủ Pod Ready nhưng cluster database vẫn degraded hoặc replication lag tăng.

### 14.2. DaemonSet

Theo dõi:
- DesiredNumberScheduled.
- CurrentNumberScheduled.
- NumberReady.
- NumberAvailable.
- NumberUnavailable.
- Pod distribution theo node, zone và node pool.
- Agent heartbeat/telemetry ingest.
- CPU/memory overhead.
- Host resource conflict.
- Kernel/driver error.
- Network/storage errors.

Coverage nên tính theo tập node mục tiêu thực tế, không chỉ tổng số node trong cluster.

### 14.3. Job và CronJob

Theo dõi:
- Active/Succeeded/Failed Pods.
- Job duration và completion rate.
- Retry count và backoff.
- Input records và output records.
- Checkpoint age.
- Duplicate/failed item count.
- Queue lag và dependency rate.
- Cost/resource per completed item.
- Output validation/checksum.
- CronJob schedule delay và missed runs.

Job Complete chỉ cho biết controller đạt điều kiện completion. Nó không tự chứng minh dữ liệu đầu ra đúng về nghiệp vụ.

## 15. Runbook triển khai mẫu

### 15.1. Runbook StatefulSet

1. Xác định member/ordinal, leader/follower và quorum.
2. Kiểm tra backup, restore point và PVC mapping.
3. Xác minh app version mới tương thích protocol/data format.
4. Chọn partition để update một ordinal canary.
5. Chờ Pod Ready và cluster member healthy.
6. Kiểm tra replication lag, data integrity và client errors.
7. Hạ partition từng bước để mở rộng.
8. Nếu lỗi, dừng promotion và chọn rollback image hoặc forward recovery theo data compatibility.
9. Chỉ contract schema/data format cũ sau rollback window và approval riêng.

### 15.2. Runbook DaemonSet

1. Chia node thành ring theo zone, OS, kernel và loại thiết bị.
2. Xác minh resource/hostPort/socket/device requirements.
3. Chọn canary node pool hoặc OnDelete.
4. Triển khai candidate trên ring nhỏ.
5. Kiểm tra Pod Ready, heartbeat, log/metric ingest và host health.
6. Mở rộng ring theo từng bước.
7. Theo dõi node coverage và unavailable count.
8. Nếu lỗi, dừng rollout, revert template và xác nhận agent cũ hoạt động trên toàn node mục tiêu.
9. Với CNI/CSI, chuẩn bị out-of-band recovery nếu node mất network/storage.

### 15.3. Runbook Job

1. Pin image digest, run ID và input manifest.
2. Kiểm tra idempotency, checkpoint và output isolation.
3. Chạy dry-run hoặc canary partition.
4. So output với baseline và business invariants.
5. Tăng parallelism/partition theo capacity.
6. Theo dõi retries, failed items, duplicate và dependency load.
7. Publish output chỉ sau validation.
8. Nếu lỗi, dừng tạo side effect mới, checkpoint và đánh giá partial output.
9. Resume, compensate hoặc tạo Job version mới theo runbook; không xóa evidence của run cũ.

## 16. Những sai lầm thường gặp

1. **Dùng giả định Deployment stateless cho StatefulSet.** Pod identity/PVC/quorum bị bỏ qua; lập kế hoạch theo ordinal và data lifecycle.
2. **Canary một StatefulSet member rồi coi đó là 5% user traffic.** Partition chỉ chọn Pod revision; routing cần cơ chế riêng.
3. **Cập nhật nhiều database member cùng lúc.** Có thể mất quorum; kiểm tra member health và update tuần tự.
4. **Tin rằng PVC rollback dữ liệu về version cũ.** PVC giữ dữ liệu hiện tại; cần backup/restore hoặc compatibility.
5. **Bật Parallel để tăng tốc StatefulSet update.** Không thay semantics update theo ordinal và có thể làm scale/bootstrap nguy hiểm; hiểu rõ policy.
6. **Quên Pod cũ khi dùng OnDelete.** Fleet chạy nhiều revision lâu dài; inventory và gate hoàn tất.
7. **Cho Blue và Green cùng ghi chung volume.** Có thể gây corruption/split-brain; single-writer hoặc replication được hỗ trợ.
8. **Update DaemonSet toàn fleet cùng lúc.** Agent quan trọng biến mất trên nhiều node; dùng maxUnavailable nhỏ và ring.
9. **Dùng maxSurge khi agent độc quyền hostPort/socket/device.** Pod mới không thể coexist; thử trên node canary hoặc dùng OnDelete.
10. **Chỉ nhìn DaemonSet Pod Ready.** Agent có thể không ingest telemetry hoặc không hoạt động đúng; đo heartbeat và function.
11. **Không xét kernel/architecture/node pool.** Candidate có thể lỗi trên một loại node; chia ring đại diện.
12. **Coi Job là Deployment có rolling update.** Job là run hữu hạn; tạo Job version mới và quản lý output/checkpoint.
13. **Retry Job mà không idempotency.** Side effect bị lặp; dùng idempotency key và deduplication.
14. **Chạy Blue và Green trên cùng input production.** Output hoặc side effect bị nhân đôi; dùng dry-run/output staging.
15. **Dùng CronJob Replace mà không có checkpoint.** Job cũ có thể bị dừng giữa chừng; thiết kế cancellation/resume.
16. **Nghĩ suspend CronJob dừng Job hiện tại.** Suspend chỉ ngăn tạo Job mới; quản lý active Job riêng.
17. **Tăng parallelism không xét dependency capacity.** Database/queue bị quá tải; đặt rate limit và capacity budget.
18. **Rollback image nhưng bỏ qua data/output đã tạo.** Version cũ có thể không đọc được state mới; kiểm tra compatibility và compensation.

## 17. Checklist trước khi triển khai

| Hạng mục | StatefulSet | DaemonSet | Job/CronJob |
|---|---|---|---|
| Đơn vị rollout | Ordinal/member | Node/ring | Run/input partition |
| Identity/state | Pod identity, PVC | Node identity, host resource | Run ID, checkpoint |
| Canary | Partition/ordinal | Node ring | Sample/partition |
| Readiness | Member + quorum | Agent function + heartbeat | Job progress/output validation |
| Capacity | Quorum và storage | Node resources/coverage | Parallelism/dependency budget |
| Compatibility | Protocol/data format | Kernel/driver/host interface | Input/output schema |
| Rollback | Image + data recovery | Template + node recovery | Resume/compensate/new Job |
| Blue-Green | Replication/single-writer | Node pool/resource coexistence | Staging output/publish gate |
| Concurrency | Member update order | Node rollout limits | Idempotency/overlap policy |
| Evidence | Replication/integrity | Coverage/telemetry | Completion/output correctness |

Trước khi bắt đầu, xác nhận:
- Artifact/image digest bất biến.
- Manifest và controller strategy đã review.
- Health gate phản ánh trạng thái thật của workload.
- Có owner và người trực.
- Có rollback hoặc forward recovery plan.
- Có capacity headroom.
- Có cách xác định revision thực tế trên từng Pod/node/Job.
- Có điều kiện pause/abort rõ.
- Có backup/checkpoint/output staging phù hợp.
- Có audit record cho quyết định promotion.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao StatefulSet RollingUpdate thường cập nhật theo ordinal?

*Gợi ý trả lời:* StatefulSet bảo toàn identity và thường gắn storage riêng cho từng Pod. Thứ tự giúp kiểm soát member update và readiness, nhưng vẫn cần kiểm tra quorum/replication của ứng dụng.

**Câu 2.** partition bằng 2 trong StatefulSet có nghĩa gì với 3 replica có ordinal 0, 1, 2?

*Gợi ý trả lời:* Pod có ordinal từ 2 trở lên dùng revision mới; chỉ pod-2 được cập nhật. Hạ partition dần sẽ mở rộng số Pod được update.

**Câu 3.** Partition có đảm bảo 10% request tới candidate không?

*Gợi ý trả lời:* Không. Partition chọn Pod revision. Traffic share phụ thuộc Service, routing layer, connection và ứng dụng.

**Câu 4.** Khi nào DaemonSet maxSurge có thể không phù hợp?

*Gợi ý trả lời:* Khi hai agent không thể cùng tồn tại trên một node do hostPort, socket, hostPath, kernel module hoặc device độc quyền.

**Câu 5.** Vì sao Canary DaemonSet nên chia theo node ring?

*Gợi ý trả lời:* Giới hạn blast radius và kiểm tra khác biệt kernel, OS, architecture, zone, instance type và thiết bị trước khi cập nhật toàn fleet.

**Câu 6.** Vì sao Job không nên được xem như Deployment có rolling update?

*Gợi ý trả lời:* Job chạy đến khi hoàn thành một công việc; cần versioned run, input/output, checkpoint, retry và idempotency thay vì thay Pod phục vụ traffic.

**Câu 7.** CronJob Forbid và Replace khác nhau thế nào?

*Gợi ý trả lời:* Forbid bỏ qua lần tạo mới khi Job trước còn active; Replace thay Job active bằng Job mới theo semantics CronJob. Replace cần ứng dụng có cancellation/checkpoint an toàn.

**Câu 8.** Vì sao rollback Job có thể cần compensation thay vì chỉ chạy lại image cũ?

*Gợi ý trả lời:* Job cũ có thể đã ghi một phần dữ liệu hoặc tạo side effect. Cần xác định output/checkpoint và sửa hoặc bù trừ trước khi chạy lại.

## Kết luận

StatefulSet cần chiến lược bảo vệ identity, PVC, quorum và compatibility; RollingUpdate theo ordinal cùng partition thường hữu ích khi có thể chạy mixed version an toàn. DaemonSet cần bảo vệ coverage theo node, kiểm soát maxUnavailable/maxSurge, node ring và các tài nguyên host độc quyền. Job cần quản lý mỗi lần chạy như một đơn vị riêng với run ID, input/output, retry, checkpoint và idempotency; Canary được thực hiện trên một phần input hoặc partition, không phải tỷ lệ Pod phục vụ request.

Hãy chọn chiến lược theo semantics của workload. Trước khi promotion, xác minh health thực tế, capacity, compatibility và side effect. Khi rollback, phục hồi cả trạng thái dữ liệu/host/output liên quan, không chỉ đổi image. Các controller cung cấp cơ chế reconcile và rollout; tính an toàn cuối cùng vẫn phụ thuộc vào cách ứng dụng quản lý state, quorum, node capability và tính lặp lại của công việc.

