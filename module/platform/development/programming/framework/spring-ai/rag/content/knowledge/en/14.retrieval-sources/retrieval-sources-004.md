# Truy xuất từ công cụ tìm kiếm từ khóa hoặc chỉ mục toàn văn

Trong ứng dụng Retrieval-Augmented Generation (RAG), tìm kiếm vector không phải cách duy nhất để tìm tài liệu. Nhiều câu hỏi cần khớp chính xác với tên sản phẩm, mã lỗi, mã chính sách, số hiệu hợp đồng, thuật ngữ chuyên ngành hoặc cụm từ xuất hiện trong tài liệu. Với các trường hợp đó, công cụ tìm kiếm từ khóa (keyword search) hoặc chỉ mục toàn văn (full-text index) có thể tìm bằng chứng chính xác và dễ kiểm soát hơn.

Spring AI cung cấp abstraction `DocumentRetriever` để kết nối pipeline RAG với nhiều nguồn dữ liệu, bao gồm search engine, vector store, database và knowledge graph. `VectorStoreDocumentRetriever` là implementation có sẵn cho tìm kiếm ngữ nghĩa trên vector store. Với nguồn tìm kiếm toàn văn, ứng dụng có thể dùng API native của search engine hoặc một adapter như Redis full-text search, sau đó ánh xạ kết quả về `List<Document>` qua `DocumentRetriever`.

Bài học này trình bày cách tìm kiếm từ khóa hoạt động, khi nào nên dùng, cách tích hợp Redis full-text search với Spring AI, cách bọc một search engine thành `DocumentRetriever`, và cách kết hợp lexical retrieval với vector retrieval để tăng độ bao phủ của RAG.

## 1. Keyword search và full-text search là gì?

Keyword search tìm tài liệu dựa trên sự xuất hiện của từ, cụm từ hoặc mã định danh trong nội dung và các trường đã lập chỉ mục. Full-text search mở rộng cách tìm bằng cách phân tích văn bản thành các term, chuẩn hóa chúng và xếp hạng tài liệu theo mức độ phù hợp.

Khác với phép so khớp chuỗi đơn giản, full-text engine thường có các bước:

1. **Tokenization:** tách văn bản thành token hoặc term.
2. **Normalization:** chuẩn hóa chữ hoa/thường, Unicode, dấu câu và khoảng trắng.
3. **Language analysis:** có thể áp dụng stemming, lemmatization, stopword filtering hoặc bộ phân tích theo ngôn ngữ.
4. **Indexing:** tạo chỉ mục ngược (inverted index) ánh xạ term tới các tài liệu/vị trí chứa term đó.
5. **Query parsing:** phân tích câu truy vấn thành term, phrase, toán tử AND/OR hoặc điều kiện trường.
6. **Ranking:** tính điểm phù hợp, thường dựa trên tần suất term trong tài liệu, độ hiếm của term và độ dài tài liệu.

Ví dụ, khi người dùng hỏi “lỗi `AUTH-401` xuất hiện trong quy trình đăng nhập nào?”, tìm kiếm từ khóa có thể tìm chính xác mã `AUTH-401`. Tìm kiếm vector có thể tìm các đoạn mô tả lỗi xác thực hoặc token hết hạn dù không chứa đúng mã. Hai cách tìm giải quyết các dạng tín hiệu khác nhau.

### 1.1. Chỉ mục ngược

Thay vì quét toàn bộ tài liệu ở mỗi truy vấn, full-text engine tạo chỉ mục ngược. Ví dụ:

| Term | Tài liệu chứa term |
|---|---|
| `AUTH-401` | D12, D48 |
| `refresh-token` | D12, D18, D48 |
| `session-expired` | D18, D27 |
| `login-policy` | D27, D48 |

Với truy vấn `AUTH-401 refresh-token`, engine có thể tìm giao hoặc hợp của các danh sách term theo chế độ truy vấn, sau đó xếp hạng tài liệu. Index ngược giúp truy xuất nhanh khi tập dữ liệu lớn, nhưng chất lượng phụ thuộc analyzer, mapping trường và cách diễn đạt truy vấn.

### 1.2. BM25 và TF-IDF

BM25 và TF-IDF là các phương pháp xếp hạng thường gặp trong full-text search.

- **TF-IDF** tăng điểm khi term xuất hiện nhiều trong một tài liệu nhưng giảm trọng số với term xuất hiện ở hầu hết tài liệu.
- **BM25** kế thừa ý tưởng tần suất term và độ hiếm, đồng thời điều chỉnh mức tăng do term lặp và chuẩn hóa theo độ dài tài liệu. Điều này giúp một tài liệu dài không tự động đứng đầu chỉ vì chứa một từ nhiều lần.

Một dạng biểu diễn rút gọn của BM25 cho term `t` trong tài liệu `d`:

\[
\operatorname{BM25}(d,t)=\operatorname{IDF}(t)\cdot
\frac{f(t,d)(k_1+1)}{f(t,d)+k_1(1-b+b\cdot |d|/\operatorname{avgdl})}
\]

Trong đó `f(t,d)` là số lần term xuất hiện trong tài liệu, `|d|` là độ dài tài liệu, `avgdl` là độ dài trung bình, còn `k1` và `b` điều chỉnh mức bão hòa và chuẩn hóa độ dài. Đây là mô hình xếp hạng, không phải xác suất tài liệu đúng.

## 2. Khi nào nên dùng tìm kiếm từ khóa?

Keyword/full-text retrieval hữu ích khi câu hỏi chứa tín hiệu bề mặt mà người dùng kỳ vọng được khớp chính xác:

| Loại câu hỏi/dữ liệu | Vì sao lexical search hữu ích |
|---|---|
| Mã lỗi như `AUTH-401`, `ERR-0092` | Mã phải khớp chính xác; embedding có thể xem các mã gần giống là tương tự |
| Tên lớp, API, method hoặc biến | Cần tìm đúng ký hiệu trong tài liệu hoặc mã nguồn |
| Số hiệu chính sách, điều khoản, ticket | Chuỗi định danh có ý nghĩa quan trọng hơn ngữ nghĩa chung |
| Tên sản phẩm, phiên bản, SKU | Từ khóa cụ thể giúp thu hẹp kết quả |
| Cụm từ được trích dẫn | Phrase search có thể tìm cụm từ theo thứ tự xuất hiện |
| Câu hỏi về một thuật ngữ hiếm | Term hiếm có thể là tín hiệu mạnh trong chỉ mục toàn văn |

Ví dụ, với câu hỏi “`QuestionAnswerAdvisor` dùng placeholder nào để chèn tài liệu?”, full-text search có thể tìm đúng các đoạn chứa `QuestionAnswerAdvisor` và `question_answer_context`. Với câu hỏi “Advisor này bổ sung tài liệu vào prompt như thế nào?”, vector retrieval có thể tìm được đoạn giải thích tương đương dù không có từ khóa trùng khớp.

Không nên chọn lexical search cho mọi truy vấn. Nếu người dùng diễn đạt bằng từ đồng nghĩa, câu hỏi dài hoặc cách nói khác hẳn văn bản nguồn, tìm kiếm từ khóa có thể bỏ sót tài liệu liên quan. Trong các trường hợp đó, semantic search hoặc hybrid search thường phù hợp hơn.

## 3. Phân biệt các kiểu truy vấn toàn văn

Một full-text engine thường hỗ trợ nhiều chế độ:

| Kiểu truy vấn | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| Term search | Tìm một hoặc nhiều term sau phân tích | Tìm thuật ngữ hoặc từ khóa chuyên ngành |
| Phrase search | Tìm cụm từ theo thứ tự gần như nguyên văn | Tên quy trình, câu trích dẫn hoặc cụm cố định |
| AND | Yêu cầu mọi term đều xuất hiện | Tìm tài liệu có đủ các điều kiện quan trọng |
| OR | Chấp nhận một trong các term | Mở rộng phạm vi khi truy vấn có nhiều từ đồng nghĩa |
| Field search | Chỉ tìm trong trường cụ thể | Tìm tiêu đề, nội dung, mã tài liệu hoặc tác giả |
| Prefix/wildcard | Tìm tiền tố hoặc mẫu chuỗi | Tra cứu mã có quy ước, nếu engine và chính sách cho phép |
| Fuzzy search | Chấp nhận một số khác biệt chính tả | Hỗ trợ lỗi gõ, tên riêng hoặc từ gần giống |

Các kiểu này có ngữ nghĩa khác nhau giữa các search engine. Cần kiểm tra parser và analyzer cụ thể, tránh giả định `"cụm từ"`, `AND`, wildcard hoặc fuzzy đều hoạt động giống nhau trên mọi backend.

Không nên dùng wildcard đầu chuỗi hoặc truy vấn fuzzy quá rộng làm mặc định. Chúng có thể làm tăng chi phí tìm kiếm, tạo nhiều kết quả nhiễu và khiến người dùng nhận các mã gần giống nhưng không đúng.

## 4. Đưa tìm kiếm toàn văn vào kiến trúc Spring AI

Spring AI định nghĩa `DocumentRetriever` như một abstraction truy xuất `Document` từ nguồn dữ liệu. Hợp đồng nhận `Query` và trả về `List<Document>`:

```java
package org.springframework.ai.rag.retrieval.search;

public interface DocumentRetriever extends Function<Query, List<Document>> {

    List<Document> retrieve(Query query);
}
```

Interface cho phép RAG sử dụng một nguồn tìm kiếm mà không phụ thuộc vào cách backend thực thi. Backend có thể là Elasticsearch, OpenSearch, Redis Search, Apache Lucene, PostgreSQL full-text search hoặc một dịch vụ tìm kiếm nội bộ.

Trong Spring AI hiện hành, `VectorStoreDocumentRetriever` là implementation dựng sẵn cho vector similarity search. Không nên giả định Spring AI có một `KeywordDocumentRetriever` dùng chung cho mọi search engine. Với keyword/full-text backend, ứng dụng thường cần tạo adapter triển khai `DocumentRetriever` hoặc sử dụng API chuyên biệt của adapter có sẵn.

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Query / QueryTransformer]
    B --> C[DocumentRetriever]
    C --> D[Keyword hoặc Full-text Engine]
    D --> E[Search hits]
    E --> F[Ánh xạ thành Spring AI Document]
    F --> G[DocumentPostProcessor]
    G --> H[QueryAugmenter]
    H --> I[Chat model]
    I --> J[Câu trả lời có bằng chứng]
```

`DocumentRetriever` chỉ chịu trách nhiệm tìm và trả tài liệu. Việc chuẩn bị prompt, tạo câu trả lời, dẫn nguồn và đánh giá chất lượng nằm ở các thành phần tiếp theo của pipeline.

## 5. Dùng Redis full-text search với Spring AI

Redis Search and Query hỗ trợ cả vector similarity search và full-text search trên các trường kiểu `TEXT`. Trong Spring AI 2.1.0, `RedisVectorStore` cung cấp phương thức `searchByText(...)` để tìm tài liệu theo từ khóa hoặc cụm từ.

Dependency Maven cho Redis vector store:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-redis</artifactId>
</dependency>
```

Quản lý phiên bản bằng Spring AI BOM tương ứng. Redis cần bật Redis Stack/Redis Query Engine với schema đã có trường text được lập chỉ mục. Việc khởi tạo schema trong Spring AI là opt-in; chỉ bật `initialize-schema` khi muốn adapter tạo schema theo cấu hình ứng dụng.

### 5.1. Cấu hình trường nội dung và metadata

Ví dụ tạo `RedisVectorStore` với trường nội dung `content`, BM25 và các metadata field:

```java
RedisVectorStore redisVectorStore = RedisVectorStore.builder(jedisClient, embeddingModel)
    .indexName("rag-documents")
    .prefix("rag:")
    .contentFieldName("content")
    .embeddingFieldName("embedding")
    .textScorer(RedisVectorStore.TextScorer.BM25)
    .inOrder(false)
    .metadataFields(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("status"),
        RedisVectorStore.MetadataField.text("title"),
        RedisVectorStore.MetadataField.text("contentType")
    )
    .initializeSchema(true)
    .build();
```

Ví dụ giả định `jedisClient` và `embeddingModel` đã được cấu hình. `RedisVectorStore` cần `EmbeddingModel` cho chức năng vector; việc gọi `searchByText` không tạo vector truy vấn mà tìm trực tiếp trên trường text. Nếu chỉ cần lexical search, có thể dùng Redis Search client riêng để tránh phụ thuộc vào phần vector của ứng dụng.

Trường được truyền vào `searchByText` phải là trường `TEXT` trong Redis index. Các metadata dùng để lọc cần khai báo đúng loại `TAG`, `TEXT` hoặc `NUMERIC` trong schema. Nếu metadata field chưa được khai báo, backend có thể không lọc hoặc không trả lại trường theo cách ứng dụng mong muốn.

### 5.2. Gọi searchByText

Ví dụ tìm nội dung chứa các thuật ngữ “Spring AI”:

```java
List<Document> matches = redisVectorStore.searchByText(
    "Spring AI",
    "content",
    10,
    "tenantId == 'tenant-a' && status == 'PUBLISHED'"
);
```

Tham số gồm:

- `query`: chuỗi cần tìm.
- `textField`: trường `TEXT` cần tìm, ví dụ `content` hoặc `title`.
- `limit`: số kết quả tối đa.
- `filterExpression`: điều kiện metadata tùy chọn theo cú pháp filter của Spring AI.

Redis full-text search hỗ trợ tìm một từ, tìm cụm từ theo thứ tự khi bật `inOrder`, tìm term với OR semantics khi tắt `inOrder`, lọc stopword và nhiều thuật toán xếp hạng. BM25 là lựa chọn mặc định trong tài liệu Spring AI hiện hành; có thể chọn TF-IDF, BM25STD, DISMAX hoặc DOCSCORE tùy cấu hình.

Lưu ý rằng `searchByText` là API riêng của `RedisVectorStore`, không nằm trong interface tổng quát `VectorStore`. Nếu biến chỉ được khai báo kiểu `VectorStore`, cần inject bean kiểu cụ thể `RedisVectorStore` hoặc tạo một service riêng để gọi API text search.

## 6. Bọc Redis full-text search thành DocumentRetriever

Để dùng keyword search trong Modular RAG, tạo một adapter triển khai `DocumentRetriever`. Adapter chuyển `Query.text()` thành truy vấn Redis, áp dụng filter do server quyết định và trả danh sách `Document`.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;

public class RedisFullTextDocumentRetriever implements DocumentRetriever {

    private final RedisVectorStore redisVectorStore;
    private final SearchAccessPolicy accessPolicy;
    private final int limit;

    public RedisFullTextDocumentRetriever(
        RedisVectorStore redisVectorStore,
        SearchAccessPolicy accessPolicy,
        int limit
    ) {
        this.redisVectorStore = redisVectorStore;
        this.accessPolicy = accessPolicy;
        this.limit = limit;
    }

    @Override
    public List<Document> retrieve(Query query) {
        String filter = accessPolicy.currentFilterExpression();
        return redisVectorStore.searchByText(
            query.text(),
            "content",
            limit,
            filter
        );
    }
}
```

`SearchAccessPolicy` là interface do ứng dụng định nghĩa. Nó phải lấy tenant và quyền từ danh tính đã xác thực, sau đó tạo filter an toàn. Không lấy biểu thức filter trực tiếp từ người dùng và không nối chuỗi từ request chưa được kiểm tra.

Có thể đăng ký retriever thành bean:

```java
@Bean
DocumentRetriever keywordDocumentRetriever(
    RedisVectorStore redisVectorStore,
    SearchAccessPolicy accessPolicy
) {
    return new RedisFullTextDocumentRetriever(redisVectorStore, accessPolicy, 8);
}
```

Sau đó gắn retriever vào `RetrievalAugmentationAdvisor`:

```java
Advisor keywordRagAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(keywordDocumentRetriever)
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(keywordRagAdvisor)
    .user(question)
    .call()
    .content();
```

Khi retrieval thành công nhưng không có tài liệu phù hợp, chính sách context rỗng sẽ yêu cầu mô hình thừa nhận thiếu bằng chứng. Lỗi Redis, timeout hoặc lỗi quyền truy cập phải được xử lý như lỗi truy xuất, không được chuyển thành kết quả rỗng một cách âm thầm.

## 7. Tích hợp Elasticsearch, OpenSearch, Lucene hoặc PostgreSQL

Redis là một ví dụ có API text search được Spring AI cung cấp trực tiếp trên `RedisVectorStore`. Với các backend khác, có thể dùng native search client và triển khai `DocumentRetriever` tương tự.

| Backend | Cách truy xuất | Điểm cần chú ý |
|---|---|---|
| Elasticsearch | Dùng `match`, `match_phrase`, `multi_match`, `term` và `bool` query qua Elasticsearch Java client | `match` dùng analyzer; `term` thường dùng cho trường keyword/exact |
| OpenSearch | Dùng OpenSearch Query DSL qua client tương ứng | Kiểm tra analyzer, mapping, scoring và filter theo phiên bản cluster |
| Apache Lucene | Tạo `IndexSearcher`, parse query và đọc `ScoreDoc` | Ứng dụng tự quản lý index, cập nhật, commit và lifecycle |
| PostgreSQL Full Text Search | Dùng `tsvector`, `tsquery`, `websearch_to_tsquery` và `ts_rank` | Chọn text search configuration phù hợp ngôn ngữ; cần kiểm tra khả năng tách từ tiếng Việt |

Ví dụ SQL khái niệm với PostgreSQL:

```sql
SELECT
    id,
    title,
    content,
    ts_rank(search_vector, websearch_to_tsquery('simple', :query)) AS rank
FROM rag_document_chunk
WHERE tenant_id = :tenantId
  AND status = 'PUBLISHED'
  AND search_vector @@ websearch_to_tsquery('simple', :query)
ORDER BY rank DESC
LIMIT :limit;
```

`search_vector` là cột `tsvector` được tạo và cập nhật khi nạp tài liệu. `simple` chỉ là cấu hình minh họa; cần chọn cấu hình/ngôn ngữ phù hợp với dữ liệu và cách phân tích từ. PostgreSQL không tự giải quyết đầy đủ bài toán phân đoạn từ tiếng Việt bằng cách chỉ đổi tên cấu hình. Có thể cần tokenizer riêng hoặc một search engine có analyzer phù hợp.

Sau khi nhận kết quả, adapter chuyển mỗi hit thành `Document`:

```java
Document document = Document.builder()
    .id(hit.chunkId())
    .text(hit.content())
    .metadata(Map.of(
        "sourceId", hit.sourceId(),
        "sourceVersion", hit.sourceVersion(),
        "pageNumber", hit.pageNumber(),
        "title", hit.title(),
        "tenantId", hit.tenantId()
    ))
    .build();
```

`hit` trong ví dụ là record do ứng dụng ánh xạ từ kết quả backend. Nên giữ `Document.id` ổn định và bảo toàn metadata định vị để các bước sau có thể tạo citations và kiểm tra quyền. Không đưa toàn bộ raw search hit hoặc trường nội bộ không cần thiết vào prompt.

## 8. Thiết kế analyzer và chỉ mục cho tiếng Việt

Tiếng Việt có đặc điểm dấu thanh và cách viết nhiều âm tiết cách nhau bằng khoảng trắng. Một chuỗi nhiều âm tiết không nhất thiết tương ứng với nhiều từ độc lập. Nếu analyzer tách token chỉ theo dấu cách, các cụm như “hệ điều hành”, “quản lý truy cập” hoặc “xác thực đa yếu tố” có thể được xử lý chưa tối ưu cho tìm kiếm theo cụm hoặc ngữ nghĩa.

Khi thiết kế chỉ mục tiếng Việt:

- Chuẩn hóa Unicode nhất quán, thường dùng NFC, ở cả bước indexing và query.
- Kiểm thử chữ hoa/thường, dấu tiếng Việt, ký tự đặc biệt và các biến thể nhập liệu.
- Đánh giá tokenizer có hỗ trợ phân đoạn từ tiếng Việt hoặc từ điển thuật ngữ chuyên ngành.
- Giữ trường nguyên bản để phrase search và citation không làm thay đổi nội dung gốc.
- Có thể tạo trường tìm kiếm phụ đã chuẩn hóa dấu nếu nghiệp vụ cần tìm cả truy vấn không dấu; không xóa dấu khỏi trường gốc.
- Xử lý riêng acronym, tên class, API, mã lỗi và số hiệu tài liệu bằng trường keyword/exact.
- Chọn stopword list dựa trên tập truy vấn thật; từ thường gặp trong ngôn ngữ có thể mang ý nghĩa trong miền nghiệp vụ.

Không nên mặc định bỏ dấu tiếng Việt trên toàn bộ chỉ mục. Các từ khác dấu có thể mang nghĩa khác nhau; nếu cần tìm không dấu, nên duy trì một trường normalized riêng và đánh giá precision để tránh kết quả nhiễu.

### Trường full-text và trường exact

Một tài liệu có thể có nhiều trường phục vụ mục tiêu khác nhau:

| Trường | Kiểu tìm kiếm | Ví dụ |
|---|---|---|
| `title` | Full-text, có analyzer | Tiêu đề tài liệu |
| `content` | Full-text, có analyzer | Nội dung chunk |
| `sourceId` | Exact/tag/keyword | `policy:POL-ACCESS` |
| `errorCode` | Exact hoặc prefix có kiểm soát | `AUTH-401` |
| `version` | Exact | `v3.2.1` |
| `tenantId` | Exact filter | `tenant-a` |
| `status` | Exact filter | `PUBLISHED` |

Đưa mọi trường vào một analyzer text chung có thể làm hỏng các mã định danh. Ví dụ `AUTH-401` có thể bị tách thành `AUTH` và `401`; nếu cần exact match, hãy giữ trường keyword riêng và truy vấn trường đó bằng phép so khớp chính xác.

## 9. Lọc metadata và kiểm soát quyền truy cập

Full-text search cũng cần filter theo tenant, trạng thái, phân loại và phạm vi người dùng. Không nên tìm trên toàn bộ chỉ mục rồi mới lọc quyền trong ứng dụng, vì nội dung ngoài phạm vi có thể xuất hiện trong log, trace hoặc các bước xử lý trung gian.

Với Redis, `searchByText` nhận `filterExpression` tùy chọn. Filter cần được tạo từ server:

```java
String filter = accessPolicy.filterFor(authenticatedPrincipal);

List<Document> documents = redisVectorStore.searchByText(
    question,
    "content",
    8,
    filter
);
```

`accessPolicy.filterFor(...)` là logic của ứng dụng, không phải API Spring AI. Nó cần kiểm tra tenant, role và access scope từ principal đã xác thực. Nếu không xác định được quyền, hãy từ chối truy vấn hoặc trả tập rỗng theo chính sách fail-closed.

Với Elasticsearch/OpenSearch, điều kiện bảo mật thường được đặt trong phần `filter` của `bool` query để không ảnh hưởng điểm relevance. Với PostgreSQL, điều kiện tenant và status cần nằm trong `WHERE` và được tham số hóa. Không nối trực tiếp input người dùng vào câu SQL hoặc query DSL.

Ngoài truy vấn, phải kiểm tra quyền khi người dùng mở citation. Quyền có thể thay đổi sau khi kết quả đã được truy xuất; endpoint đọc tài liệu gốc cần xác thực lại ở thời điểm mở.

## 10. Kết hợp keyword search và vector search

Hybrid retrieval kết hợp lexical search và semantic search để tận dụng điểm mạnh của cả hai:

- Keyword search tốt với mã định danh, tên riêng, thuật ngữ chính xác và cụm từ.
- Vector search tốt với cách diễn đạt lại, từ đồng nghĩa và câu hỏi ngữ nghĩa.

Một pipeline có thể chạy hai retriever trên cùng câu hỏi:

```mermaid
flowchart TD
    A[Query] --> B[Keyword DocumentRetriever]
    A --> C[VectorStoreDocumentRetriever]
    B --> D[Danh sách lexical hits]
    C --> E[Danh sách semantic hits]
    D --> F[Deduplicate và rank fusion]
    E --> F
    F --> G[DocumentPostProcessor / reranker]
    G --> H[ContextAugmenter]
    H --> I[LLM]
```

Không nên cộng trực tiếp điểm BM25 với cosine similarity nếu chưa chuẩn hóa, vì hai điểm có thang đo và phân bố khác nhau. Một phương pháp phổ biến là Reciprocal Rank Fusion (RRF), kết hợp thứ hạng thay vì điểm gốc:

\[
\operatorname{RRF}(d)=\sum_{r\in R}\frac{1}{k+\operatorname{rank}_r(d)}
\]

Trong đó `R` là các danh sách kết quả từ retriever, `rank` là vị trí tài liệu trong mỗi danh sách và `k` là hằng số làm giảm ảnh hưởng của các vị trí đầu. Sau khi hợp nhất, có thể rerank bằng một model chuyên dụng hoặc một `DocumentPostProcessor` để chọn context cuối.

`ConcatenationDocumentJoiner` trong Spring AI có thể nối danh sách tài liệu từ nhiều query/nguồn và giữ lần xuất hiện đầu tiên khi trùng ID. Nó không đồng nghĩa với RRF. Nếu cần rank fusion, hãy triển khai `DocumentJoiner` phù hợp hoặc hợp nhất/rerank trong một bước riêng.

## 11. Đánh giá chất lượng keyword retrieval

Không nên đánh giá full-text search chỉ bằng việc truy vấn có trả kết quả. Hãy tạo tập truy vấn thực tế và đánh dấu các chunk được kỳ vọng. Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Precision@k | Tỷ lệ kết quả trong top K thực sự liên quan |
| Recall@k | Tỷ lệ bằng chứng liên quan được tìm thấy trong top K |
| MRR | Vị trí của kết quả liên quan đầu tiên |
| nDCG@k | Chất lượng thứ hạng khi có mức độ liên quan khác nhau |
| Zero-result rate | Tỷ lệ truy vấn không có kết quả |
| Exact-match success | Tỷ lệ truy vấn mã/tên chính xác tìm đúng tài liệu |
| p50/p95 latency | Độ trễ truy xuất |

Nên chia bộ đánh giá theo dạng truy vấn:

- Mã lỗi, mã tài liệu, tên class và API.
- Tìm cụm từ nguyên văn hoặc trích dẫn.
- Tìm theo từ đồng nghĩa hoặc diễn đạt tự nhiên.
- Câu hỏi có lỗi gõ, thiếu dấu hoặc viết tắt.
- Câu hỏi tiếng Việt và câu hỏi trộn Việt/Anh.
- Truy vấn có điều kiện tenant, trạng thái và thời gian.

So sánh keyword-only, vector-only và hybrid trên cùng tập câu hỏi. Nếu hybrid tăng Recall nhưng làm giảm Precision hoặc tăng độ trễ quá mức, cần điều chỉnh limit, analyzer, fusion và reranking.

## 12. Quan sát và tối ưu vận hành

Theo dõi từng giai đoạn để biết chất lượng giảm do analyzer, query, index hay bước sau retrieval:

| Nhóm | Thông tin nên theo dõi |
|---|---|
| Query | Query gốc, query đã chuẩn hóa, kiểu truy vấn và trường được tìm (log đã loại dữ liệu nhạy cảm) |
| Index | Số tài liệu/chunk, số term, kích thước index, thời điểm cập nhật và lỗi indexing |
| Retrieval | Số hit, top rank, zero-result rate, filter áp dụng và backend latency |
| Chất lượng | Precision@k, Recall@k, MRR/nDCG và kết quả đánh giá theo nhóm truy vấn |
| Tài nguyên | CPU, heap, cache, queue, I/O và dung lượng index |
| RAG | Số tài liệu sau fusion, số token context, citations hợp lệ và groundedness |

Một số hướng tối ưu:

- Giới hạn số hit lấy từ mỗi retriever trước khi fusion.
- Dùng filter metadata có index và chọn trường tìm kiếm phù hợp.
- Giữ query parser đơn giản cho truy vấn chính xác; chỉ bật fuzzy/prefix khi có nhu cầu.
- Tách trường full-text và exact để tránh analyzer phá mã định danh.
- Dùng analyzer và stopword list phù hợp dữ liệu thật.
- Cập nhật index theo sự kiện hoặc batch có kiểm soát; xóa chunk cũ khi tài liệu bị thu hồi.
- Giới hạn context sau fusion và rerank trước khi gọi LLM.
- Cache kết quả truy vấn chỉ khi cache key bao gồm query, tenant, filter và phiên bản index.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tìm đúng mã lỗi nhưng không tìm được nội dung giải thích | Chỉ tìm exact term hoặc mã nằm trong trường khác | Kết hợp trường mã exact với content full-text và vector retrieval |
| Truy vấn tiếng Việt không dấu trả quá nhiều kết quả | Chuẩn hóa dấu làm mất khác biệt từ | Giữ trường gốc và trường không dấu riêng, đánh giá precision |
| Cụm từ bị tách sai | Analyzer không phù hợp hoặc phrase mode chưa bật | Kiểm tra token stream, analyzer và cấu hình phrase search |
| Kết quả chứa từ nhưng không trả đúng tài liệu | Stopword, stemming hoặc ranking làm thay đổi kết quả | Kiểm tra analyzer ở cả indexing và query, xem top hits và score |
| Không tìm thấy metadata filter | Field chưa được khai báo đúng kiểu hoặc schema cũ | Kiểm tra mapping/schema và tái tạo index nếu cần |
| `searchByText` không có trên biến `VectorStore` | API này thuộc `RedisVectorStore` cụ thể | Inject kiểu cụ thể hoặc bọc trong service adapter |
| Full-text search hoạt động nhưng RAG không có context | Retriever chưa được gắn vào advisor hoặc mapping Document sai | Kiểm tra `DocumentRetriever`, `Document.id`, text và metadata |
| Kết quả lexical và vector có thứ hạng khác nhau | Điểm số khác thang đo | Dùng rank fusion hoặc reranker, không cộng raw scores trực tiếp |
| Tài liệu tenant khác xuất hiện | Filter quyền bị thiếu hoặc sai | Tạo filter server-side, fail closed và kiểm thử tenant isolation |
| Tài liệu đã xóa vẫn xuất hiện | Index chưa nhận sự kiện xóa hoặc cache cũ | Đồng bộ delete/update và vô hiệu hóa cache theo version |

## 14. Quy trình triển khai đề xuất

1. Xác định truy vấn có cần khớp chính xác với mã, tên, cụm từ hay thuật ngữ hay không.
2. Chọn backend có full-text engine và analyzer phù hợp với ngôn ngữ/dữ liệu.
3. Thiết kế trường full-text, trường exact và metadata filter riêng biệt.
4. Lập chỉ mục nội dung chunk cùng `sourceId`, `sourceVersion`, `chunkId`, locator và access metadata.
5. Chọn scoring như BM25 hoặc TF-IDF; cấu hình phrase, stopword và tokenizer theo bộ truy vấn thực tế.
6. Dùng `searchByText` của Redis trong Spring AI 2.1.0 nếu backend là Redis Search; với backend khác, viết adapter `DocumentRetriever` dùng native client.
7. Gắn retriever vào `RetrievalAugmentationAdvisor` và kiểm tra kết quả trả về là `Document` đầy đủ metadata.
8. Áp dụng filter tenant/quyền ở phía server trước khi đưa tài liệu vào prompt.
9. Nếu cần, kết hợp lexical và vector retrieval bằng rank fusion rồi rerank.
10. Đánh giá Precision@k, Recall@k, MRR/nDCG, exact-match success, độ trễ và chi phí.
11. Theo dõi index freshness, cập nhật/xóa tài liệu và cache theo phiên bản nguồn.

Tìm kiếm từ khóa và chỉ mục toàn văn giúp RAG xử lý tốt những truy vấn cần khớp tên, mã và cụm từ cụ thể. Trong Spring AI, `DocumentRetriever` tạo điểm tích hợp thống nhất để đưa kết quả từ search engine hoặc database vào Modular RAG; Redis `searchByText` là một lựa chọn có sẵn cho full-text retrieval trong dòng Spring AI 2.1. Khi thiết kế analyzer đúng ngôn ngữ, giữ trường exact riêng, áp dụng filter quyền và đánh giá trên truy vấn thật, lexical retrieval có thể bổ sung hiệu quả cho vector search và tạo context đáng tin cậy hơn.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference — Redis Vector Store và Text Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI API — DocumentRetriever](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Elasticsearch — Full text queries](https://www.elastic.co/guide/en/elasticsearch/reference/current/full-text-queries.html)
