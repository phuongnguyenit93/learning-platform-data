# Kiểm soát dữ liệu nhạy cảm trước khi gửi đến dịch vụ embeddings

Trong kiến trúc Spring AI, nội dung tài liệu và câu truy vấn thường được chuyển đến EmbeddingModel để tạo vector. Nếu model chạy qua một dịch vụ bên ngoài, dữ liệu đầu vào có thể rời khỏi ranh giới hạ tầng của ứng dụng. Vì vậy, cần phân loại và xử lý dữ liệu nhạy cảm trước khi gọi model, đồng thời kiểm soát metadata, log, vector store và các bản sao của dữ liệu.

Embedding không phải cơ chế ẩn danh. Vector được tạo từ văn bản vẫn có thể mang thông tin về cá nhân, bí mật kinh doanh hoặc dữ liệu nội bộ. Việc xóa tên trong một đoạn văn cũng chưa đủ nếu email, mã khách hàng, địa chỉ, token truy cập hoặc metadata vẫn còn nguyên. Một quy trình an toàn phải bảo vệ cả nội dung tài liệu, nội dung truy vấn và dữ liệu đi kèm trong toàn bộ vòng đời retrieval.

## 1. Vì sao phải xử lý dữ liệu trước khi tạo embedding?

Một pipeline RAG điển hình có hai luồng đưa văn bản vào embedding model:

- **Ingestion:** đọc tài liệu nguồn, chuẩn hóa, chia chunk, tạo embedding và lưu vào vector store.
- **Query:** nhận câu hỏi, tạo query embedding, tìm document liên quan và đưa context vào bước sinh câu trả lời.

Nếu chỉ bảo vệ ingestion mà bỏ qua query, người dùng vẫn có thể gửi email cá nhân, số tài khoản, mã bệnh án hoặc secret trong câu hỏi. Ngược lại, chỉ làm sạch query mà lưu tài liệu thô vào vector store cũng không giải quyết được rủi ro.

Các nhóm dữ liệu thường gặp:

| Nhóm dữ liệu | Ví dụ | Rủi ro khi gửi đến dịch vụ embedding |
|---|---|---|
| Thông tin định danh cá nhân | Họ tên, email, số điện thoại, địa chỉ | Tiết lộ danh tính hoặc khả năng liên kết hồ sơ |
| Định danh nhạy cảm | Số giấy tờ, mã bệnh nhân, số tài khoản | Lộ thông tin có thể dùng để giả mạo hoặc truy cập |
| Bí mật xác thực | API key, access token, mật khẩu, private key | Chiếm quyền dịch vụ hoặc tài khoản |
| Dữ liệu tài chính | Giao dịch, số dư, thông tin thanh toán | Lộ hoạt động và tình trạng tài chính |
| Dữ liệu nhân sự | Lương, đánh giá, hồ sơ tuyển dụng | Ảnh hưởng quyền riêng tư và quan hệ lao động |
| Dữ liệu sức khỏe | Chẩn đoán, đơn thuốc, hồ sơ khám | Lộ thông tin sức khỏe có tính nhạy cảm cao |
| Bí mật kinh doanh | Giá nội bộ, hợp đồng, kế hoạch sản phẩm | Mất lợi thế cạnh tranh hoặc vi phạm nghĩa vụ bảo mật |
| Dữ liệu hệ thống | Host nội bộ, topology, log sự cố | Tiết lộ bề mặt tấn công và cấu hình nội bộ |

Phạm vi cần bảo vệ được xác định bởi chính sách phân loại dữ liệu của tổ chức, nghĩa vụ hợp đồng và quy định áp dụng. Không nên coi mọi trường dữ liệu đều có cùng mức độ nhạy cảm.

## 2. Mô hình luồng dữ liệu và ranh giới bảo mật

Việc xử lý phải diễn ra trước điểm dữ liệu được gửi tới embedding provider. Nếu dùng dịch vụ embedding bên ngoài, điểm gọi model là một ranh giới truyền dữ liệu cần được kiểm soát.

~~~mermaid
flowchart TD
    A[Nguồn tài liệu / câu truy vấn] --> B[Tiếp nhận trong vùng tin cậy]
    B --> C[Phân loại và phát hiện dữ liệu nhạy cảm]
    C --> D{Theo chính sách}
    D -->|Cho phép| E[Redact / pseudonymize / tokenize]
    D -->|Cần kiểm tra| F[Quarantine và review]
    D -->|Cấm gửi| G[Block và ghi audit]
    E --> H[Kiểm tra lại nội dung và metadata]
    H --> I[Chunking / query preparation]
    I --> J[EmbeddingModel]
    J --> K[VectorStore]
    K --> L[Retrieval có kiểm soát quyền]
~~~

Các nguyên tắc:

1. Xử lý dữ liệu trong vùng tin cậy trước khi gọi model.
2. Chỉ gửi phần nội dung tối thiểu cần thiết cho mục tiêu tìm kiếm.
3. Áp dụng cùng chính sách cho ingestion, query, retry và re-index.
4. Kiểm tra metadata và tên file vì chúng cũng có thể chứa thông tin nhạy cảm.
5. Không ghi văn bản gốc hoặc secret vào log, trace, exception hay metric.
6. Nếu bộ phát hiện hoặc dịch vụ kiểm soát dữ liệu không hoạt động, không tự động bỏ qua bước bảo vệ để tiếp tục gửi.

## 3. Phân loại dữ liệu trước khi xử lý

Trước khi chọn cách thay thế nội dung, cần xác định loại dữ liệu và hành động được phép.

Ví dụ một chính sách đơn giản:

| Phân loại | Ví dụ | Hành động trước embedding |
|---|---|---|
| Public | Tài liệu công khai đã duyệt | Cho phép theo chính sách |
| Internal | Hướng dẫn nội bộ không chứa dữ liệu hạn chế | Chỉ gửi tới endpoint được phê duyệt |
| Confidential | Hợp đồng, giá nội bộ, thông tin khách hàng | Redact/pseudonymize hoặc dùng model trong vùng tin cậy |
| Restricted | Secret, thông tin định danh nhạy cảm, dữ liệu sức khỏe hạn chế | Chặn, loại bỏ hoặc chỉ xử lý theo quy trình được phê duyệt riêng |

Phân loại có thể dựa trên:

- Nhãn và quyền truy cập của tài liệu nguồn.
- Loại hệ thống hoặc kho dữ liệu xuất phát.
- Chủ sở hữu dữ liệu và mục đích sử dụng.
- Detector cho PII, credential, secret và mẫu dữ liệu nghiệp vụ.
- Metadata như tenant, classification, retention class.

Không nên chỉ dựa vào tên file hoặc một regex. Tài liệu có thể chứa dữ liệu nhạy cảm trong bảng, ảnh OCR, code block, log, header email hoặc metadata. Với nguồn phức tạp, cần detector phù hợp với từng định dạng.

## 4. Phát hiện dữ liệu nhạy cảm

### 4.1. Kết hợp nhiều kỹ thuật

Một bộ phát hiện phù hợp thường kết hợp:

- **Pattern/rule:** nhận diện email, số điện thoại, số thẻ theo cấu trúc, token prefix và private key header.
- **Dictionary:** từ điển tên trường, mã định danh, thuật ngữ nội bộ hoặc giá trị nhạy cảm đã biết.
- **DLP scanner:** bộ phát hiện dữ liệu nhạy cảm theo chính sách của tổ chức.
- **NER/classifier:** nhận diện tên người, tổ chức, địa điểm và loại thực thể trong ngữ cảnh.
- **Secret scanner:** phát hiện API key, credential, private key, connection string và token trong mã nguồn/log.
- **Source classification:** dùng nhãn bảo mật và quyền của nguồn để quyết định mức xử lý.

Regex phù hợp cho một số mẫu có cấu trúc nhưng dễ bỏ sót dữ liệu viết sai định dạng, dữ liệu đa ngôn ngữ hoặc giá trị xuất hiện trong ngữ cảnh bất thường. NER có thể nhận diện thực thể nhưng cũng có false positive và false negative. Không có một detector duy nhất đảm bảo phát hiện mọi dữ liệu nhạy cảm.

### 4.2. Chuẩn hóa trước khi dò tìm

Trước khi chạy detector, cân nhắc:

- Chuẩn hóa Unicode nhưng giữ nguyên nội dung cần thiết.
- Chuẩn hóa line ending và khoảng trắng.
- Giải mã định dạng đầu vào theo đúng quy tắc.
- Xử lý HTML entities và nội dung OCR.
- Kiểm tra nội dung trong bảng, header, footer và code block.
- Giữ lại vị trí nguồn để có thể đối soát mà không lưu giá trị nhạy cảm vào log.

Không chuẩn hóa theo cách làm thay đổi ý nghĩa của mã định danh hoặc làm detector mất khả năng nhận diện. Nên lưu bản gốc trong vùng lưu trữ nguồn được bảo vệ và chỉ truyền bản đã xử lý qua pipeline embedding.

### 4.3. Phát hiện secret cần quy tắc riêng

Secret thường phải được xử lý nghiêm ngặt hơn PII:

- Không gửi mật khẩu, access token, API key hoặc private key tới embedding provider.
- Không thay secret bằng một chuỗi gần giống hoặc giữ lại phần lớn giá trị.
- Nếu secret xuất hiện trong code/log, thay toàn bộ giá trị bằng placeholder theo loại, ví dụ [API_KEY].
- Nếu secret có khả năng đã bị gửi đi, xử lý như sự cố credential: thu hồi/rotate và điều tra phạm vi ảnh hưởng.

Việc redaction một tài liệu không thay thế việc thu hồi credential đã lộ.

## 5. Chọn cách xử lý: redaction, pseudonymization hay tokenization

Ba kỹ thuật có mục tiêu khác nhau:

| Kỹ thuật | Cách làm | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Redaction | Thay hoặc xóa giá trị nhạy cảm | Không cần khôi phục giá trị gốc | Có thể làm mất một phần ngữ nghĩa |
| Pseudonymization | Thay định danh bằng mã giả ổn định | Cần liên kết các lần xuất hiện mà không gửi danh tính thật | Mã giả vẫn là dữ liệu có thể liên kết |
| Tokenization | Thay giá trị bằng token và giữ mapping trong vault riêng | Cần khôi phục giá trị tại một luồng được cấp quyền | Vault và quyền truy cập mapping phải được bảo vệ |

### 5.1. Redaction

Redaction thay nội dung nhạy cảm bằng nhãn mô tả:

~~~text
Trước:
Khách hàng Nguyen Van A, email a@example.com, yêu cầu khóa tài khoản.

Sau:
Khách hàng [PERSON], email [EMAIL], yêu cầu khóa tài khoản.
~~~

Placeholder theo loại dữ liệu giúp giữ một phần ngữ cảnh để embedding model hiểu chủ đề. Không nên thay toàn bộ đoạn văn bằng [REDACTED] nếu các thông tin còn lại cần cho tìm kiếm.

Với secret:

~~~text
Trước:
Authorization: Bearer eyJhbGciOi...

Sau:
Authorization: Bearer [ACCESS_TOKEN]
~~~

Không giữ prefix/suffix của token trừ khi có lý do nghiệp vụ đã được đánh giá và phê duyệt.

### 5.2. Pseudonymization

Pseudonymization thay một định danh bằng mã giả có thể giữ nhất quán trong phạm vi được chọn:

~~~text
Trước:
Khách hàng Nguyen Van A gửi yêu cầu ngày 12/05.

Sau:
Khách hàng PERSON_7F3 gửi yêu cầu ngày 12/05.
~~~

Nếu cần tạo mã giả ổn định, có thể dùng HMAC với secret key được quản lý trong KMS/HSM thay vì hash không khóa. Hash thuần của email hoặc số điện thoại có thể bị dò bằng từ điển vì không gian giá trị dễ đoán.

Ví dụ khái niệm:

~~~java
String pseudonym = hmacSha256(tenantScopedKey, normalizedIdentifier);
~~~

HMAC deterministic vẫn cho phép liên kết các bản ghi có cùng định danh trong phạm vi khóa. Vì vậy:

- Scope key theo tenant hoặc mục đích xử lý khi cần giảm liên kết chéo.
- Không gửi key hoặc mapping tới embedding provider.
- Hạn chế người và service được phép tạo/tra cứu mã giả.
- Có version key để hỗ trợ rotate và reprocessing.
- Không coi pseudonym là dữ liệu vô danh tuyệt đối.

### 5.3. Tokenization

Tokenization thay giá trị bằng token ngẫu nhiên hoặc mã tham chiếu, mapping được giữ trong vault riêng:

~~~text
Trước:
Số hợp đồng HD-2026-000184 thuộc khách hàng Nguyen Van A.

Sau:
Số hợp đồng [CONTRACT_REF_8C2A] thuộc khách hàng [PERSON_REF_1F90].
~~~

Chỉ một service có quyền mới được tra token trong vault để khôi phục giá trị. Embedding pipeline chỉ nhận token và không có quyền truy cập vault.

Tokenization phù hợp khi hệ thống cần khôi phục giá trị ở một nghiệp vụ khác, nhưng làm tăng thành phần cần vận hành và bảo vệ. Cần có audit cho mọi lần tra cứu mapping, giới hạn mục đích và thời hạn lưu.

## 6. Giữ ngữ nghĩa sau khi làm sạch

Redaction quá rộng có thể khiến tài liệu mất thông tin cần cho tìm kiếm. Ví dụ, xóa mọi ngày tháng, số liệu và mã sản phẩm có thể làm các hướng dẫn kỹ thuật trở nên khó phân biệt.

Nên phân biệt:

- Giá trị định danh trực tiếp cần loại bỏ.
- Giá trị nghiệp vụ có thể giữ nếu không nhạy cảm và được phép.
- Giá trị có thể tổng quát hóa, ví dụ ngày chính xác thành tháng/quý hoặc địa chỉ thành vùng.
- Secret phải loại bỏ hoàn toàn.
- Mã định danh có thể pseudonymize/tokenize nếu cần liên kết.

Ví dụ:

~~~text
Trước:
Nhân viên 0909123456 truy cập hệ thống lúc 09:31 ngày 18/10/2026 từ IP 10.20.4.18.

Sau (tùy mục đích tìm kiếm):
Người dùng [PHONE] truy cập hệ thống vào buổi sáng trong tháng 10/2026 từ mạng nội bộ.
~~~

Nếu câu hỏi nghiệp vụ cần tìm theo IP hoặc timestamp để điều tra sự cố, có thể giữ dữ liệu kỹ thuật đã được phân loại và cho phép trong một index hạn chế quyền. Không có quy tắc chung rằng mọi số hoặc mọi địa chỉ đều phải xóa.

### 6.1. Không làm hỏng thực thể quan trọng

Khi redaction:

- Giữ tên sản phẩm công khai, mã lỗi và thuật ngữ kỹ thuật nếu chúng không phải secret.
- Giữ quan hệ giữa các câu khi thay thực thể bằng placeholder.
- Tránh dùng cùng một placeholder chung cho nhiều loại dữ liệu khác nhau.
- Có thể giữ định dạng tổng quát như [DATE], [AMOUNT_RANGE], [REGION].
- Kiểm thử retrieval trên tài liệu đã làm sạch để phát hiện suy giảm chất lượng.

## 7. Vị trí của bước bảo vệ trong ingestion pipeline

Thứ tự xử lý đề xuất:

1. Tiếp nhận file hoặc bản ghi trong vùng tin cậy.
2. Kiểm tra nguồn, quyền truy cập và classification.
3. Parse nội dung, OCR hoặc trích xuất cấu trúc.
4. Chuẩn hóa văn bản và metadata.
5. Phát hiện PII, secret và dữ liệu bị hạn chế.
6. Áp dụng policy: allow, redact, pseudonymize, tokenize, quarantine hoặc block.
7. Quét lại nội dung đã xử lý và metadata.
8. Chunking văn bản an toàn.
9. Gọi EmbeddingModel.
10. Lưu vector, nội dung đã làm sạch và metadata allowlist vào VectorStore.

Nên phát hiện và xử lý trước chunking để detector có thể nhận diện mẫu kéo dài qua ranh giới chunk. Nếu xử lý nguồn rất lớn theo streaming, detector cần có overlap/state để không bỏ sót pattern bị cắt giữa các đoạn.

### 7.1. Ví dụ DocumentTransformer trong Spring AI

Có thể đóng gói bước làm sạch thành một DocumentTransformer để đặt trước bước tạo embedding:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.stereotype.Component;

@Component
public class SensitiveDataDocumentTransformer implements DocumentTransformer {

    private static final Set<String> ALLOWED_METADATA_KEYS = Set.of(
            "sourceId", "documentType", "tenantId",
            "classification", "version", "language"
    );

    private final SensitiveDataSanitizer sanitizer;

    public SensitiveDataDocumentTransformer(SensitiveDataSanitizer sanitizer) {
        this.sanitizer = sanitizer;
    }

    @Override
    public List<Document> apply(List<Document> documents) {
        return documents.stream()
                .map(document -> {
                    SanitizationResult result =
                            sanitizer.sanitize(document.getText());

                    if (result.blocked()) {
                        throw new IllegalStateException(
                                "Document blocked by sensitive-data policy");
                    }

                    Map<String, Object> safeMetadata =
                            document.getMetadata().entrySet().stream()
                                    .filter(entry -> ALLOWED_METADATA_KEYS
                                            .contains(entry.getKey()))
                                    .collect(Collectors.toMap(
                                            Map.Entry::getKey,
                                            Map.Entry::getValue
                                    ));

                    return Document.builder()
                            .id(document.getId())
                            .text(result.safeText())
                            .metadata(safeMetadata)
                            .build();
                })
                .toList();
    }
}
~~~

SensitiveDataSanitizer và SanitizationResult là abstraction do ứng dụng định nghĩa; chúng phải trả về văn bản an toàn và trạng thái policy rõ ràng. Trong triển khai thực tế, không ném exception chứa raw text hoặc giá trị nhạy cảm. Có thể chuyển document bị block vào quarantine riêng thay vì làm dừng cả batch, miễn là checkpoint và trạng thái lỗi được ghi nhận an toàn.

Ví dụ trên dùng metadata allowlist để tránh vô tình gửi các field chưa được đánh giá như ownerEmail, rawPath, authorization hoặc originalFilename. Các field allowlist cũng cần được kiểm tra giá trị; chỉ lọc tên key là chưa đủ nếu value chứa PII.

### 7.2. Ví dụ sanitizer tối giản

Ví dụ dưới đây minh họa thay thế một số mẫu phổ biến. Đây không phải DLP engine hoàn chỉnh và không đủ để bảo vệ dữ liệu production:

~~~java
import java.util.regex.Pattern;

public class BasicSensitiveDataSanitizer {

    private static final Pattern EMAIL = Pattern.compile(
            "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    private static final Pattern BEARER_TOKEN = Pattern.compile(
            "(?i)\\bBearer\\s+[A-Z0-9._~+/=-]{12,}");

    public String sanitize(String text) {
        if (text == null || text.isBlank()) {
            return text;
        }

        String safe = BEARER_TOKEN.matcher(text)
                .replaceAll("Bearer [ACCESS_TOKEN]");

        safe = EMAIL.matcher(safe)
                .replaceAll("[EMAIL]");

        return safe;
    }
}
~~~

Trong production cần bổ sung detector theo loại dữ liệu và ngôn ngữ, kiểm tra secret scanner, cấu hình false positive/false negative, xử lý số điện thoại/định danh theo khu vực, quét metadata và kiểm thử các cách mã hóa/obfuscation. Không dùng đoạn regex này như bằng chứng rằng văn bản đã được ẩn danh.

## 8. Bảo vệ metadata, ID và tên nguồn

Nội dung text không phải nơi duy nhất có dữ liệu nhạy cảm. Các trường sau cũng cần được kiểm tra:

- Document.id.
- Metadata source, owner, author, email, department.
- Đường dẫn file có chứa tên người dùng hoặc tên khách hàng.
- Tên bucket, tên database, tenant key hoặc ticket ID.
- Header, label, filename và thông tin OCR.
- Nội dung lỗi hoặc stack trace được lưu kèm document.

Thiết kế metadata:

| Metadata | Khuyến nghị |
|---|---|
| sourceId | Dùng ID nội bộ không tiết lộ danh tính nếu có thể |
| tenantId | Giữ để lọc quyền nếu cần, nhưng chỉ lấy từ nguồn tin cậy |
| classification | Giữ nhãn phân loại đã được chuẩn hóa |
| documentType | Giữ loại tài liệu nếu không chứa dữ liệu nhạy cảm |
| ownerEmail | Loại bỏ hoặc thay bằng principal ID được kiểm soát |
| originalFilename | Chỉ lưu nếu đã kiểm tra; có thể chứa tên người hoặc mã hồ sơ |
| rawContent | Không sao chép nội dung gốc vào metadata |
| secret / authorization | Không lưu trong vector store metadata |

ID document nên ổn định để hỗ trợ retry và re-index, nhưng không nên mã hóa trực tiếp email hoặc số tài khoản vào ID. Có thể dùng UUID hoặc ID nội bộ được sinh ngẫu nhiên.

## 9. Xử lý dữ liệu nhạy cảm trong query

Query cũng cần được kiểm tra trước khi gọi embedding model. Ví dụ người dùng nhập:

~~~text
Tìm hồ sơ của Nguyen Van A, email a@example.com, mã khách hàng CUS-9182.
~~~

Nếu hệ thống chỉ cần tìm quy trình xử lý hồ sơ khách hàng, có thể biến đổi thành:

~~~text
Tìm hồ sơ của [PERSON], email [EMAIL], mã khách hàng [CUSTOMER_REF].
~~~

Nếu mã khách hàng là điều kiện tra cứu bắt buộc, có thể dùng token nội bộ hoặc truy vấn metadata có kiểm soát trong database thay vì gửi mã định danh gốc tới embedding provider.

Luồng query an toàn:

1. Xác thực người dùng và xác định tenant/permission.
2. Phân loại nội dung query.
3. Phát hiện PII, secret và thông tin bị hạn chế.
4. Redact/pseudonymize hoặc block theo policy.
5. Tạo query embedding từ nội dung đã xử lý.
6. Tìm kiếm với filter quyền được tạo phía server.
7. Chỉ trả kết quả người dùng được phép xem.

Không ghi query gốc vào application log, tracing span hoặc telemetry. Nếu cần hỗ trợ điều tra, chỉ lưu request ID, policy version, loại detector và hành động, không lưu giá trị nhạy cảm.

## 10. Kiểm soát embedding provider và đường truyền

Redaction là một lớp bảo vệ. Trước khi chọn dịch vụ embedding, cần đánh giá:

- Điều khoản xử lý dữ liệu và vai trò của nhà cung cấp.
- Chính sách retention, deletion và backup của provider.
- Dữ liệu có được dùng để huấn luyện/cải thiện model không.
- Khu vực xử lý dữ liệu và yêu cầu lưu trú dữ liệu.
- Quyền truy cập của nhân sự và nhà thầu provider.
- Mã hóa TLS khi truyền và mã hóa khi lưu.
- Private networking hoặc endpoint riêng nếu có.
- Cách quản lý API key, rotation và quyền tối thiểu.
- Log request/response và khả năng tắt hoặc giảm nội dung log.
- Quy trình xử lý sự cố và yêu cầu xóa dữ liệu.

Không gửi dữ liệu Restricted chỉ vì endpoint có TLS hoặc provider cam kết mã hóa. Mã hóa bảo vệ đường truyền và storage nhưng không làm dữ liệu trở nên vô danh đối với dịch vụ có khả năng giải mã/xử lý nó.

Với dữ liệu không được phép rời khỏi môi trường, cân nhắc embedding model self-hosted hoặc private deployment đã được phê duyệt. Dù chạy nội bộ, vẫn cần kiểm soát quyền truy cập, log, vector store, backup và người vận hành.

## 11. Embedding không phải dữ liệu vô danh

Vector embedding thường khó đọc trực tiếp như văn bản, nhưng không nên mặc định rằng nó không chứa thông tin nhạy cảm. Tùy model, dữ liệu và bối cảnh, embedding có thể giữ tín hiệu về thực thể hoặc nội dung đầu vào. Các nghiên cứu và kỹ thuật tấn công có thể khai thác embedding để suy luận hoặc khôi phục một phần thông tin.

Do đó:

- Áp dụng phân loại và retention policy cho vector như một dạng dữ liệu dẫn xuất.
- Không công khai vector store hoặc cho phép truy vấn không giới hạn.
- Dùng authorization và tenant filter ở mọi đường retrieval.
- Mã hóa database, backup và kết nối.
- Hạn chế export vector và quyền đọc trực tiếp bảng.
- Không đưa vector hoặc nội dung nhạy cảm vào log/trace.
- Khi xóa dữ liệu nguồn, xác định cả vector, cache, replica và backup liên quan.

Việc redaction trước embedding làm giảm dữ liệu nhạy cảm được đưa vào vector, nhưng không tự thay thế các kiểm soát trên.

## 12. Xử lý document bị block hoặc không chắc chắn

Một detector có thể trả kết quả với độ tin cậy thấp hoặc không nhận diện được định dạng. Không nên luôn chọn phương án cho qua.

Có thể thiết kế ba kết quả policy:

| Kết quả | Hành động |
|---|---|
| ALLOW | Nội dung được phép gửi theo classification và provider policy |
| SANITIZE | Nội dung đã được redact/pseudonymize/tokenize và qua bước kiểm tra lại |
| BLOCK / QUARANTINE | Không gọi embedding; chờ xử lý thủ công hoặc quy trình riêng |

Ví dụ các trường hợp cần quarantine:

- Detector không thể phân tích file hoặc nội dung OCR bị lỗi.
- Phát hiện private key hoặc credential có cấu trúc chưa rõ.
- Tài liệu có classification cao hơn endpoint được phép.
- Metadata chứa giá trị nhạy cảm không thể làm sạch an toàn.
- Dịch vụ DLP timeout hoặc không sẵn sàng.
- Policy version không xác định hoặc không tương thích.

Quy trình fail-closed cần ghi nhận trạng thái và lý do ở mức không chứa dữ liệu nhạy cảm. Có thể retry sau khi detector phục hồi, nhưng không được tự động bỏ qua kiểm tra.

## 13. Re-index khi phát hiện dữ liệu nhạy cảm đã được embedding

Nếu phát hiện tài liệu thô đã được gửi tới embedding provider hoặc đã lưu vector, chỉ sửa file nguồn là chưa đủ. Cần xác định toàn bộ bản sao và vòng đời dữ liệu:

1. Xác định document ID, chunk ID, tenant, model và thời điểm ingest.
2. Tạm dừng pipeline hoặc chặn truy vấn vào vùng dữ liệu bị ảnh hưởng nếu cần.
3. Đánh giá liệu credential cần revoke/rotate hay không.
4. Xóa vector và nội dung liên quan khỏi vector store theo ID hoặc filter đã xác minh.
5. Xử lý cache, replica, export, backup và bản sao downstream theo retention policy.
6. Kiểm tra khả năng xóa/retention tại embedding provider theo hợp đồng.
7. Làm sạch nguồn trong vùng tin cậy.
8. Tạo lại chunk và embedding từ nội dung đã xử lý.
9. Xác minh truy vấn không còn trả dữ liệu cũ.
10. Lưu audit record và đóng sự cố theo quy trình.

Nếu backend có eventual consistency hoặc backup retention, việc xóa có thể không có hiệu lực ngay trên mọi bản sao. Cần xác định thời gian lan truyền và bằng chứng xóa phù hợp.

## 14. Logging, tracing và audit an toàn

Observability không nên trở thành một đường rò rỉ dữ liệu thứ hai.

Nên ghi:

- Request/correlation ID.
- Document ID nội bộ hoặc mã tham chiếu đã được làm sạch.
- Policy version.
- Số lượng phát hiện theo loại dữ liệu, không ghi giá trị.
- Hành động ALLOW, SANITIZE, BLOCK hoặc QUARANTINE.
- Thời gian xử lý và trạng thái detector.
- Model/provider identifier theo chính sách.

Không ghi:

- Raw document text hoặc raw query.
- API key, token, mật khẩu hoặc private key.
- Mapping giữa token và giá trị gốc.
- Toàn bộ metadata chưa qua allowlist.
- Exception có chứa payload hoặc request body.

Nếu cần lưu bằng chứng cho audit, dùng kho audit được kiểm soát riêng, có phân quyền, retention và integrity protection. Không biến application log thông thường thành kho lưu bản gốc nhạy cảm.

## 15. Kiểm thử chính sách trước khi triển khai

### 15.1. Unit test cho detector và sanitizer

Tạo bộ dữ liệu tổng hợp bao gồm:

- Email, số điện thoại và định danh ở nhiều định dạng.
- Secret có prefix phổ biến và secret nằm trong code block.
- Giá trị có dấu, Unicode, khoảng trắng hoặc ký tự phân tách bất thường.
- Nội dung đa ngôn ngữ.
- PII nằm trong bảng, header, footer và metadata.
- Pattern nằm sát ranh giới chunk.
- Nội dung hợp lệ dễ bị false positive.

Kiểm tra cả false negative (lọt dữ liệu nhạy cảm) và false positive (xóa nhầm nội dung cần thiết).

### 15.2. Integration test cho pipeline

Các kiểm thử quan trọng:

1. Document có secret bị block hoặc sanitize trước khi gọi EmbeddingModel.
2. Query chứa PII được xử lý trước khi tạo query embedding.
3. Metadata ngoài allowlist không được gửi tới vector store.
4. Detector lỗi hoặc timeout khiến pipeline fail-closed.
5. Retry không gửi lại raw content.
6. Quarantine không làm lộ nội dung trong log.
7. Re-index xóa các chunk/vector cũ theo đúng document.
8. Tenant A không thể truy xuất dữ liệu của tenant B.

Có thể dùng fake embedding model để ghi nhận input mà pipeline truyền vào, sau đó xác nhận input không còn giá trị nhạy cảm. Không dùng secret thật hoặc hồ sơ cá nhân thật làm fixture kiểm thử.

### 15.3. Kiểm tra retrieval quality

Redaction có thể làm thay đổi ngữ nghĩa. Sau khi áp dụng policy, cần đo:

- Recall@K và Precision@K trên tập query đã làm sạch.
- Tỷ lệ kết quả rỗng.
- Khả năng tìm theo mã giả/token nếu nghiệp vụ cần.
- Khả năng phân biệt tài liệu khi nhiều thực thể cùng được thay bằng [PERSON].
- Chất lượng câu trả lời và khả năng truy nguồn.

Nếu chất lượng giảm, có thể dùng placeholder có loại cụ thể, giữ thông tin tổng quát được phép hoặc dùng token ổn định trong phạm vi an toàn. Không khôi phục dữ liệu nhạy cảm vào prompt chỉ để cải thiện recall.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ làm sạch document, bỏ qua query | PII trong câu hỏi vẫn được gửi ra ngoài | Áp dụng policy cho cả ingestion và query |
| Cho rằng embedding đã ẩn danh | Đánh giá thấp khả năng suy luận thông tin | Bảo vệ vector như dữ liệu dẫn xuất nhạy cảm |
| Chỉ dùng regex | Bỏ sót dữ liệu viết khác định dạng hoặc trong ngữ cảnh | Kết hợp DLP, secret scanner, NER và rule |
| Redact sau khi chunk | Pattern qua ranh giới chunk có thể bị bỏ sót | Làm sạch trước chunking hoặc dùng detector streaming có overlap |
| Chỉ lọc nội dung, giữ metadata thô | PII vẫn xuất hiện trong vector store | Dùng metadata allowlist và kiểm tra value |
| Hash thuần email để pseudonymize | Có thể bị dò từ điển | Dùng HMAC key được quản lý và scope phù hợp |
| Gửi mapping token cho provider | Có thể khôi phục danh tính | Giữ vault trong vùng tin cậy, tách quyền |
| Ghi raw text vào trace | Tạo thêm bản sao dữ liệu nhạy cảm | Log trạng thái/policy ID, không log payload |
| Detector lỗi thì cho qua | Dữ liệu chưa kiểm tra vẫn được embedding | Fail-closed hoặc quarantine |
| Xóa nguồn nhưng giữ vector cũ | Retrieval vẫn có thể trả nội dung nhạy cảm | Xóa/re-index vector, cache và bản sao liên quan |
| Chỉ test detector trên mẫu đơn giản | Không phát hiện bypass hoặc false positive | Test đa ngôn ngữ, obfuscation, chunk boundary và metadata |

## 17. Quy trình triển khai đề xuất

1. **Lập danh mục dữ liệu:** xác định nguồn, chủ sở hữu, classification và mục đích embedding.
2. **Chọn provider:** phê duyệt retention, region, training use, network và access policy.
3. **Xác định policy:** quy định loại dữ liệu được allow, sanitize, quarantine hoặc block.
4. **Tích hợp detector:** kết hợp pattern, DLP, secret scanning và NER theo nguồn.
5. **Sanitize nội dung:** redaction, pseudonymization hoặc tokenization trước chunking.
6. **Lọc metadata:** allowlist key và kiểm tra value, ID, filename.
7. **Bảo vệ query:** áp dụng cùng policy trước query embedding.
8. **Kiểm tra lại:** quét output và chặn nếu còn dữ liệu không được phép.
9. **Kiểm soát VectorStore:** quyền, tenant isolation, encryption, retention và deletion.
10. **Bảo vệ observability:** loại payload khỏi log/trace và tạo audit record an toàn.
11. **Kiểm thử:** false negative/positive, fail-closed, re-index, retrieval quality và tenant isolation.
12. **Theo dõi:** giám sát tỷ lệ block/sanitize, lỗi detector và thay đổi policy mà không ghi giá trị gốc.

## 18. Checklist production

- [ ] Đã phân loại dữ liệu và xác định nguồn được phép embedding.
- [ ] Có policy rõ cho ALLOW, SANITIZE, BLOCK và QUARANTINE.
- [ ] PII và secret được phát hiện trước khi gọi EmbeddingModel.
- [ ] Secret được loại bỏ hoàn toàn; credential có nguy cơ lộ được revoke/rotate.
- [ ] Cả ingestion và query đều chạy qua bước kiểm soát.
- [ ] Redaction diễn ra trước chunking hoặc detector có cơ chế xử lý ranh giới chunk.
- [ ] Pseudonymization dùng HMAC/key management hoặc token vault phù hợp, không dùng hash thuần cho định danh dễ đoán.
- [ ] Mapping token không rời vùng tin cậy và có audit truy cập.
- [ ] Metadata dùng allowlist và value cũng được kiểm tra.
- [ ] Provider đã được đánh giá về retention, training use, region, network và deletion.
- [ ] Vector được bảo vệ như dữ liệu dẫn xuất, có quyền và retention phù hợp.
- [ ] Detector lỗi thì pipeline fail-closed hoặc quarantine.
- [ ] Log/trace không chứa raw text, query, secret hoặc token mapping.
- [ ] Có quy trình xóa/re-index khi dữ liệu nhạy cảm đã được ingest.
- [ ] Có unit/integration tests cho false positive, false negative, chunk boundary và fail-closed.
- [ ] Retrieval quality được đo lại sau redaction.

## 19. Ghi nhớ

- Dữ liệu nhạy cảm cần được kiểm soát trước khi nội dung được gửi tới dịch vụ embeddings.
- Phải bảo vệ cả tài liệu ingestion, câu truy vấn, metadata, ID và tên nguồn.
- Embedding không phải cơ chế ẩn danh; vector vẫn cần phân quyền, encryption và retention policy.
- Redaction loại giá trị; pseudonymization thay bằng mã giả có thể liên kết; tokenization giữ mapping trong vault riêng.
- Không gửi secret xác thực tới embedding provider; nếu credential đã lộ, cần đánh giá revoke/rotate.
- Detector cần kết hợp rule, DLP, secret scanning và NER; regex đơn lẻ không đủ.
- Làm sạch trước chunking giúp giảm nguy cơ pattern bị cắt qua ranh giới chunk.
- Metadata allowlist, fail-closed, log an toàn và quy trình re-index là các phần của cùng một kiểm soát.
- Sau khi sanitize cần đánh giá lại retrieval quality để cân bằng bảo vệ dữ liệu và khả năng tìm kiếm.

Kiểm soát dữ liệu trước embedding là một ranh giới bảo mật của toàn bộ hệ thống RAG. Khi phân loại đúng, phát hiện và xử lý dữ liệu nhạy cảm trước khi gọi model, đồng thời bảo vệ metadata, vector store và log, ứng dụng Spring AI có thể giảm nguy cơ tiết lộ thông tin mà vẫn giữ đủ ngữ cảnh cho semantic search.
