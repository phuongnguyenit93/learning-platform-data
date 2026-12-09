# Thiết kế mô hình khóa và bản ghi có phiên bản

Một file repository tốt bắt đầu từ hai quyết định: **khóa nào xác định một bản ghi** và **một bản ghi được nhận diện phiên bản như thế nào**. Nếu hai quyết định này không rõ, hệ thống dễ ghi nhầm tenant, tạo hai file cho cùng một thực thể, ghi đè cập nhật mới bằng dữ liệu cũ, hoặc không thể đọc dữ liệu sau khi format thay đổi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, repository là lớp chuyển đổi giữa mô hình nghiệp vụ và cấu trúc lưu trữ trên filesystem. Nó nhận một key có quy tắc, ánh xạ key sang vị trí lưu trữ an toàn, mã hóa object thành record có envelope, kiểm tra version khi đọc/ghi và điều phối cập nhật bền vững bằng Path, Files, FileChannel cùng cơ chế khóa phù hợp.

Bài học tập trung vào thiết kế key và versioned record. Các chủ đề atomic replace, fsync, khóa liên tiến trình, checksum, backup và crash recovery được kết nối vào repository protocol để bảo đảm một key luôn trỏ tới đúng record, đúng revision và đúng schema.

Các ví dụ Java dùng record, HexFormat và API chuẩn của Java 17 trở lên. Khi dùng phiên bản Java thấp hơn, cần thay các tiện ích ngôn ngữ/API tương ứng và kiểm thử trên runtime thực tế.

## 1. Repository, key và record giải quyết những vấn đề khác nhau

Một repository thường cung cấp các thao tác như find, create, update, delete và list. Nhưng không nên đồng nhất các khái niệm sau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Entity | Đối tượng nghiệp vụ | Tài khoản, đơn hàng, cấu hình |
| Key | Danh tính dùng để tìm đúng entity | tenant + account ID |
| Path | Vị trí vật lý của dữ liệu | records/ab/cd/hash.record |
| Record | Biểu diễn đã serialize của entity | envelope + payload |
| Revision | Số phiên bản của dữ liệu logic | 17 |
| Schema version | Phiên bản cấu trúc payload | 3 |
| Format version | Phiên bản cách đóng gói record | 2 |

Key không phải path. Path là chi tiết triển khai và phải được sinh từ key theo một quy tắc an toàn. Record không phải entity; record còn chứa metadata để xác minh identity, format, schema, revision và integrity. Revision cũng không phải schema version: một entity có thể được cập nhật hàng trăm lần mà payload vẫn dùng cùng schema.

Ví dụ một account có thể có key là cặp (tenantId, accountId), revision 17 và schema version 3. Khi đổi email, revision tăng lên 18 nhưng schema vẫn là 3. Khi bổ sung trường preferredLanguage, ứng dụng mới có thể đọc schema version 4 trong khi record cũ vẫn mang schema 3 và giữ nguyên revision; khi record đó được migrate và persist, revision tăng theo quy tắc update.

### Repository nên sở hữu điều gì?

Repository chịu trách nhiệm:

- Xác định key hợp lệ và canonical form.
- Ánh xạ key sang path trong vùng lưu trữ được quản lý.
- Serialize/deserialize payload theo schema được hỗ trợ.
- Kiểm tra record thuộc đúng key và đúng format.
- Quản lý revision, conflict và trạng thái tombstone.
- Đồng bộ các thao tác đọc/ghi theo concurrency protocol.
- Ghi record theo durability protocol và phục hồi trạng thái dở dang.
- Chuyển lỗi filesystem thành lỗi repository có ý nghĩa.

Repository không nên tự quyết định quy tắc nghiệp vụ như một account có được phép đổi email hay một order có thể chuyển trạng thái nào. Những quy tắc đó thuộc domain/service layer. Repository đảm bảo lưu đúng dữ liệu mà domain đã chấp nhận.

## 2. Thiết kế key ổn định

Key là nền tảng của identity. Nếu hai request khác nhau nhưng cùng chỉ một entity lại tạo ra hai key, dữ liệu sẽ bị phân mảnh. Nếu hai entity khác nhau bị chuẩn hóa thành cùng key, dữ liệu có thể bị ghi đè.

Một key tốt cần:

1. Có định nghĩa identity rõ ràng và ổn định.
2. Không phụ thuộc path, tên file hay vị trí thư mục.
3. Không đổi khi entity được sửa các thuộc tính không định danh.
4. Có phạm vi namespace/tenant nếu ID chỉ duy nhất trong phạm vi đó.
5. Có quy tắc phân biệt hoa thường và Unicode rõ ràng.
6. Có biểu diễn canonical để so sánh, băm và ghi vào record.
7. Không chứa quyền điều khiển filesystem.

### 2.1. Phân biệt business key và storage key

Business key là danh tính có ý nghĩa trong domain, ví dụ tenant ID kết hợp account number. Storage key là biểu diễn nội bộ được dùng để tìm file.

Không nên dùng email, display name hoặc đường dẫn do người dùng nhập làm storage key nếu những giá trị này có thể thay đổi. Nếu email là một thuộc tính có thể đổi, dùng account ID ổn định làm key và lưu email trong payload. Nếu cần lookup theo email, xây một secondary index riêng và cập nhật index theo protocol nhất quán.

Với ID chỉ duy nhất trong tenant, key phải chứa tenant scope. Nếu chỉ dùng accountId, hai tenant có cùng accountId có thể đè lên cùng file.

### 2.2. Mô hình key bất biến trong Java

Ví dụ key gồm namespace và identifier:

~~~java
import java.text.Normalizer;
import java.util.Objects;

public record RepositoryKey(String namespace, String value) {

    public RepositoryKey {
        namespace = canonicalize(namespace);
        value = canonicalize(value);

        if (namespace.isBlank() || value.isBlank()) {
            throw new IllegalArgumentException("Key không được rỗng");
        }

        if (namespace.length() > 80 || value.length() > 200) {
            throw new IllegalArgumentException("Key vượt giới hạn độ dài");
        }

        rejectUnsafeCharacters(namespace);
        rejectUnsafeCharacters(value);
    }

    private static String canonicalize(String input) {
        Objects.requireNonNull(input, "Key component không được null");
        return Normalizer.normalize(input.strip(), Normalizer.Form.NFC);
    }

    private static void rejectUnsafeCharacters(String input) {
        for (int i = 0; i < input.length(); i++) {
            char ch = input.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i + 1 >= input.length()
                        || !Character.isLowSurrogate(input.charAt(i + 1))) {
                    throw new IllegalArgumentException("Key chứa Unicode không hợp lệ");
                }
                i++;
                continue;
            }
            if (Character.isLowSurrogate(ch)) {
                throw new IllegalArgumentException("Key chứa Unicode không hợp lệ");
            }
            if (Character.isISOControl(ch)
                    || ch == '/'
                    || ch == '\\'
                    || ch == ':') {
                throw new IllegalArgumentException(
                    "Key chứa ký tự không được phép"
                );
            }
        }

        if (input.equals(".") || input.equals("..")) {
            throw new IllegalArgumentException("Key component không hợp lệ");
        }
    }
}
~~~

Record class tạo ra object bất biến và tự cung cấp equals/hashCode theo các component. Ở đây NFC được dùng để hai chuỗi Unicode có cách mã hóa tương đương được chuẩn hóa trước khi so sánh. Không tự động lowercase mọi key: điều đó chỉ đúng nếu domain quy định key không phân biệt hoa thường. Nếu ID phân biệt hoa thường, lowercase sẽ làm thay đổi identity.

Phương thức strip() cũng là một quyết định domain. Nếu khoảng trắng đầu/cuối là ký tự hợp lệ của identifier, không được tự ý loại bỏ. Quy tắc canonicalization phải được định nghĩa một lần và dùng nhất quán ở create, find, update, index, import và migration.

### 2.3. Canonical form và version của quy tắc key

Nếu đổi quy tắc chuẩn hóa sau khi đã có dữ liệu, key cũ có thể ánh xạ sang path mới. Ví dụ trước đây key được so sánh phân biệt hoa thường, sau đó đổi sang không phân biệt hoa thường; hai key cũ có thể va chạm.

Do đó:

- Ghi key canonical trong record để có thể kiểm tra lại.
- Ghi key-normalization version trong metadata nếu quy tắc có khả năng thay đổi.
- Không thay đổi canonicalization âm thầm trong một release.
- Khi nâng cấp, chạy collision analysis trước khi migrate.
- Nếu hai key cũ trở thành một key mới, yêu cầu quy tắc giải quyết xung đột có chủ đích.

Không nên dùng Java String.hashCode() làm storage identity. Hash này chỉ có 32 bit, không được thiết kế chống collision và không phải digest ổn định để làm tên file.

## 3. Ánh xạ key sang path an toàn

Không nối trực tiếp key vào path:

~~~java
Path record = root.resolve(key.value() + ".record");
~~~

Cách này mở đường cho path traversal, separator injection, tên dành riêng của hệ điều hành, tên quá dài và khác biệt semantics giữa filesystem. Ngay cả khi đã loại bỏ ../, một key có thể tạo ra path không hợp lệ trên Windows hoặc collide trên filesystem không phân biệt hoa thường.

Một phương án phổ biến là tạo canonical key bytes, sau đó băm bằng SHA-256 để sinh tên file có độ dài cố định. Record vẫn lưu key đầy đủ để phát hiện collision hoặc lỗi mapping.

### 3.1. Sinh storage ID bằng SHA-256

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String storageId(RepositoryKey key) {
    String canonical = "key-v1\u0000" + key.namespace()
        + "\u0000" + key.value();

    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(canonical.getBytes(StandardCharsets.UTF_8));

        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 không khả dụng", impossible);
    }
}
~~~

Dấu phân cách NUL giúp tránh nhập nhằng giữa version, namespace và value khi ghép chuỗi. Vì key validator từ chối control characters nên NUL không thể xuất hiện trong component. Prefix key-v1 gắn digest với quy tắc canonicalization hiện tại; khi đổi quy tắc, giữ lại hàm tính storage ID cũ để migration vẫn tìm được file cũ. Một lựa chọn khác là length-prefix từng component trước khi hash.

SHA-256 khiến xác suất collision thực tế rất thấp, nhưng không nên bỏ kiểm tra identity. Khi đọc record, so sánh key trong envelope với key caller yêu cầu. Nếu storage ID trùng nhưng key khác, dừng thao tác và báo integrity/collision error; không ghi đè record hiện có.

### 3.2. Chia shard để tránh một thư mục quá lớn

Nếu có hàng triệu record, không nên đặt tất cả file trong một thư mục. Có thể lấy một phần prefix của digest để phân shard:

~~~java
import java.nio.file.Path;

static Path recordPath(Path root, RepositoryKey key) {
    String id = storageId(key);
    return root.resolve("records")
        .resolve(id.substring(0, 2))
        .resolve(id.substring(2, 4))
        .resolve(id + ".record");
}
~~~

Ví dụ digest có 64 ký tự hex; hai cấp shard đầu tiên tạo ra nhiều thư mục nhỏ hơn. Đây là quyết định hiệu năng và vận hành, không làm thay đổi identity của key.

Trước khi mở file, repository cần bảo đảm root là thư mục được quản lý và parent directories không cho actor không tin cậy thay thế. Với threat model có thể xuất hiện symbolic link độc hại, phải dùng chiến lược chống symlink phù hợp với provider/OS; chỉ normalize path hoặc gọi toRealPath rồi sau đó mở lại vẫn có thể có TOCTOU.

### 3.3. Root path phải là cấu hình tin cậy

Root không được lấy từ request. Khởi tạo repository với root do deployment cấu hình, tạo thư mục với quyền phù hợp và giữ owner/ACL của cây thư mục dưới quyền service account.

Ví dụ kiểm tra lexical containment:

~~~java
import java.nio.file.Path;

static Path requireInsideRoot(Path root, Path candidate) {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path absoluteCandidate = candidate.isAbsolute()
        ? candidate
        : normalizedRoot.resolve(candidate);
    Path normalizedCandidate = absoluteCandidate.normalize();

    if (!normalizedCandidate.startsWith(normalizedRoot)
            || normalizedCandidate.equals(normalizedRoot)) {
        throw new SecurityException("Path nằm ngoài repository root");
    }

    return normalizedCandidate;
}
~~~

Đây chỉ là một lớp kiểm tra path. Nó không chống được symlink thay đổi sau check và không thay thế quyền filesystem. Parent directories phải do repository quản lý; khi cần bảo vệ mạnh trước actor có quyền thay symlink, dùng handle-relative APIs hoặc native facilities phù hợp với hệ điều hành.

## 4. Mô hình bản ghi có phiên bản

Một file record nên có envelope bao quanh payload. Envelope chứa metadata để repository xác định file này thuộc key nào, được ghi theo format nào, payload schema nào, revision bao nhiêu và nội dung có toàn vẹn hay không.

Ví dụ cấu trúc logic:

~~~text
+---------------------------+
| Magic                     |
| Record format version     |
| Header length             |
| Payload length            |
| Key normalization version |
| Namespace + key           |
| Record revision           |
| Created/updated timestamp |
| Payload schema version    |
| Payload encoding          |
| Checksum / authentication |
+---------------------------+
| Serialized payload        |
+---------------------------+
~~~

Không bắt buộc mọi implementation phải dùng binary. JSON, CBOR hoặc định dạng text có schema đều có thể dùng; điều quan trọng là envelope có version rõ, parser có giới hạn tài nguyên và reader có thể phân biệt format không hỗ trợ với record bị hỏng.

### 4.1. Bốn loại version cần tách riêng

| Version | Thay đổi khi nào? | Ví dụ |
|---|---|---|
| Format version | Cách đóng gói bytes/envelope thay đổi | Thêm compression flag hoặc đổi framing |
| Schema version | Cấu trúc payload nghiệp vụ thay đổi | Thêm preferredLanguage |
| Revision | Nội dung của một key thay đổi | Account từ revision 17 lên 18 |
| Key normalization version | Quy tắc canonical key thay đổi | Chuyển đổi quy tắc Unicode/case |

Không tăng format version mỗi lần entity được cập nhật. Không tăng schema version chỉ vì giá trị của một field thay đổi. Revision là thứ dùng để phát hiện lost update; schema version dùng để chọn cách giải mã payload.

### 4.2. Envelope mẫu

Một record có thể được biểu diễn về mặt logic như sau:

~~~json
{
  "magic": "FREP",
  "formatVersion": 1,
  "keyNormalizationVersion": 1,
  "namespace": "accounts",
  "key": "tenant-42/account-1008",
  "revision": 18,
  "createdAt": "2026-12-09T05:20:00Z",
  "updatedAt": "2026-12-09T06:10:00Z",
  "schemaVersion": 3,
  "payloadEncoding": "json",
  "payloadLength": 126,
  "checksumAlgorithm": "SHA-256",
  "checksum": "hex-digest",
  "payload": {
    "displayName": "Lan",
    "email": "lan@example.test"
  }
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Trong triển khai, checksum phải được tính trên một biểu diễn byte canonical đã định nghĩa, không phải trên JSON đã parse rồi serialize lại theo thứ tự field không ổn định. Có thể checksum riêng payload và dùng MAC/chữ ký để xác thực envelope nếu cần chống sửa metadata.

Nếu payload được nén hoặc mã hóa, envelope cần ghi compression algorithm, encryption algorithm, key ID và nonce/tag cần thiết. Đừng suy ra thuật toán từ file extension.

### 4.3. Record envelope bất biến trong Java

Ví dụ object ở tầng repository:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class StoredRecord {
    private final int formatVersion;
    private final int schemaVersion;
    private final int keyNormalizationVersion;
    private final RepositoryKey key;
    private final long revision;
    private final Instant createdAt;
    private final Instant updatedAt;
    private final byte[] payload;
    private final byte[] checksum;

    public StoredRecord(
            int formatVersion,
            int schemaVersion,
            int keyNormalizationVersion,
            RepositoryKey key,
            long revision,
            Instant createdAt,
            Instant updatedAt,
            byte[] payload,
            byte[] checksum) {

        if (formatVersion <= 0
                || schemaVersion <= 0
                || keyNormalizationVersion <= 0
                || revision < 1) {
            throw new IllegalArgumentException("Version/revision không hợp lệ");
        }

        this.key = Objects.requireNonNull(key);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.updatedAt = Objects.requireNonNull(updatedAt);
        this.payload = Objects.requireNonNull(payload).clone();
        this.checksum = Objects.requireNonNull(checksum).clone();
        if (this.checksum.length == 0) {
            throw new IllegalArgumentException("Checksum không được rỗng");
        }

        if (updatedAt.isBefore(createdAt)) {
            throw new IllegalArgumentException("updatedAt trước createdAt");
        }

        this.formatVersion = formatVersion;
        this.schemaVersion = schemaVersion;
        this.keyNormalizationVersion = keyNormalizationVersion;
        this.revision = revision;
    }

    public int formatVersion() { return formatVersion; }
    public int schemaVersion() { return schemaVersion; }
    public int keyNormalizationVersion() { return keyNormalizationVersion; }
    public RepositoryKey key() { return key; }
    public long revision() { return revision; }
    public Instant createdAt() { return createdAt; }
    public Instant updatedAt() { return updatedAt; }
    public byte[] payload() { return payload.clone(); }
    public byte[] checksum() { return checksum.clone(); }
}
~~~

Sao chép byte array khi nhận và trả dữ liệu giúp caller không sửa nội dung record sau khi đã được xác minh. Một record thực tế cũng có thể cần record type, tombstone state, encryption metadata hoặc tenant scope riêng. Chỉ thêm field khi protocol cần và định nghĩa cách đọc khi field đó vắng mặt.

### 4.4. Kiểm tra giới hạn trước khi cấp phát

Parser không được tin payloadLength trong file. Trước khi cấp phát buffer:

- Kiểm tra magic và format version.
- Kiểm tra header length nằm trong giới hạn cho phép.
- Kiểm tra payload length không âm và không vượt maxRecordBytes.
- Kiểm tra tổng header + payload + checksum không overflow số nguyên.
- Kiểm tra namespace/key length và encoding.
- Đọc đủ bytes theo framing.
- Từ chối trailing bytes nếu format không cho phép.
- Chỉ deserialize sau khi framing và integrity đã hợp lệ.

Không gọi Files.readAllBytes trên một path không tin cậy có thể chứa file khổng lồ. Dùng FileChannel hoặc stream có giới hạn byte, đồng thời giới hạn số field, độ sâu cấu trúc và kích thước string ở serializer.

## 5. Integrity và identity của record

Checksum phát hiện hỏng ngẫu nhiên, nhưng không xác thực nguồn gốc nếu attacker có thể sửa cả payload lẫn checksum. Phân biệt các mức bảo vệ:

- CRC/checksum nhẹ: phát hiện lỗi truyền hoặc hỏng ngẫu nhiên.
- Cryptographic hash như SHA-256: phát hiện thay đổi nếu digest được giữ ở một nơi đáng tin cậy.
- HMAC: xác thực nội dung với secret key.
- Digital signature: xác minh nguồn tạo record bằng public key.
- AEAD: mã hóa và xác thực ciphertext cùng associated data.

Với repository local, SHA-256 có thể đủ cho accidental corruption nếu manifest/checksum được bảo vệ theo threat model. Nếu người có quyền ghi file có thể sửa envelope, checksum đặt cạnh payload không chống được attacker đó.

### 5.1. Tính digest trên bytes đã serialize

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 không khả dụng", impossible);
    }
}

static boolean sameDigest(byte[] expected, byte[] actual) {
    return MessageDigest.isEqual(expected, actual);
}
~~~

MessageDigest.isEqual được dùng để so sánh digest thay vì tự viết vòng lặp dừng ở byte khác đầu tiên. Nếu digest không đúng, không trả payload cho caller như một record hợp lệ; chuyển sang lỗi corruption và cân nhắc quarantine.

### 5.2. Ràng buộc envelope với payload

Nếu checksum chỉ tính payload, attacker có thể thay key hoặc revision trong header mà checksum vẫn đúng. Với integrity mạnh hơn, tính digest/MAC trên toàn bộ canonical envelope fields cộng payload, bỏ trường checksum/signature khỏi input để tránh vòng lặp.

Ví dụ thứ tự canonical:

~~~text
magic
formatVersion
keyNormalizationVersion
namespaceLength + namespaceBytes
keyLength + keyBytes
revision
createdAtEpochMillis
updatedAtEpochMillis
schemaVersion
payloadEncoding
payloadLength
payloadBytes
~~~

Mọi integer cần có byte order cố định; string dùng UTF-8 và length-prefix; timestamp dùng đơn vị rõ ràng. Không dùng toString() mặc định của object làm canonical serialization.

### 5.3. Xác minh key khi đọc

Tên file hash chỉ giúp tìm candidate. Sau khi parse record, repository phải xác minh:

1. Key trong envelope bằng key caller yêu cầu sau canonicalization.
2. Storage ID được tính lại từ key khớp tên file.
3. Tenant/namespace đúng scope.
4. Format và schema được hỗ trợ.
5. Revision hợp lệ.
6. Digest/MAC/signature hợp lệ.
7. Payload decode thành object đúng loại.

Nếu bất kỳ điều kiện nào sai, không tự động tạo record mới tại path đó. Tạo mới sẽ có nguy cơ ghi đè dữ liệu không thuộc key caller yêu cầu.

## 6. Schema evolution và tương thích ngược

Schema version giúp repository đọc dữ liệu đã được ghi bởi phiên bản ứng dụng cũ. Nếu payload thay đổi mà không có migration plan, sau khi deploy bản mới, hệ thống có thể không đọc được record cũ hoặc vô tình ghi mất field chưa hiểu.

### 6.1. Quy tắc reader và writer

Một chiến lược thực tế:

- Reader hỗ trợ một tập schema version đã công bố.
- Writer chỉ ghi schema version hiện hành.
- Khi đọc schema cũ, decode bằng decoder tương ứng rồi migrate trong memory.
- Chỉ persist schema mới khi có policy migration rõ và cập nhật theo optimistic concurrency.
- Nếu gặp schema version mới hơn mà binary hiện tại không hiểu, fail closed; không ghi đè record đó.
- Giữ format version độc lập để parser có thể đọc envelope trước khi chọn payload decoder.

Không giả định field thiếu nghĩa là null nếu schema cũ định nghĩa default khác. Default phải là một phần của migration rule.

### 6.2. Migration là hàm có thể kiểm thử

Ví dụ chuyển schema 1 sang schema 2:

~~~java
record AccountV1(String displayName, String email) {}
record AccountV2(String displayName, String email, String locale) {}

static AccountV2 migrateV1ToV2(AccountV1 oldValue) {
    return new AccountV2(
        oldValue.displayName(),
        oldValue.email(),
        "vi-VN"
    );
}
~~~

Migration nên là hàm xác định: cùng input tạo cùng output, không đọc giờ hệ thống hoặc gọi API ngoài. Nếu cần thêm timestamp hoặc generated ID, truyền giá trị đó thành input để test có thể tái lập.

Với nhiều version, có thể hỗ trợ từng bước V1 → V2 → V3 hoặc viết migration trực tiếp từ các version cũ. Cách nào cũng cần test dữ liệu thật đã lưu ở mỗi schema version và xác định rõ version nào còn được hỗ trợ.

### 6.3. Migration-on-read và migration hàng loạt

Migration-on-read tiện vì chỉ migrate record được sử dụng. Nhưng nếu mỗi lần read đều ghi lại, nó làm read trở thành write, tăng contention và có thể bất ngờ làm thay đổi dữ liệu khi service cũ truy cập.

Nếu dùng migration-on-read:

1. Đọc record cùng revision N.
2. Decode schema cũ và migrate trong memory.
3. Serialize schema mới với revision N+1.
4. Lưu bằng compare-and-set yêu cầu expected revision N.
5. Nếu conflict, đọc lại record mới nhất và quyết định có cần migrate lại.
6. Không trả lỗi cho read chỉ vì một migration race có thể retry an toàn; nhưng không được bỏ qua corruption hoặc unsupported schema.

Migration hàng loạt cần checkpoint, giới hạn batch, progress record và khả năng resume. Không rewrite toàn bộ repository trong một transaction tưởng tượng nếu filesystem không cung cấp transaction đa file.

### 6.4. Giữ field chưa biết khi cần forward compatibility

Một service cũ đọc payload có field mới rồi ghi lại có thể làm mất field mà nó không hiểu. Nếu nhiều phiên bản ứng dụng cùng thao tác trên cùng store, cần một trong các lựa chọn:

- Chặn writer cũ khi gặp schema mới.
- Dùng serializer có khả năng giữ unknown fields.
- Tách phần dữ liệu mở rộng vào extension map.
- Triển khai rollout có thứ tự, bảo đảm reader/writer tương thích.
- Dùng migration offline trước khi cho binary mới/ cũ cùng ghi.

Không tuyên bố backward compatibility chỉ vì parser bỏ qua unknown field; nếu serializer sau đó không giữ field đó, lần save tiếp theo vẫn làm mất dữ liệu.

## 7. Revision và optimistic concurrency

Revision là số thứ tự thay đổi của một key. Mỗi lần commit update thành công, revision tăng đơn điệu. Client đọc revision N và gửi update yêu cầu revision N; nếu record hiện tại đã là N+1, update phải bị từ chối hoặc merge theo quy tắc domain.

Đây là optimistic concurrency control (OCC): nhiều reader có thể đọc đồng thời, nhưng writer phải xác minh dữ liệu chưa thay đổi kể từ lúc đọc.

### 7.1. Vì sao không chỉ dùng timestamp?

Timestamp không phải concurrency token đáng tin cậy vì:

- Đồng hồ có thể lệch giữa process hoặc máy.
- Hai update có thể cùng millisecond.
- Clock có thể lùi khi đồng bộ thời gian.
- Timestamp không chứng minh writer đã đọc revision nào.

Dùng revision tăng đơn điệu làm token. Timestamp vẫn hữu ích cho audit và hiển thị, nhưng không thay thế revision.

### 7.2. API save với expected revision

~~~java
import java.io.IOException;
import java.util.Optional;

public interface FileRepository<T> {
    Optional<Versioned<T>> find(RepositoryKey key) throws IOException;

    Versioned<T> create(RepositoryKey key, T value) throws IOException;

    Versioned<T> update(
        RepositoryKey key,
        long expectedRevision,
        T newValue
    ) throws IOException;

    boolean delete(RepositoryKey key, long expectedRevision) throws IOException;
}
~~~

Mỗi public type nên được đặt trong file Java riêng. Kiểu Versioned được khai báo riêng:

~~~java
import java.util.Objects;

public record Versioned<T>(T value, long revision) {
    public Versioned {
        Objects.requireNonNull(value);
        if (revision < 1) {
            throw new IllegalArgumentException("Revision phải dương");
        }
    }
}
~~~

Create chỉ thành công khi key chưa có record hoặc chỉ có tombstone theo quy tắc tái tạo được định nghĩa. Update chỉ thành công nếu revision hiện tại bằng expectedRevision. Delete cũng phải kiểm tra revision; nếu không, một client cũ có thể xóa dữ liệu vừa được người khác cập nhật.

### 7.3. Ví dụ lost update

Giả sử hai client cùng đọc revision 8:

~~~text
Client A reads revision 8
Client B reads revision 8
Client A updates with expectedRevision=8 -> revision 9
Client B updates with expectedRevision=8 -> CONFLICT
~~~

Nếu repository chỉ ghi đè file, update của B sẽ xóa mất thay đổi của A. Với OCC, B phải đọc revision 9 rồi quyết định merge, retry hoặc trả conflict cho caller.

Không tự động retry mọi conflict bằng cách ghi newValue cũ lên revision mới. Retry chỉ an toàn nếu operation có thể được áp dụng lại trên state mới theo quy tắc domain, ví dụ tăng counter bằng atomic increment thay vì set giá trị tuyệt đối.

## 8. Khóa đọc/ghi trong một process và giữa nhiều process

Optimistic concurrency phát hiện dữ liệu đã đổi, nhưng không tự làm cho thao tác read-check-write nguyên tử. Hai writer có thể cùng đọc revision 8, cùng kiểm tra expectedRevision=8 rồi cùng ghi revision 9 nếu không có một cơ chế tuần tự hóa.

Để bảo vệ compare-and-set trên file, thao tác kiểm tra revision và publish record phải nằm trong cùng một critical section.

### 8.1. Khóa trong JVM

Java FileLock không nên được dùng như cơ chế đồng bộ duy nhất giữa các thread trong cùng JVM. Các lock chồng lấn trên cùng file có thể ném OverlappingFileLockException thay vì chờ nhau.

Một cách đơn giản là dùng striped ReentrantLock: nhiều key có thể dùng chung một stripe, gây serialize thêm một ít nhưng giới hạn bộ nhớ:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class KeyLockStripes {
    private final ReentrantLock[] locks;

    KeyLockStripes(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount phải dương");
        }

        locks = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            locks[i] = new ReentrantLock();
        }
    }

    ReentrantLock forKey(RepositoryKey key) {
        int index = Math.floorMod(key.hashCode(), locks.length);
        return locks[index];
    }
}
~~~

Stripe collision chỉ làm hai key không liên quan phải chờ nhau; nó không làm sai identity. Tất cả code path phải lấy local lock theo cùng thứ tự và nhả trong finally.

Lock stripes phải được chia sẻ giữa mọi repository instance trong cùng JVM cùng truy cập một root. Nếu mỗi instance tạo một KeyLockStripes riêng, hai instance vẫn có thể gọi FileChannel.lock trên cùng file và gặp OverlappingFileLockException. Có thể inject một lock manager singleton theo repository root.

### 8.2. Khóa liên tiến trình bằng lock file ổn định

Nếu nhiều JVM cùng ghi một repository trên local filesystem, có thể dùng FileChannel.lock() trên lock file riêng:

~~~java
import java.nio.file.Path;

static Path lockPath(Path root, RepositoryKey key) {
    String id = storageId(key);
    return root.resolve("locks")
        .resolve(id.substring(0, 2))
        .resolve(id.substring(2, 4))
        .resolve(id + ".lock");
}
~~~

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

static void withExclusiveKeyLock(
        RepositoryKey key,
        Path lockPath,
        KeyLockStripes stripes,
        IoAction action) throws IOException {

    ReentrantLock local = stripes.forKey(key);
    local.lock();

    try {
        Files.createDirectories(lockPath.getParent());

        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
             FileLock ignored = channel.lock()) {

            action.run();
        }
    } finally {
        local.unlock();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

Đây là skeleton để minh họa thứ tự khóa: local lock trước, OS file lock sau. Trong implementation, lockPath phải được sinh từ storage ID, nằm trong thư mục locks được bảo vệ và ổn định suốt vòng đời key.

Không khóa file record đang bị replace. Khi atomic move thay file đích, file descriptor cũ vẫn có thể trỏ tới inode cũ; process khác mở file mới có thể khóa object khác. Lock file riêng không được rename hoặc xóa trong lúc repository hoạt động.

FileLock thường là advisory lock: mọi writer phải tuân thủ cùng protocol. Semantics trên network filesystem hoặc provider đặc biệt có thể khác; cần xác minh trên môi trường mục tiêu. Nếu nhiều máy cùng ghi một NFS/SMB share, không giả định local FileLock cung cấp distributed lock đúng như mong muốn.

### 8.3. Thứ tự khóa và deadlock

Nếu một thao tác cần khóa nhiều key, sắp xếp key theo canonical order rồi lấy lock theo thứ tự đó. Nếu mỗi transaction lấy khóa theo thứ tự caller tùy ý, hai transaction có thể tạo vòng chờ.

Quy tắc thực tế:

- Luôn lấy in-process stripe trước process lock.
- Với nhiều key, sắp xếp theo canonical key hoặc storage ID.
- Không gọi callback của người dùng khi đang giữ lock.
- Giữ critical section ngắn; không gọi network hoặc chờ thao tác dài.
- Dùng timeout/monitoring nếu lock có thể bị giữ quá lâu.
- Không xóa lock file trong cleanup job.

FileLock tự được giải phóng khi channel đóng hoặc process kết thúc, nhưng điều đó không sửa một transaction dở dang. Recovery vẫn phải xác định record nào đã commit.

## 9. Repository layout và lựa chọn lưu version

Một layout cơ bản có thể dùng storage ID đã hash:

~~~text
repository-root/
  records/
    ab/
      cd/
        <storage-id>.record
  locks/
    ab/
      cd/
        <storage-id>.lock
  staging/
  quarantine/
  catalog/
~~~

Mỗi record file chứa envelope với key đầy đủ và revision. File lock nằm riêng. Staging chứa file tạm chưa publish. Quarantine giữ record lỗi để điều tra. Catalog/index là dữ liệu phụ trợ, cần có cách rebuild hoặc phục hồi.

### 9.1. Mô hình current-record

Mỗi key có một file hiện hành. Update tạo file tạm, force, atomic replace file cũ và tăng revision trong envelope.

Ưu điểm:
- Đọc một record đơn giản.
- Ít file và ít metadata.
- Không cần dọn lịch sử nếu nghiệp vụ không cần.

Nhược điểm:
- Không có lịch sử phiên bản để rollback.
- Sau replace, record cũ không còn trong repository.
- Backup/snapshot là con đường khôi phục chính.

Dùng mô hình này khi chỉ cần current state và backup đã đáp ứng yêu cầu recovery.

### 9.2. Mô hình immutable version files

Nếu cần lịch sử revision, có thể lưu từng version bất biến:

~~~text
records/<storage-id>/
  versions/
    00000000000000000017.record
    00000000000000000018.record
    00000000000000000019.record
  current
~~~

File current là pointer/manifest nhỏ chứa revision và tên version active. Update ghi version mới vào file duy nhất, force file, publish immutable version, rồi thay current pointer theo protocol. Giữ version cũ cho tới khi pointer mới và catalog đã commit; retention job mới được xóa theo policy.

Ưu điểm:
- Có lịch sử và khả năng rollback.
- Version file không bị sửa sau publish.
- Có thể verify từng revision độc lập.

Nhược điểm:
- Nhiều file và directory entry hơn.
- Update là transaction nhiều bước.
- Cần retention và garbage collection theo dependency.
- Recovery phải reconcile version file với current pointer.

Không dùng số revision trong tên file làm nguồn sự thật duy nhất. Đọc envelope để xác minh revision và key.

### 9.3. Current pointer cần chống path injection

Current pointer chỉ nên chứa revision và storage filename do server sinh. Không chấp nhận path tùy ý từ pointer. Khi đọc, validate filename theo format cố định, resolve dưới versions directory và xác minh containment/identity.

Một pointer bị hỏng không được khiến repository mở file bên ngoài root. Nếu pointer không hợp lệ, chuyển record set vào trạng thái cần recovery hoặc quarantine; không tự chọn file có timestamp mới nhất rồi coi đó là current.

## 10. Ghi record nguyên tử và tăng revision

Một update an toàn cần giữ cùng một khóa trong suốt quá trình:

1. Mở lock.
2. Đọc record hiện tại và verify checksum/key.
3. So sánh revision với expectedRevision.
4. Tạo record mới có revision + 1.
5. Serialize envelope và payload.
6. Ghi temp file trong cùng thư mục.
7. Force temp file.
8. Atomic move temp sang file hiện hành.
9. Force directory metadata theo platform protocol nếu yêu cầu.
10. Ghi audit/catalog hoặc pointer liên quan theo transaction protocol.
11. Trả version mới cho caller.

### 10.1. Ghi file tạm rồi publish

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void atomicReplace(Path target, byte[] serialized)
        throws IOException {

    Files.createDirectories(target.getParent());

    Path temp = Files.createTempFile(
        target.getParent(),
        target.getFileName().toString(),
        ".tmp"
    );

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(serialized);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }

            channel.force(true);
        }

        try {
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                "Filesystem không hỗ trợ atomic replace theo yêu cầu",
                unsupported
            );
        }

        // Directory durability có thể cần native/platform-specific step.
    } catch (IOException | RuntimeException failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ dùng temp file cùng parent với target để tăng khả năng move trên cùng filesystem. Temp file được tạo duy nhất để tránh ghi đè temp của operation khác. Sau khi force và đóng channel, mới publish.

Helper này dùng cho update một record đã tồn tại. Create phải có semantics create-only: kiểm tra dưới cùng lock và publish bằng CREATE_NEW hoặc một cơ chế không thể thay thế record đã có. Với dữ liệu nhạy cảm, cấu hình file attributes/ACL phù hợp ngay khi tạo temp file và bảo vệ parent directory.

Provider có thể có semantics riêng khi target đã tồn tại và ATOMIC_MOVE kết hợp REPLACE_EXISTING. Cần kiểm thử chính xác hành vi atomic replace trên filesystem mục tiêu. Nếu provider không hỗ trợ guarantee cần thiết, fail closed hoặc dùng một protocol khác đã được thiết kế và kiểm chứng; không âm thầm bỏ ATOMIC_MOVE rồi tuyên bố tương đương.

Nếu thao tác update nhiều file (record, current pointer, index, audit), atomic replace từng file không tạo transaction đa file. Cần WAL/journal hoặc manifest commit protocol, và recovery phải xử lý mọi điểm crash giữa các bước.

### 10.2. Tính revision bên trong critical section

Ví dụ logic:

~~~java
static long nextRevision(
        long currentRevision,
        long expectedRevision) {

    if (currentRevision != expectedRevision) {
        throw new VersionConflictException(
            expectedRevision,
            currentRevision
        );
    }

    if (currentRevision == Long.MAX_VALUE) {
        throw new IllegalStateException("Revision đã đạt giới hạn");
    }

    return currentRevision + 1;
}
~~~

Hàm này chỉ có ý nghĩa khi được gọi sau khi đã giữ lock và đọc record hiện hành. Nếu gọi ngoài critical section, hai writer vẫn có thể cùng tính ra revision giống nhau.

### 10.3. Create và update cần semantics riêng

- Create: thành công khi key chưa tồn tại theo trạng thái logic; dùng CREATE_NEW hoặc lock + kiểm tra hiện trạng.
- Update: yêu cầu expected revision khớp.
- Upsert: phải định nghĩa rõ create hay update; tránh API mơ hồ.
- Delete: nên tạo tombstone revision mới thay vì xóa vật lý ngay.
- Restore: tạo revision mới hoặc generation mới; không lùi revision về một số cũ nếu client dựa vào monotonicity.

Nếu cần giữ lịch sử, create revision đầu tiên là 1. Nếu key từng bị tombstone, việc tạo lại cần policy rõ: tiếp tục revision tăng hay cấp một incarnation ID mới. Không để key bị xóa rồi tạo lại revision 1 khiến client cũ nhầm dữ liệu mới là dữ liệu cũ.

## 11. Tombstone, delete và tái tạo key

Delete vật lý ngay lập tức có thể làm mất thông tin revision và tạo ra hiện tượng ABA: key tồn tại ở revision 4, bị xóa, sau đó được tạo lại ở revision 1. Một client cũ còn giữ revision 4 hoặc token cũ có thể nhầm record mới với record trước đó.

Một cách an toàn hơn là logical delete bằng tombstone record.

### 11.1. Tombstone là một revision

Envelope có thể có state:

~~~text
ACTIVE
TOMBSTONE
QUARANTINED
~~~

Khi delete:
1. Đọc record và kiểm tra expectedRevision.
2. Tạo tombstone revision = currentRevision + 1.
3. Ghi deletedAt, actor/reason nếu policy cần.
4. Publish tombstone bằng cùng atomic/durability protocol.
5. Chỉ sau commit mới báo delete thành công.

Find có thể trả Optional.empty khi state là TOMBSTONE, nhưng repository vẫn giữ revision và identity để từ chối stale update/create.

### 11.2. Tái tạo sau tombstone

Có hai cách:

- Tiếp tục revision tăng: tombstone ở revision 9, tạo lại entity ở revision 10.
- Tạo incarnation ID mới: key logic giữ nguyên nhưng một generation identity mới được cấp, client phải nhận incarnation mới.

Cách thứ nhất đơn giản nếu key không bao giờ được tái sử dụng cho một entity khác. Cách thứ hai phù hợp khi key có thể được tái cấp cho entity khác và cần phân biệt vòng đời. Không đặt revision về 1 mà không có incarnation token.

### 11.3. Garbage collection và hard delete

Tombstone có thể được giữ trong một khoảng thời gian để chặn stale clients, hỗ trợ replication/reconciliation và audit. Hard delete chỉ được thực hiện sau khi:
- Retention của tombstone đã hết.
- Không còn backup/version/replica phụ thuộc.
- Không có reader/writer lease.
- Policy cho phép xóa vật lý.
- Catalog/index đã được cập nhật hoặc có thể rebuild.
- Audit ghi nhận kết quả.

Xóa file không bảo đảm block đã bị ghi đè trên SSD hoặc mọi snapshot/replica đã mất. Phải phân biệt logical deletion và physical erasure theo semantics storage.

## 12. Index và thao tác list

Find theo key có thể tính storage ID trực tiếp nên không cần index để định vị. Nhưng list, query theo thuộc tính hoặc phân trang có thể cần catalog/index.

### 12.1. Index là dữ liệu dẫn xuất

Index nên chứa thông tin tối thiểu để tìm record:

~~~text
storageId
canonicalKey
revision
recordState
updatedAt
~~~

Record vẫn là nguồn dữ liệu chính. Khi index nói revision 12 nhưng record thực tế là 13, repository phải phát hiện stale entry và rebuild/reconcile; không trả kết quả cũ như thể chắc chắn đúng.

Nếu index có thể rebuild bằng cách quét record files, hãy mô tả rebuild procedure và chi phí. Nếu không thể rebuild, index là dữ liệu quan trọng và cần journal/backup/durability protocol ngang với record.

### 12.2. Cập nhật index và record

Atomic replace record và atomic replace index là hai thao tác riêng. Crash giữa hai bước có thể để lại mismatch. Các lựa chọn:

- Dùng WAL/journal ghi intent và commit để recovery cập nhật index.
- Dùng index có thể rebuild và chấp nhận eventual consistency có kiểm soát.
- Ghi immutable record trước, sau đó publish catalog pointer; recovery reconcile catalog với record.
- Gom nhiều metadata vào một manifest file được publish atomic nếu kích thước và semantics phù hợp.

Không giả định hai file được ghi trong cùng một method là một transaction.

### 12.3. List và pagination có consistency contract

Directory walk có thể nhìn thấy file mới hoặc bỏ qua file bị thay đổi trong lúc scan. Nếu list không phải snapshot, ghi rõ semantics như best-effort hoặc weakly consistent.

Để phân trang ổn định hơn:
- Dùng cursor dựa trên sort key ổn định, không dùng offset nếu tập dữ liệu thay đổi liên tục.
- Gắn revision hoặc catalog generation vào cursor nếu cần snapshot semantics.
- Validate từng record trước khi trả về.
- Bỏ qua hoặc báo lỗi file tạm, tombstone và quarantine theo API contract.
- Giới hạn page size và số file scan để tránh một request làm cạn tài nguyên.

Không expose staging, lock file, temp file hoặc quarantine như record bình thường.

## 13. Codec và ranh giới giữa domain với storage

Repository không nên serialize trực tiếp object bằng Java native serialization một cách tùy tiện. Native serialization có coupling với class implementation, serialVersionUID và object graph; deserializing dữ liệu không tin cậy còn có rủi ro gadget execution. Dùng codec có schema và format được kiểm soát như JSON/CBOR/Protocol Buffers hoặc binary format riêng.

### 13.1. Codec có schema version tường minh

~~~java
import java.io.IOException;

public interface PayloadCodec<T> {
    int currentSchemaVersion();

    byte[] encode(T value, int schemaVersion) throws IOException;

    T decode(byte[] payload, int schemaVersion) throws IOException;
}
~~~

Codec chịu trách nhiệm payload; envelope chịu trách nhiệm framing, key, revision, timestamps, format version và integrity. Tách hai lớp giúp đổi serializer mà không làm lẫn revision với schema.

Nếu codec chỉ hỗ trợ schema hiện hành, repository cần migration adapter để đọc schema cũ. Không truyền schema version do request caller tùy ý vào writer; repository chọn version hiện hành đã cấu hình.

### 13.2. Lỗi decode phải có ngữ nghĩa rõ

Các lỗi thường gặp:

| Lỗi | Cách repository nên biểu diễn |
|---|---|
| File không tồn tại | NotFound/Optional.empty |
| Key trong envelope không khớp | IntegrityException |
| Checksum/MAC sai | CorruptRecordException |
| Format version chưa hỗ trợ | UnsupportedFormatException |
| Schema version chưa hỗ trợ | UnsupportedSchemaException |
| Payload không hợp lệ | SerializationException |
| Expected revision sai | VersionConflictException |
| Filesystem permission/quota/I/O error | StorageException hoặc IOException |

Không catch IOException rồi trả Optional.empty. Làm vậy biến lỗi đĩa, permission denied hoặc corruption thành “không tìm thấy”, khiến caller có thể tạo mới và ghi đè dữ liệu.

### 13.3. Ví dụ lỗi conflict có thông tin

~~~java
public final class VersionConflictException extends RuntimeException {
    private final long expected;
    private final long actual;

    public VersionConflictException(long expected, long actual) {
        super("Version conflict: expected " + expected + ", actual " + actual);
        this.expected = expected;
        this.actual = actual;
    }

    public long expected() { return expected; }
    public long actual() { return actual; }
}
~~~

Conflict là kết quả nghiệp vụ có thể xử lý: caller đọc lại, merge hoặc báo lỗi cho người dùng. Corruption hoặc unsupported format cần quy trình vận hành khác; không retry vô hạn.

## 14. Luồng đọc và cập nhật hoàn chỉnh

Luồng đọc nên xác minh record trước khi trả domain object:

1. Validate/canonicalize key.
2. Tính storage ID và path dưới root.
3. Mở file theo policy chống symlink phù hợp.
4. Kiểm tra kích thước tối đa và framing.
5. Parse envelope format version.
6. Xác minh key, namespace, normalization version và storage ID.
7. Xác minh checksum/MAC/signature.
8. Chọn payload decoder theo schema version.
9. Migrate trong memory nếu có rule.
10. Trả Versioned<T> kèm revision và metadata cần thiết.

Luồng update:

1. Validate key và input domain.
2. Tính path record và lock path.
3. Lấy in-process lock.
4. Lấy process lock.
5. Đọc record mới nhất trong lock.
6. Verify envelope/integrity và trạng thái ACTIVE.
7. So sánh expectedRevision.
8. Tăng revision, giữ createdAt và đặt updatedAt từ Clock.
9. Serialize payload theo schema hiện hành.
10. Tạo envelope mới và checksum/MAC.
11. Ghi temp, force, atomic publish và directory durability step nếu cần.
12. Cập nhật index/journal theo transaction protocol.
13. Nhả lock và trả Versioned<T> mới.

Dùng Clock được inject để kiểm thử timestamps. Không lấy timestamp trước khi chờ lock rồi dùng nó làm updatedAt nếu thời điểm commit có ý nghĩa; tạo timestamp trong critical section hoặc ngay tại commit boundary theo policy.

### 14.1. Pseudocode cho compare-and-set

~~~java
Versioned<Account> update(
        RepositoryKey key,
        long expectedRevision,
        Account newValue) throws IOException {

    Path dataPath = recordPath(root, key);
    Path lockPath = lockPath(root, key);

    return underKeyLock(key, lockPath, () -> {
        StoredRecord current = readAndVerify(dataPath, key);

        long next = nextRevision(
            current.revision(),
            expectedRevision
        );

        Instant now = clock.instant();
        byte[] payload = codec.encode(
            newValue,
            codec.currentSchemaVersion()
        );

        StoredRecord replacement = envelopeFactory.create(
            key,
            next,
            current.createdAt(),
            now,
            codec.currentSchemaVersion(),
            payload
        );

        atomicReplace(dataPath, envelopeCodec.encode(replacement));
        return new Versioned<>(newValue, next);
    });
}
~~~

Đây là pseudocode nối các lớp đã trình bày; các hàm underKeyLock, readAndVerify, envelopeFactory và envelopeCodec là thành phần của implementation. Nếu key chưa tồn tại, update nên trả NotFound hoặc một lỗi rõ ràng; không tự biến thành create trừ khi API được định nghĩa là upsert.

## 15. Kiểm thử mô hình key và versioned record

Test phải bao phủ identity, schema, concurrency và crash behavior. Một unit test chỉ serialize rồi deserialize object trong cùng process chưa đủ để xác minh compatibility hoặc durability.

### 15.1. Kiểm thử key

- Key null, rỗng, quá dài và chứa control character bị từ chối.
- Unicode NFC/NFD được xử lý theo quy tắc đã công bố.
- Case-sensitive key không bị lowercase ngoài ý muốn.
- Hai tenant có cùng local ID vẫn tạo key khác.
- Key chứa slash, backslash, colon hoặc dot-segment bị từ chối.
- Canonical key bytes ổn định giữa các lần chạy và JDK version được hỗ trợ.
- Storage ID ổn định; record envelope vẫn xác minh key đầy đủ.

### 15.2. Kiểm thử envelope và schema

- Golden file cho từng format version được đọc đúng.
- Schema cũ migrate thành payload mới đúng default.
- Schema mới hơn mức reader hỗ trợ bị từ chối mà không rewrite file.
- Payload length âm/quá lớn/truncated/trailing bytes bị từ chối.
- Checksum/MAC sai không trả payload.
- Key/revision trong header bị sửa phải phát hiện.
- Unknown fields được giữ hoặc writer cũ bị chặn theo policy.
- Migration chạy nhiều lần không tạo side effect ngoài dự kiến.

### 15.3. Kiểm thử concurrency

- Hai thread update cùng expected revision: đúng một update commit.
- Hai process update cùng key: file lock serialize read-check-write.
- Hai key khác nhau có thể tiến hành song song nếu stripe khác nhau.
- Hai repository instance cùng root dùng chung lock manager trong JVM.
- Multi-key transaction lấy lock theo canonical order, không deadlock.
- Process chết khi giữ lock: OS giải phóng lock; recovery vẫn xử lý operation dở dang.
- Lock file không bị cleanup hoặc atomic replace cùng record.

### 15.4. Kiểm thử crash và recovery

Đặt failpoint sau:
- Tạo temp.
- Ghi một phần payload.
- Ghi xong nhưng trước force.
- Sau force file.
- Sau publish/rename.
- Sau directory durability step.
- Giữa update record và index/pointer.
- Sau commit nhưng trước response.

Sau restart, kiểm tra:
- Catalog/current pointer trỏ tới revision hợp lệ.
- Record cũ hoặc mới được chọn theo commit boundary.
- Không có mixed envelope/payload.
- Temp chưa commit không được coi là active.
- Revision không bị lùi hoặc lặp.
- Retry cùng operation ID không tạo duplicate effect.
- Corrupt record được quarantine hoặc báo lỗi rõ, không bị biến thành NotFound.

### 15.5. Kiểm thử path và filesystem

- Path traversal và symlink không đưa repository ra ngoài root.
- Permission của root, records, locks và staging đúng policy.
- Atomic move được hỗ trợ trên filesystem mục tiêu.
- ENOSPC, permission denied và I/O error được truyền đúng.
- Directory lớn được shard và list có giới hạn.
- Backup/restore giữ nguyên key, revision, format và schema metadata.
- File lock behavior được kiểm chứng trên đúng OS/filesystem triển khai.

## 16. Các lỗi thiết kế thường gặp

| Thiết kế sai | Hậu quả | Cách sửa |
|---|---|---|
| Dùng email hoặc display name làm key | Đổi thuộc tính làm mất identity | Dùng ID ổn định; thêm secondary index |
| Ghép key trực tiếp vào path | Path traversal, tên không hợp lệ, collision | Canonicalize và hash key |
| Chỉ dùng String.hashCode | Collision dễ hơn và identity không đủ mạnh | Dùng digest ổn định như SHA-256 |
| Bỏ tenant khỏi key | Dữ liệu tenant có thể ghi đè nhau | Đưa namespace/tenant vào canonical key |
| Dùng timestamp làm revision | Clock skew và cùng timestamp gây lost update | Revision tăng đơn điệu |
| Trộn schema version với revision | Migration và update không phân biệt được | Lưu hai trường riêng |
| Ghi đè file active trực tiếp | Crash giữa write làm mất record cũ | Temp + force + atomic publish |
| Khóa chính file record | Rename khiến descriptor/lock không bảo vệ file mới | Lock file ổn định riêng |
| Chỉ dùng FileLock giữa thread | OverlappingFileLockException hoặc đồng bộ sai | In-process lock + process lock |
| Xóa lock file khi rảnh | Process có thể khóa hai file object khác nhau | Giữ lock file ổn định |
| Delete vật lý ngay | Stale client có thể tạo lại revision cũ | Tombstone và revision monotonic |
| Catch mọi lỗi rồi trả empty | Corruption/I/O bị hiểu nhầm là NotFound | Typed repository errors |
| Bỏ qua schema không hỗ trợ | Ghi đè mất dữ liệu | Fail closed và migration có kiểm soát |
| Cập nhật record và index như một transaction ngầm | Crash để lại metadata lệch | WAL, manifest hoặc rebuildable index |
| Dùng atomic move nhưng không force file | Tên mới có thể trỏ tới nội dung chưa durable | Force data trước publish |
| Tin checksum nằm cạnh file | Attacker sửa cả payload và checksum | MAC/signature hoặc trust anchor độc lập |

## 17. Checklist trước khi đưa file repository vào sử dụng

**Identity**
- Key có namespace/tenant scope đúng chưa?
- Canonicalization có tài liệu và version chưa?
- Storage ID có ổn định và không phụ thuộc display name không?
- Record có lưu key đầy đủ để xác minh không?

**Record format**
- Format version và schema version tách riêng chưa?
- Revision có monotonic và được kiểm tra expected version không?
- Parser có giới hạn bytes, field count và nesting không?
- Integrity metadata có bảo vệ cả key/revision quan trọng không?
- Unknown schema có bị fail closed không?

**Concurrency**
- Read-check-write có nằm trong critical section không?
- Mọi repository instance có dùng chung local lock registry không?
- FileLock có được dùng trên filesystem đã kiểm chứng không?
- Lock file có ổn định và không bị xóa không?
- Multi-key lock order có xác định không?

**Durability và recovery**
- Temp nằm cùng filesystem với target không?
- File được force trước publish chưa?
- Atomic replace có được provider hỗ trợ không?
- Directory metadata có durability strategy phù hợp không?
- Index/pointer nhiều file có journal/reconciliation không?
- Recovery có phân biệt committed và uncommitted không?

**Vận hành**
- Có backup và restore drill không?
- Có quarantine và audit cho record lỗi không?
- Có quota/monitoring cho record, temp và history không?
- Có retention cho tombstone và immutable versions không?
- Có test trên OS/filesystem/storage thực tế không?

## 18. Nguyên tắc cần nhớ

- Key là identity logic; path chỉ là vị trí vật lý do repository sinh.
- Dùng namespace/tenant trong key nếu ID không duy nhất toàn hệ thống.
- Canonicalization phải ổn định, có quy tắc Unicode/case và được version hóa khi cần.
- Không dùng user input trực tiếp làm path segment.
- Dùng digest ổn định để ánh xạ key sang storage ID và xác minh key đầy đủ trong record.
- Envelope phải có format version, schema version, revision, key và integrity metadata.
- Format version, schema version, revision và key-normalization version là các khái niệm khác nhau.
- Parser phải giới hạn kích thước trước khi cấp phát hoặc deserialize.
- Checksum phát hiện corruption; MAC/signature/AEAD mới xác thực được theo threat model.
- Reader chỉ hỗ trợ schema được công bố; schema mới hơn phải fail closed.
- Migration phải xác định, có thể resume và ghi bằng optimistic concurrency.
- Revision tăng đơn điệu; timestamp không thay thế revision.
- Compare-and-set phải được bảo vệ bằng lock trong suốt read-check-write-publish.
- Kết hợp in-process lock và FileLock khi nhiều thread/process cùng ghi local repository.
- Lock file phải ổn định, tách khỏi record file bị replace.
- Atomic replace từng file không tạo transaction nhiều file.
- Tombstone ngăn stale client và hỗ trợ delete/recreate an toàn.
- Index nên rebuild được hoặc phải có journal/durability protocol riêng.
- Không biến IOException hoặc corruption thành NotFound.
- Recovery, crash-point tests và restore drill là một phần của repository contract.

## Bài tập tự kiểm tra

1. Vì sao key không nên đồng nhất với path?
2. Khi nào cần đưa tenant ID vào key?
3. NFC khác lowercase như thế nào trong canonicalization?
4. Vì sao SHA-256 storage ID vẫn cần lưu và xác minh key đầy đủ?
5. Format version, schema version và revision khác nhau ở điểm nào?
6. Những trường nào nên nằm trong record envelope?
7. Vì sao checksum payload đơn thuần không bảo vệ key và revision trong header?
8. Parser cần giới hạn payload length trước khi cấp phát như thế nào?
9. Làm sao migrate schema cũ mà không ghi đè một update mới hơn?
10. Optimistic concurrency ngăn lost update ra sao?
11. Vì sao timestamp không phải concurrency token đáng tin cậy?
12. Tại sao FileLock không thay thế ReentrantLock trong cùng JVM?
13. Vì sao lock file không nên bị rename hoặc xóa?
14. Khi nào chọn current-record và khi nào chọn immutable version files?
15. Tombstone giúp ngăn hiện tượng ABA như thế nào?
16. Vì sao index và record cần reconciliation sau crash?
17. Nếu reader gặp schema mới hơn mức hỗ trợ, repository nên làm gì?
18. Những invariant nào cần kiểm tra sau khi process chết giữa write và publish?

Một file repository đáng tin cậy cần giữ được mối liên hệ giữa key, record, revision và schema qua mọi lần đọc, cập nhật, restart và migration. Khi identity được chuẩn hóa rõ ràng, record tự mô tả phiên bản, compare-and-set được bảo vệ bằng lock, và publish/recovery tuân theo durability protocol, filesystem có thể cung cấp một nền tảng repository dễ kiểm chứng và vận hành lâu dài.
