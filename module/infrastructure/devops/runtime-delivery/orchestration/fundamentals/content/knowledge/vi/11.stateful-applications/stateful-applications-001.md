# Phân biệt trạng thái trong bộ nhớ, trên đĩa và trong dịch vụ dữ liệu ngoài

Một ứng dụng có trạng thái thường giữ dữ liệu ở nhiều nơi cùng lúc. Tiến trình có thể lưu session hoặc cache trong RAM, ghi file tạm và dữ liệu làm việc lên filesystem, đồng thời lưu dữ liệu nghiệp vụ trong cơ sở dữ liệu hoặc một dịch vụ lưu trữ riêng. Những nơi này có vòng đời và mức độ bền vững khác nhau.

Khi container restart, Pod bị thay thế hoặc node gặp sự cố, dữ liệu trong RAM có thể mất ngay; file trong writable layer của container cũng có thể mất khi container được tạo lại; dữ liệu trên PersistentVolume có thể tiếp tục tồn tại qua lần tạo Pod mới; dữ liệu trong database hoặc dịch vụ dữ liệu độc lập thường có vòng đời riêng với ứng dụng. Nếu không phân biệt các lớp này, đội vận hành dễ nhầm rằng “container chạy lại” đồng nghĩa “dữ liệu vẫn còn”, hoặc cho rằng gắn volume đã đủ để bảo đảm an toàn dữ liệu.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu vòng đời workload, lưu trữ và khả năng tự phục hồi trên Kubernetes. Bài này phân biệt state trong bộ nhớ, state trên đĩa và state do dịch vụ dữ liệu ngoài tiến trình ứng dụng quản lý; từ đó chọn đúng nơi lưu dữ liệu, thiết kế phục hồi và chẩn đoán sự cố.

## 1. State là gì?

**State (trạng thái)** là dữ liệu mà ứng dụng cần giữ để tiếp tục hoạt động hoặc trả lời yêu cầu trong tương lai. State có thể gồm:

- Session đăng nhập, giỏ hàng hoặc thông tin phiên làm việc.
- Cache kết quả truy vấn hoặc dữ liệu đã tính toán.
- File tải lên, file xuất báo cáo hoặc dữ liệu đang xử lý.
- Bản ghi đơn hàng, giao dịch, tài khoản và lịch sử nghiệp vụ.
- Message đang chờ xử lý, offset tiêu thụ hoặc checkpoint của tác vụ.
- Cấu hình và metadata cần giữ qua lần khởi động.

Không phải mọi state đều có cùng yêu cầu. Cache có thể tái tạo từ nguồn khác; session có thể được lưu trong database hoặc cache dùng chung; dữ liệu giao dịch thường cần độ bền vững và tính nhất quán cao; file tạm có thể chỉ cần tồn tại trong một lần xử lý.

Khi thiết kế, hãy hỏi ba câu:

1. Dữ liệu có thể mất mà không gây ảnh hưởng nghiệp vụ không?
2. Dữ liệu cần tồn tại qua những sự kiện nào: restart tiến trình, restart container, thay Pod, mất node hay mất cả zone?
3. Thành phần nào là nguồn dữ liệu có thẩm quyền (source of truth) và chịu trách nhiệm khôi phục?

## 2. Ba vị trí lưu state thường gặp

| Vị trí | Ví dụ | Vòng đời điển hình | Rủi ro chính |
|---|---|---|---|
| Trong bộ nhớ (RAM) | Biến tiến trình, cache cục bộ, session trong heap | Gắn với tiến trình hoặc môi trường thực thi | Mất khi tiến trình/container bị dừng hoặc Pod/node bị thay thế |
| Trên filesystem/đĩa | Writable layer, emptyDir, volume, PersistentVolume | Phụ thuộc loại filesystem hoặc volume | Có loại chỉ tồn tại theo container/Pod; volume bền vững vẫn có thể lỗi hoặc mất |
| Trong dịch vụ dữ liệu riêng | Database, object storage, message broker, cache dùng chung | Được quản lý theo vòng đời của dịch vụ dữ liệu | Lỗi mạng, mất dịch vụ, sai consistency, quyền truy cập hoặc backup không đầy đủ |

“Dịch vụ dữ liệu ngoài” trong bài này nghĩa là dịch vụ nằm ngoài tiến trình ứng dụng. Dịch vụ đó có thể được triển khai trong cùng Kubernetes cluster hoặc được cung cấp bên ngoài cluster. Điều quan trọng là ứng dụng truy cập nó qua giao thức/API và vòng đời dữ liệu được quản lý độc lập với vòng đời container của ứng dụng.

## 3. State trong bộ nhớ: nhanh nhưng gắn với tiến trình

RAM thường được dùng để lưu:

- Biến và cấu trúc dữ liệu mà tiến trình đang xử lý.
- Cache cục bộ để giảm số lần đọc database.
- Session hoặc token tạm trong bộ nhớ.
- Hàng đợi nội bộ và kết quả trung gian.
- Buffer khi đọc/ghi file hoặc truyền dữ liệu qua mạng.

Đọc/ghi RAM nhanh và thuận tiện, nhưng dữ liệu này thường không tồn tại sau khi tiến trình kết thúc. Khi container restart, tiến trình mới bắt đầu với không gian bộ nhớ mới. Nếu Pod được tạo lại trên node khác, state trong RAM của Pod cũ không tự chuyển sang Pod mới.

### Ví dụ cache cục bộ

Một Pod API lưu thông tin sản phẩm thường truy cập trong bộ nhớ:

1. Request đầu tiên đọc sản phẩm từ database.
2. Ứng dụng đưa kết quả vào cache RAM.
3. Request sau đọc từ cache để giảm latency.
4. Khi Pod restart, cache cục bộ mất.
5. Request tiếp theo đọc lại từ database và tạo cache mới.

Đây là hành vi chấp nhận được nếu cache chỉ là bản sao có thể tái tạo. Nhưng nếu ứng dụng chỉ lưu đơn hàng mới trong RAM và trả về thành công trước khi ghi dữ liệu vào nơi bền vững, restart có thể làm mất đơn hàng.

### Nhiều replica không tự chia sẻ RAM

Hai Pod của cùng một Deployment có hai vùng bộ nhớ riêng:

- Cache của Pod A không tự xuất hiện trong Pod B.
- Session lưu trong RAM của Pod A có thể không tồn tại khi request tiếp theo đến Pod B.
- Một biến đếm trong RAM của từng Pod không phải bộ đếm toàn hệ thống.

Có thể dùng session affinity để tăng khả năng request quay lại cùng một Pod, nhưng affinity không biến RAM thành nơi lưu bền vững. Khi Pod bị thay thế, session vẫn mất. Với state cần chia sẻ giữa replica, hãy cân nhắc database, distributed cache hoặc dịch vụ session dùng chung.

### Khi nào RAM là nơi lưu phù hợp?

- Cache có thể tái tạo.
- Buffer và dữ liệu trung gian chỉ cần trong thời gian xử lý.
- Kết quả tính toán tạm thời.
- Session có thể mất hoặc đã được lưu bền vững ở nơi khác.
- Lock hoặc trạng thái nội bộ chỉ có ý nghĩa trong một tiến trình.

Không nên dùng RAM cục bộ làm nguồn dữ liệu có thẩm quyền cho thông tin nghiệp vụ cần tồn tại qua restart hoặc cần được chia sẻ giữa nhiều replica.

## 4. State trên filesystem: cần biết chính xác filesystem thuộc vòng đời nào

Một container nhìn thấy filesystem gồm image và các lớp ghi. Không phải mọi file được ghi trong container đều có cùng mức độ bền vững.

### Writable layer của container

Image container thường được tạo từ các lớp chỉ đọc. Khi container chạy, runtime cung cấp một lớp ghi cho container. File ứng dụng ghi vào đường dẫn không được mount volume thường nằm trong writable layer này.

Khi tiến trình trong container restart nhưng container vẫn còn, lớp ghi có thể vẫn còn. Nhưng khi container bị xóa và được tạo lại, lớp ghi mới có thể bắt đầu từ image; dữ liệu ghi ở lớp cũ không được bảo đảm giữ lại. Pod cũng có thể bị thay thế trong rollout hoặc tự phục hồi.

Vì vậy, writable layer phù hợp với file tạm của một lần chạy, không phù hợp làm nơi lưu dữ liệu cần giữ qua vòng đời container.

### emptyDir: tồn tại theo vòng đời Pod

Volume emptyDir được tạo khi Pod được gán vào node và tồn tại trong suốt vòng đời Pod đó. Nếu container trong Pod restart, dữ liệu trong emptyDir vẫn có thể còn. Khi Pod bị xóa khỏi node, emptyDir cũng bị xóa.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: example/report-worker:1.0
      volumeMounts:
        - name: workdir
          mountPath: /work
  volumes:
    - name: workdir
      emptyDir: {}
~~~

Thư mục /work được mount từ emptyDir. Container có thể restart và tiếp tục nhìn thấy file trong volume nếu Pod vẫn còn. Nếu Pod được xóa và tạo mới, volume emptyDir mới được tạo; file cũ không được giữ.

emptyDir phù hợp với:

- File trung gian giữa các container trong cùng Pod.
- Cache tạm theo vòng đời Pod.
- File giải nén hoặc dữ liệu xử lý trong một lần chạy.
- Chia sẻ dữ liệu giữa sidecar và container ứng dụng.

Nếu khai báo emptyDir với medium: Memory, volume được lưu trong RAM (tmpfs) và dung lượng sử dụng được tính vào memory usage của container/Pod theo cơ chế Kubernetes. Không dùng tùy chọn này cho dữ liệu lớn nếu chưa tính ngân sách memory.

### PersistentVolume và PersistentVolumeClaim

Kubernetes dùng PersistentVolume (PV) để biểu diễn tài nguyên lưu trữ và PersistentVolumeClaim (PVC) để workload yêu cầu dung lượng, access mode và các đặc tính cần thiết. PVC có thể được bind với PV có sẵn hoặc kích hoạt dynamic provisioning qua StorageClass.

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
~~~

Pod có thể mount claim:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-db
spec:
  containers:
    - name: database
      image: example/database:1.0
      volumeMounts:
        - name: data
          mountPath: /var/lib/database
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
~~~

Nếu Pod bị xóa và tạo lại, PVC vẫn tồn tại độc lập và có thể được Pod mới mount lại nếu storage backend, topology, access mode và trạng thái volume cho phép. Đây là khác biệt quan trọng so với emptyDir.

### PV bền vững không có nghĩa dữ liệu bất tử

PersistentVolume giúp tách vòng đời dữ liệu khỏi vòng đời Pod, nhưng vẫn có các rủi ro:

- Storage backend hoặc ổ đĩa vật lý có thể lỗi.
- Volume có thể chỉ gắn được ở một node hoặc một zone.
- Cấu hình reclaim policy có thể quyết định PV/data được giữ hay xóa sau khi PVC bị xóa.
- Snapshot có thể không nhất quán với ứng dụng nếu không phối hợp quiesce hoặc backup logic.
- Người vận hành có thể xóa nhầm PVC/PV hoặc ghi đè dữ liệu.
- Một lỗi ứng dụng có thể ghi dữ liệu sai lên volume bền vững.

Để bảo vệ dữ liệu, cần backup, snapshot phù hợp, kiểm soát quyền xóa và thử nghiệm restore. Replication ở tầng storage hoặc database cũng không thay thế backup độc lập.

### Access mode không phải chính sách đồng thời của ứng dụng

Một số access mode thường gặp:

| Access mode | Ý nghĩa khái quát |
|---|---|
| ReadWriteOnce (RWO) | Volume có thể được mount read-write bởi một node; nhiều Pod trên cùng node có thể cùng sử dụng tùy driver và cách triển khai |
| ReadOnlyMany (ROX) | Volume có thể được mount read-only bởi nhiều node nếu driver hỗ trợ |
| ReadWriteMany (RWX) | Volume có thể được mount read-write bởi nhiều node nếu driver hỗ trợ |
| ReadWriteOncePod (RWOP) | Volume chỉ được mount read-write bởi một Pod tại một thời điểm, khi CSI driver hỗ trợ yêu cầu này |

Access mode mô tả khả năng mount do Kubernetes/storage driver hỗ trợ; nó không tự bảo đảm ứng dụng ghi đồng thời an toàn. Nếu nhiều tiến trình cùng sửa một file hoặc database trên shared filesystem, ứng dụng vẫn cần locking, transaction và cơ chế nhất quán phù hợp.

### Local PersistentVolume

Local PV dùng thiết bị lưu trữ gắn trực tiếp vào node. Loại này có thể đem lại hiệu năng tốt, nhưng dữ liệu gắn với node cụ thể. PV local có node affinity, nên nếu node mất hoặc thiết bị không truy cập được, Pod không thể đơn giản mount volume đó trên node bất kỳ.

Local PV phù hợp khi ứng dụng có cơ chế replication và phục hồi ở tầng ứng dụng, hoặc chấp nhận ràng buộc về node. Không nên xem local disk như shared storage có thể di chuyển tự do.

## 5. State trong dịch vụ dữ liệu riêng

Thay vì giữ dữ liệu nghiệp vụ trong Pod, ứng dụng có thể gửi dữ liệu đến một dịch vụ được quản lý riêng:

- **Relational database:** lưu bản ghi, transaction và quan hệ dữ liệu.
- **NoSQL database:** lưu document, key-value hoặc dữ liệu phân tán theo mô hình của hệ thống.
- **Object storage:** lưu file, ảnh, bản xuất dữ liệu và đối tượng dung lượng lớn.
- **Message broker/queue:** giữ message chờ xử lý, offset hoặc trạng thái giao nhận theo cơ chế của broker.
- **Distributed cache:** chia sẻ cache giữa nhiều replica; mức bền vững phụ thuộc cấu hình cache.

Dịch vụ có thể nằm trong cluster hoặc bên ngoài cluster. Ví dụ, PostgreSQL có thể chạy trong StatefulSet và dùng PVC; một dịch vụ managed database có thể chạy ngoài cluster nhưng được Pod truy cập qua mạng riêng. Trong cả hai trường hợp, dữ liệu có vòng đời riêng với container API.

### Ứng dụng stateless kết hợp dữ liệu stateful

Một kiến trúc phổ biến:

- API Pod xử lý request và có thể thay thế bất cứ lúc nào.
- Database lưu dữ liệu nghiệp vụ có thẩm quyền.
- Distributed cache lưu bản sao dữ liệu thường đọc.
- Object storage giữ file tải lên.
- Message broker điều phối công việc bất đồng bộ.

Khi Pod API restart, request mới có thể đến Pod khác. Pod mới kết nối lại database, cache và broker để tiếp tục xử lý. Điều này giúp mở rộng API độc lập với dữ liệu.

### Database trong cluster và database ngoài cluster

| Tiêu chí | Database chạy trong cluster | Database managed/ngoài cluster |
|---|---|---|
| Vận hành hạ tầng | Đội cluster chịu trách nhiệm Pod, volume, backup, nâng cấp và phục hồi | Nhà cung cấp thường quản lý một phần hạ tầng database |
| Kết nối | Service/DNS nội bộ, PVC hoặc storage network | Private endpoint, VPC peering, VPN hoặc public endpoint được kiểm soát |
| Quyền kiểm soát | Linh hoạt với cấu hình và phiên bản, nhưng cần năng lực vận hành | Ít quyền can thiệp tầng thấp hơn, phụ thuộc tính năng dịch vụ |
| Khả năng sẵn sàng | Phải thiết kế replication, failover và storage | Có thể có HA/backup tích hợp theo gói dịch vụ |
| Chi phí | Node, storage, nhân lực vận hành và dự phòng | Phí dịch vụ, storage, I/O, network và tính năng bổ sung |

Không có lựa chọn luôn tốt hơn. Cần cân nhắc yêu cầu dữ liệu, năng lực vận hành, latency mạng, chi phí, backup, HA và khả năng khôi phục.

### ExternalName không phải dịch vụ dữ liệu

Service ExternalName chỉ tạo alias DNS đến hostname bên ngoài. Nó không proxy request, không lưu dữ liệu và không cung cấp HA hoặc backup cho dịch vụ đích. Ứng dụng vẫn phải xử lý xác thực, TLS, timeout, retry và chính sách egress.

## 6. Nguồn dữ liệu có thẩm quyền và cache

Trong kiến trúc nhiều lớp, cần xác định rõ đâu là **source of truth**. Nếu database là nguồn có thẩm quyền, cache chỉ chứa bản sao có thể tái tạo. Không nên để hai nơi cùng được cập nhật độc lập mà không có quy tắc giải quyết xung đột.

Ví dụ cập nhật thông tin sản phẩm:

1. API nhận yêu cầu cập nhật.
2. API ghi transaction vào database.
3. Sau khi transaction thành công, ứng dụng cập nhật hoặc vô hiệu hóa cache.
4. Các request tiếp theo đọc dữ liệu mới theo chính sách cache.

Nếu ứng dụng cập nhật cache trước nhưng database thất bại, người dùng có thể thấy dữ liệu không được lưu bền vững. Nếu database thành công nhưng cache không được invalidated, client có thể nhìn dữ liệu cũ trong một khoảng thời gian.

Một số chiến lược thường gặp:

- **Cache-aside:** ứng dụng đọc cache trước; cache miss thì đọc database và đưa kết quả vào cache.
- **Write-through:** ghi cache và nguồn dữ liệu theo một quy trình đồng bộ do hệ thống định nghĩa.
- **Write-behind:** ghi cache trước rồi cập nhật nguồn dữ liệu sau; cần chấp nhận và kiểm soát rủi ro mất dữ liệu khi cache lỗi.
- **Invalidation:** xóa hoặc đánh dấu cache cũ khi nguồn dữ liệu thay đổi.

Các chiến lược có trade-off về latency, consistency và độ phức tạp. Với dữ liệu giao dịch, cần bảo đảm database hoặc nguồn dữ liệu có thẩm quyền được cập nhật đúng trước khi báo thành công cho client.

## 7. StatefulSet, PVC và danh tính ổn định của workload

Deployment phù hợp với nhiều ứng dụng stateless vì Pod có thể được thay thế mà không cần giữ định danh hoặc volume riêng cho từng replica. Với ứng dụng cần định danh ổn định và volume riêng, Kubernetes cung cấp StatefulSet.

StatefulSet thường cung cấp:

- Tên Pod ổn định theo ordinal, ví dụ database-0, database-1.
- Thứ tự tạo/xóa Pod theo chính sách StatefulSet.
- Network identity ổn định khi kết hợp với Headless Service.
- PersistentVolumeClaim riêng cho từng Pod thông qua volumeClaimTemplates.

Ví dụ rút gọn:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: db
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
spec:
  serviceName: database
  replicas: 2
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: db
          image: example/database:1.0
          ports:
            - name: db
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 20Gi
        storageClassName: fast-ssd
~~~

Mỗi ordinal có PVC tương ứng, ví dụ data-database-0 và data-database-1. Khi Pod database-0 được tạo lại, StatefulSet có thể gắn lại claim của ordinal đó nếu storage còn khả dụng.

### StatefulSet không tự tạo database cluster

StatefulSet quản lý danh tính và vòng đời Pod, nhưng không tự:

- Thiết lập replication ở tầng database.
- Chọn primary/leader hoặc xử lý quorum.
- Đồng bộ dữ liệu giữa replica.
- Giải quyết split-brain.
- Tạo backup nhất quán hoặc kiểm tra restore.
- Bảo đảm ứng dụng ghi dữ liệu đúng thứ tự.

Những chức năng đó cần database, operator hoặc quy trình vận hành phù hợp. Có hai Pod database với hai PVC riêng không tự động tạo thành một database HA.

### Headless Service và tên Pod

Với Headless Service, DNS có thể cung cấp bản ghi cho từng Pod StatefulSet, chẳng hạn:

~~~text
database-0.database.<namespace>.svc.cluster.local
database-1.database.<namespace>.svc.cluster.local
~~~

Tên đầy đủ phụ thuộc namespace và cluster domain. Định danh ổn định giúp ứng dụng hoặc database cluster nhận diện từng thành viên qua lần Pod restart.

## 8. Dữ liệu sống sót qua những sự kiện nào?

Bảng sau giúp phân biệt vòng đời của các vị trí lưu:

| Sự kiện | RAM của tiến trình | Writable layer container | emptyDir | PVC/PV | Dịch vụ dữ liệu riêng |
|---|---|---|---|---|---|
| Tiến trình crash và restart trong cùng container | Mất | Thường còn | Còn | Còn | Còn nếu dịch vụ không bị ảnh hưởng |
| Container bị tạo lại trong cùng Pod | Mất | Lớp ghi cũ không được bảo đảm | Còn | Còn | Còn |
| Pod bị xóa và tạo mới | Mất | Mất theo container cũ | Mất | Có thể gắn lại claim | Còn |
| Pod được chuyển sang node khác | Mất | Mất theo container cũ | Mất | Phụ thuộc storage có thể attach ở node mới và topology | Còn |
| Node bị mất | Mất | Mất hoặc không truy cập được theo node | Mất | Phụ thuộc backend; local PV gắn với node có thể không truy cập | Còn nếu dịch vụ độc lập và vẫn khả dụng |
| Xóa nhầm dữ liệu trong database/volume | Không liên quan | Không liên quan | Không liên quan | Dữ liệu có thể bị xóa/ghi đè | Dữ liệu có thể bị xóa/ghi đè |

“Có thể gắn lại” không đồng nghĩa “chắc chắn gắn lại ngay”. Việc mount phụ thuộc driver, trạng thái attachment, access mode, topology, node health và chính sách storage. Tương tự, dịch vụ dữ liệu riêng vẫn có thể mất dữ liệu nếu không có replication, backup và quy trình khôi phục phù hợp.

## 9. Backup, replication và phục hồi dữ liệu

Ba khái niệm này thường bị gộp nhầm:

- **Replication:** duy trì nhiều bản sao để tăng khả năng sẵn sàng hoặc phân phối đọc/ghi. Lỗi logic hoặc thao tác xóa nhầm có thể được nhân sang các bản sao.
- **Snapshot:** ghi nhận trạng thái storage tại một thời điểm. Snapshot có thể cần phối hợp ứng dụng để bảo đảm tính nhất quán giữa nhiều volume hoặc transaction đang chạy.
- **Backup:** tạo bản sao có thể khôi phục độc lập theo chính sách lưu giữ. Backup cần được bảo vệ khỏi lỗi, xóa nhầm và quyền truy cập của hệ thống nguồn.

Một chiến lược bảo vệ dữ liệu nên xác định:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ.
- Tần suất backup và thời gian lưu giữ.
- Backup full, incremental, transaction log hoặc point-in-time recovery nếu hệ thống hỗ trợ.
- Nơi lưu backup tách biệt với workload và storage gốc.
- Mã hóa, quyền truy cập và kiểm soát xóa.
- Quy trình restore định kỳ để xác minh backup dùng được.

Backup chưa từng restore thử chỉ là một giả định. Hãy kiểm tra cả khả năng khôi phục dữ liệu lẫn khả năng khởi động ứng dụng và kết nối lại sau restore.

## 10. Nhất quán và giao dịch khi ứng dụng có nhiều lớp state

Một request có thể thay đổi database, cache và message broker. Không phải mọi hệ thống đều có một transaction duy nhất bao trùm các dịch vụ này.

Ví dụ, khi tạo đơn hàng:

1. API ghi đơn hàng vào database.
2. API phát message để worker xử lý thanh toán hoặc gửi thông báo.
3. Cache được cập nhật hoặc invalidated.

Nếu database commit thành công nhưng API crash trước khi gửi message, đơn hàng đã tồn tại nhưng tác vụ tiếp theo có thể không được thực hiện. Một cách tiếp cận là transactional outbox: ghi dữ liệu nghiệp vụ và sự kiện cần phát trong cùng transaction database; một worker đọc outbox và gửi message, sau đó đánh dấu đã xử lý.

Consumer nên idempotent vì message có thể được gửi lại. Dùng event ID, idempotency key hoặc unique constraint để tránh thực hiện side effect trùng. Với quy trình nhiều dịch vụ, cần xác định retry, timeout, dead-letter queue và hành động bù.

Khi có cache, cần xác định độ trễ chấp nhận được giữa database và cache. Với dữ liệu cần đọc nhất quán ngay sau ghi, có thể đọc từ nguồn có thẩm quyền hoặc dùng chiến lược cập nhật cache đồng bộ phù hợp. Với dữ liệu ít nhạy, eventual consistency có thể chấp nhận được.

## 11. Chọn nơi lưu dữ liệu theo loại state

| Loại dữ liệu | Nơi lưu thường phù hợp | Lý do |
|---|---|---|
| Cache có thể tái tạo | RAM hoặc distributed cache | Ưu tiên tốc độ; mất cache có thể nạp lại |
| Session cần dùng giữa nhiều replica | Database hoặc distributed session store | Không phụ thuộc RAM của một Pod |
| File tạm trong một lần xử lý | Writable layer hoặc emptyDir | Dữ liệu có vòng đời ngắn |
| File cần giữ qua Pod replacement | PVC/PV hoặc object storage | Tách dữ liệu khỏi vòng đời Pod |
| Dữ liệu giao dịch | Database có backup/HA phù hợp | Cần transaction, durability và consistency |
| File lớn hoặc nội dung tải lên | Object storage | Phù hợp lưu trữ đối tượng và truy cập qua API |
| Message cần xử lý bất đồng bộ | Message broker/queue có durability phù hợp | Quản lý giao nhận, retry và consumer state |
| Dữ liệu cục bộ của database chạy trên Kubernetes | PVC/PV cùng database/operator phù hợp | Giữ data directory qua vòng đời Pod |

Không có quy tắc rằng mọi file đều phải nằm trên PVC hoặc mọi state đều phải đưa vào database. Hãy chọn theo yêu cầu durability, latency, sharing, consistency, chi phí và khả năng vận hành.

## 12. Bảo mật dữ liệu và thông tin kết nối

State thường chứa thông tin nhạy cảm. Khi lưu trên volume hoặc dịch vụ ngoài, cần xác định:

- Dữ liệu có cần mã hóa at rest không và khóa được quản lý ở đâu?
- Kết nối ứng dụng đến database có dùng TLS và xác thực certificate không?
- Credential được cấp qua Secret hoặc hệ thống secret manager nào?
- ServiceAccount và RBAC của Pod có quyền tối thiểu không?
- NetworkPolicy hoặc firewall có giới hạn nguồn kết nối đến database không?
- Backup có mã hóa và quyền truy cập riêng không?
- Có audit log cho thao tác đọc, ghi, xóa và khôi phục không?

Không ghi mật khẩu hoặc khóa truy cập trực tiếp vào image, Git repository hay manifest công khai. Secret của Kubernetes cần được bảo vệ bằng RBAC, encryption at rest của cluster và quy trình rotation phù hợp; bản thân đối tượng Secret không tự thay thế secret manager hoặc chính sách bảo mật hoàn chỉnh.

## 13. Chẩn đoán mất state hoặc không truy cập được dữ liệu

Khi ứng dụng báo mất dữ liệu sau restart, trước tiên cần xác định state nằm ở đâu và sự kiện nào đã xảy ra.

### Cache hoặc session trong RAM bị mất

Kiểm tra:

- Container có restart hay Pod có UID mới?
- Session có được lưu trong RAM cục bộ không?
- Request có thể được định tuyến sang replica khác không?
- Cache có cơ chế nạp lại từ nguồn có thẩm quyền không?

Nếu session phải tồn tại qua restart, chuyển state sang store dùng chung hoặc cơ chế lưu bền vững. Session affinity chỉ là lựa chọn định tuyến, không phải cơ chế durability.

### File biến mất sau khi container restart

Kiểm tra file được ghi vào writable layer hay volume mount. Nếu file nằm ngoài mountPath, dữ liệu có thể mất khi container được tạo lại. Nếu file ở emptyDir, xác định Pod có bị xóa hay chỉ container restart.

~~~bash
kubectl get pod <pod-name> -o yaml
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.spec.containers[*].volumeMounts}'
~~~

### PVC Pending hoặc volume không attach được

~~~bash
kubectl get pvc -n <namespace>
kubectl describe pvc <claim-name> -n <namespace>
kubectl get pv
kubectl describe pod <pod-name> -n <namespace>
kubectl get storageclass
~~~

Kiểm tra StorageClass, provisioner/CSI driver, access mode, capacity, topology, node affinity của PV và Events. Với volume gắn theo zone hoặc local PV, Pod có thể không chạy được trên node ngoài topology phù hợp.

### Pod chạy nhưng database không truy cập được

Kiểm tra:

- Service/DNS của database có phân giải đúng không?
- Endpoint hoặc địa chỉ dịch vụ có sẵn sàng không?
- NetworkPolicy, firewall và route có cho phép kết nối không?
- Credential, TLS, certificate và quyền database có đúng không?
- Connection pool có cạn hoặc database có từ chối kết nối không?
- Database có đang recovery, failover hoặc bị giới hạn connection không?

Không nên xử lý lỗi kết nối database bằng cách xóa PVC hoặc tạo lại Pod database trước khi xác định nguyên nhân; thao tác đó có thể làm tình hình dữ liệu xấu hơn.

### Dữ liệu bị sai hoặc mất sau thao tác khôi phục

Xác định thời điểm backup/snapshot, transaction log, RPO và phạm vi dữ liệu bị ảnh hưởng. Kiểm tra liệu restore có áp dụng cho đúng volume/database và đúng thời điểm không. Nếu có replication, xác định lỗi đã lan sang bản sao hay chưa.

## 14. Những nhầm lẫn thường gặp

**“Container restart thì mọi file đều mất.”** Writable layer có thể còn khi cùng container tiếp tục chạy; volume emptyDir cũng còn nếu Pod vẫn tồn tại. Cần phân biệt restart container với thay Pod.

**“File ghi trên đĩa luôn bền vững.”** File có thể nằm trong writable layer hoặc emptyDir với vòng đời ngắn. Chỉ biết file ở đường dẫn nào chưa đủ; cần xem volume được mount từ đâu.

**“PVC bảo đảm dữ liệu không bao giờ mất.”** PVC chỉ yêu cầu storage theo cấu hình. Backend, thao tác xóa, lỗi ứng dụng và sự cố storage vẫn có thể làm mất hoặc hỏng dữ liệu. Cần backup và restore test.

**“ReadWriteOnce nghĩa là chỉ một Pod được dùng volume.”** RWO mô tả khả năng mount read-write ở cấp node; nhiều Pod trên cùng node có thể cùng mount tùy driver. RWOP mới là access mode giới hạn một Pod tại một thời điểm khi được hỗ trợ.

**“StatefulSet tự tạo database HA.”** StatefulSet quản lý danh tính và volume của Pod. Replication, quorum, failover, consistency và backup vẫn cần database hoặc operator xử lý.

**“Có nhiều replica nghĩa là state được chia sẻ.”** RAM của mỗi Pod độc lập. Dữ liệu cần chia sẻ phải nằm trong dịch vụ hoặc storage hỗ trợ truy cập chung với ngữ nghĩa phù hợp.

**“Replication thay thế backup.”** Replication có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu hỏng. Backup độc lập và restore test vẫn cần thiết.

**“ExternalName chuyển tiếp traffic đến database ngoài.”** ExternalName chỉ tạo CNAME DNS; nó không proxy, không mở network path và không cấp quyền truy cập.

## 15. Tự kiểm tra

1. Một Pod API giữ session trong RAM và có ba replica. Vì sao request tiếp theo có thể không tìm thấy session dù Deployment vẫn đủ replica?
2. Container restart trong cùng Pod. Dữ liệu trong writable layer và emptyDir có vòng đời khác nhau thế nào?
3. Pod bị xóa rồi tạo lại. Vì sao file trong emptyDir mất nhưng dữ liệu trên PVC có thể còn?
4. Một database chạy trong StatefulSet có hai replica và hai PVC. Những cơ chế nào vẫn cần có để hai replica tạo thành một database HA đúng nghĩa?
5. Vì sao ReadWriteOnce không nhất thiết có nghĩa chỉ một Pod được mount volume?
6. Một ứng dụng cập nhật database thành công nhưng crash trước khi gửi message. Transactional outbox giải quyết khoảng trống này như thế nào?
7. Replication và backup khác nhau ra sao khi người vận hành xóa nhầm một bản ghi?
8. Hãy chọn nơi lưu phù hợp cho cache, session, file tải lên và dữ liệu đơn hàng; giải thích yêu cầu durability và sharing của từng loại.

Khi phân biệt được state trong RAM, trên filesystem/volume và trong dịch vụ dữ liệu riêng, người học có thể thiết kế workload phù hợp với vòng đời container và Pod, chọn đúng cơ chế lưu trữ, giữ dữ liệu qua sự cố và xác định nguồn cần kiểm tra khi ứng dụng mất state. Đây là nền tảng để vận hành ứng dụng có trạng thái an toàn và có khả năng phục hồi trên Kubernetes.
