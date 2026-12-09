# Phân biệt lớp ghi tạm của container và vùng lưu trữ gắn ngoài

Khi chạy ứng dụng Java trong container, một đường dẫn ghi được không đồng nghĩa dữ liệu sẽ tồn tại sau khi container bị thay thế. Container có writable layer riêng nằm trên image. Layer này phù hợp với file tạm, cache và dữ liệu dùng trong vòng đời container. Dữ liệu cần tồn tại qua lần deploy, reschedule hoặc tạo container mới phải nằm trên vùng lưu trữ có vòng đời độc lập, được gắn vào container tại một mount point đã cấu hình.

File persistence cần phân biệt rõ ba thứ: **đường dẫn trong ứng dụng**, **filesystem mà đường dẫn đó thực sự thuộc về**, và **vòng đời của backend lưu trữ**. Ứng dụng có thể ghi vào cùng một pathname trong hai lần chạy nhưng lần đầu ghi vào writable layer, lần sau ghi vào persistent volume. Nếu mount bị thiếu, ứng dụng thậm chí có thể ghi vào thư mục cùng tên nằm bên dưới trong image và báo thành công cho tới khi container bị xóa.

Bài này giải thích cách phân biệt writable layer của container với volume, bind mount và PersistentVolume; cách cấu hình storage root cho Java; cách xác minh mount trước khi nhận request; và cách triển khai an toàn trên Docker, Kubernetes cùng các môi trường dev/test/staging/production. Trọng tâm là giữ cho file dữ liệu, journal, index, lock và backup có đúng vòng đời và đúng durability contract.

Các ví dụ Java dùng API có từ Java 11 và `record` có từ Java 16; nên dùng Java 17 trở lên hoặc thay `record` bằng class nếu project có source level thấp hơn.

## 1. Ba lớp cần phân biệt

Một ứng dụng chạy trong container thường nhìn thấy một cây thư mục hợp nhất. Tuy nhiên, dữ liệu có thể đến từ nhiều lớp khác nhau:

| Lớp | Nguồn | Vòng đời thường gặp | Phù hợp với |
|---|---|---|---|
| Image layers | Image đã build, thường read-only | Theo version image | JAR, thư viện, cấu hình mặc định, file tĩnh |
| Container writable layer | Lớp ghi của container trên image | Theo container | Temp file, cache có thể tái tạo, log tạm |
| Mounted storage | Named volume, bind mount, PVC hoặc backend khác | Theo vòng đời volume/backend | Record, journal, snapshot và dữ liệu cần giữ |

Container có thể đọc image layers và ghi vào writable layer thông qua cơ chế copy-on-write. Khi xóa container, writable layer của container đó bị loại bỏ. Image vẫn còn, nhưng những thay đổi chỉ nằm trong writable layer không tự chuyển sang container mới.

Một volume được mount vào container che khuất nội dung image tại mount point. Khi ứng dụng đọc hoặc ghi đường dẫn đó, thao tác đi tới volume. Nếu bỏ mount, ứng dụng có thể nhìn thấy lại thư mục nằm trong image và ghi vào writable layer. Vì vậy, chỉ kiểm tra `Files.isWritable(path)` là chưa đủ để chứng minh đường dẫn đang nằm trên storage bền vững.

## 2. Writable layer của container hoạt động thế nào?

Giả sử image chứa thư mục:

~~~text
/opt/app/
  app.jar
  config/
  data/
~~~

Ứng dụng ghi vào `/opt/app/data/store.bin`. Nếu không có mount tại `/opt/app/data`, file được tạo trong writable layer của container. Container restart theo cách giữ nguyên cùng container có thể vẫn thấy file đó, nhưng khi container bị remove và tạo mới, layer cũ không còn.

Điều này tạo ra một nhầm lẫn phổ biến: “restart container vẫn thấy dữ liệu” không chứng minh dữ liệu đã bền vững. Cần phân biệt:

- **Restart process trong cùng container:** writable layer vẫn tồn tại.
- **Restart cùng container object:** writable layer thường vẫn tồn tại.
- **Remove rồi create container mới:** writable layer cũ bị loại bỏ.
- **Redeploy hoặc reschedule workload:** container mới có writable layer mới.
- **Node bị thay thế:** dữ liệu trong writable layer của node/container không được đảm bảo còn lại.

Image không phải nơi cập nhật dữ liệu runtime. Lệnh build image hoặc commit container có thể tạo image mới, nhưng không phải chiến lược lưu trữ record, journal hay transaction state.

Writable layer cũng tiêu thụ dung lượng ephemeral storage trên node. Khi ứng dụng ghi cache hoặc log không giới hạn vào layer này, node có thể hết dung lượng và orchestrator có thể evict Pod/container. Đặt giới hạn cho scratch space, dọn file tạm và theo dõi ephemeral-storage; không coi dung lượng writable layer là quota lưu trữ dữ liệu lâu dài.

## 3. Mount point không tự nói lên durability

Tên gọi “volume” không tự đảm bảo dữ liệu sống mãi. Cần biết loại mount và backend:

| Loại mount | Có thể giữ qua container replacement? | Giới hạn cần hiểu |
|---|---|---|
| Docker named volume | Có, nếu volume không bị xóa | Người vận hành hoặc lệnh cleanup vẫn có thể xóa volume |
| Docker bind mount | Có, nếu host path còn tồn tại | Gắn với host cụ thể; backup và quyền do host quản lý |
| Kubernetes PersistentVolumeClaim | Thường tồn tại độc lập với Pod | Phụ thuộc PV, StorageClass, reclaim policy và backend |
| Kubernetes `emptyDir` | Qua container restart trong cùng Pod | Bị xóa khi Pod bị loại bỏ khỏi node |
| `tmpfs` | Không | Dữ liệu nằm trong memory, mất khi unmount hoặc node dừng |
| Container writable layer | Không qua container replacement | Thuộc vòng đời container |

Ngay cả persistent volume cũng có nhiều loại backend: local disk, network block storage, NFS/SMB, distributed filesystem hoặc dịch vụ lưu trữ do cloud cung cấp. Mỗi loại có semantics khác nhau về atomic rename, file lock, cache coherence, force/fsync, snapshot và failure domain.

Hãy định nghĩa durability theo yêu cầu ứng dụng: dữ liệu phải sống qua process restart, container replacement, Pod reschedule, node loss hay cả vùng lỗi của nhà cung cấp? Mỗi mức cần backend và quy trình backup tương ứng.

## 4. Mount che khuất thư mục có sẵn trong image

Giả sử Dockerfile tạo sẵn `/var/lib/myapp/data` và chép một file mẫu vào đó. Khi mount volume vào đúng đường dẫn, nội dung có sẵn trong image tại mount point sẽ bị che khuất bởi nội dung volume. Ứng dụng không nhìn thấy file mẫu cho tới khi volume được unmount.

Điều này có thể gây lỗi khởi động nếu ứng dụng mong chờ một file mặc định nằm trong image. Tách riêng:

- File cấu hình mặc định và schema/migration nằm trong image hoặc được inject qua config.
- Dữ liệu runtime nằm trong mounted storage.
- Dữ liệu khởi tạo phải được copy/import bằng một bước bootstrap có kiểm soát.

Không dùng startup script để copy đè dữ liệu mẫu vào volume mỗi lần container start. Nếu cần seed dữ liệu, hãy dùng một thao tác idempotent có version/marker, chỉ chạy khi volume mới được provision và có quy trình xác nhận rõ ràng.

## 5. Chọn đường dẫn storage root trong ứng dụng Java

Không hard-code storage root theo môi trường:

~~~java
Path root = Path.of("/var/lib/myapp/data");
~~~

Đường dẫn nên đến từ cấu hình triển khai:

~~~java
import java.nio.file.Path;

final class StorageSettings {
    static Path requiredRoot() {
        String configured = System.getenv("APP_DATA_DIR");
        if (configured == null || configured.isBlank()) {
            throw new IllegalStateException("APP_DATA_DIR is required");
        }
        return Path.of(configured).toAbsolutePath().normalize();
    }
}
~~~

Trong Docker, giá trị có thể là `/var/lib/myapp/data`. Trong Kubernetes, container có thể mount PVC tại cùng đường dẫn. Ở máy developer, cấu hình có thể trỏ tới thư mục riêng trong workspace hoặc thư mục test tạm. Domain không cần biết sự khác nhau này.

Không âm thầm fallback sang `./data`, `/tmp/data` hoặc một thư mục mặc định nếu biến môi trường bị thiếu. Fallback như vậy có thể làm ứng dụng chạy thành công nhưng ghi vào writable layer hoặc ổ đĩa không được backup.

## 6. Xác minh storage root khi khởi động

Một lỗi nguy hiểm xảy ra khi volume mount bị thiếu. Thư mục mount point vẫn có thể tồn tại trong image. Java tạo file thành công ở đó, nhưng file nằm trong writable layer. Khi container được thay thế, dữ liệu biến mất.

Giải pháp thực dụng là provision volume với một storage identity marker đã biết. Marker giúp ứng dụng xác nhận nó đang mở đúng vùng dữ liệu:

~~~text
/var/lib/myapp/data/
  .storage-identity
  records/
  journal/
  index/
  staging/
~~~

File `.storage-identity` chứa một ID do quy trình provision cấp, ví dụ `orders-prod-region-a-v1`. Ứng dụng nhận ID mong đợi qua cấu hình riêng và so sánh lúc startup. Marker không phải cơ chế bảo mật chống kẻ tấn công có quyền ghi volume; nó là guard chống mount sai, mount rỗng hoặc mount nhầm môi trường.

Ví dụ kiểm tra:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

final class StorageRootValidator {
    static Path validate(Path configuredRoot, String expectedIdentity)
            throws IOException {
        Path root = configuredRoot.toAbsolutePath().normalize();
        BasicFileAttributes attributes = Files.readAttributes(
            root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

        if (!attributes.isDirectory() || attributes.isSymbolicLink()) {
            throw new IOException("Storage root is not a real directory");
        }

        Path marker = root.resolve(".storage-identity");
        BasicFileAttributes markerAttributes = Files.readAttributes(
            marker, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!markerAttributes.isRegularFile() || markerAttributes.isSymbolicLink()) {
            throw new IOException("Storage identity marker is invalid");
        }

        String actual = Files.readString(marker, StandardCharsets.UTF_8).strip();
        if (!expectedIdentity.equals(actual)) {
            throw new IOException("Mounted storage identity does not match configuration");
        }
        return root.toRealPath();
    }
}
~~~

Ví dụ này yêu cầu root và marker đã được provision trước. Nó cố ý không gọi `createDirectories(root)`, vì nếu mount chưa được gắn, thao tác đó có thể tạo thư mục trong writable layer. Trong production cần kiểm soát quyền của marker và root, đồng thời áp dụng chính sách chống symlink/TOCTOU phù hợp với threat model.

Marker xác nhận identity logic, không chứng minh backend có khả năng chống mất điện hoặc đáp ứng RPO. Các thuộc tính đó phải được xác nhận ở lớp hạ tầng.

## 7. Tạo thư mục con sau khi đã xác minh mount

Sau khi xác minh root, adapter có thể tạo các thư mục con mà ứng dụng sở hữu:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StorageLayout(
        Path root,
        Path records,
        Path journal,
        Path index,
        Path staging,
        Path locks) {

    static StorageLayout initialize(Path validatedRoot) throws IOException {
        Path records = Files.createDirectories(validatedRoot.resolve("records"));
        Path journal = Files.createDirectories(validatedRoot.resolve("journal"));
        Path index = Files.createDirectories(validatedRoot.resolve("index"));
        Path staging = Files.createDirectories(validatedRoot.resolve("staging"));
        Path locks = Files.createDirectories(validatedRoot.resolve("locks"));
        return new StorageLayout(
            validatedRoot, records, journal, index, staging, locks);
    }
}
~~~

Trong triển khai thật, kiểm tra từng thư mục con không phải symlink và nằm trong root. Chỉ adapter sở hữu việc tạo thư mục. Use case không được tự tạo thư mục theo request.

Không đặt staging trong `/tmp` nếu thao tác publish dựa trên atomic rename sang volume. Temp file phải nằm cùng filesystem với target; cách đơn giản nhất là tạo nó ngay trong thư mục cha của target. Một temp file ở writable layer và target ở mounted volume có thể nằm trên hai filesystem khác nhau, khiến atomic move thất bại với lỗi cross-device.

## 8. Atomic replace phải diễn ra trên cùng filesystem

Một safe-replace write thường tạo temp file, ghi đầy đủ, force rồi rename để publish. Với container, vị trí temp quan trọng:

~~~java
Path target = layout.records().resolve(recordName);
Path temp = Files.createTempFile(
    target.getParent(), ".pending-", ".tmp");
~~~

Temp file được tạo cùng parent với target nên cùng filesystem trong điều kiện thư mục không bị thay thế bất thường. Tránh mẫu:

~~~java
Path temp = Path.of("/tmp", "record.tmp");
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
~~~

`/tmp` có thể là tmpfs hoặc nằm trên writable layer, trong khi target ở persistent volume. Khi đó hai path khác FileStore; `ATOMIC_MOVE` có thể ném `AtomicMoveNotSupportedException` hoặc lỗi cross-device. Không fallback sang copy/delete rồi tuyên bố thao tác vẫn atomic.

Ngay cả khi temp và target cùng volume, semantics của atomic move và replace target phụ thuộc provider/filesystem. `FileChannel.force(true)` cũng không tự chứng minh directory entry đã bền vững trên mọi nền tảng. Kiểm tra behavior trên loại volume thực tế và ghi rõ durability contract.

## 9. Docker named volume

Docker named volume có vòng đời độc lập với container. Một ví dụ Compose:

~~~yaml
services:
  app:
    image: example/file-store-app:1.0
    environment:
      APP_DATA_DIR: /var/lib/myapp/data
      APP_STORAGE_ID: orders-dev-v1
    volumes:
      - app-data:/var/lib/myapp/data
    read_only: true
    tmpfs:
      - /tmp

volumes:
  app-data:
~~~

Root filesystem của container được đặt read-only. Volume vẫn có thể ghi tại mount point; `/tmp` là tmpfs dành cho file tạm không cần giữ. Ứng dụng cần tạo file temp của atomic replace trong volume, không tạo ở `/tmp`.

Named volume tồn tại sau khi container bị xóa nếu không có thao tác xóa volume. Lệnh dọn dẹp có thể xóa volume; ví dụ `docker compose down -v` xóa các volume do Compose quản lý. Quy trình deploy và cleanup phải phân biệt xóa container với xóa dữ liệu.

Với local Docker, named volume thường nằm trên host do Docker quản lý. Nếu host bị mất, volume local cũng có thể mất. Đối với production, cần xác định backup và replication ở backend phù hợp.

## 10. Docker bind mount

Bind mount ánh xạ một thư mục cụ thể trên host vào container:

~~~yaml
services:
  app:
    image: example/file-store-app:1.0
    environment:
      APP_DATA_DIR: /var/lib/myapp/data
    volumes:
      - type: bind
        source: ./runtime-data
        target: /var/lib/myapp/data
~~~

Bind mount hữu ích trong development vì có thể quan sát file trực tiếp trên host. Nhưng source path phụ thuộc máy chạy Docker. Trong production, source phải là thư mục đã provision với owner, permission, backup và dung lượng phù hợp.

Một số lưu ý:

- Đường dẫn source tương đối được diễn giải theo working directory của Docker Compose.
- Trên Docker Desktop, host path đi qua lớp chia sẻ filesystem; semantics hiệu năng và locking có thể khác Linux native.
- Container UID/GID phải có quyền ghi vào source.
- Không mount toàn bộ thư mục home hoặc thư mục chứa dữ liệu khác vào ứng dụng.
- Tránh hai ứng dụng không phối hợp cùng sửa một cây dữ liệu.

Bind mount không tự tạo backup. Backup phải do host policy, snapshot agent hoặc công cụ lưu trữ thực hiện.

## 11. Kubernetes PersistentVolume và PersistentVolumeClaim

Trong Kubernetes, Pod tham chiếu PVC; PVC yêu cầu dung lượng và access mode. Một ví dụ đơn giản:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: standard
~~~

Deployment mount claim vào đường dẫn dữ liệu:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: file-store-app
spec:
  replicas: 1
  selector:
    matchLabels:
      app: file-store-app
  template:
    metadata:
      labels:
        app: file-store-app
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: example/file-store-app:1.0
          env:
            - name: APP_DATA_DIR
              value: /var/lib/myapp/data
            - name: APP_STORAGE_ID
              value: orders-prod-v1
          volumeMounts:
            - name: app-data
              mountPath: /var/lib/myapp/data
      volumes:
        - name: app-data
          persistentVolumeClaim:
            claimName: app-data
~~~

Manifest này minh họa cấu trúc. UID/GID, `fsGroup`, StorageClass, capacity và access mode phải khớp với CSI driver và policy của cluster. Một số driver không hỗ trợ `fsGroup` hoặc có cách quản lý permission khác.

PVC tách vòng đời storage khỏi Pod. Khi Pod được tạo lại, Kubernetes có thể mount cùng claim vào Pod mới nếu backend và topology cho phép. Nhưng việc giữ PVC không có nghĩa mọi dữ liệu đã được backup; volume vẫn có thể bị xóa hoặc backend hỏng.

Khi thiết kế vòng đời, kiểm tra cả reclaim policy của PersistentVolume và chính sách giữ claim của StatefulSet. Với reclaim policy `Delete`, xóa PVC có thể khiến PV và storage asset phía dưới bị xóa bởi provisioner. Với `Retain`, PV và dữ liệu thường được giữ lại để operator xử lý/reclaim thủ công. StatefulSet cũng có thể được cấu hình giữ hoặc xóa PVC khi scale down hay xóa StatefulSet; không suy ra hành vi chỉ từ việc Pod bị thay thế. Hãy thử quy trình xóa trong staging và xác nhận volume có còn tồn tại trước khi dùng lệnh cleanup ở production.

## 12. Đừng nhầm `emptyDir` với persistent volume

`emptyDir` tạo thư mục dùng chung cho các container trong cùng Pod:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
containers:
  - name: app
    volumeMounts:
      - name: scratch
        mountPath: /var/tmp/app
~~~

`emptyDir` tồn tại qua việc container bên trong Pod restart, nhưng bị xóa khi Pod bị loại khỏi node. Nếu dùng `emptyDir` cho journal hoặc record chính, dữ liệu có thể biến mất khi reschedule.

`emptyDir.medium: Memory` dùng tmpfs và tiêu thụ memory của node/container theo accounting của Kubernetes. Đây là vùng scratch, không phải persistent disk.

Dùng `emptyDir` cho cache có thể dựng lại, file trung gian của một job, scratch space hoặc dữ liệu trao đổi giữa sidecar và app trong cùng Pod khi vòng đời Pod là đủ. Không dùng nó làm nơi duy nhất giữ dữ liệu cần tồn tại qua Pod replacement.

## 13. Access mode không thay thế concurrency control

Kubernetes PVC có các access mode như `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany` và `ReadWriteOncePod` tùy driver/version. Cần hiểu đúng:

- `ReadWriteOnce` thường giới hạn mount read-write ở một node, không nhất thiết chỉ một Pod.
- `ReadWriteMany` cho phép nhiều node mount read-write nếu backend hỗ trợ.
- `ReadWriteOncePod` giới hạn một Pod sử dụng volume read-write khi CSI driver hỗ trợ.
- Access mode mô tả khả năng mount, không tự khóa từng record hoặc transaction.

Nếu nhiều replica cùng ghi vào một volume, ứng dụng vẫn cần protocol phối hợp writer. `FileLock` có thể không đáng tin trên một số network filesystem hoặc CSI backend. Cần kiểm thử lock semantics và cache coherence đúng driver. Nếu storage engine chỉ hỗ trợ một writer, triển khai một replica active hoặc dùng leader election có fencing token.

Không scale Deployment lên nhiều replica chỉ vì PVC cho phép RWX. Hãy xác định rõ một writer, nhiều writer có khóa, hay append-only partition độc lập.

## 14. StatefulSet và volume theo từng replica

Nếu mỗi replica có dữ liệu riêng, StatefulSet với `volumeClaimTemplates` thường phù hợp hơn một claim dùng chung:

Ví dụ dưới đây giả định đã có headless Service tên `file-worker` cho StatefulSet. Phần manifest tập trung vào claim theo từng ordinal.

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: file-worker
spec:
  serviceName: file-worker
  replicas: 3
  selector:
    matchLabels:
      app: file-worker
  template:
    metadata:
      labels:
        app: file-worker
    spec:
      containers:
        - name: worker
          image: example/file-worker:1.0
          env:
            - name: APP_DATA_DIR
              value: /var/lib/myapp/data
          volumeMounts:
            - name: data
              mountPath: /var/lib/myapp/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: standard
        resources:
          requests:
            storage: 20Gi
~~~

Mỗi ordinal có claim riêng, ví dụ `data-file-worker-0`. Điều này phù hợp khi dữ liệu được partition theo replica và có cơ chế định tuyến/ownership rõ ràng. Nó không tự tạo replication giữa các replica. Nếu Pod 0 mất, dữ liệu của claim 0 vẫn gắn với ordinal đó theo semantics của storage backend; worker khác không thể tự đọc dữ liệu này trừ khi thiết kế cho phép attach/migrate.

Nếu dữ liệu cần được chia sẻ hoặc failover giữa replica, hãy dùng shared backend hoặc replication protocol được thiết kế rõ, thay vì kỳ vọng volume riêng tự đồng bộ.

## 15. Permission, UID/GID và rootless container

Một volume có thể mount thành công nhưng ứng dụng không ghi được vì owner/mode không khớp. Không giải quyết bằng cách chạy container root hoặc chmod `777`.

Kiểm tra UID/GID mà JVM chạy, owner và mode của root/marker/thư mục con/file, `fsGroup` hoặc cơ chế permission của CSI, rootless Docker user namespace mapping, SELinux/AppArmor nếu có, cùng read-only mount và read-only root filesystem.

Ví dụ Java có thể kiểm tra quyền thực tế bằng một probe file sau khi xác minh identity:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StorageWriteProbe {
    static void verifyWritable(Path root) throws IOException {
        Path probe = Files.createTempFile(root, ".write-probe-", ".tmp");
        try {
            Files.writeString(probe, "probe");
        } finally {
            Files.deleteIfExists(probe);
        }
    }
}
~~~

Probe chứng minh process hiện tại có thể tạo, ghi và xóa một file tại thời điểm kiểm tra. Nó không chứng minh dung lượng còn đủ cho dữ liệu tương lai, atomic move được hỗ trợ hoặc dữ liệu được force bền vững.

## 16. Read-only root filesystem và mount writable riêng

Container nên chạy với root filesystem read-only khi có thể. Chỉ mount các đường dẫn cần ghi:

~~~text
/
├── app/                  read-only image
├── etc/app/              read-only config
├── var/lib/myapp/data/   persistent volume
└── tmp/                  tmpfs hoặc ephemeral scratch
~~~

Điều này làm rõ ranh giới dữ liệu và giảm nơi ứng dụng có thể ghi. Các thư mục ghi tạm như `/tmp` cần quota/size limit để tránh lấp đầy node. File persistence không được dùng thư mục scratch làm nơi giữ commit state.

Nếu ứng dụng cần ghi log ra file, hãy quyết định log thuộc ephemeral stream được thu thập bởi runtime hay thuộc persistent volume. Trong container, thường ưu tiên stdout/stderr và log collector thay vì tự giữ log vô hạn trong writable layer.

## 17. Phân tách môi trường dev, test, staging và production

Không dùng chung volume production với development hoặc test. Mỗi môi trường cần storage root, identity, quyền và backup policy riêng:

| Môi trường | Storage phù hợp | Dữ liệu | Quy tắc |
|---|---|---|---|
| Developer local | Bind mount hoặc named volume riêng | Fixture/sandbox | Dễ reset, không chứa dữ liệu thật |
| Unit/integration test | `@TempDir` hoặc temp volume | Dữ liệu sinh theo test | Mỗi test scenario có root riêng |
| CI | Volume ephemeral của runner | Fixture đã seed | Xóa sau job, không dùng làm backup |
| Staging | PVC/bind mount riêng | Bản sao dữ liệu đã ẩn danh | Kiểm thử migration, restore và rollout |
| Production | Backend lưu trữ được quản trị | Dữ liệu thật | ACL, encryption, snapshot, backup và restore drill |

Tách biệt theo namespace hoặc project, storage account, bucket/volume, encryption key và IAM identity. Đừng chỉ đặt tên thư mục `prod` bên trong một volume dùng chung rồi coi đó là ranh giới bảo mật.

Staging nên dùng dữ liệu đã được phép sử dụng và ẩn danh khi cần. Backup production không nên được mount trực tiếp vào developer workstation.

## 18. Cấu hình theo môi trường nhưng giữ cùng hợp đồng ứng dụng

Ứng dụng nên đọc một cấu hình thống nhất:

~~~text
APP_DATA_DIR
APP_STORAGE_ID
APP_STORAGE_MODE
APP_LOCK_TIMEOUT
APP_MAX_RECORD_BYTES
~~~

Giá trị khác nhau theo môi trường, nhưng ý nghĩa không đổi. Ví dụ:

~~~text
Development:
  APP_DATA_DIR=/workspace/runtime/dev-data
  APP_STORAGE_ID=orders-dev-v1

Staging:
  APP_DATA_DIR=/var/lib/myapp/data
  APP_STORAGE_ID=orders-staging-v1

Production:
  APP_DATA_DIR=/var/lib/myapp/data
  APP_STORAGE_ID=orders-prod-region-a-v1
~~~

Không ghi secret hoặc credential của backend vào image. Dùng secret manager hoặc cơ chế secret injection của nền tảng. Nếu storage backend cần key mã hóa, quản lý key lifecycle độc lập với volume và bảo đảm restore có thể truy cập key tương ứng.

Ứng dụng không nên tự suy môi trường từ hostname hoặc đường dẫn. Inject cấu hình rõ ràng và validate lúc startup.

## 19. Bảo vệ trước tình huống mount sai hoặc mất mount

Các guard nên có:

1. `APP_DATA_DIR` bắt buộc, không có fallback.
2. Root phải tồn tại và là directory theo chính sách provision.
3. Storage identity marker phải khớp môi trường.
4. Marker và root không được là symlink nếu policy yêu cầu.
5. Ứng dụng chạy bằng UID/GID không có quyền ghi ra các thư mục khác.
6. Readiness chỉ thành công sau khi root được xác minh và recovery hoàn tất.
7. Alert khi mount biến mất, filesystem read-only hoặc I/O error tăng.

Nếu backend bị detach khi app đang chạy, thao tác I/O có thể treo hoặc lỗi tùy filesystem. Không tự động tạo root mới ở path cũ rồi tiếp tục ghi. Đưa instance vào trạng thái unavailable/read-only và để orchestrator/operator xử lý theo runbook.

Marker không ngăn được mọi lỗi mount. Có thể kết hợp kiểm tra mount source/backend qua công cụ vận hành của host/orchestrator. Java NIO không có API portable để khẳng định một path là PVC cụ thể hoặc một mount point cụ thể.

## 20. Storage identity và tránh mount nhầm môi trường

Một volume nên có identity không trùng lẫn giữa môi trường:

~~~text
.storage-identity
  orders-prod-region-a-v1

.storage-manifest
  formatVersion: 3
  storeId: 7e1b...
  createdAt: 2026-04-12T08:00:00Z
~~~

Identity marker trả lời “đây có phải volume mà cấu hình này mong đợi không?”. Manifest trả lời “store này thuộc schema/generation nào?”. Không gộp hai mục đích thành một giá trị không có version.

Khi restore backup vào staging, cần quyết định giữ store ID gốc hay cấp ID mới. Tránh để staging và production cùng hoạt động ghi trên một store identity hoặc cùng một volume. Việc clone volume cần được ghi nhận như một thao tác lifecycle có chủ đích.

## 21. Rollout, rollback và migration dữ liệu

Thay image không rollback dữ liệu trên persistent volume. Nếu version mới thay đổi format, rollback image cũ có thể không đọc được record đã được migrate.

Dùng chiến lược expand-migrate-contract:

1. **Expand:** phát hành reader hiểu cả format cũ và mới, schema bổ sung tương thích ngược.
2. **Migrate:** chuyển dữ liệu theo batch có checkpoint, backup và idempotency.
3. **Verify:** kiểm tra checksum, count, revision và invariant nghiệp vụ.
4. **Switch:** chuyển writer sang format mới.
5. **Contract:** chỉ xóa hỗ trợ format cũ sau khi rollback window kết thúc.

Nếu migration cần dừng app, readiness phải chờ migration hoàn tất. Nếu migration chạy online, cần lock/lease hoặc protocol version để tránh hai replica cùng migrate.

Không dùng Docker image layer để lưu kết quả migration. Image là artifact bất biến; dữ liệu đã migrate phải nằm trên storage root.

## 22. Backup và snapshot phải nằm ngoài vòng đời container

Backup cần được quản lý bởi nền tảng lưu trữ hoặc quy trình riêng:

- Snapshot volume theo consistency model được hỗ trợ.
- Quiesce application hoặc dùng journal barrier nếu snapshot chỉ crash-consistent.
- Lưu backup ở failure domain khác.
- Giữ manifest, format version, checksum và store identity.
- Mã hóa backup và kiểm soát quyền truy cập.
- Kiểm thử restore định kỳ sang một volume độc lập.
- Đo RPO/RTO thực tế bằng restore drill.

Snapshot của block volume có thể chỉ bảo đảm crash-consistency, không tự đảm bảo application-consistency cho nhiều file. Nếu record, journal và index được cập nhật riêng, cần snapshot barrier hoặc recovery protocol khi restore.

Không coi `docker export`, `docker commit` hoặc image rebuild là backup dữ liệu runtime. Chúng không thay thế snapshot/backup của mounted storage.

## 23. Quan sát và chẩn đoán trong production

Theo dõi cả application và storage:

| Chỉ số | Dấu hiệu cần chú ý |
|---|---|
| Storage root validation failures | Mount thiếu, marker sai hoặc cấu hình nhầm |
| Read/write error rate | Permission, backend unavailable hoặc corruption |
| Free/usable bytes | Volume sắp đầy hoặc quota gần giới hạn |
| Write/force latency | Backend chậm, throttling hoặc queue tăng |
| Lock wait/timeout | Nhiều writer hoặc lock backend bất thường |
| Atomic move failures | Temp/target khác filesystem hoặc provider không hỗ trợ |
| Recovery duration | Journal tồn đọng hoặc shutdown không sạch |
| Backup age và restore test result | Rủi ro mất dữ liệu khi có sự cố |

Log nên ghi storage identity, môi trường, operation ID và mã lỗi, tránh ghi nội dung record hoặc secret. Đường dẫn tuyệt đối có thể chứa thông tin hạ tầng; chỉ log khi policy cho phép.

Readiness nên thất bại nếu storage root không đúng hoặc recovery chưa xong. Liveness không nên thất bại chỉ vì một lỗi I/O thoáng qua nếu restart liên tục có thể làm tình hình tệ hơn. Dùng alert và trạng thái degraded/unavailable phù hợp.

## 24. Runbook khi container mất dữ liệu

Khi người vận hành báo dữ liệu biến mất sau deploy:

1. Xác định container/Pod cũ và mới, thời điểm thay thế.
2. Kiểm tra `APP_DATA_DIR` và mount configuration của cả hai.
3. Kiểm tra storage identity marker và volume/PVC identity.
4. Xác định file được ghi ở writable layer, `emptyDir`, tmpfs hay persistent backend.
5. Kiểm tra PVC/volume còn tồn tại, trạng thái attach và reclaim policy.
6. Kiểm tra backend snapshot/backup gần nhất.
7. Giữ nguyên volume và evidence hiện tại; không xóa hoặc tạo lại claim vội vàng.
8. Restore vào volume staging riêng, verify rồi mới chuyển workload.
9. Ghi nhận nguyên nhân gốc và bổ sung startup guard/alert còn thiếu.

Không tạo một thư mục rỗng cùng pathname rồi cho app chạy lại nếu chưa xác định volume cũ ở đâu. Hành động đó có thể làm mất dấu dữ liệu gốc hoặc khiến app tiếp tục ghi vào nơi sai.

## 25. Ma trận kiểm thử theo loại storage

| Scenario | Writable layer | Named volume/bind mount | PVC/backend mục tiêu |
|---|---|---|---|
| Ghi rồi restart process | Dữ liệu có thể còn | Còn | Còn |
| Remove/create container | Mất | Còn nếu volume giữ lại | Không phụ thuộc Pod |
| Bỏ mount nhưng giữ mountpoint | Có thể ghi nhầm vào layer | Không áp dụng | Có thể ghi nhầm nếu root fallback |
| Khởi động khi marker bị thiếu/sai | Startup phải fail | Startup phải fail | Startup phải fail |
| Atomic move trong cùng root | Theo filesystem layer | Theo backend mount | Theo CSI/backend |
| Atomic move từ `/tmp` sang data | Có thể khác filesystem | Có thể khác filesystem | Có thể khác filesystem |
| Hai process cùng ghi | Cần lock trong cùng container/node | Tùy host/backend | Tùy CSI/backend |
| Node bị thay thế | Không đảm bảo | Bind/local volume có thể mất | Tùy backend và topology |
| Backup/restore | Không phải cơ chế backup | Phải cấu hình riêng | Phải cấu hình snapshot/backup riêng |

Test cần chạy trên môi trường tương tự production. Một test trên tmpfs hoặc filesystem laptop không chứng minh behavior của NFS, SMB hay CSI volume.

Một test triển khai quan trọng là tháo mount trong môi trường test nhưng giữ nguyên thư mục mount point trong image. Xác nhận ứng dụng fail startup vì thiếu identity marker và không tạo record trong writable layer. Sau đó gắn đúng volume và xác nhận ứng dụng mở được store có identity mong đợi.

## 26. Checklist trước khi deploy

- Image chỉ chứa code và cấu hình mặc định; dữ liệu runtime ở mounted storage.
- `APP_DATA_DIR` bắt buộc và được inject rõ theo môi trường.
- Không fallback sang thư mục local khi mount không hợp lệ.
- Storage root có identity marker được provision trước.
- Readiness chờ root validation và recovery hoàn tất.
- Root filesystem có thể read-only; chỉ mount điểm cần ghi.
- Temp file được tạo cùng filesystem với target.
- Atomic move, force và file lock đã được kiểm chứng trên backend.
- UID/GID, permission, fsGroup và security policy phù hợp.
- Không nhầm `emptyDir`/tmpfs với persistent volume.
- Access mode và số writer khớp protocol concurrency.
- Mỗi môi trường có volume, identity và backup policy riêng.
- PVC reclaim policy và quy trình xóa volume đã được xác nhận.
- Migration tương thích với rollback window.
- Backup ở failure domain phù hợp và restore drill đã chạy.
- Có metric cho capacity, latency, I/O errors, lock và recovery.

## Kết luận

Writable layer thuộc vòng đời container và chỉ nên giữ dữ liệu tạm có thể tái tạo. Dữ liệu file cần tồn tại qua container replacement phải nằm trên mounted storage có vòng đời và durability contract được quản lý riêng. Docker named volume, bind mount, Kubernetes PVC, `emptyDir` và tmpfs có semantics khác nhau; tên gọi volume không thay thế việc kiểm tra backend. Cấu hình storage root rõ ràng, xác minh identity marker trước startup, không fallback khi mount thiếu và tạo temp file cùng filesystem với target. Sau đó kiểm thử atomic move, lock, force, backup và restore trên đúng backend triển khai. Khi đường dẫn, mount identity và vòng đời volume được quản lý như một phần của deployment contract, ứng dụng sẽ tránh được tình trạng ghi thành công vào nơi dữ liệu sẽ biến mất khi container bị thay thế.
