# Persistent volume cho thành phần lưu trữ cục bộ khi sử dụng

Khi chạy Jaeger v2 trên Kubernetes với một backend lưu trữ cục bộ dạng file, dữ liệu cần nằm trên volume có vòng đời dài hơn Pod. Nếu thư mục dữ liệu chỉ nằm trong filesystem của container hoặc một volume tạm như emptyDir, dữ liệu có thể mất khi Pod bị thay thế. PersistentVolume (PV) và PersistentVolumeClaim (PVC) cho phép gắn storage có vòng đời độc lập với container, để Pod mới có thể tiếp tục sử dụng dữ liệu cũ theo đúng cơ chế của backend.

Điều quan trọng là phân biệt **lưu trữ trong bộ nhớ** với **lưu trữ trên đĩa**. Mount PVC vào container không biến memory storage thành persistent storage. PVC chỉ bảo vệ các file mà backend thực sự ghi vào đường dẫn được mount. Nếu Jaeger đang dùng memory backend, trace vẫn mất khi process khởi động lại, dù Pod có PVC. Trước khi tạo volume, phải xác nhận Jaeger v2 image và cấu hình đang dùng có backend file-backed phù hợp, đường dẫn dữ liệu chính xác và giới hạn triển khai của backend đó.

## 1. PV và PVC giải quyết vấn đề gì?

Pod là đơn vị có vòng đời ngắn. Kubernetes có thể xóa và tạo Pod mới khi rollout, reschedule hoặc node failure. Filesystem ghi bên trong writable layer của container không phải nơi lưu dữ liệu bền vững. Khi container bị thay thế, dữ liệu ở layer đó không được bảo đảm tồn tại.

PV đại diện cho tài nguyên lưu trữ trong cluster. PVC là yêu cầu storage của workload; Kubernetes liên kết PVC với một PV đáp ứng dung lượng, access mode và StorageClass. Pod mount PVC thành một thư mục trong container.

~~~text
Jaeger v2 Pod
  |
  +-- container filesystem (ephemeral)
  |
  +-- mount: /var/lib/jaeger
          |
          v
       PVC jaeger-data
          |
          v
       PV / CSI volume
          |
          v
    Persistent disk / storage system
~~~

Khi Pod được thay thế, PVC có thể tiếp tục được gắn vào Pod mới. Dữ liệu chỉ được giữ nếu PV backend còn tồn tại, volume không bị xóa, file backend ghi đúng vào mount path và thao tác attach/mount thành công.

PV/PVC không tự tạo bản sao dữ liệu, không thay thế backup và không làm backend local trở thành hệ thống phân tán. Chúng cung cấp storage có vòng đời dài hơn Pod; khả năng chịu lỗi còn phụ thuộc loại volume và topology.

## 2. Xác định loại storage Jaeger đang dùng

Trước khi cấu hình Kubernetes, xác định chính xác storage backend của Jaeger v2:

- **Memory backend:** dữ liệu nằm trong RAM của process. Restart process làm mất dữ liệu. PVC không giúp giữ trace.
- **File-backed local backend:** backend ghi dữ liệu vào thư mục hoặc file trên filesystem. PVC có thể giữ file qua Pod replacement nếu mount đúng đường dẫn và backend hỗ trợ mở lại dữ liệu.
- **Remote/distributed backend:** dữ liệu được ghi vào dịch vụ storage độc lập như Cassandra hoặc Elasticsearch/OpenSearch tùy phiên bản và distribution. PVC gắn vào Jaeger Pod thường không phải nơi lưu dữ liệu trace chính.

Một số bản phân phối hoặc phiên bản Jaeger có thể cung cấp backend local dạng embedded, chẳng hạn Badger, trong khi image tùy chỉnh có thể không đóng gói component đó. Không suy ra component có mặt chỉ từ việc tên backend xuất hiện trong tài liệu cũ. Kiểm tra danh sách component, schema cấu hình và tài liệu đúng Jaeger v2 release đang triển khai.

Trước khi tạo PVC, trả lời được các câu hỏi:

1. Storage extension/backend cụ thể là gì?
2. Backend có ghi dữ liệu xuống file hay chỉ giữ trong RAM?
3. Đường dẫn dữ liệu được cấu hình ở đâu?
4. Backend có hỗ trợ restart và mở lại cùng data directory không?
5. Có giới hạn một process hoặc một node truy cập thư mục không?
6. Cách backup/restore và nâng cấp schema là gì?

Nếu chưa xác minh được các điểm này, không mount một thư mục tùy ý rồi coi đó là cấu hình bền vững.

## 3. Đường dẫn mount phải khớp cấu hình backend

PVC chỉ hữu ích nếu storage backend ghi vào thư mục nằm trên mount. Ví dụ, Pod mount volume tại /var/lib/jaeger nhưng backend vẫn ghi vào /tmp/jaeger hoặc thư mục mặc định bên trong container, dữ liệu sẽ tiếp tục nằm trên filesystem tạm.

Ví dụ minh họa:

~~~text
PVC mount path:        /var/lib/jaeger
Backend data directory: /var/lib/jaeger/data
Backend log directory:  /var/log/jaeger
~~~

Trong ví dụ này, dữ liệu trace được ghi dưới /var/lib/jaeger/data nên nằm trên PVC; log nằm ở /var/log/jaeger nên có vòng đời khác. Đường dẫn thực tế và tên field cấu hình phụ thuộc backend. Chỉ mount đúng thư mục data cần giữ; không mặc định mọi file trong container đều cần persistent volume.

Nếu backend dùng nhiều thư mục như data, WAL, journal hoặc metadata, xác định thư mục nào cần giữ cùng nhau. Tách chúng sang các volume khác nhau khi backend yêu cầu có thể tạo ra trạng thái không nhất quán nếu snapshot hoặc restore không đồng thời.

## 4. Chọn loại volume cho workload

Kubernetes có thể cấp storage qua CSI provisioner, volume tĩnh hoặc local persistent volume. Chọn theo yêu cầu về độ bền, latency, khả năng di chuyển Pod và chi phí.

| Loại storage | Đặc điểm | Khi cân nhắc |
|---|---|---|
| CSI block volume | Volume block được attach vào node rồi mount bằng filesystem | Workload cần disk riêng và khả năng attach lại trên node khác |
| CSI file/NFS volume | Filesystem chia sẻ qua mạng | Chỉ khi backend hỗ trợ semantics filesystem và concurrent access tương ứng |
| Local PV | Disk cục bộ trên một node, có node affinity | Cần I/O thấp và chấp nhận ràng buộc với node |
| emptyDir | Vòng đời gắn với Pod | Cache hoặc dữ liệu tạm, không dùng làm trace storage cần giữ |
| hostPath | Mount đường dẫn trên host | Thử nghiệm hoặc trường hợp quản trị đặc biệt; khó quản lý và cô lập |

CSI block volume thường là lựa chọn dễ quản lý hơn khi cần Pod được reschedule sang node khác và volume có thể detach/attach. Local PV có thể cho hiệu năng tốt nhưng Pod bị ràng buộc với node chứa disk; nếu node hỏng, dữ liệu có thể không truy cập được cho tới khi sửa node hoặc khôi phục disk.

Không chọn NFS hoặc filesystem chia sẻ chỉ vì nhiều Pod có thể mount cùng lúc. Một embedded database có thể dùng file lock, mmap hoặc giả định filesystem cục bộ; chia sẻ thư mục giữa nhiều process có thể gây corruption. Phải xác minh yêu cầu của backend trước khi dùng ReadWriteMany.

## 5. Access mode và mô hình một writer

Các access mode thường gặp:

- ReadWriteOnce (RWO): volume được mount read-write bởi một node tại một thời điểm. Nhiều Pod trên cùng node vẫn có thể cùng truy cập tùy driver; RWO không đồng nghĩa luôn chỉ một Pod.
- ReadWriteOncePod (RWOP): giới hạn volume chỉ được mount bởi một Pod tại một thời điểm nếu CSI driver và cluster hỗ trợ.
- ReadOnlyMany (ROX): nhiều node có thể mount read-only.
- ReadWriteMany (RWX): nhiều node có thể mount read-write nếu storage driver hỗ trợ.

Với file-backed local database, mô hình an toàn thường là một instance Jaeger sở hữu một data directory riêng. Không cho nhiều replica cùng ghi vào một thư mục database trừ khi backend được thiết kế và hỗ trợ rõ ràng cho multi-writer.

Nếu cần nhiều replica để tăng availability hoặc throughput, hãy cân nhắc storage backend phân tán được Jaeger hỗ trợ. Không scale StatefulSet từ một lên nhiều replica rồi để tất cả cùng mount một PVC nhằm tạo high availability.

## 6. StorageClass và cấp phát động

StorageClass mô tả cách Kubernetes cấp volume qua provisioner. Với dynamic provisioning, PVC tạo yêu cầu và provisioner tạo PV phù hợp.

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-local-data
  namespace: observability
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 50Gi
~~~

Tên StorageClass fast-ssd chỉ là ví dụ; phải thay bằng class thực tế của cluster. Nếu storage backend cần volume ở cùng zone với node chạy Pod, StorageClass và scheduler phải phối hợp topology. Với volume hỗ trợ delayed binding, volumeBindingMode: WaitForFirstConsumer cho phép Kubernetes đợi Pod được lập lịch rồi mới cấp volume theo topology phù hợp.

Kiểm tra:

~~~bash
kubectl get storageclass
kubectl get pvc -n observability
kubectl describe pvc jaeger-local-data -n observability
kubectl get pv
~~~

PVC ở trạng thái Pending có thể do StorageClass không tồn tại, quota hết, provisioner lỗi, topology không có node phù hợp hoặc yêu cầu access mode không được hỗ trợ. Đọc Events trong describe trước khi thay đổi manifest.

## 7. StatefulSet phù hợp với local persistent data

StatefulSet cung cấp danh tính Pod ổn định và hỗ trợ volumeClaimTemplates để tạo một PVC riêng cho từng ordinal. Đây là mẫu phù hợp khi mỗi replica cần data directory riêng và vòng đời volume phải theo từng instance.

Ví dụ khung StatefulSet một replica:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: jaeger-local
  namespace: observability
spec:
  serviceName: jaeger-local
  replicas: 1
  selector:
    matchLabels:
      app: jaeger-local
  template:
    metadata:
      labels:
        app: jaeger-local
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: data
              mountPath: /var/lib/jaeger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 50Gi
~~~

Đây là skeleton Kubernetes để minh họa volume lifecycle, chưa phải manifest Jaeger production hoàn chỉnh. Image tag cần được pin theo release đã kiểm thử; không dùng tag trôi nổi trong production. Bổ sung config Jaeger v2 theo storage extension thực tế và bảo đảm data directory của backend nằm dưới /var/lib/jaeger. Tên Service, ports, probes, security context và cấu hình container phải khớp deployment thật.

Với replicas bằng 1, StatefulSet tạo một PVC cho Pod ordinal đầu tiên. Nếu tăng replicas, Kubernetes tạo PVC riêng cho từng ordinal; mỗi Pod có thư mục dữ liệu độc lập. Việc này không tạo một Jaeger cluster chia sẻ trace data. Mỗi replica có storage riêng và Query service không tự hợp nhất dữ liệu giữa các local database.

## 8. Khi nào dùng PVC trực tiếp và khi nào dùng volumeClaimTemplates?

| Cách gắn volume | Đặc điểm | Phù hợp |
|---|---|---|
| PVC khai báo riêng và Pod tham chiếu claimName | Quản trị vòng đời claim độc lập với workload | Một instance hoặc volume được cấp trước |
| StatefulSet volumeClaimTemplates | Tự tạo claim riêng cho mỗi ordinal | Stateful workload có data directory riêng theo replica |
| PV tĩnh | Admin chọn disk và ràng buộc topology trước | Local PV hoặc môi trường cấp phát thủ công |

Với một Jaeger local instance, PVC khai báo riêng có thể đơn giản hơn nếu chỉ có một Pod. StatefulSet cùng volumeClaimTemplates thuận tiện khi cần danh tính ổn định và muốn mỗi ordinal có volume riêng. Chọn một mô hình rõ ràng và ghi nhận cách giữ PVC khi xóa hoặc nâng cấp workload.

## 9. Local PersistentVolume và node affinity

Local PV trỏ tới disk hoặc partition trên một node cụ thể. Vì dữ liệu không tự di chuyển sang node khác, PV cần node affinity để scheduler chỉ đặt Pod lên node có volume đó.

Ví dụ PV local tĩnh:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: jaeger-local-pv
spec:
  capacity:
    storage: 100Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-storage
  local:
    path: /mnt/disks/jaeger
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - worker-observability-01
~~~

Ví dụ này yêu cầu thư mục /mnt/disks/jaeger đã tồn tại và được chuẩn bị trên node worker-observability-01. Quản trị viên phải tạo filesystem, mount disk và kiểm tra quyền trước khi tạo PV. Không tạo thư mục rỗng trên node rồi cho rằng dữ liệu đã được bảo vệ.

Local PV cần StorageClass với delayed binding để scheduler cân nhắc node affinity:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-storage
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
~~~

Khi node chứa local PV mất, Pod không thể tự chuyển sang node khác và tiếp tục dùng cùng disk. Cần phục hồi node/disk hoặc restore backup vào volume khác. Local PV không cung cấp replication tự động.

## 10. Quyền truy cập filesystem

Một PVC có thể được mount thành công nhưng Jaeger vẫn không ghi được vì UID/GID của process không có quyền trên thư mục. Đây là lỗi phổ biến khi image chạy non-root hoặc volume được provision với owner khác.

Kiểm tra:

- UID/GID mà Jaeger process sử dụng.
- Owner và mode của thư mục trên volume.
- Storage driver có hỗ trợ fsGroup không.
- SELinux/AppArmor hoặc policy node có chặn truy cập không.
- Read-only mount có vô tình được bật không.
- Backend cần quyền tạo file, thư mục, lock hoặc fsync không.

Ví dụ cấu hình security context ở mức khái niệm:

~~~yaml
spec:
  securityContext:
    fsGroup: 10001
    fsGroupChangePolicy: OnRootMismatch
~~~

Giá trị 10001 chỉ là ví dụ. Chọn fsGroup theo UID/GID và hướng dẫn của image cùng storage driver. Không sao chép con số này vào production nếu chưa kiểm tra process identity. Một số CSI driver xử lý ownership khác nhau hoặc không hỗ trợ fsGroup.

Tránh chạy container bằng root chỉ để khắc phục lỗi permission nếu có thể cấu hình owner/group đúng. Nếu phải chuẩn bị quyền bằng init container, dùng image, command và quyền tối thiểu được phê duyệt; không chmod -R toàn volume mỗi lần khởi động nếu dữ liệu lớn vì có thể làm Pod start rất chậm.

## 11. Capacity planning và giới hạn disk

Local storage cần dung lượng đủ cho trace trong retention, metadata, index nội bộ và khoảng trống cho compaction hoặc thao tác backend. Ước lượng ban đầu:

\[
\text{Dung lượng dữ liệu} \approx
\text{span/giây} \times
\text{byte/span} \times
\text{retention (giây)}
\]

Sau đó cộng overhead của backend, WAL/journal, index, temporary files và headroom vận hành. Công thức này chỉ dùng để ước lượng; cần đo disk growth với payload thật và storage schema cụ thể.

Ví dụ minh họa:

| Tham số | Giá trị giả định |
|---|---:|
| Tốc độ ingest | 300 span/giây |
| Dung lượng trung bình trên disk | 2 KB/span |
| Retention | 3 ngày |
| Dữ liệu gốc ước tính | Khoảng 155.5 GB |

Con số trên chưa tính index, WAL, compaction và headroom nên PVC 50Gi trong manifest trước chỉ là ví dụ cấu trúc, không phù hợp với workload giả định này. Hãy dùng số đo thực tế để chọn request storage.

Kubernetes PVC request không tự bảo đảm backend sẽ tự xóa dữ liệu cũ. Cấu hình retention của Jaeger storage backend và cơ chế cleanup phải được xác minh riêng. Theo dõi:

- Filesystem usage và available bytes.
- Tốc độ tăng dung lượng theo giờ/ngày.
- WAL/journal và temporary data.
- Số trace/span hoặc document đang giữ.
- Retention cleanup và lỗi xóa.
- Disk latency, IOPS và write errors.

Đặt alert trước khi disk đạt ngưỡng đầy. Khi filesystem hết chỗ, backend có thể từ chối write, không thể flush journal hoặc khởi động lại không thành công.

## 12. Expansion và thay đổi dung lượng PVC

Nếu StorageClass hỗ trợ volume expansion, PVC có thể được tăng dung lượng. Kiểm tra trường allowVolumeExpansion:

~~~bash
kubectl get storageclass fast-ssd -o yaml
~~~

Khi được hỗ trợ, cập nhật resources.requests.storage của PVC theo quy trình của storage provider. Một số filesystem cần mở rộng online hoặc sau khi remount; behavior phụ thuộc CSI driver và filesystem. Xác minh dung lượng trong Pod sau khi expansion hoàn tất.

Không giảm kích thước PVC bằng cách giảm request trong YAML rồi áp dụng; shrink volume thường không được Kubernetes hỗ trợ. Nếu cần volume nhỏ hơn, cần backup/restore hoặc migration sang volume mới theo quy trình của backend.

## 13. Reclaim policy và vòng đời PVC

PV có reclaim policy quyết định điều gì xảy ra khi PVC bị xóa:

- Retain: giữ PV và dữ liệu để quản trị viên xử lý thủ công.
- Delete: provisioner có thể xóa volume bên dưới khi claim được giải phóng.

Với trace data cần giữ, Retain có thể giảm nguy cơ xóa ngoài ý muốn, nhưng đòi hỏi runbook giải phóng và tái liên kết PV. Delete thuận tiện cho môi trường tạm hoặc dữ liệu có thể tái tạo, nhưng nguy hiểm nếu claim bị xóa nhầm.

Xóa StatefulSet thường không đồng nghĩa PVC do volumeClaimTemplates tạo ra sẽ bị xóa ngay; behavior phụ thuộc StatefulSet retention policy và thao tác quản trị. Không dựa vào giả định này. Trước rollout hoặc xóa workload, kiểm tra PVC/PV thực tế và reclaim policy.

Các lệnh kiểm tra:

~~~bash
kubectl get statefulset,pod,pvc,pv -n observability
kubectl describe pvc data-jaeger-local-0 -n observability
kubectl get pv jaeger-local-pv -o yaml
~~~

Tên PVC do volumeClaimTemplates tạo thường kết hợp tên template và ordinal, nhưng cần kiểm tra tên thực tế. Không xóa PVC chỉ để Pod được tạo lại; PVC có thể là nơi duy nhất chứa trace data.

## 14. Backup và snapshot

PVC giữ dữ liệu qua một số vòng đời Pod, nhưng không phải backup. Nếu file bị xóa, backend ghi hỏng, volume bị mất hoặc operator xóa nhầm claim, dữ liệu có thể không phục hồi được.

Chiến lược bảo vệ nên gồm:

- Snapshot volume theo khả năng CSI và consistency requirement.
- Backup ứng dụng-aware nếu backend cần flush hoặc checkpoint trước snapshot.
- Lưu backup ở failure domain khác với volume gốc.
- Ghi nhận phiên bản Jaeger, storage backend và schema.
- Thử restore vào một volume mới.
- Xác minh Jaeger có thể mở data directory và query trace sau restore.
- Định kỳ kiểm tra backup age, success và restore time.

Snapshot crash-consistent không luôn tương đương application-consistent. Nếu backend đang ghi WAL hoặc nhiều file liên quan, snapshot tại một thời điểm bất kỳ có thể cần recovery logic của database. Đọc hướng dẫn backup của backend và dừng/flush theo quy trình trước snapshot nếu yêu cầu.

Không mount cùng một data directory vào một Jaeger process production và một process thử nghiệm để kiểm tra backup. Restore vào volume riêng, cô lập khỏi traffic và kiểm tra bằng phiên bản tương thích.

## 15. Pod reschedule và node failure

Với CSI network/block volume, Pod có thể được lập lịch trên node khác và volume được detach/attach lại nếu driver và topology cho phép. Quá trình này có thể mất thời gian; trong lúc đó Jaeger chưa sẵn sàng.

Với local PV, Pod bị ràng buộc với node chứa disk. Nếu node mất:

- Pod có thể ở Pending hoặc Unknown.
- Volume không thể attach trên node khác.
- Dữ liệu chỉ có thể dùng lại khi node/disk phục hồi hoặc được restore.
- PodDisruptionBudget không bảo vệ khỏi node failure ngoài dự kiến.

Không cấu hình anti-affinity hoặc topology spread theo cách khiến Pod không thể chạy cùng node với local PV. Với local PV, node affinity của volume là ràng buộc quan trọng hơn mong muốn phân tán Pod.

## 16. Một PVC cho mỗi replica

StatefulSet có volumeClaimTemplates tạo claim riêng cho mỗi Pod ordinal. Điều này giúp mỗi process có data directory độc lập, nhưng cũng có nghĩa trace data phân tán giữa các volume riêng.

Ví dụ:

~~~text
jaeger-local-0 -> PVC data-jaeger-local-0 -> disk A
jaeger-local-1 -> PVC data-jaeger-local-1 -> disk B
jaeger-local-2 -> PVC data-jaeger-local-2 -> disk C
~~~

Ba Pod trên không tự chia sẻ trace data. Nếu Query service chỉ đọc storage của một Pod, trace được ghi vào hai Pod còn lại có thể không tìm thấy. Local storage không tự cung cấp sharding, replication hay query federation.

Đối với local embedded storage, bắt đầu bằng một replica thường dễ kiểm soát hơn. Nếu yêu cầu HA hoặc scale-out, dùng backend phân tán được hỗ trợ và thiết kế Jaeger deployment phù hợp, thay vì nhân bản Pod cùng các database local độc lập.

## 17. Không dùng emptyDir hoặc hostPath thay cho PVC

emptyDir tồn tại trong vòng đời Pod. Container restart trong cùng Pod có thể giữ volume emptyDir, nhưng Pod bị xóa và tạo mới thì dữ liệu sẽ mất. Vì vậy, emptyDir phù hợp cho cache, scratch files hoặc dữ liệu có thể tạo lại.

hostPath mount đường dẫn trên node vào Pod. Nó gắn chặt workload với filesystem của host, khó quản lý quota, quyền, backup và scheduling. Một Pod được chuyển sang node khác có thể thấy thư mục khác hoặc thư mục trống. hostPath cũng mở rộng phạm vi truy cập của container tới filesystem node nếu cấu hình không cẩn thận.

Local PV là cách Kubernetes biểu diễn local disk có capacity và node affinity rõ ràng hơn hostPath, nhưng vẫn không tự replication dữ liệu. Chọn theo nhu cầu và vận hành; không gọi hostPath là persistent chỉ vì file còn sau container restart.

## 18. Cấu hình retention và cleanup

Persistent volume giữ file, nhưng retention quyết định trace được lưu bao lâu. Nếu backend không có cleanup hoặc retention policy phù hợp, volume sẽ tăng tới khi đầy.

Đánh giá:

- Backend có hỗ trợ TTL/retention hay không.
- Cleanup chạy trong process, compaction hay job riêng.
- Dữ liệu index/metadata có được xóa đồng bộ với span không.
- Cleanup có tạo I/O burst hoặc lock dài không.
- Khi disk pressure xảy ra, backend có hành vi gì.
- Có cần giới hạn ingest hoặc sampling để kiểm soát growth không.

Không tự xóa file bên trong data directory khi backend đang chạy. Xóa file thủ công có thể phá metadata, WAL hoặc cấu trúc database. Dùng API, lệnh hoặc retention mechanism được backend hỗ trợ.

## 19. Chẩn đoán lỗi PVC và local storage

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| PVC Pending | StorageClass, quota hoặc provisioner lỗi | describe PVC và đọc Events |
| Pod Pending | Node affinity hoặc volume topology không khớp | describe Pod và PV |
| Multi-Attach error | Volume RWO vẫn đang attach ở node cũ | Kiểm tra Pod cũ, CSI attach state và detach |
| Permission denied | UID/GID hoặc filesystem ownership sai | Kiểm tra process user, mount options và fsGroup |
| Jaeger khởi động nhưng trace mất sau restart | Đang dùng memory backend hoặc data path không nằm trên PVC | Kiểm tra storage config và mount path |
| Disk đầy | Capacity thiếu hoặc retention không hoạt động | Kiểm tra filesystem usage, growth và cleanup |
| Pod không reschedule được | Local PV gắn với node đã mất | Kiểm tra node affinity và khả năng phục hồi disk |
| Data directory lock error | Hai process cùng mở database hoặc shutdown chưa sạch | Kiểm tra replica count và process lifecycle |
| Backend không mở được dữ liệu sau upgrade | Schema/data format không tương thích | Kiểm tra upgrade guide và backup |
| Snapshot restore nhưng trace không đọc được | Snapshot không nhất quán hoặc thiếu file/schema | Thử application-aware backup/restore |
| PVC bị xóa ngoài ý muốn | Reclaim/retention policy hoặc thao tác quản trị | Kiểm tra audit, PV reclaim policy và backup |

Khi điều tra, thu thập Pod events, PVC/PV status, CSI events, container logs, filesystem usage và backend logs. Không xóa claim hoặc format disk để thử khắc phục khi chưa xác định dữ liệu có cần giữ hay không.

## 20. Quy trình triển khai

1. Xác minh Jaeger v2 image có file-backed storage component được chọn.
2. Đọc cấu hình component để lấy data directory chính xác.
3. Xác định backend có yêu cầu một writer, filesystem local hoặc lock semantics đặc biệt không.
4. Chọn CSI volume hoặc local PV theo yêu cầu topology và recovery.
5. Tạo StorageClass/PV/PVC với capacity, access mode và reclaim policy phù hợp.
6. Dùng StatefulSet nếu cần danh tính và claim riêng cho từng replica.
7. Mount volume vào đúng data directory; cấu hình UID/GID và security context.
8. Cấu hình Jaeger v2 storage extension trỏ vào thư mục đã mount.
9. Gửi trace mẫu, xác nhận trace được lưu và truy vấn được.
10. Restart Pod có kiểm soát rồi truy vấn lại cùng trace ID.
11. Kiểm thử reschedule, node/volume failure và backup/restore trong staging.
12. Theo dõi disk usage, write errors, retention cleanup và volume health.

Chỉ đưa vào production sau khi kiểm thử restart chứng minh dữ liệu được mở lại từ volume. Một Pod ở trạng thái Ready và PVC ở trạng thái Bound không chứng minh backend đang ghi đúng vào PVC.

## 21. Checklist vận hành

Trước khi sử dụng local persistent storage cho Jaeger:

- Đã xác nhận backend là file-backed; memory backend không được coi là persistent.
- Component có trong đúng Jaeger v2 image và schema config đúng release.
- Data directory của backend nằm dưới PVC mount.
- Access mode phù hợp với mô hình một writer.
- Không có nhiều replica cùng ghi một local database directory.
- StorageClass và topology cho phép Pod được lập lịch đúng.
- Local PV có node affinity và runbook phục hồi node/disk nếu dùng.
- PVC request đủ dung lượng và có headroom.
- UID/GID, fsGroup và quyền filesystem đã được kiểm tra.
- StatefulSet và PVC lifecycle được hiểu rõ.
- Reclaim policy không xóa dữ liệu ngoài ý muốn.
- Retention/cleanup được cấu hình trong backend.
- Backup/snapshot và restore đã được kiểm thử.
- Shutdown timeout đủ để flush dữ liệu theo khả năng backend.
- Dashboard theo dõi PVC, filesystem, disk latency và write errors.
- Đã restart Pod và xác nhận trace cũ vẫn truy vấn được.

## 22. Kết luận

PersistentVolume giúp dữ liệu file-backed của Jaeger tồn tại qua vòng đời Pod, nhưng chỉ khi backend thực sự ghi vào thư mục được mount. Memory storage không trở thành bền vững nhờ PVC. Local database thường cần một writer và một data directory riêng; tăng replica với các PVC độc lập không tạo thành storage cluster.

Với Jaeger v2 trên Kubernetes, hãy xác minh storage component và data path của đúng release, chọn CSI volume hoặc local PV theo topology, dùng StatefulSet/PVC phù hợp, thiết lập quyền filesystem và dung lượng, rồi kiểm thử restart cùng backup/restore. PV/PVC là một phần của chiến lược durability; retention, replication, backup và khả năng phục hồi vẫn cần được thiết kế riêng.
