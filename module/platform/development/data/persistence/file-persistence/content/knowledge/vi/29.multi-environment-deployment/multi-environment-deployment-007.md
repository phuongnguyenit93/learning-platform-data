# Đánh giá hệ thống tệp mạng trước khi dùng chung dữ liệu

Khi nhiều máy hoặc nhiều container cùng truy cập một kho dữ liệu bằng đường dẫn file, việc mount được thư mục dùng chung mới chỉ chứng minh rằng client có thể nhìn thấy một namespace. Nó chưa chứng minh rằng hai máy đọc cùng một nội dung, khóa file có tác dụng xuyên máy, rename là nguyên tử, hay dữ liệu đã được ghi bền vững sau khi server xác nhận.

Một file store được thiết kế cho một JVM có thể dựa vào các giả định như một writer tại một thời điểm, `FileLock` bảo vệ critical section, `ATOMIC_MOVE` công bố file mới và `FileChannel.force(true)` đẩy dữ liệu xuống storage. Khi chuyển sang NFS, SMB, volume của container hoặc storage được mount qua mạng, từng giả định đó phải được kiểm chứng với đúng client, server, phiên bản giao thức và cấu hình triển khai. Cache phía client, lease, failover và network partition có thể làm thay đổi hành vi quan sát được.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**, tập trung vào lưu trữ dữ liệu bền vững bằng Java **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt khả năng mount với semantics cần có để dùng chung dữ liệu.
- Xác định failure domain, topology client/server và cấu hình filesystem thực tế.
- Đánh giá read/write visibility, cache coherency, rename, locking và durability.
- Hiểu các khác biệt cần kiểm chứng giữa NFS, SMB, network volume và cloud storage.
- Thiết kế bộ qualification test chạy từ ít nhất hai client độc lập.
- Kiểm tra `FileLock`, atomic move, concurrent read/write và force trên provider mục tiêu.
- Diễn tập server failover, network interruption, process crash và stale handle.
- Đánh giá identity, ACL, path mapping và bảo mật khi nhiều máy cùng truy cập.
- Đặt tiêu chí chấp nhận hoặc từ chối shared file store dựa trên kết quả đo được.
- Chọn kiến trúc thay thế khi filesystem không đáp ứng contract của ứng dụng.

## 1. Mount thành công không đồng nghĩa với dùng chung an toàn

Một filesystem được mount thành công có thể cho phép:

- Liệt kê thư mục.
- Tạo và đọc file.
- Ghi một số byte.
- Xóa hoặc đổi tên file.

Nhưng file store bền vững cần nhiều đảm bảo hơn:

- Client A ghi xong và commit, client B phải quan sát đúng generation mới theo consistency contract.
- Hai writer không được đồng thời vượt qua cùng một exclusive lock.
- Reader không được thấy file mới chỉ có một phần nội dung.
- Rename/publish phải có semantics phù hợp với commit protocol.
- Sau khi write/force trả về, dữ liệu phải đáp ứng durability contract đã thỏa thuận với storage.
- Sau failover hoặc reconnect, client không được tiếp tục ghi bằng handle/lease đã mất hiệu lực.
- Cleanup không được xóa dữ liệu mà client khác vẫn đang sử dụng.

Các thuộc tính này độc lập với nhau. Một share có thể cho visibility tốt nhưng lock không được phối hợp giữa hai host. Một provider có thể hỗ trợ atomic rename nhưng cache metadata khiến client khác nhìn thấy thay đổi trễ. Một write có thể được server acknowledge trong khi dữ liệu vẫn nằm trong cache chưa được commit tới media bền vững.

Vì vậy, đánh giá filesystem phải dựa trên contract của ứng dụng và test từ các client độc lập, không chỉ dựa vào việc `Files.exists()` trả về true.

## 2. Xác định topology và failure domain

Trước khi test, ghi lại topology thực tế:

~~~text
Application host A                  Application host B
JVM A                               JVM B
  |                                   |
  | mount /data/shared               | mount /data/shared
  +------------------+----------------+
                     |
                     v
              Network filesystem
                     |
                     v
             Storage server/cluster
                     |
                     v
              Persistent devices
~~~

Thu thập tối thiểu:

| Thành phần | Thông tin cần ghi |
|---|---|
| Client host | OS, kernel, JVM, mount path và mount options. |
| Container | Runtime, volume driver, CSI driver, mount propagation và node placement. |
| Network | Protocol, DNS/IP, routing, latency, timeout và firewall. |
| Storage server | OS/appliance, protocol version, cluster mode và failover configuration. |
| Filesystem | NFS/SMB hoặc provider cụ thể, version, cache/lease options. |
| Identity | UID/GID, SID, domain, service account, ACL mapping và credential. |
| Failure domain | Thiết bị, controller, host, rack, site, region và account quản trị. |

Hai mount path giống nhau trên hai máy không chứng minh chúng trỏ đến cùng một storage object. Ngược lại, hai path khác nhau có thể là hai alias tới cùng server export/share. Phải xác nhận bằng cấu hình triển khai và một probe file duy nhất được tạo từ client A rồi đọc từ client B.

Nếu ứng dụng chạy trên nhiều host, ghi lại cả topology khi storage failover. Client có thể kết nối tới server node khác sau sự cố; semantics sau failover phải nằm trong qualification test.

## 3. Chuyển yêu cầu ứng dụng thành storage contract

Không đánh giá bằng câu hỏi chung “filesystem có hỗ trợ NFS/SMB không?”. Hãy viết rõ các yêu cầu mà file store cần:

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| Read-after-write | Sau khi A ghi và đóng file, B thấy nội dung mới trong bao lâu? |
| Metadata visibility | B thấy file mới, size và modification time khi nào? |
| Atomic create | Hai client cùng tạo một tên với `CREATE_NEW`, chỉ một client thành công không? |
| Atomic replace | Reader thấy toàn bộ file cũ hoặc toàn bộ file mới không? |
| Directory rename | Rename directory có atomic và được quan sát nhất quán không? |
| File locking | Exclusive lock có ngăn client khác lấy cùng lock không? |
| Lock recovery | Lock được giải phóng ra sao khi client crash hoặc mất kết nối? |
| Append | Record nhiều byte từ các writer có bị xen lẫn không? |
| Durability | Sau `force`/close và server acknowledge, dữ liệu chịu được những failure nào? |
| Failover | Handle, lock, cache và pending write hoạt động ra sao khi server chuyển node? |
| Security | ACL và identity có cùng ý nghĩa trên tất cả client không? |
| Performance | Latency, throughput và tail latency có đáp ứng tải thực tế không? |

Ghi rõ mức chấp nhận cho từng thuộc tính. Ví dụ, một cache rebuildable có thể chấp nhận visibility trễ vài giây; một manifest `CURRENT` quyết định dữ liệu đã commit có thể cần consistency mạnh hơn nhiều.

Không dùng kết quả tốt của một thuộc tính để suy ra các thuộc tính còn lại. Read-after-close tốt không chứng minh lock tốt; atomic rename không chứng minh durability; `FileLock` thành công trên một host không chứng minh cross-host locking.

## 4. Các nhóm storage không có cùng semantics

| Loại storage | Đặc điểm cần lưu ý | Việc phải kiểm chứng |
|---|---|---|
| Local filesystem | Client và storage thường nằm trên cùng host/device path | Filesystem, mount options, cache, write barrier và crash recovery. |
| NFS | Network filesystem với client/server và cache phía client | Protocol version, locking, close-to-open behavior, attribute/data cache, server failover. |
| SMB | File sharing protocol với share modes, byte-range lock và caching lease/oplock | Dialect, server configuration, lease/oplock break, durable handle và reconnect. |
| Container network volume | Semantics phụ thuộc CSI/driver và backend | Node attach/mount, multi-writer access mode, fencing, detach/reattach và failover. |
| Cloud sync folder | Đồng bộ file theo agent hoặc dịch vụ nền | Conflict copy, eventual sync, rename propagation; thường không phù hợp làm transactional shared store. |
| Object storage mount/gateway | Object API được trình bày như filesystem hoặc FUSE | Rename thường không tương đương filesystem atomic rename; lock và POSIX semantics có thể không đầy đủ. |

Tên sản phẩm hoặc giao thức không đủ để kết luận. Hai hệ thống cùng dùng NFS hoặc SMB có thể khác đáng kể theo version, server, mount options, identity mapping và cấu hình cache.

## 5. NFS: những điểm cần kiểm tra

NFS là một họ giao thức với nhiều version và cách quản lý state khác nhau. Không nên giả định mọi NFS mount đều có cùng lock, cache hay failover behavior.

### Version và cấu hình client/server

Ghi lại NFS version, transport, mount options, server export options và cách triển khai failover. Một số cấu hình có thể dùng locking service riêng hoặc cơ chế stateful của protocol; việc khóa hoạt động trên local test không đủ để xác minh locking trên export thật.

### Close-to-open và cache

NFS client có thể cache file data và attributes. Các cơ chế close-to-open consistency giúp client kiểm tra thay đổi khi mở lại file, nhưng không nên diễn giải thành mọi client nhìn thấy mọi write ngay tức thì trong mọi tình huống. Attribute cache, data cache, delegation và protocol version có thể ảnh hưởng thời điểm quan sát.

Test phải mở lại file từ client khác sau commit, kiểm tra cả nội dung lẫn metadata, và đo thời gian để thay đổi xuất hiện. Nếu ứng dụng giữ channel mở lâu dài, kiểm tra hành vi đọc qua handle đang mở và qua lần open mới.

### Locking

Kiểm tra `FileLock` từ hai host khác nhau. Xác minh server/client có phối hợp lock đúng, lock có được giải phóng sau client crash và behavior khi network partition. Không suy luận từ kết quả hai process trên cùng một host.

### Server restart và failover

Kiểm tra client reconnect, stale file handle, lock reclaim/recovery, write đang chờ và cache sau failover. Nếu client có thể tiếp tục chạy với state lock không còn hợp lệ, cần fencing hoặc cơ chế ngăn writer cũ tiếp tục publish.

## 6. SMB: những điểm cần kiểm tra

SMB có các cơ chế share mode, byte-range lock, oplock/lease và durable handle. Cách chúng tương tác phụ thuộc dialect, server và client configuration.

- **Share modes** kiểm soát việc mở cùng file theo quyền đọc/ghi/xóa.
- **Byte-range locks** bảo vệ vùng byte theo semantics được server hỗ trợ.
- **Oplock/lease** cho client cơ hội cache hoặc phối hợp cache; server có thể yêu cầu break lease khi client khác truy cập.
- **Durable/persistent handle** hỗ trợ reconnect trong một số tình huống, nhưng không thay thế application transaction hoặc fencing.

Kiểm tra behavior khi client A giữ file mở và client B thay thế hoặc đọc file. Kiểm tra cả share violation, lock conflict, lease break, reconnect sau mạng gián đoạn và quyền ACL khi truy cập bằng service account.

Không giả định `FileLock` trên Java map chính xác thành byte-range lock hoặc share mode giống nhau trên mọi SMB server. Quan sát kết quả qua API Java trên đúng client/server đang triển khai.

## 7. Cloud sync và object storage mount không phải mặc nhiên là shared filesystem

Một thư mục được đồng bộ bởi agent cloud thường có local working copy ở mỗi máy. Hai client có thể ghi cùng tên file rồi tạo conflict copy hoặc đồng bộ theo thứ tự khác nhau. Điều này không tương đương một namespace có khóa và atomic transaction chung.

Object storage thường thao tác theo object key và API như GET/PUT/LIST. Một gateway có thể giả lập `Path` và `Files`, nhưng:

- Rename có thể là copy rồi delete.
- Directory có thể chỉ là prefix ảo.
- Lock file có thể không được hỗ trợ hoặc không phối hợp.
- Metadata listing có thể có semantics riêng.
- `FileChannel.force` có thể không mang nghĩa commit object tới durable storage.

Nếu backend là object storage, dùng API và consistency contract của chính backend hoặc một transaction coordinator phù hợp. Không dựa vào một FUSE mount để suy ra POSIX semantics đầy đủ nếu chưa kiểm thử.

## 8. Container và network volume

Trong môi trường container, `ReadWriteMany` hoặc tên access mode tương tự chỉ mô tả khả năng mount theo driver/platform. Nó không chứng minh ứng dụng có locking, atomic rename hay durability đúng yêu cầu.

Kiểm tra:

- Hai pod có thực sự chạy trên hai node độc lập không?
- Volume có được mount đồng thời read-write hay driver đang serialize attach?
- Pod bị kill thì mount và lock được giải phóng ra sao?
- Node mất kết nối nhưng pod vẫn chạy có thể tiếp tục ghi không?
- CSI detach/attach có fencing node cũ không?
- Volume remount sau failover có giữ cùng namespace và committed data không?
- File permissions và UID/GID có giống nhau giữa container không?

Nếu storage chỉ cho một writer node tại một thời điểm, đừng triển khai nhiều writer process rồi dựa vào tên `ReadWriteMany` của một layer khác. Kiểm tra toàn bộ đường đi từ container tới backend.

## 9. Atomic create và atomic replace

File store có thể dựa vào `CREATE_NEW` để claim tên duy nhất và `ATOMIC_MOVE` để publish file hoàn chỉnh. Cần kiểm chứng trên provider:

- Hai client cùng `CREATE_NEW` một path: đúng một client tạo được.
- Rename temp sang target có thực sự atomic không?
- Target đang tồn tại thì provider xử lý thế nào?
- Rename trong cùng directory có khác rename giữa directory không?
- Rename qua hai mount point có bị từ chối hoặc biến thành copy/delete không?
- Client khác nhìn thấy target cũ hay mới trong lúc replace?

`StandardCopyOption.ATOMIC_MOVE` chỉ yêu cầu provider thực hiện atomic move theo khả năng của nó. Nếu không hỗ trợ, Java có thể ném `AtomicMoveNotSupportedException`. Không tự fallback sang copy rồi delete mà vẫn tuyên bố thao tác là atomic.

Theo contract của Java NIO, khi yêu cầu `ATOMIC_MOVE`, các option khác bị bỏ qua; nếu target đã tồn tại, việc thay thế hay báo lỗi phụ thuộc implementation. Vì vậy, test riêng cả trường hợp target chưa tồn tại và target đã tồn tại trên provider thực tế. Nếu protocol cần bảo đảm replace, đừng suy ra điều đó chỉ từ việc truyền thêm `REPLACE_EXISTING`.

Đặt staging cùng filesystem với target nếu commit protocol cần atomic rename. Test bằng hai client độc lập; test một process đọc file ngay sau khi tự rename chỉ xác minh đường đi cục bộ.

## 10. Locking: phải kiểm tra xuyên host

`FileLock` trong Java được quản lý bởi hệ điều hành/provider và có semantics phụ thuộc filesystem. Trong một JVM, các vùng khóa chồng lấp có thể tạo `OverlappingFileLockException`; do đó code thường cần JVM lock để tuần tự hóa thread, rồi mới lấy `FileLock` cho process khác.

Khóa có thể là advisory hoặc mandatory tùy OS và filesystem. Với advisory lock, một process bỏ qua protocol vẫn có thể ghi file; với mandatory locking, hành vi truy cập có thể bị hệ điều hành từ chối theo quy tắc riêng. Dù thuộc loại nào, mọi thành phần của ứng dụng phải dùng cùng lock protocol. Không xem lock file tồn tại là bằng chứng đang có lock, và không xóa lock file ổn định khi process khác có thể đang mở nó.

Một test cross-host cần:

1. Client A mở cùng lock path và lấy exclusive lock.
2. A xác nhận đã giữ lock qua một kênh điều khiển riêng.
3. Client B mở đúng lock path trên mount của B và thử lấy lock.
4. B phải quan sát lock đang bận theo contract.
5. A nhả lock hoặc bị kết thúc.
6. B thử lại và lấy được lock.

Kênh điều khiển nên là SSH/test controller hoặc orchestrator độc lập. Không chỉ dựa vào marker trên chính share để xác nhận A đã lấy lock, vì marker cũng chịu cache và visibility semantics của filesystem đang kiểm thử.

Nếu B lấy được exclusive lock trong khi A vẫn đang giữ, provider không đáp ứng yêu cầu single-writer của ứng dụng. Dừng triển khai shared writer cho đến khi cấu hình hoặc kiến trúc được sửa và test lại.

## 11. Lock không thay thế fencing

Network partition có thể tạo tình huống client A mất kết nối nhưng process A vẫn chạy. Storage server có thể hết lease hoặc thu hồi state lock; client A có thể chưa biết và tiếp tục tính toán dựa trên quyền cũ.

Nếu sau đó client B lấy lock và publish dữ liệu mới, A có nguy cơ quay lại và ghi đè B nếu protocol không có fencing.

Một fencing token là số tăng đơn điệu do coordinator có thẩm quyền cấp. Mỗi commit phải chứng minh token vẫn hợp lệ. Storage commit layer từ chối token thấp hơn token mới nhất đã chấp nhận.

Một lock file thông thường không tự tạo fencing token. Nếu filesystem không cung cấp lock/lease semantics đủ mạnh để loại bỏ stale writer, cân nhắc:

- Single-writer service sở hữu storage.
- Coordinator/lock service có fencing token.
- Generation compare-and-swap được thực thi ở nơi có thẩm quyền.
- Mỗi host lưu riêng rồi đồng bộ bằng protocol merge có conflict detection.

Không dùng timestamp của máy client làm fencing token vì clock có thể lệch hoặc bị chỉnh.

## 12. Read-after-write và cache coherency

Test visibility cần tách các trường hợp:

- A ghi file và vẫn giữ channel mở; B đọc bằng channel mới.
- A ghi, force, đóng channel; B mở file sau đó.
- A atomic replace path; B đang giữ handle cũ.
- B đọc path lần đầu, sau đó A thay file, B mở lại path.
- A và B cùng đọc/ghi metadata của directory.

Một client có thể giữ file handle tới object cũ sau khi path đã được thay thế. Vì vậy, so sánh `Files.readAllBytes(path)` qua một lần open mới khác với đọc từ channel đã mở trước khi rename.

Với manifest `CURRENT`, reader nên đọc pointer một lần, resolve generation bất biến rồi mở tất cả file thuộc generation đó. Không đọc pointer nhiều lần trong một request rồi trộn file từ hai generation.

## 13. Append và positional I/O trên network filesystem

Không giả định append một record nhiều byte là atomic chỉ vì mở channel với `APPEND`. Semantics phụ thuộc provider và protocol. Hai writer có thể ghi xen kẽ hoặc có thứ tự khác với thứ tự commit mà ứng dụng mong đợi.

Với append-only log:

- Serialize writer bằng một lock được xác minh xuyên host hoặc dùng single writer.
- Mỗi record có length, sequence và checksum.
- Force/commit theo batch policy rõ ràng.
- Recovery nhận diện tail chưa hoàn chỉnh.
- Test scan toàn bộ log sau nhiều writer để phát hiện record trùng, mất hoặc bị trộn.

Positional I/O giúp chỉ định offset nhưng không tự giải quyết hai writer ghi chồng cùng vùng. Phải phân vùng offset độc lập hoặc khóa vùng dữ liệu theo protocol được kiểm chứng.

## 14. Durability và ý nghĩa của force

`FileChannel.force(true)` yêu cầu cập nhật nội dung file và metadata theo semantics Java/provider. Với network filesystem, không nên tự giả định lời gọi trả về đồng nghĩa dữ liệu đã nằm trên media bền vững ở storage server.

Hãy hỏi nhà cung cấp và kiểm thử:

- Client force có chờ server xác nhận stable write không?
- Server acknowledge sau khi ghi vào cache hay sau khi commit vào thiết bị có bảo vệ mất điện?
- Storage controller có battery-backed/write-through cache không?
- Replication có synchronous hay asynchronous?
- Failover node có thấy mọi write đã được acknowledge không?
- Directory metadata/rename có durability guarantee riêng không?

Durability test phải phân biệt:

1. Process client bị kill.
2. Client host reboot.
3. Network bị ngắt.
4. Storage service restart/failover.
5. Storage node hoặc thiết bị gặp sự cố.
6. Mất điện trong môi trường test được phép.

Không dùng process kill để kết luận an toàn trước power loss. Cũng không thử cắt điện trên storage đang chứa dữ liệu thật.

## 15. FileStore và Java NIO cho biết điều gì?

Java có thể cung cấp một số thông tin mô tả provider:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

void printStorageInfo(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toRealPath();
    FileStore store = Files.getFileStore(root);

    System.out.println("Root: " + root);
    System.out.println("FileStore name: " + store.name());
    System.out.println("FileStore type: " + store.type());
    System.out.println("Read-only: " + store.isReadOnly());
    System.out.println("Total bytes: " + store.getTotalSpace());
    System.out.println("Usable bytes: " + store.getUsableSpace());
}
~~~

`FileStore.name()` và `type()` hữu ích để ghi nhận môi trường, nhưng không đủ để xác định server, protocol version, backing device, failure domain hoặc locking semantics. Một provider có thể trả tên/type chung chung. Thu thập thêm mount options và cấu hình từ hệ điều hành, container runtime và storage platform.

Đừng dùng `FileStore` output làm tiêu chí duy nhất để tự động bật multi-writer.

## 16. Kiểm tra hai client thực sự dùng chung một namespace

Một probe cơ bản:

1. Client A tạo directory test có ID duy nhất.
2. A ghi một file chứa nonce ngẫu nhiên, kích thước và checksum.
3. A force file rồi đóng channel.
4. Client B mở đúng path đã cấu hình và xác minh nonce/checksum.
5. B tạo một file phản hồi.
6. A mở lại và đọc phản hồi.
7. Hai client ghi log path, host ID và thời gian quan sát.

Probe này chỉ xác minh basic visibility. Nó không chứng minh locking, atomic replace hay durability. Chạy test trong thư mục riêng và xóa sau khi xác minh; không ghi vào data directory đang hoạt động.

## 17. Ví dụ kiểm tra atomic replace

Writer ghi temp file trong cùng directory, force rồi yêu cầu atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

void publishProbe(Path target, String payload) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temp = parent.resolve(
            target.getFileName() + "." + UUID.randomUUID() + ".part");
    byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);

    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                    "Provider does not support required atomic replace",
                    unsupported);
        }
    } finally {
        Files.deleteIfExists(temp);
    }
}
~~~

Chạy writer trên client A trong khi reader liên tục mở target từ client B. Mỗi payload nên có generation ID, length và checksum. Reader chỉ được đọc một payload hoàn chỉnh thuộc generation cũ hoặc mới.

Ví dụ này chỉ kiểm tra API/provider atomic move. Nó không tự chứng minh directory entry bền vững qua mất điện, không kiểm tra mọi race với target đã tồn tại trên tất cả provider và không tạo multi-file transaction.

## 18. Ví dụ kiểm tra FileLock từ các process độc lập

Chạy cùng class Java trên hai host. Trên client A dùng mode `hold`; trên client B dùng mode `try` với cùng lock path:

~~~java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class NetworkLockProbe {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);
        String mode = args[1];

        try (FileChannel channel = FileChannel.open(
                lockPath, StandardOpenOption.CREATE,
                StandardOpenOption.WRITE)) {
            if ("hold".equals(mode)) {
                try (FileLock lock = channel.lock()) {
                    System.out.println("LOCK_ACQUIRED");
                    System.out.flush();
                    Thread.sleep(30_000);
                }
            } else if ("try".equals(mode)) {
                try (FileLock lock = channel.tryLock()) {
                    if (lock == null) {
                        System.out.println("LOCK_BUSY");
                    } else {
                        System.out.println("LOCK_ACQUIRED_UNEXPECTED");
                    }
                }
            } else {
                throw new IllegalArgumentException("Mode must be hold or try");
            }
        }
    }
}
~~~

Khi A đang in `LOCK_ACQUIRED`, B phải nhận `LOCK_BUSY` theo contract single-writer. Sau khi A nhả lock, chạy B lại và xác minh B lấy được lock.

Thực hiện test trên hai host độc lập, cùng một export/share và đúng lock path. Hai process trên một host chưa đủ để chứng minh cross-host locking. Nếu B lấy được lock trong khi A vẫn giữ, đánh dấu provider/configuration không đạt yêu cầu cho multi-writer.

## 19. Test cache, open handle và metadata visibility

Đừng chỉ test bằng cách mở file mới ở mọi lần đọc. Ứng dụng thật có thể giữ channel, directory stream hoặc metadata cache lâu hơn.

Tạo test matrix:

| Hành động của A | Quan sát từ B |
|---|---|
| Tạo file mới | `Files.exists`, directory listing và open mới. |
| Ghi thêm byte rồi close | Nội dung và size khi B open lại. |
| Replace bằng atomic move | Path mới và channel B đã mở trước đó. |
| Rename directory | Directory listing và relative path. |
| Xóa file đang mở ở B | Handle hiện tại và open mới. |
| Sửa ACL/quyền | Open/read/write kế tiếp. |

Ghi thời gian từ thao tác A hoàn tất đến khi B quan sát được thay đổi. Nếu ứng dụng cần read-after-write mạnh nhưng provider chỉ cho visibility trễ theo cache policy, kiến trúc phải thêm version check/retry hoặc từ chối dùng shared file store.

## 20. Test server failover và network partition

Một bộ test chỉ chạy khi mạng ổn định sẽ bỏ qua rủi ro lớn nhất của storage mạng.

Trong môi trường thử nghiệm:

- Ngắt kết nối client A trong lúc A giữ lock.
- Kill process A khi đang ghi temp file.
- Restart hoặc failover storage service.
- Tạm dừng mạng rồi khôi phục.
- Làm client B tiếp tục đọc/ghi trong khi A đang reconnect.
- Kiểm tra stale handle, lock reclaim, duplicate publish và checksum.
- Xác minh writer cũ không thể ghi đè generation mới sau khi lease/lock đã hết hiệu lực.

Không giả định mọi lỗi mạng đều trả `IOException` ngay. Một số operation có thể block đến timeout, retry ở protocol layer hoặc trả lỗi muộn khi flush/close. Đặt timeout ở cấp ứng dụng và ghi rõ trạng thái commit có thể đã xảy ra hay chưa.

## 21. Stale handle và retry sau lỗi không rõ kết quả

Một write có thể được server commit nhưng response bị mất trên mạng. Client nhận exception và không biết operation đã xảy ra hay chưa. Retry một cách mù quáng có thể tạo record trùng hoặc ghi đè generation mới.

Các biện pháp:

- Mỗi operation có ID/idempotency key bền vững.
- Manifest có generation và checksum.
- Sau lỗi không rõ kết quả, đọc lại trạng thái authoritative trước khi retry.
- Không reuse channel/handle sau lỗi provider báo handle invalid.
- Chỉ mở lại resource theo recovery protocol đã định nghĩa.
- Nếu không thể xác định commit, đánh dấu store cần reconcile và chặn write tiếp theo.

Không dùng `Files.exists()` để xác định operation đã commit. File có thể tồn tại từ generation cũ hoặc cache metadata chưa cập nhật.

## 22. Security và identity mapping

Nhiều host có thể truy cập cùng dữ liệu bằng identity khác nhau. Kiểm tra:

- UID/GID hoặc SID mapping.
- Domain membership và service account.
- ACL inheritance và default permissions.
- File owner/group sau khi tạo từ từng client.
- Quyền rename/delete so với quyền write.
- Credential rotation và reconnect.
- Root/superuser mapping nếu dùng NFS.
- SMB share permission kết hợp NTFS ACL.
- Umask, setgid directory và permission inheritance.

Một file tạo từ client A có thể có owner/group khác với file tạo từ B. Cleanup chạy trên host B có thể không xóa được staging do A tạo, hoặc ngược lại có thể có quyền xóa rộng hơn dự kiến.

Không cấp quyền rộng chỉ để “làm cho test chạy”. Sửa identity/ACL theo least privilege và xác minh từ đúng service account của ứng dụng.

## 23. Path, case sensitivity và tên file

Các client có thể khác nhau về:

- Case sensitivity của tên.
- Unicode normalization.
- Dấu phân cách path.
- Reserved names và ký tự không hợp lệ.
- Symbolic link và reparse point.
- Path length limit.
- Quy tắc xử lý trailing dot/space.

Ví dụ, hai tên khác chữ hoa/thường có thể là hai file riêng trên một filesystem nhưng trùng tên trên filesystem khác. Một ứng dụng tạo key từ user input có thể tạo collision hoặc mở nhầm file khi triển khai đa OS.

Chuẩn hóa data ID theo một alphabet hẹp, dùng path segment do ứng dụng sinh và kiểm tra containment trong root. Không lấy path tùy ý từ request hoặc manifest rồi nối trực tiếp vào storage root.

## 24. Symbolic link và path traversal trên shared storage

Một client có quyền tạo symlink có thể làm client khác đọc/xóa path nằm ngoài root dự kiến nếu code xử lý link không an toàn.

Kiểm tra:

- Symlink có được hỗ trợ và client khác quan sát ra sao?
- `Files.walkFileTree` có theo link theo option đang dùng không?
- Cleanup có xóa link hay đi vào target?
- Một actor có thể thay directory thành symlink giữa bước validate và delete không?
- Root có writable bởi user không tin cậy không?

Không bật `FOLLOW_LINKS` cho cleanup thông thường. Dùng `NOFOLLOW_LINKS`, quyền directory chặt và kiểm tra path/identity. `normalize()` chỉ xử lý thành phần `.`/`..`; nó không tự chống mọi symlink race hoặc TOCTOU.

## 25. Performance và tail latency

Filesystem mạng thêm network round trip và server queue. Đo trên workload gần production:

- Latency P50/P95/P99 cho open, read, write, force, rename và lock.
- Throughput tuần tự và ngẫu nhiên.
- File lớn so với hàng triệu file nhỏ.
- Directory lớn và metadata listing.
- Lock contention trên một file nóng.
- Nhiều client đồng thời.
- Cache lạnh và cache nóng.
- Tải bình thường và khi failover.

Không chỉ đo MB/s. File store thường tạo nhiều thao tác metadata nhỏ; độ trễ P99 của `open`, `stat`, `rename` hoặc lock có thể chi phối request.

Giới hạn concurrency, batch metadata operation và tránh poll quá dày. Nhưng không bỏ force, checksum hoặc lock cần thiết chỉ để tăng throughput nếu điều đó làm mất durability/correctness contract.

## 26. Test matrix qualification

Chạy tối thiểu các test sau trên đúng loại client/server và mount options dự kiến:

| Nhóm | Test | Tiêu chí quan sát |
|---|---|---|
| Namespace | A tạo file, B đọc và ngược lại | Cùng object, path mapping nhất quán. |
| Visibility | A write/close, B reopen | Nội dung mới xuất hiện trong giới hạn đã thỏa thuận. |
| Metadata | A create/rename/delete, B list/stat | Không có stale state vượt consistency contract. |
| Create | Hai client cùng `CREATE_NEW` | Chỉ một client thành công cho cùng tên. |
| Lock | A hold, B try trên host khác | B không lấy được exclusive lock khi A đang giữ. |
| Lock release | A kết thúc/mất kết nối | Lock được thu hồi theo timeout/lease đã định nghĩa. |
| Atomic move | A replace, B đọc liên tục | B chỉ thấy file cũ hoặc mới hoàn chỉnh. |
| Append | Nhiều writer ghi framed records | Không record bị xen byte, mất hoặc trùng ngoài contract. |
| Durability | Force/close rồi failover test | Mọi write đã acknowledge theo contract vẫn phục hồi được. |
| Recovery | Kill client ở từng commit point | Không publish generation dở dang. |
| Failover | Restart node/network reconnect | Không split-brain, stale writer hoặc corruption. |
| Security | Tạo/đọc/rename/delete từ service account | ACL/identity nhất quán và least privilege. |
| Performance | Mixed workload và tail latency | Đạt SLO khi có contention và failover. |

Lưu kết quả cùng OS, kernel, JVM, provider, protocol version, mount options, server configuration, client host IDs và thời gian chạy. Một test pass trên cấu hình khác không thay thế qualification của production.

## 27. Tiêu chí chấp nhận shared file store

Chỉ bật multi-writer khi tất cả yêu cầu bắt buộc đều được kiểm chứng:

1. Mọi client truy cập đúng cùng namespace và cùng generation.
2. Visibility đáp ứng read consistency contract.
3. `CREATE_NEW`/claim semantics không cho hai writer cùng sở hữu một resource.
4. Exclusive lock được phối hợp xuyên host.
5. Lock release/reclaim sau crash và partition có behavior đã biết.
6. Atomic publish và read behavior đáp ứng commit protocol.
7. Durability sau force/acknowledgement được nhà cung cấp xác nhận và test trong môi trường phù hợp.
8. Recovery không để stale writer ghi đè generation mới.
9. ACL/identity/path semantics nhất quán.
10. Performance và tail latency đáp ứng SLO.
11. Monitoring và runbook phát hiện stale mount, lock failure và failover.

Nếu một yêu cầu cốt lõi chưa được chứng minh, trạng thái phải là **chưa đủ điều kiện**. Không diễn giải “chưa thấy lỗi” thành “đã an toàn”.

## 28. Khi filesystem không đáp ứng yêu cầu

Chọn kiến trúc theo cách workload thực sự cần phối hợp:

| Phương án | Phù hợp khi | Đánh đổi |
|---|---|---|
| Single-writer service | Nhiều ứng dụng cần cùng dữ liệu nhưng có thể gửi write qua một owner | Thêm service và network hop; đơn giản hóa file ownership. |
| Per-host store + replication | Mỗi host có thể ghi riêng và có conflict/merge protocol | Cần xử lý conflict, version và replication lag. |
| Database/transactional store | Cần transaction, concurrency control và multi-host access | Thêm hệ thống vận hành và migration. |
| Object storage API | Dữ liệu dạng immutable object/generation, không cần POSIX lock | Thiết kế commit/conditional write theo API object. |
| Distributed lock/coordinator | Cần fencing và ownership xuyên host | Phải vận hành coordinator và xử lý availability. |
| Dedicated storage appliance/service | Muốn semantics được vendor hỗ trợ cho workload | Phụ thuộc cấu hình, SLA và contract của nhà cung cấp. |

Không cố ép một filesystem thành database nếu workload cần transaction nhiều record, conditional update hoặc distributed consensus.

## 29. Backup không thay thế consistency và replication

Backup giúp phục hồi một trạng thái trước đó. Nó không ngăn hai writer ghi đè nhau trong lúc hệ thống đang chạy. Replication giúp có bản sao hoặc availability nhưng có thể truyền cả thao tác xóa nhầm và dữ liệu hỏng.

Đối với shared file store:

- Backup phải nằm trong failure domain độc lập.
- Backup capture phải pin generation hoặc dùng snapshot application-consistent.
- Không xóa WAL/checkpoint trước khi backup chain được xác minh.
- Restore phải kiểm tra checksum, manifest và dependency.
- Diễn tập restore sau server failover hoặc mất site.

Đừng coi hai mount path trên cùng backend là hai bản backup độc lập.

## 30. Monitoring khi vận hành

Theo dõi:

- Mount availability và thời gian reconnect.
- Read/write/force/rename latency, đặc biệt P95/P99.
- Lock acquisition latency, timeout và lỗi lock.
- Stale handle, stale file handle và reconnect errors.
- Checksum mismatch và recovery count.
- Generation trên disk so với generation trong memory.
- Số temp file và staging generation tồn đọng.
- Server failover, lease reclaim và client remount.
- Dung lượng, inode/file count và quota.
- ACL/permission failures.

Alert khi lock không thể lấy trong thời gian bất thường, generation bị lùi, client thấy checksum mismatch, mount chuyển read-only hoặc server failover làm mất khả năng publish. Log host ID, store ID, generation và operation ID; tránh ghi payload nhạy cảm.

## 31. Quy trình qualification trước khi triển khai

1. Viết consistency, locking, atomicity và durability contract của ứng dụng.
2. Ghi topology client/server, protocol version, mount options và identity.
3. Tạo test share riêng, không dùng data directory production.
4. Chạy basic namespace/visibility test từ hai host.
5. Chạy atomic create, rename và reader/writer test.
6. Chạy FileLock hold/try/release từ hai host độc lập.
7. Chạy append, multi-file generation và cleanup race tests.
8. Chạy force/close và failover/crash tests trong môi trường được phép.
9. Chạy security/ACL/path test bằng service account thật.
10. Đo performance và tail latency với mixed workload.
11. Đánh giá từng yêu cầu theo pass/fail/unsupported/unknown.
12. Chỉ bật multi-writer sau khi mọi yêu cầu bắt buộc đạt và runbook sẵn sàng.

## Bài tập thực hành

Thiết kế một file store có CURRENT, generation directory, manifest, data file và lock file. Viết một qualification plan cho hai application host độc lập cùng mount một network share. Nêu rõ OS, JVM, protocol/version, mount options, service identity và failure domain phải ghi lại.

Triển khai các probe Java 11 cho basic visibility, CREATE_NEW, atomic replace và FileLock. Chạy lock holder trên host A và lock contender trên host B; chứng minh B không thể lấy exclusive lock trong lúc A giữ. Chạy writer trên A và nhiều reader trên B để xác minh B chỉ thấy payload cũ hoặc mới hoàn chỉnh. Đo thời gian từ write/close tới visibility.

Trong môi trường thử nghiệm, kill writer giữa staging và publish, ngắt mạng khi đang giữ lock, rồi khôi phục kết nối hoặc failover storage server. Xác minh recovery, lock reclaim, generation và checksum. Ghi kết quả pass/fail/unknown cho từng contract. Nếu provider không đáp ứng một yêu cầu bắt buộc, đề xuất single-writer service, per-host store có replication hoặc một storage API khác phù hợp.
