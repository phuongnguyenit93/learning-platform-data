# Xác định chính sách khi thao tác nguyên tử không được hỗ trợ

Ghi dữ liệu vào tệp tạm rồi đổi tên sang tệp đích là một kỹ thuật phổ biến để tránh cho reader nhìn thấy nội dung đang được ghi dở. Trong Java NIO, `Files.move` với `StandardCopyOption.ATOMIC_MOVE` yêu cầu provider thực hiện thao tác di chuyển nguyên tử. Nhưng không phải filesystem, network share hoặc provider nào cũng hỗ trợ yêu cầu này. Khi không hỗ trợ, Java có thể ném `AtomicMoveNotSupportedException`.

Ứng dụng lưu trữ bền vững phải có chính sách được xác định trước cho tình huống đó. Nếu tính nguyên tử là điều kiện để bảo vệ dữ liệu, ứng dụng cần dừng thao tác và báo lỗi rõ ràng. Nếu cần tiếp tục trên môi trường không hỗ trợ atomic move, phải dùng một giao thức commit khác có thể phục hồi, chẳng hạn các generation bất biến kết hợp journal commit. Gọi `Files.move` lại mà bỏ `ATOMIC_MOVE` không giữ nguyên bảo đảm ban đầu.

## 1. Phân biệt atomicity, durability và integrity

Ba thuộc tính thường bị gộp thành một khái niệm “ghi an toàn”, nhưng chúng giải quyết các vấn đề khác nhau:

| Thuộc tính | Câu hỏi | Cơ chế thường dùng |
|---|---|---|
| Atomicity | Reader thấy phiên bản cũ hoặc mới, không thấy trạng thái công bố dở dang? | Atomic rename, manifest commit hoặc journal có framing. |
| Durability | Sau khi ứng dụng xác nhận commit, dữ liệu còn sau crash/mất điện theo hợp đồng? | `FileChannel.force`, đồng bộ metadata và bảo đảm của filesystem/thiết bị. |
| Integrity | Byte và ý nghĩa bản ghi có đúng như mong đợi? | Length, checksum, schema version và validation nghiệp vụ. |

`ATOMIC_MOVE` chủ yếu xử lý tính nguyên tử của thao tác đổi tên/di chuyển trong phạm vi provider. Nó không tự đồng bộ dữ liệu xuống thiết bị, không xác minh checksum và không tạo transaction cho nhiều tệp.

Tương tự, `FileChannel.force(true)` yêu cầu đồng bộ nội dung cùng metadata của tệp theo hợp đồng Java, nhưng không biến một lần ghi trực tiếp vào tệp hiện hành thành atomic replace. Một tệp có thể được force thành công nhưng vẫn chứa payload sai do lỗi serialize hoặc logic nghiệp vụ.

## 2. Khi nào atomic move có thể không khả dụng?

Các tình huống thường gặp:

- Provider không triển khai `ATOMIC_MOVE`.
- Tệp tạm và đích nằm trên hai filesystem hoặc volume khác nhau.
- Storage là network filesystem, virtual filesystem hoặc provider tùy chỉnh có semantics hạn chế.
- Môi trường triển khai có hành vi khác máy phát triển.
- Thao tác thay thế một đích đang tồn tại có semantics không giống nhau giữa các provider.

Khi gọi:

```java
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
```

provider có thể ném `AtomicMoveNotSupportedException` nếu không thể đáp ứng yêu cầu nguyên tử. Nếu move có lỗi I/O khác, ứng dụng cũng phải xem trạng thái thao tác là cần được xác minh, thay vì tự suy luận rằng nguồn và đích vẫn nguyên vẹn.

### 2.1. Tệp tạm ở filesystem khác

Ví dụ, ứng dụng tạo temp trong thư mục hệ thống tạm nhưng đích nằm trên volume dữ liệu. Dù cả hai đường dẫn đều hợp lệ, move giữa hai filesystem thường không thể thực hiện như một rename nguyên tử.

Nếu cần atomic move, hãy tạo temp trong thư mục cha của đích hoặc ít nhất trên cùng filesystem/provider. Việc đặt temp cùng thư mục là quy ước dễ kiểm tra nhất:

```java
Path absoluteTarget = target.toAbsolutePath().normalize();
Path parent = absoluteTarget.getParent();
Path temp = Files.createTempFile(
        parent,
        absoluteTarget.getFileName() + ".",
        ".tmp");
```

Điều này loại bỏ một nguyên nhân phổ biến nhưng không bảo đảm provider chắc chắn hỗ trợ `ATOMIC_MOVE`.

### 2.2. Đích đã tồn tại

Theo hợp đồng `Files.move`, khi truyền `ATOMIC_MOVE`, các option khác bị bỏ qua. Nếu đích đã tồn tại, provider quyết định thao tác sẽ thay thế đích hay thất bại. Vì vậy, chỉ thêm `REPLACE_EXISTING` cùng `ATOMIC_MOVE` không tạo ra một bảo đảm portable rằng mọi provider đều thay thế được đích hiện có.

Nếu nghiệp vụ yêu cầu thay thế một tên ổn định, cần kiểm thử đúng provider và filesystem triển khai. Nếu không thể xác nhận semantics cần thiết, hãy dùng generation bất biến và một cơ chế commit khác để xác định phiên bản hiện hành.

## 3. Không âm thầm bỏ ATOMIC_MOVE

Mẫu sau rất dễ xuất hiện:

```java
try {
    Files.move(temp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
} catch (AtomicMoveNotSupportedException unsupported) {
    Files.move(temp, target,
            StandardCopyOption.REPLACE_EXISTING);
}
```

Nhánh fallback đã thay đổi hợp đồng. Lệnh thứ hai không yêu cầu atomicity. Provider có thể phải thực hiện nhiều bước hoặc dùng semantics khác. Nếu xảy ra lỗi giữa chừng, trạng thái nguồn/đích có thể không xác định theo mức mà ứng dụng mong muốn. Reader có thể quan sát file đích chưa hoàn chỉnh hoặc ứng dụng có thể mất phiên bản trước nếu đã truncate hay copy đè.

Vì thế, không được coi fallback trên tương đương với atomic replace. Chỉ dùng move thường nếu nghiệp vụ chấp nhận rõ ràng trạng thái trung gian và đã có giao thức phục hồi riêng. Nếu không, hãy dừng và báo lỗi.

## 4. Chính sách quyết định trước khi ghi

Một chính sách thực tế có thể chia thành bốn trường hợp:

| Điều kiện | Chính sách | Kết quả |
|---|---|---|
| Atomic move là yêu cầu bắt buộc và provider hỗ trợ | Ghi temp, force, atomic move và kiểm tra kết quả. | Publish phiên bản mới theo hợp đồng đã kiểm thử. |
| Atomic move là bắt buộc nhưng provider không hỗ trợ | Fail closed: giữ phiên bản hiện hành, báo lỗi cấu hình/capability. | Không xác nhận commit. |
| Atomic move không hỗ trợ nhưng storage có append + force đáng tin cậy | Dùng immutable generation và journal commit làm nguồn sự thật. | Reader chỉ dùng generation được commit record hợp lệ tham chiếu. |
| Không có atomic move và cũng không có primitive commit/durability đủ tin cậy | Từ chối ghi hoặc chuyển sang storage khác. | Tránh tuyên bố bảo đảm mà môi trường không cung cấp. |

Quyết định này nên được cấu hình và kiểm tra khi khởi động, không chờ đến lúc đang cập nhật dữ liệu quan trọng mới phát hiện. Có thể chạy capability check trên đúng thư mục lưu trữ, nhưng kết quả kiểm tra không thay thế việc xử lý exception ở thao tác thực tế vì filesystem có thể thay đổi.

## 5. Phương án A: fail closed khi atomicity là bắt buộc

Nếu hợp đồng nghiệp vụ nói rằng reader không được nhìn thấy file dở dang, và kiến trúc hiện tại chỉ có atomic rename làm điểm publish, cách đúng là từ chối cập nhật khi provider không hỗ trợ. Không ghi đè tệp hiện hành bằng một thao tác yếu hơn.

### 5.1. Trình tự ghi chuẩn

1. Xác định đường dẫn đích tuyệt đối và thư mục cha.
2. Tạo temp duy nhất trong cùng thư mục.
3. Serialize dữ liệu và ghi hết byte vào temp.
4. Gọi `FileChannel.force(true)` theo yêu cầu durability.
5. Đóng channel.
6. Publish bằng `ATOMIC_MOVE`.
7. Nếu cần bảo vệ tên thư mục qua mất điện, đồng bộ metadata thư mục bằng cơ chế nền tảng đã kiểm thử.
8. Chỉ trả thành công sau khi các bước bắt buộc hoàn tất.

### 5.2. Ví dụ Java

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.write(buffer);
        if (count <= 0) {
            throw new IOException("File write made no progress");
        }
    }
}

static void publishAtomically(Path target, byte[] bytes)
        throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target has no parent directory");
    }

    Path temp = Files.createTempFile(
            parent,
            absoluteTarget.getFileName() + ".",
            ".tmp");
    boolean moved = false;
    IOException failure = null;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }

        // Không tự fallback sang move thường nếu atomic move không hỗ trợ.
        Files.move(temp, absoluteTarget, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        IOException error = new IOException(
                "Storage provider does not support atomic publication",
                unsupported);
        failure = error;
        throw error;
    } catch (IOException error) {
        failure = error;
        throw error;
    } finally {
        if (!moved) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                if (failure != null) {
                    failure.addSuppressed(cleanupFailure);
                } else {
                    throw cleanupFailure;
                }
            }
        }
    }
}
```

Ví dụ tập trung vào việc không hạ cấp semantics và giữ lỗi cleanup dưới dạng suppressed exception. Nếu `Files.move` thành công nhưng bước đồng bộ thư mục sau đó thất bại, phiên bản mới có thể đã được publish nhưng durability của tên chưa được xác nhận. Khi đó kết quả commit cần được ghi nhận là chưa rõ và xử lý qua recovery.

Lưu ý thêm: ví dụ không thể bảo đảm mọi provider thay thế một `target` đã tồn tại, vì semantics đó phụ thuộc provider khi dùng `ATOMIC_MOVE`. Hãy kiểm thử đúng trường hợp đích tồn tại. Nếu yêu cầu thay thế portable hơn, cân nhắc generation bất biến ở phần tiếp theo.

### 5.3. Xử lý lỗi mà không phá phiên bản cũ

Khi nhận `AtomicMoveNotSupportedException`:

- Không xóa hoặc truncate tệp đích hiện hành.
- Giữ lại log chẩn đoán gồm provider, filesystem, source path, target path và operation.
- Dọn temp theo chính sách; nếu cleanup lỗi, ghi nhận file mồ côi để xử lý sau.
- Trả lỗi rõ ràng cho tầng gọi và không xác nhận giao dịch thành công.
- Có thể chuyển ứng dụng sang read-only nếu không còn đường ghi an toàn.

Nếu ứng dụng đang chạy với nhiều writer, quyết định fail-closed phải được áp dụng thống nhất. Không để một instance dùng atomic move còn instance khác âm thầm dùng move thường trên cùng kho dữ liệu.

## 6. Phương án B: immutable generation và journal commit

Khi atomic rename không khả dụng nhưng filesystem vẫn hỗ trợ tạo tệp mới, ghi tuần tự, khóa và `force` theo mức cần thiết, có thể thay việc “thay thế một tên file” bằng việc “công bố một generation mới”.

Ý tưởng:

- Không ghi đè file dữ liệu đang được dùng.
- Mỗi phiên bản mới có tên duy nhất và bất biến sau khi hoàn tất.
- Reader không chọn file chỉ dựa vào tên hoặc thời gian sửa đổi.
- Một journal/commit log có cấu trúc ghi nhận generation nào đã được commit.
- Reader chỉ dùng generation được tham chiếu bởi commit record hợp lệ.

Ví dụ thư mục:

```text
store/
  snapshots/
    account-42-gen-000041-7f3a.snap
    account-42-gen-000042-91bc.snap
  journal/
    account-42.commit-log
  locks/
    account-42.lock
```

File generation 42 có thể tồn tại trước khi commit record được ghi. Trong thời gian đó, nó là file mồ côi/chưa công bố. Reader bỏ qua nó. Sau khi commit record hợp lệ được append và đồng bộ, reader có thể xem generation 42 là phiên bản mới.

### 6.1. Trình tự cập nhật

1. Lấy lock ổn định cho đối tượng hoặc partition.
2. Đọc commit log và xác định generation/sequence mới nhất đã commit.
3. Tạo tên generation mới duy nhất bằng ID ngẫu nhiên hoặc sequence đã khóa.
4. Tạo file generation bằng `CREATE_NEW`, ghi toàn bộ payload và gọi `force(true)`.
5. Nếu hợp đồng yêu cầu chịu mất điện, bảo đảm directory entry của generation file đã bền vững bằng cơ chế đồng bộ thư mục được hỗ trợ trên nền tảng. `force(true)` trên file không cung cấp một cam kết portable cho directory entry của tên mới.
6. Tính hoặc xác minh length và checksum của file generation.
7. Tạo commit record chứa sequence, transaction ID, tên generation, length và checksum.
8. Append commit record vào journal; ghi đủ byte và gọi `force(true)`.
9. Chỉ sau khi commit record được force thành công mới trả kết quả thành công.
10. Reader đọc commit log, xác thực framing/checksum/sequence rồi mở đúng generation được commit tham chiếu.
11. Cleanup các generation chưa tham chiếu hoặc generation cũ chỉ sau khi bảo đảm không còn reader cần chúng.

Không cần rename file generation sang tên khác. Tên duy nhất được tạo ngay từ đầu; commit log điều khiển việc file có được xem là dữ liệu đã công bố hay không.

### 6.2. Cấu trúc commit record

Commit log cần framing để phân biệt record đầy đủ với phần đuôi ghi dở. Ví dụ:

```text
magic | formatVersion | recordLength | sequence
      | transactionId | generationFileName
      | payloadLength | payloadSha256 | recordChecksum
```

Parser cần kiểm tra:

- Magic và format version được hỗ trợ.
- `recordLength` nằm trong giới hạn và đủ byte.
- Checksum của record khớp.
- Sequence tăng đúng quy tắc.
- Transaction ID không bị áp dụng trùng.
- Tên generation là một thành phần hợp lệ trong thư mục dữ liệu dự kiến.
- File generation tồn tại, có đúng length và checksum.
- Bất biến nghiệp vụ của payload được thỏa mãn.

Không tin đường dẫn tùy ý lấy từ commit record. Chỉ chấp nhận filename theo naming policy, resolve dưới thư mục gốc đã cấu hình và kiểm tra nó không thoát khỏi root.

### 6.3. Append commit log trong Java

Đoạn mã sau minh họa phần append dưới lock. `encodeCommitRecord` phải tạo frame có length và checksum; `findLastValidOffset` phải quét journal, xác minh toàn bộ record và trả về offset cuối của prefix hợp lệ. Hai hàm này là thành phần parser/serializer của format, không nên thay bằng `split` hoặc tìm newline tùy tiện.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendCommit(Path lockPath, Path logPath,
                         Commit commit) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock ignored = lockChannel.lock();
         FileChannel log = FileChannel.open(
                logPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

        long validEnd = findLastValidOffset(log);
        if (validEnd < log.size()) {
            // Chỉ cắt phần đuôi được parser xác định là record cuối chưa hoàn chỉnh.
            // Corruption nằm giữa log phải dừng và yêu cầu phục hồi riêng.
            log.truncate(validEnd);
        }

        ByteBuffer frame = encodeCommitRecord(commit);
        log.position(validEnd);
        while (frame.hasRemaining()) {
            int count = log.write(frame);
            if (count <= 0) {
                throw new IOException("Commit log write made no progress");
            }
        }
        log.force(true);
    }
}
```

`Commit`, `encodeCommitRecord` và `findLastValidOffset` đại diện cho model và parser của định dạng cụ thể. Không được triển khai `findLastValidOffset` bằng cách bỏ qua mọi record sai. Chỉ phần đuôi cuối được xác định chắc chắn là chưa ghi đủ cấu trúc mới có thể được xử lý như một lần append chưa hoàn tất. Record cuối có đủ độ dài nhưng checksum sai cũng cần được phân loại theo recovery policy; không tự động bỏ qua nếu chưa xác định được đó là lần ghi chưa commit. Lỗi checksum hoặc sequence ở giữa log phải dừng phục hồi.

Mọi reader và writer phải tuân thủ cùng giao thức khóa/đọc. Cách đơn giản là reader cũng lấy cùng lock độc quyền khi quét commit log; nếu dùng shared lock để tăng khả năng đọc đồng thời, phải xác minh provider hỗ trợ đúng semantics. Trong cùng JVM, các yêu cầu `FileLock` chồng lấn từ nhiều thread có thể ném `OverlappingFileLockException`, nên thường cần thêm khóa trong tiến trình trước khi xin khóa filesystem. Reader chỉ công bố prefix record hoàn chỉnh đã xác minh và không đọc trong lúc writer đang append. Nếu writer chết, lock được giải phóng; reader quét lại log và bỏ phần đuôi chưa hoàn chỉnh.

### 6.4. Trạng thái chưa rõ khi force thất bại

Nếu append đã ghi đủ byte nhưng `force(true)` báo lỗi, caller không thể kết luận chắc chắn commit chưa xảy ra. Khi khởi động lại, commit record có thể còn nguyên, bị cắt hoặc biến mất tùy thời điểm lỗi và storage. Hãy quét journal và xác định trạng thái từ dữ liệu thực tế.

Caller cần retry bằng cùng `transactionId`. Nếu record hợp lệ đã tồn tại, trả lại kết quả cũ; nếu chưa tồn tại, mới thực hiện lại. Cơ chế idempotency ngăn một yêu cầu bị áp dụng hai lần khi phản hồi bị mất.

### 6.5. Cleanup generation chưa commit

Một generation file không được commit record tham chiếu là orphan, nhưng không nhất thiết phải xóa ngay. Cleanup cần:

1. Lấy lock phù hợp.
2. Đọc commit log/manifest để xác định tập generation đang được tham chiếu.
3. Xác minh file không phải generation đang được writer chuẩn bị.
4. Giữ file cần cho điều tra hoặc recovery.
5. Xóa orphan theo retention và ghi log.

Không dùng “tên có sequence thấp hơn” hoặc “file cũ hơn một giờ” làm bằng chứng duy nhất để xóa. Cần xét reader đang mở, backup và quy trình snapshot.

## 7. Phương án C: ghi đè không nguyên tử có kiểm soát

Một số ứng dụng có thể chấp nhận downtime ngắn hoặc trạng thái phục hồi phức tạp hơn. Khi đó có thể thiết kế một quy trình cập nhật không nguyên tử nhưng có backup và recovery journal. Đây là một hợp đồng yếu hơn và phải được mô tả đúng.

Một giao thức có kiểm soát có thể:

1. Chặn reader và writer bằng maintenance lock.
2. Ghi backup đã xác minh của phiên bản hiện hành.
3. Ghi recovery intent vào journal và đồng bộ.
4. Thực hiện copy/replace theo cơ chế provider hỗ trợ.
5. Đọc lại đích, kiểm tra length, checksum và schema.
6. Ghi recovery completion/commit record và đồng bộ.
7. Mở lại reader/writer.

Nếu process chết giữa bước 4 và 6, lần khởi động sau phải đọc recovery journal và quyết định restore backup hoặc hoàn tất cập nhật. Reader không được mở tệp đang ở trạng thái chưa xác định.

Phương án này đòi hỏi nhiều logic phục hồi và có thể làm dịch vụ ngừng đọc trong thời gian cập nhật. Backup cũng phải nằm trên storage đủ tin cậy; nếu backup và đích cùng chịu một lỗi thiết bị, nó không bảo vệ được trước lỗi đó. Không dùng cách này nếu ứng dụng không có thời gian và khả năng kiểm thử đầy đủ các điểm crash.

### 7.1. Move thường không phải atomic fallback

`Files.move(temp, target, REPLACE_EXISTING)` không yêu cầu atomicity. Provider có thể thực hiện theo nhiều bước. Nếu I/O error xảy ra, trạng thái file có thể không xác định theo hợp đồng của API.

Chỉ dùng move thường khi ứng dụng đã có quy trình chặn truy cập, backup, recovery intent, kiểm tra sau ghi và khôi phục. Nếu không có các phần đó, hãy fail closed.

### 7.2. Copy rồi delete cũng không tạo atomic replace

Copy từ temp sang target có thể làm reader nhìn thấy nội dung đích tăng dần. Nếu copy dừng giữa chừng, target có thể là file một phần. Xóa temp sau khi copy cũng không giúp khôi phục target cũ.

Nếu phải copy, reader cần bị chặn trong toàn bộ vùng cập nhật và recovery phải biết phiên bản cũ nằm ở đâu. Không xóa nguồn trước khi đích đã được kiểm tra và commit theo giao thức.

## 8. Chọn phương án theo yêu cầu nghiệp vụ

| Câu hỏi | Nếu câu trả lời là “có” | Hướng lựa chọn |
|---|---|---|
| Reader tuyệt đối không được thấy file đích đang ghi dở? | Atomic visibility là bắt buộc. | Atomic move được xác minh hoặc immutable generation + commit log. |
| Có thể lưu nhiều generation và giữ bản cũ? | Có thể tránh overwrite tại chỗ. | Immutable generation. |
| Filesystem hỗ trợ append, lock và force đủ tin cậy? | Có primitive commit thay thế. | Journal commit có framing và recovery. |
| Ứng dụng chấp nhận dừng đọc trong lúc cập nhật? | Có thể dùng maintenance gate. | Backup + recovery journal, với downtime rõ ràng. |
| Không có primitive đủ tin cậy? | Không thể cam kết commit bền vững. | Từ chối ghi hoặc chuyển sang database/object store phù hợp. |

Đừng chọn fallback chỉ vì nó làm exception biến mất. Hãy chọn theo bảo đảm mà dữ liệu cần có sau crash và theo khả năng thực tế của storage.

## 9. Kiểm tra capability khi khởi động

Ứng dụng có thể kiểm tra atomic move trên đúng thư mục lưu trữ bằng một thử nghiệm nhỏ:

1. Tạo hai tệp thử nghiệm duy nhất trong thư mục dữ liệu.
2. Ghi payload nhỏ và đóng chúng.
3. Thử `Files.move(source, target, ATOMIC_MOVE)` với trường hợp đích chưa tồn tại.
4. Xác minh nội dung và dọn các tệp thử nghiệm.
5. Nếu cần replace một đích đã tồn tại, kiểm tra riêng semantics đó trên provider thực tế.

Không chạy thử nghiệm bằng cách dùng tên file production hoặc thay thế dữ liệu thật. Capability check cũng không bảo đảm mọi lần move sau này thành công; lỗi quyền, volume read-only, thay đổi mount hoặc sự cố storage vẫn có thể xảy ra.

Nếu ứng dụng cần biết capability trước khi nhận traffic, hãy kiểm tra lúc khởi động và từ chối chế độ ghi khi yêu cầu không được đáp ứng. Vẫn phải bắt `AtomicMoveNotSupportedException` ở đường ghi thật để xử lý trường hợp môi trường thay đổi.

## 10. Durability sau publish

Ngay cả khi move nguyên tử thành công, ứng dụng vẫn cần xem xét durability:

- Gọi `force(true)` trên file temp trước khi publish để yêu cầu đồng bộ nội dung và metadata của file.
- Sau rename, metadata thư mục cha có thể cần được đồng bộ để tên mới bền vững qua mất điện.
- Khi tạo file generation hoặc commit log mới, directory entry của tên file cũng có thể cần được đồng bộ trước khi một commit record bền vững tham chiếu đến nó.
- Java chuẩn không cung cấp một cơ chế directory fsync portable hoạt động giống nhau trên mọi hệ điều hành/provider.
- Một số filesystem hoặc thiết bị có thể có cache và semantics riêng; cần hiểu hợp đồng của môi trường triển khai.
- Không trả thành công trước khi các bước durability bắt buộc hoàn tất.

Nếu không thể đồng bộ directory metadata bằng API được hỗ trợ trên nền tảng, phải ghi rõ giới hạn đó trong hợp đồng durability. Không tuyên bố “chống mất điện hoàn toàn” chỉ vì đã gọi `force(true)` và `ATOMIC_MOVE`.

## 11. Kiểm thử chính sách fallback

Kiểm thử phải chạy trên filesystem/provider thực tế, không chỉ trên filesystem của máy phát triển.

| Tình huống | Điều cần xác minh |
|---|---|
| Atomic move được hỗ trợ, target chưa tồn tại | Reader chỉ thấy file sau publish; nội dung đầy đủ. |
| Atomic move được hỗ trợ, target đã tồn tại | Hành vi replace/fail đúng với provider và hợp đồng ứng dụng. |
| Atomic move không được hỗ trợ | Ứng dụng fail closed hoặc chuyển sang commit protocol đã chọn; không âm thầm move thường. |
| Temp và target ở hai filesystem | Lỗi được xử lý như capability/placement issue. |
| Crash khi đang ghi temp | Target cũ vẫn dùng được; temp được nhận diện là orphan. |
| Crash sau force, trước commit | Recovery xác định generation chưa công bố hoặc commit chưa rõ. |
| Crash khi append commit record | Parser chỉ nhận prefix record hợp lệ; phần đuôi chưa hoàn chỉnh không được áp dụng. |
| Force trả lỗi | Caller không nhận thành công; retry cùng transaction ID không tạo giao dịch trùng. |
| Nhiều writer đồng thời | Lock/sequence ngăn commit record xung đột. |
| Cleanup khi writer đang chạy | Không xóa temp/generation đang được sở hữu. |
| Hết dung lượng hoặc quyền bị thu hồi | Lỗi được báo; dữ liệu hiện hành còn phục hồi được. |

Nên chèn fault injection sau từng bước: tạo temp, ghi payload, force, move, append commit, force journal, cập nhật index và cleanup. Kill process không tương đương mất điện; nếu hợp đồng yêu cầu chịu mất điện, cần kiểm thử ở môi trường có thể mô phỏng lỗi storage/power phù hợp.

## 12. Quan sát và vận hành

Khi atomic move không hỗ trợ, log cần giúp xác định chính xác môi trường và trạng thái dữ liệu:

- Operation: publish snapshot, publish manifest hay replace index.
- Provider và loại filesystem nếu có thể xác định.
- Source/temp path và target path đã được rút gọn theo chính sách bảo mật.
- Generation, sequence và transaction ID.
- Exception class và nguyên nhân gốc.
- Fallback policy đã chọn: fail-closed, journal commit hay maintenance recovery.
- Commit state: not committed, committed hoặc outcome unknown.
- Temp/orphan cần cleanup và kết quả cleanup.

Không ghi payload hoặc thông tin nhạy cảm vào log. Không biến `AtomicMoveNotSupportedException` thành cảnh báo rồi tiếp tục như thành công. Đây là tín hiệu cho thấy capability của môi trường không đáp ứng hợp đồng đang yêu cầu.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Bắt `AtomicMoveNotSupportedException` rồi gọi move thường | Hạ cấp atomicity mà caller không biết. | Fail closed hoặc dùng giao thức commit khác. |
| Tạo temp ở thư mục hệ thống tạm | Có thể khác filesystem với đích. | Tạo temp cùng thư mục đích. |
| Cho rằng `REPLACE_EXISTING` bảo đảm replace cùng `ATOMIC_MOVE` | Option khác bị bỏ qua; semantics target tồn tại phụ thuộc provider. | Kiểm thử provider hoặc dùng generation bất biến. |
| Gọi `force` sau khi move nhưng không force file temp | Nội dung có thể chưa được yêu cầu đồng bộ trước publish. | Force temp trước khi publish. |
| Coi atomic move là durability | Rename nguyên tử không tự đồng bộ dữ liệu và thư mục. | Thiết kế force và directory metadata sync theo nền tảng. |
| Ghi generation mới rồi chọn file có tên lớn nhất | Generation có thể chưa commit. | Dùng journal/manifest commit làm nguồn xác định. |
| Append journal nhưng không framing | Không phân biệt được record cuối bị cắt. | Dùng length, version, sequence và checksum. |
| Xóa file cũ ngay sau publish | Reader hoặc recovery có thể vẫn cần phiên bản cũ. | Retention và reader coordination trước cleanup. |
| Coi backup là transaction | Backup có thể chụp các file ở những thời điểm khác nhau. | Backup theo generation/manifest nhất quán. |

## 14. Checklist xác định chính sách

- [ ] Đã xác định atomicity, durability và integrity riêng biệt.
- [ ] Đã xác định provider/filesystem đích có hỗ trợ `ATOMIC_MOVE` hay không.
- [ ] Temp được tạo trên cùng filesystem với đích.
- [ ] Đã kiểm thử cả trường hợp target chưa tồn tại và đã tồn tại.
- [ ] Không âm thầm bỏ `ATOMIC_MOVE` khi exception xảy ra.
- [ ] Nếu atomic move bắt buộc, ứng dụng fail closed khi không hỗ trợ.
- [ ] Nếu dùng immutable generation, tên generation là duy nhất và file bất biến sau khi ghi.
- [ ] Commit log có framing, length, checksum, sequence và transaction ID.
- [ ] Writer và reader tuân thủ cùng giao thức khóa/commit.
- [ ] File generation chỉ được dùng khi có commit record hợp lệ tham chiếu.
- [ ] Recovery phân biệt record cuối bị cắt với corruption ở giữa log.
- [ ] Lỗi `force` được xem là outcome chưa rõ và có quy trình retry idempotent.
- [ ] Cleanup không xóa file đang được writer/reader sử dụng hoặc cần cho recovery.
- [ ] Đã xác định giới hạn directory fsync và storage provider.
- [ ] Đã kiểm thử crash, lỗi I/O, hết dung lượng, nhiều writer và restore.

## Kết luận

`AtomicMoveNotSupportedException` không phải một lỗi có thể bỏ qua bằng cách gọi lại `Files.move` mà không có `ATOMIC_MOVE`. Nó cho biết provider không đáp ứng yêu cầu nguyên tử của thao tác publish. Nếu atomicity là bắt buộc, hãy giữ nguyên phiên bản hiện hành và fail closed. Nếu môi trường có append, lock và force đáng tin cậy, có thể chuyển sang immutable generation kết hợp commit journal để reader chỉ sử dụng dữ liệu đã được công bố bằng record hợp lệ.

Move thường, copy rồi delete hoặc ghi đè trực tiếp đều có semantics yếu hơn và chỉ phù hợp khi ứng dụng có backup, maintenance gate và recovery protocol được kiểm thử. Chính sách phải được chọn từ yêu cầu nghiệp vụ, kiểm tra trên filesystem triển khai và ghi rõ trạng thái commit khi có lỗi. Nhờ đó, ứng dụng Java không đánh đổi tính toàn vẹn dữ liệu chỉ để tiếp tục một thao tác mà storage không thể bảo đảm.
