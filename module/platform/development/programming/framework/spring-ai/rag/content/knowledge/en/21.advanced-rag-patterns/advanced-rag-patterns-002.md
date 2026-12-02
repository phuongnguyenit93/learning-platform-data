# Chiến lược parent-child và khôi phục đoạn bằng chứng chi tiết

Trong ứng dụng Retrieval-Augmented Generation (RAG), một đoạn văn nhỏ thường giúp tìm kiếm chính xác hơn vì embedding tập trung vào một ý. Tuy nhiên, nếu chỉ đưa đúng đoạn nhỏ đó vào mô hình sinh, nó có thể thiếu tiêu đề, định nghĩa, điều kiện hoặc ngoại lệ nằm ở phần lân cận. Ngược lại, nếu lập chỉ mục cả tài liệu dài như một đơn vị, kết quả tìm kiếm có thể quá rộng và khó xác định đoạn nào thực sự trả lời câu hỏi.

Chiến lược **parent-child** giải quyết hai nhu cầu này bằng cách lưu tài liệu ở hai mức. Hệ thống chia một đơn vị nội dung lớn hơn (parent) thành các đoạn nhỏ (child), lập chỉ mục child để retrieval tìm đúng bằng chứng, rồi dùng định danh liên kết để khôi phục parent hoặc một cửa sổ ngữ cảnh quanh child đã khớp. Mô hình nhận đủ ngữ cảnh để hiểu đoạn bằng chứng, trong khi ứng dụng vẫn giữ được vị trí chính xác để dẫn nguồn.

Trong module `SPRING_AI_RAG`, cách tổ chức này hỗ trợ các bước nạp tài liệu, chunking, embedding, vector store, retrieval và generation. Thiết kế tốt cần xác định rõ parent là gì, child được chia ra sao, lưu ở đâu, khôi phục bao nhiêu ngữ cảnh, và citation phải trỏ về đoạn bằng chứng nào.

## Vì sao cần hai cấp tài liệu?

Một tài liệu có thể chứa nhiều cấp cấu trúc: file, chương, mục, tiểu mục, đoạn văn, bảng và câu. Kích thước phù hợp cho retrieval thường nhỏ hơn kích thước phù hợp để con người hoặc mô hình hiểu trọn một chủ đề.

Ví dụ, một mục trong tài liệu vận hành có thể gồm:

- Tiêu đề: “Xử lý lỗi xác thực dịch vụ”.
- Điều kiện áp dụng: chỉ dành cho dịch vụ chạy trong production.
- Các bước xử lý: kiểm tra token, issuer và thời gian hết hạn.
- Ngoại lệ: luồng batch dùng một cơ chế xác thực riêng.
- Cách xác minh: log và mã kết quả cần đối chiếu.

Nếu mỗi child chỉ chứa một hoặc hai bước xử lý, retrieval có thể tìm đúng đoạn hướng dẫn. Nhưng nếu chỉ đưa child vào prompt, mô hình có thể không biết bước đó áp dụng cho production hay cho batch. Parent cung cấp tiêu đề và điều kiện chung để diễn giải child đúng phạm vi.

| Cấp | Vai trò | Kích thước thường hướng tới |
|---|---|---|
| Parent | Đơn vị ngữ cảnh có ý nghĩa: mục, tiểu mục, phần của tài liệu hoặc bản ghi lớn | Lớn hơn child; đủ chứa định nghĩa, điều kiện và quan hệ cần thiết |
| Child | Đơn vị tìm kiếm và định vị bằng chứng | Nhỏ, tập trung vào một ý hoặc một đoạn có thể truy xuất riêng |

Không có kích thước parent/child cố định cho mọi nguồn. Một bảng có thể cần giữ nguyên toàn bộ bảng làm parent, trong khi từng hàng hoặc nhóm hàng là child. Một quy trình nhiều bước có thể cần parent là toàn bộ quy trình, còn child là từng bước. Cấu trúc nguồn và loại câu hỏi quyết định ranh giới phù hợp.

## Mô hình parent-child trong RAG

Parent-child thường có bốn thành phần:

1. **Parent store:** lưu nội dung đầy đủ của đơn vị lớn, ID ổn định và metadata nguồn.
2. **Child chunks:** các đoạn nhỏ được tạo từ parent, mỗi đoạn có ID riêng.
3. **Vector index:** lưu embedding và metadata cần thiết của child để tìm kiếm.
4. **Expansion/recovery step:** nhận child hit, lấy parent hoặc các child lân cận rồi tạo context cho mô hình sinh.

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    S["Tài liệu nguồn"] --> P["Tách parent theo cấu trúc"]
    P --> PS["Lưu parent vào Parent Store"]
    P --> C["Chia parent thành child chunks"]
    C --> M["Gắn parentId, vị trí và provenance"]
    M --> E["Embedding child"]
    E --> V["Vector index"]
    Q["Câu hỏi"] --> R["Retrieve child candidates"]
    V --> R
    R --> H["Child hits"]
    H --> X["Khôi phục parent / cửa sổ lân cận"]
    PS --> X
    X --> B["Dựng context có giới hạn token"]
    B --> G["ChatModel"]
    G --> A["Câu trả lời + citation"]
~~~

Vector index chủ yếu phục vụ tìm child. Parent store có thể là cơ sở dữ liệu quan hệ, document database, object storage hoặc một kho lưu trữ phù hợp. Không nhất thiết phải dùng cùng một hệ thống cho hai loại dữ liệu. Nếu backend vector store hỗ trợ lưu cả parent và child, vẫn nên giữ hợp đồng định danh và cách truy xuất parent rõ ràng.

## Chọn ranh giới parent và child

### Parent nên là đơn vị ngữ cảnh có nghĩa

Parent không nhất thiết là toàn bộ file. Một file dài hàng trăm trang thường quá lớn để đưa nguyên vẹn vào context. Parent có thể là:

- Một mục hoặc tiểu mục có tiêu đề và các đoạn giải thích.
- Một quy trình gồm điều kiện, bước thực hiện và cách xác minh.
- Một bản ghi nghiệp vụ có nhiều trường liên quan.
- Một nhóm hàng trong bảng có chung tiêu đề cột.
- Một đoạn mã cùng phần mô tả API và điều kiện sử dụng.

Parent cần đủ thông tin để giải thích child nhưng không nên gom nhiều chủ đề không liên quan. Nếu parent quá lớn, bước khôi phục sẽ đưa nhiều nội dung nhiễu vào prompt và có thể vượt ngân sách token.

### Child nên là đơn vị bằng chứng độc lập

Child cần nhỏ đủ để retrieval định vị một ý cụ thể. Khi chia child, ưu tiên ranh giới tự nhiên như tiêu đề, đoạn văn, câu, hàng bảng hoặc khối mã. Chia theo số token là cách kiểm soát kích thước, nhưng không nên cắt mất quan hệ giữa điều kiện và kết quả.

Ví dụ:

| Parent | Child | Metadata định vị |
|---|---|---|
| Mục “Xử lý lỗi xác thực dịch vụ” | Điều kiện áp dụng production | `parentId`, `childIndex=0`, `section` |
| Cùng parent | Kiểm tra issuer và thời hạn token | `parentId`, `childIndex=1`, `section` |
| Cùng parent | Ngoại lệ cho luồng batch | `parentId`, `childIndex=2`, `section` |
| Cùng parent | Log và mã kết quả xác minh | `parentId`, `childIndex=3`, `section` |

Mỗi child nên giữ một phần overlap có chủ đích khi ý nghĩa nằm ở ranh giới giữa hai đoạn. Overlap quá lớn tạo nhiều child gần như trùng nhau; overlap quá nhỏ có thể làm mất câu điều kiện. Cần đánh giá theo câu hỏi thực tế thay vì áp dụng một tỷ lệ cứng.

### Parent-child không đồng nghĩa với chunk lớn và chunk nhỏ bất kỳ

Liên kết cha-con phải có ý nghĩa và có thể truy nguyên. Nếu chia một file thành các đoạn có kích thước ngẫu nhiên rồi gán chung một `parentId`, parent có thể không chứa đúng ngữ cảnh liên quan. Cần bảo toàn cấu trúc nguồn và xác định quan hệ:

- Parent nào chứa child này?
- Child nằm ở trang, mục, hàng bảng hoặc khoảng ký tự nào?
- Child thuộc phiên bản nào của parent?
- Child có phải bản trích nguyên văn, bản chuẩn hóa hay bản tóm tắt?
- Khi parent thay đổi, child nào phải được tạo lại?

## Định danh và metadata cần thiết

Một thiết kế ổn định nên phân biệt ID của nguồn, parent và child:

| Trường | Ý nghĩa |
|---|---|
| `sourceId` | Định danh tài liệu hoặc bản ghi gốc |
| `sourceVersion` | Phiên bản, revision hoặc content hash của nguồn |
| `parentId` | Định danh đơn vị ngữ cảnh lớn |
| `childId` | Định danh chunk dùng cho retrieval |
| `parentIndex` | Thứ tự parent trong nguồn nếu cần |
| `childIndex` | Thứ tự child trong parent |
| `page` / `section` | Vị trí có thể hiển thị trong citation |
| `startOffset` / `endOffset` | Vị trí child trong nội dung parent đã chuẩn hóa |
| `tenantId` / ACL | Phạm vi được phép đọc |
| `chunkingVersion` | Phiên bản quy tắc chia child |

`parentId` phải duy nhất trong phạm vi nguồn và phiên bản phù hợp. Một lựa chọn là tạo ID từ `sourceId`, `sourceVersion` và đường dẫn cấu trúc của parent. `childId` có thể kết hợp `parentId`, `childIndex` và hash nội dung. Không nên chỉ dùng `childIndex` làm ID vì khi tài liệu được chỉnh sửa, vị trí các chunk có thể thay đổi.

Metadata của child cần sao chép những trường provenance và quyền truy cập từ parent. Khi retrieval trả về child, ứng dụng phải có đủ dữ liệu để kiểm tra quyền và tìm đúng parent. Nếu thiếu `parentId`, child hit không thể được mở rộng đáng tin cậy.

## Nạp parent và child vào các kho phù hợp

Trong Spring AI, `Document` là abstraction thuận tiện để biểu diễn văn bản và metadata. `VectorStore` nhận các Document child để tạo embedding và lập chỉ mục. Parent có thể được lưu bằng repository do ứng dụng quản lý, vì nội dung parent thường cần được truy xuất theo ID chứ không nhất thiết cần vector search.

Một mô hình trung gian có thể là:

~~~java
import java.util.List;
import java.util.Map;

public record ParentRecord(
        String parentId,
        String sourceId,
        String sourceVersion,
        String title,
        String text,
        Map<String, Object> metadata,
        List<String> childIds
) {}

public interface ParentDocumentStore {
    void save(ParentRecord parent);
    ParentRecord findById(String parentId);
    void deleteBySourceAndVersion(String sourceId, String sourceVersion);
}
~~~

`ParentDocumentStore` là interface do ứng dụng định nghĩa, không phải tên một abstraction bắt buộc của Spring AI. Có thể triển khai bằng JDBC, JPA, MongoDB hoặc object storage tùy yêu cầu. Nên lưu parent trước hoặc trong cùng quy trình giao dịch logic với child để tránh vector index có child trỏ tới parent chưa tồn tại.

Ví dụ tạo child Document:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document toChildDocument(
        String childId,
        String childText,
        ParentRecord parent,
        int childIndex,
        int startOffset,
        int endOffset) {

    Map<String, Object> metadata =
            new LinkedHashMap<>(parent.metadata());

    metadata.put("sourceId", parent.sourceId());
    metadata.put("sourceVersion", parent.sourceVersion());
    metadata.put("parentId", parent.parentId());
    metadata.put("childIndex", childIndex);
    metadata.put("startOffset", startOffset);
    metadata.put("endOffset", endOffset);
    metadata.put("chunkType", "child");

    return new Document(childId, childText, metadata);
}
~~~

Sau khi tạo danh sách child:

~~~java
parentDocumentStore.save(parentRecord);
vectorStore.add(childDocuments);
~~~

Đây là luồng minh họa; `vectorStore` và `parentDocumentStore` là dependency do ứng dụng cấu hình. `VectorStore.add(List<Document>)` là thao tác nạp thường dùng của Spring AI. Với dữ liệu lớn, nên nạp theo batch và ghi trạng thái job để có thể đối soát khi một bước thất bại.

### Tránh trạng thái nạp dở

Nếu parent đã lưu nhưng child chưa được ghi vào vector store, parent chưa thể được tìm thấy qua retrieval. Nếu child đã ghi nhưng parent chưa lưu, bước recovery sẽ thất bại. Vì parent store và vector database thường không cùng một transaction, cần có chiến lược nhất quán:

1. Tạo một phiên bản ingestion mới.
2. Ghi parent và child vào vùng index mới hoặc trạng thái chưa active.
3. Kiểm tra số lượng child, liên kết `parentId` và metadata.
4. Chỉ chuyển phiên bản sang active khi mọi phần đã sẵn sàng.
5. Dọn phiên bản cũ sau khi xác nhận chuyển đổi thành công.

Nếu không thể dùng index phiên bản mới, hãy ghi trạng thái job và hỗ trợ retry idempotent. Một child không có parent hợp lệ phải bị loại khỏi kết quả hoặc đưa vào hàng chờ sửa dữ liệu, không được âm thầm chuyển vào prompt.

## Retrieval: tìm child trước, khôi phục ngữ cảnh sau

Luồng truy xuất điển hình:

1. Nhận câu hỏi và áp dụng danh tính, tenant, ACL.
2. Tìm một candidate pool child trong vector store.
3. Lọc các child ngoài quyền, sai phiên bản hoặc hết hiệu lực.
4. Xếp hạng và loại trùng child theo ID.
5. Nhóm các child hit theo `parentId`.
6. Lấy parent tương ứng hoặc tải các child lân cận.
7. Chọn cửa sổ ngữ cảnh vừa đủ quanh bằng chứng.
8. Dựng context có source ID và vị trí citation.

~~~mermaid
flowchart TD
    Q["Query + identity"] --> V["VectorStore search child"]
    V --> H["Child hits"]
    H --> F["Filter ACL / version / status"]
    F --> D["Deduplicate and rank"]
    D --> G["Group by parentId"]
    G --> L["Load parent or sibling chunks"]
    L --> W["Expand evidence window"]
    W --> T["Token budget + citation anchors"]
    T --> M["ChatModel"]
~~~

Điểm quan trọng là child hit xác định **vị trí bằng chứng**, còn parent hoặc sibling chunks cung cấp **ngữ cảnh diễn giải**. Hai vai trò này không nên bị đánh đồng. Nếu citation chỉ trỏ tới parent dài, người đọc khó biết đoạn nào chứng minh claim; nếu chỉ trỏ child mà không cung cấp parent context, mô hình có thể hiểu thiếu điều kiện.

## Khôi phục parent đầy đủ hay mở rộng cửa sổ?

Có ba chiến lược phổ biến:

| Chiến lược | Cách làm | Ưu điểm | Giới hạn |
|---|---|---|---|
| Full parent | Lấy toàn bộ nội dung parent khi một child khớp | Giữ đủ định nghĩa và điều kiện trong parent | Parent lớn có thể tiêu tốn context và thêm nội dung nhiễu |
| Sibling window | Lấy child khớp cùng một số child trước/sau nó | Kiểm soát kích thước, giữ trình tự đoạn | Có thể bỏ sót ngữ cảnh nằm xa hơn trong parent |
| Offset window | Dùng start/end offset để lấy vùng quanh child trong parent | Có thể khôi phục chính xác vùng văn bản theo giới hạn | Cần offset ổn định và xử lý ranh giới câu/đoạn |

### Full parent

Phù hợp khi parent là một mục nhỏ, có cấu trúc chặt chẽ và bản thân nó là đơn vị tri thức cần thiết. Ví dụ một quy tắc gồm điều kiện, hành động và ngoại lệ nằm trong cùng một mục ngắn. Nếu parent là cả chương dài, full-parent recovery thường không hiệu quả.

### Sibling window

Phù hợp khi các child được chia theo thứ tự tuyến tính. Nếu child thứ 4 được tìm thấy, hệ thống có thể lấy child 3, 4 và 5. Số lượng lân cận cần được hiệu chỉnh; với tài liệu có tiêu đề hoặc bảng, phải giữ cả cấu trúc và header cần thiết.

### Offset window

Phù hợp khi cần khôi phục một đoạn liền mạch quanh child. Lưu `startOffset` và `endOffset` tính trên chính nội dung parent đã chuẩn hóa. Khi retrieval tìm child, có thể mở rộng khoảng này về trước và sau rồi điều chỉnh tới ranh giới câu hoặc đoạn.

Ví dụ khung xử lý:

~~~java
public record TextWindow(int start, int end, String text) {}

public TextWindow expandAround(
        String parentText,
        int childStart,
        int childEnd,
        int margin) {

    int start = Math.max(0, childStart - margin);
    int end = Math.min(parentText.length(), childEnd + margin);

    // Trong ứng dụng thật, điều chỉnh start/end tới ranh giới câu,
    // đoạn hoặc cấu trúc phù hợp trước khi tạo context.
    return new TextWindow(start, end, parentText.substring(start, end));
}
~~~

`margin` trong ví dụ là số ký tự, chỉ phù hợp làm minh họa. Hệ thống thực tế nên giới hạn theo token, giữ ranh giới câu/đoạn và kiểm tra encoding. Offset phải được tính trên cùng phiên bản văn bản đã chuẩn hóa; nếu parser hoặc chuẩn hóa thay đổi, offset cũ có thể trỏ sai vị trí. Với PDF, bảng hoặc nội dung nhiều trang, nên lưu thêm page/section để citation không phụ thuộc duy nhất vào offset chuỗi.

## Ví dụ khôi phục bằng chứng từ child hit

Giả sử vector store trả về các child `C-17` và `C-18`, cùng thuộc parent `P-04`. Một child nói về điều kiện bật MFA, child còn lại mô tả ngoại lệ tài khoản dịch vụ. Thay vì gửi hai đoạn tách biệt mà không có tiêu đề, ứng dụng lấy parent để khôi phục tiêu đề và phần liên quan.

Một DTO cho kết quả đã mở rộng:

~~~java
import java.util.List;

public record EvidenceContext(
        String parentId,
        String parentTitle,
        String expandedText,
        List<String> matchedChildIds,
        List<String> citationAnchors,
        String sourceId,
        String sourceVersion
) {}
~~~

Service có thể nhóm child hits, tải parent và tạo context:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;

public class ParentChildContextService {

    private final ParentDocumentStore parentStore;

    public ParentChildContextService(ParentDocumentStore parentStore) {
        this.parentStore = parentStore;
    }

    public List<EvidenceContext> expand(List<Document> childHits) {
        Map<String, List<Document>> byParent = childHits.stream()
                .collect(Collectors.groupingBy(
                        doc -> String.valueOf(
                                doc.getMetadata().get("parentId")),
                        LinkedHashMap::new,
                        Collectors.toList()));

        return byParent.entrySet().stream()
                .map(entry -> toEvidenceContext(
                        entry.getKey(), entry.getValue()))
                .toList();
    }

    private EvidenceContext toEvidenceContext(
            String parentId,
            List<Document> hits) {

        ParentRecord parent = parentStore.findById(parentId);
        if (parent == null) {
            throw new IllegalStateException(
                    "Parent document is missing: " + parentId);
        }

        List<String> childIds = hits.stream()
                .map(Document::getId)
                .distinct()
                .toList();

        // Minh họa full-parent recovery; ứng dụng có thể thay bằng
        // sibling window hoặc offset window để giới hạn context.
        List<String> anchors = hits.stream()
                .map(doc -> String.valueOf(
                        doc.getMetadata().get("section")))
                .distinct()
                .toList();

        return new EvidenceContext(
                parent.parentId(),
                parent.title(),
                parent.text(),
                childIds,
                anchors,
                parent.sourceId(),
                parent.sourceVersion());
    }
}
~~~

Đây là ví dụ minh họa cấu trúc service. Cần bổ sung kiểm tra `parentId` thiếu/null, xác thực quyền truy cập trước khi gọi parent store, xử lý parent không còn hiệu lực và giới hạn kích thước `expandedText`. Trong production, không nên mặc định gửi toàn bộ parent như ví dụ nếu parent có thể dài; hãy áp dụng sibling hoặc offset window và token budget.

### Không để một parent chiếm toàn bộ context

Nếu top K child hits đều thuộc cùng một parent, grouping có thể làm context chỉ còn một parent. Điều này có thể hợp lý khi câu hỏi hỏi sâu về một quy trình, nhưng không phù hợp với câu hỏi yêu cầu so sánh nhiều nguồn hoặc nhiều khía cạnh. Có thể:

- Giới hạn số child hits từ cùng parent trong candidate pool.
- Giữ nhiều parent có relevance cao khi câu hỏi cần so sánh.
- Gộp các child hits gần nhau thành một cửa sổ để tránh lặp nội dung.
- Áp dụng relevance/diversity selection sau khi tạo candidate contexts.
- Giữ riêng các child anchors để biết phần nào thực sự khớp truy vấn.

Không nên ép số parent bằng nhau. Nguồn chính thức hoặc parent có bằng chứng trực tiếp có thể xứng đáng chiếm nhiều context hơn nguồn phụ.

## Citation phải trỏ về child evidence

Một lỗi phổ biến là khi đã khôi phục parent, ứng dụng chỉ giữ parent ID và bỏ child ID. Khi đó, citation có thể dẫn tới một mục dài mà không chỉ ra đoạn hỗ trợ claim. Hãy giữ đồng thời:

- Parent ID để lấy ngữ cảnh rộng.
- Child ID để định vị đoạn khớp retrieval.
- Source ID, phiên bản và URI để truy nguyên nguồn.
- Trang, section hoặc offset để mở đúng vị trí.
- Danh sách child hits đã thực sự được dùng khi dựng context.

Mô hình có thể nhận context mở rộng kèm nhãn evidence ID. Tầng ứng dụng cần ánh xạ ID về metadata tin cậy và chỉ hiển thị citation cho child/đoạn đã được đưa vào context. Nếu claim được hỗ trợ bởi nhiều child, citation có thể chứa nhiều vị trí. Không để mô hình tự tạo URL hoặc số trang.

Parent cung cấp ngữ cảnh để diễn giải; child là neo bằng chứng chi tiết. Khi kiểm tra claim-evidence, cần xác minh đoạn child hoặc vùng parent tương ứng thực sự hỗ trợ khẳng định, không chỉ vì parent có nội dung cùng chủ đề.

## Bảo toàn ACL và provenance khi khôi phục parent

Khôi phục parent có thể mở rộng phạm vi dữ liệu so với child hit. Vì vậy, kiểm tra quyền chỉ ở child là chưa đủ nếu parent chứa nhiều phần có ACL khác nhau.

Các nguyên tắc:

1. Gắn tenant/ACL đáng tin cậy vào parent và child khi ingest.
2. Áp dụng filter ở vector retrieval để không tìm thấy child ngoài quyền.
3. Kiểm tra lại quyền với parent trước khi tải nội dung.
4. Nếu các phần trong cùng parent có ACL khác nhau, không trả toàn bộ parent; chia parent theo ranh giới quyền hoặc chỉ khôi phục các child được phép.
5. Không dùng `parentId` do người dùng hoặc LLM cung cấp làm quyền truy cập.
6. Khi hiển thị citation, xác nhận người dùng vẫn có quyền xem nguồn tại thời điểm render.

Provenance như source URI, version, page và attribution phải được truyền qua child và kết quả mở rộng. Không ghi đè metadata nguồn bằng metadata của query hoặc lần truy xuất.

## Cập nhật và xóa parent-child theo phiên bản

Khi tài liệu nguồn thay đổi, parent và child cần được cập nhật đồng bộ. Nếu chỉ cập nhật parent nhưng giữ child cũ, retrieval có thể tìm một đoạn không còn tồn tại trong parent mới. Nếu chỉ cập nhật child mà parent chưa thay đổi, context recovery có thể trả nội dung không khớp với bằng chứng đã tìm.

Quy trình cập nhật nên:

1. Nhận diện `sourceId` và `sourceVersion` mới.
2. Tạo parent ID mới hoặc phiên bản parent mới theo chiến lược định danh.
3. Chia child mới và gắn `parentId`, offset, index và provenance.
4. Lưu parent mới, sau đó nạp child vào index phiên bản mới.
5. Kiểm tra tất cả child trỏ tới parent tồn tại và cùng phiên bản.
6. Chạy truy vấn mẫu, xác nhận context recovery và citation.
7. Chuyển phiên bản mới sang active; sau đó xóa parent/child cũ theo retention policy.

Nếu xóa một nguồn, phải xóa child trong vector index và parent trong parent store. Nên hỗ trợ xóa theo `sourceId`/`sourceVersion` và có đối soát để tránh orphan child hoặc orphan parent. Retry cần idempotent, vì thao tác xóa/nạp có thể được gọi lại sau timeout.

## Tối ưu kích thước, độ trễ và chi phí

Parent-child thêm một bước đọc parent sau retrieval và có thể tăng số lần truy cập storage. Cần cân nhắc:

- **Child quá nhỏ:** tăng số vector, tăng trùng lặp và làm retrieval phân mảnh.
- **Child quá lớn:** embedding kém tập trung và khó tìm đúng bằng chứng.
- **Parent quá nhỏ:** không khôi phục đủ điều kiện và định nghĩa.
- **Parent quá lớn:** context có nhiều nội dung nhiễu và tốn token.
- **Candidate pool quá rộng:** tăng chi phí retrieval, grouping và recovery.
- **Mở rộng quá nhiều child lân cận:** làm loãng bằng chứng chính.

Một số cách tối ưu:

- Lưu parent theo ID và cache có thời hạn phù hợp để giảm đọc lặp.
- Batch-load nhiều parent ID trong một lần thay vì gọi từng parent.
- Gộp các child hit cùng parent có cửa sổ chồng lấn.
- Dùng offset/sibling window và token counter để giới hạn context.
- Chỉ khôi phục parent khi child hit đạt relevance threshold.
- Theo dõi tỷ lệ parent được tải, cache hit, token tăng thêm và độ trễ recovery.

Không nên tối ưu bằng cách bỏ metadata hoặc cắt context tùy tiện. Cần bảo toàn điều kiện, ngoại lệ, tiêu đề và vị trí nguồn.

## Đánh giá hiệu quả của parent-child

So sánh parent-child với chunking phẳng trên cùng corpus, embedding model, retriever và bộ câu hỏi. Cần đánh giá cả retrieval lẫn context sau recovery.

| Tầng | Chỉ số | Ý nghĩa |
|---|---|---|
| Child retrieval | Recall@K, Precision@K, MRR, nDCG | Child có định vị đúng đoạn bằng chứng không? |
| Parent recovery | Parent hit rate, recovery success rate | Có tìm được parent hợp lệ cho child không? |
| Context | Evidence coverage, context precision, token count | Context mở rộng có đủ và ít nhiễu không? |
| Citation | Child anchor accuracy, source/version accuracy | Citation có trỏ đúng đoạn bằng chứng không? |
| Generation | Groundedness, completeness, citation support | Mô hình có hiểu đúng điều kiện và trả lời đủ không? |
| Vận hành | Recovery latency, storage reads, cost/request | Chi phí mở rộng có chấp nhận được không? |

Một số phép thử hữu ích:

1. **Flat chunking:** tìm và đưa child trực tiếp vào context.
2. **Full parent:** tìm child rồi đưa toàn bộ parent vào context.
3. **Sibling window:** tìm child rồi mở rộng một số đoạn lân cận.
4. **Offset window:** khôi phục vùng văn bản quanh child theo giới hạn token.
5. **Hybrid recovery:** chọn full parent cho mục ngắn, window cho parent dài.

Giữ cùng ngân sách token khi so sánh chất lượng generation. Nếu parent-child dùng context dài gấp đôi, câu trả lời tốt hơn có thể đến từ việc cung cấp nhiều token hơn chứ không chỉ từ chiến lược khôi phục. Phân tích riêng câu hỏi hẹp, câu hỏi nhiều điều kiện, câu hỏi cần ngoại lệ, câu hỏi về bảng và câu hỏi so sánh nhiều nguồn.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Parent là cả file quá dài | Context phình to, chứa nhiều chủ đề | Chọn parent theo mục/section có nghĩa |
| Child cắt mất tiêu đề hoặc điều kiện | Retrieval đúng từ nhưng sai phạm vi | Giữ heading/context cần thiết trong child hoặc recovery |
| Không lưu parentId | Không thể khôi phục parent | Gắn ID quan hệ ổn định cho từng child |
| Child và parent lệch phiên bản | Bằng chứng retrieval không khớp context | Version hóa và kiểm tra quan hệ trước khi dùng |
| Chỉ giữ parent ID sau recovery | Citation không chỉ ra đoạn cụ thể | Giữ child ID và vị trí làm evidence anchor |
| Luôn lấy full parent | Tăng token và làm loãng context | Chọn full parent, sibling hoặc offset window theo kích thước |
| Khôi phục parent mà không kiểm tra ACL | Có thể lộ phần khác của tài liệu | Kiểm tra quyền trên parent và từng vùng |
| Không xóa child khi parent bị thu hồi | Retrieval trả kết quả mồ côi | Cascade delete và đối soát theo source/version |
| Gộp mọi child hit cùng parent thành một đoạn lớn | Mất ranh giới bằng chứng và tăng nhiễu | Gộp cửa sổ chồng lấn nhưng giữ các anchor riêng |
| Đánh giá chỉ bằng answer quality | Không biết lỗi ở retrieval hay recovery | Đo child retrieval, parent recovery, context và citation riêng |

## Checklist triển khai

- Chọn parent theo cấu trúc và ngữ nghĩa tài liệu, không mặc định cả file.
- Chia child theo ranh giới tự nhiên và giữ overlap có chủ đích.
- Dùng ID riêng cho source, parent và child.
- Gắn `parentId`, version, child index, offset và provenance vào child.
- Lưu parent ở một kho có thể truy xuất theo ID.
- Chỉ lập chỉ mục vector cho đơn vị cần semantic retrieval.
- Sau retrieval, kiểm tra ACL và phiên bản trước khi khôi phục parent.
- Chọn full parent, sibling window hoặc offset window theo kích thước và cấu trúc.
- Giới hạn context bằng token budget và giữ nguyên điều kiện quan trọng.
- Giữ child ID làm evidence anchor để citation trỏ đúng đoạn.
- Cập nhật/xóa parent và child theo cùng source version, có retry và đối soát.
- Đo retrieval quality, recovery success, context precision, citation accuracy, latency và cost.

Parent-child giúp tách việc tìm đúng đoạn khỏi việc cung cấp đủ ngữ cảnh để hiểu đoạn đó. Child được embedding và truy xuất để định vị bằng chứng; parent hoặc cửa sổ lân cận được tải sau đó để bổ sung tiêu đề, điều kiện và quan hệ. Khi định danh, phiên bản, ACL và citation anchor được giữ xuyên suốt, chiến lược này cải thiện khả năng trả lời câu hỏi nhiều điều kiện mà vẫn truy nguyên được đoạn bằng chứng cụ thể trong hệ thống Spring AI RAG.
