# Tách dữ liệu bền vững khỏi thư mục cài đặt ứng dụng

Một ứng dụng Java có thể được đóng gói thành JAR, WAR, thư mục release hoặc container image. Các artifact này thường được thay thế khi nâng cấp, rollback hoặc triển khai lại. Dữ liệu nghiệp vụ cần tồn tại qua những lần thay đổi đó. Nếu đặt file dữ liệu bên trong thư mục cài đặt, một thao tác deploy có thể vô tình xóa, ghi đè hoặc làm mất quyền truy cập vào dữ liệu.

Nguyên tắc triển khai là **tách vòng đời ứng dụng khỏi vòng đời dữ liệu**. Thư mục cài đặt chứa mã và thư viện của một phiên bản ứng dụng; data root chứa record, journal, index, snapshot và metadata cần tồn tại qua nhiều phiên bản. Cấu hình chỉ rõ vị trí data root. Khi khởi động, ứng dụng xác minh đúng volume, đúng môi trường và đúng quyền truy cập trước khi mở kho dữ liệu.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Trong chương **Triển khai đa môi trường**, nội dung tập trung vào cách tách dữ liệu bền vững khỏi thư mục cài đặt ứng dụng, giữ dữ liệu qua deploy/rollback, cô lập dev/staging/production và bảo đảm storage root được gắn đúng trong môi trường chạy.

## 1. Vì sao không lưu dữ liệu bên trong thư mục cài đặt?

Một thư mục release thường có vòng đời ngắn:

~~~text
/opt/acme/releases/1.4.0/
/opt/acme/releases/1.5.0/
/opt/acme/current -> releases/1.5.0/
~~~

Khi phát hành phiên bản mới, pipeline có thể:
- Giải nén artifact vào thư mục release mới.
- Thay symlink current.
- Xóa release cũ.
- Thay container image.
- Tạo lại máy ảo hoặc container.
- Khôi phục thư mục cài đặt từ image chuẩn.

Nếu dữ liệu nằm ở releases/1.4.0/data, khi xóa release cũ dữ liệu có thể mất. Nếu dữ liệu nằm dưới thư mục cài đặt đang được thay thế, quá trình deploy có thể ghi đè file hoặc thay đổi ACL.

Các rủi ro cụ thể:
- Deploy xóa thư mục chứa dữ liệu.
- Rollback đưa code cũ lên nhưng dữ liệu đã bị thay đổi hoặc di chuyển không tương thích.
- Container được tạo lại làm mất filesystem layer ghi tạm.
- Artifact được cài read-only nhưng ứng dụng cần ghi file bên trong.
- Hai phiên bản cùng ghi vào một thư mục release trong lúc rolling deployment.
- Quyền của thư mục thay đổi theo user cài đặt ứng dụng.
- Backup pipeline vô tình sao chép cả binary lẫn dữ liệu nhạy cảm.
- CI/CD artifact chứa dữ liệu môi trường cũ.

Tách data root giúp deploy artifact độc lập, giảm nguy cơ xóa nhầm và cho phép áp dụng permission, backup, quota và retention riêng cho dữ liệu.

## 2. Phân biệt application home, data root, config root và log root

Không nên gom mọi thứ vào một thư mục duy nhất. Các loại nội dung có vòng đời và quyền truy cập khác nhau:

| Vị trí | Nội dung | Vòng đời |
|---|---|---|
| Application home | JAR, thư viện, script, static assets | Theo phiên bản release |
| Data root | Record, journal, index, snapshot, metadata | Qua nhiều lần deploy |
| Config root | File cấu hình môi trường, policy | Theo cấu hình triển khai |
| Log root | Log ứng dụng và audit log | Theo retention logging |
| Backup root | Backup generation và manifest | Theo backup retention |
| Temp/staging root | File tạm, artifact chưa publish | Theo transaction/job |

Một layout Linux có thể là:

~~~text
/opt/acme/
  releases/
    1.4.0/
      app.jar
    1.5.0/
      app.jar
  current -> releases/1.5.0/

/etc/acme/
  application.properties

/var/lib/acme/
  data/
    records/
    journal/
    index/
    snapshots/
    metadata/

/var/log/acme/
  application.log
  audit/

/var/backups/acme/
  backup-generations/
~~~

/opt chứa artifact ứng dụng; /var/lib chứa state bền vững; /etc chứa cấu hình; /var/log chứa log. Backup nên nằm trên storage hoặc failure domain riêng nếu mục tiêu là phục hồi khi data volume nguồn hỏng.

Không bắt buộc mọi hệ thống phải dùng đúng các đường dẫn trên. Hãy tuân thủ convention của hệ điều hành, nền tảng triển khai và chính sách tổ chức, nhưng giữ nguyên nguyên tắc tách vòng đời.

## 3. Vị trí dữ liệu trên các hệ điều hành

Ví dụ vị trí thường dùng:

| Nền tảng | Application | Dữ liệu bền vững của service |
|---|---|---|
| Linux server | /opt/acme/releases/version | /var/lib/acme/data |
| Windows Server | C:\Program Files\Acme | C:\ProgramData\Acme\Data |
| macOS service | /Applications/Acme hoặc vị trí package | /Library/Application Support/Acme/Data |
| Container | Image filesystem | Volume mount như /var/lib/acme/data |
| Kubernetes | Container image | PersistentVolumeClaim mount vào data root |

Đối với daemon/service, tránh mặc định lưu dữ liệu trong home directory của user đăng nhập. Service account có thể không có home ổn định; home có thể bị xóa khi tài khoản được tạo lại hoặc khác nhau giữa máy.

Không dùng thư mục tạm như java.io.tmpdir cho dữ liệu cần tồn tại sau restart. Temp phù hợp với staging có cleanup protocol, không phải nơi giữ authoritative store.

## 4. Cấu trúc thư mục dữ liệu độc lập

Một data root nên có cấu trúc được ứng dụng quản lý:

~~~text
/var/lib/acme/data/
  .store-environment
  store.meta
  generations/
    g000104/
      records.dat
      index.dat
      manifest
  journal/
    active.log
    sealed/
  staging/
  quarantine/
~~~

Ví dụ nội dung metadata được provision ban đầu:

~~~properties
storeId=prod-store-01
formatVersion=4
currentGeneration=104
~~~

File .store-environment chứa một giá trị như production. Hai marker này cần được tạo bởi provisioning process có thẩm quyền và được bảo vệ khỏi thay đổi tùy tiện. Ứng dụng chỉ xác minh chúng khi startup; thay store ID phải là một quy trình migration/cutover có kiểm soát.

Ý nghĩa:
- .store-environment: marker xác nhận volume được provision cho môi trường nào.
- store.meta: store ID, format version, generation và metadata vận hành.
- generations: dữ liệu đã commit theo generation.
- journal: log cần cho recovery.
- staging: file tạm và artifact chưa publish.
- quarantine: dữ liệu lỗi được cách ly để điều tra.

Marker môi trường giúp phát hiện cấu hình trỏ nhầm volume. Ví dụ, production không nên khởi động trên thư mục staging hoặc thư mục mới rỗng chỉ vì mount production bị thiếu.

Không tự tạo marker production nếu marker bị thiếu. Việc bootstrap một store mới phải là thao tác provisioning có chủ đích, xác nhận đúng môi trường và có audit.

## 5. Cấu hình data root tường minh

Vị trí dữ liệu nên được truyền qua cấu hình triển khai, chẳng hạn biến môi trường APP_DATA_DIR:

~~~text
Development: /srv/acme/dev/data
Staging:     /srv/acme/staging/data
Production:  /var/lib/acme/data
~~~

Trong Windows service, giá trị có thể là:

~~~text
APP_DATA_DIR=C:\ProgramData\Acme\Data
~~~

Có thể cấu hình thêm APP_ENV để xác định môi trường, APP_STORE_ID để xác định store mong đợi và APP_INSTALL_DIR để kiểm tra data root không nằm bên trong application home.

Không hardcode đường dẫn production vào source code. Không suy ra data root từ:
- System.getProperty("user.dir").
- Thư mục chứa JAR.
- Code source location.
- Current working directory của service manager.
- Thư mục tạm.
- Home directory không ổn định.

user.dir phụ thuộc cách process được khởi chạy. Chạy từ IDE, systemd, Windows Service hoặc container có thể cho kết quả khác nhau.

Cấu hình nên được kiểm tra lúc startup và ghi lại vị trí canonical vào log vận hành ở mức phù hợp. Tránh ghi path có thể tiết lộ thông tin nhạy cảm cho log công khai.

## 6. Cô lập dữ liệu giữa development, staging và production

Mỗi môi trường cần data root riêng:

| Môi trường | Data root | Mục tiêu |
|---|---|---|
| Development | Volume hoặc thư mục local riêng | Dễ reset, dùng dữ liệu giả lập |
| Test/CI | Thư mục tạm hoặc volume test riêng | Tạo/xóa tự động, không chứa dữ liệu production |
| Staging | Volume staging riêng | Kiểm thử migration và rollout |
| Production | Volume production riêng | Bền vững, backup và kiểm soát quyền |

Không cho staging dùng chung production data root chỉ để có dữ liệu kiểm thử. Điều đó có thể làm staging ghi đè dữ liệu thật, thay đổi schema hoặc phát sinh cleanup trên production.

Nếu cần dữ liệu gần production, dùng bản sao đã được phê duyệt, giảm thiểu hoặc ẩn danh theo policy. Không copy trực tiếp dữ liệu nhạy cảm sang môi trường có quyền truy cập thấp hơn.

Ngoài đường dẫn, cần tách:
- Service account.
- File permissions/ACL.
- Backup destination và encryption key.
- Credentials.
- Monitoring labels và alert routing.
- Retention và cleanup policy.
- Network access tới storage.

## 7. Triển khai nhiều instance và nhiều node

Một thư mục local trên mỗi node không tự động trở thành một kho dữ liệu dùng chung.

Có hai mô hình:

**Mỗi node có data root riêng**

~~~text
Node A -> /var/lib/acme/data-A
Node B -> /var/lib/acme/data-B
~~~

Mỗi node lưu dữ liệu riêng. Mô hình này phù hợp khi dữ liệu được partition theo node hoặc ứng dụng có cơ chế replication riêng.

**Nhiều node cùng truy cập shared storage**

~~~text
Node A ----+
           |
           +---- Shared filesystem / volume
           |
Node B ----+
~~~

Mô hình này chỉ an toàn nếu filesystem cung cấp semantics phù hợp cho concurrent access, locking, atomic rename, cache coherence và durability. FileLock trên local filesystem không tự chứng minh khóa hoạt động đúng trên NFS, SMB hoặc storage gateway.

Trước khi cho nhiều node cùng ghi:
- Xác minh semantics của filesystem và mount options.
- Kiểm thử FileLock từ nhiều host.
- Kiểm thử atomic move và visibility giữa node.
- Kiểm tra cache coherence.
- Xác định single-writer hoặc distributed coordination protocol.
- Có quy trình fencing khi node mất kết nối nhưng vẫn giữ quyền ghi.

Nếu storage không bảo đảm semantics cần thiết, chọn một writer duy nhất hoặc dùng storage engine có hỗ trợ transaction và coordination phù hợp. Không đặt nhiều process ghi chung file chỉ vì chúng nhìn thấy cùng đường dẫn mount.

## 8. Container và persistent volume

Filesystem layer của container thường gắn với vòng đời container. Khi container bị thay thế, dữ liệu ghi trong writable layer có thể mất.

Dùng volume mount rõ ràng:

~~~yaml
services:
  acme:
    image: registry.example/acme:1.5.0
    environment:
      APP_DATA_DIR: /var/lib/acme/data
    volumes:
      - acme-data:/var/lib/acme/data

volumes:
  acme-data:
~~~

Named volume giúp dữ liệu sống qua việc tạo lại container trên cùng môi trường Docker, nhưng không tự tạo backup độc lập hoặc bảo đảm offsite. Cần xác định nơi volume được lưu, cách snapshot và cách restore.

Trong Kubernetes, dùng PersistentVolumeClaim thay vì emptyDir cho authoritative data. emptyDir phù hợp cache hoặc staging có thể tái tạo. Cần kiểm tra:
- PVC đã Bound trước khi pod phục vụ traffic.
- Volume mount đúng path.
- securityContext và UID/GID khớp quyền filesystem.
- StorageClass và reclaim policy phù hợp.
- Backup của volume có thể restore sang cluster hoặc namespace cần thiết.
- Pod không khởi động với thư mục container rỗng khi PVC mount thất bại.

Không coi việc pod ở trạng thái Running là bằng chứng data volume đã được gắn đúng.

## 9. Java: đọc APP_DATA_DIR và xác minh storage root

Ứng dụng nên nhận data root từ cấu hình và kiểm tra trước khi mở repository.

Ví dụ dưới đây dùng Java 11 trở lên:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StorageRoot {
    static Path load() throws IOException {
        String configured = System.getenv("APP_DATA_DIR");
        if (configured == null || configured.isBlank()) {
            throw new IllegalStateException("Thiếu APP_DATA_DIR");
        }

        Path root = Path.of(configured);
        if (!root.isAbsolute()) {
            throw new IllegalStateException("APP_DATA_DIR phải là absolute path");
        }

        root = root.normalize();

        if (Files.isSymbolicLink(root)) {
            throw new IOException("Storage root không được là symbolic link");
        }
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root không tồn tại hoặc không phải directory");
        }

        Path realRoot = root.toRealPath();
        if (!Files.isDirectory(realRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Canonical storage root không hợp lệ");
        }

        String installValue = System.getenv("APP_INSTALL_DIR");
        if (installValue != null && !installValue.isBlank()) {
            Path install = Path.of(installValue);
            if (!install.isAbsolute()) {
                throw new IllegalStateException("APP_INSTALL_DIR phải là absolute path");
            }
            Path realInstall = install.toRealPath();
            if (realRoot.startsWith(realInstall)) {
                throw new IOException("Data root không được nằm trong application home");
            }
        }

        verifyEnvironmentMarker(realRoot);
        verifyStoreIdentity(realRoot);

        Path probe = null;
        try {
            probe = Files.createTempFile(realRoot, ".write-probe-", ".tmp");
        } finally {
            if (probe != null) {
                Files.deleteIfExists(probe);
            }
        }

        FileStore store = Files.getFileStore(realRoot);
        if (store.getUsableSpace() <= 0) {
            throw new IOException("Storage root không còn usable space");
        }

        return realRoot;
    }

    private static void verifyEnvironmentMarker(Path root)
            throws IOException {
        Path marker = root.resolve(".store-environment");
        if (Files.isSymbolicLink(marker)
                || !Files.isRegularFile(marker, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Thiếu marker môi trường của storage");
        }

        String actual = Files.readString(marker, StandardCharsets.UTF_8).trim();
        String expected = System.getenv("APP_ENV");
        if (expected == null || !expected.equals(actual)) {
            throw new IOException("Storage root thuộc môi trường khác");
        }
    }

    private static void verifyStoreIdentity(Path root) throws IOException {
        Path metadata = root.resolve("store.meta");
        if (Files.isSymbolicLink(metadata)
                || !Files.isRegularFile(metadata, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Thiếu store metadata");
        }

        java.util.Properties properties = new java.util.Properties();
        try (java.io.InputStream in = Files.newInputStream(metadata)) {
            properties.load(in);
        }

        String actual = properties.getProperty("storeId");
        String expected = System.getenv("APP_STORE_ID");
        if (expected == null || !expected.equals(actual)) {
            throw new IOException("Store ID không khớp cấu hình triển khai");
        }
    }
}
~~~

Đây là ví dụ kiểm tra tối thiểu:
- APP_DATA_DIR phải là absolute path.
- Root phải tồn tại và là directory.
- Root cuối không được là symbolic link theo policy ví dụ.
- Marker phải khớp APP_ENV.
- Store ID trong store.meta phải khớp APP_STORE_ID.
- Nếu APP_INSTALL_DIR được cấu hình, data root phải nằm ngoài application home.
- Service account phải tạo được file probe.
- FileStore phải có usable space.

Trong production, provisioning tạo directory và marker trước khi start service. Không để ứng dụng tự tạo data root mới nếu volume hoặc marker bị thiếu. Nếu cần hỗ trợ bootstrap local/dev, bật bằng một cấu hình riêng chỉ dành cho môi trường đó.

Kiểm tra symbolic link ở root cuối không tự phát hiện mọi junction, reparse point hoặc symlink ở các thành phần cha. Nếu policy yêu cầu cấm chúng, cần xác minh toàn bộ path theo nền tảng và bảo vệ quyền sửa parent directory.

## 10. Không dùng createDirectories để che lỗi mount

Một lỗi triển khai nguy hiểm là ứng dụng gọi:

~~~java
Files.createDirectories(Path.of("/var/lib/acme/data"));
~~~

Nếu volume đáng lẽ phải mount vào /var/lib/acme nhưng mount bị thiếu, lệnh trên có thể tạo thư mục trên filesystem gốc của container hoặc máy chủ. Ứng dụng sau đó ghi dữ liệu vào nơi tạm thời; lần restart hoặc khi mount được khôi phục, dữ liệu vừa ghi có thể bị che khuất.

Quy trình production nên:
1. Provision mount/volume trước khi start service.
2. Xác minh mount source, filesystem và capacity bằng công cụ triển khai/OS.
3. Xác minh marker và store ID.
4. Xác minh owner/ACL và khả năng ghi.
5. Chỉ sau đó mới khởi tạo repository.

Java Files.getFileStore cung cấp thông tin filesystem nhưng không đủ để chứng minh đúng volume mong muốn. Cần đối chiếu mount identity từ orchestrator hoặc OS, và marker do provisioning quản lý.

## 11. Quyền truy cập cho service account

Service nên chạy dưới một identity riêng, không dùng tài khoản administrator/root nếu không cần.

Ví dụ Linux:
- Data root thuộc service account acme.
- Directory có quyền truy cập chỉ cho service account và nhóm vận hành được phép.
- File dữ liệu không readable bởi mọi user.
- Backup agent có quyền đọc cần thiết nhưng không mặc định có quyền sửa/xóa primary.
- Release directory read-only đối với process runtime.

Ví dụ Windows:
- Chạy dưới virtual service account hoặc managed service identity phù hợp.
- NTFS ACL cấp Modify cho data root với service identity.
- Không cấp quyền ghi vào Program Files nếu không cần.
- Backup identity có quyền riêng theo policy.
- Hạn chế quyền thay đổi ACL và xóa thư mục gốc.

Quyền trên thư mục và file cần được kiểm tra riêng. Trên POSIX, quyền execute trên directory cần để traverse; quyền write trên directory ảnh hưởng tạo/xóa entry. Trên Windows, ACL inheritance và quyền Delete/Delete Child có thể tạo hành vi khác với việc chỉ kiểm tra file writable.

## 12. Tách quyền ghi dữ liệu và quyền triển khai

Pipeline deploy thường có quyền thay release artifact, nhưng không nên mặc định có quyền xóa data root.

Có thể phân tách:
- Deployment identity: cập nhật /opt/acme/releases, không xóa /var/lib/acme/data.
- Runtime service identity: đọc/ghi data root, không sửa release artifact.
- Backup identity: đọc/copy dữ liệu theo protocol, ghi vào backup vault.
- Storage administrator: quản lý volume, quota, snapshot và ACL.
- Operator: xem metrics và thực hiện runbook theo quyền được cấp.

Tách quyền giảm khả năng một lỗi trong deploy script hoặc credential CI/CD làm mất dữ liệu production.

Không dùng rm -rf hoặc cleanup glob trên một parent directory bao gồm cả release và data. Cleanup release cần target chính xác theo version và phải kiểm tra path trước khi xóa.

## 13. Deploy artifact bất biến và release directory riêng

Mỗi phiên bản nên được cài vào một thư mục release mới:

~~~text
/opt/acme/releases/1.5.0/app.jar
/opt/acme/releases/1.6.0/app.jar
/opt/acme/current -> releases/1.6.0
/var/lib/acme/data -> giữ nguyên
~~~

Quy trình:
1. Tạo release directory mới.
2. Copy artifact và dependency.
3. Kiểm tra checksum/signature của artifact.
4. Cấu hình service trỏ vào release mới.
5. Chạy startup validation với data root hiện tại.
6. Thực hiện health check.
7. Chuyển traffic hoặc thay current pointer.
8. Giữ release trước trong thời gian rollback.
9. Chỉ xóa release cũ khi không còn process dùng nó.

Không chỉnh sửa JAR hoặc release đang chạy tại chỗ. Deploy bất biến giúp rollback code rõ ràng và giảm rủi ro file bị thay giữa lúc process đang đọc.

## 14. Nâng cấp format dữ liệu cần quy trình riêng

Tách data root khỏi application directory không có nghĩa format dữ liệu có thể thay đổi tùy ý.

Khi phiên bản mới cần schema hoặc file format mới:
- Xác định reader cũ có đọc được format mới không.
- Xác định writer mới có tạo bytes mà code cũ không đọc được không.
- Chụp backup/snapshot hợp lệ trước migration.
- Dùng migration ID và journal để recovery.
- Kiểm tra dung lượng staging cho dữ liệu chuyển đổi.
- Chạy validation trước khi publish generation mới.
- Ghi format version trong manifest/store metadata.
- Không cho hai phiên bản không tương thích cùng ghi vào data root.

Với migration lớn, có thể tạo generation mới trong staging, verify, rồi chuyển pointer hiện hành theo commit protocol. Giữ generation cũ tới khi rollback window kết thúc và backup mới được xác minh.

## 15. Rolling deployment và blue/green

Trong rolling deployment, phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian. Nếu cả hai cùng ghi một data root, cần bảo đảm:
- Format tương thích đọc/ghi giữa hai phiên bản.
- Lock và concurrency protocol tương thích.
- Không có migration độc quyền chạy đồng thời.
- Version check và transaction semantics không thay đổi bất ngờ.
- Background job không chạy trùng ở cả hai phiên bản.

Một chiến lược expand/contract thường an toàn hơn:
1. Expand: thêm field hoặc cấu trúc mới mà reader cũ vẫn bỏ qua/đọc được.
2. Deploy code mới có khả năng đọc cả format cũ và mới.
3. Migrate dữ liệu theo batch có checkpoint.
4. Chuyển writer sang format mới sau khi mọi instance tương thích.
5. Contract: chỉ loại bỏ format cũ sau rollback window và khi không còn reader cũ.

Nếu không thể duy trì tương thích, dùng maintenance window hoặc blue/green với một writer duy nhất và cutover có kiểm soát. Không cho hai release cùng sửa store theo hai format không tương thích.

## 16. Rollback ứng dụng không đồng nghĩa rollback dữ liệu

Có thể rollback binary về phiên bản cũ nhưng data format đã được nâng cấp. Nếu reader cũ không hiểu format mới, service sẽ không khởi động hoặc đọc sai dữ liệu.

Trước deploy cần có compatibility matrix:

| Binary | Đọc format cũ | Đọc format mới | Ghi format mới |
|---|---|---|---|
| Release A | Có | Không | Không |
| Release B | Có | Có | Có |
| Release C | Có | Có | Có |

Ví dụ, sau khi B ghi format mới, rollback về A không an toàn. Có thể cần:
- Giữ B/C tương thích ngược với format cũ.
- Chỉ bật write format mới sau khi rollback window kết thúc.
- Có migration ngược đã kiểm thử.
- Restore backup vào data root mới.
- Roll forward bằng bản sửa lỗi thay vì rollback binary.

Không chạy migration phá hủy ngay trong bước startup nếu chưa có backup và kế hoạch rollback.

## 17. Backup độc lập với application release và data root

Backup không nên nằm dưới thư mục release và cũng không nên chỉ là một thư mục con trên cùng volume mà không có failure isolation.

Cần xác định:
- Backup destination khác failure domain.
- Backup identity tách khỏi runtime identity.
- Manifest có store ID, environment, generation và format version.
- Digest xác minh artifact.
- Encryption key có thể phục hồi trong disaster recovery.
- Retention không bị deploy cleanup xóa.
- Restore có thể vào data root mới mà không ghi đè nguồn.
- Deletion ledger hoặc tombstone được replay nếu backup cũ.

Không backup thư mục cài đặt thay cho backup dữ liệu. Artifact có thể tải lại từ registry/repository; data store cần backup theo consistency protocol của ứng dụng.

## 18. Di chuyển data root sang volume mới

Khi chuyển storage, không chỉ copy file rồi đổi biến môi trường. Cần một cutover có thể kiểm chứng.

Quy trình tham khảo:
1. Kiểm tra capacity và filesystem semantics của volume mới.
2. Tạo data root với owner/ACL đúng.
3. Tạm dừng writer hoặc chốt generation bất biến.
4. Copy dữ liệu đã commit, journal và metadata cần thiết.
5. Copy manifest và store identity.
6. Xác minh size, digest và file count.
7. Chạy recovery/validation trên bản sao trong staging.
8. Chuyển cấu hình APP_DATA_DIR.
9. Start một writer duy nhất và kiểm tra health.
10. Giữ volume cũ read-only trong rollback window.
11. Chỉ retire volume cũ sau khi backup và restore test đạt.

Không cho cả volume cũ và mới cùng nhận write sau cutover trừ khi có replication protocol được thiết kế. Nếu hai bản độc lập cùng thay đổi, việc hợp nhất có thể không xác định.

## 19. Container image và data volume có phiên bản độc lập

Image version và data format version là hai trục khác nhau:

~~~text
Image release:       acme:1.6.0
Data format version: 4
Store generation:    105
Environment:         production
Volume identity:     prod-store-01
~~~

Tag image thay đổi không được tự động tạo store mới. Thay volume không được âm thầm gắn dữ liệu staging vào production. Nên log các định danh này lúc startup và đưa vào health/diagnostic endpoint có kiểm soát.

Không dùng tên container hoặc pod làm store identity bền vững vì chúng có thể thay đổi sau reschedule.

## 20. Kiểm tra startup trước khi phục vụ traffic

Một startup check tốt xác minh:
- APP_DATA_DIR được cấu hình.
- Đường dẫn là absolute và đúng policy.
- Root tồn tại, đúng mount và đúng environment marker.
- Store ID khớp cấu hình hoặc inventory triển khai.
- Service identity có quyền đọc/ghi cần thiết.
- FileStore còn headroom.
- Manifest và generation hiện hành hợp lệ.
- Format version được hỗ trợ.
- Recovery cần thiết đã hoàn tất.
- Lock protocol có thể khởi tạo.
- Không có migration dang dở chưa được xử lý.

Nếu một điều kiện bắt buộc không đạt, fail startup và phát cảnh báo. Không fallback sang thư mục local, thư mục cài đặt hoặc temp vì điều đó tạo ra một kho dữ liệu thứ hai không được backup.

## 21. Health check và readiness khác nhau

**Liveness** trả lời process còn hoạt động hay không. Nó không nên chạy full disk scan hoặc restore check mỗi lần probe.

**Readiness** trả lời instance có thể nhận request nghiệp vụ hay không. Readiness nên fail nếu:
- Data root chưa mount.
- Store marker sai môi trường.
- Recovery chưa hoàn tất.
- Store format không được hỗ trợ.
- Lock hoặc storage access không đáp ứng điều kiện bắt buộc.

**Startup probe** có thể cho phép thời gian recovery dài hơn trước khi readiness/liveness bắt đầu áp dụng đầy đủ.

Không dùng một endpoint /health duy nhất để trộn liveness, readiness và dependency status nếu orchestrator cần hành động khác nhau.

## 22. Java: giữ cấu hình path ngoài code

Một factory có thể nhận cấu hình đã validate:

~~~java
record StorageConfig(
    Path dataRoot,
    String environment,
    String storeId,
    boolean readOnly
) {}

final class StorageConfigLoader {
    static StorageConfig load() {
        String rootValue = requireEnv("APP_DATA_DIR");
        String environment = requireEnv("APP_ENV");
        String storeId = requireEnv("APP_STORE_ID");

        Path root = Path.of(rootValue);
        if (!root.isAbsolute()) {
            throw new IllegalArgumentException("APP_DATA_DIR phải tuyệt đối");
        }

        return new StorageConfig(
            root.normalize(),
            environment,
            storeId,
            Boolean.parseBoolean(
                System.getenv().getOrDefault("APP_DATA_READ_ONLY", "false")
            )
        );
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Thiếu cấu hình " + key);
        }
        return value;
    }
}
~~~

Ví dụ dùng record nên cần Java 16 trở lên. Với Java 11, thay record bằng lớp bất biến. Loader chỉ đọc cấu hình; việc xác minh root, marker, permissions, FileStore và store metadata thuộc bước startup validation trước khi khởi tạo repository.

Không đưa secret vào StorageConfig nếu không cần. Credential và encryption key nên lấy từ secret manager hoặc cơ chế bảo mật riêng.

## 23. Cấu hình read-only cho tác vụ chỉ đọc

Một số job chỉ cần đọc store để export hoặc kiểm tra. Có thể dùng read-only mode nếu adapter thực sự không mở writer hoặc tạo file phụ.

Cần phân biệt:
- Filesystem được mount read-only.
- Adapter được cấu hình read-only.
- Repository API không cung cấp method ghi.
- Background component có thể vẫn ghi checkpoint hoặc cache.

Chỉ đặt một boolean readOnly=true không đủ nếu code vẫn tạo temp, lock file hoặc journal. Contract read-only phải được kiểm thử trên filesystem mount read-only và với mọi thành phần khởi tạo.

## 24. Tránh xung đột giữa nhiều môi trường và nhiều release

Các lỗi thường gặp:
- Dev và staging dùng chung APP_DATA_DIR.
- Release mới tự tạo data root nếu volume không mount.
- Hai pod cùng ghi một local volume không có coordination.
- Rolling deployment chạy migration hai lần.
- Backup được ghi dưới release directory và bị cleanup.
- Runtime user không có quyền trên volume mới.
- Container chạy UID khác sau khi image được cập nhật.
- Rollback binary không đọc được format đã migrate.
- Symlink current thay đổi trong khi code đang resolve đường dẫn tương đối.
- Volume cũ được xóa trước khi restore test hoàn tất.

Có thể ngăn nhiều lỗi bằng store marker, store ID, environment ID, permission check, startup readiness và deploy preflight.

## 25. Runbook khi ứng dụng báo không tìm thấy data root

Không tự tạo thư mục thay thế. Kiểm tra theo thứ tự:
1. Giá trị APP_DATA_DIR thực tế của process.
2. Volume/PVC có được mount không.
3. Mount source có đúng environment và store ID không.
4. Marker có tồn tại và đúng giá trị không.
5. Service account có quyền traverse/read/write không.
6. Filesystem còn usable space và quota không.
7. Có symlink/junction hoặc path canonical khác dự kiến không.
8. Có migration hoặc maintenance đang giữ volume không.
9. Backup gần nhất và restore procedure có sẵn không.

Sau khi xác minh volume đúng, khôi phục mount hoặc ACL rồi restart theo runbook. Không copy một store trống vào vị trí production để làm health check pass.

## 26. Checklist triển khai

**Tách đường dẫn**
- Application home chỉ chứa artifact theo release.
- Data root nằm ngoài application home.
- Config, log, temp và backup có vòng đời riêng.
- APP_DATA_DIR là absolute path được cấu hình rõ.
- Không suy data root từ user.dir hoặc thư mục JAR.

**Cô lập môi trường**
- Dev, test, staging và production dùng store riêng.
- Mỗi store có environment marker và store ID.
- Service account và ACL tách theo môi trường.
- Không copy dữ liệu production sang staging nếu chưa được phê duyệt và xử lý phù hợp.

**Volume và quyền**
- Volume được provision trước khi start.
- Mount source được xác minh.
- Service account có quyền tối thiểu.
- App install directory không writable bởi runtime.
- Headroom đủ cho journal, atomic replace, compaction và recovery.

**Deploy và migration**
- Release directory bất biến theo version.
- Deploy không xóa data root.
- Format compatibility được kiểm tra trước rollout.
- Migration có backup, journal/checkpoint và rollback plan.
- Rolling deployment không chạy hai writer không tương thích.

**Recovery**
- Backup độc lập với release và primary volume.
- Restore vào data root mới được kiểm thử.
- Readiness chỉ pass sau startup validation và recovery.
- Thiếu mount/marker phải fail closed, không fallback sang thư mục khác.

## 27. Những nguyên tắc cần giữ trong mã nguồn

- Đọc data root từ cấu hình triển khai tường minh.
- Chỉ lưu dữ liệu bền vững ngoài thư mục cài đặt và image layer.
- Không dùng current working directory hoặc temp directory làm authoritative store.
- Phân biệt application, data, config, log và backup root.
- Cô lập store theo môi trường bằng volume, identity, ACL và marker.
- Xác minh đúng mount và store identity trước khi mở repository.
- Không tự bootstrap production store khi marker hoặc volume bị thiếu.
- Chạy runtime bằng service account tối thiểu.
- Giữ release artifact bất biến và read-only.
- Quản lý data format version độc lập với image version.
- Kiểm tra compatibility trước rolling deployment và rollback.
- Không cho nhiều node ghi chung file nếu lock/atomic semantics chưa được xác minh.
- Backup data theo consistency protocol, không chỉ copy application directory.
- Đưa storage validation vào startup/readiness.
- Giữ volume cũ read-only trong migration/cutover window.
- Chỉ retire dữ liệu cũ sau khi backup và restore được xác minh.

Tách dữ liệu bền vững khỏi thư mục cài đặt giúp một release có thể được thay thế mà không thay đổi kho dữ liệu. Data root cần được cấu hình tường minh, provision trên volume phù hợp, gắn marker môi trường, cấp quyền riêng và xác minh trước khi ứng dụng phục vụ traffic. Khi kết hợp release bất biến, migration có kiểm soát, backup độc lập và readiness check, deploy hoặc rollback ứng dụng không còn vô tình trở thành thao tác phá hủy dữ liệu.

