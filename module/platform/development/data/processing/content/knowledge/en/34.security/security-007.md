# Mã hóa đường truyền và dữ liệu được lưu khi cần

Một pipeline có thể đọc thông tin khách hàng từ API, chuẩn hóa bản ghi bằng Java Stream API, join với bảng đơn hàng, tổng hợp doanh thu rồi ghi kết quả vào cơ sở dữ liệu hoặc object storage. Dữ liệu đi qua nhiều thành phần: nguồn, mạng, bộ nhớ tiến trình, hàng đợi, vùng tạm, checkpoint và đích lưu trữ. Nếu chứa thông tin nhạy cảm, mỗi điểm truyền hoặc lưu lại có thể tạo ra nguy cơ lộ dữ liệu.

**Mã hóa đường truyền (encryption in transit)** giúp bảo vệ dữ liệu khi di chuyển giữa các thành phần. **Mã hóa dữ liệu lưu trữ (encryption at rest)** giúp hạn chế khả năng đọc dữ liệu từ bản sao lưu, thiết bị lưu trữ hoặc những điểm truy cập tầng lưu trữ không được phép. Tuy nhiên, mã hóa không thay thế kiểm soát truy cập, xác thực, phân quyền, kiểm tra tính đúng của phép biến đổi hay quản lý vòng đời dữ liệu.

Trong mô-đun **DATA_PROCESSING**, nơi người học thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp bằng Java Collections và Stream API, đồng thời tìm hiểu batch, streaming, xử lý phân tán và kiểm chứng kết quả, nhiệm vụ là **chọn đúng ranh giới cần bảo vệ** và tích hợp mã hóa mà không làm sai kết quả nghiệp vụ.

Bài học thuộc chương **Bảo mật**, tập trung vào nguyên tắc **mã hóa khi cần theo mức độ nhạy cảm, rủi ro và hợp đồng dữ liệu**. “Khi cần” là quyết định có căn cứ: tránh lưu hoặc truyền dữ liệu nhạy cảm không cần thiết, và không tự phát triển một thuật toán mật mã thay vì dùng thư viện, giao thức và dịch vụ quản lý khóa đáng tin cậy.

## 1. Bắt đầu từ dữ liệu và mô hình đe dọa

Trước khi chọn thuật toán, cần biết **dữ liệu nào cần bảo vệ, ai được phép đọc và dữ liệu đi qua đâu**.

Ví dụ một pipeline xử lý đơn hàng:

| Loại dữ liệu | Ví dụ | Rủi ro nếu lộ hoặc bị sửa | Hướng bảo vệ |
| --- | --- | --- | --- |
| Thông tin công khai | Mã danh mục sản phẩm công khai. | Thường thấp hơn nhưng vẫn có rủi ro bị sửa dữ liệu. | TLS cho kết nối, phân quyền ghi và kiểm tra tính toàn vẹn; mã hóa lưu trữ theo chuẩn hệ thống. |
| Thông tin cá nhân | Họ tên, địa chỉ, email, số điện thoại. | Vi phạm quyền riêng tư, truy cập ngoài mục đích. | TLS, quyền truy cập tối thiểu, mã hóa lưu trữ; cân nhắc mã hóa trường khi phạm vi rủi ro yêu cầu. |
| Thông tin giao dịch | Giá, doanh thu, hợp đồng, định danh khách hàng. | Tiết lộ thông tin kinh doanh, thay đổi báo cáo. | TLS, phân quyền, mã hóa lưu trữ, kiểm toán thao tác và đối soát kết quả. |
| Bí mật truy cập | Mật khẩu dịch vụ, API token, khóa riêng, khóa mã hóa. | Có thể dẫn tới xâm nhập nhiều thành phần. | Secret manager/KMS/HSM, quyền tối thiểu, rotation; không đưa vào dữ liệu mẫu hay log. |
| Dữ liệu kiểm thử hoặc log | Bản ghi bị lỗi, dead-letter queue, stack trace. | Vô tình sao chép dữ liệu nhạy cảm tới nơi ít được bảo vệ. | Mask/redact, hạn chế lưu, mã hóa và phân quyền tương ứng với dữ liệu gốc. |

Một mô hình đe dọa tối thiểu cần trả lời:

1. **Tài sản nào cần bảo vệ?** Payload gốc, kết quả tổng hợp, định danh, khóa mã hóa hay thông tin kết nối?
2. **Ai có quyền hợp lệ?** Service ingest, worker chuẩn hóa, bộ phận phân tích, operator hay ứng dụng đích?
3. **Ranh giới tin cậy nằm ở đâu?** Internet, mạng nội bộ, namespace Kubernetes, broker, tài khoản lưu trữ, máy vận hành.
4. **Rủi ro chính là gì?** Nghe lén, giả mạo endpoint, truy cập bản sao lưu, đọc snapshot/volume, người có quyền DB quá rộng hoặc lộ dữ liệu trong log.
5. **Kết quả cần bảo đảm ra sao?** Bảo mật nội dung, tính toàn vẹn, xác thực nguồn, khả năng truy vết và khả năng khôi phục.
6. **Yêu cầu nào đã được thống nhất?** Phân loại dữ liệu, chính sách tổ chức, thời hạn lưu, yêu cầu khách hàng, pháp lý hoặc quy định áp dụng.

**Không nên giải quyết mọi rủi ro chỉ bằng mã hóa.** Nếu ứng dụng đã giải mã rồi trả toàn bộ dữ liệu cho một tài khoản không được phép, TLS và mã hóa ổ đĩa vẫn không ngăn được việc lộ dữ liệu qua chính ứng dụng.

## 2. Mã hóa khi truyền: TLS bảo vệ kết nối

**TLS (Transport Layer Security)** là giao thức bảo vệ kênh truyền giữa hai đầu kết nối. Khi được cấu hình và kiểm tra chứng chỉ đúng cách, TLS cung cấp tính bí mật, toàn vẹn và cơ chế xác thực cho kết nối.

Một pipeline có thể có nhiều kết nối độc lập:

```mermaid
flowchart LR
    API[API nguồn] -->|HTTPS/TLS| I[Ingest service]
    I -->|TLS| K[(Message broker)]
    K -->|TLS| P[Processing workers]
    P -->|TLS| DB[(Database)]
    P -->|HTTPS/TLS| O[(Object storage)]
```

**Mỗi mũi tên là một ranh giới cần đánh giá.** Nếu HTTPS được kết thúc tại load balancer rồi payload đi tiếp qua kết nối HTTP nội bộ, mã hóa của chặng đầu **không tự bảo vệ** chặng sau. Mức tin cậy và chính sách của từng đoạn mạng phải được xác định rõ.

### TLS hỗ trợ điều gì?

- **Bảo mật nội dung:** người chỉ quan sát lưu lượng mạng khó đọc được nội dung ứng dụng gửi qua kênh được mã hóa.
- **Toàn vẹn khi truyền:** cơ chế xác thực bản ghi của TLS giúp phát hiện dữ liệu bị thay đổi trên đường truyền.
- **Xác thực endpoint:** client kiểm tra chứng chỉ và danh tính tên máy chủ của server; tùy cấu hình server có thể xác thực client.
- **Quản lý phiên:** handshake thiết lập các khóa phiên dùng để bảo vệ luồng dữ liệu.

TLS không giải quyết mọi vấn đề: endpoint hợp lệ nhưng bị xâm nhập vẫn có thể đọc plaintext; metadata mạng, địa chỉ IP hoặc một số thông tin về kết nối có thể vẫn bị quan sát; TLS không tự cấp quyền cho một người dùng thực hiện lệnh UPDATE hay xuất dữ liệu.

### Kiểm tra cấu hình TLS trong pipeline

| Điểm nối | Cách bảo vệ thường dùng | Cần xác minh |
| --- | --- | --- |
| Client → HTTP API | HTTPS/TLS | Chứng chỉ hợp lệ, hostname khớp, chính sách redirect, timeout, cấu hình TLS của proxy/load balancer. |
| Worker → PostgreSQL/MySQL hoặc DB khác | TLS theo driver/DB | Tùy chọn **xác thực CA và hostname**, không chỉ bật mã hóa đường truyền mà bỏ xác minh server. |
| Producer/consumer → Kafka | TLS, có thể kết hợp SASL hoặc mTLS | Broker/advertised listener, truststore, cơ chế xác thực client, các kết nối tới mọi broker liên quan. |
| Worker → object storage | HTTPS/TLS | Endpoint thật, certificate validation, thông tin đăng nhập ngắn hạn, quyền bucket/object. |
| Service → service (REST/gRPC) | TLS hoặc mTLS khi thích hợp | Từng hop, certificate rotation, service identity, chính sách phân quyền phía nhận. |
| Worker → cache/search/queue | TLS nếu có hỗ trợ | Không mặc định kết nối nội bộ đã được mã hóa; kiểm tra cài đặt cụ thể của sản phẩm. |

Với ứng dụng mới, ưu tiên cấu hình giao thức và cipher suite hiện đại như **TLS 1.3**, đồng thời dùng **TLS 1.2** khi cần tương thích và được cấu hình an toàn. Không bật lại những giao thức cũ đã lỗi thời để sửa nhanh một lỗi kết nối.

**Không tắt kiểm tra chứng chỉ hoặc hostname** bằng trust-all manager, chế độ “insecure” hoặc tùy chọn bỏ xác minh chỉ để qua test. Làm vậy khiến client dễ chấp nhận một server giả mạo, vô hiệu hóa phần lớn lợi ích xác thực của TLS.

## 3. Xác thực phía server, mTLS và phân quyền là ba việc khác nhau

Với HTTPS thường dùng, **client xác thực server** bằng chứng chỉ. Còn **mutual TLS (mTLS)** yêu cầu cả hai phía dùng chứng chỉ để xác thực danh tính kết nối.

Ví dụ: service A cần gửi những sự kiện đơn hàng đã được chuẩn hóa tới service B.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Service B
    A->>B: Kết nối TLS, kiểm tra danh tính server B
    B-->>A: Chứng chỉ server hợp lệ
    Note over A,B: Nếu dùng mTLS, B yêu cầu chứng chỉ client A
    A->>B: Chứng chỉ client A (mTLS)
    B-->>A: Xác thực danh tính kết nối A
    A->>B: Gửi dữ liệu qua kênh mã hóa
    Note over B: Quyết định quyền gọi API, tenant và dataset là bước riêng
```

mTLS có thể phù hợp khi các workload chạy trong môi trường phân tán với yêu cầu xác định danh tính từng dịch vụ. Tuy nhiên, **xác thực được một workload không đồng nghĩa workload đó được quyền đọc mọi bảng**. Service B vẫn phải kiểm tra authorization: endpoint nào, hành động nào, tenant nào và phạm vi dữ liệu nào được phép.

Cần quản lý vòng đời chứng chỉ:

- Cấp phát từ PKI/CA đáng tin cậy và định danh đúng workload hoặc hostname.
- Lưu và bảo vệ private key; không đưa khóa riêng vào Git hoặc container image công khai.
- Gia hạn/luân chuyển chứng chỉ trước khi hết hạn, thử đường đi khi certificate rotation diễn ra.
- Có quy trình thu hồi quyền và chặn chứng chỉ không còn hợp lệ.
- Giám sát lỗi handshake, hết hạn chứng chỉ và sai trust chain mà không log bí mật.

Chứng chỉ mTLS là một hình thức **danh tính máy/dịch vụ**; dữ liệu nghiệp vụ vẫn cần ràng buộc quyền theo người dùng và chức năng khi cần.

## 4. Java 17: sử dụng kết nối HTTPS với xác minh mặc định

Để gọi một API xử lý dữ liệu qua HTTPS, Java 17 có `java.net.http.HttpClient`. Đoạn mã sau minh họa cách cấu hình timeout và dùng HTTPS mà **không tắt** cơ chế kiểm tra chứng chỉ mặc định:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class SecureHttpClientExample {
    public static HttpRequest buildRequest(String endpoint) {
        URI uri = URI.create(endpoint);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS is required");
        }

        return HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
    }

    public static HttpClient newClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
```

Đây là ví dụ cấu hình client; ứng dụng còn cần gửi request, xử lý status code, số lần retry, xác thực API và kiểm soát dữ liệu trả về. Việc dùng scheme `https` là một bước cần thiết nhưng chưa đủ: ở môi trường thật vẫn phải kiểm tra truststore/CA, hostname, reverse proxy và proxy nội bộ có kết thúc TLS ở đâu.

Với JDBC, Kafka và các connector khác, không nên sao chép một tham số SSL từ sản phẩm này sang sản phẩm khác. Tùy chọn xác thực hostname, CA, mutual authentication và truststore **phụ thuộc driver, phiên bản và nhà cung cấp**. Một connection string chứa chữ `ssl` không tự chứng minh endpoint đang được xác minh đúng.

### Test kết nối và xử lý lỗi an toàn

Thử các trường hợp sau trong môi trường kiểm thử phù hợp:

1. Chứng chỉ server hợp lệ với hostname đúng → kết nối thành công.
2. Chứng chỉ hết hạn hoặc CA không tin cậy → client từ chối.
3. Hostname không khớp chứng chỉ → client từ chối.
4. Service yêu cầu mTLS nhưng client không có chứng chỉ hợp lệ → handshake/xác thực thất bại.
5. Chứng chỉ được luân chuyển → kết nối mới hoạt động sau khi trust chain được cập nhật đúng.
6. Mạng lỗi giữa chừng → retry có giới hạn, không vô tình ghi dữ liệu trùng ở hệ thống đích.

**Không nên** dùng test ép client chấp nhận chứng chỉ bất kỳ làm điều kiện để production hoạt động.

## 5. Mã hóa dữ liệu lưu trữ: chọn đúng tầng bảo vệ

Mã hóa *at rest* có thể được thực hiện ở tầng đĩa, dịch vụ lưu trữ, cơ sở dữ liệu, ứng dụng hoặc từng trường dữ liệu. Mỗi tầng ngăn một nhóm rủi ro khác nhau.

| Tầng mã hóa | Ví dụ | Bảo vệ chủ yếu trước | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Disk/volume encryption** | Mã hóa volume VM, ổ đĩa hoặc lớp lưu trữ. | Mất thiết bị, truy cập bản sao raw của volume. | Khi hệ thống đã mount và ứng dụng có quyền đọc, dữ liệu được giải mã bình thường. |
| **Database/storage encryption** | TDE hoặc mã hóa do DB/object storage cung cấp. | Truy cập dữ liệu ở tầng storage, snapshot/backup theo phạm vi cấu hình. | Người có quyền SELECT hợp lệ có thể vẫn thấy plaintext. |
| **Object-level encryption** | Mã hóa object phía storage hoặc phía client. | Bản sao object, việc truy cập trực tiếp tầng lưu trữ theo mô hình quản lý khóa. | Cần hiểu ai có quyền giải mã và endpoint nào trả plaintext. |
| **Application/field-level encryption** | Mã hóa riêng `customerEmail` trước khi INSERT. | Giảm khả năng đọc plaintext từ DB cho những bên không có quyền tới khóa ứng dụng. | Khó tìm kiếm, join, phân tích, xoay khóa; ứng dụng được cấp khóa vẫn thấy plaintext. |
| **Backup/checkpoint encryption** | Backup DB, Kafka storage, checkpoint Flink, file spill tạm. | Tệp/bản sao thường nằm ngoài đường dữ liệu chính. | Phải quản lý khóa khôi phục và bao phủ mọi bản sao liên quan. |

Một dataset **có thể cần nhiều tầng**. Ví dụ, DB bật mã hóa storage và kết nối JDBC dùng TLS; riêng trường số định danh nhạy cảm được mã hóa ở tầng ứng dụng vì nhóm vận hành DB không được phép đọc nội dung trường.

### Không bỏ qua dữ liệu tạm và bản sao

Trong pipeline dữ liệu, dữ liệu “lưu khi cần” không chỉ là bảng kết quả cuối:

- Tệp CSV tải về, vùng staging, cache trên đĩa và thư mục tạm.
- File sort/spill khi xử lý dữ liệu lớn, dữ liệu shuffle trên cụm phân tán.
- Checkpoint/savepoint và snapshot trạng thái xử lý streaming.
- Dead-letter queue, quarantine và bản ghi lỗi được lưu để thử lại.
- Backup, snapshot của DB/object storage, bản sao phục vụ disaster recovery.
- Log ứng dụng, tracing attributes, báo cáo kiểm thử và bản dump chẩn đoán.

Mã hóa ổ đĩa cho máy phát triển **không đảm bảo** object được tải sang bucket khác vẫn được bảo vệ. Cần vẽ đường đi dữ liệu và kiểm tra chính sách cho từng địa điểm lưu.

## 6. Chọn mức bảo vệ theo mục đích xử lý

Giả sử một pipeline xử lý đơn hàng có các trường: `orderId`, `customerId`, `email`, `amount` và `productCategory`.

| Trường hoặc dữ liệu | Có cần tính toán trực tiếp không? | Chiến lược có thể phù hợp |
| --- | --- | --- |
| `orderId` | Dùng join, deduplication và lineage. | TLS + mã hóa lưu trữ; phân quyền. Nếu mã hóa cấp trường, phải tính cách tra cứu và idempotency. |
| `customerId` | Dùng group-by, join và phân vùng. | TLS + storage encryption; cân nhắc token/pseudonym ổn định có quản lý khi giảm mức tiết lộ. |
| `email` | Chỉ cần ở bước gửi thông báo, ít dùng trong aggregate. | Giới hạn lưu, field-level encryption và chỉ giải mã ở service được quyền dùng. |
| `amount` | Cần cộng/tổng hợp trước khi ghi kết quả. | TLS + storage encryption cho các bước xử lý; hạn chế quyền xem chi tiết. Mã hóa cấp trường chỉ khi quy trình xử lý được thiết kế phù hợp. |
| `productCategory` | Dùng trong phân tích và thống kê. | TLS + at-rest theo chính sách; kiểm soát quyền và dữ liệu kết hợp có thể vẫn tiết lộ thông tin. |

**Không tự áp đặt rằng mọi trường đều phải được mã hóa cấp ứng dụng.** Mã hóa ngẫu nhiên bằng thuật toán phù hợp làm hai giá trị plaintext bằng nhau tạo ra ciphertext khác nhau, nên phép join hay group-by trực tiếp trên ciphertext thường **không còn đúng**. Mặt khác, để plaintext ở khắp nơi chỉ vì “dễ xử lý” cũng tạo rủi ro.

Một số lựa chọn tùy mục tiêu:

- **Giải mã ở vùng xử lý tin cậy:** worker chỉ nhận khóa khi thực sự cần, xử lý trong phạm vi có quyền, rồi mã hóa hoặc loại bỏ trường nhạy cảm ở đầu ra.
- **Tokenization/pseudonymization:** thay giá trị nhạy cảm bằng token có kiểm soát, có thể giữ quan hệ giữa các bản ghi nếu thiết kế phù hợp. Token ổn định vẫn có thể làm lộ khả năng liên kết bản ghi.
- **Derived fields:** thay vì đưa email vào kết quả, chỉ xuất số lượng khách hàng hay tổng doanh thu sau khi kiểm tra quyền và nguy cơ suy luận từ nhóm quá nhỏ.
- **Phân tách dữ liệu:** bảng phân tích chỉ giữ những trường cần cho aggregate; bản ghi chứa PII ở một kho được bảo vệ mạnh hơn.

**Bảo vệ dữ liệu không nhất thiết đồng nghĩa giữ plaintext ở mọi giai đoạn rồi mã hóa ở cuối.** Giảm tối đa việc thu thập và thời gian lưu thường giảm được rủi ro ngay từ đầu.

## 7. Mật mã ứng dụng: dùng AEAD và quản lý nonce đúng cách

Khi cần mã hóa một trường ở tầng ứng dụng, một lựa chọn phổ biến là **AES-GCM**, dạng mã hóa có xác thực (*authenticated encryption with associated data – AEAD*).

Khác với cách mã hóa chỉ che nội dung, AEAD tạo **authentication tag** để phát hiện ciphertext hoặc phần dữ liệu xác thực liên quan bị thay đổi. Một thông điệp thường có:

```text
algorithm/version | keyId | IV/nonce | ciphertext | authentication tag
```

- **Key:** khóa bí mật dùng để mã hóa/giải mã. Phải được tạo và lưu bằng cách quản lý khóa phù hợp.
- **IV/nonce:** giá trị phải **không bị tái sử dụng với cùng khóa GCM**. Đối với Java AES-GCM, một IV ngẫu nhiên 96 bit là cấu hình phổ biến; ở khối lượng rất lớn cần quản lý giới hạn rủi ro trùng IV và luân chuyển khóa.
- **Ciphertext:** nội dung đã mã hóa.
- **Authentication tag:** bằng chứng xác thực bản mã; Java `Cipher.doFinal` với GCM trả ciphertext và tag đi kèm.
- **AAD (additional authenticated data):** metadata được **xác thực nhưng không mã hóa**, ví dụ mã tenant, tên trường, ID bản ghi; giúp phát hiện việc chuyển ciphertext sang ngữ cảnh không hợp lệ.
- **Key ID/version:** metadata giúp xác định khóa và định dạng đúng khi giải mã hoặc xoay khóa; key ID không phải chính khóa bí mật.

**Không** tự ghép mật mã bằng AES-ECB, tự chọn IV hằng, dùng một IV cho nhiều bản ghi cùng khóa, hay dùng Base64 như thể đó là mã hóa. Base64 chỉ biến đổi biểu diễn byte thành text và có thể giải mã công khai.

Mã hóa không trực tiếp bảo đảm chống phát lại (*replay*). Một bản ghi ciphertext hợp lệ nhưng cũ vẫn có thể được đưa lại vào pipeline; cần ID phiên bản, checkpoint, quyền cập nhật và cơ chế idempotency để xử lý ở tầng nghiệp vụ.

## 8. Ví dụ Java 17: mã hóa và giải mã bằng AES-GCM

Ví dụ tự chứa dùng `javax.crypto.Cipher`, `SecureRandom` và `GCMParameterSpec`. Chương trình tạo một khóa AES **tạm thời để trình diễn**, mã hóa một trường email với AAD gắn bản ghi rồi thử giải mã. Trong production, khóa phải được cấp/giải mã qua hệ thống quản lý khóa và giữ ổn định theo lifecycle dữ liệu; việc sinh lại khóa ngẫu nhiên sau restart sẽ làm **không giải mã được dữ liệu cũ**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmFieldCrypto {
    private static final int IV_BYTES = 12;      // 96-bit nonce
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final byte FORMAT_VERSION = 1;
    private static final SecureRandom RANDOM = new SecureRandom();

    private AesGcmFieldCrypto() {}

    public static String encrypt(
            SecretKey key, String plaintext, byte[] aad)
            throws GeneralSecurityException {

        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);

        // doFinal trả ciphertext kèm authentication tag.
        byte[] encrypted = cipher.doFinal(
                plaintext.getBytes(StandardCharsets.UTF_8));

        byte[] frame = ByteBuffer
                .allocate(1 + IV_BYTES + encrypted.length)
                .put(FORMAT_VERSION)
                .put(iv)
                .put(encrypted)
                .array();

        return Base64.getEncoder().encodeToString(frame);
    }

    public static String decrypt(
            SecretKey key, String encoded, byte[] aad)
            throws GeneralSecurityException {

        final byte[] frame;
        try {
            frame = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            throw new GeneralSecurityException("Invalid encoding", ex);
        }

        if (frame.length < 1 + IV_BYTES + TAG_BYTES) {
            throw new GeneralSecurityException("Encrypted value too short");
        }

        ByteBuffer buffer = ByteBuffer.wrap(frame);
        if (buffer.get() != FORMAT_VERSION) {
            throw new GeneralSecurityException("Unsupported format");
        }

        byte[] iv = new byte[IV_BYTES];
        buffer.get(iv);

        byte[] ciphertextAndTag = new byte[buffer.remaining()];
        buffer.get(ciphertextAndTag);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, iv));
        cipher.updateAAD(aad);

        byte[] plaintext = cipher.doFinal(ciphertextAndTag);
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        // Chỉ demo: production lấy key qua KMS/secret manager.
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoKey = generator.generateKey();

        // Ngữ cảnh phải nhất quán giữa lúc mã hóa và giải mã.
        byte[] aad = "tenant-42|orders|O-100|email"
                .getBytes(StandardCharsets.UTF_8);

        String encrypted = encrypt(demoKey, "a@example.test", aad);
        String decrypted = decrypt(demoKey, encrypted, aad);

        System.out.println(
                "Round-trip OK: " + "a@example.test".equals(decrypted));
        // Không log email, ciphertext hoặc nội dung khóa ở production.
    }
}
```

**Phạm vi của ví dụ:**

- Frame chỉ chứa **version (1 byte), IV (12 byte), ciphertext và tag** rồi được Base64 hóa. Hệ thống thật còn phải lưu **key ID**, phiên bản schema và quy tắc AAD để tìm đúng khóa khi giải mã.
- AAD minh họa dùng chuỗi với dấu phân cách cố định. Nếu metadata đến từ đầu vào tùy ý, nên dùng một **định dạng chuẩn hóa, không nhập nhằng** (ví dụ length-prefix hoặc schema có serialization ổn định), và xác minh tên tenant/record từ nguồn đã được tin cậy.
- GCM yêu cầu **IV duy nhất cho mỗi lần mã hóa bằng cùng khóa**. IV 96 bit ngẫu nhiên phù hợp cho minh họa và nhiều ứng dụng có lưu lượng giới hạn; hệ thống khối lượng rất cao phải kiểm soát giới hạn số lần mã hóa mỗi khóa và chính sách tạo nonce/luân chuyển khóa.
- Chuỗi `String` trong Java không cho phép xóa dữ liệu nhạy cảm khỏi bộ nhớ một cách bảo đảm. Nếu môi trường cần chính sách xử lý bí mật nghiêm ngặt hơn, hãy thiết kế dữ liệu và vòng đời bộ nhớ phù hợp.
- `byte[]` có thể được xóa sau sử dụng ở những nơi khả thi; việc xóa mảng cũng không bảo đảm không còn bản sao trong heap, log hoặc buffer nội bộ.
- Java `Cipher` với GCM phát sinh lỗi xác thực khi sai khóa, IV, AAD hoặc bản mã bị sửa. Không cung cấp lỗi giải mã chi tiết cho người dùng bên ngoài làm lộ thông tin nội bộ.
- Khóa demo **không được lưu** và sẽ mất khi kết thúc chương trình; cách này tuyệt đối không đủ cho dữ liệu cần lưu qua nhiều lần chạy.

### Vì sao phải gắn AAD với ngữ cảnh?

Giả sử email của đơn hàng O-100 bị kẻ tấn công có quyền ghi database tráo sang trường email của O-200. Nếu AAD chứa định danh ổn định `tenant + dataset + recordId + fieldName`, bên giải mã có thể phát hiện bản mã không thuộc bản ghi mới, miễn là ứng dụng **tính AAD từ ngữ cảnh đáng tin cậy**.

AAD **không được mã hóa**, vì vậy không đặt dữ liệu nhạy cảm cần giữ bí mật vào AAD hoặc metadata lưu kèm nếu không có lý do chính đáng. Một trường ID thay đổi khi chuẩn hóa/di chuyển dữ liệu cũng cần chiến lược version và re-encrypt phù hợp.

## 9. Kiểm thử mã hóa: thành công, sai khóa, sai AAD và dữ liệu bị sửa

Test bảo mật của lớp mã hóa cần xác minh cả tính đúng khi round-trip và hành vi **từ chối** dữ liệu không hợp lệ.

Ví dụ với JUnit 5, giả định lớp `AesGcmFieldCrypto` ở mục trước cùng package:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

class AesGcmFieldCryptoTest {
    static SecretKey newKey() throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance("AES");
        kg.init(256);
        return kg.generateKey();
    }

    static byte[] aad(String context) {
        return context.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void decryptsWithCorrectKeyAndContext() throws Exception {
        SecretKey key = newKey();
        byte[] context = aad("tenant-42|orders|O-100|email");

        String encrypted = AesGcmFieldCrypto.encrypt(
                key, "a@example.test", context);

        assertEquals("a@example.test",
                AesGcmFieldCrypto.decrypt(key, encrypted, context));
    }

    @Test
    void rejectsWrongContextAndWrongKey() throws Exception {
        SecretKey key = newKey();
        String encrypted = AesGcmFieldCrypto.encrypt(
                key, "a@example.test", aad("record-A"));

        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(
                        key, encrypted, aad("record-B")));

        SecretKey anotherKey = newKey();
        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(
                        anotherKey, encrypted, aad("record-A")));
    }

    @Test
    void detectsTamperedCiphertext() throws Exception {
        SecretKey key = newKey();
        byte[] context = aad("record-A");
        byte[] frame = Base64.getDecoder().decode(
                AesGcmFieldCrypto.encrypt(
                        key, "a@example.test", context));

        // Lật byte cuối thuộc ciphertext/tag, không thay đổi IV.
        frame[frame.length - 1] ^= 0x01;
        String modified = Base64.getEncoder().encodeToString(frame);

        assertThrows(GeneralSecurityException.class,
                () -> AesGcmFieldCrypto.decrypt(key, modified, context));
    }
}
```

Những test này xác minh ngữ nghĩa của lớp crypto minh họa, **chưa** kiểm tra quản lý khóa production, TLS, đường truyền hay khả năng khôi phục từ backup.

Bổ sung kiểm thử tích hợp cho:

- Đọc bản ghi được mã hóa trước/sau khi ứng dụng restart, dùng key ID và khóa phù hợp.
- Quá trình rotate key, trong đó bản ghi cũ vẫn giải mã được trong giai đoạn chuyển tiếp.
- Không đọc nhầm ciphertext giữa các tenant/trường dữ liệu.
- Không ghi plaintext vào log, DLQ hoặc thông điệp lỗi khi giải mã thất bại.
- Khi không truy cập được KMS, dịch vụ từ chối giải mã hoặc áp dụng chính sách lỗi rõ ràng; không tự trả plaintext hay bỏ qua xác thực.
- Dữ liệu lỗi định dạng và ciphertext bị sửa không gây crash hàng loạt hoặc retry vô hạn.

## 10. Quản lý khóa: yếu tố quyết định khả năng bảo vệ dữ liệu

Mã hóa mạnh nhưng khóa bị lộ thì dữ liệu vẫn có thể bị giải mã. Trong hệ thống thật, quản lý khóa thường quan trọng không kém thuật toán.

**Nguyên tắc cơ bản:**

1. **Không hardcode key** vào mã nguồn, file cấu hình commit lên Git, ảnh container, tài liệu hoặc test fixture dùng chung.
2. **Phân quyền theo tác vụ:** service ingest có thể chỉ cần quyền mã hóa; worker phân tích có thể không cần giải mã PII; service gửi email chỉ được giải mã trường cần dùng.
3. **Phân biệt key và key ID:** key ID là metadata; khóa bí mật không được ghi vào bản ghi đầu ra.
4. **Sử dụng KMS/HSM hoặc dịch vụ quản lý khóa phù hợp:** cấp, giới hạn quyền sử dụng, ghi audit, luân chuyển và kiểm soát trạng thái khóa.
5. **Lên kế hoạch rotation và thu hồi:** khi khóa hết hạn hoặc nghi bị lộ, biết dữ liệu nào dùng khóa đó và cách giải mã chuyển tiếp.
6. **Có quy trình khôi phục:** mất tất cả bản sao của khóa giải mã có thể khiến ciphertext **không thể khôi phục**.
7. **Giảm thời gian giữ khóa trong bộ nhớ:** cache có thời hạn nếu cần hiệu năng; tránh sao chép khóa qua nhiều service.
8. **Tách môi trường:** không chia sẻ khóa hoặc quyền sản xuất cho môi trường phát triển và test.

### Envelope encryption

Một mô hình phổ biến khi lưu nhiều bản ghi là **envelope encryption**:

- **DEK (data encryption key):** khóa dùng để mã hóa dữ liệu.
- **KEK (key encryption key):** khóa dùng để bảo vệ hoặc bọc DEK, thường được quản lý bởi KMS.
- Lưu ciphertext cùng **DEK đã được bọc**, key ID và metadata cần thiết. Không lưu DEK dạng plaintext bên cạnh ciphertext.
- Khi một worker được phép giải mã, nó có thể gọi KMS để gỡ bọc DEK hoặc dùng một cơ chế tương đương được kiểm soát. Dữ liệu plaintext và DEK phải có vòng đời rõ ràng.

```mermaid
flowchart TD
    P[Plaintext được phép xử lý] --> E[AES-GCM với DEK]
    KMS[KMS quản lý KEK] -->|Cấp / bọc DEK| E
    E --> C[(Ciphertext + wrapped DEK + key ID + metadata)]
    C --> R[Worker được ủy quyền]
    R -->|Yêu cầu unwrap DEK| KMS
    R --> D[Giải mã và xử lý trong phạm vi quyền]
```

Sơ đồ là mô hình khái niệm; API và luồng cấp DEK cụ thể phụ thuộc nhà cung cấp KMS. Mục tiêu là tránh cất cùng một khóa giải mã plaintext tại mọi nơi có ciphertext.

### Rotation: đổi khóa không đồng nghĩa dữ liệu cũ tự được mã hóa lại

| Hành động | Điều gì thay đổi? | Điều cần chú ý |
| --- | --- | --- |
| Tạo phiên bản key mới | Các lần mã hóa sau có thể dùng khóa mới. | Bản ghi cũ vẫn có thể dùng khóa cũ. |
| Rewrap DEK | DEK được bọc lại bằng KEK mới khi cơ chế hỗ trợ. | Không nhất thiết mã hóa lại toàn bộ payload. |
| Re-encrypt dữ liệu | Giải mã và mã hóa lại ciphertext bằng DEK/key khác. | Tốn I/O/CPU; cần kiểm soát checkpoint, lỗi giữa chừng và tính nhất quán. |
| Thu hồi/disable key cũ | Hạn chế sử dụng key cũ. | Có thể khiến backup/bản ghi cũ không còn giải mã được. |

Vì vậy, dữ liệu lưu cần metadata định danh khóa/định dạng đủ để chọn đúng phiên bản giải mã. Trước khi vô hiệu hóa khóa cũ, phải kiểm tra mọi bản sao dữ liệu và kế hoạch khôi phục hợp lệ.

## 11. Mã hóa ảnh hưởng thế nào đến join, group-by và aggregate?

**Mã hóa trường thay đổi cách dữ liệu được sử dụng.** AES-GCM với IV ngẫu nhiên tạo ciphertext khác nhau cho cùng plaintext trong các lần mã hóa, nên:

```text
customerId = C-123  --encrypt-->  ciphertext A
customerId = C-123  --encrypt-->  ciphertext B

ciphertext A != ciphertext B  (thường xảy ra với IV khác nhau)
```

Nếu join theo ciphertext, hai dòng cùng `customerId` có thể **không ghép được**. Cũng không thể tính tổng `amount` trực tiếp trên AES-GCM ciphertext bằng phép cộng thông thường.

### Thiết kế pipeline theo ranh giới giải mã

```mermaid
flowchart LR
    S[(Nguồn mã hóa)] --> R[Reader có quyền đọc]
    R --> D[Giải mã trường cần thiết]
    D --> V[Chuẩn hóa và validation]
    V --> J[Join / GroupBy / Aggregate]
    J --> M[Giảm dữ liệu hoặc ẩn danh đầu ra]
    M --> E[Mã hóa khi ghi trường nhạy cảm]
    E --> T[(Storage bảo vệ)]
```

Không phải worker nào cũng cần tất cả khóa. Ví dụ pipeline báo cáo doanh thu chỉ cần `amount`, `productCategory` và ID đã được làm giả danh ổn định; nó không cần giải mã email người mua.

| Phép xử lý | Điều kiện để an toàn và đúng | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Normalize/validate** | Xác định trường nào cần plaintext; nếu giải mã phải ở phạm vi được phép. | Kiểm tra độ dài/định dạng trên ciphertext thay vì plaintext tạo kết quả sai. |
| **Filter** | Có thể lọc bằng metadata không nhạy cảm hoặc trường đã được giải mã có kiểm soát. | Lọc theo ciphertext ngẫu nhiên không có ngữ nghĩa nghiệp vụ. |
| **Join** | Dùng khóa đã chuẩn hóa trong phạm vi tin cậy hoặc token được thiết kế cho phép equality lookup. | Join bằng ciphertext AES-GCM ngẫu nhiên bỏ sót cặp khớp. |
| **Group-by** | Dùng khóa nhóm có semantics ổn định, giảm khả năng liên kết khi không cần. | Token ổn định có thể làm lộ tần suất và khả năng liên kết nhiều bản ghi. |
| **Aggregate** | Tính trên số/giá trị được phép xử lý; xuất tổng đã kiểm chứng. | Mã hóa thông thường không bảo toàn phép cộng và các phép so sánh. |
| **Sort/top-K** | Sort theo plaintext/giá trị tính toán hợp lệ tại worker được phép. | Sort ciphertext không bảo toàn thứ tự giá trị gốc. |
| **Deduplicate** | Thiết kế ID/idempotency key theo hợp đồng, tách khỏi IV ngẫu nhiên. | Hai ciphertext khác nhau cho cùng giá trị khiến so sánh byte không phát hiện trùng. |

Có những kỹ thuật mật mã đặc biệt (ví dụ mã hóa có tính toán trên bản mã), nhưng chúng có giới hạn hiệu năng, độ phức tạp và mô hình bảo mật riêng, không nên coi là giải pháp mặc định cho Java Stream API.

### Token ổn định cũng có đánh đổi

Một token dùng để join mà không giải mã có thể giúp giảm lượng plaintext đi qua nhiều service. Nhưng nếu token ổn định theo một người dùng, bên quan sát vẫn có thể nhận ra **các lần xuất hiện của cùng một thực thể**, tần suất giao dịch hoặc mối quan hệ giữa các bảng.

Nếu dùng cơ chế tính token từ dữ liệu nhạy cảm, phải phân tích rủi ro đoán giá trị theo từ điển, quản lý secret, domain separation theo mục đích/tenant và khả năng rotate token. Không dùng hash thông thường của email hoặc số điện thoại như một biện pháp ẩn danh mạnh chỉ vì không còn thấy trực tiếp giá trị gốc.

## 12. Batch, streaming và hệ phân tán: bảo vệ các bản sao trung gian

### Pipeline batch

Một luồng batch thường có `raw → staging → transform → output → archive`. Mỗi giai đoạn có thể để lại bản sao trên ổ đĩa.

- Dùng kết nối TLS cho nguồn/đích qua mạng.
- Bảo vệ thư mục staging, volume và nơi lưu tệp sort/spill khi chứa dữ liệu nhạy cảm.
- Hạn chế lưu bản gốc sau khi hoàn thành theo retention policy.
- Khi tạo bản lỗi hoặc dữ liệu cách ly, giữ chính sách mã hóa/quyền tương ứng với nguồn.
- Bảo vệ backup và bản snapshot, đồng thời kiểm thử **khôi phục cùng khóa cần thiết**.
- Không ghi toàn bộ row chứa PII khi log exception trong vòng `forEach`/`Stream`.

### Pipeline streaming

Trong streaming, dữ liệu có thể tồn tại lâu hơn mong đợi dưới dạng message broker, state, checkpoint và replay log.

- Kết nối producer/consumer tới broker cần TLS và xác thực phù hợp.
- **TLS tới Kafka không tự mã hóa dữ liệu trên đĩa của broker**; phải kiểm tra chính sách lưu trữ broker, log segment, backup và retention.
- Checkpoint của Flink, state store/checkpoint của Spark và các bản snapshot cần được đánh giá như một dạng **dữ liệu lưu trữ**.
- Giữ keyed state đủ lâu theo watermark/allowed lateness nhưng tránh retention vô hạn làm tăng rủi ro.
- Sự kiện đến muộn, retry hoặc dead-letter queue có thể tạo thêm bản sao nhạy cảm; cần quyền truy cập và vòng đời xóa tương ứng.

### Xử lý phân tán

Dữ liệu qua worker, shuffle, cache hoặc storage trung gian có thể nằm trên nhiều node:

- Kiểm tra mạng giữa các node và các connector chuyển dữ liệu.
- Đảm bảo worker chỉ có quyền giải mã những trường cần xử lý.
- Cấu hình quyền trên checkpoint storage, object storage và metadata.
- Xác định cách cấp/phục hồi khóa khi worker restart hoặc được scale sang node mới.
- Nếu khóa không khả dụng khi cần khôi phục, pipeline có thể phải dừng một cách an toàn; không bỏ qua bước giải mã hay trả về dữ liệu sai để duy trì throughput.
- Khi key/credential bị thay đổi, thử cả trường hợp worker đang chạy, worker khởi động lại và job restore từ checkpoint.

**Mã hóa không thay thế lineage.** Vẫn cần biết bản ghi nào tới từ nguồn nào, qua phép biến đổi nào và được ghi vào đâu; nhưng lineage nên lưu các ID và metadata cần thiết, tránh sao chép plaintext nhạy cảm vào audit log.

## 13. Ngăn dữ liệu nhạy cảm rò qua log, metric và thông báo lỗi

Một lỗi thường gặp là pipeline mã hóa cơ sở dữ liệu nhưng lại ghi plaintext ra log:

```java
// Không nên: có thể chứa email, địa chỉ và dữ liệu riêng tư.
logger.error("Failed row: " + customerRow, exception);
```

Một cách an toàn hơn là giữ **metadata chẩn đoán** và mã lỗi có kiểm soát:

```java
// Ví dụ giả định đã có logger và runId/recordId được phép ghi.
logger.error(
        "Validation failed: runId={}, recordId={}, errorCode={}",
        runId, recordId, "INVALID_CUSTOMER_EMAIL");
```

Các ví dụ là đoạn trích, không phải chương trình độc lập. `recordId` vẫn có thể là dữ liệu nhạy cảm hoặc liên kết tới cá nhân, nên phải tuân thủ chính sách log của tổ chức. Với log cần lưu ID, hãy cân nhắc một ID nội bộ phù hợp, không đưa token đăng nhập, key, raw HTTP header hoặc giá trị trường mật vào thông điệp lỗi.

Kiểm tra cả:

- `toString()` của record/domain object có làm lộ PII không?
- Exception từ database driver có in giá trị tham số SQL không?
- Distributed tracing có gắn request body, query string hoặc thông tin xác thực vào span không?
- DLQ chứa toàn bộ event gốc có bị công bố ở môi trường ít được bảo vệ không?
- File CSV mẫu và báo cáo test có dùng dữ liệu thật không?
- Metric dùng label theo email/customerId có làm lộ thông tin hoặc gây cardinality cao không?

Giữ quy tắc: **bí mật không thuộc log, token không thuộc URL query string, dữ liệu nhạy cảm không được đưa vào thông báo công khai**.

## 14. Hiệu năng và các đánh đổi thực tế

Mã hóa có chi phí tính toán, metadata và vận hành. Tuy nhiên, không nên bỏ mã hóa chỉ vì chưa đo hiệu năng.

| Chi phí hoặc hạn chế | Biểu hiện | Cách thiết kế |
| --- | --- | --- |
| TLS handshake | Tốn thêm bước khi tạo kết nối mới. | Dùng connection pool và cơ chế tái sử dụng kết nối phù hợp. |
| AES-GCM mã hóa từng bản ghi | CPU, IV/tag và thao tác cấp phát tăng. | Đo throughput, batch/buffer hợp lý, bảo đảm nonce duy nhất. |
| Truy cập KMS trên mỗi item | Độ trễ mạng và quota KMS. | Dùng envelope encryption, cache key ngắn hạn có quyền, theo khuyến nghị hệ thống KMS. |
| Mã hóa cấp trường | Không join/sort trực tiếp theo plaintext. | Chuyển giải mã tới ranh giới xử lý được cấp quyền, giảm trường nhạy cảm, hoặc token hóa theo thiết kế. |
| Truy vấn trên dữ liệu mã hóa | Index/search/filter kém hiệu quả hoặc không có ngữ nghĩa. | Xác định nhu cầu truy vấn trước khi chọn cấp mã hóa. |
| Rotation dữ liệu cũ | Re-encryption tốn I/O và có rủi ro gián đoạn. | Có key version, lộ trình chuyển tiếp và đối soát theo batch. |
| Sao lưu/khôi phục | Cần cả ciphertext lẫn khóa có thể sử dụng. | Test restore từ backup trong môi trường kiểm soát và kiểm tra quyền phục hồi. |

Ví dụ AES-GCM dùng **IV 12 byte** và **authentication tag 16 byte**; frame ở mục 8 có thêm 1 byte version, chưa tính độ nở khi biểu diễn Base64. Với hàng trăm triệu bản ghi rất nhỏ, overhead metadata có thể đáng kể và cần được tính trong dung lượng lưu trữ.

**Không chỉ nhìn throughput.** Một pipeline nhanh hơn nhưng không thể restore dữ liệu khi KMS lỗi hoặc bỏ qua kiểm tra tag đã đánh đổi tính đúng và an toàn. Benchmark nên kiểm tra cả thời gian truy xuất khóa, mã hóa/giải mã, số lần retry, CPU, memory và hành vi khôi phục.

### Khi nào nên mã hóa trước hoặc sau nén?

Đối với dữ liệu lớn cần nén, dữ liệu **đã mã hóa thường khó nén hiệu quả** do có cấu trúc gần ngẫu nhiên. Nén plaintext trước mã hóa có thể giúp giảm kích thước, nhưng phải xem xét rủi ro rò rỉ thông tin qua **độ dài bản mã** nếu kẻ tấn công có thể ảnh hưởng một phần plaintext và quan sát kích thước đầu ra. Không trộn bí mật và đầu vào do kẻ tấn công kiểm soát vào một cơ chế nén rồi giả định không có side channel.

## 15. Kiểm thử đầu cuối: mã hóa phải đi cùng tính đúng của pipeline

Một checklist kiểm thử nên bao phủ các lớp:

| Lớp | Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **Transport** | Endpoint hợp lệ, sai CA/hostname, hết hạn chứng chỉ. | Chỉ kết nối với endpoint được xác thực; không có đường vòng tắt TLS. |
| **Field encryption** | Round-trip đúng, wrong AAD/key, ciphertext bị sửa. | Đúng dữ liệu khi hợp lệ; thất bại giải mã khi xác thực sai. |
| **Data processing** | Join, group-by, aggregate với trường được mã hóa và trường plaintext. | Kết quả tương đương baseline được định nghĩa; không join nhầm ciphertext ngẫu nhiên. |
| **Authorization** | Worker không có quyền lấy/giải mã key. | Từ chối thao tác, không trả dữ liệu plaintext. |
| **Checkpoint/restart** | Dừng giữa batch/stream rồi khôi phục. | Khóa phiên bản cũ vẫn giải mã được; không mất/trùng dữ liệu so với bảo đảm nguồn–đích. |
| **Key rotation** | Mã hóa dữ liệu mới bằng key mới và đọc dữ liệu cũ. | Giải mã đúng bằng metadata key ID; không hạ cấp sang key trái phép. |
| **Backup restore** | Khôi phục từ backup mã hóa với quyền và khóa phù hợp. | Dữ liệu phục hồi đúng; thao tác thất bại an toàn khi thiếu khóa. |
| **Observability** | Tạo lỗi đọc, parse, decrypt, ghi sink. | Log giữ mã lỗi và ID cần thiết; không rò plaintext, token hoặc key. |
| **Load/latency** | Batch lớn, nhiều request song song và KMS chậm. | Đạt SLA với timeout, backpressure và retry có giới hạn. |

**Cách kiểm chứng tính đúng:** trên dữ liệu mẫu được phép sử dụng, chạy cùng quy tắc chuẩn hóa, lọc, join và aggregate trong hai cấu hình có cùng semantics: một đường tham chiếu nhỏ và một đường có mã hóa/giải mã. So sánh số bản ghi, tổng tiền, số khóa không khớp, kết quả cửa sổ và bản ghi bị loại. Nếu kết quả lệch, không kết luận đây chỉ là chi phí của mật mã; cần xem lại vị trí giải mã, AAD, token, null và quy tắc grouping.

Với dữ liệu thật, không tạo bản plaintext “cho tiện test” ngoài môi trường được phê duyệt. Dữ liệu tổng hợp hoặc dữ liệu đã được khử nhận dạng phù hợp giúp test nhiều trường hợp mà giảm rủi ro.

## 16. Tình huống vận dụng

**Tình huống A.** Pipeline dùng HTTPS từ trình duyệt tới API gateway, nhưng gateway gửi dữ liệu khách hàng tới worker bằng HTTP nội bộ. Có thể kết luận dữ liệu được mã hóa toàn bộ đường đi không?

**Trả lời:** Chưa. HTTPS chỉ bảo vệ chặng đã dùng TLS. Cần đánh giá và bảo vệ chặng gateway → worker theo mô hình rủi ro và chính sách kết nối của hệ thống.

**Tình huống B.** Bảng khách hàng đã bật TDE. Một tài khoản ứng dụng có quyền SELECT bảng và bị lộ mật khẩu. TDE có ngăn tài khoản đó đọc email không?

**Trả lời:** Thông thường không. TDE chủ yếu bảo vệ ở tầng lưu trữ; database vẫn giải mã cho truy vấn hợp lệ. Cần quyền tối thiểu, phát hiện truy cập bất thường, quản lý bí mật và cân nhắc mã hóa cấp ứng dụng nếu phạm vi yêu cầu.

**Tình huống C.** Hai bản ghi có `customerId = C-100` được mã hóa độc lập bằng AES-GCM với IV khác nhau. Chương trình so sánh ciphertext để join nhưng không ghép được. Là lỗi thư viện mã hóa?

**Trả lời:** Không. Ciphertext ngẫu nhiên không giữ phép so sánh bằng theo plaintext. Cần thiết kế khóa join/token/ranh giới giải mã được phép thay vì so sánh byte của ciphertext.

**Tình huống D.** Worker được khởi động lại và tạo AES key ngẫu nhiên mới. Các bản ghi hôm qua không thể giải mã. Cách khắc phục?

**Trả lời:** Không tạo lại khóa tùy ý cho dữ liệu lưu dài hạn. Cần key ID và hệ thống quản lý khóa bền vững cùng quy trình backup/rotation/restore. Nếu khóa cũ đã mất hoàn toàn, ciphertext có thể không còn khả năng khôi phục.

**Tình huống E.** Một pipeline ghi toàn bộ event lỗi vào DLQ không mã hóa, trong khi bảng chính đã mã hóa. Dữ liệu đã được bảo vệ đầy đủ chưa?

**Trả lời:** Chưa. DLQ là một bản sao lưu dữ liệu có thể chứa cùng thông tin nhạy cảm. Cần áp dụng quyền truy cập, mã hóa và retention phù hợp, đồng thời giới hạn những trường thật sự cần giữ để xử lý lại.

**Tình huống F.** Một service dùng mTLS nên cho rằng không cần kiểm tra quyền của tenant khi đọc dữ liệu. Có hợp lý không?

**Trả lời:** Không. mTLS xác thực danh tính kết nối; authorization ở tầng nghiệp vụ vẫn cần kiểm tra tài khoản, tenant, dataset và hành động được phép.

## 17. Checklist triển khai mã hóa trong DATA_PROCESSING

- Đã phân loại dữ liệu và mô tả rõ tài sản, bên được phép đọc, ranh giới tin cậy, yêu cầu lưu trữ chưa?
- Mọi kết nối chứa dữ liệu nhạy cảm đã dùng TLS được xác minh chứng chỉ, hostname và danh tính dịch vụ theo chính sách chưa?
- Có chặng nào bị giải mã ở proxy rồi đi tiếp qua kết nối không được bảo vệ không?
- Database, object storage, backup, staging, temp/spill và checkpoint có áp dụng bảo vệ phù hợp không?
- Những trường mã hóa ở tầng ứng dụng đã xác định rõ tác động tới normalize, filter, join, group-by, sort và aggregate chưa?
- Có sử dụng thư viện mật mã tin cậy, AES-GCM/AEAD đúng cách, IV duy nhất và tag được kiểm chứng chưa?
- Key ID/format version, AAD, cách sinh và quản lý DEK/KEK có được định nghĩa và kiểm thử không?
- Worker được cấp quyền tối thiểu, có secret manager/KMS/HSM và quy trình rotate/revoke/restore không?
- Log, tracing, metrics, DLQ, file lỗi và fixture kiểm thử có tránh tiết lộ plaintext, key và token không?
- Khi KMS hoặc TLS thất bại, pipeline có dừng an toàn, tránh retry vô hạn và giữ checkpoint/đối soát chính xác không?
- Đã kiểm thử giải mã sai khóa/AAD, sửa ciphertext, certificate failure, restart, backup restore và key rotation chưa?
- Đã đo chi phí mã hóa/giải mã, kết nối TLS, quyền giải mã và độ trễ KMS theo SLA thực tế chưa?

**Ghi nhớ:** **TLS** bảo vệ kênh truyền giữa các thành phần; **mã hóa lưu trữ** bảo vệ các bản sao trên đĩa, database, object storage và backup theo phạm vi cấu hình; **mã hóa cấp trường** giảm bề mặt lộ dữ liệu khi ứng dụng được thiết kế phù hợp. Khả năng bảo vệ thực tế phụ thuộc vào **danh tính, phân quyền, quản lý khóa, nơi dữ liệu được giải mã và vòng đời của mọi bản sao**. Trong DATA_PROCESSING, cần đưa các lựa chọn đó vào thiết kế pipeline từ đầu, bảo toàn tính đúng của phép xử lý và kiểm chứng chúng bằng test cùng bằng chứng vận hành.

