# Xử lý độ trễ hiển thị của chỉ mục và xác minh dữ liệu sau ghi

Một lệnh ghi vector có thể trả về thành công nhưng truy vấn tìm kiếm ngay sau đó vẫn chưa thấy tài liệu vừa thêm. Tình huống này thường xuất hiện khi backend dùng cơ chế refresh, xử lý cập nhật bất đồng bộ, đồng bộ replica hoặc duy trì snapshot đọc. Đây không nhất thiết là mất dữ liệu; có thể dữ liệu đã được chấp nhận hoặc lưu bền vững nhưng chưa đi qua bước làm cho nó có thể tìm kiếm.

Trong ứng dụng Spring AI, cần phân biệt rõ ba kết quả: **yêu cầu ghi đã được chấp nhận**, **dữ liệu đã được backend áp dụng**, và **dữ liệu đã xuất hiện trên đường truy vấn mà ứng dụng sử dụng**. VectorStore.add() cung cấp một abstraction thống nhất cho thao tác ghi Document, nhưng mỗi backend có quy tắc visibility riêng. Bài học này trình bày cách thiết kế read-after-write, xác minh dữ liệu sau ghi và xử lý độ trễ hiển thị mà không tạo tải refresh hoặc retry không cần thiết.

## 1. Phân biệt write acknowledgment và search visibility

Một bản ghi RAG thường đi qua nhiều bước trước khi người dùng có thể tìm thấy nó:

1. Nguồn chuẩn lưu tài liệu hoặc revision mới.
2. Ingestion pipeline trích xuất nội dung, chuẩn hóa và chia chunk.
3. EmbeddingModel tạo vector cho từng chunk.
4. Ứng dụng gửi Document/embedding tới VectorStore.
5. Backend nhận thao tác, ghi log hoặc lưu dữ liệu và xử lý các cập nhật nội bộ.
6. Index/segment/replica được cập nhật theo cơ chế của backend.
7. Search path có thể nhìn thấy dữ liệu mới.
8. Ứng dụng xác minh đúng ID, revision, metadata và kết quả truy xuất.

~~~mermaid
flowchart TD
    A["Source document / revision"] --> B["Extract + chunk"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore.add / upsert"]
    D --> E["Write accepted / acknowledged"]
    E --> F["Backend applies write"]
    F --> G["Refresh / consistency / commit"]
    G --> H["Visible to search"]
    H --> I["Verify ID + revision + payload"]
    I --> J["Mark SEARCHABLE"]
~~~

Các mốc này không đồng nghĩa với nhau:

| Mốc | Ý nghĩa | Có thể tìm kiếm ngay không? |
|---|---|---|
| RECEIVED | Ứng dụng hoặc queue nhận yêu cầu ingest. | Chưa. |
| EMBEDDED | Đã tạo vector cho chunk. | Chưa. |
| ACKNOWLEDGED | Backend xác nhận đã nhận hoặc ghi nhận thao tác. | Tùy backend; không mặc định. |
| APPLIED | Backend đã áp dụng thao tác vào trạng thái dữ liệu của nó. | Có thể vẫn cần refresh/consistency barrier. |
| SEARCHABLE | Truy vấn trên read path mục tiêu đã nhìn thấy bản ghi. | Có. |
| VERIFIED | Ứng dụng đã kiểm tra ID, revision và nội dung/metadata mong đợi. | Có, tại thời điểm xác minh. |

Ví dụ, một API trả HTTP 200 sau khi nhận event vào queue chỉ xác nhận event đã được nhận. Nó không chứng minh embedding đã tạo xong hoặc vector đã được ghi. Tương tự, một backend có thể xác nhận write bền vững trong WAL nhưng chưa đưa thay đổi vào cấu trúc mà search đang đọc.

Hãy đặt tên trạng thái theo điều mà hệ thống thực sự đã xác nhận. Nếu chỉ có write acknowledgment, không trả lời người dùng rằng tài liệu đã có thể tìm kiếm.

## 2. Read-after-write là yêu cầu nghiệp vụ

Read-after-write nghĩa là sau khi một thao tác ghi được xác nhận, một lần đọc tiếp theo trong phạm vi đã cam kết phải nhìn thấy thay đổi đó. Mức đảm bảo cần thiết phụ thuộc vào nghiệp vụ.

| Tình huống | Mức đảm bảo phù hợp |
|---|---|
| Người dùng tải tài liệu lên rồi lập tức hỏi về tài liệu đó | Cần xác nhận searchable trước khi báo hoàn tất, hoặc hiển thị trạng thái đang lập chỉ mục. |
| Ingest hàng nghìn tài liệu ban đêm | Có thể chấp nhận eventual visibility và xác minh theo batch. |
| Cập nhật chính sách hoặc tài liệu bị thu hồi | Cần đảm bảo dữ liệu cũ không tiếp tục xuất hiện sau khi hệ thống xác nhận hoàn tất. |
| Gợi ý sản phẩm hoặc nội dung không quan trọng | Có thể chấp nhận một khoảng staleness nhỏ để giữ latency thấp. |
| Kiểm thử integration | Nên dùng chế độ consistency nghiêm ngặt hoặc chờ visibility để tránh test chập chờn. |

Hãy xác định SLO cho thời gian từ write acknowledgment đến search visibility. Ví dụ, một hệ thống có thể yêu cầu 99% tài liệu mới xuất hiện trong 3 giây. Đây là mục tiêu minh họa; ngưỡng thật cần dựa trên backend, tải và trải nghiệm sản phẩm.

Không phải mọi request đều cần read-after-write đồng bộ. Nếu ứng dụng bắt buộc mọi lần ghi đều refresh hoặc chờ replica đồng bộ, throughput có thể giảm đáng kể. Chọn mức đảm bảo theo từng luồng nghiệp vụ thay vì áp dụng mức mạnh nhất cho toàn bộ ingestion.

## 3. Spring AI VectorStore bảo đảm điều gì?

Spring AI cung cấp VectorStore cho các thao tác như add, delete, similaritySearch và các capability khác tùy implementation. VectorStoreRetriever cung cấp bề mặt chỉ đọc. Ứng dụng có thể giữ logic nghiệp vụ tương đối độc lập với backend khi chỉ cần các thao tác vector chung.

Tuy vậy, abstraction chung không định nghĩa một tham số visibility portable như refresh=wait_for, wait=true hay consistencyLevel=SESSION. Các tùy chọn này thuộc giao thức và khả năng của backend. Khi cần kiểm soát chi tiết, Spring AI cho phép một số implementation truy cập native client qua getNativeClient(); cần kiểm tra tài liệu và phiên bản adapter đang sử dụng.

Điều này dẫn đến một nguyên tắc thiết kế:

- Dùng VectorStore cho luồng ghi/đọc thông thường.
- Định nghĩa trạng thái nghiệp vụ độc lập với response cụ thể của backend.
- Dùng adapter hoặc native client khi cần một visibility guarantee đặc thù.
- Viết integration test trên đúng backend và phiên bản production.

Không giả định vectorStore.add(documents) có cùng ý nghĩa với việc dữ liệu đã xuất hiện trên mọi search replica. Cần đọc semantics của backend trước khi quyết định lúc nào trả trạng thái hoàn tất.

## 4. Xác định chính xác đường đọc cần được xác minh

Một write có thể nhìn thấy ở một đường đọc nhưng chưa nhìn thấy ở đường đọc khác. Trước khi điều tra, hãy xác định:

- Ứng dụng ghi vào collection/index/table nào?
- Search service đọc từ backend, cluster, replica hoặc alias nào?
- Query có đi qua cache, search gateway hoặc read replica không?
- Query có áp dụng tenant/category/status filter không?
- Search dùng cùng embedding model, dimension và metric với dữ liệu vừa ghi không?
- Tài liệu có bị loại bởi similarity threshold hoặc Top K không?

Ví dụ, ingestion ghi vào index knowledge-v2 nhưng search alias knowledge-current vẫn trỏ tới knowledge-v1. Refresh knowledge-v2 không làm tài liệu xuất hiện qua alias cũ. Đây là lỗi routing/index version, không phải refresh delay.

Hãy phân biệt ba phép kiểm tra:

1. **Backend lookup:** tìm chính xác document/point theo ID để biết dữ liệu đã tồn tại ở backend hay chưa.
2. **Search visibility:** tìm qua đúng API search và filter mà ứng dụng production sử dụng.
3. **Retrieval quality:** kiểm tra nội dung có xuất hiện trong Top K và thứ hạng có phù hợp hay không.

Một bản ghi có thể vượt qua backend lookup nhưng chưa qua search visibility. Nó cũng có thể đã searchable nhưng không nằm trong Top K của một câu hỏi cụ thể vì ranking, filter hoặc threshold.

## 5. So sánh cơ chế visibility giữa các backend

| Backend | Vì sao search có thể chưa thấy dữ liệu? | Cơ chế chờ/xác minh thường dùng |
|---|---|---|
| PostgreSQL + PGvector | Transaction chưa commit, read transaction giữ snapshot cũ, đọc qua replica có lag. | Commit transaction; đọc ở transaction/snapshot phù hợp; kiểm tra ID/metadata bằng SQL. |
| Elasticsearch | Indexing đã được xác nhận nhưng chưa có refresh làm thay đổi searchable. | refresh=wait_for; refresh=true chỉ khi thực sự cần ép refresh. |
| OpenSearch | Gần giống Elasticsearch: refresh interval quyết định khi nào thay đổi xuất hiện trong search. | refresh=wait_for; hạn chế refresh cưỡng bức. |
| Qdrant | Write được acknowledge nhưng update worker chưa áp dụng xong. | wait=true; kiểm tra operation và point bằng ID. |
| Milvus | Query node/replica chưa đạt timestamp yêu cầu; consistency level cho phép staleness. | Strong, Session, Bounded hoặc Eventually theo yêu cầu. |

Không áp dụng một mẹo như Thread.sleep(1000) cho mọi backend. Thời gian visibility phụ thuộc refresh interval, queue, replica, transaction, tải và cấu hình. Dùng tín hiệu do backend cung cấp hoặc kiểm tra có giới hạn thời gian.

## 6. PostgreSQL và PGvector: commit quyết định khả năng đọc giữa transaction

PGvector lưu vector trong bảng PostgreSQL. Với thao tác SQL thông thường, không có bước refresh kiểu search engine để đưa row vào một inverted/search segment. Điểm cần kiểm tra là transaction đã commit hay chưa và query đang chạy trong snapshot nào.

Ở mức READ COMMITTED, mặc định của PostgreSQL, một câu SELECT nhìn thấy những row đã commit trước khi câu lệnh bắt đầu. Một transaction cũng nhìn thấy thay đổi do chính nó thực hiện, kể cả khi chưa commit. Transaction khác không nhìn thấy dữ liệu chưa commit.

Với REPEATABLE READ, các câu lệnh trong cùng transaction dùng snapshot được thiết lập tại câu lệnh đầu tiên cần snapshot. Nếu snapshot đó được tạo trước khi một transaction ghi commit, transaction đọc có thể tiếp tục không nhìn thấy row mới cho đến khi kết thúc và bắt đầu transaction mới.

Ví dụ:

~~~sql
BEGIN;

INSERT INTO vector_store (id, content, metadata, embedding)
VALUES (
    '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001',
    'Tài liệu hướng dẫn vận hành vector store',
    '{"sourceId":"guide-01","revision":7}'::json,
    '[0.12, 0.34, 0.56]'::vector
);

-- Transaction hiện tại có thể đọc thay đổi do chính nó ghi.
SELECT id, content
FROM vector_store
WHERE id = '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001';

COMMIT;
~~~

Sau COMMIT, transaction mới ở primary có thể đọc row theo quy tắc isolation. Nếu ứng dụng đọc qua PostgreSQL replica, cần tính thêm replication lag; commit ở primary không có nghĩa replica đã replay WAL đến cùng vị trí.

### 6.1. Kiểm tra row sau khi ghi

~~~sql
SELECT
    id,
    metadata ->> 'sourceId' AS source_id,
    metadata ->> 'revision' AS revision,
    vector_dims(embedding) AS dimensions
FROM vector_store
WHERE id = '2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001';
~~~

Truy vấn này xác minh row và dimension. Nếu cần kiểm tra semantic retrieval, chạy thêm câu truy vấn tương đồng bằng đúng operator class và filter mà ứng dụng sử dụng.

### 6.2. Chú ý ranh giới @Transactional

Nếu một service có @Transactional gọi vectorStore.add() qua PgVectorStore, lệnh ghi có thể nằm trong transaction đang mở. Một câu query trong cùng transaction có thể nhìn thấy row do chính transaction ghi; request khác chỉ nhìn thấy sau commit.

Không phát event SEARCHABLE trước khi transaction chứa thao tác ghi commit thành công. Nếu cần phát sự kiện sau commit, dùng transaction synchronization hoặc transactional outbox để tránh trường hợp event được gửi nhưng transaction ghi bị rollback.

## 7. Elasticsearch: near-real-time và refresh

Elasticsearch xác nhận thao tác index/update/delete trước khi tài liệu nhất thiết xuất hiện trong search. Search visibility được điều khiển bởi refresh.

Tham số refresh có ba lựa chọn thường gặp:

| Giá trị | Hành vi | Khi dùng |
|---|---|---|
| false (mặc định) | Không yêu cầu refresh; thay đổi sẽ searchable sau một lần refresh phù hợp. | Ingestion throughput cao, chấp nhận near-real-time. |
| wait_for | Chờ một refresh làm thay đổi searchable rồi mới trả response. | Luồng cần xác nhận read-after-write nhưng không muốn ép refresh ngay. |
| true | Ép refresh shard liên quan ngay sau thao tác. | Trường hợp rất đặc biệt cần visibility tức thời và đã chấp nhận chi phí. |

Ví dụ bulk indexing với refresh=wait_for:

~~~http
POST knowledge-chunks/_bulk?refresh=wait_for
{"index":{"_id":"guide-01:7:chunk-001"}}
{"content":"Hướng dẫn vận hành vector store","sourceId":"guide-01","revision":7,"embedding":[0.12,0.34,0.56]}
{"index":{"_id":"guide-01:7:chunk-002"}}
{"content":"Cách xác minh dữ liệu sau ghi","sourceId":"guide-01","revision":7,"embedding":[0.22,0.14,0.76]}
~~~

Các vector trong ví dụ chỉ minh họa payload; mapping thật phải có dimension khớp embedding model. refresh=wait_for chờ refresh theo lịch hoặc refresh do thao tác khác kích hoạt; nó không bắt buộc tạo một refresh mới ngay lập tức.

Không đặt refresh=true cho từng chunk. Refresh thường xuyên tạo nhiều segment nhỏ, làm tăng công việc merge và chi phí cho search. Nếu có nhiều chunk, gom vào một bulk request rồi chờ một lần bằng refresh=wait_for.

Lưu ý thêm:

- Refresh interval là cấu hình index và có thể khác theo môi trường.
- Nếu tự tắt refresh bằng index.refresh_interval=-1, wait_for có thể chờ vô hạn cho đến khi một thao tác khác refresh index.
- Khi số listener chờ refresh trên shard chạm giới hạn, Elasticsearch có thể ép refresh để bảo đảm request không chờ vô hạn; response có thể báo forced_refresh.
- API Refresh thủ công là thao tác đồng bộ và tiêu tốn tài nguyên; không dùng nó như polling loop.

Spring AI ElasticsearchVectorStore dùng VectorStore API để thêm và tìm kiếm Document. Nếu luồng cần refresh=wait_for, hãy dùng native Elasticsearch client hoặc adapter riêng có kiểm soát tham số refresh; không giả định VectorStore.add() có tham số này.

## 8. OpenSearch: refresh có cùng ý tưởng nhưng cần theo đúng phiên bản

OpenSearch cũng dùng refresh để làm thay đổi từ Index, Update, Delete và Bulk API có thể tìm thấy qua search.

| Giá trị | Ý nghĩa |
|---|---|
| refresh=false | Mặc định; chờ refresh tự động theo index.refresh_interval. |
| refresh=wait_for | Đợi refresh làm thay đổi searchable rồi mới trả response. |
| refresh=true | Ép refresh ngay; có thể làm giảm hiệu năng. |

Ví dụ:

~~~http
PUT knowledge-os/_doc/guide-01:7:chunk-001?refresh=wait_for
{
  "content": "Hướng dẫn vận hành vector store",
  "metadata": {
    "sourceId": "guide-01",
    "revision": 7
  },
  "embedding": [0.12, 0.34, 0.56]
}
~~~

Khi dùng Spring AI OpenSearchVectorStore, adapter thực hiện thao tác qua OpenSearch client. Nếu nghiệp vụ cần đợi search visibility, dùng native OpenSearch client hoặc một lớp ghi riêng để đặt refresh=wait_for. Không tăng tần suất refresh toàn index chỉ để giải quyết một vài request cần read-after-write.

## 9. Qdrant: wait khác với write ordering

Qdrant xử lý point update theo các bước. Nếu request không yêu cầu chờ, server có thể trả trạng thái acknowledged sau khi nhận thao tác. Điều đó chưa bảo đảm point đã được áp dụng và xuất hiện trong kết quả search; thao tác vẫn có thể đang chờ xử lý.

Nếu cần point searchable khi write request trả về, dùng wait=true:

~~~http
PUT /collections/knowledge/points?wait=true
{
  "points": [
    {
      "id": "2f4d4e31-1f5d-4c4e-8c39-8a2a9e7f0001",
      "vector": [0.12, 0.34, 0.56],
      "payload": {
        "sourceId": "guide-01",
        "revision": 7,
        "content": "Hướng dẫn vận hành vector store"
      }
    }
  ]
}
~~~

Khi dùng wait=false, response có thể chứa operation_id và trạng thái acknowledged. Theo dõi operation bằng API trạng thái thao tác của phiên bản Qdrant đang chạy hoặc thực hiện point lookup/search verification sau đó.

Phân biệt ba cấu hình:

- wait=true: đợi thao tác update được áp dụng và có thể tìm kiếm.
- ordering=weak|medium|strong: điều khiển thứ tự các write khi có cập nhật đồng thời; strong tuần tự hóa qua leader.
- write_consistency_factor: số replica phải xác nhận write trước khi server trả response.

ordering=strong không thay thế wait=true. Một tùy chọn xử lý thứ tự write; tùy chọn còn lại quyết định request có đợi cập nhật được áp dụng hay không. write_consistency_factor cũng là một bảo đảm về replica acknowledgment, không nên đồng nhất với việc query path đã được kiểm tra.

Qdrant API và client có thể có default wait khác nhau. Kiểm tra client/version đang dùng thay vì dựa vào default của một SDK khác. Spring AI QdrantVectorStore có thể truy cập native QdrantClient qua getNativeClient() để dùng thao tác có tham số wait hoặc consistency riêng.

## 10. Milvus: chọn consistency level theo yêu cầu đọc

Milvus hỗ trợ bốn mức consistency cho search/query:

| Mức | Bảo đảm | Đánh đổi |
|---|---|---|
| Strong | Đọc thấy các write mới nhất theo timestamp hệ thống. | Có thể phải chờ query node đạt timestamp; latency cao hơn. |
| Session | Read-your-writes trong cùng session/client context. | Phù hợp khi người dùng cần thấy các ghi của chính phiên đó. |
| Bounded | Chấp nhận dữ liệu trễ trong một khoảng cho phép. | Cân bằng latency và freshness; là default của Milvus. |
| Eventually | Không chờ kiểm tra freshness nghiêm ngặt; đọc trạng thái đang nhìn thấy. | Latency thấp nhất nhưng có thể bỏ lỡ write gần đây. |

Milvus dùng GuaranteeTs để biểu diễn mốc dữ liệu mà query node phải nhìn thấy trước khi thực thi search. Với Strong, mốc này tiến gần timestamp hệ thống mới nhất; với Session, client dùng timestamp write mới nhất của chính session; Bounded cho phép một khoảng staleness; Eventually giảm yêu cầu chờ.

Ví dụ cấu hình consistency ở native Java SDK:

~~~java
SearchParam searchParam = SearchParam.newBuilder()
    .withCollectionName("knowledge")
    .withConsistencyLevel(ConsistencyLevelEnum.SESSION)
    .withMetricType(MetricType.COSINE)
    .withTopK(5)
    // queryEmbedding là List<Float> có cùng embedding space với collection.
    .withFloatVectors(List.of(queryEmbedding))
    .withVectorFieldName("embedding")
    .build();
~~~

Đây là phần cấu hình native SDK; kiểu dữ liệu và builder có thể thay đổi theo phiên bản Milvus Java SDK. Spring AI MilvusVectorStore cho phép lấy native MilvusServiceClient qua getNativeClient() để dùng các tính năng đặc thù. Kiểm tra implementation Spring AI đúng phiên bản vì adapter có thể đặt consistency cho request nội bộ.

Ngoài consistency, collection/partition cần được load trước khi search. Trong các phiên bản Milvus mới, dữ liệu mới có thể nằm trong growing segment trong khi dữ liệu lịch sử được quản lý ở sealed segment. Không nhầm thời điểm flush/compaction/index build với điều kiện duy nhất để dữ liệu searchable; hãy dựa vào consistency level và trạng thái load của collection.

Với kiểm thử chức năng read-after-write, dùng Strong hoặc Session phù hợp với cách test tạo write. Với recommendation/search không yêu cầu thấy ngay từng write, Bounded thường là điểm bắt đầu hợp lý. Không chọn Eventually cho luồng xác nhận tài liệu đã xuất hiện ngay sau khi người dùng tải lên.

## 11. Vì sao không nên chỉ chờ một khoảng thời gian cố định?

Đoạn code kiểu sau không tạo ra bảo đảm:

~~~java
vectorStore.add(documents);
Thread.sleep(1000);
return vectorStore.similaritySearch(request);
~~~

Một giây có thể đủ ở môi trường local nhưng không đủ khi cluster đang merge segment, replica lag, ingestion backlog hoặc embedding provider chậm. Ngược lại, nếu write đã searchable sau 20 ms, phần lớn thời gian sleep là lãng phí.

Một khoảng chờ cố định còn che giấu nguyên nhân:

- Refresh interval đã thay đổi.
- Write đang ở transaction chưa commit.
- Qdrant trả acknowledged nhưng operation vẫn pending.
- Milvus query dùng consistency level cho phép staleness.
- Search alias đang trỏ tới index khác.
- Metadata filter loại tài liệu vừa ghi.

Hãy chờ theo tín hiệu visibility, có timeout, ghi nhận thời gian và đưa request quá hạn sang trạng thái có thể điều tra.

## 12. Xác minh dữ liệu theo nhiều lớp

Một kiểm tra tốt không chỉ hỏi “search có trả kết quả không?”. Nó cần xác minh đúng bản ghi, đúng revision và đúng payload.

| Lớp xác minh | Câu hỏi | Phương pháp |
|---|---|---|
| Write acknowledgment | Backend đã nhận thao tác chưa? | Kiểm tra response, exception, operation ID hoặc transaction outcome. |
| Backend existence | Point/document/row có tồn tại theo ID không? | Native get-by-ID hoặc SQL query. |
| Search visibility | Search API production đã nhìn thấy bản ghi chưa? | Query qua đúng collection/index, alias và filter. |
| Payload integrity | Nội dung, revision và metadata có đúng không? | So sánh sourceId, revision, contentHash, dimension và model version. |
| Retrieval behavior | Câu hỏi thực tế có tìm thấy chunk không? | Chạy known query và đánh giá Top K/Recall@K. |
| Delete visibility | Bản ghi đã xóa có còn xuất hiện không? | Kiểm tra absence theo ID và search path sau consistency barrier. |

VectorStore không cung cấp một phương thức getById portable cho mọi backend. Khi cần xác minh chính xác theo ID, dùng native client hoặc truy vấn trực tiếp backend. similaritySearch là phép kiểm tra search path; nó không phải phép đọc record chính xác theo ID.

### 12.1. Đừng chỉ kiểm tra số lượng

Count đúng không chứng minh bản ghi đúng. Một chunk cũ có thể còn tồn tại trong khi chunk mới chưa được ghi; một batch có thể có đủ số lượng nhưng thiếu một ID và có một ID duplicate.

Với mỗi chunk, nên lưu metadata có thể xác minh:

- sourceId: định danh nguồn.
- sourceRevision: revision nguồn.
- chunkId hoặc ID deterministic.
- contentHash: checksum nội dung chunk đã chuẩn hóa.
- embeddingModel hoặc embeddingVersion.
- ingestionRunId: lần chạy pipeline.

Không đưa nội dung nhạy cảm hoặc thông tin cá nhân vào log/metric chỉ để phục vụ kiểm tra.

## 13. Thiết kế ID ổn định và thao tác idempotent

Write timeout không luôn có nghĩa backend chưa ghi dữ liệu. Có thể backend đã ghi xong nhưng response bị mất trên mạng. Nếu retry bằng ID mới, ứng dụng có thể tạo duplicate.

Một ID deterministic có thể được tạo từ:

~~~text
sourceId + ":" + sourceRevision + ":" + chunkIndex
~~~

Khi retry cùng revision, dùng lại ID. Các adapter/backend hỗ trợ upsert có thể thay thế bản ghi theo ID; xác minh capability của implementation đang dùng.

Để tránh event cũ ghi đè revision mới:

1. Gắn revision tăng dần hoặc version token vào mỗi chunk.
2. Kiểm tra revision hiện hành trước khi áp dụng update.
3. Bỏ qua event có revision thấp hơn revision active.
4. Xóa hoặc đánh dấu inactive chunk của revision cũ theo một quy trình có thể retry.
5. Chỉ đánh dấu source revision hoàn tất khi toàn bộ chunk cần thiết đã được xác minh.

Idempotency giúp retry an toàn hơn, nhưng không thay thế version guard. Một event cũ chạy lại sau event mới vẫn có thể ghi đè nếu backend chỉ thực hiện upsert theo ID mà không kiểm tra revision.

## 14. Ví dụ ghi Document có metadata phục vụ xác minh

Ví dụ service dưới đây ghi một chunk bằng Spring AI VectorStore. ID được tạo ổn định; metadata chứa revision và verification key riêng cho lần ghi.

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String indexChunk(
            String sourceId,
            long revision,
            int chunkIndex,
            String text,
            String contentHash,
            String embeddingVersion,
            String verificationKey) {

        String documentId = sourceId + ":" + revision + ":" + chunkIndex;

        Document document = new Document(
            documentId,
            text,
            Map.of(
                "sourceId", sourceId,
                "sourceRevision", revision,
                "chunkIndex", chunkIndex,
                "contentHash", contentHash,
                "embeddingVersion", embeddingVersion,
                "verificationKey", verificationKey
            )
        );

        vectorStore.add(List.of(document));
        return verificationKey;
    }
}
~~~

Giá trị trả về là verification key của lần ghi, không phải bằng chứng rằng tài liệu đã searchable. Tạo key một lần, lưu cùng write receipt và truyền lại chính key đó khi retry. Service gọi hàm này cần tiếp tục quy trình xác minh hoặc lưu trạng thái WRITE_ACKNOWLEDGED và để worker khác kiểm tra visibility.

Trong hệ thống thực tế, hãy tính contentHash từ nội dung chunk đã chuẩn hóa và lưu verificationKey cùng write receipt. Không tạo key mới cho một retry cùng operation nếu bạn cần tra cứu chính xác trạng thái của lần ghi ban đầu.

## 15. Poll visibility có giới hạn thời gian

Nếu backend không có wait-for-visibility API phù hợp hoặc ứng dụng cần kiểm tra toàn bộ search path, có thể poll bằng một filter metadata duy nhất. Filter giới hạn candidate vào đúng chunk; query text dùng để đi qua cùng embedding/search path.

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class VectorVisibilityVerifier {

    private final VectorStore vectorStore;

    public VectorVisibilityVerifier(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public boolean isSearchable(
            String documentId,
            String verificationKey,
            String originalText) {

        FilterExpressionBuilder filters = new FilterExpressionBuilder();
        var filter = filters.eq("verificationKey", verificationKey).build();

        SearchRequest request = SearchRequest.builder()
            .query(originalText)
            .topK(1)
            .filterExpression(filter)
            .build();

        List<Document> results = vectorStore.similaritySearch(request);

        return results.stream().anyMatch(document ->
            Objects.equals(document.getId(), documentId)
            && Objects.equals(
                document.getMetadata().get("verificationKey"),
                verificationKey
            )
        );
    }
}
~~~

Phương pháp này kiểm tra search path và filter metadata cùng lúc. Nó chỉ phù hợp khi backend adapter hỗ trợ filter đó và filter key được ghi vào đúng metadata field. Với dữ liệu lớn hoặc cần xác minh chính xác không phụ thuộc similarity, ưu tiên native get-by-ID.

### 15.1. Dùng exponential backoff và deadline

Nếu chọn poll, hãy giới hạn tổng thời gian và tăng dần khoảng cách giữa các lần kiểm tra:

~~~java
public boolean awaitSearchable(
        String documentId,
        String verificationKey,
        String text,
        int maxAttempts) throws InterruptedException {

    long delayMillis = 100;

    for (int attempt = 0; attempt < maxAttempts; attempt++) {
        if (isSearchable(documentId, verificationKey, text)) {
            return true;
        }

        if (attempt < maxAttempts - 1) {
            Thread.sleep(delayMillis);
            delayMillis = Math.min(delayMillis * 2, 2000);
        }
    }

    return false;
}
~~~

Đây là ví dụ đơn giản cho luồng ít tải. Production nên dùng deadline theo Duration, thêm jitter để nhiều worker không poll cùng nhịp và đưa kiểm tra sang scheduler/worker bất đồng bộ. Không chặn HTTP request trong thời gian dài chỉ để chờ index.

Nếu hết deadline mà chưa thấy dữ liệu, trả trạng thái PENDING_VISIBILITY hoặc VERIFICATION_TIMEOUT để có thể tiếp tục kiểm tra. Không tự kết luận write thất bại và retry ngay bằng ID mới.

## 16. Thiết kế trạng thái ingest và API phản hồi

Một API upload tài liệu có thể phản hồi theo hai kiểu:

**Luồng bất đồng bộ:**

- Nhận tài liệu và lưu nguồn chuẩn.
- Ghi event vào outbox/queue.
- Trả 202 Accepted cùng ingestionId.
- Worker chunk, embed, ghi vector và xác minh.
- Client truy vấn trạng thái cho đến khi SEARCHABLE hoặc FAILED.

**Luồng đồng bộ có giới hạn:**

- Thực hiện ingest và ghi vector.
- Chờ backend visibility theo cơ chế phù hợp.
- Chạy verification.
- Chỉ trả SEARCHABLE khi đã xác minh trước deadline.
- Nếu deadline hết, trả trạng thái đang xử lý hoặc mã lỗi nghiệp vụ đã định nghĩa.

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> EMBEDDING
    EMBEDDING --> WRITING
    WRITING --> WRITE_ACKNOWLEDGED
    WRITE_ACKNOWLEDGED --> VERIFYING
    VERIFYING --> SEARCHABLE
    VERIFYING --> PENDING_VISIBILITY
    PENDING_VISIBILITY --> VERIFYING
    WRITING --> FAILED
    VERIFYING --> FAILED
    SEARCHABLE --> [*]
    FAILED --> [*]
~~~

PENDING_VISIBILITY là trạng thái đang chờ có thể phục hồi, không nhất thiết là lỗi vĩnh viễn. Lưu lastAttemptAt, số lần kiểm tra và lỗi gần nhất để worker có thể tiếp tục mà không tạo write duplicate.

## 17. Xử lý batch, retry và partial failure

Một lần ingest nhiều chunk có thể có kết quả không đồng nhất. Không đánh dấu toàn bộ source revision là searchable chỉ vì một số chunk đã xuất hiện.

Với mỗi batch:

1. Tạo danh sách ID dự kiến và số chunk mong đợi.
2. Ghi theo batch size phù hợp với embedding provider và backend.
3. Lưu trạng thái write/operation theo từng batch hoặc từng chunk.
4. Xác minh số ID và revision quan trọng.
5. Retry riêng phần thất bại hoặc chưa visibility.
6. Đánh dấu revision hoàn tất khi đạt điều kiện completeness đã định nghĩa.

Nếu backend trả partial failure, đọc lỗi theo từng item. Không retry cả batch bằng ID ngẫu nhiên. Nếu response timeout, trước khi retry hãy kiểm tra ID deterministic để xác định write đã được áp dụng hay chưa.

Với Elasticsearch/OpenSearch, bulk response có thể chứa lỗi ở từng item dù HTTP request đã hoàn tất. Với Qdrant, kiểm tra operation status nếu dùng asynchronous write. Với Milvus, kiểm tra kết quả insert và trạng thái collection/partition/load. Với PostgreSQL, kiểm tra transaction commit/rollback và exception từ JDBC.

## 18. Xử lý delete và update cũng cần visibility

Xóa một tài liệu khỏi nguồn chuẩn không đồng nghĩa nó biến mất khỏi vector search ngay lập tức. Delete cũng phải đi qua cơ chế consistency/refresh tương ứng.

Quy trình an toàn:

1. Đánh dấu nguồn hoặc revision là DELETING/REVOKED trong nguồn chuẩn.
2. Chặn retrieval ở tầng authorization/source check trong thời gian chờ xóa khỏi index.
3. Gửi delete theo ID hoặc filter metadata.
4. Chờ visibility barrier phù hợp với backend.
5. Kiểm tra exact absence theo ID và search absence qua filter.
6. Chỉ đánh dấu DELETED sau khi xác minh theo SLO.

Đối với tài liệu bị thu hồi quyền hoặc có yêu cầu xóa khẩn cấp, đừng chỉ dựa vào eventual deletion của vector store. Lớp authorization nên chặn truy cập ngay cả khi stale vector vẫn còn xuất hiện trong search candidate.

Khi thay revision, dùng ID chứa revision hoặc một chiến lược active-version rõ ràng. Nếu ghi revision mới và xóa revision cũ song song, search có thể tạm thời trả cả hai. Có thể dùng metadata activeRevision/status hoặc alias/index version để kiểm soát giai đoạn chuyển đổi.

## 19. Các nguyên nhân khiến verification không thấy dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Write API trả thành công, search trả rỗng ngay sau đó | Refresh/operation/consistency chưa hoàn tất. | Kiểm tra backend visibility mechanism và trạng thái operation. |
| Native get-by-ID thấy point, similarity search không thấy | Search index/refresh chưa cập nhật, filter hoặc threshold loại kết quả. | Chạy search với filter tối thiểu và không đặt threshold quá cao. |
| PostgreSQL primary thấy row, app search không thấy | Transaction chưa commit, read replica lag hoặc transaction snapshot cũ. | Kiểm tra transaction boundary, datasource routing và isolation level. |
| Chỉ một số chunk trong batch xuất hiện | Partial failure, batch quá lớn hoặc worker retry chưa xong. | Đối chiếu expected ID set và item-level response. |
| Search thấy revision cũ | Event cũ chạy trễ, stale cache hoặc ID/version strategy không đúng. | So sánh source revision, write order và cache key. |
| Search không thấy trên một replica nhưng thấy trên replica khác | Replication/consistency lag. | Kiểm tra replica health, consistency level và read routing. |
| Filter trả rỗng dù document đã tồn tại | Metadata key/type/value không khớp. | Đọc payload trực tiếp và so sánh kiểu dữ liệu. |
| Search alias không thấy document | Alias trỏ index khác hoặc alias filter giới hạn dữ liệu. | Kiểm tra index/collection thực tế và alias target. |
| Search trả document sai dù ID đúng | Embedding model/version, dimension hoặc preprocessing không tương thích. | So sánh embedding metadata và query model. |
| Qdrant operation acknowledged nhưng chưa visible | Write được nhận nhưng update chưa áp dụng. | Kiểm tra operation và dùng wait=true cho luồng cần visibility. |
| Milvus search chậm hoặc thiếu write mới | Consistency level cho phép staleness hoặc collection chưa load đúng. | Kiểm tra consistency, GuaranteeTs, load state và partition. |

Không tăng refresh hoặc consistency level trước khi biết request đang bị chặn ở bước nào. Nếu lỗi là alias sai hoặc metadata filter sai, refresh cưỡng bức không giải quyết được.

## 20. Theo dõi visibility lag và freshness SLO

Ghi timestamp tại các mốc:

- source_committed_at
- embedding_completed_at
- write_started_at
- write_acknowledged_at
- first_searchable_at
- verification_completed_at

Hai chỉ số hữu ích:

~~~text
write_to_searchable_lag = first_searchable_at - write_acknowledged_at
source_to_searchable_lag = first_searchable_at - source_committed_at
~~~

Theo dõi phân vị p50/p95/p99 của visibility lag thay vì chỉ dùng average. Một vài write rất chậm có thể ảnh hưởng trải nghiệm dù average vẫn thấp.

Các metric nên có:

| Metric | Mục đích |
|---|---|
| vector.write.ack.count | Số write được backend xác nhận. |
| vector.visibility.success.count | Số document đã qua xác minh search. |
| vector.visibility.lag | Thời gian từ acknowledgment đến visibility. |
| vector.visibility.pending | Số document đang chờ visibility. |
| vector.verification.failure | Số lần verification thất bại hoặc hết deadline. |
| ingestion.queue.lag | Độ trễ từ event nguồn đến worker xử lý. |
| embedding.duration | Thời gian tạo embedding. |
| vector.backend.write.duration | Thời gian backend xử lý write request. |

Tag metric chỉ nên dùng các giá trị ít biến thiên như backend, operation, collection class hoặc environment. Không gắn documentId, sourceId, tenant ID hay query text vào metric tag vì sẽ tạo cardinality lớn. Dùng trace/log có kiểm soát để điều tra từng operation.

Đặt cảnh báo khi p95 visibility lag vượt SLO, số PENDING_VISIBILITY tăng liên tục, queue lag tăng hoặc tỷ lệ verification timeout vượt ngưỡng. Với Elasticsearch/OpenSearch, quan sát refresh/merge; với Qdrant, quan sát pending operations và optimizer; với Milvus, quan sát service time/replica và load; với PGvector, quan sát transaction, connection pool và replica lag.

## 21. Checklist triển khai read-after-write

- [ ] Xác định write acknowledgment, backend applied và search visibility là ba trạng thái riêng.
- [ ] Đặt SLO cho visibility lag theo từng loại nghiệp vụ.
- [ ] Xác định chính xác index/collection/table và read route cần xác minh.
- [ ] Dùng ID deterministic và revision để retry idempotent.
- [ ] Ghi metadata sourceId, revision, chunkId, contentHash và model version.
- [ ] Với PGvector, xác minh transaction đã commit và đọc đúng primary/replica/snapshot.
- [ ] Với Elasticsearch/OpenSearch, dùng refresh=wait_for khi thật sự cần read-after-write; tránh ép refresh từng chunk.
- [ ] Với Qdrant, phân biệt wait=true, write ordering và write consistency factor.
- [ ] Với Milvus, chọn Strong, Session, Bounded hoặc Eventually theo nghiệp vụ.
- [ ] Kiểm tra collection/partition đã load khi backend yêu cầu.
- [ ] Dùng native get-by-ID để xác minh chính xác khi VectorStore API chung không đủ.
- [ ] Chạy search verification qua đúng filter/alias/route production.
- [ ] Xác minh payload, revision, content hash và embedding version; không chỉ kiểm tra count.
- [ ] Dùng bounded polling/backoff và không chặn request lâu.
- [ ] Kiểm tra item-level errors và partial failures trong batch.
- [ ] Không retry bằng ID mới sau timeout khi chưa xác định write cũ đã được áp dụng hay chưa.
- [ ] Xác minh delete visibility và có authorization guard trong thời gian chờ xóa.
- [ ] Theo dõi p95/p99 visibility lag, pending count và verification failure rate.
- [ ] Diễn tập tình huống refresh chậm, replica lag, timeout, partial batch và stale event.

Độ tin cậy của vector search phụ thuộc vào việc ứng dụng biết chính xác dữ liệu đang ở trạng thái nào. Khi tách acknowledgment khỏi search visibility, dùng cơ chế chờ phù hợp với backend và xác minh ID/revision qua đúng read path, hệ thống có thể phản hồi trung thực với người dùng, retry an toàn và phát hiện sớm các trường hợp dữ liệu mới chưa xuất hiện hoặc dữ liệu cũ vẫn còn trong kết quả.

## Tài liệu tham khảo

- [Spring AI 2.1 Reference: Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1 Reference: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1 Reference: Elasticsearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html)
- [Spring AI 2.1 Reference: OpenSearch](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html)
- [Spring AI 2.1 Reference: Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI 2.1 Reference: Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Elasticsearch Reference: Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [OpenSearch Documentation: Refresh parameter](https://docs.opensearch.org/latest/api-reference/document-apis/index/)
- [Qdrant Documentation: Points and Awaiting Result](https://qdrant.tech/documentation/manage-data/points/)
- [Qdrant Documentation: Consistency Guarantees](https://qdrant.tech/documentation/scaling/consistency-guarantees/)
- [Milvus Documentation: Consistency](https://milvus.io/docs/consistency.md)
- [PostgreSQL Documentation: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Spring Framework Reference: Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
