# Lấy đoạn cha hoặc đoạn lân cận để khôi phục ngữ nghĩa

Trong Retrieval-Augmented Generation (RAG), tài liệu thường được chia thành các chunk nhỏ để embedding và tìm kiếm chính xác. Chunk nhỏ giúp vector đại diện tập trung vào một ý, nhưng có thể làm mất ngữ cảnh: một đoạn chứa điều kiện, đoạn kế tiếp chứa ngoại lệ; một dòng trong bảng cần header ở phía trên; hoặc một đoạn mã cần tên class và chữ ký method để hiểu đúng. Nếu chỉ đưa đúng chunk khớp truy vấn vào mô hình, câu trả lời có thể thiếu thông tin dù retrieval đã tìm được vị trí chính xác.

Một cách cải thiện là **lấy đoạn cha (parent retrieval)** hoặc **lấy đoạn lân cận (neighbor expansion)**. Hệ thống vẫn tìm kiếm trên chunk nhỏ (child chunk) để có độ chính xác, sau đó dùng metadata liên kết để lấy phần văn bản rộng hơn: đoạn cha chứa chunk đó, một cửa sổ các chunk liền kề, hoặc cả hai theo giới hạn. Mục tiêu là giữ độ chính xác của bước tìm kiếm và khôi phục đủ ngữ cảnh trước khi tạo câu trả lời.

Trong **SPRING_AI_RAG**, pipeline có thể dùng `Document` và `VectorStore` của Spring AI để lưu/tìm child chunk, đồng thời giữ parent text trong kho tài liệu hoặc một store riêng do ứng dụng quản lý. Spring AI cung cấp các abstraction cho document, retrieval và vector store; cách lưu parent, tìm lân cận và hợp nhất cửa sổ cần được thiết kế phù hợp với backend cùng phiên bản thư viện. Bài này giải thích hai chiến lược, cấu trúc metadata, luồng xử lý, ví dụ orchestration và cách đánh giá chất lượng, chi phí, bảo mật.

## 1. Vấn đề khi chỉ truy xuất chunk nhỏ

Giả sử tài liệu chính sách có nội dung:

```text
4. Điều kiện hoàn tiền
Khách hàng có thể yêu cầu hoàn tiền trong vòng 14 ngày kể từ ngày nhận hàng.

Ngoại lệ:
Sản phẩm đã kích hoạt hoặc có dấu hiệu hư hỏng do sử dụng không đúng hướng dẫn
không thuộc phạm vi hoàn tiền thông thường.

5. Hồ sơ cần cung cấp
Khách hàng gửi mã đơn hàng và hình ảnh sản phẩm.
```

Sau khi chia chunk, nội dung có thể thành:

| Child chunk | Nội dung |
|---|---|
| `c-01` | Điều kiện hoàn tiền trong 14 ngày kể từ ngày nhận hàng |
| `c-02` | Ngoại lệ: sản phẩm đã kích hoạt hoặc hư hỏng do sử dụng sai hướng dẫn |
| `c-03` | Hồ sơ cần cung cấp: mã đơn hàng và hình ảnh sản phẩm |

Người dùng hỏi: “Sản phẩm đã kích hoạt có được hoàn tiền trong 14 ngày không?”. Vector search có thể tìm `c-01` hoặc `c-02`, tùy cách embedding và chunking. Nếu chỉ lấy `c-01`, câu trả lời có thể nói rằng sản phẩm được hoàn tiền trong 14 ngày mà bỏ qua ngoại lệ. Nếu chỉ lấy `c-02`, mô hình có thể không hiểu thời hạn 14 ngày đang được nhắc tới.

Parent retrieval hoặc neighbor expansion có thể bổ sung đoạn cha chứa cả điều kiện và ngoại lệ, hoặc lấy các chunk liền kề quanh kết quả để đưa đầy đủ ngữ cảnh vào prompt.

## 2. Phân biệt parent retrieval và neighboring-chunk expansion

Hai chiến lược có mục đích gần nhau nhưng cách chọn ngữ cảnh khác nhau.

### Parent retrieval: lấy đoạn cha

Trong lúc ingest, tài liệu được chia thành các đơn vị cha có ý nghĩa như section, mục, trang hoặc một đoạn lớn. Mỗi parent tiếp tục được chia thành các child chunk nhỏ để embedding. Vector store lưu child; parent được lưu ở kho văn bản hoặc kho document có thể tra cứu bằng `parent_id`.

Khi tìm kiếm, hệ thống truy xuất child có liên quan rồi lấy parent tương ứng. Mô hình nhận đoạn cha rộng hơn để hiểu điều kiện, định nghĩa và các câu liên quan xung quanh.

```text
Parent: policy-refund#section-4
  ├── Child 0: điều kiện thời hạn
  ├── Child 1: ngoại lệ
  └── Child 2: bằng chứng cần cung cấp
```

Ưu điểm là parent có ranh giới ngữ nghĩa rõ, thường chứa đủ một mục hoặc tiểu mục. Rủi ro là parent quá lớn, chứa nhiều nội dung không liên quan và vượt ngân sách token.

### Neighboring-chunk expansion: lấy đoạn lân cận

Hệ thống lưu thứ tự và vị trí của các child chunk trong tài liệu. Khi tìm được một child, nó lấy thêm một hoặc một số chunk đứng trước/sau theo chỉ số hoặc offset.

```text
... [c-04] [c-05] [c-06] [c-07] [c-08] ...
                 ^
            chunk được tìm thấy

Vùng mở rộng: [c-05] [c-06] [c-07]
```

Ưu điểm là chỉ bổ sung một cửa sổ nhỏ quanh kết quả, có thể kiểm soát chính xác số chunk. Rủi ro là chunk lân cận không phải lúc nào cũng liên quan; nếu ranh giới tài liệu hoặc section không được tôn trọng, mở rộng có thể lấy nhầm sang mục khác.

### So sánh hai chiến lược

| Tiêu chí | Parent retrieval | Neighbor expansion |
|---|---|---|
| Đơn vị lấy thêm | Đoạn cha/section/page | Chunk liền trước hoặc sau |
| Ranh giới | Theo cấu trúc tài liệu | Theo thứ tự chunk hoặc offset |
| Tính ngữ nghĩa | Thường giữ được một mục hoàn chỉnh | Giữ ngữ cảnh cục bộ quanh vị trí match |
| Kích thước | Có thể lớn và không đồng đều | Dễ giới hạn theo số chunk hoặc token |
| Metadata cần có | `parent_id` và parent storage key | `document_id`, `chunk_index` hoặc offset |
| Rủi ro chính | Parent quá lớn, nhiều nội dung nhiễu | Mở rộng qua ranh giới section hoặc sang nội dung không liên quan |
| Phù hợp | Chính sách, quy trình, tài liệu chia section | Văn bản liên tục, đoạn giải thích, mã nguồn có thứ tự |

Có thể kết hợp cả hai: tìm child, lấy parent nhỏ nếu parent nằm trong ngân sách; nếu parent quá lớn thì lấy cửa sổ lân cận quanh child.

## 3. Thiết kế quan hệ parent-child khi ingest

Để lấy được đoạn cha, mỗi child cần một khóa liên kết ổn định. Parent có thể là section, mục, trang hoặc đoạn lớn; child là phần nhỏ hơn được embedding. Không nên tạo parent bằng cách ghép tùy ý nhiều chunk sau khi đã index vì có thể mất cấu trúc và vị trí gốc.

Metadata gợi ý cho child:

| Trường | Ý nghĩa |
|---|---|
| `source_id` | Nguồn dữ liệu hoặc corpus |
| `document_id` | ID tài liệu gốc |
| `document_version` | Phiên bản nội dung được index |
| `parent_id` | ID section/parent chứa child |
| `chunk_id` | ID duy nhất của child |
| `chunk_index` | Thứ tự child trong parent hoặc tài liệu |
| `start_offset` / `end_offset` | Vị trí trong văn bản chuẩn hóa |
| `section_path` | Đường dẫn heading, ví dụ `4 > Điều kiện hoàn tiền` |
| `language` | Ngôn ngữ nội dung |
| `tenant_id` / `classification` | Phạm vi và phân loại truy cập |
| `chunking_version` | Phiên bản chiến lược chia chunk |

Parent storage nên giữ:

- `parent_id` ổn định và duy nhất trong phạm vi source/document/version.
- Nội dung parent đã chuẩn hóa.
- Tiêu đề, đường dẫn section, trang và vị trí nguồn.
- `source_id`, `document_id`, `document_version`.
- Metadata phân quyền và trạng thái hiệu lực.
- Danh sách child ID hoặc cách truy vấn child theo parent.

Khóa parent có thể dùng namespace như:

```text
policy-store:refund-policy:v3:section-4
```

Không dùng riêng `section-4` nếu nhiều tài liệu có thể có mục số 4. Khi tài liệu thay đổi, version phải tham gia định danh hoặc quan hệ index phải được cập nhật đồng bộ để child không trỏ sang parent cũ.

## 4. Lưu parent ở đâu?

Có một số cách lưu parent tùy kích thước, yêu cầu truy cập và hạ tầng:

1. **Kho document hoặc object storage:** lưu parent text theo ID, có thể là database, document store hoặc object storage. Vector store chỉ giữ metadata `parent_id`.
2. **Một bảng lưu parent riêng:** bảng quan hệ chứa parent ID, nội dung, source, version và ACL; child vector lưu khóa ngoại logic.
3. **Một vector store riêng cho parent:** chỉ phù hợp nếu cần tìm kiếm parent trực tiếp; nếu parent chỉ được lấy theo ID sau khi child match, không nhất thiết phải embedding parent.
4. **Lưu parent text trong metadata child:** chỉ phù hợp với parent rất nhỏ và backend cho phép metadata đủ lớn; không nên dùng cho section dài vì metadata có thể tăng dung lượng và vượt giới hạn backend.

Thông thường, lưu parent trong một kho document riêng giúp tránh lặp lại toàn bộ parent text trên từng child vector. Nếu một parent có 20 child, sao chép parent text vào cả 20 metadata record sẽ làm tăng đáng kể dung lượng và chi phí đồng bộ.

Kho parent phải có quyền truy cập và vòng đời phù hợp với vector store. Nếu child vector còn tồn tại nhưng parent đã bị xóa hoặc không thể đọc, pipeline cần trả trạng thái rõ ràng và không tự ghép parent khác dựa trên tiêu đề gần giống.

## 5. Quy trình parent retrieval

Luồng xử lý parent retrieval gồm hai pha: ingest và query.

```mermaid
flowchart TD
    subgraph Ingest
        A[Tài liệu nguồn] --> B[Reader và chuẩn hóa]
        B --> C[Tách parent theo section]
        C --> D[Lưu parent theo parent_id]
        C --> E[Chia parent thành child chunk]
        E --> F[Gắn parent_id và metadata]
        F --> G[Embedding child]
        G --> H[(VectorStore child index)]
    end
    subgraph Query
        Q[Câu hỏi] --> R[Truy xuất child]
        H --> R
        R --> S[Kiểm tra score và quyền]
        S --> P[Lấy parent theo parent_id]
        D --> P
        P --> M[Deduplicate và kiểm tra token budget]
        M --> L[Chat Model tạo câu trả lời]
    end
```

Các bước quan trọng:

1. Tìm child chunk liên quan bằng vector search.
2. Lọc child theo `topK`, threshold và metadata filter.
3. Kiểm tra quyền truy cập của child và parent tương ứng.
4. Gom các child có cùng `parent_id` để tránh đọc parent lặp lại.
5. Lấy parent từ kho lưu trữ bằng khóa chính xác.
6. Kiểm tra version, trạng thái hiệu lực và ACL của parent.
7. Xếp hạng parent theo child evidence tốt nhất hoặc điểm tổng hợp đã định nghĩa.
8. Cắt hoặc chọn phần parent cần thiết để vừa ngân sách context.
9. Đưa parent content cùng provenance vào prompt.

Không nhất thiết phải lấy tất cả parent của mọi child trong topK. Nếu nhiều child thuộc cùng một parent, chỉ cần lấy parent một lần. Nếu parent quá lớn, có thể lấy đoạn con liên quan cộng thêm một số đoạn lân cận thay vì gửi toàn bộ section.

## 6. Quy trình neighboring-chunk expansion

Neighbor expansion cần thứ tự chunk ổn định. Sau khi tìm được child, hệ thống xác định chunk trước/sau trong cùng tài liệu, cùng version và cùng ranh giới section phù hợp.

Ví dụ, nếu truy xuất được chunk có `chunk_index = 12`, với cửa sổ trước một chunk và sau hai chunk, vùng lấy thêm là 11, 12, 13 và 14. Hệ thống cần kiểm tra chỉ số nằm trong cùng tài liệu/version và không vượt ranh giới section nếu chính sách yêu cầu.

```mermaid
flowchart TD
    A[Vector search trả child hits] --> B[Nhóm theo document/version]
    B --> C[Đọc chunk_index hoặc offset]
    C --> D[Tính cửa sổ lân cận]
    D --> E[Giới hạn theo section và quyền]
    E --> F[Lấy các chunk còn thiếu]
    F --> G[Sắp xếp theo vị trí nguồn]
    G --> H[Deduplicate và merge]
    H --> I[Kiểm tra token budget]
    I --> J[Context cho LLM]
```

Không nên chỉ cộng/trừ `chunk_index` mà không kiểm tra document ID, version và parent/section. Chunk số 12 của một tài liệu khác không phải hàng xóm của chunk số 12 đang truy xuất. Nếu index được tạo lại với cách chunking mới, index cũ và mới có thể dùng cùng chỉ số nhưng nội dung khác nhau; cần dùng `chunking_version` hoặc index version để tránh ghép sai.

### Chọn số chunk lân cận

Có thể bắt đầu bằng cửa sổ nhỏ như một chunk trước và một chunk sau, nhưng đây chỉ là điểm thử nghiệm. Số lượng phù hợp phụ thuộc độ dài chunk, loại tài liệu và cách câu hỏi sử dụng ngữ cảnh. Với một đoạn mã, có thể cần chữ ký method và phần khai báo class; với một chính sách, cần câu điều kiện và phần ngoại lệ; với bảng, cần header cùng các hàng liên quan.

Một chiến lược tốt là ưu tiên ranh giới ngữ nghĩa:

- Không mở rộng qua tài liệu khác.
- Hạn chế qua section khác nếu section là đơn vị chính sách độc lập.
- Với bảng, lấy header và các hàng liên quan.
- Với mã nguồn, lấy class/method chứa đoạn match và phần khai báo phụ thuộc cần thiết.
- Với văn xuôi, lấy các đoạn lân cận theo vị trí và dừng khi vượt token budget hoặc gặp ranh giới mục.

## 7. Ví dụ mô hình dữ liệu và truy xuất trong Spring AI

Spring AI `Document` có thể mang `parent_id`, `document_id`, `chunk_index` và metadata khác. `VectorStore` thực hiện tìm kiếm child; việc đọc parent và tìm chunk lân cận có thể đi qua repository hoặc service riêng của ứng dụng.

Ví dụ tạo child document:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document child = Document.builder()
    .id("policy-store:refund:v3:child-0012")
    .text("Sản phẩm đã kích hoạt không thuộc phạm vi hoàn tiền thông thường.")
    .metadata(Map.of(
        "source_id", "policy-store",
        "document_id", "refund-policy",
        "document_version", "v3",
        "parent_id", "policy-store:refund:v3:section-4",
        "chunk_index", 12,
        "section_path", "4 > Điều kiện hoàn tiền",
        "language", "vi",
        "tenant_id", "tenant-42",
        "classification", "internal"
    ))
    .build();
```

Các giá trị metadata phải được giữ đúng kiểu theo schema và khả năng filter của backend. Ví dụ dùng chuỗi cho version và số nguyên cho `chunk_index`; không trộn kiểu giữa các lần ingest.

Service truy xuất child có thể dùng `SearchRequest`:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(trustedFilterExpression)
    .build();

List<Document> childHits = childVectorStore.similaritySearch(request);
```

`trustedFilterExpression` phải được tạo từ security context đã xác thực và phù hợp filter grammar của backend. Sau đó, chuyển các child hit thành yêu cầu lấy parent:

```java
record ParentKey(
    String sourceId,
    String documentId,
    String documentVersion,
    String parentId
) {}

List<ParentDocument> loadParents(List<Document> childHits) {
    Set<ParentKey> keys = childHits.stream()
        .map(this::parentKeyOf)
        .collect(Collectors.toCollection(LinkedHashSet::new));

    return parentRepository.findAllByKeys(keys);
}
```

`ParentDocument`, `parentRepository` và `parentKeyOf` là kiểu/interface do ứng dụng định nghĩa, không phải API built-in của Spring AI. Việc tách chúng khỏi `VectorStore` giúp ứng dụng lưu parent trong database hoặc object storage tùy kiến trúc.

## 8. Ví dụ orchestration: child → parent → context

Đoạn mã dưới đây minh họa trách nhiệm của service điều phối. Các DTO và repository là abstraction ứng dụng tự định nghĩa; cần bổ sung xử lý lỗi, authorization và token budget phù hợp với môi trường thật.

```java
import java.util.*;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class ParentContextRetriever {

    private final VectorStore childVectorStore;
    private final ParentRepository parentRepository;
    private final ParentAuthorization authorization;
    private final ContextAssembler contextAssembler;

    ParentContextRetriever(
            VectorStore childVectorStore,
            ParentRepository parentRepository,
            ParentAuthorization authorization,
            ContextAssembler contextAssembler) {
        this.childVectorStore = childVectorStore;
        this.parentRepository = parentRepository;
        this.authorization = authorization;
        this.contextAssembler = contextAssembler;
    }

    List<ContextDocument> retrieve(
            String question,
            Principal principal,
            String trustedFilterExpression) {

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .filterExpression(trustedFilterExpression)
            .build();

        List<Document> childHits = childVectorStore.similaritySearch(request);

        List<ParentKey> parentKeys = childHits.stream()
            .map(this::toParentKey)
            .distinct()
            .toList();

        List<ParentDocument> parents = parentRepository.findAllByKeys(parentKeys);

        List<ParentDocument> allowed = parents.stream()
            .filter(parent -> authorization.canRead(principal, parent))
            .toList();

        return contextAssembler.selectRelevantWindows(childHits, allowed);
    }

    private ParentKey toParentKey(Document child) {
        Map<String, Object> metadata = child.getMetadata();
        return new ParentKey(
            (String) metadata.get("source_id"),
            (String) metadata.get("document_id"),
            (String) metadata.get("document_version"),
            (String) metadata.get("parent_id")
        );
    }
}
```

Đây là skeleton minh họa chứ không phải một class có sẵn trong Spring AI. `Principal`, `ParentRepository`, `ParentAuthorization`, `ContextAssembler`, `ContextDocument` và `ParentDocument` do ứng dụng định nghĩa. Trong triển khai thật, cần kiểm tra kiểu metadata thay vì ép kiểu không an toàn; xử lý trường thiếu; bảo đảm repository chỉ trả đúng version; kiểm tra quyền trước khi nội dung parent được đưa vào memory hoặc prompt; và giữ provenance của child hit dẫn đến parent.

Nếu dùng `QuestionAnswerAdvisor` hoặc một advisor retrieval có sẵn, hãy xác minh phiên bản Spring AI có hỗ trợ đúng chiến lược parent/neighbor mà ứng dụng cần hay không. Khi cần kiểm soát chính xác cách mở rộng context, có thể thực hiện bước retrieval và expansion trong service riêng rồi truyền các `Document` đã được xác minh cho tầng generation.

## 9. Neighbor expansion với offset và section boundary

Chỉ số chunk hữu ích khi mọi chunk được tạo theo cùng một lần ingest. Offset văn bản có thể chính xác hơn nếu parser giữ được vị trí gốc. Một bản ghi child có thể lưu:

```text
source_id       = policy-store
document_id     = refund-policy
document_version= v3
parent_id       = section-4
chunk_index     = 12
start_offset    = 4810
end_offset      = 5290
section_path    = 4 > Điều kiện hoàn tiền
```

Nếu child có khoảng `[4810, 5290)`, ứng dụng có thể lấy các chunk cùng section có offset gần đó. Khi merge, sắp xếp theo `start_offset` để khôi phục thứ tự đọc. Không dùng offset của văn bản đã chuẩn hóa để truy xuất trực tiếp vào file gốc nếu chưa có bản đồ chuyển đổi giữa offset chuẩn hóa và vị trí nguồn.

Một chính sách neighbor có thể gồm:

- Số chunk tối đa lấy trước và sau.
- Khoảng token hoặc ký tự tối đa mở rộng.
- Có cho phép vượt qua paragraph/section boundary không.
- Quy tắc xử lý heading, bảng, danh sách và code block.
- Điều kiện dừng khi đã đủ token hoặc gặp nguồn/version khác.

Khi nhiều child hit gần nhau, hợp nhất cửa sổ trước khi đọc nội dung để tránh lấy cùng chunk lân cận nhiều lần. Ví dụ, hit ở chunk 12 và 13 với cửa sổ ±1 có thể được gộp thành vùng 11–14 thay vì tạo hai cửa sổ 11–13 và 12–14 rồi đưa cả hai vào prompt.

## 10. Giới hạn kích thước parent và context budget

Parent retrieval có thể trả về nhiều văn bản hơn child retrieval. Nếu parent là một chương dài hàng chục trang, việc đưa nguyên parent vào prompt sẽ vượt context window hoặc làm tăng chi phí đáng kể.

Một cách kiểm soát:

1. Giữ score và vị trí của child hit để biết phần nào thực sự liên quan.
2. Lấy parent nhưng chỉ chọn section con hoặc cửa sổ quanh child.
3. Nếu parent nhỏ, có thể dùng toàn bộ parent.
4. Nếu parent lớn, chọn các đoạn chứa child hit và thêm neighbor theo token budget.
5. Khử trùng lặp các cửa sổ giao nhau.
6. Đo tổng token bằng tokenizer của chat model trước khi dựng prompt.

Ngân sách có thể biểu diễn:

\[
T_{context} = T_{parent/windows} + T_{system} + T_{query} + T_{history} + T_{metadata} + T_{answer}
\]

Phần `T_parent/windows` phải nằm trong ngân sách còn lại sau khi dành chỗ cho system prompt, query, lịch sử, metadata nguồn và câu trả lời. Đếm token bằng tokenizer của chat model; token count lúc ingest theo embedding model không thể dùng thay thế.

Nếu phải cắt context, ưu tiên giữ nguyên đoạn có child hit và các câu điều kiện/ngoại lệ liền kề. Không cắt bỏ heading, bảng header hoặc phần phủ định khiến nội dung thay đổi ý nghĩa. Nếu không thể giữ đủ bằng chứng, có thể thực hiện retrieval bổ sung có mục tiêu hoặc thông báo rằng chưa đủ ngữ cảnh.

## 11. Xếp hạng parent hoặc context đã mở rộng

Sau khi lấy parent hoặc neighbor, không nên mặc định mọi phần mở rộng có độ liên quan bằng child hit. Child là đoạn được vector search chọn; các đoạn lân cận chỉ được thêm vì quan hệ vị trí.

Một số cách xếp hạng:

- **Điểm child tốt nhất:** parent được xếp theo score cao nhất của child hit bên trong.
- **Điểm tổng hợp:** dùng max, trung bình có trọng số hoặc RRF trên các child hit, nhưng phải hiệu chỉnh theo dữ liệu.
- **Reranking parent:** gửi query và parent/window tới reranker để đánh giá lại mức liên quan.
- **Giữ thứ tự tài liệu sau chọn:** trong cùng parent, sắp xếp các đoạn theo vị trí nguồn thay vì score để khôi phục mạch đọc.

Không gán raw similarity score của child cho toàn bộ parent như thể parent đã được embedding và đánh giá trực tiếp. Nếu cần score parent, phải ghi rõ đó là score suy ra từ child hoặc score reranker. Khi parent chứa nhiều nội dung không liên quan, reranker hoặc bộ chọn cửa sổ có thể giúp giữ lại phần phù hợp.

## 12. Bảo mật và provenance khi mở rộng context

Việc lấy parent hoặc neighbor có thể mở rộng phạm vi dữ liệu vượt khỏi chunk đã được truy xuất. Vì vậy, phải áp dụng quyền trên cả nội dung mở rộng.

Các nguyên tắc:

- Child hit phải được truy xuất trong phạm vi tenant và ACL đã xác thực.
- Parent được lấy theo khóa chính xác gồm source, document, version và parent ID.
- Kiểm tra quyền đọc parent, không suy ra quyền từ việc child đã được tìm thấy.
- Neighbor phải cùng document/version và cùng phạm vi ACL; không mở rộng sang tài liệu khác chỉ vì index liền kề.
- Tài liệu bị thu hồi hoặc hết hiệu lực phải bị loại trước khi generation.
- Citation cần trỏ về nguồn gốc và vị trí thực, không chỉ về ID của chunk tổng hợp.
- Cache phải phân vùng theo tenant, quyền và phiên bản; kiểm tra lại ACL khi dùng cache nếu quyền có thể thay đổi.

Nếu parent chứa nhiều section có classification khác nhau, một child được phép đọc không có nghĩa toàn bộ parent đều được phép đọc. Cần tách parent theo ranh giới quyền hoặc lọc từng đoạn trước khi dựng context. Khi không thể xác minh quyền của phần mở rộng, không đưa phần đó vào prompt.

## 13. Dẫn nguồn sau khi lấy parent hoặc neighbor

Khi câu trả lời dùng parent hoặc cửa sổ lân cận, citation nên chỉ ra tài liệu gốc và vị trí chứa bằng chứng. Không nên dẫn chung chung “parent section” mà thiếu trang hoặc heading nếu tài liệu có vị trí cụ thể.

Metadata citation gợi ý:

| Trường | Ví dụ |
|---|---|
| `source_id` | `policy-store` |
| `document_id` | `refund-policy` |
| `document_version` | `v3` |
| `section_path` | `4 > Điều kiện hoàn tiền` |
| `page_number` | `12` |
| `start_offset` / `end_offset` | `4810` / `5290` |
| `retrieved_child_ids` | `child-0012`, `child-0013` |
| `expansion_method` | `parent` hoặc `neighbor-window` |

Giữ danh sách child hit đã dẫn đến parent/window để có thể giải thích vì sao phần ngữ cảnh được chọn. Nếu một parent được dùng cho nhiều câu trả lời, vẫn cần xác định đoạn nào hỗ trợ nhận định nào. LLM có thể đề xuất citation marker, nhưng ứng dụng phải ánh xạ marker tới evidence hợp lệ và xác minh nguồn trước khi trả.

## 14. Đánh giá hiệu quả của parent retrieval và neighbor expansion

Hai chiến lược có thể cải thiện độ đầy đủ ngữ cảnh, nhưng cũng làm tăng số token. Cần đánh giá trên cùng một tập câu hỏi và so sánh với baseline chỉ dùng child chunk.

Các cấu hình nên thử:

1. Child-only: chỉ dùng các chunk được truy xuất.
2. Parent: lấy parent tương ứng với các child hit.
3. Neighbor ±1: lấy một chunk trước và sau.
4. Neighbor ±2: lấy cửa sổ rộng hơn.
5. Hybrid: parent nhỏ, parent lớn thì lấy cửa sổ quanh child.

Chỉ số cần theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Recall@k của child | Khả năng tìm được child chứa bằng chứng |
| Context completeness | Context có giữ đủ điều kiện, ngoại lệ và tham chiếu không? |
| Answer faithfulness | Câu trả lời có được hỗ trợ bởi context mở rộng không? |
| Citation accuracy | Citation có trỏ đúng tài liệu và vị trí nguồn không? |
| Context token count | Số token tăng thêm sau expansion |
| Duplicate ratio | Tỷ lệ nội dung bị lặp do các cửa sổ giao nhau |
| Noise ratio | Phần mở rộng không liên quan chiếm bao nhiêu context |
| Latency | Thời gian đọc parent/neighbor và dựng context |
| Cost per answer | Chi phí embedding, storage và generation liên quan |

Tập đánh giá nên có câu hỏi cần câu trước/sau, điều kiện và ngoại lệ, bảng có header, danh sách nhiều bước, mã nguồn cần chữ ký method và câu hỏi chỉ cần một đoạn. Nếu parent retrieval chỉ tăng token mà không cải thiện faithfulness hoặc citation accuracy, cần giảm parent size hoặc chuyển sang neighbor window có chọn lọc.

## 15. Những lỗi thường gặp

- **Parent quá lớn:** đưa cả chương vào prompt dù chỉ một đoạn nhỏ liên quan.
- **Parent ID không ổn định:** child trỏ nhầm parent sau khi tài liệu được ingest lại.
- **Không version hóa quan hệ:** child của bản mới ghép với parent bản cũ.
- **Neighbor vượt ranh giới:** lấy sang section, tài liệu hoặc tenant khác.
- **Dùng chunk index mà không kiểm tra document/version:** ghép nhầm chunk cùng số thứ tự.
- **Không deduplicate cửa sổ giao nhau:** cùng nội dung xuất hiện nhiều lần trong context.
- **Gán score child cho parent:** tạo cảm giác parent đã được đánh giá trực tiếp dù chỉ child match.
- **Mở rộng mà không kiểm tra ACL:** phần parent hoặc neighbor có thể chứa dữ liệu bị hạn chế.
- **Mất vị trí nguồn:** không thể dẫn citation chính xác sau khi merge.
- **Không đo token sau expansion:** prompt có thể vượt context window hoặc tăng chi phí ngoài dự kiến.

## 16. Quy trình triển khai trong Spring AI RAG

Khi áp dụng parent retrieval hoặc neighbor expansion, hãy thực hiện theo trình tự:

1. Chọn đơn vị parent có ý nghĩa như section, page hoặc nhóm đoạn; xác định ranh giới quyền và version.
2. Tạo parent ID ổn định, lưu parent text cùng provenance trong kho có thể đọc theo ID.
3. Chia parent thành child chunk theo giới hạn embedding model; gắn `parent_id`, `chunk_index`, offset và metadata nguồn.
4. Lưu child vào `VectorStore` và xác nhận quan hệ child-parent không bị mất.
5. Truy xuất child bằng `SearchRequest`, áp dụng threshold và filter được tạo từ security context.
6. Kiểm tra quyền và trạng thái của child; gom các parent key duy nhất.
7. Lấy parent hoặc neighbor cùng document/version, không mở rộng qua ranh giới không hợp lệ.
8. Kiểm tra ACL và provenance cho toàn bộ phần mở rộng.
9. Deduplicate, hợp nhất cửa sổ giao nhau và sắp xếp theo vị trí nguồn.
10. Xếp hạng parent/window dựa trên child evidence hoặc reranker; giữ riêng raw score và score suy ra.
11. Giới hạn token bằng tokenizer của chat model, giữ các điều kiện và ngoại lệ quan trọng.
12. Tạo context và citation từ evidence đã xác minh; đo chất lượng, latency và chi phí so với child-only baseline.

Parent retrieval và neighbor expansion giúp giải quyết điểm yếu cố hữu của chunk nhỏ: độ chính xác tìm kiếm có thể cao nhưng ngữ cảnh đưa vào mô hình chưa đầy đủ. Thiết kế hiệu quả cần giữ quan hệ parent-child, vị trí, phiên bản và quyền truy cập; chỉ mở rộng đủ phần cần thiết; đồng thời đánh giá xem lượng context tăng thêm có cải thiện câu trả lời và dẫn nguồn hay không.

## 17. Tự kiểm tra

1. Parent retrieval khác neighbor expansion ở đơn vị nội dung được lấy thêm như thế nào?
2. Vì sao mỗi child cần giữ `parent_id`, document version và vị trí nguồn?
3. Khi hai child hit có cửa sổ lân cận giao nhau, nên xử lý thế nào trước khi dựng prompt?
4. Vì sao không thể mặc định parent có cùng score với child đã được vector search tìm thấy?
5. Những quyền nào cần được kiểm tra lại khi mở rộng từ child sang parent hoặc neighbor?
6. Khi parent quá lớn, có thể chọn context theo cách nào để giữ ngữ nghĩa và giới hạn token?
7. Những chỉ số nào giúp xác định parent/neighbor expansion có cải thiện chất lượng thực sự hay chỉ làm tăng chi phí?
