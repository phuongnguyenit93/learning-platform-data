# Kiểm thử splitter bảo toàn nội dung, metadata và liên kết nguồn

Trong pipeline Spring AI RAG, splitter biến một `Document` lớn thành nhiều đoạn nhỏ để embedding và truy xuất. Một splitter có thể tạo ra các chunk đúng giới hạn token nhưng vẫn làm hỏng dữ liệu nếu bỏ mất câu ở ranh giới, cắt rời một hàng bảng, làm biến dạng code block hoặc không giữ metadata nguồn. Khi đó, vector store vẫn nhận dữ liệu và truy vấn vẫn có thể trả kết quả, nhưng câu trả lời có nguy cơ thiếu bằng chứng hoặc dẫn đến sai tài liệu.

Kiểm thử splitter cần xác minh ba nhóm bất biến: nội dung cần thiết vẫn được bao phủ; metadata của tài liệu gốc được giữ đúng trên các chunk; và mỗi chunk có thể truy ngược về đúng nguồn cùng vị trí bằng chứng. Với `TokenTextSplitter`, Spring AI sao chép metadata của tài liệu gốc sang các chunk, nhưng splitter không tự tạo mọi loại source offset hoặc deep link mà ứng dụng cần. Các liên kết đến section, trang hay dòng cụ thể cần được giữ từ reader hoặc bổ sung bằng một chiến lược offset-aware của ứng dụng.

## 1. Vị trí của splitter trong ETL của Spring AI

Spring AI tổ chức ETL tài liệu qua ba vai trò: `DocumentReader` đọc nguồn, `DocumentTransformer` biến đổi danh sách tài liệu và `DocumentWriter` ghi kết quả. `TokenTextSplitter` là một `DocumentTransformer`, nên có thể gọi qua `apply(...)` hoặc phương thức miền nghiệp vụ `transform(...)`.

```mermaid
flowchart LR
    A[DocumentReader] --> B[Document gốc]
    B --> C[TokenTextSplitter]
    C --> D[Chunk Documents]
    D --> E[Embedding]
    E --> F[VectorStore]
    D --> G[Kiểm tra nội dung, metadata, source link]
```

Kiểm thử splitter nên chạy độc lập trước khi gọi embedding hoặc vector store. Nếu test khởi động cả pipeline, lỗi có thể đến từ parser, tokenizer, embedding provider hoặc database, khiến việc xác định splitter có làm mất dữ liệu hay không trở nên khó khăn.

Hợp đồng của `DocumentTransformer` là nhận `List<Document>` và trả về `List<Document>`. Một input có thể tạo ra nhiều output; một batch có thể chứa nhiều tài liệu nguồn. Vì vậy, test phải kiểm tra cả quan hệ một-nhiều và việc không trộn metadata giữa các tài liệu.

## 2. Xác định các bất biến cần bảo toàn

Trước khi viết test, hãy xác định rõ điều gì phải còn đúng sau khi chia chunk. Không nên chỉ assert số lượng chunk hoặc kiểm tra một chuỗi xuất hiện trong chunk đầu tiên.

| Nhóm | Bất biến | Ví dụ kiểm tra |
|---|---|---|
| Nội dung | Mọi bằng chứng bắt buộc vẫn xuất hiện trong ít nhất một chunk | Mã lỗi, điều kiện, câu kết luận và định danh API không bị mất |
| Ranh giới | Chunk không làm hỏng cấu trúc cần thiết | Heading đi cùng đoạn, hàng bảng có đủ cột, code fence không bị cắt sai |
| Overlap | Vùng giao nhau đúng cấu hình và không tạo khoảng trống | Các token gần ranh giới được lặp theo số overlap đã đặt |
| Kích thước | Chunk tuân thủ giới hạn token và giới hạn số chunk | Dùng đúng encoding và kiểm tra chunk cuối |
| Metadata | Metadata nguồn được giữ trên mọi chunk liên quan | `source_id`, version, tenant, URI và quyền |
| Vị trí | Chunk truy ngược được về section/page/line/span | `page_number`, `section_id`, `start_offset`, `end_offset` |
| Định danh | Chunk ID không bị trùng và có thể tái tạo theo policy | Cùng source/version/config/span tạo cùng ID |
| Cách ly | Chunk của nguồn A không nhận metadata của nguồn B | Chia batch nhiều tài liệu và kiểm tra theo source ID |

Các bất biến nên được phân thành hai loại: bất biến của splitter tổng quát và bất biến do ứng dụng bổ sung. Ví dụ, `TokenTextSplitter` có thể giữ metadata hiện có, nhưng quy tắc tạo `source_uri#page=...` hoặc `start_offset` là trách nhiệm của reader hoặc custom transformer.

## 3. Hiểu đúng hành vi của TokenTextSplitter

Trong Spring AI 2.1.x, nên tạo splitter bằng builder. Các constructor cũ đã được deprecated. Các tham số quan trọng gồm:

| Tham số builder | Ý nghĩa | Giá trị mặc định được tài liệu mô tả |
|---|---|---:|
| `withEncodingType(...)` | Encoding dùng để đếm token | `CL100K_BASE` |
| `withChunkSize(...)` | Kích thước chunk mục tiêu tính bằng token | 800 |
| `withChunkOverlap(...)` | Số token lặp lại giữa các chunk liền kề | 0 |
| `withMinChunkSizeChars(...)` | Ngưỡng ký tự để tìm điểm ngắt phù hợp | 350 |
| `withMinChunkLengthToEmbed(...)` | Ngưỡng độ dài tối thiểu để đưa chunk vào kết quả | 5 |
| `withMaxNumChunks(...)` | Số chunk tối đa tạo từ một văn bản | 10.000 |
| `withKeepSeparator(...)` | Giữ dấu phân cách như newline trong chunk | `true` |
| `withPunctuationMarks(...)` | Các ký tự dùng làm điểm ngắt | `.`, `?`, `!`, newline |

Ví dụ cấu hình tường minh:

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withEncodingType(EncodingType.CL100K_BASE)
    .withChunkSize(500)
    .withChunkOverlap(40)
    .withMinChunkSizeChars(180)
    .withMinChunkLengthToEmbed(1)
    .withMaxNumChunks(2_000)
    .withKeepSeparator(true)
    .withPunctuationMarks(List.of('.', '?', '!', '\n', ';', '。'))
    .build();

List<Document> chunks = splitter.apply(List.of(sourceDocument));
```

Các con số trong ví dụ là cấu hình minh họa, không phải giá trị tối ưu cho mọi corpus. Khi test, hãy đặt chúng rõ ràng để kết quả không phụ thuộc thay đổi default giữa các phiên bản.

`TokenTextSplitter` đếm token theo encoding đã chọn, sau đó giải mã từng đoạn và có thể tìm điểm ngắt theo dấu câu. Overlap được tính bằng token và nằm trong kích thước chunk; nó làm tăng số token được lưu/embedding lặp lại. Với phiên bản 2.1.x, `withChunkOverlap(...)` đã được hỗ trợ; ở các phiên bản cũ hơn cần kiểm tra API tương ứng.

Một điểm quan trọng khi viết test: splitter có thể trim khoảng trắng ở ranh giới. Với văn bản nhỏ có token count không vượt `chunkSize`, hành vi từ Spring AI 2.0 là giữ nguyên thành một chunk thay vì chia tại dấu câu. Vì thế, không nên viết test giả định mọi dấu chấm đều tạo ra một chunk mới.

## 4. Tạo fixture có thể phát hiện mất nội dung

Fixture tốt phải chứa các điểm kiểm tra phân bố từ đầu đến cuối văn bản. Một fixture chỉ có một câu ngắn sẽ không kiểm tra được ranh giới chunk, overlap hoặc việc dừng ở `maxNumChunks`.

Ví dụ nội dung kiểm thử:

```java
String sourceText = """
    DOC-BEGIN-7F31
    # Quy trình triển khai

    Điều kiện trước khi nhận traffic: readiness probe phải thành công.
    Mã lỗi cần giữ nguyên là HTTP-429 và API /v1/embeddings.

    | Thành phần | Điều kiện | Thời hạn |
    |---|---|---:|
    | Readiness | Thành công liên tục | 30 giây |
    | Rollback | Health check thất bại | 5 phút |

    ```yaml
    readinessProbe:
      periodSeconds: 10
      failureThreshold: 3
    ```

    DOC-END-9A42
    """.repeat(35);
```

Fixture này có marker đầu/cuối, tiếng Việt có dấu, identifier chính xác, bảng và YAML. Khi chia chunk, test có thể phát hiện:

- Marker cuối bị mất do `maxNumChunks` quá thấp.
- `HTTP-429` hoặc `/v1/embeddings` bị cắt hoặc biến dạng.
- Hàng bảng mất một cột hoặc dòng separator.
- Code fence hoặc tên field YAML không còn nguyên vẹn.
- Ký tự tiếng Việt bị lỗi encoding.

Ngoài fixture dài, nên có các fixture ngắn hơn: một câu ngắn dưới `chunkSize`, một văn bản không có dấu câu, một văn bản chỉ có newline, một đoạn Unicode, một bảng dài và một code block dài. Mỗi fixture kiểm tra một hành vi cụ thể để khi test fail có thể tìm nguyên nhân nhanh.

## 5. Kiểm tra splitter tạo chunk và giữ metadata

Tạo `Document` với metadata nguồn rõ ràng trước khi chia. Dùng các giá trị scalar/immutable trong fixture để phép so sánh metadata không bị ảnh hưởng bởi object mutable dùng chung.

```java
@Test
void everyChunkKeepsOriginalSourceMetadata() {
    Map<String, Object> sourceMetadata = Map.of(
        "tenant_id", "tenant-a",
        "source_id", "deployment-guide",
        "source_version", "v4",
        "source_uri", "kb://runbooks/deployment-guide",
        "source_title", "Deployment Guide",
        "page_number", 12
    );
    Document source = new Document(longFixture(), sourceMetadata);

    List<Document> chunks = splitter.apply(List.of(source));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk ->
        assertThat(chunk.getMetadata())
            .containsAllEntriesOf(sourceMetadata)
    );
}
```

`TokenTextSplitter` sao chép metadata của tài liệu gốc sang các chunk. Test trên xác minh các trường provenance quan trọng không bị mất. Nếu ứng dụng bổ sung metadata theo chunk như `chunk_index`, `start_offset` hoặc `end_offset`, hãy kiểm tra các trường đó riêng; chúng không phải metadata mà splitter mặc định tự suy ra.

Nên kiểm tra cả trường bắt buộc và giá trị cụ thể. Chỉ assert `containsKey("source_uri")` chưa đủ vì giá trị có thể bị thay bằng URI của tài liệu khác. Với một batch gồm nhiều nguồn, mỗi chunk phải mang đúng `source_id`, `source_version` và `tenant_id` của nguồn sinh ra nó.

## 6. Kiểm tra nội dung không bị mất

Với splitter tổng quát, việc nối các chunk lại không phải lúc nào cũng tái tạo byte-for-byte văn bản gốc. Splitter có thể trim khoảng trắng, giữ hoặc bỏ separator theo cấu hình, và overlap làm nội dung xuất hiện lặp lại. Do đó, cần chọn phép kiểm tra phù hợp với mục tiêu.

### Kiểm tra các bằng chứng bắt buộc

Đây là phép kiểm tra thực dụng cho `TokenTextSplitter`: mỗi cụm bằng chứng quan trọng phải còn nguyên trong ít nhất một chunk.

```java
@Test
void keepsRequiredEvidenceAcrossChunks() {
    List<Document> chunks = splitter.apply(
        List.of(new Document(longFixture()))
    );

    List<String> texts = chunks.stream()
        .map(Document::getText)
        .toList();

    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("DOC-BEGIN-7F31"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("HTTP-429"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("/v1/embeddings"));
    assertThat(texts).anySatisfy(text ->
        assertThat(text).contains("DOC-END-9A42"));
}
```

Các marker cần được đặt sao cho phù hợp với cấu hình chunk và overlap. Nếu một câu quan trọng có thể dài hơn chunk size, hãy kiểm tra bằng các span nhỏ hơn hoặc dùng splitter có cấu trúc để không cắt câu ở vị trí không thể phục hồi.

### Kiểm tra round-trip khi không overlap

Với fixture được thiết kế phù hợp, `keepSeparator=true`, `chunkOverlap=0` và không loại chunk ngắn, có thể kiểm tra nội dung sau khi nối chunk có cùng nội dung chuẩn hóa với nguồn:

```java
private static String normalized(String text) {
    return text.replaceAll("\\s+", " ").trim();
}

@Test
void zeroOverlapPreservesNormalizedText() {
    TokenTextSplitter noOverlap = TokenTextSplitter.builder()
        .withChunkSize(180)
        .withChunkOverlap(0)
        .withMinChunkSizeChars(40)
        .withMinChunkLengthToEmbed(1)
        .withMaxNumChunks(1_000)
        .withKeepSeparator(true)
        .build();

    List<Document> chunks = noOverlap.apply(
        List.of(new Document(longFixture()))
    );
    String joined = chunks.stream()
        .map(Document::getText)
        .collect(Collectors.joining(" "));

    assertThat(normalized(joined))
        .isEqualTo(normalized(longFixture()));
}
```

Phép so sánh này bỏ qua khác biệt về whitespace nhưng vẫn phát hiện phần nội dung bị mất hoặc lặp. Nó chỉ phù hợp với fixture và cấu hình đã xác nhận không loại các mảnh ngắn. Nếu tài liệu có cấu trúc phức tạp hoặc splitter có thể loại đoạn theo `minChunkLengthToEmbed`, hãy kiểm tra các span bắt buộc và ghi nhận chính sách loại bỏ riêng.

### Kiểm tra overlap

Khi `chunkOverlap > 0`, không nối tất cả chunk rồi so sánh trực tiếp với nguồn vì vùng overlap sẽ xuất hiện lặp. Hãy kiểm tra ba thuộc tính: nội dung quan trọng ở ranh giới xuất hiện ít nhất một lần; các chunk liền kề có vùng token chung theo cấu hình; và chunk cuối vẫn bao phủ phần kết thúc của nguồn.

Để kiểm tra chính xác số token overlap, dùng đúng encoding mà splitter được cấu hình và cùng phiên bản tokenizer. Không đo overlap bằng số ký tự hoặc số từ vì một token có thể là một phần của từ, dấu câu hoặc chuỗi kỹ thuật. Nếu test không dùng cùng tokenizer, chỉ nên kiểm tra các anchor phrase ở vùng ranh giới thay vì khẳng định số token chính xác.

## 7. Kiểm tra giới hạn token và maxNumChunks

`chunkSize` là giới hạn theo token, không phải ký tự. Không dùng `String.length()` làm bằng chứng chunk tuân thủ giới hạn. Nếu cần assertion token chính xác, test phải dùng cùng encoding type và thư viện tokenizer với splitter.

Ngoài kích thước, cần kiểm tra `maxNumChunks`. Khi giới hạn này quá thấp, splitter có thể dừng trước khi xử lý hết nội dung. Một test chỉ kiểm tra `chunks.size() <= maxNumChunks` sẽ bỏ sót lỗi mất phần cuối.

```java
@Test
void sufficientChunkLimitDoesNotDropTheTail() {
    TokenTextSplitter bounded = TokenTextSplitter.builder()
        .withChunkSize(160)
        .withChunkOverlap(20)
        .withMinChunkSizeChars(40)
        .withMinChunkLengthToEmbed(1)
        .withMaxNumChunks(1_000)
        .build();

    List<Document> chunks = bounded.apply(
        List.of(new Document(longFixture()))
    );

    assertThat(chunks).hasSizeLessThanOrEqualTo(1_000);
    assertThat(chunks).anySatisfy(chunk ->
        assertThat(chunk.getText()).contains("DOC-END-9A42"));
}
```

Test này dùng một giới hạn đủ rộng cho fixture. Trong test cấu hình giới hạn thấp, hãy xác nhận hành vi dừng được nhận diện và pipeline phát cảnh báo hoặc từ chối tài liệu chưa xử lý hết. Không chấp nhận trạng thái ingestion thành công nếu chỉ một phần tài liệu đã được chia mà phần còn lại bị bỏ âm thầm.

`minChunkLengthToEmbed` cũng ảnh hưởng đến coverage: các đoạn ngắn hơn ngưỡng có thể không được đưa vào kết quả. Với tài liệu có tiêu đề, mã lỗi hoặc một điều kiện quan trọng nằm trong đoạn ngắn, cần test riêng để quyết định giữ, ghép với đoạn lân cận hay loại bỏ có chủ đích.

## 8. Kiểm tra tiếng Việt, Unicode và dấu phân cách

Tài liệu tiếng Việt có dấu, ký hiệu kỹ thuật, URL và nội dung trộn ngôn ngữ. Test phải xác minh splitter không làm hỏng Unicode hoặc tách identifier ở vị trí khiến nó mất ý nghĩa.

Các trường hợp nên có:

- Tiếng Việt có dấu: `Điều kiện triển khai phải được phê duyệt`.
- Chữ hoa/thường và mã lỗi: `HTTP-429`, `OAuth2`, `JWT`.
- Tên API và đường dẫn: `/v1/embeddings`, `EmbeddingModel`.
- Unicode ngoài ASCII: `đ`, `ă`, `ơ`, `ế`, ký tự Nhật/Trung nếu corpus hỗ trợ.
- Dấu câu và newline: dấu chấm, hỏi, chấm than, dấu chấm phẩy và tiêu đề nhiều dòng.

`TokenTextSplitter` cho phép cấu hình `withPunctuationMarks(...)`. Với corpus tiếng Việt, các dấu chấm, hỏi, chấm than và newline mặc định thường hữu ích; có thể thêm dấu chấm phẩy hoặc dấu câu của ngôn ngữ khác nếu corpus cần. Không thêm dấu `:` hoặc `-` một cách máy móc vì chúng có thể xuất hiện trong YAML, URL, mã lỗi hoặc tên tham số.

```java
@Test
void preservesVietnameseAndTechnicalIdentifiers() {
    String text = ("""
        Chính sách bảo mật yêu cầu xác thực đa yếu tố.
        Khi API trả HTTP-429, ứng dụng cần retry có giới hạn.
        Endpoint là /v1/embeddings và model là EmbeddingModel.
        """).repeat(30);

    List<Document> chunks = splitter.apply(List.of(new Document(text)));
    String allText = chunks.stream()
        .map(Document::getText)
        .collect(Collectors.joining(" "));

    assertThat(allText)
        .contains("xác thực đa yếu tố")
        .contains("HTTP-429")
        .contains("/v1/embeddings")
        .contains("EmbeddingModel");
}
```

## 9. Kiểm tra bảng và code block

`TokenTextSplitter` chia theo token và điểm dấu câu; nó không phải Markdown parser hiểu ngữ nghĩa của bảng hay code fence. Vì vậy, một bảng dài hoặc code block lớn có thể bị cắt giữa cấu trúc.

Với bảng, hãy kiểm tra:

- Header cột vẫn đi cùng các hàng cần diễn giải.
- Tên cột, đơn vị và giá trị không bị tách khiến dữ liệu mất nghĩa.
- Một hàng không bị chia thành hai chunk mà không có ngữ cảnh header.
- Chú thích của bảng được giữ cùng phần dữ liệu mà nó giải thích.

Với code:

- Tên ngôn ngữ trong code fence được giữ.
- Các dòng cấu hình liên quan được giữ nguyên indentation.
- Tên biến, key YAML, API path và mã lỗi không bị sửa.
- Phần mở/đóng fence không tạo ra đoạn code khó hiểu nếu chunk bị cắt.

Nếu các cấu trúc này là quan trọng, nên dùng Markdown-aware hoặc structure-aware splitter để chia theo heading, table row hoặc code block trước; sau đó mới dùng token splitter để xử lý các section quá dài. Test cần kiểm tra chính cấu trúc sau mỗi bước, không chỉ nội dung văn bản đã flatten.

## 10. Metadata kế thừa và metadata riêng của chunk

Metadata nguồn và metadata chunk có vòng đời khác nhau.

| Metadata nguồn (kế thừa) | Metadata chunk (được bổ sung) |
|---|---|
| `tenant_id` | `chunk_id` |
| `source_id` | `chunk_index` |
| `source_version` | `start_offset`, `end_offset` |
| `source_uri` | `token_count` |
| `source_title` | `chunking_strategy_version` |
| `page_number` hoặc `section_id` | `overlap_group` hoặc `previous_chunk_id` |
| `access_groups` | `embedding_model_version` nếu cần truy nguyên index |

Metadata nguồn phải được sao chép nguyên vẹn sang chunk. Metadata chunk phải phản ánh đúng vị trí và cấu hình thực tế. Không ghi đè `source_id` bằng `chunk_id`, không dùng `source_version` để lưu version của chunker và không đặt một `source_uri` chung cho các tài liệu trong cùng batch.

Nếu metadata chứa collection hoặc map mutable, không nên giả định việc copy metadata là deep copy. Dùng kiểu immutable hoặc tạo bản sao có kiểm soát trước khi chia. Bổ sung test nếu ứng dụng phụ thuộc vào việc thay đổi metadata của một chunk mà không ảnh hưởng các chunk khác.

## 11. TokenTextSplitter không tự tạo source offsets

`TokenTextSplitter` giữ metadata của tài liệu gốc nhưng không cam kết tạo `start_offset` và `end_offset` cho từng chunk. Nếu ứng dụng cần liên kết chính xác đến một đoạn trong HTML, PDF hoặc mã nguồn, phải lấy vị trí từ reader/parser hoặc dùng custom splitter có khả năng giữ span.

Một mô hình dữ liệu ứng dụng có thể dùng:

```java
record SourceSpan(
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String sectionId,
    Integer pageNumber,
    int startChar,
    int endChar
) {}
```

Với custom offset-aware splitter, mỗi chunk cần thỏa:

- `startChar >= 0`.
- `endChar > startChar` và `endChar <= sourceText.length()`.
- `chunk.getText()` khớp với span nguồn hoặc một quy tắc normalization đã được ghi rõ.
- Các span liên tiếp không có khoảng trống ngoài chính sách; overlap có thể làm `next.startChar < previous.endChar`.
- Chunk đầu bắt đầu ở vị trí đầu nguồn và chunk cuối kết thúc ở vị trí cuối nguồn nếu yêu cầu là bảo toàn toàn bộ văn bản.

Ví dụ kiểm tra span:

```java
@Test
void everyChunkMapsBackToItsExactSourceSpan() {
    OffsetSplitResult result = offsetAwareSplitter.split(sourceText);

    assertThat(result.chunks()).isNotEmpty();
    int previousEnd = 0;

    for (OffsetChunk chunk : result.chunks()) {
        assertThat(chunk.startChar()).isGreaterThanOrEqualTo(0);
        assertThat(chunk.endChar()).isGreaterThan(chunk.startChar());
        assertThat(chunk.endChar()).isLessThanOrEqualTo(sourceText.length());
        assertThat(chunk.startChar()).isLessThanOrEqualTo(previousEnd);
        assertThat(chunk.endChar()).isGreaterThan(previousEnd);
        assertThat(chunk.text()).isEqualTo(
            sourceText.substring(chunk.startChar(), chunk.endChar())
        );
        previousEnd = Math.max(previousEnd, chunk.endChar());
    }

    assertThat(result.chunks().get(0).startChar()).isZero();
    assertThat(previousEnd).isEqualTo(sourceText.length());
}
```

`OffsetSplitResult`, `OffsetChunk` và `offsetAwareSplitter` là kiểu dữ liệu/implementation do ứng dụng định nghĩa, không phải API có sẵn của Spring AI. Với splitter trim hoặc normalize nội dung, thay phép so sánh substring bằng một mapping tường minh từ normalized span về source span; không tự giả định hai chuỗi có cùng offset.

## 12. Kiểm tra liên kết nguồn và vị trí mở tài liệu

Một source link đáng tin cậy phải trỏ về đúng tài liệu, phiên bản và vị trí mà chunk lấy nội dung. Có thể kiểm tra theo các cấp:

| Cấp liên kết | Metadata cần có | Assertion |
|---|---|---|
| Tài liệu | `source_id`, `source_version`, `source_uri` | Chunk giữ đúng source identity và URI |
| Trang PDF | Thêm `page_number` | Link mở đúng trang đã trích xuất |
| Section Markdown/HTML | `section_id` hoặc anchor | Anchor tồn tại trong đúng version |
| Dòng code/text | `start_line`, `end_line` hoặc source span | Mở đúng khoảng dòng chứa bằng chứng |
| Span chính xác | `start_offset`, `end_offset` | Đoạn hiển thị khớp với source substring |

Với tài liệu PDF được đọc theo trang, mỗi `Document` đầu vào có thể đại diện cho một trang. Khi splitter tạo nhiều chunk từ trang đó, metadata `page_number` cần được giữ trên tất cả chunk. Nếu một chunk gộp nội dung từ nhiều trang, một trường `page_number` đơn lẻ không đủ; cần danh sách source spans hoặc tách chunk theo ranh giới trang.

Không ghép URL trực tiếp từ text do mô hình sinh. Ứng dụng nên dùng `source_id + source_version + location` để gọi một source resolver, kiểm tra quyền người dùng và tạo liên kết. Test cần xác minh resolver từ chối version không tồn tại, location sai và tài liệu ngoài tenant.

## 13. Kiểm tra nhiều Document trong cùng batch

Một lỗi thường gặp là metadata của tài liệu đầu tiên bị gắn nhầm cho chunk của tài liệu tiếp theo khi custom transformer tái sử dụng builder hoặc map.

```java
@Test
void chunksNeverMixMetadataBetweenSourceDocuments() {
    Document sourceA = new Document(
        longFixture(),
        Map.of("source_id", "guide-a", "source_version", "v2")
    );
    Document sourceB = new Document(
        longFixture(),
        Map.of("source_id", "guide-b", "source_version", "v7")
    );

    List<Document> chunks = splitter.apply(List.of(sourceA, sourceB));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        String sourceId = (String) chunk.getMetadata().get("source_id");
        String version = (String) chunk.getMetadata().get("source_version");
        assertThat(sourceId).isIn("guide-a", "guide-b");
        if (sourceId.equals("guide-a")) {
            assertThat(version).isEqualTo("v2");
        }
        else {
            assertThat(version).isEqualTo("v7");
        }
    });
}
```

Test này kiểm tra quan hệ giữa `source_id` và version. Có thể mở rộng với `tenant_id`, `source_uri`, page và ACL. Không chỉ kiểm tra hai tập ID có xuất hiện; cần xác minh mọi chunk thuộc đúng tổ hợp metadata của nguồn gốc.

## 14. Kiểm tra ID chunk, tính lặp an toàn và thay đổi cấu hình

ID của tài liệu nguồn và ID của chunk có mục đích khác nhau. Một source ID nhận diện tài liệu logic; chunk ID nhận diện một đoạn cụ thể trong một phiên bản và một chiến lược chia.

Nếu ứng dụng cần upsert hoặc xóa chunk cũ khi chạy ingestion lại, nên có chiến lược chunk ID ổn định. Một khóa có thể dựa trên:

`tenant_id + source_id + source_version + chunking_config_version + source_span`

Với `TokenTextSplitter` không có source offset, có thể dùng `chunk_index` cùng cấu hình và version nguồn, nhưng cách này nhạy với thay đổi thứ tự hoặc ranh giới chunk. Khi đổi chunk size hoặc overlap, cần tăng `chunking_config_version` hoặc tạo namespace index mới để không ghi đè nhầm chunk của cấu hình cũ.

Các test nên kiểm tra:

- Chạy lại cùng nguồn, cùng version và cùng cấu hình tạo cùng tập chunk ID nếu ứng dụng cam kết idempotency.
- Hai source khác nhau không tạo ID trùng.
- Hai version khác nhau có ID khác nhau.
- Đổi chunking config tạo ID khác hoặc namespace khác theo policy.
- Khi nguồn thay đổi, manifest xác định chunk nào cần upsert và chunk cũ nào cần xóa.
- Khi ingestion thất bại giữa chừng, lần chạy tiếp theo có thể đối soát và hoàn tất mà không để lại tập chunk pha trộn version.

Không khẳng định `TokenTextSplitter` tự tạo deterministic ID theo công thức trên. Đây là trách nhiệm của lớp ứng dụng nếu cần tính ổn định cho indexing.

## 15. Kiểm tra các trường hợp biên

Một bộ test splitter nên bao gồm cả input bình thường và input có nguy cơ làm mất nội dung.

| Trường hợp | Điều cần xác minh |
|---|---|
| Văn bản rỗng hoặc chỉ whitespace | Hành vi output rỗng được xác định và không tạo chunk giả |
| Văn bản ngắn hơn `chunkSize` | Không bị chia vụn ngoài ý muốn |
| Văn bản đúng ranh giới token | Không mất token cuối hoặc lặp bất thường |
| Không có dấu câu | Splitter vẫn tiến triển và xử lý hết nguồn |
| Một token/identifier dài | Không làm hỏng mã hoặc URI quan trọng |
| Ký tự Unicode và emoji | Không có ký tự thay thế hoặc lỗi encoding |
| Chunk cuối rất ngắn | Chính sách `minChunkLengthToEmbed` được kiểm tra |
| `maxNumChunks` chạm giới hạn | Phát hiện nội dung còn lại chưa được xử lý |
| Overlap bằng 0 | Không có vùng lặp ngoài whitespace theo policy |
| Overlap lớn nhưng hợp lệ | Không vượt `chunkSize`, không tạo vòng lặp hoặc chunk trùng hoàn toàn |
| Batch nhiều nguồn | Không trộn metadata, URI hoặc tenant |
| Metadata thiếu trường bắt buộc | Pipeline báo lỗi hoặc đánh dấu không đủ provenance |
| Bảng/code block dài | Cấu trúc được giữ hoặc custom splitter xử lý theo cấu trúc |

Với các giá trị không hợp lệ như chunk size bằng 0, builder của phiên bản hiện hành có validation; vẫn nên có test cấu hình để xác nhận ứng dụng fail-fast thay vì chạy ingestion với cấu hình không hợp lệ.

## 16. Phân biệt test cho TokenTextSplitter và custom splitter

Không nên áp cùng một kỳ vọng cho mọi splitter.

| Tiêu chí | `TokenTextSplitter` | Custom structure/offset-aware splitter |
|---|---|---|
| Giới hạn token | Có theo encoding cấu hình | Cần tự triển khai hoặc kết hợp tokenizer |
| Metadata nguồn | Sao chép sang chunk | Phải bảo toàn theo implementation |
| Overlap token | Có trong Spring AI 2.1.x | Theo chính sách tự định nghĩa |
| Source char offsets | Không tự cung cấp hợp đồng offset | Có thể cung cấp span chính xác |
| Markdown table/code awareness | Không bảo đảm hiểu cấu trúc | Có thể chia theo AST/section/block |
| Exact reconstruction | Có thể bị ảnh hưởng bởi trim, separator và overlap | Có thể bảo đảm bằng span và mapping |
| Chunk ID ổn định | Không nên giả định | Có thể thiết kế từ source span và config version |

Nếu yêu cầu sản phẩm chỉ là chia văn bản theo token, test `TokenTextSplitter` với coverage, metadata và chunk limit. Nếu yêu cầu có deep link đến từng đoạn, bảng không được tách hàng hoặc code block phải nguyên vẹn, hãy kiểm thử custom splitter theo hợp đồng cấu trúc và source span.

## 17. Kiểm thử pipeline ingestion trước khi ghi vector store

Sau khi splitter đạt test riêng, cần một component test cho reader → splitter → writer adapter. Có thể thay embedding/vector store bằng fake để xác minh đúng chunk và metadata được gửi sang bước tiếp theo.

Một test ingestion nên kiểm tra:

1. Reader tạo `Document` có source ID, version, URI và vị trí.
2. Splitter tạo đủ chunk và giữ metadata nguồn.
3. Bộ kiểm tra provenance từ chối chunk thiếu source identity hoặc version.
4. ID generator tạo ID duy nhất và ổn định theo policy.
5. Writer nhận đúng danh sách chunk sau khi validation hoàn tất.
6. Nếu coverage hoặc source mapping thất bại, batch không được đánh dấu ingestion thành công.
7. Manifest ghi source version, splitter config, số chunk và trạng thái xử lý.

Không để writer ghi vector trước khi các kiểm tra bắt buộc hoàn tất nếu ứng dụng cần ingestion atomic theo tài liệu. Nếu phải ghi theo batch, cần có manifest/trạng thái để phát hiện batch dở dang và tiếp tục hoặc rollback có kiểm soát.

## 18. Ví dụ tổ chức test JUnit

Có thể tách test theo các hợp đồng sau:

```text
src/test/java/.../ingestion/
  TokenTextSplitterContentTest.java
  TokenTextSplitterMetadataTest.java
  TokenTextSplitterOverlapTest.java
  TokenTextSplitterUnicodeTest.java
  TokenTextSplitterBoundaryTest.java
  SourceSpanMappingTest.java
  ChunkIdentityTest.java
  MultiDocumentIsolationTest.java
  IngestionPipelineContractTest.java
```

Một fixture factory dùng chung có thể tạo các `Document` tổng hợp:

```java
final class SplitterFixtures {

    static Document sourceDocument(
            String sourceId,
            String version,
            String text) {
        return new Document(text, Map.of(
            "tenant_id", "tenant-test",
            "source_id", sourceId,
            "source_version", version,
            "source_uri", "kb://test/" + sourceId,
            "source_title", "Fixture " + sourceId
        ));
    }

    static String longFixture() {
        return ("""
            DOC-BEGIN-7F31
            Điều kiện triển khai: readiness probe phải thành công.
            Mã lỗi HTTP-429 và endpoint /v1/embeddings phải giữ nguyên.
            DOC-END-9A42
            """).repeat(40);
    }
}
```

Fixture không chứa dữ liệu production, credential hoặc URI thật. Mỗi test chỉ nên kiểm tra một nhóm bất biến chính để lỗi có thông điệp rõ ràng.

## 19. Quan sát và xử lý lỗi splitter

Trong ingestion thực tế, nên ghi metric và log có cấu trúc để phát hiện splitter làm mất dữ liệu hoặc tạo quá nhiều chunk.

Các số liệu hữu ích:

- Số `Document` đầu vào và số chunk đầu ra.
- Số token/độ dài ký tự theo chunk và phân bố kích thước.
- Số tài liệu chạm `maxNumChunks`.
- Số chunk bị loại do `minChunkLengthToEmbed`.
- Tỷ lệ chunk thiếu source metadata hoặc source location.
- Tỷ lệ lỗi coverage, source span và chunk ID collision.
- Số token overlap lặp lại và chi phí embedding phát sinh.
- Thời gian xử lý theo reader, splitter và từng loại tài liệu.

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mất phần cuối tài liệu | `maxNumChunks` quá thấp | Tăng giới hạn, phát hiện truncation và không đánh dấu batch hoàn tất |
| Mất tiêu đề hoặc đoạn rất ngắn | `minChunkLengthToEmbed` loại chunk | Ghép với đoạn lân cận hoặc thay policy theo loại nội dung |
| Citation chỉ mở đúng tài liệu nhưng sai đoạn | Không có source offsets hoặc page metadata | Bổ sung span từ parser/custom splitter |
| Metadata tenant/version bị thiếu | Reader không gắn đủ provenance hoặc transformer làm mất metadata | Kiểm tra hợp đồng metadata trước writer |
| Bảng bị tách giữa hàng | Token splitter không hiểu cấu trúc bảng | Dùng Markdown-aware splitter hoặc chia theo hàng trước |
| Code block mất fence | Chunk boundary cắt cấu trúc Markdown | Chia theo block hoặc giữ marker cấu trúc |
| Chi phí embedding tăng | Overlap quá lớn hoặc chunk trùng | Đánh giá overlap theo chất lượng retrieval và token duplication |
| Kết quả thay đổi sau nâng phiên bản | Default, tokenizer hoặc thuật toán split thay đổi | Ghim cấu hình, version splitter và chạy regression fixture |

Không ghi toàn bộ tài liệu nhạy cảm vào log để điều tra. Dùng source ID đã kiểm soát, version, chunk index, độ dài, trạng thái và các marker giả trong test.

## 20. Quy trình kiểm thử trước khi phát hành

1. Chốt splitter implementation, encoding, chunk size, overlap, punctuation và giới hạn số chunk.
2. Tạo fixture tổng hợp cho văn bản dài/ngắn, tiếng Việt, Unicode, bảng, code và identifier kỹ thuật.
3. Kiểm tra coverage nội dung bằng anchor/evidence span; kiểm tra round-trip khi cấu hình cho phép.
4. Kiểm tra overlap bằng đúng tokenizer, không dùng số ký tự thay thế.
5. Xác minh metadata nguồn được giữ nguyên trên tất cả chunk.
6. Xác minh source link, page/section/line và source version; dùng custom offset-aware splitter nếu cần span chính xác.
7. Kiểm tra batch nhiều tài liệu để phát hiện trộn tenant, source ID hoặc version.
8. Kiểm tra chunk ID, idempotency và hành vi khi thay đổi splitter config.
9. Chạy component test reader → splitter → writer adapter và xác minh không ghi batch chưa đạt provenance.
10. Lưu manifest cấu hình và kết quả regression để so sánh khi nâng Spring AI hoặc tokenizer.

Một splitter chỉ đạt yêu cầu khi chunk vừa phù hợp giới hạn xử lý vừa giữ được bằng chứng và khả năng truy nguyên nguồn. `TokenTextSplitter` cung cấp nền tảng chia theo token và sao chép metadata nguồn; các yêu cầu sâu hơn như offset chính xác, liên kết đến dòng, cấu trúc bảng hoặc code block cần được thể hiện thành hợp đồng riêng và kiểm thử bằng fixture phù hợp.

## Tài liệu tham khảo

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI 2.1 — Document Transformers](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/etl/transformers.html)
- [Spring AI API — DocumentTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/DocumentTransformer.html)
- [Spring AI — TokenTextSplitter overlap support](https://github.com/spring-projects/spring-ai/issues/2123)
