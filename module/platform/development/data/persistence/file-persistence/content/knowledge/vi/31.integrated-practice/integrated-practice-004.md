# Phát hiện hai yêu cầu cập nhật đồng thời cùng một đối tượng

Một file repository có thể hoạt động đúng khi chỉ có một request ghi dữ liệu, nhưng làm mất cập nhật khi hai request cùng sửa một đối tượng. Tình huống thường gặp là hai client cùng đọc một bản ghi ở version 7. Client A đổi địa chỉ, client B đổi số điện thoại. Cả hai gửi toàn bộ đối tượng đã sửa lên server. Nếu mỗi request chỉ đọc file, thay đổi trong memory rồi ghi đè file, request chạy sau có thể xóa mất thay đổi của request chạy trước.

Đây là lỗi lost update. Ghi file bằng một lần atomic replace chỉ bảo vệ reader khỏi thấy file đang ghi dở; nó không bảo vệ hai writer khỏi ghi đè kết quả của nhau. Repository phải phát hiện rằng cả hai request đang dựa trên cùng một version, kiểm tra version ngay tại thời điểm commit và chỉ cho một request thay đổi version 7 thành version 8. Request còn lại phải nhận conflict, đọc lại dữ liệu mới nhất và quyết định áp dụng lại thay đổi.

Bài thực hành tích hợp này xây dựng một file repository cho từng đối tượng, có version tăng đơn điệu, checksum, khóa theo đối tượng và ghi thay thế an toàn. Người học sẽ thiết kế request contract, triển khai vùng critical section, xử lý conflict và retry, phân biệt duplicate request với concurrent update, rồi kiểm thử bằng hai luồng và hai process.

## 1. Kịch bản thực hành

Một ứng dụng quản lý hồ sơ khách hàng lưu mỗi khách hàng thành một file. Khách hàng C-104 hiện có:

~~~json
{
  "id": "C-104",
  "version": 7,
  "name": "Nguyen An",
  "email": "an@example.test",
  "phone": "0900000000"
}
~~~

Hai client cùng tải version 7:

- Client A đổi email thành an.new@example.test.
- Client B đổi phone thành 0911111111.

Hai request cùng gửi expectedVersion = 7. Nếu server không phát hiện cạnh tranh, lịch thực thi có thể là:

~~~text
Client A                     Client B
--------                     --------
GET C-104 -> version 7
                             GET C-104 -> version 7
PUT email, based on v7
read file v7
                             PUT phone, based on v7
                             read file v7
write file v8 with new email
                             write file v8 with new phone
                             overwrite A's update
~~~

Kết quả cuối chỉ còn số điện thoại mới; email của A bị mất. Cả hai request có thể đã nhận phản hồi thành công dù một thay đổi không còn trong file.

Kết quả đúng cần có:

~~~text
Client A                     Client B
--------                     --------
GET -> version 7
                             GET -> version 7
PUT expectedVersion=7
acquire object lock
read version 7
write version 8
release object lock
                             acquire object lock
                             read version 8
                             expected 7 != actual 8
                             return CONFLICT
~~~

Chỉ một request commit được version 8. Request còn lại nhận được version hiện hành để client có thể merge hoặc yêu cầu người dùng xử lý.

## 2. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, người học cần:

- Giải thích được lost update và vì sao atomic file replacement không ngăn được lỗi này.
- Đưa version của đối tượng vào record bền vững.
- Yêu cầu client gửi expectedVersion khi cập nhật.
- Kiểm tra expectedVersion trong cùng vùng khóa với thao tác đọc và ghi.
- Phối hợp thread trong JVM và process khác cùng truy cập store.
- Ghi candidate bằng file tạm và publish bằng atomic replacement theo capability của filesystem.
- Trả conflict rõ ràng khi version đã thay đổi.
- Phân biệt stale update với retry của cùng một request.
- Kiểm thử đồng thời để chứng minh chỉ một request thắng khi cả hai cùng dùng một expectedVersion.

## 3. Phân biệt ba cơ chế

| Cơ chế | Giải quyết vấn đề nào? | Không giải quyết điều gì? |
|---|---|---|
| Atomic replace | Reader không thấy file đích ở trạng thái ghi dở khi provider hỗ trợ | Không ngăn lost update giữa hai writer |
| Version check | Phát hiện request dựa trên bản cũ | Nếu check và write không được bảo vệ cùng nhau, vẫn có race |
| Lock/serialization | Đảm bảo một writer thực hiện read-check-write-publish tại một thời điểm trong phạm vi lock | Không tự phát hiện client gửi dữ liệu dựa trên version cũ nếu không có expectedVersion |

Repository cần kết hợp version check và coordination. Atomic replace bảo vệ tính toàn vẹn hiển thị của file; lock bảo vệ critical section; version bảo vệ ý định cập nhật của client.

## 4. Thiết kế request contract

Client phải gửi version mà nó đã đọc khi tạo thay đổi:

~~~json
{
  "id": "C-104",
  "expectedVersion": 7,
  "changes": {
    "email": "an.new@example.test"
  }
}
~~~

Server không tin version do client gửi như version mới. Nó chỉ dùng giá trị này làm điều kiện: chỉ cập nhật nếu version hiện hành trong repository vẫn bằng expectedVersion.

Sau khi commit, repository tự tính:

~~~text
newVersion = currentVersion + 1
~~~

Không lấy version mới từ request body. Nếu client được tự chọn version, hai client có thể ghi cùng một version hoặc làm version lùi.

## 5. Version là dữ liệu bền vững

Version phải được lưu cùng nội dung đối tượng trong cùng một record:

~~~text
record:
  magic
  formatVersion
  objectId
  objectVersion
  payloadLength
  payload
  checksum
~~~

Khi đọc:

1. Kiểm tra magic và format version.
2. Kiểm tra length nằm trong giới hạn.
3. Đọc đủ payload và checksum.
4. Xác minh checksum.
5. Xác minh objectId trùng với đối tượng được yêu cầu.
6. Trả payload cùng objectVersion.

Không lưu version trong một file riêng rồi cập nhật payload ở file khác mà không có transaction. Nếu version tăng nhưng payload chưa đổi, hoặc payload đổi mà version chưa tăng, cơ chế phát hiện conflict không còn đáng tin.

## 6. Version phải tăng đơn điệu

Với mỗi đối tượng, version là số nguyên tăng theo từng commit:

~~~text
v7 -> v8 -> v9 -> v10
~~~

Không dùng timestamp làm version vì hai request có thể cùng timestamp, đồng hồ có thể lệch hoặc thời gian hệ thống có thể lùi. Có thể dùng long và Math.addExact để phát hiện overflow thay vì âm thầm quay về số âm.

Không reset version về 1 khi xóa rồi tạo lại cùng object ID. Nếu cần xóa, ghi tombstone có version mới; nếu tạo lại, tiếp tục version hoặc cấp một incarnation ID mới. Điều này tránh ABA: object biến mất rồi xuất hiện lại với cùng ID/version khiến client cũ tưởng đang sửa đúng đối tượng ban đầu.

## 7. Lưu trữ một file cho mỗi đối tượng

Một layout đơn giản:

~~~text
store/
  objects/
    8f...a2.record
    b1...9c.record
  locks/
    8f...a2.lock
    b1...9c.lock
  staging/
~~~

Tên file được tạo từ hash của object ID thay vì dùng trực tiếp ID do client cung cấp. Điều này tránh path traversal và giới hạn ký tự path. Record vẫn phải lưu object ID gốc để xác minh file hash đang trỏ tới đúng đối tượng.

Lock file là file ổn định theo object ID. Không xóa rồi tạo lại lock file trong khi process khác có thể đang giữ lock, vì hai process có thể khóa hai file object khác nhau.

Nếu store chỉ có một writer, có thể dùng một lock toàn store. Khóa theo đối tượng tăng concurrency vì cập nhật C-104 không cần chặn cập nhật C-205. Đổi lại, lock naming, cleanup và kiểm thử phức tạp hơn.

## 8. Đường đi của một update request

~~~text
HTTP / application request
          |
          v
validate object ID and expectedVersion
          |
          v
acquire JVM lock for object
          |
          v
acquire stable interprocess file lock
          |
          v
read and verify current record
          |
          v
compare expectedVersion
      /           \
 mismatch         match
    |                |
    v                v
 return conflict   apply mutation
                       |
                       v
                 increment version
                       |
                       v
                 serialize + checksum
                       |
                       v
                 write sibling temp
                       |
                       v
                 force temp
                       |
                       v
                 atomic publish
                       |
                       v
                 return new version
~~~

Lock phải bao trùm cả đọc version, so sánh, tạo state mới và publish. Nếu chỉ khóa bước ghi, hai request vẫn có thể cùng đọc version 7 rồi lần lượt ghi hai candidate được tạo từ version 7.

## 9. Critical section phải bao gồm check và commit

Đoạn sau không an toàn:

~~~java
StoredObject current = repository.read(id);
if (current.version() == expectedVersion) {
    repository.write(updated);
}
~~~

Giữa read và write, request khác có thể commit. Khi request đầu tiếp tục, điều kiện version đã cũ nhưng nó vẫn ghi.

Đoạn đúng về mặt logic:

~~~text
LOCK
  READ CURRENT
  CHECK EXPECTED VERSION
  BUILD NEXT VERSION
  WRITE TEMP
  FORCE TEMP
  PUBLISH
UNLOCK
~~~

Đây là một critical section. Nếu serialization rất tốn thời gian, có thể chuẩn bị một phần dữ liệu ngoài lock, nhưng phải đọc lại version và kiểm tra base version dưới lock trước khi publish. Không được bỏ bước recheck.

## 10. Optimistic concurrency và pessimistic locking

Hai khái niệm thường được kết hợp:

**Optimistic concurrency control**

- Client đọc version.
- Client gửi expectedVersion khi update.
- Server chỉ commit nếu version chưa thay đổi.
- Nếu version khác, trả conflict.

**Pessimistic locking**

- Writer lấy lock trước khi đọc và thay đổi.
- Writer khác phải chờ hoặc nhận busy.
- Lock được giữ tới khi commit state đã xác định.

Version check giúp phát hiện client stale. Lock giúp thao tác check-and-publish không bị chen ngang. Với file repository nhiều process, cả hai đều cần thiết trừ khi kiến trúc có một single-writer queue bảo đảm serialization.

## 11. Phân biệt stale update với duplicate request

Hai request có thể giống nhau ở bề ngoài nhưng ý nghĩa khác:

| Tình huống | Ý nghĩa | Xử lý |
|---|---|---|
| Hai request khác nhau cùng expectedVersion | Cạnh tranh cập nhật | Một request commit, request còn lại conflict |
| Cùng request được retry do timeout | Kết quả lần đầu có thể đã commit | Dùng idempotency key để truy vấn/trả kết quả cũ |
| Client gửi expectedVersion cũ sau khi người khác commit | Client đang stale | Trả conflict và version mới |
| Client gửi cùng idempotency key nhưng payload khác | Key bị tái sử dụng sai | Trả idempotency conflict |

Không coi mọi conflict là duplicate. Không coi mọi retry là một thay đổi mới.

## 12. HTTP contract với ETag và If-Match

API có thể trả version dưới dạng ETag:

~~~http
GET /customers/C-104

HTTP/1.1 200 OK
ETag: "C-104-v7"
Content-Type: application/json
~~~

Client gửi update có điều kiện:

~~~http
PUT /customers/C-104
If-Match: "C-104-v7"
Content-Type: application/json
~~~

Nếu version vẫn là 7, server commit version 8 và trả ETag mới. Nếu version đã là 8, điều kiện If-Match thất bại; API có thể trả 412 Precondition Failed. Nếu conflict là quy tắc nghiệp vụ trong body thay vì HTTP precondition, 409 Conflict cũng có thể phù hợp.

Không chỉ kiểm tra ETag ở HTTP controller rồi mới gọi repository. Repository vẫn phải nhận expectedVersion và kiểm tra trong critical section, vì controller check trước đó có thể stale ngay sau khi thực hiện.

## 13. Quy tắc merge sau conflict

Khi client nhận conflict, không tự động gửi lại nguyên payload cũ với version mới. Làm vậy có thể ghi đè thay đổi mà client chưa nhìn thấy.

Một flow an toàn:

1. Nhận conflict và version hiện hành.
2. Tải lại đối tượng mới nhất.
3. So sánh các field client đã sửa với field thay đổi ở server.
4. Nếu các field không xung đột và business rule cho phép, merge.
5. Gửi update mới với expectedVersion mới.
6. Nếu vẫn conflict, lặp lại có giới hạn hoặc yêu cầu người dùng giải quyết.

Ví dụ A sửa email, B sửa phone. Hai field khác nhau nên có thể merge thành một đối tượng có cả hai thay đổi sau khi B đọc lại version 8. Nếu cả A và B cùng sửa email, cần quy tắc nghiệp vụ hoặc người dùng quyết định giá trị cuối.

## 14. Không dùng lock để che giấu mọi conflict

Nếu server khóa và thực hiện hai request tuần tự nhưng không kiểm tra expectedVersion, request thứ hai vẫn có thể ghi toàn bộ object cũ lên object mới. Lock chỉ làm hai thao tác không chạy cùng lúc; nó không biết client đang gửi dữ liệu dựa trên bản nào.

Ngược lại, version check ở ngoài lock không đủ vì hai request có thể cùng thấy version 7 trước khi bất kỳ request nào commit.

Quy tắc bắt buộc: đọc version hiện hành, so sánh expectedVersion, tạo version tiếp theo và publish phải nằm trong cùng vùng được bảo vệ.

## 15. FileLock và phối hợp trong JVM

Java FileLock cho phép các process phối hợp truy cập file theo semantics của provider/filesystem. Tuy nhiên:

- FileLock có thể là advisory; mọi writer phải tuân thủ protocol.
- Filesystem/network share có thể có semantics khác nhau.
- Hai thread trong cùng JVM có thể gặp OverlappingFileLockException thay vì chờ nhau.
- File lock file phải ổn định và không bị xóa/recreate.

Vì vậy, repository thường cần hai lớp:

1. JVM lock để serialize thread cùng truy cập một object/lock path.
2. FileLock trên lock file để phối hợp process khác.

Nếu ứng dụng chạy một writer process duy nhất và tất cả update đi qua một executor tuần tự, có thể đơn giản hóa interprocess locking. Tuy nhiên, điều đó phải là một invariant kiến trúc được thực thi, không phải giả định.

## 16. Lock theo object và lock toàn store

| Thiết kế | Ưu điểm | Nhược điểm |
|---|---|---|
| Một lock toàn store | Đơn giản, dễ kiểm chứng | Mọi object bị serialize, throughput thấp |
| Một lock cho mỗi object | Cập nhật object độc lập có thể chạy song song | Nhiều lock file, cần mapping ổn định và quản lý lifecycle |
| Striped JVM locks + per-object FileLock | Giới hạn số mutex trong JVM, phối hợp process | Có thể khóa thừa do stripe collision |
| Single-writer queue | Dễ xác định thứ tự commit | Một writer là điểm giới hạn throughput và availability |

Với bài thực hành, dùng striped JVM locks và lock file riêng theo object. Collision của stripe chỉ làm hai object độc lập chờ nhau; nó không làm sai dữ liệu.

## 17. Java: model và kết quả cập nhật

Ví dụ dùng Java 17 record:

~~~java
import java.util.Objects;

record StoredObject(
        String id,
        long version,
        byte[] payload) {

    StoredObject {
        Objects.requireNonNull(id);
        Objects.requireNonNull(payload);
        if (version < 1) {
            throw new IllegalArgumentException("version must be positive");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

enum UpdateStatus {
    UPDATED,
    CONFLICT
}

record UpdateResult(
        UpdateStatus status,
        long currentVersion) {
}
~~~

Payload được clone khi nhận và khi trả ra để caller không thể sửa bytes của state hiện hành thông qua một reference dùng chung. Trong hệ thống thực, payload có thể là domain object bất biến thay vì byte array.

## 18. Java: codec có checksum

Repository không nên tự ghép bytes tùy tiện. Dùng một codec chịu trách nhiệm serialize và xác minh:

~~~java
import java.io.IOException;

interface ObjectCodec {
    byte[] encode(StoredObject object) throws IOException;

    StoredObject decodeAndVerify(byte[] bytes) throws IOException;
}
~~~

Một format record cần lưu object ID, version, payload length và checksum. Checksum được tính trên representation canonical có chứa identity/version/payload để phát hiện trường hợp payload đúng nhưng version hoặc ID bị sửa.

Codec phải giới hạn payload length trước khi cấp phát memory, xác minh checksum trước khi trả object và từ chối format version không được hỗ trợ. Không dùng Java native serialization cho dữ liệu bền vững nếu không có versioning, compatibility và security policy rõ ràng.

## 19. Java: repository phối hợp thread và process

Skeleton dưới đây minh họa giao thức cập nhật. Hàm đọc và ghi được tách thành helper để tập trung vào thứ tự đồng bộ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.UnaryOperator;

final class FileObjectRepository {

    private static final int STRIPE_COUNT = 256;
    private static final long MAX_RECORD_BYTES = 16L * 1024 * 1024;
    private static final ReentrantLock[] JVM_LOCKS = createLocks();

    private final Path objectsDirectory;
    private final Path locksDirectory;
    private final ObjectCodec codec;

    FileObjectRepository(
            Path root,
            ObjectCodec codec) {
        this.objectsDirectory = root.resolve("objects");
        this.locksDirectory = root.resolve("locks");
        this.codec = codec;
    }

    UpdateResult update(
            String id,
            long expectedVersion,
            UnaryOperator<byte[]> mutation) throws IOException {

        if (id == null || id.isBlank() || id.length() > 256) {
            throw new IllegalArgumentException("invalid object ID");
        }
        if (expectedVersion < 1) {
            throw new IllegalArgumentException(
                    "expectedVersion must be positive");
        }
        if (mutation == null) {
            throw new IllegalArgumentException("mutation is required");
        }

        Path lockPath = lockPathFor(id);
        ReentrantLock localLock = JVM_LOCKS[
                Math.floorMod(lockPath.toAbsolutePath().normalize().hashCode(),
                        STRIPE_COUNT)];

        localLock.lock();
        try {
            try (FileChannel lockChannel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = lockChannel.lock()) {

                Path objectPath = objectPathFor(id);
                StoredObject current = readAndVerify(objectPath, id);

                if (current.version() != expectedVersion) {
                    return new UpdateResult(
                            UpdateStatus.CONFLICT,
                            current.version());
                }

                byte[] changedPayload =
                        mutation.apply(current.payload());
                long nextVersion;
                try {
                    nextVersion = Math.addExact(current.version(), 1);
                } catch (ArithmeticException overflow) {
                    throw new IOException("Object version overflow", overflow);
                }

                StoredObject updated = new StoredObject(
                        id, nextVersion, changedPayload);
                byte[] encoded = codec.encode(updated);
                replaceAtomically(objectPath, encoded);

                return new UpdateResult(
                        UpdateStatus.UPDATED,
                        nextVersion);
            }
        } finally {
            localLock.unlock();
        }
    }

    private StoredObject readAndVerify(Path path, String expectedId)
            throws IOException {
        byte[] bytes;
        try {
            long size = Files.size(path);
            if (size < 1 || size > MAX_RECORD_BYTES) {
                throw new IOException("Record size is outside allowed bounds");
            }
            bytes = Files.readAllBytes(path);
            if (bytes.length != size) {
                throw new IOException("Record changed while being read");
            }
        } catch (java.nio.file.NoSuchFileException missing) {
            throw new ObjectNotFoundException(expectedId, missing);
        }
        StoredObject object = codec.decodeAndVerify(bytes);
        if (!object.id().equals(expectedId)) {
            throw new IOException("Object ID does not match file identity");
        }
        return object;
    }

    private Path objectPathFor(String id) {
        return objectsDirectory.resolve(sha256Hex(id) + ".record");
    }

    private Path lockPathFor(String id) {
        return locksDirectory.resolve(sha256Hex(id) + ".lock");
    }

    private static ReentrantLock[] createLocks() {
        ReentrantLock[] locks = new ReentrantLock[STRIPE_COUNT];
        for (int i = 0; i < locks.length; i++) {
            locks[i] = new ReentrantLock();
        }
        return locks;
    }

    private static String sha256Hex(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError(impossible);
        }
    }

    private static void replaceAtomically(Path target, byte[] bytes)
            throws IOException {
        // Implement using a sibling temp, full FileChannel write,
        // force(true), close, then Files.move with ATOMIC_MOVE.
        throw new UnsupportedOperationException("exercise helper");
    }

    static final class ObjectNotFoundException extends IOException {
        ObjectNotFoundException(String id, Throwable cause) {
            super("Object not found: " + id, cause);
        }
    }
}
~~~

Đây là skeleton học tập; helper replaceAtomically là phần người học phải triển khai theo giao thức safe replace đã học. Hàm hash dùng SHA-256 trên UTF-8 để cùng một object ID luôn tạo cùng tên file. Nếu hai ID khác nhau có hash trùng, readAndVerify phát hiện object ID trong record không khớp và từ chối ghi. Ví dụ giới hạn record ở 16 MiB trước khi đọc; hệ thống có record lớn hơn nên dùng parser streaming có giới hạn thay vì readAllBytes. Việc kiểm tra size rồi readAllBytes giả định mọi writer tuân thủ cùng lock protocol và storage root được bảo vệ khỏi process không hợp tác. Thư mục objects và locks phải được provision trước, kiểm tra quyền và đặt trên storage được hỗ trợ. Repository instance phải dùng cùng lock stripes trong JVM; ví dụ dùng mảng static để các instance cùng class loader phối hợp. Nếu có nhiều class loader hoặc nhiều service process, FileLock vẫn là lớp phối hợp process và cần kiểm thử trên filesystem thực tế. Chỉ ánh xạ ObjectNotFoundException thành NOT_FOUND sau khi startup đã xác minh đúng store root và identity; thiếu mount hoặc sai store phải làm service not-ready. Không tự tạo object trong đường update.

## 20. Vì sao phải re-read sau khi lấy lock?

Không đọc record trước khi lấy lock rồi dùng kết quả đó để ghi. Một request có thể đã đọc version 7 trước khi chờ lock. Trong lúc chờ, request khác commit version 8. Sau khi lấy lock, request đang chờ phải đọc lại record để biết trạng thái hiện hành.

Trình tự đúng:

~~~text
wait for JVM lock
wait for file lock
read latest record
compare expected version
mutate latest payload
write next version
publish
release locks
~~~

Đây là điểm thường bị bỏ sót khi chuyển từ một repository single-thread sang repository có concurrency.

## 21. Mutation function phải có giới hạn side effect

Mutation chạy trong critical section và phải biến đổi payload vừa được repository đọc dưới lock. Không truyền một object hoàn chỉnh cũ từ client vào rồi thay toàn bộ payload, vì cách đó có thể ghi lại các field stale dù version check đã đúng. Hãy biểu diễn request thành patch/command, áp dụng patch lên state hiện hành sau khi expectedVersion khớp. Không nên gọi email, thanh toán, webhook hoặc dịch vụ mạng bên trong hàm mutation vì:

- Giữ lock quá lâu.
- Tăng contention và nguy cơ deadlock.
- External call có thể thành công dù file commit thất bại.
- Retry mutation có thể gửi side effect lặp.

Mutation nên là phép biến đổi dữ liệu thuần hoặc gần thuần, nhanh và xác định. Nếu cần phát sự kiện sau commit, ghi outbox event trong cùng transaction/log protocol rồi publish ngoài critical section.

## 22. Kết quả conflict cần trả version hiện hành

Khi expectedVersion khác actualVersion, repository trả:

~~~json
{
  "status": "CONFLICT",
  "expectedVersion": 7,
  "currentVersion": 8
}
~~~

Không ghi file mới và không tăng version khi conflict. Có thể trả representation mới nhất hoặc URL để client GET lại.

Không tự merge mọi field theo thứ tự đến. Merge phụ thuộc business semantics: field nào độc lập, field nào có invariant chung và field nào cần người dùng quyết định.

## 23. Phân biệt conflict với lock busy

Hai kết quả này không giống nhau:

| Kết quả | Ý nghĩa | Client nên làm gì? |
|---|---|---|
| CONFLICT | Đã đọc được object mới nhất nhưng expectedVersion cũ | GET lại, merge hoặc yêu cầu người dùng giải quyết |
| BUSY/TIMEOUT | Chưa lấy được lock trong thời gian cho phép | Retry sau với cùng operation ID và expectedVersion |
| NOT_FOUND | Object không tồn tại | Xử lý theo contract create/update |
| INTEGRITY_FAILURE | Record không qua checksum/format validation | Không retry mù; chuyển recovery/incident |
| UPDATED | Commit đã được xác nhận | Dùng version mới |

Nếu dùng channel.lock() blocking, request có thể chờ lâu. Hệ thống cần timeout/cancellation policy hoặc tryLock với kết quả busy. Không trả conflict chỉ vì lock đang bận; chưa đọc được version hiện hành thì chưa có bằng chứng stale.

## 24. HTTP status và response

Một mapping có thể dùng:

| Repository result | HTTP response |
|---|---|
| Updated | 200 OK hoặc 204 No Content, kèm ETag mới |
| Expected version mismatch | 412 Precondition Failed khi dùng If-Match |
| Domain conflict | 409 Conflict |
| Lock wait timeout | 503 Service Unavailable hoặc 429 theo policy |
| Not found | 404 Not Found |
| Corrupt record | 500/Internal storage error, đồng thời đánh dấu service degraded |

Không trả stack trace, filesystem path hoặc checksum nội bộ cho client không tin cậy. Log nội bộ phải có object ID đã che/ẩn danh, operation ID, expectedVersion, actualVersion và phase.

## 25. Client retry sau timeout

Giả sử server đã publish version 8 nhưng response bị mất trên mạng. Client không biết update có thành công hay không. Nếu gửi lại cùng request với expectedVersion 7, server sẽ thấy currentVersion 8 và trả conflict.

Đây là phản hồi an toàn đối với version check, nhưng client vẫn chưa biết version 8 có phải do chính request trước tạo ra hay do client khác.

Nếu cần phân biệt, thêm idempotency key ổn định:

~~~text
requestId = req-93a1
objectId = C-104
expectedVersion = 7
payloadDigest = ...
~~~

Repository hoặc transaction journal cần lưu receipt của request cùng commit boundary với thay đổi. Khi nhận lại requestId và digest giống nhau, server trả kết quả đã commit. Nếu requestId giống nhưng digest khác, trả idempotency conflict.

Không lưu receipt trong một file độc lập rồi cập nhật object file riêng nếu không có journal/manifest transaction; crash giữa hai lần ghi có thể làm receipt và state lệch nhau.

## 26. Hai thay đổi trên field khác nhau có thể merge

Sau conflict, client B tải version 8 do A tạo:

~~~json
{
  "id": "C-104",
  "version": 8,
  "name": "Nguyen An",
  "email": "an.new@example.test",
  "phone": "0900000000"
}
~~~

B có thể áp dụng lại thay đổi phone trên bản mới:

~~~json
{
  "id": "C-104",
  "expectedVersion": 8,
  "changes": {
    "phone": "0911111111"
  }
}
~~~

Nếu commit thành công, record lên version 9 và chứa cả email mới lẫn phone mới. Việc merge này an toàn vì B đã đọc lại state mới và chỉ áp dụng patch của mình.

Nếu cả hai client sửa cùng một field, hoặc sửa các field có invariant liên quan, không thể kết luận tự động rằng merge là đúng. Ví dụ thay đổi địa chỉ giao hàng có thể ảnh hưởng vùng thuế và phí vận chuyển; cần chạy lại business validation trên state mới.

## 27. Lock granularity và deadlock

Khóa theo object cho phép cập nhật song song các object khác nhau. Nếu một transaction cần cập nhật nhiều object, phải định nghĩa thứ tự lấy lock ổn định, ví dụ sắp xếp object ID theo thứ tự từ điển trước khi acquire.

Không để transaction A lấy lock X rồi Y trong khi transaction B lấy Y rồi X; hai bên có thể deadlock.

Với giao dịch nhiều object, atomic replace từng file không đủ để bảo đảm all-or-nothing. Cần write-ahead journal hoặc manifest transaction ghi nhận tập object và commit marker. Bài thực hành này chỉ commit một object mỗi lần để tập trung vào concurrent update detection.

## 28. Xóa object và tombstone

Nếu xóa file ngay, một client cũ có thể tạo lại object với version 1. Để tránh ABA:

- Ghi tombstone record có version kế tiếp.
- Giữ object ID và incarnation metadata.
- Từ chối update dựa trên version trước khi xóa.
- Có policy retention cho tombstone.

Ví dụ:

~~~text
version 8: active
version 9: tombstone
version 10: recreated (nếu business cho phép)
~~~

Nếu object ID có thể được tái sử dụng cho một thực thể hoàn toàn mới, dùng incarnation ID mới và bảo đảm client cũ không thể update nhầm thực thể mới.

## 29. Xử lý lỗi khi đang cập nhật

| Điểm lỗi | State mong đợi | Phản ứng |
|---|---|---|
| Trước khi lấy lock | Không đổi | Retry theo policy |
| Sau khi lấy lock, trước read | Không đổi | Nhả lock khi exception |
| Record checksum sai | Không đổi | Integrity failure, không overwrite |
| expectedVersion mismatch | Không đổi | Trả conflict |
| Mutation ném exception | Không đổi | Nhả lock, trả lỗi validation |
| Serialize thất bại | File cũ còn nguyên | Cleanup temp |
| Write/force temp thất bại | File cũ còn nguyên | Không publish |
| Atomic move không hỗ trợ | File cũ còn nguyên theo policy | Fail closed |
| Move outcome không rõ | Chưa kết luận | Đọc lại record/version/operation ID |
| Publish xong, response mất | File mới đã commit | Retry cùng idempotency key để lấy receipt |

Không tăng version trước khi candidate được publish. Version mới nằm trong candidate; chỉ trở thành current khi commit point được công bố.

## 30. Kiểm thử hai request đồng thời

Test phải làm cho hai request cùng bắt đầu từ một expectedVersion:

~~~java
CountDownLatch start = new CountDownLatch(1);

Future<UpdateResult> first = pool.submit(() -> {
    start.await();
    return repository.update(
            "C-104", 7, payload -> changeEmail(payload));
});

Future<UpdateResult> second = pool.submit(() -> {
    start.await();
    return repository.update(
            "C-104", 7, payload -> changePhone(payload));
});

start.countDown();

UpdateResult resultA = first.get();
UpdateResult resultB = second.get();
~~~

Đây là khung test; cần bổ sung setup/teardown ExecutorService, fixture version 7 và assertion theo test framework đang dùng.

Các assertion bắt buộc:

- Có đúng một kết quả UPDATED.
- Có đúng một kết quả CONFLICT.
- Record cuối có version 8.
- Payload cuối tương ứng với đúng request thắng.
- Không có record checksum sai hoặc bytes trộn từ hai payload.
- Request conflict không làm thay đổi version hoặc payload.

Không khẳng định request A luôn thắng. Lịch scheduling không xác định; test chỉ kiểm tra invariant.

## 31. Kiểm thử nhiều thread trên cùng JVM

Ngoài hai request, thử N thread cùng cập nhật một object:

- Tất cả đọc cùng version ban đầu.
- Tất cả gửi cùng expectedVersion.
- Chỉ một request được commit version kế tiếp.
- Những request còn lại nhận conflict.

Sau đó cho từng thread đọc lại version mới và retry patch độc lập theo quy tắc merge. Kiểm tra version cuối tăng đúng bằng số commit thành công và mọi field được giữ theo thứ tự commit.

Chạy test nhiều lần với barrier/latch để tăng khả năng tái hiện race. Không dùng Thread.sleep làm cơ chế đồng bộ chính vì timing không ổn định.

## 32. Kiểm thử hai process

Static ReentrantLock chỉ phối hợp thread trong một JVM. Để xác minh interprocess FileLock:

1. Tạo store tạm trên filesystem mục tiêu.
2. Khởi chạy process A và B bằng cùng store root.
3. Cả hai đọc version ban đầu và chờ barrier ngoài repository.
4. Gửi update đồng thời với cùng expectedVersion.
5. Xác minh một process commit và process kia conflict.
6. Đọc lại record từ process thứ ba.
7. Kiểm tra version, payload và checksum.

Process test phải dùng cùng lock path và protocol. Nếu chạy trên NFS/SMB/CSI volume, kiểm thử đúng provider và mount options production; test local disk không chứng minh semantics của network storage.

## 33. Kiểm thử lost update nếu bỏ version check

Tạo một test âm:

1. Hai client cùng đọc version 7.
2. Cả hai tính payload mới từ bản 7.
3. Cho A ghi trước, B ghi sau.
4. Xác nhận B làm mất field A.

Test âm chứng minh lỗi thực sự tồn tại trong implementation naive. Sau khi thêm version check bên trong lock, cùng lịch thực thi phải cho một commit và một conflict.

Không giữ test âm trong suite như một test mong đợi hệ thống hoạt động sai; có thể giữ nó trong tài liệu hoặc test fixture minh họa để người học thấy khác biệt.

## 34. Kiểm thử fault injection quanh commit

Đặt fault injection tại:

~~~text
after lock acquired
after current record read
after version comparison
after mutation
after temp created
after partial write
after complete write
after force
before atomic move
after atomic move
before response
~~~

Sau mỗi lần process dừng, khởi động process mới và xác minh:

- Record hiện hành là version cũ hoặc version mới hoàn chỉnh.
- Không có version mới được ghi một phần.
- Nếu publish đã xảy ra, retry không nhân đôi thay đổi.
- Nếu publish chưa xảy ra, request có thể được thử lại theo idempotency policy.
- Lock được giải phóng khi process chết.
- Temp orphan không được coi là current.

Kill process không tương đương mất điện vì OS page cache vẫn có thể flush. Nếu cần xác minh power-loss durability, phải dùng fault injection ở tầng filesystem/block device hoặc nền tảng storage test chuyên biệt.

## 35. Kiểm thử version và identity edge cases

Bao gồm:

- expectedVersion nhỏ hơn currentVersion.
- expectedVersion lớn hơn currentVersion.
- Version bằng 0 hoặc âm.
- Version đạt Long.MAX_VALUE.
- Object ID rỗng hoặc quá dài.
- Object ID chứa ký tự path traversal.
- File hash trỏ tới record có object ID khác.
- Record checksum sai.
- Record format version không hỗ trợ.
- Object đã bị tombstone.
- Object được tạo lại với incarnation ID mới.

Không tự sửa version sai về 1. Không tự tạo object mới khi update một object không tồn tại trừ khi API định nghĩa rõ upsert và có điều kiện version tương ứng.

## 36. Kiểm thử merge và business validation

Hai thay đổi trên field khác nhau không phải lúc nào cũng độc lập. Test nên phân biệt:

| A sửa | B sửa | Kết quả |
|---|---|---|
| email | phone | Có thể merge sau khi B đọc version mới |
| email | email | Conflict cần quyết định giá trị |
| country | taxRegion | Chạy lại validation nghiệp vụ |
| quantity | quantity | Tính lại từ state mới, không ghi giá trị tuyệt đối cũ |
| status | status | Tuân theo state transition rule |

Repository chỉ bảo vệ version và commit. Domain service phải kiểm tra invariant và quyết định mutation có hợp lệ trên state mới hay không.

## 37. Observability cho concurrent updates

Ghi structured log với:

| Field | Ý nghĩa |
|---|---|
| requestId | ID của request logic |
| objectId | ID đã che/ẩn danh |
| expectedVersion | Version client gửi |
| actualVersion | Version đọc dưới lock |
| committedVersion | Version mới nếu commit |
| result | UPDATED, CONFLICT, BUSY, NOT_FOUND hoặc ERROR |
| lockWaitMillis | Thời gian chờ lock |
| criticalSectionMillis | Thời gian giữ lock |
| operationPhase | READ, CHECK, MUTATE, WRITE, FORCE, PUBLISH |
| processId | Process thực hiện |
| generation/checksum | Bằng chứng record được đọc/ghi |

Metric hữu ích:

- repository_update_attempts_total.
- repository_update_commits_total.
- repository_update_conflicts_total.
- repository_lock_wait_seconds.
- repository_lock_timeouts_total.
- repository_write_failures_total.
- repository_integrity_failures_total.
- repository_version_overflow_total.

Không đưa raw object ID, request ID hoặc full path vào metric label nếu cardinality có thể tăng không giới hạn. Log có quyền truy cập phù hợp có thể giữ correlation ID để điều tra.

## 38. Những sai lầm thường gặp

- **Chỉ dùng atomic move:** tránh file dở nhưng vẫn mất update. Thêm version check và lock.
- **Check version trước khi lấy lock:** request khác có thể commit giữa check và write. Re-read và check trong lock.
- **Khóa chỉ lúc ghi:** hai writer có thể cùng tạo candidate từ cùng state cũ. Khóa toàn bộ read-check-write-publish.
- **Không gửi expectedVersion:** server không biết client đang dựa trên bản nào. Dùng ETag hoặc version field.
- **Cho client tự gửi newVersion:** version có thể lặp hoặc lùi. Repository tự tăng version.
- **Coi lock busy là conflict:** chưa đọc được current version. Trả busy/timeout riêng.
- **Retry conflict bằng payload cũ:** có thể ghi đè thay đổi mới. GET, merge và gửi expectedVersion mới.
- **Coi retry timeout là update mới:** có thể nhân đôi thay đổi. Dùng idempotency key.
- **Dùng lock file tạm rồi xóa:** process có thể khóa hai file object khác nhau. Giữ lock path ổn định.
- **Chỉ dùng ReentrantLock:** không phối hợp process khác. Thêm FileLock hoặc single-writer coordinator.
- **Chỉ dùng FileLock trong cùng JVM:** thread có thể gặp OverlappingFileLockException. Thêm local mutex.
- **Xóa file khi delete object:** client cũ có thể tạo lại version 1. Dùng tombstone/incarnation.
- **Merge field mà không chạy domain validation:** có thể vi phạm invariant. Validate trên state mới.

## 39. Quy trình thực hành hoàn chỉnh

Thực hiện bài theo thứ tự:

1. Tạo store test với thư mục objects và locks.
2. Tạo object C-104 ở version 7, encode checksum và ghi bền vững.
3. Viết codec đọc/ghi record có object ID, version, length và checksum.
4. Viết helper hash object ID thành tên file an toàn.
5. Viết safe replace dùng sibling temp, xử lý partial write, force và atomic move.
6. Tạo JVM striped lock và stable interprocess lock file cho mỗi object.
7. Viết repository update nhận expectedVersion và mutation.
8. Trong lock, đọc record mới nhất, verify checksum và object ID.
9. So sánh expectedVersion với currentVersion.
10. Nếu khác, trả CONFLICT mà không ghi file.
11. Nếu bằng, áp dụng mutation, tăng version bằng Math.addExact và publish.
12. Viết test hai thread cùng expectedVersion; xác minh một UPDATED và một CONFLICT.
13. Viết test nhiều thread và hai process trên filesystem mục tiêu.
14. Thêm fault injection trước/sau force và atomic move.
15. Thêm idempotency receipt nếu API cần xử lý retry sau timeout.
16. Thêm merge test và domain validation.
17. Ghi metric/log cho conflict, lock wait và commit.

## 40. Tiêu chí nghiệm thu

| Tiêu chí | Kết quả mong đợi |
|---|---|
| Hai request cùng expectedVersion | Chỉ một request commit |
| Request thua | Nhận conflict và currentVersion mới |
| Conflict | Không đổi payload và version |
| Request thắng | Version tăng đúng một |
| Record sau commit | Checksum hợp lệ và object ID chính xác |
| Process khác cùng update | Lock protocol ngăn lost update |
| Lock timeout | Trả BUSY/TIMEOUT, không giả làm conflict |
| Client retry sau timeout | Idempotency key trả lại kết quả cũ nếu đã commit |
| Crash trước publish | Record cũ còn hợp lệ |
| Crash sau publish | Recovery nhận diện record mới hoặc xác minh outcome |
| Hai object khác nhau | Có thể update song song nếu dùng per-object lock |
| Corrupt record | Dừng update và báo integrity failure |
| Version overflow | Từ chối commit, không quay vòng version |

## Kết luận

Để phát hiện hai yêu cầu cập nhật đồng thời cùng một đối tượng, client phải gửi expectedVersion đã đọc và repository phải so sánh nó với version hiện hành bên trong vùng khóa bao trùm read-check-mutate-write-publish. Một request có thể chuyển version 7 thành 8; request còn lại đọc version 8 và nhận conflict mà không thay đổi file. Atomic replace bảo vệ file khỏi trạng thái ghi dở, còn lock bảo vệ critical section và version check bảo vệ ý định cập nhật của client. Khi conflict, client cần đọc lại, merge theo business rule và gửi version mới. Retry của cùng request cần idempotency key riêng. Kiểm thử phải chứng minh invariant bằng hai thread, nhiều thread, hai process và crash injection trên filesystem thực tế.
