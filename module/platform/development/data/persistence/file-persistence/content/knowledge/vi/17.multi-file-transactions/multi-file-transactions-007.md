# Thiết kế thứ tự ghi, đồng bộ và công bố trạng thái

Một thao tác nghiệp vụ có thể cần cập nhật nhiều tệp: record chính, index, attachment metadata và manifest. Filesystem thường chỉ cung cấp thao tác thay thế nguyên tử cho từng đường dẫn riêng lẻ. Nếu ứng dụng ghi trực tiếp lần lượt vào nhiều tệp đang hoạt động, reader có thể nhìn thấy một phần dữ liệu mới và một phần dữ liệu cũ khi tiến trình dừng giữa chừng.

Để giữ tính nhất quán, ứng dụng phải định nghĩa thứ tự rõ ràng: chuẩn bị dữ liệu mới, ghi đủ byte, đồng bộ nội dung, xác minh, rồi mới công bố trạng thái cho reader. **Công bố trạng thái (publication) là điểm mà reader được phép xem phiên bản mới là hiện hành.** Các tệp chưa được công bố chỉ là dữ liệu staging, kể cả khi chúng đã được ghi xong.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, phục hồi sự cố và backup. Các ví dụ dùng Java 11 trở lên. Parser/codec manifest và định dạng nghiệp vụ là thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao thay thế nguyên tử một tệp không tạo transaction cho nhiều tệp.
- Xác định dependency giữa payload, index, manifest và pointer công bố.
- Thiết kế thứ tự ghi, `force`, validation và publication.
- Dùng generation bất biến và một pointer để công bố nhiều tệp như một snapshot logic.
- Phân biệt dữ liệu đã ghi, dữ liệu đã đồng bộ và dữ liệu đã được công bố.
- Thiết kế WAL/transaction marker cho cập nhật nhiều đường dẫn có thể thay đổi tại chỗ.
- Xử lý crash tại từng ranh giới và xây dựng recovery idempotent.
- Phối hợp writer bằng khóa trong JVM và khóa liên tiến trình.
- Giữ reader trên cùng một generation và quản lý vòng đời generation cũ.
- Kiểm thử thứ tự ghi, durability, visibility và phục hồi.

## 1. Vì sao thứ tự ghi quan trọng?

Giả sử một đơn hàng được lưu trong ba tệp:

```text
orders/records/O-1001.json       # Trạng thái đơn hàng
orders/indexes/by-customer.idx   # Ánh xạ khách hàng -> đơn hàng
orders/manifest.json             # Mô tả phiên bản dữ liệu đang công bố
```

Khi đơn hàng đổi khách hàng, ứng dụng cần cập nhật cả record và index. Nếu ghi record mới trước rồi crash trước khi cập nhật index, reader có thể thấy record thuộc khách hàng mới nhưng index vẫn liệt kê khách hàng cũ. Nếu cập nhật index trước record, reader có thể tìm thấy một ánh xạ đến trạng thái record chưa được ghi.

Một chuỗi `Files.write(...)` hoặc `Files.move(...)` tuần tự không tự tạo transaction. Nếu mỗi bước thành công riêng lẻ, toàn bộ chuỗi vẫn có thể dừng ở giữa. Vì vậy, thiết kế cần trả lời:

- Tệp nào phải tồn tại trước tệp nào?
- Khi nào byte được yêu cầu đồng bộ xuống storage?
- Khi nào một generation được coi là hoàn chỉnh?
- Một thao tác nào là điểm công bố duy nhất?
- Reader đang chạy sẽ thấy phiên bản cũ hay mới?
- Sau crash, ứng dụng chọn tiếp tục, rollback hay cách ly giao dịch?

## 2. Phân biệt write, sync và publish

Ba trạng thái này thường bị nhầm lẫn:

| Trạng thái | Ý nghĩa | Reader có được xem là phiên bản hiện hành không? |
|---|---|---|
| Đã ghi (written) | API ghi đã nhận byte; dữ liệu có thể còn trong buffer/cache | Không nhất thiết. |
| Đã đồng bộ (synced) | Ứng dụng đã yêu cầu đồng bộ nội dung/metadata theo durability contract | Chưa, nếu chưa công bố. |
| Đã công bố (published) | Pointer/manifest/commit state đã chuyển sang phiên bản mới theo giao thức | Có, sau khi reader xác minh và chọn generation đó. |

Một tệp tạm có thể đã `force(true)` nhưng vẫn chưa được reader dùng. Ngược lại, một pointer mới có thể đã được thay thế nhưng nếu payload chưa được đồng bộ trước đó, publication có thể trỏ đến dữ liệu không bền vững sau sự cố nguồn điện.

Thứ tự thông thường cho mô hình generation là:

```text
Ghi payload mới
      |
      v
Force từng payload
      |
      v
Kiểm tra payload
      |
      v
Ghi và force manifest
      |
      v
Kiểm tra toàn generation
      |
      v
Atomic publish pointer
      |
      v
Reader chuyển sang generation mới
```

Không đổi thứ tự thành publish pointer trước rồi mới ghi payload. Khi đó reader có thể theo pointer đến một generation chưa hoàn chỉnh.

## 3. Atomic move chỉ nguyên tử cho một lần đổi tên

`Files.move(source, target, StandardCopyOption.ATOMIC_MOVE)` có thể công bố một tệp bằng thao tác đổi tên nguyên tử nếu provider hỗ trợ và source/target nằm trong cùng filesystem. Nó không gom nhiều lần move thành một giao dịch.

Ví dụ:

```java
Files.move(recordTemp, recordPath,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
Files.move(indexTemp, indexPath,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

Giữa hai lệnh, reader có thể nhìn thấy `recordPath` mới nhưng `indexPath` cũ. Crash sau lệnh đầu cũng để lại trạng thái hỗn hợp. Atomicity của từng move không tạo atomicity cho cả cặp.

Ngoài ra, khi dùng `ATOMIC_MOVE`, hành vi nếu target đã tồn tại phụ thuộc provider; không nên giả định mọi filesystem đều thay thế target giống nhau. Nếu atomic move không được hỗ trợ, `AtomicMoveNotSupportedException` có thể xuất hiện. Khi tính nguyên tử là yêu cầu bắt buộc, không âm thầm fallback sang copy rồi delete.

## 4. Xây dựng dependency graph trước khi ghi

Trước khi code, liệt kê các artifact và quan hệ phụ thuộc. Ví dụ:

| Artifact | Nội dung | Phụ thuộc |
|---|---|---|
| Record payload | Trạng thái đối tượng | Dữ liệu nghiệp vụ đã xác thực. |
| Attachment metadata | Tham chiếu đến blob/attachment | Blob phải được ghi và kiểm tra trước. |
| Index | Khóa tra cứu -> ID/path/offset | Record payload và metadata đã hoàn tất. |
| Manifest | Danh sách tệp, kích thước, hash, format version | Tất cả artifact thuộc generation. |
| CURRENT pointer | Generation được reader sử dụng | Manifest và toàn bộ generation đã sẵn sàng. |

Dependency graph:

```mermaid
flowchart TD
    A[Validate input] --> B[Write payload files]
    B --> C[Force payload files]
    C --> D[Validate payloads]
    D --> E[Build indexes]
    E --> F[Force indexes]
    F --> G[Write manifest]
    G --> H[Force manifest]
    H --> I[Validate complete generation]
    I --> J[Publish CURRENT]
    J --> K[Readers use new generation]
```

Đồ thị này giúp xác định thứ tự hợp lệ. Nếu index được tạo từ payload, không thể tạo index chính xác trước khi payload đã được xác thực. Nếu manifest chứa checksum index, manifest phải được tạo sau khi index bytes đã cố định.

Với artifact độc lập, có thể ghi song song để tăng throughput, nhưng chỉ khi không có dependency và writer có giới hạn concurrency. Trước publication, phải chờ tất cả tác vụ ghi/force hoàn tất và thu thập mọi lỗi.

## 5. Mô hình generation bất biến

Một cách thiết kế dễ kiểm chứng là ghi mỗi phiên bản vào một thư mục generation mới. Không sửa tại chỗ generation đã công bố.

```text
store/
  CURRENT
  generations/
    g-000041/
      records/
      indexes/
      manifest.json
    g-000042/
      records/
      indexes/
      manifest.json
  locks/
    writer.lock
```

`CURRENT` chứa tên generation hiện hành, ví dụ `g-000042`. Khi tạo phiên bản mới, writer ghi toàn bộ nội dung vào `g-000043`, kiểm tra xong rồi thay `CURRENT`. Điểm công bố chỉ là một lần thay thế pointer.

Ưu điểm:

- Reader không nhìn thấy generation đang xây dựng vì chưa có pointer trỏ đến nó.
- Generation cũ vẫn nguyên vẹn trong khi generation mới được tạo.
- Crash trước publication giữ nguyên `CURRENT` cũ.
- Có thể kiểm tra/rollback bằng cách chọn một generation đã xác minh.
- Index và payload luôn gắn với cùng manifest/generation.

Đổi lại, cần dung lượng staging cho generation mới và chính sách dọn generation cũ. Không xóa generation cũ ngay sau khi thay `CURRENT`, vì reader có thể đã đọc pointer cũ và vẫn đang mở tệp trong generation đó.

## 6. Thứ tự ghi cho generation mới

Một trình tự tổng quát:

1. Lấy writer lock để tránh hai writer cùng công bố dựa trên một `CURRENT` cũ.
2. Đọc generation hiện hành và xác định generation mới.
3. Tạo thư mục staging/generation mới trên cùng filesystem với vùng publish.
4. Ghi từng payload bằng tên cuối cùng bên trong generation chưa công bố.
5. Gọi `force(true)` cho từng file cần durability.
6. Đóng file và xác minh kích thước, checksum, schema, record count.
7. Tạo index từ payload đã xác minh; ghi và force index.
8. Tạo manifest liệt kê toàn bộ file, version, size, checksum và generation.
9. Ghi/force manifest rồi xác minh toàn generation.
10. Ghi pointer tạm trỏ đến generation mới và force pointer tạm.
11. Atomic move pointer tạm sang `CURRENT`.
12. Giữ generation cũ theo retention; nhả writer lock.

Trong generation chưa được công bố, có thể ghi trực tiếp vào tên file cuối cùng vì reader không được truy cập generation đó. Nếu một bước thất bại, đánh dấu generation là incomplete hoặc để recovery dọn sau khi xác định không có writer nào còn sở hữu nó.

### Cùng filesystem

Thư mục staging/generation và `CURRENT` nên nằm trên cùng filesystem nếu cần atomic move. Tạo tệp tạm trong thư mục hệ thống như `/tmp` rồi move sang volume dữ liệu có thể đi qua filesystem khác; provider có thể từ chối `ATOMIC_MOVE` hoặc thao tác không còn có ngữ nghĩa mong muốn.

## 7. Đồng bộ từng tệp trước khi công bố

Ví dụ helper ghi toàn bộ byte và yêu cầu đồng bộ nội dung cùng metadata:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeNewAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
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
}
```

`CREATE_NEW` ngăn ghi đè một artifact đã có trong generation. `force(true)` yêu cầu đồng bộ nội dung và metadata của tệp theo hợp đồng của provider. Với payload rất lớn, có thể đọc/ghi theo buffer thay vì giữ toàn bộ trong `byte[]`; quy tắc quan trọng là phải hoàn tất mọi lần write và force trước khi manifest/pointer tham chiếu đến tệp.

Nếu chỉ cần đồng bộ nội dung, `force(false)` hoặc `DSYNC` có thể phù hợp tùy durability contract. `SYNC` yêu cầu đồng bộ nội dung và metadata theo từng cập nhật; `DSYNC` tập trung vào nội dung. Chọn dựa trên yêu cầu thực tế và benchmark, không giả định chúng tạo transaction.

### Force không đồng bộ entry thư mục một cách portable

`force(true)` trên một file channel yêu cầu đồng bộ nội dung và metadata của chính tệp. Nó không cung cấp một API Java NIO.2 di động để force thư mục cha sau khi tạo generation directory hoặc rename `CURRENT`. Vì vậy, durability của namespace sau mất điện vẫn phụ thuộc filesystem, OS và storage stack. Cần kiểm thử trên nền tảng triển khai và không tuyên bố bảo đảm vượt quá hợp đồng thực tế.

## 8. Ghi manifest sau khi các artifact đã cố định

Manifest thường chứa:

```json
{
  "manifestVersion": 1,
  "generation": "g-000043",
  "files": [
    {
      "path": "records/O-1001.json",
      "size": 512,
      "sha256": "...",
      "formatVersion": 2
    },
    {
      "path": "indexes/by-customer.idx",
      "size": 4096,
      "sha256": "...",
      "formatVersion": 1
    }
  ]
}
```

Manifest được tạo sau khi payload và index đã ghi xong để checksum/kích thước mô tả đúng byte sẽ được công bố. Sau khi ghi manifest, force và parse/validate lại nó. Không tạo manifest sớm rồi tiếp tục sửa payload mà không cập nhật checksum.

Manifest có thể là commit description của generation, nhưng nó chưa nhất thiết là điểm công bố. Nếu reader chỉ dùng generation được `CURRENT` chỉ ra, thì `CURRENT` là publication pointer. Tách hai vai trò này giúp recovery biết một generation hoàn chỉnh nhưng chưa được publish khác với generation đang active.

## 9. Công bố pointer bằng atomic move

Ví dụ sau giả định generation mới đã được ghi, force và kiểm tra xong. `CURRENT` là một tệp nhỏ chứa generation ID:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

void publishCurrent(Path storeRoot, String generationId)
        throws IOException {
    Path temporary = storeRoot.resolve(
            "CURRENT." + UUID.randomUUID() + ".tmp");
    Path current = storeRoot.resolve("CURRENT");

    writeNewAndForce(temporary,
            (generationId + "\n").getBytes(StandardCharsets.UTF_8));

    Files.move(temporary, current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

Đây là một thao tác publication duy nhất. Reader mới mở `CURRENT` sẽ nhận pointer cũ hoặc pointer mới theo semantics atomic move được provider hỗ trợ, thay vì nhìn thấy nội dung pointer đang được ghi từng byte.

### Điều kiện và giới hạn

- Tệp tạm và `CURRENT` phải nằm trên cùng filesystem.
- Provider phải hỗ trợ `ATOMIC_MOVE`; nếu không, thao tác có thể ném `AtomicMoveNotSupportedException`.
- Khi target tồn tại, hành vi thay thế target với `ATOMIC_MOVE` phụ thuộc provider. Phải kiểm thử đúng filesystem và xử lý lỗi rõ ràng.
- Không xóa `CURRENT` trước rồi mới move tệp tạm; khoảng trống giữa hai thao tác có thể làm reader không tìm thấy pointer.
- Không fallback sang copy/delete nếu giao thức cần publication nguyên tử.
- Sau khi move, không xóa generation cũ ngay lập tức.

Nếu provider không thể thay thế `CURRENT` nguyên tử theo cách được yêu cầu, hãy giữ nguyên phiên bản active và báo lỗi. Có thể thiết kế một pointer/slot protocol khác, nhưng phải có commit marker, thứ tự generation và recovery được kiểm thử; không tự chế fallback chỉ bằng cách đổi tên nhiều tệp.

## 10. Reader phải pin một generation

Reader nên đọc pointer đúng một lần cho một thao tác logic, sau đó resolve mọi artifact bên dưới generation đó:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path openCurrentGeneration(Path storeRoot) throws IOException {
    String generationId = Files.readString(
            storeRoot.resolve("CURRENT"), StandardCharsets.UTF_8).trim();

    if (!generationId.matches("g-[0-9]{6}")) {
        throw new IOException("Invalid generation pointer");
    }

    Path generationsRoot = storeRoot.resolve("generations").toRealPath();
    Path generation = generationsRoot.resolve(generationId).normalize();
    if (!generation.startsWith(generationsRoot)
            || Files.isSymbolicLink(generation)
            || !Files.isDirectory(generation,
                    java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Published generation is unavailable");
    }
    return generation;
}
```

Sau khi có `generation`, reader tải manifest và đọc record/index từ chính thư mục đó. Không đọc `CURRENT` lại giữa chừng cho từng file; nếu làm vậy, một thao tác có thể trộn file từ generation cũ và mới.

Với reader chạy lâu, generation đã pin phải được giữ lại cho đến khi reader hoàn tất. Có thể dùng retention đủ dài, reference counting/lease trong JVM hoặc giao thức reader pin liên tiến trình. Một lần đọc pointer ngắn không bảo vệ generation khỏi garbage collector xóa ngay sau đó.

## 11. Khóa writer và tránh lost update

Hai writer có thể cùng đọc `CURRENT=g-000042`, rồi cùng tạo hai generation mới dựa trên cùng một trạng thái. Nếu cả hai lần lượt publish, writer chạy sau có thể ghi đè kết quả của writer trước (lost update).

Để tránh:

1. Lấy khóa JVM để phối hợp thread trong cùng tiến trình.
2. Lấy `FileLock` trên lock file ổn định để phối hợp process khác.
3. Đọc `CURRENT` sau khi đã giữ khóa.
4. Xây dựng generation mới từ trạng thái vừa đọc.
5. Publish pointer.
6. Nhả khóa.

Không xóa lock file sau mỗi giao dịch. `FileLock` là trạng thái khóa của OS gắn với channel; file dùng làm guard nên tồn tại ổn định. Trên filesystem mạng, cần xác minh semantics locking của provider/server.

Nếu rebuild generation tốn thời gian và không muốn giữ writer lock lâu, cần optimistic concurrency: đọc base generation, build ngoài khóa, sau đó lấy khóa, kiểm tra `CURRENT` vẫn bằng base generation; nếu đã đổi, bỏ hoặc rebase kết quả thay vì publish generation dựa trên snapshot cũ.

## 12. Crash matrix cho generation publication

Recovery nên được thiết kế trước khi triển khai. Bảng sau giả định `CURRENT` là publication pointer, generation bất biến và writer không sửa generation cũ:

| Điểm crash | Trạng thái có thể còn lại | Recovery |
|---|---|---|
| Trước khi tạo generation mới | Chỉ generation cũ và `CURRENT` cũ | Tiếp tục dùng generation cũ. |
| Trong lúc ghi payload | Generation mới chưa hoàn chỉnh; `CURRENT` cũ | Bỏ/cách ly generation dở sau khi xác nhận không có writer đang dùng. |
| Sau force payload, trước manifest | Payload mới có thể đầy đủ nhưng chưa được mô tả | Không publish; xác minh hoặc build lại. |
| Trong lúc ghi manifest | Manifest có thể thiếu/hỏng; `CURRENT` cũ | Không dùng generation mới; rebuild manifest hoặc bỏ generation. |
| Sau force manifest, trước pointer temp | Generation mới đã hoàn chỉnh nhưng chưa active | Có thể kiểm tra và tiếp tục publish theo policy; mặc định vẫn dùng generation cũ. |
| Trong lúc ghi pointer temp | `CURRENT` cũ; pointer temp có thể dở dang | Bỏ pointer temp sau khi xác định owner đã kết thúc. |
| Sau force pointer temp, trước move | `CURRENT` cũ; pointer temp hoàn chỉnh | Có thể tiếp tục publication sau validation. |
| Sau atomic move | `CURRENT` trỏ generation mới theo namespace | Kiểm tra pointer/manifest; dùng generation mới nếu hợp lệ. |

Với process crash, kernel vẫn có thể tiếp tục ghi page cache. Với OS crash hoặc mất điện, trạng thái directory entry và cache thiết bị phụ thuộc nền tảng. Sau reboot, không chọn generation mới chỉ vì thư mục tồn tại; phải xác minh manifest, checksum và publication state.

## 13. Recovery và quy tắc chọn generation

Khi khởi động:

1. Đọc `CURRENT` và parse generation ID theo format nghiêm ngặt.
2. Kiểm tra generation directory tồn tại và không phải symbolic link ngoài chính sách.
3. Đọc manifest; xác minh manifest version và generation ID khớp.
4. Kiểm tra file bắt buộc, kích thước, checksum và format.
5. Nếu hợp lệ, chọn generation này.
6. Nếu không hợp lệ, giữ nguyên dữ liệu lỗi để điều tra và tìm generation trước đã được xác minh theo recovery catalog/commit history.
7. Chỉ cập nhật `CURRENT` về generation phục hồi sau khi đã xác minh đầy đủ và dùng cùng publication protocol.

Không chọn thư mục có tên generation lớn nhất một cách mù quáng. Generation có thể mới hơn nhưng chỉ là staging chưa từng được công bố. Cần biết generation nào đã commit, manifest nào hợp lệ và chuỗi predecessor nào được chấp nhận.

Một recovery catalog có thể lưu generation trước, manifest hash và operation ID. Nếu không có catalog, giữ một bản pointer trước hoặc commit journal theo giao thức đã định. Bản pointer backup cũng cần được xác minh, không chỉ tin vì có timestamp cũ hơn.

## 14. Khi không thể dùng generation bất biến: transaction journal

Một số ứng dụng phải cập nhật nhiều đường dẫn cố định mà không thể đổi reader sang thư mục generation. Ví dụ, nhiều công cụ bên ngoài yêu cầu tên file ổn định. Khi đó, cần transaction protocol riêng, thường dựa trên write-ahead log (WAL), backup hoặc staged replacement.

Một giao dịch có thể có các trạng thái:

```text
NEW -> PREPARING -> PREPARED -> APPLYING -> COMMITTED
                    |              |
                    +-> ABORTED <---+
```

WAL ghi các record như:

| Record | Ý nghĩa |
|---|---|
| `BEGIN` | Bắt đầu transaction, ghi transaction ID và base version. |
| `STAGED_FILE` | Tệp mới đã được tạo trong staging, kèm path/size/hash. |
| `PREPARED` | Tất cả staged file đã ghi/force/validate; có thể tiến hành apply. |
| `APPLY` | Một replacement đã được áp dụng; ghi tiến độ nếu recovery cần. |
| `COMMIT` | Toàn bộ thay đổi đã được áp dụng và transaction được xác nhận hoàn tất. |
| `ABORT` | Transaction bị hủy theo policy và trạng thái cũ được phục hồi. |

WAL phải có framing, length giới hạn, sequence, checksum và quy tắc đồng bộ. Mỗi record WAL quan trọng cần được force trước khi ứng dụng dựa vào nó cho quyết định recovery.

### Quy tắc write-ahead

Thông tin cần thiết để phục hồi phải được ghi bền vững trước khi thay đổi mà nó mô tả được công bố. Ví dụ, nếu recovery cần biết tệp cũ nằm ở đâu để rollback, backup hoặc undo record phải được tạo và đồng bộ trước khi thay thế tệp đích.

Nếu chọn roll-forward, toàn bộ staged file cần được force và xác minh trước khi ghi `PREPARED` bền vững. Recovery có thể lặp lại các bước apply từ staged file vì thao tác thay thế được thiết kế idempotent.

### COMMIT là điểm quyết định

Nếu `COMMIT` là record quyết định, nó chỉ được ghi sau khi mọi file replacement đã hoàn tất và trạng thái cần thiết đã được đồng bộ. Reader phải phối hợp với transaction lock/journal để không đọc trạng thái giữa chừng. Nếu reader không kiểm tra transaction state hoặc không giữ read lock, nó vẫn có thể thấy một phần file mới trước `COMMIT`.

Đây là lý do generation bất biến cộng một pointer thường đơn giản hơn cho reader: các tệp mới chưa có tên active, nên reader không cần diễn giải trạng thái giữa chừng.

## 15. Recovery idempotent

Recovery có thể bị dừng giữa chừng và chạy lại. Vì vậy, mỗi bước cần an toàn khi lặp:

- Kiểm tra transaction ID và generation trước khi tạo lại staging.
- Không ghi đè file có nội dung khác mà không xác minh owner/generation.
- Khi apply staged file, kiểm tra checksum đích; nếu đã bằng nội dung mong đợi thì xem bước đó đã hoàn tất.
- Ghi tiến độ bằng sequence/record có checksum để phát hiện log tail bị cắt.
- Không ghi `COMMIT` hai lần theo cách tạo trạng thái mơ hồ; dùng transaction ID và sequence để nhận diện duplicate.
- Chỉ xóa backup/staging sau khi commit đã bền vững và retention cho phép.

Ví dụ logic recovery cho transaction roll-forward:

```text
Đọc WAL và tìm transaction chưa kết thúc
          |
          v
PREPARED record hợp lệ và durable?
    | Không                  | Có
    v                        v
Rollback/bỏ staging      Kiểm tra staged files
                             |
                             v
                    Apply từng replacement idempotent
                             |
                             v
                    Force file đích cần thiết
                             |
                             v
                    Append và force COMMIT
```

Nếu WAL kết thúc bằng record không đầy đủ, parser dừng ở record cuối bị cắt theo quy tắc format; không diễn giải byte dở dang thành `COMMIT`. Lỗi checksum ở giữa log cần cách ly và phục hồi từ checkpoint/backup, không tự bỏ qua tùy tiện.

## 16. Reader consistency trong transaction nhiều tệp

Ngay cả khi writer tuân thủ thứ tự, reader có thể thấy trạng thái hỗn hợp nếu nó mở từng đường dẫn trong lúc writer đang thay thế. Có ba cách chính:

1. **Generation bất biến**: reader pin generation từ pointer và chỉ đọc các file trong generation đó.
2. **Read lock**: reader lấy shared lock cấp dataset trong suốt thao tác; writer cần exclusive lock.
3. **Transaction-aware reader**: reader kiểm tra WAL/manifest/version trước và sau khi đọc, retry nếu generation thay đổi hoặc transaction đang APPLYING.

Generation bất biến thường đơn giản nhất. Read lock phù hợp với kho nhỏ hoặc thao tác ngắn nhưng có thể chặn writer. Transaction-aware reader có thể tăng concurrency nhưng phức tạp, cần version check và retry có giới hạn.

Không giả định reader chỉ cần mở file sau khi writer đã gọi `move`. Nếu reader mở record mới và index cũ trong hai thời điểm khác nhau, nó vẫn có thể trộn phiên bản. Reader phải pin một snapshot hoặc dùng khóa phù hợp.

## 17. Cleanup và garbage collection generation cũ

Sau khi `CURRENT` chuyển sang generation mới, generation trước có thể vẫn đang được reader sử dụng. Cleanup cần xác định an toàn khi nào generation cũ không còn được tham chiếu.

Các chiến lược:

- Giữ tối thiểu N generation gần nhất.
- Giữ generation trong một khoảng retention lớn hơn thời gian đọc tối đa.
- Dùng reader lease/reference count nếu reader có lifecycle rõ.
- Chỉ xóa generation không được `CURRENT`, không được backup catalog và không có reader pin.
- Xóa theo hai bước: đánh dấu retired, chờ grace period, rồi mới xóa.

Trên Windows, file đang mở có thể làm thao tác xóa thất bại tùy sharing mode; trên Unix, unlink có thể thành công nhưng nội dung vẫn tồn tại cho handle đang mở. Không dựa vào một hành vi hệ điều hành duy nhất. Cleanup nên retry có backoff và không xóa generation active.

## 18. Concurrency: hai writer cùng công bố

Một writer lock ổn định giúp serialize việc đọc base generation và publish. Nếu muốn tối ưu bằng cách build song song ngoài khóa:

1. Writer A và B cùng đọc base `g-000042`.
2. Cả hai build generation riêng `g-A` và `g-B`.
3. A lấy writer lock, xác minh `CURRENT` vẫn là `g-000042`, rồi publish.
4. B lấy writer lock và thấy `CURRENT` đã thành `g-A`.
5. B phải rebase/rebuild trên `g-A` hoặc bỏ kết quả; không publish `g-B` dựa trên base cũ.

Đây là optimistic concurrency control. Nếu dữ liệu của A và B có thể merge theo nghiệp vụ, thực hiện merge có version check. Nếu không, yêu cầu một writer duy nhất hoặc tuần tự hóa từ đầu.

## 19. Lỗi thường gặp

### Ghi thẳng từng file active theo thứ tự tùy ý

Crash có thể để reader thấy record mới và index cũ. Xác định dependency graph và một publication point duy nhất.

### Gọi atomic move cho từng file rồi xem cả nhóm là atomic

Mỗi move chỉ bảo vệ một đường dẫn. Dùng immutable generation + pointer hoặc WAL/reader protocol.

### Publish pointer trước khi force payload

Reader có thể dùng generation chưa bền vững. Force và validate mọi artifact trước publication.

### Force manifest nhưng quên index/payload

Manifest có thể mô tả byte chưa được đồng bộ. Đồng bộ từng artifact theo durability contract trước khi manifest tham chiếu đến nó.

### Dùng staging ở filesystem khác

Atomic move có thể không hỗ trợ cross-filesystem. Tạo staging trong cùng storage domain với target.

### Đọc CURRENT nhiều lần trong một request

Request có thể trộn nhiều generation. Đọc một lần và pin generation.

### Xóa generation cũ ngay sau publish

Reader cũ có thể vẫn dùng nó. Dùng retention/reader pin và cleanup có kiểm soát.

### Dùng timestamp để chọn generation mới nhất

Generation mới nhất có thể là staging chưa commit. Dựa trên pointer/commit history và validation.

### Retry khi publication trả lỗi mà không kiểm tra trạng thái

Move có thể đã thành công nhưng phản hồi bị mất hoặc cleanup lỗi. Đọc lại pointer và xác minh transaction ID/generation trước khi retry.

### Xem force là transaction

Force yêu cầu đồng bộ tệp; nó không rollback nhiều tệp và không tạo publication nguyên tử.

## 20. Kiểm thử thứ tự ghi và phục hồi

Kiểm thử cần chèn điểm dừng sau từng bước, không chỉ test happy path:

1. Dừng sau khi tạo generation directory.
2. Dừng sau khi ghi một payload nhưng trước force.
3. Dừng sau force payload nhưng trước index.
4. Dừng sau khi ghi index nhưng trước force.
5. Dừng sau manifest nhưng trước force.
6. Dừng sau khi force/validate manifest nhưng trước pointer temp.
7. Dừng sau khi force pointer temp nhưng trước atomic move.
8. Dừng ngay sau atomic move.
9. Dừng khi cleanup generation cũ.
10. Chạy hai writer cùng base generation.
11. Reader liên tục đọc record và index trong lúc publish; xác minh nó chỉ thấy một generation.
12. Làm hỏng checksum hoặc xóa một file của generation mới; recovery không được publish generation đó.

Phân biệt các loại fault:

- Exception/fault injection kiểm tra xử lý lỗi trong code.
- Process kill kiểm tra recovery khi JVM không chạy cleanup nhưng kernel vẫn sống.
- OS crash/reset và power-loss test kiểm tra thêm filesystem, controller và thiết bị; cần môi trường thử nghiệm an toàn.

Ghi nhận generation mà reader quan sát, manifest hash, transaction ID, điểm fault và trạng thái recovery. Không tuyên bố chống mất điện chỉ dựa trên test kill process.

## 21. Quy trình thiết kế

1. Liệt kê mọi tệp cần thay đổi và dependency giữa chúng.
2. Xác định trạng thái nào reader được phép nhìn thấy.
3. Chọn immutable generation + pointer nếu có thể; dùng WAL nếu phải sửa nhiều đường dẫn cố định.
4. Ghi staged payload, xử lý partial write và force theo durability contract.
5. Tạo index sau payload; tạo manifest sau tất cả artifact.
6. Validate size, checksum, format, generation và reference trước commit.
7. Công bố bằng một pointer/commit record duy nhất theo giao thức.
8. Serialize writer hoặc kiểm tra base generation trước publish.
9. Bảo đảm reader pin snapshot và generation cũ được giữ đủ lâu.
10. Xây dựng recovery idempotent và cleanup staging/old generation.
11. Kiểm thử crash tại mọi ranh giới và trên filesystem triển khai.

## Bài tập thực hành

Xây dựng kho đơn hàng gồm record JSON, index theo customer và manifest. Mỗi lần cập nhật, tạo một generation mới. Ghi record, force, tạo index, force, tạo manifest chứa checksum và source generation, force rồi validate toàn bộ. Cuối cùng ghi `CURRENT.<uuid>.tmp`, force và atomic move sang `CURRENT`.

Viết reader đọc `CURRENT` một lần, xác minh manifest và dùng đúng generation cho record lẫn index. Chạy writer và nhiều reader đồng thời; reader phải luôn thấy một snapshot nhất quán. Giữ generation cũ để reader đang chạy hoàn tất.

Tiếp theo, chèn fault injection sau từng bước ghi/force/publish. Sau mỗi lần crash, khởi động recovery và xác minh `CURRENT` trỏ đến generation hợp lệ. Thử hai writer cùng base generation và bổ sung writer lock hoặc optimistic version check.

Cuối cùng, mô phỏng một thiết kế cập nhật trực tiếp nhiều file bằng WAL. Xây dựng `BEGIN`, `STAGED_FILE`, `PREPARED`, `APPLY` và `COMMIT` record; đảm bảo staged file được force trước `PREPARED`, recovery có thể lặp apply, và reader không đọc trạng thái đang áp dụng. So sánh độ phức tạp, thời gian phục hồi và khả năng kiểm thử với mô hình generation bất biến.
