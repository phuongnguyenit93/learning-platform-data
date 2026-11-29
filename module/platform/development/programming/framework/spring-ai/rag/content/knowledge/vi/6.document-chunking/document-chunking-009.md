# Xử lý đoạn quá ngắn, quá dài hoặc chỉ chứa nội dung lặp

Chia tài liệu thành chunk là bước quan trọng trong ứng dụng Retrieval-Augmented Generation (RAG). Chunk quá dài có thể chứa nhiều chủ đề và làm retrieval đưa nhiều nội dung nhiễu vào context. Chunk quá ngắn có thể mất chủ thể hoặc điều kiện cần để hiểu một dữ kiện. Chunk lặp lại làm tăng số vector, chi phí embedding và nguy cơ một nội dung chiếm nhiều vị trí trong kết quả tìm kiếm.

Trong Spring AI, TokenTextSplitter cung cấp cách chia tài liệu theo kích thước token, còn DocumentTransformer cho phép bổ sung các quy tắc riêng để kiểm tra, gộp, loại bỏ hoặc làm giàu chunk. Không có một kích thước chunk tối ưu cho mọi loại tài liệu. Cần xem cấu trúc nguồn, kiểu câu hỏi, giới hạn embedding model và kết quả đánh giá retrieval để chọn cách xử lý.

Bài học này tập trung vào ba vấn đề thường gặp: chunk quá ngắn, chunk quá dài và chunk trùng lặp. Mục tiêu là tạo tập Document vừa đủ ngữ cảnh, không làm mất dữ kiện, giữ được nguồn và có thể kiểm chứng trước khi ghi vào vector store của SPRING_AI_RAG.

## 1. Vì sao chất lượng chunk ảnh hưởng đến RAG?

Pipeline RAG thường tìm các đoạn tài liệu gần với câu hỏi rồi đưa chúng vào prompt cho LLM. Vector store không hiểu toàn bộ cấu trúc tài liệu gốc; nó tìm trên từng Document hoặc chunk đã được embedding. Vì vậy, cách chia đoạn quyết định nội dung nào được biểu diễn và tìm thấy.

Một chunk tốt cần đáp ứng các yêu cầu:

- Tập trung vào một chủ đề hoặc một ý có thể truy xuất.
- Có đủ chủ thể, điều kiện, đơn vị và mốc thời gian để hiểu độc lập.
- Không vượt giới hạn đầu vào của embedding model và ngân sách context.
- Giữ metadata để truy ngược đến tài liệu, trang, mục và phiên bản.
- Không lặp lại quá nhiều nội dung đã có trong các chunk khác.
- Giữ nguyên dữ kiện quan trọng như phủ định, ngoại lệ, con số và quan hệ giữa các ô bảng.

Hãy xem một đoạn chính sách:

~~~text
Thời hạn yêu cầu hoàn tiền
Khách hàng có thể gửi yêu cầu trong vòng 30 ngày kể từ ngày nhận hàng.
Sản phẩm phải chưa qua sử dụng và còn bao bì gốc.
Thẻ quà tặng kỹ thuật số không được hoàn tiền.
~~~

Nếu tách mỗi dòng thành một chunk độc lập, câu “trong vòng 30 ngày kể từ ngày nhận hàng” có thể không còn biết đó là thời hạn của yêu cầu hoàn tiền. Nếu gom cả chương dài thành một chunk, truy vấn về điều kiện hoàn tiền có thể nhận cả nội dung không liên quan. Nếu cùng đoạn được nạp nhiều lần, kết quả top-k có thể chứa các bản sao thay vì nhiều bằng chứng khác nhau.

### Ba dạng vấn đề

| Dạng chunk | Dấu hiệu | Tác động đến RAG |
|---|---|---|
| Quá ngắn | Chỉ có tiêu đề, một cụm từ, một dòng rời hoặc thiếu chủ thể | Embedding thiếu ngữ cảnh; retrieval có thể không tìm đúng hoặc đưa đoạn khó diễn giải |
| Quá dài | Chứa nhiều mục/chủ đề, vượt ngân sách token hoặc có nhiều ý không liên quan | Vector đại diện cho nhiều chủ đề; context tốn token và câu trả lời khó gắn với bằng chứng |
| Trùng lặp | Nội dung giống hệt, gần giống, header/footer lặp hoặc overlap tạo bản sao | Tốn lưu trữ và embedding; top-k bị chiếm bởi cùng một nội dung |

Một chunk không được đánh giá chỉ bằng số ký tự. Một dòng ngắn như “Không được hoàn tiền” có thể là điều kiện quan trọng và cần giữ nguyên. Một đoạn dài có thể vẫn hợp lý nếu nó là một mục quy định duy nhất. Cần kết hợp kích thước, cấu trúc và ý nghĩa.

## 2. Đo lường trước khi điều chỉnh

Trước khi đổi cấu hình splitter, hãy đo tập chunk hiện tại. Nếu không có baseline, khó biết thay đổi có cải thiện retrieval hay chỉ làm thay đổi số lượng bản ghi.

Nên thu thập các thông tin sau:

| Chỉ số | Ý nghĩa |
|---|---|
| Số chunk | Tổng số Document sau khi chia |
| Kích thước token | Số token từng chunk theo tokenizer phù hợp |
| Phân vị p50/p95 | Kích thước điển hình và nhóm chunk lớn |
| Chunk rỗng | Document không có nội dung hữu ích sau chuẩn hóa |
| Chunk rất ngắn | Đoạn dưới ngưỡng sàng lọc đã chọn |
| Chunk quá dài | Đoạn vượt giới hạn mục tiêu hoặc ngân sách model |
| Tỷ lệ trùng lặp chính xác | Số chunk có hash giống nhau trong cùng phạm vi tài liệu/phiên bản |
| Tỷ lệ gần trùng | Số cặp chunk có nội dung gần giống theo phép đo đã chọn |
| Metadata thiếu | Chunk không có docId, source, version hoặc vị trí cần thiết |

Kích thước cần được đo bằng tokenizer phù hợp với model. Số ký tự chỉ là phép sàng lọc nhanh vì tiếng Việt, mã nguồn, số liệu và ngôn ngữ khác nhau có tỷ lệ ký tự/token khác nhau. Nếu embedding model có giới hạn token riêng, hãy dùng giới hạn đó khi xác định chunk tối đa.

Không chọn ngưỡng chỉ dựa trên một ví dụ. Tạo một tập tài liệu đại diện gồm văn xuôi, tiêu đề, bảng, danh sách, đoạn mã và tài liệu nhiều trang. Đo phân bố kích thước trước và sau mỗi thay đổi.

## 3. Xử lý chunk quá ngắn

Chunk quá ngắn thường xuất hiện khi chia theo dòng hoặc dấu phân cách đơn giản, khi tiêu đề bị tách khỏi phần nội dung, hoặc khi parser tạo nhiều Document nhỏ. Một chunk ngắn có thể thiếu chủ thể, điều kiện hoặc quan hệ với câu trước.

### Dấu hiệu thường gặp

- Chunk chỉ chứa tiêu đề như “Điều kiện” hoặc “Ngoại lệ”.
- Chunk chỉ chứa một con số hoặc một đơn vị.
- Một câu bị tách thành nhiều phần làm mất chủ thể.
- Chunk chỉ chứa header/footer hoặc số trang.
- Chunk quá ngắn sau khi loại bỏ nội dung lặp hoặc ký tự không hữu ích.

Ví dụ, hai chunk sau khó dùng độc lập:

~~~text
Chunk A:
Thời hạn xử lý

Chunk B:
5 đến 7 ngày làm việc sau khi yêu cầu được phê duyệt.
~~~

Chunk B không cho biết đang nói về việc xử lý nào. Có thể gộp tiêu đề với câu mô tả:

~~~text
Thời hạn xử lý hoàn tiền
Sau khi yêu cầu hoàn tiền được phê duyệt, khoản tiền được xử lý trong 5 đến 7 ngày làm việc.
~~~

### Cách xử lý

**Gộp với chunk liền kề cùng ngữ cảnh.** Nếu một chunk chỉ có tiêu đề hoặc một câu ngắn, có thể ghép với đoạn tiếp theo thuộc cùng mục. Chỉ gộp khi chúng cùng tài liệu, phiên bản, section và phạm vi quyền. Không gộp qua ranh giới chương hoặc điều khoản chỉ vì chunk nhỏ.

**Giữ tiêu đề cùng nội dung.** Khi chia theo heading, đưa tiêu đề cha hoặc breadcrumb vào nội dung chunk. Ví dụ “Chính sách hoàn tiền > Thời gian xử lý” giúp đoạn văn ngắn có ngữ cảnh mà không cần ghép với toàn bộ chương.

**Giữ chunk ngắn nhưng có ý nghĩa.** Một cảnh báo, điều kiện phủ định hoặc định nghĩa ngắn có thể cần tồn tại riêng. Không loại bỏ chỉ vì nó dưới ngưỡng ký tự. Có thể bổ sung tên mục và nguồn để đoạn có thể hiểu được.

**Loại bỏ chunk không có thông tin.** Các đoạn chỉ chứa số trang, ký tự điều khiển, đường kẻ hoặc header/footer không có giá trị có thể được loại bỏ sau khi đã xác nhận không mang ý nghĩa nghiệp vụ.

**Xử lý bảng theo cấu trúc.** Một hàng bảng có thể ngắn nhưng mang một cặp khóa/giá trị quan trọng. Hãy giữ tên cột hoặc tiêu đề bảng cùng hàng dữ liệu thay vì gộp tùy tiện nhiều hàng.

### Quy tắc gộp cần bảo toàn ranh giới

Trước khi gộp, kiểm tra tối thiểu:

1. Hai chunk có cùng docId và version không?
2. Chúng có cùng section hoặc nằm liền nhau trong cùng mục không?
3. Có khác tenant, accessGroup hoặc phạm vi quyền không?
4. Gộp có làm vượt giới hạn token của embedding model không?
5. Kết quả có giữ tiêu đề, số điều khoản và thứ tự nguồn không?

Nếu câu trả lời cho các điều kiện về nguồn hoặc quyền là không, không gộp. Nếu gộp sẽ làm chunk quá dài, hãy giữ chunk ngắn nhưng bổ sung tiêu đề/ngữ cảnh cần thiết.

## 4. Xử lý chunk quá dài

Chunk quá dài thường xuất hiện khi mỗi file hoặc mỗi trang được lưu thành một Document duy nhất, parser không giữ ranh giới mục, hoặc splitter dùng kích thước lớn hơn nhu cầu truy xuất.

Chunk dài có một số vấn đề:

- Embedding phải biểu diễn nhiều ý trong cùng một vector.
- Truy vấn một chủ đề có thể khớp với nội dung phụ trong chunk.
- Prompt nhận nhiều nội dung không liên quan và tiêu tốn token.
- Câu trả lời khó chỉ ra câu hoặc đoạn nào thực sự hỗ trợ nhận định.
- Một phần bằng chứng có thể bị cắt khi context vượt giới hạn.

### Chọn điểm chia theo cấu trúc

Nên ưu tiên các ranh giới có ý nghĩa:

1. Chương hoặc heading.
2. Mục và tiểu mục.
3. Đoạn văn.
4. Câu.
5. Token hoặc ký tự, dùng như giới hạn cuối cùng.

Nếu một mục dài, có thể chia nhỏ theo đoạn hoặc câu nhưng giữ heading cha trong từng chunk. Với bảng, giữ tiêu đề cột và các hàng có quan hệ. Với mã nguồn, ưu tiên chia theo class, method hoặc khối logic thay vì cắt giữa biểu thức.

### Dùng TokenTextSplitter trong Spring AI

TokenTextSplitter là DocumentTransformer có thể chia danh sách Document theo kích thước token. Ví dụ:

~~~java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(600)
    .withMinChunkSizeChars(200)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(sourceDocuments);
~~~

Các giá trị trong ví dụ chỉ là điểm bắt đầu để thử nghiệm. Cần đo bằng tokenizer và đánh giá với tập câu hỏi đại diện.

- withChunkSize đặt kích thước chunk mục tiêu theo token.
- withMinChunkSizeChars giúp kiểm soát đoạn nhỏ khi splitter tìm điểm ngắt.
- withMinChunkLengthToEmbed đặt ngưỡng ký tự tối thiểu cho đoạn được giữ để embedding.
- withMaxNumChunks giới hạn số chunk được tạo trong một lần xử lý.
- withKeepSeparator quyết định giữ dấu phân cách trong nội dung chunk hay không.

Tên và khả năng cấu hình cụ thể cần đối chiếu với phiên bản Spring AI đang dùng. Không giả định mọi phiên bản đều có cùng builder option.

### Không chia chỉ bằng số ký tự

Cắt sau mỗi N ký tự có thể chia đôi câu, mã định danh, URL, biểu thức hoặc số liệu. Nếu phải dùng giới hạn ký tự vì hệ thống nguồn không có tokenizer, hãy tìm điểm ngắt gần nhất là dấu câu, xuống dòng hoặc ranh giới từ. Sau đó kiểm tra lại chunk với tokenizer của embedding model.

### Kích thước mục tiêu và giới hạn tối đa

Kích thước mục tiêu giúp phần lớn chunk có độ dài tương đối ổn định. Giới hạn tối đa bảo vệ pipeline khỏi các mục bất thường quá dài. Có thể dùng quy tắc:

- Chunk trong vùng mục tiêu: giữ nguyên nếu cấu trúc tốt.
- Chunk hơi dài: chia theo đoạn/câu gần nhất.
- Chunk vượt giới hạn model: bắt buộc chia nhỏ hoặc từ chối xử lý.
- Chunk ngắn nhưng có ý nghĩa: giữ lại và bổ sung ngữ cảnh.

Đừng tăng chunk size chỉ để giảm số vector. Điều đó có thể giảm chi phí lưu trữ nhưng làm retrieval kém chính xác và tăng token cho mỗi câu trả lời.

## 5. Xử lý chunk trùng lặp

Trùng lặp có thể đến từ nhiều nguồn:

- Tài liệu được ingestion nhiều lần.
- Nhiều file chứa cùng một nội dung.
- Header/footer hoặc điều khoản mẫu lặp trên mỗi trang.
- Chunk overlap cố ý giữ lại câu ở ranh giới.
- Hai phiên bản tài liệu có nội dung gần giống.
- Parser trích xuất một vùng nội dung nhiều lần.

Cần xác định loại trùng lặp trước khi loại bỏ. Không phải hai đoạn giống nhau luôn là một bản ghi có thể xóa.

### Phân biệt các dạng trùng

| Dạng | Ví dụ | Hướng xử lý |
|---|---|---|
| Trùng chính xác trong cùng tài liệu/phiên bản | Cùng một đoạn xuất hiện hai lần do ingestion retry | Dedupe theo định danh và hash |
| Header/footer lặp | Tên công ty và số trang lặp ở mọi trang | Phát hiện dòng lặp theo tần suất, chuyển thông tin cần giữ vào metadata |
| Overlap giữa chunk kề nhau | Một vài câu cuối chunk trước xuất hiện đầu chunk sau | Giữ overlap vừa đủ; loại phần lặp khi ghép context |
| Gần trùng | Hai đoạn khác vài từ hoặc khác định dạng | Dùng so sánh văn bản hoặc thuật toán near-duplicate có kiểm chứng |
| Cùng nội dung từ nhiều nguồn | Hai tài liệu độc lập trích cùng quy định | Giữ provenance; chỉ hợp nhất nếu chính sách nguồn cho phép |

### Khử trùng lặp chính xác bằng hash

Một cách đơn giản là chuẩn hóa Unicode và khoảng trắng, sau đó tạo SHA-256. Chỉ so sánh trong cùng tenant, phạm vi truy cập, tài liệu, section và phiên bản để tránh xóa nhầm nội dung có cùng câu chữ nhưng đến từ các nguồn độc lập hoặc các phần có ngữ cảnh khác nhau.

Ví dụ helper Java:

~~~java
static String normalizedText(String text) {
    return Normalizer.normalize(text, Normalizer.Form.NFC)
        .replaceAll("\\s+", " ")
        .trim();
}

static String sha256(String value) throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}

static List<Document> deduplicateExact(List<Document> documents)
        throws NoSuchAlgorithmException {
    Map<String, Document> unique = new LinkedHashMap<>();
    int index = 0;

    for (Document document : documents) {
        Map<String, Object> metadata = document.getMetadata();
        String docId = Objects.toString(metadata.get("docId"), "");
        String source = Objects.toString(metadata.get("source"), "");
        String version = Objects.toString(metadata.get("version"), "unversioned");
        String tenantId = Objects.toString(metadata.get("tenantId"), "public");
        String accessGroup = Objects.toString(metadata.get("accessGroup"), "");
        String section = Objects.toString(metadata.get("section"), "");

        // Thiếu định danh nguồn: giữ nguyên, không gom vào một nhóm "unknown".
        String identity = !docId.isBlank() ? docId : source;
        if (identity.isBlank()) {
            unique.put("unidentified-" + index++, document);
            continue;
        }

        String contentHash = sha256(normalizedText(document.getText()));
        String key = tenantId + "|" + accessGroup + "|" + identity
            + "|" + version + "|" + section + "|" + contentHash;
        unique.putIfAbsent(key, document);
    }

    return new ArrayList<>(unique.values());
}
~~~

Các import cần có gồm Normalizer, StandardCharsets, MessageDigest, NoSuchAlgorithmException, HexFormat, Map, Objects, LinkedHashMap, ArrayList và List. Ví dụ dùng các API Java hiện đại; nếu dự án dùng Java cũ hơn, thay HexFormat bằng bộ mã hóa hexadecimal phù hợp.

Hash chỉ phát hiện nội dung giống nhau sau bước chuẩn hóa đã chọn. Không nên lowercase hoặc bỏ dấu câu một cách máy móc vì chữ hoa/chữ thường, dấu câu và ký hiệu có thể làm thay đổi mã sản phẩm, điều khoản hoặc ý nghĩa. Nếu bỏ một bản sao, hãy lưu báo cáo dedupe ghi lại chunk giữ lại, chunk bị bỏ, docId, version và vị trí nguồn để không mất khả năng kiểm toán.

### Phát hiện gần trùng

Hai đoạn có thể khác vài ký tự nhưng vẫn gần như cùng nội dung, ví dụ một đoạn có thêm ngày cập nhật hoặc cách viết khác. Có thể dùng:

- Similarity trên tập n-gram ký tự/từ.
- MinHash hoặc locality-sensitive hashing để tìm ứng viên.
- So sánh cosine giữa embedding như tín hiệu phát hiện ứng viên.
- So sánh cấu trúc và metadata nguồn trước khi quyết định hợp nhất.

Embedding similarity cao không đủ để kết luận hai chunk là bản sao. Hai đoạn có thể nói về cùng chủ đề nhưng chứa các điều kiện, ngày hiệu lực hoặc con số khác nhau. Với chính sách và tài liệu pháp lý, phải giữ các khác biệt này và đánh giá tính thẩm quyền/phiên bản.

Một quy trình an toàn là tìm ứng viên gần trùng, so sánh nội dung và metadata, sau đó chỉ gộp khi xác nhận cùng nguồn logic và cùng phiên bản. Giữ bản đồ provenance của mọi chunk được hợp nhất.

### Loại bỏ header/footer lặp

Nếu một dòng xuất hiện ở hầu hết trang, có thể là header/footer. Đếm tần suất dòng theo tài liệu, chuẩn hóa khoảng trắng và nhận diện dòng lặp ở vị trí đầu/cuối trang. Tuy nhiên, không loại bỏ tiêu đề chương, số điều khoản hoặc ngày hiệu lực chỉ vì chúng xuất hiện nhiều lần.

Một lựa chọn là chuyển tên tài liệu, trang và ngày phát hành vào metadata, rồi loại phần trang trí khỏi nội dung chunk. Điều này giảm nhiễu mà vẫn giữ thông tin truy vết.

## 6. Overlap: giữ ngữ cảnh mà không nhân bản quá nhiều

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Ví dụ, chunk thứ nhất kết thúc bằng hai câu và chunk tiếp theo bắt đầu bằng chính hai câu đó. Mục tiêu là tránh mất ngữ cảnh khi ranh giới chia cắt một ý.

Overlap quá nhỏ có thể làm câu bị tách rời. Overlap quá lớn khiến nhiều chunk chứa cùng nội dung, làm tăng số vector và khiến top-k bị chiếm bởi các đoạn gần như giống nhau.

Khi chọn overlap:

- Bắt đầu với overlap nhỏ so với chunk size.
- Ưu tiên giữ trọn câu hoặc đoạn có quan hệ thay vì chọn một tỷ lệ cố định.
- Đánh giá số câu bị lặp giữa các chunk kề nhau.
- Kiểm tra top-k có trả về nhiều chunk kề nhau chỉ khác một phần nhỏ không.
- Khi tạo context, có thể loại phần overlap đã xuất hiện trong chunk trước nếu bảo đảm thứ tự và nguồn.

Overlap không phải là cách sửa mọi chunk quá ngắn. Nếu một chunk chỉ chứa tiêu đề, hãy gắn tiêu đề với nội dung của mục. Nếu một chunk quá dài, hãy chia theo cấu trúc. Đừng tăng overlap để che giấu vấn đề ranh giới.

## 7. Tạo một DocumentTransformer cho quy tắc riêng

TokenTextSplitter xử lý việc chia theo kích thước. Các quy tắc nghiệp vụ như loại bỏ đoạn rỗng, phát hiện hash trùng, gắn breadcrumb hoặc ghi báo cáo dedupe có thể đặt trong một transformer của ứng dụng.

Một transformer có thể thực hiện các bước theo thứ tự:

1. Chuẩn hóa newline và Unicode mà không thay đổi dữ kiện.
2. Loại Document rỗng hoặc chỉ chứa ký tự không có ý nghĩa.
3. Kiểm tra metadata bắt buộc.
4. Chạy splitter cho tài liệu dài.
5. Đánh dấu chunk ngắn để gộp hoặc review.
6. Phát hiện trùng chính xác trong cùng docId/version.
7. Ghi báo cáo về chunk bị gộp hoặc loại bỏ.
8. Trả danh sách Document đạt tiêu chí cho bước embedding.

Ví dụ cách ghép các bước trong service:

~~~java
List<Document> extracted = reader.read();

List<Document> normalized = normalizer.transform(extracted);

List<Document> split = tokenTextSplitter.transform(normalized);

List<Document> deduplicated = deduplicateExact(split);

List<Document> accepted = chunkQualityGate.apply(deduplicated);

vectorStore.write(accepted);
~~~

Trong ví dụ, normalizer và chunkQualityGate là thành phần do ứng dụng định nghĩa; deduplicateExact là helper minh họa ở phần trước. Với dữ liệu thực tế, quality gate không nên tự động xóa mọi chunk ngắn. Nó cần có ít nhất ba kết quả: ACCEPT, MERGE_OR_REVIEW và REJECT, cùng lý do cụ thể.

### Phân loại chunk theo quyết định

| Quyết định | Điều kiện ví dụ | Hành động |
|---|---|---|
| ACCEPT | Đủ ngữ cảnh, trong giới hạn token, metadata hợp lệ | Cho phép embedding |
| MERGE | Quá ngắn và có chunk cùng mục liền kề | Gộp rồi đo lại kích thước |
| SPLIT | Quá dài hoặc chứa nhiều chủ đề | Chia theo heading/đoạn/câu |
| DEDUPLICATE | Hash trùng trong cùng nguồn và phiên bản | Giữ bản chuẩn, lưu provenance |
| REVIEW | Gần trùng, thiếu metadata hoặc cấu trúc không rõ | Chuyển người kiểm tra |
| REJECT | Rỗng, chỉ có boilerplate hoặc nguồn không hợp lệ | Loại khỏi index, ghi lý do |

Nên giữ trạng thái và lý do trong báo cáo ingestion. Khi một chunk bị loại, cần biết vì sao và có thể tái tạo quyết định đó sau này.

## 8. Bảo toàn metadata và nguồn khi gộp/chia

Khi chia một Document thành nhiều chunk, mỗi chunk cần giữ các metadata nguồn như docId, source, version, page hoặc section. Khi gộp nhiều chunk, cần xác định metadata nào giống nhau và metadata nào phải biểu diễn thành tập giá trị.

Không gộp hai chunk khác tenant hoặc khác phạm vi quyền. Không gộp hai phiên bản tài liệu chỉ vì nội dung gần giống. Nếu gộp các đoạn từ nhiều trang, hãy giữ danh sách trang nguồn hoặc liên kết đến registry lưu provenance.

Các trường nên cân nhắc:

| Trường | Ý nghĩa |
|---|---|
| docId | Tài liệu gốc |
| version | Phiên bản nội dung |
| source | Đường dẫn hoặc định danh nguồn |
| section | Heading/mục chứa chunk |
| pageStart/pageEnd | Khoảng trang nếu chunk đi qua nhiều trang |
| chunkIndex | Thứ tự chunk trong tài liệu |
| chunkId | Định danh ổn định của chunk |
| contentHash | Hash sau chuẩn hóa |
| transformVersion | Phiên bản quy tắc chuẩn hóa/chunking |

Chunk ID ổn định giúp ingestion có thể chạy lại mà không tạo bản sao. Có thể tạo ID từ docId, version, section và chunkIndex hoặc từ một khóa nghiệp vụ ổn định khác. Nếu cách chunking thay đổi, transformVersion giúp phân biệt index được tạo bởi cấu hình nào.

## 9. Kiểm tra kết quả sau khi điều chỉnh

Không kết luận cấu hình tốt chỉ vì số chunk giảm hoặc kích thước đồng đều hơn. Phải kiểm tra xem retrieval và câu trả lời có cải thiện không.

### Kiểm tra ở cấp chunk

- Không còn chunk rỗng hoặc chỉ chứa boilerplate.
- Chunk ngắn có ý nghĩa độc lập hoặc đã được gắn heading/context.
- Chunk dài nằm trong giới hạn embedding và ngân sách prompt.
- Chunk không cắt rời phủ định, điều kiện, số liệu và đơn vị.
- Chunk trùng chính xác được xử lý theo đúng phạm vi nguồn/phiên bản.
- Metadata và thứ tự nguồn còn nguyên.

### Kiểm tra ở cấp retrieval

Dùng bộ câu hỏi có đáp án kiểm chứng. Với mỗi câu hỏi, ghi tài liệu và chunk kỳ vọng. Sau khi thay chunk size, overlap hoặc dedupe, so sánh:

- Recall@k: bằng chứng cần thiết có xuất hiện trong top-k không?
- Precision@k: có bao nhiêu kết quả đầu thực sự liên quan?
- MRR hoặc nDCG: bằng chứng quan trọng được xếp hạng ở vị trí nào?
- Unique-source ratio: top-k có đến từ nhiều nguồn/đoạn độc lập hay chủ yếu là bản lặp?
- Context token count: tổng token được đưa vào prompt có giảm không?
- Answer correctness và citation accuracy: câu trả lời có đúng và dẫn đúng nguồn không?

Một chỉ số dedupe cao chưa chắc là tốt. Nếu hệ thống loại nhầm các điều khoản khác phiên bản, retrieval có thể mất bằng chứng cần thiết. Cần đánh giá cả độ chính xác lẫn khả năng truy vết.

### Kiểm tra các trường hợp biên

Tập kiểm thử nên có:

1. Tiêu đề ngắn theo sau bởi đoạn giải thích.
2. Câu phủ định ngắn nhưng quan trọng.
3. Bảng có hàng ngắn và tên cột.
4. Một mục dài hơn giới hạn chunk.
5. Header/footer lặp ở nhiều trang.
6. Hai đoạn gần giống nhưng khác ngày hiệu lực.
7. Nội dung overlap giữa hai chunk liền kề.
8. Hai tài liệu độc lập có câu chữ giống nhau.
9. Tài liệu có nhiều tenant hoặc accessGroup.
10. Tài liệu được ingestion lại sau retry.

## 10. Ví dụ thực hành với chính sách hoàn tiền

Giả sử nguồn có nội dung:

~~~text
Chính sách hoàn tiền

1. Thời hạn
Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày nhận hàng.

2. Điều kiện
Sản phẩm phải chưa qua sử dụng và còn bao bì gốc.

3. Ngoại lệ
Thẻ quà tặng kỹ thuật số không được hoàn tiền.
~~~

Một cách chia sai có thể tạo ra:

| Chunk | Nội dung | Vấn đề |
|---|---|---|
| C01 | Chính sách hoàn tiền | Chỉ có tiêu đề |
| C02 | 1. Thời hạn | Quá ngắn, thiếu dữ kiện |
| C03 | Khách hàng có thể gửi yêu cầu hoàn tiền trong vòng 30 ngày... | Có thể hợp lệ nếu giữ đủ câu |
| C04 | 2. Điều kiện | Tiêu đề đứng riêng |
| C05 | Sản phẩm phải chưa qua sử dụng... | Cần giữ tên mục để hiểu điều kiện |
| C06 | 3. Ngoại lệ | Tiêu đề đứng riêng |
| C07 | Thẻ quà tặng kỹ thuật số không được hoàn tiền. | Câu ngắn nhưng có ý nghĩa quan trọng |

Cách xử lý đề xuất:

- Gộp C01 và C02 vào breadcrumb hoặc heading cho C03.
- Giữ C03 với nội dung đầy đủ và metadata section=refund-period.
- Gắn tiêu đề “Điều kiện hoàn tiền” vào C05.
- Giữ C07 vì đó là ngoại lệ quan trọng; gắn tiêu đề “Ngoại lệ hoàn tiền”.
- Không gộp C07 với một mục không liên quan chỉ để tăng kích thước.

Nếu tài liệu có thêm nhiều điều khoản, dùng splitter để chia mục dài thành các chunk nhỏ hơn. Nếu hai trang có cùng footer, loại footer khỏi nội dung nhưng giữ số trang trong metadata.

Tạo các câu hỏi kiểm chứng:

| Câu hỏi | Bằng chứng kỳ vọng |
|---|---|
| Tôi có bao lâu để yêu cầu hoàn tiền? | C03, mục thời hạn |
| Sản phẩm phải đáp ứng điều kiện gì? | C05, mục điều kiện |
| Thẻ quà tặng kỹ thuật số có được hoàn tiền không? | C07, mục ngoại lệ |
| Chính sách hoàn tiền có hiệu lực từ ngày nào? | Chỉ trả lời nếu nguồn có metadata/ngày hiệu lực được cung cấp |

Sau khi ghi vào VectorStore, kiểm tra kết quả top-k và citation. Đặc biệt, câu hỏi về ngoại lệ cần tìm được C07 dù chunk này ngắn. Nếu quality gate loại mọi chunk dưới 100 ký tự, hệ thống có thể mất chính điều khoản quan trọng này.

## 11. Bài thực hành hoàn thành

1. Chọn một tài liệu có tiêu đề, nhiều mục, bảng và header/footer.
2. Chạy reader và lưu danh sách Document gốc cùng metadata.
3. Dùng TokenTextSplitter tạo baseline; ghi số chunk và phân bố token.
4. Tìm chunk chỉ chứa tiêu đề, số trang hoặc một câu thiếu chủ thể.
5. Gộp các chunk ngắn cùng section; giữ riêng điều kiện ngắn nhưng quan trọng.
6. Tìm chunk vượt giới hạn; chia theo heading, đoạn hoặc câu.
7. Tính hash để phát hiện bản trùng chính xác trong cùng docId/version.
8. Phát hiện header/footer lặp và kiểm tra nội dung gần trùng.
9. Giữ provenance cho mọi chunk được gộp hoặc loại bỏ.
10. Ghi tập chunk mới vào index thử nghiệm và chạy bộ câu hỏi kiểm chứng.
11. So sánh Recall@k, Precision@k, số token context, citation và chi phí embedding.
12. Chọn cấu hình có chất lượng retrieval phù hợp và ghi lại transformVersion.

Bài thực hành đạt khi người học giải thích được vì sao một chunk được giữ, gộp, chia, khử trùng hoặc chuyển review; chứng minh các dữ kiện quan trọng vẫn truy xuất được; và xác định được nguồn của từng chunk sau khi biến đổi.

## 12. Checklist trước khi ghi chunk vào VectorStore

- [ ] Đã đo kích thước bằng tokenizer phù hợp với embedding model.
- [ ] Chunk rỗng hoặc chỉ chứa boilerplate đã được xử lý.
- [ ] Chunk ngắn có ý nghĩa hoặc được bổ sung heading/context.
- [ ] Không gộp qua ranh giới section, version, tenant hoặc quyền truy cập.
- [ ] Chunk dài đã được chia theo cấu trúc và không cắt rời dữ kiện.
- [ ] Overlap đủ giữ ngữ cảnh nhưng không nhân bản quá mức.
- [ ] Trùng chính xác được kiểm tra trong cùng phạm vi nguồn và phiên bản.
- [ ] Near-duplicate được review, không xóa chỉ dựa trên embedding similarity.
- [ ] Header/footer lặp được xử lý nhưng metadata nguồn vẫn còn.
- [ ] Mọi chunk giữ docId, source, version và vị trí cần thiết.
- [ ] Chunk bị gộp hoặc loại có báo cáo provenance và lý do.
- [ ] Đã chạy đánh giá retrieval và câu trả lời trên bộ câu hỏi chuẩn.
- [ ] Đã ghi lại cấu hình splitter, dedupe và transformVersion.

Xử lý chunk ngắn, dài và trùng lặp là quá trình cân bằng giữa ngữ cảnh, độ chính xác retrieval, khả năng truy vết và chi phí. Khi có tiêu chí đo lường, quy tắc biến đổi rõ ràng và bộ câu hỏi kiểm chứng, pipeline SPRING_AI_RAG có thể tạo các đoạn dữ liệu hữu ích cho embedding và cung cấp bằng chứng tốt hơn cho bước generation.

