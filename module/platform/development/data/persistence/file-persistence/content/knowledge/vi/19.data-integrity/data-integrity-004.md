# Phân biệt phát hiện hỏng dữ liệu và chống sửa đổi có chủ đích

Một tệp có thể bị thay đổi vì nhiều lý do: ổ đĩa trả về byte sai, tiến trình dừng giữa lúc ghi, phần mềm có bug, người dùng vô tình sửa nội dung, hoặc một đối tượng cố ý thay record để thay đổi trạng thái ứng dụng. Các trường hợp này đều có thể làm byte khác đi, nhưng yêu cầu bảo vệ không giống nhau.

**Phát hiện hỏng dữ liệu** tập trung nhận biết dữ liệu khác với dữ liệu đã ghi hoặc không còn tuân theo format. Checksum như CRC32C rất hữu ích để phát hiện lỗi ngẫu nhiên. **Chống sửa đổi có chủ đích** cần xác minh nguồn gốc và tính xác thực của dữ liệu. Một checksum hoặc hash không khóa có thể được tính lại sau khi kẻ tấn công sửa file; vì vậy, nó không chứng minh file chưa bị giả mạo.

Để chọn đúng cơ chế, cần xác định threat model: ai có thể sửa file, có thể sửa cả metadata/checksum hay không, có truy cập được secret key không, và có thể thay thế toàn bộ file bằng một bản cũ hợp lệ không. CRC, hash, HMAC, chữ ký số, hash chain, Merkle tree và authenticated encryption giải quyết các phần khác nhau của bài toán. Không cơ chế đơn lẻ nào ngăn được mọi hình thức phá hoại như xóa file hoặc từ chối dịch vụ.

Bài học này phân biệt các mục tiêu đó, thiết kế record format có xác thực, trình bày ví dụ Java và cách kết hợp kiểm tra integrity với append-only log, snapshot, backup và recovery.

## 1. Hai mục tiêu bảo vệ khác nhau

| Mục tiêu | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Phát hiện lỗi ngẫu nhiên | Byte có bị thay đổi ngoài dự kiến không? | CRC32C, checksum, hash |
| Kiểm tra tính nhất quán | Các phần của file/record có khớp nhau không? | Length, sequence, checksum, invariant |
| Xác thực nội dung | Dữ liệu có được tạo bởi bên giữ khóa hợp lệ không? | HMAC, chữ ký số |
| Phát hiện thay đổi thứ tự/xóa record | Log có bị sửa, chèn, đổi thứ tự hoặc cắt bớt không? | Hash chain, MAC chain, signed checkpoint |
| Xác minh một phần dữ liệu lớn | Một block có thuộc segment đã được xác nhận không? | Merkle tree với root được xác thực |
| Giữ bí mật và phát hiện sửa ciphertext | Nội dung có bị đọc hoặc sửa khi lưu trữ không? | Authenticated encryption (AEAD) |
| Phát hiện rollback | File có bị thay bằng snapshot cũ nhưng hợp lệ không? | Trusted monotonic checkpoint/anchor bên ngoài file |

Checksum giúp phát hiện lỗi truyền/lưu trữ, nhưng không xác thực người tạo dữ liệu. HMAC xác thực dữ liệu bằng secret chung. Chữ ký số cho phép bên giữ public key xác minh mà không cần có quyền ký. Hash chain giúp liên kết thứ tự record. Anti-rollback cần một điểm tin cậy không thể bị thay thế cùng file đang bảo vệ.

## 2. Xác định threat model trước khi chọn thuật toán

Không có thuật toán “integrity” chung cho mọi rủi ro. Hãy liệt kê năng lực của đối tượng có thể gây lỗi:

| Tình huống | Đối tượng có thể làm gì? | Cần bảo vệ |
|---|---|---|
| Lỗi phần cứng hoặc truyền dữ liệu | Làm một số bit thay đổi | Checksum mạnh, bản sao/backup |
| Process crash | Để lại header, payload hoặc record cuối chưa hoàn chỉnh | Framing, commit marker, recovery |
| Người dùng vô tình sửa file | Thay byte mà không biết format | Checksum/hash và validation |
| Người có quyền ghi thư mục dữ liệu | Sửa payload, length, sequence và checksum | HMAC/chữ ký, quyền hệ điều hành, audit |
| Kẻ tấn công sửa cả file lẫn hash đi kèm | Tính lại hash sau khi sửa | Secret key hoặc private signing key được giữ riêng |
| Kẻ tấn công thay file bằng bản cũ hợp lệ | Replay snapshot/log đã ký trước đó | Trusted checkpoint hoặc monotonic counter bên ngoài |
| Secret key bị lộ | Tạo tag hoặc chữ ký giả tùy loại khóa | Key rotation, revoke, incident recovery |
| Kẻ tấn công xóa file hoặc chặn I/O | Làm dữ liệu không truy cập được | Backup, replication, availability controls |

Một ứng dụng chỉ cần phát hiện lỗi đĩa có thể dùng CRC32C và backup. Nếu người có quyền ghi thư mục cũng được xem là đối tượng cần chống lại, CRC hoặc SHA-256 đặt cạnh file là không đủ. Nếu đối tượng có thể xóa hoặc rollback toàn bộ storage, cần bản sao và checkpoint được giữ ở một miền tin cậy khác.

## 3. Checksum: phát hiện lỗi ngẫu nhiên

Checksum là giá trị tính từ byte của dữ liệu để kiểm tra xem dữ liệu đọc lại có khớp với dữ liệu đã ghi hay không.

**CRC32C** thường dùng cho lỗi ngẫu nhiên vì tính nhanh và phát hiện tốt nhiều dạng lỗi bit/burst. Nó phù hợp với record log, page, block hoặc frame cần kiểm tra nhanh.

Lớp CRC32C có trong Java từ JDK 9. Nếu phải chạy trên JDK cũ hơn, cần provider hoặc thư viện có triển khai CRC32C tương thích; không tự thay bằng CRC32 rồi coi hai thuật toán là cùng format.

Quy trình:

1. Serialize record thành byte theo format đã định nghĩa.
2. Tính CRC trên các byte cần bảo vệ.
3. Ghi checksum cùng record.
4. Khi đọc, tính lại checksum trên đúng vùng byte.
5. So sánh với checksum đã lưu; nếu khác, đánh dấu record hỏng.

Ví dụ Java:

~~~java
import java.util.zip.CRC32C;

static int crc32c(byte[] bytes) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, bytes.length);
    return (int) crc.getValue();
}

static boolean verifyCrc32c(byte[] data, int storedCrc) {
    return crc32c(data) == storedCrc;
}
~~~

CRC không phải cơ chế xác thực. Người sửa file có thể thay payload, tính lại CRC32C và ghi checksum mới. Record giả vẫn vượt qua kiểm tra CRC. CRC cũng không bảo vệ khỏi việc thay toàn bộ file bằng một bản cũ.

Không nên gọi CRC là “chống giả mạo”. Tên gọi chính xác là kiểm tra lỗi hoặc kiểm tra tính toàn vẹn trước lỗi ngẫu nhiên.

## 4. Hash mật mã: nhận biết nội dung khác

SHA-256 tạo digest có kích thước cố định từ nội dung. Nếu một byte thay đổi, digest gần như chắc chắn thay đổi. Hash hữu ích để:

- Xác minh file sau khi copy hoặc restore.
- So sánh hai bản backup.
- Xác minh block hoặc segment.
- Làm thành phần của hash chain hoặc Merkle tree.

Ví dụ:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] data) throws NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    return digest.digest(data);
}
~~~

Tuy nhiên, nếu digest được lưu ngay cạnh file và kẻ tấn công sửa được cả hai, họ chỉ cần tính lại SHA-256. Hash không khóa chỉ chứng minh nội dung khớp với digest được cung cấp; nó không chứng minh digest đó đến từ nguồn đáng tin.

Hash có thể xác thực gián tiếp nếu digest được bảo vệ độc lập, ví dụ digest được ký số hoặc lưu trong một hệ thống audit chỉ cho phép ghi. Điểm quan trọng là nguồn chứa digest phải nằm ngoài phạm vi bị sửa cùng file.

## 5. HMAC: xác thực bằng secret key dùng chung

HMAC kết hợp hash mật mã với secret key. Bên tạo và bên xác minh phải có cùng secret. Nếu không biết key, người sửa file không thể tính tag HMAC hợp lệ với xác suất thực tế đáng kể.

HMAC phù hợp khi:

- Một ứng dụng hoặc nhóm service đáng tin cùng giữ secret.
- Cần phát hiện record bị sửa bởi người chỉ có quyền ghi file.
- Không cần bên thứ ba xác minh công khai ai đã ký dữ liệu.

Ví dụ tạo và xác minh HMAC-SHA-256:

~~~java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;

static byte[] hmacSha256(SecretKey key, byte[] authenticatedBytes)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(authenticatedBytes);
}

static boolean verifyHmac(SecretKey key, byte[] authenticatedBytes,
                          byte[] storedTag)
        throws GeneralSecurityException {
    byte[] expectedTag = hmacSha256(key, authenticatedBytes);
    return MessageDigest.isEqual(expectedTag, storedTag);
}
~~~

MessageDigest.isEqual được ưu tiên hơn phép so sánh byte tự viết có dừng ngay tại byte đầu tiên khác nhau. Không viết verifier tự tạo timing behavior dễ đoán qua thời gian phản hồi.

Đoạn mã nhận SecretKey đã được nạp từ một nguồn quản lý khóa. Không hard-code secret trong source, không ghi key ra log và không lưu key cạnh file được bảo vệ. File permission giúp hạn chế truy cập nhưng không thay thế việc giữ secret ở một trust boundary riêng.

HMAC không cung cấp non-repudiation: mọi bên có secret đều có thể tạo tag hợp lệ. Nếu một service chỉ cần xác minh mà không được phép tạo record, chữ ký số thường phù hợp hơn.

## 6. Chữ ký số: xác minh công khai

Chữ ký số dùng private key để ký và public key để xác minh. Bên đọc có thể xác minh chữ ký mà không có khả năng tạo chữ ký mới.

Chữ ký phù hợp khi:

- Một tiến trình phát hành snapshot, manifest hoặc bundle dữ liệu.
- Nhiều reader cần xác minh nguồn phát hành.
- Reader không nên giữ secret có khả năng tạo dữ liệu được chấp nhận.
- Cần phân biệt dữ liệu được ký bởi các producer khác nhau.

Ví dụ Ed25519 trên JDK 15 trở lên, nơi provider JDK chuẩn hỗ trợ thuật toán này:

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

static byte[] signEd25519(PrivateKey privateKey, byte[] message)
        throws GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initSign(privateKey);
    signature.update(message);
    return signature.sign();
}

static boolean verifyEd25519(PublicKey publicKey, byte[] message,
                             byte[] signedBytes)
        throws GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initVerify(publicKey);
    signature.update(message);
    return signature.verify(signedBytes);
}
~~~

Private key chỉ nằm ở nơi phát hành dữ liệu và cần được bảo vệ nghiêm ngặt. Reader chỉ cần public key. Public key vẫn phải được phân phối qua một kênh tin cậy; nếu kẻ tấn công thay cả file lẫn public key mà ứng dụng dùng để xác minh, chữ ký không còn ý nghĩa.

Chữ ký chứng minh dữ liệu được ký bởi private key tương ứng. Nó không tự chứng minh dữ liệu mới nhất, không ngăn xóa file và không ngăn rollback về một snapshot cũ vẫn có chữ ký hợp lệ.

## 7. So sánh CRC, hash, HMAC và chữ ký

| Cơ chế | Phát hiện lỗi ngẫu nhiên | Chống sửa file khi không có key | Ai có thể xác minh? | Ai có thể tạo giá trị hợp lệ? |
|---|---|---|---|---|
| CRC32C | Có | Không | Bất kỳ ai | Bất kỳ ai |
| SHA-256 không khóa | Có | Không nếu digest cũng bị thay | Bất kỳ ai | Bất kỳ ai |
| HMAC-SHA-256 | Có | Có, nếu secret còn an toàn | Bên giữ secret | Bên giữ secret |
| Chữ ký số | Có | Có, nếu public key tin cậy và private key an toàn | Bất kỳ bên có public key tin cậy | Bên giữ private key |

Có thể kết hợp CRC32C để phát hiện lỗi nhanh trong đường đọc nóng và HMAC/chữ ký ở ranh giới tin cậy. Nhưng không cần thêm nhiều thuật toán chỉ để tạo cảm giác an toàn; hãy xác định mỗi lớp bảo vệ giải quyết threat nào.

## 8. Xác thực cả header và payload

Một lỗi thiết kế phổ biến là chỉ MAC payload mà bỏ qua metadata. Người sửa có thể giữ nguyên payload nhưng đổi sequence, length, record type, file ID hoặc generation để thay đổi ý nghĩa dữ liệu.

Một record format có xác thực có thể là:

~~~text
+-----------+---------+----------+----------+----------+---------+
| magic     | version | fileId   | sequence | length   | keyId   |
+-----------+---------+----------+----------+----------+---------+
| payload bytes ...                                      |
+--------------------------------------------------------+
| HMAC-SHA-256 tag (32 bytes)                             |
+--------------------------------------------------------+
~~~

Tag phải bao phủ tất cả trường có ảnh hưởng đến cách diễn giải record:

- Domain/purpose identifier để không dùng tag của loại dữ liệu này cho loại khác.
- Magic, format version và algorithm identifier.
- File/store ID và generation ID.
- Record type, sequence và transaction ID.
- Payload length và các metadata cần thiết.
- Payload byte chính xác.

Không đưa chính tag vào vùng được MAC. Encoding phải xác định byte order, độ dài trường, cách mã hóa chuỗi và cách biểu diễn null. Nếu serialize object thành JSON, phải có canonical representation; hai JSON tương đương về ý nghĩa nhưng khác thứ tự field hoặc whitespace sẽ tạo digest khác.

Ví dụ khái niệm:

~~~text
authenticatedBytes =
    domain || version || fileId || generation ||
    sequence || recordType || payloadLength || keyId || payload

tag = HMAC(secretKey[keyId], authenticatedBytes)
~~~

Reader cần parse header tối thiểu để biết length và keyId, nhưng phải giới hạn length trước khi cấp phát. Sau đó đọc đủ payload và tag, tái tạo đúng authenticatedBytes, xác minh tag rồi mới tin metadata và chuyển payload cho parser nghiệp vụ.

## 9. Ví dụ HMAC cho một record file-backed

Ví dụ sau minh họa cách tạo tag cho byte đã được serialize. Hàm encodeRecordHeader phải dùng một định dạng cố định, có length-prefix và byte order được quy định. keyId được đưa vào header và vùng xác thực để ngăn thay khóa hoặc thay metadata không bị phát hiện.

~~~java
import javax.crypto.SecretKey;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.security.GeneralSecurityException;

record RecordData(
        int formatVersion,
        String fileId,
        long generation,
        long sequence,
        String keyId,
        byte[] payload) {}

static byte[] authenticatedBytes(RecordData record)
        throws IOException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    try (DataOutputStream out = new DataOutputStream(bytes)) {
        out.writeUTF("DATA_PERSISTENCE_RECORD_V1");
        out.writeInt(record.formatVersion());
        out.writeUTF(record.fileId());
        out.writeLong(record.generation());
        out.writeLong(record.sequence());
        out.writeUTF(record.keyId());
        out.writeInt(record.payload().length);
        out.write(record.payload());
    }
    return bytes.toByteArray();
}

static byte[] createTag(RecordData record, SecretKey key)
        throws IOException, GeneralSecurityException {
    return hmacSha256(key, authenticatedBytes(record));
}

static boolean verifyRecord(RecordData record, SecretKey key,
                            byte[] storedTag)
        throws IOException, GeneralSecurityException {
    return verifyHmac(key, authenticatedBytes(record), storedTag);
}
~~~

DataOutputStream.writeUTF dùng modified UTF-8 và có giới hạn độ dài riêng; ví dụ này chỉ minh họa việc tạo encoding xác định. Một format production nên đặc tả encoding rõ ràng, kiểm tra giới hạn từng chuỗi và không phụ thuộc một serializer không canonical. Không dùng chính object đã parse không kiểm tra để tái tạo header nếu parser có thể chuẩn hóa hoặc bỏ qua byte lạ.

Trong triển khai thực tế, hãy xác minh MAC trên byte gốc của header và payload đã đọc, sau đó mới parse payload. Việc tạo một đối tượng RecordData từ dữ liệu chưa xác thực rồi gọi serializer có thể tạo byte khác với byte gốc và làm sai mục tiêu xác minh.

## 10. Hash chain cho append-only log

Một hash chain liên kết record hiện tại với digest của record trước:

~~~text
H0 = initial hash
H1 = SHA-256(domain || fileId || generation || sequence1 || length1 || payload1 || H0)
H2 = SHA-256(domain || fileId || generation || sequence2 || length2 || payload2 || H1)
H3 = SHA-256(domain || fileId || generation || sequence3 || length3 || payload3 || H2)
~~~

Nếu một record bị sửa hoặc đổi thứ tự, các digest phía sau không còn khớp. Hash chain hữu ích cho audit log và append-only journal vì reader có thể kiểm tra tính liên tục từ đầu đến cuối.

Tuy nhiên, hash chain không khóa vẫn có thể bị tính lại toàn bộ nếu kẻ tấn công có quyền rewrite toàn bộ file. Kẻ tấn công cũng có thể cắt bỏ suffix hợp lệ và giữ prefix cũ. Để chống sửa, có thể dùng HMAC chain; để chống rollback/truncation, cần lưu digest cuối cùng hoặc checkpoint ở một nơi tin cậy bên ngoài file.

Một record chain nên bao gồm file ID, generation, sequence, length, payload và digest trước đó. Không chỉ hash payload vì metadata sequence và thứ tự cũng cần được bảo vệ.

## 11. Checkpoint bên ngoài để chống rollback

Giả sử file hiện tại có hash chain hợp lệ đến sequence 500. Một đối tượng có thể thay file bằng bản backup cũ kết thúc ở sequence 450. Chain của bản cũ vẫn hợp lệ; chữ ký của snapshot cũ cũng vẫn hợp lệ.

Để phát hiện rollback, cần một anchor độc lập ghi nhận tối thiểu:

- Logical store ID.
- Generation/epoch hiện hành.
- Sequence hoặc transaction watermark cao nhất đã chấp nhận.
- Digest cuối hoặc Merkle root tương ứng.
- Thời điểm/phiên bản policy nếu cần.

Anchor có thể nằm trong một service quản lý tin cậy, remote audit log append-only, thiết bị bảo vệ khóa hoặc một miền backup có quyền ghi riêng. Nếu anchor nằm trong cùng thư mục mà đối tượng tấn công có thể thay thế, nó không bảo vệ được rollback.

Khi mở store, reader so sánh generation, watermark và digest của file với anchor. File cũ hơn anchor phải bị từ chối hoặc đưa vào recovery có kiểm soát. Không tự hạ anchor để chấp nhận snapshot cũ; thao tác đó cần quy trình restore được ủy quyền và audit riêng.

Việc publish file và cập nhật anchor bên ngoài là hai thao tác ở hai miền lưu trữ, nên không tự động nguyên tử cùng nhau. Cần protocol cho cửa sổ crash, ví dụ anchor hỗ trợ trạng thái PREPARED chứa expected-old và candidate-new digest: ghi PREPARED, publish manifest đã xác minh, rồi commit anchor sang digest mới. Sau restart, recovery đối chiếu manifest với PREPARED để hoàn tất commit hoặc hủy candidate theo policy. Nếu anchor chỉ hỗ trợ compare-and-set một bước, phải định nghĩa rõ cách xử lý khi manifest đã publish nhưng anchor chưa tiến; không tự hạ anchor hoặc chấp nhận một candidate chỉ vì chữ ký hợp lệ.

## 12. Merkle tree cho segment lớn

Với segment lớn, xác minh toàn bộ file mỗi lần đọc có thể tốn kém. Merkle tree chia dữ liệu thành block, hash từng block rồi kết hợp các hash thành root:

~~~text
             Merkle root
              /       \
          hash AB     hash CD
           /  \        /  \
         h(A) h(B)   h(C) h(D)
          |    |      |    |
        blockA blockB blockC blockD
~~~

Reader có thể xác minh một block bằng Merkle proof gồm các sibling hashes trên đường từ leaf đến root. Nhưng root phải được xác thực bằng HMAC, chữ ký hoặc trusted anchor. Một Merkle root không xác thực được lưu cạnh file có thể bị thay cùng các block.

Merkle tree phù hợp với segment immutable, backup chunk, object store hoặc dữ liệu cần xác minh từng phần. Khi segment thay đổi, root và proof phải được tạo lại; không tái sử dụng root cũ cho nội dung mới.

## 13. Authenticated encryption: bảo mật nội dung và xác thực ciphertext

Nếu dữ liệu cần được giữ bí mật, dùng authenticated encryption như AES-GCM. AEAD vừa mã hóa vừa tạo authentication tag để phát hiện ciphertext hoặc associated data bị sửa.

Associated data (AAD) là metadata không mã hóa nhưng được xác thực, ví dụ file ID, generation, sequence, record type và format version. Điều này ngăn kẻ tấn công đổi metadata mà không làm tag thất bại.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.GeneralSecurityException;

static byte[] encryptAesGcm(SecretKey key, byte[] nonce,
                            byte[] aad, byte[] plaintext)
        throws GeneralSecurityException {
    if (nonce.length != 12) {
        throw new IllegalArgumentException("GCM nonce must be 12 bytes");
    }
    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(aad);
    return cipher.doFinal(plaintext); // ciphertext || authentication tag
}

static byte[] decryptAesGcm(SecretKey key, byte[] nonce,
                            byte[] aad, byte[] ciphertextAndTag)
        throws GeneralSecurityException {
    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(aad);
    return cipher.doFinal(ciphertextAndTag);
}
~~~

Nếu authentication tag sai, decrypt thường ném AEADBadTagException. Không đưa plaintext ra parser hoặc side effect trước khi doFinal xác minh thành công. Nonce GCM phải duy nhất với mỗi lần mã hóa dưới cùng key; tái sử dụng nonce có thể phá hỏng bảo mật. Hãy dùng nonce 96 bit theo chuẩn triển khai và cơ chế bảo đảm uniqueness qua restart/backup, chẳng hạn counter được quản lý bền vững hoặc random nonce với xác suất va chạm được đánh giá phù hợp.

Mã hóa không tự giải quyết rollback. Một ciphertext cũ có tag hợp lệ vẫn có thể được phát lại. Cần sequence/generation được xác thực và anti-rollback anchor bên ngoài nếu threat model yêu cầu.

## 14. Chọn HMAC, chữ ký hay AEAD

| Nhu cầu | Lựa chọn |
|---|---|
| Phát hiện bit flip, không có đối tượng cố ý sửa | CRC32C hoặc checksum |
| So sánh nội dung với digest nhận từ kênh tin cậy | SHA-256 |
| Một nhóm service cùng xác thực và tạo record | HMAC-SHA-256 |
| Reader xác minh nhưng không được phép tạo record | Chữ ký số |
| Cần vừa giữ bí mật vừa xác thực record | AES-GCM hoặc AEAD phù hợp |
| Segment lớn cần proof cho từng block | Merkle tree với root được xác thực |
| Chống thay bằng bản cũ hợp lệ | Trusted monotonic checkpoint/anchor |

Có thể kết hợp các cơ chế: CRC32C cho phát hiện lỗi nhanh khi đọc block, HMAC cho xác thực record, và signed checkpoint để phát hiện rollback. Mỗi cơ chế cần mục đích rõ ràng, không nên coi chúng là thay thế trực tiếp cho nhau.

## 15. Bảo vệ metadata và manifest

Nếu chỉ record payload được xác thực, attacker có thể thay:

- Generation ID để trỏ sang snapshot cũ.
- Sequence để làm record mới trông như record cũ hoặc ngược lại.
- Length để thay ranh giới record.
- File/partition ID để chuyển record sang store khác.
- Algorithm ID hoặc key ID để ép reader chọn sai verifier.
- Manifest để trỏ đến segment hoặc index không thuộc cùng generation.

Vì vậy, manifest và metadata điều phối cần được xác thực như data record. Manifest nên bao gồm generation, danh sách segment, schema version, sequence range, index generation và digest/root của các thành phần. Ký hoặc MAC toàn bộ canonical manifest.

Reader xác minh manifest trước khi mở segment. Sau đó xác minh segment thuộc đúng store/generation và sequence range được manifest khai báo. Không chỉ tin tên file hoặc timestamp.

## 16. Quản lý secret key

HMAC chỉ mạnh khi secret được giữ bí mật. Một số nguyên tắc:

- Không hard-code key trong source code, script hoặc file cấu hình được commit.
- Không ghi key hoặc toàn bộ secret material vào log.
- Giữ key ngoài thư mục dữ liệu mà key đang bảo vệ.
- Dùng Java KeyStore, OS credential store, KMS hoặc HSM phù hợp với môi trường.
- Hạn chế process/user có quyền đọc key.
- Có quy trình backup và restore key riêng; backup dữ liệu không có key tương ứng có thể không đọc được.
- Ghi nhận key ID, không ghi secret.
- Phân tách key dùng để mã hóa, key dùng HMAC và key ký nếu chính sách yêu cầu.

Một file KeyStore được đặt cạnh data file và được bảo vệ bằng mật khẩu hard-coded không tạo ra ranh giới tin cậy đáng kể. Cần xem xét cả nơi lưu keystore, cách cấp mật khẩu và quyền của process.

## 17. Rotation và thu hồi key

Record nên chứa key ID và algorithm/version để reader biết dùng key nào. Khi rotation:

1. Tạo key mới và đưa vào key registry tin cậy.
2. Writer bắt đầu tạo record mới bằng key mới.
3. Reader vẫn xác minh record cũ bằng key cũ trong thời gian retention.
4. Backup cũ tiếp tục cần key cũ cho đến khi hết thời hạn khôi phục.
5. Có thể re-MAC hoặc re-sign dữ liệu cũ bằng một quy trình migration có audit.
6. Chỉ retire key cũ khi không còn file/backup cần xác minh bằng key đó.

Nếu key bị lộ, dừng chấp nhận record mới ký bằng key bị compromise theo policy, thay key và đánh giá lại dữ liệu được ký trong khoảng thời gian rủi ro. Chỉ đổi key không thể chứng minh những record đã bị sửa trước khi phát hiện compromise là nguyên bản.

## 18. Xử lý sai MAC hoặc chữ ký

MAC/signature mismatch có thể do:

- Payload hoặc metadata bị thay đổi.
- File bị hỏng ngẫu nhiên.
- Reader dùng sai key hoặc key ID.
- Canonicalization/format version không khớp.
- Key đã rotation nhưng registry không có key cũ.
- Record bị cắt hoặc tag chưa được ghi đủ.

Không tự động sửa tag hoặc tính lại tag bằng key hiện tại. Làm vậy sẽ biến dữ liệu không xác thực thành dữ liệu được ứng dụng chấp nhận. Hãy:

1. Dừng sử dụng record/generation bị ảnh hưởng.
2. Giữ bản gốc hoặc quarantine nếu policy cho phép.
3. Ghi nhận file ID, generation, sequence, key ID và loại lỗi, không ghi secret/payload nhạy cảm.
4. Kiểm tra key registry và format version.
5. So sánh với backup hoặc bản sao đã xác minh độc lập.
6. Restore/rebuild theo quy trình được ủy quyền.

Sai key không đồng nghĩa chắc chắn có tấn công; nhưng cho đến khi xác minh được nguyên nhân, không được coi record là đáng tin.

## 19. Chống chèn, đổi thứ tự và cắt log

HMAC từng record độc lập có thể xác thực nội dung mỗi record, nhưng nếu không xác thực sequence/chain thì attacker có thể sắp xếp lại hoặc bỏ record mà từng record còn lại vẫn có MAC hợp lệ.

Để phát hiện thao tác trên log:

- MAC/sign từng record với sequence và log ID.
- Bảo đảm sequence tuân theo protocol.
- Liên kết record với digest/MAC của record trước nếu cần phát hiện reorder/deletion.
- Ghi checkpoint cuối vào một miền tin cậy bên ngoài.
- Dùng transaction commit marker để xác định ranh giới giao dịch hoàn chỉnh.

Một record hợp lệ về MAC nhưng sequence bị lặp hoặc gap trái protocol vẫn phải bị từ chối. Authentication chứng minh byte đã được tạo bởi bên có key; sequence và transaction rules chứng minh record nằm đúng vị trí trong lịch sử được chấp nhận.

## 20. Atomic write và integrity

Atomic replacement giúp reader thấy phiên bản file cũ hoặc file mới thay vì một tệp bị truncate rồi ghi lại dở. Nhưng atomic move không tự xác thực nội dung. Attacker có thể tạo một file mới với payload và checksum giả rồi atomic replace target.

Quy trình snapshot/manifest có thể là:

1. Serialize nội dung canonical.
2. Tính checksum hoặc MAC/chữ ký trên header và payload.
3. Ghi data, tag và footer vào temp file cùng filesystem.
4. Gọi FileChannel.force(true) theo durability policy.
5. Đọc lại và xác minh nội dung temp.
6. Publish bằng atomic move nếu provider hỗ trợ.
7. Cập nhật trusted checkpoint/anchor sau khi publish theo protocol.

Nếu atomic move không được hỗ trợ, cần fallback đã thiết kế rõ ràng hoặc báo lỗi. Không âm thầm thay bằng truncate-and-write nếu hợp đồng yêu cầu atomicity. Khi chỉ định ATOMIC_MOVE, các option khác bị bỏ qua theo hợp đồng API; nếu target đã tồn tại, việc provider thay thế hay báo lỗi là phụ thuộc implementation. Phải kiểm thử semantics thay thế trên filesystem mục tiêu, đặc biệt với manifest CURRENT. Directory entry durability còn phụ thuộc filesystem; Java không cung cấp fsync thư mục portable trên mọi nền tảng.

## 21. Recovery phải xác minh trước khi replay

Sau crash, không nên replay record chỉ vì framing và length hợp lệ. Trình tự đọc an toàn:

1. Kiểm tra file type, size và giới hạn.
2. Parse header tối thiểu để xác định version/length/key ID.
3. Kiểm tra length trước khi cấp phát.
4. Đọc đủ payload, tag/checksum và trailer.
5. Xác minh CRC/hash để phát hiện lỗi ngẫu nhiên.
6. Xác minh HMAC/chữ ký/AEAD nếu threat model yêu cầu.
7. Kiểm tra generation, sequence, transaction marker và anti-rollback anchor.
8. Chỉ sau đó mới parse payload sâu và áp dụng nghiệp vụ.

Nếu record cuối thiếu tag, đó có thể là partial write. Nếu tag đủ nhưng sai, record là suspect; không tự tính lại tag. Nếu record ở giữa log không xác thực được, dừng replay thay vì bỏ qua rồi tiếp tục như thể lịch sử còn liên tục.

Recovery chỉ được truncate tail khi format và policy cho phép, có exclusive recovery lock, đã giữ bằng chứng cần thiết và xác định được last committed offset. Không truncate corruption ở giữa log.

## 22. Integrity không thay thế authorization và access control

HMAC hoặc chữ ký phát hiện nội dung không được tạo bởi bên có key. Chúng không ngăn người dùng có quyền ghi xóa file, làm đầy đĩa, khóa process hoặc xóa backup. Cần kết hợp:

- Quyền thư mục và file theo nguyên tắc least privilege.
- Tách user chạy ứng dụng khỏi user quản trị/backup.
- Stable lock file và protocol đồng bộ writer.
- Backup ngoài storage root hoặc miền quyền ghi.
- Audit log append-only ở miền tin cậy khác nếu cần.
- Giới hạn dung lượng và theo dõi lỗi I/O.
- Quy trình cấp/thu hồi key và incident response.

File permission, ACL và FileLock là lớp kiểm soát truy cập/điều phối. Chúng hữu ích nhưng không phải bằng chứng mật mã rằng byte chưa bị sửa.

## 23. Các giới hạn cần hiểu rõ

| Cơ chế | Không tự giải quyết |
|---|---|
| CRC32C | Attacker sửa payload và tính lại CRC |
| SHA-256 cạnh file | Attacker sửa cả file và digest |
| HMAC | Key bị lộ; xóa file; rollback nếu không có anchor |
| Chữ ký số | Private key bị lộ; rollback về bản cũ vẫn ký hợp lệ |
| Hash chain | Rewrite lại toàn chain nếu không có anchor tin cậy |
| Merkle tree | Root bị thay nếu root không được xác thực |
| AES-GCM | Nonce reuse; key compromise; replay ciphertext cũ |
| Atomic move | Nội dung giả nhưng được publish nguyên tử; mọi vấn đề directory durability |
| File permission/lock | Attacker có quyền quản trị hoặc không tuân thủ advisory lock |

Thiết kế tốt cần nói rõ guarantee nào được cung cấp và đối tượng nào nằm ngoài threat model.

## 24. Kiểm thử phát hiện lỗi và chống sửa đổi

Kiểm thử nên tách hai nhóm mục tiêu:

| Test | Kết quả mong đợi |
|---|---|
| Lật một bit trong payload, giữ CRC cũ | CRC mismatch |
| Lật một bit trong header | Checksum/MAC/signature mismatch hoặc format validation fail |
| Sửa payload rồi tính lại CRC | CRC pass nhưng HMAC/signature fail |
| Sửa payload rồi tính lại SHA-256 lưu cạnh file | Hash tự lưu pass; test chứng minh hash không xác thực nguồn |
| Sửa payload nhưng không có HMAC key | HMAC verification fail |
| Dùng sai key ID/key | Verification fail rõ ràng, không auto-repair |
| Sửa sequence nhưng giữ payload | MAC/signature fail nếu sequence được bảo vệ |
| Đổi thứ tự hai record | Chain/sequence validation fail |
| Cắt suffix của log | External checkpoint/anchor phát hiện rollback/truncation |
| Restore snapshot cũ có chữ ký hợp lệ | Anti-rollback anchor từ chối |
| Sửa Merkle block nhưng giữ root đã ký | Merkle proof fail |
| Sửa AAD hoặc ciphertext AES-GCM | AEADBadTagException |
| Dùng lại nonce trong test harness | Kiểm tra nonce allocator từ chối reuse |
| Rotation key | Reader xác minh record cũ và mới bằng đúng key ID |
| Crash khi ghi temp | Target cũ còn hợp lệ; temp dở không được publish |
| Crash sau publish trước anchor update | Recovery đối chiếu manifest/anchor theo protocol |

Nên có known-answer test cho CRC, SHA, HMAC, Ed25519 và AES-GCM từ test vector chuẩn. Không chỉ kiểm tra hai lần gọi cùng implementation cho cùng kết quả vì một bug giống nhau ở writer và reader có thể làm test đó vẫn pass.

## 25. Quan sát và vận hành

Các metric và audit event hữu ích:

- Số checksum mismatch theo file/segment.
- Số MAC/signature/AEAD verification failure.
- Số record có sequence gap, duplicate hoặc chain mismatch.
- Generation và trusted watermark hiện hành.
- Key ID đang dùng để ghi và tập key còn dùng để xác minh.
- Số lần restore, quarantine và rebuild.
- Thời gian verify segment/Merkle proof.
- Số lần anti-rollback check từ chối snapshot.

Không ghi secret, private key, HMAC key hoặc payload nhạy cảm. Khi verification thất bại, log mã lỗi, file ID, generation, sequence và key ID để điều tra. Tránh tự động retry vô hạn một record có MAC sai.

## 26. Checklist thiết kế

Trước khi triển khai integrity protection, hãy xác nhận:

- Threat model xác định ai có thể sửa file, hash, key và backup.
- CRC/checksum chỉ được dùng cho lỗi ngẫu nhiên.
- Hash không khóa không bị nhầm với xác thực nguồn.
- HMAC hoặc chữ ký bao phủ header, metadata và payload.
- Encoding/canonicalization có đặc tả cố định.
- Length được giới hạn trước khi cấp phát.
- Tag được xác minh trước khi dùng payload hoặc chạy side effect.
- MAC comparison không dùng vòng lặp dừng sớm tự viết.
- Key được giữ ngoài trust boundary của data file.
- Key ID, rotation, backup và revocation có policy.
- Hash chain/Merkle root được neo bằng MAC, chữ ký hoặc trusted anchor.
- Anti-rollback checkpoint nằm ngoài miền có thể bị thay cùng file.
- AEAD nonce không bao giờ bị tái sử dụng dưới cùng key.
- Manifest và generation metadata cũng được xác thực.
- Recovery giữ bằng chứng và không tự sửa tag sai.
- Atomic replace, force và directory durability được kiểm thử trên filesystem mục tiêu.
- Có test phân biệt lỗi ngẫu nhiên, sửa đổi có chủ đích, replay và rollback.

Phát hiện hỏng dữ liệu và chống sửa đổi có chủ đích là hai mục tiêu liên quan nhưng khác nhau. CRC32C và hash giúp phát hiện byte thay đổi; HMAC và chữ ký số xác thực nguồn gốc; hash chain và Merkle tree bảo vệ quan hệ giữa các record/block; AEAD bảo vệ ciphertext và metadata; trusted checkpoint phát hiện rollback. Khi chọn cơ chế theo threat model, xác thực cả metadata lẫn payload, giữ key ngoài vùng dữ liệu và xác minh trước khi recovery/replay, file persistence có thể phát hiện sửa đổi đáng tin cậy hơn mà vẫn giữ được quy trình phục hồi rõ ràng.
