# Bảo vệ dữ liệu trên đường truyền và trong trạng thái lưu bền

## 1. Vì sao Dataflow cần bảo vệ dữ liệu ở cả hai trạng thái?

Trong **Dataflow Programming**, dữ liệu di chuyển qua source, operator, network exchange, broker, state backend và sink. Một pipeline phân tán có thể truyền record giữa nhiều process/host, đồng thời lưu dữ liệu vào buffer, state, checkpoint, database, object storage và log.

Hai trạng thái bảo vệ quan trọng:

- **Data in transit:** dữ liệu đang truyền qua network hoặc qua một boundary giao tiếp.
- **Data at rest:** dữ liệu đã được ghi vào storage, database, state backend, checkpoint, backup hoặc log.

Mã hóa một kết nối từ client tới broker chưa bảo vệ các hop khác của pipeline. Mã hóa ổ đĩa của database cũng chưa tự bảo vệ checkpoint, object storage, log hoặc bản export. Cần nhìn toàn bộ đường đi và vòng đời dữ liệu.

```mermaid
flowchart LR
    S["Source"] -->|"TLS"| B["Broker"]
    B -->|"TLS / mTLS"| P["Processing workers"]
    P -->|"TLS"| K["Keyed state / checkpoint"]
    P -->|"TLS"| D["Database / object store"]
    B -. "encrypted storage" .-> BS["Broker disk"]
    K -. "encrypted storage" .-> KS["Checkpoint storage"]
    D -. "encrypted storage" .-> DS["Persistent data"]
```

Mục tiêu bảo mật là giữ tính bí mật, toàn vẹn và xác thực nguồn/đích; đồng thời giới hạn ai được đọc, sửa, khôi phục hoặc xóa dữ liệu.

## 2. Threat model cho một dataflow pipeline

Trước khi chọn công nghệ, hãy xác định tài sản cần bảo vệ và rủi ro tương ứng.

| Tài sản | Mối đe dọa thường gặp | Kiểm soát chính |
| --- | --- | --- |
| Record đang truyền | Nghe lén, sửa dữ liệu, giả mạo endpoint. | TLS, xác thực chứng thư, mTLS khi phù hợp. |
| Broker message | Client trái phép đọc/ghi topic. | TLS, SASL/mTLS, ACL và network policy. |
| Operator state | Đọc state trái phép hoặc sửa snapshot. | Encryption at rest, access control, integrity. |
| Checkpoint/savepoint | Lộ dữ liệu, restore sai hoặc bị thay thế. | Storage encryption, IAM, integrity và retention. |
| Database/object store | Truy cập vượt quyền hoặc lộ media. | Encryption at rest, least privilege, audit. |
| Secret/credential | Lộ password, token hoặc private key. | Secret manager, rotation, workload identity. |
| Logs/traces/DLQ | Payload nhạy cảm bị ghi ngoài dự kiến. | Data minimization, masking, access control. |
| Backup/replica | Bản sao cũ tồn tại ngoài retention. | Backup encryption, lifecycle và deletion policy. |

### 2.1. Xác định trust boundary

Một trust boundary xuất hiện khi dữ liệu đi qua:

- Process hoặc host khác.
- Cluster hoặc network zone khác.
- Tổ chức/vendor/cloud account khác.
- Broker, database hoặc API do nhóm khác vận hành.
- Storage account, backup system hoặc observability platform.

Mỗi boundary cần xác định cơ chế xác thực, quyền truy cập, mã hóa, audit và cách quản lý secret.

### 2.2. Mã hóa không thay thế authorization

TLS bảo vệ kênh truyền và xác thực endpoint theo cấu hình. Nó không quyết định client đã được phép đọc topic nào, cập nhật key nào hoặc truy cập tenant nào. Cần kết hợp authentication với authorization/ACL.

### 2.3. Mã hóa không bảo vệ ứng dụng đã bị chiếm quyền

Nếu process có quyền giải mã dữ liệu và attacker chiếm được process/credential đó, dữ liệu có thể bị đọc ở dạng plaintext. Vì vậy cần thêm least privilege, isolation, audit, secret protection và hạn chế dữ liệu mà mỗi operator được phép truy cập.

## 3. Phân loại dữ liệu trước khi chọn biện pháp

Không phải mọi field đều cần cùng một mức bảo vệ. Phân loại giúp quyết định field nào được truyền, lưu, log hoặc giữ lại.

| Nhóm dữ liệu | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Public | Dữ liệu công khai, không nhạy cảm. | Bảo vệ integrity và availability theo yêu cầu. |
| Internal | Metadata vận hành, cấu hình không bí mật. | Giới hạn truy cập nội bộ. |
| Confidential | Dữ liệu khách hàng, giao dịch, dữ liệu kinh doanh. | TLS, encryption at rest, least privilege. |
| Restricted/secret | Password, private key, token, dữ liệu định danh nhạy cảm. | Không ghi log; quản lý qua secret/key service; hạn chế truy cập nghiêm ngặt. |

### 3.1. Data minimization

Chỉ đưa field cần thiết vào stream. Nếu operator chỉ cần account token và amount, không cần chuyển toàn bộ hồ sơ khách hàng qua mọi node.

Giảm dữ liệu giúp:

- Giảm tác động nếu một topic, log hoặc checkpoint bị lộ.
- Giảm chi phí mã hóa, network và storage.
- Giảm số hệ thống phải được cấp quyền với dữ liệu nhạy cảm.
- Giảm rủi ro vô tình ghi payload vào exception hoặc trace.

### 3.2. Phân loại theo schema

Có thể gắn classification/label ở schema hoặc data catalog, ví dụ public, confidential, restricted. Operator và sink có thể dùng metadata đó để áp dụng masking, encryption hoặc policy lưu trữ.

### 3.3. Không coi metadata luôn vô hại

Event ID, customer key, source path, offset và trace attributes có thể tiết lộ quan hệ hoặc hoạt động nghiệp vụ. Cần xem xét khả năng nhận diện và khả năng liên kết của metadata trước khi đưa vào log/metric.

## 4. TLS bảo vệ dữ liệu trên đường truyền

**Transport Layer Security (TLS)** cung cấp mã hóa, integrity và xác thực server qua chứng thư. TLS 1.3 là lựa chọn ưu tiên khi các endpoint hỗ trợ; TLS 1.2 có thể cần cho tương thích và phải dùng cipher suite an toàn theo chính sách hiện hành.

TLS giúp:

- Mã hóa payload và metadata trên kênh truyền.
- Phát hiện dữ liệu bị sửa trên đường truyền.
- Xác thực server dựa trên certificate chain và hostname.
- Hạn chế nghe lén và giả mạo endpoint trên network.

### 4.1. TLS không chỉ là bật encryption

Một cấu hình TLS an toàn cần:

1. Trust anchor phù hợp và certificate chain hợp lệ.
2. Kiểm tra hostname/SAN của server.
3. Protocol/cipher suite được hỗ trợ và không lỗi thời.
4. Certificate có thời hạn và quy trình rotation.
5. Private key được bảo vệ.
6. Không có fallback âm thầm sang plaintext.

### 4.2. Certificate validation

Client phải kiểm tra chứng thư server có được ký bởi CA tin cậy và danh tính server có khớp hostname dự kiến không. Trusting mọi certificate hoặc tắt hostname verification làm mất khả năng xác thực endpoint.

Không dùng trust-all TrustManager trong production, kể cả với lý do "chỉ để debug". Nếu môi trường test dùng CA riêng, hãy cài CA test vào truststore dành riêng.

### 4.3. TLS termination

TLS có thể kết thúc ở load balancer, ingress hoặc proxy. Nếu dữ liệu tiếp tục đi plaintext từ proxy tới service backend, hop nội bộ đó vẫn là trust boundary cần đánh giá.

Với dữ liệu nhạy cảm hoặc network zone không hoàn toàn tin cậy, cân nhắc TLS/mTLS xuyên suốt các hop thay vì chỉ mã hóa từ client tới điểm termination đầu tiên.

## 5. Mutual TLS và danh tính workload

Trong TLS thông thường, client xác thực server. **Mutual TLS (mTLS)** yêu cầu cả client và server trình certificate để xác thực hai chiều.

mTLS phù hợp khi:

- Worker gọi broker/database/API nội bộ.
- Service-to-service communication cần danh tính workload.
- Cluster có nhiều tenant hoặc nhiều nhóm ứng dụng.
- Không muốn dựa hoàn toàn vào IP allowlist hoặc shared password.

### 5.1. Server identity và client identity

- Server certificate chứng minh danh tính endpoint mà client kết nối.
- Client certificate chứng minh danh tính workload với server.
- Authorization vẫn cần map identity/certificate subject hoặc SAN tới role/ACL.

Một certificate hợp lệ không có nghĩa client được phép đọc mọi stream. Server phải kiểm tra identity và áp dụng policy tương ứng.

### 5.2. Certificate lifecycle

Quản lý:

- Cấp phát certificate tự động hoặc qua CA nội bộ.
- Thời hạn ngắn phù hợp với khả năng rotation.
- Gia hạn trước khi hết hạn.
- Thu hồi certificate bị lộ.
- Theo dõi expiry và lỗi handshake.
- Rollout trust bundle khi thay CA.

Rotation cần có giai đoạn overlap để client/server chuyển đổi mà không làm gián đoạn pipeline.

### 5.3. Workload identity

Nếu nền tảng hỗ trợ workload identity hoặc short-lived credentials, ưu tiên cấp danh tính tự động theo workload thay vì lưu một private key/password dài hạn trong image hoặc source code.

## 6. Bảo vệ từng network hop trong pipeline

Một pipeline phân tán có thể đi qua nhiều kết nối riêng:

| Hop | Cần kiểm tra |
| --- | --- |
| Producer -> broker | TLS, client authentication, topic ACL. |
| Broker replica/inter-broker | TLS nội bộ, broker identity, replication authorization. |
| Broker -> consumer | TLS, consumer identity, group/topic ACL. |
| Worker -> worker/network shuffle | Encryption/authentication theo khả năng runtime và network zone. |
| Worker -> database | TLS, hostname validation, database role. |
| Worker -> object storage | HTTPS/TLS, workload identity, bucket policy. |
| Control plane -> worker | TLS/mTLS, RPC authorization và secret protection. |
| Worker -> observability backend | TLS, tenant isolation và field filtering. |

### 6.1. Broker security

Với Kafka hoặc broker tương tự, cần kết hợp:

- TLS để bảo vệ network.
- SASL hoặc mTLS để xác thực client.
- ACL để giới hạn topic, consumer group và operation.
- Network policy/firewall để giảm bề mặt truy cập.
- Encryption at rest cho log segment, index và replica storage.

Chỉ cấu hình SASL_SSL không thay thế ACL. Cần kiểm tra cả quyền producer, consumer và administrative client.

### 6.2. Database connection

Database client cần xác minh certificate/hostname và dùng account riêng theo workload. Tránh dùng tài khoản admin chung cho mọi operator. Nếu driver hỗ trợ, yêu cầu TLS và từ chối kết nối không mã hóa.

### 6.3. Object storage

Dùng HTTPS endpoint, role/workload identity và bucket/container policy giới hạn prefix. Nếu checkpoint và business output dùng chung storage account, cần phân tách quyền và prefix để worker không thể đọc mọi dữ liệu chỉ vì có quyền ghi checkpoint.

### 6.4. Shuffle và internal RPC

Không mặc định network nội bộ luôn tin cậy. Nếu runtime hỗ trợ encrypted shuffle/RPC, cấu hình theo security model của cluster. Nếu không, đặt workload trong network isolation phù hợp và đánh giá rủi ro tại boundary đó.

## 7. Cấu hình TLS cho Java client

Java 17 có thể tạo SSLContext từ truststore riêng rồi truyền vào HttpClient. HttpClient HTTPS kiểm tra danh tính server theo cơ chế endpoint identification mặc định; không tắt hostname verification.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.KeyManagerFactory;
import java.net.http.HttpClient;

public final class TlsClientFactory {
    public static HttpClient create() throws Exception {
        char[] password =
                System.getenv("TRUSTSTORE_PASSWORD").toCharArray();
        Path trustStorePath =
                Path.of(System.getenv("TRUSTSTORE_PATH"));

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try {
            try (InputStream input =
                         Files.newInputStream(trustStorePath)) {
                trustStore.load(input, password);
            }
        } finally {
            Arrays.fill(password, '\0');
        }

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(trustStore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                null,
                trustManagers.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(sslContext)
                .build();
    }
}
```

### 7.1. Cấu hình mTLS

Với mTLS, client cần thêm KeyManager từ keystore chứa private key và client certificate:

```java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream input = Files.newInputStream(clientKeyStorePath)) {
    clientKeyStore.load(input, keyStorePassword);
}

KeyManagerFactory keyManagers =
        KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
keyManagers.init(clientKeyStore, privateKeyPassword);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(
        keyManagers.getKeyManagers(),
        trustManagers.getTrustManagers(),
        new SecureRandom());
```

Đoạn này bổ sung client identity cho SSLContext ở ví dụ trên. Server vẫn phải yêu cầu và xác thực client certificate; client certificate không tự cấp quyền ở tầng ứng dụng.

### 7.2. Quản lý password và file

TRUSTSTORE_PASSWORD, keyStorePassword và privateKeyPassword là secret. Lấy chúng từ secret manager hoặc cơ chế secret injection của nền tảng. Không commit vào repository, Docker image, log hoặc command line có thể bị lưu trong process listing.

Đường dẫn truststore/keystore không phải secret, nhưng file chứa private key phải có quyền đọc giới hạn và vòng đời rotation rõ ràng.

## 8. Encryption at rest

Encryption at rest bảo vệ dữ liệu khi storage media, snapshot hoặc bản sao bị truy cập ngoài quyền dự kiến. Các lớp phổ biến:

- Disk/volume encryption.
- Database transparent data encryption (TDE).
- Object storage server-side encryption.
- Backup encryption.
- Application-level/field-level encryption.

### 8.1. Storage-level encryption

Storage service hoặc nền tảng mã hóa block/object trước khi ghi xuống media. Cách này dễ triển khai rộng và thường ít thay đổi ứng dụng.

Nó hữu ích khi bảo vệ disk bị tháo, snapshot bị lộ hoặc storage media bị truy cập trực tiếp. Tuy nhiên, ứng dụng có quyền đọc object/database vẫn nhận plaintext qua API.

### 8.2. Database encryption

TDE có thể mã hóa data files, log files và backup tùy database. Cần xác minh phạm vi thực tế của engine: export, logical dump, query result, replica hoặc temporary file có thể cần cơ chế riêng.

### 8.3. Object storage encryption

Chọn server-side encryption với key do provider quản lý hoặc customer-managed key theo yêu cầu. Xác minh policy áp dụng cho cả object mới, multipart upload, replica, version và backup.

### 8.4. Application-level encryption

Mã hóa field trước khi gửi tới storage giúp giảm khả năng đọc plaintext bởi storage operator hoặc role chỉ có quyền truy cập object. Đổi lại, ứng dụng phải quản lý key, nonce, schema, query limitations và rotation.

Không phải mọi field đều nên mã hóa ở application layer. Mã hóa field dùng để join/filter có thể ảnh hưởng truy vấn và cần thiết kế tokenization hoặc blind index riêng nếu thật sự cần.

## 9. Bảo vệ state, checkpoint và savepoint

Trong dataflow engine, state và checkpoint có thể chứa dữ liệu nhạy cảm giống payload gốc:

- Keyed state và operator state.
- Source offsets và metadata.
- Window accumulator.
- Pending async request/result.
- Network/in-flight buffer trong một số checkpoint mode.
- Savepoint dùng cho upgrade/migration.

### 9.1. Checkpoint storage

Nếu checkpoint được ghi vào object storage hoặc filesystem phân tán, cần:

- TLS cho kết nối storage.
- Encryption at rest cho object/volume.
- IAM chỉ cho job/worker cần thiết.
- Prefix/bucket riêng theo environment hoặc job.
- Retention và lifecycle policy.
- Audit truy cập và restore.

### 9.2. Savepoint thường có vòng đời dài hơn

Savepoint có thể được giữ để rollback hoặc nâng cấp. Vì vậy chúng dễ tồn tại lâu hơn dữ liệu stream đang hoạt động. Cần phân loại, đặt retention, kiểm soát export và giới hạn người có quyền restore.

### 9.3. State backend

State backend có thể dùng local disk, embedded database hoặc remote storage. Kiểm tra cả file local, incremental state file, compaction output, temporary spill và snapshot. Encryption ở object storage không bảo vệ local spill nếu spill nằm trên volume không mã hóa.

### 9.4. Restore cũng là một trust boundary

Restore từ checkpoint/savepoint không tin cậy có thể đưa dữ liệu giả mạo hoặc state độc hại vào job. Chỉ restore từ location được kiểm soát, xác minh quyền ghi, audit người tạo snapshot và bảo vệ integrity của manifest/object.

## 10. Envelope encryption và quản lý khóa

Một mô hình phổ biến là **envelope encryption**:

1. Tạo Data Encryption Key (DEK) để mã hóa dữ liệu.
2. Dùng Key Encryption Key (KEK) trong KMS/HSM để mã hóa DEK.
3. Lưu ciphertext, nonce/tag và encrypted DEK cùng metadata key version.
4. Khi đọc, workload được cấp quyền yêu cầu KMS unwrap DEK rồi giải mã dữ liệu.

```mermaid
flowchart TB
    P["Plaintext"] --> E["AEAD encrypt with DEK"]
    K["KMS / HSM KEK"] --> W["Wrap DEK"]
    E --> C["Ciphertext + nonce + tag"]
    W --> D["Encrypted DEK"]
    C --> S["Stored object / record"]
    D --> S
    S --> R["Authorized reader"]
    R --> U["KMS unwrap DEK"]
    U --> X["AEAD decrypt"]
    X --> O["Plaintext"]
```

### 10.1. Vì sao tách DEK và KEK?

DEK có thể được dùng cho một object, record hoặc data partition. KEK ở KMS bảo vệ DEK và cho phép rotation/revocation tập trung mà không cần mã hóa lại toàn bộ payload trong mọi trường hợp.

### 10.2. Không lưu key cạnh ciphertext dưới dạng plaintext

Nếu kẻ tấn công lấy được cả ciphertext và plaintext DEK, encryption không còn tác dụng. Chỉ lưu encrypted DEK và metadata cần thiết; quyền unwrap phải được KMS kiểm soát.

### 10.3. KMS và HSM

KMS cung cấp API quản lý key, policy, audit và rotation. HSM có thể giữ key material trong phần cứng chuyên dụng. Chọn theo threat model, compliance, latency, availability và chi phí.

### 10.4. Phân tách quyền

Tách quyền:

- Tạo/rotate key.
- Encrypt/decrypt hoặc wrap/unwrap.
- Quản trị KMS policy.
- Đọc storage.
- Restore checkpoint.

Không nên để cùng một service account vừa quản trị key, vừa có quyền rộng trên mọi dữ liệu và mọi backup.

## 11. Mã hóa dữ liệu ứng dụng bằng AES-GCM

Khi cần application-level encryption, dùng authenticated encryption như AES-GCM. GCM cung cấp confidentiality và authentication tag để phát hiện ciphertext/AAD bị sửa.

Các nguyên tắc:

- Dùng key ngẫu nhiên có entropy phù hợp, thường AES-128 hoặc AES-256 theo policy.
- Dùng nonce 96-bit cho GCM theo cấu hình phổ biến.
- Không bao giờ tái sử dụng cùng nonce với cùng key.
- Dùng authentication tag 128-bit khi có thể.
- Dùng AAD để xác thực metadata không cần mã hóa như tenant ID, record ID hoặc schema version.
- Không tự thiết kế thuật toán mã hóa.

### 11.1. Java 17: encrypt và decrypt AES-GCM

```java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmRecordCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    record EncryptedRecord(byte[] nonce, byte[] ciphertext) {
        EncryptedRecord {
            nonce = nonce.clone();
            ciphertext = ciphertext.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertext() {
            return ciphertext.clone();
        }
    }

    static EncryptedRecord encrypt(
            SecretKey dataKey,
            byte[] plaintext,
            byte[] associatedData) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData);

        byte[] ciphertext = cipher.doFinal(plaintext);
        return new EncryptedRecord(nonce, ciphertext);
    }

    static byte[] decrypt(
            SecretKey dataKey,
            EncryptedRecord encrypted,
            byte[] associatedData) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, encrypted.nonce()));
        cipher.updateAAD(associatedData);
        return cipher.doFinal(encrypted.ciphertext());
    }

    public static void main(String[] args) throws Exception {
        // Demo only: production keys must come from a KMS/HSM.
        javax.crypto.KeyGenerator generator =
                javax.crypto.KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] aad = "tenant-7|record-42|schema-v3"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] plaintext = "sensitive-event"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        EncryptedRecord encrypted = encrypt(key, plaintext, aad);
        byte[] restored = decrypt(key, encrypted, aad);

        if (!Arrays.equals(plaintext, restored)) {
            throw new AssertionError("Decryption mismatch");
        }
        System.out.println("AES-GCM round trip passed");
    }
}
```

### 11.2. Lưu trữ format

Storage cần lưu tối thiểu:

- Algorithm/version.
- Key ID hoặc key version.
- Nonce.
- Ciphertext kèm authentication tag.
- AAD fields hoặc thông tin để tái tạo AAD.
- Schema/encoding version.

Không lưu plaintext DEK. Cipher.doFinal trong GCM trả ciphertext kèm authentication tag ở cuối theo provider Java; format lưu trữ phải được thống nhất giữa writer và reader.

### 11.3. Nonce uniqueness

Nonce GCM phải duy nhất với cùng key. Random 96-bit nonce thường được dùng cho volume phù hợp, nhưng hệ thống phát sinh số lượng cực lớn cần quản lý collision probability và giới hạn sử dụng theo khuyến nghị của thuật toán/provider. Có thể dùng counter/nonce allocation có tính duy nhất nếu bảo đảm không lặp khi restart/restore.

Không tái sử dụng nonce chỉ vì record ID giống nhau. Retry cần quyết định rõ: mã hóa lại bằng nonce mới hay giữ nguyên ciphertext đã tạo; tuyệt đối không dùng cùng nonce với plaintext khác dưới cùng key.

### 11.4. Authentication failure

Nếu tag hoặc AAD không khớp, decrypt phải thất bại. Không trả plaintext một phần và không bỏ qua lỗi tag. Xử lý như integrity/security failure, ghi audit metadata tối thiểu và tránh log ciphertext/secret không cần thiết.

## 12. Key rotation và credential rotation

Rotation có hai nhóm khác nhau:

- **Key rotation:** thay KEK/DEK hoặc key version dùng mã hóa dữ liệu.
- **Credential/certificate rotation:** thay password, token, client certificate hoặc private key dùng xác thực.

### 12.1. Rotate KEK

Với envelope encryption, có thể rewrap encrypted DEK bằng KEK mới mà không giải mã và mã hóa lại toàn bộ payload, nếu KMS hỗ trợ và policy cho phép.

### 12.2. Rotate DEK

Đổi DEK có thể yêu cầu mã hóa lại payload. Thiết kế format cần lưu key ID/version để reader biết key nào dùng cho từng object/record.

### 12.3. Rotation không phải revoke tức thì

Nếu key cũ vẫn được phép decrypt, dữ liệu cũ vẫn có thể đọc. Khi cần thu hồi, phải đánh giá backup, replica, snapshot và workload đang cache key. Xóa key quá sớm có thể làm mất khả năng phục hồi hợp lệ.

### 12.4. Rotation không gián đoạn

Một quy trình thường dùng:

1. Cấp key/certificate mới.
2. Cho reader tin cả phiên bản cũ và mới trong giai đoạn chuyển tiếp.
3. Chuyển writer sang phiên bản mới.
4. Xác minh traffic mới không còn dùng phiên bản cũ.
5. Rewrap/re-encrypt dữ liệu cần thiết.
6. Thu hồi key/certificate cũ theo retention và recovery policy.

## 13. Access control và least privilege

Mã hóa cần đi cùng quyền truy cập. Mỗi component chỉ nên có quyền tối thiểu để hoàn thành nhiệm vụ.

| Component | Quyền nên có |
| --- | --- |
| Producer | Ghi đúng topic/stream cần thiết. |
| Consumer | Đọc topic và group được giao. |
| Processing worker | Đọc input, ghi output, truy cập state/checkpoint của job. |
| Sink writer | Ghi đúng table/bucket/prefix. |
| KMS client | Encrypt/decrypt hoặc wrap/unwrap key được chỉ định. |
| Operator/administrator | Quyền quản trị có audit và thời hạn phù hợp. |

### 13.1. Tách service account

Không dùng một credential chung cho producer, consumer, sink và operator admin. Tách identity giúp thu hẹp blast radius và truy vết hành động.

### 13.2. Tenant isolation

Với multi-tenant pipeline, xác định tenant boundary ở:

- Topic/stream hoặc namespace.
- Key/partition.
- State namespace.
- Storage prefix/table.
- KMS key hoặc encryption context.
- Logs/traces và query access.

Chỉ lọc tenant ID trong application code là chưa đủ nếu storage role vẫn đọc được toàn bộ bucket.

### 13.3. Audit

Ghi nhận ai đã:

- Đọc/ghi dữ liệu nhạy cảm.
- Tạo hoặc rotate key.
- Decrypt/unwrap DEK.
- Export hoặc restore checkpoint.
- Thay đổi ACL/policy.
- Xóa backup hoặc thay đổi retention.

Audit log cần được bảo vệ khỏi sửa/xóa trái phép và có retention phù hợp.

## 14. Secrets và credential management

Secrets bao gồm password, API token, SASL secret, database credential, private key và KMS credential.

Thực hành:

- Dùng secret manager hoặc workload identity.
- Inject secret khi runtime khởi chạy.
- Không hardcode trong source, YAML commit hoặc container image.
- Không truyền secret qua command-line argument nếu process listing/log có thể lộ.
- Không in environment variables vào debug log.
- Hạn chế quyền đọc secret theo workload.
- Rotate và revoke khi nghi ngờ bị lộ.
- Dùng short-lived credential khi nền tảng hỗ trợ.

### 14.1. Secret trong checkpoint/config snapshot

Không serialize credential vào operator state hoặc checkpoint. State nên giữ reference/identity cần thiết; credential được cấp lại qua secret manager khi task khởi động hoặc phục hồi.

### 14.2. Secret trong exception và support bundle

HTTP client, database driver hoặc connector có thể đưa URL/query/header vào exception. Trước khi log hoặc đính kèm support bundle, hãy redact token, password và thông tin nhạy cảm.

## 15. Bảo vệ log, trace, DLQ và temporary data

Các hệ thống phụ trợ thường bị quên khi thiết kế encryption:

- Application log và audit log.
- Distributed trace và span attributes.
- Dead-letter queue (DLQ).
- Retry topic và replay topic.
- Local spill file và temporary directory.
- Heap dump, thread dump và crash dump.
- Export CSV/Parquet và notebook/debug snapshot.

### 15.1. Không log plaintext theo mặc định

Log event ID, operator ID, error class và reason code thường đủ cho vận hành. Nếu cần payload sample, mask field nhạy cảm và giới hạn quyền truy cập.

### 15.2. DLQ vẫn là dữ liệu production

Record lỗi thường chứa nguyên payload và có thể tồn tại lâu hơn stream chính. Áp dụng encryption, ACL, retention và deletion policy tương tự dữ liệu gốc.

### 15.3. Temporary file

Kiểm tra spill directory, local RocksDB/state files, temp serialization file và disk cache. Nếu dữ liệu nhạy cảm được ghi ra local disk, volume cần encryption và quyền filesystem giới hạn.

### 15.4. Trace attributes

Không đưa password, token, email hoặc payload nhạy cảm vào span attribute. Sampling không phải biện pháp bảo mật; trace không được sample vẫn phải tuân theo access/retention policy.

## 16. Retention, deletion và backup lifecycle

Encryption at rest không thay thế retention. Dữ liệu được mã hóa nhưng giữ vô thời hạn vẫn tạo rủi ro.

Một lifecycle policy nên bao gồm:

1. Retention của stream/topic.
2. Retention của state/checkpoint/savepoint.
3. Retention của sink/database/object.
4. Retention của log/trace/DLQ.
5. Backup/replica lifecycle.
6. Deletion request và xác minh hoàn tất.
7. Key retention và key destruction.

### 16.1. Xóa dữ liệu trong hệ thống phân tán

Một record có thể tồn tại trong nhiều bản sao: primary store, replica, backup, checkpoint, DLQ, log và export. Deletion workflow phải xác định từng nơi, thời điểm hết retention và bằng chứng xóa.

### 16.2. Crypto-shredding

Crypto-shredding xóa hoặc vô hiệu hóa key cần thiết để giải mã dữ liệu. Cách này chỉ có hiệu quả nếu key không còn bản sao plaintext, backup key hoặc cache có thể dùng lại. Nó không tự xóa metadata, ciphertext hay các bản plaintext đã export.

### 16.3. Backup restore

Backup phải được mã hóa và quyền restore phải giới hạn. Khi restore backup cũ, kiểm tra key còn khả dụng, policy mới, schema compatibility và việc dữ liệu đã bị yêu cầu xóa sau thời điểm backup hay chưa.

## 17. Bảo mật serialization và schema

TLS bảo vệ đường truyền nhưng không làm payload an toàn nếu parser/deserializer xử lý input không tin cậy sai cách.

Các kiểm soát cần có:

- Schema validation tại ingress.
- Giới hạn kích thước message/field.
- Allowlist type và format.
- Tránh native deserialization không an toàn.
- Versioning và compatibility policy.
- Kiểm tra tenant/authorization trước khi xử lý.
- Không tin metadata do producer tự khai báo nếu chưa xác thực.

### 17.1. Integrity của message

TLS bảo vệ message trên một kết nối. Nếu message được lưu rồi chuyển qua nhiều hệ thống, có thể cần chữ ký/MAC ở mức message để xác minh nguồn gốc end-to-end, tùy threat model.

### 17.2. Replay protection

TLS không ngăn một client hợp lệ gửi lại cùng message. Dùng event ID, nonce nghiệp vụ, timestamp/expiry và idempotency policy để phát hiện replay ở application layer.

### 17.3. Schema registry

Schema registry cần TLS, authentication và authorization. Registry metadata có thể tiết lộ tên topic/table hoặc cấu trúc nội bộ nên cần kiểm soát quyền đọc.

## 18. Network policy và segmentation

Phân đoạn network giảm khả năng attacker di chuyển ngang giữa các thành phần.

Ví dụ policy:

- Producer chỉ kết nối broker listener cần thiết.
- Worker chỉ gọi source, sink, KMS và observability endpoint đã khai báo.
- Database không nhận kết nối trực tiếp từ mọi subnet.
- Admin endpoint nằm trong management network.
- Checkpoint storage chỉ nhận identity từ job/cluster được phép.

Network segmentation không thay thế TLS. Một workload bị xâm nhập bên trong subnet vẫn có thể nghe lén hoặc giả mạo nếu traffic không được bảo vệ.

### 18.1. Egress control

Giới hạn outbound traffic giúp ngăn worker bị chiếm quyền gửi dữ liệu tới endpoint ngoài dự kiến. Cần allowlist destination, DNS policy và audit egress theo yêu cầu.

### 18.2. Private endpoint

Private endpoint giảm exposure ra public internet nhưng vẫn cần authentication, authorization và TLS. Private network không phải bằng chứng danh tính server.

## 19. Quan sát tình trạng bảo mật

Các metric và audit signal hữu ích:

| Nhóm | Tín hiệu |
| --- | --- |
| TLS | Handshake failure, certificate expiry, protocol/cipher negotiated. |
| Authentication | Login failure, rejected client certificate, token expiry. |
| Authorization | ACL deny, access denied, unexpected role usage. |
| KMS | Encrypt/decrypt/unwrap count, denied request, latency, key version. |
| Storage | Unencrypted object detection, public access, policy drift. |
| Data handling | DLQ volume, export activity, retention/deletion backlog. |
| Secrets | Rotation age, secret access, unexpected retrieval. |

Không dùng secret hoặc raw customer identifier làm metric label. Alert cần chỉ ra component, environment, identity và error class đủ để điều tra mà không lộ dữ liệu.

### 19.1. Certificate expiry alert

Theo dõi thời gian còn lại của server/client certificate và cảnh báo trước khi hết hạn đủ lâu để xử lý rotation. Handshake failure đột ngột có thể làm toàn pipeline ngừng đọc/ghi.

### 19.2. KMS availability

Nếu mỗi record đều cần gọi KMS, KMS latency/availability có thể trở thành bottleneck. Có thể cache DEK đã unwrap trong phạm vi an toàn, nhưng phải giới hạn TTL, memory exposure và quyền process.

### 19.3. Detect configuration drift

Định kỳ kiểm tra bucket public access, storage encryption, ACL, TLS minimum version và secret rotation. Không chỉ kiểm tra lúc deploy lần đầu.

## 20. Kiểm thử bảo mật

Kiểm thử cả cấu hình hợp lệ và trường hợp phải bị từ chối:

| Test | Kết quả mong đợi |
| --- | --- |
| Server certificate hợp lệ và hostname đúng | TLS handshake thành công. |
| Certificate không được trust | Kết nối thất bại. |
| Hostname không khớp SAN | Kết nối thất bại. |
| Client certificate thiếu khi mTLS bắt buộc | Server từ chối. |
| Client đã xác thực nhưng không có ACL | Operation bị từ chối. |
| Storage object không có encryption policy | CI/policy check phát hiện. |
| Ciphertext/AAD bị sửa | AEAD decrypt thất bại. |
| KMS identity không được unwrap | KMS từ chối. |
| Secret hết hạn/đã rotate | Workload lấy credential mới theo quy trình. |
| Restore từ backup | Chỉ identity được phép mới restore được. |
| Log có payload nhạy cảm | Privacy test phát hiện và chặn. |

### 20.1. Test rotation

Thử rotate certificate/key trong môi trường staging:

- Writer chuyển sang key mới.
- Reader vẫn đọc được dữ liệu cũ theo policy.
- Không có plaintext fallback.
- Certificate cũ bị thu hồi đúng lúc.
- Backup/savepoint cần thiết vẫn restore được.

### 20.2. Test failure mode

Giả lập KMS unavailable, truststore hết hạn, broker ACL deny hoặc storage timeout. Xác minh pipeline fail closed đối với thao tác nhạy cảm, không log secret và phục hồi sau khi dependency hoạt động lại.

### 20.3. Kiểm tra cả đường phụ

Test không chỉ source -> sink chính. Kiểm tra DLQ, retry topic, checkpoint, savepoint, backup, log và support bundle.

## 21. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng TLS nhưng tắt hostname verification | Có thể kết nối nhầm endpoint giả mạo. | Bật certificate và hostname validation. |
| Dùng trust-all certificate | Mất xác thực server. | Dùng truststore/CA đúng. |
| Chỉ mã hóa client-broker | Các hop sau có thể truyền plaintext. | Lập inventory và bảo vệ từng hop. |
| Coi private network là đủ | Workload nội bộ bị xâm nhập vẫn có thể nghe lén. | Kết hợp TLS/mTLS và segmentation. |
| Dùng một credential cho mọi job | Blast radius lớn, khó audit. | Tách workload identity và ACL. |
| Commit key/password trong config | Secret có thể bị lộ qua repository/image. | Secret manager/workload identity. |
| Chỉ mã hóa database chính | Checkpoint, DLQ, backup hoặc log vẫn lộ. | Bao phủ toàn bộ storage lifecycle. |
| Dùng chung KMS key không giới hạn | Một identity có thể giải mã quá nhiều tenant. | Key policy và encryption context theo scope. |
| Reuse nonce AES-GCM | Làm suy yếu confidentiality/integrity nghiêm trọng. | Đảm bảo nonce uniqueness theo key. |
| Bỏ qua authentication tag failure | Có thể chấp nhận ciphertext bị sửa. | Fail closed khi xác thực thất bại. |
| Rotate key nhưng xóa key cũ quá sớm | Không restore được backup hợp lệ. | Lập kế hoạch migration/retention trước revoke. |
| Log plaintext hoặc token | Rò rỉ dữ liệu qua observability. | Structured logging, masking và redaction. |
| Không mã hóa DLQ/temp spill | Dữ liệu lỗi bị bảo vệ yếu hơn dữ liệu chính. | Áp dụng cùng classification và storage policy. |
| Cho rằng checkpoint exactly-once là encryption | Checkpoint có thể vẫn đọc được trái phép. | Bảo vệ confidentiality, integrity và access riêng. |

## 22. Quy trình thiết kế bảo vệ dữ liệu end-to-end

### Bước 1 — Vẽ data flow và trust boundary

Liệt kê source, broker, worker, shuffle, state, checkpoint, sink, log, DLQ và backup. Ghi rõ network/storage boundary.

### Bước 2 — Phân loại dữ liệu

Đánh dấu field public, internal, confidential và restricted. Xác định dữ liệu nào thực sự cần đi qua mỗi operator.

### Bước 3 — Bảo vệ network

Chọn TLS/mTLS, truststore, hostname validation, client identity, broker/database ACL và network segmentation.

### Bước 4 — Bảo vệ storage

Bật encryption cho database, object storage, disk, state backend, checkpoint/savepoint, backup, DLQ và temporary spill.

### Bước 5 — Thiết kế key management

Chọn KMS/HSM, envelope encryption, key scope, key version, rotation, audit và recovery policy.

### Bước 6 — Phân quyền workload

Tạo identity riêng cho producer, consumer, processor, sink và KMS. Áp dụng least privilege và tenant isolation.

### Bước 7 — Quản lý secret

Inject secret an toàn, tránh hardcode/log, dùng short-lived credentials và lập quy trình rotation/revoke.

### Bước 8 — Quản lý vòng đời dữ liệu

Đặt retention cho topic, state, checkpoint, savepoint, backup, log và DLQ. Xác định deletion evidence và key destruction policy.

### Bước 9 — Kiểm thử negative path

Thử certificate sai, ACL deny, KMS deny, tampered ciphertext, expired secret và restore trái phép.

### Bước 10 — Giám sát liên tục

Theo dõi certificate expiry, key usage, policy drift, access denied, unencrypted storage và deletion backlog.

## 23. Bài tập tự đánh giá

**Bài A — Data in transit.** Vì sao TLS ở producer -> broker chưa đủ cho pipeline nhiều worker?

**Gợi ý:** Các hop broker -> worker, worker -> worker, worker -> sink và control plane có thể vẫn chưa được mã hóa/xác thực.

**Bài B — mTLS.** mTLS bổ sung điều gì so với TLS server-authentication thông thường?

**Gợi ý:** Client cũng trình certificate để server xác thực danh tính workload; authorization/ACL vẫn cần riêng.

**Bài C — Encryption at rest.** Checkpoint có cần được mã hóa như database không?

**Gợi ý:** Có nếu checkpoint chứa payload/state nhạy cảm; cần storage encryption, IAM, retention và restore control.

**Bài D — Envelope encryption.** DEK và KEK có vai trò gì?

**Gợi ý:** DEK mã hóa dữ liệu; KEK trong KMS/HSM bảo vệ DEK.

**Bài E — AES-GCM.** Vì sao không được tái sử dụng nonce với cùng key?

**Gợi ý:** Nonce reuse làm suy yếu các bảo đảm bảo mật của GCM và có thể làm lộ thông tin/cho phép giả mạo.

**Bài F — Key rotation.** Vì sao không thể xóa key cũ ngay sau khi writer chuyển sang key mới?

**Gợi ý:** Dữ liệu cũ, backup và savepoint có thể vẫn cần key cũ để decrypt/restore.

**Bài G — Least privilege.** Vì sao producer và sink writer nên dùng identity khác nhau?

**Gợi ý:** Giới hạn blast radius và cho phép ACL/audit theo đúng nhiệm vụ.

**Bài H — Observability.** Vì sao không nên log token hoặc payload nhạy cảm dù log backend đã mã hóa?

**Gợi ý:** Người có quyền đọc log vẫn có thể thấy plaintext; encryption at rest không thay thế data minimization và access control.

## 24. Ghi nhớ

**Bảo vệ dữ liệu trong dataflow phải bao phủ cả network hop lẫn mọi nơi dữ liệu được lưu hoặc sao chép.** TLS/mTLS bảo vệ kênh truyền và danh tính endpoint; encryption at rest bảo vệ storage; KMS/envelope encryption quản lý key; ACL, workload identity và least privilege giới hạn ai được đọc/ghi/giải mã.

Đừng bỏ quên state, checkpoint, savepoint, DLQ, temporary spill, log và backup. Quản lý nonce, key rotation, certificate lifecycle, retention và restore như các phần của cùng một vòng đời dữ liệu. Cuối cùng, kiểm thử cả trường hợp bị từ chối và theo dõi cấu hình liên tục để phát hiện đường truyền hoặc bản lưu chưa được bảo vệ.
