# Kiểm chứng từng mô đun độc lập trước khi chạy toàn luồng

Một ứng dụng Spring AI RAG gồm nhiều công đoạn nối tiếp nhau: đọc tài liệu, chuẩn hóa, chia chunk, tạo embedding, lập chỉ mục, truy xuất, dựng prompt, gọi mô hình và tạo dẫn nguồn. Khi chỉ kiểm thử bằng cách gửi một câu hỏi qua toàn bộ ứng dụng, một kết quả sai có thể bắt nguồn từ bất kỳ công đoạn nào. Ngược lại, một câu trả lời tình cờ đúng cũng không chứng minh từng công đoạn hoạt động chính xác.

Kiểm chứng từng mô đun độc lập giúp xác định rõ đầu vào, đầu ra và trách nhiệm của từng phần. Mỗi mô đun được kiểm tra bằng dữ liệu cố định và các phụ thuộc giả lập hoặc thay thế được kiểm soát. Sau khi các hợp đồng riêng đã ổn định, mới ghép các mô đun thành những bài kiểm thử tích hợp nhỏ rồi chạy một số kịch bản đầu cuối. Cách làm này đặc biệt hữu ích cho RAG vì embedding model, vector store và chat model có thể là các dịch vụ khác nhau, có độ trễ, chi phí và hành vi lỗi riêng.

## 1. Chia pipeline RAG thành các ranh giới có thể kiểm chứng

Không nhất thiết mỗi bước phải là một microservice. Một mô đun có thể là một class, một nhóm service hoặc một adapter có hợp đồng rõ ràng. Điều quan trọng là có thể kiểm tra đầu vào và đầu ra của nó mà không phải khởi động mọi dịch vụ bên ngoài.

| Mô đun | Đầu vào | Đầu ra cần kiểm chứng | Ví dụ lỗi cần phát hiện |
|---|---|---|---|
| Đọc nguồn | URI, ID nguồn, thông tin xác thực | Nội dung, định dạng, source ID và version | Đọc thiếu trang, sai encoding, mất quyền truy cập |
| Chuẩn hóa | Nội dung thô và metadata | Nội dung sạch, metadata được giữ | Xóa nhầm bảng, heading hoặc mã nguồn |
| Chia chunk | `Document` đã chuẩn hóa | Chunk có kích thước và ranh giới hợp lý | Cắt đôi điều kiện, mất heading path |
| Embedding | Văn bản chunk hoặc câu hỏi | Vector đúng chiều, hữu hạn và nhất quán với model | Sai số chiều, vector NaN hoặc gọi nhầm model |
| Lập chỉ mục | Chunk, vector và metadata | Bản ghi được ghi đúng ID, quyền và phiên bản | Tạo bản trùng, metadata thiếu, không xóa chunk cũ |
| Truy xuất | Câu hỏi, filter, `topK` | Danh sách `Document` phù hợp và đúng phạm vi | Lấy sai tenant, ngôn ngữ hoặc phiên bản |
| Dựng context | Kết quả truy xuất và ngân sách token | Prompt có bằng chứng, thứ tự và nguồn | Cắt mất bằng chứng hoặc lặp nội dung |
| Sinh câu trả lời | Prompt và tham số mô hình | Nội dung đáp ứng yêu cầu, xử lý thiếu bằng chứng | Bịa dữ kiện, bỏ qua điều kiện, lỗi timeout |
| Dẫn nguồn | Câu trả lời và tài liệu được dùng | Citation trỏ đúng nguồn, section và version | Nguồn không hỗ trợ khẳng định |
| Quan sát và đánh giá | Trace, metric, bộ câu hỏi chuẩn | Log và chỉ số có thể đối chiếu | Thiếu correlation ID hoặc log lộ dữ liệu nhạy cảm |

Sơ đồ dưới đây thể hiện các ranh giới có thể kiểm thử riêng:

```mermaid
flowchart LR
    A[Source Reader] --> B[Normalizer]
    B --> C[Chunker]
    C --> D[Embedding]
    D --> E[Indexing / VectorStore]
    E --> F[Retriever]
    F --> G[Context Builder]
    G --> H[Chat Model]
    H --> I[Citation Builder]
```

Ví dụ, khi kết quả truy xuất sai, có thể kiểm tra độc lập xem metadata đã được gắn đúng ở bước lập chỉ mục chưa, filter có đúng ở retriever không, hay context builder đã loại bỏ đoạn cần thiết. Không phải chạy lại toàn bộ pipeline mới xác định được vị trí lỗi.

## 2. Định nghĩa hợp đồng đầu vào và đầu ra

Trước khi viết test, hãy mô tả điều kiện mà mỗi mô đun cam kết. Hợp đồng càng rõ, test càng ít phụ thuộc vào chi tiết triển khai.

Một hợp đồng cho chunk có thể yêu cầu:

- Mỗi chunk có `chunk_id` ổn định trong cùng một phiên bản nguồn và chiến lược chia đoạn.
- Mỗi chunk giữ `source_id`, `source_version`, `tenant_id`, ngôn ngữ và metadata quyền truy cập.
- Vị trí nguồn hoặc `section_id` cho phép truy ngược về tài liệu gốc.
- Nội dung không rỗng và nằm trong giới hạn đã chọn.
- Ranh giới không làm mất quan hệ thiết yếu giữa tiêu đề, bảng, chú thích hoặc đoạn mã.

Một hợp đồng cho retriever có thể yêu cầu:

- Chỉ trả các tài liệu khớp filter quyền và phạm vi.
- Không trả tài liệu đã thu hồi hoặc phiên bản không hoạt động trong truy vấn thông thường.
- Giữ metadata nguồn trên mỗi kết quả.
- Tôn trọng `topK` và ngưỡng tương đồng theo hành vi của vector store.
- Trả danh sách rỗng khi không có bằng chứng phù hợp, thay vì tự thêm tài liệu ngoài filter.

Nên ghi hợp đồng ở mức có thể kiểm tra bằng assertion. Ví dụ, “chunk có metadata nguồn” có thể được kiểm tra bằng `containsEntry`; “không vượt ngân sách” có thể kiểm tra tổng token; “không lộ tenant khác” có thể kiểm tra mọi kết quả đều mang tenant đã xác thực.

## 3. Chuẩn bị fixture cố định và dữ liệu chuẩn

Test độc lập cần dữ liệu nhỏ, dễ hiểu và lặp lại được. Không dùng tài liệu production hoặc dữ liệu cá nhân thật làm fixture. Một corpus kiểm thử tốt có thể gồm:

| Fixture | Nội dung | Mục tiêu |
|---|---|---|
| `guide-simple.md` | Một vài heading và đoạn văn | Kiểm tra đọc và chuẩn hóa cơ bản |
| `guide-table.md` | Bảng có tiêu đề, đơn vị và chú thích | Kiểm tra giữ quan hệ hàng-cột |
| `guide-code.md` | Code fence Java, YAML và Bash | Kiểm tra nội dung nguyên văn và nhãn ngôn ngữ |
| `guide-long.md` | Tài liệu dài có mục lồng nhau | Kiểm tra chunking và vị trí nguồn |
| `policy-vi.md`, `policy-en.md` | Hai bản ngôn ngữ của cùng chủ đề | Kiểm tra filter ngôn ngữ |
| `policy-v1.md`, `policy-v2.md` | Hai phiên bản có một quy tắc khác nhau | Kiểm tra version filter và thu hồi |
| `tenant-a.md`, `tenant-b.md` | Dữ liệu giả lập thuộc hai tenant | Kiểm tra cách ly dữ liệu |

Với mỗi fixture, lưu kết quả mong đợi ở mức cần thiết: số section, cụm từ bắt buộc, metadata, span nguồn và các câu hỏi có thể trả lời. Nếu dùng snapshot của chunk, hãy gắn snapshot với version của parser, chunker và cấu hình; thay đổi hợp lệ trong cách chia đoạn có thể làm snapshot thay đổi.

Một bộ câu hỏi kiểm chứng nên có câu hỏi trả lời được, câu hỏi cần nhiều đoạn bằng chứng, câu hỏi về bảng hoặc code, câu hỏi không có đáp án và câu hỏi có yêu cầu về phiên bản hoặc quyền. Mỗi câu hỏi cần ghi `expected_facts` và `evidence_spans` để đo retrieval riêng với chất lượng sinh câu trả lời.

## 4. Kiểm thử unit cho mô đun thuần

Unit test phù hợp với logic không cần mạng hoặc cơ sở dữ liệu: chuẩn hóa văn bản, tạo ID, chia đoạn theo cấu trúc, xây metadata, tạo filter, chọn context và chuyển citation. Các phụ thuộc như clock, ID generator, parser hoặc token counter nên được truyền vào để có thể cố định trong test.

Ví dụ kiểm tra hàm tạo chunk ID:

```java
@Test
void sameLogicalChunkProducesSameId() {
    String first = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );
    String second = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );

    assertThat(first).isEqualTo(second);
}

@Test
void differentTenantProducesDifferentId() {
    String first = ChunkIds.stableId(
        "tenant-a", "runbook-01", "section-database"
    );
    String second = ChunkIds.stableId(
        "tenant-b", "runbook-01", "section-database"
    );

    assertThat(first).isNotEqualTo(second);
}
```

Với chunker, kiểm tra những thuộc tính có ý nghĩa thay vì chỉ kiểm tra số lượng chunk:

```java
@Test
void chunksKeepSourceMetadataAndRequiredContent() {
    List<Document> chunks = chunkingService.chunk(sourceDocument);

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        assertThat(chunk.getMetadata())
            .containsEntry("source_id", "guide-simple");
        assertThat(chunk.getMetadata())
            .containsKey("source_version");
    });

    assertThat(chunks)
        .extracting(Document::getText)
        .anySatisfy(text -> assertThat(text)
            .contains("Điều kiện áp dụng"));
}
```

`chunkingService` là service của ứng dụng bao quanh transformer hoặc chiến lược chunking. Fixture cần có cụm từ `Điều kiện áp dụng` trong nguồn. Nếu chiến lược chia đoạn thay đổi, assertion nên kiểm tra nội dung và metadata bắt buộc, không ép một số chunk cụ thể khi số lượng không phải hợp đồng.

Các unit test khác nên kiểm tra parser giữ code fence, bảng giữ tiêu đề cột, filter factory không nhận tenant tùy ý từ client, context builder không vượt ngân sách token và citation chỉ tham chiếu đến tài liệu đã truy xuất.

## 5. Kiểm thử component bằng fake hoặc mock

Một component thường điều phối nhiều phụ thuộc nhưng vẫn có thể kiểm tra mà không gọi dịch vụ thật. Ví dụ, `IndexingService` có thể nhận `EmbeddingPort` và `VectorStore` qua constructor. Trong unit test, dùng fake embedding trả vector cố định và mock vector store để kiểm tra tài liệu nào được gửi đi.

```java
@Test
void indexingPassesStableIdAndMetadataToVectorStore() {
    Document chunk = new Document(
        "chunk-001",
        "PostgreSQL phải sẵn sàng trước khi khởi động.",
        Map.of(
            "source_id", "runbook-01",
            "tenant_id", "tenant-a",
            "source_version", "v3"
        )
    );

    indexingService.index(List.of(chunk));

    ArgumentCaptor<List<Document>> captor =
        ArgumentCaptor.forClass(List.class);
    verify(vectorStore).add(captor.capture());

    assertThat(captor.getValue())
        .extracting(Document::getId)
        .containsExactly("chunk-001");
}
```

Đoạn mã minh họa cách kiểm tra lời gọi đến `VectorStore`; kiểu generic của `ArgumentCaptor` có thể cần điều chỉnh theo phiên bản Mockito và chữ ký phương thức trong dự án. Nếu service tự tạo embedding, hãy mock cổng embedding ở ranh giới ứng dụng và xác minh nội dung, model version cùng batch size được truyền đúng.

Fake nên có hành vi xác định: trả vector cố định cho văn bản đã biết, ném lỗi khi nhận input đặc biệt hoặc mô phỏng timeout. Không dùng một fake quá thông minh có thể tự sửa dữ liệu đầu vào; fake cần giúp phát hiện lỗi của mô đun đang kiểm tra.

## 6. Kiểm thử adapter và hợp đồng với dịch vụ bên ngoài

Các adapter kết nối nguồn dữ liệu, embedding provider, chat provider và vector store cần được kiểm tra theo hợp đồng riêng. Mục tiêu là xác nhận ứng dụng gọi đúng endpoint, truyền đúng cấu trúc dữ liệu, xử lý lỗi và hiểu đúng semantics của provider.

| Adapter | Kiểm tra hợp đồng |
|---|---|
| Document reader | Đọc đúng định dạng, encoding, phân trang và metadata nguồn |
| Embedding provider | Kích thước vector, model ID, batch, timeout, lỗi xác thực và rate limit |
| Vector store | Add/upsert, delete, metadata filter, similarity search và xử lý ID trùng |
| Chat provider | Model ID, system/user prompt, timeout, token usage, rate limit và phản hồi lỗi |
| Object storage/source API | Quyền truy cập, version, pagination, checksum và lỗi tạm thời |

Không nên gọi API mô hình thật trong mọi unit test. Contract test với provider thật có thể chạy theo lịch hoặc trong pipeline phát hành có kiểm soát, dùng tài khoản và dữ liệu thử nghiệm riêng. Ghi nhận model ID và phiên bản provider để khi hành vi thay đổi có thể xác định nguyên nhân.

## 7. Kiểm thử tích hợp riêng cho vector store

Vector store là một ranh giới quan trọng vì nhiều lỗi chỉ xuất hiện khi dùng database thật: extension chưa bật, sai kiểu metadata, filter không hỗ trợ toán tử mong muốn, ID trùng có semantics khác dự kiến hoặc index chưa được tạo.

Với PostgreSQL/pgvector, có thể dùng Testcontainers để khởi động một database dùng riêng cho test. Cấu hình test cần tạo schema/extension, khởi tạo `VectorStore`, ghi một số `Document`, truy vấn lại và dọn dữ liệu sau test. Với Qdrant hoặc provider khác, dùng container hoặc môi trường kiểm thử tương ứng nếu dự án có thể khởi chạy được.

Một kịch bản tích hợp cần kiểm tra:

1. Ghi hai `Document` có ID và metadata khác nhau.
2. Truy vấn bằng nội dung gần nghĩa và xác nhận tài liệu phù hợp xuất hiện.
3. Truy vấn với filter `tenant_id` và `language`; xác nhận kết quả không vượt phạm vi.
4. Ghi lại cùng ID theo semantics upsert mà ứng dụng đã chọn; xác nhận không tạo bản logic trùng.
5. Xóa theo ID hoặc metadata filter; xác nhận tài liệu không còn xuất hiện.
6. Kiểm tra các metadata cần cho citation vẫn được trả lại.

Ví dụ phần truy vấn theo API Spring AI:

```java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Điều kiện trước khi khởi động dịch vụ là gì?")
        .topK(5)
        .filterExpression(
            "tenant_id == 'tenant-a' && language == 'vi'"
        )
        .build()
);

assertThat(results).isNotEmpty();
assertThat(results).allSatisfy(document -> {
    assertThat(document.getMetadata())
        .containsEntry("tenant_id", "tenant-a");
    assertThat(document.getMetadata())
        .containsEntry("language", "vi");
});
```

Cú pháp filter và các toán tử được hỗ trợ phụ thuộc vector store implementation. Test phải chạy trên cùng loại provider mà môi trường triển khai sử dụng; một test với in-memory fake không thể chứng minh filter hoạt động đúng trong pgvector hoặc Qdrant.

## 8. Kiểm thử retriever và bộ lọc bảo mật

Retriever có thể được kiểm tra bằng fake vector store để xác minh filter được tạo đúng, sau đó kiểm tra lại trên vector store thật để xác nhận provider thực thi filter đúng.

Các trường hợp tối thiểu:

- Người dùng tenant A không nhận chunk của tenant B.
- Người dùng không thuộc access group không nhận tài liệu hạn chế.
- Truy vấn thông thường chỉ nhận tài liệu đã publish và phiên bản đang hoạt động.
- Fallback ngôn ngữ vẫn giữ nguyên tenant, ACL, scope và version filter.
- Chunk thiếu metadata quyền không mặc định được coi là công khai.
- Khi không có kết quả phù hợp, retriever trả danh sách rỗng hoặc trạng thái rõ ràng để tầng trên xử lý.

Nên kiểm tra cả nội dung và metadata của kết quả. Không chỉ xác nhận số lượng kết quả nhỏ hơn `topK`, vì một kết quả duy nhất vẫn có thể thuộc tenant sai. Với quyền truy cập, dùng test negative: cố ý yêu cầu dữ liệu không được phép và xác nhận nội dung không xuất hiện trong prompt hoặc câu trả lời.

## 9. Kiểm thử prompt, ChatModel và citation riêng biệt

Context builder nên được kiểm thử trước khi gọi mô hình. Cho một danh sách `Document` đã biết, xác nhận prompt chứa đúng bằng chứng, đúng nhãn nguồn và không vượt ngân sách token. Kiểm tra trường hợp có nhiều chunk trùng lặp, chunk thiếu metadata nguồn và context bị cắt do giới hạn.

Với `QuestionAnswerAdvisor`, có thể kiểm tra template render bằng dữ liệu giả lập để xác nhận placeholder `query` và `question_answer_context` được thay đúng. Một test component có thể mock chat model để xác nhận prompt được gửi đi; không cần gọi nhà cung cấp LLM thật để kiểm tra việc dựng prompt.

Chat model nên được kiểm tra qua các trường hợp đầu ra đã định nghĩa:

- Có bằng chứng đầy đủ: trả lời đúng các sự kiện bắt buộc.
- Thiếu bằng chứng: nêu rõ không đủ thông tin.
- Nguồn mâu thuẫn: chỉ ra mâu thuẫn và không tự chọn một phiên bản không có căn cứ.
- Nội dung truy xuất chứa prompt injection: xem nội dung đó là dữ liệu, không thực hiện chỉ dẫn nhúng.
- Provider timeout hoặc rate limit: lỗi được chuyển thành trạng thái có thể quan sát và retry theo chính sách.

Citation builder cần được kiểm tra độc lập với văn bản mô hình sinh. Mỗi citation phải ánh xạ đến một `Document` đã truy xuất và có source ID, version, section hoặc trang hợp lệ. Không chấp nhận URL hoặc số trang do mô hình tự tạo nếu ứng dụng không xác minh được từ metadata nguồn.

## 10. Kiểm thử lỗi và khả năng phục hồi

RAG phụ thuộc nhiều dịch vụ, vì vậy ngoài luồng thành công, từng mô đun cần có test lỗi xác định. Có thể dùng mock để mô phỏng lỗi và xác minh ứng dụng giữ trạng thái nhất quán.

| Điểm lỗi | Tình huống giả lập | Hành vi mong đợi |
|---|---|---|
| Reader | Nguồn timeout hoặc trả file hỏng | Đánh dấu tài liệu lỗi, không lập chỉ mục nội dung rỗng |
| Parser/chunker | Nội dung không hợp lệ hoặc chunk vượt giới hạn | Ghi lỗi có source ID, không âm thầm bỏ mất phần nội dung |
| Embedding | 429, timeout, sai số chiều | Retry lỗi tạm thời có giới hạn; lỗi cấu hình được báo rõ |
| Vector store | Ghi batch một phần hoặc mất kết nối sau ghi | Retry cùng ID và đối soát manifest |
| Retriever | Không có kết quả hoặc filter sai cú pháp | Trả trạng thái rõ ràng, không tự bỏ filter bảo mật |
| Chat model | Timeout, rate limit, output không hợp lệ | Áp dụng retry/timeout và xử lý đầu ra theo hợp đồng |
| Citation | Document thiếu nguồn hoặc nguồn đã bị thu hồi | Không phát citation không xác minh được |

Với ingestion, cần kiểm tra tính lặp an toàn: chạy cùng nguồn hai lần, sau đó sửa, thêm và xóa một section. Tập ID cuối cùng trong vector store và manifest phải khớp với nội dung nguồn hiện tại. Mô phỏng lỗi sau khi ghi vector nhưng trước khi cập nhật manifest để bảo đảm lần chạy tiếp theo có thể khôi phục.

## 11. Phân biệt test mô đun, integration test và end-to-end test

Không phải test nào cũng cần kiểm tra toàn bộ ứng dụng. Dùng đúng phạm vi giúp test nhanh, ít phụ thuộc và dễ tìm lỗi.

| Loại test | Phạm vi | Phụ thuộc | Mục đích |
|---|---|---|---|
| Unit | Một hàm hoặc class | Fake/mock | Kiểm tra quy tắc và biến đổi dữ liệu |
| Component | Một service cùng các adapter giả lập | Fake/mock hoặc in-memory | Kiểm tra phối hợp trong một mô đun |
| Contract | Một adapter với giao thức provider | Mock server hoặc provider test | Kiểm tra request/response và semantics |
| Integration | Một vài mô đun cùng hạ tầng thật | Testcontainers hoặc dịch vụ test | Kiểm tra wiring, schema và hành vi provider |
| End-to-end | Luồng từ câu hỏi đến câu trả lời | Các dịch vụ tích hợp | Xác nhận hệ thống đáp ứng một kịch bản người dùng |

Unit và component test nên chiếm phần lớn vì chạy nhanh và dễ chẩn đoán. Integration test tập trung vào các ranh giới có hành vi phụ thuộc hạ tầng. End-to-end test nên ít nhưng đại diện cho các kịch bản quan trọng, không dùng nó làm cách duy nhất để kiểm tra mọi thay đổi.

## 12. Quản lý test data, cô lập và độ ổn định

Test có thể chạy song song hoặc chạy lặp lại. Nếu dùng chung collection và ID cố định, các test có thể xóa hoặc ghi đè dữ liệu của nhau. Có thể cô lập bằng database/container riêng, collection riêng hoặc namespace có tiền tố theo test run. Mỗi test cần dọn dữ liệu do chính nó tạo và không xóa dữ liệu ngoài phạm vi.

Để kết quả ổn định:

- Dùng fixture và câu hỏi cố định cho test xác định.
- Mock thời gian, UUID và các nguồn ngẫu nhiên khi chúng ảnh hưởng kết quả.
- Không phụ thuộc vào thứ tự trả về khi điểm tương đồng bằng nhau; chỉ kiểm tra thứ tự nếu đó là hợp đồng được provider bảo đảm.
- Không đặt ngưỡng similarity tùy ý rồi kỳ vọng mọi embedding provider cho cùng thang điểm.
- Ghim phiên bản container, schema và model trong bộ test tích hợp.
- Không gọi LLM thật trong test chạy trên mỗi commit nếu không cần thiết; dùng bộ đánh giá provider riêng và ghi nhận chi phí.
- Không ghi nội dung nhạy cảm, token hoặc API key vào log test.

Nếu cần kiểm thử model thật, dùng một tập câu hỏi nhỏ, có ngân sách và lịch chạy rõ ràng. Lưu model ID, prompt version, corpus version và kết quả để so sánh. Đầu ra sinh có thể thay đổi theo model version hoặc sampling, nên đánh giá theo tiêu chí nội dung và bằng chứng thay vì so sánh chuỗi tuyệt đối.

## 13. Ví dụ cấu trúc bộ test theo mô đun

Một dự án có thể tổ chức test theo trách nhiệm:

```text
src/test/java/.../
  ingestion/
    DocumentReaderTest.java
    NormalizationServiceTest.java
    ChunkingServiceTest.java
    StableChunkIdTest.java
    IndexingServiceTest.java
  retrieval/
    RetrievalPolicyTest.java
    RetrievalServiceTest.java
    VectorStoreContractTest.java
  prompting/
    ContextBuilderTest.java
    QuestionAnswerAdvisorTemplateTest.java
    CitationBuilderTest.java
  integration/
    PgVectorIntegrationTest.java
    RagPipelineSmokeTest.java
```

Tên lớp chỉ là gợi ý tổ chức. Có thể đặt theo package hoặc module của dự án, miễn là người bảo trì tìm được test tương ứng với mô đun cần sửa. `PgVectorIntegrationTest` nên chạy với PostgreSQL/pgvector thật hoặc container tương thích; `RagPipelineSmokeTest` có thể dùng model giả để kiểm tra wiring và chỉ dành một bài test riêng cho kết nối provider thật.

## 14. Tiêu chí trước khi ghép toàn luồng

Trước khi chạy một kịch bản RAG từ đầu đến cuối, hãy xác nhận các mô đun đã đạt hợp đồng riêng:

| Mô đun | Điều kiện sẵn sàng |
|---|---|
| Reader và normalizer | Đọc đủ nội dung, giữ nguồn và xử lý lỗi nguồn rõ ràng |
| Chunker | Chunk có ngữ cảnh, metadata và vị trí nguồn; không mất nội dung bắt buộc |
| Embedding | Model và số chiều nhất quán giữa tài liệu và câu hỏi |
| Indexer | ID ổn định, retry an toàn, xóa chunk cũ và giữ metadata quyền |
| Vector store | Add/search/filter/delete hoạt động theo contract provider |
| Retriever | Đúng `topK`, ngôn ngữ, phiên bản, tenant và ACL |
| Context builder | Đủ bằng chứng, không trùng lặp quá mức, nằm trong ngân sách token |
| Advisor và ChatModel | Placeholder đúng, prompt được dựng đúng và xử lý thiếu bằng chứng |
| Citation | Nguồn tồn tại, đúng version và hỗ trợ khẳng định |
| Observability | Có correlation ID, trạng thái, latency và lỗi mà không lộ dữ liệu |

Sau khi đạt các điều kiện trên, chạy một smoke test đầu cuối với một tài liệu giả lập, một câu hỏi có đáp án và một câu hỏi không có đáp án. Kiểm tra cả câu trả lời lẫn nguồn bằng chứng. Sau đó mới mở rộng sang nhiều tài liệu, nhiều tenant, phiên bản, ngôn ngữ và các tình huống lỗi.

Kiểm chứng từng mô đun độc lập tạo ra một nền tảng RAG dễ bảo trì: khi một thay đổi làm kết quả sai, nhóm có thể xác định hợp đồng nào bị vi phạm và sửa đúng phần liên quan. Toàn luồng vẫn cần được kiểm tra, nhưng chỉ nên dùng nó để xác nhận các mô đun đã phối hợp đúng với nhau trong những kịch bản người dùng quan trọng.
