# Ảnh hưởng của dữ liệu trùng lặp đến danh sách kết quả

Trong ứng dụng Spring AI, VectorStore tìm các Document có vector gần với vector truy vấn theo metric đã cấu hình. Khi kho dữ liệu chứa nhiều bản sao của cùng một nội dung, danh sách kết quả có thể bị chiếm bởi những bản ghi gần như giống hệt nhau. Người dùng nhận được ít thông tin mới hơn dù hệ thống đã lấy đủ top-k kết quả.

Dữ liệu trùng lặp còn làm tăng số vector, dung lượng chỉ mục, chi phí embedding và thời gian bảo trì. Trong hệ thống RAG, nhiều bản sao của cùng một đoạn có thể chiếm hết context, khiến mô hình sinh câu trả lời nhìn thấy một bằng chứng lặp lại nhiều lần nhưng thiếu các góc nhìn hoặc chi tiết bổ sung.

Để xử lý đúng, cần phân biệt bản sao chính xác, nội dung gần trùng và những tài liệu chỉ nói về cùng một chủ đề. Không phải hai tài liệu tương tự về ngữ nghĩa đều là bản sao có thể xóa. Bài viết trình bày nguyên nhân, tác động đến ranking, cách phát hiện và loại bỏ trùng lặp ở ingestion hoặc retrieval, đồng thời bảo toàn nguồn gốc, phiên bản và quyền truy cập.

## 1. Dữ liệu trùng lặp trong VectorStore là gì?

Một bản ghi trong VectorStore thường chứa ID, nội dung Document, metadata và vector embedding. Trùng lặp có thể xuất hiện ở từng lớp dữ liệu khác nhau.

### 1.1. Bản sao chính xác (exact duplicate)

Hai bản ghi là bản sao chính xác khi nội dung có ý nghĩa giống hệt nhau sau một quy tắc chuẩn hóa được xác định trước.

Ví dụ:

~~~text
Document A:
"Spring AI cung cấp EmbeddingModel để tạo vector."

Document B:
"Spring AI cung cấp EmbeddingModel để tạo vector."
~~~

Hai bản ghi có thể đến từ hai file khác nhau hoặc từ hai lần ingest cùng một file. Nếu nội dung và cách tạo embedding giống nhau, chúng thường tạo ra vector giống nhau hoặc gần như giống nhau.

### 1.2. Bản sao do ingest lặp lại

Một tài liệu có thể được ingest nhiều lần do:

- Job chạy lại sau timeout.
- Người vận hành kích hoạt lại ingestion mà không kiểm tra trạng thái cũ.
- Hệ thống nguồn phát lại cùng một sự kiện.
- Một batch được ghi thành công nhưng checkpoint chưa kịp cập nhật.
- Quy trình đồng bộ không có ID ổn định hoặc cơ chế upsert.

Nếu mỗi lần ingest tạo ID ngẫu nhiên mới, VectorStore có thể lưu nhiều bản ghi cùng nội dung. Đây là nguyên nhân thường gặp khiến số vector tăng dù số tài liệu nguồn không đổi.

### 1.3. Nội dung gần trùng (near duplicate)

Hai tài liệu gần trùng có nội dung phần lớn giống nhau nhưng có một số khác biệt:

- Khác khoảng trắng, xuống dòng hoặc định dạng.
- Một bản có thêm tiêu đề hoặc footer.
- Có một vài câu được chỉnh sửa.
- Khác ngày cập nhật hoặc số phiên bản.
- Hai chunk chồng lấn một phần do cấu hình overlap.
- Một tài liệu là bản rút gọn hoặc bản sao có thêm metadata.

Ví dụ:

~~~text
Bản A:
"Để tạo embedding, inject EmbeddingModel rồi gọi embed(text)."

Bản B:
"Trong Spring AI, có thể inject EmbeddingModel và gọi
embed(text) để tạo embedding."
~~~

Câu chữ khác nhau nhưng ý nghĩa và phần lớn nội dung tương đương. Embedding model có thể đưa hai đoạn đến gần nhau trong không gian vector.

### 1.4. Tài liệu tương tự nhưng không phải bản sao

Hai tài liệu có thể nói về cùng một chủ đề nhưng chứa thông tin khác nhau:

- Hướng dẫn cấu hình Spring AI phiên bản 1.x và 2.x.
- Hai quy trình triển khai có điều kiện môi trường khác nhau.
- Hai bài giải thích cùng một API nhưng một bài nêu giới hạn và bài kia nêu ví dụ.
- Hai tài liệu chính sách có hiệu lực ở các thời điểm khác nhau.

Không nên xóa một tài liệu chỉ vì cosine similarity cao. Khác biệt về phiên bản, phạm vi áp dụng, quyền truy cập hoặc ngày hiệu lực có thể rất quan trọng.

### 1.5. Phân biệt trùng nội dung và trùng định danh

Hai file có tên giống nhau không nhất thiết có cùng nội dung. Ngược lại, hai file tên khác nhau có thể chứa cùng một nội dung.

Vì vậy, không nên dùng riêng tên file, đường dẫn hoặc tiêu đề làm tiêu chí duy nhất để kết luận trùng lặp. Cần xác định rõ ứng dụng đang muốn phát hiện:

- Cùng một nguồn được ingest nhiều lần.
- Cùng nội dung xuất hiện ở nhiều nguồn.
- Hai chunk có phần văn bản giống nhau.
- Hai phiên bản tài liệu chỉ khác một số chi tiết.
- Các kết quả retrieval lặp lại trong cùng một truy vấn.

## 2. Vì sao bản sao xuất hiện trong pipeline Spring AI?

Trùng lặp có thể phát sinh ở nhiều bước:

~~~text
Nguồn dữ liệu
    |
    +--> Hai file chứa cùng nội dung
    |
    +--> Một file được ingest lại
    |
    v
DocumentReader
    |
    +--> Parser lặp header/footer
    +--> Nhiều nguồn tạo Document giống nhau
    |
    v
Chunking
    |
    +--> Chunk overlap
    +--> Ranh giới chunk thay đổi
    |
    v
EmbeddingModel
    |
    v
VectorStore
    |
    +--> ID mới cho mỗi lần ghi
    +--> Retry sau khi ghi thành công
    +--> Không xóa chunk của phiên bản cũ
    |
    v
Danh sách kết quả có bản sao
~~~

Một số nguyên nhân cụ thể:

| Nguyên nhân | Biểu hiện | Hướng kiểm tra |
|---|---|---|
| Ingest lặp | Cùng nội dung có nhiều ID | So sánh content hash và lịch sử job |
| ID ngẫu nhiên | Mỗi lần ingest tạo bản ghi mới | Kiểm tra quy tắc tạo ID |
| Checkpoint sai | Batch đã ghi bị chạy lại | Đối chiếu trạng thái batch và cursor |
| Đồng bộ nguồn lặp | Một sự kiện được xử lý nhiều lần | Kiểm tra event ID hoặc source version |
| Chunk overlap lớn | Nhiều đoạn liền kề chứa phần nội dung lặp | Kiểm tra chunk size và overlap |
| Parser lặp nội dung | Header/footer xuất hiện trong nhiều Document | Kiểm tra kết quả extraction |
| Không xóa revision cũ | Phiên bản cũ và mới cùng được truy xuất | Kiểm tra vòng đời tài liệu |
| Nhiều nguồn sao chép | Cùng nội dung nằm ở nhiều file/URL | So sánh fingerprint trên phạm vi cho phép |

Cần xác định trùng lặp xuất hiện từ nguồn, từ extraction, từ chunking hay từ thao tác ghi. Nếu chỉ lọc kết quả ở cuối truy vấn, số vector thừa vẫn tồn tại và tiếp tục gây chi phí.

## 3. Bản sao làm thay đổi danh sách kết quả như thế nào?

### 3.1. Top-k bị chiếm bởi cùng một nội dung

Giả sử người dùng hỏi về cách cấu hình EmbeddingModel. VectorStore trả về top-5:

| Thứ hạng | Kết quả | Nội dung |
|---:|---|---|
| 1 | doc-A-01 | Hướng dẫn inject EmbeddingModel |
| 2 | doc-B-07 | Bản sao của hướng dẫn inject EmbeddingModel |
| 3 | doc-C-02 | Cùng nội dung từ file được ingest lần hai |
| 4 | doc-D-03 | Cách cấu hình API key |
| 5 | doc-E-01 | Ví dụ tạo embedding bằng Java |

Ba vị trí đầu gần như chỉ cung cấp một thông tin. Người dùng nhận được hai tài liệu bổ sung ở vị trí 4 và 5, trong khi có thể còn nhiều đoạn liên quan khác bị đẩy xuống ngoài top-5.

Nếu loại bản sao trước khi xếp hạng hoặc khử trùng lặp trong candidate set, danh sách có thể trở nên đa dạng hơn.

### 3.2. Giảm độ đa dạng nguồn và chủ đề

Bản sao có thể đến từ cùng một tài liệu, cùng một website hoặc cùng một lần phát hành. Khi nhiều bản sao nằm trong top-k:

- Ít nguồn độc lập được hiển thị.
- Các khía cạnh khác nhau của câu hỏi có thể bị bỏ sót.
- Một tài liệu được sao chép nhiều nơi có thể chiếm ưu thế trong kết quả.
- Người dùng phải tự nhận ra các kết quả lặp để bỏ qua.

Độ đa dạng không phải lúc nào cũng đồng nghĩa với việc lấy nhiều nguồn khác nhau. Với một câu hỏi hẹp, nhiều đoạn trong cùng tài liệu có thể cần thiết. Mục tiêu là tránh lặp thông tin mà vẫn giữ các đoạn bổ sung có giá trị.

### 3.3. Bằng chứng trong context RAG bị lặp

Nếu top-k được đưa thẳng vào prompt, các bản sao sẽ chiếm token context. Ví dụ, ba chunk gần như giống nhau có thể tiêu thụ ba lần dung lượng để nói cùng một điều.

Hệ quả:

- Context còn ít chỗ cho bằng chứng khác.
- Mô hình sinh có thể nhấn mạnh quá mức một khẳng định chỉ vì nó xuất hiện nhiều lần.
- Các chi tiết bổ sung hoặc ngoại lệ có thể bị đẩy ra ngoài context.
- Chi phí token của bước generation tăng.
- Câu trả lời có thể lặp ý hoặc trích dẫn nhiều nguồn sao chép cùng một nội dung.

Nhiều bản sao không phải là nhiều bằng chứng độc lập. Nếu ba trang web sao chép cùng một tài liệu gốc, việc chúng cùng xuất hiện không làm cho thông tin đó được xác nhận độc lập ba lần.

### 3.4. Tạo thiên lệch trong ranking và đánh giá

Bản sao không làm thay đổi công thức khoảng cách giữa hai vector đã tồn tại. Tuy nhiên, chúng làm thay đổi tập ứng viên và thứ hạng mà người dùng nhìn thấy: cùng một vùng nội dung có thể chiếm nhiều vị trí trong top-k.

Nếu tập đánh giá có cả bản gốc và các bản sao được gán nhãn liên quan riêng, chỉ số như Recall@k hoặc Hit Rate có thể bị thổi phồng. Ngược lại, nếu nhiều bản sao chiếm vị trí đầu, số tài liệu hoặc vùng nội dung độc lập được tìm thấy có thể giảm.

Khi đánh giá retrieval, nên xác định đơn vị liên quan là tài liệu gốc, vùng nội dung hoặc nhóm bản sao, thay vì luôn coi mỗi bản ghi vector là một bằng chứng độc lập.

### 3.5. Tăng dung lượng và chi phí vận hành

Mỗi bản sao thường tạo thêm:

- Một vector embedding.
- Một bản ghi nội dung và metadata.
- Một mục trong chỉ mục vector.
- Có thể thêm mục trong chỉ mục metadata hoặc full-text.
- Chi phí backup, replication, vacuum và bảo trì.

Nếu cùng một tài liệu được ingest lặp lại, hệ thống còn có thể tốn thêm chi phí embedding dù nội dung không thay đổi.

## 4. Exact duplicate và near duplicate cần cách xử lý khác nhau

| Tiêu chí | Exact duplicate | Near duplicate |
|---|---|---|
| Mức khác biệt | Không khác sau chuẩn hóa đã chọn | Có một số khác biệt nội dung hoặc định dạng |
| Phát hiện | Hash/fingerprint | Shingle, MinHash, SimHash hoặc similarity |
| Chi phí phát hiện | Thấp | Cao hơn, cần so sánh ứng viên |
| Rủi ro gộp nhầm | Thấp nếu canonicalization đúng | Cao hơn |
| Cách xử lý | Thường có thể tránh ghi lặp trong cùng phạm vi | Cần ngưỡng, kiểm tra phiên bản và ngữ cảnh |
| Metadata | Giữ các nguồn trỏ về nội dung chuẩn | Cần giữ riêng biến thể và nguồn |

Không nên dùng một ngưỡng similarity duy nhất để xử lý cả hai loại. Exact duplicate có thể được phát hiện bằng fingerprint chính xác; near duplicate cần một quy trình đánh giá thận trọng hơn.

## 5. Phát hiện exact duplicate ở bước ingestion

### 5.1. Chuẩn hóa nội dung trước khi tạo fingerprint

Có thể chuẩn hóa một số khác biệt không mang ý nghĩa, ví dụ:

- Unicode về dạng chuẩn NFC.
- Quy đổi CRLF và CR thành LF.
- Bỏ khoảng trắng ở đầu/cuối nội dung.
- Chuẩn hóa khoảng trắng liên tiếp với văn bản thuần nếu điều đó phù hợp.
- Loại bỏ header/footer đã được xác định chắc chắn là nội dung lặp do parser.

Không nên áp dụng chuẩn hóa quá mạnh:

- Không xóa dấu tiếng Việt.
- Không xóa dấu câu nếu chúng ảnh hưởng đến ý nghĩa.
- Không viết thường mọi nội dung code vì Java phân biệt hoa/thường.
- Không xóa số phiên bản, ngày hiệu lực hoặc điều kiện áp dụng.
- Không loại bỏ heading hoặc tên trường nếu chúng cần để hiểu ngữ cảnh.

Văn bản thường và code có thể cần quy tắc canonicalization riêng.

### 5.2. Tạo content hash

Sau khi chuẩn hóa, có thể dùng SHA-256 để tạo fingerprint:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.HexFormat;

public final class ContentFingerprint {

    private ContentFingerprint() {
    }

    public static String normalizePlainText(String text) {
        String unicode = Normalizer.normalize(
            text == null ? "" : text,
            Normalizer.Form.NFC
        );

        return unicode
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .strip();
    }

    public static String sha256(String text) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                text.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(hash);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 is not available", ex
            );
        }
    }
}
~~~

Ví dụ sử dụng:

~~~java
String canonical = ContentFingerprint.normalizePlainText(document.getText());
String fingerprint = ContentFingerprint.sha256(canonical);
~~~

Đoạn code chỉ minh họa quy tắc chuẩn hóa văn bản cơ bản. Với code, JSON, HTML hoặc tài liệu có cấu trúc, cần cân nhắc canonicalization theo định dạng. Chẳng hạn, không nên xóa mọi khoảng trắng trong code vì có thể làm thay đổi nội dung hoặc làm mất ranh giới token.

SHA-256 phù hợp để nhận diện nội dung giống hệt sau chuẩn hóa. Nó không phát hiện được hai câu chỉ khác vài từ; hai nội dung thay đổi một ký tự thường tạo hash hoàn toàn khác.

### 5.3. Lưu fingerprint với phạm vi phù hợp

Có thể lưu fingerprint vào metadata hoặc bảng quản lý ingestion. Tuy nhiên, cần xác định phạm vi dedup:

- Trong cùng một source.
- Trong cùng một tenant.
- Trong cùng một collection.
- Trên toàn bộ corpus nếu chính sách cho phép.
- Trong cùng một phiên bản pipeline.

Không nên mặc định gộp nội dung giữa các tenant hoặc phạm vi quyền truy cập khác nhau. Việc chia sẻ một bản ghi chuẩn có thể vô tình làm lộ nội dung hoặc metadata của tenant khác nếu filter và authorization không được thiết kế chính xác.

Một khóa dedup có thể kết hợp phạm vi và hash:

~~~text
dedupKey = tenantId + ":" + contentHash
~~~

Đây là khóa phát hiện trùng nội dung trong phạm vi tenant. Hệ thống vẫn nên lưu quan hệ giữa fingerprint và các nguồn gốc khác nhau.

### 5.4. Kiểm tra trước khi gọi EmbeddingModel

Nếu fingerprint đã tồn tại và nội dung thuộc đúng phạm vi dedup, ứng dụng có thể bỏ qua việc tạo embedding mới. Cần kiểm tra cả model ID, phiên bản và pipeline version vì cùng nội dung nhưng embedding được tạo bởi hai model khác nhau không thể dùng chung một cách tùy tiện.

Có thể lưu fingerprint theo cấu trúc:

| Trường | Mục đích |
|---|---|
| scope_id | Tenant, collection hoặc phạm vi dữ liệu |
| content_hash | Fingerprint của nội dung chuẩn hóa |
| embedding_model | Model ID và phiên bản |
| pipeline_version | Quy tắc extraction/chunking |
| canonical_document_id | ID bản ghi nội dung chuẩn |
| source_count | Số nguồn tham chiếu |
| created_at | Thời điểm tạo |

Nếu hash đã tồn tại trong cùng model và pipeline version, ứng dụng có thể liên kết nguồn mới tới bản ghi chuẩn thay vì tạo vector lặp.

## 6. Phát hiện near duplicate

Exact hash không đủ để phát hiện nội dung gần giống. Near duplicate cần một bước tìm ứng viên và một bước xác minh.

### 6.1. So sánh theo shingle và Jaccard

Shingle là các nhóm token hoặc ký tự liên tiếp được tạo từ văn bản. Ví dụ, với 3-token shingle:

~~~text
"Spring AI tạo embedding từ văn bản"

Shingles:
"Spring AI tạo"
"AI tạo embedding"
"tạo embedding từ"
"embedding từ văn"
"từ văn bản"
~~~

Với hai tập shingle A và B, Jaccard similarity được tính:

\[
J(A,B) = \frac{|A \cap B|}{|A \cup B|}
\]

Giá trị càng gần 1 thì hai tập càng giống nhau. Jaccard phù hợp để so sánh mức trùng token/chuỗi sau chuẩn hóa, nhưng cần chọn cách tokenize và kích thước shingle phù hợp với ngôn ngữ và định dạng.

### 6.2. MinHash và SimHash

Khi corpus lớn, so sánh mọi cặp tài liệu có chi phí bậc hai theo số lượng tài liệu. Có thể dùng kỹ thuật fingerprint gần đúng để tìm ứng viên:

- **MinHash:** ước lượng Jaccard similarity của các tập shingle với chữ ký có kích thước nhỏ.
- **Locality-Sensitive Hashing (LSH):** đưa các đối tượng gần nhau vào bucket có khả năng được so sánh.
- **SimHash:** tạo fingerprint bit để nhận diện văn bản gần nhau qua Hamming distance.

Các kỹ thuật này giúp giảm số cặp cần so sánh. Kết quả thường được dùng để tạo candidate set; không nên coi fingerprint gần đúng là bằng chứng duy nhất để xóa tài liệu.

### 6.3. Dùng embedding để tìm ứng viên gần trùng

Có thể dùng vector similarity để tìm những chunk gần nhau, sau đó so sánh nội dung. Ví dụ, nếu hai chunk có cosine similarity rất cao, chúng có thể là bản sao hoặc gần trùng.

Tuy nhiên, similarity ngữ nghĩa cao chỉ cho biết hai đoạn có biểu diễn gần nhau. Hai đoạn sau có thể rất gần về ngữ nghĩa nhưng khác nhau ở chi tiết quan trọng:

- "Cấu hình timeout là 10 giây."
- "Cấu hình timeout là 30 giây."

Nếu chỉ dựa vào cosine similarity, hệ thống có thể gộp nhầm hai cấu hình khác nhau. Vì vậy, cần so sánh cả số, phiên bản, điều kiện, phủ định và các định danh quan trọng.

### 6.4. Chọn ngưỡng theo dữ liệu thực tế

Không có ngưỡng near-duplicate đúng cho mọi embedding model. Một ngưỡng quá thấp sẽ gộp nhầm tài liệu chỉ cùng chủ đề; ngưỡng quá cao có thể bỏ sót bản sao đã chỉnh sửa nhẹ.

Nên chuẩn bị tập cặp gồm:

- Bản sao chính xác.
- Bản sao chỉ khác định dạng.
- Bản sửa đổi nhỏ.
- Hai phiên bản có giá trị khác nhau.
- Hai đoạn cùng chủ đề nhưng cung cấp thông tin riêng biệt.
- Các cặp có khác biệt về ngày hiệu lực hoặc quyền áp dụng.

Đánh giá precision và recall của bộ phát hiện trước khi cho phép tự động gộp. Với trường hợp không chắc chắn, có thể đưa vào hàng đợi review hoặc chỉ áp dụng khử trùng lặp ở tầng kết quả.

## 7. Xử lý trùng lặp ở các thời điểm khác nhau

Có ba vị trí thường dùng để kiểm soát duplicate:

| Vị trí | Cách làm | Lợi ích | Giới hạn |
|---|---|---|---|
| Ingestion-time | Phát hiện trước embedding và ghi vector | Tiết kiệm embedding, storage và index | Cần quản lý fingerprint và nguồn gốc |
| Index maintenance | Quét và hợp nhất bản ghi đã tồn tại | Dọn dữ liệu lịch sử | Tốn tài nguyên và có rủi ro xóa nhầm |
| Query-time | Khử trùng lặp trong candidate results | Cải thiện top-k ngay lập tức | Không giảm số vector hoặc chi phí lưu trữ |

Nên ưu tiên ngăn bản sao mới ở ingestion. Query-time dedup vẫn hữu ích để xử lý dữ liệu lịch sử hoặc near duplicate chưa thể hợp nhất an toàn.

### 7.1. Ingestion-time dedup

Một luồng tham khảo:

~~~text
DocumentReader
      |
      v
Chuẩn hóa nội dung
      |
      v
Tạo content fingerprint
      |
      v
Tra cứu trong phạm vi dedup
      |
   +--+------------------+
   |                     |
Đã tồn tại           Chưa tồn tại
   |                     |
   v                     v
Liên kết nguồn       Tạo embedding
với canonical ID         |
                         v
                    Ghi VectorStore
                         |
                         v
                    Lưu fingerprint
~~~

Cần tránh race condition khi hai worker cùng kiểm tra một fingerprint chưa tồn tại rồi đồng thời tạo vector. Có thể dùng unique constraint trên khóa dedup hoặc thao tác insert-if-absent/upsert trong kho fingerprint.

Nếu việc ghi fingerprint và ghi vector nằm ở hai hệ thống khác nhau, vẫn có thể xảy ra trạng thái một bên thành công còn bên kia thất bại. Cần có trạng thái pending/committed, retry idempotent hoặc một quy trình đối soát.

### 7.2. Index maintenance

Với corpus đã có bản sao, có thể chạy một job dọn dữ liệu:

1. Tính fingerprint cho các nội dung hiện có.
2. Nhóm bản ghi theo phạm vi dedup.
3. Phân loại exact duplicate và near duplicate.
4. Chọn bản ghi chuẩn theo quy tắc rõ ràng.
5. Lưu mapping từ ID cũ sang ID chuẩn.
6. Kiểm tra metadata, nguồn gốc, version và quyền truy cập.
7. Xóa hoặc đánh dấu inactive các vector dư thừa.
8. Đối soát số lượng trước và sau khi dọn.

Không nên xóa hàng loạt chỉ dựa trên một báo cáo similarity. Với tài liệu có version hoặc phạm vi hiệu lực khác nhau, cần giữ các biến thể có ý nghĩa.

### 7.3. Query-time dedup

Khi chưa thể thay đổi corpus, ứng dụng có thể lấy nhiều candidate hơn top-k cuối cùng rồi loại các kết quả lặp:

~~~text
Query vector
    |
    v
VectorStore similarity search
    |
    v
Candidate set (ví dụ 3k hoặc 5k)
    |
    v
Exact/near duplicate grouping
    |
    v
Giữ đại diện và các nguồn cần thiết
    |
    v
Rerank / diversity selection
    |
    v
Final top-k
~~~

Ví dụ, nếu giao diện cần 5 kết quả, có thể lấy 20 candidate rồi khử trùng lặp trước khi chọn 5 kết quả cuối. Hệ số mở rộng candidate cần đo theo corpus và latency; lấy quá nhiều candidate có thể làm tăng chi phí tìm kiếm.

## 8. Khử trùng lặp nhưng vẫn bảo toàn nguồn gốc

Gộp hai bản sao thành một vector không có nghĩa là được xóa toàn bộ thông tin về nguồn.

Giả sử cùng một hướng dẫn xuất hiện ở:

- File spring-ai-guide.md trong kho nội bộ.
- Trang tài liệu trên website.
- Một bản export PDF.

Nếu nội dung giống nhau, có thể chỉ cần một vector canonical trong một phạm vi phù hợp. Nhưng ứng dụng vẫn cần biết các nguồn gốc và đường dẫn trích dẫn tương ứng.

Một mô hình dữ liệu có thể gồm:

~~~text
CanonicalContent
  canonicalId
  contentHash
  normalizedContent
  embeddingModel
  pipelineVersion

SourceReference
  sourceId
  canonicalId
  sourceUri
  sourceVersion
  title
  pageOrSection
  accessScope
  active
~~~

Khi retrieval tìm thấy canonical content, ứng dụng có thể lấy các SourceReference được phép truy cập để tạo citation. Nhờ vậy, việc giảm vector trùng không làm mất khả năng truy vết.

### 8.1. Không gộp khác tenant hoặc quyền truy cập một cách tùy tiện

Hai tenant có thể chứa cùng một đoạn văn bản nhưng không được phép biết rằng bên kia sở hữu tài liệu đó. Nếu dùng một canonical record chung, metadata hoặc kết quả truy vấn có thể làm lộ thông tin ngoài phạm vi.

Các lựa chọn an toàn hơn:

- Dedup trong phạm vi tenant hoặc collection có cùng chính sách truy cập.
- Giữ SourceReference riêng và kiểm tra quyền trước khi trả nguồn.
- Đặt filter theo tenant/ACL ở truy vấn.
- Không dùng số lượng nguồn hoặc metadata tổng hợp để tiết lộ sự tồn tại của dữ liệu thuộc tenant khác.

Quy tắc phân quyền cần được áp dụng nhất quán trước khi nội dung được đưa vào context RAG.

### 8.2. Giữ lại phiên bản tài liệu có ý nghĩa

Hai tài liệu khác ngày hiệu lực hoặc version không nhất thiết là bản sao có thể gộp. Ví dụ, cấu hình trong Spring AI release cũ và release mới có thể chỉ khác một vài dòng nhưng câu trả lời cần đúng phiên bản.

Metadata như version, effectiveFrom, effectiveTo, status hoặc environment có thể quyết định tài liệu nào phù hợp với truy vấn. Hãy đưa các thuộc tính này vào logic grouping hoặc filter.

## 9. Khử trùng lặp trong danh sách kết quả

### 9.1. Dedup bằng content hash

Nếu candidate results có fingerprint giống nhau, có thể giữ một kết quả đại diện và tổng hợp các nguồn tham chiếu hợp lệ.

Cách này phù hợp với exact duplicate. Không nên chỉ so sánh ID vì hai ID khác nhau có thể chứa cùng nội dung.

### 9.2. Dedup theo parent document

Nếu nhiều chunk thuộc cùng một tài liệu, có thể giới hạn số chunk trên mỗi parent document. Ví dụ, final top-10 chỉ lấy tối đa hai chunk từ cùng tài liệu.

Cách này cải thiện source diversity, nhưng không phải lúc nào cũng đúng: một câu hỏi có thể cần nhiều đoạn khác nhau trong cùng một tài liệu dài. Nên áp dụng giới hạn mềm hoặc điều chỉnh theo loại truy vấn.

### 9.3. Dedup theo vùng nội dung

Các chunk overlap có thể chứa nhiều token giống nhau dù không phải bản sao hoàn toàn. Có thể dùng parentId, chunkIndex hoặc offset để nhận diện các chunk liền kề. Sau đó, ứng dụng có thể:

- Giữ chunk có điểm phù hợp cao nhất.
- Gộp nội dung từ các chunk liền kề nếu cần context rộng.
- Mở rộng một chunk sang đoạn trước/sau sau khi chọn kết quả.
- Tránh trả đồng thời nhiều chunk có phần lớn nội dung trùng nhau.

Không nên xóa mọi chunk liền kề; chúng có thể chứa phần tiếp nối cần thiết.

### 9.4. Rerank kết hợp đa dạng (MMR)

Maximal Marginal Relevance (MMR) cân bằng mức liên quan với truy vấn và mức khác biệt so với những kết quả đã chọn.

Một dạng công thức:

\[
MMR(d) =
\lambda \cdot sim(q,d)
-
(1-\lambda)
\cdot
\max_{s \in S} sim(d,s)
\]

Trong đó:

- q là vector truy vấn.
- d là candidate đang xét.
- S là tập kết quả đã chọn.
- sim(q,d) là mức liên quan của candidate với query.
- sim(d,s) là mức tương tự giữa candidate và kết quả đã chọn.
- lambda điều chỉnh cân bằng giữa relevance và diversity.

MMR có thể giảm việc chọn nhiều đoạn gần giống nhau. Nó không thay thế exact dedup và không bảo đảm các tài liệu khác nhau về ID sẽ thực sự cung cấp thông tin khác nhau. Cần đánh giá trên tập query của ứng dụng.

### 9.5. Ví dụ mã giả khử trùng lặp top-k

~~~java
List<Document> candidates = retrieve(query, candidateLimit);

Map<String, Document> uniqueByHash = new LinkedHashMap<>();

for (Document document : candidates) {
    String normalized =
        ContentFingerprint.normalizePlainText(document.getText());

    String hash = ContentFingerprint.sha256(normalized);

    uniqueByHash.putIfAbsent(hash, document);
}

List<Document> finalResults = uniqueByHash.values()
    .stream()
    .limit(finalTopK)
    .toList();
~~~

Đây là ví dụ minh họa cho exact duplicate trong một tập candidate. Trong production, cần bổ sung:

- Phạm vi tenant/ACL vào khóa dedup.
- Metadata nguồn và version.
- Quy tắc chọn bản đại diện, chẳng hạn score cao nhất hoặc nguồn có thẩm quyền.
- Xử lý nội dung rỗng.
- Near duplicate detection nếu cần.
- Reranking và giới hạn theo parent document.
- Kiểm tra thứ tự ranking sau khi loại trùng.

Ví dụ giữ phần tử đầu tiên chỉ phù hợp khi candidate đã được sắp xếp theo score tốt nhất và metadata của bản ghi đầu tiên đủ tin cậy.

## 10. Đo mức độ trùng lặp trong corpus

Trước khi tối ưu, cần đo hiện trạng. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Exact duplicate rate | Tỷ lệ bản ghi có content hash trùng |
| Near duplicate rate | Tỷ lệ bản ghi thuộc nhóm gần trùng theo tiêu chí đã chọn |
| Unique content ratio | Số nội dung duy nhất chia cho tổng bản ghi |
| Duplicate candidates@k | Số candidate trong top-k thuộc nhóm đã xuất hiện |
| Unique parent documents@k | Số tài liệu gốc khác nhau trong top-k |
| Context redundancy | Tỷ lệ token context lặp hoặc gần lặp |
| Source diversity | Mức đa dạng nguồn trong danh sách cuối |
| Vector storage overhead | Dung lượng dành cho bản sao và index liên quan |

Ví dụ, nếu top-10 có 10 bản ghi nhưng chỉ đại diện cho 4 nội dung độc lập, unique content ratio của danh sách là 40%. Cần định nghĩa rõ “nội dung độc lập” trước khi dùng chỉ số này.

### 10.1. So sánh trước và sau dedup

Nên chạy cùng một tập query trước và sau khi khử trùng lặp. Ghi nhận:

- Recall@k, Precision@k, MRR hoặc nDCG.
- Số tài liệu/nhóm nội dung duy nhất trong top-k.
- Tỷ lệ candidate trùng.
- Context token và tỷ lệ context redundancy.
- Latency retrieval và thời gian dedup/rerank.
- Số vector, dung lượng index và chi phí ingest.
- Số trường hợp gộp nhầm các phiên bản khác nhau.

Không nên kết luận thành công chỉ vì số vector giảm. Nếu dedup làm mất một phiên bản tài liệu cần thiết hoặc làm Recall giảm, quy tắc grouping cần được điều chỉnh.

### 10.2. Kiểm tra hard negatives

Tập đánh giá nên có các cặp rất giống nhau nhưng không được gộp:

- Hai phiên bản cấu hình khác giá trị.
- Hai chính sách có ngày hiệu lực khác nhau.
- Hai đoạn code chỉ khác điều kiện kiểm tra.
- Hai tài liệu cùng tiêu đề nhưng khác nội dung.
- Hai đoạn cùng thuật ngữ nhưng trả lời câu hỏi khác nhau.

Các trường hợp này giúp đo false positive của bộ phát hiện near duplicate.

## 11. Tích hợp với Spring AI và VectorStore

Spring AI cung cấp Document, EmbeddingModel và VectorStore để xây dựng pipeline. Việc quản lý fingerprint, mapping nguồn, trạng thái dedup và logic grouping thường là trách nhiệm của ứng dụng.

Một luồng ingest tham khảo:

~~~java
for (Document document : extractedDocuments) {
    String canonicalText =
        ContentFingerprint.normalizePlainText(document.getText());

    String contentHash =
        ContentFingerprint.sha256(canonicalText);

    Optional<CanonicalRecord> existing =
        dedupRepository.findByScopeAndHash(scopeId, contentHash);

    if (existing.isPresent()) {
        sourceRepository.linkToCanonical(
            documentSourceId(document),
            existing.get().canonicalId()
        );
        continue;
    }

    Document canonicalDocument =
        attachFingerprintAndStableId(document, contentHash);

    vectorStore.add(List.of(canonicalDocument));

    dedupRepository.save(
        scopeId,
        contentHash,
        canonicalDocument.getId()
    );
}
~~~

Các repository và helper trong ví dụ là abstraction của ứng dụng, không phải API có sẵn của Spring AI. Khi triển khai, cần xử lý đồng thời và lỗi giữa hai thao tác ghi VectorStore/fingerprint. Nên dùng unique constraint hoặc insert-if-absent cho fingerprint, cùng cơ chế retry/đối soát để không tạo hai canonical record cho cùng một khóa.

### 11.1. Tạo ID ổn định

Có thể tạo ID xác định từ phạm vi, nguồn, phiên bản pipeline và vị trí chunk:

~~~text
chunkId =
  hash(scopeId, sourceId, sourceVersion, pipelineVersion, chunkIndex)
~~~

ID này giúp retry cùng một phiên bản chunk có thể tham chiếu cùng một bản ghi. Nếu backend hỗ trợ upsert theo ID, cần xác minh chính xác hành vi khi ID đã tồn tại. VectorStore.add() không có cùng semantics cho mọi adapter.

Content hash và chunk ID phục vụ hai mục tiêu khác nhau:

- Content hash nhận diện nội dung giống nhau.
- Chunk ID nhận diện một chunk trong một nguồn và một phiên bản pipeline cụ thể.

Không nên dùng content hash làm ID duy nhất nếu cùng nội dung có nhiều nguồn hoặc phạm vi truy cập khác nhau mà ứng dụng cần giữ riêng.

### 11.2. Cấu hình metadata phục vụ dedup và retrieval

Metadata có thể gồm:

~~~text
contentHash
canonicalId
parentDocumentId
sourceId
sourceVersion
chunkIndex
pipelineVersion
tenantId
accessScope
~~~

Các trường này hỗ trợ phát hiện bản sao, nhóm kết quả và truy vết nguồn. Chỉ đưa metadata cần thiết vào VectorStore; dữ liệu quản lý chi tiết có thể được lưu trong bảng quan hệ riêng.

Với PGvector, có thể lưu metadata dạng JSONB và tạo chỉ mục phù hợp cho các trường filter thường dùng. Cần xem xét kiểu dữ liệu và cách query metadata theo cấu hình của Spring AI PGvector integration. Không nên giả định mọi trường metadata tự động được index hoặc filter hiệu quả.

### 11.3. Tìm kiếm candidate rồi khử trùng lặp

Một cách tổ chức tầng retrieval:

1. Tạo query embedding bằng EmbeddingModel tương thích với index.
2. Gọi VectorStore.similaritySearch() với candidate limit lớn hơn final top-k.
3. Áp dụng filter tenant, ACL, version và trạng thái tài liệu theo chính sách.
4. Nhóm exact duplicate bằng content hash.
5. Phân tích near duplicate nếu cần.
6. Giữ đại diện phù hợp và các nguồn được phép truy cập.
7. Rerank hoặc chọn kết quả đa dạng.
8. Trả final top-k và metadata trích dẫn.

Cần tính đến giới hạn candidate retrieval của backend. Nếu lọc sau khi lấy quá ít candidate, kết quả cuối có thể không đủ số lượng. Tăng candidate limit có thể cải thiện khả năng lấp đầy sau dedup nhưng cũng tăng latency.

## 12. Những sai lầm thường gặp

### 12.1. Xóa bản ghi chỉ vì similarity cao

Hai đoạn cùng chủ đề có thể chứa giá trị, version hoặc điều kiện khác nhau. Hãy dùng exact fingerprint để xử lý bản sao chính xác; near duplicate cần ngưỡng đã hiệu chỉnh và quy tắc giữ phiên bản.

### 12.2. Chỉ dedup ở query-time

Query-time dedup cải thiện danh sách kết quả nhưng không giảm số vector, chi phí storage hoặc chi phí embedding đã phát sinh. Nên ngăn bản sao mới ở ingestion và dùng query-time như lớp bảo vệ bổ sung.

### 12.3. Dùng title hoặc file name làm khóa duy nhất

Tên file có thể trùng nhưng nội dung khác nhau; nội dung giống nhau có thể mang tên khác nhau. Hãy dùng content fingerprint cùng source identity và metadata phù hợp.

### 12.4. Gộp nội dung giữa tenant hoặc quyền truy cập

Một canonical record dùng chung có thể làm lộ sự tồn tại hoặc metadata của tài liệu ngoài phạm vi. Dedup cần tuân thủ ranh giới tenant và authorization.

### 12.5. Bỏ metadata của các nguồn trùng

Khi chỉ giữ một vector, không được làm mất các nguồn cần dùng cho citation, audit hoặc cập nhật. Hãy lưu mapping nhiều nguồn đến canonical content.

### 12.6. Không xử lý bản cập nhật và xóa tài liệu

Nếu bản mới được thêm mà bản cũ vẫn active, retrieval có thể trả về thông tin lỗi thời. Cần quản lý revision, effective date, trạng thái active và quy trình xóa chunk cũ.

### 12.7. Đánh giá trên dữ liệu đã bị trùng

Nếu corpus đánh giá có bản sao được tính là các mục liên quan độc lập, metric có thể không phản ánh số bằng chứng duy nhất mà người dùng nhận được. Nên gán nhãn theo tài liệu gốc hoặc nhóm nội dung.

## 13. Quy trình triển khai dedup

Có thể áp dụng quy trình sau:

1. **Đo hiện trạng:** tính exact duplicate rate, near duplicate rate và tỷ lệ trùng trong top-k.
2. **Xác định phạm vi:** chọn tenant, collection, source hoặc nhóm quyền được phép dedup.
3. **Chuẩn hóa có kiểm soát:** quy định canonicalization riêng cho văn bản, code và dữ liệu có cấu trúc.
4. **Phát hiện exact duplicate:** dùng SHA-256 hoặc fingerprint ổn định.
5. **Phát hiện near duplicate:** tạo candidate bằng shingle, MinHash, SimHash hoặc vector similarity.
6. **Xác minh khác biệt quan trọng:** kiểm tra version, số, ngày hiệu lực, phủ định, điều kiện và quyền truy cập.
7. **Lưu mapping nguồn:** liên kết source reference đến canonical content.
8. **Ngăn ghi trùng mới:** dùng unique constraint, ID ổn định và upsert/insert-if-absent đã kiểm chứng.
9. **Làm sạch dữ liệu cũ:** chạy theo batch, có manifest và phương án rollback.
10. **Khử trùng lặp kết quả:** lấy candidate đủ rộng, nhóm nội dung lặp và chọn final top-k.
11. **Benchmark lại:** so sánh retrieval quality, diversity, context redundancy, storage và latency.
12. **Theo dõi liên tục:** giám sát bản sao mới, retry, revision cũ và chất lượng danh sách kết quả.

Nên triển khai từng bước. Trước tiên có thể bật chế độ phát hiện và báo cáo mà chưa xóa dữ liệu. Sau khi kiểm tra false positive, mới bật ngăn ingest trùng hoặc dọn các bản sao đã xác định chắc chắn.

## 14. Checklist đánh giá dữ liệu trùng lặp

- [ ] Đã phân biệt exact duplicate, near duplicate và tài liệu cùng chủ đề.
- [ ] Đã xác định nguyên nhân trùng từ nguồn, extraction, chunking hay retry.
- [ ] Có canonicalization phù hợp với văn bản, code và dữ liệu có cấu trúc.
- [ ] Exact duplicate được nhận diện bằng fingerprint ổn định.
- [ ] Near duplicate có candidate detection và ngưỡng được benchmark.
- [ ] Có hard negative để kiểm tra nguy cơ gộp nhầm.
- [ ] Dedup key tuân thủ tenant, collection và access scope.
- [ ] Có mapping giữ lại tất cả nguồn tham chiếu cần thiết.
- [ ] Có ID ổn định và semantics ghi/upsert đã xác minh.
- [ ] Retry không tạo thêm vector cho cùng một chunk ngoài ý muốn.
- [ ] Có quy trình xử lý revision và xóa tài liệu cũ.
- [ ] Query-time dedup lấy đủ candidate trước khi chọn final top-k.
- [ ] Có giới hạn theo parent document hoặc vùng nội dung khi phù hợp.
- [ ] Đã đo duplicate candidates@k, unique source count và context redundancy.
- [ ] Đã so sánh Recall@k, Precision@k, MRR/nDCG trước và sau dedup.
- [ ] Đã đo dung lượng vector/index, chi phí ingest và search latency.
- [ ] Có log, báo cáo và phương án rollback cho đợt làm sạch.

## 15. Ghi nhớ

- Dữ liệu trùng lặp có thể là bản sao chính xác, bản gần trùng hoặc tài liệu tương tự nhưng chứa khác biệt quan trọng.
- Bản sao làm top-k bị chiếm bởi cùng nội dung, giảm độ đa dạng và khiến context RAG lặp bằng chứng.
- Ingest lặp, ID ngẫu nhiên, retry, chunk overlap và không quản lý revision là những nguồn tạo duplicate thường gặp.
- Exact duplicate phù hợp với fingerprint như SHA-256 sau chuẩn hóa có kiểm soát; near duplicate cần shingle, MinHash, SimHash hoặc similarity cùng bước xác minh.
- Similarity cao không đồng nghĩa có thể xóa: cần giữ các khác biệt về version, giá trị, điều kiện, ngày hiệu lực và quyền truy cập.
- Ingestion-time dedup giúp tiết kiệm embedding và storage; query-time dedup cải thiện danh sách kết quả; index maintenance xử lý dữ liệu lịch sử.
- Khi gộp nội dung, phải giữ mapping đến các nguồn, citation và access scope.
- ID ổn định và upsert đã xác minh giúp retry an toàn; content hash và chunk ID có mục đích khác nhau.
- MMR và giới hạn theo parent document có thể tăng diversity, nhưng cần đánh giá để không loại bỏ các đoạn bổ sung hữu ích.
- Đo duplicate rate, unique content, Recall@k, Precision@k, context redundancy, storage và latency trước/sau khi triển khai.

