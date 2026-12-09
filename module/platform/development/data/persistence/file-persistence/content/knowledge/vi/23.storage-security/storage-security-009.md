# Quản lý mã hóa và khóa mã hóa tách khỏi dữ liệu lưu trữ

## 1. Vì sao khóa mã hóa phải được tách khỏi dữ liệu?

Mã hóa dữ liệu khi lưu trên đĩa giúp giảm rủi ro khi thiết bị, bản backup hoặc bản sao tệp rơi vào tay người không được phép. Nhưng nếu khóa giải mã được đặt cạnh ciphertext, kẻ có quyền đọc thư mục dữ liệu có thể lấy cả hai và khôi phục nội dung.

Ví dụ bố trí không an toàn:

~~~text
/data/
  customer-001.enc
  customer-001.key
  customer-002.enc
  customer-002.key
~~~

Nếu cùng một tài khoản hoặc cùng một bản backup chứa cả tệp mã hóa lẫn khóa rõ, mã hóa gần như không tạo thêm ranh giới bảo mật trước người có quyền truy cập thư mục đó.

Cần tách ba loại tài sản:

- **Ciphertext:** dữ liệu đã mã hóa, nằm trong data root và backup theo chính sách.
- **Data Encryption Key (DEK):** khóa dùng để mã hóa dữ liệu hoặc một nhóm dữ liệu nhỏ.
- **Key Encryption Key (KEK):** khóa cấp cao hơn dùng để bọc/mã hóa DEK, được quản lý trong KMS, HSM hoặc secret boundary riêng.

Ứng dụng có thể lưu ciphertext cùng bản DEK đã được bọc. KEK không nằm trong thư mục dữ liệu, source code, public assets hay backup thông thường.

## 2. Mã hóa at-rest bảo vệ điều gì?

Mã hóa at-rest chủ yếu bảo vệ dữ liệu khi nội dung lưu trữ bị truy cập ngoài tiến trình hợp lệ, ví dụ:

- Ổ đĩa hoặc thiết bị bị tháo khỏi máy chủ.
- Snapshot hoặc backup bị sao chép trái phép.
- File archive bị đưa nhầm sang nơi công khai.
- Một người chỉ có quyền đọc data volume nhưng không có quyền gọi dịch vụ quản lý khóa.

Mã hóa at-rest không tự bảo vệ dữ liệu trước mọi mối đe dọa:

- Process đang chạy có quyền giải mã có thể đọc plaintext.
- Kẻ chiếm quyền runtime identity có thể gọi KMS nếu quyền của identity quá rộng.
- Malware trong process có thể đọc dữ liệu sau giải mã.
- Khóa bị lộ hoặc bị cấp quyền sai có thể làm mất tác dụng mã hóa.
- Mã hóa không thay thế authorization, audit, backup hoặc kiểm soát truy cập.

Vì vậy cần thiết kế đồng thời data boundary, key boundary, runtime identity và audit.

## 3. Mô hình envelope encryption

Một mô hình phổ biến là envelope encryption:

~~~text
                    KMS / HSM
                 +---------------+
                 | KEK version 7 |
                 +-------+-------+
                         |
                   wrap / unwrap
                         |
             +-----------v-----------+
             | Wrapped DEK           |
             | lưu cùng metadata     |
             +-----------+-----------+
                         |
                 unwrap khi cần đọc
                         |
             +-----------v-----------+
             | Plaintext DEK         |
             | chỉ tồn tại ngắn hạn  |
             +-----------+-----------+
                         |
                    AES-GCM
                         |
             +-----------v-----------+
             | Ciphertext + tag      |
             | lưu trong data root   |
             +-----------------------+
~~~

Quy trình ghi:

1. Yêu cầu KMS tạo một DEK mới dưới một KEK được chọn.
2. KMS trả về DEK rõ dùng tạm thời và bản DEK đã được bọc.
3. Ứng dụng dùng DEK rõ để mã hóa dữ liệu bằng thuật toán AEAD.
4. Ghi ciphertext, nonce, tag, wrapped DEK và metadata cần thiết.
5. Force và publish tệp theo commit protocol.
6. Xóa tham chiếu tới DEK rõ sớm nhất có thể.

Quy trình đọc:

1. Đọc metadata và wrapped DEK.
2. Xác minh object ID, tenant, generation và quyền truy cập.
3. Gọi KMS để unwrap DEK bằng đúng key version và encryption context.
4. Giải mã, xác minh authentication tag.
5. Chỉ trả plaintext sau khi xác minh thành công.
6. Giải phóng khóa rõ và buffer theo khả năng runtime.

KEK không rời KMS/HSM trong mô hình chuẩn. Wrapped DEK có thể nằm cạnh ciphertext vì nó không phải khóa rõ.

## 4. Phân biệt DEK, KEK và key-encryption metadata

| Thành phần | Vai trò | Vị trí phù hợp |
| --- | --- | --- |
| DEK | Mã hóa nội dung file/segment | Chỉ ở bộ nhớ trong lúc dùng; bản wrapped có thể lưu cùng object |
| KEK | Bọc và mở DEK | KMS/HSM hoặc hệ thống quản lý khóa chuyên dụng |
| Key ID | Định danh khóa hoặc alias | Metadata, không phải bí mật |
| Key version | Chọn phiên bản khóa cụ thể | Metadata và audit |
| Wrapped DEK | DEK đã mã hóa bằng KEK | Metadata riêng cạnh ciphertext |
| Nonce/IV | Tham số cần cho thuật toán AEAD | Lưu cùng ciphertext |
| Authentication tag | Xác minh tính toàn vẹn và xác thực | Lưu cùng ciphertext hoặc trong envelope |

Key ID không phải bí mật, nhưng vẫn cần kiểm tra để tránh chọn nhầm tenant hoặc key policy. Không lưu plaintext DEK trong YAML, JSON, sidecar không mã hóa, log hoặc biến môi trường dài hạn.

## 5. Chọn nơi quản lý KEK

Các lựa chọn thường gặp:

| Cơ chế | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| KMS do cloud cung cấp | API quản lý key, policy, rotation và audit | Ứng dụng chạy trên cloud |
| HSM | Khóa có thể không xuất được khỏi phần cứng bảo mật | Yêu cầu kiểm soát khóa cao |
| Enterprise key management | Quản lý tập trung nhiều ứng dụng và môi trường | Hệ thống doanh nghiệp |
| Secret manager | Phân phối secret theo identity và policy | Lưu secret/config nhạy cảm; cần phân biệt chức năng với KMS |
| File key được bảo vệ | Khóa mã hóa trong file riêng với ACL chặt | Hệ thống nhỏ hoặc môi trường không có KMS, với quy trình vận hành nghiêm ngặt |

Không nên tự tạo một file master.key rồi đặt cạnh data root. Nếu buộc phải quản lý khóa bằng file, khóa phải ở root riêng, quyền đọc chỉ cấp cho service identity cần thiết, backup và rotation phải có quy trình độc lập, và cần đánh giá rủi ro khi máy chủ bị chiếm quyền.

HSM/KMS không tự động làm hệ thống an toàn. Cần cấu hình IAM policy, key policy, network boundary, audit và quy trình break-glass.

## 6. Tách thư mục và danh tính truy cập

Một bố trí tham khảo:

~~~text
/opt/acme/releases/current/
  app.jar
  public/

/var/lib/acme/data/
  objects/
  segments/
  manifests/

/var/lib/acme/data-metadata/
  wrapped-deks/
  key-references/

/var/log/acme/
  application/
  security-audit/

/run/secrets/
  kms-client-identity/

/mnt/acme-backup/
  encrypted-archives/
~~~

KEK thực tế nằm trong KMS/HSM; thư mục metadata chỉ chứa wrapped DEK và key reference. Identity mount chỉ chứa credential hoặc token cần thiết để xác thực với KMS, không chứa master key.

Quyền nên tách:

- Runtime service đọc/ghi data root theo nghiệp vụ.
- Runtime service chỉ được gọi KMS cho đúng key và đúng operation cần thiết.
- Web server không đọc data root hoặc secret mount.
- Deploy account không có quyền giải mã dữ liệu production theo mặc định.
- Backup agent sao chép ciphertext và metadata; không cần plaintext DEK.
- Security administrator quản lý key policy tách biệt với người vận hành ứng dụng.

Nếu runtime, deploy và backup dùng chung một tài khoản quyền cao, ranh giới key/data sẽ yếu đi đáng kể.

## 7. Dùng workload identity thay vì nhúng credential

Ứng dụng nên xác thực tới KMS bằng danh tính của workload:

- Cloud workload identity hoặc instance role.
- Service account gắn với pod/container.
- Managed identity của nền tảng.
- Certificate hoặc credential ngắn hạn do hệ thống identity cấp.

Tránh nhúng API key KMS trong JAR, source code, image hoặc file cấu hình public. Hạn chế dùng credential dài hạn trong environment variable vì chúng có thể xuất hiện trong process inspection, crash dump hoặc diagnostic output.

Nếu cần secret mount, chỉ mount vào process cần dùng, ở đường dẫn không được public và với quyền đọc tối thiểu. Không đưa secret vào log, exception message hoặc telemetry.

## 8. Chọn thuật toán mã hóa có xác thực

Đối với file storage, ưu tiên authenticated encryption with associated data (AEAD), ví dụ AES-GCM.

AEAD cung cấp:

- Confidentiality: nội dung được mã hóa.
- Integrity: phát hiện ciphertext bị sửa.
- Authentication: xác minh dữ liệu khớp với khóa và metadata xác thực.
- AAD: bảo vệ metadata không cần mã hóa nhưng phải được xác thực.

Không dùng AES/ECB. Không dùng CBC đơn lẻ rồi tự ghép checksum không có khóa để thay cho authentication. Nếu phải tương thích định dạng cũ, hãy thiết kế migration sang AEAD và không hạ cấp âm thầm khi xác minh thất bại.

AES-GCM cần nonce duy nhất dưới cùng một key. Với mỗi DEK chỉ mã hóa một object hoặc một lượng dữ liệu được kiểm soát, việc quản lý nonce dễ hơn. Với dữ liệu lớn chia chunk, phải có quy tắc nonce riêng cho từng chunk.

## 9. Nonce/IV phải duy nhất dưới cùng một khóa

Nonce của AES-GCM thường dùng 96 bit. Không cần giữ bí mật nonce; cần đảm bảo không lặp nonce với cùng một DEK.

Lặp nonce dưới cùng key có thể làm lộ quan hệ giữa plaintext và làm suy yếu nghiêm trọng authentication. Đây là lỗi thiết kế có thể phá vỡ bảo mật dù ciphertext vẫn có vẻ hợp lệ.

Các nguyên tắc:

- Sinh nonce bằng SecureRandom phù hợp.
- Mỗi lần mã hóa lại dùng nonce mới.
- Không tái sử dụng nonce khi retry sau lỗi hoặc crash.
- Không clone một object đã mã hóa rồi sửa plaintext mà giữ nonce cũ.
- Với chunked encryption, mỗi chunk có nonce riêng hoặc counter được quản lý bền vững, không trùng.
- Giới hạn lượng dữ liệu và số lần mã hóa trên mỗi key theo khuyến nghị của thuật toán/provider.

Một lựa chọn đơn giản là tạo DEK mới cho mỗi file hoặc segment và dùng nonce ngẫu nhiên 12 byte cho lần mã hóa đó. Nonce ngẫu nhiên có xác suất va chạm; không dùng một DEK cho số lượng object/chunk không giới hạn. Nếu một DEK mã hóa rất nhiều chunk, cần giới hạn số lần dùng theo hướng dẫn của thuật toán/provider hoặc dùng bộ đếm duy nhất được quản lý bền vững. Với một DEK dùng cho nhiều chunk, format phải ràng buộc chunk index và quy tắc nonce uniqueness rõ ràng.

## 10. AAD ràng buộc ciphertext với đúng object

AAD (Additional Authenticated Data) là metadata được xác thực nhưng không bị mã hóa. Ví dụ:

- store ID.
- tenant ID.
- object ID.
- generation ID.
- format version.
- schema version.
- purpose hoặc data class.

Nếu ai đó copy ciphertext của tenant A sang metadata của tenant B, AAD khác sẽ khiến xác minh GCM thất bại.

AAD phải có encoding chuẩn tắc. Không ghép chuỗi mơ hồ như "ab" + "c" và "a" + "bc". Dùng length-prefix, binary encoding có version hoặc canonical serialization.

Không đưa metadata có thể thay đổi tùy ý vào AAD nếu không có kế hoạch cập nhật ciphertext. Khi rewrap DEK, có thể thay wrapped DEK và KEK version mà không mã hóa lại payload; do đó nên phân biệt metadata bất biến của object với metadata quản lý khóa có thể được cập nhật độc lập.

## 11. Thiết kế envelope metadata

Một metadata envelope có thể có dạng:

~~~json
{
  "envelopeVersion": 1,
  "algorithm": "AES-256-GCM",
  "nonce": "base64...",
  "tagLengthBits": 128,
  "ciphertextFile": "object-7f31.enc",
  "wrappedDek": "base64...",
  "kekId": "kms/file-store-prod",
  "kekVersion": "7",
  "storeId": "orders-main",
  "tenantId": "tenant-42",
  "objectId": "object-7f31",
  "generationId": "gen-000042",
  "schemaVersion": 4
}
~~~

Metadata cần xác định thuật toán, phiên bản envelope, nonce, tag, wrapped DEK và định danh khóa. Tránh chỉ lưu alias "current" nếu cần tái lập cách giải mã lịch sử; lưu key ID và version cụ thể do KMS trả về.

Wrapped DEK không phải secret plaintext, nhưng vẫn cần bảo vệ integrity và access control. Không cho client sửa metadata để yêu cầu KMS unwrap một key khác hoặc truy cập object của tenant khác.

## 12. Ví dụ mã hóa AES-GCM trong Java

Ví dụ dưới đây chỉ xử lý phần mã hóa nội dung với một DEK đã được cấp an toàn. Nó không tự triển khai KMS; DEK phải đến từ envelope-encryption service và không được hardcode.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class AeadFileCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static final class EncryptedPayload {
        private final byte[] nonce;
        private final byte[] ciphertextAndTag;

        EncryptedPayload(byte[] nonce, byte[] ciphertextAndTag) {
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }

        byte[] nonceCopy() {
            return nonce.clone();
        }

        byte[] ciphertextAndTagCopy() {
            return ciphertextAndTag.clone();
        }
    }

    static EncryptedPayload encrypt(
            byte[] plaintext,
            SecretKey dek,
            byte[] aad) throws GeneralSecurityException {

        if (plaintext == null || dek == null || aad == null) {
            throw new IllegalArgumentException("Thiếu plaintext, DEK hoặc AAD");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedPayload(nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            byte[] ciphertextAndTag,
            byte[] nonce,
            SecretKey dek,
            byte[] aad) throws GeneralSecurityException {

        if (ciphertextAndTag == null || dek == null || aad == null
                || nonce == null || nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Ciphertext, DEK, AAD hoặc nonce không hợp lệ");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        // AEADBadTagException được ném nếu ciphertext hoặc AAD bị sửa.
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

Với GCM, output của doFinal() chứa ciphertext cùng authentication tag. Format cần quy định rõ tag được nối cuối hay lưu riêng. Không tự cắt tag nếu chưa xác định chính xác độ dài.

Trong production, cần kiểm tra kích thước input trước khi cấp phát, dùng streaming/chunking cho file lớn và không trả plaintext trước khi xác minh authentication thành công.

Envelope mẫu ghi algorithm là AES-256-GCM, vì vậy key service phải cấp DEK AES dài 256 bit và runtime/provider phải hỗ trợ cấu hình đó. Nếu policy chọn AES-128-GCM thì metadata phải ghi đúng thuật toán và key size thực tế; reader không được tự suy đoán từ độ dài ciphertext.

## 13. Định nghĩa AAD theo encoding chuẩn tắc

Một cách tạo AAD là ghi các trường theo thứ tự cố định và length-prefix:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class FileAad {
    static byte[] encode(
            String storeId,
            String tenantId,
            String objectId,
            String generationId,
            int envelopeVersion,
            int schemaVersion) throws IOException {

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(envelopeVersion);
            out.writeInt(schemaVersion);
            writeText(out, storeId);
            writeText(out, tenantId);
            writeText(out, objectId);
            writeText(out, generationId);
        }
        return bytes.toByteArray();
    }

    private static void writeText(DataOutputStream out, String value)
            throws IOException {
        if (value == null) {
            throw new IllegalArgumentException("AAD field không được null");
        }
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }
}
~~~

Thứ tự trường là một phần của format contract. Khi thay đổi cấu trúc AAD, tăng envelope version và hỗ trợ reader tương thích với version cũ.

Không đưa wrapped DEK hoặc KEK version vào AAD nếu quy trình rewrap cần thay chúng mà không mã hóa lại ciphertext. Thay vào đó, ràng buộc chúng bằng encryption context của KMS và metadata integrity riêng.

## 14. Gắn wrapped DEK với đúng tenant và object

Khi gọi KMS để wrap/unwrap DEK, dùng encryption context hoặc context binding nếu dịch vụ hỗ trợ. Context có thể chứa store ID, tenant ID, object ID và generation ID.

KMS phải kiểm tra context lúc unwrap. Điều này ngăn một wrapped DEK bị dùng nhầm cho object khác nếu policy/context được thiết kế đúng.

Quy tắc:

- Tenant ID lấy từ authorization context đáng tin cậy, không tin trực tiếp giá trị client gửi.
- Object ID phải khớp metadata đã được kiểm tra.
- KMS key policy giới hạn service identity, key và operation.
- Không cho caller tùy ý chọn KEK ID.
- Ghi audit event cho generate, encrypt, decrypt, unwrap, rotate và disable.
- Không ghi plaintext DEK hoặc plaintext data vào audit log.

Nếu KMS không hỗ trợ encryption context, ứng dụng phải có cơ chế ràng buộc metadata và kiểm soát authorization bổ sung.

## 15. Tổ chức API quản lý khóa trong ứng dụng

Không để mọi module tự gọi KMS hoặc tự đọc key file. Tạo một abstraction tập trung:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

interface DataKeyService {
    DataKey generate(String tenantId, String objectId, String generationId)
            throws GeneralSecurityException;

    SecretKey unwrap(
            byte[] wrappedDek,
            String kekId,
            String kekVersion,
            String tenantId,
            String objectId,
            String generationId)
            throws GeneralSecurityException;
}

final class DataKey {
    private final SecretKey plaintextKey;
    private final byte[] wrappedKey;
    private final String kekId;
    private final String kekVersion;

    DataKey(
            SecretKey plaintextKey,
            byte[] wrappedKey,
            String kekId,
            String kekVersion) {
        this.plaintextKey = plaintextKey;
        this.wrappedKey = wrappedKey.clone();
        this.kekId = kekId;
        this.kekVersion = kekVersion;
    }

    SecretKey plaintextKey() {
        return plaintextKey;
    }

    byte[] wrappedKeyCopy() {
        return wrappedKey.clone();
    }

    String kekId() {
        return kekId;
    }

    String kekVersion() {
        return kekVersion;
    }
}
~~~

Implementation thực tế sẽ gọi KMS/HSM SDK, kiểm tra identity và context, áp dụng timeout/retry có kiểm soát và chuyển lỗi thành loại lỗi rõ ràng.

Không tạo một singleton chứa plaintext DEK cho toàn bộ ứng dụng. DataKey chỉ nên tồn tại trong phạm vi thao tác hoặc cache ngắn hạn được kiểm soát.

## 16. Không ghi khóa rõ vào file dữ liệu hoặc log

Những vị trí không được chứa plaintext key:

- Data root và thư mục segment.
- Public root và web assets.
- Source code, JAR, container image.
- Git repository và build artifact.
- Log, audit log, tracing span hoặc crash report.
- File cấu hình được backup chung với data.
- Command line argument hoặc script deploy.
- Test fixture dùng trong môi trường thật.

Nếu cần ghi wrapped DEK vào sidecar, chỉ ghi bản đã được KMS bọc và metadata tối thiểu. Bảo vệ quyền đọc/ghi sidecar để tránh thay thế, xóa hoặc rollback metadata.

Không in đối tượng SecretKey hoặc byte array khóa khi debug. Không ghi request/response KMS đầy đủ nếu payload có chứa key material.

## 17. Quản lý plaintext key trong bộ nhớ

DEK rõ cần tồn tại trong process để mã hóa/giải mã, vì vậy phải giảm thời gian và phạm vi sử dụng:

- Chỉ unwrap sau khi authorization thành công.
- Không giữ khóa trong global map không giới hạn.
- Giới hạn lifetime và số request dùng chung key.
- Không đưa khóa vào thread-local hoặc task queue lâu sống.
- Hạn chế copy byte array.
- Xóa byte array có thể kiểm soát sau khi dùng.
- Không ghi heap dump trong production nếu chưa có quy trình bảo vệ.

Trong Java, zeroization không tuyệt đối: GC, JIT, provider và object copy có thể tạo bản sao mà ứng dụng không kiểm soát. Arrays.fill() là biện pháp giảm thời gian lưu của buffer do ứng dụng sở hữu, không phải bằng chứng mọi bản sao đã biến mất.

Nếu dùng HSM hoặc provider hỗ trợ thao tác khóa không xuất được, có thể giảm lượng key material xuất hiện trong heap. Đánh giá API và hiệu năng của provider thực tế.

## 18. Rotation KEK và rotation DEK khác nhau

Có hai loại rotation thường bị nhầm:

**KEK rotation:** thay khóa dùng để bọc DEK. Ciphertext dữ liệu không đổi; DEK được unwrap bằng KEK cũ rồi wrap lại bằng KEK mới.

**DEK rotation:** thay khóa thực sự mã hóa payload. Phải giải mã dữ liệu bằng DEK cũ và mã hóa lại bằng DEK mới, tạo nonce mới và xác minh ciphertext mới.

| Thao tác | Ciphertext payload | Wrapped DEK | Chi phí |
| --- | --- | --- | --- |
| Rewrap DEK khi đổi KEK | Không đổi | Thay đổi | Thường thấp hơn |
| Re-encrypt khi đổi DEK | Thay đổi | Thay đổi | Đọc/ghi toàn bộ dữ liệu |
| Đổi alias KMS | Không nhất thiết đổi | Không nhất thiết đổi | Không đủ để chứng minh rotation đã xảy ra |

Đổi tên alias "current" không có nghĩa dữ liệu cũ đã được rewrap hoặc re-encrypt. Phải theo dõi key version gắn với từng object.

## 19. Quy trình rewrap khi rotation KEK

Một quy trình rewrap an toàn:

1. Chọn tập object đang dùng KEK version cũ.
2. Xác minh ciphertext và metadata trước khi thay đổi.
3. Gọi KMS unwrap DEK bằng key version cũ và đúng encryption context.
4. Gọi KMS wrap DEK bằng KEK version mới.
5. Tạo metadata envelope mới với wrapped DEK và key version mới.
6. Ghi metadata tạm, force và publish nguyên tử.
7. Đọc lại metadata mới và thử unwrap để xác minh.
8. Ghi audit và cập nhật inventory rotation.
9. Giữ khả năng unwrap bằng key cũ trong rollback window.
10. Chỉ disable/destroy key cũ khi mọi object, replica và backup cần thiết đã được xử lý.

Không cần giải mã rồi mã hóa lại payload khi chỉ đổi KEK, miễn là DEK và thuật toán payload không thay đổi.

Nếu crash giữa rewrap, metadata cũ vẫn phải còn dùng được. Dùng generation metadata hoặc atomic replace để tránh sidecar bị ghi dở.

Rewrap là rotation vận hành thông thường, không phải biện pháp khắc phục đầy đủ khi KEK cũ đã bị lộ. Người có bản sao wrapped DEK và KEK bị lộ có thể đã unwrap được DEK. Khi nghi ngờ KEK compromise, phải đánh giá phạm vi object/backup có thể bị ảnh hưởng và thường cần tạo DEK mới, re-encrypt payload, rồi thu hồi quyền và xử lý key cũ theo incident plan.

## 20. Quy trình re-encrypt khi rotation DEK

Khi DEK bị nghi lộ hoặc policy yêu cầu đổi DEK:

1. Chọn object và generation cần xử lý.
2. Đọc ciphertext và metadata cũ.
3. Unwrap DEK cũ bằng KMS.
4. Xác minh GCM tag trước khi sử dụng plaintext.
5. Tạo DEK mới và nonce mới.
6. Mã hóa lại plaintext bằng AEAD mới.
7. Ghi ciphertext mới vào tệp tạm/generation mới.
8. Force và xác minh giải mã thử.
9. Publish metadata trỏ tới ciphertext mới.
10. Giữ bản cũ trong rollback window theo policy, nhưng cô lập nếu key bị compromise.
11. Xóa bản cũ và thu hồi DEK cũ khi đã đủ điều kiện.

Nếu khóa cũ bị compromise, giữ bản cũ để rollback có thể duy trì rủi ro. Quyết định retention phải cân bằng yêu cầu điều tra, khôi phục và containment.

Nếu chỉ đổi KEK theo lịch và KEK cũ chưa bị lộ, rewrap thường đủ. Nếu KEK hoặc DEK cũ bị compromise, re-encrypt bằng DEK mới mới tạo ra ciphertext không còn phụ thuộc vào DEK có thể đã bị lộ; đồng thời phải xem xét bản backup và replica cũ vì chúng vẫn chứa ciphertext cùng wrapped DEK cũ.

## 21. Backup và restore phải bao gồm quy trình khóa

Backup ciphertext không cần chứa plaintext KEK. Tuy nhiên, backup phải giữ metadata đủ để giải mã sau này:

- Ciphertext và authentication tag.
- Nonce.
- Wrapped DEK.
- KEK ID và key version.
- Envelope/format version.
- AAD metadata hoặc các trường để tái tạo AAD chính xác.
- Manifest, sequence và checksum/digest.

Backup chỉ có ciphertext nhưng key version đã bị xóa có thể không khôi phục được. Vì vậy key retention phải ít nhất đáp ứng thời gian lưu backup và yêu cầu pháp lý.

Restore drill cần kiểm tra cả hai mặt: đọc được backup và identity phục hồi có thể unwrap key cần thiết. Không chỉ kiểm tra file tồn tại hoặc checksum ciphertext khớp.

## 22. Xử lý KMS không khả dụng

KMS có thể timeout, bị giới hạn quota, mất kết nối hoặc từ chối do policy. Ứng dụng cần phân biệt lỗi quản lý khóa với corruption của dữ liệu:

| Tình huống | Cách xử lý |
| --- | --- |
| KMS timeout | Retry có backoff/jitter và deadline |
| KMS rate limit | Giới hạn concurrency, backoff |
| Access denied | Fail closed, cảnh báo policy/identity |
| Key disabled | Dừng giải mã và theo quy trình quản trị |
| Key version không tồn tại | Báo lỗi recoverability, không tự chọn key khác |
| Wrapped DEK hỏng | Kiểm tra metadata/backup, không đoán |
| GCM tag mismatch | Coi là integrity/authentication failure |
| KMS unavailable khi ghi | Không ACK object nếu không có DEK hợp lệ |

Không chuyển sang plaintext mode khi KMS lỗi. Không dùng một key mặc định khác để thử giải mã. Không phân loại lỗi KMS thành file corruption nếu chưa có bằng chứng.

## 23. Thu hồi, disable và hủy khóa

Các hành động quản lý khóa có mức độ tác động khác nhau:

- **Disable:** tạm ngăn sử dụng khóa; có thể bật lại theo policy.
- **Revoke access:** thu hồi quyền của identity hoặc principal.
- **Schedule deletion:** đặt lịch hủy theo quy trình có thời gian chờ.
- **Destroy:** hủy không thể phục hồi; dữ liệu chỉ còn ciphertext có thể trở nên vĩnh viễn không đọc được.

Trước khi hủy key version, cần inventory tất cả object, replica, archive và backup phụ thuộc vào nó. Cần có phê duyệt, audit, kiểm tra retention và quy trình khôi phục.

Crypto-shredding là xóa/huỷ khóa để làm ciphertext không thể giải mã. Chỉ thực hiện khi đã xác định đúng phạm vi dữ liệu và nghĩa vụ lưu trữ. Hủy nhầm KEK có thể làm mất toàn bộ dữ liệu của nhiều tenant hoặc nhiều năm backup.

## 24. Caching khóa và giới hạn quyền sử dụng

Gọi KMS cho từng record có thể tăng latency và chi phí. Có thể cache plaintext DEK trong thời gian ngắn, nhưng cache key và policy cần giới hạn:

- Key cache theo tenant/object/generation/key version.
- TTL ngắn và giới hạn số entry/byte.
- Xóa cache khi key bị disable hoặc quyền bị thu hồi.
- Không chia sẻ DEK giữa tenant nếu không có thiết kế isolation rõ.
- Không log giá trị key hoặc cache contents.
- Dùng single-flight cho các request unwrap trùng nhau.
- Theo dõi thời gian tồn tại và số lần sử dụng khóa.

Cache plaintext DEK làm tăng khoảng thời gian khóa tồn tại trong process. Nếu threat model yêu cầu thu hồi gần như tức thời, cần tránh cache dài hoặc dùng provider/HSM có cơ chế kiểm soát phù hợp.

## 25. Mã hóa file lớn theo chunk

Không nên đọc toàn bộ file nhiều gigabyte vào heap chỉ để mã hóa một lần. Có thể chia thành chunk độc lập, mỗi chunk dùng AEAD.

Một format chunked có thể gồm:

~~~text
File header:
  formatVersion
  objectId
  generationId
  keyId/version
  wrapped DEK
  chunkSize

Chunk 0:
  chunkIndex
  nonce
  ciphertext
  tag

Chunk 1:
  chunkIndex
  nonce
  ciphertext
  tag

...

Authenticated footer:
  chunkCount
  totalPlaintextLength
  digest/manifest
~~~

AAD của mỗi chunk nên bao gồm object ID, generation ID, chunk index và format version. Nonce phải duy nhất dưới cùng DEK; có thể dùng nonce ngẫu nhiên độc lập hoặc cách sinh nonce có counter được thiết kế và lưu bền vững.

Không chỉ xác thực từng chunk mà bỏ qua thứ tự hoặc số lượng chunk. Footer/manifest cần xác thực chunk count, tổng chiều dài và generation để phát hiện xóa, lặp hoặc đảo chunk.

Khi đọc ngẫu nhiên, chỉ trả chunk sau khi GCM tag của chunk đó hợp lệ. Khi cần bảo đảm toàn file hoàn chỉnh, xác minh thêm footer và manifest.

## 26. Thứ tự ghi để tránh công bố file mã hóa dở

Quy trình tạo object mã hóa:

~~~text
Tạo DEK từ KMS
      |
      v
Tạo nonce và metadata
      |
      v
Mã hóa vào file tạm
      |
      v
Ghi wrapped DEK + envelope metadata
      |
      v
Force ciphertext và metadata
      |
      v
Xác minh format/tag/length
      |
      v
Atomic publish file + manifest
      |
      v
ACK caller
~~~

Nếu ciphertext và metadata nằm trong hai tệp riêng, cần commit protocol cho cả hai. Có thể đặt metadata trong một envelope file duy nhất hoặc dùng generation directory bất biến rồi publish một manifest pointer sau cùng.

Không ghi đè ciphertext hiện hành trước khi bản mới hoàn chỉnh. Nếu crash giữa chừng, recovery phải tiếp tục dùng generation cũ hoặc phân loại file tạm là orphan.

## 27. Kiểm soát quyền KMS và audit

Quyền truy cập nên theo least privilege:

- Encrypt/generate DEK chỉ cho service cần ghi.
- Decrypt/unwrap chỉ cho service cần đọc.
- Rotate/re-encrypt chỉ cho job quản trị được phê duyệt.
- Disable/destroy chỉ cho key administrator riêng.
- Audit viewer có quyền đọc sự kiện nhưng không thay đổi key policy.

Theo dõi các sự kiện:

- Key generate và key version create.
- Encrypt/decrypt hoặc wrap/unwrap.
- Access denied và rate limit.
- Key disable, enable, rotation và scheduled deletion.
- Principal, tenant, object ID và request ID.
- Thay đổi key policy và IAM role.

Audit không được ghi plaintext key, secret hoặc plaintext dữ liệu. Cần cảnh báo khi một service identity giải mã số lượng object bất thường hoặc truy cập tenant ngoài phạm vi.

## 28. Kiểm thử mã hóa, rotation và khôi phục

| Tình huống | Điều cần xác minh |
| --- | --- |
| Mã hóa rồi giải mã | Plaintext khôi phục đúng |
| Sửa một bit ciphertext | GCM tag verification thất bại |
| Sửa nonce | Giải mã thất bại |
| Sửa AAD/object ID | Authentication thất bại |
| Dùng wrapped DEK của tenant khác | KMS context từ chối |
| KMS access denied | Không fallback plaintext |
| KMS timeout | Retry có giới hạn, không ACK ghi chưa commit |
| Rewrap KEK | Ciphertext payload không đổi, DEK vẫn unwrap được |
| Re-encrypt DEK | Ciphertext mới giải mã đúng, nonce mới |
| Crash khi ghi temp | Generation cũ vẫn đọc được |
| Crash sau publish trước ACK | Retry idempotent |
| Backup/restore | Identity restore unwrap được key version cần thiết |
| Key version bị disable | Hành vi fail closed và cảnh báo đúng |
| Cache DEK hết TTL | Unwrap lại theo policy |
| Thu hồi quyền | Cache/key usage bị giới hạn theo SLA |
| Chunk bị thiếu/đảo | Footer/manifest phát hiện |
| Rotation khi có reader | Reader cũ hoàn tất theo policy, không mất key sớm |

Test cần dùng KMS sandbox hoặc test key riêng. Không đưa khóa production vào fixture, log hoặc pipeline test.

## 29. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Lưu plaintext key cạnh ciphertext | Kẻ đọc data root có thể giải mã | Dùng envelope encryption và KMS/HSM |
| Nhúng key trong JAR/image | Khó rotation, dễ lộ khi phân phối | Workload identity và key service |
| Dùng một DEK cho toàn bộ hệ thống | Phạm vi ảnh hưởng khi lộ key quá lớn | DEK theo object/segment/tenant policy |
| Dùng AES-GCM nhưng lặp nonce | Phá vỡ bảo đảm bảo mật | Nonce unique dưới mỗi DEK |
| Không xác thực metadata | Có thể tráo object/tenant | AAD và KMS encryption context |
| Chỉ mã hóa, không authentication | Không phát hiện ciphertext bị sửa đáng tin cậy | Dùng AEAD |
| Đổi alias nhưng không rewrap | Object vẫn dùng key version cũ | Inventory theo từng object |
| Hủy key trước khi hết backup | Backup không thể restore | Key retention gắn với backup retention |
| Cache plaintext DEK vô hạn | Tăng thời gian và phạm vi lộ khóa | TTL, size limit, revoke handling |
| KMS lỗi thì dùng key mặc định | Làm sai semantics và che lỗi | Fail closed |
| Backup ciphertext nhưng bỏ metadata | Không thể tái tạo AAD hoặc unwrap | Backup cả envelope metadata |
| Ghi đè file mã hóa tại chỗ | Crash có thể làm mất bản hợp lệ | Temp + force + publish |
| Ghi khóa vào log/debug | Lộ bí mật ngoài data root | Redaction và secret-safe logging |

## 30. Checklist trước khi đưa vào production

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Ciphertext và KEK có tách biệt không? | KEK ở KMS/HSM/secret boundary |
| Có dùng envelope encryption không? | DEK riêng, KEK bọc DEK |
| Thuật toán có authentication không? | AEAD như AES-GCM |
| Nonce có unique dưới mỗi DEK không? | Có policy và test |
| AAD có ràng buộc object/tenant/generation không? | Metadata không bị tráo |
| Wrapped DEK có lưu key ID/version không? | Giải mã lịch sử được |
| Runtime identity có least privilege không? | Chỉ gọi đúng KMS operation |
| Có nhúng credential trong code/image không? | Không |
| Plaintext DEK tồn tại bao lâu? | Scope ngắn, cache giới hạn |
| Rotation KEK và DEK có phân biệt không? | Rewrap và re-encrypt riêng |
| Backup giữ đủ key metadata không? | Restore được với key version cần |
| Key retention theo backup retention chưa? | Không hủy key quá sớm |
| Có quy trình disable/revoke/destroy không? | Có inventory, approval và audit |
| KMS lỗi có fail closed không? | Không fallback plaintext |
| File lớn có chunked AEAD không? | Nonce/AAD/footer được xác thực |
| Publish file mã hóa có atomic protocol không? | Temp, force, verify, manifest |
| Có audit key operation không? | Principal và object scope được ghi nhận |
| Đã test rotation, restore và compromise chưa? | Có bằng chứng vận hành |

Mã hóa lưu trữ chỉ tạo ra ranh giới bảo mật có ý nghĩa khi khóa được quản lý độc lập với ciphertext. Envelope encryption cho phép dữ liệu dùng DEK, còn KEK ở KMS/HSM; metadata giữ wrapped DEK, key version, nonce và thông tin xác thực cần thiết. Khi dùng AEAD với nonce duy nhất và AAD ràng buộc object, giới hạn quyền KMS theo workload identity, phân biệt rewrap với re-encrypt và giữ key theo vòng đời backup, hệ thống có thể mã hóa dữ liệu mà vẫn rotation, restore và audit được.
