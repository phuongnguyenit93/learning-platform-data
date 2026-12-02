# Phân biệt kiểm thử đơn vị, tích hợp, hợp đồng và chất lượng truy xuất

## Bối cảnh

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, ứng dụng Spring AI biến tài liệu thành embedding, lưu vector và tìm kiếm nội dung theo mức tương đồng ngữ nghĩa. Một luồng điển hình gồm chuẩn hóa tài liệu, chia tài liệu thành các đoạn (chunk), tạo embedding, ghi dữ liệu cùng metadata vào `VectorStore`, rồi nhận truy vấn và lấy về những đoạn phù hợp.

Mỗi bước có một kiểu rủi ro khác nhau. Hàm chia đoạn có thể cắt mất ngữ cảnh; cấu hình lưu vector có thể sai số chiều; một adapter có thể gửi sai định dạng mà nhà cung cấp yêu cầu; và hệ thống vẫn có thể chạy bình thường nhưng trả về những tài liệu không liên quan. Vì vậy, một bộ kiểm thử đầy đủ cần phân biệt bốn mục tiêu: kiểm tra logic nhỏ, kiểm tra các thành phần hoạt động cùng nhau, kiểm tra cam kết giữa hai phía của một giao diện, và đo chất lượng kết quả truy xuất.

## 1. Kiểm thử đơn vị (unit testing)

Kiểm thử đơn vị xác minh một đơn vị logic nhỏ hoạt động đúng khi các phụ thuộc bên ngoài được thay bằng mock hoặc stub. Phạm vi thường là một phương thức, một lớp hoặc một quy tắc nghiệp vụ; bài kiểm thử không cần kết nối cơ sở dữ liệu vector, gọi dịch vụ embedding từ xa hay khởi động toàn bộ Spring context.

Trong ứng dụng embedding và vector store, các đối tượng phù hợp để kiểm thử đơn vị gồm:

- Bộ chia đoạn: giới hạn kích thước chunk, phần chồng lấp, thứ tự đoạn, xử lý văn bản rỗng và đoạn cuối ngắn hơn giới hạn.
- Bộ chuẩn hóa nội dung: loại bỏ phần đánh dấu không cần thiết, giữ nguyên mã định danh và không làm mất nội dung có ý nghĩa.
- Bộ tạo metadata: gắn `documentId`, nguồn, phiên bản, loại tài liệu hoặc `tenantId` theo quy tắc đã định.
- Bộ xây dựng truy vấn: chọn `topK`, ngưỡng tương đồng và biểu thức lọc metadata từ đầu vào của ứng dụng.
- Logic hậu xử lý: loại kết quả trùng, kiểm tra quyền truy cập, sắp xếp hoặc ánh xạ `Document` thành DTO.
- Xử lý lỗi: chuyển lỗi từ phụ thuộc thành lỗi nghiệp vụ phù hợp, giữ nguyên nguyên nhân cần thiết và không làm lộ thông tin nhạy cảm.

Ví dụ, một dịch vụ tìm kiếm có thể nhận câu hỏi và số lượng kết quả mong muốn, sau đó tạo `SearchRequest` để gọi `VectorStore`. Kiểm thử đơn vị có thể mock `VectorStore`, trả về một danh sách `Document` cố định và xác minh câu hỏi, `topK`, bộ lọc cũng như kết quả ánh xạ. Cách này tập trung vào quyết định của mã ứng dụng. Nó không chứng minh rằng PostgreSQL đã lưu vector đúng hoặc phép đo khoảng cách của cơ sở dữ liệu hoạt động đúng.

Ví dụ minh họa với JUnit 5 và Mockito (các fixture và kiểu kết quả là lớp do ứng dụng định nghĩa; điều chỉnh accessor theo phiên bản Spring AI đang dùng):

~~~java
@ExtendWith(MockitoExtension.class)
class KnowledgeSearchServiceTest {

    @Mock
    private VectorStore vectorStore;

    @InjectMocks
    private KnowledgeSearchService searchService;

    @Test
    void passesQueryAndLimitToVectorStore() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenReturn(List.of(documentFixture("guide-1")));

        var results = searchService.search("cấu hình PGvector", 3);

        assertThat(results)
            .extracting(SearchResult::id)
            .containsExactly("guide-1");

        verify(vectorStore).similaritySearch(argThat(request ->
            "cấu hình PGvector".equals(request.getQuery())
                && request.getTopK() == 3));
    }
}
~~~

Với logic chia đoạn, nên kiểm tra các bất biến dễ bị phá vỡ: mọi đoạn đều không vượt giới hạn; thứ tự ghép lại vẫn theo thứ tự nguồn; phần chồng lấp đúng cấu hình; không bỏ sót ký tự ở ranh giới; và nội dung rỗng được xử lý theo quy tắc rõ ràng. Các ca kiểm thử biên thường phát hiện lỗi tốt hơn một ví dụ văn bản ngắn duy nhất.

Nếu chính lớp ứng dụng gọi `EmbeddingModel` trực tiếp, có thể mock mô hình để trả về vector cố định và kiểm tra cách ứng dụng sử dụng kết quả. Nếu `VectorStore` tự gọi mô hình embedding bên trong, hãy mock `VectorStore` tại ranh giới của dịch vụ đang kiểm thử; không giả định rằng mọi lời gọi `similaritySearch` đều đi qua một biến `EmbeddingModel` mà lớp đó đang nắm giữ.

**Khi nên dùng:** chạy thường xuyên trong mỗi lần thay đổi mã. Unit test nhanh, dễ xác định nguyên nhân lỗi và phù hợp để bao phủ nhiều trường hợp biên.

## 2. Kiểm thử tích hợp (integration testing)

Kiểm thử tích hợp xác minh nhiều thành phần thật phối hợp đúng với nhau qua ranh giới mà chúng sử dụng trong môi trường chạy. Phạm vi có thể là ứng dụng Spring cùng cấu hình bean, adapter Spring AI và PostgreSQL có extension `vector`, hoặc pipeline nạp tài liệu từ đầu đến lúc dữ liệu có thể được tìm kiếm.

Với `VectorStore`, các tích hợp đáng kiểm tra gồm:

- Kết nối, xác thực, migration và khởi tạo schema của cơ sở dữ liệu.
- Kiểu cột vector và số chiều có tương thích với embedding được tạo ra hay không.
- Ghi tài liệu, đọc lại metadata, cập nhật hoặc xóa theo mã định danh.
- Truy vấn tương đồng có trả về tài liệu mong đợi theo cấu hình metric và index hay không.
- Bộ lọc metadata có được chuyển thành điều kiện truy vấn đúng hay không.
- Transaction, rollback và hành vi khi cơ sở dữ liệu mất kết nối hoặc dữ liệu đầu vào không hợp lệ.

Một lựa chọn phổ biến là chạy PostgreSQL có hỗ trợ pgvector bằng Testcontainers. Bài kiểm thử khởi tạo cấu hình ứng dụng với cơ sở dữ liệu dùng riêng cho test, ghi một số tài liệu mẫu qua `VectorStore`, tìm kiếm, rồi xác minh ID, nội dung và metadata. Nên dùng embedding giả lập có kết quả xác định khi mục tiêu là kiểm tra việc lưu và truy vấn trong cơ sở dữ liệu. Nhờ đó, kết quả không phụ thuộc mạng, hạn mức hoặc thay đổi của dịch vụ embedding bên ngoài.

Ví dụ luồng kiểm thử tích hợp ở mức API của Spring AI:

~~~java
@Test
void storesAndFindsDocument() {
    vectorStore.add(List.of(documentFixture("guide-1")));

    List<Document> found = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("cách cấu hình lưu vector")
            .topK(3)
            .build());

    assertThat(found)
        .extracting(Document::getId)
        .contains("guide-1");
}
~~~

Đây là ví dụ minh họa; `vectorStore` phải được cấu hình với cơ sở dữ liệu test thật và `documentFixture` phải tạo dữ liệu tương thích với số chiều embedding. Để kết quả ổn định, hãy thiết kế fixture sao cho tài liệu mục tiêu có vector gần truy vấn hơn các tài liệu nhiễu, thay vì phụ thuộc vào một ngưỡng tùy ý.

Không phải bài tích hợp nào cũng cần gọi mô hình bên ngoài. Có thể chia thành hai phạm vi: tích hợp adapter với một HTTP stub hoặc embedding giả lập để kiểm tra luồng và cơ sở dữ liệu; kiểm thử đầu cuối có gọi nhà cung cấp thật được chạy riêng, có kiểm soát thông tin xác thực, chi phí, thời gian và hạn mức. Nếu dùng mô hình thật, cần tránh khẳng định kết quả vector phải giống tuyệt đối giữa các lần chạy trừ khi nhà cung cấp bảo đảm tính xác định đó.

**Khi nên dùng:** khi thay đổi cấu hình Spring, adapter, schema, migration, phiên bản thư viện, loại vector store hoặc cách các thành phần trao đổi dữ liệu. Bài tích hợp thường chậm hơn unit test và cần môi trường phụ trợ, nhưng phát hiện được lỗi wiring, cấu hình và tương tác thật.

## 3. Kiểm thử hợp đồng (contract testing)

Kiểm thử hợp đồng xác minh hai phía của một giao diện thống nhất về định dạng, quy tắc và ý nghĩa dữ liệu trao đổi. Bên cung cấp cam kết tạo ra một cấu trúc hoặc hành vi; bên tiêu thụ dựa vào cam kết đó để xử lý. Bài kiểm thử tập trung vào hợp đồng đã thỏa thuận, thường dùng ví dụ hoặc stub có kiểm soát, nên không nhất thiết phải khởi động toàn bộ hệ thống.

Trong một hệ thống dùng Spring AI, hợp đồng có thể xuất hiện ở nhiều ranh giới:

| Ranh giới | Nội dung cần thống nhất |
|---|---|
| API nội bộ giữa dịch vụ ingest và dịch vụ truy vấn | Tên trường, kiểu dữ liệu, mã tài liệu, metadata, lỗi và phiên bản API |
| Adapter với API của nhà cung cấp embedding | Cấu trúc request/response, xác thực, giới hạn đầu vào, cách biểu diễn vector và lỗi có thể gặp |
| Pipeline tạo embedding với vector store | Số chiều, kiểu số, mô hình hoặc phiên bản mô hình, quy tắc chuẩn hóa vector và metric tìm kiếm |
| Thành phần ghi tài liệu với thành phần lọc | Tên khóa metadata, kiểu giá trị, ý nghĩa của `tenantId`, quyền truy cập và quy tắc xóa |

Ví dụ, pipeline ingest tạo vector 1.536 chiều nhưng cấu hình vector store chỉ nhận 768 chiều. Mỗi thành phần có thể vượt qua unit test riêng, nhưng hợp đồng giữa chúng không tương thích. Một kiểm tra hợp đồng nên xác minh số chiều được công bố và cấu hình lưu trữ khớp nhau, đồng thời kiểm tra vector không chứa `NaN` hoặc vô cực. Không nên mặc định mọi mô hình đều chuẩn hóa vector về độ dài 1; chỉ kiểm tra điều đó khi hợp đồng của mô hình và cấu hình ứng dụng yêu cầu.

Với API giữa các dịch vụ, có thể dùng Spring Cloud Contract hoặc Pact để mô tả request, response và các trường bắt buộc. Với adapter HTTP gọi nhà cung cấp, WireMock hoặc HTTP stub tương tự có thể trả về các response mẫu để xác minh adapter tạo request đúng và ánh xạ cả phản hồi thành công lẫn lỗi. Nếu kiểm thử một hợp đồng bên ngoài, mẫu response cần dựa trên tài liệu hoặc ví dụ đã được xác nhận của nhà cung cấp.

Một hợp đồng dữ liệu embedding nên ghi nhận tối thiểu:

- Nhà cung cấp và định danh/phiên bản mô hình được sử dụng.
- Số chiều vector và kiểu dữ liệu được chấp nhận.
- Quy tắc chuẩn hóa vector, nếu có.
- Cách xử lý đầu vào rỗng, quá dài, không hợp lệ và lỗi từ nhà cung cấp.
- Quy tắc tương thích giữa mô hình, dữ liệu đã lưu, cấu hình vector store và metric tìm kiếm.

Một hợp đồng metadata nên xác định tên khóa, kiểu giá trị và ý nghĩa của từng trường. Ví dụ, `source` có thể là đường dẫn nguồn, `documentId` là định danh ổn định và `tenantId` xác định phạm vi dữ liệu. Nếu hai phía hiểu khác nhau về một trường, truy vấn lọc có thể trả thiếu dữ liệu hoặc làm lộ tài liệu ngoài phạm vi cho phép.

Contract test khác integration test ở câu hỏi mà nó trả lời. Contract test xác minh hai phía có tuân thủ cùng một cam kết hay không; integration test xác minh các thành phần thực tế có kết nối và phối hợp được trong môi trường chạy hay không. Một stub vượt qua contract test không chứng minh dịch vụ thật đang hoạt động hoặc có thể truy cập được.

**Khi nên dùng:** khi thay đổi API, schema, adapter, phiên bản mô hình, số chiều embedding, metadata hoặc quy tắc trao đổi dữ liệu giữa các nhóm/dịch vụ. Chạy contract test ở phía tiêu thụ và phía cung cấp giúp phát hiện thay đổi phá vỡ tương thích trước khi triển khai.

## 4. Kiểm thử chất lượng truy xuất (retrieval quality testing)

Kiểm thử chất lượng truy xuất đánh giá liệu hệ thống có tìm được đúng tài liệu hoặc đoạn nội dung cho một câu hỏi hay không. Đây là kiểm thử theo chất lượng kết quả, thường dựa trên tập truy vấn có nhãn và danh sách tài liệu liên quan đã được xác định trước. Một truy vấn chạy thành công, cơ sở dữ liệu trả đủ `topK` kết quả hoặc vector có khoảng cách hợp lệ chưa chứng minh kết quả hữu ích.

### Xây dựng tập đánh giá

Mỗi mẫu đánh giá nên có câu hỏi, các tài liệu liên quan, mức độ liên quan nếu cần, bộ lọc ngữ cảnh và nhóm tình huống. Ví dụ:

~~~json
{
  "query_id": "q-001",
  "query": "Làm thế nào để kiểm tra metadata khi tìm kiếm vector?",
  "relevant_document_ids": ["guide-metadata", "search-filter"],
  "relevance": {
    "guide-metadata": 3,
    "search-filter": 2
  },
  "filters": {
    "tenantId": "tenant-a"
  },
  "category": "metadata-filter"
}
~~~

Tập đánh giá nên phản ánh truy vấn thực tế và có nhiều dạng: câu hỏi dùng đúng thuật ngữ, cách diễn đạt đồng nghĩa, lỗi chính tả, câu hỏi ngắn, câu hỏi nhiều ý, truy vấn đa ngôn ngữ, tài liệu gần giống nhau, dữ liệu mới cập nhật và truy vấn không có câu trả lời trong kho. Cần có các trường hợp kiểm tra filter theo tenant hoặc quyền truy cập để xác minh hệ thống không trả về tài liệu ngoài phạm vi được phép.

Nhãn liên quan cần có quy tắc rõ ràng. Có thể dùng nhãn nhị phân (liên quan/không liên quan) hoặc thang điểm, chẳng hạn 0 là không liên quan, 1 là liên quan ít, 2 là phù hợp và 3 là rất phù hợp. Với các truy vấn quan trọng, nên có người rà soát nhãn và giải quyết những trường hợp người đánh giá bất đồng.

### Các chỉ số thường dùng

Giả sử `Relevant(q)` là tập tài liệu được gán nhãn liên quan cho truy vấn `q`, còn `TopK(q)` là danh sách k tài liệu hệ thống trả về.

| Chỉ số | Cách hiểu | Khi hữu ích |
|---|---|---|
| Precision@k | Số tài liệu liên quan trong top k chia cho k | Đo mức độ tập trung của danh sách kết quả |
| Recall@k | Số tài liệu liên quan được tìm thấy trong top k chia cho tổng số tài liệu liên quan đã gán nhãn | Đo khả năng không bỏ sót tài liệu cần thiết |
| HitRate@k | Tỷ lệ truy vấn có ít nhất một tài liệu liên quan trong top k | Đánh giá nhanh khả năng tìm được ít nhất một kết quả hữu ích |
| MRR | Trung bình nghịch đảo thứ hạng của kết quả liên quan đầu tiên | Đánh giá tài liệu hữu ích xuất hiện sớm đến đâu |
| nDCG@k | Độ lợi có chiết khấu được chuẩn hóa theo thứ hạng và mức liên quan | Phù hợp khi nhãn có nhiều mức độ liên quan |

Với một truy vấn có 4 tài liệu liên quan và hệ thống tìm được 3 tài liệu trong top 5, `Recall@5 = 3/4 = 0,75` và `Precision@5 = 3/5 = 0,60`. Nếu tài liệu liên quan đầu tiên xuất hiện ở vị trí thứ 2, reciprocal rank của truy vấn đó là `1/2`. MRR lấy trung bình reciprocal rank trên toàn bộ tập truy vấn; truy vấn không có kết quả liên quan được tính 0.

Không có một ngưỡng Precision, Recall hay MRR phù hợp cho mọi hệ thống. Ngưỡng chấp nhận cần dựa trên mục tiêu sản phẩm, tập dữ liệu đại diện và baseline hiện tại. Khi so sánh hai cấu hình, cần dùng cùng tập truy vấn, cùng nhãn và cùng cách lọc để kết quả có ý nghĩa.

### Thiết kế thí nghiệm truy xuất

Khi đánh giá một thay đổi, chỉ nên thay đổi có chủ đích các yếu tố như mô hình embedding, chiến lược chunking, kích thước và phần chồng lấp của chunk, `topK`, ngưỡng tương đồng, metadata filter hoặc metric khoảng cách. Ghi lại cấu hình cho từng lần chạy để biết thay đổi nào tạo ra kết quả khác biệt.

Nên đánh giá riêng chất lượng truy xuất trước khi đánh giá câu trả lời do mô hình sinh ra. Nếu câu trả lời RAG sai, nguyên nhân có thể là truy xuất thiếu tài liệu, tài liệu được truy xuất không liên quan, hoặc bước sinh câu trả lời diễn giải sai ngữ cảnh. Tách hai phép đo giúp khoanh vùng vấn đề. Các chỉ số như Recall@k và nDCG@k đo việc tìm tài liệu; độ đúng của câu trả lời cần một bộ đánh giá riêng.

Để tái lập kết quả, lưu cùng mỗi báo cáo: phiên bản tập đánh giá, danh sách tài liệu và mã định danh, mô hình embedding, số chiều, cấu hình chunking, cấu hình vector store và metric, filter, `topK`, ngưỡng tương đồng cùng thời điểm hoặc phiên bản dữ liệu được lập chỉ mục. Với mô hình từ xa có thể thay đổi theo thời gian, không nên chỉ lưu tên nhà cung cấp mà bỏ qua định danh phiên bản nếu nhà cung cấp có cung cấp thông tin đó.

**Khi nên dùng:** khi thay đổi mô hình embedding, cách chia đoạn, dữ liệu nguồn, metadata, cấu hình truy vấn hoặc index; khi cần so sánh hai cấu hình; và khi muốn phát hiện chất lượng tìm kiếm suy giảm sau một lần cập nhật dữ liệu.

## 5. So sánh bốn loại kiểm thử

| Loại kiểm thử | Câu hỏi chính | Phụ thuộc thường dùng | Kết quả cần chứng minh |
|---|---|---|---|
| Đơn vị | Logic của thành phần này có đúng không? | Mock, stub, dữ liệu cố định | Quy tắc xử lý và trường hợp biên đúng |
| Tích hợp | Các thành phần thật có phối hợp đúng không? | Spring context, PostgreSQL/pgvector, adapter hoặc dịch vụ test | Kết nối, cấu hình, lưu trữ và truy vấn hoạt động |
| Hợp đồng | Hai phía có cùng tuân thủ giao diện và quy tắc dữ liệu không? | Contract, fixture, provider stub | Tương thích request/response, schema và ý nghĩa dữ liệu |
| Chất lượng truy xuất | Kết quả trả về có liên quan đến câu hỏi không? | Tập truy vấn có nhãn, kho dữ liệu và cấu hình đánh giá | Chỉ số relevance đạt mục tiêu và không suy giảm ngoài ngưỡng |

Bốn loại kiểm thử bổ sung cho nhau. Một unit test có thể xác minh bộ xây dựng filter tạo đúng điều kiện; contract test xác minh tên và kiểu trường filter thống nhất giữa ingest và query; integration test xác minh filter thực sự được áp dụng trong pgvector; retrieval quality test xác minh sau khi lọc, hệ thống vẫn tìm được tài liệu phù hợp. Không loại nào thay thế được ba loại còn lại.

## 6. Tổ chức chúng trong quy trình phát triển

Một quy trình thực tế có thể sắp xếp kiểm thử theo chi phí và phạm vi:

1. **Mỗi lần thay đổi mã:** chạy unit test cho chunking, metadata, xây dựng truy vấn, ánh xạ kết quả và xử lý lỗi.
2. **Khi thay đổi giao diện hoặc cấu trúc dữ liệu:** chạy contract test cho API, metadata, định dạng embedding và các adapter liên quan.
3. **Trong CI của nhánh hoặc pull request:** chạy integration test với PostgreSQL/pgvector bằng môi trường test cô lập, dữ liệu có thể tái tạo và embedding giả lập nếu phù hợp.
4. **Khi thay đổi mô hình, chunking, index hoặc dữ liệu:** chạy bộ retrieval quality trên tập đánh giá đã phiên bản hóa, so sánh với baseline và lưu báo cáo.
5. **Theo lịch hoặc trước phát hành:** chạy các bài đầu cuối có phụ thuộc nhà cung cấp thật nếu cần xác minh cấu hình, thông tin xác thực, giới hạn và hành vi thực tế.

Không nhất thiết mọi lần commit đều phải chạy toàn bộ tập đánh giá lớn hoặc gọi API embedding có tính phí. Hãy giữ một tập đánh giá nhỏ, ổn định cho phản hồi nhanh và một tập đầy đủ hơn cho các thay đổi ảnh hưởng trực tiếp đến chất lượng truy xuất. Các ngưỡng chặn phát hành nên được xác định từ dữ liệu nền và mức chấp nhận của sản phẩm; nếu chỉ số giảm, báo cáo cần cho biết nhóm truy vấn hoặc loại tài liệu nào bị ảnh hưởng.

## 7. Những nhầm lẫn thường gặp

- **Mock toàn bộ trong bài được gọi là integration test:** khi mọi phụ thuộc đều là mock, bài kiểm thử chỉ chứng minh cách các mock được gọi. Cần ít nhất một ranh giới tích hợp thật để kiểm tra cấu hình hoặc tương tác.
- **Gọi mô hình embedding thật trong unit test:** việc này làm bài kiểm thử chậm, tốn chi phí và dễ dao động theo mạng hoặc nhà cung cấp. Hãy dùng vector cố định cho kiểm thử logic.
- **Xem contract test như kiểm thử khả dụng:** stub tuân thủ hợp đồng không chứng minh endpoint thật đang hoạt động. Cần integration hoặc smoke test cho mục tiêu đó.
- **Xem truy vấn trả đủ `topK` là truy xuất tốt:** số lượng kết quả không đo mức liên quan. Cần tập có nhãn và chỉ số như Recall@k, MRR hoặc nDCG@k.
- **So sánh vector bằng phép bằng tuyệt đối giữa các lần gọi mô hình:** thay đổi phiên bản hoặc triển khai phía nhà cung cấp có thể làm vector thay đổi. Hãy kiểm tra hợp đồng về số chiều, kiểu dữ liệu và các bất biến đã cam kết; đánh giá relevance ở cấp kết quả.
- **Chỉ đánh giá một câu hỏi mẫu:** một ví dụ không đại diện cho cách người dùng diễn đạt, tài liệu nhiễu, truy vấn không có đáp án hoặc các ranh giới quyền truy cập.
- **Gộp chất lượng truy xuất với chất lượng câu trả lời:** truy xuất đúng là điều kiện quan trọng nhưng chưa bảo đảm mô hình sinh câu trả lời đúng. Đo hai giai đoạn riêng để xác định nguyên nhân.

Khi phân loại được đúng mục tiêu, nhóm phát triển có thể chọn bài kiểm thử phù hợp và đọc kết quả chính xác hơn: unit test tìm lỗi logic, integration test tìm lỗi phối hợp, contract test tìm lỗi tương thích, còn retrieval quality test cho biết hệ thống có thực sự tìm được tri thức cần thiết hay không.

