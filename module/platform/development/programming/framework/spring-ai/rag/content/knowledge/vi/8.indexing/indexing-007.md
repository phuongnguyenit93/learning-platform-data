# Ghi nhận hash nội dung, phiên bản splitter và embedding

Một chỉ mục vector chỉ có thể được tái sử dụng an toàn khi ứng dụng biết các vector được tạo từ nội dung nào và bằng cấu hình nào. Nếu tài liệu nguồn thay đổi, cách chia chunk thay đổi hoặc embedding model được nâng cấp, một số hoặc toàn bộ vector có thể không còn phù hợp. Nếu không ghi nhận dấu vết, ingestion dễ tạo dữ liệu trùng, bỏ sót cập nhật hoặc trộn các vector được tạo bởi những cấu hình khác nhau.

Trong Spring AI RAG, cần quản lý riêng hash của tài liệu nguồn, nội dung đã trích xuất, từng chunk và đầu vào embedding. Đồng thời, cần lưu phiên bản cùng cấu hình của parser/OCR, splitter và embedding model. Các thông tin này giúp xác định khi nào có thể bỏ qua ingestion, khi nào chỉ cần tạo lại chunk và khi nào phải embedding lại toàn bộ dữ liệu.

Bài học này trình bày cách thiết kế fingerprint, metadata và index manifest cho pipeline SPRING_AI_RAG. Mục tiêu là tạo quy trình có thể chạy lại an toàn, tái hiện được kết quả và kiểm soát được việc cập nhật chỉ mục.

## 1. Vì sao cần hash và version?

Giả sử ứng dụng đã nạp một tài liệu chính sách hoàn tiền. Mỗi chunk được chuyển thành vector và ghi vào vector store. Sau đó xảy ra một trong các thay đổi:

- File nguồn được sửa thời hạn từ 30 ngày thành 45 ngày.
- Parser được nâng cấp và trích xuất thêm nội dung trước đây bị bỏ sót.
- OCR đổi phiên bản hoặc bộ ngôn ngữ, khiến văn bản nhận dạng khác đi.
- Splitter đổi kích thước chunk hoặc overlap.
- Embedding model được thay bằng model khác hoặc nhà cung cấp cập nhật model phía sau cùng một tên alias.

Nếu chỉ kiểm tra tên file hoặc thời điểm sửa file, ứng dụng không biết chính xác thay đổi nào ảnh hưởng đến chỉ mục. Nếu cứ chạy vectorStore.add(...), có thể tạo vector trùng. Nếu không chạy lại, vector cũ có thể tiếp tục trả về nội dung đã lỗi thời.

**Hash** là dấu vân tay được tính từ dữ liệu. Với cùng đầu vào và cùng quy tắc chuẩn hóa, thuật toán băm xác định như SHA-256 tạo ra cùng một giá trị. Khi nội dung thay đổi, hash thường thay đổi theo.

**Version** mô tả phiên bản của thành phần hoặc cấu hình đã tạo ra dữ liệu, ví dụ splitter-v3 hoặc định danh revision của embedding model. Version giúp con người đọc và quản lý thay đổi.

**Fingerprint** kết hợp các thuộc tính có ảnh hưởng đến kết quả thành một mã nhận diện cấu hình. Ví dụ splitter fingerprint có thể gồm tên splitter, phiên bản thuật toán, tokenizer, chunk size, overlap và quy tắc giữ dấu phân cách.

Hash và version bổ sung cho nhau. Version có thể được đặt lại hoặc quên tăng khi cấu hình thay đổi; fingerprint từ các tham số thực tế giúp phát hiện sự khác biệt. Hash nội dung cho biết dữ liệu thay đổi, còn fingerprint cho biết cách dữ liệu được xử lý thay đổi.

## 2. Phân biệt các loại hash trong ingestion

Không nên dùng một hash duy nhất cho toàn bộ pipeline. Mỗi lớp dữ liệu có mục đích kiểm tra riêng.

| Dấu vân tay | Đầu vào được băm | Dùng để xác định |
|---|---|---|
| sourceHash | Byte của file nguồn | File gốc có thay đổi hay không |
| extractedTextHash | Văn bản sau parser/OCR | Kết quả trích xuất có thay đổi hay không |
| normalizedTextHash | Văn bản sau chuẩn hóa | Nội dung chuẩn bị cho chunking có thay đổi hay không |
| chunkContentHash | Nội dung của từng chunk | Chunk cụ thể có thay đổi hay không |
| embeddingInputHash | Chuỗi thực tế gửi cho embedding model | Đầu vào embedding có thay đổi hay không |
| splitterFingerprint | Tên, version và cấu hình splitter | Quy tắc chia chunk có thay đổi hay không |
| embeddingFingerprint | Provider, model revision, dimensions và tham số liên quan | Cách tạo vector có thay đổi hay không |
| pipelineFingerprint | Các fingerprint của parser, normalizer, splitter và embedding | Cấu hình pipeline tổng thể có thay đổi hay không |

Các hash có thể được lưu trong metadata của Document hoặc trong một ingestion registry riêng. Với hệ thống lớn, registry thường phù hợp hơn để lưu trạng thái của tài liệu, phiên bản index, lỗi từng bước và lịch sử chạy. Vector metadata nên giữ các trường cần cho retrieval, lọc và citation.

### Vì sao cần cả sourceHash và extractedTextHash?

Một file có thể thay đổi metadata bên ngoài nhưng nội dung trích xuất vẫn giống nhau. Ngược lại, parser mới có thể trích xuất thêm nội dung từ cùng một file dù sourceHash không đổi. Hai hash giúp phân biệt thay đổi của file với thay đổi của quá trình đọc.

Ví dụ:

- sourceHash đổi: file byte đã thay đổi; cần đọc lại.
- sourceHash giữ nguyên nhưng extractedTextHash đổi: parser/OCR hoặc cấu hình đọc đã đổi; cần xem xét tạo lại các bước sau.
- extractedTextHash giữ nguyên nhưng splitterFingerprint đổi: nội dung nguồn giống nhau, cách chia chunk thay đổi.
- chunkContentHash giữ nguyên nhưng embeddingFingerprint đổi: văn bản chunk giống nhau, vector cần được tạo lại theo model mới.

## 3. Chuẩn hóa đầu vào trước khi tính hash

Hash chỉ có ý nghĩa khi quy tắc chuẩn hóa được xác định. Hai chuỗi nhìn giống nhau có thể khác byte vì line ending, Unicode hoặc khoảng trắng. Ngược lại, chuẩn hóa quá mạnh có thể làm hai nội dung khác ý nghĩa trở thành giống nhau.

Với văn bản tiếng Việt, cần chú ý Unicode. Một ký tự có dấu có thể được biểu diễn dưới dạng ký tự dựng sẵn hoặc ký tự cơ sở đi kèm dấu kết hợp. Chuẩn hóa Unicode NFC giúp các dạng tương đương có biểu diễn nhất quán hơn.

Một quy tắc chuẩn hóa thận trọng có thể:

1. Chuẩn hóa line ending về LF.
2. Chuẩn hóa Unicode về NFC.
3. Giữ nguyên chữ hoa/chữ thường, dấu câu, chữ số, đơn vị và phủ định.
4. Chỉ loại khoảng trắng đầu/cuối hoặc khoảng trắng lặp nếu đã xác định chúng không mang ý nghĩa.
5. Ghi version của quy tắc chuẩn hóa.

Không nên lowercase toàn bộ văn bản, xóa dấu tiếng Việt, bỏ dấu câu hoặc thay O thành 0 chỉ để tăng số lượng bản ghi được coi là trùng. Các thay đổi đó có thể làm sai mã định danh, biểu thức, tên riêng và điều kiện chính sách.

Ví dụ chuẩn hóa tối thiểu trong Java:

~~~java
static String normalizeForHash(String text) {
    String lineEndings = text
        .replace("\r\n", "\n")
        .replace('\r', '\n');

    return Normalizer.normalize(
        lineEndings,
        Normalizer.Form.NFC
    );
}
~~~

Quy tắc trên chỉ chuẩn hóa line ending và Unicode, không sửa nội dung. Nếu ứng dụng còn chuẩn hóa khoảng trắng hoặc loại header/footer, hãy triển khai thành bước riêng có version và kiểm thử bằng tài liệu mẫu.

## 4. Tạo SHA-256 ổn định trong Java

MessageDigest của Java cung cấp SHA-256. Khi băm nhiều trường metadata, không nên nối chuỗi tùy ý bằng dấu phân cách có thể xuất hiện trong dữ liệu. Hãy mã hóa từng trường có độ dài rõ ràng trước khi đưa vào digest.

~~~java
static String sha256Fields(String... fields) {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        for (String field : fields) {
            byte[] bytes = Objects.requireNonNullElse(field, "")
                .getBytes(StandardCharsets.UTF_8);

            byte[] length = ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array();

            digest.update(length);
            digest.update(bytes);
        }

        return HexFormat.of().formatHex(digest.digest());
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException(
            "SHA-256 is not available",
            exception
        );
    }
}
~~~

Các import cần thiết:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.HexFormat;
import java.util.Objects;
~~~

SHA-256 không cần secret key và phù hợp để nhận diện thay đổi nội dung. Nếu cần bảo vệ tính toàn vẹn trước một bên có thể chủ động sửa cả dữ liệu lẫn hash, cần cơ chế xác thực như HMAC hoặc chữ ký số cùng khóa được quản lý riêng. Hash thông thường không chứng minh nguồn tài liệu đáng tin cậy.

### Tính hash file nguồn

Hash file nên được tính trên byte gốc trước khi parser hoặc OCR xử lý. Với file lớn, đọc theo stream để không nạp toàn bộ file vào bộ nhớ.

~~~java
static String sha256File(Path path) throws IOException {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(path);
             DigestInputStream digestInput =
                 new DigestInputStream(input, digest)) {
            digestInput.transferTo(OutputStream.nullOutputStream());
        }

        return HexFormat.of().formatHex(digest.digest());
    }
    catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException(
            "SHA-256 is not available",
            exception
        );
    }
}
~~~

Đoạn mã sử dụng DigestInputStream, Files, Path, InputStream, OutputStream và IOException. transferTo cùng OutputStream.nullOutputStream có trong các phiên bản Java mới; nếu dự án dùng Java cũ hơn, thay bằng vòng lặp đọc buffer.

## 5. Fingerprint của splitter

Splitter quyết định ranh giới và nội dung của mỗi chunk. Vì vậy, chỉ lưu một nhãn như splitter-v1 là chưa đủ nếu các tham số thực tế có thể thay đổi mà nhãn không đổi.

Một splitter fingerprint nên bao gồm các yếu tố ảnh hưởng đến kết quả:

| Thuộc tính | Ví dụ | Lý do cần ghi |
|---|---|---|
| Tên implementation | TokenTextSplitter | Biết thuật toán được dùng |
| Phiên bản thư viện | spring-ai-x.y.z | Hành vi có thể đổi giữa phiên bản |
| Phiên bản quy tắc ứng dụng | splitter-policy-v3 | Ghi nhận logic tùy chỉnh |
| Tokenizer | Tên và revision tokenizer | Cùng số token có thể khác theo tokenizer |
| Chunk size | 600 token | Quyết định kích thước mục tiêu |
| Overlap | 80 token | Quyết định phần ngữ cảnh lặp |
| Min chunk | 200 ký tự | Quyết định xử lý đoạn ngắn |
| Separator policy | Giữ hoặc bỏ dấu phân cách | Ảnh hưởng văn bản đầu ra |
| Metadata policy | Các trường được sao chép/gắn thêm | Ảnh hưởng truy vết và lọc |

Ví dụ tạo fingerprint từ cấu hình:

~~~java
String splitterFingerprint = sha256Fields(
    "TokenTextSplitter",
    "spring-ai-version-x.y.z",
    "splitter-policy-v3",
    "tokenizer-name@revision",
    "chunkSize=600",
    "overlap=80",
    "minChunkSizeChars=200",
    "keepSeparator=true",
    "metadataPolicy=source-version-section-v2"
);
~~~

Các giá trị trên chỉ minh họa cấu hình. Trong ứng dụng, lấy chúng từ cấu hình thực tế đã được bind vào bean, không duy trì một chuỗi fingerprint riêng có thể lệch với tham số đang chạy.

Khi thay chunk size hoặc overlap, fingerprint phải đổi. Khi chỉ đổi tên biến Java nhưng hành vi không đổi, fingerprint không nhất thiết phải đổi. Mục tiêu là mô tả hành vi tạo chunk chứ không phải mọi thay đổi trong mã nguồn.

## 6. Fingerprint của embedding model

Vector chỉ có thể so sánh trực tiếp khi chúng thuộc cùng không gian biểu diễn và có cách xử lý tương thích. Không nên ghi vector từ nhiều embedding model khác nhau vào cùng một index chỉ vì chúng có cùng số chiều.

Một embedding fingerprint nên ghi:

- Provider hoặc dịch vụ cung cấp model.
- Tên model và revision cụ thể nếu có.
- Số chiều vector (dimensions).
- Loại đầu vào/task type nếu provider phân biệt query và document embedding.
- Tham số chuẩn hóa vector hoặc truncate dimensions nếu có.
- Phiên bản adapter/configuration của ứng dụng.
- Các tham số ảnh hưởng trực tiếp đến nội dung gửi model.

Ví dụ:

~~~java
String embeddingFingerprint = sha256Fields(
    "provider-name",
    "embedding-model-name",
    "model-revision-2026-01",
    "dimensions=1024",
    "document-task-type=RETRIEVAL_DOCUMENT",
    "normalize=false",
    "embedding-adapter-v2"
);
~~~

Tên model dạng alias có thể trỏ đến revision khác ở phía nhà cung cấp. Nếu provider công bố revision hoặc model snapshot, hãy ghi nhận. Nếu không có revision ổn định, ghi ngày kiểm tra/cấu hình triển khai và coi việc thay đổi model phía provider là một rủi ro cần đánh giá.

Không đưa API key, access token hoặc secret vào fingerprint hay metadata. Chỉ lưu tên provider, model và các tham số kỹ thuật không bí mật.

### Phân biệt chunk hash và embedding input hash

Đầu vào embedding có thể không hoàn toàn giống nội dung chunk. Ứng dụng có thể thêm prefix, tiêu đề, task instruction hoặc metadata đã chọn trước khi gọi model. Vì vậy:

- chunkContentHash băm nội dung chunk được lưu.
- embeddingInputHash băm chính xác chuỗi được gửi đến embedding model.
- embeddingFingerprint mô tả model và cấu hình tạo vector.

Nếu prefix hoặc cách tạo embedding input đổi, embeddingInputHash sẽ đổi ngay cả khi chunk không đổi. Nếu model đổi nhưng đầu vào giữ nguyên, embeddingFingerprint đổi. Hai thông tin này giúp quyết định có cần tạo vector mới hay không.

## 7. Pipeline fingerprint và index manifest

Pipeline fingerprint là dấu vân tay của toàn bộ các bước ảnh hưởng đến vector đã lưu. Nó có thể được tạo từ các fingerprint thành phần:

~~~java
String pipelineFingerprint = sha256Fields(
    "reader=tika-reader-v2",
    "ocr=tesseract-vie-eng-v1",
    "normalizer=text-normalizer-v3",
    "splitter=" + splitterFingerprint,
    "embedding=" + embeddingFingerprint
);
~~~

Không phải mọi hệ thống đều cần một fingerprint duy nhất. Việc lưu riêng các thành phần thường hữu ích hơn khi cần biết chính xác bước nào thay đổi. Pipeline fingerprint giúp so sánh nhanh hai lần chạy; manifest vẫn cần giữ các trường cấu thành.

Một index manifest có thể chứa:

~~~json
{
  "indexName": "policies-v4",
  "corpusVersion": "corpus-2026-11",
  "readerVersion": "tika-reader-v2",
  "normalizerVersion": "text-normalizer-v3",
  "splitter": {
    "name": "TokenTextSplitter",
    "fingerprint": "sha256:..."
  },
  "embedding": {
    "provider": "provider-name",
    "model": "embedding-model-name",
    "revision": "model-revision-2026-01",
    "dimensions": 1024,
    "fingerprint": "sha256:..."
  },
  "pipelineFingerprint": "sha256:...",
  "createdAt": "2026-11-28T10:00:00Z"
}
~~~

Đây là cấu trúc minh họa. Manifest có thể lưu trong cơ sở dữ liệu quản lý ingestion hoặc một kho cấu hình có version. Trường createdAt dùng để theo dõi lần tạo, không đưa timestamp vào fingerprint vì hai lần chạy cùng cấu hình không nên có fingerprint khác nhau chỉ do thời gian.

## 8. Gắn hash và version vào Document metadata

Các trường metadata cần đủ để nhận diện chunk và truy ngược nguồn. Ví dụ:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("docId", "POLICY-REFUND-001");
metadata.put("source", "policies/refund-policy.pdf");
metadata.put("sourceVersion", "3");
metadata.put("sourceHash", sourceHash);
metadata.put("normalizedTextHash", normalizedTextHash);
metadata.put("splitterVersion", "splitter-policy-v3");
metadata.put("splitterFingerprint", splitterFingerprint);
metadata.put("embeddingFingerprint", embeddingFingerprint);
metadata.put("pipelineFingerprint", pipelineFingerprint);
metadata.put("chunkIndex", 0);
metadata.put("chunkContentHash", chunkContentHash);
metadata.put("embeddingInputHash", embeddingInputHash);
~~~

Tạo Document với ID ổn định theo overload mà phiên bản Spring AI của dự án hỗ trợ:

~~~java
Document chunk = new Document(
    chunkId,
    chunkText,
    metadata
);
~~~

Sau khi chuẩn bị danh sách Document, có thể ghi bằng VectorStore:

~~~java
vectorStore.add(chunks);
~~~

VectorStore và metadata filter có những giới hạn khác nhau tùy implementation. Cần kiểm tra kiểu dữ liệu, độ dài giá trị, khả năng upsert và cách backend xử lý ID trùng. Nếu vector store không phù hợp để lưu mọi trường fingerprint, giữ các thông tin đầy đủ trong manifest/registry và chỉ sao chép các trường cần thiết vào metadata của vector.

Không dùng metadata của vector store làm nguồn trạng thái duy nhất nếu backend không hỗ trợ truy vấn và cập nhật trạng thái ingestion đáng tin cậy. Registry nên lưu tài liệu nào đã xử lý, phiên bản nào đang active, chunk nào đã ghi và batch nào còn lỗi.

## 9. Tạo chunk ID ổn định và chạy ingestion idempotent

Một lần ingestion có thể bị retry sau timeout hoặc chạy lại theo lịch. Nếu mỗi lần đều tạo UUID ngẫu nhiên cho chunk, vector store có thể lưu nhiều bản sao dù nội dung không thay đổi.

Chunk ID nên được tạo xác định từ các trường có ý nghĩa. Ví dụ:

~~~java
String chunkId = sha256Fields(
    "POLICY-REFUND-001",
    "source-version-3",
    splitterFingerprint,
    "section=refund-period",
    "chunkIndex=0",
    chunkContentHash
);
~~~

Với cùng tài liệu, phiên bản, splitter và chunk đầu ra, ID sẽ giống nhau. Nếu nội dung hoặc cấu hình splitter thay đổi, ID sẽ thay đổi. Khi triển khai thật, cần chọn quy tắc ID phù hợp với vòng đời tài liệu và khả năng upsert/delete của vector store.

Idempotency nghĩa là chạy lại cùng một đầu vào và cấu hình không tạo thêm bản ghi trùng hoặc thay đổi kết quả ngoài dự kiến. Có thể thực hiện theo trình tự:

1. Tính sourceHash và tra registry theo docId.
2. Nếu sourceHash, parser/OCR fingerprint và normalizer fingerprint không đổi, có thể bỏ qua bước đọc/chuẩn hóa nếu kết quả trước đó còn hợp lệ.
3. Nếu extracted text không đổi và splitter fingerprint không đổi, tái sử dụng chunk đã lưu.
4. Nếu chunk đầu ra không đổi và embedding fingerprint cùng embedding input hash không đổi, không cần gọi embedding model lại.
5. Upsert theo chunk ID ổn định hoặc ghi vào index/namespace có version.
6. Ghi trạng thái batch và manifest sau khi xác nhận thao tác lưu thành công.

Không đánh dấu tài liệu hoàn tất chỉ vì đã gửi request đến vector store. Cần xác nhận kết quả ghi theo khả năng của backend, ghi số lượng thành công/thất bại và có cơ chế tiếp tục từ batch lỗi.

## 10. Quyết định xử lý khi có thay đổi

Bảng dưới đây là quy tắc định hướng. Hệ thống có thể cần xử lý thêm tùy khả năng của parser, vector store và provider.

| Thay đổi | Các bước cần chạy lại | Có cần embedding lại? |
|---|---|---|
| File nguồn đổi | Đọc lại, transform và cập nhật index | Có với chunk có đầu vào thay đổi |
| Parser/OCR hoặc cấu hình trích xuất đổi | Trích xuất lại, chuẩn hóa, chia chunk | Có nếu nội dung chunk hoặc embedding input đổi |
| Quy tắc chuẩn hóa đổi | Chuẩn hóa lại, chia chunk và cập nhật index | Có nếu embedding input đổi |
| Splitter version hoặc tham số đổi | Chia chunk lại, tạo ID mới, ghi index mới | Có cho các chunk mới |
| Embedding model/revision đổi | Giữ hoặc tái tạo chunk, tạo vector bằng model mới | Có cho toàn bộ chunk cần phục vụ trong index mới |
| Dimensions hoặc loại vector đổi | Tạo schema/index tương thích và embedding lại | Có |
| Chỉ metadata mô tả đổi | Cập nhật metadata nếu backend hỗ trợ an toàn | Thường không, nếu embedding input giữ nguyên |
| Prompt sinh câu trả lời đổi | Không cần chạy ingestion | Không |
| Top-k hoặc reranking đổi | Không cần chạy ingestion | Không, trừ khi thay embedding query model |

Điểm quan trọng là so sánh cả hash đầu vào lẫn fingerprint của model. Nếu chunkContentHash giữ nguyên nhưng embeddingFingerprint đổi, vector cũ không được coi là tương thích. Nếu model giữ nguyên nhưng embeddingInputHash đổi do prefix hoặc nội dung thay đổi, cũng cần tạo vector mới.

## 11. Tái lập chỉ mục khi splitter hoặc embedding thay đổi

Khi splitter đổi, số lượng và ranh giới chunk có thể thay đổi. Khi embedding model đổi, không gian vector có thể thay đổi. Thay trực tiếp từng phần trong index đang phục vụ truy vấn có thể khiến index tạm thời chứa dữ liệu không đồng nhất.

Một chiến lược an toàn là tạo index mới theo kiểu blue/green:

~~~mermaid
flowchart TD
    A["Index đang active: v1"] --> B["Nhận thay đổi cấu hình"]
    B --> C["Tạo index staging: v2"]
    C --> D["Reprocess corpus và tạo embedding"]
    D --> E["Kiểm tra số chunk, fingerprint và lỗi"]
    E --> F["Chạy retrieval evaluation"]
    F --> G{"Đạt tiêu chí?"}
    G -->|Có| H["Chuyển alias/route sang v2"]
    G -->|Không| I["Giữ v1 active, sửa lỗi v2"]
    H --> J["Theo dõi và giữ khả năng rollback"]
    J --> K["Thu hồi v1 sau thời hạn lưu"]
~~~

Các bước nên có:

1. Tạo index/namespace mới với cấu hình vector phù hợp.
2. Ghi manifest của cấu hình mới trước khi nạp.
3. Chạy ingestion theo batch, lưu trạng thái và lỗi.
4. Kiểm tra số tài liệu, số chunk, metadata bắt buộc và fingerprint.
5. Chạy bộ câu hỏi đánh giá retrieval, citation và câu trả lời.
6. Chuyển alias hoặc cấu hình định tuyến sang index mới sau khi đạt tiêu chí.
7. Theo dõi lỗi và chất lượng sau chuyển đổi; giữ index cũ trong thời gian rollback.
8. Xóa index cũ theo chính sách lưu trữ sau khi xác nhận ổn định.

Nếu vector store không hỗ trợ alias, có thể dùng cấu hình index active trong ứng dụng hoặc một lớp định tuyến. Không chuyển traffic trước khi index mới được kiểm tra đầy đủ.

## 12. Quan sát và kiểm toán lịch sử ingestion

Mỗi lần chạy nên có ingestionRunId và lưu các dữ kiện cần thiết để tái hiện:

| Trường | Mục đích |
|---|---|
| ingestionRunId | Định danh lần chạy |
| docId và sourceVersion | Tài liệu được xử lý |
| sourceHash | Dấu vân tay file nguồn |
| extractedTextHash | Dấu vân tay kết quả parser/OCR |
| splitterFingerprint | Cấu hình chia chunk |
| embeddingFingerprint | Cấu hình embedding |
| pipelineFingerprint | Cấu hình pipeline tổng |
| inputDocumentCount | Số Document đầu vào |
| outputChunkCount | Số chunk sau biến đổi |
| embeddedCount | Số chunk đã tạo vector |
| writtenCount / failedCount | Số bản ghi ghi thành công và lỗi |
| startedAt / completedAt | Thời gian thực hiện |
| status / errorCode | Trạng thái và nguyên nhân lỗi |

Không ghi API key, access token hoặc nội dung tài liệu nhạy cảm vào log. Hash không phải kỹ thuật ẩn danh: với nội dung có miền giá trị nhỏ hoặc dễ đoán, người có hash có thể thử băm các giá trị ứng viên để so sánh. Hạn chế quyền đọc registry và cân nhắc dùng HMAC nếu cần chống giả mạo dấu vân tay trong môi trường có đối thủ chủ động.

Các chỉ số vận hành hữu ích gồm:

- Tỷ lệ tài liệu không thay đổi và được bỏ qua.
- Tỷ lệ tài liệu phải parse lại hoặc OCR lại.
- Số chunk thay đổi sau mỗi phiên bản splitter.
- Số embedding được tái sử dụng và số embedding phải tạo mới.
- Thời gian và chi phí theo từng chặng.
- Số lần retry, lỗi upsert và lỗi xóa dữ liệu cũ.

Nhờ đó, nhóm phát triển có thể phân biệt một lần ingestion chậm do OCR, do embedding provider hay do vector store.

## 13. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Nội dung đổi nhưng ingestion bị bỏ qua | Chỉ kiểm tra tên file hoặc timestamp | So sánh sourceHash và extractedTextHash |
| Cùng tài liệu có nhiều vector trùng | Chunk ID tạo ngẫu nhiên hoặc add không có chiến lược idempotency | Dùng ID xác định và upsert theo backend |
| Splitter đổi nhưng vector cũ vẫn được dùng | Không lưu splitter fingerprint | So sánh fingerprint và tạo index mới khi cần |
| Embedding model đổi nhưng vẫn query cùng index | Không ghi model revision/dimensions | Tách index theo embedding fingerprint |
| Hash thay đổi liên tục dù nội dung giống | Quy tắc chuẩn hóa không ổn định hoặc serializer không xác định | Chuẩn hóa có version và băm dữ liệu theo thứ tự xác định |
| Xóa tài liệu nhưng chunk cũ còn trong kết quả | Không có registry docId/version sang chunk ID | Duy trì mapping để xóa có mục tiêu |
| Metadata cho biết cấu hình mới nhưng vector là cũ | Cập nhật metadata mà không tạo lại embedding | Ghi fingerprint theo kết quả đã xác nhận, không cập nhật trước khi xử lý xong |
| Tái index dở dang làm truy vấn thiếu dữ liệu | Ghi đè index active theo từng batch | Dùng staging index và chuyển đổi sau đánh giá |

Một nguyên tắc quan trọng: metadata chỉ được ghi nhận trạng thái mới sau khi thao tác tương ứng thành công. Nếu cập nhật fingerprint trước rồi job lỗi giữa chừng, lần chạy tiếp theo có thể tưởng vector đã được tạo bằng cấu hình mới dù thực tế vẫn là vector cũ.

## 14. Bài thực hành: theo dõi một tài liệu qua hai phiên bản

Dùng một tài liệu chính sách giả lập có mã POLICY-REFUND-001.

1. Lưu file phiên bản 1 và tính sourceHash.
2. Đọc bằng parser, chuẩn hóa văn bản và tính extractedTextHash cùng normalizedTextHash.
3. Chia bằng TokenTextSplitter với cấu hình đã đặt tên; tạo splitterFingerprint.
4. Tính chunkContentHash, embeddingInputHash và chunkId cho từng chunk.
5. Tạo vector bằng embedding model đã cấu hình; ghi embeddingFingerprint và manifest.
6. Chạy lại ingestion không thay đổi gì; xác nhận số chunk/vector không tăng và embedding không bị gọi lại ngoài dự kiến.
7. Sửa một câu trong tài liệu, tạo phiên bản 2; xác nhận sourceHash và các hash nội dung liên quan thay đổi.
8. Đổi chunk size hoặc overlap; xác nhận splitterFingerprint đổi và chunk được tạo lại.
9. Đổi embedding model revision trong index thử nghiệm; xác nhận embeddingFingerprint đổi và vector được tạo lại.
10. Nạp phiên bản mới vào staging index, chạy câu hỏi kiểm chứng và chỉ chuyển active khi đạt tiêu chí.
11. Kiểm tra registry có thể truy vết từ docId đến sourceHash, chunk ID và fingerprint của vector.
12. Thử một batch thất bại giữa chừng; xác nhận lần retry không đánh dấu nhầm trạng thái hoàn tất và không tạo bản ghi trùng.

Bài thực hành đạt khi người học giải thích được hash nào thay đổi sau từng thao tác, bước nào cần chạy lại, vector nào được tái sử dụng, vector nào phải tạo mới và cách khôi phục index cũ khi index mới không đạt chất lượng.

## 15. Checklist trước khi phát hành một index

- [ ] Có sourceHash cho file gốc và hash riêng cho kết quả trích xuất/chuẩn hóa.
- [ ] Quy tắc chuẩn hóa văn bản có version và được kiểm thử với Unicode tiếng Việt.
- [ ] Splitter fingerprint chứa implementation, version, tokenizer và tham số thực tế.
- [ ] Embedding fingerprint chứa provider, model revision, dimensions và tham số liên quan.
- [ ] Không có secret trong fingerprint hoặc metadata.
- [ ] Mỗi chunk có ID ổn định, content hash và provenance.
- [ ] Embedding input hash phản ánh đúng chuỗi được gửi đến model.
- [ ] Registry lưu manifest, trạng thái batch và mapping docId/version đến chunk ID.
- [ ] Retry cùng đầu vào không tạo vector trùng.
- [ ] Thay đổi splitter hoặc embedding được xử lý theo chính sách reindex rõ ràng.
- [ ] Index mới được kiểm tra số lượng, metadata và bộ câu hỏi retrieval trước khi active.
- [ ] Có khả năng rollback và thời hạn thu hồi index cũ.
- [ ] Log không làm lộ nội dung nhạy cảm hoặc thông tin xác thực.

Hash nội dung, splitter fingerprint và embedding fingerprint tạo nên dấu vết cần thiết để hiểu một vector được sinh ra từ đâu và bằng cấu hình nào. Khi các thông tin này được quản lý cùng manifest, ID ổn định và quy trình reindex có kiểm soát, SPRING_AI_RAG có thể cập nhật chỉ mục chính xác, tránh xử lý lại không cần thiết và tái hiện được chất lượng retrieval giữa các lần triển khai.

