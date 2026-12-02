# Khả năng đọc sau ghi và các mức nhất quán theo từng kho

Trong một ứng dụng RAG, người dùng có thể vừa thêm hoặc cập nhật tài liệu rồi lập tức tìm kiếm tài liệu đó. Nếu thao tác ghi đã trả về thành công nhưng truy vấn ngay sau đó chưa thấy dữ liệu mới, ứng dụng có thể trả lời dựa trên phiên bản cũ hoặc thông báo sai rằng tài liệu chưa tồn tại. Hành vi này liên quan đến **read-after-write consistency** (khả năng đọc thấy dữ liệu vừa ghi) và các mức nhất quán mà vector database cung cấp.

Qdrant và Milvus giải quyết vấn đề này theo hai mô hình khác nhau. Qdrant cung cấp các tùy chọn riêng cho xác nhận ghi, thứ tự ghi và cách đọc từ replica. Milvus định nghĩa các consistency level như `Strong`, `Session`, `Bounded` và `Eventually`, dựa trên guarantee timestamp. Spring AI cung cấp abstraction `VectorStore` chung, nhưng không phải mọi tùy chọn native của từng database đều xuất hiện trong `SearchRequest`.

## 1. Read-after-write là gì?

Read-after-write là thuộc tính mà một thao tác đọc được thực hiện sau khi thao tác ghi thành công có thể nhìn thấy kết quả của lần ghi đó. Ví dụ:

1. Ứng dụng thêm document `policy-001` vào vector store.
2. Lệnh thêm tài liệu trả về thành công.
3. Ứng dụng tìm kiếm hoặc đọc lại `policy-001` ngay sau đó.
4. Kết quả đọc phải phản ánh phiên bản vừa ghi theo mức nhất quán mà ứng dụng đã chọn.

Trong hệ thống phân tán, dữ liệu có thể được sao chép qua nhiều node. Một node có thể đã nhận và áp dụng cập nhật trong khi node khác chưa xử lý xong. Nếu truy vấn được định tuyến đến node chưa cập nhật, ứng dụng có thể đọc thấy dữ liệu cũ.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Write acknowledged | Máy chủ đã nhận và xác nhận yêu cầu ghi; chưa nhất thiết mọi replica đã áp dụng xong |
| Write applied | Thay đổi đã được áp dụng theo semantics của thao tác ghi và cấu hình database |
| Read-after-write | Lần đọc sau khi ghi nhìn thấy thay đổi vừa ghi trong phạm vi đảm bảo đã chọn |
| Read-your-writes | Một client/session đọc được các thay đổi do chính client/session đó ghi |
| Strong consistency | Đọc theo mốc dữ liệu mới nhất được hệ thống bảo đảm, thường phải chờ các node/replica bắt kịp |
| Eventual consistency | Các replica sẽ hội tụ nếu không còn cập nhật mới, nhưng lần đọc hiện tại có thể chưa thấy ghi gần đây |

Một request ghi trả về thành công không tự động đồng nghĩa mọi node trong cluster đã đồng bộ. Cần xem rõ database đang xác nhận điều gì, số replica nào phải xác nhận và truy vấn đọc được thực hiện theo chính sách nào.

## 2. Read-after-write trong Spring AI VectorStore

Spring AI cung cấp API chung để thêm và tìm kiếm document:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> addThenSearch() {
        Document document = new Document(
            "policy-001",
            "Quyền truy cập production phải được phê duyệt.",
            Map.of("category", "access-control", "status", "published")
        );

        vectorStore.add(List.of(document));

        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Ai phê duyệt quyền truy cập production?")
                .topK(5)
                .build()
        );
    }
}
```

Đoạn code thể hiện thứ tự gọi trong ứng dụng. Tuy nhiên, `VectorStore.add()` và `similaritySearch()` không cung cấp một hợp đồng nhất quán giống nhau cho mọi backend. Mức đảm bảo thực tế phụ thuộc implementation, cấu hình cluster, client SDK và các tham số native được gửi đến database.

Ngoài ra, một truy vấn similarity search không phải phép kiểm tra tồn tại chính xác. Tài liệu vừa ghi có thể đã tồn tại nhưng không nằm trong top-k do embedding, threshold, metadata filter hoặc dữ liệu cạnh tranh. Khi kiểm thử read-after-write, nên đọc theo ID/primary key bằng API native hoặc truy vấn chính xác theo ID, sau đó mới kiểm tra khả năng tìm thấy bằng similarity search.

## 3. Qdrant: ba cơ chế điều khiển tính nhất quán

Qdrant tách các đảm bảo thành ba tùy chọn chính:

1. `wait`: yêu cầu ghi chờ đến khi thay đổi được áp dụng hay chỉ trả về sau khi server xác nhận đã nhận request.
2. `write_consistency_factor`: số replica cần xác nhận thao tác ghi trước khi thao tác được coi là thành công.
3. `ordering`: quy định thứ tự thực hiện các thao tác ghi qua leader.

Đối với thao tác đọc, Qdrant có tham số `consistency` để chọn cách tổng hợp kết quả từ replica. Các tham số này giải quyết những vấn đề khác nhau và cần được kết hợp theo yêu cầu của ứng dụng.

### 3.1. wait: chờ ghi được áp dụng

Qdrant write API hỗ trợ `wait`:

- `wait=true`: chỉ trả kết quả sau khi các thay đổi của thao tác đã được áp dụng.
- `wait=false`: trả về sau khi server xác nhận đã nhận thao tác; phần xử lý có thể tiếp tục bất đồng bộ.

Ví dụ REST API:

```bash
curl -X PUT \
  'http://localhost:6333/collections/knowledge/points?wait=true' \
  -H 'Content-Type: application/json' \
  -d '{
    "points": [
      {
        "id": "policy-001",
        "vector": [0.12, 0.34, 0.56, 0.78],
        "payload": {
          "doc_content": "Quyền truy cập production phải được phê duyệt.",
          "category": "access-control"
        }
      }
    ]
  }'
```

`wait=true` giúp ứng dụng biết thao tác đã được áp dụng theo semantics của Qdrant trước khi chuyển sang bước tiếp theo. Nó không thay thế `write_consistency_factor`, không tự chọn `ordering=strong` và cũng không buộc lần đọc tiếp theo truy vấn tất cả replica. Vì vậy, không nên diễn giải `wait=true` là bảo đảm mọi replica trong cluster đã có cùng dữ liệu.

Một điểm dễ nhầm là gọi `.get()` trên `ListenableFuture` của Java client chỉ chờ future hoàn tất ở phía client. Điều đó không tự chứng minh request native đã được gửi với `wait=true`; cần kiểm tra request hoặc overload API thực tế đang dùng. Qdrant Java client có overload nhận request native, cho phép đặt rõ các trường của `UpsertPoints`.

### 3.2. write_consistency_factor: số replica xác nhận ghi

`write_consistency_factor` là số replica phải xác nhận một thao tác ghi trước khi Qdrant trả thành công. Giá trị mặc định là 1 và không được vượt quá số replica của mỗi shard.

Ví dụ tạo collection có hai replica và yêu cầu cả hai xác nhận ghi:

```json
{
  "vectors": {
    "size": 1536,
    "distance": "Cosine"
  },
  "replication_factor": 2,
  "write_consistency_factor": 2
}
```

Nếu số replica còn hoạt động không đủ để đáp ứng write consistency factor, thao tác ghi có thể thất bại. Một thao tác có thể đã được áp dụng trên một phần replica trước khi báo lỗi; ứng dụng cần retry có kiểm soát và dùng ID ổn định để upsert có tính lặp an toàn.

Tăng `write_consistency_factor` cải thiện mức xác nhận ghi giữa các replica, nhưng làm giảm khả năng chấp nhận ghi khi một số replica không sẵn sàng và có thể tăng latency. Chọn giá trị theo replication factor, SLA và khả năng chịu lỗi của cluster.

### 3.3. ordering: thứ tự các thao tác ghi

Qdrant hỗ trợ ba chế độ ordering:

| Giá trị | Hành vi | Đánh đổi |
|---|---|---|
| `weak` | Mặc định; không bổ sung bảo đảm thứ tự, thao tác ghi có thể được sắp xếp lại | Thông lượng cao hơn |
| `medium` | Tuần tự hóa thao tác qua leader được bầu động | Có thể có bất nhất ngắn khi leader thay đổi |
| `strong` | Tuần tự hóa qua permanent leader, các replica áp dụng concurrent writes theo cùng thứ tự | Có thể không ghi được khi permanent leader không sẵn sàng |

Ví dụ:

```bash
curl -X PUT \
  'http://localhost:6333/collections/knowledge/points?wait=true&ordering=strong' \
  -H 'Content-Type: application/json' \
  -d '{
    "points": [
      {
        "id": "policy-001",
        "vector": [0.12, 0.34, 0.56, 0.78],
        "payload": {"doc_content": "Phiên bản chính sách mới", "version": 2}
      }
    ]
  }'
```

`ordering=strong` giải quyết thứ tự ghi giữa các replica, đặc biệt khi nhiều writer đồng thời cập nhật cùng point. Nó không thay thế write consistency factor hoặc read consistency. Khi yêu cầu vừa xác nhận ghi, vừa tuần tự hóa cập nhật, vừa đọc nhất quán từ cluster, cần chọn cả ba cơ chế phù hợp.

### 3.4. Read consistency của Qdrant

Các thao tác search/retrieve của Qdrant hỗ trợ tham số `consistency`:

| Giá trị | Cách chọn kết quả |
|---|---|
| `1`, `2`, `3`, ... | Truy vấn số replica chỉ định; chỉ trả các point hiện diện trên tất cả replica đã truy vấn |
| `majority` | Truy vấn tất cả replica và trả các point có mặt trên đa số replica; giá trị được giữ theo đa số |
| `quorum` | Truy vấn một nhóm replica chiếm đa số và trả các point có mặt trên tất cả replica trong nhóm đã chọn |
| `all` | Truy vấn tất cả replica và chỉ trả các point hiện diện trên tất cả replica |

Mặc định là `1`, tức đọc từ một replica. Điều này ưu tiên latency nhưng hai lần đọc có thể nhận kết quả khác nhau nếu replica chưa đồng bộ. `majority` giúp chọn trạng thái được đa số replica giữ; `all` nghiêm ngặt hơn nhưng có thể loại point chưa xuất hiện trên một replica nào đó.

Ví dụ đọc bằng Qdrant Query API với majority consistency:

```bash
curl -X POST \
  'http://localhost:6333/collections/knowledge/points/query?consistency=majority' \
  -H 'Content-Type: application/json' \
  -d '{
    "query": [0.12, 0.34, 0.56, 0.78],
    "limit": 5,
    "with_payload": true
  }'
```

Read consistency có thể tăng tải vì Qdrant phải hỏi nhiều replica và đối chiếu kết quả. Không nên đặt `all` cho mọi truy vấn chỉ để xử lý một luồng vừa ghi vừa đọc; hãy dùng mức phù hợp với nghiệp vụ và chỉ bật ở request cần thiết.

### 3.5. Kết hợp tùy chọn Qdrant cho read-after-write

Một luồng ghi rồi đọc trong cluster có thể thiết kế như sau:

1. Ghi point bằng `wait=true` để chờ thao tác được áp dụng.
2. Chọn `write_consistency_factor` phù hợp để yêu cầu đủ replica xác nhận.
3. Nếu nhiều writer có thể cập nhật cùng ID, dùng `ordering=medium` hoặc `ordering=strong` theo yêu cầu thứ tự.
4. Đọc lại với `consistency=majority` hoặc mức phù hợp khác.
5. Nếu cần xác minh chính xác document vừa ghi, đọc theo ID và kiểm tra `version` trong payload.

Không có một giá trị đơn lẻ nào thay thế được toàn bộ các bước này. `wait`, `write_consistency_factor`, `ordering` và read `consistency` có ý nghĩa khác nhau.

## 4. Milvus: consistency level và GuaranteeTs

Milvus cung cấp bốn consistency level phổ biến: `Strong`, `Session`, `Bounded` (bounded staleness) và `Eventually`. Milvus dùng timestamp để xác định mốc dữ liệu mà một truy vấn phải nhìn thấy.

Mỗi thao tác DML như insert, upsert hoặc delete được gắn timestamp. Khi truy vấn, Milvus so sánh `GuaranteeTs` của request với `ServiceTime` mà Query Node đã xử lý. Nếu `ServiceTime` chưa đạt `GuaranteeTs`, truy vấn phải chờ hoặc sử dụng mức nhất quán cho phép một mốc cũ hơn.

### 4.1. Strong

`Strong` dùng timestamp mới nhất của hệ thống làm GuaranteeTs. Truy vấn phải chờ cho đến khi dữ liệu trước mốc đó có thể nhìn thấy.

- Phù hợp khi nghiệp vụ yêu cầu đọc phiên bản mới nhất sau khi ghi.
- Hữu ích cho kiểm thử chức năng và các thao tác mà kết quả đọc ngay sau ghi phải chính xác.
- Có thể tăng latency do query node phải chờ dữ liệu mới nhất.

### 4.2. Session

`Session` dùng timestamp của lần ghi gần nhất trong cùng client session làm GuaranteeTs. Client có thể đọc được các thay đổi mà chính session đó đã ghi, trong khi không cần chờ mọi ghi mới nhất từ toàn hệ thống.

- Phù hợp cho luồng người dùng thêm tài liệu rồi tìm lại ngay trong cùng session.
- Thường có latency thấp hơn `Strong` khi chỉ cần bảo đảm read-your-writes.
- Không bảo đảm nhìn thấy ngay mọi cập nhật gần đây do client/session khác thực hiện.

Phải xác định đúng phạm vi session của SDK. Nếu ứng dụng tạo client mới cho mỗi thao tác hoặc chuyển request sang client/session khác, không được mặc định rằng timestamp của lần ghi trước sẽ được mang theo. Hãy kiểm tra cách SDK đang dùng lưu và truyền session timestamp.

### 4.3. Bounded staleness

`Bounded` cho phép truy vấn đọc một mốc dữ liệu cũ hơn thời điểm mới nhất trong giới hạn staleness được hệ thống xác định. Đây là mức mặc định của Milvus.

- Phù hợp cho recommendation, khám phá nội dung hoặc tìm kiếm mà một số ghi gần đây chưa xuất hiện ngay vẫn chấp nhận được.
- Giảm thời gian chờ so với Strong trong nhiều tình huống.
- Có thể bỏ sót tài liệu vừa được insert/update trong một khoảng thời gian.

Không nên dựa vào `Bounded` để kiểm thử read-after-write tức thời. Nếu cần chắc chắn thấy một lần ghi cụ thể, dùng `Session` trong đúng client session hoặc `Strong`.

### 4.4. Eventually

`Eventually` bỏ qua phần lớn bước chờ đồng bộ timestamp và đọc theo dữ liệu hiện có ở query node. Các replica sẽ hội tụ nếu không còn ghi mới, nhưng lần đọc hiện tại có thể chưa thấy dữ liệu mới nhất.

- Phù hợp khi ưu tiên latency và có thể chấp nhận dữ liệu trễ.
- Không dùng cho màn hình xác nhận một thao tác ghi vừa hoàn tất nếu người dùng kỳ vọng nhìn thấy ngay kết quả.
- Cần có retry hoặc cơ chế trạng thái xử lý nếu sản phẩm cần hiển thị tiến độ đồng bộ.

### 4.5. Bảng so sánh Milvus

| Consistency level | Đảm bảo dữ liệu nhìn thấy | Latency tương đối | Tình huống phù hợp |
|---|---|---|---|
| `Strong` | Dữ liệu mới nhất trước thời điểm truy vấn | Cao hơn do có thể phải chờ | Đọc sau ghi nghiêm ngặt, kiểm thử chức năng |
| `Session` | Các ghi của cùng client/session | Trung bình; chờ phần ghi của session | Người dùng ghi rồi đọc lại trong cùng session |
| `Bounded` | Dữ liệu cũ trong giới hạn staleness | Thấp hơn Strong trong nhiều trường hợp | Search/recommendation chấp nhận trễ ngắn |
| `Eventually` | Dữ liệu đã có sẵn ở query node; không bảo đảm thấy ghi mới | Thấp nhất | Workload ưu tiên tốc độ, chấp nhận trễ |

Milvus dùng Bounded làm consistency level mặc định nếu không chỉ định mức khác. Cấu hình mặc định của một SDK có thể khác nhau; hãy xác nhận API client và collection đang dùng thay vì suy luận chỉ từ tài liệu tổng quan.

## 5. Milvus native API và cấu hình consistency

Milvus Java SDK cho phép chọn consistency level khi tạo search request. Ví dụ minh họa dùng `MilvusServiceClient` và `SearchParam`:

```java
import java.util.List;
import java.util.stream.IntStream;

import io.milvus.client.MilvusServiceClient;
import io.milvus.common.clientenum.ConsistencyLevelEnum;
import io.milvus.param.MetricType;
import io.milvus.param.dml.SearchParam;
import org.springframework.ai.embedding.EmbeddingModel;

// embeddingModel và milvusClient được inject từ cấu hình Spring.
float[] queryEmbedding = embeddingModel.embed("Ai phê duyệt quyền truy cập?");

List<List<Float>> queryVectors = List.of(
    IntStream.range(0, queryEmbedding.length)
        .mapToObj(index -> queryEmbedding[index])
        .toList()
);

SearchParam searchParam = SearchParam.newBuilder()
    .withCollectionName("knowledge")
    .withMetricType(MetricType.COSINE)
    .withVectorFieldName("embedding")
    .withTopK(5)
    .withFloatVectors(queryVectors)
    .withConsistencyLevel(ConsistencyLevelEnum.STRONG)
    .build();

milvusClient.search(searchParam);
```

Tên enum import có thể khác giữa các phiên bản Java SDK; dùng enum `ConsistencyLevelEnum` hoặc kiểu tương ứng được phiên bản client đang dùng cung cấp. Ví dụ trên minh họa vị trí cấu hình ở native SearchParam, không phải API chung của Spring AI.

Để dùng `Session`, thay mức consistency bằng `SESSION` và giữ đúng client session đã thực hiện insert/upsert. Để giảm độ trễ có thể chọn `BOUNDED` hoặc `EVENTUALLY`, nhưng phải chấp nhận các giới hạn visibility tương ứng.

## 6. Giới hạn của Spring AI MilvusVectorStore

Spring AI cung cấp `MilvusVectorStore` để dùng Milvus qua abstraction `VectorStore`. `MilvusSearchRequest` mở rộng `SearchRequest` với `nativeExpression` và `searchParamsJson`, nhưng không có trường consistency level.

Trong implementation Spring AI 2.1.x hiện tại, `MilvusVectorStore` tạo native `SearchParam` với `ConsistencyLevelEnum.STRONG` khi thực hiện `doSimilaritySearch`. Vì vậy, truy vấn qua implementation này dùng Strong; `MilvusSearchRequest` không cho phép đổi sang Session, Bounded hoặc Eventually. Khi nâng cấp patch version, hãy kiểm tra source/API đúng phiên bản đang pin trước khi dựa vào hành vi này.

Ví dụ sử dụng Spring AI:

```java
vectorStore.add(documents);

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Tài liệu vừa được lập chỉ mục")
        .topK(5)
        .build()
);
```

Trong stock MilvusVectorStore 2.1.x, bước tìm kiếm sử dụng Strong theo implementation nêu trên. Nếu ứng dụng cần lựa chọn Session/Bounded/Eventually theo từng request, cần gọi Milvus Java SDK native hoặc xây dựng adapter/retriever riêng có cấu hình consistency rõ ràng. Không thể truyền consistency level qua `SearchRequest` chuẩn hoặc `MilvusSearchRequest` hiện có.

## 7. Giới hạn của Spring AI QdrantVectorStore

`QdrantVectorStore` cung cấp `add`, `delete` và similarity search qua `VectorStore`. `SearchRequest` chuẩn của Spring AI có query, topK, threshold và metadata filter; nó không có trường Qdrant native như `consistency`, `wait` hoặc `ordering`.

Do đó, khi dùng `QdrantVectorStore` qua abstraction chung, ứng dụng không thể chọn riêng read consistency hoặc write ordering chỉ bằng cách thay đổi `SearchRequest`. Cũng không nên suy luận rằng gọi `vectorStore.add()` rồi nhận về thành công có nghĩa tất cả replica đã đồng bộ.

Nếu nghiệp vụ yêu cầu kiểm soát chính xác:

- Dùng Qdrant Java client native cho thao tác upsert có `wait`, `ordering` và timeout rõ ràng.
- Dùng native Query/Retrieve API để đặt `readConsistency` phù hợp.
- Giữ một adapter riêng bao quanh Qdrant native client để các service nghiệp vụ không phụ thuộc trực tiếp vào generated gRPC request.
- Nếu vẫn muốn dùng `VectorStore`, xác định rõ ranh giới: luồng thông thường dùng abstraction; luồng cần consistency native dùng adapter chuyên biệt.

Ví dụ native Java client đặt write wait và ordering:

```java
import io.qdrant.client.QdrantClient;
import io.qdrant.client.grpc.Points.PointStruct;
import io.qdrant.client.grpc.Points.UpsertPoints;
import io.qdrant.client.grpc.Points.WriteOrdering;
import io.qdrant.client.grpc.Points.WriteOrderingType;

UpsertPoints request = UpsertPoints.newBuilder()
    .setCollectionName("knowledge")
    .addAllPoints(points)
    .setWait(true)
    .setOrdering(WriteOrdering.newBuilder()
        .setType(WriteOrderingType.Strong)
        .build())
    .build();

client.upsertAsync(request).get();
```

Đọc với consistency majority qua native Query API:

```java
import static io.qdrant.client.QueryFactory.nearest;

import io.qdrant.client.grpc.Points.QueryPoints;
import io.qdrant.client.grpc.Points.ReadConsistency;
import io.qdrant.client.grpc.Points.ReadConsistencyType;

QueryPoints query = QueryPoints.newBuilder()
    .setCollectionName("knowledge")
    .setQuery(nearest(queryEmbedding))
    .setLimit(5)
    .setReadConsistency(ReadConsistency.newBuilder()
        .setType(ReadConsistencyType.Majority)
        .build())
    .build();

client.queryAsync(query).get();
```

Các helper như `nearest(...)`, `points`, `client` và cấu hình kết nối được tạo theo Qdrant Java client version của dự án. Mẫu trên minh họa các trường native cần đặt; kiểm tra chữ ký builder và package generated gRPC khi pin phiên bản thư viện.

## 8. So sánh Qdrant và Milvus

Hai hệ thống không dùng cùng một bộ khái niệm. Qdrant chia điều khiển ghi, thứ tự ghi và đọc replica thành nhiều tham số; Milvus dùng consistency level để xác định mốc dữ liệu truy vấn phải nhìn thấy.

| Nhu cầu | Qdrant | Milvus |
|---|---|---|
| Chờ thao tác ghi được áp dụng | `wait=true` | Insert/upsert trả mutation result; đọc visibility được quyết định bởi consistency level/GuaranteeTs |
| Yêu cầu nhiều replica xác nhận ghi | `write_consistency_factor` | Không dùng cùng tham số; consistency level chủ yếu điều khiển đọc |
| Tuần tự hóa các thao tác ghi | `ordering=weak/medium/strong` | Dùng timestamp và thứ tự DML của hệ thống; không có tham số cùng tên trong consistency levels |
| Đọc theo đa số replica | `consistency=majority` | Không có tên lựa chọn tương đương trực tiếp; dùng Strong/Session/Bounded/Eventually theo GuaranteeTs |
| Read-your-writes | Kết hợp write wait, write quorum/ordering phù hợp và read consistency; hoặc giữ cùng replica route khi chỉ cần ổn định theo client | `Session` dùng timestamp ghi mới nhất của cùng client/session |
| Đọc dữ liệu mới nhất toàn hệ thống | Chọn read consistency và cấu hình ghi phù hợp | `Strong` |
| Ưu tiên latency, chấp nhận trễ | Read mặc định một replica hoặc cấu hình nhẹ hơn | `Bounded` hoặc `Eventually` |

Không nên chuyển nguyên một cấu hình từ Qdrant sang Milvus chỉ bằng cách đổi tên tham số. Mỗi backend có mô hình replication, visibility và API riêng.

## 9. Chọn mức nhất quán theo tình huống nghiệp vụ

| Tình huống | Gợi ý thiết kế | Lý do |
|---|---|---|
| Người dùng tải tài liệu lên rồi mở ngay kết quả lập chỉ mục | Qdrant: `wait=true`, sau đó đọc theo ID với consistency phù hợp; Milvus: Session nếu cùng client session hoặc Strong | Người dùng kỳ vọng thấy tài liệu vừa tải lên |
| Ingestion batch lớn chạy nền, người dùng không cần thấy ngay | Qdrant: wait theo batch/checkpoint và cấu hình replica theo SLA; Milvus: Bounded | Cân bằng throughput và độ trễ |
| Nhiều worker cập nhật cùng document ID | Qdrant: stable ID và `ordering=strong` nếu cần thứ tự; Milvus: upsert/versioning và kiểm soát writer | Tránh cập nhật cũ ghi đè cập nhật mới theo thứ tự không mong muốn |
| Search recommendation với dữ liệu cập nhật liên tục | Qdrant: read consistency nhẹ; Milvus: Bounded hoặc Eventually | Một số dữ liệu mới chưa hiển thị ngay có thể chấp nhận được |
| Kiểm thử integration ngay sau insert | Qdrant: `wait=true` và đọc xác nhận; Milvus: Strong | Tránh test thất bại do độ trễ đồng bộ replica |
| Kiểm tra cập nhật hoặc xóa từ client khác | Qdrant: read consistency majority/all tùy yêu cầu; Milvus: Strong | Read-your-writes trong một session không đảm bảo client khác đã thấy dữ liệu |

Chọn mức nhất quán dựa trên điều người dùng cần quan sát. Ví dụ, giao diện báo “Đã lập chỉ mục” chỉ nên xuất hiện sau khi pipeline đã hoàn tất mức xác nhận mà sản phẩm cam kết. Nếu sản phẩm chỉ xác nhận đã nhận job, cần hiển thị trạng thái “Đang xử lý” và cho phép truy vấn lại sau.

## 10. Thiết kế luồng ingest và search an toàn

Một luồng ingest có thể chia thành các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> EMBEDDING
    EMBEDDING --> WRITING
    WRITING --> APPLIED
    APPLIED --> VERIFIED
    VERIFIED --> SEARCHABLE
    WRITING --> RETRY: transient error
    RETRY --> WRITING
    WRITING --> FAILED: permanent error
    APPLIED --> VERIFY_PENDING: visibility not confirmed
    VERIFY_PENDING --> VERIFIED: read check passes
    VERIFY_PENDING --> FAILED: deadline exceeded
```

Không gộp `RECEIVED`, `WRITING`, `APPLIED` và `SEARCHABLE` thành một trạng thái `SUCCESS` duy nhất. Mỗi trạng thái biểu thị một mức đảm bảo khác nhau.

Một thiết kế thực tế:

1. Sinh document ID/chunk ID ổn định và gắn `source_version`.
2. Tạo embedding, kiểm tra dimensions và ghi vector/payload.
3. Chờ phản hồi ghi theo chính sách backend đã chọn.
4. Nếu nghiệp vụ yêu cầu read-after-write, đọc lại bằng ID và kiểm tra `source_version`.
5. Chỉ đánh dấu `SEARCHABLE` khi xác minh đạt điều kiện đã cam kết.
6. Nếu chưa nhìn thấy dữ liệu nhưng thao tác ghi đã được chấp nhận, retry đọc trong deadline; tránh ghi lặp không kiểm soát.
7. Ghi log correlation ID, document ID, collection, consistency mode và thời gian chờ.

Với Qdrant, upsert có ID ổn định giúp retry cùng thao tác mà không tạo point mới. Với Milvus, cần xác định rõ semantics của insert/upsert và primary key để retry không tạo duplicate ngoài ý muốn.

## 11. Kiểm thử read-after-write

Một bài kiểm thử nên tách việc xác nhận write acknowledgement khỏi việc xác nhận read visibility.

### Test cơ bản

1. Tạo collection/database riêng cho test.
2. Thêm document với ID duy nhất, payload chứa `test_run_id`.
3. Chờ thao tác ghi hoàn tất theo API.
4. Đọc lại bằng ID/primary key với consistency mode đã chọn.
5. Kiểm tra nội dung, metadata và version.
6. Thực hiện similarity search bằng query tương ứng để kiểm tra thêm đường retrieval.
7. Xóa dữ liệu test và xác minh trạng thái xóa theo cùng mức consistency.

Không dùng duy nhất similarity search để xác định dữ liệu đã được ghi hay chưa. Kết quả có thể không xuất hiện trong top-k do ranking, filter, threshold hoặc ANN index dù point đã tồn tại.

### Ma trận tình huống

| Tình huống | Điều cần xác minh |
|---|---|
| Ghi rồi đọc ngay trên cùng client | Read-your-writes có đạt theo cấu hình không |
| Ghi ở client A, đọc ở client B | Cross-client visibility có đạt yêu cầu không |
| Ghi vào một node, đọc qua node khác | Replica lag có làm mất dữ liệu mới không |
| Cập nhật cùng ID hai lần | Thứ tự và version cuối có đúng không |
| Xóa rồi đọc lại | Point đã biến mất theo mức đảm bảo đã chọn chưa |
| Một replica tạm thời mất kết nối | Ghi/đọc có lỗi, chờ hoặc trả kết quả cũ như thế nào |
| Timeout khi ghi | Thao tác đã được áp dụng hay chỉ được nhận; retry có an toàn không |
| Filter metadata | Point mới có xuất hiện khi filter đúng và không xuất hiện khi filter sai không |

### Đo latency và visibility lag

Ghi lại các mốc thời gian:

- `t0`: bắt đầu gửi thao tác ghi.
- `t1`: client nhận xác nhận ghi.
- `t2`: lần đọc đầu tiên nhìn thấy đúng ID/version.

`write_latency = t1 - t0`; `visibility_lag = t2 - t1`. Với `wait=true` hoặc `Strong`, visibility lag thường giảm nhưng write/read latency có thể tăng. Với `Bounded` hoặc `Eventually`, visibility lag có thể lớn hơn và cần được đo trên workload thực tế.

Theo dõi p50/p95/p99, số lần retry, timeout, lỗi quorum, số lần đọc không thấy dữ liệu mới và số lần thấy version cũ. Không dùng một giá trị sleep cố định làm bằng chứng nhất quán.

## 12. Retry, timeout và cập nhật đồng thời

Khi ghi timeout, không phải lúc nào cũng có thể kết luận database chưa áp dụng thay đổi. Ví dụ Qdrant có thể đã nhận thao tác nhưng chưa hoàn tất khi timeout; Milvus client cũng có thể mất kết nối sau khi server đã xử lý DML.

Nguyên tắc xử lý:

- Dùng ID ổn định để retry upsert có tính idempotent.
- Lưu version hoặc timestamp nguồn để phát hiện ghi cũ ghi đè ghi mới.
- Retry với exponential backoff và jitter trong một deadline hữu hạn.
- Phân biệt lỗi xác thực/cấu hình không thể retry với lỗi mạng hoặc replica tạm thời.
- Sau timeout không tạo ID mới cho cùng một nội dung nếu chưa đối soát trạng thái lần ghi trước.
- Với Qdrant, chọn `ordering` khi cần tuần tự hóa concurrent writes; cấu hình write consistency factor phù hợp.
- Với Milvus, giữ client session khi dùng Session consistency và cân nhắc Strong cho đọc từ client khác.

Nếu có nhiều worker cập nhật cùng một tài liệu, nên dùng một nguồn version có thứ tự và chỉ chấp nhận version mới hơn. Consistency level không tự giải quyết xung đột nghiệp vụ giữa hai nội dung khác nhau cùng được ghi vào một ID.

## 13. Những nhầm lẫn thường gặp

**“API trả thành công nghĩa là mọi replica đã thấy dữ liệu.”** Write acknowledgement, write applied và read visibility là các mốc khác nhau. Xem `wait`, write consistency factor và read consistency của Qdrant hoặc GuaranteeTs của Milvus.

**“Qdrant wait=true tương đương ordering=strong.”** `wait` chờ thao tác được áp dụng; `ordering` quyết định thứ tự ghi qua leader. Hai tùy chọn có mục đích khác nhau.

**“Qdrant write_consistency_factor là read consistency.”** Write consistency factor quy định số replica xác nhận ghi. Read `consistency` quyết định cách tổng hợp kết quả từ replica khi đọc.

**“Milvus Session luôn thấy mọi dữ liệu mới của toàn hệ thống.”** Session bảo đảm các ghi của cùng client/session; ghi từ session khác có thể chưa xuất hiện ngay.

**“Bounded staleness là strong sau một khoảng thời gian cố định.”** Bounded cho phép đọc một mốc cũ trong giới hạn hệ thống; không nên tự giả định một thời gian cố định nếu chưa cấu hình/kiểm tra phiên bản.

**“SearchRequest của Spring AI có thể chọn mọi consistency native.”** `SearchRequest` chung không mang đầy đủ các tham số consistency của Qdrant/Milvus. MilvusSearchRequest hiện bổ sung native filter và search params, không bổ sung consistency level.

**“Tìm không thấy trong top-k chứng minh ghi thất bại.”** Có thể do threshold, filter, ranking hoặc ANN. Hãy đọc theo ID để xác minh visibility trước.

## 14. Quy trình lựa chọn và triển khai

1. Xác định nghiệp vụ cần read-your-writes trong cùng client, giữa nhiều client hay cần đọc trạng thái mới nhất toàn cluster.
2. Chọn backend và consistency mode phù hợp; ghi rõ trade-off latency, availability và visibility.
3. Với Qdrant, thiết kế đồng thời `wait`, `write_consistency_factor`, `ordering` và read `consistency`.
4. Với Milvus, chọn `Strong`, `Session`, `Bounded` hoặc `Eventually`; hiểu cách SDK giữ session timestamp và GuaranteeTs.
5. Kiểm tra Spring AI VectorStore implementation đang dùng có expose tham số native hay hard-code mức nhất quán.
6. Nếu cần native controls chưa có trong abstraction, tạo adapter dùng Qdrant Java client hoặc Milvus Java SDK.
7. Kiểm thử đọc theo ID sau ghi, đọc cross-client, cập nhật đồng thời, xóa và replica failure.
8. Đo write latency, visibility lag, read latency, retry và lỗi theo p50/p95/p99.
9. Chỉ đánh dấu dữ liệu `SEARCHABLE` sau khi đạt điều kiện xác nhận mà sản phẩm đã công bố.

Read-after-write là một phần của hợp đồng giữa ingestion pipeline và retrieval API. Khi phân biệt được xác nhận ghi, thứ tự ghi và chính sách đọc, ứng dụng Spring AI có thể lựa chọn mức nhất quán phù hợp cho từng luồng, tránh vừa tăng latency toàn hệ thống vừa để người dùng đọc phải dữ liệu cũ.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI 2.1.0 – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Spring AI 2.1.x API – MilvusSearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusSearchRequest.html)
- [Qdrant – Consistency Guarantees](https://qdrant.tech/documentation/scaling/consistency-guarantees/)
- [Qdrant – Java Client](https://qdrant.github.io/java-client/)
- [Milvus – Consistency](https://milvus.io/docs/consistency.md)
- [Milvus – Timestamp and GuaranteeTs](https://milvus.io/docs/timestamp.md)
