# Lưu dữ liệu trong container và xác định nơi dữ liệu tồn tại

Một ứng dụng Java có thể ghi thành công vào **data/store.bin** bên trong container nhưng vẫn mất dữ liệu khi container bị xóa và tạo lại. Đường dẫn trong container chỉ cho biết nơi process nhìn thấy file; nó không cho biết bytes đang nằm trong writable layer của container, bind mount, named volume, tmpfs, Kubernetes emptyDir hay PersistentVolume.

Muốn dữ liệu tồn tại qua restart, recreate, reschedule hoặc thay đổi môi trường, phải xác định được toàn bộ đường đi từ path mà ứng dụng mở tới storage thực tế và vòng đời của storage đó. Cần biết ai sở hữu volume, thao tác nào có thể xóa nó, instance nào được phép ghi, backup nằm ở đâu và cách restore hoạt động khi chuyển node.

Bài học này trình bày cách lưu dữ liệu file trong Docker và Kubernetes, phân biệt container filesystem với persistent storage, xác minh mount và store identity, quản lý quyền truy cập, triển khai theo môi trường, backup/restore và kiểm thử durability qua vòng đời container.

## 1. Đường dẫn bên trong container không nói lên độ bền

Ứng dụng có thể cấu hình:

~~~text
/var/lib/file-store
~~~

Path này có thể trỏ tới nhiều loại storage:

| Nơi chứa | Dữ liệu tồn tại qua container restart? | Tồn tại khi container/Pod bị xóa? |
|---|---|---|
| Container writable layer | Có khi chỉ restart cùng container object | Không được bảo đảm khi recreate/remove container |
| Docker bind mount | Có, theo vòng đời host path | Có, trừ khi host path bị xóa hoặc host mất |
| Docker named volume | Có, độc lập với writable layer | Thường có qua recreate; vẫn có thể bị xóa/prune |
| tmpfs | Không có bảo đảm lưu bền | Không |
| Kubernetes emptyDir | Có qua container restart trong cùng Pod | Không qua xóa Pod |
| Kubernetes PVC/PV | Theo storage backend và reclaim policy | Được thiết kế để tồn tại độc lập Pod; vẫn phụ thuộc chính sách và backend |

Đừng đánh giá durability chỉ bằng cách tạo file, đọc lại thành công hoặc thấy thư mục còn tồn tại. Cần xác định mount type, volume identity và vòng đời do nền tảng quản lý.

## 2. Container writable layer

Container image thường gồm các layer chỉ đọc; khi container chạy, runtime cung cấp writable layer cho thay đổi của container. File được tạo trong path không mount có thể nằm ở layer này.

~~~text
Container
  /app
  /var/lib/file-store
       |
       v
  container writable layer
       |
       v
  runtime storage driver
~~~

Writability không đồng nghĩa persistence. Nếu container bị xóa và tạo container mới từ cùng image, writable layer cũ không tự động đi theo container mới. Vì vậy, file database, journal, snapshot, manifest và lock metadata cần được đặt trong storage mount có vòng đời được xác định.

Writable layer phù hợp với file tạm, cache có thể tạo lại hoặc dữ liệu chỉ sống trong một container instance. Không dùng nó làm nơi duy nhất lưu dữ liệu nghiệp vụ cần phục hồi.

## 3. Bind mount

Bind mount ánh xạ một path cụ thể trên host vào path trong container:

~~~text
Host
  /srv/app-data/file-store
           |
           | bind mount
           v
Container
  /var/lib/file-store
~~~

Bytes được lưu tại host path. Container có thể bị recreate mà dữ liệu vẫn còn nếu host path còn nguyên và được mount lại đúng cách.

Bind mount hữu ích khi:

- Cần kiểm soát vị trí dữ liệu trên host.
- Có quy trình backup/monitoring ở host.
- Cần chia sẻ dữ liệu với một process host được quản lý.
- Muốn dùng storage đã provision sẵn.

Rủi ro:

- Host path sai hoặc không tồn tại.
- Container được schedule sang host khác và path đó không có dữ liệu.
- Owner/UID/GID hoặc ACL không tương thích.
- Mount target che khuất nội dung đã có trong image.
- Một process host sửa file ngoài protocol của ứng dụng.

Không giả định bind mount là portable giữa các máy hoặc môi trường.

## 4. Docker named volume

Named volume do Docker quản lý và được gắn vào container theo tên:

~~~text
Docker volume: file-store-data
           |
           v
Container /var/lib/file-store
~~~

Ví dụ Compose:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    volumes:
      - file-store-data:/var/lib/file-store

volumes:
  file-store-data:
~~~

Khi container được recreate, volume có thể được gắn lại theo tên. Tuy nhiên, volume không phải backup: người vận hành vẫn có thể xóa volume, prune tài nguyên không còn được tham chiếu hoặc mất host/storage backend.

Đặc biệt, lệnh **docker compose down -v** có thể xóa named volume được khai báo trong Compose project. Lệnh prune cũng có thể xóa volume không còn được tham chiếu. Quy trình deploy và cleanup phải phân biệt container lifecycle với data lifecycle.

Nếu volume được quản lý ngoài vòng đời Compose, có thể khai báo external volume:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    volumes:
      - file-store-data:/var/lib/file-store

volumes:
  file-store-data:
    external: true
~~~

External chỉ nói Compose không tạo/xóa volume đó như resource thuộc project; nó không bảo vệ volume khỏi lệnh xóa trực tiếp của operator hoặc backend failure.

## 5. tmpfs và dữ liệu tạm

tmpfs lưu dữ liệu trong memory của host/kernel và không phải nơi lưu bền. Nó phù hợp với:

- File tạm nhạy cảm cần tránh ghi xuống disk.
- Buffer hoặc workspace có thể tạo lại.
- Dữ liệu cache ngắn hạn.

Không đặt journal, checkpoint, manifest commit hoặc backup duy nhất trên tmpfs.

Ví dụ Docker Compose:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    tmpfs:
      - /run/file-service-tmp:size=64m
~~~

Kubernetes cũng có emptyDir dùng memory:

~~~yaml
volumes:
  - name: transient
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Tên path trông giống /var/lib hoặc /data không làm tmpfs trở thành persistent storage. Cần kiểm tra volume declaration thực tế.

## 6. Docker: gắn bind mount với host path

Ví dụ Compose dùng bind mount:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    user: "10001:10001"
    read_only: true
    volumes:
      - type: bind
        source: ./runtime-data
        target: /var/lib/file-store
        bind:
          create_host_path: false
~~~

Ở đây:

- Root filesystem của container được đặt read-only.
- Ứng dụng chạy với UID/GID được chỉ định.
- Chỉ mount data directory để ghi.
- create_host_path: false yêu cầu host path đã được chuẩn bị, giúp tránh tạo nhầm thư mục khi cấu hình sai.

Quyền host path phải cho UID/GID hoặc ACL của process ghi được. Không giải quyết lỗi bằng cách đặt quyền quá rộng. Cần kiểm tra Compose version và runtime hỗ trợ cú pháp mount đang dùng.

## 7. Docker: kiểm tra volume đang được gắn ở đâu

Để xác định dữ liệu thực sự nằm ở đâu, kiểm tra metadata container và volume:

~~~powershell
docker inspect file-service
docker volume inspect file-store-data
~~~

Trong thông tin container, xem Mounts:

- Type: bind hay volume.
- Source: host path hoặc volume backing location do runtime báo.
- Destination: path bên trong container.
- RW: mount có writable hay không.

Không hard-code Docker volume backing path vào ứng dụng. Path nội bộ do Docker quản lý có thể thay đổi theo OS, driver hoặc cấu hình root directory.

## 8. Kubernetes: emptyDir khác PVC

emptyDir được tạo khi Pod được gán vào node. Nó tồn tại qua restart container trong cùng Pod, nhưng bị xóa khi Pod bị xóa:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: file-service
spec:
  containers:
    - name: app
      image: example/file-service:1.0
      volumeMounts:
        - name: workspace
          mountPath: /var/lib/file-store
  volumes:
    - name: workspace
      emptyDir: {}
~~~

Đây là ví dụ workspace tạm. Nếu Pod bị thay thế hoặc reschedule, dữ liệu trong emptyDir không phải nguồn persistence độc lập.

## 9. Kubernetes PersistentVolumeClaim

PVC yêu cầu một lượng storage từ StorageClass hoặc PersistentVolume có sẵn:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: file-store-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: durable-block
~~~

Pod gắn claim vào container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: file-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app: file-service
  template:
    metadata:
      labels:
        app: file-service
    spec:
      containers:
        - name: app
          image: example/file-service:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/file-store
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: file-store-data
~~~

PVC tách yêu cầu storage của workload khỏi cách storage được provision. Dữ liệu có thể tồn tại qua việc Pod bị xóa, nhưng độ bền thực tế phụ thuộc PV, CSI driver, backend, zone/node failure policy và reclaim policy.

Khi PVC được giải phóng, reclaim policy của PV quyết định cách xử lý backing storage:

| Policy | Hành vi khái quát |
|---|---|
| Retain | Giữ PV và dữ liệu để operator xử lý/reclaim thủ công |
| Delete | Yêu cầu provisioner xóa PV và backing storage tương ứng nếu driver hỗ trợ |

Không coi Retain là backup hoặc Delete là cleanup an toàn. Trước khi xóa PVC, xác minh reclaim policy, snapshot/backup và quy trình khôi phục của storage class.

## 10. Access mode không phải distributed lock

Các access mode thường gặp:

| Mode | Ý nghĩa khái quát |
|---|---|
| ReadWriteOnce (RWO) | Có thể mount read-write bởi một node tại một thời điểm theo semantics của driver |
| ReadOnlyMany (ROX) | Có thể mount read-only bởi nhiều node nếu driver hỗ trợ |
| ReadWriteMany (RWX) | Có thể mount read-write bởi nhiều node nếu driver hỗ trợ |
| ReadWriteOncePod (RWOP) | Giới hạn mount read-write cho một Pod với driver/cluster hỗ trợ |

RWO không đồng nghĩa chỉ một Pod: nhiều Pod trên cùng node có thể cùng dùng volume tùy semantics. RWX cũng không làm các thao tác file tự động an toàn khi nhiều writer cùng cập nhật manifest, journal hoặc CURRENT.

Nếu nhiều process ghi cùng store, vẫn cần protocol locking, lease, fencing và commit coordination. Access mode là điều kiện mount ở tầng Kubernetes/storage, không thay thế concurrency control của ứng dụng.

## 11. StatefulSet và volume claim templates

Với workload có identity ổn định theo replica, StatefulSet có thể tạo PVC riêng cho từng ordinal:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: file-store
spec:
  serviceName: file-store
  replicas: 2
  selector:
    matchLabels:
      app: file-store
  template:
    metadata:
      labels:
        app: file-store
    spec:
      containers:
        - name: app
          image: example/file-service:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/file-store
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: durable-block
        resources:
          requests:
            storage: 20Gi
~~~

Mỗi Pod ordinal có claim riêng theo template. Điều này hữu ích khi mỗi replica sở hữu một store riêng. Nó không tự tạo replication giữa các store; ứng dụng vẫn cần replication/backup nếu muốn dữ liệu giống nhau hoặc chịu được mất volume.

Ví dụ tập trung vào volumeClaimTemplates; trong manifest hoàn chỉnh, serviceName phải trỏ tới một Service phù hợp (thường là headless Service). Việc xóa StatefulSet hoặc PVC có thể ảnh hưởng vòng đời claim tùy persistentVolumeClaimRetentionPolicy, reclaim policy và hành vi cluster version. Cần kiểm tra policy thực tế trước khi rollout hoặc cleanup.

## 12. hostPath và rủi ro khi reschedule

Kubernetes hostPath gắn một đường dẫn trên node vào Pod. Nó có thể phù hợp cho agent hoặc workload gắn chặt node, nhưng không tự chuyển dữ liệu sang node khác.

Nếu Pod được reschedule:

- Node mới có thể không có path.
- Path có thể tồn tại nhưng chứa dữ liệu khác.
- Pod có thể khởi động với thư mục rỗng.
- Hai node có thể có hai bản store khác nhau.

Chỉ dùng hostPath khi node affinity, backup, failover và ownership đã được thiết kế rõ. Với dữ liệu cần di chuyển theo workload, dùng PV/CSI backend phù hợp.

## 13. Ephemeral storage limit không phải persistent volume quota

Kubernetes có thể quản lý ephemeral storage cho writable layer, container logs và emptyDir trên disk. Resource request/limit cho ephemeral storage giúp scheduler và kubelet quản lý dung lượng tạm; nó không biến writable layer thành dữ liệu bền vững.

Ví dụ:

~~~yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "2Gi"
~~~

PVC capacity là một loại yêu cầu khác. Theo dõi cả hai nếu ứng dụng vừa dùng persistent volume cho store vừa dùng ephemeral storage cho temporary files, logs hoặc staging.

## 14. Xác định nơi dữ liệu tồn tại bằng đường đi của mount

Với mỗi path ứng dụng mở, truy vết:

~~~text
Application config
       |
       v
Container path: /var/lib/file-store
       |
       v
Container volumeMount / Docker mount
       |
       v
PVC / Docker volume / host path
       |
       v
CSI driver / Docker volume driver / host filesystem
       |
       v
Block device / network storage / cloud storage backend
~~~

Ở mỗi lớp cần biết:

- Resource ID hoặc volume name.
- Storage class/driver.
- Host/node hoặc zone affinity nếu có.
- Capacity và quota.
- Access mode.
- Encryption policy.
- Snapshot/backup policy.
- Reclaim/delete policy.
- Ai có quyền detach, delete hoặc prune.

Nếu không xác định được backend cuối cùng, chưa đủ cơ sở để tuyên bố dữ liệu tồn tại qua một loại failure cụ thể.

## 15. Mount target có thể che khuất dữ liệu trong image

Khi mount volume vào /var/lib/file-store, nội dung đã có sẵn tại path đó trong image/container bị che khuất trong namespace của container. Đây là hành vi bình thường của mount.

Rủi ro:

- Image chứa seed data nhưng mount rỗng làm seed data không nhìn thấy.
- Init script ghi dữ liệu trước mount hoặc vào path khác.
- Ứng dụng ghi nhầm vào /var/lib/file-store/default trong khi volume được mount tại /data.
- Một phiên bản deployment đổi mount target và vô tình tạo store mới.

Seed dữ liệu phải có bước bootstrap riêng, kiểm tra store identity và trạng thái volume. Không tự copy dữ liệu mặc định vào một volume rỗng nếu không biết đó là volume mới hay volume cũ bị gắn nhầm.

## 16. Xác minh mount trước khi mở store

Ứng dụng nên kiểm tra:

1. Configured data root là path dự kiến.
2. Path tồn tại và là directory hợp lệ.
3. Store manifest tồn tại.
4. Store ID trong manifest khớp với ID môi trường mong đợi.
5. Format version được hỗ trợ.
6. Volume có quyền đọc/ghi theo mode triển khai.
7. CURRENT và generation hiện hành được xác minh.

Không tự tạo STORE_ID, CURRENT hoặc manifest rỗng khi mở một store hiện hữu mà metadata bị thiếu. Thiếu marker có thể chỉ ra mount chưa được gắn hoặc gắn nhầm volume.

Java NIO không có API portable để khẳng định một path là mount point cụ thể. Files.getFileStore, toRealPath và Files.isDirectory hữu ích để quan sát, nhưng không thay thế việc kiểm tra mount metadata của Docker/Kubernetes/host.

## 17. Java: xác minh store identity

Một manifest bền vững có thể lưu store ID. Ứng dụng nhận expected ID từ cấu hình triển khai hoặc secret/configuration management độc lập:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StoreIdentity {

    static void verify(
            Path configuredRoot,
            String expectedStoreId) throws IOException {

        Path root = configuredRoot.toAbsolutePath().normalize();
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Data root không phải thư mục");
        }

        Path manifest = root.resolve("STORE_ID");
        if (!Files.isRegularFile(
                manifest, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Thiếu STORE_ID; từ chối tự khởi tạo store");
        }

        String actual = Files.readString(
                manifest, StandardCharsets.UTF_8).trim();
        if (!actual.equals(expectedStoreId)) {
            throw new IOException(
                    "Store identity không khớp môi trường");
        }
    }
}
~~~

Ví dụ minh họa một marker đơn giản. Trong hệ thống thật, store ID nên nằm trong manifest đã có checksum/chữ ký và được xác minh cùng CURRENT. Expected ID phải đến từ nguồn độc lập với volume; nếu đọc cả expected ID và actual ID từ cùng volume thì kiểm tra không phát hiện gắn nhầm volume. Không tạo marker tự động khi đang mở store hiện hữu.

## 18. FileStore giúp quan sát, không chứng minh mount identity

Java có thể đọc thông tin FileStore:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportStore(Path existingPath) throws IOException {
    FileStore store = Files.getFileStore(existingPath);
    System.out.println("name=" + store.name());
    System.out.println("type=" + store.type());
    System.out.println("total=" + store.getTotalSpace());
    System.out.println("usable=" + store.getUsableSpace());
}
~~~

Thông tin này giúp phát hiện path nằm trên filesystem nào và theo dõi capacity. Nhưng nhiều volume có thể có cùng name/type; network filesystem có thể trả metadata chung; quota có thể không được phản ánh đầy đủ. Dùng volume ID từ orchestrator/driver và store ID trong manifest làm bằng chứng bổ sung.

## 19. Không để ứng dụng ghi vào container layer khi volume bị thiếu

Một lỗi nguy hiểm là mount bị thiếu nhưng directory trong image vẫn tồn tại:

~~~text
Expected:
  /var/lib/file-store -> persistent volume

Actual:
  /var/lib/file-store -> container writable layer
~~~

Ứng dụng vẫn có thể tạo file và hoạt động bình thường. Khi container bị recreate, dữ liệu biến mất.

Biện pháp:

- Bắt buộc khai báo volume trong deployment.
- Kiểm tra PVC Bound và mount trước khi mở ứng dụng.
- Dùng store ID đã provision trước.
- Không bootstrap store mới khi mode là OPEN_EXISTING.
- Có init/preflight check và readiness gate.
- Theo dõi volume identity và generation trong startup log.

Chỉ kiểm tra Files.isDirectory là không đủ vì directory có thể tồn tại trong writable layer.

## 20. Quyền truy cập và UID/GID trong container

Container có thể chạy bằng UID khác với owner của host path hoặc volume. Cần thống nhất:

- UID/GID của process.
- Owner/group của directory và file.
- POSIX mode hoặc ACL.
- Kubernetes securityContext.
- CSI driver có hỗ trợ ownership change không.
- Root filesystem có read-only không.

Ví dụ Kubernetes:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      image: example/file-service:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: data
          mountPath: /var/lib/file-store
~~~

fsGroup và cách áp dụng ownership phụ thuộc volume type và CSI driver; không phải driver nào cũng thay đổi ownership theo cùng cách. Kiểm tra hành vi thực tế trước khi dựa vào nó.

## 21. Read-only root filesystem và writable data mount

Một deployment an toàn thường đặt container root filesystem read-only và chỉ mở writable mount cho các vùng cần ghi:

~~~text
/
  /app                  read-only image
  /etc/config           configuration mount
  /var/lib/file-store   persistent writable volume
  /run                  temporary runtime storage
  /tmp                  bounded temporary storage
~~~

Tách rõ:

- Durable state: snapshot, journal, manifest, index cần tồn tại.
- Temporary state: staging, scratch, cache có thể tạo lại.
- Configuration: cấu hình và secret được mount riêng, không ghi lẫn vào data.
- Logs: stdout/stderr hoặc logging volume theo nền tảng.

Không đặt journal trong /tmp nếu /tmp là tmpfs hoặc thuộc writable layer.

## 22. Nhiều môi trường phải có storage identity riêng

Development, test, staging và production không nên vô tình dùng chung một volume:

| Môi trường | Storage | Chính sách |
|---|---|---|
| Development | Local named volume hoặc bind mount | Dễ reset, dữ liệu thử nghiệm |
| Test/CI | Volume tạm được tạo theo run | Cô lập, cleanup sau test |
| Staging | PVC/volume riêng | Gần production để diễn tập migration/restore |
| Production | Storage provision có backup/monitoring | Retention, access control, recovery runbook |

Mỗi môi trường nên có store ID, namespace, encryption key và backup catalog phù hợp. Không chỉ dựa vào tên thư mục data-prod; kiểm tra identity trong manifest và cấu hình ngoài volume.

## 23. Không gắn cùng một store cho hai môi trường

Việc staging mount volume production để “kiểm tra nhanh” có thể khiến staging:

- Chạy migration không tương thích.
- Ghi test data vào production.
- Thực hiện cleanup/compaction.
- Tạo CURRENT mới và làm production đọc state khác.
- Lộ dữ liệu production qua quyền truy cập rộng hơn.

Nếu cần test với dữ liệu production, dùng backup/snapshot đã được phê duyệt, tạo bản sao cô lập, kiểm soát secret và xóa dữ liệu nhạy cảm theo policy. Không cho hai môi trường cùng mở store writable trừ khi kiến trúc explicitly hỗ trợ multi-writer.

## 24. Rolling deployment và volume attachment

Khi rollout phiên bản mới:

- Xác định old/new Pod có thể cùng mount volume không.
- Xác định access mode và driver attachment semantics.
- Dùng migration lock hoặc migration job riêng.
- Đảm bảo format tương thích giữa binary đang chạy và binary mới.
- Không để hai writer cùng publish CURRENT.
- Drain writer cũ trước khi chuyển ownership nếu volume chỉ hỗ trợ một writer.
- Giữ backup và rollback generation trong thời gian rollout.

Với ReadWriteOnce, Kubernetes thường giới hạn mount read-write theo node, không đồng nghĩa chỉ một Pod. Hai Pod cùng node vẫn có thể nhìn thấy cùng volume nếu driver cho phép; ứng dụng vẫn phải có lock/ownership protocol.

## 25. Stateful data và stateless replicas

Nếu nhiều replica chỉ phục vụ request nhưng state được sở hữu bởi một storage node/service:

~~~text
             API replicas
          /       |       \
         v        v        v
       API-1    API-2    API-3
          \       |       /
           storage service
                  |
                  v
            persistent volume
~~~

Đây thường dễ quản lý hơn việc để mọi API replica cùng ghi trực tiếp vào một file store. Nếu cần shared filesystem, phải xác minh locking, atomic rename, cache coherence, fsync và failure semantics của filesystem đó.

Một shared volume không tự biến file store thành distributed database. Các thao tác file và lock phải có semantics được driver/filesystem bảo đảm.

## 26. Durability qua các lớp storage

Một lần FileChannel.force(true) đi qua nhiều lớp:

~~~text
Java FileChannel
      |
      v
Container runtime
      |
      v
Overlay / volume mount
      |
      v
Filesystem or network client
      |
      v
CSI / volume driver
      |
      v
Host kernel and block layer
      |
      v
Storage device or remote service
~~~

Ý nghĩa durability cuối cùng phụ thuộc toàn bộ stack. force yêu cầu Java/provider đẩy thay đổi theo semantics được hỗ trợ, nhưng không thể biến một backend không bảo đảm durability thành durable. Cần đọc tài liệu storage class/driver và kiểm thử crash/restart trên đúng loại volume.

Đặc biệt, không suy ra network filesystem có atomic rename, advisory lock hoặc fsync semantics giống local ext4/NTFS. Kiểm thử đúng provider và topology production.

## 27. Backup không phải bản sao của container image

Container image chứa binary và static assets; nó không nhất thiết chứa dữ liệu runtime được mount từ volume. Backup cần bao gồm:

- Store manifest và CURRENT.
- Snapshot, journal/segment cần thiết.
- Index nếu không thể rebuild hoặc policy yêu cầu.
- Dedup/transaction metadata.
- Encryption metadata và quy trình lấy key.
- Backup manifest, checksum và source generation.

Không backup riêng writable layer rồi cho rằng đã có toàn bộ store. Cũng không copy volume đang được ghi mà không có snapshot/coordination protocol.

## 28. Snapshot và backup nhất quán

Để tạo backup nhất quán:

1. Pin generation hoặc lấy snapshot theo storage protocol.
2. Đảm bảo writer commit boundary được xác định.
3. Tạo filesystem/volume snapshot hoặc đọc immutable generation.
4. Copy artifact theo manifest.
5. Verify size và checksum.
6. Công bố backup manifest COMPLETE.
7. Giải phóng source pin sau khi backup hoàn tất.

Snapshot ở tầng storage có thể crash-consistent nhưng không nhất thiết application-consistent. Nếu ứng dụng cần flush journal hoặc freeze write để có snapshot nhất quán logic, phối hợp với application quiesce/checkpoint protocol.

## 29. Restore sang node hoặc môi trường khác

Restore cần:

- Provision volume mới hoặc namespace cô lập.
- Kiểm tra storage class/capacity.
- Gắn volume vào đúng mount path.
- Khôi phục backup và xác minh checksum.
- Kiểm tra store ID và environment ID.
- Xác minh owner/UID/GID.
- Chạy recovery trên bản restore.
- Kiểm tra format compatibility.
- Chỉ mở readiness sau khi verify.

Không attach một volume đã được mount writable ở nơi khác nếu backend/access mode không hỗ trợ. Không cho môi trường mới nhận traffic trước khi xác minh rằng nó đang dùng bản restore dự kiến.

## 30. Di chuyển storage giữa host hoặc StorageClass

Một migration storage có thể dùng:

1. Tạo volume đích.
2. Pin snapshot hoặc đưa writer vào maintenance/quiesce.
3. Copy dữ liệu và metadata.
4. Verify checksum và manifest.
5. Chạy recovery test trên volume đích.
6. Chuyển cấu hình/mount sang volume mới.
7. Khởi động writer duy nhất trên đích.
8. Xác minh readiness và smoke test.
9. Giữ volume nguồn trong rollback window.
10. Chỉ xóa nguồn sau khi rollback window và backup policy cho phép.

Không copy trực tiếp một directory đang thay đổi bằng lệnh file copy thông thường rồi coi đó là snapshot nhất quán.

## 31. Kiểm tra mount và storage từ bên ngoài ứng dụng

Docker:

~~~powershell
docker inspect file-service
docker volume inspect file-store-data
docker exec file-service sh -c "df -T /var/lib/file-store"
~~~

Kubernetes:

~~~powershell
kubectl get pod file-service -o yaml
kubectl describe pod file-service
kubectl get pvc
kubectl get pv
kubectl describe pvc file-store-data
~~~

Trên Linux host/container khi được phép:

~~~sh
findmnt /var/lib/file-store
df -hT /var/lib/file-store
df -i /var/lib/file-store
stat /var/lib/file-store
mount
~~~

Các lệnh trên là công cụ quan sát; output cần được đối chiếu với resource ID, storage class và mount config của deployment. df cho biết filesystem nhìn từ namespace hiện tại, không thay thế inventory của orchestrator.

## 32. Kiểm tra path và mount từ Java

Java có thể xác minh path tồn tại, resolve path và quan sát FileStore:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StorageInspector {

    record StorageObservation(
            Path realPath,
            String fileStoreName,
            String fileStoreType,
            long usableBytes) {
    }

    static StorageObservation inspect(Path configuredRoot)
            throws IOException {

        Path real = configuredRoot.toRealPath(
                LinkOption.NOFOLLOW_LINKS);
        if (!Files.isDirectory(real, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root không phải directory");
        }

        FileStore store = Files.getFileStore(real);
        return new StorageObservation(
                real,
                store.name(),
                store.type(),
                store.getUsableSpace());
    }
}
~~~

toRealPath và FileStore giúp phát hiện path resolve bất ngờ và quan sát filesystem. Chúng không xác nhận đây là PVC hay named volume cụ thể. Đối chiếu với volume ID và store ID từ deployment.

## 33. Không dùng Files.exists như bằng chứng mount sẵn sàng

Một directory có thể tồn tại trong container image hoặc writable layer dù volume mount bị thiếu. Ngoài ra, Files.exists có thể trả false khi provider không xác định được sự tồn tại vì lỗi quyền/I/O.

Startup check nên:

- Xác minh mount bằng orchestrator/init process hoặc metadata provider.
- Đọc manifest/store ID đã provision.
- Xác minh expected ID từ cấu hình độc lập.
- Kiểm tra quyền và FileStore.
- Từ chối bootstrap store mới khi mode là OPEN_EXISTING.

Nếu không có API portable để xác minh mount, thực hiện kiểm tra ở deployment layer và truyền kết quả/volume identity vào ứng dụng theo một contract có kiểm soát.

## 34. Quản lý lifecycle volume

Vòng đời data volume cần độc lập với vòng đời container:

| Sự kiện | Writable layer | Named volume/PVC |
|---|---|---|
| Process restart | Còn nếu container object giữ nguyên | Còn |
| Container recreate | Layer cũ không đi theo container mới | Có thể mount lại |
| Pod container restart | Writable layer của container được tạo lại | Volume tiếp tục được mount |
| Pod delete | Không còn | PVC/PV có thể còn |
| Node loss | Phụ thuộc node disk | Phụ thuộc backend và attach/recovery policy |
| Volume prune/delete | Không áp dụng | Có thể mất nếu không có backup/snapshot |
| Storage backend loss | Không áp dụng | Có thể mất hoặc unavailable |

Định nghĩa retention/deletion policy cho volume, snapshot và backup. Không để pipeline deploy tự động xóa resource stateful theo cùng rule với container stateless.

## 35. CI và test environment

Test cần volume riêng cho mỗi run hoặc mỗi worker:

- Không để hai test run ghi cùng store.
- Tạo store ID mới cho fixture.
- Xóa volume sau khi test hoàn tất theo cleanup policy.
- Test recreate container nhưng giữ volume.
- Test mount nhầm volume và xác minh startup từ chối.
- Test volume rỗng ở mode OPEN_EXISTING.
- Test read-only mount.
- Test permission/UID mismatch.
- Test crash/restart trên đúng volume driver.

CI có thể dùng local volume cho tốc độ, nhưng không chứng minh semantics của production CSI/network storage. Có một nhóm integration test trên storage class tương đương production.

## 36. Observability cho data placement

Ứng dụng và deployment nên ghi nhận:

| Field/metric | Mục đích |
|---|---|
| environmentId | dev/test/staging/prod |
| storeId | Identity của logical store |
| volumeId/PVC name | Resource storage được gắn |
| mountPath | Path trong container |
| fileStoreName/type | Quan sát từ Java provider |
| generation | Generation hiện hành |
| storageClass | Loại storage được provision |
| node/zone | Vị trí workload/storage nếu có |
| usableBytes | Capacity provider báo |
| mountReadOnly | Mount mode |
| startupStoreIdentityFailures | Gắn nhầm hoặc sai store |
| storageMountUnavailable | Volume không sẵn sàng |

Không log credential, encryption key hoặc dữ liệu nghiệp vụ. Hạn chế label cardinality cao; volume/store identity chi tiết có thể để trong structured log.

## 37. Các sai lầm thường gặp

- **Ghi vào writable layer:** file tồn tại khi container đang chạy nhưng mất khi recreate. Dùng persistent mount.
- **Nghĩ named volume là backup:** volume vẫn có thể bị xóa hoặc backend mất. Tạo backup độc lập và diễn tập restore.
- **Dùng emptyDir cho journal:** dữ liệu mất khi Pod bị xóa. Dùng PVC/PV phù hợp.
- **Dùng tmpfs cho snapshot:** dữ liệu chỉ sống trong memory. Chỉ dùng cho scratch.
- **Dùng hostPath mà không có node affinity:** Pod sang node khác có thể thấy thư mục khác/rỗng.
- **Nghĩ RWO bảo đảm một writer:** RWO thường theo node, không thay thế application lock.
- **Dùng RWX như distributed database:** shared filesystem không tự bảo đảm transaction/concurrency.
- **Tự tạo store khi mount thiếu:** ứng dụng có thể ghi vào writable layer hoặc mount point sai.
- **Không kiểm tra UID/GID:** process không ghi được hoặc cần quyền quá rộng.
- **Cho staging dùng volume production:** migration hoặc cleanup có thể sửa dữ liệu thật.
- **Backup khi writer đang thay đổi:** bản sao có thể không thuộc một generation nhất quán.
- **Chỉ kiểm thử trên local filesystem:** không chứng minh lock, rename và force trên production storage.
- **Xóa volume cùng container:** deploy pipeline có thể xóa dữ liệu stateful.

## 38. Quy trình triển khai đề xuất

Khi triển khai file persistence trong Docker/Kubernetes:

1. Phân loại file nào là durable, temporary, cache, config và log.
2. Chọn bind mount, named volume hoặc PVC/PV theo topology và failure model.
3. Xác định backend, storage class, access mode, reclaim policy và node/zone behavior.
4. Tạo volume trước khi chạy application.
5. Gắn volume vào đúng mount path và đặt UID/GID/ACL phù hợp.
6. Cấu hình root filesystem read-only nếu có thể.
7. Truyền expected environment ID/store ID từ nguồn độc lập.
8. Startup xác minh mount, store identity, CURRENT và manifest.
9. Chỉ bootstrap store mới trong mode được chỉ định rõ.
10. Giữ ownership/locking protocol phù hợp với số writer.
11. Backup/snapshot theo application-consistent protocol.
12. Test container recreate, Pod reschedule, node failure và restore.
13. Giữ volume qua deploy/rollback; tách cleanup volume khỏi cleanup container.
14. Theo dõi volume identity, capacity, mount state và integrity.

## Kết luận

Nơi ứng dụng nhìn thấy file không cho biết dữ liệu có bền vững hay không. Container writable layer gắn với container object; bind mount phụ thuộc host path; Docker named volume có vòng đời riêng nhưng vẫn có thể bị xóa; tmpfs và Kubernetes emptyDir là vùng tạm; PVC/PV được thiết kế để tồn tại độc lập Pod nhưng vẫn phụ thuộc driver, backend và reclaim policy. Hãy truy vết mount tới storage backend, xác minh store ID từ nguồn độc lập, kiểm tra quyền và access mode, đồng thời giữ concurrency protocol ở tầng ứng dụng. Backup phải độc lập với container/volume và được verify trước restore. Chỉ mở readiness khi ứng dụng xác nhận đang dùng đúng volume và đúng store.
