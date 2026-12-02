# Áp dụng cùng phạm vi metadata cho tìm kiếm và xóa dữ liệu

Trong một vector store dùng chung, metadata thường xác định tài liệu thuộc tenant, knowledge base, nguồn và phiên bản nào. Những thuộc tính này không chỉ quan trọng khi tìm kiếm mà còn phải được áp dụng khi xóa dữ liệu. Nếu truy vấn chỉ giới hạn trong tenant hiện tại nhưng thao tác xóa lại thiếu điều kiện tenant, ứng dụng có thể xóa nhầm tài liệu của khách hàng khác. Ngược lại, nếu ingestion không gắn metadata nhất quán cho từng chunk, cả tìm kiếm lẫn xóa đều có thể bỏ sót dữ liệu.

Với Spring AI, ứng dụng có thể truyền **Filter.Expression** vào **SearchRequest** để giới hạn phạm vi similarity search và dùng biểu thức filter với **VectorStore.delete(...)** khi adapter hỗ trợ xóa theo metadata. Một thiết kế an toàn cần dùng chung quy tắc xác định phạm vi truy cập, sau đó bổ sung điều kiện riêng cho từng thao tác: tìm kiếm có thể lọc trạng thái hoặc ngôn ngữ; xóa cần xác định chính xác tài liệu nguồn và phiên bản mục tiêu.

Đối với **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, điều này tạo ra một hợp đồng nhất quán giữa ingestion, retrieval và deletion. Mỗi chunk phải mang metadata về tenant và nguồn; mọi truy vấn và thao tác xóa phải lấy phạm vi từ ngữ cảnh đã xác thực ở phía máy chủ.

## 1. Vì sao tìm kiếm và xóa phải dùng cùng phạm vi?

Giả sử một vector store chứa tài liệu của nhiều khách hàng. Mỗi tài liệu được chia thành nhiều chunk và lưu thành các Document riêng. Một chunk có thể mang metadata như:

| Metadata | Ví dụ | Vai trò |
|---|---|---|
| tenant_id | tenant-a | Phạm vi khách hàng sở hữu dữ liệu |
| knowledge_base_id | support-vn | Kho tri thức chứa tài liệu |
| source_id | refund-policy-42 | Định danh tài liệu gốc |
| document_version | 3 | Phiên bản nội dung đã nạp |
| status | published | Trạng thái nghiệp vụ |
| language | vi | Ngôn ngữ chính của chunk |

Khi người dùng tenant A tìm kiếm, ứng dụng phải giới hạn truy vấn trong tenant A và knowledge base mà người dùng được phép truy cập. Khi người quản trị xóa một phiên bản tài liệu, ứng dụng cũng phải giới hạn thao tác xóa trong chính tenant và knowledge base đó, đồng thời chỉ nhắm đến source ID và version được yêu cầu.

Nếu hai thao tác không dùng cùng quy tắc phạm vi, có thể xảy ra các lỗi:

- Search chỉ trả dữ liệu của tenant A nhưng delete lại xóa mọi bản ghi có cùng source_id ở tất cả tenant.
- Search lọc theo knowledge base nhưng delete bỏ điều kiện knowledge_base_id và xóa dữ liệu ở kho khác.
- Search loại bản nháp nhưng delete xóa nhầm cả phiên bản đã phát hành vì thiếu điều kiện version.
- Một số chunk không có tenant metadata nên không được search theo phạm vi, nhưng lại bị xóa bởi một filter rộng.

Nguyên tắc thiết kế là giữ nguyên các điều kiện phân vùng và quyền truy cập bắt buộc trong cả retrieval lẫn deletion. Mỗi thao tác chỉ bổ sung điều kiện mục tiêu phù hợp với chức năng của nó.

## 2. Phân biệt phạm vi truy cập và điều kiện nghiệp vụ

Không phải toàn bộ filter của search phải giống hệt filter của delete. Hai thao tác có mục đích khác nhau:

- **Phạm vi truy cập bắt buộc:** tenant, knowledge base hoặc vùng dữ liệu mà người gọi được phép thao tác.
- **Điều kiện tìm kiếm:** trạng thái published, ngôn ngữ, loại tài liệu hoặc các thuộc tính cần thiết cho truy vấn.
- **Điều kiện xóa:** source ID, document version hoặc nhóm bản ghi cần loại bỏ.

Ví dụ:

~~~text
Phạm vi truy cập:
tenant_id == 'tenant-a'
AND knowledge_base_id == 'support-vn'

Filter tìm kiếm:
phạm vi truy cập
AND status == 'published'

Filter xóa:
phạm vi truy cập
AND source_id == 'refund-policy-42'
AND document_version == '3'
~~~

Search và delete cùng tuân theo phạm vi tenant/knowledge base. Search có thể thêm điều kiện trạng thái và ngôn ngữ; delete thêm điều kiện định danh tài liệu và phiên bản. Cách phân lớp này tránh việc sao chép các biểu thức độc lập rồi vô tình bỏ sót điều kiện bảo mật.

Không nên dùng một filter quá rộng chỉ vì nó được dùng trong search. Chẳng hạn, filter search cho toàn bộ tài liệu đã phát hành của tenant không đủ an toàn để xóa dữ liệu. Thao tác xóa cần thêm selector cụ thể cho nguồn và phiên bản, đồng thời kiểm tra quyền xóa ở tầng nghiệp vụ.

## 3. Metadata cần được gắn nhất quán khi ingestion

Filter chỉ có thể áp dụng trên metadata thực sự được lưu cùng Document. Vì một tài liệu được chia thành nhiều chunk, mọi chunk cần kế thừa những trường dùng để phân vùng dữ liệu và xác định nguồn.

Ví dụ:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
        "Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày...",
        Map.of(
                "tenant_id", "tenant-a",
                "knowledge_base_id", "support-vn",
                "source_id", "refund-policy-42",
                "document_version", "3",
                "status", "published",
                "language", "vi"
        )
);
~~~

Các metadata key phải có tên và kiểu dữ liệu nhất quán trên toàn bộ pipeline. Ví dụ, tenant ID nên luôn là chuỗi; version nên dùng một kiểu thống nhất; trạng thái nên có tập giá trị được quy định. Không lưu lúc version là số, lúc là chuỗi nếu filter dựa vào phép so sánh chính xác.

Không được chỉ gắn tenant_id vào Document cha rồi giả định chunk tự kế thừa. Sau khi chunking, hãy kiểm tra metadata của từng Document trước khi gọi VectorStore.add(...). Nếu một chunk thiếu tenant hoặc source ID, nên chặn ingestion hoặc đưa chunk vào hàng đợi lỗi để xử lý.

## 4. Xây dựng một nguồn quy tắc phạm vi dùng chung

Ứng dụng nên lấy tenant và knowledge base từ security context hoặc một đối tượng scope do server tạo sau khi xác thực. Không lấy trực tiếp tenant ID từ query parameter hoặc body rồi dùng làm ranh giới truy cập.

Có thể biểu diễn phạm vi đã xác thực bằng một kiểu dữ liệu riêng:

~~~java
public record AccessScope(
        String tenantId,
        String knowledgeBaseId
) {
}
~~~

Một factory tập trung tạo biểu thức phạm vi:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class MetadataFilters {

    private MetadataFilters() {
    }

    public static Filter.Expression accessScope(AccessScope scope) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                b.eq("tenant_id", scope.tenantId()),
                b.eq("knowledge_base_id", scope.knowledgeBaseId())
        ).build();
    }

    public static Filter.Expression searchFilter(AccessScope scope) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                accessScope(scope),
                b.eq("status", "published")
        ).build();
    }

    public static Filter.Expression deletionFilter(
            AccessScope scope,
            String sourceId,
            String version
    ) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                accessScope(scope),
                b.and(
                        b.eq("source_id", sourceId),
                        b.eq("document_version", version)
                )
        ).build();
    }
}
~~~

Trong ví dụ, **accessScope(...)** là quy tắc phân vùng bắt buộc. **searchFilter(...)** bổ sung trạng thái published; **deletionFilter(...)** bổ sung source ID và version. Cả hai đều bắt đầu từ cùng một phạm vi truy cập do server xác định.

Các biểu thức được tạo bằng **FilterExpressionBuilder**, giúp cấu trúc điều kiện rõ ràng và tránh ghép chuỗi filter từ dữ liệu không đáng tin cậy. Tên key trong ví dụ cần khớp chính xác với metadata đã lưu.

## 5. Áp dụng phạm vi cho similarity search

Khi tìm kiếm, ứng dụng tạo filter từ AccessScope sau khi xác thực người dùng. Filter được đưa vào SearchRequest cùng query, topK và similarity threshold.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedKnowledgeSearchService {

    private final VectorStore vectorStore;
    private final AccessScopeResolver accessScopeResolver;

    public ScopedKnowledgeSearchService(
            VectorStore vectorStore,
            AccessScopeResolver accessScopeResolver
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeResolver = accessScopeResolver;
    }

    public List<Document> search(String question) {
        AccessScope scope = accessScopeResolver.currentScope();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .similarityThreshold(0.70)
                .filterExpression(MetadataFilters.searchFilter(scope))
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

**AccessScopeResolver** là interface minh họa của ứng dụng. Nó phải lấy tenant và knowledge base từ danh tính cùng quyền đã xác thực, đồng thời kiểm tra người dùng có quyền truy vấn phạm vi đó.

Metadata filter giới hạn tập tài liệu được tìm. topK giới hạn số kết quả tối đa; similarityThreshold đặt ngưỡng tương đồng tối thiểu theo cách adapter diễn giải. Các điều kiện này không thay thế nhau.

Không nên lấy topK toàn cục rồi mới lọc tenant ở tầng ứng dụng. Cách hậu lọc đó có thể tải dữ liệu ngoài phạm vi vào process, làm kết quả sau lọc thiếu tài liệu hợp lệ và gây rủi ro lộ dữ liệu trong log hoặc xử lý tiếp theo.

## 6. Áp dụng cùng phạm vi cho xóa theo metadata

Khi xóa một phiên bản tài liệu, ứng dụng cần xác thực quyền xóa, xác định AccessScope và tạo filter có cả điều kiện source ID cùng version. Sau đó gọi thao tác delete theo Filter.Expression nếu adapter hỗ trợ.

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedDocumentDeletionService {

    private final VectorStore vectorStore;
    private final AccessScopeResolver accessScopeResolver;
    private final DocumentAuthorizationService authorizationService;

    public ScopedDocumentDeletionService(
            VectorStore vectorStore,
            AccessScopeResolver accessScopeResolver,
            DocumentAuthorizationService authorizationService
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeResolver = accessScopeResolver;
        this.authorizationService = authorizationService;
    }

    public void deleteVersion(String sourceId, String version) {
        AccessScope scope = accessScopeResolver.currentScope();
        authorizationService.requireDeletePermission(scope, sourceId, version);

        var filter = MetadataFilters.deletionFilter(
                scope,
                sourceId,
                version
        );

        vectorStore.delete(filter);
    }
}
~~~

**DocumentAuthorizationService** đại diện cho kiểm tra quyền nghiệp vụ của ứng dụng. Kiểm tra này cần xác nhận người gọi được phép xóa source ID và version đã yêu cầu trong tenant/knowledge base hiện tại.

Filter xóa có phạm vi:

1. tenant hiện tại;
2. knowledge base hiện tại;
3. đúng source ID;
4. đúng document version.

Nếu cùng một source ID xuất hiện trong tenant khác hoặc knowledge base khác, các bản ghi đó không thuộc phạm vi xóa. Không dùng filter chỉ có source_id nếu source ID không duy nhất trên toàn vector store.

### 6.1. Xóa theo filter và xóa theo danh sách ID

Spring AI có các cách xóa khác nhau:

- Xóa theo danh sách ID của Document đã biết.
- Xóa theo Filter.Expression để backend chọn các bản ghi có metadata thỏa điều kiện, nếu adapter hỗ trợ.

Xóa theo ID phù hợp khi manifest ingestion đã lưu đầy đủ chunk ID của tài liệu. Xóa theo filter phù hợp khi metadata source/tenant/version được lưu đầy đủ và adapter hỗ trợ thao tác này. Cả hai cách đều cần giữ phạm vi tenant và nguồn chính xác.

Không giả định mọi VectorStore adapter đều hỗ trợ xóa theo filter giống nhau. Cần kiểm tra API và tài liệu của implementation cụ thể. Nếu adapter không hỗ trợ, có thể tìm ID theo filter bằng khả năng backend, sau đó xóa theo danh sách ID; thao tác truy vấn ID cũng phải giữ cùng phạm vi truy cập.

### 6.2. Xóa theo filter có thể ảnh hưởng nhiều chunk

Một tài liệu có thể tạo ra hàng trăm chunk. Filter theo source ID và version sẽ nhắm đến toàn bộ các Document có metadata tương ứng. Đây là hành vi mong muốn khi xóa một phiên bản tài liệu, nhưng cũng có nghĩa một filter thiếu điều kiện có thể xóa một tập lớn ngoài dự kiến.

Với thao tác xóa hàng loạt, nên có bước preview hoặc đếm số bản ghi mục tiêu bằng API backend phù hợp trước khi thực hiện. VectorStore abstraction không bảo đảm mọi adapter đều có phương thức count hoặc preview chung. Nếu cần kiểm tra số lượng, dùng repository/adapter quản trị riêng và ghi rõ backend được sử dụng.

## 7. Tạo điều kiện filter mà không làm mất phạm vi bảo mật

Một lỗi phổ biến là tạo filter bằng cách ghép chuỗi từ request:

~~~java
String filter = "tenant_id == '" + request.tenantId()
        + "' && source_id == '" + request.sourceId() + "'";
~~~

Cách này không bảo đảm tenant ID do client gửi là hợp lệ, đồng thời có nguy cơ lỗi cú pháp hoặc filter injection nếu dữ liệu chứa ký tự đặc biệt.

Thay vào đó:

- Tenant và knowledge base lấy từ security context.
- Source ID và version được kiểm tra quyền sở hữu trong phạm vi đó.
- Filter được tạo bằng FilterExpressionBuilder hoặc builder có kiểu.
- Các trường metadata có kiểu dữ liệu và tên khóa được chuẩn hóa.
- Không cho client gửi một biểu thức filter tùy ý hoặc biểu thức delete tùy ý.

Nếu sản phẩm cho phép người dùng chọn một knowledge base khác, server phải kiểm tra quyền trên knowledge base đó trước khi tạo AccessScope. Việc một ID hợp lệ về định dạng không chứng minh người gọi được quyền sử dụng nó.

## 8. Đồng bộ trạng thái ingestion và deletion

Giữ cùng phạm vi metadata trong search và delete vẫn chưa đủ nếu một worker ingestion có thể ghi lại dữ liệu trong lúc xóa. Ví dụ, yêu cầu xóa phiên bản 3 đã xóa các chunk hiện có nhưng một job retry cũ tiếp tục thêm lại chunk của phiên bản đó.

Nên quản lý vòng đời tài liệu bằng manifest hoặc bảng trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| ACTIVE | Tài liệu được phép truy xuất theo chính sách |
| DELETING | Đang xóa các chunk thuộc nguồn/phiên bản |
| DELETED | Đã hoàn tất xóa theo quy trình |
| DELETE_FAILED | Xóa gặp lỗi và cần retry hoặc điều tra |

Một quy trình xóa có thể:

1. Xác thực quyền và kiểm tra trạng thái tài liệu.
2. Đánh dấu đúng source/version là DELETING trong manifest.
3. Ngăn worker ingestion tiếp tục ghi phiên bản đang xóa.
4. Xóa theo filter có tenant, knowledge base, source ID và version; hoặc xóa theo danh sách chunk ID đã lưu.
5. Xác minh kết quả theo khả năng backend.
6. Chỉ đánh dấu DELETED khi điều kiện hoàn tất đã đạt.

~~~mermaid
flowchart TD
    A["Yêu cầu xóa source/version"] --> B["Xác thực và kiểm tra quyền"]
    B --> C["Tạo AccessScope từ server"]
    C --> D["Đánh dấu DELETING"]
    D --> E["Tạo filter: scope + source + version"]
    E --> F["VectorStore.delete(filter)"]
    F --> G{"Xác minh đã xóa?"}
    G -->|Có| H["Đánh dấu DELETED"]
    G -->|Chưa| I["Giữ trạng thái và ghi lỗi"]
    I --> J["Retry hoặc reconciliation"]
~~~

Vector store và manifest thường là hai hệ thống lưu trữ khác nhau, nên không thể giả định một transaction database bao trùm cả hai. Cần thiết kế trạng thái có thể phục hồi, lưu deletion job ID, retry có giới hạn và reconciliation định kỳ.

## 9. Soft delete, hard delete và trạng thái truy xuất

**Soft delete** đánh dấu tài liệu không còn được sử dụng trong manifest hoặc metadata. **Hard delete** loại bỏ các Document/vector khỏi kho theo khả năng backend.

Nếu chỉ chuyển metadata status thành deleted mà không xóa vector, mọi truy vấn phải luôn lọc status hợp lệ. Một filter bị bỏ sót ở bất kỳ endpoint nào có thể làm tài liệu đã xóa xuất hiện trở lại. Với yêu cầu xóa khỏi vector store, cần thực hiện hard delete và xác minh kết quả.

Trong thời gian xóa đang diễn ra, có thể loại phiên bản DELETING khỏi search bằng trạng thái manifest hoặc metadata filter. Tuy nhiên, trạng thái trong manifest và metadata vector store có thể cập nhật không đồng thời. Với dữ liệu nhạy cảm, cần có bước kiểm tra quyền trên nguồn chuẩn trước khi trả nội dung hoặc đưa chunk vào prompt.

Nếu tài liệu tồn tại trong nhiều collection hoặc index generation, thao tác xóa phải bao phủ tất cả generation thuộc phạm vi chính sách. Xóa một bản ghi trong index hiện tại không có nghĩa mọi bản sao đã biến mất.

## 10. Kiểm chứng phạm vi trước và sau khi xóa

Thao tác xóa theo metadata có tính phá hủy. Nên kiểm tra filter trước khi gửi và xác minh sau khi thực hiện.

### Trước khi xóa

- Xác nhận tenant và knowledge base từ security context.
- Xác nhận source ID và version thuộc đúng phạm vi.
- Kiểm tra filter có đủ tenant_id, knowledge_base_id, source_id và document_version.
- Nếu có API preview/count phía backend, kiểm tra số lượng mục tiêu.
- Ghi audit event gồm người yêu cầu, phạm vi và deletion job ID.

### Sau khi xóa

- Kiểm tra trạng thái trả về hoặc exception theo hợp đồng adapter.
- Truy vấn theo cùng phạm vi và selector để xác nhận không còn bản ghi.
- Kiểm tra manifest đã cập nhật đúng source/version.
- Kiểm tra ingestion worker không ghi lại phiên bản đã xóa.
- Nếu dùng nhiều collection/generation, xác minh từng nơi lưu.

Không nên dùng một similarity search thông thường làm bằng chứng tuyệt đối rằng một ID cụ thể đã bị xóa. Nếu backend hỗ trợ truy vấn trực tiếp theo metadata hoặc ID, hãy dùng cách xác minh đó. Nếu adapter không cung cấp khả năng cần thiết, dùng API quản trị của backend trong lớp tích hợp được kiểm soát.

## 11. Kiểm thử tính nhất quán giữa search và delete

Tập kiểm thử nên có nhiều tenant, knowledge base, source ID và version để phát hiện filter thiếu điều kiện.

| Ca kiểm thử | Dữ liệu mẫu | Kết quả mong đợi |
|---|---|---|
| Search trong tenant A | Tenant A và B cùng có nội dung gần nhau | Search A không trả chunk của B |
| Delete source ở tenant A | Cùng source ID tồn tại ở A và B | Chỉ chunk của A bị xóa |
| Delete đúng version | Source có version 2 và 3 | Xóa version 2 không ảnh hưởng version 3 |
| Khác knowledge base | Cùng tenant có KB support và KB sales | Xóa trong support không ảnh hưởng sales |
| Metadata thiếu | Một chunk không có tenant_id | Chunk không được coi là dữ liệu dùng chung; ingestion cần báo lỗi |
| Retry deletion | Gửi lại cùng yêu cầu xóa | Trạng thái cuối vẫn nhất quán, không phát sinh dữ liệu mới |
| Ingestion chạy đồng thời | Worker retry trong lúc tài liệu DELETING | Worker không được thêm lại phiên bản đang xóa |
| Adapter không hỗ trợ delete filter | Gọi thao tác không được hỗ trợ | Ứng dụng chuyển sang quy trình ID/backend phù hợp hoặc báo lỗi rõ |
| Nhiều index generation | Cùng source/version có bản sao ở index cũ và mới | Xóa mọi generation thuộc phạm vi chính sách |

Nên có unit test cho factory tạo filter và integration test với vector store thực tế. Unit test xác nhận biểu thức luôn chứa phạm vi bắt buộc; integration test xác nhận adapter chuyển filter và thực hiện delete đúng trên backend.

Một kiểm thử quan trọng là thay tenant ID hoặc knowledge base ID trong dữ liệu đầu vào của client nhưng giữ nguyên principal đã xác thực. Kết quả phải tiếp tục dùng scope của principal hoặc từ chối yêu cầu, không được chuyển sang phạm vi client tự khai báo.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Search đúng tenant nhưng delete xóa nhầm dữ liệu khác | Filter xóa thiếu tenant hoặc knowledge base | Dùng chung factory tạo access scope cho cả hai thao tác |
| Xóa source nhưng chunk vẫn còn | Dùng source ID như thể đó là Document ID hoặc filter thiếu source metadata | Lưu source_id trên mọi chunk và xác minh selector |
| Chỉ một số chunk bị xóa | Metadata không được kế thừa đầy đủ khi chunking | Validate metadata trên từng Document trước ingestion |
| Xóa nhầm phiên bản đang dùng | Filter thiếu document_version | Bổ sung version vào điều kiện xóa và kiểm tra quyền |
| Filter không khớp | Sai tên key hoặc kiểu dữ liệu | Chuẩn hóa metadata schema và kiểm thử adapter |
| Adapter không thực hiện delete theo filter | Backend/adapter không hỗ trợ overload đó | Dùng manifest để xóa theo ID hoặc API backend có kiểm soát |
| Tài liệu xuất hiện lại sau khi xóa | Ingestion worker ghi lại chunk cũ | Dùng trạng thái DELETING, khóa đồng bộ và kiểm tra source version |
| Không biết đã xóa hết hay chưa | Backend không trả xác nhận hoặc xóa bất đồng bộ | Lưu job state và xác minh bằng API backend |
| Người dùng có thể chọn tenant khác | Scope được lấy từ request thay vì principal | Tạo scope ở server và kiểm tra quyền trên từng tài nguyên |

## 13. Checklist triển khai

- Định nghĩa AccessScope chứa tenant và knowledge base đã được xác thực.
- Gắn tenant, knowledge base, source ID và version vào mọi chunk.
- Dùng chung factory tạo phạm vi metadata bắt buộc.
- Search thêm điều kiện nghiệp vụ như status hoặc language vào access scope.
- Delete thêm selector source ID và version vào cùng access scope.
- Không nhận filter DSL hoặc delete filter tùy ý từ client.
- Kiểm tra adapter hỗ trợ delete theo Filter.Expression hay cần xóa theo ID.
- Preview/count phạm vi xóa bằng khả năng backend nếu có.
- Ngăn ingestion ghi lại tài liệu trong trạng thái DELETING.
- Ghi audit, lưu tiến độ và hỗ trợ retry/reconciliation.
- Xác minh kết quả trên mọi collection/index generation thuộc phạm vi.
- Kiểm thử tenant isolation, version isolation và trường hợp metadata thiếu.

## 14. Kết luận

Search và delete cần tuân theo cùng một phạm vi metadata bắt buộc để dữ liệu được truy xuất và quản lý trong đúng tenant, knowledge base và nguồn đã được cấp quyền. Search có thể thêm điều kiện về trạng thái, ngôn ngữ hoặc loại tài liệu; delete cần thêm source ID và version để xác định chính xác các chunk cần loại bỏ.

Trong Spring AI, ứng dụng có thể dùng **FilterExpressionBuilder** để tạo **Filter.Expression**, truyền filter vào **SearchRequest** và dùng overload **VectorStore.delete(...)** khi adapter hỗ trợ. Một factory tập trung cho AccessScope giúp tránh việc mỗi thao tác tự xây dựng biểu thức và vô tình bỏ điều kiện bảo mật.

Khi kết hợp metadata nhất quán trên từng chunk, kiểm tra quyền phía server, manifest vòng đời, trạng thái deletion và xác minh backend, ứng dụng có thể giữ search/delete nhất quán, hạn chế xóa nhầm và kiểm soát tốt dữ liệu trong vector store.
