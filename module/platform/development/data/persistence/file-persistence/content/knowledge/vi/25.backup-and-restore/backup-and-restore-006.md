# Lưu bản sao tách khỏi nơi lưu dữ liệu đang hoạt động

Một bản backup chỉ có ích khi nó vẫn còn truy cập được sau khi nơi lưu dữ liệu chính gặp sự cố. Nếu ứng dụng lưu dữ liệu trong `D:\data\store` và đặt bản sao trong `D:\data\store\backup`, cả hai vẫn có thể mất cùng lúc khi ổ đĩa hỏng, máy chủ bị mất hoặc ransomware mã hóa toàn bộ volume. Tách backup khỏi nơi lưu dữ liệu đang hoạt động nghĩa là đặt bản sao trong một failure domain độc lập, có quyền truy cập, vòng đời và quy trình phục hồi riêng.

Đối với hệ thống Java lưu trữ bằng tệp, backup không đơn giản là copy thư mục đang được ghi. Nếu copy trong lúc writer cập nhật nhiều file, bản sao có thể trộn dữ liệu của hai thời điểm, thiếu manifest hoặc chứa file đã bị truncate. Một quy trình backup đáng tin cậy phải chụp được một trạng thái nhất quán, ghi bản sao vào nơi độc lập, xác minh tính toàn vẹn, công bố bản backup hoàn chỉnh và thường xuyên thử restore.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích failure domain và chọn nơi lưu backup độc lập với data directory.
- Phân biệt backup, snapshot, replication và bản sao làm việc.
- Chọn full, incremental hoặc differential backup theo nhu cầu phục hồi.
- Tạo bản backup nhất quán khi ứng dụng vẫn đang hoạt động.
- Sao chép file vào staging trên backup storage và xác minh checksum.
- Dùng manifest, generation và commit marker để nhận diện backup hoàn chỉnh.
- Tách quyền ghi backup khỏi quyền sửa dữ liệu đang hoạt động.
- Bảo vệ backup bằng encryption, access control và immutable/offline retention.
- Xác định RPO, RTO và thứ tự restore các thành phần phụ thuộc.
- Kiểm thử restore định kỳ thay vì chỉ kiểm tra job backup báo thành công.

## 1. Vì sao backup phải ở failure domain khác?

Failure domain là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một sự cố. Một thư mục khác tên chưa chắc là một failure domain khác.

| Vị trí bản sao | Sự cố vẫn có thể làm mất cả hai? | Mức tách biệt |
|---|---|---|
| Thư mục con trên cùng volume | Lỗi volume, filesystem, host, ransomware | Rất thấp. |
| Thư mục khác trên cùng ổ vật lý | Lỗi ổ, controller, host, ransomware | Rất thấp. |
| Volume khác trên cùng máy | Lỗi host, nguồn điện, quyền admin, ransomware | Một phần. |
| Thiết bị lưu trữ riêng cùng site | Lỗi site, cháy, ngập, truy cập quản trị chung | Tốt hơn nhưng vẫn có rủi ro chung. |
| Máy backup riêng, tài khoản/quyền riêng | Lỗi host nguồn ít ảnh hưởng hơn; credential chung vẫn là rủi ro | Tốt. |
| Bản sao offsite, tài khoản riêng và immutable/offline | Lỗi site hoặc tài khoản nguồn khó tác động đồng thời | Cao hơn. |

Ví dụ, hai đường dẫn `/srv/app/data` và `/srv/app/backup` có thể cùng nằm trên một filesystem. Khi volume đầy, hỏng hoặc bị mã hóa, cả hai đều không còn sử dụng được. Việc tạo thêm thư mục không tạo ra khả năng phục hồi trước lỗi thiết bị.

Một backup destination tốt nên tách nhiều lớp:

- Thiết bị hoặc storage account độc lập với nơi lưu dữ liệu chính.
- Host hoặc site khác khi yêu cầu khôi phục sau sự cố tại chỗ.
- Credential và quyền ghi riêng, tránh để process ứng dụng xóa được mọi bản backup.
- Bản sao immutable hoặc offline để chống xóa/mã hóa lan truyền.
- Quy trình kiểm tra và restore có thể chạy khi hệ thống chính không hoạt động.

Không có một cấu hình duy nhất phù hợp mọi hệ thống. Mức tách biệt cần dựa trên hậu quả khi mất dữ liệu, thời gian phục hồi, chi phí và threat model.

## 2. Backup root không phải là một thư mục con của data root

Một bố cục dễ gây nhầm lẫn:

~~~text
application/
  data/
    active/
    snapshots/
    backup/
~~~

Trong cấu trúc này, backup vẫn nằm dưới cùng vùng dữ liệu. Một thao tác xóa nhầm toàn bộ `data`, lỗi volume hoặc mã độc có quyền ghi vào root có thể xóa cả backup.

Nên tách thành các root có cấu hình và quyền riêng:

~~~text
Primary storage (volume/host A)
  /data-persistence/
    active/
    staging/
    manifests/
    wal/

Backup storage (volume/host/account B)
  /backup-vault/
    repository/
    staging/
    manifests/
    retention/

Offsite or immutable copy (site/account C)
  backup generations copied from vault
~~~

Tên thư mục trong sơ đồ chỉ minh họa. Điều cần xác minh là backup root thực sự nằm trên storage độc lập. Trên Linux có thể kiểm tra mount/filesystem; trên Windows có thể kiểm tra volume/device; với object storage cần kiểm tra account, bucket policy, region và credential.

Đừng để backup path được suy ra bằng cách nối chuỗi từ active path, chẳng hạn `active.resolve("backup")`. Hãy cấu hình hai root độc lập, xác minh chúng không trùng hoặc lồng nhau theo policy, rồi kiểm tra failure domain trong môi trường triển khai.

## 3. Backup, snapshot và replication khác nhau thế nào?

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| Backup | Giữ bản sao có thể dùng để phục hồi sau mất mát hoặc hỏng dữ liệu | Cần quản lý retention, integrity và restore. |
| Snapshot | Ghi nhận trạng thái tại một thời điểm, thường nhờ filesystem/storage | Có thể cùng thiết bị hoặc cùng failure domain với dữ liệu chính. |
| Replication | Sao chép thay đổi sang nơi khác để tăng availability hoặc giảm RPO | Lỗi logic, xóa nhầm và ransomware có thể được replicate. |
| Working copy/cache | Bản sao phục vụ truy cập hoặc hiệu năng | Không nhất thiết có lịch sử hoặc khả năng phục hồi. |

Replication không thay thế backup. Nếu ứng dụng xóa nhầm một file và replica đồng bộ thao tác xóa, bản sao cũng có thể mất file đó. Nếu dữ liệu bị mã hóa hoặc bị ghi hỏng, replication có thể truyền trạng thái hỏng sang replica.

Snapshot trên cùng storage có thể giúp rollback nhanh sau một thao tác lỗi, nhưng không bảo vệ trước mất thiết bị hoặc sự cố site. Có thể dùng snapshot làm nguồn tạo backup, nhưng bản backup cuối cùng vẫn phải được chuyển tới failure domain độc lập.

## 4. Chọn chiến lược full, incremental và differential

### Full backup

Full backup sao chép toàn bộ tập dữ liệu cần phục hồi tại một thời điểm.

Ưu điểm:

- Restore đơn giản, ít phụ thuộc chuỗi backup trước.
- Là điểm nền rõ ràng cho các backup incremental tiếp theo.

Chi phí:

- Tốn dung lượng và thời gian copy hơn khi dữ liệu lớn.

### Incremental backup

Incremental backup chỉ lưu thay đổi kể từ backup thành công gần nhất (full hoặc incremental).

Ưu điểm:

- Tiết kiệm dung lượng và thời gian copy hằng ngày.
- Phù hợp dữ liệu lớn, thay đổi nhỏ.

Chi phí:

- Restore phải có full base và mọi incremental cần thiết theo đúng thứ tự.
- Một mắt xích hỏng có thể làm chuỗi restore không dùng được.
- Phải quản lý deletion/tombstone và generation chính xác.

### Differential backup

Differential backup lưu thay đổi kể từ full backup gần nhất.

Ưu điểm:

- Restore cần full base và differential mới nhất.
- Ít mắt xích hơn incremental.

Chi phí:

- Dung lượng differential tăng dần cho đến full backup kế tiếp.

| Chiến lược | Dung lượng thường dùng | Số thành phần cần restore |
|---|---|---|
| Full | Cao | Một full generation. |
| Incremental | Thấp hơn mỗi lần chạy | Full base + chuỗi incremental. |
| Differential | Tăng dần sau full | Full base + differential gần nhất. |

Đừng chọn chỉ theo dung lượng. Hãy tính cả thời gian restore, xác suất một phần backup bị hỏng, số file nhỏ, băng thông offsite và năng lực vận hành.

## 5. Xác định dữ liệu nào thuộc một backup generation

Một backup cần mô tả chính xác tập file tạo thành trạng thái nhất quán. Không nên chỉ copy mọi file mà directory listing tình cờ trả về.

Một generation có thể gồm:

- Manifest/root xác định generation hiện hành.
- Snapshot data files.
- Index tương ứng với snapshot.
- WAL hoặc checkpoint cần thiết để replay.
- Metadata format version và checksum.
- Tombstone/deletion metadata nếu cần để restore không resurrect dữ liệu đã xóa.
- Thông tin key ID hoặc encryption metadata, không phải secret key thô.

Manifest của backup phải chỉ ra:

- Backup ID và generation.
- Thời điểm chụp trạng thái.
- Nguồn snapshot/generation nào.
- Danh sách file tương đối, kích thước và checksum.
- Loại backup (full/incremental/differential).
- Backup base và dependency chain nếu có.
- Format version và thuật toán checksum/encryption.
- Trạng thái xác minh và commit.

Một backup có đủ byte nhưng thiếu manifest hoặc thiếu một segment cần thiết vẫn có thể không restore được.

## 6. Tạo bản backup nhất quán khi ứng dụng đang chạy

Copy file trực tiếp trong lúc writer đang sửa dữ liệu có thể tạo bản sao không nhất quán. Ví dụ:

1. Backup worker copy file data ở trạng thái cũ.
2. Writer cập nhật manifest sang generation mới.
3. Backup worker copy index của generation mới.
4. Bản backup chứa data cũ nhưng index mới.

Mỗi file có thể đọc được riêng lẻ, nhưng tập file không thuộc cùng một trạng thái logic.

Các chiến lược tạo consistency:

### Dùng immutable generation

Writer ghi generation mới vào thư mục riêng, xác minh và publish pointer. Backup pin một generation đã publish, rồi copy đúng các file thuộc generation đó. Vì nội dung generation không thay đổi, backup có thể đọc trong khi hệ thống tiếp tục ghi generation tiếp theo.

### Quiesce writer và checkpoint

Tạm ngừng nhận ghi, flush buffer, force các file cần thiết, ghi checkpoint/manifest, sau đó tạo bản sao. Khi đã chụp được điểm nhất quán, writer có thể tiếp tục.

### Dùng snapshot của filesystem/storage

Storage provider có thể tạo snapshot ở mức volume. Cần hiểu snapshot đó là crash-consistent hay application-consistent. Nếu ứng dụng có nhiều file liên quan, phải flush/checkpoint hoặc dùng hook của ứng dụng trước khi snapshot.

### Dùng WAL-aware backup

Chụp checkpoint cùng WAL segment cần thiết để replay. Backup phải ghi rõ sequence/LSN bắt đầu và kết thúc, không xóa WAL trước khi backup generation được xác minh và retention policy cho phép.

Không coi việc copy nhiều file tuần tự là một transaction. Cần có một ranh giới consistency được xác định trước.

## 7. Giao thức backup cho immutable generation

Một quy trình mẫu:

1. Đọc manifest/current pointer một lần và pin generation cụ thể.
2. Xác minh generation đã publish và checksum metadata hợp lệ.
3. Tạo backup staging directory trên backup storage.
4. Copy đúng danh sách file được manifest tham chiếu.
5. Tính checksum khi copy và xác minh bản copy bằng cách đọc lại.
6. Ghi backup manifest, dependency và metadata encryption.
7. Force file/manifest theo durability contract.
8. Ghi commit marker sau khi mọi file đã được xác minh.
9. Publish staging generation vào backup repository.
10. Gửi bản sao sang offsite/immutable storage.
11. Ghi audit và giải phóng reader/generation pin.

Nếu source generation có thể bị garbage collector xóa trong khi backup đang copy, phải giữ lease/pin đến khi backup hoàn tất. Không chỉ đọc tên generation rồi giả định nó sẽ còn tồn tại.

## 8. Tổ chức backup repository

Một repository có thể được tổ chức theo backup ID duy nhất:

~~~text
backup-vault/
  repository/
    full-2026-12-01T020000Z-a81f/
      manifest.json
      data/
      indexes/
      wal/
      COMMITTED
    incremental-2026-12-02T020000Z-b20d/
      manifest.json
      data/
      COMMITTED
  staging/
    backup-a81f.tmp/
  quarantine/
  audit/
~~~

Tên generation không phải nguồn sự thật duy nhất. Manifest phải mô tả ID, loại backup, base generation, file inventory, checksum và trạng thái. Dùng ID không trùng lặp để tránh ghi đè backup cũ.

Không đặt backup repository trong active data root. Nếu bắt buộc phải có một cache backup cục bộ để tăng tốc, phải coi đó là bản sao phụ và vẫn có bản độc lập ở nơi khác.

## 9. Manifest và commit marker

Backup manifest nên được ghi sau khi xác định đầy đủ inventory. Ví dụ:

~~~json
{
  "formatVersion": 1,
  "backupId": "full-a81f",
  "backupType": "FULL",
  "sourceGeneration": 105,
  "createdAt": "2026-12-09T02:00:00Z",
  "files": [
    {
      "path": "data/segment-0001.bin",
      "size": 8388608,
      "sha256": "..."
    },
    {
      "path": "indexes/orders.idx",
      "size": 131072,
      "sha256": "..."
    }
  ],
  "committed": true
}
~~~

Đây là ví dụ định dạng, không phải schema bắt buộc. Nếu manifest có trường `committed`, chỉ đặt true khi tất cả file đã copy và verify. Một commit marker riêng được tạo cuối cùng cũng có thể dùng để phân biệt staging dở dang với backup đã publish.

Restore phải kiểm tra manifest và marker trước khi đọc payload. Nếu marker thiếu, manifest lỗi hoặc một file không khớp checksum, backup generation không được coi là hợp lệ.

Manifest cũng cần được bảo vệ khỏi chỉnh sửa trái phép. Có thể ký manifest hoặc dùng HMAC với key được giữ tách biệt. Checksum phát hiện lỗi ngẫu nhiên; chữ ký/HMAC giúp phát hiện việc một actor không có key sửa manifest.

## 10. Copy file bằng FileChannel và tính SHA-256

Ví dụ Java 11 dưới đây copy một file bất biến sang backup destination, đồng thời tính SHA-256 trên byte nguồn đã copy. Giả định source thuộc generation bất biến đã pin và destination nằm trên backup storage:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String copyAndSha256(Path sourcePath, Path destinationPath)
        throws IOException {
    MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is required by the JRE",
                impossible);
    }

    boolean destinationCreated = false;
    try (FileChannel source = FileChannel.open(
                 sourcePath, StandardOpenOption.READ);
         FileChannel destination = FileChannel.open(
                 destinationPath, StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
        destinationCreated = true;

        long expectedSize = source.size();
        long position = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

        while (position < expectedSize) {
            int chunkSize = (int) Math.min(
                    buffer.capacity(), expectedSize - position);
            buffer.clear();
            buffer.limit(chunkSize);

            while (buffer.hasRemaining()) {
                int count = source.read(buffer, position);
                if (count < 0) {
                    throw new IOException("Source was truncated during backup");
                }
                if (count == 0) {
                    throw new IOException("Source read made no progress");
                }
                position += count;
            }

            buffer.flip();
            digest.update(buffer.asReadOnlyBuffer());
            while (buffer.hasRemaining()) {
                int count = destination.write(buffer);
                if (count == 0) {
                    throw new IOException("Backup write made no progress");
                }
            }
        }

        if (source.size() != expectedSize) {
            throw new IOException("Source size changed during backup");
        }
        destination.force(true);
        return toHex(digest.digest());
    } catch (IOException | RuntimeException failure) {
        if (destinationCreated) {
            try {
                java.nio.file.Files.deleteIfExists(destinationPath);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}

String toHex(byte[] bytes) {
    StringBuilder result = new StringBuilder(bytes.length * 2);
    for (byte value : bytes) {
        result.append(String.format("%02x", value & 0xff));
    }
    return result.toString();
}
~~~

Hàm dùng `CREATE_NEW` để không ghi đè một file backup đã tồn tại. Nếu copy thất bại sau khi tạo destination, nó cố xóa file dở dang; nếu cleanup cũng lỗi, lỗi cleanup được giữ dưới dạng suppressed exception.

Hàm này không tạo snapshot nhất quán cho một source mutable. Kiểm tra size trước/sau không phát hiện trường hợp nội dung bị ghi đè nhưng giữ nguyên kích thước. Vì vậy, chỉ dùng với immutable generation hoặc source đã được quiesce/lock theo protocol. Với backup nhiều file, consistency phải được đảm bảo ở cấp generation/manifest, không phải chỉ từng file.

## 11. Xác minh checksum sau khi copy

Checksum được tính trên nguồn trong lúc copy cần được so sánh với checksum đọc lại từ destination. Điều này phát hiện lỗi ghi, truyền tải hoặc hỏng dữ liệu trong quá trình backup.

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
        throw new IllegalStateException(impossible);
    }

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[64 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return toHex(digest.digest());
}

void verifyCopy(Path backup, String expectedHash)
        throws IOException {
    String actualHash = sha256(backup);
    if (!MessageDigest.isEqual(
            expectedHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
            actualHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
        throw new IOException("Backup checksum mismatch: " + backup);
    }
}
~~~

Nếu manifest đã lưu checksum nguồn, restore/verification có thể kiểm tra trực tiếp file backup với checksum đó. Kiểm tra lại theo lịch giúp phát hiện bit rot hoặc lỗi storage xảy ra sau ngày backup.

SHA-256 phù hợp để phát hiện thay đổi nội dung. Nếu cần chống sửa đổi có chủ ý, checksum không đủ vì actor có thể sửa cả file lẫn checksum trong manifest. Dùng chữ ký số hoặc HMAC với key được bảo vệ riêng.

## 12. Ghi manifest và công bố backup hoàn chỉnh

Không ghi manifest cuối cùng ngay từ đầu rồi để restore tưởng rằng backup đã sẵn sàng. Dùng thư mục staging trên backup destination:

1. Tạo backup ID duy nhất trong `backup-vault/staging`.
2. Copy tất cả file vào staging.
3. Verify kích thước và checksum từng file.
4. Ghi manifest tạm, force file.
5. Ghi commit marker cuối cùng, force file.
6. Đóng mọi channel.
7. Atomic move thư mục staging sang repository nếu provider hỗ trợ.

Ví dụ publish directory:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publishBackup(Path stagingDirectory, Path finalDirectory)
        throws IOException {
    if (Files.exists(finalDirectory)) {
        throw new IOException("Backup ID already exists: " + finalDirectory);
    }

    try {
        Files.move(stagingDirectory, finalDirectory,
                StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
                "Backup publication requires atomic move on this filesystem",
                unsupported);
    }
}
~~~

Staging và final directory phải nằm trên cùng filesystem để có thể atomic move. Nếu provider không hỗ trợ, không tự động copy-then-delete rồi coi đó là atomic publish; hãy dùng protocol riêng có commit marker và recovery rõ ràng.

Kiểm tra `Files.exists(finalDirectory)` trong ví dụ chỉ giúp báo sớm; nó không loại bỏ race với publisher khác. Dùng backup ID duy nhất, lock/ownership cho repository và xử lý collision từ thao tác move. Không cho hai worker publish cùng một backup ID.

Atomic move bảo đảm tính nguyên tử của thay đổi tên theo provider, nhưng không tự bảo đảm directory entry đã bền vững qua mất điện. Nếu durability của rename là yêu cầu, phải dùng cơ chế đồng bộ phù hợp filesystem/OS triển khai và kiểm thử trên môi trường thực tế. Java NIO không có cách force directory portable cho mọi provider.

Với object storage, không có thao tác rename directory như filesystem. Upload vào prefix duy nhất, verify từng object, rồi tạo manifest/commit object cuối cùng. Reader chỉ chấp nhận prefix có commit object hợp lệ.

## 13. Không để backup process có quyền xóa mọi bản backup

Nếu ứng dụng chính có quyền ghi/xóa toàn bộ backup repository, một lỗi trong ứng dụng hoặc ransomware có thể xóa cả dữ liệu chính lẫn backup.

Tách identity và quyền:

- Ứng dụng có quyền đọc active data và ghi staging backup theo scope cần thiết.
- Backup service có quyền finalize/retention nhưng không cần quyền sửa active data.
- Restore operator có quyền đọc backup và ghi vào recovery environment.
- Xóa backup cũ cần policy/identity riêng, audit và giới hạn số generation.
- Offsite/immutable vault dùng credential không hiện diện trên host ứng dụng.

Không lưu secret key, cloud credential hoặc password backup trong cùng thư mục backup. Dùng secret manager hoặc cơ chế quản lý key độc lập. Không log token/credential trong thông báo lỗi.

## 14. Bảo vệ backup khỏi ransomware và xóa nhầm

Một backup có thể bị phá hủy nếu attacker có cùng quyền ghi/xóa như ứng dụng. Các biện pháp:

- Immutable retention/WORM khi storage hỗ trợ.
- Object lock hoặc retention lock có policy quản trị riêng.
- Bản offline/removable được ngắt kết nối sau khi ghi và xác minh.
- Credential riêng, quyền tối thiểu và MFA cho thao tác quản trị.
- Không mount backup vault với quyền ghi rộng trên host ứng dụng.
- Audit mọi thao tác delete, overwrite, retention change và restore.
- Cảnh báo khi số lượng backup giảm bất thường hoặc retention bị thay đổi.

Immutable không có nghĩa không bao giờ xóa được. Nó có nghĩa dữ liệu không thể bị thay đổi/xóa trước thời hạn đã được policy bảo vệ, kể cả khi credential ứng dụng bị lộ. Cần thử nghiệm quyền thực tế và quy trình hết hạn retention.

## 15. Mã hóa và quản lý khóa

Backup thường chứa toàn bộ dữ liệu nhạy cảm của ứng dụng. Bảo vệ backup cần:

- Mã hóa khi truyền từ primary storage sang backup storage.
- Mã hóa khi lưu trên backup destination.
- Quản lý key encryption tách khỏi backup payload.
- Có key ID/version trong manifest để biết cần key nào khi restore.
- Có quy trình rotate key mà vẫn giải mã được backup cũ trong thời hạn retention.
- Giới hạn ai có quyền decrypt và ghi audit.

Nếu dùng envelope encryption, data key mã hóa payload và được bọc bởi key quản lý trong KMS/secret system. Không lưu plaintext data key cạnh payload. Nếu key mất, backup mã hóa có thể không phục hồi được; vì vậy cần backup/escrow key theo policy bảo mật độc lập.

Checksum và encryption giải quyết vấn đề khác nhau. Checksum phát hiện thay đổi byte; encryption bảo vệ confidentiality; authentication tag hoặc chữ ký/HMAC giúp phát hiện sửa đổi có chủ ý.

## 16. Tách backup local, offsite và offline

Một chiến lược nhiều lớp có thể gồm:

1. Backup local trên thiết bị riêng để restore nhanh.
2. Backup offsite ở site hoặc region khác để phục hồi khi site chính mất.
3. Backup offline hoặc immutable để chống ransomware và credential compromise.

Không nhất thiết mọi bản sao phải được tạo cùng thời điểm hoặc có cùng retention. Bản local có thể giữ nhiều generation gần nhất; offsite giữ lâu hơn; offline giữ các mốc định kỳ.

Một cách nhớ phổ biến là quy tắc 3-2-1: có ít nhất ba bản dữ liệu, trên hai loại media/storage khác nhau, một bản ở offsite. Có thể tăng cường thành 3-2-1-1-0: thêm một bản offline/immutable và không chấp nhận lỗi chưa được kiểm tra trong backup verification/restore test. Đây là hướng dẫn thiết kế, không thay thế phân tích rủi ro và yêu cầu cụ thể.

## 17. Full và incremental backup cần manifest dependency

Với incremental backup, manifest cần ghi base ID và thứ tự:

~~~text
FULL-100
  |
  +--> INC-101
         |
         +--> INC-102
                |
                +--> INC-103
~~~

Để restore trạng thái của INC-103, phải có FULL-100 và toàn bộ incremental 101, 102, 103 hợp lệ theo đúng thứ tự. Không xóa FULL-100 chỉ vì nó cũ nếu incremental còn phụ thuộc nó.

Một manifest incremental nên ghi:

- Base full backup ID.
- Parent incremental ID (nếu format chain yêu cầu).
- Sequence/generation range.
- Danh sách file mới/thay đổi.
- Tombstone/deletion list.
- Checksum cho từng object và manifest.
- Commit marker.

Retention engine phải tính dependency graph. Nếu xóa một base, cần tạo full mới hoặc chứng minh mọi child đã được hợp nhất vào một generation độc lập.

## 18. Xử lý file bị xóa hoặc đổi tên trong incremental backup

Chỉ copy file mới/đã thay đổi là chưa đủ. Incremental backup phải ghi nhận file đã bị xóa, đổi tên hoặc thay thế.

Có thể dùng tombstone:

~~~json
{
  "backupId": "inc-103",
  "baseBackupId": "full-100",
  "deletedPaths": [
    "data/segment-0004.bin"
  ],
  "renamed": [
    {
      "from": "indexes/orders-old.idx",
      "to": "indexes/orders.idx"
    }
  ]
}
~~~

Restore áp dụng full base, incremental theo thứ tự, rồi áp dụng tombstone/rename tương ứng. Nếu không có deletion record, restore có thể làm dữ liệu đã xóa xuất hiện trở lại.

Đường dẫn trong manifest phải là path tương đối đã chuẩn hóa và được kiểm tra không thoát khỏi restore root. Không tin path tùy ý trong backup archive.

## 19. Restore vào môi trường cô lập trước

Không restore đè trực tiếp lên active directory khi chưa xác minh backup. Quy trình an toàn:

1. Chọn backup generation và dependency chain.
2. Kiểm tra manifest, commit marker, signature/HMAC và checksum.
3. Lấy encryption key cần thiết từ nguồn tin cậy.
4. Restore vào một thư mục mới, cô lập.
5. Giải mã và kiểm tra mọi file.
6. Chạy parser/schema validation và consistency check.
7. Replay WAL nếu backup protocol yêu cầu.
8. Kiểm tra generation, record count và application invariants.
9. Chạy smoke test trên bản restore.
10. Chỉ sau khi đạt mới publish/đổi pointer sang restored generation.

Giữ active data cũ cho đến khi restored generation được xác minh và có kế hoạch rollback. Nếu restore thất bại giữa chừng, xóa hoặc cách ly restore staging; không để nó trở thành CURRENT.

## 20. Thứ tự restore các thành phần

Thứ tự phụ thuộc format, nhưng thường cần:

1. Đọc backup manifest và xác định generation/base.
2. Khôi phục data files và segment.
3. Khôi phục snapshot/checkpoint.
4. Khôi phục hoặc rebuild index tương ứng.
5. Replay WAL theo sequence đã ghi trong manifest.
6. Áp dụng tombstone/deletion log mới hơn backup nếu policy yêu cầu.
7. Xác minh manifest/root và publish restored generation.

Không restore index của generation khác với data. Nếu index có thể rebuild, hãy rebuild từ data đã xác minh và ghi nhận generation mới. Nếu WAL đã được checkpoint vào snapshot, không replay lại phần WAL cũ ngoài boundary vì có thể áp dụng record hai lần.

## 21. RPO, RTO và lịch backup

Hai chỉ số giúp thiết kế backup:

- RPO (Recovery Point Objective): lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian.
- RTO (Recovery Time Objective): thời gian tối đa có thể chấp nhận để dịch vụ phục hồi.

Ví dụ:

| Mục tiêu | Ý nghĩa vận hành |
|---|---|
| RPO 24 giờ | Backup hằng ngày có thể phù hợp nếu không có replication/WAL shipping bổ sung. |
| RPO 15 phút | Cần backup/incremental/WAL shipping thường xuyên hơn. |
| RTO 4 giờ | Phải đo thời gian tải, giải mã, verify, replay và publish. |
| RTO 10 phút | Có thể cần local replica/snapshot để tăng tốc, nhưng vẫn phải có backup độc lập. |

Đây chỉ là ví dụ. RPO/RTO phải được thống nhất với chủ hệ thống và kiểm chứng bằng diễn tập. Job backup chạy mỗi đêm không tự bảo đảm RPO 24 giờ nếu job thường xuyên thất bại hoặc bản backup chưa được chuyển offsite.

## 22. Retention và xóa backup an toàn

Retention policy phải giữ đủ backup để đạt RPO, rollback và yêu cầu lưu giữ. Ví dụ:

- Giữ 7 daily restore points.
- Giữ 4 weekly restore points.
- Giữ 12 monthly restore points.
- Giữ immutable copy theo thời hạn riêng.

Các con số trên chỉ là ví dụ. Khi xóa backup generation:

1. Kiểm tra generation đã qua retention.
2. Kiểm tra không có incremental/differential backup phụ thuộc.
3. Kiểm tra legal hold hoặc audit requirement.
4. Kiểm tra có ít nhất một restore chain hợp lệ còn lại.
5. Claim backup ID bằng lock/lease của repository.
6. Chuyển vào quarantine hoặc đánh dấu pending deletion.
7. Xóa payload và cập nhật manifest/catalog sau khi xác minh.

Không xóa base backup khi child incremental còn phụ thuộc. Không xóa bản offsite chỉ vì bản local đã có một bản mới hơn; hai nơi có thể phục vụ các failure domain khác nhau.

## 23. Kiểm tra backup định kỳ

Một job backup báo thành công chỉ chứng minh code path kết thúc theo cách nó định nghĩa. Nó không chứng minh rằng:

- Tập file đầy đủ.
- Manifest trỏ đúng generation.
- Checksum đọc lại khớp.
- Encryption key còn dùng được.
- Incremental chain không thiếu mắt xích.
- Restore có thể mở được dữ liệu.
- Ứng dụng có thể phục vụ request sau restore.

Các mức kiểm tra:

| Mức | Nội dung |
|---|---|
| Inventory check | Đủ file, kích thước, manifest và commit marker. |
| Integrity check | Đọc lại file và so checksum. |
| Chain check | Xác minh full base và mọi incremental dependency. |
| Restore test | Restore vào thư mục/máy cô lập và validate. |
| Application test | Khởi động ứng dụng, chạy truy vấn/đọc record và kiểm tra invariants. |
| Disaster exercise | Diễn tập mất primary storage hoặc credential và đo RTO thực tế. |

Lập lịch restore test theo mức độ quan trọng. Có thể restore một mẫu hằng ngày, một generation đầy đủ hằng tuần và diễn tập thảm họa định kỳ. Backup chưa từng restore là một giả định chưa được kiểm chứng.

## 24. Theo dõi trạng thái và cảnh báo

Theo dõi các chỉ số:

- Thời điểm backup gần nhất đã commit và verify.
- Tuổi của restore point mới nhất.
- RPO hiện tại so với mục tiêu.
- Thời gian copy và verify.
- Bytes đã đọc/ghi và tốc độ truyền offsite.
- Số file/byte trong manifest so với source inventory.
- Checksum mismatch và lỗi encryption/signature.
- Số incremental chain còn đầy đủ.
- Dung lượng backup staging chưa commit.
- Dung lượng repository và thời gian retention còn lại.
- Kết quả restore test gần nhất và RTO đo được.

Đặt cảnh báo khi backup chưa commit quá lịch, offsite lag vượt RPO, staging tăng không giảm, checksum mismatch hoặc restore test thất bại. Không chỉ dựa vào log cuối cùng có chữ `SUCCESS`.

## 25. Xử lý lỗi và retry

| Lỗi | Hướng xử lý |
|---|---|
| Source generation bị xóa trong khi copy | Kiểm tra pin/lease; dừng backup, không publish manifest. |
| Backup destination hết dung lượng | Giữ source, đánh dấu backup thất bại, cảnh báo và giải phóng staging dở dang theo policy. |
| Mất kết nối offsite | Giữ local verified backup; retry có backoff và xác minh checksum sau truyền. |
| Checksum mismatch | Cách ly generation, không đánh dấu committed; thử copy lại từ source đáng tin cậy. |
| Encryption key không truy cập được | Không publish backup; báo lỗi key management, không ghi plaintext fallback. |
| Atomic move không hỗ trợ | Dùng protocol publish khác có commit marker/recovery rõ ràng hoặc hoãn. |
| Manifest thiếu file | Không cho restore; điều tra source inventory và copy lại. |
| Incremental base đã bị xóa | Chain không hợp lệ; không xóa thêm dependency và tạo full backup mới. |

Retry phải idempotent. Dùng backup ID duy nhất và staging riêng cho mỗi attempt. Không ghi đè một generation đã commit khi retry; nếu cần chạy lại, tạo attempt ID mới hoặc dọn staging cũ sau khi xác minh nó chưa được publish.

## 26. Quyền truy cập và audit

Backup repository thường có giá trị cao hơn một bản dữ liệu đơn lẻ vì nó chứa nhiều thời điểm lịch sử. Thiết lập:

- Quyền đọc riêng cho restore operator/service.
- Quyền ghi staging riêng cho backup worker.
- Quyền delete riêng cho retention worker.
- MFA hoặc phê duyệt cho thao tác phá hủy/giảm retention.
- Audit append-only cho create, verify, publish, restore và delete.
- Tách key/credential backup khỏi host nguồn.
- Kiểm tra quyền định kỳ và thu hồi credential không còn dùng.

Không để một tiến trình chạy với quyền admin chỉ để copy file. Cấp quyền tối thiểu cho source read và destination write. Không cho ứng dụng chính tự thay đổi retention lock hoặc xóa bản immutable.

## 27. Backup file và symbolic link

Khi duyệt source tree, xác định rõ có backup symbolic link hay không:

- Không theo symlink mặc định nếu mục tiêu là chỉ sao lưu file nằm trong root.
- Nếu cần lưu link, ghi rõ link target như metadata và xử lý khi restore.
- Không để symlink trỏ ra ngoài storage root làm backup worker đọc dữ liệu ngoài phạm vi.
- Kiểm tra path tương đối, normalize và file identity trong môi trường có thay đổi đồng thời.

Hard link cũng cần được hiểu đúng. Hai path có thể cùng trỏ đến một inode/file object. Nếu backup từng path riêng, có thể nhân đôi dữ liệu; nếu dựa vào hard-link dedup, cần đảm bảo semantics của destination và restore. Không giả định `Files.copy` giữ nguyên hard-link relationship.

## 28. Backup dữ liệu lớn và nhiều file nhỏ

Với file lớn:

- Copy theo buffer/window có kích thước giới hạn.
- Tính checksum streaming thay vì đọc toàn bộ vào heap.
- Có thể chia chunk và ghi chunk hash vào manifest để retry một phần.
- Giới hạn số copy song song theo băng thông và file descriptor budget.
- Pin source generation đến khi copy hoàn tất.

Với hàng triệu file nhỏ:

- Đóng channel/stream ngay sau mỗi batch.
- Dùng bounded worker pool và queue.
- Gộp metadata inventory theo batch.
- Tránh tạo một future cho mỗi file.
- Cân nhắc archive/container format nếu cần giảm overhead metadata, nhưng phải giữ khả năng xác minh và restore từng entry.

Không tăng concurrency vô hạn để làm backup nhanh hơn. Nó có thể làm chậm ứng dụng chính, cạn descriptor hoặc khiến storage queue bão hòa.

## 29. Ví dụ: kiểm tra backup root tách khỏi active root

Đoạn kiểm tra dưới đây phát hiện hai path trùng nhau hoặc một path lồng bên trong path kia sau khi resolve real path. Đây là kiểm tra cấu trúc path; vận hành vẫn phải xác minh hai root nằm trên failure domain độc lập:

~~~java
import java.io.IOException;
import java.nio.file.Path;

void requireSeparateRoots(Path activeRoot, Path backupRoot)
        throws IOException {
    Path active = activeRoot.toRealPath();
    Path backup = backupRoot.toRealPath();

    if (active.equals(backup)
            || active.startsWith(backup)
            || backup.startsWith(active)) {
        throw new IOException(
                "Backup root must not be the active root or a child of it");
    }
}
~~~

Kiểm tra này không chứng minh hai root nằm trên hai ổ đĩa khác nhau. Ví dụ hai mount point có thể trỏ tới cùng thiết bị hoặc cùng storage account. Hãy bổ sung kiểm tra mount/device/volume, host, region và account bằng cấu hình vận hành.

Nếu backup destination chưa mount hoặc không truy cập được, backup job nên fail trước khi bắt đầu copy; không tự tạo thư mục backup trên active volume như một fallback.

## 30. Diễn tập phục hồi

Một restore drill nên có kịch bản cụ thể:

1. Chọn một backup generation đã commit.
2. Giả lập primary storage không truy cập được.
3. Dùng credential restore độc lập để đọc backup.
4. Kiểm tra manifest, chain, checksum và encryption key.
5. Restore vào host/volume sạch.
6. Replay WAL và áp dụng tombstone nếu cần.
7. Khởi động ứng dụng ở chế độ kiểm tra.
8. Xác minh record count, checksum, index và invariant nghiệp vụ.
9. Đo thời gian hoàn thành so với RTO.
10. Ghi lại lỗi, thời gian, bước thủ công và điểm cần tự động hóa.

Diễn tập nên bao gồm cả trường hợp mất host, mất credential ứng dụng, hỏng một incremental và backup destination không đủ dung lượng. Mục tiêu là kiểm tra khả năng phục hồi trong điều kiện sự cố, không chỉ khi mọi dependency vẫn hoạt động.

## 31. Lỗi thường gặp

### Đặt backup trong thư mục con của active data

Cùng volume hoặc cùng quyền truy cập có thể làm mất cả hai. Dùng failure domain độc lập.

### Cho rằng snapshot là backup

Snapshot có thể nằm trên cùng thiết bị và bị xóa cùng dữ liệu chính. Copy snapshot sang storage độc lập và giữ retention.

### Copy thư mục đang được ghi

Các file có thể thuộc nhiều generation. Dùng immutable generation, quiesce/checkpoint hoặc application-consistent snapshot.

### Chỉ kiểm tra job exit code

Job thành công không chứng minh restore được. Verify inventory, checksum, dependency chain và restore.

### Không ghi deletion tombstone trong incremental

Restore có thể làm file đã xóa xuất hiện lại. Ghi deletion/rename metadata và áp dụng theo thứ tự.

### Cho ứng dụng quyền xóa backup

Ransomware hoặc lỗi logic có thể xóa cả primary và backup. Tách identity, quyền và immutable retention.

### Không giữ base backup

Incremental chain mất base sẽ không restore được. Retention phải tính dependency graph.

### Không kiểm tra encryption key

Payload còn nhưng key mất thì backup không dùng được. Quản lý và diễn tập key recovery.

### Không bao giờ thử restore

Backup chưa restore là giả định. Lập lịch restore test và đo RTO.

## 32. Quy trình triển khai

1. Xác định RPO, RTO, data classes và yêu cầu retention.
2. Chọn backup root ở failure domain độc lập với active storage.
3. Tách credential, quyền ghi, quyền restore và quyền delete.
4. Chọn full/incremental/differential và mô hình dependency.
5. Xác định snapshot/lock/checkpoint để lấy trạng thái nhất quán.
6. Pin generation hoặc quiesce writer trong thời gian capture.
7. Copy vào staging trên backup destination; tính checksum theo luồng.
8. Verify lại file, manifest, encryption và dependency chain.
9. Ghi commit marker và publish backup generation.
10. Chuyển bản sao sang offsite/immutable/offline storage.
11. Theo dõi backup lag, integrity, dung lượng và retention.
12. Diễn tập restore định kỳ và cập nhật runbook theo kết quả.

## Bài tập thực hành

Thiết kế backup repository cho một file store có manifest CURRENT, snapshot generation, index và WAL. Chọn một primary root và một backup root độc lập. Vẽ sơ đồ failure domain, nêu rõ trường hợp nào vẫn có thể làm mất cả hai bản nếu chỉ đặt backup trên cùng host hoặc cùng tài khoản.

Viết chương trình Java 11 copy một immutable generation vào backup staging directory. Tính SHA-256 khi copy, đọc lại destination để verify, ghi manifest chứa backup ID, source generation, file inventory, size và checksum, rồi tạo commit marker. Chỉ publish generation khi toàn bộ file hợp lệ. Thử gây lỗi giữa copy, verify và publish; restart worker và chứng minh staging dở dang không bị nhận nhầm là backup hoàn chỉnh.

Cuối cùng, tạo một incremental backup có base ID và tombstone cho file đã xóa. Restore full base cùng incremental vào thư mục mới, kiểm tra checksum, replay WAL đúng boundary và xác minh dữ liệu đã xóa không xuất hiện lại. Ghi thời gian restore, dung lượng, RPO/RTO thực tế và kết quả kiểm tra ứng dụng.
