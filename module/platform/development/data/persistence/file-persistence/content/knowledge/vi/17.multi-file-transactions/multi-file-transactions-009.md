# Bảo đảm áp dụng lại hoặc hoàn tác có tính lũy đẳng

Một giao dịch nhiều tệp có thể bị gián đoạn sau khi đã thay thế một số tệp nhưng trước khi hoàn tất các tệp còn lại. Khi ứng dụng khởi động lại, recovery phải quyết định tiếp tục áp dụng phần còn thiếu (roll-forward) hoặc hoàn tác những thay đổi đã thực hiện (rollback). Recovery cũng có thể bị dừng lần nữa và phải chạy lại. Vì vậy, mỗi bước áp dụng hoặc hoàn tác cần được thiết kế để chạy lặp mà không làm thay đổi kết quả đã đạt được.

Một thao tác **lũy đẳng (idempotent)** có cùng kết quả quan sát được sau một lần thực hiện hoặc nhiều lần thực hiện với cùng định danh và cùng đầu vào. Trong lưu trữ tệp, điều này thường đòi hỏi transaction ID, trạng thái mong đợi trước/sau, checksum, backup bất biến, journal và thao tác thay thế có thể nhận biết đã hoàn tất.

Lũy đẳng không tự tạo atomicity cho nhiều tệp. Nó giúp recovery tiếp tục an toàn sau crash, còn tính nhất quán mà reader quan sát được vẫn cần publication pointer, generation bất biến, khóa hoặc giao thức reader-aware. Bài học này trình bày cách thiết kế hai hướng roll-forward và rollback để có thể chạy lại sau khi tiến trình dừng ở bất kỳ ranh giới nào.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE, tập trung vào lưu trữ bền vững bằng Java Path, Files, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố và backup. Các ví dụ dùng Java 11 trở lên; codec transaction journal và manifest là thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích lũy đẳng trong apply, undo và recovery.
- Phân biệt retry cùng một transaction với tạo một transaction mới.
- Thiết kế transaction ID, idempotency key và fingerprint đầu vào.
- Lưu before-image, after-image, checksum và precondition cho từng tệp.
- Tạo state machine có quyết định commit/abort bền vững.
- Áp dụng từng replacement theo cách nhận biết đã hoàn tất.
- Hoàn tác an toàn mà không ghi đè thay đổi của một owner mới.
- Chạy recovery nhiều lần và xử lý trạng thái mơ hồ.
- Dùng journal, FileLock và khóa JVM để phối hợp các tiến trình.
- Kiểm thử crash sau mỗi bước apply/undo và chứng minh kết quả ổn định.

## 1. Vì sao recovery phải lũy đẳng?

Giả sử một giao dịch đổi địa chỉ khách hàng cần cập nhật ba tệp:

~~~text
customers/C-1001.json
indexes/by-city.idx
manifest.json
~~~

Writer đã thay thế hồ sơ khách hàng và index, nhưng bị dừng trước khi ghi manifest. Khi recovery chạy, nó không thể giả định toàn bộ giao dịch chưa thực hiện. Hai tệp đầu có thể đã ở trạng thái mới.

Nếu recovery chỉ chạy lại các lệnh một cách mù quáng, nó có thể:

- Thay thế một tệp đã đúng bằng một bản tạm không còn tồn tại.
- Ghi thêm cùng một record journal nhiều lần.
- Tăng counter hoặc sequence thêm lần nữa.
- Xóa một tệp đã được tiến trình khác tạo lại.
- Khôi phục before-image cũ lên trên một thay đổi mới hợp lệ.

Recovery cần kiểm tra trạng thái hiện tại của từng artifact so với trạng thái mà transaction mong đợi. Nếu artifact đã ở trạng thái đích, đánh dấu bước đó hoàn tất. Nếu artifact còn ở trạng thái nguồn, thực hiện thay đổi. Nếu nó ở một trạng thái thứ ba không được transaction dự đoán, dừng và báo conflict thay vì ghi đè.

## 2. Lũy đẳng không có nghĩa là mọi lệnh file đều tự lũy đẳng

Nhiều API file có hành vi khác nhau khi gọi lại:

| Thao tác | Gọi lại có an toàn không? | Lý do |
|---|---|---|
| Ghi đè cùng byte vào cùng tệp | Có thể đạt cùng nội dung, nhưng cần kiểm soát concurrency và truncate | Một lần ghi dở có thể để lại nội dung hỗn hợp. |
| Append một record | Thường không | Retry có thể tạo record trùng. |
| Tạo tệp bằng CREATE_NEW | Không theo nghĩa thành công lặp lại | Lần sau nhận FileAlreadyExistsException. |
| Move tệp tạm sang đích | Không tự động | Lần sau nguồn có thể đã biến mất. |
| Delete tệp | Có thể thiết kế lũy đẳng bằng deleteIfExists | Nhưng phải xác minh đúng transaction sở hữu tệp. |
| Khôi phục backup bằng copy | Không tự động | Có thể ghi đè một trạng thái mới hơn. |
| Ghi COMMIT vào journal | Không tự động | Retry mù có thể tạo record commit trùng. |

Do đó, không thể chỉ chọn một API rồi gọi nó là idempotent. Lũy đẳng là thuộc tính của **giao thức**: nhận diện transaction, kiểm tra trạng thái trước/sau, xử lý retry và ghi nhận tiến độ.

## 3. Định nghĩa trạng thái trước và sau cho từng tệp

Với mỗi file mà transaction thay đổi, ghi lại trạng thái mong đợi:

- Tệp có tồn tại trước transaction không?
- Nếu tồn tại, checksum hoặc version trước là gì?
- Tệp mới dự kiến có checksum/version nào?
- Tệp staging nằm ở đâu?
- Before-image được lưu ở đâu nếu cần rollback?
- Tệp có phải được tạo mới, thay thế hay xóa không?

Ví dụ metadata cho một file replacement:

~~~json
{
  "transactionId": "tx-7b2d...",
  "operation": "REPLACE",
  "target": "customers/C-1001.json",
  "beforeExists": true,
  "beforeSha256": "sha256:old...",
  "afterSha256": "sha256:new...",
  "stagedPath": "staging/tx-7b2d/customer.json",
  "backupPath": "backups/tx-7b2d/customer.json"
}
~~~

Recovery so sánh nội dung thực tế với hai trạng thái đã biết:

| Trạng thái đích hiện tại | Diễn giải | Apply |
|---|---|---|
| Hash bằng afterHash | Replacement đã hoàn tất | Bỏ qua như đã áp dụng. |
| Hash bằng beforeHash | Chưa áp dụng | Kiểm tra staged file rồi thay thế. |
| Không tồn tại, beforeExists=false | Trạng thái ban đầu của file mới | Kiểm tra staged file rồi tạo. |
| Không tồn tại, beforeExists=true | Mất dữ liệu ngoài dự kiến hoặc bước giao thức khác | Dừng, báo conflict/recovery error. |
| Hash khác cả beforeHash và afterHash | Có thay đổi ngoài transaction hoặc corruption | Dừng, không ghi đè. |

So sánh hash phải dựa trên thuật toán và encoding thống nhất. Với file lớn, tính hash streaming. Có thể dùng version/generation cùng hash để tránh nhầm lẫn khi nội dung giống nhau nhưng thuộc một thế hệ khác.

## 4. Transaction ID và idempotency key

**Transaction ID** định danh một lần thực hiện giao dịch lưu trữ. **Idempotency key** định danh yêu cầu nghiệp vụ mà caller có thể gửi lại khi không biết lần trước đã thành công hay chưa.

Ví dụ:

- Caller gửi yêu cầu cập nhật order với idempotency key K.
- Service tạo transaction ID T và ghi ánh xạ K -> T vào journal.
- Caller timeout sau khi storage commit nhưng trước khi nhận phản hồi.
- Caller gửi lại cùng K và cùng payload.
- Service tìm T, kiểm tra trạng thái và trả kết quả đã commit; không tạo giao dịch mới.

Nếu cùng idempotency key nhưng payload fingerprint khác, từ chối yêu cầu. Nếu không, một key có thể vô tình được dùng lại cho một thao tác khác.

Một bảng ánh xạ có thể gồm:

| Trường | Mục đích |
|---|---|
| idempotencyKey | Khóa ổn định từ caller hoặc lớp nghiệp vụ. |
| transactionId | ID duy nhất của giao dịch lưu trữ. |
| requestHash | Fingerprint của payload và tham số có ý nghĩa. |
| state | Trạng thái transaction hiện tại. |
| resultRef | Tham chiếu đến kết quả/manifest đã công bố. |
| createdAt | Thông tin vận hành, không dùng một mình để quyết định commit. |

Không tạo UUID mới mỗi lần retry cùng một yêu cầu mà không kiểm tra idempotency key. Làm vậy biến retry thành một transaction khác và có thể áp dụng nghiệp vụ hai lần.

## 5. State machine: quyết định trước, thực hiện sau

Một giao thức dễ phục hồi cần ghi bền vững quyết định transaction trước khi thực hiện các bước mà recovery phải tiếp tục. Ví dụ:

~~~text
NEW
 |
 v
PREPARING
 |
 v
PREPARED
 | \
 |  \ ABORT_DECIDED
 |   v
 |  UNDOING
 |   |
 |   v
 |  ABORTED
 |
 +---- COMMIT_DECIDED
          |
          v
       APPLYING
          |
          v
       COMMITTED
~~~

Ý nghĩa:

- PREPARING: staging, before-image và metadata đang được tạo.
- PREPARED: mọi dữ liệu cần để apply hoặc undo đã sẵn sàng và được đồng bộ theo protocol.
- COMMIT_DECIDED: quyết định roll-forward đã được ghi bền vững; recovery phải tiếp tục apply.
- APPLYING: các file đang được chuyển sang after-state.
- COMMITTED: tất cả file và publication state đã hoàn tất theo giao thức.
- ABORT_DECIDED: quyết định rollback đã được ghi bền vững.
- UNDOING: các file đang được trả về before-state.
- ABORTED: rollback đã hoàn tất.

Điểm quan trọng là sau COMMIT_DECIDED, recovery không tự ý chuyển sang rollback chỉ vì apply gặp lỗi tạm thời. Nó tiếp tục roll-forward hoặc giữ transaction ở trạng thái cần can thiệp. Tương tự, sau ABORT_DECIDED, recovery tiếp tục undo. Không để nhiều tiến trình tự đưa ra quyết định ngược nhau.

Trước khi có quyết định bền vững, policy có thể chọn abort transaction chưa chuẩn bị xong. Quy tắc đó phải được định nghĩa và lưu đủ thông tin để phân biệt transaction chưa có quyết định với transaction đã commit/abort.

## 6. Chuẩn bị đầy đủ trước khi ghi PREPARED

Trước khi đánh dấu PREPARED, writer cần chuẩn bị mọi dữ liệu recovery có thể cần:

1. Lấy khóa transaction để loại trừ writer/recovery cạnh tranh.
2. Xác minh base generation hoặc version hiện hành.
3. Tạo staged file cho từng thay đổi.
4. Ghi đủ byte, force và đóng staged file.
5. Nếu rollback cần nội dung cũ, tạo before-image/backup bất biến và force nó.
6. Tính size, checksum, format version và dependency cho mỗi file.
7. Ghi transaction manifest mô tả before/after và thứ tự apply/undo.
8. Force transaction manifest.
9. Append PREPARED vào journal và force journal.

Chỉ sau đó transaction mới đủ thông tin để recovery. Nếu backup chưa được ghi bền vững mà writer đã bắt đầu thay thế file gốc, rollback có thể không còn khả thi.

### Before-image phải giữ nguyên

Backup dùng cho undo không được sửa tại chỗ trong khi transaction đang chạy. Đặt nó dưới thư mục riêng theo transaction ID:

~~~text
transactions/
  tx-7b2d/
    manifest.json
    staged/
      customer.json
      index.bin
    before/
      customer.json
      index.bin
~~~

Không xóa thư mục transaction ngay sau khi ghi COMMIT/ABORT nếu còn cần audit, dedup idempotency key hoặc phục hồi từ backup. Retention phải xét thời gian caller có thể retry và chính sách lưu journal.

## 7. Áp dụng một file theo cách lũy đẳng

Với thao tác replace, cách tiếp cận là:

1. Nếu target đã có afterHash, xem như bước apply hoàn tất.
2. Nếu target đang có beforeHash hoặc vắng mặt đúng như trạng thái ban đầu, kiểm tra staged file.
3. Nếu staged file có afterHash, atomic move sang target.
4. Kiểm tra target sau move.
5. Nếu target không khớp beforeHash hoặc afterHash, dừng vì conflict.

Ví dụ Java dưới đây giả định caller đã giữ exclusive transaction lock và path đã được xác thực nằm trong root được quản lý:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;

void applyReplacement(Path target, Path staged,
                      boolean beforeExists,
                      String beforeHash, String afterHash)
        throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash != null) {
        if (currentHash.equalsIgnoreCase(afterHash)) {
            return; // Lần chạy trước đã thay thế thành công.
        }
        if (!beforeExists || !currentHash.equalsIgnoreCase(beforeHash)) {
            throw new IOException("Target changed outside this transaction: " + target);
        }
    } else if (beforeExists) {
        throw new IOException("Expected before-image is missing: " + target);
    }

    requireRegularFile(staged);
    if (!sha256(staged).equalsIgnoreCase(afterHash)) {
        throw new IOException("Staged content does not match transaction manifest");
    }

    Files.move(staged, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

    if (!sha256(target).equalsIgnoreCase(afterHash)) {
        throw new IOException("Applied target failed checksum verification");
    }
}

void requireRegularFile(Path path) throws IOException {
    if (Files.isSymbolicLink(path)
            || !Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Expected a regular file: " + path);
    }
}

String regularFileHashOrNull(Path path) throws IOException {
    BasicFileAttributes attributes;
    try {
        attributes = Files.readAttributes(
                path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException missing) {
        return null;
    }
    if (attributes.isSymbolicLink() || !attributes.isRegularFile()) {
        throw new IOException("Expected a regular file: " + path);
    }
    return sha256(path);
}
~~~

Hàm sha256 được cài bằng MessageDigest và streaming buffer. Mã giả định target/staged nằm trên cùng filesystem và provider hỗ trợ ATOMIC_MOVE. Nếu provider không hỗ trợ atomic move, không tự chuyển sang copy/delete khi transaction yêu cầu thay thế nguyên tử.

Nếu process crash sau move nhưng trước khi ghi progress record, lần recovery tiếp theo đọc target, thấy afterHash và trả về thành công mà không cần staged file nữa. Nếu crash trước move, target vẫn có beforeHash và staged file vẫn còn để retry.

### Không ghi progress trước khi thao tác hoàn tất

Journal record APPLIED cho một file phải được append sau khi replacement đã hoàn tất và đã đạt durability cần thiết. Nếu ghi APPLIED trước move rồi crash, recovery có thể bỏ qua một file chưa được thay thế. Nếu crash sau move nhưng trước APPLIED, trạng thái file/hash giúp recovery nhận ra đã xong.

## 8. Áp dụng các file theo dependency order

Một transaction nhiều tệp có thể có thứ tự apply:

1. Tạo blob/attachment mới.
2. Tạo record mới tham chiếu đến blob.
3. Tạo index mới.
4. Tạo manifest mô tả generation.
5. Công bố pointer.

Mỗi bước phải lũy đẳng riêng. Recovery đi theo thứ tự dependency và bỏ qua bước đã ở after-state. Không áp dụng manifest/pointer trước khi mọi artifact mà nó tham chiếu đã sẵn sàng.

Nếu các file độc lập, có thể apply song song nhưng phải lưu kết quả từng bước và chỉ commit khi tất cả đã hoàn tất. Khi có dependency, giữ thứ tự topo. Khi undo, thường đi theo thứ tự ngược để loại bỏ tham chiếu trước khi xóa payload mà nó trỏ tới.

Một lựa chọn đơn giản hơn là generation bất biến: ghi toàn bộ artifact vào generation mới, rồi chỉ thay một pointer. Khi đó apply lặp chủ yếu là xác minh generation và công bố pointer; không cần thay nhiều file active tại chỗ.

## 9. Undo cũng phải lũy đẳng

Undo không thể chỉ copy backup đè lên target. Target có thể đã được hoàn tác, vẫn ở before-state, hoặc đã bị thay đổi bởi một tác nhân khác. Quy tắc:

- Nếu target đã bằng beforeHash, undo đã hoàn tất; bỏ qua.
- Nếu target bằng afterHash, có thể khôi phục before-image.
- Nếu file ban đầu không tồn tại và target bằng afterHash, xóa target.
- Nếu target không tồn tại và ban đầu cũng không tồn tại, undo đã hoàn tất.
- Nếu target có hash khác beforeHash và afterHash, dừng vì conflict.

Ví dụ cho file đã tồn tại trước transaction:

~~~java
void undoReplacement(Path target, Path backup,
                     String beforeHash, String afterHash,
                     Path restoreTemp) throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash != null) {
        if (currentHash.equalsIgnoreCase(beforeHash)) {
            return; // Đã hoàn tác từ lần chạy trước.
        }
        if (!currentHash.equalsIgnoreCase(afterHash)) {
            throw new IOException("Cannot undo: target has an unexpected version");
        }
    } else {
        throw new IOException("Cannot undo: expected applied target is missing");
    }

    requireRegularFile(backup);
    if (!sha256(backup).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Backup does not match before-image");
    }

    copyAndForce(backup, restoreTemp);
    if (!sha256(restoreTemp).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Restored staging file failed verification");
    }

    Files.move(restoreTemp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

    if (!sha256(target).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Undo result failed checksum verification");
    }
}
~~~

copyAndForce phải ghi vào một tệp tạm thuộc transaction, force nội dung, đóng và xác minh trước khi move. Nếu restoreTemp còn lại sau crash, helper có thể kiểm tra hash và tái sử dụng; nếu nội dung sai, chỉ xóa/recreate khi transaction vẫn giữ lock và đã xác minh file đó thuộc chính transaction.

### Undo một file vốn chưa tồn tại

Nếu manifest ghi beforeExists=false, undo là xóa target chỉ khi nó đúng là after-state do transaction tạo:

~~~java
void undoCreatedFile(Path target, String afterHash) throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash == null) {
        return; // Đã xóa hoặc chưa từng được tạo.
    }
    if (!currentHash.equalsIgnoreCase(afterHash)) {
        throw new IOException("Refusing to delete a file not owned by this transaction");
    }
    Files.deleteIfExists(target);
}
~~~

Nếu target đã bị thay bằng nội dung khác, không xóa. Đây là conflict cần xử lý theo policy. Kiểm tra hash và delete vẫn cần khóa độc quyền; nếu một writer khác có thể thay target giữa hai thao tác, cần khóa hoặc generation bất biến để loại trừ TOCTOU.

## 10. Undo theo thứ tự ngược

Nếu apply theo thứ tự A -> B -> C, undo thường đi C -> B -> A. Ví dụ:

~~~text
Apply:
  1. Tạo attachment
  2. Cập nhật record tham chiếu attachment
  3. Cập nhật index
  4. Công bố manifest

Undo:
  1. Khôi phục manifest/pointer cũ
  2. Khôi phục index cũ
  3. Khôi phục record cũ
  4. Xóa attachment mới nếu không còn tham chiếu
~~~

Thứ tự ngược tránh để metadata đang active tham chiếu đến artifact đã bị xóa. Với một dependency graph phức tạp, tính thứ tự undo bằng cách đảo các cạnh của đồ thị apply. Nếu có vòng phụ thuộc, cần thiết kế transaction protocol khác hoặc gom nhóm các artifact thành một generation được công bố cùng lúc.

## 11. Quyết định commit/abort phải bền vững

Một journal có thể chứa:

| Record | Thời điểm ghi | Ý nghĩa |
|---|---|---|
| BEGIN | Khi tạo transaction | Định danh transaction và base version. |
| FILE_PLAN | Sau khi xác định before/after | Mô tả file, hash, staged path và backup path. |
| PREPARED | Sau khi staged và backup đã force | Đủ điều kiện quyết định. |
| COMMIT_DECIDED | Trước khi apply | Recovery phải roll-forward. |
| FILE_APPLIED | Sau mỗi replacement | Ghi tiến độ; recovery vẫn xác minh file. |
| COMMITTED | Sau mọi apply và publication | Transaction hoàn tất. |
| ABORT_DECIDED | Trước khi undo | Recovery phải tiếp tục rollback. |
| FILE_UNDONE | Sau mỗi undo | Ghi tiến độ undo. |
| ABORTED | Sau mọi undo | Transaction đã được hoàn tác. |

Mỗi record journal cần transaction ID, sequence tăng đơn điệu, length, version và checksum. Append phải xử lý partial write. Force journal sau những record quyết định trước khi dựa vào chúng.

Progress record chỉ là gợi ý để recovery biết đã làm đến đâu; trạng thái file thực tế vẫn phải được xác minh. Điều này xử lý cửa sổ crash sau file move nhưng trước FILE_APPLIED.

## 12. Phân biệt lỗi trước và sau điểm quyết định

| Thời điểm lỗi | Quy tắc recovery |
|---|---|
| Trước PREPARED | Transaction chưa đủ dữ liệu để apply; dọn staging theo ownership sau khi xác nhận không còn writer. |
| Sau PREPARED, chưa có quyết định | Áp dụng policy cố định: abort hoặc chờ quyết định; không tự suy đoán từ tệp staging. |
| Sau COMMIT_DECIDED | Chỉ roll-forward; apply lại các file còn thiếu. |
| Trong APPLYING | So sánh before/after hash từng file rồi tiếp tục. |
| Sau mọi apply, trước COMMITTED | Xác minh toàn bộ after-state và publication, sau đó ghi COMMITTED. |
| Sau ABORT_DECIDED | Chỉ tiếp tục undo theo thứ tự ngược. |
| Trong UNDOING | So sánh before/after hash từng file rồi tiếp tục hoàn tác. |
| Sau mọi undo, trước ABORTED | Xác minh toàn bộ before-state rồi ghi ABORTED. |

Không quyết định commit chỉ vì thấy một vài file mới. Quyết định phải đến từ journal record hợp lệ và bền vững. Nếu journal bị cắt ở cuối, parser có thể bỏ record cuối không hoàn chỉnh theo format; lỗi checksum ở giữa journal cần dừng và phục hồi từ checkpoint/backup.

## 13. Recovery nhiều lần và idempotency của transaction

Recovery có thể chạy như sau:

1. Lấy recovery lock độc quyền để không có hai recovery cùng xử lý một transaction.
2. Parse journal và xác minh sequence/checksum.
3. Xác định state cuối cùng hợp lệ của từng transaction.
4. Kiểm tra transaction manifest, staging và backup.
5. Nếu COMMIT_DECIDED, gọi apply cho từng file theo thứ tự.
6. Nếu ABORT_DECIDED, gọi undo theo thứ tự ngược.
7. Xác minh toàn bộ after-state hoặc before-state.
8. Ghi COMMITTED hoặc ABORTED và force journal.
9. Chỉ cleanup staging/backup khi retention và idempotency window cho phép.
10. Nhả recovery lock.

Nếu recovery crash lần nữa, lần tiếp theo lặp cùng quy trình. Những file đã ở trạng thái đích được bỏ qua. Những file chưa đổi tiếp tục được xử lý. File ở trạng thái ngoài dự kiến tạo conflict, không bị ghi đè tự động.

Recovery phải có timeout, logging và giới hạn retry. Một file hỏng hoặc storage không khả dụng không nên khiến vòng lặp retry vô hạn. Giữ transaction ở trạng thái NEEDS_ATTENTION/RECOVERY_BLOCKED nếu không thể tiếp tục an toàn.

## 14. Ví dụ helper kiểm tra hash

Một helper streaming hash có thể dùng cho before/after verification:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is required by the JRE", impossible);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    StringBuilder hex = new StringBuilder(64);
    for (byte value : digest.digest()) {
        hex.append(String.format("%02x", value & 0xff));
    }
    return hex.toString();
}
~~~

Trong code production, có thể tối ưu chuyển hex mà không gọi String.format cho từng byte. Cần kiểm tra file type, symbolic link, root containment và lock trước khi hash. Hash chỉ xác minh byte so với manifest đáng tin cậy; nó không chứng minh nội dung hợp lệ về nghiệp vụ.

## 15. Trạng thái file và thao tác tạo/xóa

Không phải mọi transaction đều replace file có sẵn. Với file mới:

- Apply: nếu file đã có afterHash, xem là đã tạo; nếu chưa tồn tại, tạo từ staged file; nếu tồn tại với hash khác, báo conflict.
- Undo: nếu file không tồn tại, xem là đã xóa; nếu có afterHash, xóa; nếu có hash khác, báo conflict.

Với file bị xóa:

- Prepare: lưu before-image và force backup trước khi xóa.
- Apply: nếu file đã vắng mặt, xem là đã xóa; nếu hash bằng beforeHash, xóa; nếu hash khác, báo conflict.
- Undo: nếu file đã bằng beforeHash, xem là đã khôi phục; nếu vắng mặt, restore backup; nếu có hash khác, báo conflict.

Với rename, lưu cả source path và target path cùng expected hash. Recovery cần xử lý các trạng thái: source còn/target chưa có; source mất/target có đúng hash; cả hai cùng có; cả hai cùng mất; target có nội dung khác. Không giả định rename lần hai sẽ thành công như lần đầu.

## 16. Lũy đẳng không thay thế khóa và fencing

Hai recovery process cùng chạy có thể cùng thấy target đang ở beforeHash rồi cùng cố apply. Một tiến trình move staged file trước; tiến trình kia có thể thấy staged path biến mất hoặc target đã đổi. Giao thức cần khóa để serialize recovery và writer.

Các lớp phối hợp:

- Khóa JVM để điều phối thread trong cùng process.
- FileLock trên lock file ổn định để phối hợp process khác.
- Transaction ID và fencing/generation để ngăn owner cũ công bố sau khi mất quyền.
- Before/after hash để nhận diện trạng thái đã hoàn tất hoặc conflict.

FileLock không bảo vệ khỏi process không tuân thủ giao thức nếu locking là advisory. Tất cả writer, recovery và công cụ bảo trì phải tuân theo cùng một protocol. Nếu dùng lease trên nhiều host, cần fencing token được kiểm tra tại điểm commit; heartbeat hoặc timestamp không đủ.

## 17. Lỗi sau commit và retry từ caller

Một trường hợp phổ biến:

1. Storage đã ghi COMMITTED và force journal.
2. Service bị dừng trước khi gửi response về caller.
3. Caller timeout và retry cùng yêu cầu.

Nếu service tạo transaction mới, cùng một thao tác nghiệp vụ có thể được áp dụng hai lần. Với idempotency key:

1. Tra cứu key trong journal/idempotency catalog.
2. So sánh requestHash.
3. Nếu key đã COMMITTED, trả kết quả đã lưu.
4. Nếu key đang APPLYING, chờ hoặc trả trạng thái đang xử lý; không tạo transaction mới.
5. Nếu key đã ABORTED, tuân theo policy retry rõ ràng.
6. Nếu key chưa tồn tại, tạo transaction và ghi ánh xạ bền vững.

Giữ idempotency record ít nhất bằng cửa sổ retry của caller và chính sách nghiệp vụ. Xóa key quá sớm có thể khiến một retry muộn bị xem như yêu cầu mới.

Không thể bảo đảm “exactly once” chỉ bằng retry và file writes. Thực tế thường là xử lý at-least-once với transaction ID, idempotency key và thao tác lũy đẳng để tạo hiệu ứng nghiệp vụ một lần.

## 18. Tác dụng phụ bên ngoài và outbox

Một transaction file có thể cần gửi email, phát sự kiện hoặc gọi service khác. Không thể đưa một thao tác mạng tùy ý vào cùng atomic transaction của filesystem. Nếu gửi email rồi crash trước khi ghi trạng thái đã gửi, recovery có thể gửi lại.

Một mẫu phổ biến là transactional outbox:

1. Ghi thay đổi nghiệp vụ và một outbox event vào cùng generation/transaction file protocol.
2. Công bố transaction.
3. Worker đọc outbox event chưa xử lý và gửi với event ID ổn định.
4. Consumer dùng event ID làm idempotency key.
5. Ghi trạng thái giao nhận/ack theo protocol riêng.

Outbox đảm bảo sự kiện không bị tách khỏi trạng thái nghiệp vụ trong storage local; việc giao event có thể lặp, nên consumer vẫn cần dedup/idempotency. Không đánh dấu event đã gửi trước khi nhận được kết quả theo hợp đồng của broker/service.

## 19. Conflict và manual recovery

Nếu target có hash khác cả beforeHash và afterHash, có thể:

- Một writer khác đã thay đổi file mà không tuân thủ lock.
- Operator sửa file thủ công.
- Transaction manifest hoặc backup không khớp.
- Storage corruption hoặc lỗi path mapping.
- Một transaction mới đã được áp dụng nhưng transaction cũ đang recovery.

Trong trường hợp này:

1. Dừng tự động apply/undo transaction liên quan.
2. Giữ journal, staging, backup và file hiện tại.
3. Ghi issue kèm transaction ID, path, expected hash và actual hash.
4. Xác định generation/owner mới nhất và lịch sử commit.
5. Tạo bản sao forensic trước khi can thiệp.
6. Chọn restore, merge hoặc rebase theo quyết định có kiểm toán.
7. Ghi resolution record để recovery không lặp lại cùng conflict.

Không dùng “last writer wins” dựa trên timestamp file. Timestamp không phải thứ tự commit đáng tin cậy.

## 20. Crash matrix cho apply và undo

| Điểm crash | Trạng thái có thể còn lại | Hành vi lần chạy lại |
|---|---|---|
| Sau khi tạo staged file, trước PREPARED | Transaction chưa quyết định | Xác minh owner; dọn hoặc tiếp tục prepare theo policy. |
| Sau PREPARED, trước COMMIT_DECIDED | Đủ dữ liệu nhưng chưa quyết định | Áp dụng policy chưa quyết định, ví dụ abort. |
| Sau COMMIT_DECIDED, trước file đầu tiên | Tất cả file còn before-state | Bắt đầu apply. |
| Sau atomic move, trước FILE_APPLIED | Một file ở after-state | Hash khớp afterHash nên bỏ qua bước đó. |
| Sau một số FILE_APPLIED | Một phần file mới | Tiếp tục apply các file còn before-state. |
| Sau mọi file, trước COMMITTED | Tất cả after-state nhưng journal chưa kết thúc | Verify toàn bộ rồi ghi COMMITTED. |
| Sau ABORT_DECIDED, trước undo | Tất cả hoặc một phần file ở after-state | Bắt đầu undo theo thứ tự ngược. |
| Sau restore backup, trước FILE_UNDONE | File đã ở before-state | Hash khớp beforeHash nên bỏ qua. |
| Sau mọi undo, trước ABORTED | Tất cả before-state | Verify rồi ghi ABORTED. |
| Trong cleanup | Có thể còn temp/backup | Cleanup lặp lại theo ownership và retention. |

Crash matrix phải được viết theo protocol thực tế. Nếu dùng generation pointer thay cho in-place replacement, các trạng thái apply/undo sẽ khác: generation mới có thể tồn tại nhưng chưa được publish, hoặc pointer đã đổi nhưng response chưa được gửi.

## 21. Kiểm thử lũy đẳng và recovery

Không chỉ kiểm thử một lần apply/undo. Hãy gọi lặp nhiều lần và chèn crash tại từng ranh giới:

1. Apply cùng transaction hai lần; trạng thái cuối và hash phải giống nhau.
2. Crash sau move nhưng trước progress record; recovery phải nhận ra file đã apply.
3. Crash sau progress record; recovery không được apply một lần nữa theo cách tạo side effect trùng.
4. Undo cùng transaction hai lần; trạng thái before phải ổn định.
5. Crash sau restore backup nhưng trước FILE_UNDONE; lần sau phải bỏ qua file đã khôi phục.
6. Tạo file mới, apply rồi undo nhiều lần; file phải vắng mặt sau cùng.
7. Xóa file, apply rồi undo nhiều lần; nội dung gốc phải được phục hồi.
8. Thay target bằng hash thứ ba; apply/undo phải dừng và báo conflict.
9. Chạy hai recovery process đồng thời; chỉ một process được điều khiển transaction.
10. Retry cùng idempotency key và cùng payload; không tạo transaction mới.
11. Retry cùng key nhưng payload khác; yêu cầu phải bị từ chối.
12. Dừng service sau COMMITTED nhưng trước response; caller retry nhận lại kết quả cũ.
13. Làm journal tail bị cắt; recovery không được diễn giải record dở dang thành quyết định commit.
14. Làm checksum journal sai ở giữa; recovery phải dừng và yêu cầu phục hồi.

Dùng fault-injection hook hoặc process riêng để dừng tại điểm cụ thể. Kill process không mô phỏng mất điện; durability của journal và file vẫn cần kiểm thử trên filesystem/storage mục tiêu.

## 22. Chỉ số và log vận hành

Theo dõi:

- Số transaction ở PREPARING, PREPARED, APPLYING, UNDOING và trạng thái bị chặn.
- Thời gian apply/undo trung bình và p95/p99.
- Số lần recovery phải bỏ qua bước đã hoàn tất.
- Số conflict before/after hash.
- Số transaction retry theo idempotency key.
- Số journal record bị cắt hoặc checksum sai.
- Dung lượng staging, before-image và retention.
- Số transaction cần can thiệp thủ công.
- Tuổi của transaction chưa kết thúc, nhưng không dùng tuổi đơn lẻ để tự reclaim lock.

Log cần transaction ID, idempotency key đã che/mã hóa theo chính sách, file ID tương đối, sequence và state transition. Không ghi payload nhạy cảm hoặc đường dẫn tuyệt đối nếu không cần thiết.

## 23. Những lỗi thường gặp

### Retry append mà không có event ID

Mỗi lần retry tạo record mới. Dùng transaction/event ID ổn định và dedup khi replay.

### Ghi FILE_APPLIED trước khi thay file

Crash khiến journal nói đã xong dù target còn cũ. Ghi progress sau khi apply và xác minh.

### Chỉ dựa vào progress record

Crash có thể xảy ra sau file move nhưng trước progress. Recovery phải kiểm tra hash trạng thái thực tế.

### Undo mù bằng cách copy backup đè lên target

Target có thể đã thuộc transaction mới. So sánh afterHash/beforeHash và dừng nếu có trạng thái thứ ba.

### Không lưu before-image

Rollback không thể khôi phục nội dung đã bị thay thế. Chuẩn bị backup và force trước khi PREPARED.

### Đổi quyết định commit thành abort khi apply lỗi tạm thời

Sau COMMIT_DECIDED, recovery phải tiếp tục roll-forward hoặc báo blocked. Quyết định không được thay đổi tùy lần chạy.

### Xóa journal/backup ngay sau response

Caller có thể retry sau timeout, hoặc cần audit/recovery. Giữ idempotency record và backup theo retention.

### Nhầm lũy đẳng với atomicity

Apply lặp an toàn không ngăn reader thấy trạng thái giữa chừng. Cần generation/pointer, khóa đọc hoặc transaction-aware reader.

## 24. Quy trình thiết kế

1. Định danh transaction và idempotency key; ràng buộc key với request fingerprint.
2. Liệt kê mọi file, dependency, before-state và after-state.
3. Tạo staged file và before-image; force và xác minh chúng.
4. Ghi transaction manifest và PREPARED bền vững.
5. Ghi quyết định COMMIT_DECIDED hoặc ABORT_DECIDED; không đổi quyết định sau đó.
6. Apply theo dependency order hoặc undo theo thứ tự ngược.
7. Mỗi file step kiểm tra before/after hash để nhận diện đã hoàn tất.
8. Ghi progress sau thao tác thành công; recovery vẫn xác minh file thực tế.
9. Xác minh toàn bộ trạng thái đích rồi ghi COMMITTED/ABORTED.
10. Giữ journal, backup và idempotency key theo retention.
11. Dừng và cách ly khi phát hiện trạng thái thứ ba/conflict.
12. Kiểm thử lặp apply/undo, crash và retry từ caller.

## Bài tập thực hành

Xây dựng một transaction thay thế hai file: customer record và customer index. Mỗi transaction có ID, idempotency key, request hash, beforeHash, afterHash, staged file và before-image. Ghi PREPARED sau khi staging/backup đã force. Ghi COMMIT_DECIDED trước khi apply.

Viết hàm apply cho từng file theo quy tắc: target đã bằng afterHash thì bỏ qua; target bằng beforeHash thì thay bằng staged file; mọi trạng thái khác thì báo conflict. Ghi FILE_APPLIED sau khi move và xác minh. Chèn fault injection ngay sau move nhưng trước progress record, rồi chạy recovery nhiều lần để chứng minh không mất hoặc lặp thao tác.

Tiếp theo, triển khai ABORT_DECIDED và undo theo thứ tự ngược. Nếu target đã bằng beforeHash thì bỏ qua; nếu bằng afterHash thì restore before-image; nếu khác cả hai thì cách ly transaction. Chạy undo hai lần và xác minh hash cuối cùng không đổi.

Cuối cùng, mô phỏng caller timeout sau COMMITTED nhưng trước response. Gửi lại cùng idempotency key và payload, xác minh service trả kết quả transaction cũ. Gửi lại cùng key với payload khác và xác minh bị từ chối. Viết crash matrix, state machine và báo cáo các trường hợp recovery bị chặn cần người vận hành can thiệp.
