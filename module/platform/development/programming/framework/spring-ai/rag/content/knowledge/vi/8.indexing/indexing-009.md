# Tách quyền ghi chỉ mục khỏi quyền truy xuất khi phục vụ câu hỏi

Trong ứng dụng Retrieval-Augmented Generation (RAG), quá trình nạp tri thức và quá trình trả lời câu hỏi có nhu cầu quyền rất khác nhau. Luồng nạp cần đọc nguồn dữ liệu, tạo embedding cho tài liệu và ghi hoặc cập nhật vector trong index. Luồng trả lời chỉ cần tạo embedding cho câu hỏi, tìm các đoạn phù hợp và đọc nội dung được phép đưa vào context. Nếu cả hai luồng dùng chung một danh tính dịch vụ với quyền ghi, sửa và xóa index, một lỗi trong API hỏi đáp hoặc một thành phần bị xâm nhập có thể gây thay đổi kho tri thức.

Với **SPRING_AI_RAG**, cần tách danh tính, thông tin xác thực và quyền của hai luồng. Dịch vụ ingestion dùng quyền ghi tối thiểu trên vùng dữ liệu được giao; dịch vụ retrieval dùng quyền tìm kiếm và đọc cần thiết để trả lời. Bên cạnh quyền của service, ứng dụng vẫn phải kiểm tra quyền của người dùng trên từng truy vấn. Quyền đọc index của dịch vụ không đồng nghĩa mọi người dùng đều được xem mọi tài liệu trong index.

## 1. Hai luồng có hai mục đích và hai tập quyền

Một pipeline RAG thường có hai luồng chính:

- **Ingestion / indexing:** lấy tài liệu từ nguồn được phép, chuẩn hóa, chia nhỏ, tạo embedding tài liệu, ghi Document cùng vector và metadata vào vector store.
- **Retrieval / answering:** xác thực người hỏi, xác định phạm vi dữ liệu được phép, tạo embedding truy vấn, tìm kiếm các chunk phù hợp, dựng context và gọi mô hình ngôn ngữ.

Luồng ingestion thường chạy theo lịch, theo sự kiện hoặc theo yêu cầu của quản trị viên. Luồng retrieval chạy khi người dùng đặt câu hỏi và thường có độ nhạy cao vì nó xử lý dữ liệu theo danh tính người dùng đang đăng nhập.

Nếu một ứng dụng dùng chung credential có cả quyền **upsert**, **query** và **delete**, mọi thành phần sử dụng credential đó đều có khả năng thực hiện cả ba thao tác. Một lỗi injection ở endpoint hỏi đáp, lỗi cấu hình hoặc lộ secret có thể biến quyền truy xuất thành quyền sửa hoặc xóa tri thức.

Tách quyền giúp giới hạn hậu quả:

- Lỗi trong luồng retrieval không nên cho phép sửa hoặc xóa index.
- Lỗi trong luồng ingestion không nên tự động cấp quyền truy cập mọi nguồn dữ liệu ngoài phạm vi công việc.
- Việc quản trị collection, index, namespace và credential cần một danh tính vận hành riêng, có quy trình kiểm soát.

## 2. Phân biệt quyền của service với quyền của người dùng

Có hai lớp phân quyền khác nhau cần được thực thi đồng thời.

**Quyền của service identity** là quyền mà tiến trình ứng dụng được backend cho phép. Ví dụ, identity của ingestion được upsert vào collection, còn identity của retrieval chỉ được query và đọc các bản ghi cần thiết.

**Quyền của người dùng cuối** là phạm vi tài liệu mà một người được xem theo tenant, nhóm, vai trò, chủ sở hữu, phân loại dữ liệu và chính sách nghiệp vụ. Một retrieval service có thể được phép query toàn bộ collection ở tầng hạ tầng, nhưng mỗi request vẫn phải giới hạn kết quả theo quyền của người đang hỏi.

Ví dụ: retrieval service có quyền tìm kiếm trong collection dùng chung của doanh nghiệp. Nhân viên thuộc nhóm Finance chỉ được truy xuất tài liệu công khai trong tenant và tài liệu chia sẻ cho Finance. Nhân viên thuộc nhóm Operations có thể dùng cùng endpoint và cùng service identity, nhưng filter do máy chủ tạo phải giới hạn kết quả theo nhóm Operations.

Do đó, hai câu hỏi phải được trả lời riêng:

1. **Tiến trình này được phép làm thao tác nào trên vector store?**
2. **Người dùng hiện tại được phép truy xuất những Document nào?**

Không thể dùng metadata ACL để thay thế quyền ở tầng backend; cũng không thể dùng credential read-only để thay thế chính sách truy cập theo từng người dùng.

## 3. Mô hình danh tính nên có

Một thiết kế rõ ràng thường tách ít nhất ba vai trò:

| Danh tính | Công việc | Quyền cần thiết | Quyền nên tránh |
|---|---|---|---|
| Ingestion writer | Đọc nguồn đã được cấp phép, embedding tài liệu và ghi chunk | Ghi hoặc upsert vào collection/namespace được giao; gọi embedding model cho document nếu cần | Quản trị toàn bộ vector database, truy cập tenant ngoài phạm vi, thao tác query nếu không cần |
| Retrieval reader | Tạo embedding câu hỏi, tìm kiếm và đọc chunk | Query/search và đọc nội dung cần thiết; gọi embedding model cho query | Upsert, insert, update, delete, tạo hoặc xóa collection |
| Index administrator | Tạo index, thay đổi schema, cấu hình, backup hoặc xóa vùng dữ liệu | Quyền quản trị cần thiết cho nhiệm vụ vận hành | Dùng credential này trong request hỏi đáp hoặc worker ingestion thông thường |

Có thể tách thêm identity cho từng nguồn dữ liệu hoặc tenant nếu yêu cầu cô lập cao. Ví dụ, worker nạp tài liệu nhân sự chỉ được ghi vào namespace HR. Worker nạp tri thức sản phẩm chỉ được ghi vào namespace Product. Điều này giới hạn phạm vi khi một pipeline bị cấu hình sai.

Không phải hệ thống nào cũng hỗ trợ quyền write-only tuyệt đối. Một số vector database cung cấp role query và upsert khá chi tiết; hệ thống khác chỉ hỗ trợ quyền ở cấp collection hoặc API key có phạm vi rộng. Cần đối chiếu khả năng thực tế của provider. Nếu backend không thể tách quyền đủ hẹp, có thể tăng cường bằng collection/namespace riêng, tài khoản dịch vụ riêng, network policy và ranh giới triển khai.

## 4. Kiến trúc tách luồng ghi và luồng đọc

Một mô hình tổng quát:

~~~text
NGUỒN TRI THỨC ĐƯỢC PHÉP
        |
        v
Ingestion worker
        |
Writer service identity
        |
Embedding tài liệu
        |
Upsert Document
        |
        v
Vector Store
        ^
        |
Query/Search + Read
        |
Reader service identity
        |
Người dùng --> API hỏi đáp --> Xác thực người dùng
        |
Xác định tenant/ACL
        |
Filter bắt buộc ở server
        |
Embedding câu hỏi
        |
Retrieval
        |
Dựng context
        |
Mô hình sinh
        |
Câu trả lời
~~~

Ingestion worker và API hỏi đáp có thể là hai ứng dụng triển khai riêng hoặc hai tiến trình có cấu hình security khác nhau. Nếu cùng một ứng dụng Spring Boot, vẫn cần tách bean/client và credential theo luồng, đồng thời giới hạn quyền ở tầng backend. Chỉ tách package hoặc đặt tên service khác nhau mà vẫn dùng chung credential có toàn quyền thì chưa tạo ra ranh giới bảo mật thực sự.

Một điểm quan trọng khác là không để request hỏi đáp gọi trực tiếp chức năng ghi index. Nếu người dùng cần yêu cầu cập nhật tri thức, API nên tạo một yêu cầu ingestion được xác thực và phân quyền. Worker ingestion xử lý yêu cầu đó trong luồng riêng bằng writer identity.

## 5. Cấp quyền tối thiểu cho ingestion writer

Ingestion writer chỉ nên có quyền ghi vào những vùng dữ liệu mà pipeline chịu trách nhiệm. Phạm vi có thể được giới hạn theo collection, namespace, project, database hoặc tenant tùy backend.

Quyền của writer có thể gồm:

- Gửi nội dung chunk tới embedding model để tạo embedding tài liệu.
- Upsert hoặc insert vector cùng nội dung và metadata.
- Đọc trạng thái công việc ingestion từ ledger của ứng dụng.
- Đọc lại bản ghi theo ID nếu cần đối soát và backend cho phép.
- Xóa hoặc thay thế chunk cũ chỉ khi nhiệm vụ cập nhật tài liệu yêu cầu và quyền đã được cấp rõ ràng.

Nên tách quyền xóa khỏi quyền ghi nếu provider hỗ trợ. Một worker chỉ có nhiệm vụ thêm tài liệu mới không cần quyền xóa toàn collection. Nếu cần thay thế phiên bản, có thể cấp quyền xóa trong phạm vi namespace cụ thể hoặc chuyển thao tác dọn dữ liệu cho một worker maintenance có phê duyệt riêng.

Writer cũng cần bị giới hạn ở nguồn dữ liệu. Credential ghi index không nên đồng thời cho phép đọc mọi kho tài liệu gốc. Worker chỉ nhận những tài liệu đã được nguồn hoặc dịch vụ quản lý tài liệu cấp quyền. Nếu worker có thể đọc toàn bộ file nội bộ, một lỗi ở bước lấy nguồn có thể đưa dữ liệu không được phép vào index dù quyền vector store đã giới hạn.

### Tách quyền tạo embedding tài liệu

Nếu embedding provider hỗ trợ API key hoặc service account có scope riêng, có thể cấp identity cho ingestion chỉ dùng endpoint embedding tài liệu. Nếu provider không hỗ trợ tách theo loại input, hãy cấp quyền gọi model cần thiết và giới hạn network, quota, model ID cùng secret theo ứng dụng.

Không dùng API key quản trị của nhà cung cấp AI trong worker. Secret chỉ nên có quyền gọi model và project cần thiết. Giới hạn quota và theo dõi số token giúp phát hiện worker bất thường hoặc vòng lặp ingestion.

## 6. Cấp quyền chỉ đọc cho retrieval service

Retrieval service cần tìm kiếm và lấy nội dung các Document phù hợp. Identity của nó nên có quyền query/search và đọc trong phạm vi collection hoặc namespace được phục vụ.

Quyền thường cần:

- Gửi vector truy vấn hoặc yêu cầu tìm kiếm tương đồng.
- Đọc nội dung và metadata của kết quả được trả về.
- Dùng filter expression nếu backend hỗ trợ.
- Đọc thông tin index cần thiết cho query, trong giới hạn provider cho phép.

Quyền không cần cho một API hỏi đáp thông thường:

- Thêm Document hoặc vector.
- Upsert, cập nhật metadata hoặc thay đổi nội dung.
- Xóa một Document hoặc toàn bộ collection.
- Tạo, xóa hoặc thay đổi cấu hình index.
- Quản lý credential, user, role hoặc policy của vector database.

Nếu retrieval service dùng Spring AI VectorStore và một implementation có cả phương thức add, delete, similarity search, việc API Java nhìn thấy đủ các phương thức không có nghĩa identity backend cần được cấp đủ quyền. Backend phải từ chối thao tác ghi khi gọi bằng reader credential. Đây là lớp kiểm soát quan trọng ngay cả khi code vô tình gọi nhầm phương thức.

Không nên đặt writer secret trong biến môi trường hoặc cấu hình mà retrieval service có thể đọc. Nếu một tiến trình có thể lấy writer credential từ filesystem, secret manager hoặc cấu hình dùng chung thì phân quyền ở backend mất nhiều giá trị.

## 7. Áp dụng tách quyền trong ứng dụng Spring AI

Spring AI cung cấp abstraction VectorStore để thêm, xóa và tìm kiếm Document. Abstraction giúp ứng dụng làm việc với nhiều backend, nhưng quyền thật sự được quyết định bởi credential và policy ở vector database hoặc dịch vụ tích hợp.

Một cách tổ chức là tạo hai client/bean có cấu hình kết nối khác nhau, mỗi client dùng secret của đúng service identity. Tên bean và cách cấu hình cụ thể tùy vector store starter, phiên bản Spring AI và cơ chế xác thực của provider.

Ví dụ cấu hình khái niệm:

~~~yaml
app:
  rag:
    indexing:
      vector-store:
        endpoint: secret://RAG_INDEX_WRITER_ENDPOINT
        credential: secret://RAG_INDEX_WRITER_CREDENTIAL
        collection: knowledge
    retrieval:
      vector-store:
        endpoint: secret://RAG_INDEX_READER_ENDPOINT
        credential: secret://RAG_INDEX_READER_CREDENTIAL
        collection: knowledge
~~~

Đây là cấu trúc cấu hình minh họa của ứng dụng, không phải thuộc tính chuẩn của Spring AI. Các tham chiếu secret phải được phân giải từ secret manager hoặc cơ chế quản lý secret phù hợp. Không commit giá trị thật vào repository, không ghi secret vào log và không đưa chúng vào prompt.

Nếu provider hỗ trợ hai credential trên cùng collection, writer credential được cấp quyền ghi theo phạm vi ingestion; reader credential chỉ có quyền tìm kiếm và đọc. Nếu provider dùng endpoint hoặc project khác nhau, cấu hình cần phản ánh đúng vùng dữ liệu được phép truy cập.

### Ví dụ tổ chức bean và service

Mã dưới đây minh họa ranh giới dependency. Hàm tạo client và cấu hình credential là logic cấu hình của ứng dụng, không phải API chung cho mọi Spring AI vector store.

~~~java
@Configuration
class RagVectorStoreConfiguration {

    @Bean("writerVectorStore")
    VectorStore writerVectorStore(
            WriterVectorStoreClientFactory factory,
            WriterCredentials credentials) {
        return factory.create(credentials);
    }

    @Bean("readerVectorStore")
    VectorStore readerVectorStore(
            ReaderVectorStoreClientFactory factory,
            ReaderCredentials credentials) {
        return factory.create(credentials);
    }
}
~~~

Luồng ingestion chỉ nhận writer bean:

~~~java
@Service
class KnowledgeIndexer {

    private final VectorStore writerVectorStore;

    KnowledgeIndexer(
            @Qualifier("writerVectorStore") VectorStore writerVectorStore) {
        this.writerVectorStore = writerVectorStore;
    }

    public void index(List<Document> chunks) {
        writerVectorStore.add(chunks);
    }
}
~~~

Luồng hỏi đáp chỉ nhận reader bean:

~~~java
@Service
class KnowledgeRetriever {

    private final VectorStore readerVectorStore;

    KnowledgeRetriever(
            @Qualifier("readerVectorStore") VectorStore readerVectorStore) {
        this.readerVectorStore = readerVectorStore;
    }

    public List<Document> retrieve(SearchRequest request) {
        return readerVectorStore.similaritySearch(request);
    }
}
~~~

Ví dụ tập trung vào việc inject đúng dependency. Trong triển khai thực tế, cần kiểm tra factory và adapter cụ thể có hỗ trợ cấu hình credential tách biệt hay không. Nếu một implementation dùng chung connection hoặc client cho cả hai bean, chỉ tạo hai tên bean sẽ không tạo ra hai danh tính backend.

Có thể dùng interface hẹp hơn để giới hạn thao tác mà mỗi service nhìn thấy. Ví dụ, **IndexWriter** chỉ công khai phương thức ghi; **KnowledgeSearch** chỉ công khai phương thức tìm kiếm. Đây là kiểm soát ở tầng ứng dụng và giúp ngăn gọi nhầm, nhưng vẫn cần backend permission để bảo vệ khi code hoặc endpoint bị lỗi.

## 8. Quyền của người dùng phải được kiểm tra trong retrieval path

Reader identity thường có quyền tìm kiếm trong một collection lớn. Vì thế, retrieval service phải tạo filter từ danh tính người dùng đã xác thực, không lấy phạm vi truy cập trực tiếp từ tham số tùy ý của client.

Ngữ cảnh bảo mật có thể gồm:

- Tenant hiện tại lấy từ phiên hoặc token đã xác minh.
- User ID hoặc service principal.
- Nhóm, vai trò và quyền được hệ thống danh tính xác minh.
- Mức phân loại dữ liệu được phép xem.
- Trạng thái và thời gian hiệu lực của tài liệu.
- Phiên bản chính sách truy cập hiện hành nếu cần audit.

Luồng xử lý:

1. Xác thực người dùng ở API gateway hoặc Spring Security.
2. Tạo security context từ principal đã xác minh.
3. Tính điều kiện tenant và ACL bắt buộc ở phía máy chủ.
4. Kết hợp với filter nghiệp vụ do người dùng yêu cầu nhưng chỉ cho phép thu hẹp phạm vi.
5. Thực thi filter tại vector search và mọi nhánh retrieval khác.
6. Chỉ chuyển kết quả đã được phép sang reranker, context builder và mô hình sinh.

Ví dụ logic minh họa:

~~~java
// Mã giả: policyService và filterCompiler do ứng dụng định nghĩa.
RetrievalScope scope = policyService.resolveScope(authenticatedPrincipal);

FilterExpression mandatoryFilter =
    filterCompiler.compileMandatory(scope);

FilterExpression finalFilter =
    filterCompiler.combine(mandatoryFilter, requestedBusinessFilter);

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(finalFilter)
    .build();

List<Document> permittedDocuments =
    readerVectorStore.similaritySearch(request);

String context = contextBuilder.build(permittedDocuments);
~~~

Tên API và khả năng filter expression phụ thuộc phiên bản Spring AI cùng vector store. Nếu backend không hỗ trợ một điều kiện cần thiết, ứng dụng phải có chiến lược cô lập hoặc kiểm tra quyền tương đương trước khi nội dung được đưa vào bất kỳ thành phần nào có thể làm lộ dữ liệu.

Không được truy xuất toàn bộ kết quả rồi mới lọc nếu các chunk ngoài quyền đã có thể xuất hiện trong log, reranker, cache, trace hoặc prompt. Nếu có hybrid search, cả vector search và keyword search đều phải áp dụng cùng điều kiện bắt buộc. Khi hợp nhất kết quả, cần xác minh không nhánh nào bỏ qua ACL.

## 9. Bảo vệ API và ranh giới giữa hai luồng

API ingestion và API hỏi đáp nên có hợp đồng, quyền gọi và cơ chế xác thực riêng. Ví dụ:

| API hoặc tác vụ | Principal được gọi | Kiểm tra bắt buộc |
|---|---|---|
| Gửi yêu cầu nạp tài liệu | Người dùng hoặc hệ thống nguồn có quyền quản lý tri thức | Vai trò quản trị nội dung, tenant và nguồn được phép |
| Worker xử lý ingestion | Ingestion service identity | Quyền đọc nguồn và quyền ghi đúng index/namespace |
| Đặt câu hỏi RAG | Người dùng đã đăng nhập | Principal, tenant, nhóm và phạm vi truy xuất |
| Xóa tài liệu khỏi index | Worker maintenance hoặc quản trị viên được ủy quyền | Phê duyệt, phạm vi tài liệu, audit và xác nhận |
| Tạo hoặc xóa collection | Index administrator | Quyền vận hành đặc biệt, quy trình thay đổi và audit |

Ví dụ với Spring Security, có thể giới hạn endpoint theo authority:

~~~java
@RestController
@RequestMapping("/internal/knowledge")
class IngestionController {

    @PostMapping("/reindex")
    @PreAuthorize("hasAuthority('KNOWLEDGE_INGEST')")
    public ResponseEntity<Void> reindex(@RequestBody ReindexRequest request) {
        ingestionJobService.enqueue(request);
        return ResponseEntity.accepted().build();
    }
}
~~~

Endpoint hỏi đáp chỉ yêu cầu quyền sử dụng chức năng RAG:

~~~java
@RestController
@RequestMapping("/api/knowledge")
class QuestionController {

    @PostMapping("/ask")
    @PreAuthorize("hasAuthority('KNOWLEDGE_QUERY')")
    public Answer ask(@RequestBody QuestionRequest request) {
        return answerService.answer(request.question());
    }
}
~~~

**@PreAuthorize** là kiểm soát ở tầng ứng dụng; nó không tự thay thế credential và permission của vector database. Cần bật method security và cấu hình authentication đúng. Với API nội bộ, nên xác thực service-to-service bằng workload identity, mTLS hoặc cơ chế tương đương thay vì tin vào một header do client tự đặt.

Không để endpoint hỏi đáp nhận một lệnh như **operation=delete** hoặc **write=true** rồi chuyển trực tiếp tới vector store. Những thao tác quản lý index cần API và quyền riêng, không đi qua prompt hoặc nội dung câu hỏi.

## 10. Cập nhật, xóa và quản trị index

Tách quyền ghi khỏi quyền đọc không có nghĩa writer được quyền thực hiện mọi thao tác quản trị. Vòng đời index nên phân chia rõ:

- **Ingestion writer:** thêm hoặc upsert chunk trong phạm vi được giao.
- **Maintenance worker:** thay thế phiên bản, xóa chunk cũ hoặc xử lý dữ liệu hết hiệu lực theo job đã được xác thực.
- **Index administrator:** tạo collection, đổi dimension, cấu hình index, backup, restore và thay đổi permission.

Khi tài liệu thay đổi, có thể ghi phiên bản mới vào vùng staging hoặc namespace mới, đối soát số lượng và kiểm tra truy xuất, sau đó chuyển trạng thái phiên bản hiện hành. Job dọn dữ liệu cũ thực hiện bằng maintenance identity. Cách này giúp writer không cần quyền xóa rộng trong mỗi lần ingestion.

Nếu backend không hỗ trợ staging hoặc chuyển đổi index nguyên tử, hãy thiết kế thứ tự cập nhật để không làm lộ hai phiên bản cùng lúc. Metadata **document_version** và **is_current** có thể hỗ trợ lọc, nhưng trạng thái phải được cập nhật nhất quán và filter bắt buộc phải được áp dụng trong retrieval.

Việc thu hồi tài liệu hoặc quyền truy cập cần xử lý cả index, cache, bản sao, keyword index và các nguồn tham chiếu. Không được xem thao tác xóa vector là hoàn tất nếu hệ thống vẫn có bản sao nội dung ở nơi khác.

## 11. Quản lý secret và credential

Tách role chỉ có hiệu quả nếu credential cũng được tách và bảo vệ đúng cách.

- Lưu writer và reader credential trong secret manager hoặc hệ thống quản lý secret của môi trường triển khai.
- Cấp secret cho đúng workload; API hỏi đáp không cần đọc writer secret.
- Không đưa credential vào file cấu hình được commit, Docker image, prompt, log hoặc response lỗi.
- Dùng identity theo môi trường và theo ứng dụng; tránh dùng chung một key giữa development, staging và production.
- Xoay vòng credential định kỳ hoặc khi có dấu hiệu lộ secret.
- Thu hồi credential cũ sau khi xác minh workload đã chuyển sang credential mới.
- Theo dõi việc sử dụng credential theo principal, collection và loại thao tác nếu provider hỗ trợ.

Khi xoay vòng, có thể triển khai credential mới song song trong thời gian ngắn: cấp quyền, cập nhật secret cho workload, kiểm tra thao tác hợp lệ, sau đó thu hồi credential cũ. Không nên ghi cả hai credential vào log để chẩn đoán.

Nếu embedding provider và vector database là hai dịch vụ khác nhau, cần quản lý credential riêng cho từng dịch vụ. Writer có thể cần quyền embedding tài liệu và quyền upsert; reader có thể cần quyền embedding truy vấn và quyền query. Không nên dùng một API key có quyền quản trị mọi model và project chỉ để tiện cấu hình.

## 12. Quan sát và audit theo danh tính

Để điều tra một lần ghi hoặc truy xuất, log nên cho biết thao tác nào được thực hiện, bởi workload nào, trên vùng dữ liệu nào và kết quả ra sao.

Thông tin có thể ghi nhận:

- Service identity hoặc principal đã được xác thực.
- Loại thao tác: **EMBED_DOCUMENT**, **UPSERT**, **QUERY**, **READ**, **DELETE** hoặc **INDEX_ADMIN**.
- Collection, namespace hoặc tenant trong phạm vi cho phép log.
- Ingestion run ID, batch ID, document ID hoặc chunk ID.
- Số lượng bản ghi được gửi, xác nhận, thất bại hoặc trả về.
- Mã lỗi, thời gian xử lý và correlation ID.
- Phiên bản policy hoặc filter đã áp dụng cho retrieval nếu cần audit.

Không ghi secret, token đăng nhập, toàn bộ prompt hoặc nội dung tài liệu nhạy cảm vào log mặc định. Log audit cũng cần quyền đọc riêng và chính sách lưu giữ. Với retrieval, có thể ghi nhận filter đã áp dụng ở dạng cấu trúc đã loại bỏ thông tin nhạy cảm, số kết quả trước/sau các bước lọc và lý do từ chối ở mức phù hợp.

Cần cảnh báo các dấu hiệu như reader identity cố gọi thao tác ghi, writer truy cập namespace ngoài phạm vi, số lần query tăng đột biến, ingestion ghi quá nhiều bản ghi hoặc một credential được dùng từ workload không mong đợi. Nếu backend hỗ trợ audit log ở tầng database, nên kết hợp log đó với correlation ID của ứng dụng.

## 13. Kiểm thử việc tách quyền

Kiểm thử phải chứng minh cả thao tác được phép lẫn thao tác bị từ chối. Chỉ kiểm tra rằng API hỏi đáp trả lời được câu hỏi chưa đủ để chứng minh reader thực sự không có quyền ghi.

Một ma trận kiểm thử minh họa:

| Danh tính | Thao tác | Kết quả mong đợi |
|---|---|---|
| Ingestion writer | Upsert vào collection được giao | Cho phép |
| Ingestion writer | Upsert vào collection/tenant ngoài phạm vi | Từ chối |
| Ingestion writer | Xóa toàn bộ collection | Từ chối nếu không thuộc quyền maintenance |
| Retrieval reader | Query collection được phép | Cho phép |
| Retrieval reader | Đọc nội dung kết quả trong phạm vi được phép | Cho phép |
| Retrieval reader | Upsert hoặc insert Document | Từ chối |
| Retrieval reader | Xóa chunk hoặc collection | Từ chối |
| Retrieval reader | Thay đổi schema hoặc cấu hình index | Từ chối |
| Người dùng Finance | Query tài liệu chia sẻ cho Finance trong tenant | Cho phép |
| Người dùng Operations | Query tài liệu chỉ chia sẻ cho Finance | Không trả về nội dung đó |
| Người dùng tenant khác | Thử thay tenant ID trong request | Phạm vi vẫn lấy từ principal đã xác thực |

Nên kiểm thử ở cả tầng ứng dụng và tầng backend:

1. Unit test kiểm tra policy compiler luôn thêm tenant và ACL bắt buộc.
2. Integration test dùng reader credential gọi thao tác upsert/delete và xác nhận backend từ chối.
3. Integration test dùng writer credential ghi đúng vùng dữ liệu và bị từ chối khi ghi ngoài phạm vi.
4. Test API xác nhận người dùng không có authority không gọi được endpoint ingestion hoặc quản trị.
5. Test retrieval xác nhận thay đổi tham số tenant từ client không làm mở rộng phạm vi.
6. Test hybrid search xác nhận mọi nhánh đều áp dụng cùng filter.
7. Test cache xác nhận kết quả của một người dùng không được trả cho người dùng khác nếu phạm vi quyền khác nhau.
8. Test rotation xác nhận credential cũ bị thu hồi và workload vẫn dùng được credential mới.

Nếu môi trường kiểm thử không hỗ trợ quyền chi tiết giống production, cần ghi rõ giới hạn và xác minh policy trên môi trường có cùng loại backend trước khi phát hành.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng một credential toàn quyền cho ingestion và retrieval | API hỏi đáp có thể sửa hoặc xóa index nếu bị khai thác | Tạo writer và reader identity riêng, cấp quyền tối thiểu |
| Chỉ tách tên bean nhưng vẫn dùng cùng secret | Không có ranh giới quyền ở backend | Dùng credential riêng và kiểm thử quyền thực tế |
| Reader có quyền query nhưng filter không theo người dùng | Người dùng có thể thấy tài liệu ngoài ACL | Tạo filter bắt buộc từ principal đã xác thực |
| Tin tenant hoặc group do client gửi | Có thể truy xuất chéo tenant hoặc nhóm | Lấy quyền từ token/dịch vụ danh tính đáng tin cậy |
| Writer có quyền quản trị toàn database | Lỗi ingestion có thể ảnh hưởng mọi collection | Giới hạn collection/namespace và tách admin identity |
| Worker dùng chung secret với người dùng cuối | Secret có thể lộ qua API hoặc log | Dùng workload identity và secret manager |
| Lọc sau khi đã rerank hoặc log | Nội dung ngoài quyền đã đi qua thành phần trung gian | Áp dụng filter ngay trong retrieval path |
| Không thu hồi credential cũ | Secret bị lộ vẫn còn hiệu lực | Có quy trình rotation và revoke |
| Không audit thao tác | Khó xác định ai đã ghi, đọc hoặc xóa dữ liệu | Ghi audit theo principal, operation và resource |

## 15. Checklist trước khi triển khai

Trước khi đưa RAG vào production, hãy xác minh:

- Ingestion và retrieval có service identity riêng.
- Writer chỉ được ghi vào collection hoặc namespace được giao.
- Reader chỉ có quyền query và đọc cần thiết; không có quyền upsert, update, delete hoặc quản trị.
- Quyền embedding tài liệu và embedding câu hỏi được cấp riêng theo khả năng của provider.
- Index administrator và maintenance worker dùng identity riêng khi cần thao tác đặc biệt.
- API ingestion và API hỏi đáp có authentication, authority và network boundary phù hợp.
- Retrieval filter được tạo từ principal đã xác thực và áp dụng cho mọi nhánh tìm kiếm.
- Writer secret không thể truy cập từ retrieval workload.
- Secret được quản lý, xoay vòng và thu hồi theo quy trình.
- Log và audit không làm lộ credential hoặc nội dung nhạy cảm.
- Test chứng minh reader không thể ghi/xóa và writer không thể vượt phạm vi được giao.
- Quy trình cập nhật, thu hồi, xóa dữ liệu và chuyển phiên bản index đã được kiểm tra.

Tách quyền ghi chỉ mục khỏi quyền truy xuất giúp giới hạn khả năng của từng workload và giảm tác động khi một thành phần gặp lỗi hoặc bị xâm nhập. Trong Spring AI RAG, ranh giới này cần được thực thi ở credential và policy của vector store, ở endpoint và dependency của ứng dụng, đồng thời kết hợp với ACL theo người dùng khi truy xuất. Khi ba lớp này nhất quán, ingestion có thể cập nhật tri thức theo nhiệm vụ được giao, còn retrieval có thể tìm bằng chứng cần thiết mà không nắm quyền thay đổi kho dữ liệu.
