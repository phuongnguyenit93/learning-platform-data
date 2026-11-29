# Làm sạch khoảng trắng, nội dung lặp và các phần không có giá trị tìm kiếm

Chất lượng tìm kiếm ngữ nghĩa phụ thuộc trực tiếp vào nội dung được đưa vào embedding. Tài liệu nguồn thường chứa khoảng trắng thừa, dòng trống, header/footer lặp lại, menu điều hướng, thông báo cookie, nội dung trùng lặp hoặc các đoạn không giúp trả lời câu hỏi. Nếu đưa nguyên trạng tất cả nội dung đó vào pipeline, vector có thể phản ánh nhiễu, số chunk tăng không cần thiết và chi phí embedding cao hơn.

Trong Spring AI, việc làm sạch thường được đặt ở bước tiền xử lý hoặc DocumentTransformer, trước khi chia tài liệu thành chunk và tạo embedding. Mục tiêu là giữ lại thông tin có giá trị tìm kiếm, chuẩn hóa cách biểu diễn và loại bỏ phần dư thừa theo quy tắc có thể kiểm soát. Làm sạch quá mạnh cũng nguy hiểm: có thể xóa mất tiêu đề, mã lỗi, bảng, đoạn code hoặc điều kiện nghiệp vụ quan trọng.

Sau bài học, bạn có thể:

- Chuẩn hóa khoảng trắng và ký tự Unicode mà không phá vỡ cấu trúc nội dung.
- Nhận diện và loại bỏ boilerplate, nội dung rỗng hoặc không có giá trị tìm kiếm.
- Phân biệt trùng lặp chính xác với trùng lặp gần đúng.
- Thiết kế khóa deduplication có xét tenant và phạm vi quyền truy cập.
- Đặt bước làm sạch đúng vị trí trong ingestion pipeline của Spring AI.
- Theo dõi chất lượng, phiên bản quy tắc làm sạch và tác động đến retrieval.

## 1. Vì sao cần làm sạch trước khi embedding?

Embedding model biến văn bản thành vector. Mô hình không tự biết phần nào là nội dung chính, phần nào chỉ là giao diện trang web hoặc ký tự lỗi do OCR. Nếu đầu vào chứa nhiều nhiễu, vector có thể bị ảnh hưởng bởi những từ xuất hiện lặp lại nhưng không liên quan đến chủ đề.

Ví dụ một trang hướng dẫn có thể chứa:

~~~text
Trang chủ | Sản phẩm | Tài liệu | Đăng nhập

Hướng dẫn khôi phục mật khẩu

Người dùng chọn “Quên mật khẩu” và nhập địa chỉ email đã đăng ký.

Chấp nhận cookie để tiếp tục
Trang chủ | Sản phẩm | Tài liệu | Đăng nhập
© Công ty ABC - Tất cả quyền được bảo lưu
~~~

Phần có giá trị tìm kiếm là tiêu đề và hướng dẫn khôi phục mật khẩu. Menu, banner cookie và footer không giúp trả lời câu hỏi “Làm thế nào để khôi phục mật khẩu?”. Nếu các phần giao diện xuất hiện trong hàng nghìn trang, chúng còn tạo ra một lượng lớn nội dung lặp.

Làm sạch có thể giảm nhiễu trong embedding, giảm token phải xử lý, hạn chế kết quả top-k bị chiếm bởi bản sao và giúp content hash ổn định hơn giữa các lần ingestion. Tuy nhiên, làm sạch không tự động bảo đảm retrieval tốt hơn. Một đoạn tưởng như phụ vẫn có thể chứa thông tin quan trọng trong một lĩnh vực cụ thể, vì vậy cần đánh giá trên tập câu hỏi và tài liệu đại diện.

## 2. Vị trí của bước làm sạch trong Spring AI ETL

Một pipeline thường có các bước:

1. Đọc dữ liệu từ file, database, API hoặc hệ thống nghiệp vụ.
2. Trích xuất nội dung có cấu trúc từ nguồn.
3. Chuẩn hóa khoảng trắng, Unicode và định dạng văn bản.
4. Loại bỏ boilerplate hoặc phần không có giá trị theo quy tắc nguồn.
5. Phát hiện nội dung trùng lặp ở cấp tài liệu.
6. Chia nội dung thành chunk.
7. Chuẩn hóa và phát hiện chunk trùng lặp nếu cần.
8. Tạo embedding và ghi vào VectorStore.

~~~mermaid
flowchart TD
    A[Nguồn dữ liệu] --> B[DocumentReader]
    B --> C[Trích xuất nội dung]
    C --> D[Chuẩn hóa Unicode và whitespace]
    D --> E[Loại boilerplate và nội dung rỗng]
    E --> F[Deduplicate tài liệu]
    F --> G[DocumentTransformer / chunking]
    G --> H[Deduplicate chunk nếu cần]
    H --> I[EmbeddingModel]
    I --> J[VectorStore]
~~~

Spring AI cung cấp các abstraction DocumentReader, DocumentTransformer và DocumentWriter. Có thể đặt bộ làm sạch trong một DocumentTransformer, hoặc dùng service tiền xử lý riêng nếu cần cấu hình theo loại nguồn. TokenTextSplitter có thể thực hiện chia chunk sau khi nội dung đã được làm sạch.

Thứ tự có ý nghĩa. Nếu chia chunk trước khi xóa header/footer lặp, các phần dư thừa có thể chiếm token trong từng chunk. Nếu chỉ deduplicate sau khi embedding, hệ thống đã tốn chi phí tạo vector cho những nội dung lặp. Tuy nhiên, cần kiểm tra lại ở cấp chunk vì hai tài liệu khác nhau có thể chứa cùng một đoạn trích.

## 3. Chuẩn hóa khoảng trắng và ký tự Unicode

Mục tiêu của chuẩn hóa là đưa những cách biểu diễn tương đương về dạng ổn định mà không làm thay đổi ý nghĩa hoặc cấu trúc cần thiết.

### 3.1. Chuẩn hóa xuống dòng

Nguồn trên Windows thường dùng CRLF, trong khi một số hệ thống dùng LF hoặc CR. Nên chuyển chúng về LF để content hash và diff ổn định:

~~~java
String normalized = text
    .replace("\r\n", "\n")
    .replace('\r', '\n');
~~~

Giữ xuống dòng giữa tiêu đề, đoạn văn, danh sách và bảng. Không gộp toàn bộ văn bản thành một dòng vì ranh giới đoạn giúp splitter và embedding giữ được ngữ cảnh.

### 3.2. Khoảng trắng ngang và dòng trống

Các nguồn có thể chứa nhiều dấu cách liên tiếp, tab, non-breaking space hoặc dòng trống quá dài. Với văn bản thông thường, có thể chuyển non-breaking space thành dấu cách, gộp khoảng trắng ngang, xóa khoảng trắng ở đầu/cuối dòng và giới hạn nhóm dòng trống liên tiếp.

Không áp dụng cùng một phép gộp khoảng trắng cho mọi loại nội dung. Khoảng trắng đầu dòng trong code block, bảng căn cột hoặc dữ liệu có định dạng cố định có thể mang ý nghĩa. Nếu nguồn chứa code, hãy nhận diện và giữ nguyên vùng code block.

### 3.3. Chuẩn hóa Unicode

Một ký tự nhìn giống nhau có thể được biểu diễn bằng một code point dựng sẵn hoặc một chuỗi ký tự gốc cộng dấu kết hợp. Chuẩn hóa Unicode NFC giúp đưa các biểu diễn tương đương về dạng thống nhất, hữu ích cho so sánh và hash.

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(text, Normalizer.Form.NFC);
~~~

NFKC mạnh hơn NFC và có thể chuyển một số ký tự tương thích thành dạng chuẩn chung. Không dùng NFKC máy móc cho mọi dữ liệu, đặc biệt khi nội dung có code, công thức, mã định danh hoặc ký hiệu mà sự khác biệt hình thức có ý nghĩa.

### 3.4. Ký tự điều khiển và ký tự vô hình

OCR, PDF parser hoặc copy/paste có thể tạo ký tự điều khiển, BOM, zero-width space hoặc soft hyphen. Cần xác định rõ nguồn và tác động trước khi loại bỏ.

- BOM ở đầu văn bản thường có thể bỏ.
- Non-breaking space thường có thể đổi thành dấu cách.
- Zero-width space có thể là rác trong một số nguồn, nhưng ZWJ có thể cần cho emoji hoặc hệ chữ phức tạp.
- Soft hyphen có thể là dấu ngắt dòng do dàn trang; xóa hay nối từ cần dựa trên ngữ cảnh.
- Không xóa mọi ký tự Unicode format/control bằng một regex rộng.

Đối với tiếng Việt, cần giữ dấu thanh và dấu kết hợp đúng cách. Không loại bỏ dấu hoặc chuyển chữ về ASCII để “đơn giản hóa” văn bản, vì điều đó làm mất thông tin ngôn ngữ và có thể làm thay đổi tên riêng, thuật ngữ.

## 4. Loại bỏ boilerplate và nội dung không có giá trị tìm kiếm

Boilerplate là nội dung lặp lại theo mẫu của nguồn, thường không thuộc nội dung chính. Ví dụ gồm menu điều hướng, breadcrumb, nút đăng nhập, banner cookie, quảng cáo, header/footer lặp, số trang đứng riêng, script/style, thông báo đang tải và dòng OCR rác.

### 4.1. Ưu tiên xử lý theo cấu trúc nguồn

Nếu nguồn là HTML, nên dùng HTML parser hoặc content extractor để chọn vùng nội dung chính. Có thể loại các vùng nav, footer, header, aside, script, style hoặc banner theo cấu trúc DOM, nhưng cần kiểm tra trang thực tế vì một số trang đặt nội dung bài viết trong main, article hoặc cấu trúc tùy chỉnh.

Nếu nguồn là PDF, cần phân biệt header/footer lặp với tiêu đề chương, số hiệu điều khoản hoặc chú thích có giá trị. Có thể phát hiện dòng xuất hiện ở cùng vị trí trên nhiều trang, nhưng không xóa chỉ vì một dòng xuất hiện nhiều lần.

Nếu nguồn là database hoặc API nghiệp vụ, loại bỏ field giao diện và field không phục vụ retrieval ngay trong mapper. Chỉ ghép các trường thực sự có ý nghĩa như title, description, resolution, notes hoặc nội dung hướng dẫn.

### 4.2. Quy tắc boilerplate theo nguồn

Nên cấu hình quy tắc riêng cho từng nguồn thay vì dùng một danh sách từ khóa toàn cục.

| Nguồn | Quy tắc có thể áp dụng | Nội dung cần bảo toàn |
|---|---|---|
| Website nội bộ | Bỏ menu, cookie banner, footer và nút điều hướng | Tiêu đề, nội dung bài, cảnh báo, liên kết tham khảo |
| PDF nhiều trang | Bỏ header/footer lặp đã xác minh, số trang đứng riêng | Số điều khoản, tiêu đề mục, chú thích và bảng |
| CRM | Bỏ nhãn UI như Edit, Save, trạng thái tải | Mô tả sự cố, trao đổi, cách xử lý và trạng thái nghiệp vụ |
| Ticket hỗ trợ | Bỏ chữ ký email lặp nếu không có giá trị | Mã lỗi, bước tái hiện, nguyên nhân và cách khắc phục |
| Log hệ thống | Bỏ dòng heartbeat hoặc log trùng theo chính sách | Timestamp, severity, trace ID và thông điệp lỗi |

### 4.3. Không có giá trị tìm kiếm không đồng nghĩa với ngắn

Không nên loại một Document chỉ vì nó ít ký tự. Một mã lỗi, tên sản phẩm, giá trị cấu hình hoặc dòng cảnh báo có thể là câu trả lời chính xác cho truy vấn.

Nên dùng tiêu chí theo loại nội dung: văn bản rỗng sau chuẩn hóa, chỉ còn boilerplate đã xác minh, chỉ chứa ký tự rác hoặc thông báo lỗi của bộ trích xuất, nội dung ngoài phạm vi nghiệp vụ hoặc bản sao đã được xử lý theo chính sách deduplication.

Nếu cần ngưỡng độ dài tối thiểu, hãy đặt riêng theo document type và đánh giá trên tập dữ liệu. Không áp dụng một ngưỡng chung cho văn bản, code, bảng, mã lỗi và log.

## 5. Phát hiện nội dung trùng lặp

Nội dung trùng lặp làm tăng số vector và có thể khiến top-k chứa nhiều bản sao của cùng một thông tin. Cần phân biệt trùng lặp chính xác và trùng lặp gần đúng.

### 5.1. Trùng lặp chính xác

Hai nội dung trùng lặp chính xác khi văn bản sau chuẩn hóa giống nhau. Có thể dùng SHA-256 để tạo content hash:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String text) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(text.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }
    catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }
}
~~~

Hash cần được tính sau khi áp dụng cùng quy tắc chuẩn hóa. Nếu tính hash trên văn bản thô, hai nội dung giống nhau nhưng khác line ending hoặc non-breaking space có thể tạo ra hash khác nhau.

### 5.2. Trùng lặp gần đúng

Hai tài liệu có thể cùng ý nghĩa nhưng khác một vài từ, dấu câu, ngày tháng hoặc phần header. Hash chính xác sẽ không phát hiện được chúng.

Một số kỹ thuật:

- **Shingling:** chia văn bản thành các chuỗi token liên tiếp rồi so sánh tập shingle.
- **MinHash:** ước lượng Jaccard similarity giữa các tập shingle.
- **SimHash:** tạo fingerprint để tìm văn bản gần nhau theo Hamming distance.
- **Embedding similarity:** so sánh vector để tìm các đoạn gần về ngữ nghĩa.

Near-duplicate detection cần ngưỡng và tập kiểm tra. Hai hướng dẫn tương tự có thể khác nhau ở phiên bản, sản phẩm hoặc điều kiện áp dụng; gộp chúng chỉ vì similarity cao có thể làm mất chi tiết quan trọng. Không dùng embedding similarity như bằng chứng duy nhất để xóa dữ liệu.

### 5.3. Deduplication ở cấp tài liệu và cấp chunk

Deduplication cấp tài liệu giúp tránh nạp nhiều bản sao của cùng một nguồn trước khi chunking. Deduplication cấp chunk phát hiện các đoạn trùng nhau giữa nhiều tài liệu, ví dụ cùng một đoạn chính sách được trích dẫn trong nhiều trang.

Hai cấp có mục tiêu khác nhau. Nếu bỏ qua cấp chunk, một bộ sưu tập có nhiều tài liệu lặp một đoạn boilerplate vẫn có thể tạo ra nhiều vector giống nhau. Ngược lại, deduplication toàn tài liệu không phát hiện các đoạn chung trong những tài liệu có phần nội dung còn lại khác nhau.

## 6. Khóa deduplication phải xét phạm vi dữ liệu

Không nên chỉ dùng content hash làm khóa duy nhất cho toàn hệ thống nhiều tenant. Cùng một đoạn văn có thể xuất hiện trong hai tenant nhưng quyền truy cập và nguồn gốc khác nhau.

Một khóa deduplication an toàn hơn có thể kết hợp:

    dedup_key = tenant_id + access_scope + source_type + content_hash

Các thành phần phải phản ánh chính sách chia sẻ dữ liệu của ứng dụng. Nếu cùng nội dung được phép dùng chung giữa nhiều tenant, đó phải là quyết định nghiệp vụ rõ ràng và có mô hình phân quyền tương ứng.

Không tự động gộp metadata của hai bản ghi chỉ vì text giống nhau. Việc gộp có thể trộn tenant, ACL, ngày hiệu lực hoặc nguồn gốc. Nếu muốn lưu một bản nội dung dùng chung, cần giữ quan hệ provenance riêng để có thể truy vết tất cả nguồn và áp dụng quyền truy cập đúng.

Ví dụ, hai tài liệu có cùng nội dung “Quy trình đặt lại mật khẩu” nhưng một tài liệu thuộc tenant A và tài liệu còn lại thuộc tenant B. Nếu chỉ giữ một vector và metadata của tenant A, kết quả cho tenant B có thể bị thiếu hoặc lộ thông tin tùy cách filter. Khóa deduplication phải tôn trọng ranh giới truy cập.

## 7. Deduplicate trong DocumentTransformer

Sau khi chuẩn hóa nội dung và tính hash, có thể dùng một tập key để bỏ bản sao chính xác trong cùng một batch. Ví dụ dưới đây giả định danh sách đầu vào đã được làm sạch và mỗi Document có metadata theo schema của ứng dụng:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public List<Document> deduplicate(List<Document> documents) {
    List<Document> unique = new ArrayList<>();
    Set<String> seen = new HashSet<>();

    for (Document document : documents) {
        String hash = sha256(document.getText());
        Map<String, Object> metadata = new HashMap<>(document.getMetadata());

        String tenant = String.valueOf(metadata.getOrDefault("tenant_id", ""));
        String accessScope = String.valueOf(metadata.getOrDefault("access_scope", ""));
        String sourceType = String.valueOf(metadata.getOrDefault("source_type", ""));
        String key = tenant + "|" + accessScope + "|" + sourceType + "|" + hash;

        if (seen.add(key)) {
            metadata.put("content_hash", hash);
            unique.add(new Document(document.getId(), document.getText(), metadata));
        }
    }

    return unique;
}
~~~

Đoạn mã chỉ deduplicate trong lần gọi hiện tại vì tập seen nằm trong bộ nhớ. Với nhiều batch hoặc nhiều worker, cần kho hash bền vững hoặc cơ chế unique key ở tầng lưu trữ để tránh bản sao xuyên batch. Cần canonicalize access_scope nếu nó là danh sách hoặc object; gọi toString() trên collection không phải lúc nào cũng tạo biểu diễn ổn định.

Ví dụ giữ bản xuất hiện đầu tiên và không tự gộp metadata của bản sao. Nếu cần giữ tất cả source ID, hãy lưu quan hệ duplicate/provenance ở một nơi phù hợp hoặc chỉ deduplicate trong cùng source ID. Không bỏ nguồn gốc chỉ để giảm số vector.

## 8. Làm sạch trước và sau khi chia chunk

Làm sạch cấp tài liệu nên xử lý những yếu tố có thể xác định trước khi chunking: Unicode và line ending, header/footer hoặc menu lặp, script/style và nội dung giao diện, đoạn trống và nội dung chỉ có boilerplate, bản sao toàn tài liệu.

Sau khi chia chunk, có thể bỏ chunk rỗng, loại chunk trùng chính xác trong cùng phạm vi quyền truy cập, kiểm tra chunk vượt giới hạn token, gắn source ID/chunk index/content hash và giữ tiêu đề hoặc breadcrumb cần thiết để chunk có ngữ cảnh độc lập.

Không xóa tiêu đề ở cấp tài liệu nếu tiêu đề cần được lặp lại trong từng chunk để giữ ngữ cảnh. Một chiến lược thường dùng là thêm title hoặc heading vào metadata, hoặc ghép heading gần nhất vào nội dung chunk theo quy tắc rõ ràng.

## 9. Bảo toàn nội dung có giá trị

Một bộ làm sạch tốt phải biết điều gì cần giữ. Những nội dung sau có thể ngắn hoặc lặp về hình thức nhưng vẫn có giá trị:

- Mã lỗi, mã sản phẩm, tên API và tên cấu hình.
- Điều khoản, số mục, số phiên bản và ngày hiệu lực.
- Bảng thông số, giới hạn và đơn vị đo.
- Đoạn code, command line và log lỗi.
- Cảnh báo an toàn, điều kiện áp dụng và ngoại lệ.
- Tiêu đề và đường dẫn phân cấp của tài liệu.
- Chú thích hình ảnh hoặc mô tả biểu đồ.

Không xóa mọi dòng lặp bằng một rule đơn giản. Một cảnh báo pháp lý có thể xuất hiện ở nhiều tài liệu nhưng vẫn quan trọng với từng tài liệu. Một heading lặp có thể là cấu trúc chương. Hãy phân biệt boilerplate của giao diện với nội dung nghiệp vụ được lặp có chủ đích.

Nếu không chắc một đoạn có giá trị hay không, nên gắn nhãn để đánh giá hoặc giữ lại trong giai đoạn đầu. Có thể so sánh retrieval trước và sau khi áp dụng rule rồi mới mở rộng phạm vi loại bỏ.

## 10. Đo lường hiệu quả làm sạch

Không chỉ đo số ký tự bị xóa. Một rule làm sạch tốt cần giảm nhiễu nhưng giữ hoặc cải thiện chất lượng truy xuất.

| Chỉ số | Ý nghĩa |
|---|---|
| Documents read | Số Document đầu vào |
| Documents retained | Số Document được giữ sau làm sạch |
| Empty/boilerplate dropped | Số Document bị loại vì rỗng hoặc chỉ còn boilerplate |
| Exact duplicates removed | Số bản sao chính xác bị loại |
| Characters/tokens before and after | Mức giảm nội dung và token |
| Chunks before/after | Ảnh hưởng của làm sạch đến số chunk |
| Embedding tokens/cost | Chi phí embedding trước và sau |
| Recall@k, Precision@k, MRR, nDCG | Chất lượng retrieval |
| Latency | Thời gian truy xuất |

Nên tạo một tập đánh giá gồm truy vấn thực tế và tài liệu liên quan. Chạy cùng pipeline với rule cũ và rule mới, so sánh chất lượng top-k, số chunk và chi phí. Nếu số token giảm nhưng Recall@k cũng giảm, rule có thể đã loại bỏ thông tin cần thiết.

### Canary và rollback

Khi thay đổi rule làm sạch:

1. Tăng phiên bản cleaning rule, ví dụ cleaning-v2.
2. Chạy thử trên một tập tài liệu đại diện.
3. So sánh text trước/sau, hash, số chunk và retrieval metrics.
4. Kiểm tra các trường hợp biên như code, bảng, tiếng Việt và PDF OCR.
5. Triển khai trên một phần dữ liệu hoặc collection thử nghiệm.
6. Chỉ thay profile/index chính sau khi kết quả đạt tiêu chí.
7. Giữ khả năng chạy lại bằng source ID và phiên bản rule.

Nếu rule mới làm thay đổi nội dung embedding, hash và vector tương ứng cũng thay đổi. Cần re-embed các tài liệu bị ảnh hưởng thay vì chỉ cập nhật metadata cleaning_version.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gộp toàn bộ văn bản thành một dòng | Mất ranh giới đoạn, heading và danh sách | Chuẩn hóa khoảng trắng nhưng giữ cấu trúc |
| Xóa mọi ký tự Unicode vô hình | Có thể phá chữ viết, emoji hoặc ký hiệu nối | Xử lý theo code point và theo nguồn |
| Dùng regex xóa HTML phức tạp | Có thể xóa nhầm nội dung hoặc để sót script/style | Dùng parser và content extractor |
| Xóa mọi dòng xuất hiện nhiều lần | Mất heading, cảnh báo hoặc điều khoản có giá trị | Chỉ xóa boilerplate đã xác minh |
| Loại nội dung chỉ vì quá ngắn | Mất mã lỗi, tên API hoặc giá trị cấu hình | Dùng quy tắc theo document type |
| Hash trên văn bản thô | Bỏ sót bản sao khác line ending/whitespace | Chuẩn hóa trước khi hash |
| Dedup chỉ bằng content hash toàn cục | Có thể trộn tenant hoặc phạm vi quyền | Đưa scope/ACL vào dedup key |
| Gộp metadata của bản sao tùy tiện | Sai nguồn gốc hoặc quyền truy cập | Giữ provenance và quy tắc canonical rõ ràng |
| Chỉ dedup sau embedding | Tốn chi phí cho nội dung đã biết là trùng | Dedup trước embedding và bổ sung kiểm tra ở cấp chunk |
| Không version hóa cleaning rule | Khó giải thích vì sao vector thay đổi | Ghi cleaning_version và content_hash |

## Ghi nhớ

- Làm sạch giúp embedding tập trung vào nội dung có giá trị tìm kiếm, giảm nhiễu và chi phí.
- Chuẩn hóa line ending, khoảng trắng và Unicode cần giữ cấu trúc đoạn, bảng và code.
- Boilerplate nên được nhận diện theo nguồn; không xóa máy móc nội dung lặp.
- Nội dung ngắn vẫn có thể rất quan trọng như mã lỗi, tên API và cảnh báo.
- Exact dedup có thể dùng SHA-256 sau chuẩn hóa; near-duplicate cần kỹ thuật và ngưỡng riêng.
- Dedup key phải xét tenant và access scope; không gộp metadata hoặc provenance tùy tiện.
- Làm sạch tài liệu trước chunking và kiểm tra lại chunk sau khi chia.
- Ghi content_hash và cleaning_version để hỗ trợ idempotency, audit và re-embedding.
- Đánh giá rule bằng retrieval metrics, token, số chunk và chi phí trước khi triển khai rộng.
