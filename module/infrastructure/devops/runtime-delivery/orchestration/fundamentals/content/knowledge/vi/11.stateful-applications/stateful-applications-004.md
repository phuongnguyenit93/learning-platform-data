# Đánh giá thứ tự khởi động, dừng và thay thế của nhóm có trạng thái

Một nhóm ứng dụng có trạng thái thường gồm nhiều tiến trình phụ thuộc lẫn nhau. Ví dụ, một cụm database có thể có node khởi tạo dữ liệu, node giữ vai trò primary và các replica theo sau. Các thành phần cần danh tính ổn định, volume gắn với từng thành viên và quy trình khởi động hoặc dừng phù hợp để tránh mất dữ liệu hay tạo ra hai tiến trình cùng ghi một trạng thái.

Kubernetes StatefulSet cung cấp danh tính Pod ổn định, thứ tự tạo/xóa có thể kiểm soát và volume claim riêng cho từng ordinal. Tuy nhiên, thứ tự của StatefulSet chỉ điều phối vòng đời Pod theo quy tắc đã khai báo. Nó không tự hiểu vai trò primary/replica, không tự tạo quorum, không bảo đảm dữ liệu đã đồng bộ và không thay thế cơ chế failover của database.

Để đánh giá đúng thứ tự khởi động, dừng và thay thế, cần xem đồng thời ba lớp: **cơ chế điều phối của Kubernetes**, **cách ứng dụng gia nhập/rời cụm**, và **vòng đời của dữ liệu lưu trữ**.

## 1. Vì sao thứ tự vòng đời quan trọng?

Với ứng dụng stateless, một Pod mới thường có thể bắt đầu xử lý request ngay sau khi cấu hình và kết nối mạng sẵn sàng. Với ứng dụng stateful, mỗi thành viên có thể giữ một phần dữ liệu hoặc có vai trò riêng. Khởi động sai thứ tự có thể khiến thành viên phụ thuộc kết nối tới một node chưa sẵn sàng; dừng sai thứ tự có thể làm mất quorum hoặc cắt kết nối khi transaction chưa hoàn tất.

Ví dụ một database cluster có ba thành viên:

- `db-0` khởi tạo cụm hoặc giữ vai trò điều phối ban đầu.
- `db-1` và `db-2` gia nhập cụm, đồng bộ dữ liệu từ thành viên hiện có.
- Các client chỉ gửi ghi tới thành viên đang giữ vai trò primary hoặc leader.

Khi tạo cụm mới, ứng dụng có thể yêu cầu một thành viên khởi tạo trước rồi các thành viên khác mới join. Khi dừng cụm, cần ngừng client và worker trước, sau đó dừng replica rồi mới dừng primary theo quy trình của database. Khi thay một Pod bị lỗi, ứng dụng cần xác định thành viên mới đang dùng dữ liệu nào, có cần catch up log hay không và khi nào nó được phép nhận traffic.

Kubernetes có thể kiểm soát thời điểm tạo Pod tiếp theo, nhưng ứng dụng phải cung cấp tín hiệu readiness chính xác và xử lý shutdown an toàn.

## 2. StatefulSet cung cấp danh tính ổn định

### 2.1. Ordinal và tên Pod

StatefulSet gán cho mỗi Pod một ordinal bắt đầu từ `0`. Với StatefulSet tên `db` có ba replica, các Pod thường có tên:

```text
db-0
db-1
db-2
```

Ordinal là một phần của danh tính Pod. Khi Pod `db-1` bị xóa và được tạo lại, Pod thay thế vẫn có tên `db-1` và ordinal `1`, dù UID của Pod mới khác UID của Pod cũ. Nhờ vậy, ứng dụng có thể gắn vai trò hoặc cấu hình thành viên với một danh tính ổn định.

Danh tính ổn định không có nghĩa Pod luôn ở cùng node. Scheduler có thể đặt Pod thay thế lên node khác nếu các ràng buộc và tài nguyên cho phép. Địa chỉ IP của Pod cũng có thể thay đổi; ứng dụng nên dùng DNS/service discovery thay vì lưu cứng IP.

### 2.2. Headless Service và DNS ổn định

StatefulSet thường tham chiếu một headless Service qua `spec.serviceName`. Headless Service không cấp một ClusterIP ảo; DNS có thể trả về các địa chỉ endpoint của Pod. Một Pod có thể được truy cập bằng tên dạng:

```text
db-0.db-peer.data.svc.cluster.local
db-1.db-peer.data.svc.cluster.local
db-2.db-peer.data.svc.cluster.local
```

Tên cụ thể phụ thuộc tên StatefulSet, governing Service, namespace và cluster domain. Ứng dụng dùng danh tính DNS này để tìm thành viên, còn EndpointSlice và DNS được cập nhật theo trạng thái endpoint.

### 2.3. Volume claim riêng cho từng Pod

`volumeClaimTemplates` cho phép StatefulSet tạo một PersistentVolumeClaim riêng cho từng ordinal. Ví dụ, `db-0` có claim riêng, `db-1` có claim riêng và `db-2` có claim riêng. Khi Pod được thay thế, claim tương ứng có thể được gắn lại để Pod mới tiếp tục dùng dữ liệu của ordinal đó.

Điều này khác với một thư mục ghi tạm trong container. Dữ liệu trong writable layer của container thường mất khi container được tạo lại; PVC có thể tồn tại độc lập với vòng đời Pod theo chính sách lưu trữ.

## 3. OrderedReady và Parallel quyết định thứ tự tạo/xóa Pod

StatefulSet có trường `podManagementPolicy` với hai giá trị chính:

| Chính sách | Tạo Pod | Scale down | Đặc điểm |
| --- | --- | --- | --- |
| `OrderedReady` | Tạo lần lượt theo ordinal tăng dần; chờ Pod trước đó Running và Ready trước khi tạo Pod tiếp theo | Xóa theo ordinal giảm dần; chờ Pod có ordinal cao hơn kết thúc trước khi tiếp tục | Phù hợp khi ứng dụng cần trình tự khởi tạo và dừng |
| `Parallel` | Có thể tạo các Pod cần thiết đồng thời, không chờ từng Pod Ready theo thứ tự | Có thể kết thúc các Pod cần giảm đồng thời | Phù hợp khi ứng dụng tự quản lý gia nhập/rời cụm và không cần thứ tự Pod |

`OrderedReady` là giá trị mặc định. Nó hữu ích khi thành viên có quan hệ phụ thuộc rõ ràng, nhưng có thể khiến tiến trình tạo hoặc cập nhật bị chặn nếu một Pod không đạt Ready. `Parallel` rút ngắn thời gian scale, nhưng ứng dụng phải chịu được việc các thành viên khởi động hoặc dừng gần như đồng thời.

`podManagementPolicy` điều chỉnh hành vi quản lý Pod khi scale; nó không thay thế `updateStrategy`. Khi cập nhật template bằng `RollingUpdate`, StatefulSet vẫn áp dụng quy trình cập nhật theo ordinal giảm dần và chờ Pod cập nhật đạt Ready, kể cả khi `podManagementPolicy` là `Parallel`.

Ví dụ rút gọn:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: db
spec:
  serviceName: db-peer
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: db
  template:
    metadata:
      labels:
        app: db
    spec:
      containers:
        - name: database
          image: example/database:1.0
          ports:
            - name: peer
              containerPort: 7000
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

Đây là cấu hình minh họa cấu trúc StatefulSet. Cần có Service `db-peer`, StorageClass phù hợp và image database có quy trình khởi tạo, join cluster, health check và shutdown tương ứng. YAML này không tự tạo replication hoặc cấu hình database cluster.

## 4. Đánh giá thứ tự khởi động

### 4.1. Trình tự với OrderedReady

Giả sử StatefulSet có ba replica và dùng `OrderedReady`:

1. Controller tạo `db-0`.
2. Kubernetes chờ `db-0` đạt trạng thái Running và Ready.
3. Khi `db-0` Ready, controller tạo `db-1`.
4. Khi `db-1` Ready, controller tạo `db-2`.
5. Nhóm được xem là sẵn sàng theo trạng thái Pod khi các điều kiện cần thiết đã đạt.

Trạng thái Ready cần phản ánh việc thành viên thực sự có thể tham gia phục vụ theo vai trò của nó. Nếu readiness probe chỉ kiểm tra tiến trình còn sống, `db-1` có thể được đánh dấu Ready trước khi đồng bộ dữ liệu xong. Khi đó StatefulSet có thể tạo `db-2` quá sớm dù ứng dụng chưa sẵn sàng về mặt nghiệp vụ.

### 4.2. Startup probe và readiness probe

Startup probe cho ứng dụng thời gian khởi động lâu. Trong thời gian startup probe chưa thành công, kubelet chưa áp dụng liveness/readiness theo cách thông thường. Readiness probe cho biết Pod có thể nhận traffic hoặc tham gia nhóm backend hay chưa.

Với database hoặc hệ thống phân tán, readiness có thể cần kiểm tra:

- Tiến trình đã khởi động và đọc được cấu hình.
- Volume đã mount và dữ liệu cần thiết đã được mở.
- Thành viên đã kết nối được với các peer cần thiết.
- Quá trình recovery hoặc đồng bộ dữ liệu đã đạt điều kiện tối thiểu.
- Thành viên có vai trò hiện tại phù hợp để nhận loại traffic tương ứng.

Không nên làm readiness phụ thuộc vào mọi dịch vụ bên ngoài theo cách khiến tất cả Pod cùng NotReady khi một phụ thuộc không thiết yếu bị lỗi. Probe cần phản ánh đúng hợp đồng phục vụ và có timeout, period, failure threshold phù hợp.

### 4.3. OrderedReady có thể chặn scale up

Nếu `db-1` khởi động nhưng không đạt Ready, StatefulSet với `OrderedReady` sẽ không tiếp tục tạo `db-2` theo trình tự thông thường. Điều này giúp tránh khởi động dây chuyền khi thành viên trước chưa sẵn sàng, nhưng cũng có thể làm rollout hoặc scale up bị kẹt.

Khi gặp tình huống này, cần xem Pod `db-1`, event, log, volume attach/mount, DNS peer, readiness probe và trạng thái recovery. Tăng replica hoặc xóa Pod liên tục thường không giải quyết được nguyên nhân gốc.

### 4.4. Khi nào chọn Parallel?

`Parallel` phù hợp nếu ứng dụng có cơ chế bootstrap và membership độc lập với thứ tự ordinal, có thể khởi động nhiều thành viên cùng lúc và tự xử lý bầu chọn/quorum. Nó cũng hữu ích khi các Pod là worker stateful độc lập, mỗi Pod giữ shard hoặc partition riêng và ứng dụng quản lý việc phân phối dữ liệu.

Parallel không có nghĩa các Pod sẽ sẵn sàng cùng lúc hoặc được đặt lên cùng một node. Scheduler vẫn lập lịch từng Pod theo tài nguyên, affinity, topology, volume và chính sách khác. Parallel chỉ thay đổi ràng buộc thứ tự quản lý Pod của StatefulSet.

## 5. Đánh giá thứ tự dừng

### 5.1. OrderedReady scale down theo thứ tự ngược

Với ba Pod `db-0`, `db-1`, `db-2`, khi scale từ ba replica xuống một replica theo `OrderedReady`, controller kết thúc `db-2` trước, chờ Pod đó kết thúc rồi mới kết thúc `db-1`. `db-0` tiếp tục chạy.

Thứ tự ngược thường phù hợp với nhóm có ordinal, trong đó thành viên được tạo sau có thể phụ thuộc vào thành viên trước. Tuy nhiên, ứng dụng vẫn cần quy trình rời cụm riêng: replica phải ngừng nhận ghi, hoàn tất hoặc hủy công việc, đóng kết nối peer và báo cho các thành viên còn lại trước khi thoát.

### 5.2. Graceful termination

Khi Pod được yêu cầu kết thúc, Kubernetes bắt đầu thời gian chờ `terminationGracePeriodSeconds` (mặc định thường là 30 giây nếu không cấu hình khác). Kubelet chạy `preStop` hook nếu có, sau đó gửi tín hiệu kết thúc tới tiến trình chính của container, thường là `SIGTERM`. Khi hết grace period, tiến trình chưa kết thúc có thể bị buộc dừng bằng `SIGKILL`.

Ứng dụng stateful nên xử lý shutdown theo các bước:

1. Ngừng nhận request hoặc tác vụ mới.
2. Rút khỏi service discovery hoặc đánh dấu không còn nhận traffic nếu kiến trúc yêu cầu.
3. Hoàn tất transaction đang chạy hoặc rollback theo quy tắc ứng dụng.
4. Gửi thông báo rời cụm, nhường leader hoặc chuyển vai trò nếu cần.
5. Flush dữ liệu và log cần thiết, đóng kết nối và giải phóng lock.
6. Thoát trước khi grace period kết thúc.

Ví dụ cấu hình:

```yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: database
      image: example/database:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/prepare-shutdown"]
```

Giá trị `90` giây chỉ là ví dụ. Cần đo thời gian shutdown thực tế và kiểm tra hook có idempotent hay không. `preStop` và quá trình chờ TERM cùng tiêu thụ grace period; hook chạy quá lâu có thể khiến tiến trình không còn đủ thời gian hoàn tất shutdown.

### 5.3. Scale down khác với xóa StatefulSet

Khi scale down StatefulSet, `OrderedReady` áp dụng thứ tự kết thúc Pod theo ordinal giảm dần. Tuy nhiên, xóa trực tiếp đối tượng StatefulSet không bảo đảm các Pod được kết thúc theo đúng thứ tự đó.

Nếu cần dừng nhóm theo thứ tự an toàn, hãy giảm `replicas` về `0`, chờ các Pod kết thúc theo quy trình đã định, xác minh ứng dụng đã dừng sạch rồi mới xóa StatefulSet. Không giả định thao tác `kubectl delete statefulset` tự động thực hiện một lần shutdown có thứ tự cho toàn nhóm.

### 5.4. PDB không thay thế quy trình shutdown

PodDisruptionBudget giới hạn một số gián đoạn tự nguyện qua eviction API. PDB không phải cơ chế shutdown theo thứ tự của ứng dụng, không chặn mọi thao tác xóa Pod trực tiếp và không bảo vệ trước lỗi node hoặc sự cố bất ngờ. Việc scale StatefulSet cũng không nên dựa vào PDB như một bảo đảm rằng mọi thành viên sẽ được dừng theo quy tắc nghiệp vụ.

## 6. Đánh giá thay thế Pod

### 6.1. Pod thay thế giữ ordinal, nhưng có UID mới

Khi `db-1` bị xóa, StatefulSet controller tạo lại Pod mang tên `db-1` nếu replica mong muốn vẫn bao gồm ordinal này. Pod mới có UID mới và có thể được lập lịch lên node khác. Danh tính ordinal và DNS ổn định giúp các peer nhận diện thành viên, còn UID phân biệt hai lần tồn tại của đối tượng Pod.

### 6.2. PVC tương ứng có thể được tái sử dụng

Với `volumeClaimTemplates`, Pod thay thế thường dùng lại PVC được tạo cho ordinal đó. Điều này cho phép database tiếp tục recovery từ dữ liệu trên volume. Tuy nhiên, việc mount thành công không có nghĩa dữ liệu đã nhất quán hoặc database có thể phục vụ ngay. Ứng dụng có thể cần replay log, kiểm tra checksum, đồng bộ với leader hoặc hoàn tất recovery.

Storage backend, CSI driver và access mode quyết định cách volume detach/attach. `ReadWriteOnce` thường cho phép volume được mount read-write trên một node; nó không đồng nghĩa tuyệt đối với chỉ một Pod có thể truy cập volume trong mọi trường hợp. `ReadWriteOncePod` giới hạn việc mount bởi một Pod theo hỗ trợ của Kubernetes/CSI. Dù dùng access mode nào, ứng dụng vẫn cần cơ chế bảo vệ ghi đồng thời và fencing phù hợp.

### 6.3. Cẩn trọng với force deletion và node partition

Nếu node cũ mất kết nối với control plane, Pod có thể vẫn đang chạy trên node đó trong khi API server không nhận được trạng thái cập nhật. Xóa cưỡng bức Pod object có thể khiến StatefulSet tạo Pod mới cùng ordinal trên node khác. Nếu tiến trình cũ vẫn hoạt động và volume chưa được fencing/detach an toàn, có nguy cơ hai tiến trình cùng ghi dữ liệu hoặc tạo split-brain.

Trước khi force delete một Pod stateful, cần xác minh node cũ đã tắt hoặc đã được fencing ở tầng hạ tầng, volume không còn được ghi bởi tiến trình cũ và backend hỗ trợ attach an toàn. Không dùng force deletion như thao tác khắc phục mặc định khi Pod ở trạng thái Unknown hoặc node NotReady.

### 6.4. PVC retention và PV reclaim policy là hai lớp khác nhau

StatefulSet có thể khai báo `persistentVolumeClaimRetentionPolicy` với các lựa chọn `whenDeleted` và `whenScaled` là `Retain` hoặc `Delete` (khả năng sử dụng phụ thuộc phiên bản Kubernetes). Mặc định thường là `Retain`, nghĩa là PVC được giữ lại khi StatefulSet bị xóa hoặc scale down theo chính sách.

PV còn có reclaim policy riêng, thường là `Retain` hoặc `Delete`, quyết định backend lưu trữ được xử lý thế nào sau khi PVC bị xóa và PV được giải phóng. Hai chính sách này không giống nhau:

- StatefulSet PVC retention policy quyết định PVC có bị xóa trong một số thao tác với StatefulSet hay không.
- PV reclaim policy quyết định điều gì xảy ra với tài nguyên lưu trữ khi claim đã được giải phóng.

Trước khi scale down hoặc xóa StatefulSet, hãy xác minh PVC nào còn tồn tại, dữ liệu nào cần giữ, quy trình backup và cách tái sử dụng claim khi scale up lại.

## 7. StatefulSet không tự quản lý replication và quorum

StatefulSet quản lý danh tính và vòng đời Pod. Nó không tự biết thành viên nào là primary, replica, leader hay follower. Nó cũng không tự thực hiện consensus, bầu chọn leader, đồng bộ log, chống split-brain hoặc bảo đảm transaction.

Trong database cluster, các cơ chế này thường do database engine, operator hoặc hệ thống điều phối chuyên biệt quản lý. Một operator có thể quan sát trạng thái database và tạo hành động phù hợp, ví dụ bootstrap, promote replica hoặc thay thế thành viên. Cần xác định rõ thành phần nào là nguồn quyết định vai trò và thành phần nào chỉ thực thi vòng đời Pod.

### 7.1. Quorum và số thành viên

Một số hệ thống phân tán dùng quorum để quyết định có thể tiếp tục ghi hoặc bầu leader hay không. Với mô hình quorum đa số đơn giản, cụm có `N` thành viên cần ít nhất `floor(N/2) + 1` thành viên để đạt đa số. Ví dụ cụm ba thành viên cần hai; cụm năm thành viên cần ba.

Đây là mô hình khái quát, không phải quy tắc cho mọi database. Một số hệ thống có witness, voting member, data member hoặc quorum theo cơ chế riêng. Việc giảm replica hoặc dừng nhiều Pod cùng lúc có thể làm mất quorum dù Kubernetes vẫn có thể tạo Pod mới sau đó.

### 7.2. Readiness phải phản ánh trạng thái thành viên

Nếu mọi Pod đều Ready ngay khi tiến trình mở cổng, Service có thể gửi traffic tới replica chưa catch up hoặc node không phải leader. Ứng dụng có thể cần nhiều readiness endpoint hoặc Service riêng cho primary và replica. Việc xác định leader có thể do operator, proxy hoặc cơ chế service discovery của database đảm nhiệm.

Readiness probe nên phản ánh khả năng nhận loại request mà endpoint công bố. Nếu một replica chỉ được dùng cho đọc sau khi đồng bộ đạt ngưỡng, readiness của endpoint đọc cần xét trạng thái replication. Không nên đánh dấu một thành viên là sẵn sàng ghi chỉ vì TCP port đang mở.

## 8. Rolling update cho nhóm stateful

StatefulSet hỗ trợ chiến lược update `RollingUpdate` và `OnDelete`.

### 8.1. RollingUpdate

Với `RollingUpdate`, StatefulSet cập nhật Pod theo thứ tự ordinal giảm dần, thường bắt đầu từ ordinal cao nhất. Controller chờ Pod được cập nhật đạt Running và Ready trước khi tiếp tục Pod tiếp theo. Điều này tạo một chuỗi thay thế có kiểm soát.

Thứ tự mặc định có thể phù hợp với một số database cluster, nhưng không tự động bảo đảm an toàn về tương thích dữ liệu. Nếu phiên bản mới thay đổi protocol replication hoặc schema không tương thích với phiên bản cũ, việc rolling update có thể làm cụm mất khả năng giao tiếp.

### 8.2. Partition

`rollingUpdate.partition` cho phép giới hạn ordinal được cập nhật. Ví dụ StatefulSet có năm replica với partition bằng `3`, các Pod có ordinal từ `3` trở lên được cập nhật khi template thay đổi, còn `db-0`, `db-1`, `db-2` giữ phiên bản cũ. Giảm partition từng bước có thể mở rộng rollout xuống các ordinal thấp hơn.

Partition hữu ích cho canary theo ordinal hoặc triển khai có kiểm soát. Nó không tự xác minh tương thích database, dữ liệu hay quorum; người vận hành cần kiểm tra sức khỏe cụm trước khi tiếp tục giảm partition.

### 8.3. OnDelete

Với `OnDelete`, thay đổi Pod template không tự động thay các Pod hiện có. Pod chỉ được tạo lại theo template mới sau khi bị xóa. Cách này cho phép operator hoặc người vận hành điều khiển chính xác thời điểm thay từng thành viên, nhưng đòi hỏi quy trình rollout và kiểm tra thủ công/chuyên biệt.

## 9. Thiết kế thứ tự cho một cụm database ba thành viên

Giả sử một cụm database dùng ba ordinal `db-0`, `db-1`, `db-2`, có một leader và hai follower. Trình tự cụ thể phụ thuộc database, nhưng có thể xây dựng kế hoạch đánh giá như sau:

| Giai đoạn | Hành động điều phối | Điều kiện ứng dụng cần xác nhận |
| --- | --- | --- |
| Bootstrap | Tạo `db-0` trước theo OrderedReady | `db-0` khởi tạo dữ liệu hệ thống và sẵn sàng nhận thành viên |
| Join | Tạo `db-1`, sau đó `db-2` | Mỗi follower kết nối peer, đồng bộ và đạt readiness phù hợp |
| Phục vụ | Giữ đủ replica mong muốn | Quorum/leader ổn định, endpoint chỉ công bố thành viên phù hợp |
| Scale down | Kết thúc ordinal cao trước | Thành viên rời cụm an toàn, quorum vẫn được duy trì |
| Thay Pod | Tạo lại cùng ordinal và dùng PVC tương ứng | Recovery/catch-up hoàn tất trước khi nhận traffic |
| Shutdown toàn cụm | Ngừng client, scale về 0 theo thứ tự | Transaction hoàn tất, vai trò được nhường và dữ liệu được flush |
| Khởi động lại | Tạo thành viên theo trình tự hoặc policy ứng dụng hỗ trợ | Thành viên phục hồi dữ liệu, bầu leader và xác nhận quorum |

Không nên coi `db-0` luôn là leader chỉ vì ordinal nhỏ nhất. Leader có thể thay đổi sau failover. Nếu ứng dụng gắn vai trò với ordinal, cần có cơ chế cập nhật vai trò và fencing để tránh hai leader cùng nhận ghi.

## 10. Sơ đồ vòng đời và thay thế

```mermaid
flowchart TD
    A[StatefulSet khai báo replicas và policy] --> B[Controller tạo Pod theo ordinal]
    B --> C[Pod khởi động, mount PVC và khôi phục dữ liệu]
    C --> D{Readiness đạt?}
    D -->|Chưa| E[Giữ trạng thái chưa sẵn sàng; điều tra bootstrap/recovery]
    E --> D
    D -->|Rồi| F[Tạo ordinal tiếp theo hoặc phục vụ]
    F --> G{Scale down, update hay Pod lỗi?}
    G -->|Scale down| H[Kết thúc theo ordinal giảm dần]
    G -->|Update| I[Thay Pod theo RollingUpdate hoặc OnDelete]
    G -->|Pod bị mất| J[Controller tạo Pod cùng ordinal]
    I --> K[Graceful shutdown và thay Pod]
    J --> K
    K --> L[Mount PVC tương ứng và recovery]
    L --> D
    H --> M[Nhóm còn số replica mong muốn]
```

Sơ đồ mô tả vòng điều khiển khái quát. Cơ chế phục hồi dữ liệu, bầu leader và xác nhận quorum nằm ở ứng dụng/database hoặc operator.

## 11. Chẩn đoán khi thứ tự bị kẹt hoặc thay thế không an toàn

### 11.1. Pod ordinal sau không được tạo

Kiểm tra Pod ordinal trước đó có Running và Ready không, sau đó xem:

```bash
kubectl get statefulset -n <namespace>
kubectl get pods -n <namespace> -o wide
kubectl describe statefulset <statefulset-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Nếu Pod trước chưa Ready, xem startup/readiness probe, log bootstrap, DNS peer, Secret/configuration, PVC và volume mount. Không vội đổi `podManagementPolicy` sang Parallel chỉ để vượt qua điểm nghẽn; làm vậy có thể khiến ứng dụng khởi động nhiều thành viên trước khi dữ liệu hoặc quorum sẵn sàng.

### 11.2. Pod thay thế bị Pending

Kiểm tra scheduler event, resource requests, node affinity, taints/tolerations, topology spread và trạng thái PVC/PV. Với volume có topology hoặc access mode giới hạn, node mới có thể không gắn được volume. Xác minh Pod cũ đã thực sự dừng và backend storage cho phép attach trước khi thao tác force delete.

### 11.3. Pod chạy nhưng không Ready

Kiểm tra log recovery, trạng thái replication, lag, peer discovery và vai trò hiện tại. Một Pod có thể Running nhưng chưa sẵn sàng phục vụ. Readiness cần phản ánh điều kiện ứng dụng, không chỉ sự tồn tại của process.

### 11.4. Scale down bị chậm

Với OrderedReady, controller chờ Pod ordinal cao hơn kết thúc trước khi tiếp tục. Nếu Pod bị kẹt terminating, kiểm tra `preStop`, signal handling, finalizer, thời gian grace period, volume detach và trạng thái ứng dụng. Nếu ứng dụng cần thời gian shutdown dài, điều chỉnh grace period theo số liệu thực tế và bảo đảm không cắt transaction đang chạy.

## 12. Các lỗi thiết kế thường gặp

- **Coi ordinal là vai trò database cố định.** Ordinal tạo danh tính ổn định, không bảo đảm thành viên đó luôn là leader hoặc primary.
- **Readiness chỉ kiểm tra port.** Pod có thể mở port nhưng chưa catch up dữ liệu hoặc chưa đủ điều kiện nhận ghi.
- **Dùng Parallel mà ứng dụng chưa hỗ trợ bootstrap đồng thời.** Nhiều thành viên có thể khởi động cùng lúc và tranh chấp khởi tạo hoặc quorum.
- **Dùng OrderedReady nhưng readiness không bao giờ đạt.** Scale up và rolling update bị chặn ở một ordinal.
- **Xóa StatefulSet trực tiếp khi cần shutdown có thứ tự.** Việc xóa đối tượng không bảo đảm Pod dừng theo thứ tự; hãy scale về 0 và chờ hoàn tất trước.
- **Force delete Pod trên node mất kết nối.** Tiến trình cũ có thể vẫn chạy và tiếp tục ghi, gây split-brain hoặc hỏng dữ liệu.
- **Cho rằng PVC luôn được xóa cùng Pod.** PVC retention và PV reclaim policy là hai chính sách riêng; cần xác minh dữ liệu sẽ được giữ hay xóa.
- **Cho rằng StatefulSet cung cấp replication.** StatefulSet quản lý Pod và danh tính; database/operator phải quản lý đồng bộ, quorum, leader và failover.
- **Dùng PDB như một bảo đảm chống mọi lần dừng.** PDB chỉ kiểm soát một số eviction tự nguyện, không thay thế shutdown protocol.

## 13. Bài thực hành

### Bài 1: Quan sát OrderedReady

Tạo StatefulSet thử nghiệm có ba replica và `podManagementPolicy: OrderedReady`. Theo dõi thứ tự tạo Pod, trạng thái Ready và ordinal. Tạm làm readiness của một Pod không đạt trong namespace lab rồi quan sát controller có tiếp tục tạo ordinal sau hay không.

Trả lời: Pod nào được tạo trước? Điều kiện nào cho phép tạo Pod tiếp theo? Vì sao readiness sai có thể chặn toàn nhóm?

### Bài 2: So sánh Parallel

Tạo một StatefulSet lab khác với `podManagementPolicy: Parallel`. Quan sát các Pod được tạo gần nhau về thời gian và so sánh với OrderedReady. Không dùng ứng dụng có dữ liệu quan trọng cho bài thử.

Trả lời: Thành phần nào chịu trách nhiệm đảm bảo các Pod khởi tạo an toàn khi không có thứ tự? Khi nào Parallel phù hợp?

### Bài 3: Quan sát scale down và PVC

Scale StatefulSet từ ba replica xuống một, theo dõi thứ tự Pod kết thúc và danh sách PVC còn lại. Kiểm tra retention policy của StatefulSet và reclaim policy của PV trong môi trường lab.

Trả lời: PVC nào còn tồn tại? Điều gì xảy ra khi scale up lại? Vì sao cần xác minh dữ liệu trước khi tái sử dụng claim?

### Bài 4: Thiết kế shutdown protocol

Vẽ thứ tự dừng một ứng dụng gồm API, worker, database primary và database replicas. Đánh dấu nơi ngừng nhận request, hoàn tất transaction, nhường leader, flush dữ liệu và đóng kết nối. So sánh trình tự đó với thứ tự ordinal của StatefulSet.

Trả lời: Những bước nào StatefulSet điều phối được? Những bước nào phải do ứng dụng hoặc operator thực hiện?

## 14. Checklist đánh giá trước khi vận hành

- [ ] Đã xác định ordinal đại diện cho danh tính nào và DNS ổn định ra sao chưa?
- [ ] Mỗi Pod có PVC riêng và chính sách retention/reclaim phù hợp chưa?
- [ ] Ứng dụng có yêu cầu thứ tự khởi động hoặc dừng không?
- [ ] `OrderedReady` hay `Parallel` phù hợp với bootstrap và membership protocol?
- [ ] Readiness có phản ánh khả năng tham gia cụm, replication catch-up và quyền nhận traffic không?
- [ ] Startup probe có đủ thời gian cho recovery dữ liệu không?
- [ ] Ứng dụng xử lý SIGTERM, preStop và grace period đủ lâu chưa?
- [ ] Scale down có giữ được quorum và không dừng nhầm leader không?
- [ ] Pod thay thế có thể mount đúng PVC và có quy trình recovery/fencing không?
- [ ] Đã hiểu khác biệt giữa scale down, delete StatefulSet, RollingUpdate và OnDelete chưa?
- [ ] Đã kiểm thử backup/restore, failover và tình huống node partition chưa?
- [ ] Đã xác định rõ trách nhiệm của StatefulSet, operator và database engine chưa?

Người học nắm vững chủ đề khi có thể dự đoán thứ tự tạo, dừng và thay thế Pod theo `podManagementPolicy`; đánh giá được tác động của readiness, graceful termination, PVC và volume attachment; đồng thời chỉ ra những phần thuộc trách nhiệm của database/operator như replication, quorum, leader election và recovery. Đây là cơ sở để vận hành nhóm stateful an toàn trong cluster.
