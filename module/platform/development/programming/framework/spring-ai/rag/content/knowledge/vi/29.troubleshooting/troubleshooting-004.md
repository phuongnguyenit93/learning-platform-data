# Ngưỡng quá cao, topK quá nhỏ hoặc bộ lọc sai kiểu dữ liệu

Một truy vấn RAG có thể trả về quá ít tài liệu dù kho vector đã được nạp dữ liệu. Ba nguyên nhân thường gặp là similarity threshold đặt quá cao, topK quá nhỏ và metadata filter không khớp kiểu dữ liệu thực tế. Các lỗi này dễ bị nhầm với embedding kém hoặc corpus thiếu tài liệu, vì triệu chứng bên ngoài đều là danh sách retrieval rỗng, thiếu bằng chứng hoặc câu trả lời không đầy đủ.

Trong Spring AI, cần chẩn đoán ba tham số theo thứ tự có thể quan sát được: trước hết kiểm tra candidate và score từ vector store; tiếp theo kiểm tra ảnh hưởng của threshold và topK; cuối cùng kiểm tra filter expression, tên trường và kiểu metadata đã được lưu. Thay đổi cả ba cùng lúc khiến khó xác định nguyên nhân. Với dữ liệu nhiều tenant, không được tắt filter quyền trên môi trường production để “thử xem có kết quả không”; hãy dùng corpus test cô lập và principal giả lập.

## 1. Nhận diện ba nhóm lỗi

| Triệu chứng | Nguyên nhân có thể | Dấu hiệu cần tìm |
|---|---|---|
| Không có kết quả hoặc chỉ còn một kết quả | Similarity threshold quá cao | Candidate có score thấp hơn ngưỡng dù nội dung có liên quan |
| Có kết quả nhưng thiếu các đoạn cần thiết | topK quá nhỏ | Bằng chứng liên quan nằm sau vị trí K |
| Truy vấn không trả tài liệu dù bỏ threshold vẫn không có kết quả | Filter sai field, sai kiểu hoặc sai logic | Cùng query có kết quả khi dùng filter test đúng hoặc không dùng filter trong corpus test |
| Chỉ một số tenant hoặc loại tài liệu gặp lỗi | Metadata không nhất quán | Chunk thiếu tenant/version/status hoặc lưu giá trị dưới kiểu khác |
| Số kết quả thay đổi sau khi đổi vector store | Khác biệt pre-filter/post-filter hoặc score mapping | Adapter/provider xử lý filter, threshold và topK khác nhau |
| Retrieval đủ nhưng câu trả lời vẫn thiếu | Context budget, reranker hoặc deduplication | Tài liệu bị loại sau bước vector search |

Ba tham số có quan hệ với nhau. Threshold có thể loại candidate trước hoặc sau khi backend chọn topK; filter có thể được áp dụng trước hoặc sau tìm kiếm tùy provider. Vì vậy, số lượng kết quả cuối không nhất thiết bằng topK.

## 2. Hiểu đúng topK và similarity threshold

topK là số lượng kết quả tối đa mà yêu cầu retrieval muốn nhận. Nếu topK bằng 3, hệ thống không thể trả về bằng chứng ở vị trí thứ 4 trở xuống dù tài liệu đó có liên quan. Trong pipeline có reranker, thường cần candidate topK lớn hơn final topK để reranker có đủ lựa chọn.

Similarity threshold là ngưỡng lọc kết quả theo mức độ tương đồng hoặc relevance score mà adapter cung cấp. Ngưỡng càng cao thường càng nghiêm ngặt, nhưng cách tính score và cách chuyển đổi từ metric của vector database phụ thuộc adapter. Không được mặc định raw cosine distance, inner product hoặc score của mọi provider có cùng chiều và cùng thang đo.

| Tham số | Quá thấp/quá nhỏ | Quá cao/quá lớn |
|---|---|---|
| Threshold | Nhiều kết quả yếu, tăng nhiễu context | Bỏ sót bằng chứng đúng, context rỗng |
| topK | Thiếu bằng chứng, recall thấp | Nhiều tài liệu nhiễu, tốn token và latency |
| Candidate depth trước reranker | Reranker không có đủ ứng viên tốt | Tăng chi phí rerank và xử lý |
| Final topK sau reranker | Không đủ evidence cho câu hỏi nhiều phần | Context có thể vượt token budget |

Đừng chọn threshold chỉ vì một ví dụ có score 0.8 hoặc 0.9. Cần xem phân bố score của query có nhãn relevance, kiểm tra adapter cụ thể và đánh giá precision/recall ở các ngưỡng khác nhau.

## 3. Bắt đầu chẩn đoán bằng một truy vấn có thể tái hiện

Chọn một query đã biết có tài liệu phù hợp trong corpus. Ghi lại các yếu tố sau trước khi thay đổi cấu hình:

- Query gốc và query sau transformation nếu có.
- Tenant/principal và security scope đã xác thực.
- Corpus/index generation và embedding model version.
- Retriever/vector store adapter cùng version.
- Filter expression sau khi server dựng.
- topK, similarity threshold và candidate depth.
- Danh sách kết quả, source ID/version, chunk ID và score nếu adapter cung cấp.
- Số tài liệu sau từng bước filter, threshold, rerank và context selection.

Một query cố định giúp so sánh các lần chạy. Không dùng một câu hỏi mơ hồ hoặc thay đổi ngôn ngữ giữa các lần thử vì query rewrite và embedding có thể làm thay đổi kết quả.

Ví dụ phiếu chẩn đoán:

| Thuộc tính | Giá trị cần ghi |
|---|---|
| query_id | retrieval-debug-017 |
| query | “Điều kiện nào phải đạt trước khi dịch vụ nhận traffic?” |
| tenant | tenant-test |
| index_generation | kb-test-2026-11-28 |
| embedding_model | embedding-v3 |
| filter | tenant_id == tenant-test AND status == PUBLISHED |
| threshold | 0.78 |
| topK | 3 |
| returned_count | 0 |
| expected_source | deployment-guide@v4 |

Các giá trị trong bảng là fixture minh họa. Dùng ID giả lập trong log test; không ghi raw query, source text hoặc định danh người dùng nhạy cảm vào metric label.

## 4. Cô lập threshold trước khi thay đổi topK và filter

Đầu tiên kiểm tra retrieval trên một corpus test có kiểm soát, dùng filter hợp lệ và topK đủ rộng. Hạ threshold về mức baseline theo hợp đồng của adapter để quan sát candidate, sau đó tăng dần và ghi lại số lượng cùng chất lượng kết quả.

Ví dụ cấu hình Spring AI:

```java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(20)
    .similarityThreshold(0.0)
    .filterExpression(filterExpression)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

Đây là baseline chẩn đoán minh họa theo API SearchRequest; hãy xác nhận ý nghĩa threshold và score mapping của đúng Spring AI adapter/provider đang dùng. Một số vector database trả distance, một số adapter chuẩn hóa thành similarity score. Không so sánh trực tiếp score giữa hai provider nếu chưa xác minh cách chuyển đổi.

Nếu baseline trả candidate có liên quan nhưng cấu hình threshold hiện tại không trả chúng, threshold là nguyên nhân có khả năng cao. Nếu baseline vẫn không có candidate, tiếp tục kiểm tra filter, index, embedding và query thay vì giảm threshold mãi.

### Bảng thử threshold

Chạy cùng query, cùng index, cùng filter và topK; chỉ thay threshold:

| Threshold thử | Số kết quả | Số kết quả relevant | Nhận xét |
|---:|---:|---:|---|
| 0.00 | 20 | 8 | Candidate rộng để quan sát |
| 0.45 | 16 | 8 | Giữ đủ evidence, có nhiễu |
| 0.60 | 11 | 7 | Có thể phù hợp sau khi đánh giá thêm |
| 0.75 | 3 | 2 | Một evidence quan trọng đã bị loại |
| 0.88 | 0 | 0 | Ngưỡng quá nghiêm ngặt với query này |

Số liệu trên chỉ minh họa cách đọc kết quả, không phải khuyến nghị threshold chung. Cần đánh giá nhiều query và nhiều nhóm intent; một ngưỡng phù hợp cho câu hỏi định nghĩa có thể quá cao với query dài, đa ngôn ngữ hoặc câu hỏi troubleshooting.

## 5. Chọn threshold bằng dữ liệu đánh giá

Threshold nên được chọn trên development/validation set có relevance judgments. Với mỗi query, chạy retrieval ở nhiều ngưỡng và tính các metric:

- Recall@k hoặc Evidence Recall@k để xem có giữ được các tài liệu cần thiết.
- Precision@k để đo mức nhiễu trong danh sách.
- MRR/nDCG để đo vị trí các kết quả liên quan.
- Empty-result rate để phát hiện query bị loại hết.
- Context token count và latency để đánh giá chi phí.

Không tối ưu precision bằng cách tăng threshold đến mức bỏ mất bằng chứng quan trọng. Với RAG, false negative có thể khiến model không có căn cứ trả lời; false positive có thể đưa tài liệu nhiễu vào prompt. Cần chọn trade-off theo mức độ rủi ro và kiểu câu hỏi.

Nên báo cáo theo slice:

| Nhóm query | Vì sao cần tách |
|---|---|
| Câu hỏi ngắn/định nghĩa | Query thường có tín hiệu ngữ nghĩa trực tiếp |
| Câu hỏi dài/nhiều điều kiện | Embedding có thể phân tán trọng tâm |
| Mã lỗi/API/identifier | Exact token hoặc keyword search có thể quan trọng hơn similarity |
| Tiếng Việt và đa ngôn ngữ | Chất lượng embedding và normalization có thể khác |
| Follow-up hội thoại | Query rewrite và history ảnh hưởng score |
| Câu hỏi nhiều nguồn | Cần đủ nhiều evidence thay vì một kết quả đầu tiên |

Nếu các nhóm có phân bố score khác nhau, một threshold toàn cục có thể không phù hợp. Có thể cân nhắc threshold theo loại truy vấn hoặc retriever, nhưng policy phải đơn giản, được kiểm thử và không làm giảm khả năng giải thích.

## 6. Chẩn đoán topK quá nhỏ

Nếu retrieval có một hoặc hai kết quả đúng nhưng câu trả lời vẫn thiếu thông tin, kiểm tra xem bằng chứng cần thiết có nằm ngoài topK hay không. Tăng topK trong môi trường test, giữ nguyên threshold/filter và quan sát thứ hạng.

Ví dụ:

| topK | Kết quả relevant trong danh sách | Evidence cần thiết có đủ? |
|---:|---:|---|
| 2 | 2 | Không, thiếu đoạn rollback |
| 5 | 4 | Có, đủ các điều kiện chính |
| 10 | 6 | Có, nhưng thêm tài liệu ít liên quan |
| 20 | 7 | Coverage tăng ít, context nhiễu và tốn token hơn |

Nếu tăng topK làm xuất hiện các chunk có evidence cần thiết, topK ban đầu quá nhỏ. Nếu kết quả vẫn thiếu, có thể query transformation, filter, embedding hoặc index đang có vấn đề.

### Phân biệt candidate topK và final topK

Trong pipeline có reranker, cần cấu hình hai giới hạn:

- Candidate topK: số lượng kết quả retriever chuyển cho reranker.
- Final topK: số lượng tài liệu được chọn sau rerank để đưa vào context.

Ví dụ candidate topK 30, final topK 6. Nếu candidate topK chỉ bằng 3, reranker không thể chọn một chunk tốt ở vị trí thứ 4. Nếu final topK quá lớn, context có thể vượt token budget và làm giảm chất lượng generation.

Không chỉ tăng topK để sửa mọi lỗi. Khi tăng, theo dõi số token context, độ trễ, chi phí rerank và mức độ trùng lặp. Cần deduplicate các chunk cùng nguồn và ưu tiên đa dạng evidence khi câu hỏi yêu cầu nhiều phần.

## 7. Kiểm tra filter sai field hoặc sai kiểu dữ liệu

Metadata filter thường gây ra kết quả rỗng dù vector search có thể tìm được nội dung liên quan. Nguyên nhân thường nằm ở tên field, kiểu dữ liệu, giá trị hoặc logic biểu thức.

Ví dụ metadata thực tế:

```json
{
  "tenant_id": "tenant-a",
  "status": "PUBLISHED",
  "revision": 12,
  "is_public": true,
  "published_at_epoch": 1795824000
}
```

Filter phải dùng đúng tên và đúng kiểu:

| Field | Kiểu thực tế | Điều kiện đúng ví dụ | Điều kiện dễ sai |
|---|---|---|---|
| tenant_id | String | tenant_id == "tenant-a" | tenant_id == tenant-a không có quote |
| status | String | status == "PUBLISHED" | status == true |
| revision | Number | revision >= 12 | revision >= "12" |
| is_public | Boolean | is_public == true | is_public == "true" |
| published_at_epoch | Number | published_at_epoch >= 1795824000 | So sánh với chuỗi ISO nếu field là number |

Một field có thể được lưu thành string trong vector store dù ứng dụng ban đầu tạo metadata dạng number. Hãy kiểm tra schema và giá trị thực tế đã được ghi vào backend, không chỉ kiểm tra object Document trước indexing.

### Các lỗi kiểu dữ liệu thường gặp

- Số nguyên được lưu thành chuỗi: "12" thay vì 12.
- Boolean được lưu thành chuỗi: "true" thay vì true.
- Timestamp có lúc là epoch seconds, lúc là epoch milliseconds hoặc ISO-8601 string.
- Một field có tài liệu lưu null, tài liệu khác không có field.
- Tags là list ở nguồn nhưng bị flatten thành chuỗi phân cách dấu phẩy.
- Tên metadata không nhất quán: tenantId, tenant_id và tenant.
- Giá trị status khác chữ hoa/thường: PUBLISHED, Published, published.

Không nên dựa vào việc một backend tự ép kiểu. Cách chuyển đổi có thể khác giữa provider hoặc version và có thể làm query lỗi hoặc không match.

## 8. Dùng FilterExpressionBuilder để tránh ghép chuỗi tùy tiện

Spring AI hỗ trợ biểu diễn filter qua FilterExpression và FilterExpressionBuilder. Dùng builder với giá trị có kiểu giúp code dễ đọc và giảm lỗi quote/format khi dựng điều kiện.

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filterExpression = new FilterExpressionBuilder()
    .eq("tenant_id", tenantId)
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("is_public", true)
    .and()
    .gte("revision", 12)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(15)
    .similarityThreshold(0.0)
    .filterExpression(filterExpression)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Ví dụ minh họa kiểu dữ liệu mong muốn. Hãy kiểm tra import/package và các operator được hỗ trợ trong đúng phiên bản Spring AI và vector store adapter. Không phải mọi backend đều hỗ trợ mọi toán tử hoặc mọi kiểu metadata. Nếu backend không hỗ trợ biểu thức đó, adapter có thể báo lỗi hoặc giới hạn khả năng filter.

Không nối trực tiếp giá trị do người dùng gửi vào filter expression string. Tenant và ACL phải lấy từ security context phía server; các giá trị query nghiệp vụ cần được validate theo schema. Filter builder không thay thế authorization.

## 9. Kiểm tra tên field, operator và logic AND/OR

Một filter có thể hợp lệ về cú pháp nhưng sai logic:

```text
tenant_id == "tenant-a" AND status == "PUBLISHED" OR is_public == true
```

Nếu không có ngoặc, cách nhóm AND/OR phụ thuộc precedence của parser/backend. Biểu thức trên có thể cho phép tài liệu public của tenant khác lọt vào tập kết quả nếu policy dự kiến yêu cầu tenant-a cho mọi trường hợp.

Hãy viết rõ nhóm điều kiện:

```text
(tenant_id == "tenant-a") AND
(status == "PUBLISHED" OR is_public == true)
```

Đây chỉ là ví dụ logic; với dữ liệu nhiều tenant, không được để nhánh OR mở rộng ra ngoài phạm vi tenant trừ khi policy cho phép công khai xuyên tenant. Cần có test negative xác minh một tài liệu tenant-b không bao giờ xuất hiện.

Kiểm tra thêm:

- Field có được index/filterable trong backend không?
- Field có đúng tên và đúng case không?
- Operator eq, in, gte, lte có được adapter hỗ trợ không?
- Giá trị list/array có đúng schema và đúng toán tử không?
- Biểu thức có dùng ngoặc khi trộn AND/OR không?
- Field có tồn tại trên mọi chunk hay chỉ trên Document gốc?
- Filter được áp trước retrieval hay sau retrieval?

## 10. Phân biệt pre-filter và post-filter

Một số vector store áp metadata filter trước khi tìm kiếm vector; một số cách triển khai có thể tìm candidate trước rồi lọc sau. Hành vi cụ thể phụ thuộc backend, index và adapter.

| Cách áp dụng | Ảnh hưởng |
|---|---|
| Pre-filter | Chỉ tìm trong tập document thỏa điều kiện; có thể trả đủ topK trong phạm vi đó nếu đủ dữ liệu |
| Post-filter | Tìm candidate toàn cục rồi loại các document không khớp; kết quả cuối có thể ít hơn topK dù còn tài liệu hợp lệ ở ngoài candidate pool |

Ví dụ post-filter: vector search lấy 10 candidate toàn corpus; chỉ 2 candidate thuộc tenant hiện tại nên kết quả còn 2. Trong khi đó, có thể còn nhiều tài liệu tenant hiện tại ở vị trí thấp hơn nhưng chưa lọt candidate pool.

Không được bỏ filter quyền để tăng số kết quả. Hãy xác minh provider hỗ trợ pre-filter đúng cách, tăng candidate depth trong phạm vi đã lọc hoặc dùng backend/query strategy phù hợp. Nếu filter được thực hiện ở ứng dụng sau khi truy xuất, phải đảm bảo dữ liệu ngoài quyền không đi vào prompt, log hoặc cache.

## 11. Kiểm tra metadata trên chính các chunk đã index

Metadata có thể đúng trên Document gốc nhưng mất hoặc sai sau chunking, mapping, serialization hay ingestion retry.

Với một source test, kiểm tra:

1. Document đầu vào có đủ tenant_id, source_id, source_version, status và các field filter cần dùng.
2. Sau splitter, mọi chunk giữ các metadata nguồn bắt buộc.
3. Sau writer, backend lưu đúng kiểu dữ liệu và tên field.
4. Sau đọc lại hoặc truy vấn metadata, giá trị vẫn đúng.
5. Khi cập nhật source, chunk cũ được xóa hoặc đánh dấu inactive theo version policy.

Không chỉ kiểm tra một chunk. Một tài liệu dài có thể có chunk đầu mang metadata đầy đủ nhưng các chunk sau thiếu trường do custom transformer hoặc writer mapping.

Ví dụ test metadata ở bước chunking:

```java
@Test
void everyChunkRetainsTypedFilterMetadata() {
    Document source = new Document(longText(), Map.of(
        "tenant_id", "tenant-a",
        "status", "PUBLISHED",
        "revision", 12,
        "is_public", true
    ));

    List<Document> chunks = splitter.apply(List.of(source));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        Map<String, Object> metadata = chunk.getMetadata();
        assertThat(metadata.get("tenant_id")).isEqualTo("tenant-a");
        assertThat(metadata.get("status")).isEqualTo("PUBLISHED");
        assertThat(metadata.get("revision")).isInstanceOf(Number.class);
        assertThat(metadata.get("is_public")).isEqualTo(true);
    });
}
```

Đây là test cho output splitter. Cần có integration test với vector store để xác nhận metadata không bị đổi kiểu khi serialize hoặc ghi index.

## 12. Quy trình cô lập nguyên nhân theo từng bước

Thực hiện trên corpus test hoặc môi trường an toàn có dữ liệu giả:

1. Chạy query với filter hợp lệ, threshold baseline và topK đủ rộng; lưu candidate/score.
2. Giữ nguyên query/filter/topK, thay threshold để xem kết quả nào bị loại.
3. Khôi phục threshold baseline, giữ filter và thay topK để xem evidence nằm ngoài cutoff hay không.
4. Giữ query/threshold/topK, kiểm tra từng filter field riêng lẻ.
5. So sánh filter builder với filter expression string tương đương nếu adapter hỗ trợ cả hai.
6. Kiểm tra kiểu metadata đã lưu trong backend, không chỉ trong object Java.
7. Kiểm tra pre-filter/post-filter và giới hạn candidate pool của provider.
8. Chạy lại full pipeline gồm reranker và context selection để xác định tài liệu bị mất ở bước nào.

Không chạy truy vấn không filter trên dữ liệu thật để điều tra lỗi tenant. Nếu cần baseline không filter, chỉ dùng collection test có dữ liệu tổng hợp, không có dữ liệu nhạy cảm và không kết nối với nguồn production.

## 13. Ma trận chẩn đoán nhanh

| Kết quả quan sát | Nguyên nhân có khả năng | Bước tiếp theo |
|---|---|---|
| Không filter, threshold baseline có kết quả; thêm filter thì rỗng | Field/type/value hoặc logic filter sai | Kiểm tra metadata backend và test từng điều kiện |
| Threshold baseline có kết quả; threshold hiện tại rỗng | Threshold quá cao hoặc score mapping khác giả định | Xem score distribution và hiệu chỉnh trên validation |
| Tăng topK làm xuất hiện evidence bị thiếu | topK ban đầu quá nhỏ | Tăng candidate depth có kiểm soát, đánh giá cost/context |
| Vector search có kết quả nhưng sau reranker rỗng | Reranker threshold hoặc mapping score sai | Log candidate và score trước/sau rerank |
| Filter đúng trên một provider nhưng sai trên provider khác | Khác biệt adapter/operator/type/pre-filter | Viết contract test riêng cho từng backend |
| Một số chunk không có tenant/status | Metadata không được kế thừa hoặc writer mapping lỗi | Sửa ingestion, reindex và kiểm tra coverage |
| Retrieval có kết quả nhưng context rỗng | Context selector/token budget/allow-empty policy | Kiểm tra số document sau từng bước augmentation |
| Cache hit trả kết quả cũ | Cache key thiếu ACL/index/pipeline revision | Sửa key, invalidation và re-authorization |

## 14. Ví dụ test hồi quy cho threshold và topK

Nên dùng qrels nhỏ với expected source/chunk ID để bảo đảm thay đổi cấu hình không làm mất bằng chứng quan trọng.

```java
@Test
void thresholdAndTopKKeepRequiredEvidence() {
    SearchRequest request = SearchRequest.builder()
        .query("Điều kiện trước khi nhận traffic là gì?")
        .topK(10)
        .similarityThreshold(0.0)
        .filterExpression(testTenantFilter())
        .build();

    List<Document> results = vectorStore.similaritySearch(request);
    Set<String> sourceIds = results.stream()
        .map(doc -> (String) doc.getMetadata().get("source_id"))
        .collect(Collectors.toSet());

    assertThat(sourceIds).contains("deployment-guide");
}
```

Test trên chỉ xác minh source bắt buộc xuất hiện ở baseline. Một test riêng nên kiểm tra cấu hình production threshold/topK hiện hành cũng giữ được evidence. Nếu test chỉ dùng threshold 0.0, nó không phát hiện threshold production quá cao.

Đối với threshold, có thể chạy một tập query có nhãn và assert các metric nằm trong giới hạn chấp nhận. Tránh assert score tuyệt đối của một backend nếu score mapping không ổn định giữa version; thay vào đó, kiểm tra ranking, relevant result và metric trên cùng provider/version đã pin.

## 15. Kiểm tra filter bằng dữ liệu có kiểu rõ ràng

Tạo fixture gồm tài liệu thuộc tenant-a và tenant-b, trạng thái PUBLISHED/DRAFT, revision số và is_public boolean. Kiểm tra:

| Query filter | Kết quả mong đợi |
|---|---|
| tenant-a AND PUBLISHED | Chỉ tài liệu đã publish của tenant-a |
| tenant-a AND revision >= 10 | Chỉ tài liệu tenant-a có revision số từ 10 |
| tenant-a AND is_public == true | Chỉ tài liệu public trong phạm vi tenant-a nếu policy yêu cầu tenant isolation |
| tenant-b | Không xuất hiện trong kết quả của principal tenant-a |
| status == "published" | Không match PUBLISHED nếu backend so sánh phân biệt hoa/thường |
| revision >= "10" | Bị từ chối hoặc không match nếu field là Number; không phụ thuộc implicit cast |

Nếu ứng dụng cho phép public document dùng chung giữa tenant, hãy mô hình hóa điều đó bằng policy rõ ràng và test riêng. Không dùng một nhánh OR chung chung khiến tài liệu public vô tình bỏ qua trạng thái, nguồn hoặc các điều kiện khác.

## 16. Xử lý khi retrieval trả rỗng

Không nên để model tự điền câu trả lời khi context rỗng hoặc toàn bộ candidate đã bị loại. Khi retrieval không tìm thấy bằng chứng:

- Trả lời rõ rằng kho tài liệu hiện tại chưa cung cấp đủ bằng chứng.
- Có thể hỏi người dùng làm rõ query nếu câu hỏi mơ hồ.
- Có thể đề xuất nguồn hoặc phạm vi khác chỉ khi người dùng có quyền truy cập.
- Ghi nhận reason code như NO_CANDIDATES, FILTER_NO_MATCH, THRESHOLD_REJECTED hoặc INDEX_NOT_READY.
- Không tự động bỏ tenant/ACL filter hoặc hạ threshold production mà không có policy.
- Không dùng context cache hoặc answer cache cũ để che lấp retrieval failure.

Trong Spring AI, context augmenter có thể được cấu hình để xử lý trường hợp context rỗng theo policy. Cần quyết định rõ ứng dụng muốn từ chối generation, trả thông báo không đủ dữ liệu hay dùng fallback đã kiểm soát. Không để một câu trả lời tự tin được tạo từ lịch sử hoặc kiến thức mô hình khi sản phẩm yêu cầu grounded answer.

## 17. Quan sát retrieval để lần sau tìm nguyên nhân nhanh hơn

Ghi số liệu theo từng giai đoạn, tránh chỉ log tổng số kết quả cuối:

| Metric/log field | Ý nghĩa |
|---|---|
| retrieval_candidate_count | Số candidate từ vector/keyword store |
| retrieval_after_filter_count | Số candidate sau filter nếu đo được riêng |
| retrieval_after_threshold_count | Số kết quả sau threshold |
| retrieval_after_rerank_count | Số kết quả sau reranker |
| context_document_count | Số tài liệu thực sự đưa vào context |
| requested_top_k / candidate_top_k / final_top_k | Các cutoff ở từng tầng |
| threshold_config | Ngưỡng và adapter/config version |
| filter_schema_version | Phiên bản metadata/filter policy |
| empty_result_reason | Lý do trả rỗng theo stage |
| score histogram | Phân bố score đã được chuẩn hóa theo adapter |
| query/index/pipeline version | Khả năng tái hiện kết quả |

Không đưa raw query, source text, tenant ID hoặc user ID có độ cardinality cao vào metric label. Có thể dùng trace ID và identifier giả danh trong log có quyền truy cập hạn chế. Với score, ghi rõ provider, metric và adapter version để người đọc không so sánh nhầm các thang đo.

## 18. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đặt threshold cao theo một query mẫu | Nhiều nhóm query bị rỗng | Chọn ngưỡng trên validation có nhãn |
| Nghĩ score mọi vector store cùng thang đo | Chọn sai threshold | Kiểm tra score mapping của adapter/provider |
| topK bằng final context count | Reranker thiếu candidate tốt | Tách candidate topK và final topK |
| Tăng topK mà không theo dõi token | Context quá lớn, tăng latency/cost | Đo context budget và rerank/deduplicate |
| Filter so sánh number với string | Không match hoặc backend báo lỗi | Chuẩn hóa metadata schema và test kiểu |
| Field metadata thiếu trên một số chunk | Chỉ một phần tài liệu được truy xuất | Validate metadata trước writer và reindex |
| OR làm bỏ qua tenant condition | Rò rỉ cross-tenant | Dùng ngoặc và test negative theo tenant |
| Dùng filter string ghép từ input | Lỗi quote hoặc filter injection | Dùng expression builder và validate value |
| Chỉ test object Document trước index | Không phát hiện backend serialize sai kiểu | Integration test đọc/truy vấn metadata thực tế |
| Tắt filter production để debug | Có thể truy xuất dữ liệu ngoài quyền | Dùng fixture cô lập và principal test |
| Không phân biệt retrieval rỗng với context rỗng | Tìm sai tầng gây lỗi | Đếm kết quả sau từng bước pipeline |

## 19. Quy trình khắc phục có kiểm soát

1. Chọn query và corpus fixture có kết quả mong đợi.
2. Ghi lại principal, tenant, index generation, embedding version, filter, threshold và topK.
3. Chạy baseline an toàn với filter test hợp lệ và threshold baseline để quan sát candidate.
4. Thay riêng threshold, đo số lượng và relevance của candidate bị loại.
5. Khôi phục threshold, thay riêng topK và kiểm tra evidence ở ngoài cutoff.
6. Kiểm tra từng filter field, operator, kiểu dữ liệu và logic AND/OR.
7. Xác minh metadata sau chunking và sau khi ghi vector store.
8. Kiểm tra pre-filter/post-filter cùng hành vi của adapter/provider.
9. Chạy lại reranker/context selection và đo số document thực sự vào prompt.
10. Chọn threshold/topK trên validation set, ghi pipeline version và thêm regression test.
11. Triển khai canary, theo dõi empty-result rate, recall, latency, token và chi phí.
12. Giữ tenant/ACL enforcement trong mọi lần chạy; không dùng bỏ filter quyền làm phương pháp chẩn đoán production.

## 20. Checklist trước khi kết luận đã sửa lỗi

- Query có thể tái hiện và corpus/index snapshot đã được cố định.
- Score được hiểu theo đúng adapter/provider và vector metric.
- Threshold được chọn từ dữ liệu validation, không từ một ví dụ đơn lẻ.
- Candidate topK và final topK được cấu hình riêng khi có reranker.
- Metadata field name, type, value và index schema khớp với filter.
- Filter expression có ngoặc và test AND/OR rõ ràng.
- Tenant/ACL filter được tạo từ security context phía server.
- Metadata đúng trên tất cả chunk và trong vector store thực tế.
- Pre-filter/post-filter behavior đã được xác minh.
- Số kết quả sau retrieval, threshold, rerank và context selection được quan sát riêng.
- Empty context không dẫn đến câu trả lời thiếu bằng chứng.
- Regression tests bao phủ threshold, topK, typed filter và cross-tenant negative case.

Threshold, topK và metadata filter đều có thể làm thay đổi tập bằng chứng của RAG. Hãy cô lập từng yếu tố bằng một query có thể tái hiện, quan sát kết quả ở từng giai đoạn và kiểm tra metadata đã lưu trong vector store. Hiệu chỉnh bằng bộ đánh giá có nhãn, đồng thời giữ nguyên tenant và ACL enforcement trong mọi môi trường.

## Tài liệu tham khảo

- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI API — SearchRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
