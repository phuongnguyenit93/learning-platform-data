# Kiểm tra tính xác thực khi cần phát hiện sửa đổi có chủ đích

Một file có thể đọc được, đúng định dạng và có checksum hợp lệ nhưng vẫn đã bị người khác sửa. Nếu ứng dụng chỉ tính SHA-256 trên nội dung rồi lưu cả nội dung lẫn checksum cạnh nhau, attacker có quyền ghi file có thể thay payload và tính lại SHA-256. Ứng dụng sẽ không phát hiện được thay đổi đó.

Khi cần phát hiện sửa đổi có chủ đích, ứng dụng phải xác minh được dữ liệu đến từ một bên nắm giữ khóa tin cậy. Với kho file Java, có thể dùng message authentication code (MAC), chữ ký số hoặc authenticated encryption tùy threat model. Các cơ chế này phải bảo vệ cả payload lẫn metadata như store ID, record ID, sequence, revision, format version và key ID.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, bài học này phân biệt checksum với xác thực mật mã, lựa chọn HMAC hoặc chữ ký số, tích hợp kiểm tra vào record framing, bảo vệ chuỗi WAL, quản lý và xoay vòng khóa, phát hiện replay/rollback, xác minh backup và xây dựng test phát hiện tampering. Mục tiêu là để ứng dụng từ chối dữ liệu không xác thực và giữ đủ bằng chứng phục vụ điều tra.

## 1. Tính toàn vẹn và tính xác thực khác nhau thế nào?

Hai câu hỏi thường bị gộp làm một:

- **Integrity:** các byte có còn nguyên vẹn so với một giá trị tham chiếu đáng tin cậy không?
- **Authenticity:** dữ liệu có được tạo hoặc phê duyệt bởi một bên mà hệ thống tin cậy không?

Checksum và hash không khóa có thể phát hiện lỗi ngẫu nhiên như bit flip, sector lỗi hoặc ghi thiếu nếu giá trị tham chiếu được bảo vệ độc lập. Chúng không chứng minh ai tạo dữ liệu. Nếu attacker có thể sửa cả file và checksum, họ có thể tạo một cặp mới vẫn hợp lệ.

MAC và chữ ký số gắn dữ liệu với một khóa tin cậy. Khi xác minh thất bại, ứng dụng có bằng chứng rằng nội dung hoặc metadata không còn khớp với thông tin đã được xác thực.

## 2. Threat model trước khi chọn thuật toán

Hãy viết rõ attacker có thể làm gì:

| Khả năng của attacker | Rủi ro | Cơ chế cần xem xét |
|---|---|---|
| Chỉ đọc file | Lộ dữ liệu | Mã hóa |
| Sửa payload | Nội dung giả mạo | MAC hoặc chữ ký |
| Sửa header/metadata | Đổi ID, revision, sequence hoặc loại record | Xác thực cả header |
| Chép record từ store khác | Tráo dữ liệu giữa các kho | Gắn store ID vào dữ liệu xác thực |
| Đổi thứ tự record | Replay hoặc làm sai lịch sử | Sequence và hash/MAC chain |
| Xóa record cuối | Truncation | Checkpoint đáng tin ở ngoài store |
| Khôi phục bản store cũ | Rollback | Monotonic anchor ở failure domain khác |
| Xóa toàn bộ volume | Mất khả dụng | Backup độc lập và restore |
| Đọc được khóa xác thực | Tạo dữ liệu giả hợp lệ | Bảo vệ khóa, giới hạn quyền, rotation và audit |
| Chiếm quyền process đang chạy | Có thể dùng khóa qua ứng dụng | Cô lập quyền, KMS/HSM và quy trình incident response |

MAC không thể ngăn attacker xóa file. Chữ ký cũng không ngăn attacker xóa hoặc thay toàn bộ store bằng một bản cũ đã ký hợp lệ. Tính xác thực, chống rollback và khả dụng là các mục tiêu riêng.

## 3. Chọn cơ chế xác thực

| Cơ chế | Có khóa bí mật? | Ai xác minh được? | Phù hợp khi |
|---|---|---|---|
| SHA-256 | Không | Bất kỳ ai có dữ liệu và hash | Phát hiện lỗi ngẫu nhiên khi hash được bảo vệ riêng |
| HMAC-SHA-256 | Có, khóa đối xứng | Bên có khóa HMAC | Một nhóm service tin cậy cùng xác minh dữ liệu |
| Chữ ký Ed25519 | Private key để ký, public key để xác minh | Bên có public key | Nhiều bên cần xác minh mà không được quyền ký |
| AES-GCM | Khóa mã hóa | Bên có khóa giải mã | Cần cả bí mật nội dung và xác thực ciphertext/header |

Không chọn thuật toán chỉ vì tên nghe mạnh. Hãy chọn theo quyền của writer, verifier, operator, backup system và người điều tra.

## 4. SHA-256 không đủ để chống sửa đổi có chủ đích

Giả sử file chứa:

~~~text
payload = "balance=100"
checksum = SHA-256(payload)
~~~

Attacker thay payload thành balance=900 rồi tính lại checksum. Reader tính SHA-256 trên payload mới và thấy checksum khớp. Không có khóa bí mật hoặc chữ ký tin cậy nào để phân biệt file cũ với file giả.

SHA-256 vẫn hữu ích để kiểm tra hỏng ngẫu nhiên, so sánh bản sao và xác minh file sau backup. Khi dùng trong security protocol, hash cần được bảo vệ bởi MAC/chữ ký hoặc một trusted manifest.

## 5. HMAC hoạt động như thế nào?

HMAC kết hợp hash function với khóa bí mật. Writer và verifier dùng cùng một khóa để tạo và kiểm tra tag:

~~~text
message + secret key
        |
        v
    HMAC-SHA-256
        |
        v
   32-byte tag
~~~

Nếu payload hoặc bất kỳ metadata nào được xác thực thay đổi, tag tính lại sẽ không khớp. Attacker có thể đọc thuật toán và dữ liệu nhưng không thể tạo tag hợp lệ nếu không có khóa.

Điểm cần nhớ: mọi bên có khóa HMAC đều có thể tạo tag. Vì vậy verifier cũng có khả năng giả mạo record. Nếu cần bên thứ ba xác minh mà không có quyền ký, dùng chữ ký số.

## 6. Chữ ký số khác HMAC ở đâu?

Chữ ký số dùng cặp khóa:

- Private key được giữ bởi writer hoặc dịch vụ ký.
- Public key được phân phối cho reader và auditor.
- Writer ký byte dữ liệu.
- Reader xác minh chữ ký bằng public key.

Với Ed25519, verifier không cần giữ private key nên không thể tự tạo chữ ký mới. Đây là lựa chọn phù hợp khi backup verifier, auditor hoặc một service độc lập cần xác minh nguồn gốc record.

Chữ ký số không tự chứng minh người dùng nghiệp vụ nào đã gửi request. Nó chứng minh dữ liệu được ký bởi chủ thể nắm private key tương ứng. Muốn gắn với người dùng, cần thêm danh tính đã xác thực, audit trail và policy phê duyệt.

## 7. Xác định chính xác byte cần bảo vệ

Với một record trong WAL, không chỉ xác thực payload. Header cũng quyết định ý nghĩa của payload.

Ví dụ header có:

| Trường | Lý do phải xác thực |
|---|---|
| Magic và format version | Không cho đổi cách diễn giải frame |
| Store UUID | Không cho chép record giữa hai store |
| Segment UUID | Gắn record với segment |
| Record type | Không cho đổi UPDATE thành TOMBSTONE hoặc ngược lại |
| Sequence | Phát hiện reorder và duplicate |
| Request ID | Giữ đúng idempotency identity |
| Profile ID | Không cho tráo payload sang hồ sơ khác |
| Revision | Phát hiện sửa lịch sử phiên bản |
| Payload length | Phát hiện thay đổi ranh giới dữ liệu |
| Authentication algorithm ID | Không cho hạ cấp từ HMAC/chữ ký xuống cơ chế yếu hơn |
| Key ID | Chọn đúng khóa xác minh và phát hiện sửa key reference |
| Previous tag | Liên kết record với record trước |

Tag phải bao phủ toàn bộ header đã serialize cùng payload theo đúng thứ tự byte lưu trên đĩa. Không xác thực một vài field rồi để các field điều khiển khác ở ngoài.

## 8. Canonicalization và byte encoding

MAC hoặc chữ ký được tính trên byte, không phải trên khái niệm JSON. Hai JSON có cùng ý nghĩa có thể khác byte do thứ tự field, whitespace, cách escape Unicode hoặc biểu diễn số.

Có hai cách:

1. Xác thực đúng byte payload đã lưu trong file. Khi đọc, kiểm tra tag trước rồi mới decode.
2. Định nghĩa canonical serialization có version và bắt buộc mọi writer tạo cùng một chuỗi byte.

Không parse JSON rồi serialize lại theo mặc định để so tag. Thay đổi thư viện hoặc cấu hình serializer có thể đổi byte dù dữ liệu nghiệp vụ giống nhau. Nếu dùng canonicalization, format version phải ghi rõ quy tắc và có test tương thích.

Charset phải được chỉ định rõ, ví dụ UTF-8. Decoder nên từ chối byte sequence UTF-8 không hợp lệ thay vì âm thầm thay bằng ký tự thay thế rồi xác thực trên nội dung đã biến đổi.

## 9. Gắn domain separation vào MAC

Không dùng cùng một MAC input cho mọi loại dữ liệu. Một tag được tạo cho backup manifest không nên bị tái sử dụng như tag hợp lệ của WAL record.

Thêm một context cố định vào đầu dữ liệu được xác thực, ví dụ:

~~~text
PROFILE-STORE-RECORD-V1
PROFILE-STORE-MANIFEST-V1
PROFILE-STORE-SNAPSHOT-V1
~~~

Đây là domain separation: mỗi loại artifact có namespace xác thực riêng. Context phải là hằng số do code quy định, không lấy từ input chưa xác thực.

## 10. HMAC-SHA-256 trong Java

Ví dụ sau tính tag trên previous tag, header byte và payload byte. Header phải chứa store UUID, segment UUID, sequence, record type, request ID, record ID, revision, payload length, format version và key ID.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

final class RecordAuthenticator {
    private static final byte[] DOMAIN =
            "PROFILE-STORE-RECORD-V1"
                    .getBytes(StandardCharsets.US_ASCII);
    private static final int TAG_BYTES = 32;

    static byte[] computeTag(
            SecretKey key,
            byte[] previousTag,
            byte[] encodedHeader,
            byte[] payload) throws GeneralSecurityException {

        if (key == null || previousTag == null
                || previousTag.length != TAG_BYTES
                || encodedHeader == null || payload == null) {
            throw new IllegalArgumentException("MAC input không hợp lệ");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        mac.update(DOMAIN);
        mac.update((byte) 0);
        mac.update(previousTag);
        mac.update(encodedHeader);
        mac.update(payload);
        return mac.doFinal();
    }

    static boolean verifyTag(
            SecretKey key,
            byte[] previousTag,
            byte[] encodedHeader,
            byte[] payload,
            byte[] suppliedTag) throws GeneralSecurityException {

        if (suppliedTag == null || suppliedTag.length != TAG_BYTES) {
            return false;
        }

        byte[] expected = computeTag(
                key, previousTag, encodedHeader, payload);
        return java.security.MessageDigest.isEqual(
                expected, suppliedTag);
    }
}
~~~

MessageDigest.isEqual được dùng để so sánh tag thay vì dừng ngay ở byte khác đầu tiên. Ví dụ không lưu khóa vào file và không tự tạo khóa từ password. Khóa được cấp từ key provider tin cậy, chẳng hạn secret manager, KMS hoặc HSM.

Trong production, xác minh kích thước header/payload trước khi cấp phát bộ nhớ, xác minh key ID thuộc allowlist, và chỉ tạo domain object sau khi tag hợp lệ.

## 11. Đưa key ID vào record

Mỗi record nên chứa key ID hoặc key version để reader biết phải yêu cầu khóa nào. Key ID không phải bí mật; nó là định danh để chọn đúng key.

Quy trình đọc:

1. Parse phần header tối thiểu với giới hạn độ dài.
2. Đọc key ID và kiểm tra định dạng/allowlist.
3. Lấy key tương ứng từ key provider.
4. Tính lại MAC trên toàn bộ byte được quy định.
5. So sánh tag.
6. Chỉ khi xác minh thành công mới decode payload và áp dụng record.

Header chưa xác thực chỉ được dùng để chọn ứng viên key/algorithm trong allowlist và kiểm tra giới hạn. Không tin các giá trị ID, sequence hoặc length trước khi xác minh; length phải được giới hạn an toàn để tránh allocation attack. Không fallback sang SHA-256 hoặc bỏ qua tag khi HMAC/chữ ký thất bại.

## 12. Chữ ký Ed25519 trong Java

Ví dụ ký và xác minh một mảng byte đã được serialize theo format cố định:

~~~java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

static byte[] sign(byte[] message, PrivateKey privateKey)
        throws java.security.GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initSign(privateKey);
    signature.update(message);
    return signature.sign();
}

static boolean verify(
        byte[] message,
        byte[] signatureBytes,
        PublicKey publicKey)
        throws java.security.GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initVerify(publicKey);
    signature.update(message);
    return signature.verify(signatureBytes);
}
~~~

Chữ ký Ed25519 có độ dài cố định 64 byte. Private key phải nằm trong vùng bảo vệ phù hợp; public key có thể phân phối cho các verifier. JDK cần hỗ trợ Ed25519. Khi triển khai nhiều phiên bản Java, kiểm tra provider và key format trên runtime mục tiêu.

Mảng message được ký phải bao gồm domain context, store UUID, segment ID, sequence, key ID và payload/header bytes theo một encoding đã version hóa. Verifier phải lấy public key từ trust store hoặc trust root được cấu hình độc lập; không chấp nhận public key do chính manifest chưa xác thực cung cấp.

Ký trực tiếp từng record có chi phí và kích thước lớn hơn MAC trong một số workload. Một lựa chọn là HMAC cho từng record nội bộ và chữ ký số cho manifest/checkpoint mà auditor cần xác minh độc lập. HMAC không tạo non-repudiation giữa các bên cùng giữ secret: bất kỳ bên nào có key đều có thể tạo tag hợp lệ.

## 13. Khi nào dùng AES-GCM?

Nếu dữ liệu vừa cần bí mật vừa cần xác thực, có thể dùng authenticated encryption with associated data (AEAD) như AES-GCM.

- Plaintext được mã hóa thành ciphertext.
- Authentication tag được tạo cùng ciphertext.
- Header không mã hóa có thể được truyền dưới dạng Additional Authenticated Data (AAD).
- Khi giải mã, tag sai làm thao tác thất bại.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static byte[] newNonce(SecureRandom random) {
    byte[] nonce = new byte[12];
    random.nextBytes(nonce);
    return nonce;
}

static byte[] encrypt(
        SecretKey key,
        byte[] authenticatedHeader,
        byte[] plaintext,
        byte[] nonce) throws GeneralSecurityException {

    if (key == null || authenticatedHeader == null || plaintext == null
            || nonce == null || nonce.length != 12) {
        throw new IllegalArgumentException("GCM nonce phải có 12 byte");
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(authenticatedHeader);
    return cipher.doFinal(plaintext);
}
~~~

Nonce 96-bit trong ví dụ phải được tạo duy nhất cho mỗi lần mã hóa dưới cùng một key. Có thể dùng SecureRandom với usage limit được thiết kế phù hợp hoặc bộ đếm nonce được cấp phát bền vững và không lặp sau crash/restore. Tuyệt đối không tái sử dụng nonce với cùng AES-GCM key.

AAD cần chứa store ID, record ID, sequence, revision, format version và các metadata liên quan. Không sửa header sau khi mã hóa. Khi giải mã, dùng đúng AAD và nonce đã lưu; tag không hợp lệ phải làm record bị từ chối.

AEAD cung cấp bí mật và integrity/authenticity cho người có khóa. Nó không tự chống rollback bản ciphertext cũ hợp lệ, và không thay thế key management.

## 14. Chống tráo record giữa store

Một attacker có thể chép nguyên frame hợp lệ từ store A sang store B. Nếu tag chỉ bao phủ payload, record vẫn có thể xác minh thành công.

Đưa store UUID và segment UUID vào header được xác thực. Reader so store UUID của frame với store identity đã tin cậy. Không dùng tên thư mục làm identity vì thư mục có thể được đổi tên hoặc symlink.

Đối với record có thể di chuyển giữa segment, xác thực segment ID và sequence để tag chỉ hợp lệ trong đúng vị trí dự kiến.

## 15. Chống reorder và sửa lịch sử bằng tag chain

WAL có thể liên kết từng record với tag của record trước. Với record đầu tiên, dùng một genesis value cố định 32 byte theo format; segment header phải xác thực store UUID, segment UUID, sequence bắt đầu và tag cuối của segment trước:

~~~text
tag[0] = HMAC(key, domain || segment-header || genesis-value)
tag[1] = HMAC(key, domain || tag[0] || header[1] || payload[1])
tag[2] = HMAC(key, domain || tag[1] || header[2] || payload[2])
...
~~~

Nếu attacker sửa, xóa hoặc đổi thứ tự một record ở giữa, tag của record kế tiếp không còn khớp với previous tag đã lưu. Sequence phải tăng theo quy tắc; segment header phải được xác thực và liên kết với tag cuối của segment trước. Không được tự khởi tạo genesis value mới khi mở lại một segment hiện có.

Khi đổi key, tag đầu tiên của chain mới vẫn phải liên kết với tag cuối đã xác minh của chain trước. Key ID và quy tắc chuyển key phải nằm trong metadata được xác thực.

## 16. Tag chain không tự chống truncation ở cuối

Nếu attacker xóa toàn bộ các record cuối cùng, phần prefix còn lại vẫn có thể có chuỗi tag hợp lệ. Không có record tiếp theo để chỉ ra rằng dữ liệu đã bị cắt.

Để phát hiện truncation/rollback, tạo checkpoint chứa:

- Store UUID.
- Manifest generation.
- Last committed sequence.
- Last record tag.
- Snapshot sequence.
- Segment range và digest.

Checkpoint cần được xác thực và lưu ở một trust domain khác, ví dụ remote append-only audit service hoặc immutable storage có version/retention được bảo vệ. Nếu chỉ đặt manifest và MAC cạnh WAL trên cùng volume, attacker có thể khôi phục cả WAL lẫn manifest cũ.

## 17. Chống rollback theo mức cam kết

Một anchor từ xa chỉ phát hiện rollback đến mức sequence mà anchor đã ghi nhận. Nếu anchor cập nhật mỗi 5 phút, các transaction mới hơn có thể chưa được anchor bảo vệ.

Có hai lựa chọn:

**Anchor đồng bộ trước ACK:** sau khi force WAL, service ghi checkpoint sequence/tag đến trusted witness và chờ xác nhận rồi mới ACK. Điều này tăng latency và làm availability phụ thuộc witness, nhưng có thể ràng buộc ACK với checkpoint.

**Anchor định kỳ:** ghi checkpoint theo khoảng thời gian hoặc số transaction. Cách này giảm chi phí nhưng chỉ phát hiện rollback cũ hơn checkpoint gần nhất; phải ghi rõ cửa sổ rủi ro.

Không tuyên bố chống rollback tuyệt đối nếu checkpoint chưa được lưu ở nơi attacker không thể cùng sửa hoặc replay.

## 18. Manifest xác thực cho snapshot và backup

Manifest nên chứa store UUID, format version, snapshot sequence, WAL high-water mark, danh sách file, kích thước, digest, key ID và generation. Xác thực manifest bằng HMAC hoặc chữ ký số.

Backup verifier phải:

1. Xác minh manifest trước khi tin danh sách file.
2. Kiểm tra tên file chỉ nằm trong backup root đã cấu hình.
3. Kiểm tra kích thước và digest của từng artifact.
4. Xác minh tag chain hoặc chữ ký của record.
5. Kiểm tra sequence continuity và store UUID.
6. Kiểm tra anchor/checkpoint theo rollback policy.
7. Chỉ đánh dấu backup usable khi mọi dependency đã xác minh.

Digest trong manifest chỉ có giá trị chống sửa có chủ đích khi chính manifest được xác thực bằng khóa hoặc chữ ký đáng tin.

## 19. Quản lý khóa là một phần của thiết kế lưu trữ

Không lưu HMAC key, private signing key hoặc encryption key cạnh WAL, snapshot hay backup mà chúng bảo vệ. Nếu attacker lấy được cả dữ liệu và khóa, MAC không còn giúp phát hiện giả mạo.

Ưu tiên:

- KMS/HSM hoặc secret manager có kiểm soát truy cập.
- Service identity riêng cho đọc, ghi và quản trị khóa.
- Audit mọi lần lấy, tạo, rotate hoặc disable key.
- Key ID/version rõ ràng.
- Backup key material hoặc key wrapping metadata theo quy trình khôi phục được phê duyệt.
- Tách khóa MAC, khóa ký và khóa mã hóa theo mục đích.

Không hard-code key trong source, commit vào repository, in ra log hoặc truyền qua command line có thể bị lưu lịch sử.

## 20. Tạo khóa HMAC

Đối với test hoặc bootstrap có kiểm soát, Java có thể tạo khóa ngẫu nhiên bằng KeyGenerator:

~~~java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

static SecretKey generateHmacKey()
        throws java.security.GeneralSecurityException {
    KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
    generator.init(256);
    return generator.generateKey();
}
~~~

Ví dụ chỉ tạo key trong bộ nhớ. Production phải lưu key qua key management system và có quy trình backup/restore key tương ứng. Không tạo key mới mỗi lần service restart nếu các record cũ vẫn cần được xác minh.

## 21. Xoay vòng khóa

Record cũ có thể tồn tại nhiều năm. Khi rotate:

1. Tạo key version mới trong KMS/HSM.
2. Phân phối quyền verify key mới cho reader.
3. Cập nhật writer dùng key ID mới.
4. Ghi key ID trong header được xác thực.
5. Giữ các key cũ ở chế độ verify-only.
6. Re-authenticate dữ liệu cũ hoặc giữ key cũ đến hết retention/restore window.
7. Chỉ retire key cũ khi mọi WAL, snapshot và backup cần thiết đã được chuyển hoặc hết hạn.

Không xóa key cũ ngay sau khi writer chuyển sang key mới. Nếu backup cũ vẫn cần key cũ mà key đã bị hủy, restore sẽ không thể xác minh.

## 22. Xử lý khi khóa bị lộ

Nếu key bị nghi lộ:

- Dừng phát hành dữ liệu mới bằng key đó.
- Giữ nguyên artifact để điều tra.
- Thu hồi hoặc disable key theo incident policy.
- Tạo key mới và xác định thời điểm bắt đầu tin cậy.
- Xác minh các record kể từ mốc có khả năng bị lộ bằng nguồn độc lập.
- Tạo checkpoint/manifest mới bằng key mới.
- Ghi audit về key ID cũ, thời điểm, phạm vi và hành động.

Không thể phân biệt record hợp lệ với record giả nếu attacker đã có key và có thể tạo MAC hợp lệ. Cần một trust anchor độc lập như chữ ký của signing service, immutable audit log hoặc backup checkpoint đã được bảo vệ.

## 23. HMAC và chữ ký không tự bảo vệ tính khả dụng

Attacker có quyền xóa file có thể làm store không khởi động được dù mọi record còn lại có tag hợp lệ. MAC không khôi phục dữ liệu đã xóa.

Kết hợp:

- Permission và ownership chặt trên root, ancestor và file.
- Backup immutable ở failure domain khác.
- Snapshot/retention được bảo vệ.
- Alert khi thiếu segment hoặc manifest.
- Restore drill định kỳ.
- Quarantine thay vì tự xóa artifact nghi bị sửa.

Không tự động sửa tag hoặc tính lại MAC cho file không xác thực. Làm vậy sẽ biến dữ liệu do attacker tạo thành dữ liệu được hệ thống chấp nhận.

## 24. Quy trình đọc an toàn

Reader nên theo thứ tự:

1. Xác minh storage root và store identity.
2. Đọc header với giới hạn cứng, chưa cấp phát theo length chưa tin cậy.
3. Kiểm tra format version, key ID và kích thước.
4. Lấy key từ provider đã cấu hình.
5. Xác minh MAC/chữ ký/AEAD tag trên byte nguyên gốc.
6. Kiểm tra sequence, previous tag và segment chain.
7. Kiểm tra trusted checkpoint để phát hiện rollback.
8. Decode UTF-8 và payload.
9. Validate schema nghiệp vụ.
10. Chỉ sau đó mới đưa record vào index hoặc trả về caller.

Nếu xác thực thất bại, fail closed: không áp dụng record và không tiếp tục ghi vào store như thể dữ liệu hợp lệ.

## 25. Quy trình ghi an toàn

Writer:

1. Validate request và domain data.
2. Serialize payload bằng format version đã chọn.
3. Tạo header chứa metadata đầy đủ.
4. Lấy key theo key ID hiện hành.
5. Tính MAC/chữ ký hoặc AEAD tag.
6. Append frame theo write loop.
7. Force file theo durability contract.
8. Cập nhật trusted checkpoint theo policy.
9. Chỉ ACK sau commit point đã công bố.

Nếu force hoặc anchor update lỗi, kết quả có thể chưa xác định. Không tự tạo lại transaction với request ID mới. Reconcile WAL và anchor dưới writer lock trước khi retry.

## 26. Phản ứng khi phát hiện tampering

Khi tag sai, key ID không tồn tại, signature invalid, sequence bị lặp hoặc anchor thấp hơn trạng thái tin cậy:

- Ngăn store chuyển sang writable state.
- Ghi security event gồm store ID, segment, sequence, key ID và loại lỗi.
- Không ghi secret, raw key hoặc payload nhạy cảm vào log.
- Giữ artifact gốc ở chế độ read-only/quarantine.
- Báo động cho operator/security team.
- Xác minh từ backup hoặc checkpoint độc lập.
- Khôi phục trong thư mục mới, không ghi đè bằng chứng gốc.

Phân biệt lỗi xác thực với lỗi I/O thông thường. Một checksum sai có thể do hỏng media; một HMAC sai là dấu hiệu nội dung không còn được khóa tin cậy xác nhận. Cả hai đều cần điều tra nhưng nguyên nhân có thể khác nhau.

## 27. Kiểm thử phát hiện sửa đổi

Tạo fixture store có record và checkpoint hợp lệ, sau đó thay đổi từng loại byte:

| Thử nghiệm | Thay đổi | Kết quả mong đợi |
|---|---|---|
| Payload bit flip | Đổi một byte payload | MAC/signature fail |
| Header bit flip | Đổi record type hoặc revision | MAC/signature fail |
| Sequence edit | Sửa sequence | MAC fail hoặc sequence validation fail |
| Store substitution | Chép frame sang store UUID khác | Authentication fail |
| Segment substitution | Chép frame sang segment khác | Authentication fail |
| Reorder | Đổi vị trí hai frame | Chain/sequence fail |
| Middle deletion | Xóa một frame ở giữa | Previous-tag chain fail |
| Tail truncation | Xóa các frame cuối | Anchor/checkpoint phát hiện nếu vượt mốc đã neo |
| Replay | Phục hồi snapshot/manifest cũ | External monotonic anchor phát hiện |
| Wrong key | Verify bằng key khác | MAC fail |
| Unknown key ID | Thay key reference | Key lookup reject hoặc MAC fail |
| Key rotation | Đọc record cũ và mới | Verify đúng bằng key version tương ứng |
| Signature replacement | Thay signature byte | Signature verification fail |
| Backup tampering | Sửa file hoặc manifest | Backup verification fail |
| Missing segment | Xóa segment được manifest tham chiếu | Backup/store bị đánh dấu incomplete |

Test phải xác nhận service không ACK write mới và không âm thầm rebuild tag cho dữ liệu đã bị sửa.

## 28. Kiểm thử key lifecycle

- Khởi động khi KMS không truy cập được.
- Reader chỉ có quyền verify, không có quyền sign.
- Writer không có quyền xóa key cũ.
- Key mới được activate trong khi key cũ vẫn verify được.
- Restore backup cũ khi key cũ còn hiệu lực.
- Disable key và xác nhận service chuyển sang trạng thái an toàn.
- Kiểm tra audit log cho mọi key access.
- Khôi phục key theo quy trình disaster recovery.

Không dùng cùng một key trong test và production. Không đưa key thật vào fixture hoặc artifact kiểm thử.

## 29. Giám sát và audit

Theo dõi các metric/event:

- Số MAC/signature verification failure.
- Số record bị quarantine.
- Unknown key ID và key provider error.
- Checkpoint sequence và anchor lag.
- Manifest generation và last verified sequence.
- Key rotation age và số record còn phụ thuộc key cũ.
- Backup integrity verification result.
- Restore verification result.

Security event nên có timestamp, store UUID, segment UUID, sequence, key ID, algorithm, failure category và correlation ID. Không ghi tag input, private key, secret key hoặc payload nhạy cảm.

## 30. Những lỗi thường gặp

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Chỉ lưu SHA-256 cạnh file | Attacker có thể tính lại hash | HMAC hoặc chữ ký |
| Chỉ xác thực payload | Header có thể bị tráo | Xác thực toàn bộ metadata |
| Dùng HMAC key ở mọi verifier | Verifier có thể giả mạo | Chữ ký số khi cần verify-only |
| So tag bằng vòng lặp dừng sớm | Có thể lộ thông tin qua timing | MessageDigest.isEqual |
| Đặt key cạnh WAL | Attacker lấy cả data và key | KMS/HSM/secret manager |
| Không ghi key ID | Không biết key nào xác minh record cũ | Versioned key ID |
| Xóa key cũ quá sớm | Backup cũ không restore được | Retain verify-only theo retention |
| Bỏ qua previous tag | Có thể reorder/chèn record | Authenticated chain |
| Chỉ lưu manifest cạnh store | Có thể replay manifest cũ | External monotonic anchor |
| Tự tính lại MAC khi verify fail | Hợp thức hóa dữ liệu giả | Fail closed và quarantine |
| Coi MAC ngăn xóa file | MAC không bảo đảm availability | Backup và permission |
| Tái sử dụng AES-GCM nonce | Có thể phá confidentiality và authenticity | Nonce unique dưới mỗi key |

## 31. Checklist thiết kế

- [ ] Threat model xác định attacker có thể đọc, sửa, xóa hay rollback file.
- [ ] Phân biệt checksum, integrity và authenticity.
- [ ] Chọn HMAC, chữ ký số hoặc AEAD theo quyền writer/verifier.
- [ ] Xác thực payload cùng toàn bộ header quan trọng.
- [ ] Byte encoding và canonicalization có version rõ ràng.
- [ ] MAC có domain separation.
- [ ] Store ID, segment ID, sequence và previous tag được bảo vệ.
- [ ] Có policy chống replay và rollback.
- [ ] Checkpoint tin cậy được lưu ngoài cùng failure domain.
- [ ] Key ID và key version có trong format.
- [ ] Authentication algorithm ID được xác thực và có allowlist; không có downgrade fallback.
- [ ] Khóa được quản lý ngoài data store.
- [ ] Có key rotation, retention và compromise procedure.
- [ ] Verification dùng so sánh tag an toàn.
- [ ] Authentication failure làm store fail closed.
- [ ] Backup manifest và mọi artifact được xác minh.
- [ ] Có tampering test và restore test.
- [ ] Log/audit không làm lộ secret hoặc payload nhạy cảm.

## 32. Tự kiểm tra

1. Vì sao SHA-256 không chứng minh file do writer tin cậy tạo ra?
2. HMAC khác chữ ký Ed25519 ở quyền của verifier như thế nào?
3. Những metadata nào phải nằm trong vùng được xác thực?
4. Vì sao cần domain separation?
5. MAC chain phát hiện reorder và xóa record giữa log bằng cách nào?
6. Vì sao MAC chain không tự phát hiện xóa các record cuối?
7. External monotonic anchor giúp phát hiện rollback ra sao?
8. Vì sao key ID phải được xác thực và key cũ phải được giữ cho restore?
9. AES-GCM yêu cầu nonce như thế nào?
10. Service nên phản ứng thế nào khi một record không xác thực?

Kiểm tra tính xác thực cần một gốc tin cậy nằm ngoài dữ liệu đang kiểm tra. SHA-256 hữu ích cho checksum nhưng không chống được attacker có thể sửa cả file và hash. HMAC xác nhận dữ liệu bằng khóa chung; chữ ký số cho phép verifier kiểm tra mà không giữ quyền ký; AEAD bổ sung bí mật nội dung. Xác thực cả metadata, liên kết record bằng chain và dùng checkpoint ngoài store để phát hiện rollback. Khóa phải được quản lý, xoay vòng và khôi phục như một phần của thiết kế. Khi xác minh thất bại, giữ nguyên bằng chứng, fail closed và phục hồi từ nguồn tin cậy thay vì tự hợp thức hóa file đã bị sửa.
