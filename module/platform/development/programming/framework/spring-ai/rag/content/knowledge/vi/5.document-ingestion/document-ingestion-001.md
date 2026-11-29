# DocumentReader, DocumentTransformer và DocumentWriter trong ETL

Trong Spring AI, quá trình đưa tài liệu vào hệ thống RAG có thể tổ chức theo mô hình ETL: đọc dữ liệu từ nguồn, biến đổi thành các Document phù hợp cho truy xuất, rồi ghi kết quả vào nơi lưu trữ. Ba abstraction chính là DocumentReader, DocumentTransformer và DocumentWriter. Chúng giúp tách việc lấy dữ liệu, chuẩn hóa/chia nhỏ dữ liệu và lưu trữ thành các bước có thể thay thế, kiểm thử và vận hành độc lập.

Bài học này giải thích trách nhiệm và cách phối hợp ba thành phần trong một pipeline Spring AI. Trọng tâm là hiểu dữ liệu đi qua từng bước như thế nào, metadata được giữ ra sao, cách xử lý tài liệu từ nhiều định dạng và cách xây dựng quy trình nạp có thể chạy lại an toàn. Đây là nền tảng để chuẩn bị embedding và vector store cho ứng dụng SPRING_AI_RAG, đồng thời hỗ trợ truy vết nguồn, đánh giá chất lượng retrieval, bảo vệ dữ liệu và kiểm soát chi phí.

## 1. ETL trong bài toán RAG

ETL là viết tắt của Extract, Transform, Load:

- **Extract:** đọc dữ liệu từ file, hệ thống nội bộ, cơ sở dữ liệu, website hoặc nguồn khác.
- **Transform:** trích xuất nội dung, làm sạch, chuẩn hóa, bổ sung metadata và chia tài liệu thành các đoạn phù hợp.
- **Load:** ghi các Document đã chuẩn bị vào vector store hoặc đích lưu trữ khác.

Trong RAG, kết quả ETL thường là tập Document có nội dung văn bản, metadata và định danh ổn định. Vector store có thể dùng embedding model đã cấu hình để chuyển nội dung thành vector khi ghi dữ liệu. Khi người dùng đặt câu hỏi, hệ thống tìm các Document liên quan và đưa nội dung phù hợp vào context của LLM.

ETL không chỉ là thao tác đọc file rồi gọi một lệnh lưu. Một tài liệu có thể chứa nhiều trang, bảng, tiêu đề, đoạn mã, hình ảnh hoặc thông tin nhạy cảm. Nếu bước trích xuất làm mất cấu trúc, bước chia đoạn có thể cắt rời điều kiện khỏi kết luận. Nếu metadata không được giữ, ứng dụng sẽ khó dẫn nguồn hoặc lọc theo quyền. Nếu bước ghi không quản lý phiên bản, chạy ingestion lần thứ hai có thể tạo dữ liệu trùng hoặc giữ lại nội dung đã hết hiệu lực.

### Luồng tổng quát

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["DocumentReader"]
    B --> C["Document"]
    C --> D["DocumentTransformer"]
    D --> E["Document / chunks"]
    E --> F["DocumentWriter"]
    F --> G[("VectorStore hoặc đích lưu trữ")]
    G --> H["Retrieval khi có câu hỏi"]
~~~

Ba abstraction tương ứng với ba hợp đồng đơn giản:

| Thành phần | Hợp đồng Java | Trách nhiệm |
|---|---|---|
| DocumentReader | Supplier<List<Document>> | Cung cấp danh sách Document từ một nguồn |
| DocumentTransformer | Function<List<Document>, List<Document>> | Nhận một batch Document và trả về batch đã biến đổi |
| DocumentWriter | Consumer<List<Document>> | Nhận batch Document và ghi đến đích |

Spring AI cung cấp các phương thức mang ý nghĩa miền nghiệp vụ bên cạnh các phương thức hàm Java:

| Hợp đồng hàm | Phương thức dễ đọc theo ETL |
|---|---|
| DocumentReader.get() | DocumentReader.read() |
| DocumentTransformer.apply(...) | DocumentTransformer.transform(...) |
| DocumentWriter.accept(...) | DocumentWriter.write(...) |

Những phương thức theo tên ETL là cách gọi thuận tiện trên các abstraction tương ứng. Vì vậy, có thể kết hợp pipeline theo kiểu hàm hoặc dùng tên read, transform và write để mã nguồn dễ hiểu hơn.

## 2. DocumentReader: đọc và trích xuất dữ liệu nguồn

DocumentReader chịu trách nhiệm lấy dữ liệu từ nguồn và tạo ra một hoặc nhiều Document. Reader nên tập trung vào việc hiểu định dạng và trích xuất nội dung. Việc chia chunk, tạo embedding hay ghi vector thường thuộc các bước sau.

Một Document trong Spring AI biểu diễn nội dung cùng metadata. Metadata có thể chứa tên file, đường dẫn nguồn, trang, tiêu đề, ngày phát hành, loại tài liệu, mã bản ghi hoặc các thuộc tính cần thiết cho lọc và truy vết.

### Các reader thường gặp

Spring AI có nhiều reader cho các định dạng khác nhau. Việc chọn reader phụ thuộc cấu trúc nguồn và mục tiêu trích xuất.

| Reader | Nguồn phù hợp | Đặc điểm sử dụng |
|---|---|---|
| TextReader | TXT và văn bản thuần | Đọc nội dung file thành Document; có thể bổ sung custom metadata |
| JsonReader | JSON object hoặc array | Chọn các key cần trích xuất thành nội dung và tạo metadata |
| MarkdownDocumentReader | Markdown | Có thể tách theo heading, paragraph, code block, blockquote hoặc horizontal rule theo cấu hình |
| JsoupDocumentReader | HTML | Dùng CSS selector để chọn vùng nội dung; có thể lấy title, meta tag và URL liên kết |
| PagePdfDocumentReader | PDF | Trích xuất theo trang hoặc nhóm trang |
| ParagraphPdfDocumentReader | PDF có cấu trúc mục lục phù hợp | Có thể chia theo các mục/đoạn dựa trên PDF catalog |
| TikaDocumentReader | Nhiều định dạng như DOC, DOCX, PPT, PPTX, PDF, HTML | Dùng Apache Tika để trích xuất nội dung từ nhiều loại file |

Một số reader nằm trong module dependency riêng, chẳng hạn reader cho PDF, Markdown, HTML hoặc Tika. Cần thêm đúng dependency theo tài liệu Spring AI của phiên bản dự án đang sử dụng.

### Ví dụ đọc file văn bản

Giả sử tài liệu được đặt trong classpath tại resources/rag-lab/policies/refund-policy.txt:

~~~java
Resource resource = new ClassPathResource(
    "rag-lab/policies/refund-policy.txt"
);

TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("docId", "REFUND-001");
reader.getCustomMetadata().put("version", "3");
reader.getCustomMetadata().put("category", "refund");

List<Document> documents = reader.read();
~~~

TextReader đọc nội dung file thành một Document. Reader tự bổ sung một số metadata như nguồn và charset; custom metadata cho phép ứng dụng thêm định danh và thông tin nghiệp vụ. Với file văn bản lớn, cần lưu ý toàn bộ nội dung được đọc vào bộ nhớ trước khi xử lý tiếp.

### Ví dụ đọc JSON

Với dữ liệu JSON, ta có thể chọn trường mô tả làm nội dung Document:

~~~java
JsonReader reader = new JsonReader(
    new ClassPathResource("rag-lab/products.json"),
    "description",
    "specification"
);

List<Document> documents = reader.read();
~~~

Nếu JSON có nhiều trường, chỉ chọn những trường thực sự hữu ích cho truy xuất. Mã sản phẩm, loại sản phẩm, trạng thái và phiên bản thường nên được lưu thành metadata để có thể lọc chính xác; không nhất thiết ghép tất cả thành một đoạn văn dài.

### Ví dụ đọc HTML

Khi đọc trang HTML, cần xác định vùng nội dung có giá trị. Nếu lấy toàn bộ body một cách máy móc, Document có thể chứa menu, footer, quảng cáo hoặc nội dung điều hướng lặp lại.

~~~java
JsoupDocumentReaderConfig config =
    JsoupDocumentReaderConfig.builder()
        .selector("article p")
        .includeLinkUrls(true)
        .metadataTags(List.of("author", "date"))
        .additionalMetadata("source", "product-guide.html")
        .build();

JsoupDocumentReader reader =
    new JsoupDocumentReader(resource, config);

List<Document> documents = reader.read();
~~~

Selector ở ví dụ chỉ lấy các đoạn paragraph nằm trong article. Với website thực tế, cần kiểm tra HTML mẫu và cấu trúc trang trước khi chọn selector.

### Chọn reader theo cấu trúc, không chỉ theo phần mở rộng

Hai file cùng phần mở rộng có thể có chất lượng trích xuất rất khác nhau. PDF có thể là văn bản có thể chọn, PDF scan cần OCR, hoặc PDF chứa bảng nhiều cột. Tài liệu DOCX có thể có bảng và header/footer; HTML có thể chứa phần nội dung chính trong một vùng cụ thể. Hãy mở một mẫu đầu vào và kiểm tra Document đầu ra trước khi chạy hàng loạt.

Đối với nguồn dữ liệu lớn, cần kiểm soát kích thước đầu vào, kích thước nội dung trích xuất, timeout và bộ nhớ. Một số reader có giới hạn số ký tự hoặc giới hạn tài nguyên để tránh tài liệu quá lớn làm cạn bộ nhớ. Chỉ tăng giới hạn sau khi hiểu tác động đến heap và thời gian xử lý.

**Lưu ý an toàn:** không tạo reader từ URL do người dùng tùy ý gửi lên mà không kiểm tra. Một URL có thể trỏ đến địa chỉ nội bộ hoặc dịch vụ nhạy cảm. Nên dùng danh sách nguồn được cho phép, xác thực scheme/host, giới hạn redirect và kích thước tải xuống, đồng thời áp dụng timeout. Với upload, kiểm tra loại file thực tế, kích thước và quyền truy cập trước khi trích xuất.

## 3. DocumentTransformer: biến đổi Document theo mục tiêu truy xuất

DocumentTransformer nhận một danh sách Document và trả về danh sách đã được biến đổi. Transformer có thể làm sạch nội dung, chuẩn hóa định dạng, chia nhỏ tài liệu, thêm metadata hoặc làm giàu ngữ cảnh.

Các transformer thường được nối tiếp nhau. Thứ tự rất quan trọng: nên loại bỏ phần thừa và giữ cấu trúc có ý nghĩa trước khi chia đoạn; sau đó mới áp dụng các bước làm giàu metadata cần thiết.

### Các nhóm biến đổi

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Chuẩn hóa nội dung | Chuẩn hóa khoảng trắng, ký tự lỗi, header/footer lặp | Giảm nhiễu và tạo nội dung nhất quán |
| Chia đoạn | TokenTextSplitter | Tạo chunk phù hợp giới hạn token và retrieval |
| Chuẩn hóa định dạng | ContentFormatTransformer | Đưa nội dung về định dạng thống nhất |
| Làm giàu metadata bằng từ khóa | KeywordMetadataEnricher | Thêm từ khóa hỗ trợ tìm kiếm và phân loại |
| Làm giàu metadata bằng tóm tắt | SummaryMetadataEnricher | Thêm tóm tắt của đoạn hoặc các phần liền kề |

Không phải mọi bước đều cần LLM. Chuẩn hóa văn bản và chia chunk có thể thực hiện bằng quy tắc xác định. KeywordMetadataEnricher và SummaryMetadataEnricher dùng ChatModel để tạo metadata, do đó có thể tăng chi phí, độ trễ và rủi ro tạo metadata không chính xác. Chỉ nên dùng khi có nhu cầu được đánh giá rõ ràng.

### Chia đoạn bằng TokenTextSplitter

Tài liệu dài thường cần được chia thành nhiều chunk để embedding và truy xuất. TokenTextSplitter là một DocumentTransformer dựa trên số token. Nó cố gắng giữ các điểm ngắt hợp lý theo dấu câu và có thể cấu hình kích thước, overlap cùng các giới hạn khác.

~~~java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withMinChunkSizeChars(250)
    .withMinChunkLengthToEmbed(20)
    .withMaxNumChunks(5000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(documents);
~~~

Các tham số trong ví dụ là điểm bắt đầu để thử nghiệm, không phải cấu hình tối ưu cho mọi dữ liệu:

- chunkSize đặt kích thước mục tiêu theo token.
- minChunkSizeChars giúp tránh tạo các đoạn quá ngắn trong quá trình tìm điểm ngắt.
- minChunkLengthToEmbed loại các đoạn dưới ngưỡng ký tự được cấu hình.
- maxNumChunks giới hạn số chunk được tạo từ một lần xử lý.
- keepSeparator quyết định có giữ dấu phân cách như newline trong chunk hay không.
- chunkOverlap, nếu được cấu hình, giữ lại một phần token ở ranh giới hai chunk.

Overlap có thể giữ ngữ cảnh khi câu hoặc ý nằm sát ranh giới, nhưng phần lặp được embedding và lưu nhiều lần, làm tăng dung lượng và chi phí. Cần đánh giá bằng câu hỏi thật thay vì tăng overlap theo cảm tính.

TokenTextSplitter giữ metadata từ Document gốc và sao chép metadata đó sang các chunk được tạo ra. Điều này rất quan trọng: mỗi chunk cần giữ docId, source, version, quyền truy cập và các trường cần thiết để dẫn nguồn sau retrieval.

### Làm giàu metadata

KeywordMetadataEnricher có thể dùng ChatModel để sinh một số từ khóa và thêm chúng vào metadata, thường dưới khóa excerpt_keywords. Những từ khóa này có thể hỗ trợ lọc hoặc tìm kiếm tùy thiết kế ứng dụng. Vì đây là nội dung do model sinh, nên cần xem chúng là metadata gợi ý và đánh giá trước khi dùng làm điều kiện nghiệp vụ hoặc phân quyền.

SummaryMetadataEnricher tạo tóm tắt và có thể bổ sung metadata cho phần hiện tại, phần trước hoặc phần tiếp theo. Tóm tắt giúp truy xuất trong các tài liệu có cấu trúc dài, nhưng không thay thế văn bản nguồn. Khi trả lời câu hỏi đòi hỏi con số, điều kiện hoặc câu chữ chính xác, retrieval vẫn cần đưa đoạn gốc có bằng chứng vào context.

Ví dụ tạo keyword metadata:

~~~java
KeywordMetadataEnricher enricher =
    KeywordMetadataEnricher.builder(chatModel)
        .keywordCount(5)
        .build();

List<Document> enriched = enricher.transform(chunks);
~~~

Ví dụ này phát sinh lời gọi ChatModel trong quá trình ingestion. Nếu chạy lại cùng một tài liệu, hệ thống có thể phải trả chi phí sinh từ khóa lần nữa. Có thể lưu kết quả enrichment theo phiên bản nội dung hoặc chỉ chạy khi nội dung nguồn thay đổi.

### Thứ tự transformer gợi ý

Một thứ tự cơ bản có thể là:

1. Chuẩn hóa nội dung và loại phần lặp không mang ý nghĩa.
2. Bảo toàn tiêu đề, mục, số trang và thông tin cấu trúc.
3. Chia tài liệu thành chunk.
4. Kiểm tra chunk quá ngắn, trùng lặp hoặc mất ngữ cảnh.
5. Bổ sung metadata xác định nguồn và phiên bản.
6. Chỉ khi có ích mới chạy transformer làm giàu bằng LLM.

Một số metadata cần được gắn từ đầu, ngay khi reader tạo Document, để mọi transformer có thể giữ lại. Metadata bổ sung sau chunking nên được áp dụng nhất quán cho từng chunk liên quan.

## 4. DocumentWriter: ghi Document đến đích lưu trữ

DocumentWriter nhận danh sách Document đã qua biến đổi và chuyển chúng đến đích. Trong pipeline RAG, đích thường là VectorStore. VectorStore triển khai hợp đồng DocumentWriter, vì vậy có thể dùng phương thức write hoặc accept để ghi một batch.

Một số ứng dụng còn dùng FileDocumentWriter để ghi nội dung Document ra file, chẳng hạn phục vụ kiểm tra đầu ra trích xuất hoặc debug pipeline.

| Writer | Đích | Trường hợp sử dụng |
|---|---|---|
| VectorStore | Vector database hoặc vector index | Lưu Document để phục vụ similarity search |
| FileDocumentWriter | File văn bản | Xuất kết quả trích xuất để kiểm tra hoặc lưu bản debug |
| Custom DocumentWriter | Hệ thống do ứng dụng định nghĩa | Ghi vào kho dữ liệu, hàng đợi hoặc dịch vụ nội bộ theo yêu cầu |

### Ghi vào VectorStore

~~~java
DocumentWriter writer = vectorStore;
writer.write(chunks);
~~~

Có thể gọi trực tiếp:

~~~java
vectorStore.accept(chunks);
~~~

VectorStore sử dụng cấu hình embedding model tương ứng để tạo vector cho nội dung khi thêm Document. Khả năng upsert, xóa, lọc metadata, batch và giao dịch phụ thuộc implementation cụ thể. Cần kiểm tra hành vi khi ghi trùng ID và cách xử lý lỗi một phần.

### Ghi ra file để kiểm tra

~~~java
FileDocumentWriter fileWriter =
    new FileDocumentWriter(
        "build/ingestion-preview.txt",
        true,
        MetadataMode.ALL,
        false
    );

fileWriter.write(chunks);
~~~

FileDocumentWriter hữu ích để quan sát nội dung sau reader và transformer. Cần chú ý writer này dùng encoding mặc định của hệ điều hành theo triển khai tài liệu hiện hành; nếu cần file UTF-8 có bảo đảm, hãy dùng cơ chế ghi file mà ứng dụng kiểm soát encoding. Không dùng file preview làm kho dữ liệu chính cho retrieval.

## 5. Ghép ba thành phần thành pipeline ETL

Một pipeline cơ bản có thể viết theo từng bước để dễ debug:

~~~java
Resource resource = new ClassPathResource(
    "rag-lab/policies/refund-policy.txt"
);

// Extract
TextReader reader = new TextReader(resource);
reader.getCustomMetadata().put("docId", "REFUND-001");
reader.getCustomMetadata().put("version", "3");
reader.getCustomMetadata().put("category", "refund");

List<Document> sourceDocuments = reader.read();

// Transform
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(700)
    .withMinChunkSizeChars(250)
    .withMinChunkLengthToEmbed(20)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.transform(sourceDocuments);

// Load
DocumentWriter writer = vectorStore;
writer.write(chunks);
~~~

Đoạn mã trên là ví dụ trong một service đã được cấu hình Resource và VectorStore. Các import và dependency của reader cụ thể cần được bổ sung theo định dạng nguồn và phiên bản Spring AI.

Có thể viết ngắn gọn hơn theo kiểu hàm:

~~~java
vectorStore.write(
    splitter.transform(
        reader.read()
    )
);
~~~

Cách viết ngắn phù hợp khi pipeline đơn giản. Trong giai đoạn phát triển và vận hành, giữ kết quả từng bước thành biến riêng thường hữu ích hơn: có thể ghi nhận số lượng Document đầu vào, số chunk đầu ra, kiểm tra metadata và xác định chính xác bước gây lỗi.

### Pipeline nhiều transformer

Có thể nối nhiều transformer theo thứ tự:

~~~java
List<Document> extracted = reader.read();

List<Document> normalized = normalizer.transform(extracted);
List<Document> chunks = splitter.transform(normalized);
List<Document> enriched = metadataEnricher.transform(chunks);

writer.write(enriched);
~~~

Trong ví dụ, normalizer là transformer của ứng dụng và metadataEnricher là transformer đã cấu hình. Mỗi bước cần có hợp đồng rõ: đầu vào nào được chấp nhận, metadata nào được thêm hoặc giữ, và lỗi được báo như thế nào.

### Vì sao không nên gom toàn bộ logic vào một hàm?

Nếu một hàm duy nhất vừa tải file, parse, chia chunk, gọi model để sinh metadata và ghi vector, rất khó xác định nguyên nhân khi kết quả sai. Tách theo ETL giúp:

- Thay parser mà không phải viết lại logic lưu vector.
- Thử nhiều chiến lược chunking trên cùng dữ liệu đã trích xuất.
- Kiểm tra nội dung và metadata trước khi gọi embedding.
- Dùng cùng dữ liệu đã chuẩn bị để so sánh các vector store.
- Đo chi phí riêng của trích xuất, enrichment và embedding.

## 6. Quản lý metadata xuyên suốt pipeline

Metadata là cầu nối giữa chunk và tài liệu nguồn. Khi một câu trả lời cần dẫn nguồn, hệ thống phải truy ngược từ Document được retrieval đến file, phiên bản và vị trí cụ thể.

Một tập metadata tối thiểu thường gồm:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| docId | POLICY-REFUND-001 | Định danh tài liệu gốc |
| source | policies/refund-policy.txt | Đường dẫn hoặc URI nguồn đã được kiểm soát |
| version | 3 | Phiên bản nội dung |
| title | Chính sách hoàn tiền | Tên hiển thị |
| page | 4 | Trang nguồn nếu có |
| section | refund-period | Mục hoặc phần nội dung |
| chunkIndex | 2 | Vị trí chunk trong tài liệu |
| tenantId | tenant-a | Phạm vi dữ liệu nếu hệ thống đa tenant |
| accessGroup | support-team | Nhóm được phép truy cập theo chính sách |

Không phải mọi trường đều cần cho mọi ứng dụng. Chỉ lưu metadata có mục đích rõ ràng và kiểm tra kiểu dữ liệu mà vector store hỗ trợ. Đặc biệt, tenantId và accessGroup phải được tạo từ nguồn tin cậy phía máy chủ. Không cho phép người tải tài liệu tự gán quyền truy cập tùy ý.

Khi transformer chia một Document thành nhiều chunk, metadata nguồn và quyền cần được sao chép sang tất cả chunk. Nếu metadata bị mất ở một bước, các chunk có thể vẫn được tìm thấy nhưng không thể xác định đúng nguồn hoặc lọc theo quyền.

Cần phân biệt metadata dùng để mô tả tài liệu với metadata dùng để thực thi chính sách truy cập. Metadata mô tả có thể đến từ file nguồn sau khi kiểm tra. Metadata phân quyền phải được đối chiếu với danh tính và chính sách của ứng dụng; không thể coi một trường văn bản trong tài liệu là bằng chứng rằng người dùng được phép đọc nó.

## 7. Thiết kế ingestion có thể chạy lại an toàn

Trong môi trường thật, ingestion có thể chạy nhiều lần do lịch đồng bộ, retry, người quản trị tải lại file hoặc job bị gián đoạn. Nếu mỗi lần chạy đều thêm vector mới mà không xác định bản ghi cũ, vector store sẽ chứa nhiều bản sao.

Một quy trình có thể chạy lại an toàn cần có định danh ổn định cho tài liệu và chunk. Có thể xây dựng ID chunk từ docId, version và chunkIndex, hoặc dùng ID do ứng dụng quản lý. Cách tạo ID cần ổn định giữa các lần chạy cùng một phiên bản corpus.

Khi tài liệu thay đổi:

1. Phát hiện tài liệu mới hoặc phiên bản mới.
2. Đọc và biến đổi nội dung của phiên bản đó.
3. Tạo định danh cho các chunk.
4. Ghi các chunk của phiên bản mới.
5. Chuyển trạng thái phiên bản sang active khi đã ghi đủ.
6. Xóa hoặc ngừng truy xuất các chunk của phiên bản cũ theo chính sách lưu trữ.

Với vector store không hỗ trợ transaction bao trùm nhiều batch, nên tránh xóa bản cũ trước khi chắc chắn bản mới đã được ghi đầy đủ. Một chiến lược an toàn là ghi phiên bản mới vào namespace/index riêng, kiểm tra số lượng và metadata, sau đó chuyển alias hoặc trạng thái active. Cơ chế cụ thể phụ thuộc vector store.

Khi tài liệu bị xóa hoặc thu hồi quyền, các chunk tương ứng phải được loại khỏi kết quả truy xuất. Xóa file nguồn không tự động xóa vector đã ghi trong kho. Cần có bảng hoặc registry ánh xạ docId/version sang các ID chunk để thực hiện xóa có mục tiêu.

## 8. Batch, hiệu năng và khả năng phục hồi

Đọc, biến đổi và ghi toàn bộ kho tài liệu trong một lần có thể gây áp lực bộ nhớ và làm job khó phục hồi. Với corpus lớn, nên xử lý theo batch hoặc theo tài liệu:

- Giới hạn kích thước file và số ký tự trích xuất.
- Chia danh sách Document thành batch có kích thước kiểm soát.
- Giới hạn số tác vụ embedding chạy đồng thời theo quota và khả năng của provider.
- Ghi nhận trạng thái từng tài liệu và từng batch.
- Retry có giới hạn cho lỗi tạm thời như timeout hoặc rate limit.
- Đưa tài liệu lỗi vào danh sách chờ xử lý lại, giữ nguyên nguyên nhân.
- Tránh retry vô hạn với file lỗi định dạng hoặc dữ liệu không hợp lệ.

Không phải reader nào cũng stream nội dung. Một số reader đọc toàn bộ file vào bộ nhớ rồi trả về danh sách Document. Khi cần xử lý file lớn, cần chọn reader phù hợp, giới hạn kích thước hoặc tự thiết kế cơ chế phân trang/streaming. Tương tự, writer có thể gửi batch đến vector store nhưng kích thước batch và giới hạn request phụ thuộc backend.

Không nên tăng concurrency chỉ để giảm thời gian. Embedding provider có thể giới hạn request theo phút hoặc token; vector database có thể giới hạn batch hoặc kết nối. Đo độ trễ và tỷ lệ lỗi trước khi điều chỉnh.

## 9. Quan sát pipeline và xử lý lỗi theo từng chặng

Một job ingestion cần trả lời được: tài liệu nào đã được đọc, bao nhiêu Document được tạo, bao nhiêu chunk được ghi, phiên bản nào đang hoạt động và lỗi xảy ra ở bước nào.

Có thể ghi nhận các chỉ số:

| Chặng | Chỉ số nên theo dõi |
|---|---|
| Reader | Số file đọc thành công/thất bại, thời gian đọc, số Document đầu ra, số ký tự |
| Transformer | Số Document đầu vào, số chunk đầu ra, kích thước chunk, thời gian xử lý |
| Enrichment | Số lần gọi model, token đầu vào/đầu ra, thời gian và lỗi |
| Writer | Số chunk ghi thành công/thất bại, thời gian ghi, số lần retry |
| Toàn job | Tổng thời gian, trạng thái, corpus version và số tài liệu hoàn tất |

Dùng ingestionJobId hoặc correlationId để liên kết log của các bước. Log nên chứa docId, version, batchId và mã lỗi. Hạn chế ghi toàn bộ nội dung tài liệu vào log, đặc biệt khi nguồn có dữ liệu cá nhân, bí mật kinh doanh hoặc thông tin xác thực.

| Biểu hiện | Chặng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không tạo được Document | Reader | Kiểm tra quyền đọc, định dạng, encoding, parser và giới hạn file |
| Nội dung bị thiếu hoặc lặp | Reader/Transformer | Kiểm tra selector, OCR, header/footer, cấu hình chia đoạn |
| Chunk mất metadata | Transformer | Kiểm tra metadata đầu vào và hành vi sao chép của transformer |
| Chunk quá ngắn hoặc quá dài | Transformer | Đo token, thử chunk size và điểm ngắt khác |
| Ghi vector thất bại | Writer | Kiểm tra kết nối, schema metadata, quota, batch size và timeout |
| Dữ liệu trùng sau retry | Writer/quản lý job | Kiểm tra ID ổn định, upsert và trạng thái job |
| Tài liệu cũ vẫn được truy xuất | Quản lý phiên bản | Kiểm tra thao tác xóa, trạng thái active và bộ lọc version |

Khi điều tra một câu trả lời RAG sai, nên kiểm tra từ nguồn đi về phía model: file gốc, Document do reader tạo, chunk sau transformer, dữ liệu đã ghi, kết quả retrieval và cuối cùng là context gửi cho LLM. Cách này giúp tìm được bước đầu tiên làm sai lệch bằng chứng.

## 10. Kiểm thử từng abstraction

Ba abstraction có hợp đồng đầu vào/đầu ra rõ ràng nên có thể kiểm thử riêng mà không cần gọi LLM hoặc vector database trong mọi test.

**Kiểm thử reader:** dùng file fixture nhỏ, đọc thành Document và xác nhận nội dung, số lượng, charset cùng metadata nguồn. Với HTML, kiểm tra selector loại bỏ đúng vùng điều hướng. Với PDF, kiểm tra số trang và nội dung trích xuất.

**Kiểm thử transformer:** đưa vào một Document có nội dung dài hơn giới hạn chunk, chạy splitter và xác nhận số chunk, giới hạn kích thước, metadata được giữ và không mất các câu quan trọng. Với nội dung tiếng Việt, kiểm tra dấu và điểm ngắt câu.

**Kiểm thử writer:** dùng một DocumentWriter giả để ghi nhận batch được truyền vào; xác nhận số lượng, ID và metadata. Sau đó có thể thêm integration test với vector store thật để kiểm tra ghi, tìm kiếm, lọc và xóa.

**Kiểm thử pipeline:** dùng một tài liệu fixture xuyên suốt reader → transformer → writer. Xác nhận tổng số chunk và khả năng truy vết từ mỗi chunk về tài liệu gốc. Kiểm thử lỗi ở mỗi chặng để bảo đảm job báo trạng thái rõ và không đánh dấu hoàn tất khi mới ghi được một phần.

Ví dụ một kiểm thử đơn giản cho transformer:

~~~java
@Test
void splitterPreservesSourceMetadata() {
    Document source = new Document(
        "Nội dung thử nghiệm đủ dài để được chia thành nhiều đoạn.",
        Map.of(
            "docId", "DOC-TEST-01",
            "source", "fixtures/test-policy.txt",
            "version", "1"
        )
    );

    TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(8)
        .withMinChunkSizeChars(5)
        .withMinChunkLengthToEmbed(1)
        .build();

    List<Document> chunks = splitter.transform(List.of(source));

    assertFalse(chunks.isEmpty());
    assertTrue(chunks.stream().allMatch(
        chunk -> "DOC-TEST-01".equals(
            chunk.getMetadata().get("docId")
        )
    ));
}
~~~

Đây là minh họa cấu trúc kiểm thử; các ngưỡng cần điều chỉnh theo hành vi splitter và phiên bản thư viện đang dùng. Nếu nội dung không vượt giới hạn chunk, splitter có thể trả về một chunk duy nhất. Hãy chọn fixture đủ dài để kiểm tra đúng hành vi cần xác minh.

## 11. Bài thực hành: nạp một chính sách vào VectorStore

Dùng một file chính sách hoàn tiền giả lập trong classpath. Mục tiêu là quan sát từng bước ETL và xác nhận metadata còn nguyên sau khi ghi.

**Bước 1 — Chuẩn bị file.** Tạo refund-policy.txt chứa tiêu đề, thời hạn yêu cầu, điều kiện, thời gian xử lý và ngoại lệ. Lưu file bằng UTF-8.

**Bước 2 — Đọc file.** Tạo TextReader với Resource trỏ đến file. Bổ sung docId, version và category bằng custom metadata. Gọi read và kiểm tra Document đầu ra.

**Bước 3 — Biến đổi.** Tạo TokenTextSplitter, chọn chunk size phù hợp. Gọi transform và kiểm tra từng chunk có nội dung đủ nghĩa, giữ docId, source và version.

**Bước 4 — Ghi dữ liệu.** Dùng VectorStore như một DocumentWriter và gọi write với danh sách chunk. Ghi nhận số chunk đã gửi và kết quả từ backend.

**Bước 5 — Kiểm tra truy xuất.** Tìm câu hỏi “Tôi có bao lâu kể từ khi nhận hàng để yêu cầu hoàn tiền?”. Kết quả cần có đoạn chứa thời hạn và mốc tính thời gian. Kiểm tra metadata của Document trả về để xác định đúng nguồn.

**Bước 6 — Chạy lại ingestion.** Chạy cùng tài liệu thêm một lần và quan sát hành vi ghi trùng của vector store. Sau đó thiết kế ID/upsert hoặc quy trình thay phiên bản để job có thể chạy lại an toàn.

**Bước 7 — Thử cập nhật và xóa.** Tạo phiên bản chính sách mới trong môi trường thử nghiệm, xác nhận retrieval không còn trả nội dung phiên bản cũ khi phiên bản mới đã được kích hoạt. Thử xóa tài liệu và xác minh các chunk tương ứng không còn xuất hiện.

## 12. Checklist hoàn thành

- [ ] Chọn reader phù hợp với định dạng và cấu trúc nguồn.
- [ ] Kiểm tra nội dung trích xuất, charset và metadata trước khi biến đổi.
- [ ] Bảo toàn docId, source, version và thông tin quyền qua mọi chunk.
- [ ] Chọn transformer theo mục tiêu; đo chất lượng chunk thay vì chọn cấu hình tùy ý.
- [ ] Hiểu chi phí và độ trễ nếu transformer gọi ChatModel để enrichment.
- [ ] Dùng DocumentWriter để tách logic lưu trữ khỏi logic đọc và biến đổi.
- [ ] Xác định hành vi ghi trùng, upsert và xóa theo vector store đang dùng.
- [ ] Có ID ổn định và chiến lược phiên bản để ingestion có thể chạy lại.
- [ ] Giới hạn kích thước file, batch, concurrency, timeout và retry.
- [ ] Theo dõi trạng thái reader, transformer, writer và toàn job.
- [ ] Có test riêng cho reader, transformer, writer và pipeline.
- [ ] Kiểm tra retrieval sau khi ghi để xác nhận bằng chứng và nguồn còn nguyên.

## 13. Tài liệu tham khảo

- Spring AI Reference — ETL Pipeline: https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html

Khi hiểu rõ DocumentReader, DocumentTransformer và DocumentWriter, người học có thể thiết kế ingestion thành các bước nhỏ, kiểm thử được và có thể thay thế. Điều đó giúp SPRING_AI_RAG tiếp nhận nhiều nguồn tài liệu, chuẩn hóa và chia chunk có kiểm soát, ghi dữ liệu vào vector store có thể truy vết, rồi cung cấp bằng chứng đáng tin cậy cho các bước retrieval và generation tiếp theo.

