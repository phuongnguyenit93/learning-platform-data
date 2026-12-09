# Bảo vệ dữ liệu nhạy cảm trên tệp và trong nhật ký

## Mục tiêu của bài học

Ứng dụng lưu dữ liệu bằng file thường chứa nhiều thông tin nhạy cảm hơn phần payload chính: token xác thực, thông tin cá nhân, khóa API, session ID, đường dẫn nội bộ, nội dung giao dịch và dữ liệu chẩn đoán. Những thông tin này có thể xuất hiện trong file dữ liệu, file tạm, backup, crash dump, log ứng dụng hoặc bản sao do công cụ vận hành tạo ra.

Bảo vệ dữ liệu cần bao phủ toàn bộ vòng đời: lúc nhận dữ liệu, ghi file, đọc lại, mã hóa, ghi log, backup, restore, chia sẻ, lưu giữ và xóa. Một file được mã hóa vẫn có thể bị lộ qua log; một thư mục có permission chặt vẫn có thể bị đọc bởi tài khoản chạy ứng dụng; một bản backup có thể chứa plaintext cũ; một exception có thể đưa token vào log.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, bài học này kết hợp Path, Files, FileChannel, quyền filesystem, mã hóa xác thực, quản lý khóa, log redaction, backup và retention. Mục tiêu là thiết kế hệ thống giảm lượng dữ liệu nhạy cảm được lưu, giới hạn người có thể đọc và phát hiện việc truy cập bất thường.

Bài học này trình bày:

- Threat model và phân loại dữ liệu.
- Data minimization và quản lý vòng đời.
- Quyền truy cập file/directory và bảo vệ đường dẫn.
- Mã hóa dữ liệu at rest bằng authenticated encryption.
- Quản lý khóa, envelope encryption và rotation.
- Bảo vệ file tạm, file export và crash dump.
- Redaction, structured logging và chống log injection.
- Backup, restore, retention và secure deletion.
- Java NIO, AES-GCM và kiểm thử bảo mật.

Các ví dụ Java trong bài dùng Java 11 trở lên. Ví dụ mật mã là khung kỹ thuật; triển khai production cần policy quản lý khóa và kiểm thử trên môi trường thực tế.

## 1. Xác định threat model

Trước khi chọn thuật toán hoặc permission, xác định dữ liệu cần bảo vệ trước ai và trong tình huống nào.

Các mối đe dọa thường gặp:

- Người dùng OS khác đọc được file do permission quá rộng.
- Process khác trong cùng tài khoản đọc file hoặc file tạm.
- Backup bị sao chép ra thiết bị ngoài.
- Log aggregator hoặc dashboard có quá nhiều người được quyền truy cập.
- Attacker kiểm soát một đường dẫn hoặc symbolic link.
- File bị thay đổi trái phép mà ứng dụng không phát hiện.
- Khóa mã hóa bị lưu cùng thư mục với ciphertext.
- Crash dump chứa dữ liệu hoặc khóa đang nằm trong heap.
- Nhân viên vận hành tải export về máy cá nhân.
- Malware hoặc attacker đã có quyền cao trên host.

Không một biện pháp đơn lẻ giải quyết tất cả. Encryption at rest giảm rủi ro khi bản sao file bị lấy cắp, nhưng không ngăn process hợp lệ đã có khóa đọc plaintext. File permission giảm truy cập từ tài khoản khác, nhưng không bảo vệ trước administrator/root có quyền đầy đủ.

## 2. Phân loại dữ liệu trước khi lưu

Đặt classification cho từng trường dữ liệu:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| Public | Schema, version công khai | Không cần bí mật, vẫn cần integrity |
| Internal | Tên job, trạng thái kỹ thuật | Giới hạn truy cập theo nhu cầu |
| Confidential | Thông tin khách hàng, giao dịch | Access control, encryption, retention |
| Restricted/secret | Password, API key, private key, token | Tránh lưu nếu có thể; secret manager và kiểm soát nghiêm |

Classification cần áp dụng cả cho tên file, directory, manifest, index, backup catalog và log. Tên file chứa email hoặc số tài khoản cũng là dữ liệu nhạy cảm dù payload đã mã hóa.

Không mặc định mọi dữ liệu đều cần giữ lâu dài. Dữ liệu không được thu thập hoặc được xóa đúng hạn sẽ không còn tạo ra bề mặt rò rỉ.

## 3. Data minimization: đừng lưu thứ không cần thiết

Biện pháp hiệu quả nhất thường là giảm lượng dữ liệu nhạy cảm:

- Chỉ lưu field cần cho chức năng.
- Không lưu password dạng plaintext hoặc dạng có thể giải mã; dùng password hashing phù hợp cho xác thực.
- Không lưu token nếu có thể tái cấp phát.
- Không ghi payload đầy đủ vào log để debug.
- Tránh tạo export chứa toàn bộ dữ liệu khi chỉ cần một phần.
- Không nhân bản dữ liệu sang file cache hoặc sidecar không cần thiết.
- Đặt thời hạn lưu trữ cho file tạm và export.

Nếu cần giữ một định danh để tra cứu log, cân nhắc ID nội bộ hoặc HMAC có khóa thay vì email, phone hoặc account number gốc.

## 4. Vẽ data flow và trust boundary

Một luồng điển hình:

~~~text
Client input
    |
    v
Validation + classification
    |
    v
Application memory
    |
    +------> Redacted application log
    |
    v
Encrypt with data key
    |
    v
Encrypted file in restricted directory
    |
    +------> Encrypted backup
    |
    v
Restore and authenticated decrypt
~~~

Đánh dấu nơi plaintext tồn tại: heap, buffer, temporary export, log, backup staging và process memory. Mỗi điểm là một trust boundary cần kiểm soát.

Nếu dữ liệu được gửi tới log service hoặc backup provider, đó là một hệ thống nhận dữ liệu mới và cần access policy, retention, encryption và audit riêng.

## 5. Bảo vệ thư mục trước khi bảo vệ từng file

Thư mục dữ liệu nên có quyền truy cập tối thiểu:

- Chỉ service account cần thiết có quyền đọc/ghi.
- Người dùng tương tác không có quyền browse thư mục.
- Thư mục cha không cho user không tin cậy thay thế hoặc tạo symbolic link.
- File mới kế thừa ACL an toàn từ parent.
- Backup account chỉ có quyền cần thiết.
- Quyền execute trên thư mục chỉ được cấp cho tài khoản cần traversal.

Trên POSIX, directory permission có ý nghĩa khác file permission: quyền execute cho phép traverse/lookup entry; quyền read cho phép liệt kê tên. Trên Windows, ACL và inheritance quyết định quyền cụ thể. Không giả định một cấu hình POSIX áp dụng được trên mọi provider.

## 6. Least privilege cho service account

Chạy ứng dụng bằng tài khoản riêng, không dùng administrator/root nếu không cần. Chia quyền theo chức năng:

- Process ghi dữ liệu chỉ được ghi trong data root.
- Process backup có quyền đọc snapshot và ghi backup destination.
- Công cụ audit chỉ đọc.
- Operator không mặc định có quyền đọc plaintext.
- Job cleanup chỉ xóa vùng retention đã được chỉ định.

Nếu nhiều service dùng chung một tài khoản OS, filesystem permission không thể phân biệt chúng. Khi cần cô lập mạnh, dùng tài khoản riêng, container boundary, ACL hoặc volume riêng.

## 7. Đặt quyền file khi tạo

Trên POSIX, có thể tạo file với permission owner-only ngay từ đầu:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.FileAttribute;
import java.util.Set;

static Path createPrivateFile(Path directory, String prefix)
        throws IOException {

    FileAttribute<Set<java.nio.file.attribute.PosixFilePermission>> mode =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createTempFile(directory, prefix, ".tmp", mode);
}
~~~

Ví dụ này chỉ chạy trên filesystem provider hỗ trợ POSIX attributes. Trên Windows, cấu hình ACL an toàn trên thư mục cha hoặc dùng ACL API tương ứng. Đặt permission sau khi tạo có thể để lại một khoảng thời gian file tồn tại với quyền kế thừa rộng hơn.

## 8. Tránh TOCTOU và symbolic link attack

Không kiểm tra path rồi cho rằng nó sẽ giữ nguyên đến lúc mở. Attacker có thể thay một thành phần directory hoặc symbolic link giữa bước check và open.

Các nguyên tắc:

1. Root dữ liệu do operator cấu hình và được bảo vệ quyền ghi.
2. Resolve path tương đối dưới root đã canonicalize.
3. Từ chối path tuyệt đối và thành phần traversal.
4. Không theo symbolic link ngoài policy.
5. Dùng NOFOLLOW_LINKS khi phù hợp.
6. Với yêu cầu mạnh, dùng SecureDirectoryStream nếu provider hỗ trợ.
7. Mở file rồi kiểm tra attributes/identity nếu API cho phép.
8. Không cho tài khoản không tin cậy ghi vào parent directory.

Chỉ dùng startsWith trên chuỗi path không đủ để bảo vệ containment. Path.normalize xử lý lexical components nhưng không tự loại bỏ symlink race.

## 9. Tên file cũng có thể làm lộ thông tin

Tên file như customer-0912345678.dat hoặc user@example.com.enc tiết lộ thông tin ngay cả khi nội dung đã mã hóa.

Ưu tiên:

- Opaque random ID.
- Internal numeric ID không mang ý nghĩa cá nhân.
- Hash/HMAC của identifier nếu cần mapping ổn định.
- Manifest chứa mapping được bảo vệ riêng.

Hash thường của email/phone có thể bị dò từ không gian giá trị nhỏ. Nếu cần pseudonymous stable identifier, dùng HMAC-SHA-256 với secret key được quản lý ngoài data directory. Không dùng hash không khóa để che dữ liệu có entropy thấp.

## 10. Encryption at rest bảo vệ điều gì?

Encryption at rest biến nội dung file thành ciphertext khi lưu trên disk hoặc backup. Nó hữu ích khi:

- Thiết bị bị mất hoặc bị tháo khỏi máy chủ.
- Backup bị sao chép ra ngoài vùng kiểm soát.
- Snapshot hoặc archive bị truy cập trái phép.
- File được lưu trên storage không hoàn toàn tin cậy.

Encryption at rest không tự bảo vệ:

- Plaintext đang nằm trong memory.
- Process hợp lệ có quyền gọi decrypt.
- Khóa bị lấy từ config hoặc environment.
- Dữ liệu đã ghi vào log.
- File đã export ra plaintext.
- Attacker kiểm soát process hoặc host có quyền cao.

Vì vậy encryption phải đi cùng access control, key management, logging policy và endpoint security.

## 11. Dùng authenticated encryption

Ưu tiên authenticated encryption như AES-GCM thay vì chỉ mã hóa AES-CBC rồi tự thiết kế checksum. AEAD cung cấp confidentiality và integrity/authenticity cho ciphertext cùng associated data.

Các điểm cần nhớ:

- AES-GCM thường dùng nonce 96 bit.
- Tag 128 bit là lựa chọn phổ biến.
- Nonce không được lặp lại với cùng một key.
- AAD được xác thực nhưng không được mã hóa.
- Ciphertext hoặc tag bị thay đổi phải làm decrypt thất bại.
- Không trả plaintext cho caller trước khi authentication hoàn tất.

Không tự thiết kế thuật toán, padding hoặc protocol crypto. Dùng Java Cryptography Architecture và provider được hỗ trợ, hoặc thư viện đã được đánh giá.

## 12. Nonce uniqueness quan trọng hơn việc nonce bí mật

Nonce GCM không cần bí mật, nhưng phải duy nhất cho mỗi lần encryption dưới cùng key. Reuse nonce với cùng AES-GCM key có thể phá vỡ cả confidentiality và integrity.

Có thể tạo nonce ngẫu nhiên 12 byte cho workload nhỏ với giới hạn invocation được kiểm soát, nhưng không nên bỏ qua xác suất collision khi số lượng file/record rất lớn.

Trong hệ thống nhiều writer, dùng nonce counter bền vững hoặc phân vùng nonce được thiết kế rõ ràng. Counter phải được cấp phát không trùng giữa process, không reset khi restart và không rollback khi restore backup. Một lựa chọn khác là data key riêng cho từng object, giảm phạm vi nonce uniqueness nhưng tăng chi phí quản lý key.

Không lấy timestamp đơn thuần làm nonce và không dùng lại nonce khi retry encryption với cùng key.

## 13. Envelope encryption và data key

Mô hình thường dùng:

1. Sinh một Data Encryption Key (DEK) ngẫu nhiên cho object hoặc generation.
2. Mã hóa payload bằng DEK.
3. Dùng Key Encryption Key (KEK) trong KMS/HSM để wrap DEK.
4. Lưu ciphertext và wrapped DEK cùng metadata không bí mật.
5. Khi đọc, xin KMS unwrap DEK rồi xác thực/decrypt payload.

KEK không nằm trong data directory. Quyền unwrap được cấp cho service identity theo least privilege.

Envelope encryption cho phép rotation KEK bằng cách rewrap DEK mà không phải mã hóa lại toàn bộ payload, nếu policy và format cho phép. Nếu DEK bị lộ hoặc thuật toán/key size cần thay đổi, phải re-encrypt dữ liệu.

## 14. Không lưu khóa cạnh ciphertext

Không đặt key plaintext trong:

- Cùng thư mục với data file.
- YAML/JSON config được commit.
- Log hoặc exception.
- Source code.
- Script backup.
- File tạm không kiểm soát.
- Environment dump hoặc support bundle.

Dùng KMS, HSM, OS keystore hoặc secret manager phù hợp. Nếu bắt buộc dùng file key, bảo vệ bằng OS account/ACL, backup riêng, audit truy cập và quy trình rotation. Một file key cạnh ciphertext gần như vô hiệu hóa lợi ích của encryption khi cả thư mục bị lấy.

## 15. Key ID và metadata format

Encrypted file cần biết key nào dùng để decrypt. Lưu key ID/version không bí mật cùng header:

~~~text
magic=ENC1
formatVersion=1
algorithm=AES-256-GCM
keyId=dek-2026-04
nonce=...
ciphertextLength=...
tag=...
~~~

Không lưu key material. Header nên có version, giới hạn kích thước và canonical encoding. Đưa header cần xác thực vào AAD để attacker không thể đổi key ID, algorithm hoặc metadata mà không bị phát hiện.

Không cho file tự chọn provider/class hoặc thuật toán tùy ý. Reader chỉ chấp nhận allowlist thuật toán và version được hỗ trợ.

## 16. AAD ràng buộc ciphertext với ngữ cảnh

Associated data (AAD) không bị mã hóa nhưng được xác thực. Có thể đưa vào AAD:

- Format version.
- Opaque record ID.
- Tenant ID đã được chuẩn hóa.
- Generation ID.
- Logical file type.
- Key ID.
- Schema version.

Nhờ vậy, attacker không thể chuyển ciphertext của record A sang vị trí B mà vẫn decrypt thành công nếu AAD chứa identity tương ứng.

AAD phải có encoding canonical, thứ tự field cố định và giới hạn độ dài. Không dùng đường dẫn tuyệt đối hoặc metadata thay đổi theo môi trường làm AAD nếu file cần di chuyển hợp lệ.

## 17. Java: mã hóa payload nhỏ bằng AES-GCM

Ví dụ sau minh họa một payload nhỏ đã nằm trong memory. Nonce ngẫu nhiên 12 byte chỉ phù hợp khi hệ thống có policy kiểm soát số lần dùng key và xác suất trùng; hệ thống quy mô lớn nên dùng nonce allocation bền vững hoặc DEK riêng cho object.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;

final class AesGcm {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static EncryptedPayload encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] associatedData)
            throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedPayload(nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            SecretKey key,
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] associatedData)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);

        // doFinal xác minh tag; chỉ trả plaintext khi xác thực thành công.
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

EncryptedPayload là kiểu dữ liệu của ứng dụng để giữ nonce và ciphertext/tag. Trong format file, cần encode header có version/key ID, xác thực header bằng AAD và kiểm tra chiều dài trước khi cấp phát. Không dùng ví dụ byte[] này cho file lớn không giới hạn vì nó giữ cả plaintext và ciphertext trong heap.

## 18. Đừng ghi plaintext ra đích trước khi tag được xác minh

Với AES-GCM, decrypt chỉ thành công sau khi tag được kiểm tra. Nếu dùng streaming API như CipherInputStream, cần đọc tới EOF và xử lý lỗi authentication trước khi coi output là hợp lệ. Không cho consumer đọc/commit plaintext từng phần trước khi biết tag cuối hợp lệ.

Một cách đơn giản cho file nhỏ là decrypt vào buffer giới hạn, gọi doFinal, rồi mới publish plaintext. Với file lớn, dùng chunked AEAD: mỗi chunk có nonce duy nhất, sequence number, length và tag riêng; chỉ công bố chunk sau khi xác thực. Manifest cuối xác định số chunk và tổng kích thước.

## 19. Mã hóa file lớn theo chunk

Không nạp file nhiều gigabyte vào byte[]. Thiết kế record chunk:

~~~text
File header:
  magic | version | keyId | baseNonce | objectId

Chunk:
  chunkIndex | plaintextLength | ciphertext | authenticationTag

Footer/manifest:
  chunkCount | totalPlaintextBytes | digest/metadata
~~~

Mỗi chunk được xác thực độc lập. Nonce derivation phải bảo đảm duy nhất dưới cùng DEK, ví dụ base nonce duy nhất cho object cộng chunk counter không tràn. AAD ràng buộc object ID, chunk index, format version và length.

Khi đọc random chunk, xác minh tag của chunk trước khi trả plaintext. Khi đọc toàn file, xác minh thêm manifest, thứ tự, số chunk và tổng byte. Nếu thiếu chunk hoặc reorder, validation phải thất bại.

## 20. Java: ghi ciphertext vào temp rồi publish

Quy trình an toàn cho encrypted file:

1. Tạo temp trong cùng thư mục đích với permission hạn chế.
2. Mã hóa vào temp; không ghi plaintext vào temp.
3. Ghi header/ciphertext/tag đầy đủ.
4. Force file theo durability policy.
5. Đọc lại hoặc xác minh cấu trúc/checksum.
6. Atomic move temp sang tên đích.
7. Publish manifest/index sau khi file đã bền vững theo protocol.

Temp file phải ở cùng filesystem để atomic move có cơ hội được hỗ trợ. Nếu move không atomic, không tự giả định thao tác vẫn an toàn; dùng protocol publish khác hoặc báo lỗi.

## 21. Java: atomic replace ciphertext

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishEncryptedFile(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Filesystem không hỗ trợ atomic replace theo yêu cầu",
            e
        );
    }
}
~~~

Caller phải bảo đảm temp đã được ghi và force, target nằm trong root được phép, và directory không bị attacker thay đổi. Atomic rename không tự bảo đảm directory entry đã bền vững sau mất điện trên mọi filesystem. Cần kiểm thử durability contract trên nền tảng triển khai.

## 22. Permission cho temp và export file

File tạm thường bị quên trong threat model. Nó có thể chứa plaintext trong quá trình transform, export hoặc restore.

- Tạo temp trong thư mục riêng có ACL hạn chế.
- Đặt permission ngay khi tạo nếu provider hỗ trợ.
- Dùng tên ngẫu nhiên, không chứa customer ID.
- Không ghi plaintext vào thư mục chung như system temp nếu không cần.
- Xóa temp khi thành công hoặc thất bại.
- Có startup cleanup cho temp cũ theo ownership/job state.
- Không xóa temp mà process khác vẫn đang dùng.
- Tránh để temp tồn tại sau exception hoặc crash.

Nếu temp chứa plaintext, thời gian tồn tại phải ngắn và access scope phải nhỏ. Tốt hơn là stream trực tiếp từ nguồn sang encryption pipeline khi có thể.

## 23. Không tin file export hoặc support bundle

Export thường gom nhiều record vào một file tiện chia sẻ, vì vậy có thể tạo bản sao nhạy cảm có phạm vi lớn hơn dữ liệu gốc.

Trước khi export:

- Xác định requester và mục đích.
- Chỉ chọn field cần thiết.
- Redact token, secret và identifier không cần.
- Mã hóa archive nếu phải lưu hoặc chuyển.
- Đặt expiry và owner.
- Ghi audit event không chứa payload.
- Xóa bản tạm sau khi hoàn tất theo policy.
- Không gửi qua kênh không được phê duyệt.

Support bundle cần loại bỏ config secret, environment dump, key material, log thô và file tạm. Tạo allowlist nội dung được phép thay vì copy cả thư mục ứng dụng.

## 24. Log là một kho dữ liệu khác

Log thường được gửi tới nhiều nơi: file local, agent, collector, SIEM, cloud storage, dashboard, email alert và ticket. Mỗi nơi có retention, ACL và backup riêng.

Không ghi các giá trị sau vào log thông thường:

- Password, API key, access token, refresh token.
- Private key, DEK, KEK hoặc credential.
- Session cookie hoặc authorization header.
- Plaintext record nhạy cảm.
- Full request/response body khi có dữ liệu cá nhân.
- Query string có token hoặc PII.
- Secret trong exception message.

Nếu cần debug, ghi event type, correlation ID, record ID giả danh, error code và metadata tối thiểu.

## 25. Allowlist log field thay vì blacklist

Blacklist dễ bỏ sót field mới. Một DTO log an toàn chỉ chứa các field đã duyệt:

~~~java
final class StorageAuditEvent {
    final String eventType;
    final String operationId;
    final String opaqueRecordId;
    final String outcome;
    final String errorCode;
    final long durationMillis;

    StorageAuditEvent(
            String eventType,
            String operationId,
            String opaqueRecordId,
            String outcome,
            String errorCode,
            long durationMillis) {
        this.eventType = eventType;
        this.operationId = operationId;
        this.opaqueRecordId = opaqueRecordId;
        this.outcome = outcome;
        this.errorCode = errorCode;
        this.durationMillis = durationMillis;
    }
}
~~~

Không serialize trực tiếp domain object hoặc request object vào log. Khi schema nghiệp vụ thêm field secret, allowlist giúp field đó không tự động xuất hiện trong log.

Nếu dùng structured logging JSON, dùng encoder thư viện để escape ký tự. Không tự nối chuỗi JSON từ input.

## 26. Redaction và masking có chủ đích

Masking hữu ích khi operator cần nhận diện một đối tượng nhưng không cần xem toàn bộ giá trị.

Ví dụ:

| Dữ liệu | Log phù hợp |
|---|---|
| Email | user-opaque-id hoặc a***@example |
| Phone | ***-***-1234 nếu policy cho phép |
| Access token | Không ghi; chỉ ghi token-present=true |
| API key | key ID không bí mật, không ghi secret |
| Account number | Opaque account ID |
| File path nhạy cảm | Logical file ID hoặc path đã rút gọn |

Masking phải được thực hiện trước khi gọi logger. Không dựa vào dashboard để che giá trị sau khi log đã được lưu.

## 27. Tránh log injection và CR/LF injection

Input có thể chứa newline, tab, terminal escape hoặc delimiter. Nếu ghi trực tiếp, attacker có thể giả mạo log entry hoặc phá cấu trúc parser.

Các biện pháp:

- Dùng structured logger có encoder.
- Không tự nối raw input vào log line.
- Giới hạn chiều dài field.
- Chuẩn hóa hoặc escape control characters.
- Ghi value theo field tách biệt.
- Không đưa terminal escape sequence vào console.
- Test input chứa CR, LF, tab và Unicode control characters.

Sanitization không nên biến một giá trị độc hại thành giá trị có thể bị hiểu nhầm là field hợp lệ. Tốt nhất là dùng serializer chuẩn và giới hạn schema.

## 28. Exception và stack trace cũng có thể rò rỉ dữ liệu

Exception message có thể chứa path, key, input fragment, SQL-like query hoặc response body. Stack trace thường hữu ích cho chẩn đoán nhưng cần xem xét nơi nó được lưu và ai đọc được.

- Không đưa payload vào exception message.
- Không log exception object của lỗi parse nếu message chứa input thô.
- Map lỗi sang error code an toàn.
- Giữ stack trace chi tiết trong log bảo vệ quyền truy cập nếu thực sự cần.
- Trả thông báo chung cho client, giữ correlation ID để tra cứu.
- Không đưa secret vào suppressed exception hoặc debug string.

Không loại bỏ mọi stack trace một cách máy móc; hãy kiểm soát nội dung, quyền truy cập và retention.

## 29. Java: log bằng event an toàn

~~~java
void logReadFailure(
        String operationId,
        String opaqueRecordId,
        String errorCode,
        long elapsedMillis) {

    logger.warn(
        "storage_read_failed operationId={} recordId={} errorCode={} durationMs={}",
        operationId,
        opaqueRecordId,
        errorCode,
        elapsedMillis
    );
}
~~~

Các giá trị trong ví dụ phải được tạo từ ID an toàn và error code allowlist. Không truyền exception message hoặc record content như một tham số bổ sung nếu chưa kiểm tra dữ liệu có thể chứa secret.

Với logger structured, ưu tiên object/event được schema hóa. Cấu trúc field giúp kiểm soát dữ liệu tốt hơn so với một chuỗi tự do.

## 30. Audit log khác application debug log

Audit log ghi lại hành động quan trọng:

- Ai hoặc service identity nào thực hiện thao tác.
- Operation nào trên logical object nào.
- Thời điểm và kết quả.
- Policy hoặc authorization decision.
- Correlation/transaction ID.
- Nguồn truy cập ở mức cần thiết.

Audit log cần chống sửa/xóa trái phép, retention và access policy riêng. Không ghi plaintext payload hoặc credential vào audit event.

Application debug log tối ưu chẩn đoán. Audit log phục vụ truy vết và trách nhiệm. Hai loại có mục đích và retention khác nhau; không dùng một file log mở quyền rộng cho cả hai.

## 31. Integrity và authenticity của file

Encryption không tự giải quyết mọi kiểm tra integrity nếu dùng chế độ không xác thực. Với AEAD, tag xác minh ciphertext và AAD. Với metadata ngoài AEAD, cần checksum hoặc signature/MAC phù hợp.

Phân biệt:

- CRC32C: phát hiện lỗi ngẫu nhiên.
- SHA-256: digest để so sánh nội dung với reference đáng tin.
- HMAC: xác thực bằng secret key chung.
- Digital signature: xác minh bằng public key.
- AEAD tag: xác thực ciphertext và AAD trong encryption flow.

Nếu attacker có thể sửa cả file và checksum không khóa, checksum không chứng minh authenticity. Reference digest hoặc MAC key phải được bảo vệ độc lập.

## 32. Backup phải giữ confidentiality và key recovery

Backup chứa cùng mức nhạy cảm như source, đôi khi còn nhiều hơn vì giữ phiên bản cũ.

- Mã hóa backup trước khi rời host hoặc dùng backup platform có encryption đã xác minh.
- Bảo vệ backup key riêng với data key.
- Giới hạn ai có thể restore và ai có thể decrypt.
- Ghi audit cho backup/restore.
- Kiểm tra snapshot consistency.
- Bảo vệ catalog, manifest và tên file.
- Test restore trong môi trường cô lập.
- Áp dụng retention và deletion cho bản backup.

Nếu mất KEK hoặc key recovery material, ciphertext có thể không còn đọc được. Key backup và disaster recovery cần được thiết kế cùng backup dữ liệu.

## 33. Restore không được làm lộ plaintext

Restore thường ghi dữ liệu vào một môi trường tạm hoặc staging. Xác định rõ staging có chứa ciphertext hay plaintext.

Nếu cần decrypt:

- Chỉ restore vào host hoặc volume được phê duyệt.
- Giới hạn service account.
- Tạo temp với permission phù hợp.
- Không đưa plaintext vào log hoặc support bundle.
- Xóa staging sau khi verify.
- Không mở quyền truy cập rộng chỉ để operator kiểm tra file.
- Audit việc unwrap key và decrypt.

Thực hiện test restore định kỳ để chắc chắn key, format version, manifest và permission cùng hoạt động.

## 34. Retention và xóa dữ liệu

Đặt retention cho:

- Active data files.
- Immutable generations.
- WAL/append-only logs.
- Temporary files.
- Exports.
- Application logs.
- Audit logs.
- Backup snapshots.
- Crash dumps và heap dumps.

Xóa file khỏi directory không có nghĩa mọi bản sao đã biến mất. Dữ liệu có thể còn trong backup, snapshot, replica, journal, filesystem copy-on-write hoặc thiết bị flash.

Secure overwrite không được bảo đảm trên SSD, thin provisioned volume, copy-on-write filesystem và storage có snapshot. Nếu cần cryptographic erasure, mã hóa dữ liệu bằng key riêng có lifecycle rõ rồi hủy key theo quy trình có kiểm chứng; điều này chỉ hiệu quả nếu không còn bản sao key ở nơi khác.

## 35. Không coi delete là secure erase

Files.delete hoặc deleteIfExists chỉ xóa directory entry theo semantics filesystem. Nó không chứng minh block đã bị ghi đè hoặc mọi snapshot đã mất.

Không hứa rằng ghi zero nhiều lần sẽ xóa sạch dữ liệu trên mọi thiết bị. Cách xử lý phù hợp phụ thuộc media, encryption, backup và yêu cầu pháp lý. Với thiết bị cần thanh lý, dùng quy trình sanitization do tổ chức và nhà cung cấp storage hỗ trợ.

## 36. Memory, heap dump và crash dump

Plaintext và key có thể tồn tại trong heap, direct buffer, thread-local hoặc object graph. Heap dump, core dump và crash report có thể lưu lại các giá trị này.

- Tắt heap dump tự động nếu không có quy trình bảo vệ.
- Giới hạn quyền truy cập crash dump.
- Đặt retention ngắn.
- Không đính kèm dump vào ticket công khai.
- Không ghi secret vào exception hoặc diagnostic context.
- Tránh giữ plaintext lâu hơn cần thiết.
- Dùng buffer có vòng đời rõ và xóa best-effort khi phù hợp.

Java không bảo đảm xóa hoàn toàn mọi bản sao dữ liệu trong memory. String immutable, GC và JIT có thể tạo/copy giá trị; Arrays.fill chỉ là biện pháp best-effort, không phải secure erase guarantee.

## 37. Java: xóa best-effort byte buffer

~~~java
import java.util.Arrays;

byte[] plaintext = decrypt(ciphertext);
try {
    processSensitivePayload(plaintext);
} finally {
    Arrays.fill(plaintext, (byte) 0);
}
~~~

Giảm thời gian tồn tại của buffer là hữu ích, nhưng không chứng minh không còn bản sao trong heap hoặc register. Tránh convert secret thành String nếu không cần vì String không thể sửa nội dung sau khi tạo.

Nếu dùng direct ByteBuffer, việc overwrite và release cần theo dõi lifecycle; không dựa vào Cleaner/GC như một bảo đảm xóa ngay.

## 38. Quản lý rotation và compromise của key

Key rotation cần quy trình:

1. Tạo key version mới trong KMS/HSM.
2. Cấp quyền cho service identity dùng key mới.
3. Ghi key ID mới cho object/generation mới.
4. Rewrap DEK hoặc re-encrypt data theo policy.
5. Xác minh khả năng decrypt bằng key version mới.
6. Theo dõi object còn dùng key cũ.
7. Giữ key cũ trong thời gian cần restore backup.
8. Thu hồi key cũ khi mọi reference/retention đã kết thúc.

Khi key bị compromise, chỉ rotate cho file mới là chưa đủ. Cần xác định phạm vi dữ liệu bị ảnh hưởng, re-encrypt hoặc restore từ nguồn sạch, kiểm tra log/audit và thu hồi credential liên quan.

## 39. Access audit và phát hiện bất thường

Theo dõi các sự kiện:

- File permission hoặc ACL thay đổi.
- Đọc/ghi file nhạy cảm ngoài service identity.
- Nhiều lần decrypt thất bại.
- KMS unwrap bất thường.
- Export số lượng lớn.
- Backup/restore ngoài lịch.
- Tạo file tạm hoặc symlink lạ.
- Thay đổi CURRENT/manifest ngoài workflow.
- Truy cập log hoặc audit store trái phép.

Không ghi secret trong alert. Ghi actor, event code, logical object ID và correlation ID. Đồng bộ clock hệ thống để timeline audit có ý nghĩa; dùng sequence hoặc transaction ID cho thứ tự trong cùng store.

## 40. Quy trình phản ứng khi nghi ngờ rò rỉ

Khi phát hiện file hoặc log nhạy cảm bị lộ:

1. Bảo toàn evidence và audit trail.
2. Xác định loại dữ liệu, file, generation và backup bị ảnh hưởng.
3. Xác định actor, thời gian và phạm vi truy cập.
4. Thu hồi token/credential/key có khả năng bị lộ.
5. Cô lập export, log destination hoặc storage bị ảnh hưởng.
6. Đánh giá các bản sao, snapshot và backup.
7. Rotate/re-encrypt theo incident plan.
8. Khôi phục từ nguồn sạch nếu integrity bị ảnh hưởng.
9. Ghi nhận remediation và kiểm tra lại quyền truy cập.
10. Thực hiện thông báo theo quy trình tổ chức và nghĩa vụ áp dụng.

Không xóa file hoặc log ngay khi phát hiện nếu hành động đó phá hủy evidence. Cô lập truy cập trước, sau đó xử lý retention/evidence theo incident response policy.

## 41. Kiểm thử bảo mật

Các test cần có:

| Test | Kết quả mong đợi |
|---|---|
| User khác đọc data directory | Bị từ chối |
| User khác đọc temp/export | Bị từ chối |
| Thay đổi một bit ciphertext | AEAD authentication fail |
| Thay đổi AAD/record ID | Decrypt fail |
| Dùng sai key ID | Không trả plaintext |
| Reuse nonce dưới cùng key | Test/design review phát hiện và ngăn chặn |
| Path traversal trong manifest | Bị từ chối |
| Symlink trỏ ra ngoài root | Bị từ chối |
| Input chứa CR/LF trong log field | Không tạo log line giả |
| Token trong exception | Không xuất hiện trong log |
| Backup restore với key hợp lệ | Khôi phục được |
| Backup restore thiếu key | Báo lỗi rõ, không ghi plaintext giả |
| Temp file sau crash | Cleanup theo ownership và policy |
| Key rotation | File cũ và mới đọc theo policy |
| Delete file | Không tuyên bố secure erase nếu còn snapshot/backup |

Kiểm thử quyền nên chạy trên OS/filesystem thực tế. Unit test trong memory không chứng minh ACL hoặc directory permission đúng trên production.

## 42. Checklist thiết kế

Trước khi đưa storage vào production, hãy xác nhận:

- Dữ liệu được phân loại và chỉ lưu field cần thiết chưa?
- File name, directory, index và manifest có làm lộ PII không?
- Service account có least privilege không?
- Parent directory có ACL/permission an toàn không?
- Path traversal, symlink và TOCTOU đã được xử lý chưa?
- Temp/export có quyền và retention phù hợp không?
- Encryption dùng AEAD và nonce uniqueness được bảo đảm chưa?
- Key nằm ngoài data directory và có key ID/version không?
- AAD có ràng buộc ciphertext với record/generation không?
- Key rotation, recovery và compromise response đã có chưa?
- Log dùng allowlist, redaction và structured encoding không?
- CR/LF injection và exception leakage đã được test chưa?
- Backup, snapshot và log destination có encryption/access policy không?
- Heap dump, crash dump và support bundle được bảo vệ chưa?
- Retention bao phủ active data, temp, logs và backup chưa?
- Có hiểu giới hạn của delete và secure erase không?
- Audit log có integrity, access control và retention riêng không?
- Có test restore và kiểm thử trên filesystem/OS thực tế không?

## Kết luận

Bảo vệ dữ liệu nhạy cảm trên file và trong log là một bài toán vòng đời. Cần giảm dữ liệu được lưu, phân loại rõ, giới hạn quyền trên thư mục và file, mã hóa bằng AEAD, quản lý khóa bên ngoài data store, bảo vệ file tạm và kiểm soát mọi log destination.

Encryption không thay thế access control; permission không bảo vệ trước process đã có quyền đọc; delete không chứng minh dữ liệu đã biến mất khỏi backup hoặc thiết bị. Log, export, heap dump, snapshot và support bundle đều là nơi dữ liệu có thể bị lộ.

Một thiết kế đáng tin cậy kết hợp least privilege, authenticated encryption, nonce/key lifecycle, allowlist logging, audit, backup recovery, retention và kiểm thử trên môi trường thực tế. Hãy đánh giá cả plaintext path và ciphertext path, cả file chính lẫn bản sao vận hành, để dữ liệu được bảo vệ xuyên suốt quá trình sử dụng và lưu trữ.

