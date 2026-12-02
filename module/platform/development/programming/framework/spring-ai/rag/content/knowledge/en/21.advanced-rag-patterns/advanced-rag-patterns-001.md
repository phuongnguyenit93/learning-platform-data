# Truy xuất nhiều tầng theo tiêu đề, mục rồi đoạn

Trong ứng dụng **SPRING_AI_RAG**, tài liệu dài thường có cấu trúc tự nhiên: một tài liệu có tiêu đề, bên trong có các mục, mỗi mục gồm nhiều đoạn văn, bảng hoặc khối code. Nếu lập chỉ mục mọi đoạn như những chunk độc lập, truy xuất có thể tìm đúng một câu nhưng không nhận ra câu đó thuộc mục nào, tài liệu nào hoặc điều kiện ở phần cha có làm thay đổi ý nghĩa hay không.

Truy xuất nhiều tầng (hierarchical retrieval) tận dụng cấu trúc này để tìm kiếm từ phạm vi rộng đến chi tiết: trước tiên chọn tài liệu theo tiêu đề, tiếp theo chọn mục phù hợp, cuối cùng tìm các đoạn bằng chứng trong những mục đã chọn. Cách tiếp cận này giảm nhiễu từ những phần không liên quan và giúp giữ ngữ cảnh của đoạn được tìm thấy. Nó đặc biệt hữu ích với handbook, policy, tài liệu kỹ thuật, runbook, tiêu chuẩn và tài liệu có nhiều chương.

## 1. Ý tưởng truy xuất theo tiêu đề, mục rồi đoạn

Hãy xem một tài liệu vận hành có cấu trúc:

```text
Hướng dẫn vận hành nền tảng thanh toán
├── 1. Tổng quan
├── 2. Xác thực và phân quyền
│   ├── 2.1. Vòng đời access token
│   │   ├── Đoạn 1: thời hạn token
│   │   └── Đoạn 2: refresh token
│   └── 2.2. Thu hồi quyền
├── 3. Xử lý lỗi API
│   ├── 3.1. HTTP 429
│   └── 3.2. HTTP 5xx
└── 4. Khôi phục dịch vụ
```

Người dùng hỏi: “Khi API trả HTTP 429, client cần chờ bao lâu trước khi thử lại?”. Nếu tìm trực tiếp trên toàn bộ chunk, hệ thống có thể lấy một đoạn nhắc đến retry trong mục refresh token hoặc khôi phục dịch vụ. Các đoạn này có thể cùng chứa từ “retry” nhưng không trả lời câu hỏi về HTTP 429.

Truy xuất phân cấp chia công việc thành ba bước:

1. **Tiêu đề tài liệu (document/title level)**: tìm những tài liệu có chủ đề phù hợp, ví dụ “Hướng dẫn vận hành nền tảng thanh toán”.
2. **Mục (section level)**: trong các tài liệu đã chọn, tìm mục phù hợp như “Xử lý lỗi API > HTTP 429”.
3. **Đoạn (passage level)**: chỉ tìm các chunk thuộc những mục đó để lấy điều kiện retry, thời gian chờ và ngoại lệ cụ thể.

```mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> T[Truy xuất node tiêu đề]
    T --> D[Top tài liệu / revision phù hợp]
    D --> S[Truy xuất node mục trong các tài liệu đã chọn]
    S --> H[Top mục / section phù hợp]
    H --> P[Truy xuất passage trong các mục đã chọn]
    P --> C[Đoạn bằng chứng + heading path + nguồn]
    C --> R[Rerank, loại trùng, chọn context]
    R --> G[Generation có dẫn nguồn]
```

Mỗi tầng làm hẹp phạm vi tìm kiếm cho tầng tiếp theo. Tiêu đề và mục đóng vai trò chỉ đường; đoạn văn cuối cùng mới thường là bằng chứng chi tiết đưa vào prompt. Có thể bổ sung summary của tài liệu hoặc mục ở các tầng trên, nhưng cần đánh dấu summary là nội dung tóm tắt nếu nó được sinh tự động, tránh trình bày nó như trích dẫn nguyên văn từ nguồn.

## 2. Vì sao không tìm trực tiếp trên toàn bộ passage?

Truy xuất trực tiếp trên mọi chunk là lựa chọn đơn giản và có thể đủ tốt với kho tài liệu nhỏ, tài liệu ít cấu trúc hoặc câu hỏi rất cụ thể. Tuy nhiên, khi kho tri thức lớn và tài liệu dài, cách này có một số hạn chế:

- **Mất ngữ cảnh cha**: chunk chỉ chứa một đoạn, trong khi điều kiện áp dụng có thể nằm ở heading, mục cha hoặc phần định nghĩa phía trước.
- **Nhiễu giữa các mục**: các đoạn ở nhiều chương có thể dùng cùng thuật ngữ nhưng nói về những quy trình khác nhau.
- **Khó giữ phạm vi**: câu trả lời về một sản phẩm, môi trường hoặc loại người dùng có thể bị trộn với mục tương tự của tài liệu khác.
- **Context thiếu cấu trúc**: prompt nhận nhiều đoạn rời rạc, khiến mô hình khó biết quan hệ giữa định nghĩa, điều kiện, ngoại lệ và quy trình.
- **Chi phí rerank**: nếu phải rerank hàng trăm passage trên toàn kho, ứng dụng tốn thêm model call và latency.

Tầng tiêu đề giúp xác định tài liệu phù hợp; tầng mục giúp xác định vùng nội dung; tầng passage tìm bằng chứng chính xác. Cấu trúc này cũng giúp ứng dụng trình bày citation theo đường dẫn như `Xử lý lỗi API > HTTP 429 > Chính sách retry` thay vì chỉ đưa tên file.

Truy xuất nhiều tầng không phải lúc nào cũng tốt hơn. Nếu tài liệu ngắn hoặc metadata filter đã giới hạn đúng phạm vi, một lần passage search có thể đơn giản và có recall tốt hơn. Chỉ thêm các tầng khi benchmark chứng minh lợi ích.

## 3. Mô hình dữ liệu phân cấp

Để truy xuất theo nhiều tầng, pipeline ingest cần tạo ra các node có quan hệ cha–con. Có thể lưu chúng trong một vector store với metadata phân biệt `node_level`, hoặc lưu từng tầng trong collection/index riêng.

### Metadata gợi ý

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `node_level` | Tầng của node | `title`, `section`, `passage` |
| `document_id` | ID logic của tài liệu | `OPS-HANDBOOK` |
| `revision_id` | ID duy nhất của một revision | `OPS-HANDBOOK:v4` |
| `section_id` | ID ổn định của mục trong revision | `OPS-HANDBOOK:v4:sec-3-1` |
| `parent_id` | ID của node cha | revision ID hoặc section ID |
| `heading_path` | Đường dẫn tiêu đề từ gốc đến node | `Xử lý lỗi API > HTTP 429` |
| `source_ref` | Tham chiếu tài liệu nguồn | `repo://runbooks/payment-api` |
| `document_version` | Phiên bản nghiệp vụ | `4` |
| `tenant_id` | Phạm vi tenant do server gán | `tenant-42` |
| `status` | Trạng thái phát hành | `PUBLISHED` |
| `page_start`, `page_end` | Khoảng trang nguồn | `18`, `19` |
| `chunk_index` | Thứ tự passage trong mục | `0`, `1`, `2` |
| `content_kind` | Nội dung gốc hay summary | `SOURCE_TEXT`, `GENERATED_SUMMARY` |

Các metadata nên dùng kiểu scalar đơn giản để tương thích với vector database. Nếu cần lưu danh sách heading, danh sách quyền hoặc nhiều nguồn cha, hãy lưu quan hệ đó trong catalog/relational store và giữ một ID tham chiếu trong metadata vector.

### Quan hệ cha–con

```mermaid
flowchart TD
    D[Document revision: OPS-HANDBOOK:v4]
    D --> S1[Section: Xác thực và phân quyền]
    D --> S2[Section: Xử lý lỗi API]
    S1 --> P1[Passage: thời hạn access token]
    S1 --> P2[Passage: refresh token]
    S2 --> S21[Subsection: HTTP 429]
    S2 --> S22[Subsection: HTTP 5xx]
    S21 --> P3[Passage: Retry-After]
    S21 --> P4[Passage: exponential backoff]
```

Trong mô hình ba tầng đơn giản, có thể xem document title là tầng đầu, section/subsection là tầng thứ hai và passage là tầng cuối. Nếu tài liệu có nhiều cấp heading, `heading_path` giữ toàn bộ đường dẫn; có thể gộp các heading con thành section node hoặc mở rộng thành nhiều tầng nếu dữ liệu đủ lớn.

ID cần ổn định và phân biệt revision. Ví dụ:

```text
title:   tenant-42:OPS-HANDBOOK:v4:title
section: tenant-42:OPS-HANDBOOK:v4:section-3-1
passage: tenant-42:OPS-HANDBOOK:v4:section-3-1:chunk-0002
```

Không dùng `chunk_index` làm ID duy nhất vì nhiều mục có thể cùng chunk số 0. Khi tài liệu đổi nội dung hoặc cấu trúc heading, tạo revision hoặc chunking version mới để quan hệ cha–con không trỏ nhầm sang node cũ.

## 4. Tạo nội dung có thể tìm kiếm ở từng tầng

Mỗi tầng cần có nội dung embedding phù hợp với mức độ khái quát:

| Tầng | Nội dung nên embed | Mục tiêu |
| --- | --- | --- |
| Tiêu đề | Tên tài liệu + mô tả/abstract + chủ đề chính | Tìm đúng tài liệu hoặc nhóm tài liệu |
| Mục | Tên mục + heading path + summary ngắn hoặc các khái niệm chính | Tìm đúng vùng nội dung trong tài liệu |
| Passage | Heading path + đoạn văn/bảng/code thực tế | Tìm bằng chứng cụ thể để trả lời |

Không nên embed duy nhất một heading ngắn như “Cấu hình” hoặc “Xử lý lỗi”. Những tiêu đề chung này thiếu ngữ nghĩa để phân biệt tài liệu. Hãy bổ sung tên tài liệu và heading cha, ví dụ `Hướng dẫn triển khai > Cấu hình > Kết nối PostgreSQL`.

Ví dụ nội dung embedding:

```text
TITLE NODE
Document: Hướng dẫn vận hành nền tảng thanh toán
Summary: Quy trình xác thực, xử lý lỗi API, giới hạn tốc độ và khôi phục dịch vụ.

SECTION NODE
Document: Hướng dẫn vận hành nền tảng thanh toán
Heading: Xử lý lỗi API > HTTP 429
Summary: Quy định xử lý rate limit, Retry-After, backoff và giới hạn số lần thử.

PASSAGE NODE
Document: Hướng dẫn vận hành nền tảng thanh toán
Heading: Xử lý lỗi API > HTTP 429 > Retry-After
Content: Khi response có header Retry-After, client phải chờ đủ thời gian
được chỉ định trước khi gửi lại request...
```

Ở tầng passage, giữ heading path trong nội dung embedding giúp vector mang theo ngữ cảnh của mục cha. Khi trả kết quả, vẫn lưu `heading_path` riêng để hiển thị citation và không phải phân tích lại text.

## 5. Lập chỉ mục một vector store hay nhiều index?

Có hai cách tổ chức phổ biến:

| Cách tổ chức | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Một vector store chung | Lưu title, section và passage trong cùng index; lọc bằng `node_level` và metadata cha–con | Dễ vận hành, dùng chung embedding model và kết nối | Phải có metadata filter/index tốt; mỗi tầng dùng cùng schema và embedding space |
| Index riêng theo tầng | `title_index`, `section_index`, `passage_index` hoặc collection riêng | Có thể chọn model, dimension, topK và cấu hình index riêng cho từng tầng | Thêm hạ tầng, đồng bộ revision và xử lý lỗi giữa các index phức tạp hơn |

Một vector store chung phù hợp khi các tầng dùng cùng embedding model và backend hỗ trợ lọc metadata hiệu quả. Cần tạo index/filter cho `node_level`, `tenant_id`, `revision_id` và các field cha–con thường dùng.

Index riêng hữu ích khi title/section dùng embedding model khác, passage có số lượng lớn hơn nhiều hoặc backend không xử lý tốt các điều kiện filter cần thiết. Dù dùng cách nào, ứng dụng vẫn phải bảo toàn cùng một hệ thống ID và revision để truy xuất cha–con chính xác.

## 6. Chuẩn bị cấu trúc tài liệu trước khi embedding

Quá trình ingest nên nhận biết cấu trúc trước khi chia passage:

1. Đọc tài liệu bằng `DocumentReader` hoặc parser phù hợp với PDF, Markdown, HTML, DOCX hay nguồn dữ liệu khác.
2. Trích xuất heading, thứ tự mục, trang, bảng, code block và các phần tử có ý nghĩa.
3. Xây cây cấu trúc từ tiêu đề tài liệu đến section/subsection.
4. Tạo title node từ tiêu đề và abstract/mô tả.
5. Tạo section node từ heading path và summary hoặc các khái niệm chính.
6. Chia nội dung mỗi section thành passage theo token và ranh giới ngữ nghĩa.
7. Gắn `document_id`, `revision_id`, `section_id`, `parent_id`, `heading_path`, trang và tenant cho từng node.
8. Tạo embedding và ghi các node vào vector store hoặc index tương ứng.

Với Markdown, parser có thể dùng heading `#`, `##`, `###` để xây cây. Với PDF, cần giữ page number và thứ tự đọc; tài liệu nhiều cột hoặc có bảng cần parser hiểu layout. Với code, ranh giới class/method quan trọng hơn việc cắt đều theo ký tự.

Không nên tạo section summary bằng cách chỉ lấy vài câu đầu nếu phần quan trọng nằm ở cuối. Có thể dùng metadata enricher hoặc LLM để tạo summary, nhưng phải gắn `content_kind = GENERATED_SUMMARY`, lưu revision của summary và kiểm tra nó được tạo từ đúng source revision.

Ví dụ tạo ba loại node với metadata scalar:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

String revisionId = "OPS-HANDBOOK:v4";
String sectionId = revisionId + ":section-3-1";

Document titleNode = new Document(
        revisionId + ":title",
        "Hướng dẫn vận hành nền tảng thanh toán. "
                + "Tài liệu bao gồm xác thực, xử lý lỗi API và khôi phục dịch vụ.",
        Map.of(
                "node_level", "title",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "GENERATED_SUMMARY"
        )
);

Document sectionNode = new Document(
        sectionId,
        "Hướng dẫn vận hành nền tảng thanh toán. "
                + "Xử lý lỗi API > HTTP 429. "
                + "Mục này mô tả rate limit, Retry-After và backoff.",
        Map.of(
                "node_level", "section",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "section_id", sectionId,
                "parent_id", revisionId,
                "heading_path", "Xử lý lỗi API > HTTP 429",
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "GENERATED_SUMMARY"
        )
);

Document passageNode = new Document(
        sectionId + ":chunk-0001",
        "Xử lý lỗi API > HTTP 429 > Retry-After\n"
                + "Khi response có header Retry-After, client phải chờ đủ "
                + "thời gian được chỉ định trước khi gửi lại request.",
        Map.of(
                "node_level", "passage",
                "document_id", "OPS-HANDBOOK",
                "revision_id", revisionId,
                "section_id", sectionId,
                "parent_id", sectionId,
                "heading_path", "Xử lý lỗi API > HTTP 429 > Retry-After",
                "source_ref", "repo://runbooks/payment-api",
                "document_version", "4",
                "page_start", 18,
                "page_end", 18,
                "chunk_index", 1,
                "tenant_id", "tenant-42",
                "status", "PUBLISHED",
                "content_kind", "SOURCE_TEXT"
        )
);

vectorStore.add(List.of(titleNode, sectionNode, passageNode));
```

Ví dụ rút gọn minh họa quan hệ metadata; trong pipeline thật, `tenant_id`, `status`, version và `source_ref` phải lấy từ catalog hoặc hệ thống nghiệp vụ tin cậy. Summary cần được đánh dấu riêng để không bị nhầm với đoạn trích nguyên văn. `section_id` nên chứa hoặc ánh xạ đến revision để không trỏ passage của revision mới vào section của revision cũ.

## 7. Truy xuất ba tầng bằng Spring AI VectorStore

Spring AI cung cấp `VectorStore`, `SearchRequest`, `FilterExpressionBuilder` và `DocumentRetriever` để xây dựng các bước truy xuất. `VectorStoreDocumentRetriever` dựng sẵn thực hiện semantic search với topK, similarity threshold và metadata filter. Tuy nhiên, Spring AI không cung cấp sẵn một class chuyên dụng tự động thực hiện toàn bộ chuỗi title → section → passage. Có thể triển khai chiến lược đó bằng một `DocumentRetriever` tùy chỉnh.

Với một vector store chung, mỗi bước dùng `node_level` để chọn đúng loại node:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class HierarchicalSearchSteps {

    private final VectorStore vectorStore;

    public HierarchicalSearchSteps(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchTitles(String query, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.eq("node_level", "title")
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(5)
                .filterExpression(filter)
                .build());
    }

    public List<Document> searchSections(
            String query,
            String tenantId,
            List<Object> revisionIds) {

        if (revisionIds.isEmpty()) {
            return List.of();
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("node_level", "section"),
                                b.in("revision_id", revisionIds)
                        )
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(12)
                .filterExpression(filter)
                .build());
    }

    public List<Document> searchPassages(
            String query,
            String tenantId,
            List<Object> sectionIds) {

        if (sectionIds.isEmpty()) {
            return List.of();
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
                b.eq("tenant_id", tenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("node_level", "passage"),
                                b.in("section_id", sectionIds)
                        )
                )
        ).build();

        return this.vectorStore.similaritySearch(SearchRequest.builder()
                .query(query)
                .topK(30)
                .filterExpression(filter)
                .build());
    }
}
```

Ví dụ dùng `revision_id` từ title node để giới hạn section, sau đó dùng `section_id` từ section node để giới hạn passage. Mỗi tầng vẫn lọc theo `tenant_id` và `status`; không dựa vào filter của tầng trước để thay thế điều kiện bảo mật ở tầng sau.

`FilterExpressionBuilder.in(...)` nhận danh sách giá trị. Adapter vector store cần hỗ trợ phép `IN` và metadata field tương ứng; hãy kiểm thử với backend thật. Nếu backend không hỗ trợ hoặc giới hạn số phần tử trong `IN`, có thể dùng collection riêng, truy vấn theo batch hoặc một retriever dùng catalog để lấy tập ID phù hợp.

## 8. Tích hợp thành DocumentRetriever tùy chỉnh

Để dùng chiến lược nhiều tầng trong Modular RAG, có thể triển khai interface `DocumentRetriever`. Interface này nhận một `Query` và trả về `List<Document>`, nên có thể đóng gói cả ba lần search trong một thành phần.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

public final class HierarchicalDocumentRetriever implements DocumentRetriever {

    private final HierarchicalSearchSteps searchSteps;
    private final Supplier<String> authenticatedTenantId;

    public HierarchicalDocumentRetriever(
            VectorStore vectorStore,
            Supplier<String> authenticatedTenantId) {
        this.searchSteps = new HierarchicalSearchSteps(vectorStore);
        this.authenticatedTenantId = authenticatedTenantId;
    }

    @Override
    public List<Document> retrieve(Query query) {
        String tenantId = this.authenticatedTenantId.get();
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalStateException("Authenticated tenant is required");
        }

        List<Document> titleNodes = this.searchSteps.searchTitles(
                query.text(), tenantId);

        List<Object> revisionIds = titleNodes.stream()
                .map(document -> document.getMetadata().get("revision_id"))
                .filter(Objects::nonNull)
                .filter(String.class::isInstance)
                .distinct()
                .toList();

        if (revisionIds.isEmpty()) {
            return List.of();
        }

        List<Document> sectionNodes = this.searchSteps.searchSections(
                query.text(), tenantId, revisionIds);

        List<Object> sectionIds = sectionNodes.stream()
                .map(document -> document.getMetadata().get("section_id"))
                .filter(Objects::nonNull)
                .filter(String.class::isInstance)
                .distinct()
                .toList();

        if (sectionIds.isEmpty()) {
            return List.of();
        }

        return this.searchSteps.searchPassages(query.text(), tenantId, sectionIds);
    }
}
```

`authenticatedTenantId` là `Supplier` do ứng dụng cung cấp để đọc tenant từ security context hoặc dịch vụ phân quyền phía server. Không lấy tenant từ câu hỏi, metadata do người dùng tải lên hoặc ID node do model tự tạo. Nếu retriever chạy trên executor bất đồng bộ, phải bảo đảm security context được truyền đúng hoặc truyền một ngữ cảnh truy cập đã xác thực một cách tường minh.

Gắn custom retriever vào `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor hierarchicalRagAdvisor(
        DocumentRetriever hierarchicalDocumentRetriever) {

    return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(hierarchicalDocumentRetriever)
            .build();
}
```

Advisor sẽ dùng retriever này trong giai đoạn retrieval rồi chuyển các passage trả về sang bước augmentation. Nếu ứng dụng cần giữ thêm title hoặc section summary trong context, hãy bổ sung một `DocumentPostProcessor` hoặc formatter riêng để thêm thông tin cha đã chọn; không mặc định đưa mọi node summary vào như bằng chứng gốc.

## 9. Chọn topK ở từng tầng

Mỗi tầng có mục tiêu và mật độ dữ liệu khác nhau. `topK` cần được đặt riêng:

| Tầng | Ví dụ topK ban đầu | Câu hỏi thiết kế |
| --- | ---: | --- |
| Tiêu đề | 3–8 tài liệu | Cần bao nhiêu tài liệu để không bỏ sót nguồn có thẩm quyền? |
| Mục | 8–20 mục | Mỗi tài liệu cần mở rộng bao nhiêu mục? |
| Passage | 20–50 đoạn | Cần bao nhiêu đoạn trước rerank để đủ coverage? |
| Context cuối | 4–12 đoạn | Bao nhiêu đoạn vừa đủ để trả lời trong ngân sách token? |

Đây chỉ là điểm bắt đầu để benchmark, không phải giá trị chuẩn. Với kho nhỏ, topK thấp có thể đủ. Với tài liệu dài, câu hỏi nhiều phần hoặc các mục gần giống nhau, cần tăng candidate ở tầng tương ứng.

Một quy tắc hữu ích là giữ recall cao ở các tầng trên, sau đó dùng reranker và context selection để tăng precision ở tầng cuối. Nếu title retrieval chỉ giữ một tài liệu nhưng tài liệu đúng đứng thứ hai, toàn bộ section và passage của tài liệu đúng sẽ không bao giờ được tìm. Sai lầm ở tầng đầu lan xuống mọi tầng sau.

## 10. Ngưỡng similarity và score ở từng tầng

Không nên mặc định một similarity threshold dùng tốt cho cả title, section và passage:

- Title node thường chứa summary ngắn, khái quát; score có thể phân bố khác passage.
- Section node chứa heading và summary, có thể gần query về chủ đề nhưng không chứa câu trả lời cụ thể.
- Passage node chứa văn bản chi tiết; score phụ thuộc độ dài, cách chia chunk và nội dung lân cận.

Hãy hiệu chuẩn threshold riêng cho từng tầng bằng tập truy vấn có nhãn. Nếu threshold ở title quá cao, tài liệu đúng bị loại ngay từ đầu. Nếu threshold ở passage quá thấp, nhiều đoạn không liên quan đi vào reranker và làm tăng chi phí.

Không so sánh trực tiếp score của title node với score passage node nếu chưa chứng minh chúng cùng phân phối và cùng ý nghĩa. Dùng score để xếp hạng trong từng tầng; sau khi lấy passage, có thể rerank tập cuối bằng một mô hình chung hoặc tiêu chí nghiệp vụ.

## 11. Bổ sung ngữ cảnh cha và đoạn lân cận

Kết quả passage thường cần một phần ngữ cảnh xung quanh để tránh cắt mất điều kiện. Sau khi tìm được passage, ứng dụng có thể mở rộng theo hai cách:

1. **Lấy metadata cha**: bổ sung `heading_path`, tiêu đề mục, tiêu đề tài liệu và source version để mô hình hiểu vị trí của đoạn.
2. **Lấy passage lân cận**: lấy chunk trước/sau cùng `section_id` dựa trên `chunk_index`, nếu chúng cần thiết để hiểu định nghĩa hoặc ngoại lệ.

Ví dụ, passage được tìm thấy nói “client phải chờ theo giá trị header”. Chunk liền trước có thể định nghĩa `Retry-After`, chunk liền sau nêu giới hạn retry. Gộp một vài đoạn lân cận có thể tạo bằng chứng đầy đủ hơn.

Không nên tự động đưa toàn bộ section vào prompt. Hãy giới hạn số passage lân cận, loại nội dung trùng, giữ page/section citation và kiểm tra tổng token. Nếu cần mở rộng lân cận, có thể dùng một truy vấn metadata theo `section_id` và `chunk_index` hoặc lấy từ kho tài liệu gốc/catalog; vector similarity không phải công cụ tốt nhất để lấy đoạn liền kề theo thứ tự.

## 12. Fallback khi tầng cha không tìm thấy kết quả

Truy xuất nhiều tầng có một rủi ro lớn: nếu tầng tiêu đề chọn sai hoặc không trả kết quả, tầng mục và passage không có cơ hội tìm bằng chứng đúng. Cần thiết kế fallback có kiểm soát:

| Tình huống | Fallback gợi ý |
| --- | --- |
| Không tìm được title node | Chạy direct passage retrieval với filter tenant/status bắt buộc |
| Có title nhưng không tìm được section | Tìm passage trong revision đã chọn hoặc chạy direct passage search |
| Có section nhưng không tìm được passage | Mở rộng sang section cha/con lân cận hoặc tìm trực tiếp trong revision |
| Kết quả quá ít | Tăng topK ở đúng tầng hoặc giảm threshold sau khi đánh giá; không bỏ filter bảo mật |
| Query có ID hoặc tên section chính xác | Có thể dùng metadata lookup trực tiếp thay vì chỉ dựa vào vector similarity |

Fallback direct passage search giúp khôi phục recall khi bước coarse retrieval bỏ lỡ node cha. Có thể chạy song song nhánh hierarchical và direct retrieval rồi hợp nhất, loại trùng theo ID và rerank. Tuy nhiên, phải giữ cùng tenant, ACL, trạng thái và revision policy trên mọi nhánh.

Không nên âm thầm bỏ qua điều kiện `tenant_id`, `status` hoặc thời gian hiệu lực để lấy đủ kết quả. Nếu không có bằng chứng trong phạm vi được phép, trả về context rỗng và xử lý theo chính sách abstention của hệ thống.

## 13. Bảo toàn quyền truy cập ở mọi tầng

Mọi node title, section và passage đều là một bản ghi riêng trong vector store. Việc lọc ở tầng title không tự động bảo vệ các truy vấn section và passage, đặc biệt khi các truy vấn đó dùng chung index.

Ở mỗi tầng, luôn áp dụng:

- `tenant_id` lấy từ security context phía server.
- ACL hoặc access group phù hợp với người dùng hiện tại.
- `status = PUBLISHED` hoặc trạng thái được policy cho phép.
- Revision đang có hiệu lực tại thời điểm truy vấn.
- Phạm vi sản phẩm, môi trường hoặc phân loại dữ liệu nếu nghiệp vụ yêu cầu.
- Parent IDs chỉ được lấy từ kết quả retrieval đã được kiểm tra quyền.

Không nhận `revision_id`, `section_id` hoặc `tenant_id` từ prompt rồi dùng trực tiếp làm filter. ID cha–con được chọn bởi backend sau khi áp dụng điều kiện bảo mật. Khi mở citation hoặc tài liệu nguồn, API tài liệu vẫn phải kiểm tra quyền lần nữa.

Nếu dùng nhiều index riêng, cần bảo đảm mọi index có cùng chính sách tenant/ACL và quá trình xóa hoặc thu hồi tài liệu cập nhật tất cả các tầng. Một title node còn tồn tại trong khi passage đã bị xóa có thể khiến pipeline tìm ra tài liệu không còn bằng chứng.

## 14. Quản lý version và đồng bộ cây tài liệu

Khi tài liệu thay đổi, có thể heading được đổi tên, mục được chuyển vị trí hoặc chunk được chia lại. Các quan hệ cha–con cũ sẽ không còn đúng nếu chỉ upsert nội dung mà không đồng bộ ID và metadata.

Một quy trình cập nhật nên:

1. Tạo `revision_id` mới từ document version hoặc checksum.
2. Parse lại cây heading và tạo lại title/section/passage nodes.
3. Tạo ID node có chứa revision để không ghi đè nhầm revision cũ.
4. Ghi các node mới vào vùng staging hoặc index mới.
5. Kiểm tra số lượng node, parent IDs, section IDs và khả năng truy xuất theo từng tầng.
6. Chuyển revision active trong catalog sau khi kiểm tra thành công.
7. Xóa hoặc retire toàn bộ node của revision cũ theo retention policy.

Nếu dùng một index chung, filter `revision_id` và `status` phải nhất quán. Nếu dùng index riêng theo tầng, chỉ chuyển active khi tất cả index đã sẵn sàng; nếu không, truy vấn có thể tìm title revision mới nhưng section index vẫn chỉ có dữ liệu cũ.

## 15. Tối ưu hiệu năng và chi phí

Mỗi tầng bổ sung một lượt embedding query và vector search. Nếu truy xuất tuần tự ba tầng, latency tổng gần bằng tổng thời gian của từng lượt, cộng thời gian xử lý ID và filter. Đổi lại, tập ứng viên ở tầng passage nhỏ hơn so với tìm toàn kho.

Các yếu tố cần cân bằng:

- **Số node ở từng tầng**: title/section thường ít hơn passage; tạo quá nhiều summary node có thể làm index phình lên.
- **TopK**: topK tầng đầu quyết định độ phủ; topK passage quyết định lượng candidate cần rerank.
- **Số lần search**: ba lượt search tuần tự có thể tăng latency; dùng cache cho title/section summary nếu query hoặc revision lặp lại.
- **Filter index**: backend cần index metadata field như `node_level`, `tenant_id`, `revision_id`, `section_id` để filter hiệu quả.
- **Embedding**: title/section summary có thể được embed một lần khi ingest; chỉ query embedding và passage retrieval chạy theo request.
- **Fallback**: chỉ chạy direct passage search khi cần, hoặc chạy song song nếu latency là yêu cầu quan trọng và tài nguyên cho phép.
- **Reranking**: chỉ rerank candidate passage sau khi đã giới hạn theo mục; không gửi toàn bộ passage của các tài liệu được chọn vào model.

Một số hệ thống có thể lấy title candidates và section candidates bằng metadata lookup hoặc search engine, rồi chỉ dùng vector search ở tầng passage. Đây cũng là truy xuất phân cấp; không bắt buộc cả ba tầng đều dùng embedding.

## 16. Đánh giá chất lượng từng tầng

Không chỉ đo Recall@K ở kết quả cuối. Cần biết tầng nào làm mất tài liệu đúng:

| Tầng | Chỉ số cần đo | Câu hỏi đánh giá |
| --- | --- | --- |
| Title retrieval | Document Recall@K, MRR | Tài liệu chứa bằng chứng có được chọn không? |
| Section retrieval | Section Recall@K, parent coverage | Mục chứa bằng chứng có nằm trong các section được chọn không? |
| Passage retrieval | Passage Recall@K, Precision@K, nDCG | Đoạn trả lời trực tiếp có được tìm thấy và xếp hạng tốt không? |
| Context expansion | Context recall/precision, token count | Đoạn lân cận có bổ sung điều kiện cần thiết hay chỉ thêm nhiễu? |
| Generation | Faithfulness, citation correctness, answer relevance | Câu trả lời có được các passage cuối hỗ trợ không? |
| Operations | Latency p50/p95, số vector query, chi phí | Mức tăng chất lượng có xứng đáng với số tầng không? |

Tạo tập câu hỏi có nhãn gồm `document_id`, `revision_id`, `section_id` và `passage_id` chuẩn. Với mỗi câu hỏi, đo xem node đúng có xuất hiện ở từng tầng hay không. Nếu document recall cao nhưng section recall thấp, cần cải thiện nội dung embedding của section node hoặc tăng topK ở tầng section. Nếu section recall cao nhưng passage recall thấp, xem lại chunking, passage embedding và query.

So sánh ít nhất ba cấu hình:

1. Direct passage retrieval trên toàn index.
2. Hierarchical title → section → passage.
3. Hybrid: hierarchical retrieval cộng direct passage fallback.

Giữ cùng embedding model, filter, dữ liệu và bộ câu hỏi khi so sánh. Đo cả chất lượng và latency; một cấu hình có Recall@K tốt hơn nhưng latency tăng nhiều lần có thể không phù hợp với yêu cầu sản phẩm.

## 17. Kiểm thử cấu trúc và retrieval

Các test quan trọng gồm:

| Ca kiểm thử | Dữ liệu | Kết quả mong đợi |
| --- | --- | --- |
| Tài liệu có nhiều mục | Một title, nhiều section và passage | Mọi node có revision ID và parent ID đúng |
| Heading lồng nhau | H1/H2/H3 hoặc section/subsection | `heading_path` phản ánh đúng thứ tự cha–con |
| Passage trùng thuật ngữ | Hai mục có cùng từ khóa nhưng nội dung khác | Tầng section giới hạn đúng mục trước passage search |
| Không có title match | Query không tìm được title node | Fallback direct passage theo policy |
| Không có section match | Title có kết quả nhưng không có section | Fallback hoặc trả rỗng có kiểm soát |
| Passage thiếu parent | Passage có `section_id` không tồn tại | Ingest validation phát hiện orphan node |
| Revision mới | Cấu trúc mục thay đổi | Node mới trỏ đúng revision; node cũ không lọt vào retrieval |
| Tenant isolation | Hai tenant có tài liệu tương tự | Mọi tầng chỉ trả node của tenant hiện tại |
| ACL/status | Có draft, withdrawn và published | Chỉ node được phép xuất hiện ở cả ba tầng |
| Metadata filter | Filter `IN` với nhiều revision/section IDs | Adapter trả đúng tập con; kiểm tra giới hạn backend |
| Context expansion | Passage ở giữa một section | Chỉ lấy số chunk lân cận được cấu hình |
| Citation | Passage được trả về từ cây tài liệu | Citation giữ document, version, page và heading path |

Nên có integration test với vector store adapter thực tế. Một `Filter.Expression` có thể portable ở API Spring AI nhưng cách index/filter và hiệu năng phụ thuộc backend. Kiểm tra cả trường hợp danh sách ID rỗng, nhiều ID, field thiếu và revision hết hiệu lực.

## 18. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Tầng title không tìm thấy tài liệu đúng | Title node quá ngắn hoặc summary thiếu chủ đề | Embed title cùng abstract, domain keywords và mô tả |
| Tìm đúng tài liệu nhưng sai mục | Section node chỉ chứa heading chung | Thêm heading path và summary nội dung mục |
| Tầng passage trả rỗng | Section ID không đồng bộ hoặc filter sai kiểu | Kiểm tra metadata, parent ID và kiểu dữ liệu |
| Chỉ có một số tài liệu được tìm | topK tầng đầu quá thấp | Đo document/section recall và tăng candidate ở tầng gây mất recall |
| Kết quả passage mất điều kiện | Chunk cắt ngang heading, bảng hoặc đoạn giải thích | Chia theo cấu trúc và giữ heading path trong chunk |
| Passage thuộc revision cũ | Filter chỉ dùng document ID, thiếu revision/status | Lọc theo revision active ở mọi tầng |
| Rò rỉ dữ liệu giữa tenant | Chỉ lọc tenant ở tầng title | Áp dụng tenant/ACL ở mọi truy vấn tầng |
| Index phình to | Lưu quá nhiều summary hoặc duplicate nodes | Chỉ tạo node cấp cao cần thiết, dùng ID ổn định và xóa revision cũ |
| Latency tăng cao | Ba lượt search tuần tự và topK quá lớn | Cache tầng cha, giảm candidate, dùng fallback có điều kiện |
| Citation chỉ có tên file | Không giữ page/section metadata | Bảo toàn provenance ở passage node và ánh xạ về nguồn gốc |

## 19. Quy trình triển khai đề xuất

1. Xác định tài liệu có cấu trúc heading đủ rõ để phân cấp.
2. Thiết kế metadata node level, document revision, section ID, parent ID và tenant.
3. Parse heading tree từ nguồn; tạo title node và section node có nội dung embedding đủ ngữ nghĩa.
4. Chia passage trong từng section, giữ heading path và vị trí nguồn.
5. Lập chỉ mục theo một vector store chung hoặc các index riêng theo tầng.
6. Xây title retrieval với filter tenant/status/revision policy.
7. Dùng revision IDs đã chọn để tìm section nodes.
8. Dùng section IDs đã chọn để tìm passage nodes.
9. Mở rộng ngữ cảnh cha/lân cận có giới hạn, sau đó rerank và chọn context.
10. Thiết kế direct passage fallback khi tầng cha không tìm thấy hoặc recall thấp.
11. Kiểm thử tenant isolation, revision consistency, orphan node, filter semantics và citation.
12. Đo recall từng tầng, chất lượng câu trả lời, latency và chi phí trên bộ câu hỏi chuẩn.

Truy xuất nhiều tầng theo tiêu đề, mục rồi đoạn tận dụng cấu trúc sẵn có của tài liệu để thu hẹp không gian tìm kiếm. Khi mỗi node có ID và metadata cha–con rõ ràng, các tầng đều giữ filter bảo mật, và hệ thống đo recall ở từng bước, Spring AI RAG có thể tìm đúng vùng nội dung trước khi lấy passage làm bằng chứng cho câu trả lời.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): kiến trúc Modular RAG và extension point `DocumentRetriever`.
- [Spring AI API — DocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html): hợp đồng nhận `Query` và trả `List<Document>` để triển khai retriever tùy chỉnh.
- [Spring AI API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): truy xuất vector với topK, threshold và metadata filter.
- [Spring AI API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html): cấu hình query, topK và `Filter.Expression`.
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL cho điều kiện metadata, phép `IN` và kết hợp filter.
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter` và xử lý Document trước khi lập chỉ mục.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): ID, text và metadata của Document.
